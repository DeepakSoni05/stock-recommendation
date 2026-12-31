import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from stocklens import indicators, market, research
from stocklens.server import app
from test_market import fake_prices


class IndicatorTests(unittest.TestCase):
    def setUp(self):
        self.dates = pd.bdate_range("2025-01-01", periods=220)

    def test_rsi_boundaries_and_warmup(self):
        for prices, expected in [(np.arange(1, 221), 100), (np.arange(220, 0, -1), 0), (np.ones(220), 50)]:
            rsi = indicators.wilder_rsi(pd.Series(prices, index=self.dates))
            self.assertTrue(rsi.iloc[:14].isna().all())
            self.assertEqual(rsi.iloc[-1], expected)

    def test_moving_averages_and_macd(self):
        p = pd.Series(np.arange(1, 221, dtype=float), index=self.dates)
        t = indicators.technical(p)
        self.assertAlmostEqual(t["sma20"], 210.5)
        self.assertAlmostEqual(t["sma200"], 120.5)
        self.assertAlmostEqual(t["macd"], t["ema12"] - t["ema26"])
        self.assertAlmostEqual(t["macd_histogram"], t["macd"] - t["macd_signal"])
        self.assertEqual(len(t["series"]["dates"]), 120)
        self.assertEqual(len(t["series"]["macd"]), 120)

    def test_short_history_null_not_zero(self):
        result = indicators.technical(pd.Series(np.arange(10)+1, index=self.dates[:10]))
        self.assertIsNone(result["sma200"])
        self.assertIsNone(result["rsi14"])
        self.assertIsNone(result["macd"])
        json.dumps(result, allow_nan=False)

    def test_no_future_leakage(self):
        p = pd.Series(np.arange(1, 221, dtype=float), index=self.dates)
        t = indicators.technical(p)
        prior = indicators.technical(p.iloc[:-1])
        for field in ["sma20", "sma200", "rsi14", "macd", "macd_signal"]:
            self.assertAlmostEqual(t["series"][field][-2], prior[field])


class MockTicker:
    def __init__(self, symbol):
        self.symbol = symbol
    def get_info(self):
        return {"longName": "Example Corporation", "sector": "Technology", "industry": "IT Services",
                "industryKey": "information-technology-services", "currency": "INR", "financialCurrency": "INR",
                "marketCap": 123000000000, "trailingPE": 24.7, "forwardPE": np.nan,
                "returnOnEquity": .175, "debtToEquity": 20, "profitMargins": .11}
    @property
    def quarterly_income_stmt(self):
        return pd.DataFrame([[100,120,130],[10,np.nan,14]],index=["Total Revenue","Net Income"],
                            columns=pd.to_datetime(["2025-06-30","2025-09-30","2025-12-31"]))
    def get_news(self, **kwargs):
        return [{"content":{"title":"Example reports growth and gains", "provider":{"displayName":"Example News"},
                            "pubDate":"2026-01-01T12:00:00Z", "canonicalUrl":{"url":"https://example.com/news"}}},
                {"title":"Example misses estimates", "providerPublishTime":1767225600, "link":"javascript:alert(1)"},
                {"title":"Example misses estimates"}]


class ResearchTests(unittest.TestCase):
    def setUp(self):
        research._company.cache_clear();research._peers.cache_clear();market._download.cache_clear()
        self.provider = SimpleNamespace(Ticker=MockTicker, download=fake_prices,
            Industry=lambda *a,**k: SimpleNamespace(top_companies=pd.DataFrame(
                {"name":["Example","Peer One","US","Peer Two"]}, index=["TCS.NS","INFY.NS","AAPL","WIPRO.NS"])))
        self.patcher = patch("stocklens.market._yf", return_value=self.provider)
        self.patcher.start();self.addCleanup(self.patcher.stop)
        self.client = TestClient(app)

    def test_fundamentals_and_quarterly(self):
        d = self.client.get("/api/market/company",params={"symbol":"TCS.NS"}).json()
        self.assertEqual(d["fundamentals"]["trailing_pe"],24.7)
        self.assertEqual(d["fundamentals"]["debt_to_equity"],.2)
        self.assertIsNone(d["fundamentals"]["forward_pe"])
        self.assertEqual(d["quarterly"][0]["quarter_end"],"2025-12-31")
        self.assertIsNone(d["quarterly"][1]["net_income"])
        self.assertEqual(d["errors"],{})
        json.dumps(d,allow_nan=False)

    def test_headlines_normalize_dedupe_and_url_safety(self):
        result = research.headlines(MockTicker("TCS.NS").get_news())
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]["tone"]["label"],"positive tone")
        self.assertEqual(result[1]["tone"]["label"],"negative tone")
        self.assertIsNone(result[1]["url"])
        self.assertIsNotNone(result[1]["published_at"])
        self.assertEqual(research.sentiment("Company announces results")["label"],"unclear")

    def test_partial_provider_failure(self):
        class Partial(MockTicker):
            def get_info(self):
                raise RuntimeError("provider error")
        self.provider.Ticker = Partial
        response=self.client.get("/api/market/company",params={"symbol":"TCS.NS"})
        self.assertEqual(response.status_code,200)
        self.assertIsNone(response.json()["fundamentals"])
        self.assertIn("fundamentals",response.json()["errors"])
        self.assertTrue(response.json()["quarterly"])
        self.assertTrue(response.json()["news"])

    def test_peer_suggestions_filtered(self):
        d=self.client.get("/api/market/peers",params={"symbol":"TCS.NS"}).json()
        self.assertEqual([x["symbol"] for x in d["candidates"]],["INFY.NS","WIPRO.NS"])
        self.assertEqual(d["industry"],"IT Services")

    def test_peer_comparison_validation(self):
        d=self.client.post("/api/market/compare",json={"symbols":["TCS.NS","INFY.NS"]}).json()
        self.assertEqual(len(d["companies"]),2)
        for symbols in [["TCS.NS","AAPL"],["TCS.NS","tcs.ns"],["../bad"]]:
            self.assertEqual(self.client.post("/api/market/compare",json={"symbols":symbols}).status_code,422)

    def test_watchlist_quotes_partial_failure(self):
        d=self.client.post("/api/market/quotes",json={"symbols":["TCS.NS","AAPL","MISSING.NS"]}).json()
        self.assertEqual(d["quotes"][0]["currency"],"INR")
        self.assertEqual(d["quotes"][1]["currency"],"USD")
        self.assertIn("error",d["quotes"][2])
        self.assertEqual(self.client.post("/api/market/quotes",json={"symbols":["AAPL","AAPL"]}).status_code,422)

    def test_pdf_download(self):
        response=self.client.post("/api/market/pdf",json={"symbols":["TCS.NS","INFY.NS","WIPRO.NS"]})
        self.assertEqual(response.status_code,200,response.text[:100] if response.status_code!=200 else "")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn("application/pdf", response.headers["content-type"])
        self.assertIn("stocklens-research.pdf",response.headers["content-disposition"])

    def test_analysis_has_technical_series_and_research_ui(self):
        d=self.client.post("/api/market/analysis",json={"symbols":["TCS.NS"]}).json()
        self.assertIn("rsi14",d["stocks"][0]["technical"])
        self.assertIn("research.js",self.client.get("/market.html").text)
        self.assertEqual(self.client.get("/research.js").status_code,200)

    def test_invalid_symbol_rejected(self):
        response=self.client.get("/api/market/company",params={"symbol":"../bad"})
        self.assertEqual(response.status_code,422)


if __name__ == "__main__":
    unittest.main()

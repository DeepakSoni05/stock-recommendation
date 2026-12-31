import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from stocklens import market
from stocklens.server import app


def fake_prices(symbol, period, **kwargs):
    dates = pd.bdate_range("2023-01-02", periods=520)
    n = np.arange(len(dates))
    scale = 100 + len(symbol)
    adjusted = scale * np.exp(n * .0007 + np.sin(n / 17) * .015)
    close = adjusted * np.where(n < 250, 2, 1)
    frame = pd.DataFrame({"Close": close, "Adj Close": adjusted}, index=dates)
    if symbol == "MISSING.NS":
        return pd.DataFrame()
    if symbol == "GAPS.NS":
        return frame.drop(dates[200])
    return frame


class MarketTests(unittest.TestCase):
    def setUp(self):
        market._search_cached.cache_clear()
        market._download.cache_clear()
        self.provider = SimpleNamespace(
            Search=lambda *a, **k: SimpleNamespace(quotes=[
                {"symbol": "ICICIBANK.NS", "longname": "ICICI Bank", "quoteType": "EQUITY", "exchange": "NSI"},
                {"symbol": "ICICIBANK.NS", "quoteType": "EQUITY"},
                {"symbol": "IBN", "shortname": "ICICI Bank ADR", "quoteType": "EQUITY", "exchange": "NYQ"},
                {"symbol": "BTC-USD", "quoteType": "CRYPTOCURRENCY"},
                {"symbol": "XYZ.L", "quoteType": "EQUITY"},
            ]),
            download=fake_prices,
        )
        self.mock = patch("stocklens.market._yf", return_value=self.provider)
        self.mock.start()
        self.addCleanup(self.mock.stop)
        self.client = TestClient(app)

    def test_company_search(self):
        response = self.client.get("/api/market/search", params={"q":"ICICI Bank"})
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual([r["symbol"] for r in results], ["ICICIBANK.NS", "IBN"])
        self.assertEqual(results[0]["currency"], "INR")

    def test_market_page(self):
        self.assertIn("Find a company", self.client.get("/market.html").text)
        self.assertEqual(self.client.get("/market.js").status_code, 200)
        self.assertIn("/market.html", self.client.get("/").text)

    def test_one_stock(self):
        result = self.client.post("/api/market/analysis", json={"symbols":["ICICIBANK.NS"]})
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertEqual(data["benchmark"], "^NSEI")
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["observations"], 520)
        self.assertIsNone(data["portfolio"])
        self.assertEqual(data["chart"]["series"]["ICICIBANK.NS"][0], 1.0)
        self.assertAlmostEqual(data["stocks"][0]["metrics"]["total_return"], fake_prices("ICICIBANK.NS", "2y")["Adj Close"].iloc[-1] / fake_prices("ICICIBANK.NS", "2y")["Adj Close"].iloc[0] - 1)

    def test_portfolio_and_comparison(self):
        data = self.client.post("/api/market/analysis", json={"symbols":["TCS.NS","ICICIBANK.NS","GAPS.NS"]}).json()
        self.assertEqual(data["observations"], 519)
        self.assertEqual(data["portfolio"]["data_mode"], "market_history")
        self.assertEqual(len(data["portfolio"]["rankings"]), 3)
        self.assertAlmostEqual(sum(r["weight"] for r in data["portfolio"]["rankings"]), 1)

    def test_benchmark_selection(self):
        for symbol, bench in [("AAPL","^GSPC"), ("500325.BO","^BSESN")]:
            data = self.client.post("/api/market/analysis", json={"symbols":[symbol]}).json()
            self.assertEqual(data["benchmark"], bench)

    def test_reject_invalid_selections(self):
        for symbols in [[], ["AAPL","TCS.NS"], ["TCS.NS","tcs.ns"], ["../bad"], ["BTC-USD"]]:
            self.assertEqual(self.client.post("/api/market/analysis", json={"symbols":symbols}).status_code, 422)

    def test_provider_unavailable(self):
        self.assertEqual(self.client.post("/api/market/analysis",json={"symbols":["MISSING.NS"]}).status_code,503)
        with patch("stocklens.market._yf", side_effect=market.MarketDataError("Offline")):
            self.assertEqual(self.client.get("/api/market/search",params={"q":"other"}).status_code,503)

    def test_adjusted_prices_requested(self):
        with patch.object(self.provider, "download", wraps=fake_prices) as spy:
            market.history("TCS.NS","2y")
            self.assertFalse(spy.call_args.kwargs["auto_adjust"])
            self.assertEqual(spy.call_args.kwargs["interval"], "1d")
            market.history("TCS.NS","2y")
            self.assertEqual(spy.call_count, 1)


if __name__ == "__main__":
    unittest.main()

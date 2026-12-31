"""Read-only public-market data adapter; no brokerage credentials or orders."""
from dataclasses import dataclass
from functools import lru_cache
import re
import time

import numpy as np
import pandas as pd

from .engine import Config, metrics, run
from .indicators import technical


class MarketDataError(RuntimeError):
    """Provider unavailable, missing history, or unusable source data."""


PERIODS = ("1y", "2y", "5y")
US_EXCHANGES = {"NMS", "NYQ", "NGM", "NCM", "ASE", "PCX", "BTS", "BATS", "NASDAQ", "NYSE", "NYSEArca", "NYSE American", "BZX"}
SYMBOL = re.compile(r"(?:[A-Z0-9][A-Z0-9&_-]{0,24}\.(?:NS|BO)|[A-Z][A-Z0-9]{0,9}(?:-[A-Z])?)\Z")


def market_for(symbol: str) -> str:
    if not SYMBOL.fullmatch(symbol):
        raise ValueError("Choose a supported NSE, BSE or US equity ticker from search.")
    return "IN" if symbol.endswith((".NS", ".BO")) else "US"


def _yf():
    try:
        import yfinance
        return yfinance
    except ImportError as exc:
        raise MarketDataError("Market connector missing. Run pip install -r requirements.txt.") from exc


@lru_cache(maxsize=128)
def _search_cached(query, bucket):
    try:
        matches = _yf().Search(query, max_results=15, news_count=0, timeout=10, raise_errors=True).quotes
    except MarketDataError:
        raise
    except Exception as exc:
        raise MarketDataError("Company search is unavailable. Try again shortly or use the CSV research dashboard.") from exc
    results = []
    seen = set()
    for item in matches:
        if not isinstance(item, dict) or item.get("quoteType") not in ("EQUITY", "ETF"):
            continue
        symbol = str(item.get("symbol", "")).upper()
        try:
            group = market_for(symbol)
        except ValueError:
            continue
        if group == "US" and item.get("exchange") not in US_EXCHANGES:
            continue
        if symbol in seen:
            continue
        seen.add(symbol)
        results.append({
            "symbol": symbol,
            "name": str(item.get("longname") or item.get("shortname") or symbol),
            "exchange": "NSE" if symbol.endswith(".NS") else "BSE" if symbol.endswith(".BO") else str(item.get("exchDisp") or item.get("exchange")),
            "currency": "INR" if group == "IN" else "USD",
            "type": item["quoteType"],
        })
    return tuple(results)


def search(query: str):
    query = query.strip()
    if not 1 <= len(query) <= 80:
        raise ValueError("Enter a company name or ticker (1–80 characters).")
    return list(_search_cached(query, int(time.time() // 300)))


@dataclass
class PriceHistory:
    close: pd.Series
    adjusted: pd.Series


@lru_cache(maxsize=64)
def _download(symbol, period, bucket):
    try:
        frame = _yf().download(
            symbol, period=period, interval="1d", auto_adjust=False,
            threads=False, progress=False, timeout=12, multi_level_index=False,
        )
    except MarketDataError:
        raise
    except Exception as exc:
        raise MarketDataError(f"Unable to download history for {symbol}. Try again later.") from exc
    if frame is None or frame.empty or not {"Close", "Adj Close"}.issubset(frame.columns):
        raise MarketDataError(f"No complete price history returned for {symbol}. Try again or use a CSV.")
    values = frame[["Close", "Adj Close"]].apply(pd.to_numeric, errors="coerce")
    dates = pd.DatetimeIndex(values.index)
    if dates.tz is not None:
        dates = dates.tz_localize(None)
    values.index = dates.normalize()
    values = values.sort_index()
    if values.index.has_duplicates or values.index.hasnans:
        raise MarketDataError(f"Invalid session dates for {symbol}.")
    # Provider gaps are omitted, never filled. Reject non-positive observations.
    values = values.dropna()
    if len(values) < 2 or not np.isfinite(values.to_numpy()).all() or (values <= 0).any().any():
        raise MarketDataError(f"Insufficient or invalid prices for {symbol}.")
    return PriceHistory(values["Close"], values["Adj Close"])


def history(symbol, period):
    return _download(symbol, period, int(time.time() // 300))


def _date(value):
    return value.strftime("%Y-%m-%d")


def analyze_market(symbols, period="2y", profile="balanced", top_n=4):
    """Generate individual historical metrics plus portfolio research for >=3 stocks."""
    if not 1 <= len(symbols) <= 10 or len(set(symbols)) != len(symbols):
        raise ValueError("Select 1–10 distinct stocks.")
    if period not in PERIODS:
        raise ValueError("Choose 1, 2 or 5 years of history.")
    groups = {market_for(s) for s in symbols}
    if len(groups) != 1:
        raise ValueError("Compare one currency market at a time. Do not mix Indian and US stocks.")
    currency = "INR" if "IN" in groups else "USD"
    benchmark = "^BSESN" if all(s.endswith(".BO") for s in symbols) else "^NSEI" if currency == "INR" else "^GSPC"
    histories = {s: history(s, period) for s in [*symbols, benchmark]}
    aligned = pd.concat({s: h.adjusted for s, h in histories.items()}, axis=1, join="inner").dropna().sort_index()
    if len(aligned) < 30:
        raise MarketDataError("Fewer than 30 common trading sessions; choose a longer period or different stocks.")
    details = []
    for s in symbols:
        h = histories[s]
        latest = h.close.index[-1]
        trailing = h.adjusted.loc[h.adjusted.index >= latest - pd.Timedelta(days=365)]
        details.append({
            "symbol": s,
            "as_of": _date(latest),
            "last_close": float(h.close.iloc[-1]),
            "daily_change": float(h.adjusted.iloc[-1] / h.adjusted.iloc[-2] - 1),
            "trailing_adjusted_low": float(trailing.min()),
            "trailing_adjusted_high": float(trailing.max()),
            "trailing_start": _date(trailing.index[0]),
            "metrics": metrics(aligned[s]),
            "technical": technical(h.adjusted),
        })
    portfolio = None
    portfolio_note = None
    if len(symbols) >= 3:
        if len(aligned) < 189:
            portfolio_note = "Portfolio backtest needs at least 189 common sessions. Choose a longer history or older listings."
        else:
            portfolio = run(aligned, Config(profile=profile, top_n=min(top_n, len(symbols)), benchmark=benchmark))
            portfolio["data_mode"] = "market_history"
    normalized = aligned / aligned.iloc[0]
    return {
        "data_mode": "market_history",
        "source": "Yahoo Finance via yfinance (daily historical bars)",
        "currency": currency,
        "benchmark": benchmark,
        "period": period,
        "observations": len(aligned),
        "start": _date(aligned.index[0]),
        "end": _date(aligned.index[-1]),
        "stocks": details,
        "benchmark_metrics": metrics(aligned[benchmark]),
        "chart": {"dates": [_date(d) for d in aligned.index], "series": {s: normalized[s].tolist() for s in normalized}},
        "portfolio": portfolio,
        "portfolio_note": portfolio_note,
    }

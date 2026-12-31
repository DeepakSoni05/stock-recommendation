"""Optional company fundamentals, quarterly financials and linked headlines."""
from datetime import datetime, timezone
from functools import lru_cache
import re
import time
from urllib.parse import urlsplit

import pandas as pd
from . import market
from .indicators import finite


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def text(value, limit=500):
    return str(value).strip()[:limit] if value is not None else ""


def number(info, key, scale=1):
    v = finite(info.get(key))
    return None if v is None else finite(v * scale)


def fundamentals(info):
    """Yahoo ratios use mixed units; normalize to documented output units."""
    return {
        "name": text(info.get("longName") or info.get("shortName"), 160),
        "sector": text(info.get("sector"), 100),
        "industry": text(info.get("industry"), 120),
        "industry_key": text(info.get("industryKey"), 120),
        "currency": text(info.get("currency"), 12),
        "financial_currency": text(info.get("financialCurrency"), 12),
        "market_cap": number(info, "marketCap"),
        "trailing_pe": number(info, "trailingPE"),
        "forward_pe": number(info, "forwardPE"),
        "price_to_book": number(info, "priceToBook"),
        "roe": number(info, "returnOnEquity"),
        "debt_to_equity": number(info, "debtToEquity", .01),
        "trailing_eps": number(info, "trailingEps"),
        "profit_margin": number(info, "profitMargins"),
        "revenue_growth": number(info, "revenueGrowth"),
    }


def _row_value(frame, aliases, column):
    for key in aliases:
        if key in frame.index:
            value = finite(frame.loc[key, column])
            if value is not None:
                return value
    return None


def quarterly(frame):
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        return []
    columns = []
    for column in frame.columns:
        try:
            date = pd.Timestamp(column)
            if not pd.isna(date):
                columns.append((date, column))
        except (ValueError, TypeError):
            continue
    result = []
    for date, col in sorted(columns, key=lambda pair: pair[0], reverse=True)[:8]:
        revenue = _row_value(frame, ("Total Revenue", "TotalRevenue"), col)
        profit = _row_value(frame, ("Net Income", "NetIncome", "Net Income Common Stockholders", "NetIncomeCommonStockholders"), col)
        if revenue is None and profit is None:
            continue
        result.append({"quarter_end": date.strftime("%Y-%m-%d"), "revenue": revenue, "net_income": profit})
    return result


POSITIVE = {"beat", "beats", "growth", "gains", "gain", "surge", "surges", "rally", "rallies",
            "upgrade", "upgraded", "record", "expands", "expansion", "rises", "rise", "profit"}
NEGATIVE = {"miss", "misses", "loss", "losses", "slump", "slumps", "falls", "fall", "drops",
            "downgrade", "downgraded", "cuts", "decline", "declines", "lawsuit", "fraud", "weak", "layoffs"}


def sentiment(title):
    """Transparent English headline heuristic; not article-level sentiment."""
    words = set(re.findall(r"[a-z]+", title.lower()))
    positive, negative = sorted(words & POSITIVE), sorted(words & NEGATIVE)
    score = len(positive) - len(negative)
    return {"label": "positive tone" if score > 0 else "negative tone" if score < 0 else "unclear",
            "score": score, "positive_words": positive, "negative_words": negative}


def safe_url(url):
    if not isinstance(url, str) or len(url) > 2000:
        return None
    try:
        parsed = urlsplit(url)
        return url if parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username and not parsed.password else None
    except ValueError:
        return None


def _published(value):
    try:
        dt = datetime.fromtimestamp(value, timezone.utc) if isinstance(value, (float, int)) else datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
    except (AttributeError, ValueError, TypeError, OverflowError, OSError):
        return None


def headlines(items):
    result, seen = [], set()
    if not isinstance(items, list):
        return result
    for item in items:
        if not isinstance(item, dict):
            continue
        c = item.get("content")
        c = c if isinstance(c, dict) else item
        title = text(c.get("title"), 300)
        if not title or title.casefold() in seen:
            continue
        seen.add(title.casefold())
        provider = c.get("provider")
        publisher = provider.get("displayName") if isinstance(provider, dict) else c.get("publisher")
        candidates = [c.get("canonicalUrl"), c.get("clickThroughUrl"), c.get("link")]
        url = next((v for candidate in candidates if (v := safe_url(candidate.get("url") if isinstance(candidate, dict) else candidate))), None)
        result.append({"title": title, "publisher": text(publisher, 120), "url": url,
                       "published_at": _published(c.get("pubDate") or c.get("providerPublishTime")),
                       "tone": sentiment(title)})
    return sorted(result, key=lambda x: x["published_at"] or "", reverse=True)[:12]


@lru_cache(maxsize=64)
def _company(symbol, bucket):
    ticker = market._yf().Ticker(symbol)
    sections, errors = {}, {}
    for key, fetch in [
        ("fundamentals", lambda: fundamentals(ticker.get_info())),
        ("quarterly", lambda: quarterly(ticker.quarterly_income_stmt)),
        ("news", lambda: headlines(ticker.get_news(count=12, tab="news"))),
    ]:
        try:
            sections[key] = fetch()
            if key == "fundamentals" and not sections[key]["name"] and all(sections[key][k] is None for k in ("market_cap", "trailing_pe", "roe")):
                errors[key] = "No company fundamentals returned."
            elif not sections[key]:
                errors[key] = "No data returned by provider."
        except Exception:
            sections[key] = None if key == "fundamentals" else []
            errors[key] = "Provider data unavailable for this section."
    return {"symbol": symbol, "retrieved_at": utc_now(), **sections, "errors": errors,
            "source": "Yahoo Finance via yfinance; provider-reported fundamentals and headlines"}


def company(symbol):
    market.market_for(symbol)
    try:
        return _company(symbol, int(time.time() // 900))
    except market.MarketDataError:
        raise
    except Exception as exc:
        raise market.MarketDataError(f"Company research unavailable for {symbol}.") from exc


def compare(symbols):
    if not 1 <= len(symbols) <= 5 or len(set(symbols)) != len(symbols):
        raise ValueError("Choose 1–5 distinct listings for the fundamentals comparison.")
    if len({market.market_for(s) for s in symbols}) != 1:
        raise ValueError("Compare listings from one currency market.")
    data = []
    for symbol in symbols:
        try:
            # Reuse the cached company snapshot for comparable fundamentals.
            data.append({"symbol": symbol, "fundamentals": company(symbol)["fundamentals"]})
        except market.MarketDataError:
            data.append({"symbol": symbol, "fundamentals": None})
    return data


@lru_cache(maxsize=32)
def _peers(symbol, industry_key, bucket):
    region = "IN" if market.market_for(symbol) == "IN" else "US"
    try:
        companies = market._yf().Industry(industry_key, region=region).top_companies
        if not isinstance(companies, pd.DataFrame):
            return []
    except Exception:
        return []
    result = []
    for candidate, row in companies.iterrows():
        s = str(candidate).upper().strip()
        try:
            if market.market_for(s) != market.market_for(symbol) or s == symbol or any(r["symbol"] == s for r in result):
                continue
        except ValueError:
            continue
        result.append({"symbol": s, "name": text(row.get("name") or row.get("Name") or s, 160)})
        if len(result) == 5:
            break
    return result


def peers(symbol):
    data = company(symbol)
    f = data["fundamentals"] or {}
    key = f.get("industry_key", "")
    if not re.fullmatch(r"[a-z0-9-]{1,100}", key):
        return {"industry": f.get("industry", ""), "candidates": []}
    return {"industry": f.get("industry", ""), "candidates": _peers(symbol, key, int(time.time() // 900))}


def quotes(symbols):
    if not 1 <= len(symbols) <= 10 or len(set(symbols)) != len(symbols):
        raise ValueError("Choose 1–10 distinct watchlist symbols.")
    for s in symbols:
        market.market_for(s)
    results = []
    for s in symbols:
        try:
            h = market.history(s, "1mo")
            results.append({"symbol": s, "last_close": float(h.close.iloc[-1]),
                            "as_of": h.close.index[-1].strftime("%Y-%m-%d"),
                            "currency": "INR" if market.market_for(s) == "IN" else "USD"})
        except market.MarketDataError:
            results.append({"symbol": s, "error": "Daily price unavailable."})
    return results

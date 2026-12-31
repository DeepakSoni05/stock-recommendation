"""Technical analysis of split/dividend-adjusted daily closing prices."""
import math
import numpy as np
import pandas as pd


def finite(value):
    """Convert numeric values (including NumPy scalars) to JSON-safe floats."""
    if isinstance(value, (bool, str, bytes)):
        return None
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError, OverflowError):
        return None


def wilder_rsi(prices, window=14):
    """Seed Wilder's averages with the first window's simple means."""
    delta = prices.diff().to_numpy()
    result = np.full(len(prices), np.nan)
    if len(prices) <= window:
        return pd.Series(result, index=prices.index)
    gains = np.maximum(delta[1:], 0)
    losses = np.maximum(-delta[1:], 0)
    gain = float(gains[:window].mean())
    loss = float(losses[:window].mean())
    def score():
        if loss == 0:
            return 50.0 if gain == 0 else 100.0
        return 100 - 100 / (1 + gain / loss)
    result[window] = score()
    for i in range(window + 1, len(prices)):
        gain = (gain * (window - 1) + gains[i - 1]) / window
        loss = (loss * (window - 1) + losses[i - 1]) / window
        result[i] = score()
    return pd.Series(result, index=prices.index)


def technical(prices):
    """Warm up using all available observations; null when history is too short."""
    p = prices.astype(float)
    if p.empty:
        raise ValueError("Technical analysis requires prices.")
    ema12 = p.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26 = p.ewm(span=26, adjust=False, min_periods=26).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()
    sma20 = p.rolling(20, min_periods=20).mean()
    sma50 = p.rolling(50, min_periods=50).mean()
    sma200 = p.rolling(200, min_periods=200).mean()
    rsi = wilder_rsi(p)
    series = {"adjusted_close": p, "sma20": sma20, "sma50": sma50, "sma200": sma200,
              "ema12": ema12, "ema26": ema26, "rsi14": rsi, "macd": macd,
              "macd_signal": signal, "macd_histogram": macd - signal}
    result = {k: finite(v.iloc[-1]) for k, v in series.items()}
    result["as_of"] = p.index[-1].strftime("%Y-%m-%d")
    result["series"] = {"dates": [d.strftime("%Y-%m-%d") for d in p.index[-120:]],
                        **{k: [finite(x) for x in v.iloc[-120:]] for k, v in series.items()}}
    return result

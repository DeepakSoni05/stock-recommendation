"""Long-only research model; all decisions use strictly historical prices."""
from dataclasses import dataclass
from io import StringIO
import math
import numpy as np
import pandas as pd

TRADING_DAYS = 252
PROFILES = {
    "conservative": {"momentum": .20, "sharpe": .35, "low_vol": .30, "drawdown": .15, "power": 1.0},
    "balanced": {"momentum": .40, "sharpe": .30, "low_vol": .20, "drawdown": .10, "power": .7},
    "growth": {"momentum": .60, "sharpe": .25, "low_vol": .10, "drawdown": .05, "power": .3},
}

@dataclass(frozen=True)
class Config:
    profile: str = "balanced"
    lookback: int = 126
    top_n: int = 4
    rebalance: int = 21
    cost_bps: float = 10.
    cap: float = .40
    benchmark: str = "DEMO_INDEX"

    def validate(self, prices):
        if self.profile not in PROFILES: raise ValueError("Unknown risk profile.")
        if self.lookback not in (63,126,252): raise ValueError("Lookback must be 63, 126 or 252 sessions.")
        if self.rebalance not in (5,10,21,42,63): raise ValueError("Invalid rebalance interval.")
        if self.benchmark not in prices.columns: raise ValueError("Select a benchmark column in the CSV.")
        if not 3 <= self.top_n <= min(15,len(prices.columns)-1): raise ValueError("Select 3–15 available investment assets.")
        if not math.isfinite(self.cost_bps) or not 0 <= self.cost_bps <= 200: raise ValueError("Costs must be 0–200 basis points.")
        if not math.isfinite(self.cap) or not 1/self.top_n <= self.cap <= 1: raise ValueError("Infeasible cap for selected holdings.")
        if len(prices) < self.lookback + 63: raise ValueError("Need at least lookback + 63 aligned observations.")

def read_prices(source):
    """Parse a wide adjusted-close CSV: date, benchmark, assets. Never forward-fill."""
    import csv
    if isinstance(source, str):
        raw=source
    else:
        raw=source.read()
    if isinstance(raw,bytes): raw=raw.decode("utf-8-sig")
    raw=raw.lstrip("\ufeff")
    first=next(csv.reader(StringIO(raw)),[])
    if len(first)!=len(set(first)) or any(not x.strip() for x in first):
        raise ValueError("Column names must be nonempty and unique.")
    if not first or first[0] not in ("date","Date"):
        raise ValueError("First column must be date (YYYY-MM-DD).")
    if not 5 <= len(first) <= 51: raise ValueError("Provide 4–50 price series, including one benchmark.")
    frame=pd.read_csv(StringIO(raw))
    if len(frame)>5000: raise ValueError("Use at most 5,000 price rows.")
    dates=pd.to_datetime(frame.pop(first[0]),format="%Y-%m-%d",errors="coerce")
    if dates.isna().any() or dates.duplicated().any(): raise ValueError("Dates must be unique and valid YYYY-MM-DD.")
    frame=frame.apply(pd.to_numeric,errors="coerce")
    if not np.isfinite(frame.to_numpy(dtype=float)).all() or (frame<=0).any().any():
        raise ValueError("All prices must be finite, positive and present on every row.")
    frame.index=pd.DatetimeIndex(dates,name="date")
    # A common multiplicative scaling cancels from all metrics.
    frame=frame.sort_index().astype(float)
    return frame

def max_drawdown(nav):
    v=np.asarray(nav,dtype=float)
    if len(v)==0: return 0.
    return float(np.min(v/np.maximum.accumulate(v)-1))

def metrics(nav):
    values=np.asarray(nav,dtype=float)
    r=values[1:]/values[:-1]-1
    n=len(r)
    if n==0: raise ValueError("At least two NAV observations required.")
    vol=float(np.std(r,ddof=1)*np.sqrt(TRADING_DAYS)) if n>1 else 0.
    return {
        "total_return":float(values[-1]/values[0]-1),
        "cagr":float((values[-1]/values[0])**(TRADING_DAYS/n)-1),
        "volatility":vol,
        "sharpe":float(np.mean(r)*TRADING_DAYS/vol) if vol>1e-12 else None,
        "max_drawdown":max_drawdown(values),
        "sessions":n,
    }

def rank_assets(history, profile):
    """Cross-sectional score based on price-relative momentum and realized risk.
    All features are relative ranks in [0,100], so raw share prices cannot dominate.
    """
    returns=history.pct_change().iloc[1:]
    momentum=history.iloc[-1]/history.iloc[0]-1
    vol=returns.std(ddof=1)*np.sqrt(TRADING_DAYS)
    sharpe=(returns.mean()*TRADING_DAYS/vol.where(vol>1e-12)).fillna(0.)
    dd=history.apply(max_drawdown)
    values=pd.DataFrame({"momentum":momentum,"volatility":vol,"sharpe":sharpe,"drawdown":dd})
    # Higher always means better (less volatility and shallower drawdown).
    ranks=pd.DataFrame({
        "momentum":momentum.rank(pct=True),
        "sharpe":sharpe.rank(pct=True),
        "low_vol":(-vol).rank(pct=True),
        "drawdown":dd.rank(pct=True)})
    p=PROFILES[profile]
    values["score"]=100*sum(ranks[k]*p[k] for k in ranks)
    for k in ranks: values[k+"_rank"]=100*ranks[k]
    values.index.name="asset"
    return values.sort_values("score",ascending=False,kind="stable")

def capped_weights(raw, cap):
    """Water-filling of proportional weights under individual holding cap."""
    raw=np.asarray(raw,dtype=float)
    n=len(raw)
    if n==0 or cap*n<1-1e-10 or not np.isfinite(raw).all() or (raw<=0).any():
        raise ValueError("Infeasible weights.")
    out=np.zeros(n)
    remaining=np.arange(n)
    budget=1.
    while len(remaining):
        proposed=budget*raw[remaining]/raw[remaining].sum()
        over=proposed>cap+1e-12
        if not over.any():
            out[remaining]=proposed
            break
        out[remaining[over]]=cap
        budget-=cap*int(over.sum())
        remaining=remaining[~over]
    return out

def target(history, config):
    ranked=rank_assets(history,config.profile)
    chosen=ranked.iloc[:config.top_n]
    raw=1/np.maximum(chosen.volatility.to_numpy(),.01)**PROFILES[config.profile]["power"]
    weights=pd.Series(0.,index=history.columns)
    weights.loc[chosen.index]=capped_weights(raw,config.cap)
    return ranked,weights

def run(prices,config=Config()):
    config.validate(prices)
    universe=prices.drop(columns=[config.benchmark])
    rets=universe.pct_change().to_numpy()
    benchmark_returns=prices[config.benchmark].pct_change().to_numpy()
    weights=np.zeros(len(universe.columns))
    nav=base=1.
    start=config.lookback+1
    dates=[prices.index[start-1].strftime("%Y-%m-%d")]
    equity=[1.]; bench=[1.]; turnover_log=[]; holdings_log=[]; total_cost=0.
    cost_rate=config.cost_bps/10000.
    for i in range(start,len(prices)):
        # Existing holdings earn close-to-close return before any rebalance.
        gross=float(weights@rets[i])
        nav*=1+gross
        weights=weights*(1+rets[i])/(1+gross)
        if i>start: base*=1+benchmark_returns[i]
        if (i-start)%config.rebalance==0:
            # At close i, use information only through close i-1.
            _,allocation=target(universe.iloc[i-config.lookback-1:i],config)
            w=allocation.to_numpy()
            turnover=float(np.abs(w-weights).sum()) # both buys and sells
            fee=nav*turnover*cost_rate
            nav-=fee
            total_cost+=fee
            weights=w
            turnover_log.append({"execution_date":prices.index[i].strftime("%Y-%m-%d"),
                                 "signal_date":prices.index[i-1].strftime("%Y-%m-%d"),
                                 "turnover":turnover,"cost_nav_units":float(fee)})
            holdings_log.extend({"execution_date":prices.index[i].strftime("%Y-%m-%d"),
                                 "asset":a,"weight":float(v)} for a,v in allocation.items() if v>0)
        dates.append(prices.index[i].strftime("%Y-%m-%d")); equity.append(float(nav));bench.append(float(base))
    ranked,latest=target(universe.iloc[-(config.lookback+1):],config)
    ranked["weight"]=latest
    rows=ranked.reset_index().to_dict(orient="records")
    return {
        "config":config.__dict__,"assets":list(universe.columns),"observations":len(prices),
        "as_of":prices.index[-1].strftime("%Y-%m-%d"),
        "first_trade":prices.index[start].strftime("%Y-%m-%d"),
        "equity":{"date":dates,"strategy":equity,"benchmark":bench},
        "strategy_metrics":metrics(equity),"benchmark_metrics":metrics(bench),
        "rankings":rows,"rebalance_log":turnover_log,"holdings_log":holdings_log,
        "trading_cost_nav_units":float(total_cost),
        "average_turnover":float(np.mean([x["turnover"] for x in turnover_log])),
    }

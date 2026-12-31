import argparse, json
from pathlib import Path
import pandas as pd
from .engine import Config, read_prices, run
from .demo import demo_prices

def main():
    p=argparse.ArgumentParser(description="Reproducible stock-screening and walk-forward backtest")
    p.add_argument("--csv",type=Path,help="Wide adjusted-close price CSV. Omit for synthetic demonstration.")
    p.add_argument("--benchmark",default="DEMO_INDEX")
    p.add_argument("--profile",choices=["conservative","balanced","growth"],default="balanced")
    p.add_argument("--lookback",type=int,choices=[63,126,252],default=126)
    p.add_argument("--top-n",type=int,default=4)
    p.add_argument("--rebalance",type=int,default=21)
    p.add_argument("--cost-bps",type=float,default=10)
    p.add_argument("--out",type=Path,default=Path("reports/latest"))
    a=p.parse_args()
    if a.csv:
        with a.csv.open(encoding="utf-8") as f: prices=read_prices(f)
    else: prices=demo_prices()
    result=run(prices,Config(a.profile,a.lookback,a.top_n,a.rebalance,a.cost_bps,benchmark=a.benchmark))
    a.out.mkdir(parents=True,exist_ok=True)
    result["data_mode"]="user_csv" if a.csv else "synthetic"
    (a.out/"report.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    for key in ["rankings","equity","rebalance_log","holdings_log"]:
        pd.DataFrame(result[key]).to_csv(a.out/(key+".csv"),index=False)
    print(json.dumps({"data_mode":result["data_mode"],"strategy":result["strategy_metrics"],
                      "benchmark":result["benchmark_metrics"],"rebalances":len(result["rebalance_log"])},indent=2))

if __name__=="__main__":main()

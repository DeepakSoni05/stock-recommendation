from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .engine import Config, PROFILES, read_prices, run
from .demo import demo_prices

ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title="StockLens Research API",version="1.0.0")

class AnalysisRequest(BaseModel):
    csv_text: str|None=Field(default=None,max_length=8_000_000)
    benchmark: str="DEMO_INDEX"
    profile: str="balanced"
    lookback: int=126
    top_n: int=4
    rebalance: int=21
    cost_bps: float=10

@app.get("/api/health")
def health():return {"status":"ok"}

@app.post("/api/analysis")
def analyze(req:AnalysisRequest):
    try:
        prices=read_prices(req.csv_text) if req.csv_text is not None else demo_prices()
        result=run(prices,Config(req.profile,req.lookback,req.top_n,req.rebalance,req.cost_bps,benchmark=req.benchmark))
        result["data_mode"]="user_csv" if req.csv_text is not None else "synthetic"
        return result
    except (ValueError,OverflowError) as e:
        raise HTTPException(status_code=422,detail=str(e)) from e

app.mount("/",StaticFiles(directory=ROOT/"static",html=True),name="dashboard")

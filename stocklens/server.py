from pathlib import Path
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .engine import Config, PROFILES, read_prices, run
from .demo import demo_prices
from . import market, research

ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title="StockLens Research API",version="1.2.0")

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

class MarketRequest(BaseModel):
    symbols: list[str] = Field(min_length=1, max_length=10)
    period: str = "2y"
    profile: str = "balanced"
    top_n: int = Field(default=4, ge=3, le=10)

@app.get("/api/market/search")
def market_search(q: str):
    try:
        return {"results": market.search(q)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except market.MarketDataError as exc:
        raise HTTPException(503, str(exc)) from exc

@app.post("/api/market/analysis")
def market_analysis(req: MarketRequest):
    try:
        if req.profile not in PROFILES:
            raise ValueError("Unknown risk profile.")
        return market.analyze_market([s.strip().upper() for s in req.symbols], req.period, req.profile, req.top_n)
    except (ValueError, OverflowError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except market.MarketDataError as exc:
        raise HTTPException(503, str(exc)) from exc

class SymbolRequest(BaseModel):
    symbols: list[str] = Field(min_length=1, max_length=10)

def normalize_symbols(symbols):
    return [s.strip().upper() for s in symbols]

@app.get("/api/market/company")
def company_research(symbol: str):
    try:
        return research.company(symbol.strip().upper())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except market.MarketDataError as exc:
        raise HTTPException(503, str(exc)) from exc

@app.get("/api/market/peers")
def industry_peers(symbol: str):
    try:
        return research.peers(symbol.strip().upper())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except market.MarketDataError as exc:
        raise HTTPException(503, str(exc)) from exc

@app.post("/api/market/compare")
def peer_comparison(req: SymbolRequest):
    try:
        return {"companies": research.compare(normalize_symbols(req.symbols))}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@app.post("/api/market/quotes")
def watchlist_quotes(req: SymbolRequest):
    try:
        return {"quotes": research.quotes(normalize_symbols(req.symbols))}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@app.post("/api/market/pdf")
def report_pdf(req: MarketRequest):
    from .pdf_report import build
    try:
        if req.profile not in PROFILES:
            raise ValueError("Unknown risk profile.")
        symbols = normalize_symbols(req.symbols)
        result = market.analyze_market(symbols, req.period, req.profile, req.top_n)
        companies = {}
        for symbol in symbols[:5]:
            try:
                companies[symbol] = research.company(symbol)
            except market.MarketDataError:
                pass
        return Response(build(result, companies), media_type="application/pdf",
                        headers={"Content-Disposition": "attachment; filename=stocklens-research.pdf"})
    except (ValueError, OverflowError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except market.MarketDataError as exc:
        raise HTTPException(503, str(exc)) from exc

app.mount("/",StaticFiles(directory=ROOT/"static",html=True),name="dashboard")

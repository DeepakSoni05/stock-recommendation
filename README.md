# StockLens — Risk-Aware Portfolio Research

An explainable stock-screening and portfolio research prototype, evolved from a 2024 NumPy stock recommendation notebook. It addresses three shortcomings of the original exercise: raw share-price comparisons, a seven-day sample and a simplistic reliability threshold.

The [original 2024 NumPy notebook](Project.ipynb) is preserved unchanged in this repository for context.

StockLens ranks assets using relative returns and risk metrics, creates hypothetical diversified long-only portfolios, and evaluates the rules against a benchmark in a walk-forward simulation.

**This is a research and education project, not a live trading system or investment recommendation.** The bundled demonstration uses entirely fictional stock names and seeded synthetic data, not historical market prices. Performance shown is a test of functionality, not evidence of investment skill.

## Try it

- Download the [offline demo HTML](reports/StockLens_Offline_Demo.html) (use GitHub's download raw file button) and open it in your browser (no installation or network required). Switch among the three precomputed profiles and export the underlying JSON.
- For company-name search, automatic price history, CSV upload and configurable backtesting, run the full app:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn stocklens.server:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 in a browser. Interactive API documentation: http://127.0.0.1:8000/docs. The application runs locally and does not send uploaded prices to any external service. Company searches and ticker history requests are sent to the market-data provider.

### Search a company without a CSV

On Windows, you can also double-click `start-stocklens.bat` to create a virtual environment, install dependencies and start the local server.

Open http://127.0.0.1:8000/market.html (or click **Search company / ticker** in the dashboard). Type a company name such as ICICI Bank, Reliance, TCS or Apple; choose the correct listing from the search results. The first selection automatically runs the stock analysis. Add up to ten listings from the same currency market and click Analyze selected.

- Individual stocks: latest available daily close, adjusted daily change, trailing adjusted-close range, return, CAGR, volatility, Sharpe, drawdown and normalized comparison chart.
- Three or more stocks: also run the existing portfolio ranking and walk-forward backtest with 126-session lookback, up to four holdings, 21-session rebalance and 10 bps transaction cost. Export the full report as JSON.
- NSE/BSE stocks use Nifty 50 (Sensex for exclusively BSE listings); US stocks use the S&P 500 price index. The connector rejects mixed currency portfolios. Returns use adjusted closing prices and common available sessions, never forward-filling. Benchmark price indexes do not include dividends.
- Provider: [yfinance](https://ranaroussi.github.io/yfinance/) uses public Yahoo Finance data. It is unofficial, intended for personal research, and not a licensed real-time feed. Network access, provider availability and the applicable data terms matter. A daily close may be provisional during a session. No credentials or Groww account are required. Data is retrieved on demand and cached in memory for up to five minutes; no real market data is bundled or redistributed.
- If a lookup fails, retry later or use the CSV dashboard. The offline HTML remains fully synthetic and does not connect to any provider.

### Equity research workstation (v1.2)

After selecting a company, StockLens automatically retrieves available **company fundamentals, quarterly reported results and recent headline links**, separately from price history so unavailable company data does not break the main analysis.

- Technical analysis: Wilder RSI(14), SMA(20/50/200), EMA(12/26) and MACD(12/26/9), calculated using available adjusted closes; chart shows the last 120 sessions after warming up against all downloaded history. Insufficient history is displayed as N/A.
- Valuation and financial ratios: provider-reported market cap, trailing and forward P/E, price/book, ROE, debt/equity, trailing EPS and profit margin. Debt/equity is normalized from provider percentage points to a ratio; ROE and profit margin are displayed in percent. Compare ratios only with relevant accounting/industry context, especially for financial companies. Dates are provider retrieval timestamps, not the period of every ratio. Quarterly rows retain their actual reported period end and financial currency; no missing values are imputed.
- News: headline, publisher, available publication timestamp and link to original coverage. A transparent English keyword-count heuristic labels headline tone; it does **not** summarize articles or reliably measure sentiment, interpret negation, or predict returns.
- Peer comparison: compare up to five selected same-market listings, or look for candidate companies returned by Yahoo's industry endpoint. Regional industry data may be unavailable or incomplete; suggested peers are not a verified peer universe. If suggestions are unavailable, select suitable peers manually.
- Download PDF: generates a private-use research PDF in the backend with price/return metrics, technical analysis, fundamentals, quarterly data, headlines, and portfolio backtest if available. Company research is included for the first five selected listings; price analysis covers all selected stocks.
- Watchlist: save up to ten listings in browser local storage. Choose above/below thresholds and refresh manually, or opt in to five-minute checks while the page is visible. Alerts compare reported daily close against threshold and appear in the interface. They are not real-time, background, email, SMS, or order alerts, and can be stale; watchlists are not synced across browsers.

Company research is cached for a 15-minute time bucket; failures and missing fields are clearly labelled. The Yahoo provider is unofficial and intended for personal use. No news text, prices, or fundamentals are packaged into the repository; providers may change data formats and availability. Verify any data used for decisions against official disclosures or a licensed source.

### Local container deployment

To check real provider connectivity on your own network, run `python -m stocklens.smoke --symbol TCS.NS`. It exercises company search, daily history, fundamentals, quarterly statements and news and prints only status. You can also manually run the **Market provider connectivity (manual)** workflow from GitHub Actions (provider service/network restrictions may cause that optional check to fail). The automated test fixtures do not represent actual market prices.

A Dockerfile and Compose configuration provide a reproducible private deployment:

```bash
docker compose up --build
```

Open http://127.0.0.1:8000/market.html. The Compose port is bound to localhost. The health endpoint is `/api/health`. Container installation requires access to the Python package index and live features require access to Yahoo Finance. To host remotely, use a private authenticated deployment and check your source's data-use terms; a public-facing real-data service requires appropriate data rights and additional rate limiting/security. The included synthetic offline report can be publicly shared independently. No hosting credentials or broker credentials are required for local use.

### Run from the terminal

```bash
python -m stocklens.cli --out reports/latest
python -m stocklens.cli --csv data/demo_prices.csv --benchmark DEMO_INDEX --profile conservative --top-n 4 --cost-bps 10 --out reports/custom
python -m unittest discover -s tests -v
node tests/test_market_ui.js
node tests/test_research_ui.js
python -m stocklens.offline
```

Use `python -m stocklens.cli --help` for all options. The CLI exports report JSON, equity history, rankings, target weights and an execution audit as CSVs.

## Data contract

Supply a wide CSV of split/dividend-adjusted closing prices (daily sessions), e.g.:

```csv
date,INDEX,ASSET_A,ASSET_B,ASSET_C,ASSET_D
2024-01-02,100,45,78,109,65
2024-01-03,101,46,77,110,66
```

This two-row fragment illustrates the schema only. Actual input requires at least **lookback + 63** complete observations, 3–49 investment assets plus a benchmark, positive finite prices, unique ISO dates (YYYY-MM-DD) and no missing values. Dates are sorted; unaligned series are rejected rather than imputed. Include a broad, appropriate benchmark in the same currency and session calendar. The benchmark is excluded from candidates. Use an appropriate point-in-time asset universe where possible.

For an alternative real-market data source, obtain data through a provider you are authorised to use, export adjusted close series with dates aligned on common sessions, and upload the CSV. The bundled 900-row, 8-asset synthetic CSV is reproducible with `python -m stocklens.demo`.

## Methodology

### 1. Explainable cross-sectional scoring

For each asset, using L+1 adjusted close observations (L daily returns):

- Momentum = price[last] / price[first] − 1.
- Annualised volatility = sample standard deviation of daily simple returns × sqrt(252).
- Sharpe ratio = mean daily return × 252 / annualised volatility (0% risk-free assumption). When volatility is effectively zero, use a neutral numeric Sharpe of 0 for ranking only.
- Maximum drawdown = minimum of price / running peak − 1.

Convert every factor to cross-sectional percentile ranks, with higher values always better (lower volatility, shallower drawdown). Combine the ranks:

| Profile | Momentum | Sharpe | Low volatility | Drawdown |
|---|---:|---:|---:|---:|
| Conservative | 20% | 35% | 30% | 15% |
| Balanced | 40% | 30% | 20% | 10% |
| Growth | 60% | 25% | 10% | 5% |

Explanations and scores are exposed in the API and dashboard. These weights are **illustrative fixed design choices**, not optimised or validated as superior.

### 2. Hypothetical target allocation

Select top N (3–15, subject to available assets). Weight by inverse realised volatility to a profile-specific exponent: conservative 1, balanced 0.7, growth 0.3. A 1% annual volatility floor prevents numerical singularities. Iterative proportional redistribution enforces the 40% per-asset cap. Long-only, fully invested; no leverage or shorts. Risk profile names describe factor settings, not a validated suitability assessment.

### 3. Strict timing, net costs and benchmark

Use the previous close's historical window for a signal; execute at the following close. Existing holdings earn the day's return before rebalance, then drift with price changes. The new allocation first earns returns on the next session. Begin from cash at the first executable close. The frictionless benchmark begins at that same close. Rebalance every configured number of trading sessions.

Turnover = sum of absolute differences between target and drifted weights (including entry, counting buys and sells). Trading cost = pre-fee NAV × turnover × cost bps / 10,000. NAV is net of this charge. No taxes, bid/ask variation, liquidity, slippage model, market impact or order fills beyond the simplified close-execution assumption. Report both portfolio and benchmark CAGR, annualised volatility, Sharpe and maximum drawdown. Performance is evaluated chronologically, not a random train/test split. No hyperparameter search or forecasting model.

### 4. Architecture

```
Adjusted-close CSV / seeded demo
         ↓
Validation → percentage returns and risk features
         ↓
Risk-profile scoring → capped inverse-volatility target
         ↓
Walk-forward execution → costs + benchmark + risk metrics
         ↓
FastAPI → interactive dashboard and JSON / CLI CSV exports
```

- `stocklens/engine.py` — pure analytics, validation and timing logic
- `stocklens/demo.py` — seeded synthetic prices
- `stocklens/cli.py` — CLI and reproducible report exports
- `stocklens/server.py` — FastAPI endpoints and local dashboard
- `stocklens/market.py` — read-only market-data search, daily history validation and analysis
- `stocklens/indicators.py` — technical indicators using adjusted closes
- `stocklens/research.py` — provider fundamentals, quarterly results, linked headlines, peer suggestions and watchlist closes
- `stocklens/pdf_report.py` — server-generated personal research PDF
- `static/` — responsive HTML, CSS and JavaScript UI
- `stocklens/offline.py` — generate the standalone offline demonstration
- `tests/` — unit and API integration tests
- `.github/workflows/tests.yml` — GitHub Actions test workflow (runs after pushing to a repo)

## Demo evaluation

The balanced profile on the synthetic data evaluates 773 sessions and 37 rebalances. Results in `reports/demo/report.json` are generated and reproducible, not backfilled claims. See the execution and holdings logs and the three profiles in the offline preview.

## Validation and limitations

Unit tests cover scale invariance, timing and future-data perturbation, zero/missing/infinite prices, duplicate dates/columns, allocation caps, drawdown, transaction costs and benchmark exclusion. API tests cover data upload, invalid inputs, changed parameters and dashboard delivery. Market integration tests use deterministic mocked provider responses; they do not require network access or claim to validate live availability. **The engine does not predict future stock prices.** Simulated and historical backtests cannot establish future returns. Survivorship bias, ex-post universe selection, regime changes, corporate-action mistakes, execution frictions, lack of point-in-time fundamentals and untested parameter choices can materially change results. Additional validation on independently sourced real-market data and a fixed holdout protocol would be needed before investment research conclusions. No brokerage integration.

## Suggested interview walkthrough

1. Explain why nominal share price is not a risk measure, and show a unit test rescaling one price series by 50x without changing the result.
2. Demonstrate three interpretable risk profiles and identify their factor-weight trade-offs.
3. Explain the one-session signal/execution separation and future-price-perturbation test.
4. Show the costs and cap checks, execution audit and benchmark.
5. Upload a well-documented actual market dataset you are authorised to use; distinguish any real evaluation from the fictional demo. Explain data limitations rather than presenting a synthetic backtest as alpha.

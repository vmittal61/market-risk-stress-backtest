# Portfolio Market & Liquidity Risk — VaR, Backtesting & Stress-Testing Engine

A daily market and liquidity risk reporting engine built on **real historical NSE equity and USD/INR market data** (`yfinance`). It replaces dashboard bloat with what Treasury and Market Risk desks actually sign off on: **DuckDB breach logs**, **automated Excel risk packs (`openpyxl`)**, **static charts**, and a **self-contained HTML desk report** (no Streamlit).

## Highlights

- **Real market history (`988` trading days, `2022-12-19` to `2026-12-18`):** 8 liquid NSE large-caps (`RELIANCE.NS`, `HDFCBANK.NS`, `ICICIBANK.NS`, `TCS.NS`, `INFY.NS`, `ITC.NS`, `LT.NS`, `SUNPHARMA.NS`) plus a long **USD/INR FX hedge** (`INR=X`) totaling **INR 115.00 Cr** gross notional (`^NSEI` fetched as benchmark).
- **3 VaR/CVaR methodologies + Liquidity-Adjusted VaR (LVaR):**
  - Historical Simulation (95% & 99%)
  - Parametric Variance-Covariance (95% & 99%)
  - Correlated Monte Carlo via Cholesky decomposition (`20,000` sims)
  - Euler **Component / Marginal VaR** (quantifying diversification and negative-VaR FX hedge benefit)
  - **LVaR** scaling for 20-day ADV liquidation horizon (`10%` participation cap) and half bid-ask spread exit cost
- **Regulatory backtesting (`737` out-of-sample days, rolling 250d window):**
  - **Kupiec Proportion of Failures (POF)** unconditional coverage test
  - **Christoffersen** exception-independence test (detects breach clustering)
  - **Basel II/III Traffic-Light** zones (`Green` 0–4, `Amber` 5–9, `Red` 10+ in 250d)
- **Stress testing & historical replay:** Hypothetical macro shocks plus the worst actual 1-day, 5-day, and 10-day rolling portfolio losses observed in the fetched dataset.
- **Automated desk deliverables:** DuckDB warehouse + analytical SQL (`sql/risk_checks.sql`, `sql/sector_concentration.sql`), formatted multi-sheet Excel pack (`reports/market_risk_pack.xlsx` with formulas and traffic-light fills), and `reports/daily_risk_report.html`.

## Key Results (As of `2026-12-18`, Gross Notional = INR 115.00 Cr)

### 1-Day VaR & Expected Shortfall (CVaR)

| Method | 95% VaR (Cr) | 95% CVaR (Cr) | 99% VaR (Cr) | 99% CVaR (Cr) |
| :--- | :---: | :---: | :---: | :---: |
| Historical Sim | 1.4820 | 1.8948 | 2.0351 | 2.4699 |
| Parametric (VCV) | 1.6043 | 2.0118 | 2.2690 | 2.5995 |
| Monte Carlo (20k) | 1.6157 | 2.0248 | 2.2875 | 2.6322 |

- **Liquidity-Adjusted 99% VaR (LVaR):** `INR 2.2900 Cr` (all large-cap NSE positions exit within 1 day at 10% ADV participation; bid-ask spread exit cost is `~INR 0.021 Cr`).
- **Natural FX Hedge:** Long `INR=X` (`INR 15.0 Cr`, `13.04%` of gross notional) carries a **negative** Component VaR of `-0.0238 Cr` (`-1.05%` risk share), reducing overall portfolio tail risk during equity drawdowns.

### Sector Risk Concentration (99% Parametric Component VaR)

| Sector | Positions | Notional (Cr) | Notional % | Comp. VaR (Cr) | VaR Share % |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Banking | 2 | 34.00 | 29.57% | 0.8039 | 35.43% |
| IT Services | 2 | 23.00 | 20.00% | 0.6611 | 29.14% |
| Energy & Telecom | 1 | 18.00 | 15.65% | 0.3886 | 17.13% |
| Industrials | 1 | 8.00 | 6.96% | 0.1938 | 8.54% |
| FMCG | 1 | 9.00 | 7.83% | 0.1470 | 6.48% |
| Pharma | 1 | 8.00 | 6.96% | 0.0984 | 4.34% |
| FX (USD/INR Hedge) | 1 | 15.00 | 13.04% | -0.0238 | -1.05% |

### Out-of-Sample Backtest (`737` Trading Days)

| Test | Historical VaR (99%) | Parametric VaR (99%) |
| :--- | :---: | :---: |
| Last 250d Breaches / Basel Zone | **4 (`Green`)** | **5 (`Amber`)** |
| Full OOS Breaches (Expected `7.37`) | 11 (`1.493%`) | 12 (`1.628%`) |
| Kupiec POF `LR` / `p-value` | `1.5686` / `0.2104` (Pass) | `2.4692` / `0.1161` (Pass) |
| Christoffersen `n11` / `p-value` | `0` / `0.5634` (Pass) | `0` / `0.5282` (Pass) |

Annual SQL breakdown (`2023` reflects the final 4 trading days after the initial 250-day warmup): `2024` logged `5` breaches (worst day **`2024-06-04`: `-INR 4.96 Cr`**), `2025` logged `2`, and `2026` logged `4` (Hist) / `5` (Param).

### Stress Scenarios & Historical Replays

| Scenario | Type | Window End | P&L Impact (Cr) | % of Gross |
| :--- | :--- | :---: | :---: | :---: |
| Broad Equity Selloff (-10% Nifty / Beta) | Hypothetical | Shock | -9.05 | -7.87% |
| Worst Historical 10-Day | Historical Replay | `2026-03-13` | -7.16 | -6.22% |
| Worst Historical 5-Day | Historical Replay | `2025-04-07` | -6.80 | -5.91% |
| RBI Rate Hike +200 bps | Hypothetical | Shock | -5.61 | -4.87% |
| Worst Historical 1-Day | Historical Replay | `2024-06-04` | -4.96 | -4.31% |
| Global Tech Reset (-12% IT) | Hypothetical | Shock | -4.72 | -4.10% |
| INR Crash (+8% USD/INR, Risk-Off) | Hypothetical | Shock | -1.35 | -1.17% |

## Visual Outputs

![Rolling Daily P&L vs 99% VaR](reports/figures/var_backtest_pnl.png)
![VaR vs CVaR Method Comparison](reports/figures/var_method_comparison.png)
![Component VaR Breakdown](reports/figures/component_var_breakdown.png)
![Stress Scenario Impacts](reports/figures/stress_scenario_pnl.png)

## Repository Structure

```text
market-risk-stress-backtest/
├── .github/workflows/ci.yml
├── requirements.txt
├── data/
│   ├── market_prices.csv          # Cached real NSE + FX closes
│   ├── market_volumes.csv         # Cached trading volumes for LVaR
│   └── fetch_metadata.json
├── sql/
│   ├── risk_checks.sql            # Annual breach counts & excess losses
│   └── sector_concentration.sql   # Sector notional vs. Component VaR share
├── src/
│   ├── config.py                  # Portfolio weights, spreads, risk limits
│   ├── fetch_data.py              # yfinance loader + sanity checks
│   ├── var_models.py              # Historical, Parametric, MC, Component & LVaR
│   ├── backtest.py                # Kupiec POF, Christoffersen, Basel zones
│   ├── stress_test.py             # Macro shocks + historical replays
│   ├── report_excel.py            # Formatted multi-sheet Excel risk pack
│   ├── report_html.py             # Static charts + HTML sign-off report
│   └── run_daily.py               # Daily CLI orchestrator + DuckDB logger
├── tests/
│   └── test_market_risk.py        # Unit tests for VaR, Euler sum, Kupiec, LVaR
└── reports/
    ├── market_risk_pack.xlsx      # Multi-sheet Excel control pack
    ├── daily_risk_report.html     # Self-contained HTML desk sign-off report
    ├── figures/                   # Generated charts embedded above
    └── *.csv / metrics.json
```

## Quickstart

```bash
pip install -r requirements.txt
python -m src.fetch_data   # optional: refreshes cached NSE/FX history
python -m src.run_daily
pytest -v
```

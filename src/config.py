from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
SQL_DIR = ROOT_DIR / "sql"
REPORTS_DIR = ROOT_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

PRICES_CSV = DATA_DIR / "market_prices.csv"
VOLUMES_CSV = DATA_DIR / "market_volumes.csv"
FETCH_META_JSON = DATA_DIR / "fetch_metadata.json"
WAREHOUSE_DB = DATA_DIR / "risk_warehouse.duckdb"
EXCEL_PACK_PATH = REPORTS_DIR / "market_risk_pack.xlsx"
HTML_REPORT_PATH = REPORTS_DIR / "daily_risk_report.html"

SEED = 42
LOOKBACK_YEARS = 4
ROLLING_WINDOW = 250  # standard Basel 250-trading-day VaR window
MC_SIMS = 20000
ADV_PARTICIPATION_RATE = 0.10  # max 10% of 20-day ADV liquidated per day

# Multi-sector Indian equity + USD/INR FX portfolio (notional in INR Crore)
PORTFOLIO = {
    "RELIANCE.NS": {"label": "Reliance Industries", "sector": "Energy & Telecom", "notional_cr": 18.0, "spread_bps": 4.0},
    "HDFCBANK.NS": {"label": "HDFC Bank", "sector": "Banking", "notional_cr": 20.0, "spread_bps": 3.0},
    "ICICIBANK.NS": {"label": "ICICI Bank", "sector": "Banking", "notional_cr": 14.0, "spread_bps": 3.5},
    "TCS.NS": {"label": "TCS", "sector": "IT Services", "notional_cr": 13.0, "spread_bps": 3.5},
    "INFY.NS": {"label": "Infosys", "sector": "IT Services", "notional_cr": 10.0, "spread_bps": 4.0},
    "ITC.NS": {"label": "ITC", "sector": "FMCG", "notional_cr": 9.0, "spread_bps": 4.5},
    "LT.NS": {"label": "Larsen & Toubro", "sector": "Industrials", "notional_cr": 8.0, "spread_bps": 5.0},
    "SUNPHARMA.NS": {"label": "Sun Pharma", "sector": "Pharma", "notional_cr": 8.0, "spread_bps": 5.5},
    "INR=X": {"label": "USD/INR Hedge (Long USD)", "sector": "FX", "notional_cr": 15.0, "spread_bps": 2.0},
}

BENCHMARK_TICKER = "^NSEI"

# Desk risk limits (INR Crore)
LIMITS = {
    "var_99_1d_amber_cr": 2.80,
    "var_99_1d_red_cr": 3.60,
    "cvar_99_1d_red_cr": 4.80,
    "lvar_99_red_cr": 4.50,
}

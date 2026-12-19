"""Daily Market & Liquidity Risk orchestrator (CLI + Excel + DuckDB + HTML)."""

from __future__ import annotations

import json

import duckdb
import pandas as pd

from src.backtest import (
    basel_traffic_light,
    christoffersen_independence_test,
    kupiec_pof_test,
    rolling_backtest,
)
from src.config import (
    EXCEL_PACK_PATH,
    FIGURES_DIR,
    HTML_REPORT_PATH,
    LIMITS,
    MC_SIMS,
    PORTFOLIO,
    PRICES_CSV,
    REPORTS_DIR,
    ROLLING_WINDOW,
    SQL_DIR,
    VOLUMES_CSV,
    WAREHOUSE_DB,
)
from src.fetch_data import fetch_market_data
from src.report_excel import build_excel_pack
from src.report_html import save_figures, write_html_report
from src.stress_test import run_stress_tests
from src.var_models import (
    component_var_table,
    historical_var_cvar,
    liquidity_adjusted_var,
    monte_carlo_var_cvar,
    parametric_var_cvar,
    portfolio_pnl,
)


def _limit_tag(value: float, red: float, amber: float | None = None) -> str:
    if value >= red:
        return "Red"
    if amber is not None and value >= amber:
        return "Amber"
    return "Green"


def run_daily() -> dict:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    if not PRICES_CSV.exists() or not VOLUMES_CSV.exists():
        prices, volumes, _ = fetch_market_data()
    else:
        prices = pd.read_csv(PRICES_CSV, index_col="date", parse_dates=True)
        volumes = pd.read_csv(VOLUMES_CSV, index_col="date", parse_dates=True)

    tickers = list(PORTFOLIO.keys())
    notionals = pd.Series({t: PORTFOLIO[t]["notional_cr"] for t in tickers})
    returns = prices[tickers].pct_change().dropna()
    pnl_all = portfolio_pnl(returns, notionals)

    # Latest 250-day estimation window
    recent_r = returns.tail(ROLLING_WINDOW)
    recent_pnl = pnl_all.tail(ROLLING_WINDOW).to_numpy(dtype=float)

    hs_var95, hs_cvar95 = historical_var_cvar(recent_pnl, alpha=0.95)
    hs_var99, hs_cvar99 = historical_var_cvar(recent_pnl, alpha=0.99)
    pm_var95, pm_cvar95 = parametric_var_cvar(recent_r, notionals, alpha=0.95)
    pm_var99, pm_cvar99 = parametric_var_cvar(recent_r, notionals, alpha=0.99)
    mc_var95, mc_cvar95 = monte_carlo_var_cvar(recent_r, notionals, alpha=0.95)
    mc_var99, mc_cvar99 = monte_carlo_var_cvar(recent_r, notionals, alpha=0.99)

    method_df = pd.DataFrame(
        [
            {"method": "Historical Sim", "var_95_cr": round(hs_var95, 4), "cvar_95_cr": round(hs_cvar95, 4), "var_99_cr": round(hs_var99, 4), "cvar_99_cr": round(hs_cvar99, 4)},
            {"method": "Parametric (VCV)", "var_95_cr": round(pm_var95, 4), "cvar_95_cr": round(pm_cvar95, 4), "var_99_cr": round(pm_var99, 4), "cvar_99_cr": round(pm_cvar99, 4)},
            {"method": "Monte Carlo", "var_95_cr": round(mc_var95, 4), "cvar_95_cr": round(mc_cvar95, 4), "var_99_cr": round(mc_var99, 4), "cvar_99_cr": round(mc_cvar99, 4)},
        ]
    )

    comp_df = component_var_table(recent_r, notionals, PORTFOLIO, alpha=0.99)
    liq_df, lvar_99 = liquidity_adjusted_var(prices, volumes, recent_r, notionals, PORTFOLIO, alpha=0.99)
    stress_df = run_stress_tests(returns, notionals, PORTFOLIO)

    # Rolling 250-day OOS backtest
    backtest_df = rolling_backtest(returns, notionals, window=ROLLING_WINDOW, alpha=0.99)
    n_oos = int(len(backtest_df))
    hist_b_full = int(backtest_df["hist_breach"].sum())
    param_b_full = int(backtest_df["param_breach"].sum())
    hist_b_250 = int(backtest_df["hist_breach"].tail(250).sum())
    param_b_250 = int(backtest_df["param_breach"].tail(250).sum())

    # Store in DuckDB warehouse & run analytical SQL checks
    con = duckdb.connect(str(WAREHOUSE_DB))
    con.register("bt_view", backtest_df)
    con.register("cv_view", comp_df)
    con.execute("CREATE OR REPLACE TABLE backtest_log AS SELECT * FROM bt_view")
    con.execute("CREATE OR REPLACE TABLE component_var AS SELECT * FROM cv_view")

    annual_bt_df = con.execute((SQL_DIR / "risk_checks.sql").read_text(encoding="utf-8")).fetchdf()
    sector_df = con.execute((SQL_DIR / "sector_concentration.sql").read_text(encoding="utf-8")).fetchdf()
    con.close()

    # Save CSV artifacts
    method_df.to_csv(REPORTS_DIR / "var_method_comparison.csv", index=False)
    comp_df.to_csv(REPORTS_DIR / "component_var.csv", index=False)
    sector_df.to_csv(REPORTS_DIR / "sector_concentration.csv", index=False)
    liq_df.to_csv(REPORTS_DIR / "liquidity_profile.csv", index=False)
    stress_df.to_csv(REPORTS_DIR / "stress_scenarios.csv", index=False)
    annual_bt_df.to_csv(REPORTS_DIR / "annual_backtest_summary.csv", index=False)
    backtest_df.to_csv(REPORTS_DIR / "backtest_log.csv", index=False)

    metrics = {
        "as_of_date": prices.index.max().strftime("%Y-%m-%d"),
        "history_start": prices.index.min().strftime("%Y-%m-%d"),
        "trading_days": int(len(prices)),
        "oos_backtest_days": n_oos,
        "rolling_window_days": ROLLING_WINDOW,
        "mc_sims": MC_SIMS,
        "gross_notional_cr": round(float(notionals.abs().sum()), 2),
        "hist_var_99_1d_cr": round(hs_var99, 4),
        "hist_cvar_99_1d_cr": round(hs_cvar99, 4),
        "param_var_99_1d_cr": round(pm_var99, 4),
        "param_cvar_99_1d_cr": round(pm_cvar99, 4),
        "mc_var_99_1d_cr": round(mc_var99, 4),
        "mc_cvar_99_1d_cr": round(mc_cvar99, 4),
        "lvar_99_cr": lvar_99,
        "var_limit_status": _limit_tag(hs_var99, LIMITS["var_99_1d_red_cr"], LIMITS["var_99_1d_amber_cr"]),
        "cvar_limit_status": _limit_tag(hs_cvar99, LIMITS["cvar_99_1d_red_cr"]),
        "lvar_limit_status": _limit_tag(lvar_99, LIMITS["lvar_99_red_cr"]),
        "last_250d_hist_breaches": hist_b_250,
        "last_250d_param_breaches": param_b_250,
        "basel_zone_hist_250d": basel_traffic_light(hist_b_250),
        "basel_zone_param_250d": basel_traffic_light(param_b_250),
        "kupiec_hist_full": kupiec_pof_test(n_oos, hist_b_full, alpha=0.99),
        "kupiec_param_full": kupiec_pof_test(n_oos, param_b_full, alpha=0.99),
        "christoffersen_hist": christoffersen_independence_test(backtest_df["hist_breach"].to_numpy()),
        "christoffersen_param": christoffersen_independence_test(backtest_df["param_breach"].to_numpy()),
    }
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    save_figures(FIGURES_DIR, backtest_df, method_df, comp_df, stress_df)
    build_excel_pack(
        EXCEL_PACK_PATH,
        metrics,
        method_df,
        comp_df,
        sector_df,
        liq_df,
        stress_df,
        annual_bt_df,
        backtest_df,
    )
    write_html_report(HTML_REPORT_PATH, metrics, method_df, stress_df, annual_bt_df)
    return metrics


if __name__ == "__main__":
    out = run_daily()
    print(json.dumps(out, indent=2))

"""Hypothetical macro shock scenarios and actual historical drawdown replays."""

from __future__ import annotations

import pandas as pd

from src.var_models import portfolio_pnl


def run_stress_tests(
    returns: pd.DataFrame, notionals: pd.Series, meta: dict[str, dict]
) -> pd.DataFrame:
    sectors = {t: meta[t]["sector"] for t in notionals.index}
    pnl = portfolio_pnl(returns, notionals)

    # 1. Hypothetical macro scenarios (1-day / event shocks)
    scenarios = [
        {
            "scenario": "Broad Equity Selloff (-10% Nifty / Beta Shock)",
            "type": "Hypothetical",
            "shocks": {
                "Banking": -0.115,
                "IT Services": -0.085,
                "Energy & Telecom": -0.095,
                "FMCG": -0.055,
                "Industrials": -0.110,
                "Pharma": -0.060,
                "FX": 0.025,  # flight-to-USD softens equity hit
            },
        },
        {
            "scenario": "RBI Rate Hike +200 bps (Banking & Industrials Hit)",
            "type": "Hypothetical",
            "shocks": {
                "Banking": -0.085,
                "IT Services": -0.045,
                "Energy & Telecom": -0.035,
                "FMCG": -0.020,
                "Industrials": -0.075,
                "Pharma": -0.015,
                "FX": -0.010,
            },
        },
        {
            "scenario": "INR Crash (+8% USD/INR, Global Risk-Off)",
            "type": "Hypothetical",
            "shocks": {
                "Banking": -0.065,
                "IT Services": 0.035,  # export tailwind
                "Energy & Telecom": -0.040,
                "FMCG": -0.025,
                "Industrials": -0.050,
                "Pharma": 0.025,
                "FX": 0.080,
            },
        },
        {
            "scenario": "Global Tech Reset (-12% IT, Moderate Contagion)",
            "type": "Hypothetical",
            "shocks": {
                "Banking": -0.035,
                "IT Services": -0.120,
                "Energy & Telecom": -0.030,
                "FMCG": -0.010,
                "Industrials": -0.030,
                "Pharma": -0.015,
                "FX": 0.015,
            },
        },
    ]

    total_notional = float(notionals.abs().sum())
    rows = []
    for sc in scenarios:
        loss_pnl = 0.0
        for t in notionals.index:
            shock = sc["shocks"].get(sectors[t], 0.0)
            loss_pnl += float(notionals[t]) * shock
        rows.append(
            {
                "scenario": sc["scenario"],
                "type": sc["type"],
                "window_end": "Shock",
                "pnl_impact_cr": round(loss_pnl, 2),
                "impact_pct_of_gross": round(100.0 * loss_pnl / total_notional, 2),
            }
        )

    # 2. Actual historical replays directly from fetched market history
    for horizon, label in [(1, "Worst Historical 1-Day"), (5, "Worst Historical 5-Day"), (10, "Worst Historical 10-Day")]:
        rolled = pnl.rolling(horizon).sum().dropna()
        worst_dt = rolled.idxmin()
        worst_val = float(rolled.loc[worst_dt])
        rows.append(
            {
                "scenario": label,
                "type": "Historical Replay",
                "window_end": worst_dt.strftime("%Y-%m-%d"),
                "pnl_impact_cr": round(worst_val, 2),
                "impact_pct_of_gross": round(100.0 * worst_val / total_notional, 2),
            }
        )

    return pd.DataFrame(rows).sort_values("pnl_impact_cr").reset_index(drop=True)

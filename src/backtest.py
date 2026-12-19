"""Regulatory VaR backtesting: Kupiec POF, Christoffersen CC, Basel Traffic Light."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import chi2

from src.config import ROLLING_WINDOW
from src.var_models import historical_var_cvar, parametric_var_cvar, portfolio_pnl


def kupiec_pof_test(n_obs: int, n_breaches: int, alpha: float = 0.99) -> dict[str, float | str | bool]:
    """Kupiec Proportion of Failures (unconditional coverage) likelihood-ratio test."""
    p = 1.0 - alpha
    x = int(n_breaches)
    n = int(n_obs)
    if n <= 0:
        raise ValueError("n_obs must be positive")
    phat = x / n

    if x == 0:
        lr = -2.0 * (n * math.log(1.0 - p))
    elif x == n:
        lr = -2.0 * (n * math.log(p))
    else:
        log_null = (n - x) * math.log(1.0 - p) + x * math.log(p)
        log_alt = (n - x) * math.log(1.0 - phat) + x * math.log(phat)
        lr = -2.0 * (log_null - log_alt)

    lr = max(0.0, float(lr))
    p_value = float(1.0 - chi2.cdf(lr, df=1))
    return {
        "n_obs": n,
        "breaches": x,
        "expected_breaches": round(n * p, 2),
        "breach_rate_pct": round(100.0 * phat, 3),
        "lr_pof": round(lr, 4),
        "p_value": round(p_value, 4),
        "reject_5pct": bool(p_value < 0.05),
    }


def christoffersen_independence_test(breaches: np.ndarray) -> dict[str, float | bool]:
    """Christoffersen LR test checking whether VaR exceptions cluster sequentially."""
    b = np.asarray(breaches, dtype=int)
    if len(b) < 2:
        return {"lr_ind": 0.0, "p_value": 1.0, "n00": 0, "n01": 0, "n10": 0, "n11": 0, "reject_5pct": False}

    prev, curr = b[:-1], b[1:]
    n00 = int(np.sum((prev == 0) & (curr == 0)))
    n01 = int(np.sum((prev == 0) & (curr == 1)))
    n10 = int(np.sum((prev == 1) & (curr == 0)))
    n11 = int(np.sum((prev == 1) & (curr == 1)))

    def _safe_term(k: int, prob: float) -> float:
        return 0.0 if k == 0 or prob <= 0.0 else k * math.log(prob)

    total = n00 + n01 + n10 + n11
    pi = (n01 + n11) / total if total > 0 else 0.0
    pi0 = n01 / (n00 + n01) if (n00 + n01) > 0 else 0.0
    pi1 = n11 / (n10 + n11) if (n10 + n11) > 0 else 0.0

    log_null = _safe_term(n00 + n10, 1.0 - pi) + _safe_term(n01 + n11, pi)
    log_alt = (
        _safe_term(n00, 1.0 - pi0)
        + _safe_term(n01, pi0)
        + _safe_term(n10, 1.0 - pi1)
        + _safe_term(n11, pi1)
    )
    lr_ind = max(0.0, float(-2.0 * (log_null - log_alt)))
    p_value = float(1.0 - chi2.cdf(lr_ind, df=1))
    return {
        "n00": n00,
        "n01": n01,
        "n10": n10,
        "n11": n11,
        "lr_ind": round(lr_ind, 4),
        "p_value": round(p_value, 4),
        "reject_5pct": bool(p_value < 0.05),
    }


def basel_traffic_light(breaches_in_250d: int) -> str:
    """Basel II/III traffic-light zone for 99% VaR over 250 trading days."""
    if breaches_in_250d <= 4:
        return "Green"
    if breaches_in_250d <= 9:
        return "Amber"
    return "Red"


def rolling_backtest(
    returns: pd.DataFrame,
    notionals: pd.Series,
    window: int = ROLLING_WINDOW,
    alpha: float = 0.99,
) -> pd.DataFrame:
    """Out-of-sample rolling 1-day VaR backtest (window t-W..t-1 predicts day t)."""
    pnl = portfolio_pnl(returns, notionals)
    rows = []
    for i in range(window, len(returns)):
        dt = returns.index[i]
        hist_r = returns.iloc[i - window : i]
        hist_pnl = pnl.iloc[i - window : i].to_numpy(dtype=float)

        hs_var, hs_cvar = historical_var_cvar(hist_pnl, alpha=alpha)
        pm_var, pm_cvar = parametric_var_cvar(hist_r, notionals, alpha=alpha)
        actual_pnl = float(pnl.iloc[i])

        rows.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "actual_pnl_cr": round(actual_pnl, 4),
                "hist_var_99_cr": round(hs_var, 4),
                "hist_cvar_99_cr": round(hs_cvar, 4),
                "param_var_99_cr": round(pm_var, 4),
                "param_cvar_99_cr": round(pm_cvar, 4),
                "hist_breach": int(actual_pnl < -hs_var),
                "param_breach": int(actual_pnl < -pm_var),
                "hist_excess_loss_cr": round(max(0.0, -actual_pnl - hs_var), 4),
                "param_excess_loss_cr": round(max(0.0, -actual_pnl - pm_var), 4),
            }
        )
    return pd.DataFrame(rows)

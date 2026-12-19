"""VaR, Expected Shortfall (CVaR), Component VaR, and Liquidity-Adjusted VaR models."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import norm

from src.config import ADV_PARTICIPATION_RATE, MC_SIMS, SEED


def portfolio_pnl(returns: pd.DataFrame, notionals: pd.Series) -> pd.Series:
    """Daily portfolio P&L in INR Crore from simple daily returns and notional weights."""
    aligned_r = returns[notionals.index]
    return aligned_r.mul(notionals, axis=1).sum(axis=1)


def historical_var_cvar(pnl: np.ndarray, alpha: float = 0.99) -> tuple[float, float]:
    """Return positive loss magnitudes (VaR, CVaR) from P&L distribution."""
    losses = -np.asarray(pnl, dtype=float)
    q = float(np.quantile(losses, alpha))
    tail = losses[losses >= q]
    cvar = float(np.mean(tail)) if len(tail) > 0 else q
    return max(0.0, q), max(0.0, cvar)


def parametric_var_cvar(
    returns: pd.DataFrame, notionals: pd.Series, alpha: float = 0.99
) -> tuple[float, float]:
    """Variance-covariance normal VaR and Expected Shortfall (zero-mean short horizon)."""
    r = returns[notionals.index].to_numpy(dtype=float)
    w = notionals.to_numpy(dtype=float)
    cov = np.cov(r, rowvar=False, ddof=1)
    sigma = float(np.sqrt(np.maximum(w @ cov @ w, 0.0)))
    z = float(norm.ppf(alpha))
    var = z * sigma
    cvar = sigma * float(norm.pdf(z) / (1.0 - alpha))
    return max(0.0, var), max(0.0, cvar)


def monte_carlo_var_cvar(
    returns: pd.DataFrame,
    notionals: pd.Series,
    alpha: float = 0.99,
    n_sims: int = MC_SIMS,
    seed: int = SEED,
) -> tuple[float, float]:
    """Correlated multivariate normal Monte Carlo VaR/CVaR via Cholesky decomposition."""
    r = returns[notionals.index].to_numpy(dtype=float)
    w = notionals.to_numpy(dtype=float)
    mu = np.zeros(r.shape[1])
    cov = np.cov(r, rowvar=False, ddof=1)
    # Tiny ridge guarantees positive-definiteness during flat periods
    cov = cov + np.eye(cov.shape[0]) * 1e-10
    chol = np.linalg.cholesky(cov)

    rng = np.random.default_rng(seed)
    z = rng.standard_normal((n_sims, r.shape[1]))
    sim_returns = mu + z @ chol.T
    sim_pnl = sim_returns @ w
    return historical_var_cvar(sim_pnl, alpha=alpha)


def component_var_table(
    returns: pd.DataFrame,
    notionals: pd.Series,
    meta: dict[str, dict],
    alpha: float = 0.99,
) -> pd.DataFrame:
    """Euler decomposition of parametric VaR into position-level component VaR."""
    tickers = list(notionals.index)
    r = returns[tickers].to_numpy(dtype=float)
    w = notionals.to_numpy(dtype=float)
    cov = np.cov(r, rowvar=False, ddof=1)
    port_var = float(np.sqrt(np.maximum(w @ cov @ w, 0.0)))
    z = float(norm.ppf(alpha))

    if port_var == 0.0:
        marg_var = np.zeros_like(w)
    else:
        marg_var = z * (cov @ w) / port_var

    comp_var = w * marg_var
    total_var = float(comp_var.sum())
    indiv_vols = np.sqrt(np.maximum(np.diag(cov), 0.0))

    rows = []
    for i, t in enumerate(tickers):
        stand_alone = float(z * indiv_vols[i] * abs(w[i]))
        rows.append(
            {
                "ticker": t,
                "label": meta[t]["label"],
                "sector": meta[t]["sector"],
                "notional_cr": round(float(w[i]), 2),
                "ann_vol_pct": round(float(indiv_vols[i] * math.sqrt(252) * 100.0), 2),
                "standalone_var_99_cr": round(stand_alone, 4),
                "marginal_var_99": round(float(marg_var[i]), 4),
                "component_var_99_cr": round(float(comp_var[i]), 4),
                "var_contribution_pct": round(
                    100.0 * float(comp_var[i]) / total_var if total_var > 0 else 0.0, 2
                ),
            }
        )
    return pd.DataFrame(rows).sort_values("component_var_99_cr", ascending=False).reset_index(drop=True)


def liquidity_adjusted_var(
    prices: pd.DataFrame,
    volumes: pd.DataFrame,
    returns: pd.DataFrame,
    notionals: pd.Series,
    meta: dict[str, dict],
    alpha: float = 0.99,
    participation_rate: float = ADV_PARTICIPATION_RATE,
) -> tuple[pd.DataFrame, float]:
    """Compute position liquidity horizon (days to exit) and portfolio LVaR.

    LVaR = VaR_1d * sqrt(weighted_liquidation_horizon) + 0.5 * sum(|notional| * spread).
    """
    base_var, _ = parametric_var_cvar(returns, notionals, alpha=alpha)
    rows = []
    weighted_horizon_num = 0.0
    spread_cost_cr = 0.0
    total_abs = float(notionals.abs().sum())

    for t in notionals.index:
        notional_cr = float(notionals[t])
        spread_bps = float(meta[t]["spread_bps"])
        spread_cost = 0.5 * abs(notional_cr) * (spread_bps / 10000.0)
        spread_cost_cr += spread_cost

        # FX spot hedge assumed deep liquid (1-day exit); equities use 20-day INR ADV
        if t.endswith(".NS"):
            adv_shares = float(volumes[t].tail(20).mean())
            last_px = float(prices[t].iloc[-1])
            adv_cr = (adv_shares * last_px) / 1e7
            max_daily_exit_cr = adv_cr * participation_rate
            days_to_exit = float(max(1.0, math.ceil(abs(notional_cr) / max(max_daily_exit_cr, 1e-6))))
        else:
            adv_cr = np.nan
            days_to_exit = 1.0

        weighted_horizon_num += abs(notional_cr) * days_to_exit
        rows.append(
            {
                "ticker": t,
                "label": meta[t]["label"],
                "notional_cr": round(notional_cr, 2),
                "adv_20d_cr": round(adv_cr, 2) if np.isfinite(adv_cr) else None,
                "spread_bps": spread_bps,
                "spread_cost_cr": round(spread_cost, 4),
                "days_to_liquidate": int(days_to_exit),
            }
        )

    eff_horizon = max(1.0, weighted_horizon_num / max(total_abs, 1e-9))
    portfolio_lvar = float(base_var * math.sqrt(eff_horizon) + spread_cost_cr)
    return pd.DataFrame(rows), round(portfolio_lvar, 4)

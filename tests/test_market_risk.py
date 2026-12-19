import numpy as np
import pandas as pd

from src.backtest import basel_traffic_light, christoffersen_independence_test, kupiec_pof_test
from src.var_models import (
    component_var_table,
    historical_var_cvar,
    liquidity_adjusted_var,
    monte_carlo_var_cvar,
    parametric_var_cvar,
)


def _synthetic_returns(n_days: int = 500, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cov = np.array([[0.0002, 0.0001], [0.0001, 0.0003]])
    data = rng.multivariate_normal([0.0, 0.0], cov, size=n_days)
    idx = pd.date_range("2024-01-01", periods=n_days, freq="B")
    return pd.DataFrame(data, index=idx, columns=["A.NS", "B.NS"])


def test_cvar_dominates_var_all_methods():
    ret = _synthetic_returns(600, seed=5)
    w = pd.Series({"A.NS": 50.0, "B.NS": 30.0})
    pnl = ret.mul(w, axis=1).sum(axis=1).to_numpy()

    hv, hc = historical_var_cvar(pnl, alpha=0.99)
    pv, pc = parametric_var_cvar(ret, w, alpha=0.99)
    mv, mc = monte_carlo_var_cvar(ret, w, alpha=0.99, n_sims=15000, seed=42)

    assert hc >= hv > 0
    assert pc >= pv > 0
    assert mc >= mv > 0
    # Monte Carlo should track Parametric VaR tightly under multivariate normal data
    assert abs(mv - pv) / pv < 0.08


def test_component_var_euler_sum():
    ret = _synthetic_returns(400, seed=9)
    w = pd.Series({"A.NS": 40.0, "B.NS": 25.0})
    meta = {
        "A.NS": {"label": "Stock A", "sector": "Tech", "spread_bps": 4.0},
        "B.NS": {"label": "Stock B", "sector": "Bank", "spread_bps": 3.0},
    }
    pv, _ = parametric_var_cvar(ret, w, alpha=0.99)
    comp = component_var_table(ret, w, meta, alpha=0.99)
    assert np.isclose(comp["component_var_99_cr"].sum(), pv, rtol=1e-3)
    assert np.isclose(comp["var_contribution_pct"].sum(), 100.0, atol=0.1)


def test_kupiec_and_basel_zones():
    ok = kupiec_pof_test(250, 2, alpha=0.99)
    assert not ok["reject_5pct"]

    bad = kupiec_pof_test(250, 11, alpha=0.99)
    assert bad["reject_5pct"]

    assert basel_traffic_light(0) == "Green"
    assert basel_traffic_light(4) == "Green"
    assert basel_traffic_light(5) == "Amber"
    assert basel_traffic_light(9) == "Amber"
    assert basel_traffic_light(10) == "Red"


def test_christoffersen_detects_clustering():
    clustered = np.array([0] * 100 + [1, 1, 1, 1, 1] + [0] * 100)
    res = christoffersen_independence_test(clustered)
    assert res["n11"] == 4
    assert res["reject_5pct"]


def test_lvar_exceeds_base_var():
    ret = _synthetic_returns(260, seed=3)
    prices = (1.0 + ret).cumprod() * 1000.0
    volumes = pd.DataFrame({"A.NS": 2_000_000.0, "B.NS": 50_000.0}, index=ret.index)
    w = pd.Series({"A.NS": 50.0, "B.NS": 30.0})
    meta = {
        "A.NS": {"label": "Stock A", "sector": "Tech", "spread_bps": 4.0},
        "B.NS": {"label": "Stock B", "sector": "Bank", "spread_bps": 10.0},
    }
    pv, _ = parametric_var_cvar(ret, w, alpha=0.99)
    _, lvar = liquidity_adjusted_var(prices, volumes, ret, w, meta, alpha=0.99)
    assert lvar > pv

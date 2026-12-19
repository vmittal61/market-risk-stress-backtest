"""Static matplotlib figures and self-contained HTML desk risk report (no Streamlit)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


plt.rcParams.update(
    {
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#cbd5e1",
        "axes.grid": True,
        "grid.color": "#e2e8f0",
        "grid.linewidth": 0.7,
        "font.size": 10,
    }
)


def save_figures(
    figures_dir: Path,
    backtest_df: pd.DataFrame,
    method_df: pd.DataFrame,
    comp_df: pd.DataFrame,
    stress_df: pd.DataFrame,
) -> None:
    figures_dir.mkdir(parents=True, exist_ok=True)

    # 1. Rolling 1-day P&L vs 99% Historical & Parametric VaR with breach markers
    dates = pd.to_datetime(backtest_df["date"])
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.plot(dates, backtest_df["actual_pnl_cr"], color="#64748b", linewidth=0.9, alpha=0.85, label="Daily P&L (INR Cr)")
    ax.plot(dates, -backtest_df["hist_var_99_cr"], color="#b91c1c", linewidth=1.6, label="-99% Historical VaR")
    ax.plot(dates, -backtest_df["param_var_99_cr"], color="#1d4ed8", linewidth=1.4, linestyle="--", label="-99% Parametric VaR")

    hb = backtest_df[backtest_df["hist_breach"] == 1]
    if not hb.empty:
        ax.scatter(pd.to_datetime(hb["date"]), hb["actual_pnl_cr"], color="#dc2626", s=34, zorder=5, label=f"Hist VaR Breaches ({len(hb)})")

    ax.axhline(0, color="#0f172a", linewidth=0.8)
    ax.set_title("Out-of-Sample Daily P&L vs. Rolling 250-Day 99% VaR")
    ax.set_ylabel("INR Crore")
    ax.legend(ncol=2, fontsize=8.5, loc="lower left")
    fig.tight_layout()
    fig.savefig(figures_dir / "var_backtest_pnl.png", dpi=150)
    plt.close(fig)

    # 2. VaR & CVaR methodology comparison (95% vs 99%)
    x = np.arange(len(method_df))
    w = 0.36
    fig, ax = plt.subplots(figsize=(8.6, 4.5))
    ax.bar(x - w / 2, method_df["var_99_cr"], w, color="#1e40af", label="99% 1d VaR")
    ax.bar(x + w / 2, method_df["cvar_99_cr"], w, color="#b91c1c", alpha=0.88, label="99% 1d CVaR (ES)")
    ax.set_xticks(x)
    ax.set_xticklabels(method_df["method"])
    ax.set_ylabel("Loss Magnitude (INR Crore)")
    ax.set_title("1-Day 99% VaR vs. Expected Shortfall (CVaR) by Method")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "var_method_comparison.png", dpi=150)
    plt.close(fig)

    # 3. Component VaR breakdown by position
    ordered = comp_df.sort_values("component_var_99_cr", ascending=True)
    colors = ["#0f766e" if v < 0 else "#1d4ed8" for v in ordered["component_var_99_cr"]]
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    ax.barh(ordered["label"], ordered["component_var_99_cr"], color=colors, alpha=0.9)
    ax.axvline(0, color="#0f172a", linewidth=0.8)
    ax.set_title("Position-Level Component VaR (99% 1d, INR Cr) — Negative = Hedge Benefit")
    ax.set_xlabel("Component VaR (INR Crore)")
    fig.tight_layout()
    fig.savefig(figures_dir / "component_var_breakdown.png", dpi=150)
    plt.close(fig)

    # 4. Stress scenario P&L impacts
    s_ord = stress_df.sort_values("pnl_impact_cr", ascending=True)
    bar_colors = ["#b91c1c" if t == "Hypothetical" else "#475569" for t in s_ord["type"]]
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    ax.barh(s_ord["scenario"], s_ord["pnl_impact_cr"], color=bar_colors, alpha=0.9)
    ax.set_title("Stress Test & Historical Replay P&L Impact (INR Crore)")
    ax.set_xlabel("Portfolio P&L Impact (INR Crore)")
    fig.tight_layout()
    fig.savefig(figures_dir / "stress_scenario_pnl.png", dpi=150)
    plt.close(fig)


def write_html_report(
    html_path: Path,
    metrics: dict,
    method_df: pd.DataFrame,
    stress_df: pd.DataFrame,
    annual_bt_df: pd.DataFrame,
) -> Path:
    badge_color = {"Green": "#15803d", "Amber": "#b45309", "Red": "#b91c1c"}
    zone = metrics["basel_zone_hist_250d"]
    zcolor = badge_color.get(zone, "#334155")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Daily Market Risk Sign-Off — {metrics['as_of_date']}</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, sans-serif; margin: 28px auto; max-width: 1020px; color: #0f172a; line-height: 1.45; }}
  h1 {{ margin-bottom: 4px; }}
  .sub {{ color: #475569; margin-bottom: 20px; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 22px; }}
  .card {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px 14px; background: #f8fafc; }}
  .k {{ font-size: 12px; color: #64748b; text-transform: uppercase; }}
  .v {{ font-size: 20px; font-weight: 700; margin-top: 4px; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; color: #fff; font-size: 12px; background: {zcolor}; }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0 24px; font-size: 13px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: right; }}
  th:first-child, td:first-child {{ text-align: left; }}
  th {{ background: #0f172a; color: #fff; }}
  img {{ max-width: 100%; border: 1px solid #e2e8f0; border-radius: 4px; margin: 8px 0 20px; }}
</style>
</head>
<body>
  <h1>Daily Market &amp; Liquidity Risk Report</h1>
  <div class="sub">As of <strong>{metrics['as_of_date']}</strong> | Gross Notional: <strong>INR {metrics['gross_notional_cr']:.2f} Cr</strong> | Basel 250d Zone: <span class="badge">{zone} ({metrics['last_250d_hist_breaches']} breaches)</span></div>

  <div class="grid">
    <div class="card"><div class="k">99% 1d Hist VaR</div><div class="v">₹{metrics['hist_var_99_1d_cr']:.2f} Cr</div></div>
    <div class="card"><div class="k">99% 1d Hist CVaR</div><div class="v">₹{metrics['hist_cvar_99_1d_cr']:.2f} Cr</div></div>
    <div class="card"><div class="k">Liquidity-Adj VaR</div><div class="v">₹{metrics['lvar_99_cr']:.2f} Cr</div></div>
    <div class="card"><div class="k">Kupiec POF p-val</div><div class="v">{metrics['kupiec_hist_full']['p_value']:.4f}</div></div>
  </div>

  <h2>VaR &amp; CVaR Methodology Comparison</h2>
  {method_df.to_html(index=False)}

  <h2>Stress Tests &amp; Historical Replays</h2>
  {stress_df.to_html(index=False)}

  <h2>Annual Backtest Exceptions (DuckDB SQL)</h2>
  {annual_bt_df.to_html(index=False)}

  <h2>Charts</h2>
  <img src="figures/var_backtest_pnl.png" alt="VaR Backtest">
  <img src="figures/var_method_comparison.png" alt="VaR Method Comparison">
  <img src="figures/component_var_breakdown.png" alt="Component VaR">
  <img src="figures/stress_scenario_pnl.png" alt="Stress Scenarios">
</body>
</html>
"""
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding="utf-8")
    return html_path

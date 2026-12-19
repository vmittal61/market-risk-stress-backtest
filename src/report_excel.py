"""Formatted multi-sheet Excel Market Risk Pack builder (openpyxl)."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd


HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
TITLE_FONT = Font(color="0F172A", bold=True, size=14)
GREEN_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
AMBER_FILL = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
RED_FILL = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")


def _auto_fit(ws) -> None:
    for col_idx in range(1, ws.max_column + 1):
        letter = get_column_letter(col_idx)
        max_len = 10
        for row in ws.iter_rows(min_col=col_idx, max_col=col_idx, values_only=True):
            val = row[0]
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[letter].width = min(max_len + 3, 46)


def _write_df(ws, df: pd.DataFrame, start_row: int = 1) -> None:
    for c_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=start_row, column=c_idx, value=col_name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    for r_idx, row_vals in enumerate(df.itertuples(index=False), start=start_row + 1):
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            if isinstance(val, str) and val in {"Green", "Amber", "Red"}:
                cell.fill = GREEN_FILL if val == "Green" else (AMBER_FILL if val == "Amber" else RED_FILL)
                cell.font = Font(bold=True)
    ws.freeze_panes = f"A{start_row + 1}"
    _auto_fit(ws)


def build_excel_pack(
    output_path: Path,
    metrics: dict,
    method_df: pd.DataFrame,
    comp_df: pd.DataFrame,
    sector_df: pd.DataFrame,
    liq_df: pd.DataFrame,
    stress_df: pd.DataFrame,
    annual_bt_df: pd.DataFrame,
    backtest_df: pd.DataFrame,
) -> Path:
    wb = Workbook()

    # Sheet 1: Executive Summary
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "Daily Market & Liquidity Risk Control Pack"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"As of: {metrics['as_of_date']}  |  Gross Notional: INR {metrics['gross_notional_cr']:.2f} Cr  |  Window: {metrics['rolling_window_days']}d"

    summary_rows = [
        ("Metric", "Value", "Status / Notes"),
        ("1-Day 99% Historical VaR (INR Cr)", metrics["hist_var_99_1d_cr"], metrics["var_limit_status"]),
        ("1-Day 99% Parametric VaR (INR Cr)", metrics["param_var_99_1d_cr"], ""),
        ("1-Day 99% Monte Carlo VaR (INR Cr)", metrics["mc_var_99_1d_cr"], f"{metrics['mc_sims']:,} sims"),
        ("1-Day 99% Historical CVaR / ES (INR Cr)", metrics["hist_cvar_99_1d_cr"], metrics["cvar_limit_status"]),
        ("Liquidity-Adjusted 99% VaR (INR Cr)", metrics["lvar_99_cr"], metrics["lvar_limit_status"]),
        ("Last 250d Historical Breaches", metrics["last_250d_hist_breaches"], metrics["basel_zone_hist_250d"]),
        ("Last 250d Parametric Breaches", metrics["last_250d_param_breaches"], metrics["basel_zone_param_250d"]),
        ("Kupiec POF p-value (Hist, Full OOS)", metrics["kupiec_hist_full"]["p_value"], "Pass" if not metrics["kupiec_hist_full"]["reject_5pct"] else "Review"),
        ("Kupiec POF p-value (Param, Full OOS)", metrics["kupiec_param_full"]["p_value"], "Pass" if not metrics["kupiec_param_full"]["reject_5pct"] else "Review"),
        ("Christoffersen Indep. p-value (Hist)", metrics["christoffersen_hist"]["p_value"], "Pass" if not metrics["christoffersen_hist"]["reject_5pct"] else "Clustered"),
    ]
    for r_idx, tup in enumerate(summary_rows, start=4):
        for c_idx, val in enumerate(tup, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            if r_idx == 4:
                cell.fill = HEADER_FILL
                cell.font = HEADER_FONT
            elif c_idx == 3 and isinstance(val, str):
                if val in {"Green", "Pass"}:
                    cell.fill = GREEN_FILL
                elif val in {"Amber"}:
                    cell.fill = AMBER_FILL
                elif val in {"Red", "Review", "Clustered"}:
                    cell.fill = RED_FILL

    ws.cell(row=17, column=1, value="VaR & CVaR Methodology Comparison").font = Font(bold=True, size=11)
    _write_df(ws, method_df, start_row=18)

    # Sheet 2: Component VaR & Sector Breakdown
    ws_comp = wb.create_sheet("Positions_ComponentVaR")
    _write_df(ws_comp, comp_df, start_row=1)
    total_row = len(comp_df) + 2
    ws_comp.cell(row=total_row, column=1, value="TOTAL").font = Font(bold=True)
    ws_comp.cell(row=total_row, column=4, value=f"=SUM(D2:D{total_row - 1})").font = Font(bold=True)
    ws_comp.cell(row=total_row, column=8, value=f"=SUM(H2:H{total_row - 1})").font = Font(bold=True)
    ws_comp.cell(row=total_row, column=9, value=f"=SUM(I2:I{total_row - 1})").font = Font(bold=True)

    ws_sec = wb.create_sheet("Sector_Concentration")
    _write_df(ws_sec, sector_df, start_row=1)

    # Sheet 3: Liquidity Risk
    ws_liq = wb.create_sheet("Liquidity_LVaR")
    _write_df(ws_liq, liq_df, start_row=1)

    # Sheet 4: Stress Testing
    ws_str = wb.create_sheet("Stress_Scenarios")
    _write_df(ws_str, stress_df, start_row=1)

    # Sheet 5: Annual Backtest Summary & Breach Log
    ws_abt = wb.create_sheet("Backtest_Summary")
    _write_df(ws_abt, annual_bt_df, start_row=1)

    ws_breach = wb.create_sheet("Exceptions_Log")
    breaches_only = backtest_df[(backtest_df["hist_breach"] == 1) | (backtest_df["param_breach"] == 1)].copy()
    _write_df(ws_breach, breaches_only, start_row=1)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path

from datetime import datetime
from io import BytesIO
import os
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader


def generate_pdf_bytes(
    ticker: str,
    current_price: float,
    intrinsic_val: float,
    cost_of_capital: float,
    chart_buffer: BytesIO,
    currency: str = "USD",
) -> bytes:
    """Generates the executive PDF tear-sheet 100% in memory (zero disk I/O)."""
    if currency not in ("USD", "INR"):
        raise ValueError("Unsupported report currency")
    prefix = "$" if currency == "USD" else "INR "
    pdf_buffer = BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=letter)
    width, height = letter

    graphite = colors.HexColor("#16161A")
    amber = colors.HexColor("#F59E0B")
    silver = colors.HexColor("#9CA3AF")
    dark_text = colors.HexColor("#111827")
    card_bg = colors.HexColor("#F9FAFB")
    border_gray = colors.HexColor("#E5E7EB")

    spread_pct = ((intrinsic_val - current_price) / current_price) * 100 if current_price else 0.0
    is_undervalued = intrinsic_val > current_price
    verdict = "UNDERVALUED" if is_undervalued else "OVERVALUED"
    verdict_color = colors.HexColor("#10B981") if is_undervalued else colors.HexColor("#EF4444")

    # 1. Header Banner
    c.setFillColor(graphite)
    c.rect(0, height - 85, width, 85, stroke=0, fill=1)
    c.setStrokeColor(amber)
    c.setLineWidth(3)
    c.line(0, height - 85, width, height - 85)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(45, height - 42, "FINENGINE")
    c.setFillColor(amber)
    c.setFont("Helvetica", 18)
    c.drawString(152, height - 42, "|  EXECUTIVE VALUATION TEAR-SHEET")

    c.setFillColor(silver)
    c.setFont("Helvetica", 9)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M UTC")
    c.drawString(45, height - 64, f"Institutional Quantitative Valuation Engine  •  Generated: {timestamp}")

    # 2. Target Equity & Verdict Pill
    c.setFillColor(dark_text)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(45, height - 122, f"Target Equity: {ticker.upper()}")

    c.setFillColor(verdict_color)
    c.roundRect(width - 175, height - 130, 130, 24, 6, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(width - 110, height - 122, f"{verdict} ({spread_pct:+.1f}%)")

    # 3. Four-Column Monospace KPI Grid
    kpis = [
        ("MARKET PRICE", f"{prefix}{current_price:.2f}"),
        ("INTRINSIC VALUE", f"{prefix}{intrinsic_val:.2f}"),
        ("DISCOUNT RATE", f"{cost_of_capital * 100:.2f}%"),
        ("IMPLIED SPREAD", f"{spread_pct:+.1f}%"),
    ]
    box_width, box_height, gap, start_x, y_pos = 122, 62, 11, 45, height - 210

    for i, (label, val) in enumerate(kpis):
        bx = start_x + i * (box_width + gap)
        c.setFillColor(card_bg)
        c.setStrokeColor(border_gray)
        c.setLineWidth(1)
        c.roundRect(bx, y_pos, box_width, box_height, 6, stroke=1, fill=1)

        c.setStrokeColor(amber)
        c.setLineWidth(2.5)
        c.line(bx + 2, y_pos + box_height, bx + box_width - 2, y_pos + box_height)

        c.setFillColor(colors.HexColor("#6B7280"))
        c.setFont("Helvetica-Bold", 8)
        c.drawString(bx + 12, y_pos + 40, label)

        c.setFillColor(dark_text)
        c.setFont("Courier-Bold", 14)
        c.drawString(bx + 12, y_pos + 16, val)

    # 4. In-Memory Chart Rendering
    c.setFillColor(dark_text)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(45, height - 250, "Historical Revenue & Free Cash Flow Trajectory")
    c.setStrokeColor(border_gray)
    c.setLineWidth(1)
    c.line(45, height - 258, width - 45, height - 258)

    chart_buffer.seek(0)
    c.drawImage(
        ImageReader(chart_buffer),
        45,
        height - 545,
        width=width - 90,
        height=265,
        preserveAspectRatio=True,
        anchor="c",
    )

    # 5. Governance Footer
    c.setStrokeColor(amber)
    c.setLineWidth(1.5)
    c.line(45, 78, width - 45, 78)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(45, 62, "METHODOLOGY & GOVERNANCE DISCLOSURE")
    c.setFont("Helvetica", 7.5)
    c.drawString(45, 48, "DCF discounts FCFF at WACC (minimum terminal growth + 1%). DDM discounts dividends at cost of equity.")
    c.drawString(45, 36, "For institutional research and informational purposes only. Does not constitute investment advice or a solicitation to trade.")

    c.save()
    return pdf_buffer.getvalue()

def generate_pdf_report(
    ticker: str,
    current_price: float,
    intrinsic_val: float,
    cost_of_capital: float,
    chart_file: str,
) -> str:
    """Generates an executive Private Wealth Gold PDF valuation tear-sheet."""
    print(f"\n[+] Stitching the final PDF Tear-Sheet for {ticker}...")
    pdf_path = f"{ticker}_Valuation_Report.pdf"
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter

    # Brand Palette
    graphite = colors.HexColor("#16161A")
    amber = colors.HexColor("#F59E0B")
    silver = colors.HexColor("#9CA3AF")
    dark_text = colors.HexColor("#111827")
    card_bg = colors.HexColor("#F9FAFB")
    border_gray = colors.HexColor("#E5E7EB")

    spread_pct = ((intrinsic_val - current_price) / current_price) * 100 if current_price else 0.0
    is_undervalued = intrinsic_val > current_price
    verdict = "UNDERVALUED" if is_undervalued else "OVERVALUED"
    verdict_color = colors.HexColor("#10B981") if is_undervalued else colors.HexColor("#EF4444")

    # 1. Top Executive Graphite Header Banner
    c.setFillColor(graphite)
    c.rect(0, height - 85, width, 85, stroke=0, fill=1)
    c.setStrokeColor(amber)
    c.setLineWidth(3)
    c.line(0, height - 85, width, height - 85)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(45, height - 42, "FINENGINE")
    c.setFillColor(amber)
    c.setFont("Helvetica", 18)
    c.drawString(152, height - 42, "|  EXECUTIVE VALUATION TEAR-SHEET")

    c.setFillColor(silver)
    c.setFont("Helvetica", 9)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M UTC")
    c.drawString(45, height - 64, f"Institutional Quantitative Valuation Engine  •  Generated: {timestamp}")

    # 2. Target Asset & Verdict Sub-Header
    c.setFillColor(dark_text)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(45, height - 122, f"Target Equity: {ticker.upper()}")

    # Verdict Pill Badge
    c.setFillColor(verdict_color)
    c.roundRect(width - 175, height - 130, 130, 24, 6, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(width - 110, height - 122, f"{verdict} ({spread_pct:+.1f}%)")

    # 3. Four-Column Monospace KPI Grid
    kpis = [
        ("MARKET PRICE", f"${current_price:.2f}"),
        ("INTRINSIC VALUE", f"${intrinsic_val:.2f}"),
        ("DISCOUNT RATE", f"{cost_of_capital * 100:.2f}%"),
        ("IMPLIED SPREAD", f"{spread_pct:+.1f}%"),
    ]
    box_width = 122
    box_height = 62
    gap = 11
    start_x = 45
    y_pos = height - 210

    for i, (label, val) in enumerate(kpis):
        bx = start_x + i * (box_width + gap)
        c.setFillColor(card_bg)
        c.setStrokeColor(border_gray)
        c.setLineWidth(1)
        c.roundRect(bx, y_pos, box_width, box_height, 6, stroke=1, fill=1)

        c.setStrokeColor(amber)
        c.setLineWidth(2.5)
        c.line(bx + 2, y_pos + box_height, bx + box_width - 2, y_pos + box_height)

        c.setFillColor(colors.HexColor("#6B7280"))
        c.setFont("Helvetica-Bold", 8)
        c.drawString(bx + 12, y_pos + 40, label)

        c.setFillColor(dark_text)
        c.setFont("Courier-Bold", 14)
        c.drawString(bx + 12, y_pos + 16, val)

    # 4. Historical Cash Performance Chart Section
    c.setFillColor(dark_text)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(45, height - 250, "Historical Revenue & Free Cash Flow Trajectory")
    c.setStrokeColor(border_gray)
    c.setLineWidth(1)
    c.line(45, height - 258, width - 45, height - 258)

    if os.path.exists(chart_file):
        c.drawImage(
            chart_file,
            45,
            height - 545,
            width=width - 90,
            height=265,
            preserveAspectRatio=True,
            anchor="c",
        )

    # 5. Institutional Methodology & Footer Disclosure
    c.setStrokeColor(amber)
    c.setLineWidth(1.5)
    c.line(45, 78, width - 45, 78)

    c.setFillColor(colors.HexColor("#4B5563"))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(45, 62, "METHODOLOGY & GOVERNANCE DISCLOSURE")
    c.setFont("Helvetica", 7.5)
    c.drawString(
        45,
        48,
        "DCF discounts FCFF at WACC (minimum terminal growth + 1%). DDM discounts dividends at cost of equity.",
    )
    c.drawString(
        45,
        36,
        "For institutional research and informational purposes only. Does not constitute investment advice or a solicitation to trade.",
    )

    c.save()
    print(f"[+] Tear-Sheet generated successfully: {pdf_path}")
    return pdf_path


def _apply_sheet_banner(ws, title: str, subtitle: str, max_col: int = 6):
    """Renders an institutional dark graphite banner across rows 1-2 of a worksheet."""
    banner_fill = PatternFill(start_color="16161A", end_color="16161A", fill_type="solid")
    amber_border = Border(bottom=Side(style="medium", color="F59E0B"))

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)

    title_cell = ws.cell(row=1, column=1, value=title)
    title_cell.font = Font(name="Calibri", size=13, bold=True, color="F9FAFB")
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)

    sub_cell = ws.cell(row=2, column=1, value=subtitle)
    sub_cell.font = Font(name="Calibri", size=9, italic=True, color="F59E0B")
    sub_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)

    for r in (1, 2):
        for col_idx in range(1, max_col + 1):
            c = ws.cell(row=r, column=col_idx)
            c.fill = banner_fill
            if r == 2:
                c.border = amber_border

    ws.row_dimensions[1].height = 24
    ws.row_dimensions[2].height = 18
    ws.row_dimensions[3].height = 10


def _auto_fit_columns(ws, start_row: int = 4, min_width: int = 15, max_width: int = 38):
    """Auto-adjusts column widths based on formatted content length to prevent ### or clipping."""
    for col_idx in range(1, ws.max_column + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 0
        for row_idx in range(start_row, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is None:
                continue
            val_str = str(val)
            if val_str.startswith("="):
                val_str = "UNDERVALUED (BUY)"
            elif isinstance(val, float):
                val_str = f"${val:,.2f}B"
            max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = max(min(max_len + 6, max_width), min_width)


def generate_excel_workbook(
    ticker: str,
    model_route: str,
    current_price: float,
    intrinsic_val: float,
    cost_of_capital: float,
    sensitivity_df: pd.DataFrame,
    comps_df: pd.DataFrame,
    clean_data: pd.DataFrame,
    currency: str = "USD",
) -> bytes:
    """Builds a fully formatted, formula-driven 4-sheet institutional Excel model in memory."""
    if currency not in ("USD", "INR"):
        raise ValueError("Unsupported report currency")
    indian = currency == "INR"
    unit = "INR crore" if indian else "USD billions"
    per_share = "INR" if indian else "$"
    money_format = '"INR "#,##0.00' if indian else "$#,##0.00"
    output = BytesIO()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M UTC")
    model_label = "3-Stage DCF Model" if model_route == "DCF" else "Multi-Stage Dividend Discount (DDM)"

    # Shared OpenPyXL Styles
    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    zebra_fill = PatternFill(start_color="F9FAFB", end_color="F9FAFB", fill_type="solid")
    amber_highlight = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    median_fill = PatternFill(start_color="E5E7EB", end_color="E5E7EB", fill_type="solid")

    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=10, bold=True, color="111827")
    regular_font = Font(name="Calibri", size=10, bold=False, color="111827")
    muted_font = Font(name="Calibri", size=9, italic=True, color="4B5563")

    thin_side = Side(style="thin", color="D1D5DB")
    med_top = Side(style="medium", color="111827")
    double_bottom = Side(style="double", color="111827")

    grid_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    total_border = Border(top=med_top, bottom=double_bottom, left=thin_side, right=thin_side)
    header_border = Border(
        left=thin_side,
        right=thin_side,
        top=thin_side,
        bottom=Side(style="medium", color="F59E0B"),
    )

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        wb = writer.book

        # =====================================================================
        # TAB 1: EXECUTIVE SUMMARY (Formula-Driven)
        # =====================================================================
        ws_exec = wb.create_sheet(title="Executive Summary")
        _apply_sheet_banner(
            ws_exec,
            f"FINENGINE  |  EXECUTIVE VALUATION MODEL ({ticker.upper()})",
            f"Institutional Valuation Summary  •  Generated {timestamp}",
            max_col=3,
        )

        headers_exec = ["Valuation Parameter", "Model Output", "Methodology & Audit Notes"]
        for c_idx, h_text in enumerate(headers_exec, start=1):
            cell = ws_exec.cell(row=4, column=c_idx, value=h_text)
            cell.fill = header_fill
            cell.font = header_font
            cell.border = header_border
            cell.alignment = Alignment(horizontal="left" if c_idx != 2 else "right", vertical="center")
        ws_exec.row_dimensions[4].height = 22

        rows_exec = [
            ("Target Equity Ticker", ticker.upper(), "Exchange-Traded Primary Security", "@"),
            ("Active Valuation Engine", model_label, "Automated Guardrail Routing", "@"),
            (f"Current Market Price ({per_share})", float(current_price), "Real-Time Market Quote", money_format),
            (f"Base Intrinsic Value ({per_share})", float(intrinsic_val), "Present Value of Discounted Cash Flows", money_format),
            ("Discount Rate (WACC / Ke)", float(cost_of_capital), "DCF: applied WACC (floor = terminal growth + 1%). DDM: cost of equity.", "0.00%"),
            ("Implied Intrinsic Spread (%)", "=(B8-B7)/B7", "Live Formula: (Intrinsic - Market) / Market", "+0.00%;-0.00%;0.00%"),
            ("Institutional Verdict", '=IF(B8>B7,"UNDERVALUED (BUY)","OVERVALUED (SELL)")', "Dynamic Valuation Signal", "@"),
        ]

        for offset, (metric, val, note, num_fmt) in enumerate(rows_exec):
            r_idx = 5 + offset
            ws_exec.row_dimensions[r_idx].height = 20
            c1 = ws_exec.cell(row=r_idx, column=1, value=metric)
            c2 = ws_exec.cell(row=r_idx, column=2, value=val)
            c3 = ws_exec.cell(row=r_idx, column=3, value=note)

            is_summary_row = offset >= 5
            row_fill = amber_highlight if is_summary_row else (zebra_fill if offset % 2 == 1 else None)

            for c_idx, cell in enumerate((c1, c2, c3), start=1):
                cell.border = total_border if offset == 6 else grid_border
                if row_fill:
                    cell.fill = row_fill
                if c_idx == 1:
                    cell.font = bold_font
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                elif c_idx == 2:
                    cell.font = bold_font if is_summary_row else regular_font
                    cell.number_format = num_fmt
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    cell.font = muted_font
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        _auto_fit_columns(ws_exec, start_row=4, min_width=24, max_width=44)

        # =====================================================================
        # TAB 2: SENSITIVITY MATRIX (2D Formatted Grid with Base-Case Highlight)
        # =====================================================================
        ws_sens = wb.create_sheet(title="Sensitivity Matrix")
        if sensitivity_df is not None and not sensitivity_df.empty:
            max_c_sens = len(sensitivity_df.columns) + 1
            _apply_sheet_banner(
                ws_sens,
                f"{ticker.upper()}  |  2D VALUATION SENSITIVITY MATRIX ({per_share} / SHARE)",
                "Implied Intrinsic Share Price Across Discount Rate (Rows) vs. Growth Rate (Columns)",
                max_col=max(max_c_sens, 6),
            )

            corner = ws_sens.cell(row=4, column=1, value="WACC \\ Terminal g")
            corner.fill = header_fill
            corner.font = header_font
            corner.border = header_border
            corner.alignment = Alignment(horizontal="center", vertical="center")

            for c_offset, col_name in enumerate(sensitivity_df.columns, start=2):
                hc = ws_sens.cell(row=4, column=c_offset, value=str(col_name))
                hc.fill = header_fill
                hc.font = header_font
                hc.border = header_border
                hc.alignment = Alignment(horizontal="right", vertical="center")
            ws_sens.row_dimensions[4].height = 22

            mid_r = len(sensitivity_df.index) // 2
            mid_c = len(sensitivity_df.columns) // 2

            for r_offset, (idx_label, row_series) in enumerate(sensitivity_df.iterrows()):
                r_idx = 5 + r_offset
                ws_sens.row_dimensions[r_idx].height = 20

                idx_cell = ws_sens.cell(row=r_idx, column=1, value=str(idx_label))
                idx_cell.font = bold_font
                idx_cell.fill = median_fill
                idx_cell.border = grid_border
                idx_cell.alignment = Alignment(horizontal="left", vertical="center")

                for c_offset, val in enumerate(row_series):
                    c_idx = 2 + c_offset
                    v_cell = ws_sens.cell(row=r_idx, column=c_idx)
                    if pd.notna(val) and isinstance(val, (int, float, np.number)):
                        v_cell.value = float(val)
                        v_cell.number_format = money_format
                    else:
                        v_cell.value = "N/A"
                    v_cell.border = grid_border
                    v_cell.alignment = Alignment(horizontal="right", vertical="center")

                    if r_offset == mid_r and c_offset == mid_c:
                        v_cell.fill = amber_highlight
                        v_cell.font = bold_font
                    else:
                        v_cell.font = regular_font
                        if r_offset % 2 == 1:
                            v_cell.fill = zebra_fill

            _auto_fit_columns(ws_sens, start_row=4, min_width=16, max_width=28)

        # =====================================================================
        # TAB 3: PEER COMPARABLES (Formatted Multiples & Highlighted Median)
        # =====================================================================
        ws_comps = wb.create_sheet(title="Peer Comparables")
        if comps_df is not None and not comps_df.empty:
            max_c_comps = len(comps_df.columns)
            _apply_sheet_banner(
                ws_comps,
                f"{ticker.upper()}  |  SECTOR PEER COMPARABLES & MULTIPLES BENCHMARK",
                "Relative Valuation Multiples (Trailing P/E, Forward P/E, EV/EBITDA, Price/FCF)",
                max_col=max(max_c_comps, 7),
            )

            for c_idx, col_name in enumerate(comps_df.columns, start=1):
                hc = ws_comps.cell(row=4, column=c_idx, value=str(col_name))
                hc.fill = header_fill
                hc.font = header_font
                hc.border = header_border
                hc.alignment = Alignment(
                    horizontal="left" if col_name in ("Ticker", "Company") else "right",
                    vertical="center",
                )
            ws_comps.row_dimensions[4].height = 22

            for r_offset, (_, row_series) in enumerate(comps_df.iterrows()):
                r_idx = 5 + r_offset
                ws_comps.row_dimensions[r_idx].height = 20
                tkr_val = str(row_series.get("Ticker", ""))
                is_median = "MEDIAN" in tkr_val.upper()
                is_target = r_offset == 0

                for c_idx, col_name in enumerate(comps_df.columns, start=1):
                    val = row_series[col_name]
                    cell = ws_comps.cell(row=r_idx, column=c_idx)
                    cell.border = total_border if is_median else grid_border

                    if is_median:
                        cell.fill = amber_highlight
                        cell.font = bold_font
                    elif is_target:
                        cell.fill = median_fill
                        cell.font = bold_font
                    else:
                        cell.font = regular_font
                        if r_offset % 2 == 1:
                            cell.fill = zebra_fill

                    if col_name in ("Ticker", "Company"):
                        cell.value = str(val) if pd.notna(val) else "—"
                        cell.alignment = Alignment(horizontal="left", vertical="center")
                    elif col_name == "Price":
                        if pd.notna(val) and isinstance(val, (int, float, np.number)):
                            cell.value = float(val)
                            cell.number_format = money_format
                            cell.alignment = Alignment(horizontal="right", vertical="center")
                        else:
                            cell.value = "—"
                            cell.alignment = Alignment(horizontal="center", vertical="center")
                    else:
                        if pd.notna(val) and isinstance(val, (int, float, np.number)):
                            cell.value = float(val)
                            cell.number_format = '0.0"x"'
                            cell.alignment = Alignment(horizontal="right", vertical="center")
                        else:
                            cell.value = "—"
                            cell.alignment = Alignment(horizontal="center", vertical="center")

            _auto_fit_columns(ws_comps, start_row=4, min_width=16, max_width=34)

        # =====================================================================
        # TAB 4: HISTORICAL FINANCIALS (Scaled to $ Billions + Live Margins)
        # =====================================================================
        ws_hist = wb.create_sheet(title="Historical Financials")
        if clean_data is not None and not clean_data.empty:
            hist_cols = list(clean_data.columns)
            has_margins = "Revenue" in hist_cols and "Free Cash Flow" in hist_cols and "Net Income" in hist_cols
            total_cols = 1 + len(hist_cols) + (2 if has_margins else 0)

            _apply_sheet_banner(
                ws_hist,
                f"{ticker.upper()}  |  HISTORICAL FINANCIAL STATEMENT LEDGER ({unit.upper()})",
                f"Normalized Annual Cash Flows & Operating Profitability Margins (Values in {unit})",
                max_col=max(total_cols, 7),
            )

            headers_hist = ["Fiscal Period"] + [f"{c} (INR crore)" if indian else f"{c} ($B)" for c in hist_cols]
            if has_margins:
                headers_hist += ["Net Margin (%)", "FCF Margin (%)"]

            for c_idx, h_text in enumerate(headers_hist, start=1):
                hc = ws_hist.cell(row=4, column=c_idx, value=h_text)
                hc.fill = header_fill
                hc.font = header_font
                hc.border = header_border
                hc.alignment = Alignment(horizontal="left" if c_idx == 1 else "right", vertical="center")
            ws_hist.row_dimensions[4].height = 22

            rev_col_letter = get_column_letter(hist_cols.index("Revenue") + 2) if "Revenue" in hist_cols else None
            ni_col_letter = get_column_letter(hist_cols.index("Net Income") + 2) if "Net Income" in hist_cols else None
            fcf_col_letter = get_column_letter(hist_cols.index("Free Cash Flow") + 2) if "Free Cash Flow" in hist_cols else None

            for r_offset, (dt_idx, row_series) in enumerate(clean_data.iterrows()):
                r_idx = 5 + r_offset
                ws_hist.row_dimensions[r_idx].height = 20
                row_fill = zebra_fill if r_offset % 2 == 1 else None

                clean_date = str(dt_idx).split(" ")[0]
                d_cell = ws_hist.cell(row=r_idx, column=1, value=clean_date)
                d_cell.font = bold_font
                d_cell.border = grid_border
                d_cell.alignment = Alignment(horizontal="left", vertical="center")
                if row_fill:
                    d_cell.fill = row_fill

                for c_offset, col_name in enumerate(hist_cols):
                    c_idx = 2 + c_offset
                    raw_val = row_series[col_name]
                    v_cell = ws_hist.cell(row=r_idx, column=c_idx)
                    v_cell.border = grid_border
                    v_cell.font = regular_font
                    v_cell.alignment = Alignment(horizontal="right", vertical="center")
                    if row_fill:
                        v_cell.fill = row_fill

                    if pd.notna(raw_val) and isinstance(raw_val, (int, float, np.number)):
                        scaled_val = float(raw_val) / (1e7 if indian else 1e9)
                        v_cell.value = scaled_val
                        v_cell.number_format = '#,##0.00" cr"' if indian else '$#,##0.00"B"'
                    else:
                        v_cell.value = "—"
                        v_cell.alignment = Alignment(horizontal="center", vertical="center")

                # Append Live Excel Formula Columns for Net Margin & FCF Margin
                if has_margins and rev_col_letter and ni_col_letter and fcf_col_letter:
                    nm_col = 2 + len(hist_cols)
                    fcfm_col = nm_col + 1

                    nm_cell = ws_hist.cell(
                        row=r_idx,
                        column=nm_col,
                        value=f'=IF(AND(ISNUMBER({rev_col_letter}{r_idx}),ISNUMBER({ni_col_letter}{r_idx}),{rev_col_letter}{r_idx}>0),{ni_col_letter}{r_idx}/{rev_col_letter}{r_idx},"—")',
                    )
                    fcfm_cell = ws_hist.cell(
                        row=r_idx,
                        column=fcfm_col,
                        value=f'=IF(AND(ISNUMBER({rev_col_letter}{r_idx}),ISNUMBER({fcf_col_letter}{r_idx}),{rev_col_letter}{r_idx}>0),{fcf_col_letter}{r_idx}/{rev_col_letter}{r_idx},"—")',
                    )

                    for m_cell in (nm_cell, fcfm_cell):
                        m_cell.border = grid_border
                        m_cell.font = bold_font
                        m_cell.number_format = "0.0%"
                        m_cell.alignment = Alignment(horizontal="right", vertical="center")
                        if row_fill:
                            m_cell.fill = row_fill

            _auto_fit_columns(ws_hist, start_row=4, min_width=18, max_width=28)

    return output.getvalue()


def run_pipeline(ticker_symbol: str):
    from finenginepy.data_fetcher import clean_financials, fetch_raw_data
    from finenginepy.dcf_model import calculate_wacc, load_macro_assumptions, run_dcf_valuation
    from finenginepy.ddm_model import run_ddm_valuation
    from finenginepy.guards import ValuationError, validate_company
    from finenginepy.visuals import plot_financials

    ticker = ticker_symbol.upper().strip()
    print("\n==========================================")
    print(f"      STARTING PIPELINE: {ticker}")
    print("==========================================")

    fetched = fetch_raw_data(ticker)
    if fetched is None:
        print(f"\n[x] Could not fetch market data for {ticker}.\n")
        return
    inc, bal, cf, info = fetched
    clean_data = clean_financials(inc, bal, cf, load_macro_assumptions()["default_tax_rate"])

    try:
        model_route = validate_company(info, clean_data)
    except ValuationError as error:
        print(error)
        print(f"\n[x] Pipeline safely aborted for {ticker}.\n")
        return

    macro = load_macro_assumptions()

    if model_route == "DDM":
        ddm_res = run_ddm_valuation(info, macro)
        if ddm_res is None:
            print(f"\n[x] DDM calculation failed for {ticker}.\n")
            return
        raw_val, wacc = ddm_res
        intrinsic_val = float(raw_val)
    else:
        wacc_res = calculate_wacc(info, macro)
        if wacc_res is None:
            print(f"\n[x] WACC calculation failed for {ticker}.\n")
            return
        wacc, mkt_cap, debt = wacc_res
        wacc = max(wacc, 0.025 + 0.01)
        dcf_res = run_dcf_valuation(clean_data, info, macro, wacc, mkt_cap, debt)
        intrinsic_val = float(dcf_res[0]) if isinstance(dcf_res, tuple) else float(dcf_res)

    current_price = float(info.get("currentPrice") or info.get("regularMarketPrice") or 0.0)

    plt.close("all")
    plot_financials(clean_data, ticker)
    chart_file = f"{ticker}_financials.png"

    generate_pdf_report(ticker, current_price, intrinsic_val, float(wacc), chart_file)
    print(f"\n[✓] Finished valuation run for {ticker}.\n")

def main():
    if len(sys.argv) > 1:
        target_ticker = sys.argv[1]
    else:
        target_ticker = input("Enter Stock Ticker (e.g. MSFT, GOOG, NVDA): ")

    run_pipeline(target_ticker)


if __name__ == "__main__":
    main()
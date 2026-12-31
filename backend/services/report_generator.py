"""Business Report Generator: PDF (with vector charts & Unicode INR), Excel (.xlsx), and CSV exports."""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.database import load_dataframes
from backend.services.analytics import get_dashboard_data, get_inventory_data, get_sales_analytics, resolve_date_range
from backend.services.currency import format_indian_number, format_inr
from backend.services.inventory_ai import get_purchase_recommendations, get_stock_alerts
from backend.services.suppliers import list_suppliers_and_orders


def _resolve_pdf_fonts() -> tuple[str, str, str]:
    """Register Unicode TTF fonts supporting the ₹ glyph if available on the host."""
    regular_path = Path("C:/Windows/Fonts/segoeui.ttf")
    bold_path = Path("C:/Windows/Fonts/segoeuib.ttf")
    if regular_path.exists():
        if "MSMEFont" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("MSMEFont", str(regular_path)))
        if bold_path.exists() and "MSMEFontBold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("MSMEFontBold", str(bold_path)))
        bold_name = "MSMEFontBold" if bold_path.exists() else "MSMEFont"
        return "MSMEFont", bold_name, "₹"
    return "Helvetica", "Helvetica-Bold", "INR "


def generate_csv_export(
    dataset: str = "sales",
    range_key: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
    db_path: Path | None = None,
) -> tuple[bytes, str]:
    sales_df, _, _ = load_dataframes(db_path)

    if dataset == "inventory":
        inv_data = get_inventory_data(db_path)
        import pandas as pd

        out_df = pd.DataFrame(inv_data["items"])
        if not out_df.empty:
            out_df = out_df.rename(
                columns={
                    "unit_cost": "unit_cost_inr",
                    "stock_value": "stock_value_inr",
                }
            )
        return out_df.to_csv(index=False).encode("utf-8-sig"), "Inventory_Report_INR.csv"

    filtered_sales, _ = resolve_date_range(sales_df, range_key, start_date, end_date)
    out_df = filtered_sales.copy()
    if not out_df.empty:
        out_df["date"] = out_df["date"].dt.strftime("%Y-%m-%d")
        out_df = out_df.rename(
            columns={
                "selling_price": "selling_price_inr",
                "sales_value": "sales_value_inr",
            }
        )
    return out_df.to_csv(index=False).encode("utf-8-sig"), "Sales_Report_INR.csv"


def generate_excel_report(
    range_key: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
    db_path: Path | None = None,
) -> bytes:
    dash = get_dashboard_data(db_path, range_key, start_date, end_date)
    sales_analytics = get_sales_analytics("daily", db_path, range_key, start_date, end_date)
    inv_data = get_inventory_data(db_path)
    recs = get_purchase_recommendations(db_path)
    sup_data = list_suppliers_and_orders(db_path)
    sales_df, _, _ = load_dataframes(db_path)
    filtered_sales, _ = resolve_date_range(sales_df, range_key, start_date, end_date)

    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="101827", end_color="101827", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    inr_format = '₹#,##0.00'

    def _style_sheet(ws, headers, rows, currency_cols=()):
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
        for r in rows:
            ws.append(list(r))
        for row_idx in range(2, len(rows) + 2):
            for c_idx in currency_cols:
                cell = ws.cell(row=row_idx, column=c_idx)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = inr_format
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(44, max(12, max_len + 4))

    # Sheet 1: Executive Summary
    ws1 = wb.active
    ws1.title = "Executive Summary"
    k = dash["kpis"]
    summary_rows = [
        ("Period", dash["date_filter"]["label"]),
        ("Currency", "Indian Rupee (INR / ₹)"),
        ("Data Source", dash["data_source"].title()),
        ("Total Sales Revenue (₹)", format_inr(k["total_revenue"])),
        ("Total Units Sold", format_indian_number(k["total_units_sold"])),
        ("Total Products", k["total_products"]),
        ("Total Stock Available", format_indian_number(k["total_stock"])),
        ("Inventory Valuation (₹)", format_inr(k["inventory_value"])),
        ("Low / Out-of-Stock Products", k["low_stock_count"]),
        ("Total Profit (Where Cost Known)", format_inr(k["total_profit"]) if k["profit_available"] else "N/A"),
        ("Profit Margin %", f"{k['profit_margin_pct']}%" if k["profit_available"] else "N/A"),
        ("Pending Purchase Orders", k["pending_orders_count"]),
    ]
    _style_sheet(ws1, ["Metric", "Value"], summary_rows)

    # Sheet 2: Product Performance
    ws2 = wb.create_sheet("Product Performance")
    _style_sheet(
        ws2,
        ["Product", "Category", "Units Sold", "Revenue (₹)", "Revenue Share (%)", "Unit Cost (₹)", "Profit (₹)", "Margin (%)"],
        [
            (
                p["product"],
                p["category"],
                p["units_sold"],
                p["revenue"],
                p["revenue_share"],
                p["unit_cost"] if p["unit_cost"] is not None else "N/A",
                p["profit"] if p["profit"] is not None else "N/A",
                p["profit_margin_pct"] if p["profit_margin_pct"] is not None else "N/A",
            )
            for p in sales_analytics["product_comparison"]
        ],
        currency_cols=(4, 6, 7),
    )

    # Sheet 3: Inventory Status
    ws3 = wb.create_sheet("Inventory Status")
    _style_sheet(
        ws3,
        ["Product", "Category", "Current Stock", "Reorder Level", "Unit Cost (₹)", "Lead Time (Days)", "Stock Value (₹)", "Status"],
        [
            (
                i["product"],
                i["category"],
                i["current_stock"],
                i["reorder_level"],
                i["unit_cost"],
                i["supplier_lead_time"],
                i["stock_value"],
                i["status"],
            )
            for i in inv_data["items"]
        ],
        currency_cols=(5, 7),
    )

    # Sheet 4: Purchase Recommendations
    ws4 = wb.create_sheet("Purchase Recommendations")
    _style_sheet(
        ws4,
        ["Product", "Priority", "Supplier", "Current Stock", "Recommended Qty", "Est. Cost (₹)", "Pending PO", "Explanation"],
        [
            (
                r["product"],
                r["priority"],
                r["supplier_name"],
                r["current_stock"],
                r["recommended_qty"],
                r["estimated_cost"],
                r.get("pending_po_number") or "None",
                r["explanation"],
            )
            for r in recs["recommendations"]
        ],
        currency_cols=(6,),
    )

    # Sheet 5: Suppliers & Purchase Orders
    ws5 = wb.create_sheet("Suppliers & Orders")
    _style_sheet(
        ws5,
        ["PO Number", "Supplier", "Product", "Quantity", "Total Cost (₹)", "Status", "Order Date", "Expected Date"],
        [
            (
                o["po_number"],
                o["supplier_name"],
                o["product"],
                o["quantity"],
                o["total_cost"],
                o["status"],
                o["order_date"],
                o["expected_date"],
            )
            for o in sup_data["purchase_orders"]
        ],
        currency_cols=(5,),
    )

    # Sheet 6: Filtered Sales Transactions (up to 5,000 rows)
    ws6 = wb.create_sheet("Sales Data")
    sales_rows = []
    if not filtered_sales.empty:
        for _, r in filtered_sales.head(5000).iterrows():
            sales_rows.append(
                (r["date"].strftime("%Y-%m-%d"), r["product"], float(r["quantity"]), float(r["selling_price"]), float(r["sales_value"]))
            )
    _style_sheet(ws6, ["Date", "Product", "Quantity", "Selling Price (₹)", "Sales Value (₹)"], sales_rows, currency_cols=(4, 5))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _build_monthly_chart_drawing(monthly_sales: list[dict], font_reg: str, font_bold: str, sym: str) -> Drawing:
    drawing = Drawing(460, 175)
    drawing.add(String(10, 160, f"Period Revenue Overview ({sym.strip()})", fontName=font_bold, fontSize=11, fillColor=colors.HexColor("#172033")))

    data = monthly_sales[-8:]
    if not data:
        drawing.add(String(20, 90, "No sales data in selected range.", fontName=font_reg, fontSize=10, fillColor=colors.grey))
        return drawing

    chart = VerticalBarChart()
    chart.x = 55
    chart.y = 30
    chart.height = 115
    chart.width = 385
    chart.data = [[round(float(d["revenue"]), 2) for d in data]]
    chart.categoryAxis.categoryNames = [str(d["label"])[:10] for d in data]
    chart.categoryAxis.labels.fontName = font_reg
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0
    chart.valueAxis.labels.fontName = font_reg
    chart.valueAxis.labels.fontSize = 7
    chart.bars[0].fillColor = colors.HexColor("#2563EB")
    drawing.add(chart)
    return drawing


def _build_top_products_drawing(products: list[dict], font_reg: str, font_bold: str, sym: str) -> Drawing:
    drawing = Drawing(460, 185)
    drawing.add(String(10, 170, f"Top 5 Products by Revenue ({sym.strip()})", fontName=font_bold, fontSize=11, fillColor=colors.HexColor("#172033")))

    top = products[:5]
    if not top:
        drawing.add(String(20, 90, "No product sales in selected range.", fontName=font_reg, fontSize=10, fillColor=colors.grey))
        return drawing

    chart = HorizontalBarChart()
    chart.x = 135
    chart.y = 25
    chart.height = 130
    chart.width = 300
    rev_top = list(reversed(top))
    chart.data = [[round(float(p["revenue"]), 2) for p in rev_top]]
    chart.categoryAxis.categoryNames = [p["product"][:22] for p in rev_top]
    chart.categoryAxis.labels.fontName = font_reg
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0
    chart.valueAxis.labels.fontName = font_reg
    chart.valueAxis.labels.fontSize = 7
    chart.bars[0].fillColor = colors.HexColor("#7C3AED")
    drawing.add(chart)
    return drawing


def generate_pdf_report(
    range_key: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
    db_path: Path | None = None,
) -> bytes:
    font_reg, font_bold, sym = _resolve_pdf_fonts()

    dash = get_dashboard_data(db_path, range_key, start_date, end_date)
    sales_analytics = get_sales_analytics("daily", db_path, range_key, start_date, end_date)
    alerts_data = get_stock_alerts(db_path)
    recs_data = get_purchase_recommendations(db_path)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Heading1"], fontName=font_bold, fontSize=17, textColor=colors.HexColor("#2563EB"), spaceAfter=4)
    sub_style = ParagraphStyle("SubCustom", parent=styles["Normal"], fontName=font_reg, fontSize=9.5, textColor=colors.HexColor("#64748B"), spaceAfter=12)
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontName=font_bold, fontSize=12, textColor=colors.HexColor("#101827"), spaceBefore=10, spaceAfter=6)
    body_style = ParagraphStyle("BodyCustom", parent=styles["Normal"], fontName=font_reg, fontSize=9, textColor=colors.HexColor("#172033"), leading=13)

    k = dash["kpis"]
    elements = [
        Paragraph("AI MSME Business Intelligence — Executive Report (INR)", title_style),
        Paragraph(f"Period: {dash['date_filter']['label']} | Currency: INR (₹) | Data Mode: {dash['data_source'].title()}", sub_style),
    ]

    # KPI Table
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Total Sales Revenue", format_inr(k["total_revenue"], symbol=sym), "Total Products", f"{k['total_products']}"],
        ["Total Units Sold", format_indian_number(k["total_units_sold"]), "Total Stock Available", f"{format_indian_number(k['total_stock'])} units"],
        ["Inventory Value", format_inr(k["inventory_value"], symbol=sym), "Low / Out-of-Stock", f"{k['low_stock_count']} SKUs"],
        [
            "Estimated Profit",
            f"{format_inr(k['total_profit'], symbol=sym)} ({k['profit_margin_pct']:.1f}%)" if k["profit_available"] else "N/A (Cost missing)",
            "Pending POs",
            f"{k['pending_orders_count']} orders",
        ],
    ]
    kpi_tbl = Table(kpi_rows, colWidths=[1.5 * inch, 1.9 * inch, 1.5 * inch, 1.9 * inch])
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101827")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), font_bold),
                ("FONTNAME", (0, 1), (-1, -1), font_reg),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FC")]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.extend([kpi_tbl, Spacer(1, 12)])

    # Charts
    elements.append(_build_monthly_chart_drawing(dash["monthly_sales"] or [{"label": d["date"], "revenue": d["revenue"]} for d in dash["sales_performance"][-8:]], font_reg, font_bold, sym))
    elements.append(Spacer(1, 8))
    elements.append(_build_top_products_drawing(sales_analytics["product_comparison"], font_reg, font_bold, sym))
    elements.append(Spacer(1, 10))

    # AI Insights
    elements.append(Paragraph("AI-Generated Business Insights", h2_style))
    for ins in dash["ai_insights"]:
        elements.append(Paragraph(f"• <b>[{ins['category']}] {ins['title']}:</b> {ins['description']}", body_style))
        elements.append(Spacer(1, 3))

    # Top Stock Alerts & Purchase Recommendations
    elements.append(Paragraph("Priority Stock Alerts & Purchase Recommendations", h2_style))
    rec_rows = [["Product", "Priority", "Stock", "Order Qty", "Supplier", "Est. Cost (INR)"]]
    for r in recs_data["recommendations"][:8]:
        rec_rows.append(
            [
                r["product"][:24],
                r["priority"],
                f"{int(r['current_stock'])}",
                f"{r['recommended_qty']}",
                r["supplier_name"][:18],
                format_inr(r["estimated_cost"], symbol=sym),
            ]
        )
    if len(rec_rows) > 1:
        rec_tbl = Table(rec_rows, colWidths=[1.75 * inch, 0.75 * inch, 0.65 * inch, 0.75 * inch, 1.65 * inch, 1.25 * inch])
        rec_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7C3AED")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), font_bold),
                    ("FONTNAME", (0, 1), (-1, -1), font_reg),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(rec_tbl)
    else:
        elements.append(Paragraph(f"Active Alerts: {len(alerts_data['alerts'])}. No urgent purchase recommendations.", body_style))

    doc.build(elements)
    return buf.getvalue()

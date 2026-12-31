"""Data-Grounded AI Business Assistant powered strictly by SQLite/Pandas & ML outputs (INR)."""

from __future__ import annotations

from pathlib import Path

from backend.database import get_data_source_mode, load_dataframes
from backend.services.analytics import get_dashboard_data, get_inventory_data, get_sales_analytics
from backend.services.currency import format_indian_number, format_inr
from backend.services.forecasting import forecast_product_demand, get_forecast_products
from backend.services.inventory_ai import get_purchase_recommendations, get_stock_alerts


def answer_business_question(message: str, db_path: Path | None = None) -> dict:
    """
    Interpret user question and compute an accurate answer strictly from uploaded/DB data.
    All monetary values are formatted in Indian Rupees (INR / ₹). Never invents numbers.
    """
    q = (message or "").strip()
    q_lower = q.lower()
    data_source = get_data_source_mode(db_path)

    sales_df, inv_df, prod_df = load_dataframes(db_path)
    if sales_df.empty and inv_df.empty and prod_df.empty:
        return {
            "reply": "No business data is currently loaded. Please upload Sales.csv, Inventory.csv, and Products.csv in the Data Upload tab.",
            "data_source": data_source,
        }

    # Check if user asks to convert from USD/EUR/another currency
    if any(k in q_lower for k in ("convert currency", "exchange rate", "usd to inr", "dollar")):
        return {
            "reply": (
                "All monetary figures in this platform are formatted in **Indian Rupees (INR / ₹)**. "
                "If your uploaded CSV files were originally exported in another currency (such as USD or EUR), "
                "please specify the exact source currency and exchange rate before converting your spreadsheet values."
            ),
            "data_source": data_source,
        }

    all_products = sorted(
        set(sales_df["product"].tolist() if not sales_df.empty else [])
        | set(inv_df["product"].tolist() if not inv_df.empty else [])
        | set(prod_df["product"].tolist() if not prod_df.empty else []),
        key=len,
        reverse=True,
    )
    matched_product = next((p for p in all_products if p.lower() in q_lower), None)

    # 1. Next month / expected demand / forecast questions
    if any(k in q_lower for k in ("expected demand", "next month", "forecast", "predict", "future demand")):
        if matched_product:
            fc = forecast_product_demand(matched_product, 30, db_path)
            if not fc["sufficient_data"]:
                return {
                    "reply": (
                        f"I cannot provide a reliable 30-day ML forecast for **{matched_product}**: "
                        f"{fc['data_status']['message']}"
                    ),
                    "data_source": data_source,
                }
            s = fc["summary"]
            return {
                "reply": (
                    f"For **{matched_product}**, the ML ensemble ({fc['model_info']['algorithm']}) "
                    f"predicts **{s['total_predicted_units']:.0f} units** of demand over the next 30 days "
                    f"(~{s['avg_daily_forecast']:.2f} units/day, {s['growth_pct']:+.1f}% vs historical average).\n"
                    f"- Current Stock: **{s['current_stock']:.0f} units**\n"
                    f"- Projected Shortfall: **{s['stock_deficit']:.0f} units**"
                ),
                "data_source": data_source,
            }

        prod_list = get_forecast_products(db_path)["products"]
        sufficient_prods = [p["product"] for p in prod_list if p["sufficient_data"]][:10]
        if not sufficient_prods:
            return {
                "reply": (
                    "None of the products currently have enough historical sales days "
                    "(minimum 10 active sales days across 14 days) to generate a reliable 30-day ML forecast."
                ),
                "data_source": data_source,
            }

        rows = []
        total_30d = 0.0
        for p in sufficient_prods:
            fc = forecast_product_demand(p, 30, db_path)
            if fc["sufficient_data"]:
                pred = fc["summary"]["total_predicted_units"]
                stock = fc["summary"]["current_stock"]
                total_30d += pred
                rows.append([p, f"{pred:.0f}", f"{stock:.0f}", f"{fc['summary']['growth_pct']:+.1f}%"])

        return {
            "reply": (
                f"Across the top {len(rows)} products with sufficient historical data, expected demand over the "
                f"next 30 days is **{format_indian_number(total_30d)} units**. Here is the product-level breakdown:"
            ),
            "table": {
                "headers": ["Product", "30d Forecast (Units)", "Current Stock", "Trend"],
                "rows": rows,
            },
            "data_source": data_source,
        }

    # 2. Specific product deep dive
    if matched_product and not any(k in q_lower for k in ("compare", "all products")):
        sales_data = get_sales_analytics("daily", db_path)
        inv_data = get_inventory_data(db_path)
        s_row = next((x for x in sales_data["product_comparison"] if x["product"] == matched_product), None)
        i_row = next((x for x in inv_data["items"] if x["product"] == matched_product), None)
        parts = [f"Here is the live data summary for **{matched_product}**:"]
        if s_row:
            parts.append(
                f"- **Sales:** {s_row['units_sold']:.0f} units sold generating **{format_inr(s_row['revenue'])}** "
                f"({s_row['revenue_share']:.1f}% of total revenue)."
            )
        if i_row:
            parts.append(
                f"- **Inventory:** {i_row['current_stock']:.0f} units in stock "
                f"(reorder level: {i_row['reorder_level']:.0f}, unit cost: {format_inr(i_row['unit_cost'])}, "
                f"lead time: {i_row['supplier_lead_time']} days, status: {i_row['status'].replace('_', ' ')})."
            )
        return {"reply": "\n".join(parts), "data_source": data_source}

    # 3. Highest revenue product
    if any(k in q_lower for k in ("highest revenue", "most revenue", "top revenue", "biggest earner")):
        sales_data = get_sales_analytics("daily", db_path)
        comp = sales_data["product_comparison"]
        if not comp:
            return {"reply": "No sales records are available to determine highest revenue.", "data_source": data_source}
        top = comp[0]
        return {
            "reply": (
                f"**{top['product']}** ({top['category']}) generated the highest revenue at "
                f"**{format_inr(top['revenue'])}** across **{top['units_sold']:.0f} units** "
                f"({top['revenue_share']:.1f}% of total business revenue)."
            ),
            "table": {
                "headers": ["Rank", "Product", "Revenue (INR)", "Units Sold", "Share"],
                "rows": [
                    [f"#{i+1}", r["product"], format_inr(r["revenue"]), f"{r['units_sold']:.0f}", f"{r['revenue_share']:.1f}%"]
                    for i, r in enumerate(comp[:5])
                ],
            },
            "chart": {
                "type": "bar",
                "title": "Top 5 Products by Revenue (₹)",
                "labels": [r["product"][:18] for r in comp[:5]],
                "dataset_label": "Revenue (₹)",
                "values": [round(r["revenue"], 2) for r in comp[:5]],
            },
            "data_source": data_source,
        }

    # 4. Best-selling products
    if any(k in q_lower for k in ("best-selling", "best selling", "top selling", "top products", "most popular")):
        sales_data = get_sales_analytics("daily", db_path)
        by_units = sorted(sales_data["product_comparison"], key=lambda x: x["units_sold"], reverse=True)[:5]
        if not by_units:
            return {"reply": "No sales records found.", "data_source": data_source}
        return {
            "reply": (
                f"Your top-selling product by volume is **{by_units[0]['product']}** with "
                f"**{by_units[0]['units_sold']:.0f} units** sold ({format_inr(by_units[0]['revenue'])}). "
                f"Here are your top 5 best-selling products:"
            ),
            "table": {
                "headers": ["Product", "Category", "Units Sold", "Revenue (INR)"],
                "rows": [
                    [r["product"], r["category"], f"{r['units_sold']:.0f}", format_inr(r["revenue"])]
                    for r in by_units
                ],
            },
            "chart": {
                "type": "bar",
                "title": "Top 5 Products by Units Sold",
                "labels": [r["product"][:18] for r in by_units],
                "dataset_label": "Units Sold",
                "values": [round(r["units_sold"], 1) for r in by_units],
            },
            "data_source": data_source,
        }

    # 5. Slow-moving products
    if any(k in q_lower for k in ("slow", "slowly", "dead stock", "overstock", "worst")):
        alerts = get_stock_alerts(db_path)["alerts"]
        slow = [a for a in alerts if a["alert_type"] == "slow_moving"]
        if not slow:
            sales_data = get_sales_analytics("daily", db_path)
            worst = sales_data["worst_selling"][:5]
            return {
                "reply": "No products met the strict slow-moving overstock threshold, however these are your lowest-performing products by sales:",
                "table": {
                    "headers": ["Product", "Units Sold", "Revenue (INR)"],
                    "rows": [[w["product"], f"{w['units_sold']:.0f}", format_inr(w["revenue"])] for w in worst],
                },
                "data_source": data_source,
            }
        return {
            "reply": f"I detected **{len(slow)} slow-moving product(s)** with very low 30-day turnover and excess stock:",
            "table": {
                "headers": ["Product", "Current Stock", "Avg Daily Sales", "Action"],
                "rows": [
                    [s["product"], f"{s['current_stock']:.0f}", f"{s['avg_daily_demand']:.2f}/day", s["action_summary"]]
                    for s in slow
                ],
            },
            "data_source": data_source,
        }

    # 6. Low stock / stock alerts
    if any(k in q_lower for k in ("low stock", "out of stock", "shortage", "running out", "stock alert")):
        inv_data = get_inventory_data(db_path)
        low_items = [i for i in inv_data["items"] if i["status"] in ("out_of_stock", "low_stock")]
        alerts = get_stock_alerts(db_path)["alerts"]
        urgent = [a for a in alerts if a["priority"] in ("critical", "high")]
        if not low_items and not urgent:
            return {
                "reply": "Great news! No products are currently below their reorder level or facing imminent stockouts.",
                "data_source": data_source,
            }
        rows = [
            [
                a["product"],
                a["status_label"],
                f"{a['current_stock']:.0f}",
                f"{a['reorder_level']:.0f}",
                f"{a['days_until_stockout']:.1f}d" if a["days_until_stockout"] is not None else "N/A",
            ]
            for a in urgent
        ]
        return {
            "reply": (
                f"There are **{len(low_items)} product(s)** at or below reorder level and "
                f"**{len(urgent)} urgent stock risk(s)** requiring attention:"
            ),
            "table": {
                "headers": ["Product", "Status", "Stock", "Reorder Lvl", "Days Left"],
                "rows": rows,
            },
            "chart": {
                "type": "bar",
                "title": "Current Stock on Urgent Items",
                "labels": [a["product"][:18] for a in urgent[:6]],
                "dataset_label": "Units in Stock",
                "values": [round(a["current_stock"], 1) for a in urgent[:6]],
            },
            "data_source": data_source,
        }

    # 7. Purchase / Reorder recommendations
    if any(k in q_lower for k in ("reorder", "purchase", "buy", "replenish", "order")):
        recs = get_purchase_recommendations(db_path)
        items = recs["recommendations"]
        s = recs["summary"]
        if not items:
            return {
                "reply": "All inventory items currently have sufficient stock above reorder and lead-time thresholds. No reorders are needed right now.",
                "data_source": data_source,
            }
        return {
            "reply": (
                f"You should reorder **{format_indian_number(s['total_recommended_units'])} units** across **{s['total_recommendations']} product(s)** "
                f"for an estimated purchase cost of **{format_inr(s['estimated_total_cost'])}**:"
            ),
            "table": {
                "headers": ["Product", "Priority", "Stock", "Order Qty", "Est. Cost (INR)"],
                "rows": [
                    [
                        r["product"],
                        r["priority"],
                        f"{r['current_stock']:.0f}",
                        f"{r['recommended_qty']}",
                        format_inr(r["estimated_cost"]),
                    ]
                    for r in items[:8]
                ],
            },
            "chart": {
                "type": "bar",
                "title": "Recommended Reorder Quantities",
                "labels": [r["product"][:18] for r in items[:6]],
                "dataset_label": "Order Qty (Units)",
                "values": [r["recommended_qty"] for r in items[:6]],
            },
            "data_source": data_source,
        }

    # 8. Anomalies / unusual changes
    if any(k in q_lower for k in ("unusual", "anomaly", "anomalies", "spike", "drop")):
        sales_data = get_sales_analytics("daily", db_path)
        anomalies = sales_data["anomalies"]
        if not anomalies:
            return {"reply": "No statistically unusual sales spikes or drops were detected in your dataset.", "data_source": data_source}
        return {
            "reply": f"Detected **{len(anomalies)} unusual sales event(s)** (Z-score >= 2.1):",
            "table": {
                "headers": ["Date", "Product", "Type", "Deviation"],
                "rows": [
                    [a["date"], a["product"], a["type"].title(), f"{a['deviation_pct']:+.1f}%"]
                    for a in anomalies[:6]
                ],
            },
            "data_source": data_source,
        }

    # 8b. Cash Flow / Profit Leakage / Supplier Reliability queries
    if any(k in q_lower for k in ("cash flow", "cash", "budget", "inflow", "outflow")):
        from backend.services.ai_suite import predict_cash_flow
        cf = predict_cash_flow(30, db_path)
        if not cf.get("actual"):
            return {"reply": cf.get("message", "No cash flow data available."), "data_source": data_source}
        a = cf["actual"]
        e = cf["estimated"]
        return {
            "reply": (
                f"Here is your **30-Day Cash Flow Summary (INR)**:\n"
                f"- **Actual Last 30d Revenue:** {format_inr(a['last_30d_revenue'])} | **Committed Open POs:** {format_inr(a['committed_open_po_outflow'])}\n"
                f"- **Estimated Next 30d Sales Inflow:** {format_inr(e['projected_sales_inflow'])}\n"
                f"- **Estimated Total Outflow (Open POs + Reorders):** {format_inr(e['total_projected_outflow'])}\n"
                f"- **Estimated Net Cash Flow:** {format_inr(e['projected_net_cash_flow'])}"
            ),
            "chart": {
                "type": "bar",
                "title": "Actual vs Estimated 30d Cash Flow (₹)",
                "labels": ["Actual 30d Rev", "Est. 30d Inflow", "Committed POs", "Est. Total Outflow"],
                "dataset_label": "Amount (₹)",
                "values": [a["last_30d_revenue"], e["projected_sales_inflow"], a["committed_open_po_outflow"], e["total_projected_outflow"]],
            },
            "data_source": data_source,
        }

    if any(k in q_lower for k in ("leakage", "loss", "wasting", "losing money", "profit")):
        from backend.services.ai_suite import detect_profit_leakage
        leak = detect_profit_leakage(db_path)
        if not leak["findings"]:
            return {"reply": "No major profit leakage risks were detected in your current data.", "data_source": data_source}
        return {
            "reply": f"Detected **{leak['summary']['findings_count']} potential profit leakage area(s)** totaling ~**{format_inr(leak['summary']['total_estimated_impact'])}** in tied capital or at-risk value:",
            "table": {
                "headers": ["Area", "Severity", "Est. Impact", "Recommended Action"],
                "rows": [[f["type"], f["severity"].title(), f["impact_label"], f["action"]] for f in leak["findings"]],
            },
            "data_source": data_source,
        }

    if any(k in q_lower for k in ("supplier", "vendor", "delivery", "reliable", "reliability")):
        from backend.services.suppliers import list_suppliers_and_orders
        sups = list_suppliers_and_orders(db_path)["suppliers"]
        if not sups:
            return {"reply": "No suppliers are currently configured.", "data_source": data_source}
        return {
            "reply": f"Here is the delivery reliability breakdown across your **{len(sups)} supplier(s)**:",
            "table": {
                "headers": ["Supplier", "Lead Time", "Completed POs", "Reliability Score"],
                "rows": [
                    [
                        s["name"],
                        f"{s['lead_time_days']}d",
                        f"{s['completed_orders']}",
                        f"{s['reliability_score']}% ({s['reliability_label']})" if s["reliability_sufficient"] else "Insufficient History",
                    ]
                    for s in sups
                ],
            },
            "data_source": data_source,
        }

    # 9. General business overview fallback (always real metrics, never hallucinated)
    dash = get_dashboard_data(db_path)
    k = dash["kpis"]
    cats = dash.get("category_performance", [])[:5]
    return {
        "reply": (
            f"Here is an exact snapshot of your current dataset (in INR):\n"
            f"- **Total Sales Revenue:** {format_inr(k['total_revenue'])} ({format_indian_number(k['total_units_sold'])} units sold)\n"
            f"- **Products Tracked:** {k['total_products']} across {k['categories_count']} categories\n"
            f"- **Inventory On Hand:** {format_indian_number(k['total_stock'])} units valued at {format_inr(k['inventory_value'])}\n"
            f"- **Low / Out-of-Stock Alerts:** {k['low_stock_count']} product(s)\n\n"
            f"Ask me about *highest revenue*, *low stock*, *dead stock*, *cash flow*, *profit leakage*, *supplier reliability*, or *what to reorder*!"
        ),
        "chart": {
            "type": "bar",
            "title": "Revenue by Category (₹)",
            "labels": [c["category"] for c in cats],
            "dataset_label": "Revenue (₹)",
            "values": [c["revenue"] for c in cats],
        } if cats else None,
        "data_source": data_source,
    }

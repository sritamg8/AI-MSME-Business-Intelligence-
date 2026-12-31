"""Core business analytics: Date Range Filtering, KPIs, Category/Profit Performance, Anomalies, and Notifications."""

from __future__ import annotations

from pathlib import Path
import pandas as pd

from backend.database import get_connection, get_data_source_mode, load_dataframes
from backend.services.currency import format_inr


def _merge_catalog(inv_df: pd.DataFrame, prod_df: pd.DataFrame) -> pd.DataFrame:
    """Build unified product catalog joining inventory and product metadata."""
    if inv_df.empty and prod_df.empty:
        return pd.DataFrame(
            columns=[
                "product",
                "category",
                "attributes",
                "current_stock",
                "reorder_level",
                "unit_cost",
                "supplier_lead_time",
            ]
        )

    if inv_df.empty:
        merged = prod_df.copy()
        merged["current_stock"] = 0.0
        merged["reorder_level"] = 0.0
        merged["unit_cost"] = 0.0
        merged["supplier_lead_time"] = 0
        return merged

    if prod_df.empty:
        merged = inv_df.copy()
        merged["category"] = "Uncategorized"
        merged["attributes"] = ""
        return merged

    merged = inv_df.merge(prod_df, on="product", how="outer")
    merged["category"] = merged["category"].fillna("Uncategorized")
    merged["attributes"] = merged["attributes"].fillna("")
    merged["current_stock"] = merged["current_stock"].fillna(0.0)
    merged["reorder_level"] = merged["reorder_level"].fillna(0.0)
    merged["unit_cost"] = merged["unit_cost"].fillna(0.0)
    merged["supplier_lead_time"] = merged["supplier_lead_time"].fillna(0).astype(int)
    return merged


def _build_product_category_map(prod_df: pd.DataFrame) -> dict[str, str]:
    if prod_df.empty:
        return {}
    return dict(zip(prod_df["product"], prod_df["category"]))


def _build_unit_cost_map(inv_df: pd.DataFrame) -> dict[str, float]:
    if inv_df.empty:
        return {}
    return {
        str(r["product"]): float(r["unit_cost"])
        for _, r in inv_df.iterrows()
        if float(r["unit_cost"]) > 0
    }


def resolve_date_range(
    sales_df: pd.DataFrame,
    range_key: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Filter sales_df by preset ('all', 'today', '7d', '30d', '90d') or 'custom' dates."""
    if sales_df.empty:
        return sales_df, {
            "range_key": range_key,
            "start_date": None,
            "end_date": None,
            "min_available": None,
            "max_available": None,
            "label": "No sales dates available",
        }

    min_avail = sales_df["date"].min()
    max_avail = sales_df["date"].max()
    key = (range_key or "all").lower()

    if key == "today":
        s_dt = max_avail
        e_dt = max_avail
        label = f"Today ({e_dt.strftime('%Y-%m-%d')})"
    elif key == "7d":
        e_dt = max_avail
        s_dt = max(min_avail, e_dt - pd.Timedelta(days=6))
        label = f"Last 7 Days ({s_dt.strftime('%Y-%m-%d')} to {e_dt.strftime('%Y-%m-%d')})"
    elif key == "30d":
        e_dt = max_avail
        s_dt = max(min_avail, e_dt - pd.Timedelta(days=29))
        label = f"Last 30 Days ({s_dt.strftime('%Y-%m-%d')} to {e_dt.strftime('%Y-%m-%d')})"
    elif key == "90d":
        e_dt = max_avail
        s_dt = max(min_avail, e_dt - pd.Timedelta(days=89))
        label = f"Last 90 Days ({s_dt.strftime('%Y-%m-%d')} to {e_dt.strftime('%Y-%m-%d')})"
    elif key == "custom" and (start_date or end_date):
        s_dt = pd.to_datetime(start_date, errors="coerce") if start_date else min_avail
        e_dt = pd.to_datetime(end_date, errors="coerce") if end_date else max_avail
        if pd.isna(s_dt):
            s_dt = min_avail
        if pd.isna(e_dt):
            e_dt = max_avail
        if s_dt > e_dt:
            s_dt, e_dt = e_dt, s_dt
        label = f"Custom ({s_dt.strftime('%Y-%m-%d')} to {e_dt.strftime('%Y-%m-%d')})"
    else:
        key = "all"
        s_dt = min_avail
        e_dt = max_avail
        label = f"All Time ({s_dt.strftime('%Y-%m-%d')} to {e_dt.strftime('%Y-%m-%d')})"

    filtered = sales_df[(sales_df["date"] >= s_dt) & (sales_df["date"] <= e_dt)].copy()
    return filtered, {
        "range_key": key,
        "start_date": s_dt.strftime("%Y-%m-%d"),
        "end_date": e_dt.strftime("%Y-%m-%d"),
        "min_available": min_avail.strftime("%Y-%m-%d"),
        "max_available": max_avail.strftime("%Y-%m-%d"),
        "label": label,
    }


def get_inventory_data(db_path: Path | None = None) -> dict:
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    catalog = _merge_catalog(inv_df, prod_df)

    velocity_map: dict[str, float] = {}
    if not sales_df.empty:
        max_date = sales_df["date"].max()
        cutoff_30 = max_date - pd.Timedelta(days=29)
        recent = sales_df[sales_df["date"] >= cutoff_30]
        vel = recent.groupby("product")["quantity"].sum()
        velocity_map = {k: float(v) for k, v in vel.items()}

    items = []
    out_of_stock_count = 0
    low_stock_count = 0
    healthy_count = 0

    for _, row in catalog.iterrows():
        product = str(row["product"])
        stock = float(row["current_stock"])
        reorder = float(row["reorder_level"])
        unit_cost = float(row["unit_cost"])
        lead_time = int(row["supplier_lead_time"])
        recent_30d = velocity_map.get(product, 0.0)
        avg_daily = recent_30d / 30.0
        days_of_supply = round(stock / avg_daily, 1) if avg_daily > 0 else None

        if stock <= 0:
            status = "out_of_stock"
            out_of_stock_count += 1
        elif stock <= reorder:
            status = "low_stock"
            low_stock_count += 1
        elif recent_30d <= 2 and stock >= max(20.0, reorder * 1.8):
            status = "overstock"
            healthy_count += 1
        else:
            status = "healthy"
            healthy_count += 1

        items.append(
            {
                "product": product,
                "category": str(row["category"]),
                "attributes": str(row["attributes"]),
                "current_stock": round(stock, 2),
                "reorder_level": round(reorder, 2),
                "unit_cost": round(unit_cost, 2),
                "supplier_lead_time": lead_time,
                "stock_value": round(stock * unit_cost, 2),
                "status": status,
                "recent_30d_units": round(recent_30d, 1),
                "days_of_supply": days_of_supply,
            }
        )

    total_units = sum(i["current_stock"] for i in items)
    total_value = sum(i["stock_value"] for i in items)
    categories = sorted({i["category"] for i in items})

    return {
        "summary": {
            "total_products": len(items),
            "total_units": round(total_units, 1),
            "low_stock_count": low_stock_count,
            "out_of_stock_count": out_of_stock_count,
            "healthy_count": healthy_count,
            "total_inventory_value": round(total_value, 2),
        },
        "categories": categories,
        "items": items,
    }


def detect_sales_anomalies(sales_df: pd.DataFrame) -> list[dict]:
    """Detect statistically unusual daily sales spikes/drops per product and overall."""
    if sales_df.empty:
        return []

    anomalies: list[dict] = []

    prod_daily = (
        sales_df.groupby(["product", "date"], as_index=False)
        .agg(quantity=("quantity", "sum"), sales_value=("sales_value", "sum"))
        .sort_values(["product", "date"])
    )

    for product, grp in prod_daily.groupby("product"):
        if len(grp) < 10:
            continue
        mean_q = float(grp["quantity"].mean())
        std_q = float(grp["quantity"].std(ddof=0))
        if std_q < 0.5 or mean_q <= 0:
            continue

        for _, row in grp.iterrows():
            q = float(row["quantity"])
            z = (q - mean_q) / std_q
            if abs(z) >= 2.3 and abs(q - mean_q) >= 4:
                dev_pct = ((q - mean_q) / mean_q) * 100.0
                kind = "spike" if z > 0 else "drop"
                anomalies.append(
                    {
                        "date": row["date"].strftime("%Y-%m-%d"),
                        "product": str(product),
                        "type": kind,
                        "actual_value": round(q, 1),
                        "expected_value": round(mean_q, 1),
                        "z_score": round(float(z), 2),
                        "deviation_pct": round(float(dev_pct), 1),
                        "explanation": (
                            f"Sold {int(round(q))} units vs period daily average of "
                            f"{mean_q:.1f} units (Z-score {z:.2f})."
                        ),
                    }
                )

    daily_rev = (
        sales_df.groupby("date", as_index=False)
        .agg(sales_value=("sales_value", "sum"), quantity=("quantity", "sum"))
        .sort_values("date")
    )
    if len(daily_rev) >= 14:
        mean_r = float(daily_rev["sales_value"].mean())
        std_r = float(daily_rev["sales_value"].std(ddof=0))
        if std_r > 0 and mean_r > 0:
            for _, row in daily_rev.iterrows():
                rev = float(row["sales_value"])
                z = (rev - mean_r) / std_r
                if abs(z) >= 2.1:
                    dev_pct = ((rev - mean_r) / mean_r) * 100.0
                    kind = "spike" if z > 0 else "drop"
                    anomalies.append(
                        {
                            "date": row["date"].strftime("%Y-%m-%d"),
                            "product": "All Products (Total Daily Revenue)",
                            "type": kind,
                            "actual_value": round(rev, 2),
                            "expected_value": round(mean_r, 2),
                            "z_score": round(float(z), 2),
                            "deviation_pct": round(float(dev_pct), 1),
                            "explanation": (
                                f"Store revenue reached {format_inr(rev)} compared to the "
                                f"period mean of {format_inr(mean_r)} ({dev_pct:+.1f}%)."
                            ),
                        }
                    )

    anomalies.sort(key=lambda a: (abs(a["z_score"]), a["date"]), reverse=True)
    return anomalies[:12]


def get_sales_analytics(
    granularity: str = "daily",
    db_path: Path | None = None,
    range_key: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    from backend.services.inventory_ai import detect_inventory_anomalies

    raw_sales_df, inv_df, prod_df = load_dataframes(db_path)
    sales_df, date_filter = resolve_date_range(raw_sales_df, range_key, start_date, end_date)
    cat_map = _build_product_category_map(prod_df)
    cost_map = _build_unit_cost_map(inv_df)
    inv_anomalies = detect_inventory_anomalies(db_path)

    if sales_df.empty:
        return {
            "date_filter": date_filter,
            "summary": {
                "total_revenue": 0.0,
                "total_units": 0,
                "avg_order_value": 0.0,
                "active_days": 0,
                "best_product": "N/A",
                "best_product_revenue": 0.0,
                "profit_available": False,
                "total_profit": None,
                "profit_margin_pct": None,
            },
            "time_series": [],
            "product_comparison": [],
            "category_performance": [],
            "best_selling": [],
            "worst_selling": [],
            "anomalies": [],
            "inventory_anomalies": inv_anomalies,
        }

    total_revenue = float(sales_df["sales_value"].sum())
    total_units = float(sales_df["quantity"].sum())
    active_days = int(sales_df["date"].dt.date.nunique())
    avg_order_value = total_revenue / len(sales_df)

    df = sales_df.copy()
    if granularity == "weekly":
        df["period_dt"] = df["date"].dt.to_period("W").apply(lambda p: p.start_time)
        grouped = (
            df.groupby("period_dt", as_index=False)
            .agg(revenue=("sales_value", "sum"), units=("quantity", "sum"))
            .sort_values("period_dt")
        )
        grouped["label"] = grouped["period_dt"].dt.strftime("Wk %b %d")
        window = 4
    elif granularity == "monthly":
        df["period_dt"] = df["date"].dt.to_period("M").apply(lambda p: p.start_time)
        grouped = (
            df.groupby("period_dt", as_index=False)
            .agg(revenue=("sales_value", "sum"), units=("quantity", "sum"))
            .sort_values("period_dt")
        )
        grouped["label"] = grouped["period_dt"].dt.strftime("%b %Y")
        window = 3
    else:
        grouped = (
            df.groupby("date", as_index=False)
            .agg(revenue=("sales_value", "sum"), units=("quantity", "sum"))
            .sort_values("date")
        )
        grouped["label"] = grouped["date"].dt.strftime("%Y-%m-%d")
        window = 7

    grouped["rolling_avg"] = grouped["revenue"].rolling(window=window, min_periods=1).mean()

    time_series = [
        {
            "period": row["label"],
            "label": row["label"],
            "revenue": round(float(row["revenue"]), 2),
            "units": round(float(row["units"]), 1),
            "rolling_avg": round(float(row["rolling_avg"]), 2),
        }
        for _, row in grouped.iterrows()
    ]

    prod_agg = (
        sales_df.groupby("product", as_index=False)
        .agg(
            units_sold=("quantity", "sum"),
            revenue=("sales_value", "sum"),
            avg_price=("selling_price", "mean"),
        )
        .sort_values("revenue", ascending=False)
    )

    catalog_products = set(inv_df["product"].tolist()) | set(prod_df["product"].tolist())
    sold_products = set(prod_agg["product"].tolist())
    for missing_prod in sorted(catalog_products - sold_products):
        prod_agg = pd.concat(
            [
                prod_agg,
                pd.DataFrame(
                    [{"product": missing_prod, "units_sold": 0.0, "revenue": 0.0, "avg_price": 0.0}]
                ),
            ],
            ignore_index=True,
        )

    product_comparison = []
    known_profit_sum = 0.0
    known_cost_revenue_sum = 0.0

    for _, row in prod_agg.iterrows():
        rev = float(row["revenue"])
        units = float(row["units_sold"])
        share = (rev / total_revenue * 100.0) if total_revenue > 0 else 0.0
        name = str(row["product"])
        category = cat_map.get(name, "Uncategorized")

        unit_cost = cost_map.get(name)
        if unit_cost is not None and unit_cost > 0 and rev > 0:
            cost_total = unit_cost * units
            profit = round(rev - cost_total, 2)
            margin_pct = round((profit / rev) * 100.0, 1)
            cost_reliable = True
            known_profit_sum += profit
            known_cost_revenue_sum += rev
        else:
            profit = None
            margin_pct = None
            cost_reliable = False

        product_comparison.append(
            {
                "product": name,
                "category": category,
                "units_sold": round(units, 1),
                "revenue": round(rev, 2),
                "avg_price": round(float(row["avg_price"]), 2),
                "revenue_share": round(share, 2),
                "unit_cost": round(unit_cost, 2) if unit_cost is not None else None,
                "profit": profit,
                "profit_margin_pct": margin_pct,
                "cost_reliable": cost_reliable,
            }
        )

    # Category-wise performance aggregation
    cat_buckets: dict[str, dict] = {}
    for p in product_comparison:
        cat = p["category"]
        if cat not in cat_buckets:
            cat_buckets[cat] = {
                "category": cat,
                "revenue": 0.0,
                "units_sold": 0.0,
                "product_count": 0,
                "profit": 0.0,
                "cost_covered_rev": 0.0,
            }
        cat_buckets[cat]["revenue"] += p["revenue"]
        cat_buckets[cat]["units_sold"] += p["units_sold"]
        cat_buckets[cat]["product_count"] += 1
        if p["cost_reliable"] and p["profit"] is not None:
            cat_buckets[cat]["profit"] += p["profit"]
            cat_buckets[cat]["cost_covered_rev"] += p["revenue"]

    category_performance = []
    for c in cat_buckets.values():
        rev = c["revenue"]
        share = (rev / total_revenue * 100.0) if total_revenue > 0 else 0.0
        has_cost = c["cost_covered_rev"] > 0 and c["cost_covered_rev"] >= rev * 0.5
        category_performance.append(
            {
                "category": c["category"],
                "revenue": round(rev, 2),
                "units_sold": round(c["units_sold"], 1),
                "product_count": c["product_count"],
                "revenue_share": round(share, 1),
                "profit": round(c["profit"], 2) if has_cost else None,
                "profit_margin_pct": round((c["profit"] / c["cost_covered_rev"]) * 100.0, 1) if has_cost else None,
                "cost_reliable": has_cost,
            }
        )
    category_performance.sort(key=lambda x: x["revenue"], reverse=True)

    profit_available = known_cost_revenue_sum > 0 and known_cost_revenue_sum >= total_revenue * 0.5
    total_profit = round(known_profit_sum, 2) if profit_available else None
    profit_margin_pct = (
        round((known_profit_sum / known_cost_revenue_sum) * 100.0, 1)
        if profit_available and known_cost_revenue_sum > 0
        else None
    )

    best_selling = product_comparison[:5]
    worst_selling = list(reversed(product_comparison[-5:])) if product_comparison else []
    anomalies = detect_sales_anomalies(sales_df)

    best_prod = product_comparison[0]["product"] if product_comparison else "N/A"
    best_rev = product_comparison[0]["revenue"] if product_comparison else 0.0

    return {
        "date_filter": date_filter,
        "summary": {
            "total_revenue": round(total_revenue, 2),
            "total_units": round(total_units, 1),
            "avg_order_value": round(avg_order_value, 2),
            "active_days": active_days,
            "best_product": best_prod,
            "best_product_revenue": best_rev,
            "profit_available": profit_available,
            "total_profit": total_profit,
            "profit_margin_pct": profit_margin_pct,
        },
        "time_series": time_series,
        "product_comparison": product_comparison,
        "category_performance": category_performance,
        "best_selling": best_selling,
        "worst_selling": worst_selling,
        "anomalies": anomalies,
        "inventory_anomalies": inv_anomalies,
    }


def get_dashboard_data(
    db_path: Path | None = None,
    range_key: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    from backend.services.inventory_ai import get_purchase_recommendations, get_stock_alerts
    from backend.services.suppliers import list_suppliers_and_orders

    raw_sales_df, _, _ = load_dataframes(db_path)
    filtered_sales_df, date_filter = resolve_date_range(raw_sales_df, range_key, start_date, end_date)
    inv_data = get_inventory_data(db_path)
    sales_data = get_sales_analytics("daily", db_path, range_key, start_date, end_date)
    monthly_data = get_sales_analytics("monthly", db_path, range_key, start_date, end_date)
    alerts_data = get_stock_alerts(db_path)
    recs_data = get_purchase_recommendations(db_path)
    sup_data = list_suppliers_and_orders(db_path)

    inv_summary = inv_data["summary"]
    sales_summary = sales_data["summary"]
    active_days = max(1, sales_summary["active_days"])
    avg_daily_rev = sales_summary["total_revenue"] / active_days

    best_selling = [
        {
            "product": p["product"],
            "category": p["category"],
            "units_sold": p["units_sold"],
            "revenue": p["revenue"],
            "share_pct": p["revenue_share"],
            "profit": p["profit"],
            "profit_margin_pct": p["profit_margin_pct"],
        }
        for p in sales_data["best_selling"]
    ]

    monthly_sales = [
        {"month": m["period"], "label": m["label"], "revenue": m["revenue"], "units": m["units"]}
        for m in monthly_data["time_series"]
    ]

    sales_performance = [
        {"date": d["label"], "revenue": d["revenue"], "units": d["units"]}
        for d in sales_data["time_series"][-60:]
    ]

    activities: list[dict] = []
    if not filtered_sales_df.empty:
        recent_sales = filtered_sales_df.sort_values("date", ascending=False).head(5)
        for idx, row in recent_sales.iterrows():
            activities.append(
                {
                    "id": f"sale-{idx}",
                    "type": "sale",
                    "title": f"Sale: {row['product']}",
                    "detail": f"{int(round(row['quantity']))} units sold for {format_inr(row['sales_value'])}",
                    "timestamp": row["date"].strftime("%Y-%m-%d"),
                }
            )

    for alert in alerts_data["alerts"][:3]:
        activities.append(
            {
                "id": f"alert-{alert['product']}",
                "type": "alert",
                "title": f"{alert['status_label']}: {alert['product']}",
                "detail": alert["action_summary"],
                "timestamp": f"{alert['current_stock']} left",
            }
        )

    with get_connection(db_path) as conn:
        logs = conn.execute(
            "SELECT event_type, title, detail, created_at FROM activity_log ORDER BY id DESC LIMIT 3"
        ).fetchall()
        for idx, r in enumerate(logs):
            activities.append(
                {
                    "id": f"log-{idx}",
                    "type": r["event_type"],
                    "title": r["title"],
                    "detail": r["detail"],
                    "timestamp": r["created_at"],
                }
            )

    ai_insights: list[dict] = []
    if best_selling:
        top = best_selling[0]
        ai_insights.append(
            {
                "id": "top-driver",
                "category": "Revenue Leader",
                "title": f"{top['product']} drives {top['share_pct']:.1f}% of period revenue",
                "description": (
                    f"Generated {format_inr(top['revenue'])} across {int(round(top['units_sold']))} units sold "
                    f"({date_filter['label']})."
                ),
                "metric": format_inr(top["revenue"], decimals=0),
                "priority": "positive",
            }
        )

    if sales_data["anomalies"]:
        anom = sales_data["anomalies"][0]
        ai_insights.append(
            {
                "id": "sales-change",
                "category": "Sales Change Explained",
                "title": f"Unusual {anom['type']} on {anom['product']}",
                "description": f"On {anom['date']}: {anom['explanation']}",
                "metric": f"{anom['deviation_pct']:+.0f}%",
                "priority": "high" if anom["type"] == "drop" else "info",
            }
        )

    crit_alerts = [a for a in alerts_data["alerts"] if a["priority"] in ("critical", "high")]
    if crit_alerts:
        first = crit_alerts[0]
        ai_insights.append(
            {
                "id": "stock-risk",
                "category": "Products Requiring Attention",
                "title": f"{len(crit_alerts)} SKU(s) at stockout or reorder risk",
                "description": (
                    f"Highest urgency: {first['product']} ({int(round(first['current_stock']))} units left, "
                    f"{first['lead_time']}-day lead time)."
                ),
                "metric": f"{len(crit_alerts)} urgent",
                "priority": "critical",
            }
        )

    if recs_data["recommendations"]:
        rec_sum = recs_data["summary"]
        top_rec = recs_data["recommendations"][0]
        ai_insights.append(
            {
                "id": "reorder-plan",
                "category": "Why Reorders Are Recommended",
                "title": f"Reorder {int(round(rec_sum['total_recommended_units']))} units ({format_inr(rec_sum['estimated_total_cost'], decimals=0)})",
                "description": (
                    f"Top priority: {top_rec['product']} via {top_rec['supplier_name']} — {top_rec['explanation']}"
                ),
                "metric": f"{rec_sum['total_recommendations']} SKUs",
                "priority": "info",
            }
        )

    # Action-first summary for the shop owner's Home screen
    urgent_stock_alerts = [
        a for a in alerts_data["alerts"] if a.get("priority") in ("critical", "high")
    ]
    if urgent_stock_alerts:
        top_alert = urgent_stock_alerts[0]
        days_left = top_alert.get("days_until_stockout")
        days_text = f", ~{days_left:.0f} day(s) left" if days_left is not None else ""
        stock_action = {
            "id": "stock-running-out",
            "title": f"{len(urgent_stock_alerts)} item(s) running out soon",
            "detail": (
                f"Most urgent: {top_alert['product']} "
                f"({int(round(top_alert['current_stock']))} left{days_text})."
            ),
            "status": "urgent",
            "action_label": "Check stock",
            "target_page": "alerts",
        }
    elif alerts_data["alerts"]:
        first_watch = alerts_data["alerts"][0]
        stock_action = {
            "id": "stock-running-out",
            "title": f"{len(alerts_data['alerts'])} stock item(s) to check",
            "detail": f"Slow or watch item: {first_watch['product']} ({first_watch['status_label']}).",
            "status": "warning",
            "action_label": "Check stock",
            "target_page": "alerts",
        }
    else:
        stock_action = {
            "id": "stock-running-out",
            "title": "All stock levels look safe",
            "detail": "Nothing is below your reorder level right now.",
            "status": "ok",
            "action_label": "View stock",
            "target_page": "inventory",
        }

    rec_summary = recs_data["summary"]
    rec_items = recs_data["recommendations"]
    if rec_items:
        top_rec = rec_items[0]
        reorder_action = {
            "id": "what-to-reorder",
            "title": (
                f"Buy {int(round(rec_summary['total_recommended_units']))} units "
                f"across {rec_summary['total_recommendations']} item(s)"
            ),
            "detail": (
                f"Start with {top_rec['product']} (+{int(round(top_rec['recommended_qty']))} units). "
                f"Total order budget: {format_inr(rec_summary['estimated_total_cost'], decimals=0)}."
            ),
            "status": "warning" if rec_summary.get("critical_reorders", 0) > 0 else "info",
            "action_label": "See what to buy",
            "target_page": "recommendations",
        }
    else:
        reorder_action = {
            "id": "what-to-reorder",
            "title": "No reorders needed today",
            "detail": "Current stock covers expected upcoming demand.",
            "status": "ok",
            "action_label": "View buying plan",
            "target_page": "recommendations",
        }

    sales_action = None
    if not raw_sales_df.empty:
        max_dt = raw_sales_df["date"].max()
        min_dt = raw_sales_df["date"].min()
        if (max_dt - min_dt).days >= 13:
            last7_rev = float(raw_sales_df[raw_sales_df["date"] >= max_dt - pd.Timedelta(days=6)]["sales_value"].sum())
            prev7_rev = float(
                raw_sales_df[
                    (raw_sales_df["date"] >= max_dt - pd.Timedelta(days=13))
                    & (raw_sales_df["date"] <= max_dt - pd.Timedelta(days=7))
                ]["sales_value"].sum()
            )
            if prev7_rev > 0:
                pct_change = ((last7_rev - prev7_rev) / prev7_rev) * 100.0
                direction = "up" if pct_change >= 0 else "down"
                sales_action = {
                    "id": "sales-change",
                    "title": f"Weekly sales {direction} {abs(pct_change):.0f}%",
                    "detail": (
                        f"Last 7 days: {format_inr(last7_rev, decimals=0)} vs "
                        f"{format_inr(prev7_rev, decimals=0)} the week before."
                    ),
                    "status": "warning" if pct_change <= -10 else ("ok" if pct_change >= 5 else "info"),
                    "action_label": "See sales",
                    "target_page": "sales",
                }
    if sales_action is None and sales_data["anomalies"]:
        anom = sales_data["anomalies"][0]
        sales_action = {
            "id": "sales-change",
            "title": f"Unusual sales {'jump' if anom['type'] == 'spike' else 'drop'} on {anom['product']}",
            "detail": anom["explanation"],
            "status": "warning" if anom["type"] == "drop" else "info",
            "action_label": "See sales",
            "target_page": "sales",
        }
    if sales_action is None:
        sales_action = {
            "id": "sales-change",
            "title": f"Sales total {format_inr(sales_summary['total_revenue'], decimals=0)}",
            "detail": f"Averaging {format_inr(avg_daily_rev, decimals=0)} per day across {active_days} active day(s).",
            "status": "info",
            "action_label": "See sales",
            "target_page": "sales",
        }

    home_actions = [stock_action, reorder_action, sales_action]

    return {
        "data_source": get_data_source_mode(db_path),
        "date_filter": date_filter,
        "home_actions": home_actions,
        "kpis": {
            "total_revenue": sales_summary["total_revenue"],
            "total_products": inv_summary["total_products"],
            "categories_count": len(inv_data["categories"]),
            "total_stock": inv_summary["total_units"],
            "low_stock_count": inv_summary["low_stock_count"] + inv_summary["out_of_stock_count"],
            "out_of_stock_count": inv_summary["out_of_stock_count"],
            "inventory_value": inv_summary["total_inventory_value"],
            "total_units_sold": sales_summary["total_units"],
            "avg_daily_revenue": round(avg_daily_rev, 2),
            "profit_available": sales_summary["profit_available"],
            "total_profit": sales_summary["total_profit"],
            "profit_margin_pct": sales_summary["profit_margin_pct"],
            "pending_orders_count": sup_data["summary"]["pending_orders_count"],
            "active_alerts_count": len(alerts_data["alerts"]),
        },
        "best_selling_products": best_selling,
        "category_performance": sales_data["category_performance"],
        "product_performance": sales_data["product_comparison"],
        "monthly_sales": monthly_sales,
        "sales_performance": sales_performance,
        "recent_activities": activities[:8],
        "ai_insights": ai_insights,
    }


def get_notifications(db_path: Path | None = None) -> dict:
    """Aggregate real-time notifications from stock alerts, anomalies, and pending POs."""
    from backend.services.inventory_ai import get_stock_alerts
    from backend.services.suppliers import list_suppliers_and_orders

    raw_sales_df, _, _ = load_dataframes(db_path)
    alerts_data = get_stock_alerts(db_path)
    sales_anomalies = detect_sales_anomalies(raw_sales_df)
    sup_data = list_suppliers_and_orders(db_path)

    notifications: list[dict] = []

    for a in alerts_data["alerts"]:
        if a["priority"] in ("critical", "high"):
            notifications.append(
                {
                    "id": f"alert-{a['product']}",
                    "type": "stock_alert",
                    "severity": a["priority"],
                    "title": f"{a['status_label']}: {a['product']}",
                    "message": a["message"],
                    "target_page": "alerts",
                }
            )

    for inv_a in alerts_data.get("inventory_anomalies", [])[:4]:
        notifications.append(
            {
                "id": f"inv-anom-{inv_a['product']}-{inv_a['type']}",
                "type": "inventory_anomaly",
                "severity": inv_a["severity"],
                "title": f"Inventory Anomaly: {inv_a['product']}",
                "message": inv_a["explanation"],
                "target_page": "alerts",
            }
        )

    for s_a in sales_anomalies[:3]:
        notifications.append(
            {
                "id": f"sales-anom-{s_a['date']}-{s_a['product']}",
                "type": "sales_anomaly",
                "severity": "medium",
                "title": f"Sales {s_a['type'].title()}: {s_a['product']}",
                "message": f"{s_a['date']}: {s_a['explanation']}",
                "target_page": "sales",
            }
        )

    for po in sup_data["purchase_orders"]:
        if po["status"] in ("Pending", "In Transit"):
            notifications.append(
                {
                    "id": f"po-{po['po_number']}",
                    "type": "purchase_order",
                    "severity": "info",
                    "title": f"{po['po_number']} ({po['status']}): {po['product']}",
                    "message": f"{int(po['quantity'])} units from {po['supplier_name']} expected {po['expected_date']}.",
                    "target_page": "suppliers",
                }
            )

    unread_urgent = sum(1 for n in notifications if n["severity"] in ("critical", "high"))
    return {
        "total_count": len(notifications),
        "urgent_count": unread_urgent,
        "notifications": notifications[:15],
    }

"""
Advanced AI Business Suite Services:
  1. AI What-If Business Simulator
  3. Dead Stock Recovery Assistant
  4. Smart Cash Flow Predictor
  6. Festival & Seasonal Demand Intelligence
  7. Digital Inventory Twin
  9. Hidden Profit Leakage Detector
 10. Daily AI Business Briefing
"""

from __future__ import annotations

from datetime import date, timedelta
import math
from pathlib import Path

import numpy as np
import pandas as pd

from backend.database import db_session, get_connection, get_data_source_mode, load_dataframes
from backend.services.currency import format_inr
from backend.services.analytics import (
    _merge_catalog,
    detect_sales_anomalies,
    get_dashboard_data,
    get_inventory_data,
    get_sales_analytics,
)
from backend.services.forecasting import forecast_product_demand, get_forecast_products
from backend.services.inventory_ai import (
    _compute_product_velocity,
    detect_inventory_anomalies,
    get_purchase_recommendations,
    get_stock_alerts,
)
from backend.services.suppliers import list_suppliers_and_orders


# ---------------------------------------------------------------------------
# 1. AI What-If Business Simulator
# ---------------------------------------------------------------------------

def get_simulator_products(db_path: Path | None = None) -> list[dict]:
    """Return all products with baseline metrics to populate simulator defaults."""
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    catalog = _merge_catalog(inv_df, prod_df)
    vel_map = _compute_product_velocity(sales_df)

    price_map: dict[str, float] = {}
    if not sales_df.empty:
        avg_p = sales_df.groupby("product")["selling_price"].mean()
        price_map = {str(k): round(float(v), 2) for k, v in avg_p.items()}

    items = []
    for _, row in catalog.iterrows():
        prod = str(row["product"])
        v = vel_map.get(prod, {"avg_30": 0.0, "overall_daily": 0.0})
        base_daily = max(v["avg_30"], v["overall_daily"])
        items.append(
            {
                "product": prod,
                "category": str(row["category"]),
                "current_stock": round(float(row["current_stock"]), 1),
                "reorder_level": round(float(row["reorder_level"]), 1),
                "unit_cost": round(float(row["unit_cost"]), 2),
                "supplier_lead_time": int(row["supplier_lead_time"]),
                "selling_price": price_map.get(prod, round(float(row["unit_cost"]) * 1.5, 2)),
                "baseline_daily_demand": round(base_daily, 2),
            }
        )
    return items


def run_what_if_simulation(payload: dict, db_path: Path | None = None) -> dict:
    """
    Simulate 30-day revenue, profit (if cost exists), inventory trajectory, and purchasing needs
    when selling price, expected daily demand, purchase quantity, or supplier delivery time change.
    """
    product = str(payload.get("product", "")).strip()
    if not product:
        raise ValueError("Please select a product to simulate.")

    horizon = int(payload.get("horizon_days", 30))
    if horizon < 7 or horizon > 90:
        raise ValueError("Simulation horizon must be between 7 and 90 days.")

    products = get_simulator_products(db_path)
    prod_meta = next((p for p in products if p["product"] == product), None)
    if not prod_meta:
        raise ValueError(f"Product '{product}' was not found in the active dataset.")

    sim_price = float(payload.get("selling_price", prod_meta["selling_price"]))
    sim_demand = float(payload.get("expected_daily_demand", prod_meta["baseline_daily_demand"]))
    sim_purchase_qty = float(payload.get("purchase_quantity", 0))
    sim_lead_time = int(payload.get("supplier_lead_time", prod_meta["supplier_lead_time"]))

    if sim_price < 0 or sim_demand < 0 or sim_purchase_qty < 0 or sim_lead_time < 0:
        raise ValueError("Price, demand, purchase quantity, and delivery time cannot be negative.")

    base_stock = float(prod_meta["current_stock"])
    reorder_lvl = float(prod_meta["reorder_level"])
    unit_cost = float(prod_meta["unit_cost"])
    cost_reliable = unit_cost > 0

    def _simulate_path(daily_demand: float, price: float, order_qty: float, lead_days: int) -> dict:
        stock = base_stock
        units_sold_total = 0.0
        lost_units = 0.0
        daily_stock = []
        stockout_day = None
        arrived = False

        for day in range(1, horizon + 1):
            if not arrived and order_qty > 0 and day > lead_days:
                stock += order_qty
                arrived = True

            sold_today = min(stock, daily_demand)
            unmet_today = max(0.0, daily_demand - stock)
            stock = max(0.0, stock - sold_today)
            units_sold_total += sold_today
            lost_units += unmet_today
            if stock <= 0 and stockout_day is None and daily_demand > 0:
                stockout_day = day

            daily_stock.append(round(stock, 1))

        revenue = round(units_sold_total * price, 2)
        cogs = round(units_sold_total * unit_cost, 2) if cost_reliable else None
        profit = round(revenue - cogs, 2) if cost_reliable and cogs is not None else None
        purchase_spend = round(order_qty * unit_cost, 2) if cost_reliable else None

        # Recommended extra units to reach end-of-horizon safety buffer
        needed_to_cover = max(0.0, (daily_demand * horizon + reorder_lvl) - (base_stock + order_qty))
        return {
            "projected_units_sold": round(units_sold_total, 1),
            "lost_sales_units": round(lost_units, 1),
            "projected_revenue": revenue,
            "projected_profit": profit,
            "ending_stock": round(stock, 1),
            "stockout_day": stockout_day,
            "purchase_spend": purchase_spend,
            "additional_units_needed": int(math.ceil(needed_to_cover)),
            "daily_stock": daily_stock,
        }

    baseline = _simulate_path(
        prod_meta["baseline_daily_demand"],
        prod_meta["selling_price"],
        0.0,
        prod_meta["supplier_lead_time"],
    )
    simulated = _simulate_path(sim_demand, sim_price, sim_purchase_qty, sim_lead_time)

    rev_delta = round(simulated["projected_revenue"] - baseline["projected_revenue"], 2)
    profit_delta = (
        round(simulated["projected_profit"] - baseline["projected_profit"], 2)
        if cost_reliable and simulated["projected_profit"] is not None and baseline["projected_profit"] is not None
        else None
    )

    return {
        "product": product,
        "category": prod_meta["category"],
        "horizon_days": horizon,
        "cost_reliable": cost_reliable,
        "inputs": {
            "baseline": {
                "selling_price": prod_meta["selling_price"],
                "expected_daily_demand": prod_meta["baseline_daily_demand"],
                "purchase_quantity": 0,
                "supplier_lead_time": prod_meta["supplier_lead_time"],
                "current_stock": base_stock,
            },
            "simulated": {
                "selling_price": round(sim_price, 2),
                "expected_daily_demand": round(sim_demand, 2),
                "purchase_quantity": round(sim_purchase_qty, 1),
                "supplier_lead_time": sim_lead_time,
            },
        },
        "baseline": baseline,
        "simulated": simulated,
        "deltas": {
            "revenue_change": rev_delta,
            "profit_change": profit_delta,
            "units_change": round(simulated["projected_units_sold"] - baseline["projected_units_sold"], 1),
            "ending_stock_change": round(simulated["ending_stock"] - baseline["ending_stock"], 1),
        },
        "days": [f"Day {d}" for d in range(1, horizon + 1)],
        "limitation_note": (
            "Simulation applies your exact expected demand directly rather than guessing price elasticity; "
            + ("profit uses Inventory.csv unit cost." if cost_reliable else "unit cost is missing/zero, so profit is omitted.")
        ),
    }


# ---------------------------------------------------------------------------
# 3. Dead Stock Recovery Assistant
# ---------------------------------------------------------------------------

def get_dead_stock_recovery(
    lookback_days: int = 30, max_units_sold: float = 2.0, db_path: Path | None = None
) -> dict:
    """Identify dead/slow-moving products over configurable period and propose recovery actions."""
    lookback_days = max(7, min(180, int(lookback_days)))
    max_units_sold = max(0.0, float(max_units_sold))

    sales_df, inv_df, prod_df = load_dataframes(db_path)
    catalog = _merge_catalog(inv_df, prod_df)

    if catalog.empty:
        return {
            "summary": {"dead_stock_count": 0, "capital_tied_up": 0.0, "lookback_days": lookback_days},
            "items": [],
        }

    # Find top-selling product overall & per category from real Sales.csv for bundle recommendations
    top_overall = None
    top_by_cat: dict[str, str] = {}
    period_sales_map: dict[str, float] = {}
    avg_price_map: dict[str, float] = {}
    span_days = 0

    if not sales_df.empty:
        max_date = sales_df["date"].max()
        min_date = sales_df["date"].min()
        span_days = int((max_date - min_date).days) + 1
        cutoff = max_date - pd.Timedelta(days=lookback_days - 1)
        period_df = sales_df[sales_df["date"] >= cutoff]
        p_qty = period_df.groupby("product")["quantity"].sum()
        period_sales_map = {str(k): float(v) for k, v in p_qty.items()}

        p_price = sales_df.groupby("product")["selling_price"].mean()
        avg_price_map = {str(k): float(v) for k, v in p_price.items()}

        prod_totals = sales_df.groupby("product")["quantity"].sum().sort_values(ascending=False)
        if not prod_totals.empty:
            top_overall = str(prod_totals.index[0])

        cat_map = dict(zip(catalog["product"], catalog["category"]))
        for p_name in prod_totals.index:
            c_name = cat_map.get(str(p_name), "Uncategorized")
            if c_name not in top_by_cat:
                top_by_cat[c_name] = str(p_name)

    items = []
    total_capital = 0.0

    for _, row in catalog.iterrows():
        prod = str(row["product"])
        cat = str(row["category"])
        stock = float(row["current_stock"])
        reorder = float(row["reorder_level"])
        unit_cost = float(row["unit_cost"])

        if stock <= 0:
            continue

        sold_in_period = period_sales_map.get(prod, 0.0)
        if sold_in_period > max_units_sold:
            continue

        capital_tied = round(stock * unit_cost, 2)
        total_capital += capital_tied
        selling_price = avg_price_map.get(prod, 0.0)

        # Safe discount recommendation that keeps price >= unit_cost * 1.05 when cost & price are known
        if selling_price > 0 and unit_cost > 0 and selling_price > unit_cost:
            max_safe_disc = max(5, int(((selling_price - unit_cost * 1.05) / selling_price) * 100))
            rec_discount = min(25, max(10, min(max_safe_disc, 20 if sold_in_period == 0 else 15)))
            discounted_price = round(selling_price * (1 - rec_discount / 100.0), 2)
            discount_text = f"Offer a {rec_discount}% clearance discount ({format_inr(selling_price)} -> {format_inr(discounted_price)}, still above {format_inr(unit_cost)} cost)."
        elif selling_price > 0:
            rec_discount = 15
            discount_text = f"Test a {rec_discount}% promotional markdown from {format_inr(selling_price)} (verify unit cost first)."
        else:
            rec_discount = None
            discount_text = "No historical selling price recorded; price competitively above unit cost."

        bundle_partner = top_by_cat.get(cat)
        if bundle_partner == prod or not bundle_partner:
            bundle_partner = top_overall if top_overall and top_overall != prod else None

        bundle_text = (
            f"Bundle with best-seller '{bundle_partner}' as a value starter kit."
            if bundle_partner
            else f"Create a multi-pack or '{cat}' clearance combo."
        )

        items.append(
            {
                "product": prod,
                "category": cat,
                "current_stock": round(stock, 1),
                "reorder_level": round(reorder, 1),
                "sold_in_period": round(sold_in_period, 1),
                "unit_cost": round(unit_cost, 2),
                "selling_price": round(selling_price, 2) if selling_price > 0 else None,
                "capital_tied_up": capital_tied,
                "recommended_discount_pct": rec_discount,
                "bundle_partner": bundle_partner,
                "actions": {
                    "discount": discount_text,
                    "bundle": bundle_text,
                    "campaign": f"Run a 14-day 'Clearance Spotlight' email/SMS offer to repeat B2B buyers of {cat}.",
                    "purchasing": f"Freeze new purchase orders until stock drops below {max(2, int(reorder * 0.5))} units.",
                },
            }
        )

    items.sort(key=lambda x: x["capital_tied_up"], reverse=True)
    return {
        "summary": {
            "dead_stock_count": len(items),
            "capital_tied_up": round(total_capital, 2),
            "lookback_days": lookback_days,
            "max_units_sold": max_units_sold,
            "history_span_days": span_days,
            "data_note": (
                f"Analyzed the latest {min(lookback_days, span_days)} days of sales history."
                if span_days > 0
                else "No sales history available."
            ),
        },
        "items": items,
    }


# ---------------------------------------------------------------------------
# 4. Smart Cash Flow Predictor
# ---------------------------------------------------------------------------

def predict_cash_flow(horizon_days: int = 30, db_path: Path | None = None) -> dict:
    """
    Estimate upcoming cash inflows & purchase outflows using actual historical sales,
    actual open purchase orders, and ML-projected demand. Clearly labels Actual vs Estimated.
    """
    horizon_days = max(7, min(90, int(horizon_days)))
    sales_df, inv_df, _ = load_dataframes(db_path)
    sup_data = list_suppliers_and_orders(db_path)
    recs_data = get_purchase_recommendations(db_path)

    if sales_df.empty:
        return {
            "sufficient_data": False,
            "message": "No sales records are available to estimate cash inflows.",
            "actual": {},
            "estimated": {},
            "timeline": [],
        }

    # Actual historical cash metrics (past 30 days)
    max_date = sales_df["date"].max()
    min_date = sales_df["date"].min()
    span_days = int((max_date - min_date).days) + 1
    cutoff_30 = max_date - pd.Timedelta(days=29)
    recent_sales = sales_df[sales_df["date"] >= cutoff_30]

    actual_30d_inflow = float(recent_sales["sales_value"].sum())
    actual_days_in_window = max(1, min(30, span_days))
    actual_avg_daily_inflow = actual_30d_inflow / actual_days_in_window

    open_pos = [po for po in sup_data["purchase_orders"] if po["status"] in ("Pending", "In Transit")]
    actual_committed_po_outflow = round(sum(float(po["total_cost"]) for po in open_pos), 2)
    actual_received_po_spend = round(
        sum(float(po["total_cost"]) for po in sup_data["purchase_orders"] if po["status"] == "Received"), 2
    )

    # Check data sufficiency for ML-backed inflow projection
    sufficient_history = span_days >= 14 and len(recent_sales) >= 5
    avg_price_map = sales_df.groupby("product")["selling_price"].mean().to_dict()

    # Estimate upcoming sales inflow using ML product forecasts where available + baseline for remainder
    fc_products = get_forecast_products(db_path)["products"]
    est_ml_revenue = 0.0
    covered_products = set()
    for p in fc_products:
        if p["sufficient_data"]:
            fc = forecast_product_demand(p["product"], horizon_days, db_path)
            if fc["sufficient_data"]:
                price = float(avg_price_map.get(p["product"], 0.0))
                est_ml_revenue += fc["summary"]["total_predicted_units"] * price
                covered_products.add(p["product"])

    uncovered_sales = recent_sales[~recent_sales["product"].isin(covered_products)]
    uncovered_daily = float(uncovered_sales["sales_value"].sum()) / actual_days_in_window
    estimated_inflow = round(est_ml_revenue + uncovered_daily * horizon_days, 2)

    # Estimated future purchase outflows = recommended replenishment cost (not yet covered by open POs)
    estimated_rec_outflow = round(float(recs_data["summary"]["estimated_total_cost"]), 2)
    total_projected_outflow = round(actual_committed_po_outflow + estimated_rec_outflow, 2)
    estimated_net_cash = round(estimated_inflow - total_projected_outflow, 2)

    # Build daily timeline: last 14 actual days + next horizon_days estimated
    daily_actual = (
        sales_df[sales_df["date"] >= max_date - pd.Timedelta(days=13)]
        .groupby("date")["sales_value"]
        .sum()
    )
    timeline = []
    for d in pd.date_range(max_date - pd.Timedelta(days=13), max_date, freq="D"):
        timeline.append(
            {
                "date": d.strftime("%Y-%m-%d"),
                "kind": "Actual",
                "inflow": round(float(daily_actual.get(d, 0.0)), 2),
                "outflow": 0.0,
            }
        )

    est_daily_in = estimated_inflow / horizon_days
    est_daily_out = total_projected_outflow / horizon_days
    for step in range(1, horizon_days + 1):
        d = max_date + pd.Timedelta(days=step)
        timeline.append(
            {
                "date": d.strftime("%Y-%m-%d"),
                "kind": "Estimated",
                "inflow": round(est_daily_in, 2),
                "outflow": round(est_daily_out, 2),
            }
        )

    return {
        "sufficient_data": sufficient_history,
        "horizon_days": horizon_days,
        "actual": {
            "last_30d_revenue": round(actual_30d_inflow, 2),
            "avg_daily_inflow": round(actual_avg_daily_inflow, 2),
            "committed_open_po_outflow": actual_committed_po_outflow,
            "historical_received_po_spend": actual_received_po_spend,
            "open_po_count": len(open_pos),
        },
        "estimated": {
            "projected_sales_inflow": estimated_inflow,
            "recommended_purchase_outflow": estimated_rec_outflow,
            "total_projected_outflow": total_projected_outflow,
            "projected_net_cash_flow": estimated_net_cash,
            "ml_covered_products": len(covered_products),
        },
        "timeline": timeline,
        "disclosure": (
            "Actual figures come directly from recorded sales and open purchase orders in SQLite. "
            "Estimated figures project future sales via Scikit-learn forecasts and recommended reorders at Inventory unit costs."
        ),
    }


# ---------------------------------------------------------------------------
# 6. Festival & Seasonal Demand Intelligence
# ---------------------------------------------------------------------------

def get_seasonal_intelligence(db_path: Path | None = None) -> dict:
    """Analyze historical day-of-week & monthly seasonality + forecast demand for business events."""
    sales_df, inv_df, prod_df = load_dataframes(db_path)

    with get_connection(db_path) as conn:
        events = [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, event_date, duration_days, category, expected_lift_pct, notes, is_custom FROM business_events ORDER BY event_date ASC"
            ).fetchall()
        ]

    if sales_df.empty:
        return {
            "sufficient_data": False,
            "message": "Upload Sales.csv to analyze seasonal patterns and festival demand.",
            "weekday_pattern": [],
            "monthly_pattern": [],
            "events": events,
        }

    df = sales_df.copy()
    span_days = int((df["date"].max() - df["date"].min()).days) + 1
    df["weekday_num"] = df["date"].dt.dayofweek
    df["weekday_name"] = df["date"].dt.day_name()
    df["month_label"] = df["date"].dt.strftime("%b %Y")
    df["month_sort"] = df["date"].dt.to_period("M")

    # Daily totals first so weekday average reflects true average day performance
    daily_totals = df.groupby(["date", "weekday_num", "weekday_name"], as_index=False).agg(
        revenue=("sales_value", "sum"), units=("quantity", "sum")
    )
    wk_agg = (
        daily_totals.groupby(["weekday_num", "weekday_name"], as_index=False)
        .agg(avg_revenue=("revenue", "mean"), avg_units=("units", "mean"))
        .sort_values("weekday_num")
    )
    overall_avg_rev = float(daily_totals["revenue"].mean()) or 1.0
    weekday_pattern = [
        {
            "day": r["weekday_name"],
            "avg_revenue": round(float(r["avg_revenue"]), 2),
            "avg_units": round(float(r["avg_units"]), 1),
            "index_pct": round((float(r["avg_revenue"]) / overall_avg_rev - 1.0) * 100.0, 1),
        }
        for _, r in wk_agg.iterrows()
    ]

    m_agg = (
        df.groupby(["month_sort", "month_label"], as_index=False)
        .agg(revenue=("sales_value", "sum"), units=("quantity", "sum"))
        .sort_values("month_sort")
    )
    monthly_pattern = [
        {
            "month": r["month_label"],
            "revenue": round(float(r["revenue"]), 2),
            "units": round(float(r["units"]), 1),
        }
        for _, r in m_agg.iterrows()
    ]

    # Enrich each event with baseline + event-adjusted demand estimate from actual data
    cat_map = dict(zip(prod_df["product"], prod_df["category"])) if not prod_df.empty else {}
    df["category"] = df["product"].map(cat_map).fillna("Uncategorized")
    avg_daily_all_units = float(df["quantity"].sum()) / max(1, span_days)
    avg_daily_all_rev = float(df["sales_value"].sum()) / max(1, span_days)

    enriched_events = []
    for ev in events:
        cat = ev["category"]
        dur = max(1, int(ev["duration_days"]))
        lift = float(ev["expected_lift_pct"])
        if cat == "All Categories":
            cat_daily_units = avg_daily_all_units
            cat_daily_rev = avg_daily_all_rev
        else:
            sub = df[df["category"] == cat]
            cat_daily_units = float(sub["quantity"].sum()) / max(1, span_days) if not sub.empty else 0.0
            cat_daily_rev = float(sub["sales_value"].sum()) / max(1, span_days) if not sub.empty else 0.0

        base_window_units = round(cat_daily_units * dur, 1)
        est_event_units = round(base_window_units * (1.0 + lift / 100.0), 1)
        est_event_rev = round(cat_daily_rev * dur * (1.0 + lift / 100.0), 2)

        enriched_events.append(
            {
                **ev,
                "baseline_units": base_window_units,
                "estimated_event_units": est_event_units,
                "estimated_event_revenue": est_event_rev,
            }
        )

    peak_day = max(weekday_pattern, key=lambda x: x["avg_revenue"]) if weekday_pattern else None
    quiet_day = min(weekday_pattern, key=lambda x: x["avg_revenue"]) if weekday_pattern else None

    return {
        "sufficient_data": span_days >= 21,
        "span_days": span_days,
        "summary_note": (
            f"Peak sales day is {peak_day['day']} ({format_inr(peak_day['avg_revenue'])}/day, {peak_day['index_pct']:+.1f}% vs avg); "
            f"quietest day is {quiet_day['day']} ({format_inr(quiet_day['avg_revenue'])}/day)."
            if peak_day and quiet_day
            else "Limited date span available."
        ),
        "weekday_pattern": weekday_pattern,
        "monthly_pattern": monthly_pattern,
        "events": enriched_events,
    }


def create_business_event(payload: dict, db_path: Path | None = None) -> dict:
    name = str(payload.get("name", "")).strip()
    event_date = str(payload.get("event_date", "")).strip()
    duration_days = int(payload.get("duration_days", 7))
    category = str(payload.get("category", "All Categories")).strip() or "All Categories"
    expected_lift_pct = float(payload.get("expected_lift_pct", 20.0))
    notes = str(payload.get("notes", "")).strip()

    if not name or not event_date:
        raise ValueError("Event name and date are required.")
    if duration_days < 1 or duration_days > 60:
        raise ValueError("Duration must be between 1 and 60 days.")
    if expected_lift_pct < -80 or expected_lift_pct > 300:
        raise ValueError("Expected demand change must be between -80% and +300%.")

    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO business_events (name, event_date, duration_days, category, expected_lift_pct, notes, is_custom)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (name, event_date, duration_days, category, expected_lift_pct, notes),
        )
        new_id = cur.lastrowid
    return {"id": new_id, "name": name, "event_date": event_date}


def delete_business_event(event_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM business_events WHERE id = ?", (int(event_id),))


# ---------------------------------------------------------------------------
# 7. Digital Inventory Twin
# ---------------------------------------------------------------------------

def run_digital_twin_simulation(payload: dict, db_path: Path | None = None) -> dict:
    """
    Simulate warehouse behavior under stress scenarios:
      - demand_surge_pct (-50% to +200%)
      - supplier_delay_days (0 to +30 days)
      - stock_shock_pct (-80% to +50%)
    """
    product = str(payload.get("product", "")).strip()
    demand_surge_pct = float(payload.get("demand_surge_pct", 30.0))
    supplier_delay_days = int(payload.get("supplier_delay_days", 4))
    stock_shock_pct = float(payload.get("stock_shock_pct", 0.0))
    horizon = int(payload.get("horizon_days", 30))

    if horizon < 7 or horizon > 90:
        raise ValueError("Horizon must be between 7 and 90 days.")
    if demand_surge_pct < -80 or demand_surge_pct > 300:
        raise ValueError("Demand change must be between -80% and +300%.")
    if supplier_delay_days < 0 or supplier_delay_days > 45:
        raise ValueError("Supplier delay must be between 0 and 45 days.")
    if stock_shock_pct < -90 or stock_shock_pct > 100:
        raise ValueError("Stock shock must be between -90% and +100%.")

    sim_products = get_simulator_products(db_path)
    if not sim_products:
        raise ValueError("No inventory products loaded.")

    target = next((p for p in sim_products if p["product"] == product), sim_products[0])
    sup_data = list_suppliers_and_orders(db_path)
    open_pos = [
        po for po in sup_data["purchase_orders"]
        if po["product"] == target["product"] and po["status"] in ("Pending", "In Transit")
    ]
    incoming_qty = sum(float(po["quantity"]) for po in open_pos)

    base_stock = target["current_stock"]
    stressed_start_stock = max(0.0, base_stock * (1.0 + stock_shock_pct / 100.0))
    base_daily = target["baseline_daily_demand"]
    stressed_daily = max(0.0, base_daily * (1.0 + demand_surge_pct / 100.0))
    base_lead = target["supplier_lead_time"]
    stressed_lead = base_lead + supplier_delay_days

    def _trace(start_s: float, daily_d: float, arrival_day: int) -> dict:
        s = start_s
        series = []
        stockout_day = None
        lost_units = 0.0
        restocked = False
        for day in range(1, horizon + 1):
            if not restocked and incoming_qty > 0 and day > arrival_day:
                s += incoming_qty
                restocked = True
            sold = min(s, daily_d)
            lost_units += max(0.0, daily_d - s)
            s = max(0.0, s - sold)
            if s <= 0 and stockout_day is None and daily_d > 0:
                stockout_day = day
            series.append(round(s, 1))
        return {
            "stock_series": series,
            "ending_stock": round(s, 1),
            "stockout_day": stockout_day,
            "lost_units": round(lost_units, 1),
            "revenue_at_risk": round(lost_units * target["selling_price"], 2),
        }

    baseline_trace = _trace(base_stock, base_daily, base_lead)
    stressed_trace = _trace(stressed_start_stock, stressed_daily, stressed_lead)

    recommended_extra_buffer = max(
        0, int(math.ceil(stressed_daily * stressed_lead - baseline_trace["ending_stock"]))
    )

    return {
        "product": target["product"],
        "category": target["category"],
        "horizon_days": horizon,
        "incoming_open_po_qty": round(incoming_qty, 1),
        "days": [f"Day {d}" for d in range(1, horizon + 1)],
        "baseline": {
            "start_stock": base_stock,
            "daily_demand": base_daily,
            "lead_time_days": base_lead,
            **baseline_trace,
        },
        "stressed": {
            "start_stock": round(stressed_start_stock, 1),
            "daily_demand": round(stressed_daily, 2),
            "lead_time_days": stressed_lead,
            **stressed_trace,
        },
        "impact": {
            "lost_sales_increase": round(stressed_trace["lost_units"] - baseline_trace["lost_units"], 1),
            "revenue_at_risk": stressed_trace["revenue_at_risk"],
            "recommended_extra_buffer": recommended_extra_buffer,
        },
    }


# ---------------------------------------------------------------------------
# 9. Hidden Profit Leakage Detector
# ---------------------------------------------------------------------------

def detect_profit_leakage(db_path: Path | None = None) -> dict:
    """Detect real profit & working-capital leakages from Inventory, Sales, and Anomaly data."""
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    inv_data = get_inventory_data(db_path)
    sales_data = get_sales_analytics("daily", db_path)
    dead_stock = get_dead_stock_recovery(30, 2.0, db_path)

    findings: list[dict] = []

    # 1. Excess / Dead Stock Capital Tied Up
    if dead_stock["items"]:
        tied = dead_stock["summary"]["capital_tied_up"]
        top_names = ", ".join(i["product"] for i in dead_stock["items"][:3])
        findings.append(
            {
                "id": "excess-dead-stock",
                "type": "Excess & Slow-Moving Inventory",
                "severity": "high" if tied > 50000 else "medium",
                "estimated_impact": round(tied, 2),
                "impact_label": f"{format_inr(tied)} cash tied up",
                "explanation": (
                    f"{len(dead_stock['items'])} product(s) sold <= 2 units in the last 30 days ({top_names}), "
                    f"locking {format_inr(tied)} in unsold stock."
                ),
                "action": "Use Dead Stock Recovery bundles or 15% clearance discounts.",
            }
        )

    # 2. Thin-Margin / High Purchasing Cost Products (only where unit_cost > 0)
    low_margin_items = [
        p for p in sales_data["product_comparison"]
        if p["cost_reliable"] and p["profit_margin_pct"] is not None and p["profit_margin_pct"] < 30.0 and p["revenue"] > 0
    ]
    if low_margin_items:
        # Estimated upside if margin improved by 5 percentage points or purchasing cost renegotiated 5%
        est_upside = round(sum(p["revenue"] * 0.05 for p in low_margin_items), 2)
        names = ", ".join(f"{p['product']} ({p['profit_margin_pct']}%)" for p in low_margin_items[:3])
        findings.append(
            {
                "id": "thin-margin",
                "type": "High Purchasing Cost / Low Margin",
                "severity": "medium",
                "estimated_impact": est_upside,
                "impact_label": f"~{format_inr(est_upside)} margin upside",
                "explanation": (
                    f"{len(low_margin_items)} product(s) earn under 30% gross margin ({names}) due to high unit cost relative to selling price."
                ),
                "action": "Renegotiate bulk supplier discounts or adjust selling prices by 5-8%.",
            }
        )

    # 3. Stockout Lost-Sales Risk (items with stock <= reorder and high daily velocity)
    alerts = get_stock_alerts(db_path)["alerts"]
    urgent_stockouts = [a for a in alerts if a["alert_type"] in ("stockout_imminent", "unexpected_shortage")]
    if urgent_stockouts:
        avg_price_map = sales_df.groupby("product")["selling_price"].mean().to_dict() if not sales_df.empty else {}
        at_risk_rev = 0.0
        for a in urgent_stockouts:
            price = float(avg_price_map.get(a["product"], 0.0))
            gap_days = max(1.0, a["lead_time"] - (a["days_until_stockout"] or 0.0))
            at_risk_rev += a["avg_daily_demand"] * gap_days * price
        at_risk_rev = round(at_risk_rev, 2)
        findings.append(
            {
                "id": "stockout-loss",
                "type": "Imminent Stockout Revenue Loss",
                "severity": "critical",
                "estimated_impact": at_risk_rev,
                "impact_label": f"~{format_inr(at_risk_rev)} revenue at risk",
                "explanation": (
                    f"{len(urgent_stockouts)} fast-moving SKU(s) are projected to run out before supplier restock arrives, "
                    f"risking lost sales during the lead-time gap."
                ),
                "action": "Place urgent POs from Purchase Recommendations immediately.",
            }
        )

    # 4. Unusual Sales Drops
    drops = [a for a in sales_data["anomalies"] if a["type"] == "drop"]
    if drops:
        drop_gap = round(sum(abs(d["actual_value"] - d["expected_value"]) for d in drops[:3]), 2)
        findings.append(
            {
                "id": "sales-drops",
                "type": "Unusual Revenue Drops",
                "severity": "medium",
                "estimated_impact": drop_gap,
                "impact_label": f"~{format_inr(drop_gap)} anomaly variance",
                "explanation": f"Detected {len(drops)} sharp single-day sales drop(s) below historical norms.",
                "action": "Inspect Sales Analytics for stockout dates or lost repeat accounts.",
            }
        )

    total_impact = round(sum(f["estimated_impact"] for f in findings), 2)
    return {
        "summary": {
            "findings_count": len(findings),
            "total_estimated_impact": total_impact,
            "inventory_value_checked": inv_data["summary"]["total_inventory_value"],
        },
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# 10. Daily AI Business Briefing
# ---------------------------------------------------------------------------

def get_daily_ai_briefing(db_path: Path | None = None) -> dict:
    """Generate a structured morning executive briefing strictly from live SQLite/Pandas data."""
    sales_df, _, _ = load_dataframes(db_path)
    dash = get_dashboard_data(db_path, "all")
    d7 = get_dashboard_data(db_path, "7d")
    alerts = get_stock_alerts(db_path)
    recs = get_purchase_recommendations(db_path)
    leakage = detect_profit_leakage(db_path)
    inv_anoms = detect_inventory_anomalies(db_path)

    latest_day_label = "N/A"
    latest_day_rev = 0.0
    latest_day_units = 0.0
    if not sales_df.empty:
        max_dt = sales_df["date"].max()
        latest_day_label = max_dt.strftime("%Y-%m-%d")
        latest_slice = sales_df[sales_df["date"] == max_dt]
        latest_day_rev = round(float(latest_slice["sales_value"].sum()), 2)
        latest_day_units = round(float(latest_slice["quantity"].sum()), 1)

    return {
        "briefing_date": latest_day_label,
        "data_source": get_data_source_mode(db_path),
        "sales_performance": {
            "latest_day": latest_day_label,
            "latest_day_revenue": latest_day_rev,
            "latest_day_units": latest_day_units,
            "last_7d_revenue": d7["kpis"]["total_revenue"],
            "all_time_revenue": dash["kpis"]["total_revenue"],
            "top_product": dash["best_selling_products"][0]["product"] if dash["best_selling_products"] else "N/A",
        },
        "inventory_changes": {
            "total_stock": dash["kpis"]["total_stock"],
            "low_stock_count": dash["kpis"]["low_stock_count"],
            "inventory_anomalies": inv_anoms[:4],
        },
        "products_requiring_attention": alerts["alerts"][:5],
        "purchase_recommendations": {
            "summary": recs["summary"],
            "top_items": recs["recommendations"][:5],
        },
        "important_insights": dash["ai_insights"],
        "profit_leakage_summary": leakage["summary"],
    }

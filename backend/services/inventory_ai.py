"""Inventory AI: Stock Alerts, Inventory Anomalies, Slow-Moving Detection, and Supplier-Linked Purchase Recommendations."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from backend.database import get_connection, load_dataframes
from backend.services.analytics import _merge_catalog
from backend.services.currency import format_inr
from backend.services.suppliers import get_product_supplier_lookup


def _compute_product_velocity(sales_df: pd.DataFrame) -> dict[str, dict]:
    """Compute historical baseline, recent 30d, and recent 7d daily demand rates per product."""
    if sales_df.empty:
        return {}

    max_date = sales_df["date"].max()
    min_date = sales_df["date"].min()
    total_span_days = max(1, int((max_date - min_date).days) + 1)

    cutoff_30 = max_date - pd.Timedelta(days=29)
    cutoff_7 = max_date - pd.Timedelta(days=6)
    prior_cutoff = max_date - pd.Timedelta(days=14)

    metrics: dict[str, dict] = {}
    for product, grp in sales_df.groupby("product"):
        total_qty = float(grp["quantity"].sum())
        total_rev = float(grp["sales_value"].sum())

        first_sale = grp["date"].min()
        prod_span = max(1, int((max_date - first_sale).days) + 1)

        qty_30 = float(grp[grp["date"] >= cutoff_30]["quantity"].sum())
        qty_7 = float(grp[grp["date"] >= cutoff_7]["quantity"].sum())
        qty_prior = float(grp[grp["date"] < prior_cutoff]["quantity"].sum())
        prior_days = max(1, int((prior_cutoff - first_sale).days))

        avg_30 = qty_30 / min(30, prod_span)
        avg_7 = qty_7 / min(7, prod_span)
        avg_prior = qty_prior / prior_days if qty_prior > 0 else avg_30
        overall_daily = total_qty / prod_span

        metrics[str(product)] = {
            "total_qty": total_qty,
            "total_rev": total_rev,
            "qty_30": qty_30,
            "qty_7": qty_7,
            "avg_30": avg_30,
            "avg_7": avg_7,
            "avg_prior": avg_prior,
            "overall_daily": overall_daily,
            "prod_span_days": prod_span,
            "dataset_span_days": total_span_days,
        }

    return metrics


def detect_inventory_anomalies(db_path: Path | None = None) -> list[dict]:
    """
    Identify unusual inventory changes:
      1) Sharp stock drops or unexpected stock surges between the two latest inventory snapshots.
      2) Extreme stock-to-demand imbalances (e.g., severe overstock > 180 days of supply or critical depletion).
    """
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    catalog = _merge_catalog(inv_df, prod_df)
    vel_map = _compute_product_velocity(sales_df)
    anomalies: list[dict] = []

    with get_connection(db_path) as conn:
        batches = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT batch_id FROM inventory_snapshots ORDER BY batch_id DESC LIMIT 2"
            ).fetchall()
        ]
        if len(batches) == 2:
            latest_b, prev_b = batches[0], batches[1]
            latest_rows = {
                r["product"]: float(r["current_stock"])
                for r in conn.execute(
                    "SELECT product, current_stock FROM inventory_snapshots WHERE batch_id = ?",
                    (latest_b,),
                ).fetchall()
            }
            prev_rows = {
                r["product"]: float(r["current_stock"])
                for r in conn.execute(
                    "SELECT product, current_stock FROM inventory_snapshots WHERE batch_id = ?",
                    (prev_b,),
                ).fetchall()
            }
            for prod, cur_s in latest_rows.items():
                if prod in prev_rows and prev_rows[prod] > 0:
                    prev_s = prev_rows[prod]
                    pct = ((cur_s - prev_s) / prev_s) * 100.0
                    if pct <= -40.0:
                        anomalies.append(
                            {
                                "product": prod,
                                "type": "stock_drop",
                                "severity": "high",
                                "previous_stock": prev_s,
                                "current_stock": cur_s,
                                "change_pct": round(pct, 1),
                                "explanation": (
                                    f"Inventory dropped sharply by {abs(pct):.1f}% "
                                    f"({int(prev_s)} -> {int(cur_s)} units) since the previous snapshot."
                                ),
                            }
                        )
                    elif pct >= 100.0 and (cur_s - prev_s) >= 20:
                        anomalies.append(
                            {
                                "product": prod,
                                "type": "stock_surge",
                                "severity": "medium",
                                "previous_stock": prev_s,
                                "current_stock": cur_s,
                                "change_pct": round(pct, 1),
                                "explanation": (
                                    f"Inventory jumped by {pct:+.1f}% ({int(prev_s)} -> {int(cur_s)} units) "
                                    f"since the previous snapshot; verify bulk restock or count accuracy."
                                ),
                            }
                        )

    # Structural inventory anomalies (severe overstock vs sales velocity or high stockout velocity gap)
    for _, row in catalog.iterrows():
        prod = str(row["product"])
        stock = float(row["current_stock"])
        reorder = float(row["reorder_level"])
        v = vel_map.get(prod, {"avg_30": 0.0, "avg_7": 0.0, "avg_prior": 0.0, "qty_30": 0.0, "prod_span_days": 30})
        avg_30 = v["avg_30"]

        if v["prod_span_days"] >= 21 and stock >= max(30.0, reorder * 3.0) and avg_30 > 0:
            days_supply = stock / avg_30
            if days_supply >= 180:
                anomalies.append(
                    {
                        "product": prod,
                        "type": "excess_accumulation",
                        "severity": "medium",
                        "previous_stock": None,
                        "current_stock": stock,
                        "change_pct": round((stock / max(1.0, reorder) - 1.0) * 100.0, 1),
                        "explanation": (
                            f"Holding {int(stock)} units ({days_supply:.0f} days of supply at {avg_30:.2f}/day), "
                            f"over 3x the reorder threshold ({int(reorder)} units)."
                        ),
                    }
                )
        elif v["avg_prior"] > 0.1 and v["avg_7"] >= v["avg_prior"] * 1.6 and stock <= reorder * 1.5:
            anomalies.append(
                {
                    "product": prod,
                    "type": "accelerated_depletion",
                    "severity": "high",
                    "previous_stock": None,
                    "current_stock": stock,
                    "change_pct": round(((v["avg_7"] - v["avg_prior"]) / v["avg_prior"]) * 100.0, 1),
                    "explanation": (
                        f"Stock depletion accelerated {((v['avg_7'] / v['avg_prior']) - 1) * 100:.0f}% "
                        f"over the past 7 days, leaving only {int(stock)} units."
                    ),
                }
            )

    return anomalies[:12]


def get_stock_alerts(db_path: Path | None = None) -> dict:
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    catalog = _merge_catalog(inv_df, prod_df)
    vel_map = _compute_product_velocity(sales_df)
    inv_anomalies = detect_inventory_anomalies(db_path)

    alerts: list[dict] = []

    for _, row in catalog.iterrows():
        product = str(row["product"])
        category = str(row["category"])
        stock = float(row["current_stock"])
        reorder = float(row["reorder_level"])
        unit_cost = float(row["unit_cost"])
        lead_time = int(row["supplier_lead_time"])

        v = vel_map.get(
            product,
            {
                "qty_30": 0.0,
                "qty_7": 0.0,
                "avg_30": 0.0,
                "avg_7": 0.0,
                "avg_prior": 0.0,
                "overall_daily": 0.0,
                "prod_span_days": 30,
            },
        )

        effective_daily = max(v["avg_7"] * 0.6 + v["avg_30"] * 0.4, v["overall_daily"] * 0.5)
        days_left = (stock / effective_daily) if effective_daily > 0.01 else None

        is_surge = (
            v["avg_prior"] > 0.1
            and v["avg_7"] >= v["avg_prior"] * 1.6
            and v["qty_7"] >= 10
            and days_left is not None
            and days_left <= max(lead_time * 1.75, 14)
        )

        if stock <= 0:
            alerts.append(
                {
                    "product": product,
                    "category": category,
                    "alert_type": "stockout_imminent",
                    "priority": "critical",
                    "priority_score": 100,
                    "current_stock": stock,
                    "reorder_level": reorder,
                    "lead_time": lead_time,
                    "avg_daily_demand": round(effective_daily, 2),
                    "recent_7d_demand": round(v["avg_7"], 2),
                    "days_until_stockout": 0.0,
                    "status_label": "Out of Stock",
                    "message": f"Current stock is 0 units while reorder threshold is {int(reorder)} units.",
                    "action_summary": f"Place emergency purchase order immediately (lead time: {lead_time} days).",
                }
            )
            continue

        if is_surge:
            alerts.append(
                {
                    "product": product,
                    "category": category,
                    "alert_type": "unexpected_shortage",
                    "priority": "critical" if (days_left is not None and days_left <= lead_time) else "high",
                    "priority_score": 95 if (days_left is not None and days_left <= lead_time) else 85,
                    "current_stock": stock,
                    "reorder_level": reorder,
                    "lead_time": lead_time,
                    "avg_daily_demand": round(effective_daily, 2),
                    "recent_7d_demand": round(v["avg_7"], 2),
                    "days_until_stockout": round(days_left, 1) if days_left is not None else None,
                    "status_label": "Unexpected Shortage Risk",
                    "message": (
                        f"Recent 7-day sales velocity jumped to {v['avg_7']:.1f} units/day "
                        f"(up from {v['avg_prior']:.1f}/day earlier). At this pace, {int(stock)} units "
                        f"will deplete in ~{days_left:.1f} days vs a {lead_time}-day supplier lead time."
                    ),
                    "action_summary": "Expedite supplier replenishment before sudden demand depletes remaining stock.",
                }
            )
            continue

        if days_left is not None and days_left <= lead_time:
            alerts.append(
                {
                    "product": product,
                    "category": category,
                    "alert_type": "stockout_imminent",
                    "priority": "critical",
                    "priority_score": 92,
                    "current_stock": stock,
                    "reorder_level": reorder,
                    "lead_time": lead_time,
                    "avg_daily_demand": round(effective_daily, 2),
                    "recent_7d_demand": round(v["avg_7"], 2),
                    "days_until_stockout": round(days_left, 1),
                    "status_label": "Imminent Stockout",
                    "message": (
                        f"Only {days_left:.1f} days of stock left ({int(stock)} units at {effective_daily:.1f}/day), "
                        f"which is shorter than the {lead_time}-day supplier lead time."
                    ),
                    "action_summary": f"Order immediately; new stock will take {lead_time} days to arrive.",
                }
            )
            continue

        if stock <= reorder:
            alerts.append(
                {
                    "product": product,
                    "category": category,
                    "alert_type": "low_stock",
                    "priority": "high",
                    "priority_score": 75,
                    "current_stock": stock,
                    "reorder_level": reorder,
                    "lead_time": lead_time,
                    "avg_daily_demand": round(effective_daily, 2),
                    "recent_7d_demand": round(v["avg_7"], 2),
                    "days_until_stockout": round(days_left, 1) if days_left is not None else None,
                    "status_label": "Below Reorder Level",
                    "message": (
                        f"Stock ({int(stock)} units) has dropped at or below the reorder level ({int(reorder)} units)."
                    ),
                    "action_summary": "Schedule replenishment order in next procurement cycle.",
                }
            )
            continue

        if v["prod_span_days"] >= 21 and v["qty_30"] <= 2 and stock >= max(15.0, reorder * 1.3):
            capital = stock * unit_cost
            alerts.append(
                {
                    "product": product,
                    "category": category,
                    "alert_type": "slow_moving",
                    "priority": "watch",
                    "priority_score": 50,
                    "current_stock": stock,
                    "reorder_level": reorder,
                    "lead_time": lead_time,
                    "avg_daily_demand": round(v["avg_30"], 2),
                    "recent_7d_demand": round(v["avg_7"], 2),
                    "days_until_stockout": round(days_left, 1) if days_left is not None else None,
                    "status_label": "Slow-Moving Stock",
                    "message": (
                        f"Only {int(v['qty_30'])} unit(s) sold in the past 30 days while holding {int(stock)} units "
                        f"({format_inr(capital)} in inventory cost)."
                    ),
                    "action_summary": "Pause reordering and run bundle or clearance promotions to free capital.",
                }
            )

    alerts.sort(key=lambda a: a["priority_score"], reverse=True)

    critical_count = sum(1 for a in alerts if a["priority"] == "critical")
    high_count = sum(1 for a in alerts if a["priority"] == "high")
    unexpected_count = sum(1 for a in alerts if a["alert_type"] == "unexpected_shortage")
    slow_count = sum(1 for a in alerts if a["alert_type"] == "slow_moving")

    return {
        "summary": {
            "critical_count": critical_count,
            "high_count": high_count,
            "unexpected_shortage_count": unexpected_count,
            "slow_moving_count": slow_count,
            "urgent_total": critical_count + high_count,
            "inventory_anomalies_count": len(inv_anomalies),
        },
        "alerts": alerts,
        "inventory_anomalies": inv_anomalies,
    }


def get_purchase_recommendations(db_path: Path | None = None) -> dict:
    """
    Calculate optimal purchase quantities connected to supplier profiles & pending POs.
    """
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    catalog = _merge_catalog(inv_df, prod_df)
    vel_map = _compute_product_velocity(sales_df)
    supplier_lookup = get_product_supplier_lookup(db_path)

    recommendations: list[dict] = []
    coverage_cycle_days = 21

    for _, row in catalog.iterrows():
        product = str(row["product"])
        category = str(row["category"])
        stock = float(row["current_stock"])
        reorder = float(row["reorder_level"])
        unit_cost = float(row["unit_cost"])
        inv_lead_time = int(row["supplier_lead_time"])

        sup = supplier_lookup.get(product, {})
        lead_time = int(sup.get("lead_time_days") or inv_lead_time)
        pending_qty = float(sup.get("pending_po_qty") or 0.0)

        v = vel_map.get(
            product,
            {"avg_30": 0.0, "avg_7": 0.0, "overall_daily": 0.0, "qty_30": 0.0},
        )
        avg_daily = max(v["avg_7"] * 0.55 + v["avg_30"] * 0.45, v["overall_daily"] * 0.6)
        days_left = (stock / avg_daily) if avg_daily > 0.01 else None

        if v.get("qty_30", 0) <= 2 and stock > reorder:
            continue

        lead_demand = avg_daily * lead_time
        cycle_demand = avg_daily * coverage_cycle_days
        safety_stock = max(reorder * 0.5, math.ceil(avg_daily * max(3, lead_time * 0.5)))

        target_position = max(reorder + cycle_demand * 0.5, lead_demand + cycle_demand + safety_stock)
        net_needed = target_position - stock

        needs_reorder = (
            stock <= reorder
            or (days_left is not None and days_left <= lead_time + 10)
        )

        if not needs_reorder or net_needed <= 0:
            continue

        rec_qty = max(1, int(math.ceil(net_needed)))
        est_cost = round(rec_qty * unit_cost, 2)

        if stock <= 0 or (days_left is not None and days_left <= lead_time):
            priority = "Critical"
            prio_rank = 4
        elif stock <= reorder:
            priority = "High"
            prio_rank = 3
        elif days_left is not None and days_left <= lead_time + 7:
            priority = "Medium"
            prio_rank = 2
        else:
            priority = "Low"
            prio_rank = 1

        pending_note = (
            f" Note: {int(pending_qty)} units already on {sup.get('pending_po_status')} order ({sup.get('pending_po_number')})."
            if pending_qty > 0
            else ""
        )

        explanation = (
            f"Current stock ({int(stock)} units) vs demand of {avg_daily:.2f} units/day "
            f"with a {lead_time}-day supplier lead time. Ordering {rec_qty} units covers "
            f"{lead_time} days of lead-time consumption ({math.ceil(lead_demand)} units), "
            f"a {coverage_cycle_days}-day operating cycle, and a {int(safety_stock)}-unit safety buffer.{pending_note}"
        )

        avg_selling_price = 0.0
        if not sales_df.empty:
            p_rows = sales_df[sales_df["product"] == product]
            if not p_rows.empty:
                avg_selling_price = float(p_rows["selling_price"].mean())
        protected_rev = round(rec_qty * avg_selling_price, 2) if avg_selling_price > 0 else None

        data_days = int(sales_df[sales_df["product"] == product]["date"].nunique()) if not sales_df.empty else 0
        confidence_note = (
            f"High data backing ({data_days} active sales days recorded)."
            if data_days >= 20
            else (
                f"Moderate data backing ({data_days} active sales days); monitor closely after restock."
                if data_days >= 7
                else f"Limited sales history ({data_days} day(s)); recommendation relies mainly on reorder threshold ({int(reorder)} units)."
            )
        )
        if unit_cost <= 0:
            confidence_note += " Unit cost is ₹0/missing, so estimated purchase cost is ₹0."

        decision_explainer = {
            "what": f"Order {rec_qty} units of {product} from {sup.get('supplier_name', 'assigned supplier')}.",
            "why": (
                f"Stock ({int(stock)} units) is {'below' if stock <= reorder else 'approaching'} reorder level ({int(reorder)}) "
                f"with ~{days_left:.1f} days of supply left vs a {lead_time}-day delivery time."
                if days_left is not None
                else f"Stock ({int(stock)} units) is at or below reorder threshold ({int(reorder)} units)."
            ),
            "supporting_data": [
                f"Current stock: {int(stock)} units (reorder threshold: {int(reorder)})",
                f"Weighted demand rate: {avg_daily:.2f} units/day (7d avg: {v['avg_7']:.2f}/day, 30d avg: {v['avg_30']:.2f}/day)",
                f"Supplier lead time: {lead_time} days | Safety buffer: {int(safety_stock)} units",
                f"Open POs: {int(pending_qty)} units ({sup.get('pending_po_number')})" if pending_qty > 0 else "Open POs: None pending",
            ],
            "expected_impact": (
                f"Prevents stockouts over the next {lead_time + coverage_cycle_days} days"
                + (f", protecting ~{format_inr(protected_rev)} in potential sales" if protected_rev else "")
                + f" for an estimated purchase spend of {format_inr(est_cost)}."
            ),
            "confidence_and_limitations": confidence_note,
        }

        recommendations.append(
            {
                "product": product,
                "category": category,
                "priority": priority,
                "_rank": prio_rank,
                "current_stock": round(stock, 1),
                "reorder_level": round(reorder, 1),
                "lead_time": lead_time,
                "avg_daily_demand": round(avg_daily, 2),
                "safety_stock": int(safety_stock),
                "recommended_qty": rec_qty,
                "unit_cost": round(unit_cost, 2),
                "estimated_cost": est_cost,
                "days_until_stockout": round(days_left, 1) if days_left is not None else None,
                "supplier_id": sup.get("supplier_id"),
                "supplier_name": sup.get("supplier_name", "Unassigned Supplier"),
                "supplier_contact": sup.get("contact_person", ""),
                "supplier_email": sup.get("email", ""),
                "pending_po_qty": pending_qty,
                "pending_po_number": sup.get("pending_po_number"),
                "pending_po_status": sup.get("pending_po_status"),
                "explanation": explanation,
                "decision_explainer": decision_explainer,
            }
        )

    recommendations.sort(key=lambda r: (r["_rank"], r["recommended_qty"]), reverse=True)
    for r in recommendations:
        r.pop("_rank", None)

    return {
        "summary": {
            "total_recommendations": len(recommendations),
            "critical_reorders": sum(1 for r in recommendations if r["priority"] == "Critical"),
            "total_recommended_units": sum(r["recommended_qty"] for r in recommendations),
            "estimated_total_cost": round(sum(r["estimated_cost"] for r in recommendations), 2),
        },
        "recommendations": recommendations,
    }

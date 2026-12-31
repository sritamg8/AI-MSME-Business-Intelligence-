"""Supplier Management & Purchase Order Tracking Service."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from backend.database import db_session, get_connection, log_activity
from backend.services.currency import format_inr


def list_suppliers_and_orders(db_path: Path | None = None) -> dict:
    with get_connection(db_path) as conn:
        sup_rows = conn.execute(
            """
            SELECT s.id, s.name, s.contact_person, s.email, s.phone,
                   s.lead_time_days, s.rating, s.notes,
                   COUNT(DISTINCT ps.product) AS assigned_products
            FROM suppliers s
            LEFT JOIN product_suppliers ps ON ps.supplier_id = s.id
            GROUP BY s.id
            ORDER BY s.name ASC
            """
        ).fetchall()

        map_rows = conn.execute(
            """
            SELECT ps.product, ps.supplier_id, s.name AS supplier_name, s.lead_time_days
            FROM product_suppliers ps
            JOIN suppliers s ON s.id = ps.supplier_id
            ORDER BY ps.product ASC
            """
        ).fetchall()

        po_rows = conn.execute(
            """
            SELECT po.id, po.po_number, po.supplier_id, s.name AS supplier_name,
                   po.product, po.quantity, po.unit_cost, po.total_cost,
                   po.status, po.order_date, po.expected_date, po.received_date, po.notes
            FROM purchase_orders po
            JOIN suppliers s ON s.id = po.supplier_id
            ORDER BY po.order_date DESC, po.id DESC
            """
        ).fetchall()

    suppliers = []
    product_mappings = [dict(r) for r in map_rows]
    orders = [dict(r) for r in po_rows]

    # Compute transparent Supplier Reliability Score from actual completed POs
    for s_row in sup_rows:
        sup = dict(s_row)
        sup_orders = [o for o in orders if o["supplier_id"] == sup["id"] and o["status"] == "Received"]
        completed_count = len(sup_orders)
        on_time = 0
        late = 0
        delivery_days_list = []
        delay_days_list = []

        for o in sup_orders:
            try:
                od = date.fromisoformat(str(o["order_date"]))
                ed = date.fromisoformat(str(o["expected_date"]))
                rd = date.fromisoformat(str(o["received_date"]))
                actual_days = max(0, (rd - od).days)
                delay = max(0, (rd - ed).days)
                delivery_days_list.append(actual_days)
                delay_days_list.append(delay)
                if rd <= ed:
                    on_time += 1
                else:
                    late += 1
            except Exception:
                continue

        valid_deliveries = len(delivery_days_list)
        if valid_deliveries >= 2:
            on_time_rate = on_time / valid_deliveries
            avg_actual = sum(delivery_days_list) / valid_deliveries
            avg_delay = sum(delay_days_list) / valid_deliveries
            # Transparent formula: 70% on-time rate + 30% timeliness vs quoted lead time
            delay_penalty = min(30.0, avg_delay * 6.0)
            score = round(max(0.0, min(100.0, on_time_rate * 70.0 + (30.0 - delay_penalty))), 1)
            sup["reliability_sufficient"] = True
            sup["reliability_score"] = score
            sup["reliability_label"] = "Highly Reliable" if score >= 85 else ("Reliable" if score >= 65 else "Frequent Delays")
            sup["avg_actual_delivery_days"] = round(avg_actual, 1)
            sup["avg_delay_days"] = round(avg_delay, 1)
        else:
            sup["reliability_sufficient"] = False
            sup["reliability_score"] = None
            sup["reliability_label"] = "Insufficient History"
            sup["avg_actual_delivery_days"] = None
            sup["avg_delay_days"] = None

        sup["completed_orders"] = completed_count
        sup["on_time_deliveries"] = on_time
        sup["late_deliveries"] = late
        suppliers.append(sup)

    pending_orders = [o for o in orders if o["status"] in ("Pending", "In Transit")]
    received_orders = [o for o in orders if o["status"] == "Received"]

    return {
        "summary": {
            "total_suppliers": len(suppliers),
            "pending_orders_count": len(pending_orders),
            "pending_orders_value": round(sum(float(o["total_cost"]) for o in pending_orders), 2),
            "completed_orders_count": len(received_orders),
        },
        "suppliers": suppliers,
        "product_mappings": product_mappings,
        "purchase_orders": orders,
    }


def get_product_supplier_lookup(db_path: Path | None = None) -> dict[str, dict]:
    """Return {product: {supplier_id, supplier_name, contact_person, email, lead_time_days, pending_qty, pending_po}}."""
    with get_connection(db_path) as conn:
        mappings = conn.execute(
            """
            SELECT ps.product, s.id AS supplier_id, s.name AS supplier_name,
                   s.contact_person, s.email, s.phone, s.lead_time_days
            FROM product_suppliers ps
            JOIN suppliers s ON s.id = ps.supplier_id
            """
        ).fetchall()

        open_pos = conn.execute(
            """
            SELECT product, po_number, quantity, status, expected_date
            FROM purchase_orders
            WHERE status IN ('Pending', 'In Transit')
            ORDER BY id DESC
            """
        ).fetchall()

    po_by_prod: dict[str, dict] = {}
    for po in open_pos:
        prod = po["product"]
        if prod not in po_by_prod:
            po_by_prod[prod] = {
                "pending_po_number": po["po_number"],
                "pending_po_qty": float(po["quantity"]),
                "pending_po_status": po["status"],
                "pending_expected_date": po["expected_date"],
            }
        else:
            po_by_prod[prod]["pending_po_qty"] += float(po["quantity"])

    lookup: dict[str, dict] = {}
    for m in mappings:
        prod = m["product"]
        entry = dict(m)
        entry.update(po_by_prod.get(prod, {}))
        lookup[prod] = entry

    # Ensure open POs on unmapped products still surface
    for prod, po_info in po_by_prod.items():
        if prod not in lookup:
            lookup[prod] = dict(po_info)

    return lookup


def create_supplier(data: dict, db_path: Path | None = None) -> dict:
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Supplier name is required.")

    contact = str(data.get("contact_person", "")).strip()
    email = str(data.get("email", "")).strip()
    phone = str(data.get("phone", "")).strip()
    lead_time = int(data.get("lead_time_days", 7))
    if lead_time < 0:
        raise ValueError("Lead time days cannot be negative.")
    rating = float(data.get("rating", 4.5))
    notes = str(data.get("notes", "")).strip()

    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO suppliers (name, contact_person, email, phone, lead_time_days, rating, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, contact, email, phone, lead_time, rating, notes),
        )
        sup_id = cur.lastrowid
        assign_products = data.get("products") or []
        for prod in assign_products:
            conn.execute(
                "INSERT OR REPLACE INTO product_suppliers (product, supplier_id) VALUES (?, ?)",
                (str(prod), sup_id),
            )
        log_activity(conn, "insight", f"Added Supplier: {name}", f"Lead time: {lead_time} days.")

    return {"id": sup_id, "name": name, "lead_time_days": lead_time}


def assign_product_supplier(product: str, supplier_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO product_suppliers (product, supplier_id) VALUES (?, ?)",
            (product, int(supplier_id)),
        )


def create_purchase_order(data: dict, db_path: Path | None = None) -> dict:
    product = str(data.get("product", "")).strip()
    if not product:
        raise ValueError("Product is required for a purchase order.")

    quantity = float(data.get("quantity", 0))
    if quantity <= 0:
        raise ValueError("Order quantity must be greater than zero.")

    with db_session(db_path) as conn:
        inv_row = conn.execute(
            "SELECT unit_cost, supplier_lead_time FROM inventory WHERE product = ?",
            (product,),
        ).fetchone()

        unit_cost = float(data["unit_cost"]) if data.get("unit_cost") is not None else (float(inv_row["unit_cost"]) if inv_row else 0.0)
        supplier_id = data.get("supplier_id")

        if not supplier_id:
            map_row = conn.execute(
                "SELECT supplier_id FROM product_suppliers WHERE product = ?", (product,)
            ).fetchone()
            if map_row:
                supplier_id = map_row["supplier_id"]
            else:
                first_sup = conn.execute("SELECT id FROM suppliers ORDER BY id ASC LIMIT 1").fetchone()
                if not first_sup:
                    raise ValueError("No suppliers exist yet. Please add a supplier first.")
                supplier_id = first_sup["id"]

        sup_row = conn.execute(
            "SELECT id, name, lead_time_days FROM suppliers WHERE id = ?", (int(supplier_id),)
        ).fetchone()
        if not sup_row:
            raise ValueError("Selected supplier not found.")

        lead_days = int(sup_row["lead_time_days"])
        today = date.today()
        order_date = str(data.get("order_date") or today.isoformat())
        expected_date = str(data.get("expected_date") or (today + timedelta(days=lead_days)).isoformat())
        notes = str(data.get("notes", "")).strip()

        seq = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM purchase_orders").fetchone()[0]
        po_number = f"PO-{today.year}-{100 + int(seq)}"
        total_cost = round(quantity * unit_cost, 2)

        conn.execute(
            """
            INSERT INTO purchase_orders
            (po_number, supplier_id, product, quantity, unit_cost, total_cost, status, order_date, expected_date, received_date, notes)
            VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?, '', ?)
            """,
            (po_number, int(supplier_id), product, quantity, unit_cost, total_cost, order_date, expected_date, notes),
        )
        log_activity(
            conn,
            "insight",
            f"Created {po_number}",
            f"Ordered {int(quantity)} units of {product} from {sup_row['name']} ({format_inr(total_cost)}).",
        )

    return {
        "po_number": po_number,
        "product": product,
        "supplier_name": sup_row["name"],
        "quantity": quantity,
        "total_cost": total_cost,
        "status": "Pending",
        "expected_date": expected_date,
    }


def update_purchase_order_status(order_id: int, new_status: str, db_path: Path | None = None) -> dict:
    allowed = {"Pending", "In Transit", "Received", "Cancelled"}
    if new_status not in allowed:
        raise ValueError(f"Invalid status '{new_status}'. Allowed: {', '.join(sorted(allowed))}.")

    with db_session(db_path) as conn:
        po = conn.execute("SELECT * FROM purchase_orders WHERE id = ?", (int(order_id),)).fetchone()
        if not po:
            raise ValueError("Purchase order not found.")

        prev_status = po["status"]
        received_date = date.today().isoformat() if new_status == "Received" else po["received_date"]

        conn.execute(
            "UPDATE purchase_orders SET status = ?, received_date = ? WHERE id = ?",
            (new_status, received_date, int(order_id)),
        )

        # When transitioning to Received for the first time, add received quantity to inventory stock
        if new_status == "Received" and prev_status != "Received":
            conn.execute(
                "UPDATE inventory SET current_stock = current_stock + ? WHERE product = ?",
                (float(po["quantity"]), po["product"]),
            )
            log_activity(
                conn,
                "insight",
                f"Received {po['po_number']}",
                f"Added +{int(po['quantity'])} units of {po['product']} to inventory stock.",
            )

    return {"id": int(order_id), "po_number": po["po_number"], "status": new_status}

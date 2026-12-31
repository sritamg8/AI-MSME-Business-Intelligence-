"""Supplier Management and Purchase Order API endpoints."""

from flask import Blueprint, current_app, jsonify, request

from backend.services.suppliers import (
    assign_product_supplier,
    create_purchase_order,
    create_supplier,
    list_suppliers_and_orders,
    update_purchase_order_status,
)

supplier_bp = Blueprint("suppliers", __name__, url_prefix="/api")


@supplier_bp.get("/suppliers")
def get_suppliers():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(list_suppliers_and_orders(db_path))


@supplier_bp.post("/suppliers")
def add_supplier():
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    try:
        created = create_supplier(payload, db_path)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(created), 201


@supplier_bp.post("/suppliers/assign")
def assign_supplier():
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    product = str(payload.get("product", "")).strip()
    supplier_id = payload.get("supplier_id")
    if not product or not supplier_id:
        return jsonify({"error": "Both 'product' and 'supplier_id' are required."}), 400
    assign_product_supplier(product, int(supplier_id), db_path)
    return jsonify({"message": f"Assigned supplier to {product}."})


@supplier_bp.post("/purchase-orders")
def create_po():
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    try:
        po = create_purchase_order(payload, db_path)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(po), 201


@supplier_bp.patch("/purchase-orders/<int:order_id>")
def patch_po_status(order_id: int):
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    new_status = str(payload.get("status", "")).strip()
    try:
        updated = update_purchase_order_status(order_id, new_status, db_path)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(updated)

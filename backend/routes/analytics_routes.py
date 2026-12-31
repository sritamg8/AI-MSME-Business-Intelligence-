"""Analytics, Inventory, Date Range, and Notification Center API endpoints."""

from flask import Blueprint, current_app, jsonify, request

from backend.services.analytics import (
    get_dashboard_data,
    get_inventory_data,
    get_notifications,
    get_sales_analytics,
)

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")


@analytics_bp.get("/dashboard")
def dashboard():
    db_path = current_app.config.get("DB_PATH")
    range_key = request.args.get("range", "all")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    return jsonify(get_dashboard_data(db_path, range_key, start_date, end_date))


@analytics_bp.get("/sales")
def sales():
    db_path = current_app.config.get("DB_PATH")
    granularity = request.args.get("granularity", "daily").lower()
    if granularity not in ("daily", "weekly", "monthly"):
        granularity = "daily"
    range_key = request.args.get("range", "all")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    return jsonify(get_sales_analytics(granularity, db_path, range_key, start_date, end_date))


@analytics_bp.get("/inventory")
def inventory():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_inventory_data(db_path))


@analytics_bp.get("/notifications")
def notifications():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_notifications(db_path))

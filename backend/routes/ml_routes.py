"""ML Forecasting, Stock Alerts, and Purchase Recommendations endpoints."""

from flask import Blueprint, current_app, jsonify, request

from backend.services.forecasting import forecast_product_demand, get_forecast_products
from backend.services.inventory_ai import get_purchase_recommendations, get_stock_alerts

ml_bp = Blueprint("ml", __name__, url_prefix="/api")


@ml_bp.get("/forecasting/products")
def forecast_products():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_forecast_products(db_path))


@ml_bp.get("/forecasting")
def forecast():
    db_path = current_app.config.get("DB_PATH")
    product = request.args.get("product", "").strip()
    if not product:
        return jsonify({"error": "Missing required 'product' query parameter."}), 400
    try:
        horizon = int(request.args.get("horizon", 30))
    except ValueError:
        return jsonify({"error": "Horizon must be an integer (7, 30, or 90)."}), 400
    return jsonify(forecast_product_demand(product, horizon, db_path))


@ml_bp.get("/alerts")
def alerts():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_stock_alerts(db_path))


@ml_bp.get("/recommendations")
def recommendations():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_purchase_recommendations(db_path))

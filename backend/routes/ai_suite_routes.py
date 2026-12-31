"""Advanced AI Business Suite API Endpoints."""

from flask import Blueprint, current_app, jsonify, request

from backend.services.ai_suite import (
    create_business_event,
    delete_business_event,
    detect_profit_leakage,
    get_daily_ai_briefing,
    get_dead_stock_recovery,
    get_seasonal_intelligence,
    get_simulator_products,
    predict_cash_flow,
    run_digital_twin_simulation,
    run_what_if_simulation,
)

ai_suite_bp = Blueprint("ai_suite", __name__, url_prefix="/api/ai")


@ai_suite_bp.get("/simulator/products")
def simulator_products():
    db_path = current_app.config.get("DB_PATH")
    return jsonify({"products": get_simulator_products(db_path)})


@ai_suite_bp.post("/what-if")
def what_if():
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    try:
        return jsonify(run_what_if_simulation(payload, db_path))
    except (ValueError, TypeError) as exc:
        return jsonify({"error": str(exc)}), 400


@ai_suite_bp.get("/dead-stock")
def dead_stock():
    db_path = current_app.config.get("DB_PATH")
    try:
        days = int(request.args.get("days", 30))
        max_units = float(request.args.get("max_units", 2))
    except ValueError:
        return jsonify({"error": "Parameters 'days' and 'max_units' must be numeric."}), 400
    return jsonify(get_dead_stock_recovery(days, max_units, db_path))


@ai_suite_bp.get("/cash-flow")
def cash_flow():
    db_path = current_app.config.get("DB_PATH")
    try:
        days = int(request.args.get("days", 30))
    except ValueError:
        return jsonify({"error": "Parameter 'days' must be an integer."}), 400
    return jsonify(predict_cash_flow(days, db_path))


@ai_suite_bp.get("/seasonal")
def seasonal():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_seasonal_intelligence(db_path))


@ai_suite_bp.post("/seasonal/events")
def add_seasonal_event():
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    try:
        created = create_business_event(payload, db_path)
    except (ValueError, TypeError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(created), 201


@ai_suite_bp.delete("/seasonal/events/<int:event_id>")
def remove_seasonal_event(event_id: int):
    db_path = current_app.config.get("DB_PATH")
    delete_business_event(event_id, db_path)
    return jsonify({"deleted": event_id})


@ai_suite_bp.post("/digital-twin")
def digital_twin():
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    try:
        return jsonify(run_digital_twin_simulation(payload, db_path))
    except (ValueError, TypeError) as exc:
        return jsonify({"error": str(exc)}), 400


@ai_suite_bp.get("/profit-leakage")
def profit_leakage():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(detect_profit_leakage(db_path))


@ai_suite_bp.get("/daily-briefing")
def daily_briefing():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_daily_ai_briefing(db_path))

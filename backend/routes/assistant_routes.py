"""AI Business Assistant API endpoint."""

from flask import Blueprint, current_app, jsonify, request

from backend.services.assistant import answer_business_question

assistant_bp = Blueprint("assistant", __name__, url_prefix="/api")


@assistant_bp.post("/assistant")
def assistant_query():
    db_path = current_app.config.get("DB_PATH")
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()
    if not message:
        return jsonify({"error": "Please enter a question for the AI Business Assistant."}), 400
    return jsonify(answer_business_question(message, db_path))

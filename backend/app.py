"""Flask Application Factory for AI MSME Business Intelligence."""

from __future__ import annotations

from pathlib import Path

import click
from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_cors import CORS
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFError, CSRFProtect

from backend.config import DB_PATH, FRONTEND_DIR
from backend.database import (
    count_users,
    create_user,
    ensure_secret_key,
    get_data_source_mode,
    get_dataset_metadata,
    get_date_bounds,
    get_user_by_id,
    init_db,
)
from backend.routes.ai_suite_routes import ai_suite_bp
from backend.routes.analytics_routes import analytics_bp
from backend.routes.assistant_routes import assistant_bp
from backend.routes.auth_routes import AppUser, auth_bp
from backend.routes.ml_routes import ml_bp
from backend.routes.report_routes import report_bp
from backend.routes.supplier_routes import supplier_bp
from backend.routes.upload_routes import upload_bp

csrf = CSRFProtect()
login_manager = LoginManager()


def create_app(db_path: Path | None = None) -> Flask:
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
        template_folder=str(FRONTEND_DIR),
    )

    resolved_db = Path(db_path or DB_PATH)
    app.config["DB_PATH"] = resolved_db
    app.config["SECRET_KEY"] = ensure_secret_key(resolved_db)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["WTF_CSRF_TIME_LIMIT"] = 43200  # 12 hours

    CORS(app, supports_credentials=True)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    init_db(resolved_db, load_demo_if_empty=True)

    @login_manager.user_loader
    def load_user(user_id: str) -> AppUser | None:
        try:
            uid = int(user_id)
        except (TypeError, ValueError):
            return None
        user_dict = get_user_by_id(uid, resolved_db)
        if not user_dict or not user_dict.get("is_active"):
            return None
        return AppUser(user_dict)

    @app.before_request
    def protect_all_routes():
        if request.method == "OPTIONS":
            return None
        if request.endpoint in ("auth.login", "auth.logout") or request.path == "/static/logo.svg":
            return None
        if current_user.is_authenticated:
            return None

        if request.path.startswith("/api/") or request.is_json:
            return jsonify({"error": "Authentication required. Please log in."}), 401

        next_target = request.full_path.rstrip("?") if request.path not in ("/", "/index.html") else None
        if next_target:
            return redirect(url_for("auth.login", next=next_target))
        return redirect(url_for("auth.login"))

    @app.errorhandler(CSRFError)
    def handle_csrf_error(exc: CSRFError):
        if request.path.startswith("/api/") or request.is_json:
            return (
                jsonify({"error": "Session expired or invalid CSRF token. Please refresh and try again."}),
                400,
            )
        return (
            render_template(
                "login.html",
                error_message="Your session security token expired. Please submit the form again.",
                info_message=None,
                entered_username=(request.form.get("username") or "").strip(),
                next_url=request.form.get("next") or "",
                has_users=count_users(resolved_db) > 0,
            ),
            400,
        )

    app.register_blueprint(auth_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(ml_bp)
    app.register_blueprint(assistant_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(supplier_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(ai_suite_bp)

    @app.get("/api/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "data_source": get_data_source_mode(resolved_db),
                "datasets": get_dataset_metadata(resolved_db),
                "date_bounds": get_date_bounds(resolved_db),
            }
        )

    @app.get("/")
    @app.get("/index.html")
    def index():
        return render_template("index.html")

    @app.cli.command("create-user")
    @click.option("--username", prompt="Username", help="Shop login username")
    @click.option("--full-name", default="", help="Optional full name displayed in header")
    @click.option("--password", prompt="Password", hide_input=True, confirmation_prompt=True)
    def cli_create_user(username: str, full_name: str, password: str) -> None:
        """Create a shop-owner account in SQLite without writing passwords in code."""
        try:
            created = create_user(username, password, full_name=full_name, db_path=resolved_db)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(f"Created user '{created['username']}' (role: {created['role']}) in {resolved_db}.")

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=5000, debug=True)

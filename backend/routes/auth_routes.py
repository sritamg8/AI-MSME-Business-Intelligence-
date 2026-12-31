"""Authentication routes, Flask-Login user wrapper, and session endpoints."""

from __future__ import annotations

from urllib.parse import urlparse

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, url_for
from flask_login import UserMixin, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf

from backend.database import count_users, verify_user

auth_bp = Blueprint("auth", __name__)


class AppUser(UserMixin):
    """Flask-Login user model backed by SQLite users table."""

    def __init__(self, user_dict: dict) -> None:
        self.id = str(user_dict["id"])
        self.username = user_dict["username"]
        self.full_name = user_dict.get("full_name") or user_dict["username"]
        self.role = user_dict.get("role", "owner")
        self._active = bool(user_dict.get("is_active", True))

    @property
    def is_active(self) -> bool:
        return self._active


def _safe_next_url(next_target: str | None) -> str:
    if not next_target:
        return url_for("index")
    parsed = urlparse(next_target)
    # Allow only local relative paths to prevent open redirects
    if parsed.scheme or parsed.netloc or not next_target.startswith("/"):
        return url_for("index")
    if next_target.startswith("/login") or next_target.startswith("/logout"):
        return url_for("index")
    return next_target


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    db_path = current_app.config.get("DB_PATH")
    next_url = request.args.get("next") or request.form.get("next") or ""

    if current_user.is_authenticated:
        return redirect(_safe_next_url(next_url))

    error_message = None
    info_message = "You have been logged out safely." if request.args.get("logged_out") == "1" else None
    entered_username = ""

    if request.method == "POST":
        entered_username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        if not entered_username and not password:
            error_message = "Please enter both your username and password."
        elif not entered_username:
            error_message = "Please enter your username."
        elif not password:
            error_message = "Please enter your password."
        else:
            user_dict = verify_user(entered_username, password, db_path)
            if not user_dict:
                error_message = "Wrong username or password. Please check and try again."
            else:
                login_user(AppUser(user_dict), remember=bool(request.form.get("remember")))
                return redirect(_safe_next_url(next_url))

        return (
            render_template(
                "login.html",
                error_message=error_message,
                info_message=None,
                entered_username=entered_username,
                next_url=next_url,
                has_users=count_users(db_path) > 0,
            ),
            401,
        )

    return render_template(
        "login.html",
        error_message=error_message,
        info_message=info_message,
        entered_username=entered_username,
        next_url=next_url,
        has_users=count_users(db_path) > 0,
    )


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    if request.accept_mimetypes.best == "application/json" and not request.form:
        return jsonify({"message": "Logged out successfully."})
    return redirect(url_for("auth.login", logged_out="1"))


@auth_bp.get("/api/auth/me")
@login_required
def current_profile():
    return jsonify(
        {
            "authenticated": True,
            "username": current_user.username,
            "full_name": current_user.full_name,
            "role": current_user.role,
            "csrf_token": generate_csrf(),
        }
    )

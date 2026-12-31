"""CLI utility to manage MSME Business Intelligence shop accounts without hardcoded passwords."""

from __future__ import annotations

import argparse
from getpass import getpass
from pathlib import Path
import sys

from backend.config import DB_PATH
from backend.database import create_user, init_db


def prompt_and_create_user(
    username: str | None = None,
    full_name: str | None = None,
    db_path: Path | None = None,
) -> dict:
    """Interactively prompt for credentials via terminal without writing passwords in code."""
    target_db = Path(db_path or DB_PATH)
    init_db(target_db, load_demo_if_empty=True)

    resolved_username = (username or input("Shop username (e.g. owner): ")).strip()
    if not resolved_username:
        raise ValueError("Username is required.")

    resolved_name = (
        full_name
        if full_name is not None
        else input(f"Full name [{resolved_username}]: ").strip() or resolved_username
    )

    password = getpass("Password (hidden): ")
    confirm = getpass("Confirm password: ")
    if password != confirm:
        raise ValueError("Passwords do not match.")

    return create_user(resolved_username, password, full_name=resolved_name, db_path=target_db)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage users for AI MSME Business Intelligence")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create-user", help="Create a shop-owner user in SQLite")
    create_parser.add_argument("--username", help="Login username")
    create_parser.add_argument("--full-name", default=None, help="Display name for header/profile")
    create_parser.add_argument("--db-path", default=None, help="Optional custom SQLite DB path")

    args = parser.parse_args(argv)
    if args.command == "create-user":
        try:
            user = prompt_and_create_user(
                username=args.username,
                full_name=args.full_name,
                db_path=Path(args.db_path) if args.db_path else None,
            )
            print(f"Created user '{user['username']}' (name: {user['full_name']}) in SQLite.")
            return 0
        except (ValueError, KeyboardInterrupt) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

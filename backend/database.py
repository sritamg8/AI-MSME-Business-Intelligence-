"""SQLite database management, schema initialization, and Pandas loaders."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import secrets
import sqlite3
from typing import Iterator

import pandas as pd
from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import DB_PATH, SAMPLE_DATA_DIR


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = Path(db_path or DB_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None, load_demo_if_empty: bool = True) -> None:
    """Create tables if needed and seed demonstration data on first launch."""
    with db_session(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL UNIQUE,
                product_category TEXT NOT NULL,
                product_attributes TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product TEXT NOT NULL UNIQUE,
                current_stock REAL NOT NULL,
                reorder_level REAL NOT NULL,
                unit_cost REAL NOT NULL,
                supplier_lead_time INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_date TEXT NOT NULL,
                product TEXT NOT NULL,
                quantity REAL NOT NULL,
                selling_price REAL NOT NULL,
                sales_value REAL NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(sale_date);
            CREATE INDEX IF NOT EXISTS idx_sales_product ON sales(product);

            CREATE TABLE IF NOT EXISTS dataset_metadata (
                dataset_key TEXT PRIMARY KEY,
                source_type TEXT NOT NULL,
                filename TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                title TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS suppliers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                contact_person TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                lead_time_days INTEGER NOT NULL DEFAULT 7,
                rating REAL NOT NULL DEFAULT 4.5,
                notes TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS product_suppliers (
                product TEXT PRIMARY KEY,
                supplier_id INTEGER NOT NULL,
                FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS purchase_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                po_number TEXT NOT NULL UNIQUE,
                supplier_id INTEGER NOT NULL,
                product TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit_cost REAL NOT NULL,
                total_cost REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                order_date TEXT NOT NULL,
                expected_date TEXT NOT NULL,
                received_date TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS inventory_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id INTEGER NOT NULL,
                captured_at TEXT NOT NULL,
                product TEXT NOT NULL,
                current_stock REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS business_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                event_date TEXT NOT NULL,
                duration_days INTEGER NOT NULL DEFAULT 7,
                category TEXT NOT NULL DEFAULT 'All Categories',
                expected_lift_pct REAL NOT NULL DEFAULT 25.0,
                notes TEXT NOT NULL DEFAULT '',
                is_custom INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'owner',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            """
        )

        if load_demo_if_empty:
            existing = conn.execute("SELECT COUNT(*) FROM dataset_metadata").fetchone()[0]
            if existing == 0:
                seed_demo_data(conn)
            else:
                if conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0] == 0:
                    seed_demo_suppliers(conn)
                elif conn.execute("SELECT COUNT(*) FROM purchase_orders WHERE status = 'Received'").fetchone()[0] < 5:
                    seed_demo_suppliers(conn)
                if conn.execute("SELECT COUNT(*) FROM business_events").fetchone()[0] == 0:
                    seed_demo_events(conn)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def seed_demo_data(conn: sqlite3.Connection) -> None:
    """Load synthetic demonstration CSVs into SQLite."""
    from backend.services.csv_validator import validate_and_parse_csv

    for key, filename in [
        ("products", "Products.csv"),
        ("inventory", "Inventory.csv"),
        ("sales", "Sales.csv"),
    ]:
        path = SAMPLE_DATA_DIR / filename
        if not path.exists():
            continue
        raw_bytes = path.read_bytes()
        df, errors = validate_and_parse_csv(key, raw_bytes, filename)
        if errors or df is None:
            raise RuntimeError(f"Sample dataset {filename} failed validation: {errors}")
        replace_table(conn, key, df, source_type="demo", filename=filename)

    seed_demo_suppliers(conn)
    seed_demo_events(conn)

    log_activity(
        conn,
        "upload",
        "Loaded Demonstration Dataset",
        "Synthetic MSME dataset (Sales, Inventory, Products, Suppliers) initialized.",
    )


def seed_demo_events(conn: sqlite3.Connection) -> None:
    """Seed festival and seasonal business calendar events."""
    conn.execute("DELETE FROM business_events")
    events = [
        ("Year-End Holiday & Corporate Gifting", "2026-12-20", 12, "All Categories", 32.0, "High B2B + retail demand for peripherals and smart accessories", 0),
        ("New Year Office Refresh", "2027-01-04", 10, "Office Equipment", 24.0, "Annual corporate IT & workstation upgrades", 0),
        ("Festive Tech & Electronics Week", "2026-11-01", 7, "Peripherals", 28.0, "Historical seasonal spike observed in early November", 0),
        ("Q1 Fiscal Procurement Peak", "2027-02-15", 14, "Networking", 18.0, "SME infrastructure expansion window", 0),
    ]
    conn.executemany(
        """
        INSERT INTO business_events (name, event_date, duration_days, category, expected_lift_pct, notes, is_custom)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        events,
    )


def seed_demo_suppliers(conn: sqlite3.Connection) -> None:
    """Seed realistic demonstration suppliers, product mappings, and purchase orders."""
    conn.execute("DELETE FROM purchase_orders")
    conn.execute("DELETE FROM product_suppliers")
    conn.execute("DELETE FROM suppliers")

    demo_suppliers = [
        ("Apex Peripherals Supply Co.", "Rohan Mehta", "orders@apexperipherals.example", "+1-555-0142", 5, 4.8, "Primary vendor for mice, keyboards, webcams"),
        ("Pacific SmartTech Imports", "Elena Chen", "procurement@pacificsmart.example", "+1-555-0188", 7, 4.6, "USB-C hubs, stands, smart accessories"),
        ("Summit Office Solutions", "David Miller", "sales@summitoffice.example", "+1-555-0219", 10, 4.5, "Monitors, thermal printers, barcode scanners, safes"),
        ("NetCore Hardware Distributors", "Priya Nair", "dispatch@netcore.example", "+1-555-0274", 6, 4.7, "Routers, switches, Cat6 cabling"),
        ("VoltEdge Power & Storage", "Marcus Brooks", "supply@voltedge.example", "+1-555-0311", 6, 4.9, "NVMe SSDs, GaN chargers, UPS backups"),
    ]
    conn.executemany(
        """
        INSERT INTO suppliers (name, contact_person, email, phone, lead_time_days, rating, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        demo_suppliers,
    )

    sup_rows = conn.execute("SELECT id, name FROM suppliers").fetchall()
    sup_by_name = {r["name"]: r["id"] for r in sup_rows}

    category_supplier_map = {
        "Peripherals": sup_by_name["Apex Peripherals Supply Co."],
        "Smart Accessories": sup_by_name["Pacific SmartTech Imports"],
        "Office Equipment": sup_by_name["Summit Office Solutions"],
        "Networking": sup_by_name["NetCore Hardware Distributors"],
        "Storage & Power": sup_by_name["VoltEdge Power & Storage"],
    }

    prod_rows = conn.execute("SELECT product_name, product_category FROM products").fetchall()
    for p in prod_rows:
        sup_id = category_supplier_map.get(p["product_category"], sup_by_name["Apex Peripherals Supply Co."])
        conn.execute(
            "INSERT OR REPLACE INTO product_suppliers (product, supplier_id) VALUES (?, ?)",
            (p["product_name"], sup_id),
        )

    demo_orders = [
        ("PO-2026-091", sup_by_name["Apex Peripherals Supply Co."], "Mechanical Keyboard Pro", 40, 2100.00, 84000.00, "Received", "2026-09-10", "2026-09-15", "2026-09-15", "On-time restock"),
        ("PO-2026-092", sup_by_name["Apex Peripherals Supply Co."], "1080p Webcam HD", 50, 1050.00, 52500.00, "Received", "2026-10-08", "2026-10-13", "2026-10-13", "On-time delivery"),
        ("PO-2026-093", sup_by_name["Pacific SmartTech Imports"], "USB-C Multiport Hub", 70, 1150.00, 80500.00, "Received", "2026-09-18", "2026-09-25", "2026-09-27", "2 days customs delay"),
        ("PO-2026-094", sup_by_name["Pacific SmartTech Imports"], "Laptop Aluminum Stand", 60, 650.00, 39000.00, "Received", "2026-10-20", "2026-10-27", "2026-10-27", "On-time delivery"),
        ("PO-2026-095", sup_by_name["Summit Office Solutions"], "Thermal Receipt Printer", 25, 3400.00, 85000.00, "Received", "2026-09-22", "2026-10-02", "2026-10-05", "3 days freight delay"),
        ("PO-2026-096", sup_by_name["Summit Office Solutions"], "Laser Barcode Scanner", 20, 2250.00, 45000.00, "Received", "2026-10-25", "2026-11-04", "2026-11-06", "2 days carrier delay"),
        ("PO-2026-097", sup_by_name["NetCore Hardware Distributors"], "8-Port Gigabit Switch", 40, 1100.00, 44000.00, "Received", "2026-10-02", "2026-10-08", "2026-10-08", "On-time delivery"),
        ("PO-2026-098", sup_by_name["NetCore Hardware Distributors"], "Cat6 Ethernet Cable Pack", 80, 480.00, 38400.00, "Received", "2026-11-05", "2026-11-11", "2026-11-12", "1 day late"),
        ("PO-2026-099", sup_by_name["VoltEdge Power & Storage"], "1TB Portable NVMe SSD", 35, 3950.00, 138250.00, "Received", "2026-10-14", "2026-10-20", "2026-10-20", "On-time delivery"),
        ("PO-2026-101", sup_by_name["Apex Peripherals Supply Co."], "Wireless Ergonomic Mouse", 80, 720.00, 57600.00, "Received", "2026-11-12", "2026-11-17", "2026-11-17", "Monthly restock batch"),
        ("PO-2026-102", sup_by_name["VoltEdge Power & Storage"], "65W GaN Fast Charger", 100, 890.00, 89000.00, "Received", "2026-11-24", "2026-11-28", "2026-11-28", "Holiday demand prep"),
        ("PO-2026-103", sup_by_name["Summit Office Solutions"], "27-Inch IPS Monitor", 18, 10500.00, 189000.00, "In Transit", "2026-12-08", "2026-12-18", "", "Priority B2B replenishment"),
        ("PO-2026-104", sup_by_name["Pacific SmartTech Imports"], "USB-C Multiport Hub", 60, 1150.00, 69000.00, "Pending", "2026-12-12", "2026-12-19", "", "Triggered by low-stock alert"),
        ("PO-2026-105", sup_by_name["NetCore Hardware Distributors"], "Wi-Fi 6 Dual-Band Router", 45, 2950.00, 132750.00, "Pending", "2026-12-13", "2026-12-21", "", "Demand surge replenishment"),
    ]
    conn.executemany(
        """
        INSERT INTO purchase_orders
        (po_number, supplier_id, product, quantity, unit_cost, total_cost, status, order_date, expected_date, received_date, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        demo_orders,
    )


def replace_table(
    conn: sqlite3.Connection,
    dataset_key: str,
    df: pd.DataFrame,
    source_type: str,
    filename: str,
) -> None:
    """Replace one dataset table atomically and update metadata."""
    now = _now_iso()
    if dataset_key == "products":
        conn.execute("DELETE FROM products")
        conn.executemany(
            "INSERT INTO products (product_name, product_category, product_attributes) VALUES (?, ?, ?)",
            [
                (str(r["Product Name"]), str(r["Product Category"]), str(r["Product Attributes"]))
                for _, r in df.iterrows()
            ],
        )
    elif dataset_key == "inventory":
        conn.execute("DELETE FROM inventory")
        conn.executemany(
            """
            INSERT INTO inventory (product, current_stock, reorder_level, unit_cost, supplier_lead_time)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    str(r["Product"]),
                    float(r["Current Stock"]),
                    float(r["Reorder Level"]),
                    float(r["Unit Cost"]),
                    int(r["Supplier Lead Time"]),
                )
                for _, r in df.iterrows()
            ],
        )
        max_batch = conn.execute("SELECT COALESCE(MAX(batch_id), 0) FROM inventory_snapshots").fetchone()[0]
        next_batch = int(max_batch) + 1
        conn.executemany(
            """
            INSERT INTO inventory_snapshots (batch_id, captured_at, product, current_stock)
            VALUES (?, ?, ?, ?)
            """,
            [(next_batch, now, str(r["Product"]), float(r["Current Stock"])) for _, r in df.iterrows()],
        )
    elif dataset_key == "sales":
        conn.execute("DELETE FROM sales")
        conn.executemany(
            """
            INSERT INTO sales (sale_date, product, quantity, selling_price, sales_value)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    str(r["Date"]),
                    str(r["Product"]),
                    float(r["Quantity"]),
                    float(r["Selling Price"]),
                    float(r["Sales Value"]),
                )
                for _, r in df.iterrows()
            ],
        )
    else:
        raise ValueError(f"Unknown dataset key: {dataset_key}")

    conn.execute(
        """
        INSERT INTO dataset_metadata (dataset_key, source_type, filename, row_count, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(dataset_key) DO UPDATE SET
            source_type = excluded.source_type,
            filename = excluded.filename,
            row_count = excluded.row_count,
            updated_at = excluded.updated_at
        """,
        (dataset_key, source_type, filename, int(len(df)), now),
    )


def log_activity(conn: sqlite3.Connection, event_type: str, title: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO activity_log (event_type, title, detail, created_at) VALUES (?, ?, ?, ?)",
        (event_type, title, detail, _now_iso()),
    )


def load_dataframes(db_path: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load Sales, Inventory, and Products as clean Pandas DataFrames."""
    with get_connection(db_path) as conn:
        sales_df = pd.read_sql_query(
            """
            SELECT sale_date AS date, product, quantity, selling_price, sales_value
            FROM sales
            ORDER BY sale_date ASC
            """,
            conn,
        )
        inv_df = pd.read_sql_query(
            """
            SELECT product, current_stock, reorder_level, unit_cost, supplier_lead_time
            FROM inventory
            ORDER BY product ASC
            """,
            conn,
        )
        prod_df = pd.read_sql_query(
            """
            SELECT product_name AS product, product_category AS category, product_attributes AS attributes
            FROM products
            ORDER BY product_name ASC
            """,
            conn,
        )

    if not sales_df.empty:
        sales_df["date"] = pd.to_datetime(sales_df["date"], errors="coerce")
        sales_df = sales_df.dropna(subset=["date"])

    return sales_df, inv_df, prod_df


def get_data_source_mode(db_path: Path | None = None) -> str:
    """Return 'uploaded' if any table was user-uploaded, else 'demo'."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT source_type FROM dataset_metadata").fetchall()
    if any(r["source_type"] == "uploaded" for r in rows):
        return "uploaded"
    return "demo"


def get_dataset_metadata(db_path: Path | None = None) -> dict:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT dataset_key, source_type, filename, row_count, updated_at FROM dataset_metadata"
        ).fetchall()
    return {
        r["dataset_key"]: {
            "source_type": r["source_type"],
            "filename": r["filename"],
            "row_count": r["row_count"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    }


def get_date_bounds(db_path: Path | None = None) -> dict:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT MIN(sale_date) AS min_d, MAX(sale_date) AS max_d FROM sales").fetchone()
    return {
        "min_date": row["min_d"] if row and row["min_d"] else None,
        "max_date": row["max_d"] if row and row["max_d"] else None,
    }


def ensure_secret_key(db_path: Path | None = None) -> str:
    """Resolve Flask SECRET_KEY from environment or persist a random local key file."""
    env_key = os.environ.get("MSME_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if env_key:
        return env_key

    target_dir = Path(db_path or DB_PATH).parent
    target_dir.mkdir(parents=True, exist_ok=True)
    key_file = target_dir / ".secret_key"
    if key_file.exists():
        stored = key_file.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored

    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    return generated


def create_user(
    username: str,
    password: str,
    full_name: str = "",
    role: str = "owner",
    db_path: Path | None = None,
) -> dict:
    """Create or raise on duplicate user with a Werkzeug-hashed password."""
    clean_username = username.strip()
    if not clean_username:
        raise ValueError("Username cannot be empty.")
    if len(clean_username) < 2:
        raise ValueError("Username must be at least 2 characters.")
    if not password:
        raise ValueError("Password cannot be empty.")
    if len(password) < 4:
        raise ValueError("Password must be at least 4 characters.")

    clean_name = full_name.strip() or clean_username
    pw_hash = generate_password_hash(password)
    created_at = _now_iso()

    with db_session(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE LOWER(username) = LOWER(?)",
            (clean_username,),
        ).fetchone()
        if existing:
            raise ValueError(f"User '{clean_username}' already exists.")

        cursor = conn.execute(
            """
            INSERT INTO users (username, full_name, password_hash, role, is_active, created_at)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (clean_username, clean_name, pw_hash, role, created_at),
        )
        return {
            "id": cursor.lastrowid,
            "username": clean_username,
            "full_name": clean_name,
            "role": role,
            "is_active": True,
            "created_at": created_at,
        }


def get_user_by_id(user_id: int, db_path: Path | None = None) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, username, full_name, role, is_active, created_at FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if not row:
        return None
    return dict(row)


def verify_user(username: str, password: str, db_path: Path | None = None) -> dict | None:
    clean_username = username.strip()
    if not clean_username or not password:
        return None
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, username, full_name, password_hash, role, is_active, created_at
            FROM users
            WHERE LOWER(username) = LOWER(?)
            """,
            (clean_username,),
        ).fetchone()
    if not row or not row["is_active"]:
        return None
    if not check_password_hash(row["password_hash"], password):
        return None
    return {
        "id": row["id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }


def count_users(db_path: Path | None = None) -> int:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) FROM users WHERE is_active = 1").fetchone()
    return int(row[0]) if row else 0

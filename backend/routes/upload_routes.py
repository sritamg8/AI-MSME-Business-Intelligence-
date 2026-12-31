"""CSV Data Upload, Validation, Preview, and Demo Reset endpoints."""

from flask import Blueprint, current_app, jsonify, request

from backend.database import (
    db_session,
    get_connection,
    get_data_source_mode,
    get_dataset_metadata,
    load_dataframes,
    log_activity,
    replace_table,
    seed_demo_data,
)
from backend.services.csv_validator import (
    check_cross_file_warnings,
    run_data_quality_check,
    validate_and_parse_csv,
)
from backend.services.currency import format_inr

upload_bp = Blueprint("upload", __name__, url_prefix="/api/upload")


@upload_bp.get("/quality")
def upload_quality():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(run_data_quality_check(db_path))


@upload_bp.get("/status")
def upload_status():
    db_path = current_app.config.get("DB_PATH")
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    warnings = check_cross_file_warnings(sales_df, inv_df, prod_df)
    quality = run_data_quality_check(db_path)

    with get_connection(db_path) as conn:
        sales_rows = conn.execute(
            "SELECT sale_date, product, quantity, selling_price, sales_value FROM sales ORDER BY sale_date DESC LIMIT 100"
        ).fetchall()
        inv_rows = conn.execute(
            "SELECT product, current_stock, reorder_level, unit_cost, supplier_lead_time FROM inventory ORDER BY product ASC LIMIT 100"
        ).fetchall()
        prod_rows = conn.execute(
            "SELECT product_name, product_category, product_attributes FROM products ORDER BY product_name ASC LIMIT 100"
        ).fetchall()

        sales_total = conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
        inv_total = conn.execute("SELECT COUNT(*) FROM inventory").fetchone()[0]
        prod_total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]

    return jsonify(
        {
            "data_source": get_data_source_mode(db_path),
            "datasets": get_dataset_metadata(db_path),
            "warnings": warnings,
            "quality": quality,
            "previews": {
                "sales": {
                    "columns": ["Date", "Product", "Quantity", "Selling Price", "Sales Value"],
                    "rows": [[r[0], r[1], r[2], format_inr(r[3]), format_inr(r[4])] for r in sales_rows],
                    "total_rows": sales_total,
                },
                "inventory": {
                    "columns": ["Product", "Current Stock", "Reorder Level", "Unit Cost", "Supplier Lead Time"],
                    "rows": [[r[0], r[1], r[2], format_inr(r[3]), f"{r[4]} days"] for r in inv_rows],
                    "total_rows": inv_total,
                },
                "products": {
                    "columns": ["Product Name", "Product Category", "Product Attributes"],
                    "rows": [[r[0], r[1], r[2]] for r in prod_rows],
                    "total_rows": prod_total,
                },
            },
        }
    )


@upload_bp.post("")
def upload_csvs():
    db_path = current_app.config.get("DB_PATH")
    provided_keys = [k for k in ("sales", "inventory", "products") if k in request.files and request.files[k].filename]
    if not provided_keys:
        return jsonify({"error": "No CSV files selected. Choose at least one CSV file to upload."}), 400

    parsed_dfs = {}
    all_errors = []

    for key in provided_keys:
        file_storage = request.files[key]
        raw_bytes = file_storage.read()
        df, errors = validate_and_parse_csv(key, raw_bytes, file_storage.filename)
        if errors:
            all_errors.extend(errors)
        else:
            parsed_dfs[key] = (df, file_storage.filename)

    if all_errors:
        return jsonify({"error": "CSV validation failed.", "errors": all_errors}), 400

    with db_session(db_path) as conn:
        for key, (df, fname) in parsed_dfs.items():
            replace_table(conn, key, df, source_type="uploaded", filename=fname)
        log_activity(
            conn,
            "upload",
            f"Uploaded {', '.join(k.title() + '.csv' for k in parsed_dfs)}",
            f"Replaced {len(parsed_dfs)} dataset(s) and re-ran analytics.",
        )

    sales_df, inv_df, prod_df = load_dataframes(db_path)
    warnings = check_cross_file_warnings(sales_df, inv_df, prod_df)

    return jsonify(
        {
            "message": f"Successfully validated and analyzed {', '.join(k.title() + '.csv' for k in parsed_dfs)}.",
            "uploaded": list(parsed_dfs.keys()),
            "warnings": warnings,
            "data_source": get_data_source_mode(db_path),
        }
    )


@upload_bp.post("/reset-demo")
def reset_demo():
    db_path = current_app.config.get("DB_PATH")
    with db_session(db_path) as conn:
        seed_demo_data(conn)
    return jsonify({"message": "Demonstration dataset restored.", "data_source": "demo"})

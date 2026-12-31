"""Strict yet helpful CSV validation and normalization for Sales, Inventory, and Products."""

from __future__ import annotations

import io
import re
from typing import Any

import pandas as pd

REQUIRED_COLUMNS = {
    "sales": ["Date", "Product", "Quantity", "Selling Price", "Sales Value"],
    "inventory": [
        "Product",
        "Current Stock",
        "Reorder Level",
        "Unit Cost",
        "Supplier Lead Time",
    ],
    "products": ["Product Name", "Product Category", "Product Attributes"],
}


def _normalize_col_key(name: str) -> str:
    return re.sub(r"[\s_]+", " ", str(name).strip().lower())


def validate_and_parse_csv(
    dataset_key: str, raw_bytes: bytes, filename: str = ""
) -> tuple[pd.DataFrame | None, list[str]]:
    """
    Validate CSV format, headers, data types, and business constraints.
    Returns (normalized_dataframe, errors_list).
    """
    if dataset_key not in REQUIRED_COLUMNS:
        return None, [f"Unsupported dataset type '{dataset_key}'."]

    if filename and not filename.lower().endswith(".csv"):
        return None, [f"{filename}: File must have a .csv extension."]

    if not raw_bytes or not raw_bytes.strip():
        return None, [f"{filename or dataset_key}: Uploaded CSV file is empty."]

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw_bytes.decode("latin-1")
        except Exception:
            return None, [f"{filename or dataset_key}: Unable to decode file as UTF-8 or Latin-1 CSV."]

    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except Exception as exc:
        return None, [f"{filename or dataset_key}: Malformed CSV syntax ({exc})."]

    if df.empty:
        return None, [f"{filename or dataset_key}: CSV contains headers but zero data rows."]

    # Map normalized header names back to canonical column names
    expected = REQUIRED_COLUMNS[dataset_key]
    incoming_map = {_normalize_col_key(col): col for col in df.columns}
    missing = [req for req in expected if _normalize_col_key(req) not in incoming_map]
    if missing:
        return None, [
            f"{filename or dataset_key}: Missing required column(s): {', '.join(missing)}. "
            f"Expected columns: {', '.join(expected)}."
        ]

    rename_map = {incoming_map[_normalize_col_key(req)]: req for req in expected}
    clean = df[list(rename_map.keys())].rename(columns=rename_map).copy()
    for col in expected:
        clean[col] = clean[col].astype(str).str.strip()

    errors: list[str] = []
    label = filename or f"{dataset_key}.csv"

    if dataset_key == "sales":
        clean, errors = _validate_sales(clean, label)
    elif dataset_key == "inventory":
        clean, errors = _validate_inventory(clean, label)
    elif dataset_key == "products":
        clean, errors = _validate_products(clean, label)

    if errors:
        return None, errors[:15]
    return clean, []


def _parse_numeric(series: pd.Series) -> pd.Series:
    cleaned = (
        series.str.replace("₹", "", regex=False)
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _validate_sales(df: pd.DataFrame, label: str) -> tuple[pd.DataFrame, list[str]]:
    errors: list[str] = []

    parsed_dates = pd.to_datetime(df["Date"], errors="coerce")
    bad_dates = df.index[parsed_dates.isna()].tolist()
    if bad_dates:
        sample = ", ".join(str(i + 2) for i in bad_dates[:5])
        errors.append(f"{label}: Invalid or missing Date on row(s) {sample}.")

    bad_prod = df.index[df["Product"] == ""].tolist()
    if bad_prod:
        sample = ", ".join(str(i + 2) for i in bad_prod[:5])
        errors.append(f"{label}: Missing Product name on row(s) {sample}.")

    qty = _parse_numeric(df["Quantity"])
    bad_qty = df.index[qty.isna() | (qty < 0)].tolist()
    if bad_qty:
        sample = ", ".join(str(i + 2) for i in bad_qty[:5])
        errors.append(f"{label}: Quantity must be a non-negative number on row(s) {sample}.")

    price = _parse_numeric(df["Selling Price"])
    bad_price = df.index[price.isna() | (price < 0)].tolist()
    if bad_price:
        sample = ", ".join(str(i + 2) for i in bad_price[:5])
        errors.append(f"{label}: Selling Price must be a non-negative number on row(s) {sample}.")

    val = _parse_numeric(df["Sales Value"])
    bad_val = df.index[val.isna() | (val < 0)].tolist()
    if bad_val:
        sample = ", ".join(str(i + 2) for i in bad_val[:5])
        errors.append(f"{label}: Sales Value must be a non-negative number on row(s) {sample}.")

    if errors:
        return df, errors

    out = df.copy()
    out["Date"] = parsed_dates.dt.strftime("%Y-%m-%d")
    out["Quantity"] = qty.astype(float)
    out["Selling Price"] = price.astype(float)
    # If Sales Value was 0 while qty*price > 0, keep provided value unless explicitly 0? Trust valid numeric input.
    out["Sales Value"] = val.astype(float)
    return out, []


def _validate_inventory(df: pd.DataFrame, label: str) -> tuple[pd.DataFrame, list[str]]:
    errors: list[str] = []

    bad_prod = df.index[df["Product"] == ""].tolist()
    if bad_prod:
        sample = ", ".join(str(i + 2) for i in bad_prod[:5])
        errors.append(f"{label}: Missing Product name on row(s) {sample}.")

    dups = df["Product"][df["Product"].duplicated()].unique().tolist()
    if dups:
        errors.append(f"{label}: Duplicate Product entries found: {', '.join(dups[:5])}.")

    stock = _parse_numeric(df["Current Stock"])
    bad_stock = df.index[stock.isna() | (stock < 0)].tolist()
    if bad_stock:
        sample = ", ".join(str(i + 2) for i in bad_stock[:5])
        errors.append(f"{label}: Current Stock must be a non-negative number on row(s) {sample}.")

    reorder = _parse_numeric(df["Reorder Level"])
    bad_reorder = df.index[reorder.isna() | (reorder < 0)].tolist()
    if bad_reorder:
        sample = ", ".join(str(i + 2) for i in bad_reorder[:5])
        errors.append(f"{label}: Reorder Level must be a non-negative number on row(s) {sample}.")

    cost = _parse_numeric(df["Unit Cost"])
    bad_cost = df.index[cost.isna() | (cost < 0)].tolist()
    if bad_cost:
        sample = ", ".join(str(i + 2) for i in bad_cost[:5])
        errors.append(f"{label}: Unit Cost must be a non-negative number on row(s) {sample}.")

    lead = _parse_numeric(df["Supplier Lead Time"])
    bad_lead = df.index[lead.isna() | (lead < 0)].tolist()
    if bad_lead:
        sample = ", ".join(str(i + 2) for i in bad_lead[:5])
        errors.append(f"{label}: Supplier Lead Time (days) must be a non-negative number on row(s) {sample}.")

    if errors:
        return df, errors

    out = df.copy()
    out["Current Stock"] = stock.astype(float)
    out["Reorder Level"] = reorder.astype(float)
    out["Unit Cost"] = cost.astype(float)
    out["Supplier Lead Time"] = lead.round().astype(int)
    return out, []


def _validate_products(df: pd.DataFrame, label: str) -> tuple[pd.DataFrame, list[str]]:
    errors: list[str] = []

    bad_name = df.index[df["Product Name"] == ""].tolist()
    if bad_name:
        sample = ", ".join(str(i + 2) for i in bad_name[:5])
        errors.append(f"{label}: Missing Product Name on row(s) {sample}.")

    bad_cat = df.index[df["Product Category"] == ""].tolist()
    if bad_cat:
        sample = ", ".join(str(i + 2) for i in bad_cat[:5])
        errors.append(f"{label}: Missing Product Category on row(s) {sample}.")

    dups = df["Product Name"][df["Product Name"].duplicated()].unique().tolist()
    if dups:
        errors.append(f"{label}: Duplicate Product Name entries found: {', '.join(dups[:5])}.")

    if errors:
        return df, errors

    return df, []


def check_cross_file_warnings(
    sales_df: pd.DataFrame, inv_df: pd.DataFrame, prod_df: pd.DataFrame
) -> list[str]:
    """Generate non-blocking consistency warnings across the three tables."""
    warnings: list[str] = []
    inv_set = set(inv_df["product"].tolist()) if not inv_df.empty else set()
    prod_set = set(prod_df["product"].tolist()) if not prod_df.empty else set()
    sales_set = set(sales_df["product"].tolist()) if not sales_df.empty else set()

    if sales_set and inv_set:
        missing_in_inv = sorted(sales_set - inv_set)
        if missing_in_inv:
            warnings.append(
                f"{len(missing_in_inv)} product(s) appear in Sales.csv but not in Inventory.csv: "
                f"{', '.join(missing_in_inv[:4])}{'...' if len(missing_in_inv) > 4 else ''}."
            )

    if inv_set and prod_set:
        missing_in_prod = sorted(inv_set - prod_set)
        if missing_in_prod:
            warnings.append(
                f"{len(missing_in_prod)} product(s) appear in Inventory.csv without category metadata in Products.csv: "
                f"{', '.join(missing_in_prod[:4])}{'...' if len(missing_in_prod) > 4 else ''}."
            )

    return warnings


def run_data_quality_check(db_path=None) -> dict:
    """
    Comprehensive Data Quality Checker inspecting all loaded tables in SQLite
    for missing values, duplicate records, cost gaps, sales math mismatches,
    and cross-file referential integrity.
    """
    from backend.database import load_dataframes

    sales_df, inv_df, prod_df = load_dataframes(db_path)

    issues: list[dict] = []
    per_dataset: dict[str, dict] = {}

    # 1. Sales quality checks
    sales_rows = len(sales_df)
    sales_missing = 0
    sales_dups = 0
    sales_math_mismatch = 0
    if not sales_df.empty:
        sales_missing = int(sales_df.isna().sum().sum())
        sales_dups = int(sales_df.duplicated(subset=["date", "product", "quantity", "selling_price", "sales_value"]).sum())
        expected_val = sales_df["quantity"] * sales_df["selling_price"]
        sales_math_mismatch = int((expected_val - sales_df["sales_value"]).abs().gt(0.5).sum())

        if sales_missing > 0:
            issues.append({"severity": "high", "dataset": "Sales.csv", "message": f"{sales_missing} missing value(s) detected in Sales records."})
        if sales_dups > 0:
            issues.append({"severity": "medium", "dataset": "Sales.csv", "message": f"{sales_dups} exact duplicate transaction row(s) detected in Sales.csv."})
        if sales_math_mismatch > 0:
            issues.append({"severity": "low", "dataset": "Sales.csv", "message": f"{sales_math_mismatch} row(s) where Quantity × Selling Price differs from Sales Value by > ₹0.50."})

    per_dataset["sales"] = {
        "row_count": sales_rows,
        "missing_values": sales_missing,
        "duplicate_rows": sales_dups,
        "inconsistencies": sales_math_mismatch,
        "status": "Clean" if (sales_missing + sales_dups + sales_math_mismatch == 0 and sales_rows > 0) else ("Empty" if sales_rows == 0 else "Attention"),
    }

    # 2. Inventory quality checks
    inv_rows = len(inv_df)
    inv_missing = 0
    inv_dups = 0
    inv_zero_cost = 0
    if not inv_df.empty:
        inv_missing = int(inv_df.isna().sum().sum())
        inv_dups = int(inv_df.duplicated(subset=["product"]).sum())
        inv_zero_cost = int((inv_df["unit_cost"] <= 0).sum())
        if inv_zero_cost > 0:
            issues.append({"severity": "medium", "dataset": "Inventory.csv", "message": f"{inv_zero_cost} product(s) have Unit Cost <= 0; profit margins will be hidden for those items."})

    per_dataset["inventory"] = {
        "row_count": inv_rows,
        "missing_values": inv_missing,
        "duplicate_rows": inv_dups,
        "inconsistencies": inv_zero_cost,
        "status": "Clean" if (inv_missing + inv_dups + inv_zero_cost == 0 and inv_rows > 0) else ("Empty" if inv_rows == 0 else "Attention"),
    }

    # 3. Products quality checks
    prod_rows = len(prod_df)
    prod_missing_attr = 0
    prod_dups = 0
    if not prod_df.empty:
        prod_missing_attr = int((prod_df["attributes"].astype(str).str.strip() == "").sum())
        prod_dups = int(prod_df.duplicated(subset=["product"]).sum())
        if prod_missing_attr > 0:
            issues.append({"severity": "low", "dataset": "Products.csv", "message": f"{prod_missing_attr} product(s) have blank Product Attributes."})

    per_dataset["products"] = {
        "row_count": prod_rows,
        "missing_values": prod_missing_attr,
        "duplicate_rows": prod_dups,
        "inconsistencies": 0,
        "status": "Clean" if (prod_missing_attr + prod_dups == 0 and prod_rows > 0) else ("Empty" if prod_rows == 0 else "Attention"),
    }

    # 4. Cross-file integrity
    cross_warnings = check_cross_file_warnings(sales_df, inv_df, prod_df)
    for w in cross_warnings:
        issues.append({"severity": "medium", "dataset": "Cross-File", "message": w})

    total_cells = max(1, sales_rows * 5 + inv_rows * 5 + prod_rows * 3)
    penalty = (
        (sales_missing + inv_missing) * 5
        + (sales_dups + inv_dups + prod_dups) * 3
        + (sales_math_mismatch + inv_zero_cost) * 2
        + len(cross_warnings) * 5
        + prod_missing_attr
    )
    quality_score = max(0, min(100, round(100 - (penalty / max(1, total_cells / 50.0)) * 5, 1)))
    if sales_rows == 0 and inv_rows == 0 and prod_rows == 0:
        quality_score = 0.0

    return {
        "quality_score": quality_score,
        "total_issues": len(issues),
        "per_dataset": per_dataset,
        "issues": issues,
    }

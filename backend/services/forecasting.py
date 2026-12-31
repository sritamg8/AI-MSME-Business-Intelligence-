"""Scikit-learn Demand Forecasting Engine with Data-Sufficiency Guards and Explainability."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler

from backend.config import MIN_FORECAST_ACTIVE_DAYS, MIN_FORECAST_SPAN_DAYS
from backend.database import load_dataframes


def _build_daily_series(sales_df: pd.DataFrame, product: str) -> tuple[pd.DataFrame, int, int]:
    """Return continuous daily series (0-filled for no-sale days), active_days, span_days."""
    prod_sales = sales_df[sales_df["product"] == product]
    if prod_sales.empty:
        return pd.DataFrame(columns=["date", "units", "revenue"]), 0, 0

    daily = (
        prod_sales.groupby("date", as_index=False)
        .agg(units=("quantity", "sum"), revenue=("sales_value", "sum"))
        .sort_values("date")
    )
    active_days = int((daily["units"] > 0).sum())
    min_d = daily["date"].min()
    max_d = daily["date"].max()
    span_days = int((max_d - min_d).days) + 1

    # Reindex to continuous calendar days up to global max date in dataset
    global_max = sales_df["date"].max()
    full_idx = pd.date_range(start=min_d, end=global_max, freq="D")
    full = (
        daily.set_index("date")
        .reindex(full_idx, fill_value=0.0)
        .rename_axis("date")
        .reset_index()
    )
    return full, active_days, span_days


def _make_features(dates: pd.Series, start_date: pd.Timestamp, history_values: list[float]) -> np.ndarray:
    """
    Build deterministic time + seasonal + lag/rolling features for ML forecasting.
    For recursive multi-step forecasting, history_values contains all known/predicted prior days.
    """
    rows = []
    for i, dt in enumerate(dates):
        t = (dt - start_date).days
        dow = dt.dayofweek
        dow_sin = np.sin(2 * np.pi * dow / 7.0)
        dow_cos = np.cos(2 * np.pi * dow / 7.0)
        is_weekend = 1.0 if dow >= 5 else 0.0

        idx = len(history_values) - len(dates) + i
        lag1 = history_values[idx - 1] if idx >= 1 else history_values[0]
        lag7 = history_values[idx - 7] if idx >= 7 else float(np.mean(history_values[: max(1, idx)]))
        roll7 = float(np.mean(history_values[max(0, idx - 7) : idx])) if idx > 0 else history_values[0]
        roll14 = float(np.mean(history_values[max(0, idx - 14) : idx])) if idx > 0 else history_values[0]

        rows.append([t, dow_sin, dow_cos, is_weekend, lag1, lag7, roll7, roll14])
    return np.asarray(rows, dtype=float)


def _train_feature_matrix(series: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    values = series["units"].tolist()
    start_date = series["date"].iloc[0]
    X = _make_features(series["date"], start_date, values)
    y = np.asarray(values, dtype=float)
    # Skip first 7 warm-up rows if series is long enough so lag7/roll7 are realistic
    warmup = 7 if len(series) > 25 else 2
    return X[warmup:], y[warmup:]


def get_forecast_products(db_path: Path | None = None) -> dict:
    sales_df, inv_df, prod_df = load_dataframes(db_path)
    cat_map = dict(zip(prod_df["product"], prod_df["category"])) if not prod_df.empty else {}
    all_products = sorted(
        set(sales_df["product"].tolist() if not sales_df.empty else [])
        | set(inv_df["product"].tolist() if not inv_df.empty else [])
        | set(prod_df["product"].tolist() if not prod_df.empty else [])
    )

    result = []
    for prod in all_products:
        series, active_days, span_days = _build_daily_series(sales_df, prod)
        sufficient = active_days >= MIN_FORECAST_ACTIVE_DAYS and span_days >= MIN_FORECAST_SPAN_DAYS
        result.append(
            {
                "product": prod,
                "category": cat_map.get(prod, "Uncategorized"),
                "active_sales_days": active_days,
                "span_days": span_days,
                "sufficient_data": sufficient,
            }
        )

    # Sort sufficient products first by sales activity
    result.sort(key=lambda x: (x["sufficient_data"], x["active_sales_days"]), reverse=True)
    return {"products": result}


def forecast_product_demand(
    product: str, horizon: int = 30, db_path: Path | None = None
) -> dict:
    horizon = max(1, min(90, int(horizon)))
    sales_df, inv_df, prod_df = load_dataframes(db_path)

    cat_map = dict(zip(prod_df["product"], prod_df["category"])) if not prod_df.empty else {}
    stock_map = dict(zip(inv_df["product"], inv_df["current_stock"])) if not inv_df.empty else {}

    category = cat_map.get(product, "Uncategorized")
    current_stock = float(stock_map.get(product, 0.0))

    series, active_days, span_days = _build_daily_series(sales_df, product)
    historical_points = [
        {
            "date": row["date"].strftime("%Y-%m-%d"),
            "units": round(float(row["units"]), 2),
            "revenue": round(float(row["revenue"]), 2),
        }
        for _, row in series.iterrows()
    ]

    sufficient = active_days >= MIN_FORECAST_ACTIVE_DAYS and span_days >= MIN_FORECAST_SPAN_DAYS
    if not sufficient:
        return {
            "product": product,
            "category": category,
            "horizon_days": horizon,
            "sufficient_data": False,
            "data_status": {
                "history_days": len(series),
                "active_sales_days": active_days,
                "span_days": span_days,
                "min_required_days": MIN_FORECAST_ACTIVE_DAYS,
                "message": (
                    f"Only {active_days} active sales day(s) recorded for '{product}'. "
                    f"At least {MIN_FORECAST_ACTIVE_DAYS} active sales days over a {MIN_FORECAST_SPAN_DAYS}-day span "
                    f"are required to train a trustworthy machine learning demand model without fabricating trends."
                ),
            },
            "historical": historical_points,
            "forecast": [],
            "factors": [],
        }

    X, y = _train_feature_matrix(series)

    # Holdout validation on final 20% (at least 5 days) to compute honest accuracy metrics
    split_idx = max(8, int(len(X) * 0.8))
    X_train, X_val = X[:split_idx], X[split_idx:]
    y_train, y_val = y[:split_idx], y[split_idx:]

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_val_s = scaler.transform(X_val)

    # Ensemble of Ridge Regression (captures smooth linear trend + seasonality)
    # and GradientBoostingRegressor (captures non-linear demand shifts)
    ridge = Ridge(alpha=2.0)
    ridge.fit(X_train_s, y_train)

    gbr = GradientBoostingRegressor(
        n_estimators=80, max_depth=3, learning_rate=0.06, random_state=42
    )
    gbr.fit(X_train, y_train)

    val_pred = np.clip(0.55 * ridge.predict(X_val_s) + 0.45 * gbr.predict(X_val), 0.0, None)
    mae = float(mean_absolute_error(y_val, val_pred))
    rmse = float(np.sqrt(mean_squared_error(y_val, val_pred)))
    r2 = float(r2_score(y_val, val_pred)) if np.var(y_val) > 1e-6 else 0.0

    # Refit on full series for future forecasting
    full_scaler = StandardScaler()
    X_full_s = full_scaler.fit_transform(X)
    full_ridge = Ridge(alpha=2.0)
    full_ridge.fit(X_full_s, y)

    full_gbr = GradientBoostingRegressor(
        n_estimators=80, max_depth=3, learning_rate=0.06, random_state=42
    )
    full_gbr.fit(X, y)

    # Recursive daily forecast
    start_date = series["date"].iloc[0]
    last_date = series["date"].iloc[-1]
    history_vals = series["units"].tolist()

    # Bound forecasts cleanly around historical plausibility
    recent_30 = float(np.mean(history_vals[-30:])) if len(history_vals) >= 7 else float(np.mean(history_vals))
    hist_std = float(np.std(history_vals[-30:])) if len(history_vals) >= 7 else float(np.std(history_vals))
    residual_std = max(rmse, hist_std * 0.5, 0.4)

    forecast_points = []
    for step in range(1, horizon + 1):
        f_date = last_date + timedelta(days=step)
        t = (f_date - start_date).days
        dow = f_date.dayofweek
        dow_sin = np.sin(2 * np.pi * dow / 7.0)
        dow_cos = np.cos(2 * np.pi * dow / 7.0)
        is_weekend = 1.0 if dow >= 5 else 0.0

        lag1 = history_vals[-1]
        lag7 = history_vals[-7] if len(history_vals) >= 7 else recent_30
        roll7 = float(np.mean(history_vals[-7:]))
        roll14 = float(np.mean(history_vals[-14:]))

        feat = np.array([[t, dow_sin, dow_cos, is_weekend, lag1, lag7, roll7, roll14]], dtype=float)
        pred_r = float(full_ridge.predict(full_scaler.transform(feat))[0])
        pred_g = float(full_gbr.predict(feat)[0])
        pred = max(0.0, 0.55 * pred_r + 0.45 * pred_g)

        # Uncertainty widens gently with horizon sqrt(step)
        margin = 1.64 * residual_std * np.sqrt(1.0 + step / 30.0)
        lower = max(0.0, pred - margin)
        upper = pred + margin

        history_vals.append(pred)
        forecast_points.append(
            {
                "date": f_date.strftime("%Y-%m-%d"),
                "predicted_units": round(pred, 2),
                "lower_bound": round(lower, 2),
                "upper_bound": round(upper, 2),
            }
        )

    total_pred = sum(f["predicted_units"] for f in forecast_points)
    avg_daily_forecast = total_pred / horizon
    hist_avg = float(series["units"].mean())
    growth_pct = ((avg_daily_forecast - hist_avg) / hist_avg * 100.0) if hist_avg > 0 else 0.0

    # Compute plain-language explainability factors from real series statistics
    factors = _explain_forecast_factors(series, full_ridge, avg_daily_forecast, hist_avg)

    if mae <= max(1.0, hist_avg * 0.35):
        confidence_label = "High Confidence"
    elif mae <= max(2.0, hist_avg * 0.6):
        confidence_label = "Moderate Confidence"
    else:
        confidence_label = "Volatile Demand"

    rel_error = (mae / hist_avg) if hist_avg > 0 else 0.5
    confidence_pct = round(max(45.0, min(97.0, (1.0 - min(0.55, rel_error)) * 100.0)), 1)

    stock_deficit = max(0.0, total_pred - current_stock)

    return {
        "product": product,
        "category": category,
        "horizon_days": horizon,
        "sufficient_data": True,
        "data_status": {
            "history_days": len(series),
            "active_sales_days": active_days,
            "span_days": span_days,
            "min_required_days": MIN_FORECAST_ACTIVE_DAYS,
            "message": "Sufficient historical data available for ML forecasting.",
        },
        "model_info": {
            "algorithm": "Ridge + Gradient Boosting Ensemble",
            "r2_score": round(r2, 3),
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "confidence_label": confidence_label,
            "confidence_pct": confidence_pct,
        },
        "historical": historical_points,
        "forecast": forecast_points,
        "summary": {
            "total_predicted_units": round(total_pred, 1),
            "avg_daily_forecast": round(avg_daily_forecast, 2),
            "historical_avg_daily": round(hist_avg, 2),
            "growth_pct": round(growth_pct, 1),
            "current_stock": round(current_stock, 1),
            "stock_deficit": round(stock_deficit, 1),
        },
        "factors": factors,
    }


def _explain_forecast_factors(
    series: pd.DataFrame, ridge_model: Ridge, avg_forecast: float, hist_avg: float
) -> list[dict]:
    """Generate transparent explanations grounded in learned weights & recent sales dynamics."""
    factors: list[dict] = []

    # 1. Recent 14-day vs prior 30-day momentum
    recent_14 = float(series["units"].tail(14).mean())
    prior = float(series["units"].iloc[:-14].mean()) if len(series) > 20 else hist_avg
    mom_pct = ((recent_14 - prior) / prior * 100.0) if prior > 0 else 0.0
    factors.append(
        {
            "factor": "Recent 14-Day Demand Momentum",
            "impact": f"{mom_pct:+.1f}% vs prior baseline",
            "direction": "up" if mom_pct > 5 else ("down" if mom_pct < -5 else "neutral"),
            "explanation": (
                f"Sales averaged {recent_14:.2f} units/day over the last 14 days compared to "
                f"{prior:.2f} units/day earlier in the dataset."
            ),
        }
    )

    # 2. Weekday vs Weekend Seasonality
    df_tmp = series.copy()
    df_tmp["is_wknd"] = df_tmp["date"].dt.dayofweek >= 5
    wkday_avg = float(df_tmp[~df_tmp["is_wknd"]]["units"].mean())
    wknd_avg = float(df_tmp[df_tmp["is_wknd"]]["units"].mean())
    diff_pct = ((wkday_avg - wknd_avg) / wknd_avg * 100.0) if wknd_avg > 0 else 0.0
    factors.append(
        {
            "factor": "Day-of-Week Seasonality",
            "impact": f"Weekdays {diff_pct:+.0f}% vs weekends",
            "direction": "up" if wkday_avg > wknd_avg * 1.1 else "neutral",
            "explanation": (
                f"Weekday demand averages {wkday_avg:.2f} units/day while weekend demand "
                f"averages {wknd_avg:.2f} units/day; the model cycles this weekly pattern forward."
            ),
        }
    )

    # 3. Long-term Trend Coefficient
    trend_coef = float(ridge_model.coef_[0])
    factors.append(
        {
            "factor": "Long-Term Linear Trend",
            "impact": "Upward" if trend_coef > 0.04 else ("Downward" if trend_coef < -0.04 else "Stable"),
            "direction": "up" if trend_coef > 0.04 else ("down" if trend_coef < -0.04 else "neutral"),
            "explanation": (
                f"The standardized trend weight learned by Ridge Regression is {trend_coef:+.3f}, "
                f"projecting {avg_forecast:.2f} units/day vs historical mean of {hist_avg:.2f} units/day."
            ),
        }
    )

    # 4. Demand Volatility
    cv = (float(series["units"].std()) / hist_avg) if hist_avg > 0 else 0.0
    factors.append(
        {
            "factor": "Order Volatility & Uncertainty Band",
            "impact": "Low" if cv < 0.45 else ("Moderate" if cv < 0.85 else "High"),
            "direction": "neutral" if cv < 0.85 else "down",
            "explanation": (
                f"Coefficient of variation is {cv:.2f}. Higher daily order variability widens "
                f"the 90% confidence interval around future predictions."
            ),
        }
    )

    return factors

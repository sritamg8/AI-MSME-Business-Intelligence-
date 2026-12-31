"""Application configuration and constants."""

from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.environ.get("MSME_DB_PATH", str(DATA_DIR / "msme_bi.db")))

# Minimum active sales days required before fitting a Scikit-learn demand model
MIN_FORECAST_ACTIVE_DAYS = 10
MIN_FORECAST_SPAN_DAYS = 14

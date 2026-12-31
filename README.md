# AI MSME Business Intelligence

A full-stack, AI/ML-powered business analytics and decision-support platform designed for Micro, Small, and Medium Enterprises (MSMEs).

## Key Features

- **Executive Dashboard:** Real-time KPIs (Total Sales Revenue, Total Products, Total Stock Available, Low Stock Products), Sales Performance Chart, Monthly Sales Overview, Best-Selling Products, Recent Business Activities, and AI-generated Insights.
- **Sales Analytics:** Daily, weekly, and monthly revenue & unit trends with rolling moving averages, product-wise comparisons, best/worst performers, and statistical Z-score anomaly detection.
- **Inventory Management:** Full catalog visibility with category filtering, stock status filtering, search, multi-column sorting, unit costs, supplier lead times, and low-stock highlighting.
- **AI Demand Forecasting:** Scikit-learn ensemble (`Ridge` + `GradientBoostingRegressor`) producing 7-day, 30-day, and 90-day forecasts with confidence bands, MAE/RMSE/R² metrics, plain-language factor explanations, and honest **insufficient-data guards**.
- **Stock Alerts:** Prioritized alerts for out-of-stock items, imminent stockouts (`days left <= supplier lead time`), unexpected shortages triggered by demand surges, and slow-moving stock tying up capital.
- **Purchase Recommendations:** Automated replenishment quantities calculated from historical/recent demand velocity, supplier lead time, reorder threshold, and safety stock buffers, with estimated purchase costs and explanations.
- **AI Business Assistant:** Data-grounded conversational assistant answering natural language business questions strictly from SQLite records and ML calculations.
- **CSV Data Upload:** Upload, validate, preview, and replace `Sales.csv`, `Inventory.csv`, and `Products.csv` with detailed row/column error reporting and one-click reset to demonstration data.

## Technology Stack

- **Frontend:** HTML5, CSS3, JavaScript (ES6), Tailwind CSS, Chart.js, Lucide Icons
- **Backend:** Python 3.11+, Flask, Flask-CORS
- **Data & ML:** Pandas, NumPy, Scikit-learn
- **Database:** SQLite

## Project Structure

```text
AI-MSME-Business-Intelligence/
├── frontend/
│   ├── index.html
│   ├── css/styles.css
│   └── js/
│       ├── api.js
│       ├── charts.js
│       ├── app.js
│       └── pages/
│           ├── dashboard.js
│           ├── sales.js
│           ├── inventory.js
│           ├── forecasting.js
│           ├── alerts.js
│           ├── recommendations.js
│           ├── assistant.js
│           └── upload.js
├── backend/
│   ├── app.py
│   ├── config.py
│   ├── database.py
│   ├── routes/
│   │   ├── analytics_routes.py
│   │   ├── assistant_routes.py
│   │   ├── ml_routes.py
│   │   └── upload_routes.py
│   └── services/
│       ├── analytics.py
│       ├── assistant.py
│       ├── csv_validator.py
│       ├── forecasting.py
│       └── inventory_ai.py
├── sample_data/
│   ├── generate_sample_data.py
│   ├── Sales.csv
│   ├── Inventory.csv
│   └── Products.csv
├── tests/
│   └── test_app.py
├── requirements.txt
└── README.md
```

## Installation & Running

1. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**
   ```bash
   python -m backend.app
   ```
   Open your browser at `http://127.0.0.1:5000`.

4. **Run automated tests**
   ```bash
   pytest -v
   ```

## CSV Upload Format

- **Sales.csv:** `Date`, `Product`, `Quantity`, `Selling Price`, `Sales Value`
- **Inventory.csv:** `Product`, `Current Stock`, `Reorder Level`, `Unit Cost`, `Supplier Lead Time`
- **Products.csv:** `Product Name`, `Product Category`, `Product Attributes`

"""Comprehensive automated tests for AI MSME Business Intelligence."""

from __future__ import annotations

import io
from pathlib import Path
import re
import secrets

import pandas as pd
import pytest

from backend.app import create_app
from backend.database import create_user, get_connection


def _extract_csrf_from_html(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    if match:
        return match.group(1)
    meta = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)
    return meta.group(1) if meta else ""


class _AuthenticatedClient:
    """Thin wrapper injecting the session CSRF header on mutating test requests."""

    def __init__(self, test_client, csrf_token: str) -> None:
        self._client = test_client
        self.csrf_token = csrf_token

    def get(self, *args, **kwargs):
        return self._client.get(*args, **kwargs)

    def _mutate(self, method: str, *args, **kwargs):
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault("X-CSRFToken", self.csrf_token)
        return getattr(self._client, method)(*args, headers=headers, **kwargs)

    def post(self, *args, **kwargs):
        return self._mutate("post", *args, **kwargs)

    def patch(self, *args, **kwargs):
        return self._mutate("patch", *args, **kwargs)

    def delete(self, *args, **kwargs):
        return self._mutate("delete", *args, **kwargs)


@pytest.fixture()
def app_and_db(tmp_path: Path):
    db_file = tmp_path / "test_msme.db"
    app = create_app(db_path=db_file)
    app.config["TESTING"] = True
    return app, db_file


@pytest.fixture()
def anon_client(app_and_db):
    app, _ = app_and_db
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture()
def client(app_and_db):
    app, db_file = app_and_db
    ephemeral_secret = secrets.token_urlsafe(16)
    create_user("shop_tester", ephemeral_secret, full_name="Shop Tester", db_path=db_file)

    with app.test_client() as test_client:
        login_page = test_client.get("/login")
        csrf_tok = _extract_csrf_from_html(login_page.get_data(as_text=True))
        login_res = test_client.post(
            "/login",
            data={"csrf_token": csrf_tok, "username": "shop_tester", "password": ephemeral_secret},
            follow_redirects=False,
        )
        assert login_res.status_code == 302
        me_res = test_client.get("/api/auth/me")
        assert me_res.status_code == 200
        yield _AuthenticatedClient(test_client, me_res.get_json()["csrf_token"])


def test_every_page_and_api_endpoint_protected(anon_client):
    for page_path in ("/", "/index.html"):
        res = anon_client.get(page_path)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]

    protected_gets = (
        "/api/health",
        "/api/auth/me",
        "/api/dashboard",
        "/api/sales",
        "/api/inventory",
        "/api/notifications",
        "/api/forecasting/products",
        "/api/forecasting?product=USB-C%20Multiport%20Hub&horizon=7",
        "/api/alerts",
        "/api/recommendations",
        "/api/suppliers",
        "/api/upload/status",
        "/api/upload/quality",
        "/api/reports/pdf",
        "/api/reports/excel",
        "/api/reports/csv",
        "/api/ai/simulator/products",
        "/api/ai/dead-stock",
        "/api/ai/cash-flow",
        "/api/ai/seasonal",
        "/api/ai/profit-leakage",
        "/api/ai/daily-briefing",
    )
    for endpoint in protected_gets:
        res = anon_client.get(endpoint)
        assert res.status_code == 401, f"Expected 401 for {endpoint}, got {res.status_code}"

    # Verify login page itself is accessible
    login_res = anon_client.get("/login")
    assert login_res.status_code == 200
    assert "AI MSME Business Intelligence" in login_res.get_data(as_text=True)


def test_login_validation_csrf_and_logout(app_and_db):
    app, db_file = app_and_db
    ephemeral_secret = secrets.token_urlsafe(16)
    create_user("owner1", ephemeral_secret, full_name="Rajesh Stores", db_path=db_file)

    with app.test_client() as tc:
        csrf_tok = _extract_csrf_from_html(tc.get("/login").get_data(as_text=True))

        # Empty fields
        empty_res = tc.post("/login", data={"csrf_token": csrf_tok, "username": "", "password": ""})
        assert empty_res.status_code == 401
        assert "username and password" in empty_res.get_data(as_text=True).lower()

        # Empty password
        no_pw_res = tc.post("/login", data={"csrf_token": csrf_tok, "username": "owner1", "password": ""})
        assert no_pw_res.status_code == 401
        assert "enter your password" in no_pw_res.get_data(as_text=True).lower()

        # Wrong password
        wrong_res = tc.post(
            "/login",
            data={"csrf_token": csrf_tok, "username": "owner1", "password": secrets.token_urlsafe(8)},
        )
        assert wrong_res.status_code == 401
        assert "wrong username or password" in wrong_res.get_data(as_text=True).lower()

        # Valid login
        ok_res = tc.post(
            "/login",
            data={"csrf_token": csrf_tok, "username": "owner1", "password": ephemeral_secret},
        )
        assert ok_res.status_code == 302
        assert tc.get("/").status_code == 200

        # Mutating API without CSRF token must be rejected
        no_csrf = tc.post("/api/assistant", json={"message": "Which product generated the highest revenue?"})
        assert no_csrf.status_code == 400

        # Logout with CSRF clears session and blocks subsequent API call
        app_csrf = tc.get("/api/auth/me").get_json()["csrf_token"]
        out_res = tc.post("/logout", data={"csrf_token": app_csrf})
        assert out_res.status_code == 302
        assert tc.get("/api/dashboard").status_code == 401


def test_cli_create_user_hashes_password_in_sqlite(app_and_db):
    app, db_file = app_and_db
    ephemeral_secret = secrets.token_urlsafe(14)
    runner = app.test_cli_runner()
    result = runner.invoke(
        args=["create-user", "--username", "cli_owner", "--full-name", "CLI Shop"],
        input=f"{ephemeral_secret}\n{ephemeral_secret}\n",
    )
    assert result.exit_code == 0
    assert "Created user 'cli_owner'" in result.output

    with get_connection(db_file) as conn:
        row = conn.execute("SELECT username, password_hash FROM users WHERE username = ?", ("cli_owner",)).fetchone()
    assert row is not None
    assert row["password_hash"] != ephemeral_secret
    assert ":" in row["password_hash"]


def test_health_and_demo_seed(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["data_source"] == "demo"
    assert data["datasets"]["sales"]["row_count"] > 1000
    assert data["datasets"]["inventory"]["row_count"] == 18
    assert data["datasets"]["products"]["row_count"] == 18


def test_dashboard_metrics_match_sample_csvs(client):
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.get_json()

    sales_csv = pd.read_csv(Path("sample_data/Sales.csv"))
    inv_csv = pd.read_csv(Path("sample_data/Inventory.csv"))

    assert data["kpis"]["total_revenue"] == pytest.approx(sales_csv["Sales Value"].sum(), abs=0.5)
    assert data["kpis"]["total_products"] == len(inv_csv)
    assert data["kpis"]["total_stock"] == pytest.approx(inv_csv["Current Stock"].sum(), abs=0.5)
    assert len(data["best_selling_products"]) == 5
    assert len(data["monthly_sales"]) >= 4
    assert len(data["ai_insights"]) >= 2


def test_sales_granularities_and_anomalies(client):
    for gran in ("daily", "weekly", "monthly"):
        res = client.get(f"/api/sales?granularity={gran}")
        assert res.status_code == 200
        data = res.get_json()
        assert len(data["time_series"]) > 0
        assert len(data["product_comparison"]) == 18

    daily = client.get("/api/sales?granularity=daily").get_json()
    assert len(daily["anomalies"]) >= 1


def test_inventory_endpoint(client):
    res = client.get("/api/inventory")
    assert res.status_code == 200
    data = res.get_json()
    assert data["summary"]["total_products"] == 18
    assert data["summary"]["low_stock_count"] >= 3


def test_ml_forecasting_all_products_and_insufficient_guard(client):
    prod_res = client.get("/api/forecasting/products")
    assert prod_res.status_code == 200
    products = prod_res.get_json()["products"]
    assert len(products) == 18

    # Verify every product works cleanly across horizons
    for p in products:
        for horizon in (7, 30, 90):
            res = client.get(f"/api/forecasting?product={p['product']}&horizon={horizon}")
            assert res.status_code == 200
            fc = res.get_json()
            if not p["sufficient_data"]:
                assert fc["sufficient_data"] is False
                assert fc["forecast"] == []
                assert "active sales day" in fc["data_status"]["message"].lower()
            else:
                assert fc["sufficient_data"] is True
                assert len(fc["forecast"]) == horizon
                assert fc["summary"]["total_predicted_units"] >= 0
                assert len(fc["factors"]) >= 3


def test_alerts_and_purchase_recommendations(client):
    alerts_res = client.get("/api/alerts")
    assert alerts_res.status_code == 200
    alerts_data = alerts_res.get_json()
    alert_types = {a["alert_type"] for a in alerts_data["alerts"]}
    assert "slow_moving" in alert_types
    assert "unexpected_shortage" in alert_types or "stockout_imminent" in alert_types

    rec_res = client.get("/api/recommendations")
    assert rec_res.status_code == 200
    rec_data = rec_res.get_json()
    assert rec_data["summary"]["total_recommendations"] >= 3
    for r in rec_data["recommendations"]:
        assert r["recommended_qty"] > 0
        assert r["estimated_cost"] == pytest.approx(r["recommended_qty"] * r["unit_cost"], abs=0.05)


def test_ai_assistant_grounded_answers(client):
    questions = [
        "Which product generated the highest revenue?",
        "Which products have low stock?",
        "What are my best-selling products?",
        "Which products are moving slowly?",
        "What should I reorder?",
        "What is the expected demand next month?",
    ]
    for q in questions:
        res = client.post("/api/assistant", json={"message": q})
        assert res.status_code == 200
        data = res.get_json()
        assert data["reply"]
        assert "error" not in data


def test_csv_upload_validation_and_live_recalculation(client):
    # 1. Reject invalid columns
    bad_csv = b"WrongCol,OtherCol\n1,2\n"
    res = client.post(
        "/api/upload",
        data={"inventory": (io.BytesIO(bad_csv), "Inventory.csv")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 400
    assert "Missing required column" in res.get_json()["errors"][0]

    # 2. Reject negative stock / invalid date
    bad_sales = b"Date,Product,Quantity,Selling Price,Sales Value\nnot-a-date,Widget,-5,10,50\n"
    res2 = client.post(
        "/api/upload",
        data={"sales": (io.BytesIO(bad_sales), "Sales.csv")},
        content_type="multipart/form-data",
    )
    assert res2.status_code == 400
    assert len(res2.get_json()["errors"]) >= 2

    # 3. Upload valid custom dataset across all 3 CSVs and verify dashboard recalculates
    custom_products = b"Product Name,Product Category,Product Attributes\nCustom Gadget,Electronics,Compact\n"
    custom_inventory = b"Product,Current Stock,Reorder Level,Unit Cost,Supplier Lead Time\nCustom Gadget,5,20,10.00,4\n"
    custom_sales = (
        b"Date,Product,Quantity,Selling Price,Sales Value\n"
        b"2026-12-10,Custom Gadget,4,25.00,100.00\n"
        b"2026-12-11,Custom Gadget,6,25.00,150.00\n"
    )
    res3 = client.post(
        "/api/upload",
        data={
            "products": (io.BytesIO(custom_products), "Products.csv"),
            "inventory": (io.BytesIO(custom_inventory), "Inventory.csv"),
            "sales": (io.BytesIO(custom_sales), "Sales.csv"),
        },
        content_type="multipart/form-data",
    )
    assert res3.status_code == 200
    assert res3.get_json()["data_source"] == "uploaded"

    dash = client.get("/api/dashboard").get_json()
    assert dash["data_source"] == "uploaded"
    assert dash["kpis"]["total_revenue"] == pytest.approx(250.0)
    assert dash["kpis"]["total_products"] == 1
    assert dash["kpis"]["total_stock"] == pytest.approx(5.0)
    assert dash["kpis"]["low_stock_count"] == 1

    # Forecast must honestly report insufficient data (only 2 days)
    fc = client.get("/api/forecasting?product=Custom Gadget&horizon=30").get_json()
    assert fc["sufficient_data"] is False

    # Reset back to demo data
    reset_res = client.post("/api/upload/reset-demo")
    assert reset_res.status_code == 200
    assert client.get("/api/health").get_json()["data_source"] == "demo"


def test_date_range_filtering_and_conditional_profit(client):
    all_dash = client.get("/api/dashboard?range=all").get_json()
    d7_dash = client.get("/api/dashboard?range=7d").get_json()
    today_dash = client.get("/api/dashboard?range=today").get_json()

    assert all_dash["kpis"]["total_revenue"] > d7_dash["kpis"]["total_revenue"]
    assert d7_dash["kpis"]["total_revenue"] > today_dash["kpis"]["total_revenue"]
    assert all_dash["kpis"]["profit_available"] is True
    assert all_dash["kpis"]["total_profit"] > 0

    custom_sales = client.get(
        "/api/sales?granularity=daily&range=custom&start_date=2026-12-01&end_date=2026-12-10"
    ).get_json()
    assert len(custom_sales["time_series"]) == 10
    assert len(custom_sales["category_performance"]) >= 4

    # Upload inventory with 0 unit cost and verify profit is NOT fabricated
    zero_cost_inv = (
        b"Product,Current Stock,Reorder Level,Unit Cost,Supplier Lead Time\n"
        b"Wireless Ergonomic Mouse,20,10,0,5\n"
    )
    client.post(
        "/api/upload",
        data={"inventory": (io.BytesIO(zero_cost_inv), "Inventory.csv")},
        content_type="multipart/form-data",
    )
    no_cost_dash = client.get("/api/dashboard?range=all").get_json()
    assert no_cost_dash["kpis"]["profit_available"] is False
    assert no_cost_dash["kpis"]["total_profit"] is None


def test_inventory_snapshot_anomalies_and_data_quality_checker(client):
    # Upload a new Inventory.csv with a sharp stock drop on Wireless Ergonomic Mouse (42 -> 5)
    dropped_inv = (
        b"Product,Current Stock,Reorder Level,Unit Cost,Supplier Lead Time\n"
        b"Wireless Ergonomic Mouse,5,35,16.50,5\n"
        b"Mechanical Keyboard Pro,28,25,42.00,7\n"
    )
    res = client.post(
        "/api/upload",
        data={"inventory": (io.BytesIO(dropped_inv), "Inventory.csv")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 200

    alerts = client.get("/api/alerts").get_json()
    inv_anom_types = {a["type"] for a in alerts["inventory_anomalies"]}
    assert "stock_drop" in inv_anom_types

    # Data quality checker flags cross-file missing inventory items
    quality = client.get("/api/upload/quality").get_json()
    assert quality["total_issues"] >= 1
    assert 0 <= quality["quality_score"] <= 100


def test_suppliers_purchase_orders_and_notifications(client):
    sup_res = client.get("/api/suppliers")
    assert sup_res.status_code == 200
    sup_data = sup_res.get_json()
    assert sup_data["summary"]["total_suppliers"] >= 5

    # Create a new supplier
    add_res = client.post(
        "/api/suppliers",
        json={"name": "FastTrack Electronics", "lead_time_days": 4, "contact_person": "Asha"},
    )
    assert add_res.status_code == 201
    sup_id = add_res.get_json()["id"]

    # Create PO for 27-Inch IPS Monitor (initial stock 6)
    po_res = client.post(
        "/api/purchase-orders",
        json={"product": "27-Inch IPS Monitor", "supplier_id": sup_id, "quantity": 10},
    )
    assert po_res.status_code == 201

    # Find newly created PO id and mark Received -> stock should increase from 6 to 16
    orders = client.get("/api/suppliers").get_json()["purchase_orders"]
    created_po = orders[0]
    patch_res = client.patch(f"/api/purchase-orders/{created_po['id']}", json={"status": "Received"})
    assert patch_res.status_code == 200

    inv = client.get("/api/inventory").get_json()["items"]
    monitor = next(i for i in inv if i["product"] == "27-Inch IPS Monitor")
    assert monitor["current_stock"] == 16

    notifs = client.get("/api/notifications")
    assert notifs.status_code == 200
    assert notifs.get_json()["total_count"] >= 1


def test_business_report_exports_pdf_excel_csv(client):
    pdf_res = client.get("/api/reports/pdf?range=30d")
    assert pdf_res.status_code == 200
    assert pdf_res.data.startswith(b"%PDF")

    xlsx_res = client.get("/api/reports/excel?range=30d")
    assert xlsx_res.status_code == 200
    assert xlsx_res.data[:2] == b"PK"

    csv_sales = client.get("/api/reports/csv?dataset=sales&range=7d")
    assert csv_sales.status_code == 200
    assert b"product,quantity,selling_price_inr,sales_value_inr" in csv_sales.data

    csv_inv = client.get("/api/reports/csv?dataset=inventory")
    assert csv_inv.status_code == 200
    assert b"current_stock" in csv_inv.data


def test_ai_what_if_and_digital_twin_simulations(client):
    prods = client.get("/api/ai/simulator/products").get_json()["products"]
    assert len(prods) == 18

    sim = client.post(
        "/api/ai/what-if",
        json={
            "product": "USB-C Multiport Hub",
            "selling_price": 55.0,
            "expected_daily_demand": 5.0,
            "purchase_quantity": 100,
            "supplier_lead_time": 7,
            "horizon_days": 30,
        },
    )
    assert sim.status_code == 200
    sim_data = sim.get_json()
    assert sim_data["simulated"]["projected_revenue"] > 0
    assert len(sim_data["simulated"]["daily_stock"]) == 30

    # Input validation check
    bad_sim = client.post("/api/ai/what-if", json={"product": "USB-C Multiport Hub", "selling_price": -10})
    assert bad_sim.status_code == 400

    twin = client.post(
        "/api/ai/digital-twin",
        json={"product": "Wireless Ergonomic Mouse", "demand_surge_pct": 50, "supplier_delay_days": 6, "stock_shock_pct": -10},
    )
    assert twin.status_code == 200
    twin_data = twin.get_json()
    assert len(twin_data["stressed"]["stock_series"]) == 30
    assert "revenue_at_risk" in twin_data["impact"]


def test_decision_explainer_dead_stock_cash_flow_and_leakage(client):
    recs = client.get("/api/recommendations").get_json()["recommendations"]
    assert len(recs) > 0
    for r in recs:
        exp = r["decision_explainer"]
        assert exp["what"] and exp["why"] and exp["expected_impact"] and exp["confidence_and_limitations"]
        assert len(exp["supporting_data"]) >= 3

    ds = client.get("/api/ai/dead-stock?days=30&max_units=2").get_json()
    assert ds["summary"]["dead_stock_count"] >= 3
    assert ds["summary"]["capital_tied_up"] > 0
    assert ds["items"][0]["actions"]["bundle"]

    cf = client.get("/api/ai/cash-flow?days=30").get_json()
    assert cf["actual"]["last_30d_revenue"] > 0
    assert cf["estimated"]["projected_sales_inflow"] > 0
    assert any(t["kind"] == "Actual" for t in cf["timeline"])
    assert any(t["kind"] == "Estimated" for t in cf["timeline"])

    leak = client.get("/api/ai/profit-leakage").get_json()
    assert leak["summary"]["findings_count"] >= 2
    assert leak["summary"]["total_estimated_impact"] > 0


def test_supplier_reliability_seasonal_briefing_and_chat_charts(client):
    sups = client.get("/api/suppliers").get_json()["suppliers"]
    assert any(s["reliability_sufficient"] is True for s in sups)

    # New supplier with 0 completed orders must honestly report insufficient history
    new_sup = client.post("/api/suppliers", json={"name": "ZeroHistory Vendor", "lead_time_days": 5}).get_json()
    sups_after = client.get("/api/suppliers").get_json()["suppliers"]
    zero_sup = next(s for s in sups_after if s["id"] == new_sup["id"])
    assert zero_sup["reliability_sufficient"] is False
    assert zero_sup["reliability_score"] is None

    # Seasonal + manual event creation/deletion
    seasonal = client.get("/api/ai/seasonal").get_json()
    assert len(seasonal["weekday_pattern"]) == 7
    ev = client.post(
        "/api/ai/seasonal/events",
        json={"name": "Spring Promo", "event_date": "2027-03-01", "duration_days": 5, "category": "Peripherals", "expected_lift_pct": 25},
    )
    assert ev.status_code == 201
    ev_id = ev.get_json()["id"]
    assert client.delete(f"/api/ai/seasonal/events/{ev_id}").status_code == 200

    # Daily AI briefing
    briefing = client.get("/api/ai/daily-briefing").get_json()
    assert briefing["sales_performance"]["last_7d_revenue"] > 0
    assert len(briefing["important_insights"]) >= 2

    # Talk to Your Data returns chart specs
    chat = client.post("/api/assistant", json={"message": "Which product generated the highest revenue?"}).get_json()
    assert chat["chart"]["values"]
    chat_cf = client.post("/api/assistant", json={"message": "Show my 30-day cash flow outlook"}).get_json()
    assert chat_cf["chart"]["values"]


def test_indian_rupee_formatting_across_services(client):
    from backend.services.currency import format_inr

    assert format_inr(1000, decimals=0) == "₹1,000"
    assert format_inr(10000, decimals=0) == "₹10,000"
    assert format_inr(100000, decimals=0) == "₹1,00,000"
    assert format_inr(1000000, decimals=0) == "₹10,00,000"
    assert format_inr(10000000, decimals=0) == "₹1,00,00,000"

    dash = client.get("/api/dashboard").get_json()
    assert "$" not in str(dash["ai_insights"])
    assert "₹" in str(dash["ai_insights"])

    chat = client.post("/api/assistant", json={"message": "Which product generated the highest revenue?"}).get_json()
    assert "$" not in chat["reply"]
    assert "₹" in chat["reply"]

    recs = client.get("/api/recommendations").get_json()
    assert "$" not in str(recs["recommendations"])
    assert "₹" in str(recs["recommendations"])

    leak = client.get("/api/ai/profit-leakage").get_json()
    assert "$" not in str(leak["findings"])
    assert "₹" in str(leak["findings"])

    preview = client.get("/api/upload/status").get_json()["previews"]["sales"]["rows"][0]
    assert preview[3].startswith("₹")
    assert preview[4].startswith("₹")


def test_phase2_top_navigation_and_minimal_header(client):
    html = client.get("/").get_data(as_text=True)
    # 6 top-bar sections
    for label in ("Home", "Sales", "Stock", "Buying", "Reports", "Ask AI"):
        assert f"<span>{label}</span>" in html
    # Minimal header elements + single Demo data badge
    assert 'id="page-title"' in html
    assert 'id="header-upload-btn"' in html
    assert "Upload data" in html
    assert 'id="profile-menu-btn"' in html
    assert 'id="demo-data-badge"' in html
    assert "Demo data" in html
    # Removed sidebar & duplicate banners
    assert 'id="sidebar"' not in html
    assert 'id="demo-notice-strip"' not in html
    assert 'id="ai-tips-strip"' not in html


def test_phase3_home_actions_and_plain_summary(client):
    dash = client.get("/api/dashboard").get_json()
    actions = dash.get("home_actions", [])
    assert [a["id"] for a in actions] == ["stock-running-out", "what-to-reorder", "sales-change"]
    for action in actions:
        assert action["title"]
        assert action["detail"]
        assert action["action_label"]
        assert action["target_page"]
        assert "$" not in action["title"] and "$" not in action["detail"]


def test_phase4_indian_ledger_look_and_no_gradients(client):
    html = client.get("/").get_data(as_text=True)
    assert "Anek Latin" in html
    assert "Mukta" in html
    assert "/static/logo.svg" in html
    assert "AI MSME BI" in html
    assert html.index("AI MSME BI") < html.index('id="page-title"')

    css = Path("frontend/css/styles.css").read_text(encoding="utf-8")
    for var_rule in (
        "--primary: #5B2A6E",
        "--primary-hover: #451F54",
        "--background: #FAF8FB",
        "--text: #221A26",
        "--border: #E7E0EA",
        "--urgent: #B3261E",
        "--warning: #9A5B00",
        "--success: #1B7A4B",
    ):
        assert var_rule in css
    assert "#14604A" not in css
    assert "tabular-nums" in css
    assert "linear-gradient" not in css

    charts_js = Path("frontend/js/charts.js").read_text(encoding="utf-8")
    assert "createLinearGradient" not in charts_js
    assert "#14604A" not in charts_js
    assert "#DC2626" not in charts_js
    assert "Mukta" in charts_js


def test_logo_and_login_theme_variables(anon_client):
    logo_res = anon_client.get("/static/logo.svg")
    assert logo_res.status_code == 200
    svg_text = logo_res.get_data(as_text=True)
    assert "#5B2A6E" in svg_text
    assert ">S<tspan" in svg_text and "S</tspan>" in svg_text

    login_html = anon_client.get("/login").get_data(as_text=True)
    assert "/static/logo.svg" in login_html
    assert "AI MSME BI" in login_html
    assert "--primary: #5B2A6E" in login_html
    assert "#14604A" not in login_html


def test_phase5_motion_timing_first_draw_and_reduced_motion(client):
    css = Path("frontend/css/styles.css").read_text(encoding="utf-8")
    assert "action-slide-away" in css
    assert "tab-panel-enter" in css
    assert "::view-transition-new(main-panel)" in css
    assert "stock-bar-fill" in css
    assert "urgent-pulse-twice" in css
    assert "ai-typing-dot" in css
    assert "success-tick-draw" in css
    assert "btn-is-loading" in css
    assert "prefers-reduced-motion" in css
    assert "livePulse" not in css

    app_js = Path("frontend/js/app.js").read_text(encoding="utf-8")
    assert "startViewTransition" in app_js

    charts_js = Path("frontend/js/charts.js").read_text(encoding="utf-8")
    assert "drawnOnce" in charts_js
    assert "delay: 360" in charts_js
    assert "prefers-reduced-motion" in charts_js

    dash_js = Path("frontend/js/pages/dashboard.js").read_text(encoding="utf-8")
    assert "animateNumbersOnce" in dash_js
    assert "home-action-enter" in dash_js
    assert "completeAction" in dash_js
    assert "action-slide-away" in dash_js

    inv_js = Path("frontend/js/pages/inventory.js").read_text(encoding="utf-8")
    alerts_js = Path("frontend/js/pages/alerts.js").read_text(encoding="utf-8")
    assert "stock-bar-fill" in inv_js
    assert "urgent-pulse-twice" in inv_js and "urgent-pulse-twice" in alerts_js

    reports_js = Path("frontend/js/pages/reports.js").read_text(encoding="utf-8")
    upload_js = Path("frontend/js/pages/upload.js").read_text(encoding="utf-8")
    assistant_js = Path("frontend/js/pages/assistant.js").read_text(encoding="utf-8")
    assert "success-tick-draw" in reports_js and "success-tick-draw" in upload_js
    assert "ai-typing-indicator" in assistant_js

    api_js = Path("frontend/js/api.js").read_text(encoding="utf-8")
    assert "withButtonLoading" in api_js

    login_html = Path("frontend/login.html").read_text(encoding="utf-8")
    assert "moving-box" in login_html
    assert "shelfToSaleBox" in login_html
    assert "prefers-reduced-motion" in login_html







"""Business Report Generator API endpoints (PDF, Excel, CSV)."""

from flask import Blueprint, Response, current_app, request

from backend.services.report_generator import (
    generate_csv_export,
    generate_excel_report,
    generate_pdf_report,
)

report_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@report_bp.get("/pdf")
def export_pdf():
    db_path = current_app.config.get("DB_PATH")
    range_key = request.args.get("range", "all")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    pdf_bytes = generate_pdf_report(range_key, start_date, end_date, db_path)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=MSME_Business_Report.pdf"},
    )


@report_bp.get("/excel")
def export_excel():
    db_path = current_app.config.get("DB_PATH")
    range_key = request.args.get("range", "all")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    xlsx_bytes = generate_excel_report(range_key, start_date, end_date, db_path)
    return Response(
        xlsx_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=MSME_Business_Report.xlsx"},
    )


@report_bp.get("/csv")
def export_csv():
    db_path = current_app.config.get("DB_PATH")
    dataset = request.args.get("dataset", "sales").lower()
    range_key = request.args.get("range", "all")
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    csv_bytes, fname = generate_csv_export(dataset, range_key, start_date, end_date, db_path)
    return Response(
        csv_bytes,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )

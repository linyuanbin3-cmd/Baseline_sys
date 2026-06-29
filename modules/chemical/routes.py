import csv
import io
from datetime import date, datetime, timedelta

from flask import Response, jsonify, render_template, request

from . import chemical_bp
from modules.chemical import services
from modules.chemical.models import ChemicalBatch, ChemicalType
from modules.chemical.schemas import ValidationError, parse_outbound_form
from modules.core.models import Machine


@chemical_bp.route("/")
def chemical_home():
    chemicals = ChemicalType.query.order_by(ChemicalType.name).all()
    chem_outs = (
        ChemicalBatch.query.filter(ChemicalBatch.out_date.isnot(None))
        .order_by(ChemicalBatch.out_date.desc())
        .all()
    )
    machines = Machine.query.order_by(Machine.name).all()

    chem_usage = services.build_chem_usage_map(chem_outs)
    recent_cutoff = date.today() - timedelta(days=30)
    recent_total = sum(
        float(batch.qty or 0)
        for batch in chem_outs
        if batch.out_date and batch.out_date >= recent_cutoff
    )
    latest_out = chem_outs[0] if chem_outs else None
    latest_usage = chem_usage.get(latest_out.id, {}) if latest_out else {}

    return render_template(
        "chemical.html",
        chemicals=chemicals,
        chem_outs=chem_outs,
        chem_usage=chem_usage,
        machines=machines,
        chem_summary={
            "current_chemical": chemicals[0].name if chemicals else "-",
            "recent_total": recent_total,
            "latest_out_date": latest_out.out_date.strftime("%Y-%m-%d") if latest_out else "-",
            "latest_out_person": latest_usage.get("out_person") or "-",
        },
    )


@chemical_bp.route("/api/chem_usage_data/<name>")
def api_chem_usage_data(name):
    data = services.get_usage_series(name)
    return jsonify(data)


@chemical_bp.route("/chem_outbound", methods=["POST"])
def chem_outbound():
    try:
        payload = parse_outbound_form(request.form)
    except ValidationError as exc:
        return jsonify({"status": "error", "msg": str(exc)}), 400

    result = services.save_outbound(payload)
    status = 200 if result.get("status") == "ok" else 400
    return jsonify(result), status


@chemical_bp.route("/chem_export_csv")
def chem_export_csv():
    csv_text = services.export_chemical_csv()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"chem_export_{timestamp}.csv"

    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@chemical_bp.route("/chem_import_csv", methods=["POST"])
def chem_import_csv():
    file = request.files.get("file")
    if not file:
        return jsonify({"status": "error", "msg": "未上传文件"}), 400

    try:
        text = file.read().decode("utf-8-sig")
        csv_reader = csv.DictReader(io.StringIO(text))
        result = services.import_chemical_csv(csv_reader)

        if result.get("status") == "ok":
            return jsonify({"status": "ok", "msg": "导入成功"})
        if result.get("status") == "partial":
            return jsonify(
                {
                    "status": "partial",
                    "msg": "部分导入成功",
                    "errors": result.get("errors", []),
                }
            )
        return jsonify({"status": "error", "msg": "导入失败"}), 400

    except Exception as exc:  # pragma: no cover - 上传错误直接返回
        return jsonify({"status": "error", "msg": str(exc)}), 500

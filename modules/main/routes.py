from typing import List

from flask import flash, redirect, render_template, request, url_for

from modules.core import services as core_services
from modules.core.models import ChemicalBatch, ChemicalType, Machine
from modules.baseline_v2 import services as baseline_services
from modules.main import main_bp


@main_bp.route("/home")
def home():
    return render_template("home.html")


@main_bp.route("/machine/baseline")
def machine_baseline_index():
    return render_template(
        "machine_baseline_index.html",
        baseline_index=build_machine_baseline_index(),
    )


def build_machine_baseline_index() -> dict:
    machines = []
    for machine_code, config in baseline_services.runtime_module_configs().items():
        projects = []
        latest_record = ""
        machine_statuses = []
        machine_messages = []
        for sheet_code, sheet_config in config["sheets"].items():
            project_config = baseline_services.get_project_config(machine_code, sheet_code)
            if not project_config.get("enabled", True) or not project_config.get("show_on_home", True):
                continue
            rows = baseline_services.list_rows(machine_code, sheet_code)
            latest = rows[0].get("date", "") if rows else ""
            try:
                status_result = baseline_services.evaluate_project_status(machine_code, sheet_code)
            except Exception as exc:
                status_result = {
                    "status": "unconfigured",
                    "messages": [f"Status evaluation failed: {exc}"],
                    "latest_record_date": latest,
                    "matched_rules": [],
                }
            status = status_result.get("status") or ("normal" if latest else "pending")
            status_label = baseline_status_label(status)
            status_messages = status_result.get("messages") or []
            latest_status_record = status_result.get("latest_record_date") or latest
            latest_record = max(filter(None, [latest_record, latest]), default="")
            machine_statuses.append(status)
            machine_messages.extend(status_messages)
            projects.append(
                {
                    "machine_code": machine_code,
                    "sheet_code": sheet_code,
                    "monitor_project": baseline_services.project_display_name(machine_code, sheet_code, project_config),
                    "condition_object": baseline_services.project_condition_object(project_config) or baseline_condition_object(sheet_config),
                    "field_template": baseline_services.field_template_display_name(machine_code, sheet_code),
                    "latest_record": latest_status_record or "-",
                    "latest_record_date": latest_status_record or "",
                    "status": status,
                    "status_label": status_label,
                    "status_messages": status_messages,
                    "matched_rules": status_result.get("matched_rules") or [],
                    "submit_url": url_for(
                        "baseline_v2.baseline_v2_submit_page",
                        machine_code=machine_code,
                        sheet_code=sheet_code,
                    ),
                    "trend_url": url_for(
                        "baseline_v2.baseline_v2_trend_page",
                        machine_code=machine_code,
                        sheet_code=sheet_code,
                    ),
                    "import_url": url_for(
                        "baseline_v2.baseline_v2_import_page",
                        machine_code=machine_code,
                        sheet_code=sheet_code,
                    ),
                    "allow_submit": bool(project_config.get("allow_submit", True)),
                    "allow_import": bool(project_config.get("allow_import", True)),
                    "allow_trend": bool(project_config.get("allow_trend", True)),
                }
            )
        machine_entry = {
            "code": machine_code,
            "name": config.get("module_label", machine_code),
            "equipment_type": baseline_equipment_type(machine_code, config),
            "project_count": len(projects),
            "latest_record": latest_record or "-",
            "status": highest_machine_status(machine_statuses),
            "status_label": baseline_status_label(highest_machine_status(machine_statuses)),
            "status_messages": machine_messages,
            "projects": projects,
        }
        machines.append(machine_entry)

    groups = []
    for equipment_type in dict.fromkeys(machine["equipment_type"] for machine in machines):
        groups.append(
            {
                "name": equipment_type,
                "machines": [
                    machine for machine in machines if machine["equipment_type"] == equipment_type
                ],
            }
        )
    return {
        "groups": groups,
        "machines": machines,
        "default_machine": machines[0]["code"] if machines else "",
    }


def baseline_status_label(status: str) -> str:
    return {
        "unconfigured": "未配置",
        "abnormal": "异常",
        "warning": "预警",
        "pending": "待更新",
        "normal": "正常",
    }.get(status, status or "未配置")


def highest_machine_status(statuses: list[str]) -> str:
    priority = {
        "normal": 0,
        "pending": 1,
        "warning": 2,
        "abnormal": 3,
        "unconfigured": 4,
    }
    if not statuses:
        return "unconfigured"
    return max(statuses, key=lambda status: priority.get(status, 4))


def baseline_equipment_type(machine_code: str, config: dict) -> str:
    if machine_code in {"mla150", "dwl66-1", "dwl66-2"}:
        return "直写曝光设备"
    if machine_code == "duv":
        return "DUV 曝光设备"
    if machine_code in {"ma8", "la200"}:
        return "手动曝光设备"
    if machine_code in {"offline-1", "offline-2", "inline"}:
        return "涂胶显影 / 光刻胶"
    if machine_code in {"particle-size", "ellipsometer"}:
        return "颗粒 / 膜厚量测"
    return config.get("module_label", "其他设备")


def baseline_condition_object(sheet_config: dict) -> str:
    targets = sheet_config.get("targets") or []
    if targets:
        return " / ".join(str(target) for target in targets[:3])
    if sheet_config.get("filter_value"):
        return str(sheet_config["filter_value"])
    return "默认条件"


@main_bp.route("/maintain")
def maintain():
    page_machine = request.args.get("page_machine", 1, type=int)
    page_chemical = request.args.get("page_chemical", 1, type=int)
    c_page = request.args.get("c_page", 1, type=int)

    machines = Machine.query.order_by(Machine.name).paginate(
        page=page_machine, per_page=10, error_out=False
    )
    chemicals = ChemicalType.query.order_by(ChemicalType.name).paginate(
        page=page_chemical, per_page=10, error_out=False
    )
    chem_records = ChemicalBatch.query.order_by(ChemicalBatch.out_date.desc()).paginate(
        page=c_page, per_page=10, error_out=False
    )
    all_chems = ChemicalType.query.order_by(ChemicalType.name).all()

    return render_template(
        "maintain.html",
        machines=machines,
        chemicals=chemicals,
        chem_records=chem_records,
        all_chems=all_chems,
    )


@main_bp.route("/maintain/baseline-config")
def baseline_config():
    return render_template(
        "baseline_config.html",
        page_data=baseline_services.build_baseline_config_workspace_data(
            request.args.get("machine_code", ""),
            request.args.get("sheet_code", ""),
            request.args.get("category", ""),
            request.args.get("rule_id", ""),
            request.args.get("tab", ""),
        ),
    )


@main_bp.route("/add_machine", methods=["POST"])
def add_machine():
    name = request.form.get("name")
    result = core_services.add_machine(name)
    flash(result.message, result.category)
    return redirect(url_for("main.maintain"))


@main_bp.route("/delete_machine/<int:mid>", methods=["POST"])
def delete_machine(mid: int):
    result = core_services.delete_machine(mid)
    flash(result.message, result.category)
    return redirect(url_for("main.maintain"))


@main_bp.route("/add_chemical", methods=["POST"])
def add_chemical():
    name = request.form.get("name")
    result = core_services.add_chemical(name)
    flash(result.message, result.category)
    return redirect(url_for("main.maintain"))


@main_bp.route("/delete_chemical/<int:cid>", methods=["POST"])
def delete_chemical(cid: int):
    result = core_services.delete_chemical(cid)
    flash(result.message, "success" if result.ok else "danger")
    return redirect(url_for("main.maintain"))


@main_bp.route("/record_chem_delete_bulk", methods=["POST"])
def record_chem_delete_bulk():
    ids = _parse_ids(request.form.getlist("ids"))
    deleted = core_services.record_chem_delete_bulk(ids)
    if deleted:
        flash(f"已删除 {deleted} 条化学品记录", "success")
    return redirect(url_for("main.maintain"))


@main_bp.route("/record_chem_delete/<int:rid>", methods=["POST"])
def record_chem_delete(rid: int):
    core_services.record_chem_delete(rid)
    flash("化学品记录已删除", "success")
    return redirect(url_for("main.maintain"))


@main_bp.route("/record_chem_update/<int:rid>", methods=["POST"])
def record_chem_update(rid: int):
    core_services.record_chem_update(rid, request.form)
    flash("化学品记录已更新", "success")
    return redirect(url_for("main.maintain"))


@main_bp.route("/reset_data", methods=["POST"])
def reset_data():
    core_services.reset_chemical_records()
    flash("化学品出库记录已重置", "success")
    return redirect(url_for("main.maintain"))


def _parse_ids(values: List[str]) -> List[int]:
    ids: List[int] = []
    for raw in values:
        if raw and raw.isdigit():
            ids.append(int(raw))
    return ids

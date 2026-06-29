from typing import List

from flask import flash, redirect, render_template, request, url_for

from modules.core import services as core_services
from modules.core.models import ChemicalBatch, ChemicalType, Machine
from modules.main import main_bp


@main_bp.route("/home")
def home():
    return render_template("home.html")


@main_bp.route("/machine/baseline")
def machine_baseline_index():
    return render_template("machine_baseline_index.html")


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

from __future__ import annotations

import json
from datetime import date
from io import BytesIO

from flask import abort, jsonify, redirect, render_template, request, send_file, url_for

from . import baseline_v2_bp
from . import services


@baseline_v2_bp.route("/baseline/<machine_code>/<sheet_code>")
def baseline_v2_page(machine_code: str, sheet_code: str):
    if machine_code.strip().lower() == "mla150" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_page", machine_code="mla150", sheet_code="cd"))
    if machine_code.strip().lower() in {"dwl66-1", "dwl66-2"} and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_page", machine_code=machine_code.strip().lower(), sheet_code="cd"))
    if machine_code.strip().lower() == "duv" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_page", machine_code="duv", sheet_code="focus"))
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)

    return render_template(
        "baseline_v2.html",
        page_data=services.build_page_data(machine_code, sheet_code),
    )


@baseline_v2_bp.route("/baseline/<machine_code>/<sheet_code>/submit")
def baseline_v2_submit_page(machine_code: str, sheet_code: str):
    if machine_code.strip().lower() == "mla150" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_submit_page", machine_code="mla150", sheet_code="cd"))
    if machine_code.strip().lower() in {"dwl66-1", "dwl66-2"} and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_submit_page", machine_code=machine_code.strip().lower(), sheet_code="cd"))
    if machine_code.strip().lower() == "duv" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_submit_page", machine_code="duv", sheet_code="focus"))
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    access = services.check_project_access(machine_code, sheet_code, "submit")
    if not access.ok:
        abort(403, description=access.error)

    return render_template(
        "baseline_submit.html",
        page_data=services.build_submit_page_data(machine_code, sheet_code),
    )


@baseline_v2_bp.route("/baseline/<machine_code>/<sheet_code>/trend")
def baseline_v2_trend_page(machine_code: str, sheet_code: str):
    if machine_code.strip().lower() == "mla150" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_trend_page", machine_code="mla150", sheet_code="cd"))
    if machine_code.strip().lower() in {"dwl66-1", "dwl66-2"} and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_trend_page", machine_code=machine_code.strip().lower(), sheet_code="cd"))
    if machine_code.strip().lower() == "duv" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_trend_page", machine_code="duv", sheet_code="focus"))
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    access = services.check_project_access(machine_code, sheet_code, "trend")
    if not access.ok:
        abort(403, description=access.error)

    return render_template(
        "baseline_trend.html",
        page_data=services.build_trend_page_data(machine_code, sheet_code),
    )


@baseline_v2_bp.route("/baseline/<machine_code>/<sheet_code>/import")
def baseline_v2_import_page(machine_code: str, sheet_code: str):
    if machine_code.strip().lower() == "mla150" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_import_page", machine_code="mla150", sheet_code="cd"))
    if machine_code.strip().lower() in {"dwl66-1", "dwl66-2"} and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_import_page", machine_code=machine_code.strip().lower(), sheet_code="cd"))
    if machine_code.strip().lower() == "duv" and sheet_code.strip().lower() == "default":
        return redirect(url_for("baseline_v2.baseline_v2_import_page", machine_code="duv", sheet_code="focus"))
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    access = services.check_project_access(machine_code, sheet_code, "import")
    if not access.ok:
        abort(403, description=access.error)

    return render_template(
        "baseline_import.html",
        page_data=services.build_import_page_data(machine_code, sheet_code),
    )


@baseline_v2_bp.post("/baseline/<machine_code>/<sheet_code>/import/preview")
def baseline_v2_import_page_preview(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    access = services.check_project_access(machine_code, sheet_code, "import")
    if not access.ok:
        abort(403, description=access.error)
    upload = request.files.get("file")
    if not upload:
        return render_template(
            "baseline_import.html",
            page_data=services.build_import_page_data(machine_code, sheet_code, error="请选择 XLSX 文件。"),
        )
    result = services.prepare_single_project_import(machine_code, sheet_code, upload.filename, upload.read())
    if not result.ok:
        return render_template(
            "baseline_import.html",
            page_data=services.build_import_page_data(machine_code, sheet_code, error=result.error),
        )
    return render_template(
        "baseline_import.html",
        page_data=services.build_import_page_data(machine_code, sheet_code, preview=result.data),
    )


@baseline_v2_bp.post("/baseline/<machine_code>/<sheet_code>/import/confirm")
def baseline_v2_import_page_confirm(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    access = services.check_project_access(machine_code, sheet_code, "import")
    if not access.ok:
        abort(403, description=access.error)
    result = services.confirm_single_project_import(machine_code, sheet_code, request.form.get("token", ""))
    if not result.ok:
        return render_template(
            "baseline_import.html",
            page_data=services.build_import_page_data(machine_code, sheet_code, error=result.error),
        )
    return render_template(
        "baseline_import.html",
        page_data=services.build_import_page_data(machine_code, sheet_code, result=result.data),
    )


@baseline_v2_bp.get("/baseline/api/<machine_code>/<sheet_code>/data")
def baseline_v2_data(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
        access = services.check_project_access(machine_code, sheet_code, "trend")
        if not access.ok:
            return jsonify({"ok": False, "error": access.error}), 403
        page_data = services.build_trend_page_data(machine_code, sheet_code)
        return jsonify(
            services.filter_trend_page_data(
                page_data,
                {
                    "group": request.args.get("group", request.args.get("recipe", "")),
                    "metric": request.args.get("metric", ""),
                    "date_range": request.args.get("date_range", ""),
                    "search": request.args.get("search", ""),
                },
            )
        )
    except KeyError:
        abort(404)


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/records")
def baseline_v2_add_record(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    access = services.check_project_access(machine_code, sheet_code, "submit")
    if not access.ok:
        return jsonify({"ok": False, "error": access.error}), 403

    payload = request.get_json(silent=True) or {}
    validation = services.validate_payload(machine_code, sheet_code, payload)
    if not validation.ok:
        return jsonify({"ok": False, "error": validation.error}), 400
    try:
        record = services.create_record(machine_code, sheet_code, payload)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    return jsonify({"ok": True, "id": record.id, "page_data": services.build_page_data(machine_code, sheet_code)})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/records/evaluate-status")
def baseline_v2_evaluate_record_status(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)

    payload = request.get_json(silent=True) or {}
    result = services.evaluate_record_status(machine_code, sheet_code, payload)
    return jsonify({"ok": True, **result})


@baseline_v2_bp.delete("/baseline/api/<machine_code>/<sheet_code>/records")
def baseline_v2_delete_records(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = request.get_json(silent=True) or {}
    result = services.delete_records(machine_code, sheet_code, payload.get("ids") or [])
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data, "page_data": services.build_page_data(machine_code, sheet_code)})


@baseline_v2_bp.put("/baseline/api/<machine_code>/<sheet_code>/records/<int:record_id>")
def baseline_v2_update_record(machine_code: str, sheet_code: str, record_id: int):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = request.get_json(silent=True) or {}
    validation = services.validate_payload(machine_code, sheet_code, payload)
    if not validation.ok:
        return jsonify({"ok": False, "error": validation.error}), 400
    result = services.update_record_by_id(machine_code, sheet_code, record_id, payload)
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 404 if result.error == "Record not found" else 400
    return jsonify({"ok": True, **result.data, "page_data": services.build_page_data(machine_code, sheet_code)})


@baseline_v2_bp.get("/baseline/api/<machine_code>/<sheet_code>/export")
def baseline_v2_export(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    content = services.export_xlsx(
        machine_code,
        sheet_code,
        {
            "recipe": request.args.get("recipe", ""),
            "date_range": request.args.get("date_range", ""),
            "search": request.args.get("search", ""),
        },
    )
    filename = f"baseline_{machine_code}_{sheet_code}_{date.today().isoformat()}.xlsx"
    return send_file(
        BytesIO(content),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=filename,
    )


@baseline_v2_bp.get("/maintain/baseline-config/import-template/<machine_code>/<sheet_code>")
def baseline_blank_import_template(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    content = services.export_blank_import_template(machine_code, sheet_code)
    filename = f"baseline_import_template_{machine_code}_{sheet_code}.xlsx"
    return send_file(
        BytesIO(content),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=filename,
    )


@baseline_v2_bp.get("/maintain/baseline-config/export")
def baseline_config_export():
    content = json.dumps(services.export_baseline_config_bundle(), ensure_ascii=False, indent=2)
    filename = f"baseline_config_{date.today().isoformat()}.json"
    return send_file(
        BytesIO(content.encode("utf-8")),
        mimetype="application/json; charset=utf-8",
        as_attachment=True,
        download_name=filename,
    )


@baseline_v2_bp.post("/maintain/baseline-config/import")
def baseline_config_import():
    payload = request.get_json(silent=True) or {}
    result = services.import_baseline_config_bundle(payload)
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.get("/baseline/api/machines/copy-sources")
def baseline_machine_copy_sources():
    return jsonify({"ok": True, "machines": services.machine_copy_sources()})


@baseline_v2_bp.post("/baseline/api/machines")
def baseline_create_machine():
    result = services.create_baseline_machine(request.get_json(silent=True) or {})
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/import/preview")
def baseline_v2_import_preview(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)

    upload = request.files.get("file")
    if not upload:
        return jsonify({"ok": False, "error": "No file uploaded"}), 400
    result = services.prepare_import(machine_code, sheet_code, upload.filename, upload.read())
    if not result.ok:
        return jsonify({"ok": False, "error": result.error, "data": result.data}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/import/confirm")
def baseline_v2_import_confirm(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = request.get_json(silent=True) or {}
    result = services.confirm_import(payload.get("token", ""), bool(payload.get("overwrite")))
    if not result.ok:
        return jsonify({"ok": False, "error": result.error, "data": result.data}), 409
    return jsonify({"ok": True, **result.data, "page_data": services.build_page_data(machine_code, sheet_code)})


@baseline_v2_bp.get("/baseline/api/<machine_code>/<sheet_code>/config/<config_type>")
def baseline_v2_get_config(machine_code: str, sheet_code: str, config_type: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    if config_type not in {"columns", "charts", "tabs", "calculations", "trend_display", "judgment_rules", "recording_cycle", "project"}:
        abort(404)
    return jsonify({"ok": True, "config": services.get_page_config(machine_code, sheet_code, config_type)})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/project")
def baseline_v2_save_project(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    result = services.save_project_config(machine_code, sheet_code, request.get_json(silent=True) or {})
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.delete("/baseline/api/<machine_code>/<sheet_code>/config/project")
def baseline_v2_reset_project(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    result = services.reset_project_config(machine_code, sheet_code)
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/project/archive")
def baseline_v2_archive_project(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    result = services.archive_project_config(machine_code, sheet_code)
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/columns")
def baseline_v2_save_columns(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = request.get_json(silent=True) or {}
    validation = services.validate_column_config(machine_code, sheet_code, payload)
    if not validation.ok:
        return jsonify({"ok": False, "error": validation.error}), 400
    config = services.save_page_config(machine_code, sheet_code, "columns", validation.data)
    return jsonify({"ok": True, "config": config, "page_data": services.build_page_data(machine_code, sheet_code)})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/calculations")
def baseline_v2_save_calculations(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = request.get_json(silent=True) or {}
    validation = services.validate_calculation_config(machine_code, sheet_code, payload)
    if not validation.ok:
        return jsonify({"ok": False, "error": validation.error}), 400
    config = services.save_page_config(machine_code, sheet_code, "calculations", validation.data)
    return jsonify({"ok": True, "config": config})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/calculations/test")
def baseline_v2_test_calculation(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    result = services.test_calculation_rule(machine_code, sheet_code, request.get_json(silent=True) or {})
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/trend-display")
def baseline_v2_save_trend_display(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = services.merge_config_for_save(
        services.get_page_config(machine_code, sheet_code, "trend_display"),
        request.get_json(silent=True) or {},
    )
    validation = services.validate_trend_display_config(machine_code, sheet_code, payload)
    if not validation.ok:
        return jsonify({"ok": False, "error": validation.error}), 400
    config = services.save_page_config(machine_code, sheet_code, "trend_display", validation.data)
    return jsonify({"ok": True, "config": config})


@baseline_v2_bp.get("/baseline/api/<machine_code>/<sheet_code>/config/judgment-rules")
def baseline_v2_get_judgment_rules(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    return jsonify({"ok": True, "config": services.get_judgment_rules_config(machine_code, sheet_code)})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/judgment-rules")
def baseline_v2_save_judgment_rules(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    result = services.save_judgment_rules_config(machine_code, sheet_code, request.get_json(silent=True) or {})
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.get("/baseline/api/<machine_code>/<sheet_code>/config/recording-cycle")
def baseline_v2_get_recording_cycle(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    return jsonify({"ok": True, "config": services.get_recording_cycle_config(machine_code, sheet_code)})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/recording-cycle")
def baseline_v2_save_recording_cycle(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = services.merge_config_for_save(
        services.get_page_config(machine_code, sheet_code, "recording_cycle"),
        request.get_json(silent=True) or {},
    )
    result = services.save_recording_cycle_config(machine_code, sheet_code, payload)
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 400
    return jsonify({"ok": True, **result.data})


@baseline_v2_bp.delete("/baseline/api/<machine_code>/<sheet_code>/config/columns/<field_key>")
def baseline_v2_delete_column(machine_code: str, sheet_code: str, field_key: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    result = services.delete_column(machine_code, sheet_code, field_key)
    if not result.ok:
        return jsonify({"ok": False, "error": result.error}), 409
    return jsonify({"ok": True, **result.data, "page_data": services.build_page_data(machine_code, sheet_code)})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/charts")
def baseline_v2_save_charts(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = request.get_json(silent=True) or {}
    validation = services.validate_chart_config(machine_code, sheet_code, payload)
    if not validation.ok:
        return jsonify({"ok": False, "error": validation.error}), 400
    config = services.save_page_config(machine_code, sheet_code, "charts", validation.data)
    return jsonify({"ok": True, "config": config, "page_data": services.build_page_data(machine_code, sheet_code)})


@baseline_v2_bp.post("/baseline/api/<machine_code>/<sheet_code>/config/tabs")
def baseline_v2_save_tabs(machine_code: str, sheet_code: str):
    try:
        machine_code, sheet_code = services.normalize_page(machine_code, sheet_code)
    except KeyError:
        abort(404)
    payload = request.get_json(silent=True) or {}
    validation = services.validate_tab_config(machine_code, sheet_code, payload)
    if not validation.ok:
        return jsonify({"ok": False, "error": validation.error}), 400
    config = services.save_page_config(machine_code, sheet_code, "tabs", validation.data)
    return jsonify({"ok": True, "config": config, "page_data": services.build_page_data(machine_code, sheet_code)})

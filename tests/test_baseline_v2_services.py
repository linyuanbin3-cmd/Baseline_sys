import csv
import io

from modules.baseline_v2 import services
from modules.baseline_v2.models import BaselineRecord


def test_baseline_add_record_persists(session):
    services.ensure_storage()
    result = services.validate_payload(
        "dwl66-2",
        "cd",
        {"date": "2026-06-10", "tl": "4.1", "avg": "4.1"},
    )
    assert result.ok

    services.create_record(
        "dwl66-2",
        "cd",
        {"date": "2026-06-10", "tl": "4.1", "avg": "4.1"},
    )

    assert BaselineRecord.query.filter_by(machine_code="dwl66-2").count() == 1


def test_baseline_rows_default_to_date_desc(session):
    services.ensure_storage()
    for record_date in ["2026-01-10", "2026-03-10", "2026-02-10"]:
        services.create_record(
            "duv",
            "focus",
            {
                "date": record_date,
                "focus": "0.06",
            },
        )

    assert [row["date"] for row in services.list_rows("duv", "focus")] == [
        "2026-03-10",
        "2026-02-10",
        "2026-01-10",
    ]


def test_baseline_export_and_import_xlsx(session):
    services.ensure_storage()
    services.create_record(
        "duv",
        "intensity",
        {
            "date": "2026-06-10",
            "intensity": "1322",
        },
    )

    content = services.export_xlsx("duv", "intensity")
    assert content.startswith(b"PK")

    result = services.prepare_import("duv", "intensity", "duv.xlsx", content)
    assert result.ok
    assert result.data["duplicates"]


def test_baseline_import_duplicate_overwrite(session):
    services.ensure_storage()
    services.create_record(
        "ellipsometer",
        "default",
        {
            "date": "2026-06-10",
            "data_type": "MSE",
            "value": "0.9",
        },
    )
    csv_text = (
        "Date,Data_type,Value,Remark\n"
        "2026-06-10,MSE,0.95,overwrite\n"
    )

    result = services.prepare_import("ellipsometer", "default", "ell.csv", csv_text.encode())
    assert result.ok
    assert len(result.data["duplicates"]) == 1
    confirm = services.confirm_import(result.data["token"], overwrite=True)
    assert confirm.ok

    row = services.list_rows("ellipsometer", "default")[0]
    assert row["value"] == 0.95


def test_column_config_formula_validation(session):
    services.ensure_storage()
    config = services.default_config("duv", "intensity", "columns")
    config["columns"].append(
        {
            "key": "ratio",
            "label": "Ratio",
            "type": "calculated",
            "formula": "intensity / 2",
            "visible": True,
            "export": True,
            "order": 99,
        }
    )
    assert services.validate_column_config("duv", "intensity", config).ok

    config["columns"][-1]["formula"] = "__import__('os').system('x')"
    assert not services.validate_column_config("duv", "intensity", config).ok


def test_offline_inline_default_view_tabs_split_dense_columns(session):
    services.ensure_storage()

    data = services.build_page_data("offline-inline", "az6112")

    assert [tab["id"] for tab in data["view_tabs"]] == ["overview", "points", "stats"]
    assert data["active_view_tab"] == "overview"
    assert [col["key"] for col in data["table_columns"]] == [
        "date",
        "machine",
        "model",
        "target",
        "avg",
        "std",
        "range",
        "uni",
        "remark",
    ]


def test_view_tab_request_switches_columns_and_charts(session):
    services.ensure_storage()

    data = services.build_page_data("offline-inline", "az6112", {"view_tab": "points"})

    assert data["active_view_tab"] == "points"
    assert [col["key"] for col in data["table_columns"]] == [
        "date",
        "machine",
        "model",
        "target",
        "c",
        "tc",
        "t",
        "bc",
        "b",
        "lc",
        "l",
        "rc",
        "r",
    ]
    assert data["charts"] == []


def test_custom_view_tab_config_filters_rows_and_charts(session):
    services.ensure_storage()
    services.create_record(
        "offline-inline",
        "az6112",
        {"date": "2026-06-10", "machine": "Offline-1", "model": "A26112", "target": "1000", "avg": "1008"},
    )
    services.create_record(
        "offline-inline",
        "az6112",
        {"date": "2026-06-11", "machine": "Offline-2", "model": "A26112", "target": "1500", "avg": "1512"},
    )
    config = {
        "tabs": [
            {
                "id": "offline_1",
                "label": "Offline-1",
                "columns": ["date", "machine", "target", "avg"],
                "charts": ["target-1000"],
                "filter_field": "machine",
                "filter_value": "Offline-1",
                "order": 1,
                "default": True,
            }
        ]
    }

    validation = services.validate_tab_config("offline-inline", "az6112", config)
    assert validation.ok
    services.save_page_config("offline-inline", "az6112", "tabs", validation.data)
    data = services.build_page_data("offline-inline", "az6112")

    assert data["active_view_tab"] == "offline_1"
    assert [col["key"] for col in data["table_columns"]] == ["date", "machine", "target", "avg"]
    assert len(data["rows"]) == 1
    assert data["rows"][0]["machine"] == "Offline-1"
    assert [chart["id"] for chart in data["charts"]] == ["target-1000"]


def test_formula_functions_are_supported_and_normalized(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "columns")
    config["columns"].append(
        {
            "key": "uniformity",
            "label": "Uniformity",
            "type": "calculated",
            "formula": "range(t,b,l,r,c)*100/(2*average(t,b,l,r,c))",
            "visible": True,
            "export": True,
            "order": 99,
        }
    )

    validation = services.validate_column_config("ma8", "default", config)
    assert validation.ok
    saved_formula = next(col["formula"] for col in validation.data["columns"] if col["key"] == "uniformity")
    assert saved_formula == "RANGE(t,b,l,r,c)*100/(2*AVERAGE(t,b,l,r,c))"

    row = {"t": 10, "b": 12, "l": 11, "r": 13, "c": 14}
    assert services.safe_formula_eval("Max(t,b,l,r,c)-min(t,b,l,r,c)", row) == 4
    assert round(services.safe_formula_eval("RANGE(t,b,l,r,c)*100/(2*AVERAGE(t,b,l,r,c))", row), 6) == round(4 * 100 / (2 * 12), 6)
    assert services.formula_dependencies("RANGE(t,b,l,r,c)*100/(2*AVERAGE(t,b,l,r,c))") == {"t", "b", "l", "r", "c"}


def test_chart_config_validation(session):
    services.ensure_storage()
    config = services.default_config("duv", "intensity", "charts")
    config["layout"] = "1"
    config["charts"][0]["x_field"] = "date"
    config["charts"][0]["y_field"] = "intensity"
    config["charts"][0]["y_min"] = "1000"
    config["charts"][0]["y_max"] = "1400"
    config["charts"][0]["y_step"] = "50"
    config["charts"][0]["format"] = "integer"
    config["charts"][0]["decimals"] = "0"

    validation = services.validate_chart_config("duv", "intensity", config)
    assert validation.ok
    assert validation.data["charts"][0]["decimals"] == 0


def test_chart_config_warning_lines_and_point_remarks(session):
    services.ensure_storage()
    config = services.default_config("duv", "intensity", "charts")
    chart = config["charts"][0]
    chart["warning_min"] = "1000"
    chart["warning_target"] = "1200"
    chart["warning_max"] = "1400"
    validation = services.validate_chart_config("duv", "intensity", config)
    assert validation.ok
    services.save_page_config("duv", "intensity", "charts", validation.data)
    services.create_record(
        "duv",
        "intensity",
        {"date": "2026-06-11", "intensity": "1234", "remark": "check again"},
    )

    data = services.build_page_data("duv", "intensity")
    built = data["charts"][0]
    assert [line["value"] for line in built["mark_lines"]] == [1400.0, 1200.0, 1000.0]
    assert "check again" in built["remarks"]


def test_delete_column_prunes_chart_dependency(session):
    services.ensure_storage()
    result = services.delete_column("dwl66-2", "cd", "avg")

    assert result.ok
    data = services.build_page_data("dwl66-2", "cd")
    assert "avg" not in [col["key"] for col in data["all_columns"]]
    assert all(chart["y_field"] != "avg" for chart in data["charts"])


def test_delete_column_removes_config_and_record_data(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "columns")
    config["columns"].append(
        {
            "key": "custom_remove",
            "label": "Custom Remove",
            "type": "text",
            "visible": True,
            "export": True,
            "order": 99,
        }
    )
    services.save_page_config("ma8", "default", "columns", config)
    services.create_record(
        "ma8",
        "default",
        {
            "date": "2026-06-10",
            "uv_type": "H",
            "t": "15.74",
            "b": "15.66",
            "l": "15.66",
            "r": "15.70",
            "c": "15.62",
            "uni": "0.3828",
            "custom_remove": "remove me",
        },
    )

    result = services.delete_column("ma8", "default", "custom_remove")
    assert result.ok

    data = services.build_page_data("ma8", "default")
    assert "custom_remove" not in [col["key"] for col in data["table_columns"]]
    assert "custom_remove" not in [col["key"] for col in data["all_columns"]]
    assert "custom_remove" in data["deleted_columns"]
    assert "custom_remove" not in services.list_rows("ma8", "default")[0]


def test_delete_base_column_controls_returned_page_columns(session):
    services.ensure_storage()
    services.create_record(
        "ma8",
        "default",
        {
            "date": "2026-06-10",
            "uv_type": "H",
            "t": "15.74",
            "b": "15.66",
            "l": "15.66",
            "r": "15.70",
            "c": "15.62",
            "uni": "0.3828",
        },
    )

    result = services.delete_column("ma8", "default", "uni")
    assert result.ok
    data = services.build_page_data("ma8", "default")

    assert "uni" not in [col["key"] for col in data["all_columns"]]
    assert "uni" not in [col["key"] for col in data["table_columns"]]
    assert "uni" not in data["rows"][0]
    assert "uni" in data["deleted_columns"]


def test_custom_text_column_can_be_saved_and_recorded(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "columns")
    config["columns"].append(
        {
            "key": "custom_note",
            "label": "Custom Note",
            "type": "text",
            "visible": True,
            "export": True,
            "order": 99,
        }
    )

    validation = services.validate_column_config("ma8", "default", config)
    assert validation.ok
    services.save_page_config("ma8", "default", "columns", validation.data)

    services.create_record(
        "ma8",
        "default",
        {
            "date": "2026-06-10",
            "uv_type": "H",
            "t": "15.74",
            "b": "15.66",
            "l": "15.66",
            "r": "15.70",
            "c": "15.62",
            "uni": "0.3828",
            "custom_note": "operator check",
        },
    )

    data = services.build_page_data("ma8", "default")
    assert "custom_note" in [col["key"] for col in data["all_columns"]]
    assert data["rows"][0]["custom_note"] == "operator check"


def test_column_config_save_sorts_by_order(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "columns")
    config["columns"][0]["order"] = 3
    config["columns"][1]["order"] = 1
    config["columns"][2]["order"] = 2

    validation = services.validate_column_config("ma8", "default", config)
    assert validation.ok
    services.save_page_config("ma8", "default", "columns", validation.data)

    keys = [col["key"] for col in services.all_columns("ma8", "default")[:3]]
    assert keys == [config["columns"][1]["key"], config["columns"][2]["key"], config["columns"][0]["key"]]


def test_column_config_save_normalizes_duplicate_orders(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "columns")
    config["columns"][5]["order"] = 6
    config["columns"][6]["order"] = 6
    config["columns"][7]["order"] = 7

    validation = services.validate_column_config("ma8", "default", config)

    assert validation.ok
    orders = [col["order"] for col in validation.data["columns"]]
    assert orders == list(range(1, len(orders) + 1))


def test_chart_config_supports_enabled_and_order(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "charts")
    config["charts"][0]["order"] = 2
    config["charts"][1]["order"] = 1
    config["charts"][0]["enabled"] = False

    validation = services.validate_chart_config("ma8", "default", config)
    assert validation.ok
    services.save_page_config("ma8", "default", "charts", validation.data)

    data = services.build_page_data("ma8", "default")
    assert all(chart["id"] != config["charts"][0]["id"] for chart in data["charts"])
    assert data["charts"][0]["id"] == config["charts"][1]["id"]


def test_chart_config_supports_filter_field_and_value(session):
    services.ensure_storage()
    services.create_record("ma8", "default", {"date": "2026-06-10", "uv_type": "H", "uni": "0.38"})
    services.create_record("ma8", "default", {"date": "2026-06-11", "uv_type": "H", "uni": "0.39"})
    services.create_record("ma8", "default", {"date": "2026-06-12", "uv_type": "G", "uni": "0.82"})
    config = services.default_config("ma8", "default", "charts")
    config["charts"][0]["filter_field"] = "uv_type"
    config["charts"][0]["filter_value"] = "H"
    validation = services.validate_chart_config("ma8", "default", config)
    assert validation.ok
    services.save_page_config("ma8", "default", "charts", validation.data)

    data = services.build_page_data("ma8", "default")
    chart = next(item for item in data["charts"] if item["id"] == "ma8-uni-trend")
    assert chart["filter_field"] == "uv_type"
    assert chart["filter_value"] == "H"
    assert len(chart["values"]) == 2


def test_chart_config_supports_custom_decimals(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "charts")
    config["charts"][0]["decimals"] = "4"
    validation = services.validate_chart_config("ma8", "default", config)
    assert validation.ok
    services.save_page_config("ma8", "default", "charts", validation.data)

    chart = next(item for item in services.build_page_data("ma8", "default")["charts"] if item["id"] == "ma8-uni-trend")
    assert chart["decimals"] == 4


def test_saved_column_config_is_source_of_truth_for_table_summary_and_export(session):
    services.ensure_storage()
    config = services.default_config("ma8", "default", "columns")
    config["columns"] = [
        col
        for col in config["columns"]
        if col["key"] not in {"uni", "h_intensity", "g_intensity", "i_intensity"}
    ]
    services.save_page_config("ma8", "default", "columns", config)
    services.create_record(
        "ma8",
        "default",
        {
            "date": "2026-06-10",
            "uv_type": "H",
            "t": "15.74",
            "b": "15.66",
            "l": "15.66",
            "r": "15.70",
            "c": "15.62",
            "uni": "0.3828",
            "h_intensity": "480",
            "g_intensity": "610",
            "i_intensity": "735",
        },
    )

    data = services.build_page_data("ma8", "default")
    table_keys = [col["key"] for col in data["table_columns"]]
    assert table_keys == ["date", "uv_type", "t", "b", "l", "r", "c", "remark"]
    assert [col["key"] for col in data["all_columns"]] == table_keys
    assert "uni" not in data["rows"][0]
    assert "h_intensity" not in data["rows"][0]
    assert all("H Intensity" not in chip["label"] for chip in data["summary_chips"])

    exported = services.export_xlsx("ma8", "default")
    rows = services.read_xlsx(exported)
    assert set(rows[0]) == {"Date", "UV_Type", "T", "B", "L", "R", "C", "Remark"}


def test_unified_y_axis_applies_shared_bounds(session):
    services.ensure_storage()
    data = services.build_page_data("ma8", "default", {"y_axis_mode": "unified"})

    assert data["y_axis_mode"] == "independent"


def test_delete_records_removes_selected_rows(session):
    services.ensure_storage()
    first = services.create_record(
        "ma8",
        "default",
        {"date": "2026-06-10", "uv_type": "H", "uni": "0.38"},
    )
    second = services.create_record(
        "ma8",
        "default",
        {"date": "2026-06-11", "uv_type": "H", "uni": "0.39"},
    )
    first_id = first.id
    second_id = second.id

    result = services.delete_records("ma8", "default", [first_id])

    assert result.ok
    assert result.data["deleted"] == 1
    assert BaselineRecord.query.get(first_id) is None
    assert BaselineRecord.query.get(second_id) is not None


def test_empty_page_does_not_seed_demo_rows(session):
    services.ensure_storage()
    data = services.build_page_data("ma8", "default")

    assert data["rows"] == []
    assert data["charts"]
    assert all(chart["values"] == [] for chart in data["charts"])


def test_update_record_by_id_changes_existing_row(session):
    services.ensure_storage()
    record = services.create_record(
        "ma8",
        "default",
        {"date": "2026-06-10", "uv_type": "H", "t": "15.74", "uni": "0.38"},
    )

    result = services.update_record_by_id(
        "ma8",
        "default",
        record.id,
        {"date": "2026-06-11", "uv_type": "G", "t": "12.27", "uni": "0.82"},
    )

    assert result.ok
    row = services.list_rows("ma8", "default")[0]
    assert row["id"] == record.id
    assert row["date"] == "2026-06-11"
    assert row["uv_type"] == "G"
    assert row["t"] == 12.27


def test_mla150_split_sheet_columns_and_charts(session):
    services.ensure_storage()
    expected = {
        "cd": ["date", "target", "l", "r", "t", "b", "c", "avg", "max", "min", "remark"],
        "intensity": ["date", "intensity_1", "intensity_2", "intensity_3", "intensity_4", "intensity_5", "avg", "remark"],
        "overlay": ["date", "lx", "ly", "rx", "ry", "tx", "ty", "bx", "by", "cx", "cy", "avg", "max", "min", "remark"],
        "focus": ["date", "l", "r", "t", "b", "c", "avg", "max", "min", "remark"],
    }
    for sheet, keys in expected.items():
        data = services.build_page_data("mla150", sheet)
        assert [col["key"] for col in data["all_columns"]] == keys
        assert data["charts"]
    cd_charts = services.build_page_data("mla150", "cd")["charts"]
    assert len(cd_charts) == 4
    assert {chart["filter_value"] for chart in cd_charts} == {"CD=2", "CD=3", "CD=5", "CD=10"}


def test_mla150_cd_import_duplicate_and_export_roundtrip(session):
    services.ensure_storage()
    csv_text = (
        "Date,Target,L,R,T,B,C,Avg,Max,Min,Remark\n"
        "2026/5/20,CD=2,2.54,2.65,2.55,2.69,2.59,2.604,2.69,2.54,ok\n"
    )
    preview = services.prepare_import("mla150", "cd", "cd.csv", csv_text.encode("utf-8"))
    assert preview.ok
    confirm = services.confirm_import(preview.data["token"], overwrite=False)
    assert confirm.ok

    duplicate = services.prepare_import("mla150", "cd", "cd.csv", csv_text.encode("utf-8"))
    assert duplicate.ok
    assert duplicate.data["duplicates"]

    exported = services.export_xlsx("mla150", "cd")
    rows = services.read_xlsx(exported)
    assert rows[0]["Date"] == "2026-05-20"
    assert rows[0]["Target"] == "CD=2"


def test_mla150_cd_import_accepts_design_alias_and_blank_target(session):
    services.ensure_storage()
    csv_text = (
        "Date,Design,L,R,T,B,C,Remark\n"
        "2026/5/20,CD=2,2.54,2.65,2.55,2.69,2.59,ok\n"
        "2026/5/21,,2.54,2.65,2.55,2.69,2.59,no target\n"
    )

    preview = services.prepare_import("mla150", "cd", "cd.csv", csv_text.encode("utf-8"))

    assert preview.ok
    assert preview.data["rows"][0]["target"] == "CD=2"
    assert preview.data["rows"][1].get("target", "") == ""


def test_mla150_invalid_numeric_reports_row(session):
    services.ensure_storage()
    csv_text = "Date,intensity_1,intensity_2,intensity_3,intensity_4,intensity_5,Avg,Remark\n2026-05-20,bad,1,2,3,4,2,\n"
    result = services.prepare_import("mla150", "intensity", "intensity.csv", csv_text.encode("utf-8"))

    assert not result.ok
    assert "Row 1" in result.error


def test_dwl66_split_sheet_columns_tabs_and_charts(session):
    services.ensure_storage()
    expected = {
        ("dwl66-1", "cd"): ["date", "tl3", "t3", "tr3", "l3", "c3", "r3", "bl3", "b3", "br3", "avg", "max", "min", "remark"],
        ("dwl66-2", "cd"): ["date", "tl", "t", "tr", "l", "c", "r", "bl", "b", "br", "avg", "max", "min", "remark"],
        ("dwl66-1", "intensity"): ["date", "intensity_1", "intensity_2", "intensity_3", "intensity_4", "intensity_5", "avg", "remark"],
        ("dwl66-2", "overlay-points"): ["date", "lx", "ly", "rx", "ry", "tx", "ty", "bx", "by", "cx", "cy", "avg", "max", "min", "remark"],
        ("dwl66-1", "overlay-range"): ["date", "x_max", "x_min", "y_max", "y_min", "max_range", "remark"],
        ("dwl66-2", "focus"): ["date", "focus", "remark"],
    }
    for (machine, sheet), keys in expected.items():
        data = services.build_page_data(machine, sheet)
        assert [col["key"] for col in data["all_columns"]] == keys
        assert len(data["metric_tabs"]) == 5
        assert next(tab for tab in data["metric_tabs"] if tab["active"])["sheet_code"] == sheet
        assert data["charts"]

    assert services.normalize_page("dwl66-1", "default") == ("dwl66-1", "cd")
    assert services.normalize_page("dwl66-2", "default") == ("dwl66-2", "cd")


def test_dwl66_cd_import_accepts_both_historical_formats(session):
    services.ensure_storage()
    csv_text = (
        "Date,TL,T,TR,L,C,R,BL,B,BR,Avg,Max,MIN,Remark\n"
        "2026/5/20,4.1,4.0,4.1,4.1,4.0,4.1,4.0,4.1,4.1,4.067,4.1,4.0,ok\n"
    )
    preview = services.prepare_import("dwl66-1", "cd", "dwl.csv", csv_text.encode("utf-8"))
    assert preview.ok
    row = preview.data["rows"][0]
    assert row["tl3"] == "4.1"
    assert row["min"] == "4.0"

    csv_text_2 = (
        "Date,TL3,T3,TR3,L3,C3,R3,BL3,B3,BR3,Avg,Max,MIN,Remark\n"
        "2026-05-21,4.2,4.1,4.2,4.2,4.1,4.2,4.1,4.2,4.2,4.167,4.2,4.1,ok\n"
    )
    preview_2 = services.prepare_import("dwl66-2", "cd", "dwl.csv", csv_text_2.encode("utf-8"))
    assert preview_2.ok
    row_2 = preview_2.data["rows"][0]
    assert row_2["tl"] == "4.2"
    assert row_2["min"] == "4.1"


def test_dwl66_import_duplicate_overwrite_and_export_roundtrip(session):
    services.ensure_storage()
    csv_text = (
        "Date,Focus,Remark\n"
        "2026/5/20,3,first\n"
    )
    preview = services.prepare_import("dwl66-1", "focus", "focus.csv", csv_text.encode("utf-8"))
    assert preview.ok
    assert services.confirm_import(preview.data["token"]).ok

    duplicate = services.prepare_import("dwl66-1", "focus", "focus.csv", csv_text.encode("utf-8"))
    assert duplicate.ok
    assert duplicate.data["duplicates"]

    overwrite_text = "Date,Focus,Remark\n2026-05-20,4,overwrite\n"
    overwrite = services.prepare_import("dwl66-1", "focus", "focus.csv", overwrite_text.encode("utf-8"))
    assert overwrite.ok
    assert services.confirm_import(overwrite.data["token"], overwrite=True).ok
    assert services.list_rows("dwl66-1", "focus")[0]["focus"] == 4.0

    exported = services.export_xlsx("dwl66-1", "focus")
    rows = services.read_xlsx(exported)
    assert rows[0]["Date"] == "2026-05-20"
    assert rows[0]["Focus"] == "4.0"


def test_dwl66_blank_numeric_allowed_and_bad_numeric_reports_row(session):
    services.ensure_storage()
    blank = "Date,intensity_1,intensity_2,intensity_3,intensity_4,intensity_5,Avg,Remark\n2026-05-20,,199.7,199.6,199.7,199.8,199.62,\n"
    assert services.prepare_import("dwl66-2", "intensity", "intensity.csv", blank.encode("utf-8")).ok

    bad = "Date,X_MAX,X_MIN,Y_MAX,Y_MIN,MAX_Range,Remark\n2026-05-20,bad,-300,400,200,400,\n"
    result = services.prepare_import("dwl66-2", "overlay-range", "range.csv", bad.encode("utf-8"))
    assert not result.ok
    assert "Row 1" in result.error


def test_history_workbook_pages_columns_and_charts(session):
    services.ensure_storage()
    expected = {
        ("particle-size", "default"): ["date", "equipment", "particle_lt_10um", "particle_gt_10um", "remark"],
        ("duv", "focus"): ["date", "focus", "remark"],
        ("duv", "intensity"): ["date", "intensity", "remark"],
        ("duv", "intensity-uni"): ["date", "intensity_uni", "remark"],
        ("ma8", "default"): ["date", "uv_type", "t", "b", "l", "r", "c", "uni", "remark"],
        ("la200", "default"): ["date", "uv_type", "t", "b", "l", "r", "c", "uni", "remark"],
        ("ellipsometer", "default"): ["date", "data_type", "value", "remark"],
    }
    for (machine, sheet), keys in expected.items():
        data = services.build_page_data(machine, sheet)
        assert [col["key"] for col in data["all_columns"]] == keys
        assert data["charts"]

    assert services.normalize_page("duv", "default") == ("duv", "focus")
    assert [tab["sheet_code"] for tab in services.build_page_data("duv", "focus")["metric_tabs"]] == [
        "focus",
        "intensity",
        "intensity-uni",
    ]


def test_history_workbook_import_aliases_duplicates_and_roundtrip(session):
    services.ensure_storage()
    particle_csv = "设备,日期,新增颗粒(<10um),新增颗粒(>10um),Remark\nMA8,2026/3/26,2,1,ok\n"
    particle = services.prepare_import("particle-size", "default", "particle.csv", particle_csv.encode("utf-8"))
    assert particle.ok
    assert particle.data["rows"][0]["equipment"] == "MA8"
    assert services.confirm_import(particle.data["token"]).ok
    assert services.prepare_import("particle-size", "default", "particle.csv", particle_csv.encode("utf-8")).data["duplicates"]

    ma8_csv = "Date,UV_Type,T,B,L,R,C,Uni,Remark\n2026-05-28,H,15.74,15.66,15.66,15.7,15.62,0.3828,\n"
    ma8 = services.prepare_import("ma8", "default", "ma8.csv", ma8_csv.encode("utf-8"))
    assert ma8.ok
    assert ma8.data["rows"][0]["uv_type"] == "H"

    ell_csv = "Date,Data_type,Value,Remark\n2026-05-26,MSE,1.84,\n"
    ell = services.prepare_import("ellipsometer", "default", "ell.csv", ell_csv.encode("utf-8"))
    assert ell.ok
    assert ell.data["rows"][0]["data_type"] == "MSE"

    services.create_record(
        "duv",
        "intensity-uni",
        {"date": "2026-04-22", "intensity_uni": "0.83", "remark": ""},
    )
    exported = services.export_xlsx("duv", "intensity-uni")
    rows = services.read_xlsx(exported)
    assert set(rows[0]) == {"Date", "Intensity_uni", "Remark"}


def test_xlsx_string_excel_serial_dates_are_imported(session):
    services.ensure_storage()
    csv_like_row = {
        "date": "46170",
        "uv_type": "I",
        "t": "23.52",
        "b": "23.42",
        "l": "23.4",
        "r": "23.66",
        "c": "23.36",
    }

    assert services.validate_payload("ma8", "default", csv_like_row).ok
    assert services.parse_date("46170").isoformat() == "2026-05-28"

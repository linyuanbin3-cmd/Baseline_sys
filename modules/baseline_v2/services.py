from __future__ import annotations

import ast
import csv
import io
import json
import math
import re
import uuid
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from xml.etree import ElementTree as ET

from extensions import db

from .models import BaselinePageConfig, BaselineRecord


IMPORT_PREVIEWS: dict[str, dict[str, Any]] = {}
BATCH_IMPORT_PREVIEWS: dict[str, dict[str, Any]] = {}

FORMULA_FUNCTIONS = {
    "MAX": max,
    "MIN": min,
    "SUM": sum,
    "COUNT": lambda values: len(values),
    "AVERAGE": lambda values: sum(values) / len(values),
    "AVG": lambda values: sum(values) / len(values),
    "ROUND": lambda values: round(values[0], int(values[1]) if len(values) > 1 else 0),
    "ABS": lambda values: abs(values[0]),
    "RANGE": lambda values: max(values) - min(values),
}


OFFLINE_INLINE_SHEET_CONFIGS = {
    "az6112": {"label": "AZ6112", "targets": [1000, 1500, 2000, 3000]},
    "lor5a": {"label": "LOR5A", "targets": [300, 500, 800, 1200]},
    "az4620": {"label": "AZ4620", "targets": [4000, 5000, 6000, 7000]},
    "az1500-10w": {"label": "AZ1500-10W", "targets": [500, 900, 1300, 1700]},
    "az5214": {"label": "AZ5214", "targets": [800, 1200, 1600, 2200]},
    "uv135": {"label": "UV135", "targets": [120, 180, 240, 320]},
}

OFFLINE_INLINE_COLUMNS = [
    {"key": "date", "label": "日期", "type": "date", "system": True},
    {"key": "machine", "label": "机台", "type": "text"},
    {"key": "model", "label": "型号", "type": "text"},
    {"key": "target", "label": "Target", "type": "number", "unique": True},
    {"key": "c", "label": "C", "type": "number"},
    {"key": "tc", "label": "TC", "type": "number"},
    {"key": "t", "label": "T", "type": "number"},
    {"key": "bc", "label": "BC", "type": "number"},
    {"key": "b", "label": "B", "type": "number"},
    {"key": "lc", "label": "LC", "type": "number"},
    {"key": "l", "label": "L", "type": "number"},
    {"key": "rc", "label": "RC", "type": "number"},
    {"key": "r", "label": "R", "type": "number"},
    {"key": "avg", "label": "平均值", "type": "number"},
    {"key": "std", "label": "标准差", "type": "number"},
    {"key": "range", "label": "Range", "type": "number"},
    {"key": "uni", "label": "Uni", "type": "percentage"},
    {"key": "remark", "label": "备注", "type": "text", "system": True},
]

MLA_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "machine", "label": "Machine", "type": "text"},
    {"key": "recipe", "label": "Recipe", "type": "text", "system": True},
    {"key": "cd", "label": "CD", "type": "number"},
    {"key": "intensity", "label": "Intensity", "type": "number"},
    {"key": "overlay", "label": "Overlay", "type": "number"},
    {"key": "focus", "label": "Focus", "type": "number"},
    {"key": "range", "label": "Range", "type": "number"},
    {"key": "std", "label": "STD", "type": "number"},
    {"key": "uni", "label": "Uni", "type": "percentage"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

MLA150_COLUMNS = {
    "cd": [
        {"key": "date", "label": "Date", "type": "date", "system": True},
        {"key": "target", "label": "Target", "type": "text", "unique": True},
        {"key": "l", "label": "L", "type": "number"},
        {"key": "r", "label": "R", "type": "number"},
        {"key": "t", "label": "T", "type": "number"},
        {"key": "b", "label": "B", "type": "number"},
        {"key": "c", "label": "C", "type": "number"},
        {"key": "avg", "label": "Avg", "type": "number"},
        {"key": "max", "label": "Max", "type": "number"},
        {"key": "min", "label": "Min", "type": "number"},
        {"key": "remark", "label": "Remark", "type": "text", "system": True},
    ],
    "intensity": [
        {"key": "date", "label": "Date", "type": "date", "system": True},
        {"key": "intensity_1", "label": "intensity_1", "type": "number"},
        {"key": "intensity_2", "label": "intensity_2", "type": "number"},
        {"key": "intensity_3", "label": "intensity_3", "type": "number"},
        {"key": "intensity_4", "label": "intensity_4", "type": "number"},
        {"key": "intensity_5", "label": "intensity_5", "type": "number"},
        {"key": "avg", "label": "Avg", "type": "number"},
        {"key": "remark", "label": "Remark", "type": "text", "system": True},
    ],
    "overlay": [
        {"key": "date", "label": "Date", "type": "date", "system": True},
        {"key": "lx", "label": "Lx", "type": "number"},
        {"key": "ly", "label": "Ly", "type": "number"},
        {"key": "rx", "label": "Rx", "type": "number"},
        {"key": "ry", "label": "Ry", "type": "number"},
        {"key": "tx", "label": "Tx", "type": "number"},
        {"key": "ty", "label": "Ty", "type": "number"},
        {"key": "bx", "label": "Bx", "type": "number"},
        {"key": "by", "label": "By", "type": "number"},
        {"key": "cx", "label": "Cx", "type": "number"},
        {"key": "cy", "label": "Cy", "type": "number"},
        {"key": "avg", "label": "Avg", "type": "number"},
        {"key": "max", "label": "Max", "type": "number"},
        {"key": "min", "label": "Min", "type": "number"},
        {"key": "remark", "label": "Remark", "type": "text", "system": True},
    ],
    "focus": [
        {"key": "date", "label": "Date", "type": "date", "system": True},
        {"key": "l", "label": "L", "type": "number"},
        {"key": "r", "label": "R", "type": "number"},
        {"key": "t", "label": "T", "type": "number"},
        {"key": "b", "label": "B", "type": "number"},
        {"key": "c", "label": "C", "type": "number"},
        {"key": "avg", "label": "Avg", "type": "number"},
        {"key": "max", "label": "Max", "type": "number"},
        {"key": "min", "label": "Min", "type": "number"},
        {"key": "remark", "label": "Remark", "type": "text", "system": True},
    ],
}

MLA150_SHEET_CONFIGS = {
    "cd": {"label": "CD", "title": "MLA150 CD Baseline", "targets": ["CD=2", "CD=3", "CD=5", "CD=10"]},
    "intensity": {"label": "Intensity", "title": "MLA150 Intensity Baseline"},
    "overlay": {"label": "Overlay", "title": "MLA150 Overlay Baseline"},
    "focus": {"label": "Focus", "title": "MLA150 Focus Baseline"},
}

DWL66_SHEET_CONFIGS = {
    "cd": {"label": "CD", "title_suffix": "CD Baseline", "chart_title": "CD Avg Trend", "chart_y": "avg"},
    "intensity": {"label": "Intensity", "title_suffix": "Intensity Baseline", "chart_title": "Intensity Avg Trend", "chart_y": "avg"},
    "overlay-points": {"label": "Overlay Points", "title_suffix": "Overlay Points Baseline", "chart_title": "Overlay Avg Trend", "chart_y": "avg"},
    "overlay-range": {"label": "Overlay Range", "title_suffix": "Overlay Range Baseline", "chart_title": "Overlay Range Trend", "chart_y": "max_range"},
    "focus": {"label": "Focus", "title_suffix": "Focus Baseline", "chart_title": "Focus Trend", "chart_y": "focus"},
}

DWL66_INTENSITY_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "intensity_1", "label": "intensity_1", "type": "number"},
    {"key": "intensity_2", "label": "intensity_2", "type": "number"},
    {"key": "intensity_3", "label": "intensity_3", "type": "number"},
    {"key": "intensity_4", "label": "intensity_4", "type": "number"},
    {"key": "intensity_5", "label": "intensity_5", "type": "number"},
    {"key": "avg", "label": "Avg", "type": "number"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

DWL66_OVERLAY_POINTS_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "lx", "label": "Lx", "type": "number"},
    {"key": "ly", "label": "Ly", "type": "number"},
    {"key": "rx", "label": "Rx", "type": "number"},
    {"key": "ry", "label": "Ry", "type": "number"},
    {"key": "tx", "label": "Tx", "type": "number"},
    {"key": "ty", "label": "Ty", "type": "number"},
    {"key": "bx", "label": "Bx", "type": "number"},
    {"key": "by", "label": "By", "type": "number"},
    {"key": "cx", "label": "Cx", "type": "number"},
    {"key": "cy", "label": "Cy", "type": "number"},
    {"key": "avg", "label": "Avg", "type": "number"},
    {"key": "max", "label": "Max", "type": "number"},
    {"key": "min", "label": "Min", "type": "number"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

DWL66_OVERLAY_RANGE_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "x_max", "label": "X_MAX", "type": "number"},
    {"key": "x_min", "label": "X_MIN", "type": "number"},
    {"key": "y_max", "label": "Y_MAX", "type": "number"},
    {"key": "y_min", "label": "Y_MIN", "type": "number"},
    {"key": "max_range", "label": "MAX_Range", "type": "number"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

DWL66_FOCUS_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "focus", "label": "Focus", "type": "number"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

PARTICLE_SIZE_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "equipment", "label": "Equipment", "type": "text", "unique": True},
    {"key": "particle_lt_10um", "label": "New Particles (<10um)", "type": "number"},
    {"key": "particle_gt_10um", "label": "New Particles (>10um)", "type": "number"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

DUV_SHEET_CONFIGS = {
    "focus": {
        "label": "Focus",
        "title": "DUV Focus Baseline",
        "columns": [
            {"key": "date", "label": "Date", "type": "date", "system": True},
            {"key": "focus", "label": "Focus", "type": "number"},
            {"key": "remark", "label": "Remark", "type": "text", "system": True},
        ],
        "chart_title": "Focus Trend",
        "chart_y": "focus",
    },
    "intensity": {
        "label": "Intensity",
        "title": "DUV Intensity Baseline",
        "columns": [
            {"key": "date", "label": "Date", "type": "date", "system": True},
            {"key": "intensity", "label": "Intensity", "type": "number"},
            {"key": "remark", "label": "Remark", "type": "text", "system": True},
        ],
        "chart_title": "Intensity Trend",
        "chart_y": "intensity",
    },
    "intensity-uni": {
        "label": "Intensity Uni",
        "title": "DUV Intensity Uniformity Baseline",
        "columns": [
            {"key": "date", "label": "Date", "type": "date", "system": True},
            {"key": "intensity_uni", "label": "Intensity_uni", "type": "number"},
            {"key": "remark", "label": "Remark", "type": "text", "system": True},
        ],
        "chart_title": "Intensity Uni Trend",
        "chart_y": "intensity_uni",
    },
}

UV_UNIFORMITY_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "uv_type", "label": "UV_Type", "type": "text", "unique": True},
    {"key": "t", "label": "T", "type": "number"},
    {"key": "b", "label": "B", "type": "number"},
    {"key": "l", "label": "L", "type": "number"},
    {"key": "r", "label": "R", "type": "number"},
    {"key": "c", "label": "C", "type": "number"},
    {"key": "uni", "label": "Uni", "type": "number"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

ELLIPSOMETER_COLUMNS = [
    {"key": "date", "label": "Date", "type": "date", "system": True},
    {"key": "data_type", "label": "Data_type", "type": "text", "unique": True},
    {"key": "value", "label": "Value", "type": "number"},
    {"key": "remark", "label": "Remark", "type": "text", "system": True},
]

MODULE_CONFIGS = {
    "particle-size": {
        "module_label": "Particle Size",
        "builder": "custom",
        "sheets": {
            "default": {
                "label": "Particle Size",
                "title": "Particle Size Baseline",
                "columns": PARTICLE_SIZE_COLUMNS,
                "charts": [
                    {
                        "id": "particle-lt-10um-trend",
                        "title": "New Particles (<10um)",
                        "x_field": "date",
                        "y_field": "particle_lt_10um",
                        "format": "integer",
                        "enabled": True,
                        "order": 1,
                    },
                    {
                        "id": "particle-gt-10um-trend",
                        "title": "New Particles (>10um)",
                        "x_field": "date",
                        "y_field": "particle_gt_10um",
                        "format": "integer",
                        "enabled": True,
                        "order": 2,
                    },
                ],
            }
        },
    },
    "offline-inline": {
        "module_label": "Offline & Inline",
        "builder": "offline_inline",
        "sheets": OFFLINE_INLINE_SHEET_CONFIGS,
    },
    "mla150": {
        "module_label": "MLA150",
        "builder": "mla150_split",
        "sheets": MLA150_SHEET_CONFIGS,
    },
    "dwl66-1": {
        "module_label": "DWL66-1",
        "builder": "dwl66_split",
        "sheets": DWL66_SHEET_CONFIGS,
        "cd_variant": "cd3",
    },
    "dwl66-2": {
        "module_label": "DWL66-2",
        "builder": "dwl66_split",
        "sheets": DWL66_SHEET_CONFIGS,
        "cd_variant": "cd",
    },
    "duv": {
        "module_label": "DUV",
        "builder": "custom_split",
        "sheets": DUV_SHEET_CONFIGS,
    },
    "ma8": {
        "module_label": "MA8",
        "builder": "custom",
        "sheets": {
            "default": {
                "label": "MA8",
                "title": "MA8 Baseline",
                "columns": UV_UNIFORMITY_COLUMNS,
                "charts": [
                    {"id": "ma8-uni-trend", "title": "Uni Trend", "x_field": "date", "y_field": "uni", "format": "decimal", "enabled": True, "order": 1},
                    {"id": "ma8-c-trend", "title": "C Trend", "x_field": "date", "y_field": "c", "format": "decimal", "enabled": True, "order": 2},
                ],
            }
        },
    },
    "la200": {
        "module_label": "LA200",
        "builder": "custom",
        "sheets": {
            "default": {
                "label": "LA200",
                "title": "LA200 Baseline",
                "columns": UV_UNIFORMITY_COLUMNS,
                "charts": [
                    {"id": "la200-uni-trend", "title": "Uni Trend", "x_field": "date", "y_field": "uni", "format": "decimal", "enabled": True, "order": 1},
                    {"id": "la200-c-trend", "title": "C Trend", "x_field": "date", "y_field": "c", "format": "decimal", "enabled": True, "order": 2},
                ],
            }
        },
    },
    "ellipsometer": {
        "module_label": "Ellipsometer",
        "builder": "custom",
        "sheets": {
            "default": {
                "label": "Ellipsometer",
                "title": "Ellipsometer Baseline",
                "columns": ELLIPSOMETER_COLUMNS,
                "charts": [
                    {
                        "id": data_type.lower().replace("_", "-") + "-trend",
                        "title": f"{data_type} Trend",
                        "x_field": "date",
                        "y_field": "value",
                        "filter_field": "data_type",
                        "filter_value": data_type,
                        "format": "decimal",
                        "enabled": True,
                        "order": index,
                    }
                    for index, data_type in enumerate(["Angle_offset", "MSE", "Std_thickness"], start=1)
                ],
            }
        },
    },
}

SUPPORTED_PAGES = {
    (machine_code, sheet_code)
    for machine_code, module_config in MODULE_CONFIGS.items()
    for sheet_code in module_config["sheets"]
}


@dataclass
class ServiceResult:
    ok: bool
    data: Any = None
    error: str | None = None


def normalize_page(machine_code: str, sheet_code: str) -> tuple[str, str]:
    machine_code = machine_code.strip().lower()
    sheet_code = sheet_code.strip().lower()
    if machine_code == "mla150" and sheet_code == "default":
        return machine_code, "cd"
    if machine_code in {"dwl66-1", "dwl66-2"} and sheet_code == "default":
        return machine_code, "cd"
    if machine_code == "duv" and sheet_code == "default":
        return machine_code, "focus"
    if (machine_code, sheet_code) not in SUPPORTED_PAGES:
        raise KeyError("Unsupported Baseline V2 page")
    return machine_code, sheet_code


def ensure_storage() -> None:
    db.create_all()


def page_config(machine_code: str, sheet_code: str) -> dict:
    if machine_code == "duv" and sheet_code == "default":
        sheet_code = "focus"
    return MODULE_CONFIGS[machine_code]["sheets"][sheet_code]


def module_config(machine_code: str) -> dict:
    return MODULE_CONFIGS[machine_code]


def base_columns(machine_code: str, sheet_code: str) -> list[dict]:
    if machine_code == "offline-inline":
        return [dict(col) for col in OFFLINE_INLINE_COLUMNS]
    if machine_code == "mla150":
        return [dict(col) for col in MLA150_COLUMNS[sheet_code]]
    if machine_code in {"dwl66-1", "dwl66-2"}:
        return [dict(col) for col in dwl66_base_columns(machine_code, sheet_code)]
    if MODULE_CONFIGS[machine_code]["builder"] in {"custom", "custom_split"}:
        return [dict(col) for col in page_config(machine_code, sheet_code)["columns"]]
    if MODULE_CONFIGS[machine_code]["builder"] == "mla":
        return [dict(col) for col in MLA_COLUMNS]

    config = page_config(machine_code, sheet_code)
    return [
        {"key": "date", "label": "Date", "type": "date", "system": True},
        {"key": "machine", "label": "Machine", "type": "text"},
        {"key": "recipe", "label": "Recipe", "type": "text", "system": True},
        *[
            {"key": metric["key"], "label": metric["label"], "type": "number"}
            for metric in config["metrics"]
        ],
        {"key": "remark", "label": "Remark", "type": "text", "system": True},
    ]


def dwl66_cd_columns(machine_code: str, variant: str | None = None) -> list[dict]:
    variant = variant or module_config(machine_code).get("cd_variant", "cd")
    labels = ["TL3", "T3", "TR3", "L3", "C3", "R3", "BL3", "B3", "BR3"] if variant == "cd3" else ["TL", "T", "TR", "L", "C", "R", "BL", "B", "BR"]
    return [
        {"key": "date", "label": "Date", "type": "date", "system": True},
        *[{"key": label.lower(), "label": label, "type": "number"} for label in labels],
        {"key": "avg", "label": "Avg", "type": "number"},
        {"key": "max", "label": "Max", "type": "number"},
        {"key": "min", "label": "MIN", "type": "number"},
        {"key": "remark", "label": "Remark", "type": "text", "system": True},
    ]


def dwl66_base_columns(machine_code: str, sheet_code: str) -> list[dict]:
    if sheet_code == "cd":
        return dwl66_cd_columns(machine_code)
    if sheet_code == "intensity":
        return DWL66_INTENSITY_COLUMNS
    if sheet_code == "overlay-points":
        return DWL66_OVERLAY_POINTS_COLUMNS
    if sheet_code == "overlay-range":
        return DWL66_OVERLAY_RANGE_COLUMNS
    if sheet_code == "focus":
        return DWL66_FOCUS_COLUMNS
    raise KeyError("Unsupported DWL66 sheet")


def get_page_config(machine_code: str, sheet_code: str, config_type: str) -> dict:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    row = BaselinePageConfig.query.filter_by(
        machine_code=machine_code, sheet_code=sheet_code, config_type=config_type
    ).first()
    if not row:
        return default_config(machine_code, sheet_code, config_type)
    config = json.loads(row.config_json or "{}")
    if is_stale_page_config(machine_code, sheet_code, config_type, config):
        return default_config(machine_code, sheet_code, config_type)
    return config


def save_page_config(machine_code: str, sheet_code: str, config_type: str, config: dict) -> dict:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    row = BaselinePageConfig.query.filter_by(
        machine_code=machine_code, sheet_code=sheet_code, config_type=config_type
    ).first()
    if not row:
        row = BaselinePageConfig(
            machine_code=machine_code, sheet_code=sheet_code, config_type=config_type
        )
        db.session.add(row)
    row.config_json = json.dumps(config, ensure_ascii=False)
    if config_type == "columns":
        prune_chart_config_for_columns(machine_code, sheet_code, config)
    db.session.commit()
    return config


def get_judgment_rules_config(machine_code: str, sheet_code: str) -> dict:
    return get_page_config(machine_code, sheet_code, "judgment_rules")


def save_judgment_rules_config(machine_code: str, sheet_code: str, payload: dict) -> ServiceResult:
    validation = validate_judgment_rules_config(machine_code, sheet_code, payload)
    if not validation.ok:
        return validation
    config = save_page_config(machine_code, sheet_code, "judgment_rules", validation.data)
    return ServiceResult(True, {"config": config})


def get_recording_cycle_config(machine_code: str, sheet_code: str) -> dict:
    return get_page_config(machine_code, sheet_code, "recording_cycle")


def save_recording_cycle_config(machine_code: str, sheet_code: str, payload: dict) -> ServiceResult:
    validation = validate_recording_cycle_config(machine_code, sheet_code, payload)
    if not validation.ok:
        return validation
    config = save_page_config(machine_code, sheet_code, "recording_cycle", validation.data)
    return ServiceResult(True, {"config": config})


def prune_chart_config_for_columns(machine_code: str, sheet_code: str, columns_config: dict) -> None:
    column_keys = {col["key"] for col in all_columns(machine_code, sheet_code, columns_config)}
    numeric_keys = numeric_column_keys(all_columns(machine_code, sheet_code, columns_config))
    chart_row = BaselinePageConfig.query.filter_by(
        machine_code=machine_code, sheet_code=sheet_code, config_type="charts"
    ).first()
    if not chart_row:
        return
    chart_config = json.loads(chart_row.config_json or "{}")
    kept = []
    for chart in chart_config.get("charts") or []:
        if chart.get("x_field") not in column_keys:
            continue
        if chart.get("y_field") not in numeric_keys:
            continue
        if chart.get("filter_field") and chart.get("filter_field") not in column_keys:
            continue
        kept.append(chart)
    chart_config["charts"] = kept
    chart_row.config_json = json.dumps(chart_config, ensure_ascii=False)


def default_config(machine_code: str, sheet_code: str, config_type: str) -> dict:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    if config_type == "columns":
        return {"columns": base_columns(machine_code, sheet_code), "deleted_columns": []}
    if config_type == "charts":
        return {
            "layout": "2",
            "charts": default_chart_configs(machine_code, sheet_code),
        }
    if config_type == "tabs":
        return {"tabs": default_view_tabs(machine_code, sheet_code)}
    if config_type == "calculations":
        return {"rules": default_calculation_rules(machine_code, sheet_code)}
    if config_type == "trend_display":
        return default_trend_display_config(machine_code, sheet_code)
    if config_type == "judgment_rules":
        return default_judgment_rules_config(machine_code, sheet_code)
    if config_type == "recording_cycle":
        return default_recording_cycle_config(machine_code, sheet_code)
    return {}


def default_judgment_rules_config(machine_code: str, sheet_code: str) -> dict:
    columns = all_columns(machine_code, sheet_code, {"columns": base_columns(machine_code, sheet_code)})
    numeric_columns = [col for col in columns if col.get("type") in {"number", "percentage", "calculated"}]
    field = "uni" if any(col["key"] == "uni" for col in numeric_columns) else numeric_columns[0]["key"] if numeric_columns else ""
    return {
        "rules": [
            {
                "id": f"{machine_code}_{sheet_code}_{field}_limit".replace("-", "_") if field else "baseline_rule",
                "name": "Baseline 阈值规则",
                "field": field,
                "operator": "<=",
                "value": 1.0,
                "lower": None,
                "upper": None,
                "level": "warning",
                "message": "字段值超出关注范围",
                "enabled": False,
            }
        ] if field else [],
        "default_status": "normal",
    }


def default_recording_cycle_config(machine_code: str, sheet_code: str) -> dict:
    return {
        "cycle": {
            "type": "daily",
            "interval": 1,
            "grace_days": 0,
            "timezone": "Asia/Shanghai",
        },
        "status_when_overdue": "pending",
        "enabled": False,
    }


def default_trend_display_config(machine_code: str, sheet_code: str) -> dict:
    columns = all_columns(machine_code, sheet_code, {"columns": base_columns(machine_code, sheet_code)})
    numeric_columns = [col for col in columns if col.get("type") in {"number", "percentage", "calculated"}]
    charts = default_chart_configs(machine_code, sheet_code)
    first_chart = charts[0] if charts else {}
    default_metric = clean_text(first_chart.get("y_field")) or (numeric_columns[0]["key"] if numeric_columns else "")
    selectable_metrics = []
    for key in [default_metric, *[col["key"] for col in numeric_columns]]:
        if key and key not in selectable_metrics:
            selectable_metrics.append(key)
    column_keys = [col["key"] for col in columns]
    base_history = [
        key
        for key in ["date", "recipe", "target", "model", default_metric, "remark"]
        if key and key in column_keys
    ]
    if not base_history:
        base_history = column_keys[:5]
    return {
        "default_metric": default_metric,
        "selectable_metrics": selectable_metrics,
        "x_axis_field": "date" if "date" in column_keys else column_keys[0] if column_keys else "",
        "group_field": "recipe" if "recipe" in column_keys else "target" if "target" in column_keys else "",
        "show_spec_lines": True,
        "show_abnormal_points": True,
        "show_remark_filter": True,
        "history_table_columns": base_history,
    }


def default_calculation_rules(machine_code: str, sheet_code: str) -> list[dict]:
    columns = base_columns(machine_code, sheet_code)
    rules = []
    for col in columns:
        if col.get("type") == "calculated" or col.get("source") == "calculated" or col.get("formula"):
            output_field = col.get("key")
            rules.append(
                {
                    "id": f"{machine_code}_{sheet_code}_{output_field}".replace("-", "_"),
                    "name": f"{col.get('label') or output_field} 计算",
                    "template_key": f"{machine_code}/{sheet_code}",
                    "output_field": output_field,
                    "formula": normalize_formula_functions(col.get("formula") or ""),
                    "trigger": "before_submit",
                    "status": "active" if col.get("formula") else "draft",
                }
            )
    return rules


def default_view_tabs(machine_code: str, sheet_code: str) -> list[dict]:
    columns = base_columns(machine_code, sheet_code)
    column_keys = [col["key"] for col in columns if col.get("visible", True)]
    charts = default_chart_configs(machine_code, sheet_code)
    chart_ids = [chart["id"] for chart in charts]
    if machine_code == "offline-inline":
        base = [key for key in ["date", "machine", "model", "target"] if key in column_keys]
        points = [key for key in ["c", "tc", "t", "bc", "b", "lc", "l", "rc", "r"] if key in column_keys]
        stats = [key for key in ["avg", "std", "range", "uni", "remark"] if key in column_keys]
        return [
            {"id": "overview", "label": "总览", "columns": [*base, *stats], "charts": chart_ids, "order": 1, "default": True},
            {"id": "points", "label": "点位", "columns": [*base, *points], "charts": [], "order": 2},
            {"id": "stats", "label": "统计", "columns": [*base, *stats], "charts": chart_ids, "order": 3},
        ]
    return [
        {"id": "overview", "label": "总览", "columns": [], "charts": chart_ids, "order": 1, "default": True}
    ]


def default_chart_configs(machine_code: str, sheet_code: str) -> list[dict]:
    if MODULE_CONFIGS[machine_code]["builder"] in {"custom", "custom_split"}:
        config = page_config(machine_code, sheet_code)
        if "charts" in config:
            return [dict(chart) for chart in config["charts"]]
        return [
            {
                "id": f"{config['chart_y']}-trend",
                "title": config["chart_title"],
                "x_field": "date",
                "y_field": config["chart_y"],
                "format": "decimal",
                "enabled": True,
                "order": 1,
            }
        ]

    if machine_code == "offline-inline":
        targets = page_config(machine_code, sheet_code)["targets"]
        return [
            {
                "id": f"target-{target}",
                "title": f"Target = {target}",
                "x_field": "date",
                "y_field": "avg",
                "filter_field": "target",
                "filter_value": target,
                "format": "decimal",
            }
            for target in targets
        ]

    if machine_code == "mla150" and sheet_code == "cd":
        return [
            {
                "id": f"cd-{target.lower().replace('=', '-')}",
                "title": f"{target} Trend",
                "x_field": "date",
                "y_field": "avg",
                "filter_field": "target",
                "filter_value": target,
                "format": "decimal",
                "enabled": True,
                "order": index,
            }
            for index, target in enumerate(page_config(machine_code, sheet_code)["targets"], start=1)
        ]

    if machine_code == "mla150":
        title = page_config(machine_code, sheet_code)["label"]
        return [
            {
                "id": f"{sheet_code}-avg-trend",
                "title": f"{title} Avg Trend",
                "x_field": "date",
                "y_field": "avg",
                "format": "decimal",
                "enabled": True,
                "order": 1,
            }
        ]

    if machine_code in {"dwl66-1", "dwl66-2"}:
        config = page_config(machine_code, sheet_code)
        return [
            {
                "id": f"{sheet_code}-{config['chart_y']}-trend",
                "title": config["chart_title"],
                "x_field": "date",
                "y_field": config["chart_y"],
                "format": "decimal",
                "enabled": True,
                "order": 1,
            }
        ]

    if MODULE_CONFIGS[machine_code]["builder"] == "mla":
        specs = [
            ("cd-trend", "CD Trend", "cd"),
            ("intensity-trend", "Intensity Trend", "intensity"),
            ("overlay-trend", "Overlay Trend", "overlay"),
            ("focus-trend", "Focus Trend", "focus"),
        ]
        return [
            {"id": chart_id, "title": title, "x_field": "date", "y_field": key, "format": "decimal"}
            for chart_id, title, key in specs
        ]

    return [
        {
            "id": f"{metric['key']}-trend",
            "title": f"{metric['label']} Trend",
            "x_field": "date",
            "y_field": metric["key"],
            "format": "decimal",
        }
        for metric in page_config(machine_code, sheet_code)["metrics"]
    ]


def is_stale_page_config(machine_code: str, sheet_code: str, config_type: str, config: dict) -> bool:
    obsolete = obsolete_column_keys(machine_code, sheet_code)
    if not obsolete:
        return False
    base_keys = [col["key"] for col in base_columns(machine_code, sheet_code)]
    if config_type == "columns":
        saved = config.get("columns") or []
        saved_keys = [col.get("key") for col in saved]
        return any(key in obsolete for key in saved_keys)
    if config_type == "charts":
        charts = config.get("charts") or []
        return any(
            chart.get("x_field") in obsolete
            or chart.get("y_field") in obsolete
            or chart.get("filter_field") in obsolete
            for chart in charts
        )
    return False


def create_record(machine_code: str, sheet_code: str, payload: dict, commit: bool = True) -> BaselineRecord:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    calculation = apply_calculation_rules(machine_code, sheet_code, payload)
    if not calculation.ok:
        raise ValueError(calculation.error)
    payload = {**payload, **calculation.data.get("values", {})}
    parsed_date = parse_date(payload.get("date") or payload.get("record_date"))
    recipe = clean_text(payload.get("recipe"))
    remark = clean_text(payload.get("remark"))
    data = {}
    for col in all_columns(machine_code, sheet_code):
        key = col["key"]
        if key in {"date", "recipe", "remark"}:
            continue
        value = payload.get(key)
        if clean_text(value) == "":
            data[key] = ""
        elif col.get("type") in {"number", "percentage"}:
            data[key] = parse_number(value, key)
        else:
            data[key] = clean_text(value)

    record = BaselineRecord(
        machine_code=machine_code,
        sheet_code=sheet_code,
        record_date=parsed_date,
        recipe=recipe,
        remark=remark,
        data_json=json.dumps(data, ensure_ascii=False),
    )
    db.session.add(record)
    if commit:
        db.session.commit()
    return record


def create_import_record(machine_code: str, sheet_code: str, payload: dict, columns: list[dict], commit: bool = True) -> BaselineRecord:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    payload = clean_importable_payload(payload, columns)
    calculation = apply_calculation_rules(machine_code, sheet_code, payload)
    if not calculation.ok:
        raise ValueError(calculation.error)
    payload = {**payload, **calculation.data.get("values", {})}
    parsed_date = parse_date(payload.get("date") or payload.get("record_date"))
    recipe = clean_text(payload.get("recipe"))
    remark = clean_text(payload.get("remark"))
    data = {}
    for col in columns:
        key = col["key"]
        if key in {"date", "record_date", "recipe", "remark"}:
            continue
        if not import_field_editable(col) and key not in payload:
            continue
        value = payload.get(key)
        if clean_text(value) == "":
            data[key] = ""
        elif col.get("type") in {"number", "percentage"}:
            data[key] = parse_number(value, key)
        else:
            data[key] = clean_text(value)

    record = BaselineRecord(
        machine_code=machine_code,
        sheet_code=sheet_code,
        record_date=parsed_date,
        recipe=recipe,
        remark=remark,
        data_json=json.dumps(data, ensure_ascii=False),
    )
    db.session.add(record)
    if commit:
        db.session.commit()
    return record


def apply_calculation_rules(machine_code: str, sheet_code: str, payload: dict) -> ServiceResult:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    config = get_page_config(machine_code, sheet_code, "calculations")
    rules = [rule for rule in (config.get("rules") or []) if rule.get("status") == "active"]
    if not rules:
        return ServiceResult(True, {"values": {}, "warnings": []})

    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    by_key = {col["key"]: col for col in columns}
    row = calculation_context_from_payload(payload, columns)
    values = {}
    warnings = []
    for rule in rules:
        output_field = clean_text(rule.get("output_field")).lower()
        formula = normalize_formula_functions(clean_text(rule.get("formula")))
        if not output_field or not formula:
            continue
        if output_field not in by_key:
            warnings.append(f"计算规则输出字段不存在: {output_field}")
            continue
        dependencies = formula_dependencies(formula)
        missing = [dep for dep in dependencies if dep not in row or clean_text(row.get(dep)) == ""]
        if missing:
            return ServiceResult(False, error=f"Calculation dependencies missing for {output_field}: {', '.join(missing)}")
        try:
            result = safe_formula_eval(formula, row)
        except Exception as exc:
            return ServiceResult(False, error=f"Calculation failed for {output_field}: {exc}")
        output_type = by_key[output_field].get("type")
        result_value = round(result, 6)
        values[output_field] = result_value
        row[output_field] = result_value
        if output_type not in {"number", "percentage", "calculated"}:
            values[output_field] = str(result_value)
    return ServiceResult(True, {"values": values, "warnings": warnings})


def calculation_context_from_payload(payload: dict, columns: list[dict]) -> dict:
    context = {}
    for col in columns:
        key = col["key"]
        if key in {"date", "record_date", "recipe", "remark"}:
            continue
        value = payload.get(key)
        if clean_text(value) == "":
            continue
        if col.get("type") in {"number", "percentage", "calculated"} or _looks_numeric(value):
            context[key] = parse_number(value, key)
        else:
            context[key] = clean_text(value)
    return context


def update_record(record: BaselineRecord, machine_code: str, sheet_code: str, payload: dict) -> None:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    record.record_date = parse_date(payload.get("date") or payload.get("record_date"))
    record.recipe = clean_text(payload.get("recipe"))
    record.remark = clean_text(payload.get("remark"))
    data = {}
    for col in all_columns(machine_code, sheet_code):
        key = col["key"]
        if key in {"date", "recipe", "remark"}:
            continue
        value = payload.get(key)
        if clean_text(value) == "":
            data[key] = ""
        elif col.get("type") in {"number", "percentage"}:
            data[key] = parse_number(value, key)
        else:
            data[key] = clean_text(value)
    record.data_json = json.dumps(data, ensure_ascii=False)


def parse_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and value > 0:
        return (datetime(1899, 12, 30) + timedelta(days=float(value))).date()
    text = str(value).strip()
    if re.fullmatch(r"\d+(\.\d+)?", text):
        serial = float(text)
        if serial > 0:
            return (datetime(1899, 12, 30) + timedelta(days=serial)).date()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date: {value}")


def parse_number(value: Any, field: str) -> float:
    if isinstance(value, str):
        value = value.strip().replace("%", "")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(parsed):
        raise ValueError(f"{field} must be numeric")
    return parsed


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def record_to_row(record: BaselineRecord) -> dict:
    data = json.loads(record.data_json or "{}")
    return {
        "id": record.id,
        "date": record.record_date.strftime("%Y-%m-%d") if record.record_date else "",
        "recipe": record.recipe or "",
        "remark": record.remark or "",
        **data,
    }


def list_rows(machine_code: str, sheet_code: str, filters: dict | None = None) -> list[dict]:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    filters = filters or {}
    query = BaselineRecord.query.filter_by(machine_code=machine_code, sheet_code=sheet_code)
    records = query.order_by(BaselineRecord.record_date.desc(), BaselineRecord.id.desc()).all()
    rows = [
        row
        for row in (record_to_row(record) for record in records)
        if is_current_structure_row(machine_code, sheet_code, row)
    ]

    recipe = clean_text(filters.get("recipe"))
    search = clean_text(filters.get("search")).lower()
    date_range = clean_text(filters.get("date_range"))

    if recipe and recipe.lower() not in {"all", "全部"}:
        filter_key = "target" if machine_code == "mla150" and sheet_code == "cd" else "recipe"
        rows = [row for row in rows if str(row.get(filter_key, "")) == recipe]
    if date_range and "~" in date_range:
        start_text, end_text = [part.strip() for part in date_range.split("~", 1)]
        start_date = parse_date(start_text) if start_text else None
        end_date = parse_date(end_text) if end_text else None
        if start_date:
            rows = [row for row in rows if row.get("date") and parse_date(row["date"]) >= start_date]
        if end_date:
            rows = [row for row in rows if row.get("date") and parse_date(row["date"]) <= end_date]
    if search:
        rows = [
            row
            for row in rows
            if search in " ".join(str(value).lower() for value in row.values()).lower()
        ]
    return rows


def attach_judgment_status_to_rows(machine_code: str, sheet_code: str, rows: list[dict]) -> list[dict]:
    enriched = []
    for row in rows:
        try:
            judgment = evaluate_record_status(machine_code, sheet_code, row)
        except Exception as exc:
            judgment = {
                "status": "unconfigured",
                "messages": [f"Judgment evaluation failed: {exc}"],
                "matched_rules": [],
            }
        enriched.append(
            {
                **row,
                "judgment_status": judgment.get("status", "normal"),
                "judgment_messages": judgment.get("messages") or [],
                "matched_rules": judgment.get("matched_rules") or [],
            }
        )
    return enriched


def build_page_data(machine_code: str, sheet_code: str, filters: dict | None = None) -> dict:
    ensure_storage()
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    filters = filters or {}
    config = page_config(machine_code, sheet_code)
    module = module_config(machine_code)
    rows = list_rows(machine_code, sheet_code, filters)
    y_axis_mode = "independent"
    column_config = get_page_config(machine_code, sheet_code, "columns")
    chart_config = get_page_config(machine_code, sheet_code, "charts")
    tab_config = get_page_config(machine_code, sheet_code, "tabs")
    tabs = view_tabs(machine_code, sheet_code, tab_config)
    active_tab = active_view_tab(tabs, filters.get("view_tab"))
    columns = visible_columns(machine_code, sheet_code, column_config)
    rows = apply_calculated_columns(rows, columns)
    rows = attach_judgment_status_to_rows(machine_code, sheet_code, rows)
    rows = apply_view_tab_row_filter(rows, active_tab)
    columns = apply_view_tab_columns(columns, active_tab)
    row_keys = {"id", "judgment_status", "judgment_messages", "matched_rules", *(col["key"] for col in columns)}
    rows = [{key: value for key, value in row.items() if key in row_keys} for row in rows]
    charts = build_charts(rows, columns, chart_config, y_axis_mode)
    charts = apply_view_tab_charts(charts, active_tab)

    return {
        "machine_code": machine_code,
        "sheet_code": sheet_code,
        "breadcrumb": breadcrumb(machine_code, sheet_code),
        "active_nav": "baseline",
        "page_title": page_title(machine_code, sheet_code),
        "metric_tabs": metric_tabs(machine_code, sheet_code),
        "view_tabs": tabs,
        "active_view_tab": active_tab["id"] if active_tab else "",
        "filter_items": filter_items(machine_code, sheet_code),
        "chart_section_title": f"{module['module_label']} Metric Trends"
        if machine_code != "offline-inline"
        else "AVG 趋势图（按 Target 分组）",
        "chart_layout": chart_config.get("layout", "2"),
        "y_axis_mode": "independent",
        "charts": charts,
        "data_title": "数据明细" if machine_code == "offline-inline" else "Data Detail",
        "summary_chips": summary_chips(machine_code, sheet_code, rows, columns),
        "table_columns": columns,
        "all_columns": all_columns(machine_code, sheet_code, column_config),
        "all_charts": chart_config.get("charts", []),
        "deleted_columns": column_config.get("deleted_columns") or [],
        "rows": rows,
        "pagination": {
            "total_label": f"共 {len(rows)} 条" if machine_code == "offline-inline" else f"{len(rows)} records",
            "page_size_options": ["20 条 / 页", "50 条 / 页"] if machine_code == "offline-inline" else ["20 / page", "50 / page"],
        },
    }


def build_submit_page_data(machine_code: str, sheet_code: str) -> dict:
    ensure_storage()
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    config = page_config(machine_code, sheet_code)
    module = module_config(machine_code)
    column_config = get_page_config(machine_code, sheet_code, "columns")
    columns = visible_columns(machine_code, sheet_code, column_config)
    rows = apply_calculated_columns(list_rows(machine_code, sheet_code), columns)
    recent_rows = rows[:5]
    latest = recent_rows[0] if recent_rows else {}
    numeric_columns = [col for col in columns if col.get("type") in {"number", "percentage", "calculated"}]
    required_columns = [
        col
        for col in columns
        if col.get("key") != "remark" and (col.get("system") or col.get("unique"))
    ]
    field_count = len([col for col in columns if col.get("key") != "remark"])

    return {
        "machine_code": machine_code,
        "sheet_code": sheet_code,
        "module_label": module.get("module_label", machine_code),
        "sheet_label": config.get("label", sheet_code),
        "breadcrumb": breadcrumb(machine_code, sheet_code),
        "page_title": "Baseline 数据提交",
        "baseline_title": page_title(machine_code, sheet_code),
        "submit_url": f"/baseline/api/{machine_code}/{sheet_code}/records",
        "evaluate_status_url": f"/baseline/api/{machine_code}/{sheet_code}/records/evaluate-status",
        "index_url": "/machine/baseline",
        "trend_url": f"/baseline/{machine_code}/{sheet_code}",
        "field_template": f"{config.get('label', sheet_code)} 字段模板",
        "condition_object": submit_condition_object(machine_code, sheet_code, recent_rows),
        "last_record": latest.get("date", "-") or "-",
        "status": "正常" if recent_rows else "待更新",
        "columns": columns,
        "recent_rows": recent_rows,
        "recent_columns": recent_record_columns(columns),
        "rules": submit_reference_rules(config, columns, numeric_columns, field_count),
        "field_count": field_count,
        "required_count": len(required_columns),
        "calculated_count": len([col for col in columns if col.get("type") == "calculated"]),
        "has_calculated_fields": any(col.get("type") == "calculated" for col in columns),
    }


def build_trend_page_data(machine_code: str, sheet_code: str) -> dict:
    page_data = build_page_data(machine_code, sheet_code)
    rows = page_data.get("rows") or []
    all_page_columns = page_data.get("all_columns") or page_data.get("table_columns") or []
    column_lookup = column_by_key(all_page_columns)
    trend_display = get_page_config(machine_code, sheet_code, "trend_display")
    trend_validation = validate_trend_display_config(machine_code, sheet_code, trend_display)
    trend_display = trend_validation.data if trend_validation.ok else default_trend_display_config(machine_code, sheet_code)
    columns = [
        column_lookup[key]
        for key in trend_display.get("history_table_columns", [])
        if key in column_lookup
    ] or page_data.get("table_columns") or []
    charts = page_data.get("charts") or []
    latest = rows[0] if rows else {}
    abnormal_count = len(
        [
            row
            for row in rows
            if str(row.get("status", "")).strip() in {"异常", "NG", "abnormal", "warning"}
        ]
    )
    recipe_options = []
    for key in ("recipe", "model", "target", "uv_type", "equipment", "data_type"):
        values = sorted({str(row.get(key, "")).strip() for row in rows if str(row.get(key, "")).strip()})
        if values:
            recipe_options = [{"value": value, "label": value} for value in values]
            break

    metric_options = []
    selectable_metrics = trend_display.get("selectable_metrics") or []
    for key in selectable_metrics:
        col = column_lookup.get(key)
        if col:
            metric_options.append({"value": key, "label": col.get("label") or key})
    if not metric_options:
        metric_options = [
            {"value": col.get("key"), "label": col.get("label") or col.get("key")}
            for col in all_page_columns
            if col.get("type") in {"number", "percentage", "calculated"}
        ]
    default_metric = trend_display.get("default_metric") or (metric_options[0]["value"] if metric_options else "")
    chart_y_fields = {str(chart.get("y_field")) for chart in charts if chart.get("y_field")}
    configured_charts = [
        {
            **chart,
            "id": chart.get("y_field") or chart.get("id"),
            "show_spec_lines": trend_display.get("show_spec_lines", True),
            "show_abnormal_points": trend_display.get("show_abnormal_points", True),
        }
        for chart in charts
        if not selectable_metrics or chart.get("y_field") in selectable_metrics
    ]
    for option in metric_options:
        if option["value"] not in chart_y_fields:
            col = column_lookup.get(option["value"])
            if col:
                configured_charts.append(
                    {
                        "id": option["value"],
                        "title": f"{option['label']} Trend",
                        "series_name": option["label"],
                        "x_field": trend_display.get("x_axis_field") or "date",
                        "y_field": option["value"],
                        "format": "percentage" if col.get("type") == "percentage" else "decimal",
                        "decimals": 2,
                        "enabled": True,
                        "show_spec_lines": trend_display.get("show_spec_lines", True),
                        "show_abnormal_points": trend_display.get("show_abnormal_points", True),
                    }
                )

    page_data.update(
        {
            "page_title": "Baseline 趋势查看",
            "baseline_title": page_title(machine_code, sheet_code),
            "module_label": module_config(machine_code).get("module_label", machine_code),
            "sheet_label": page_config(machine_code, sheet_code).get("label", sheet_code),
            "field_template": f"{page_config(machine_code, sheet_code).get('label', sheet_code)} 字段模板",
            "condition_object": submit_condition_object(machine_code, sheet_code, rows),
            "record_count": len(rows),
            "abnormal_count": abnormal_count,
            "latest_record": latest.get("date", "-") or "-",
            "submit_page_url": f"/baseline/{machine_code}/{sheet_code}/submit",
            "index_url": "/machine/baseline",
            "api_data_url": f"/baseline/api/{machine_code}/{sheet_code}/data",
            "export_url": f"/baseline/api/{machine_code}/{sheet_code}/export",
            "metric_options": metric_options,
            "default_metric": default_metric,
            "recipe_options": recipe_options,
            "status_options": [
                {"value": "正常", "label": "正常"},
                {"value": "待更新", "label": "待更新"},
                {"value": "异常", "label": "异常"},
            ],
            "charts": configured_charts,
            "table_columns": columns,
            "trend_display": trend_display,
            "show_remark_filter": trend_display.get("show_remark_filter", True),
        }
    )
    return page_data

def build_import_page_data(machine_code: str, sheet_code: str, preview: dict | None = None, result: dict | None = None, error: str = "") -> dict:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    config = page_config(machine_code, sheet_code)
    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    rows = list_rows(machine_code, sheet_code)
    return {
        "active_nav": "baseline",
        "machine_code": machine_code,
        "sheet_code": sheet_code,
        "machine_name": MODULE_CONFIGS.get(machine_code, {}).get("module_label", machine_code),
        "sheet_name": config.get("label", sheet_code),
        "condition_object": submit_condition_object(machine_code, sheet_code, rows),
        "field_template": f"{config.get('label', sheet_code)} 字段模板",
        "field_count": len(columns),
        "template_url": f"/maintain/baseline-config/import-template/{machine_code}/{sheet_code}",
        "submit_url": f"/baseline/{machine_code}/{sheet_code}/submit",
        "trend_url": f"/baseline/{machine_code}/{sheet_code}/trend",
        "index_url": "/machine/baseline",
        "preview_url": f"/baseline/{machine_code}/{sheet_code}/import/preview",
        "confirm_url": f"/baseline/{machine_code}/{sheet_code}/import/confirm",
        "preview": preview,
        "result": result,
        "error": error,
        "display_columns": import_preview_columns(machine_code, sheet_code),
    }


def build_baseline_config_workspace_data() -> dict:
    ensure_storage()
    machines = []
    projects = []
    field_templates = []
    calculation_rules = []
    trend_configs = []
    judgment_configs = []
    cycle_configs = []
    formula_fields = ["C", "TC", "T", "BC", "B", "LC", "L", "RC", "R"]
    example_formula = "ROUND((MAX(C,TC,T,BC,B,LC,L,RC,R)-MIN(C,TC,T,BC,B,LC,L,RC,R))/AVERAGE(C,TC,T,BC,B,LC,L,RC,R)*100,2)"

    for machine_code, module in MODULE_CONFIGS.items():
        sheets = module.get("sheets") or {}
        machines.append(
            {
                "code": machine_code,
                "name": module.get("module_label", machine_code),
                "project_count": len(sheets),
            }
        )
        for sheet_code, sheet in sheets.items():
            columns_config = get_page_config(machine_code, sheet_code, "columns")
            charts_config = get_page_config(machine_code, sheet_code, "charts")
            columns = all_columns(machine_code, sheet_code, columns_config)
            trend_display_config = get_page_config(machine_code, sheet_code, "trend_display")
            trend_validation = validate_trend_display_config(machine_code, sheet_code, trend_display_config)
            trend_display_config = trend_validation.data if trend_validation.ok else default_trend_display_config(machine_code, sheet_code)
            calculations_config = get_page_config(machine_code, sheet_code, "calculations")
            judgment_config = validate_judgment_rules_config(
                machine_code, sheet_code, get_page_config(machine_code, sheet_code, "judgment_rules")
            )
            judgment_config = judgment_config.data if judgment_config.ok else default_judgment_rules_config(machine_code, sheet_code)
            cycle_config = validate_recording_cycle_config(
                machine_code, sheet_code, get_page_config(machine_code, sheet_code, "recording_cycle")
            )
            cycle_config = cycle_config.data if cycle_config.ok else default_recording_cycle_config(machine_code, sheet_code)
            calculated_columns = [col for col in columns if col.get("type") == "calculated"]
            config_rules = calculation_rule_items(machine_code, sheet_code, calculations_config, columns, sheet.get("label", sheet_code))
            projects.append(
                {
                    "machine_code": machine_code,
                    "sheet_code": sheet_code,
                    "machine_name": module.get("module_label", machine_code),
                    "project_name": sheet.get("label", sheet_code),
                    "template_name": f"{sheet.get('label', sheet_code)} 字段模板",
                    "field_count": len(columns),
                    "chart_count": len(charts_config.get("charts") or []),
                    "calculation_count": len(calculated_columns),
                }
            )
            field_templates.append(
                {
                    "name": f"{sheet.get('label', sheet_code)} 字段模板",
                    "machine_name": module.get("module_label", machine_code),
                    "project_name": sheet.get("label", sheet_code),
                    "machine_code": machine_code,
                    "sheet_code": sheet_code,
                    "status": "active",
                    "updated_at": "-",
                    "field_count": len(columns),
                    "fields": field_template_fields(columns),
                    "export_url": f"/maintain/baseline-config/import-template/{machine_code}/{sheet_code}",
                }
            )
            trend_configs.append(
                {
                    "name": f"{sheet.get('label', sheet_code)} 趋势配置",
                    "scope": f"{module.get('module_label', machine_code)} / {sheet.get('label', sheet_code)}",
                    "machine_code": machine_code,
                    "sheet_code": sheet_code,
                    "status": "active",
                    "default_metric": trend_display_config.get("default_metric") or "",
                    "metric_count": len(trend_display_config.get("selectable_metrics") or []),
                    "chart_count": len(charts_config.get("charts") or []),
                    "table_columns": len(trend_display_config.get("history_table_columns") or []),
                    "config": trend_display_config,
                    "fields": [
                        {"key": col["key"], "label": col.get("label") or col["key"], "type": col.get("type") or "text"}
                        for col in columns
                    ],
                    "metrics": [
                        {"key": col["key"], "label": col.get("label") or col["key"]}
                        for col in columns
                        if col.get("type") in {"number", "percentage", "calculated"}
                    ],
                    "save_url": f"/baseline/api/{machine_code}/{sheet_code}/config/trend-display",
                }
            )
            calculation_rules.extend(config_rules)
            judgment_configs.append(
                {
                    "name": f"{sheet.get('label', sheet_code)} 判定规则",
                    "scope": f"{module.get('module_label', machine_code)} / {sheet.get('label', sheet_code)}",
                    "machine_code": machine_code,
                    "sheet_code": sheet_code,
                    "rule_count": len(judgment_config.get("rules") or []),
                    "config": judgment_config,
                    "fields": [
                        {"key": col["key"], "label": col.get("label") or col["key"]}
                        for col in columns
                    ],
                    "save_url": f"/baseline/api/{machine_code}/{sheet_code}/config/judgment-rules",
                }
            )
            cycle_configs.append(
                {
                    "name": f"{sheet.get('label', sheet_code)} 记录周期",
                    "scope": f"{module.get('module_label', machine_code)} / {sheet.get('label', sheet_code)}",
                    "machine_code": machine_code,
                    "sheet_code": sheet_code,
                    "config": cycle_config,
                    "save_url": f"/baseline/api/{machine_code}/{sheet_code}/config/recording-cycle",
                }
            )

    if not calculation_rules:
        calculation_rules = [
            {
                "name": "CD Uni 计算",
                "template": "CD九点测量 v1",
                "output_field": "Uni",
                "output_key": "uni",
                "trigger": "提交前自动计算",
                "status": "draft",
                "formula": example_formula,
                "fields": formula_fields,
                "draft": True,
            }
        ]

    selected_rule = calculation_rules[0]
    selected_template = field_templates[0] if field_templates else None
    selected_trend_config = next(
        (
            item
            for item in trend_configs
            if item.get("machine_code") == "dwl66-1" and item.get("sheet_code") == "cd"
        ),
        trend_configs[0] if trend_configs else None,
    )
    selected_judgment_config = next(
        (
            item
            for item in judgment_configs
            if item.get("machine_code") == "dwl66-1" and item.get("sheet_code") == "cd"
        ),
        judgment_configs[0] if judgment_configs else None,
    )
    selected_cycle_config = next(
        (
            item
            for item in cycle_configs
            if item.get("machine_code") == "dwl66-1" and item.get("sheet_code") == "cd"
        ),
        cycle_configs[0] if cycle_configs else None,
    )
    categories = [
        {"key": "machines", "label": "机台配置", "count": len(machines)},
        {"key": "projects", "label": "Baseline 项目", "count": len(projects)},
        {"key": "templates", "label": "字段模板", "count": len(field_templates)},
        {"key": "calculations", "label": "计算规则", "count": len(calculation_rules), "active": True},
        {"key": "judgment", "label": "判定规则", "count": sum(item.get("rule_count", 0) for item in judgment_configs)},
        {"key": "cycle", "label": "记录周期", "count": len(cycle_configs)},
        {"key": "trend", "label": "趋势展示配置", "count": len(trend_configs)},
    ]

    return {
        "active_nav": "maintain",
        "title": "数据维护",
        "subtitle": "维护机台、Baseline 项目、字段模板、计算规则和判定规则。",
        "categories": categories,
        "calculation_rules": calculation_rules,
        "selected_rule": selected_rule,
        "field_templates": field_templates,
        "selected_template": selected_template,
        "selected_trend_config": selected_trend_config,
        "selected_judgment_config": selected_judgment_config,
        "selected_cycle_config": selected_cycle_config,
        "available_fields": selected_rule.get("fields") or formula_fields,
        "formula_functions": ["MAX", "MIN", "AVERAGE", "ROUND", "ABS", "SUM", "COUNT"],
        "test_inputs": [
            {"key": "C", "value": "1508"},
            {"key": "TC", "value": "1513"},
            {"key": "T", "value": "1520"},
            {"key": "BC", "value": "1514"},
            {"key": "B", "value": "1522"},
            {"key": "LC", "value": "1511"},
            {"key": "L", "value": "1519"},
            {"key": "RC", "value": "1511"},
            {"key": "R", "value": "1520"},
        ],
        "trend_configs": trend_configs,
        "summary": {
            "machine_count": len(machines),
            "project_count": len(projects),
            "template_count": len(field_templates),
        },
    }


def calculation_rule_items(machine_code: str, sheet_code: str, config: dict, columns: list[dict], sheet_label: str) -> list[dict]:
    rules = config.get("rules") or []
    if not rules:
        rules = default_calculation_rules(machine_code, sheet_code)
    field_labels = {
        str(col.get("key")): col.get("label") or col.get("key")
        for col in columns
    }
    available_fields = [
        col.get("key")
        for col in columns
        if col.get("type") in {"number", "percentage", "calculated"} and col.get("key")
    ]
    items = []
    for rule in rules:
        output_key = clean_text(rule.get("output_field"))
        items.append(
            {
                "id": clean_text(rule.get("id")) or f"{machine_code}_{sheet_code}_{output_key}".replace("-", "_"),
                "name": clean_text(rule.get("name")) or f"{field_labels.get(output_key, output_key)} 计算",
                "template": f"{sheet_label} 字段模板",
                "template_key": clean_text(rule.get("template_key")) or f"{machine_code}/{sheet_code}",
                "machine_code": machine_code,
                "sheet_code": sheet_code,
                "output_field": field_labels.get(output_key, output_key),
                "output_key": output_key,
                "trigger": clean_text(rule.get("trigger")) or "before_submit",
                "trigger_label": calculation_trigger_label(rule.get("trigger")),
                "status": clean_text(rule.get("status")) or "draft",
                "formula": normalize_formula_functions(clean_text(rule.get("formula"))),
                "fields": available_fields,
                "save_url": f"/baseline/api/{machine_code}/{sheet_code}/config/calculations",
            }
        )
    return items


def calculation_trigger_label(trigger: str | None) -> str:
    return {
        "before_submit": "提交前自动计算",
        "before_import": "导入确认前自动计算",
        "manual": "人工触发",
    }.get(clean_text(trigger), "提交前自动计算")


def field_template_fields(columns: list[dict]) -> list[dict]:
    result = []
    for index, col in enumerate(columns, start=1):
        field_type = col.get("type") or "text"
        is_calculated = field_type == "calculated"
        is_system = bool(col.get("system"))
        is_remark = col.get("key") == "remark"
        source = col.get("source") or ("calculated" if is_calculated else "system" if is_system else "manual")
        if source not in {"manual", "system", "calculated"}:
            source = "calculated" if is_calculated else "system" if is_system else "manual"
        is_importable = bool(
            col.get(
                "importable",
                not is_calculated and source != "calculated" and (not is_system or col.get("key") in {"date", "recipe"} or is_remark),
            )
        )
        result.append(
            {
                "order": col.get("order") or index,
                "key": col.get("key"),
                "label": col.get("label") or col.get("key"),
                "type": field_type,
                "unit": col.get("unit") or "",
                "visible": bool(col.get("visible", True)),
                "export": bool(col.get("export", True)),
                "required": bool(col.get("required", col.get("unique") or (is_system and not is_remark))),
                "source": source,
                "system": is_system,
                "importable": is_importable,
                "editable": False,
            }
        )
    return result


def import_template_headers(machine_code: str, sheet_code: str) -> list[str]:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    headers = []
    seen = set()

    def add_header(label: str) -> None:
        if label and label not in seen:
            headers.append(label)
            seen.add(label)

    add_header("Date")
    if any(col.get("key") == "recipe" for col in columns):
        add_header("Recipe / 型号")
    for col in columns:
        if not import_field_editable(col):
            continue
        add_header(col.get("label") or col.get("key"))
    add_header("Remark")
    return headers


def export_blank_import_template(machine_code: str, sheet_code: str) -> bytes:
    headers = import_template_headers(machine_code, sheet_code)
    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    required_labels = ["Date"]
    if any(col.get("key") == "recipe" and import_field_required(col) for col in columns):
        required_labels.append("Recipe / 型号")
    required_labels.extend(col.get("label") or col.get("key") for col in columns if import_field_editable(col) and import_field_required(col))
    note = [
        "填写数据后再批量导入；必填字段："
        + "、".join(dict.fromkeys(required_labels))
        + "；自动计算字段不填写；重复记录将跳过，不覆盖已有数据。"
    ]
    note.extend([""] * max(0, len(headers) - 1))
    return write_xlsx([headers, note])


def submit_condition_object(machine_code: str, sheet_code: str, rows: list[dict]) -> str:
    if rows:
        for key in ("target", "uv_type", "equipment", "data_type", "recipe", "model"):
            value = rows[0].get(key)
            if value not in (None, ""):
                return str(value)
    targets = page_config(machine_code, sheet_code).get("targets") or []
    if targets:
        return str(targets[0])
    return "默认条件"


def recent_record_columns(columns: list[dict]) -> list[dict]:
    keys = ["date", "recipe", "target", "uv_type", "equipment", "data_type"]
    selected = [col for key in keys for col in columns if col.get("key") == key]
    numeric = [col for col in columns if col.get("type") in {"calculated", "percentage", "number"} and col.get("key") not in {c.get("key") for c in selected}]
    selected.extend(numeric[:2])
    if not any(col.get("key") == "remark" for col in selected):
        selected.extend([col for col in columns if col.get("key") == "remark"])
    return selected[:5]


def submit_reference_rules(config: dict, columns: list[dict], numeric_columns: list[dict], field_count: int) -> list[dict]:
    rules = [
        {"label": "字段模板", "value": f"{config.get('label', '默认')} 字段模板"},
        {"label": "字段数量", "value": str(field_count)},
        {
            "label": "必填字段",
            "value": str(
                len(
                    [
                        col
                        for col in columns
                        if col.get("key") != "remark" and (col.get("system") or col.get("unique"))
                    ]
                )
            ),
        },
    ]
    calculated_count = len([col for col in columns if col.get("type") == "calculated"])
    if calculated_count:
        rules.append({"label": "自动计算", "value": str(calculated_count)})
    targets = config.get("targets") or []
    if targets:
        rules.insert(1, {"label": "参考条件", "value": ", ".join(str(item) for item in targets[:4])})
    formula_columns = [col for col in columns if col.get("type") == "calculated" and col.get("formula")]
    if formula_columns:
        rules.append({"label": "计算规则", "value": ", ".join(col.get("label", col["key"]) for col in formula_columns[:3])})
    elif calculated_count and any(str(col.get("key", "")).lower() == "uni" for col in numeric_columns):
        rules.append({"label": "Uni", "value": "待配置自动计算"})
    return rules


def metric_tabs(machine_code: str, sheet_code: str) -> list[dict]:
    if machine_code == "mla150":
        return [
            {
                "label": config["label"],
                "sheet_code": code,
                "url": f"/baseline/mla150/{code}",
                "active": code == sheet_code,
            }
            for code, config in MLA150_SHEET_CONFIGS.items()
        ]
    if machine_code == "duv":
        return [
            {
                "label": config["label"],
                "sheet_code": code,
                "url": f"/baseline/duv/{code}",
                "active": code == sheet_code,
            }
            for code, config in DUV_SHEET_CONFIGS.items()
        ]
    if machine_code not in {"dwl66-1", "dwl66-2"}:
        return []
    return [
        {
            "label": config["label"],
            "sheet_code": code,
            "url": f"/baseline/{machine_code}/{code}",
            "active": code == sheet_code,
        }
        for code, config in DWL66_SHEET_CONFIGS.items()
    ]


def view_tabs(machine_code: str, sheet_code: str, tab_config: dict | None = None) -> list[dict]:
    config = tab_config or get_page_config(machine_code, sheet_code, "tabs")
    tabs = config.get("tabs") if isinstance(config, dict) else []
    if not isinstance(tabs, list):
        tabs = []
    validated = validate_tab_config(machine_code, sheet_code, {"tabs": tabs})
    if not validated.ok:
        tabs = default_view_tabs(machine_code, sheet_code)
        validated = validate_tab_config(machine_code, sheet_code, {"tabs": tabs})
    return validated.data["tabs"]


def active_view_tab(tabs: list[dict], requested_id: Any = "") -> dict | None:
    if not tabs:
        return None
    requested = clean_text(requested_id)
    if requested:
        found = next((tab for tab in tabs if tab["id"] == requested), None)
        if found:
            return found
    return next((tab for tab in tabs if tab.get("default")), tabs[0])


def apply_view_tab_row_filter(rows: list[dict], tab: dict | None) -> list[dict]:
    if not tab:
        return rows
    field = clean_text(tab.get("filter_field"))
    value = clean_text(tab.get("filter_value"))
    if not field or value == "":
        return rows
    return [row for row in rows if str(row.get(field, "")) == value]


def apply_view_tab_columns(columns: list[dict], tab: dict | None) -> list[dict]:
    if not tab or not tab.get("columns"):
        return columns
    allowed = list(tab.get("columns") or [])
    by_key = {col["key"]: col for col in columns}
    selected = [by_key[key] for key in allowed if key in by_key]
    return selected or columns


def apply_view_tab_charts(charts: list[dict], tab: dict | None) -> list[dict]:
    if not tab or "charts" not in tab:
        return charts
    allowed = {str(chart_id) for chart_id in tab.get("charts") or []}
    return [chart for chart in charts if str(chart.get("id")) in allowed]


def page_title(machine_code: str, sheet_code: str) -> str:
    config = page_config(machine_code, sheet_code)
    if machine_code == "offline-inline":
        return "Resist Baseline"
    if machine_code in {"dwl66-1", "dwl66-2"}:
        return f"{module_config(machine_code)['module_label']} {config['title_suffix']}"
    return config.get("title") or f"{config['label']} Baseline"


def breadcrumb(machine_code: str, sheet_code: str) -> str:
    if machine_code == "offline-inline":
        return f"Baseline / Offline & Inline / {page_config(machine_code, sheet_code)['label']}"
    return f"Baseline / {module_config(machine_code)['module_label']} / {page_config(machine_code, sheet_code)['label']}"


def filter_items(machine_code: str, sheet_code: str) -> list[dict]:
    config = page_config(machine_code, sheet_code)
    if machine_code == "offline-inline":
        sheet_labels = [c["label"] for c in OFFLINE_INLINE_SHEET_CONFIGS.values()]
        return [
            {"type": "select", "label": "Sheet:", "aria_label": "Sheet", "options": sheet_labels, "value": config["label"], "class": "bv2-field--sheet"},
            {"type": "readonly", "label": "日期:", "aria_label": "日期", "value": ""},
            {"type": "select", "label": "Y轴模式:", "aria_label": "Y轴模式", "options": ["独立", "统一"], "value": "独立", "class": "bv2-field--select"},
            {"type": "search", "aria_label": "搜索", "placeholder": "搜索指标 / 机台 / 备注"},
        ]
    if machine_code == "mla150" and sheet_code == "cd":
        targets = ["All", *target_values(machine_code, sheet_code)]
        return [
            {"type": "select", "label": "Target:", "aria_label": "Target", "options": targets, "value": "All", "class": "bv2-field--sheet"},
            {"type": "readonly", "label": "Date:", "aria_label": "Date", "value": ""},
            {"type": "select", "label": "Y-axis mode:", "aria_label": "Y-axis mode", "options": ["Independent", "Unified"], "value": "Independent", "class": "bv2-field--select"},
            {"type": "search", "aria_label": "Search", "placeholder": "Search target / remark"},
        ]
    if machine_code == "mla150":
        return [
            {"type": "readonly", "label": "Date:", "aria_label": "Date", "value": "", "class": "bv2-field--sheet"},
            {"type": "select", "label": "Y-axis mode:", "aria_label": "Y-axis mode", "options": ["Independent", "Unified"], "value": "Independent", "class": "bv2-field--select"},
            {"type": "search", "aria_label": "Search", "placeholder": "Search remark"},
        ]
    if machine_code in {"dwl66-1", "dwl66-2"}:
        return [
            {"type": "readonly", "label": "Date:", "aria_label": "Date", "value": "", "class": "bv2-field--sheet"},
            {"type": "select", "label": "Y-axis mode:", "aria_label": "Y-axis mode", "options": ["Independent", "Unified"], "value": "Independent", "class": "bv2-field--select"},
            {"type": "search", "aria_label": "Search", "placeholder": "Search remark"},
        ]
    if MODULE_CONFIGS[machine_code]["builder"] in {"custom", "custom_split"}:
        search_targets = {
            "particle-size": "equipment / remark",
            "ma8": "UV type / remark",
            "la200": "UV type / remark",
            "ellipsometer": "data type / remark",
            "duv": "remark",
        }
        return [
            {"type": "readonly", "label": "Date:", "aria_label": "Date", "value": "", "class": "bv2-field--sheet"},
            {"type": "select", "label": "Y-axis mode:", "aria_label": "Y-axis mode", "options": ["Independent", "Unified"], "value": "Independent", "class": "bv2-field--select"},
            {"type": "search", "aria_label": "Search", "placeholder": f"Search {search_targets.get(machine_code, 'remark')}"},
        ]
    return [
        {"type": "select", "label": "Recipe:", "aria_label": "Recipe", "options": ["All", *config["recipes"]], "value": "All", "class": "bv2-field--sheet"},
        {"type": "readonly", "label": "Date:", "aria_label": "Date", "value": ""},
        {"type": "select", "label": "Metric mode:", "aria_label": "Metric mode", "options": ["Independent", "Unified"], "value": "Independent", "class": "bv2-field--select"},
        {"type": "search", "aria_label": "Search", "placeholder": "Search recipe / machine / remark"},
    ]


def target_values(machine_code: str, sheet_code: str) -> list[str]:
    if machine_code == "mla150" and sheet_code == "cd":
        rows = list_rows(machine_code, sheet_code)
        found = sorted({str(row.get("target")) for row in rows if row.get("target")})
        return found or list(page_config(machine_code, sheet_code).get("targets", []))
    return []


def all_columns(machine_code: str, sheet_code: str, column_config: dict | None = None) -> list[dict]:
    config = column_config or get_page_config(machine_code, sheet_code, "columns")
    saved = config.get("columns")
    deleted = set(config.get("deleted_columns") or [])
    base_list = base_columns(machine_code, sheet_code)
    base = {col["key"]: dict(col) for col in base_list}
    obsolete = obsolete_column_keys(machine_code, sheet_code)
    has_saved_config = isinstance(saved, list) and bool(saved)
    if not isinstance(saved, list) or not saved:
        saved = base_list
    if obsolete and any(col.get("key") in obsolete for col in saved):
        result = []
        for col in base_list:
            if col["key"] in deleted:
                continue
            next_col = dict(col)
            next_col.setdefault("order", len(result) + 1)
            next_col.setdefault("visible", True)
            next_col.setdefault("export", True)
            result.append(next_col)
        for col in saved:
            if col.get("key") in deleted or col.get("key") in obsolete or col.get("key") in base:
                continue
            merged = dict(col)
            merged.setdefault("order", len(result) + 1)
            merged.setdefault("visible", True)
            merged.setdefault("export", True)
            result.append(merged)
        return result

    result: list[dict] = []
    for index, col in enumerate(saved):
        if col.get("key") in deleted:
            continue
        if col.get("key") in obsolete:
            continue
        merged = {**base.get(col["key"], {}), **col}
        merged.setdefault("order", index + 1)
        merged.setdefault("visible", True)
        merged.setdefault("export", True)
        result.append(merged)
    if not has_saved_config:
        existing = {col["key"] for col in result}
        for col in base.values():
            if col["key"] not in existing and col["key"] not in deleted:
                col = dict(col)
                col.setdefault("order", len(result) + 1)
                col.setdefault("visible", True)
                col.setdefault("export", True)
                result.append(col)
    return sorted(result, key=lambda col: int(col.get("order") or 999))


def obsolete_column_keys(machine_code: str, sheet_code: str) -> set[str]:
    if machine_code == "ma8":
        return {"machine", "recipe", "h_intensity", "g_intensity", "i_intensity"}
    if machine_code == "la200":
        return {"machine", "recipe", "g_intensity", "i_intensity"}
    if machine_code == "ellipsometer":
        return {"machine", "recipe", "std_thickness", "mse", "angle_offset"}
    return set()


def is_current_structure_row(machine_code: str, sheet_code: str, row: dict) -> bool:
    if machine_code == "ma8" or machine_code == "la200":
        return bool(clean_text(row.get("uv_type")))
    if machine_code == "ellipsometer":
        return bool(clean_text(row.get("data_type")))
    if machine_code == "particle-size":
        return bool(clean_text(row.get("equipment")))
    return True


def visible_columns(machine_code: str, sheet_code: str, column_config: dict) -> list[dict]:
    return [col for col in all_columns(machine_code, sheet_code, column_config) if col.get("visible", True)]


def numeric_column_keys(columns: list[dict]) -> set[str]:
    return {col["key"] for col in columns if col.get("type") in {"number", "percentage", "calculated"}}


def column_label_lookup(columns: list[dict]) -> dict[str, str]:
    return {col["key"]: col.get("label") or col["key"] for col in columns if col.get("key")}


def column_by_key(columns: list[dict]) -> dict[str, dict]:
    return {col["key"]: col for col in columns if col.get("key")}


def apply_calculated_columns(rows: list[dict], columns: list[dict]) -> list[dict]:
    calculated = [col for col in columns if col.get("type") == "calculated" and col.get("formula")]
    if not calculated:
        return rows
    output = []
    for row in rows:
        enriched = dict(row)
        for col in calculated:
            try:
                enriched[col["key"]] = round(safe_formula_eval(col["formula"], enriched), 6)
            except ValueError:
                enriched[col["key"]] = ""
        output.append(enriched)
    return output


def safe_formula_eval(expression: str, row: dict) -> float:
    expression = normalize_formula_functions(expression)
    tree = ast.parse(expression, mode="eval")
    allowed_names = {
        key: float(value)
        for key, value in row.items()
        if isinstance(value, (int, float)) or _looks_numeric(value)
    }

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in allowed_names:
                raise ValueError(f"Unknown column in formula: {node.id}")
            return allowed_names[node.id]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function_name = node.func.id.upper()
            if function_name not in FORMULA_FUNCTIONS:
                raise ValueError(f"Unsupported function in formula: {node.func.id}")
            if node.keywords:
                raise ValueError("Formula contains unsupported syntax")
            values = [visit(argument) for argument in node.args]
            if not values:
                raise ValueError(f"{function_name} requires at least one argument")
            return float(FORMULA_FUNCTIONS[function_name](values))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left = visit(node.left)
            right = visit(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if right == 0:
                raise ValueError("Division by zero")
            return left / right
        raise ValueError("Formula contains unsupported syntax")

    return float(visit(tree))


def normalize_formula_functions(expression: str) -> str:
    def replace(match: re.Match) -> str:
        name = match.group(1)
        return f"{name.upper()}("

    function_pattern = "|".join(sorted(FORMULA_FUNCTIONS, key=len, reverse=True))
    return re.sub(rf"\b({function_pattern})\s*\(", replace, expression, flags=re.IGNORECASE)


def _looks_numeric(value: Any) -> bool:
    try:
        float(str(value).replace("%", ""))
        return True
    except (TypeError, ValueError):
        return False


def build_charts(rows: list[dict], columns: list[dict], chart_config: dict, y_axis_mode: str = "independent") -> list[dict]:
    columns_by_key = {col["key"]: col for col in columns}
    numeric_keys = numeric_column_keys(columns)
    charts = []
    for chart in sorted(chart_config.get("charts", []), key=lambda item: int(item.get("order") or 999)):
        if chart.get("enabled") is False:
            continue
        y_field = chart.get("y_field")
        x_field = chart.get("x_field") or "date"
        if y_field not in numeric_keys:
            continue
        chart_rows = rows
        if chart.get("filter_field"):
            chart_rows = [
                row for row in chart_rows if str(row.get(chart["filter_field"], "")) == str(chart.get("filter_value", ""))
            ]
        pairs = [
            (
                str(row.get(x_field, "")),
                float(str(row.get(y_field, 0)).replace("%", "") or 0),
                str(row.get("remark", "") or ""),
                row.get("judgment_status", "normal"),
                row.get("judgment_messages") or [],
                row.get("recipe") or row.get("target") or row.get("model") or row.get("equipment") or "",
            )
            for row in chart_rows
            if str(row.get(y_field, "")) != ""
        ]
        dates = [p[0] for p in pairs]
        values = [p[1] for p in pairs]
        remarks = [p[2] for p in pairs]
        judgment_statuses = [p[3] for p in pairs]
        judgment_messages = [p[4] for p in pairs]
        recipes = [p[5] for p in pairs]
        y_min = chart.get("y_min")
        y_max = chart.get("y_max")
        mark_lines = []
        warning_specs = [
            ("warning_max", "Upper", "#FF3B30"),
            ("warning_target", "Target", "#1677ff"),
            ("warning_min", "Lower", "#34C759"),
        ]
        for key, name, color in warning_specs:
            parsed = parse_optional_number(chart.get(key))
            if parsed is not None:
                mark_lines.append({"name": name, "value": parsed, "color": color})
        chart_data = {
            "id": chart.get("id") or f"{y_field}-trend",
            "title": chart.get("title") or columns_by_key.get(y_field, {}).get("label", y_field),
            "series_name": columns_by_key.get(y_field, {}).get("label", y_field),
            "dates": dates,
            "values": values,
            "remarks": remarks,
            "judgment_statuses": judgment_statuses,
            "judgment_messages": judgment_messages,
            "recipes": recipes,
            "mark_lines": mark_lines,
            "y_min": parse_optional_number(y_min),
            "y_max": parse_optional_number(y_max),
            "y_step": parse_optional_number(chart.get("y_step")),
            "format": chart.get("format", "decimal"),
            "decimals": int(chart.get("decimals", 2) or 2),
            "x_field": x_field,
            "y_field": y_field,
            "filter_field": chart.get("filter_field", ""),
            "filter_value": chart.get("filter_value", ""),
            "warning_min": parse_optional_number(chart.get("warning_min")),
            "warning_target": parse_optional_number(chart.get("warning_target")),
            "warning_max": parse_optional_number(chart.get("warning_max")),
        }
        if chart.get("filter_value") not in (None, "") and _looks_numeric(chart.get("filter_value")):
            target = float(chart["filter_value"])
            chart_data.update({"target": target, "upper": target + 28, "lower": target - 28})
        charts.append(chart_data)
    return charts


def apply_unified_y_axis(charts: list[dict]) -> None:
    manual_bounds = [
        (chart.get("y_min"), chart.get("y_max"))
        for chart in charts
        if chart.get("y_min") is not None and chart.get("y_max") is not None
    ]
    if manual_bounds and len(manual_bounds) == len(charts):
        min_value = min(bounds[0] for bounds in manual_bounds)
        max_value = max(bounds[1] for bounds in manual_bounds)
    else:
        values = [
            value
            for chart in charts
            for value in chart.get("values", [])
            if isinstance(value, (int, float)) and math.isfinite(float(value))
        ]
        if not values:
            return
        min_value = min(values)
        max_value = max(values)
        padding = max((max_value - min_value) * 0.2, 1)
        min_value = math.floor(min_value - padding)
        max_value = math.ceil(max_value + padding)
    for chart in charts:
        chart["y_min"] = min_value
        chart["y_max"] = max_value


def parse_optional_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return parse_number(value, "value")


def summary_chips(machine_code: str, sheet_code: str, rows: list[dict], columns: list[dict]) -> list[dict]:
    numeric_cols = [col for col in columns if col.get("type") in {"number", "percentage", "calculated"}]
    if machine_code == "offline-inline":
        return [
            {"label": "AVG", "value": format_avg(rows, "avg")},
            {"label": "STD", "value": format_avg(rows, "std")},
            {"label": "Range", "value": format_avg(rows, "range")},
            {"label": "Uni", "value": f"{format_avg(rows, 'uni')}%"},
            {"label": "异常点数", "value": 0},
            {"label": "状态", "value": "正常", "status": True},
        ]
    if machine_code == "mla150":
        latest_date = max((row.get("date", "") for row in rows if row.get("date")), default="-")
        if sheet_code == "cd":
            targets = {row.get("target") for row in rows if row.get("target")}
            return [
                {"label": "Records", "value": len(rows)},
                {"label": "Latest Date", "value": latest_date},
                {"label": "Targets", "value": len(targets)},
                {"label": "Avg Range", "value": f"{format_avg(rows, 'min')} - {format_avg(rows, 'max')}"},
            ]
        return [
            {"label": "Records", "value": len(rows)},
            {"label": "Latest Date", "value": latest_date},
            {"label": "Latest Avg", "value": latest_value(rows, "avg")},
            {"label": "Avg Range", "value": f"{format_avg(rows, 'min')} - {format_avg(rows, 'max')}" if any('min' in row for row in rows) else format_avg(rows, "avg")},
        ]
    chips = []
    for col in numeric_cols[:4]:
        chips.append({"label": f"AVG {col['label']}", "value": format_avg(rows, col["key"])})
    chips.extend([
        {"label": "Abnormal Count", "value": 0},
        {"label": "Status", "value": "Normal", "status": True},
    ])
    return chips


def format_avg(rows: list[dict], key: str) -> str:
    values = [float(str(row[key]).replace("%", "")) for row in rows if key in row and _looks_numeric(row[key])]
    if not values:
        return "-"
    return f"{sum(values) / len(values):.2f}".rstrip("0").rstrip(".")


def latest_value(rows: list[dict], key: str) -> str:
    dated = [row for row in rows if row.get("date")]
    if not dated:
        return "-"
    latest = sorted(dated, key=lambda row: row.get("date", ""))[-1]
    return str(latest.get(key, "-") or "-")


def validate_payload(machine_code: str, sheet_code: str, payload: dict) -> ServiceResult:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    try:
        if machine_code in {"dwl66-1", "dwl66-2", "duv", "particle-size", "ma8", "la200", "ellipsometer"} and not clean_text(payload.get("date") or payload.get("record_date")):
            return ServiceResult(False, error="Date is required")
        if payload.get("date") or payload.get("record_date"):
            parse_date(payload.get("date") or payload.get("record_date"))
        if machine_code == "particle-size" and not clean_text(payload.get("equipment")):
            return ServiceResult(False, error="Equipment is required")
        if machine_code in {"ma8", "la200"} and not clean_text(payload.get("uv_type")):
            return ServiceResult(False, error="UV_Type is required")
        if machine_code == "ellipsometer" and not clean_text(payload.get("data_type")):
            return ServiceResult(False, error="Data_type is required")
        for col in all_columns(machine_code, sheet_code):
            value = payload.get(col["key"])
            if col.get("type") == "calculated" or col.get("source") == "calculated":
                continue
            if col.get("required") and not clean_text(value):
                return ServiceResult(False, error=f"{col.get('label', col['key'])} is required")
            if clean_text(value) == "":
                continue
            if col.get("type") in {"number", "percentage"}:
                parse_number(value, col["key"])
    except ValueError as exc:
        return ServiceResult(False, error=str(exc))
    return ServiceResult(True)


def duplicate_key(machine_code: str, sheet_code: str, row: dict) -> tuple:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    if machine_code == "mla150":
        key = (machine_code, sheet_code, str(row.get("date") or ""))
        if sheet_code == "cd":
            key = (*key, str(row.get("target") or ""))
        return key
    if machine_code in {"dwl66-1", "dwl66-2"}:
        return (machine_code, sheet_code, str(row.get("date") or ""))
    if machine_code == "duv":
        return (machine_code, sheet_code, str(row.get("date") or ""))
    if machine_code == "particle-size":
        return (machine_code, sheet_code, str(row.get("date") or ""), str(row.get("equipment") or ""))
    if machine_code in {"ma8", "la200"}:
        return (machine_code, sheet_code, str(row.get("date") or ""), str(row.get("uv_type") or ""))
    if machine_code == "ellipsometer":
        return (machine_code, sheet_code, str(row.get("date") or ""), str(row.get("data_type") or ""))
    configured_unique = [col["key"] for col in all_columns(machine_code, sheet_code) if col.get("unique")]
    return (
        machine_code,
        sheet_code,
        str(row.get("date") or ""),
        str(row.get("recipe") or ""),
        *[str(row.get(key) or "") for key in configured_unique],
    )


def existing_duplicate(machine_code: str, sheet_code: str, row: dict) -> BaselineRecord | None:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    parsed_date = parse_date(row.get("date") or row.get("record_date"))
    query = BaselineRecord.query.filter_by(machine_code=machine_code, sheet_code=sheet_code, record_date=parsed_date)
    if "recipe" in {col["key"] for col in all_columns(machine_code, sheet_code)}:
        query = query.filter_by(recipe=clean_text(row.get("recipe")))
    records = query.all()
    if machine_code == "mla150":
        if sheet_code != "cd":
            return records[0] if records else None
        target = str(row.get("target") or "")
        for record in records:
            existing = record_to_row(record)
            if str(existing.get("target") or "") == target:
                return record
        return None
    if machine_code in {"dwl66-1", "dwl66-2"}:
        return records[0] if records else None
    if machine_code == "duv":
        return records[0] if records else None
    if machine_code == "particle-size":
        equipment = str(row.get("equipment") or "")
        for record in records:
            if str(record_to_row(record).get("equipment") or "") == equipment:
                return record
        return None
    if machine_code in {"ma8", "la200"}:
        uv_type = str(row.get("uv_type") or "")
        for record in records:
            if str(record_to_row(record).get("uv_type") or "") == uv_type:
                return record
        return None
    if machine_code == "ellipsometer":
        data_type = str(row.get("data_type") or "")
        for record in records:
            if str(record_to_row(record).get("data_type") or "") == data_type:
                return record
        return None
    unique_cols = [col["key"] for col in all_columns(machine_code, sheet_code) if col.get("unique")]
    for record in records:
        existing = record_to_row(record)
        if all(str(existing.get(key, "")) == str(row.get(key, "")) for key in unique_cols):
            return record
    return records[0] if records and not unique_cols else None


def prepare_import(machine_code: str, sheet_code: str, filename: str, content: bytes) -> ServiceResult:
    try:
        machine_code, sheet_code = normalize_page(machine_code, sheet_code)
        rows = parse_import_file(filename, content)
        normalized = [normalize_import_row(machine_code, sheet_code, row) for row in rows]
        for index, row in enumerate(normalized, start=1):
            validation = validate_payload(machine_code, sheet_code, row)
            if not validation.ok:
                return ServiceResult(False, error=f"Row {index}: {validation.error}")
        seen = set()
        duplicates = []
        for index, row in enumerate(normalized, start=1):
            key = duplicate_key(machine_code, sheet_code, row)
            if key in seen or existing_duplicate(machine_code, sheet_code, row):
                duplicates.append(
                    {
                        "row": index,
                        "date": row.get("date", ""),
                        "recipe": row.get("recipe", ""),
                        "target": row.get("target", ""),
                    }
                )
            seen.add(key)
        token = uuid.uuid4().hex
        IMPORT_PREVIEWS[token] = {
            "machine_code": machine_code,
            "sheet_code": sheet_code,
            "rows": normalized,
            "duplicates": duplicates,
        }
        return ServiceResult(True, {"token": token, "rows": normalized[:20], "count": len(normalized), "duplicates": duplicates})
    except Exception as exc:
        return ServiceResult(False, error=str(exc))


def confirm_import(token: str, overwrite: bool = False) -> ServiceResult:
    preview = IMPORT_PREVIEWS.get(token)
    if not preview:
        return ServiceResult(False, error="Import preview expired")
    machine_code = preview["machine_code"]
    sheet_code = preview["sheet_code"]
    duplicates = preview["duplicates"]
    if duplicates and not overwrite:
        return ServiceResult(False, {"duplicates": duplicates}, "Duplicate records detected")
    written = 0
    for row in preview["rows"]:
        existing = existing_duplicate(machine_code, sheet_code, row)
        if existing and overwrite:
            update_record(existing, machine_code, sheet_code, row)
        elif existing:
            continue
        else:
            create_record(machine_code, sheet_code, row, commit=False)
        written += 1
    db.session.commit()
    IMPORT_PREVIEWS.pop(token, None)
    return ServiceResult(True, {"written": written})


def prepare_single_project_import(machine_code: str, sheet_code: str, filename: str, content: bytes) -> ServiceResult:
    try:
        machine_code, sheet_code = normalize_page(machine_code, sheet_code)
        if not filename.lower().endswith(".xlsx"):
            return ServiceResult(False, error="Only XLSX import template is supported")
        raw_rows = parse_import_file(filename, content)
        columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
        missing_columns = missing_import_required_headers(machine_code, sheet_code, raw_rows, columns)
        if missing_columns:
            return ServiceResult(False, error=f"Missing required columns: {', '.join(missing_columns)}")

        seen = set()
        items = []
        for source_index, raw_row in enumerate(raw_rows, start=2):
            if import_instruction_row(raw_row) or import_empty_row(raw_row):
                continue
            normalized, warnings = normalize_single_project_import_row(machine_code, sheet_code, raw_row, columns)
            errors = validate_single_project_import_row(machine_code, sheet_code, normalized, columns)
            duplicate = False
            if not errors:
                normalized = clean_importable_payload(normalized, columns)
                calculation = apply_calculation_rules(machine_code, sheet_code, normalized)
                if calculation.ok:
                    normalized.update(calculation.data.get("values", {}))
                    warnings.extend(calculation.data.get("warnings", []))
                else:
                    errors.append(calculation.error)
            if not errors:
                key = single_project_duplicate_key(machine_code, sheet_code, normalized)
                duplicate = key in seen or bool(existing_single_project_duplicate(machine_code, sheet_code, normalized))
                seen.add(key)
            judgment = {"status": "normal", "messages": [], "matched_rules": []}
            if not errors:
                try:
                    judgment = evaluate_record_status(machine_code, sheet_code, normalized)
                except Exception as exc:
                    judgment = {
                        "status": "unconfigured",
                        "messages": [f"Judgment evaluation failed: {exc}"],
                        "matched_rules": [],
                    }
            status = "error" if errors else "duplicate" if duplicate else "importable"
            items.append(
                {
                    "source_row": source_index,
                    "row": normalized,
                    "status": status,
                    "warnings": warnings,
                    "judgment_status": judgment.get("status", "normal"),
                    "judgment_messages": judgment.get("messages") or [],
                    "matched_rules": judgment.get("matched_rules") or [],
                    "message": "; ".join(errors or warnings or (["重复记录，确认时跳过"] if duplicate else ["可导入"])),
                }
            )

        token = uuid.uuid4().hex
        importable_rows = [item["row"] for item in items if item["status"] == "importable"]
        BATCH_IMPORT_PREVIEWS[token] = {
            "machine_code": machine_code,
            "sheet_code": sheet_code,
            "items": items,
            "importable_rows": importable_rows,
        }
        summary = {
            "total_rows": len(items),
            "importable_rows": len(importable_rows),
            "duplicate_rows": len([item for item in items if item["status"] == "duplicate"]),
            "error_rows": len([item for item in items if item["status"] == "error"]),
            "warning_rows": len([item for item in items if item.get("warnings")]),
            "warning_count": sum(len(item.get("warnings") or []) for item in items),
            "normal_rows": len([item for item in items if item.get("judgment_status") == "normal"]),
            "judgment_warning_rows": len([item for item in items if item.get("judgment_status") == "warning"]),
            "abnormal_rows": len([item for item in items if item.get("judgment_status") == "abnormal"]),
            "unconfigured_rows": len([item for item in items if item.get("judgment_status") == "unconfigured"]),
        }
        return ServiceResult(
            True,
            {
                "token": token,
                "summary": summary,
                "rows": import_preview_rows(machine_code, sheet_code, items[:20]),
                "can_confirm": bool(importable_rows),
            },
        )
    except Exception as exc:
        return ServiceResult(False, error=str(exc))


def confirm_single_project_import(machine_code: str, sheet_code: str, token: str) -> ServiceResult:
    try:
        machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    except KeyError:
        return ServiceResult(False, error="Invalid import target")
    preview = BATCH_IMPORT_PREVIEWS.get(token)
    if not preview or preview.get("machine_code") != machine_code or preview.get("sheet_code") != sheet_code:
        return ServiceResult(False, error="Import preview expired")
    written = 0
    skipped_duplicates = 0
    skipped_errors = len([item for item in preview["items"] if item["status"] == "error"])
    try:
        columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
        for row in preview["importable_rows"]:
            row = clean_importable_payload(row, columns)
            if existing_single_project_duplicate(machine_code, sheet_code, row):
                skipped_duplicates += 1
                continue
            create_import_record(machine_code, sheet_code, row, columns, commit=False)
            written += 1
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    BATCH_IMPORT_PREVIEWS.pop(token, None)
    return ServiceResult(
        True,
        {
            "written": written,
            "skipped_duplicates": skipped_duplicates + len([item for item in preview["items"] if item["status"] == "duplicate"]),
            "skipped_errors": skipped_errors,
            "total_rows": len(preview["items"]),
        },
    )


def import_preview_columns(machine_code: str, sheet_code: str) -> list[dict]:
    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    base = [col for col in columns if col.get("key") in {"date", "recipe"}]
    candidates = [
        col
        for col in columns
        if col.get("key") not in {"date", "record_date", "recipe", "remark"}
        and import_field_editable(col)
    ][:4]
    calculated = [
        {**col, "label": f"{col.get('label') or col.get('key')}（自动计算）"}
        for col in columns
        if col.get("key") not in {"date", "record_date", "recipe", "remark"}
        and (col.get("type") == "calculated" or col.get("source") == "calculated")
    ][:2]
    remark = [col for col in columns if col.get("key") == "remark"]
    return (base + candidates + calculated + remark)[:8]


def import_preview_rows(machine_code: str, sheet_code: str, items: list[dict]) -> list[dict]:
    display_columns = import_preview_columns(machine_code, sheet_code)
    rows = []
    for item in items:
        row = item["row"]
        rows.append(
            {
                "source_row": item["source_row"],
                "values": [row.get(col["key"], "") for col in display_columns],
                "status": item["status"],
                "status_label": {"importable": "可导入", "duplicate": "重复", "error": "错误"}.get(item["status"], item["status"]),
                "judgment_status": item.get("judgment_status", "normal"),
                "judgment_status_label": {
                    "normal": "正常",
                    "warning": "预警",
                    "abnormal": "异常",
                    "unconfigured": "未配置",
                }.get(item.get("judgment_status", "normal"), item.get("judgment_status", "normal")),
                "judgment_messages": item.get("judgment_messages") or [],
                "message": item["message"],
            }
        )
    return rows


def missing_import_required_headers(machine_code: str, sheet_code: str, raw_rows: list[dict], columns: list[dict]) -> list[str]:
    if not raw_rows:
        return ["Date"]
    headers = {str(key).strip().lower() for key in raw_rows[0].keys()}
    aliases = import_header_labels(machine_code, sheet_code, columns)
    missing = []
    required_keys = ["date", *[col["key"] for col in columns if import_field_required(col)]]
    for key in dict.fromkeys(required_keys):
        labels = {label.lower() for label, mapped in aliases.items() if mapped == key}
        if not headers.intersection(labels):
            missing.append(next((col.get("label") for col in columns if col.get("key") == key), "Date" if key == "date" else key))
    return missing


def normalize_single_project_import_row(machine_code: str, sheet_code: str, raw_row: dict, columns: list[dict]) -> tuple[dict, list[str]]:
    labels = import_header_labels(machine_code, sheet_code, columns)
    columns_by_key = {col["key"]: col for col in columns}
    normalized = {}
    warnings = []
    for key, value in raw_row.items():
        header = str(key).strip()
        if not header:
            continue
        mapped = labels.get(header.lower())
        if not mapped:
            if clean_text(value):
                warnings.append(f"未知列已忽略: {header}")
            continue
        col = columns_by_key.get(mapped)
        if col and import_field_ignored(col):
            if clean_text(value):
                warnings.append(f"非导入字段已忽略: {header}")
            continue
        if mapped == "recipe" and header.lower() == "recipe / 型号":
            normalized[mapped] = value
        else:
            normalized[mapped] = value
    return normalized, warnings


def validate_single_project_import_row(machine_code: str, sheet_code: str, row: dict, columns: list[dict]) -> list[str]:
    errors = []
    try:
        if not clean_text(row.get("date") or row.get("record_date")):
            errors.append("Date is required")
        else:
            parsed = parse_date(row.get("date") or row.get("record_date"))
            row["date"] = parsed.isoformat() if parsed else ""
        for col in columns:
            key = col["key"]
            if import_field_ignored(col):
                row.pop(key, None)
                continue
            value = row.get(key)
            if import_field_required(col) and not clean_text(value):
                errors.append(f"{col.get('label', key)} is required")
            if clean_text(value) and col.get("type") in {"number", "percentage"}:
                parse_number(value, key)
    except ValueError as exc:
        errors.append(str(exc))
    return errors


def import_header_labels(machine_code: str, sheet_code: str, columns: list[dict]) -> dict[str, str]:
    labels = {}
    for col in columns:
        key = col["key"]
        labels[str(key).strip().lower()] = key
        labels[str(col.get("label", key)).strip().lower()] = key
    labels.update(import_aliases(machine_code, sheet_code))
    labels.update(
        {
            "date": "date",
            "日期": "date",
            "record_date": "date",
            "recipe / 型号": "recipe",
            "recipe": "recipe",
            "型号": "recipe",
            "remark": "remark",
            "备注": "remark",
        }
    )
    return {str(key).lower(): value for key, value in labels.items()}


def import_field_required(col: dict) -> bool:
    key = col.get("key")
    if key in {"date", "record_date", "remark"} or col.get("type") == "calculated":
        return False
    if col.get("source") == "calculated" or col.get("importable") is False:
        return False
    return bool(col.get("required", col.get("unique") or (col.get("system") and key != "remark")))


def import_field_ignored(col: dict) -> bool:
    return bool(col.get("type") == "calculated" or col.get("source") == "calculated" or col.get("importable") is False)


def import_field_editable(col: dict) -> bool:
    key = col.get("key")
    if key in {"date", "record_date", "recipe", "remark"}:
        return False
    if import_field_ignored(col):
        return False
    if col.get("system") and not col.get("importable"):
        return False
    return bool(col.get("importable", True))


def clean_importable_payload(row: dict, columns: list[dict]) -> dict:
    allowed = {"date", "record_date", "recipe", "remark"}
    allowed.update(col["key"] for col in columns if import_field_editable(col))
    return {key: value for key, value in row.items() if key in allowed}


def import_empty_row(row: dict) -> bool:
    return not any(clean_text(value) for value in row.values())


def import_instruction_row(row: dict) -> bool:
    values = [clean_text(value) for value in row.values() if clean_text(value)]
    return bool(values) and values[0].startswith("填写数据后再批量导入")


def single_project_duplicate_key(machine_code: str, sheet_code: str, row: dict) -> tuple:
    parsed_date = parse_date(row.get("date") or row.get("record_date"))
    recipe = clean_text(row.get("recipe"))
    if recipe:
        return (machine_code, sheet_code, parsed_date.isoformat() if parsed_date else "", recipe)
    return (machine_code, sheet_code, parsed_date.isoformat() if parsed_date else "")


def existing_single_project_duplicate(machine_code: str, sheet_code: str, row: dict) -> BaselineRecord | None:
    parsed_date = parse_date(row.get("date") or row.get("record_date"))
    query = BaselineRecord.query.filter_by(machine_code=machine_code, sheet_code=sheet_code, record_date=parsed_date)
    recipe = clean_text(row.get("recipe"))
    if recipe:
        query = query.filter_by(recipe=recipe)
    return query.order_by(BaselineRecord.id.asc()).first()


def normalize_import_row(machine_code: str, sheet_code: str, row: dict) -> dict:
    labels = {}
    for col in all_columns(machine_code, sheet_code):
        labels[col["label"].strip().lower()] = col["key"]
        labels[col["key"].strip().lower()] = col["key"]
    labels.update(import_aliases(machine_code, sheet_code))
    if machine_code in {"dwl66-1", "dwl66-2"} and sheet_code == "cd":
        for old_key, new_key in {
            "tl": "tl3",
            "t": "t3",
            "tr": "tr3",
            "l": "l3",
            "c": "c3",
            "r": "r3",
            "bl": "bl3",
            "b": "b3",
            "br": "br3",
            "tl3": "tl",
            "t3": "t",
            "tr3": "tr",
            "l3": "l",
            "c3": "c",
            "r3": "r",
            "bl3": "bl",
            "b3": "b",
            "br3": "br",
        }.items():
            if new_key in {col["key"] for col in all_columns(machine_code, sheet_code)}:
                labels.setdefault(old_key, new_key)
    normalized = {}
    for key, value in row.items():
        mapped = labels.get(str(key).strip().lower())
        if mapped:
            normalized[mapped] = value
    return normalized


def import_aliases(machine_code: str, sheet_code: str) -> dict[str, str]:
    common = {
        "日期": "date",
        "备注": "remark",
        "remark": "remark",
        "type": "model" if machine_code == "offline-inline" else "type",
    }
    aliases = dict(common)
    if machine_code == "particle-size":
        aliases.update(
            {
                "设备": "equipment",
                "equipment": "equipment",
                "新增颗粒(<10um)": "particle_lt_10um",
                "new particles (<10um)": "particle_lt_10um",
                "particle_lt_10um": "particle_lt_10um",
                "新增颗粒(>10um)": "particle_gt_10um",
                "new particles (>10um)": "particle_gt_10um",
                "particle_gt_10um": "particle_gt_10um",
            }
        )
    if machine_code in {"ma8", "la200"}:
        aliases.update({"uv_type": "uv_type", "uv type": "uv_type"})
    if machine_code == "ellipsometer":
        aliases.update(
            {
                "data_type": "data_type",
                "data type": "data_type",
                "std thickness": "data_type",
                "std_thickness": "data_type",
            }
        )
    if machine_code == "offline-inline":
        aliases.update({"machine": "machine", "机台": "machine", "型号": "model"})
    if machine_code == "mla150" and sheet_code == "cd":
        aliases.update(
            {
                "design": "target",
                "target": "target",
                "cd": "target",
                "recipe": "target",
            }
        )
    return {key.lower(): value for key, value in aliases.items()}


def parse_import_file(filename: str, content: bytes) -> list[dict]:
    lower = filename.lower()
    if lower.endswith(".csv"):
        text = content.decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))
    if lower.endswith(".xlsx"):
        return read_xlsx(content)
    raise ValueError("Only CSV and Excel files are supported")


def export_xlsx(machine_code: str, sheet_code: str, filters: dict | None = None) -> bytes:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    data = build_page_data(machine_code, sheet_code, filters)
    columns = [col for col in data["table_columns"] if col.get("export", True)]
    rows = data["rows"]
    table = [[col["label"] for col in columns]]
    for row in rows:
        table.append([row.get(col["key"], "") for col in columns])
    return write_xlsx(table)


def delete_column(machine_code: str, sheet_code: str, field_key: str) -> ServiceResult:
    field_key = clean_text(field_key)
    columns_config = get_page_config(machine_code, sheet_code, "columns")
    columns = all_columns(machine_code, sheet_code, columns_config)
    target = next((col for col in columns if col["key"] == field_key), None)
    if not target:
        return ServiceResult(False, error="Column not found")

    for col in columns:
        if col.get("type") == "calculated" and col.get("key") != field_key:
            dependencies = formula_dependencies(col.get("formula") or "")
            if field_key in dependencies:
                return ServiceResult(False, error="Cannot delete column: calculated column formula still references this field")

    deleted = set(columns_config.get("deleted_columns") or [])
    deleted.add(field_key)
    next_columns = [col for col in columns if col["key"] != field_key]
    for index, col in enumerate(next_columns, start=1):
        col["order"] = index
    save_page_config(
        machine_code,
        sheet_code,
        "columns",
        {"columns": next_columns, "deleted_columns": sorted(deleted)},
    )

    records = BaselineRecord.query.filter_by(machine_code=machine_code, sheet_code=sheet_code).all()
    for record in records:
        if field_key in {"date", "record_date"}:
            record.record_date = None
        elif field_key == "recipe":
            record.recipe = None
        elif field_key == "remark":
            record.remark = None
        data = json.loads(record.data_json or "{}")
        if field_key in data:
            data.pop(field_key, None)
            record.data_json = json.dumps(data, ensure_ascii=False)
    db.session.commit()
    return ServiceResult(True, {"field_key": field_key, "display_name": target.get("label", field_key)})


def delete_records(machine_code: str, sheet_code: str, record_ids: list[Any]) -> ServiceResult:
    ids = []
    for value in record_ids:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            ids.append(parsed)
    ids = sorted(set(ids))
    if not ids:
        return ServiceResult(False, error="No records selected")

    deleted = (
        BaselineRecord.query.filter(
            BaselineRecord.machine_code == machine_code,
            BaselineRecord.sheet_code == sheet_code,
            BaselineRecord.id.in_(ids),
        ).delete(synchronize_session=False)
    )
    db.session.commit()
    return ServiceResult(True, {"deleted": deleted})


def update_record_by_id(machine_code: str, sheet_code: str, record_id: Any, payload: dict) -> ServiceResult:
    machine_code, sheet_code = normalize_page(machine_code, sheet_code)
    try:
        parsed_id = int(record_id)
    except (TypeError, ValueError):
        return ServiceResult(False, error="Invalid record id")
    record = BaselineRecord.query.filter_by(
        id=parsed_id,
        machine_code=machine_code,
        sheet_code=sheet_code,
    ).first()
    if not record:
        return ServiceResult(False, error="Record not found")
    try:
        update_record(record, machine_code, sheet_code, payload)
    except ValueError as exc:
        return ServiceResult(False, error=str(exc))
    db.session.commit()
    return ServiceResult(True, {"id": record.id})


def formula_dependencies(formula: str) -> set[str]:
    try:
        tree = ast.parse(normalize_formula_functions(formula), mode="eval")
    except SyntaxError:
        return set()
    called_functions = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    return {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and node.id.upper() not in FORMULA_FUNCTIONS and node.id not in called_functions
    }


def write_xlsx(table: list[list[Any]]) -> bytes:
    def esc(value: Any) -> str:
        return (
            str(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    rows_xml = []
    for r_idx, row in enumerate(table, start=1):
        cells = []
        for c_idx, value in enumerate(row, start=1):
            ref = f"{column_letter(c_idx)}{r_idx}"
            if isinstance(value, (int, float)) and math.isfinite(float(value)):
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{esc(value)}</t></is></c>')
        rows_xml.append(f"<row r=\"{r_idx}\">{''.join(cells)}</row>")
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(rows_xml)}</sheetData></worksheet>"
    )
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("xl/workbook.xml", WORKBOOK_XML)
        zf.writestr("xl/_rels/workbook.xml.rels", WORKBOOK_RELS_XML)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return output.getvalue()


def read_xlsx(content: bytes) -> list[dict]:
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))
        sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
    matrix = []
    for row in sheet.findall(".//m:row", ns):
        values_by_index = {}
        for cell in row.findall("m:c", ns):
            cell_ref = cell.attrib.get("r", "")
            column_index = column_ref_to_index(cell_ref) if cell_ref else len(values_by_index)
            cell_type = cell.attrib.get("t")
            if cell_type == "inlineStr":
                value = "".join(t.text or "" for t in cell.findall(".//m:t", ns))
            elif cell_type == "s":
                idx = int(cell.findtext("m:v", default="0", namespaces=ns))
                value = shared[idx] if idx < len(shared) else ""
            else:
                value = cell.findtext("m:v", default="", namespaces=ns)
            values_by_index[column_index] = value
        max_index = max(values_by_index.keys(), default=-1)
        values = [values_by_index.get(index, "") for index in range(max_index + 1)]
        matrix.append(values)
    if not matrix:
        return []
    headers = [str(value) for value in matrix[0]]
    return [dict(zip(headers, row)) for row in matrix[1:]]


def column_ref_to_index(cell_ref: str) -> int:
    letters = re.match(r"([A-Z]+)", cell_ref.upper())
    if not letters:
        return 0
    index = 0
    for char in letters.group(1):
        index = index * 26 + (ord(char) - 64)
    return index - 1


def column_letter(index: int) -> str:
    letters = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

WORKBOOK_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="Baseline" sheetId="1" r:id="rId1"/></sheets></workbook>"""

WORKBOOK_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>"""


def validate_column_config(machine_code: str, sheet_code: str, config: dict) -> ServiceResult:
    columns = config.get("columns")
    if not isinstance(columns, list):
        return ServiceResult(False, error="Column config must include columns")
    deleted_columns = config.get("deleted_columns") or []
    columns = normalize_column_order(columns)
    allowed_types = {"date", "text", "number", "percentage", "select", "calculated"}
    allowed_sources = {"manual", "system", "calculated"}
    seen_keys = set()
    for index, col in enumerate(columns, start=1):
        col["order"] = index
        col["label"] = clean_text(col.get("label"))
        col["type"] = clean_text(col.get("type") or "text")
        col["unit"] = clean_text(col.get("unit"))
        col["visible"] = bool(col.get("visible", True))
        col["export"] = bool(col.get("export", True))
        col["required"] = bool(col.get("required", False))
        col["importable"] = bool(col.get("importable", True))
        col["system"] = bool(col.get("system", False))
        col["source"] = clean_text(col.get("source") or ("calculated" if col["type"] == "calculated" else "system" if col["system"] else "manual"))
        key = col.get("key", "")
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
            return ServiceResult(False, error="Column key is invalid")
        if not col["label"]:
            return ServiceResult(False, error="Column label is required")
        if col["type"] not in allowed_types:
            return ServiceResult(False, error="Column type is invalid")
        if col["source"] not in allowed_sources:
            return ServiceResult(False, error="Column source is invalid")
        if key in seen_keys:
            return ServiceResult(False, error="Column key must be unique")
        if key in deleted_columns:
            return ServiceResult(False, error="Column key was already deleted")
        seen_keys.add(key)
        if col["type"] == "calculated" or col["source"] == "calculated":
            col["type"] = "calculated"
            col["source"] = "calculated"
            col["importable"] = False
            col["formula"] = normalize_formula_functions(col.get("formula", ""))
            if col["formula"]:
                try:
                    safe_formula_eval(col.get("formula", ""), {c["key"]: 1 for c in all_columns(machine_code, sheet_code)})
                except Exception as exc:
                    return ServiceResult(False, error=f"Invalid formula: {exc}")
    return ServiceResult(True, {"columns": columns, "deleted_columns": deleted_columns})


def validate_calculation_config(machine_code: str, sheet_code: str, config: dict) -> ServiceResult:
    rules = config.get("rules")
    if not isinstance(rules, list):
        return ServiceResult(False, error="Calculation config must include rules")
    allowed_triggers = {"before_submit", "before_import", "manual"}
    allowed_statuses = {"active", "draft", "disabled"}
    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    field_keys = {col["key"] for col in columns}
    field_labels = {str(col.get("label") or "").strip(): col["key"] for col in columns if col.get("label")}
    seen_ids = set()
    cleaned = []
    for rule in rules:
        rule_id = clean_text(rule.get("id"))
        name = clean_text(rule.get("name"))
        output_field = clean_text(rule.get("output_field")).lower()
        formula = normalize_formula_functions(clean_text(rule.get("formula")))
        trigger = clean_text(rule.get("trigger") or "before_submit")
        status = clean_text(rule.get("status") or "draft")
        template_key = clean_text(rule.get("template_key") or f"{machine_code}/{sheet_code}")
        if not rule_id:
            return ServiceResult(False, error="Calculation rule id is required")
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", rule_id):
            return ServiceResult(False, error="Calculation rule id is invalid")
        if rule_id in seen_ids:
            return ServiceResult(False, error="Calculation rule id must be unique")
        seen_ids.add(rule_id)
        if not name:
            return ServiceResult(False, error="Calculation rule name is required")
        if not output_field:
            return ServiceResult(False, error="Calculation output field is required")
        if output_field not in field_keys:
            return ServiceResult(False, error=f"Unknown output field: {output_field}")
        if not formula:
            return ServiceResult(False, error="Calculation formula is required")
        if trigger not in allowed_triggers:
            return ServiceResult(False, error="Calculation trigger is invalid")
        if status not in allowed_statuses:
            return ServiceResult(False, error="Calculation status is invalid")
        safety = validate_formula_syntax(formula)
        if not safety.ok:
            return safety
        dependencies = formula_dependencies(formula)
        unknown = sorted(dep for dep in dependencies if dep not in field_keys and dep not in field_labels)
        if unknown:
            return ServiceResult(False, error=f"Unknown formula field: {', '.join(unknown)}")
        cleaned.append(
            {
                "id": rule_id,
                "name": name,
                "template_key": template_key,
                "output_field": output_field,
                "formula": formula,
                "trigger": trigger,
                "status": status,
            }
        )
    return ServiceResult(True, {"rules": cleaned})


def validate_trend_display_config(machine_code: str, sheet_code: str, config: dict) -> ServiceResult:
    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    field_keys = {col["key"] for col in columns}
    metric_keys = numeric_column_keys(columns)
    default_config_data = default_trend_display_config(machine_code, sheet_code)

    default_metric = clean_text(config.get("default_metric") or default_config_data.get("default_metric"))
    selectable_metrics = config.get("selectable_metrics")
    if isinstance(selectable_metrics, str):
        selectable_metrics = [item.strip() for item in selectable_metrics.split(",") if item.strip()]
    if not isinstance(selectable_metrics, list):
        selectable_metrics = default_config_data.get("selectable_metrics") or []
    selectable_metrics = [clean_text(item) for item in selectable_metrics if clean_text(item)]
    selectable_metrics = list(dict.fromkeys(selectable_metrics))

    if default_metric and default_metric not in metric_keys:
        return ServiceResult(False, error=f"Unknown default metric: {default_metric}")
    invalid_metrics = sorted(key for key in selectable_metrics if key not in metric_keys)
    if invalid_metrics:
        return ServiceResult(False, error=f"Unknown selectable metric: {', '.join(invalid_metrics)}")
    if default_metric and default_metric not in selectable_metrics:
        selectable_metrics.insert(0, default_metric)

    x_axis_field = clean_text(config.get("x_axis_field") or default_config_data.get("x_axis_field"))
    group_field = clean_text(config.get("group_field") or "")
    if x_axis_field and x_axis_field not in field_keys:
        return ServiceResult(False, error=f"Unknown x-axis field: {x_axis_field}")
    allowed_group_fields = field_keys | {"recipe"}
    if group_field and group_field not in allowed_group_fields:
        return ServiceResult(False, error=f"Unknown group field: {group_field}")

    history_columns = config.get("history_table_columns")
    if isinstance(history_columns, str):
        history_columns = [item.strip() for item in history_columns.split(",") if item.strip()]
    if not isinstance(history_columns, list):
        history_columns = default_config_data.get("history_table_columns") or []
    history_columns = [clean_text(item) for item in history_columns if clean_text(item)]
    history_columns = list(dict.fromkeys(history_columns))
    invalid_columns = sorted(key for key in history_columns if key not in field_keys)
    if invalid_columns:
        return ServiceResult(False, error=f"Unknown history table column: {', '.join(invalid_columns)}")

    return ServiceResult(
        True,
        {
            "default_metric": default_metric,
            "selectable_metrics": selectable_metrics,
            "x_axis_field": x_axis_field,
            "group_field": group_field,
            "show_spec_lines": bool(config.get("show_spec_lines", True)),
            "show_abnormal_points": bool(config.get("show_abnormal_points", True)),
            "show_remark_filter": bool(config.get("show_remark_filter", True)),
            "history_table_columns": history_columns,
        },
    )


ALLOWED_BASELINE_STATUSES = {"normal", "pending", "warning", "abnormal", "unconfigured"}
ALLOWED_JUDGMENT_OPERATORS = {"<", "<=", ">", ">=", "==", "!=", "between", "outside"}
BASELINE_STATUS_PRIORITY = {
    "normal": 0,
    "pending": 1,
    "warning": 2,
    "abnormal": 3,
    "unconfigured": 4,
}


def highest_status(statuses: list[str]) -> str:
    valid = [status for status in statuses if status in BASELINE_STATUS_PRIORITY]
    if not valid:
        return "normal"
    return max(valid, key=lambda status: BASELINE_STATUS_PRIORITY[status])


def coerce_status(status: Any, fallback: str = "normal") -> str:
    text = clean_text(status)
    return text if text in BASELINE_STATUS_PRIORITY else fallback


def payload_number(row_or_payload: dict, field: str) -> tuple[float | None, str | None]:
    value = row_or_payload.get(field)
    if clean_text(value) == "":
        return None, f"Missing value for field: {field}"
    try:
        return parse_number(value, field), None
    except ValueError as exc:
        return None, str(exc)


def judgment_rule_matches(value: float, rule: dict) -> bool:
    operator = rule.get("operator")
    if operator == "<":
        return value < float(rule["value"])
    if operator == "<=":
        return value <= float(rule["value"])
    if operator == ">":
        return value > float(rule["value"])
    if operator == ">=":
        return value >= float(rule["value"])
    if operator == "==":
        return value == float(rule["value"])
    if operator == "!=":
        return value != float(rule["value"])
    if operator == "between":
        return float(rule["lower"]) <= value <= float(rule["upper"])
    if operator == "outside":
        return value < float(rule["lower"]) or value > float(rule["upper"])
    return False


def evaluate_record_status(machine_code: str, sheet_code: str, row_or_payload: dict) -> dict:
    config = get_judgment_rules_config(machine_code, sheet_code)
    validation = validate_judgment_rules_config(machine_code, sheet_code, config)
    if not validation.ok:
        return {
            "status": "unconfigured",
            "messages": [validation.error or "Judgment rules are invalid"],
            "matched_rules": [],
        }
    rules = [rule for rule in validation.data.get("rules", []) if rule.get("enabled")]
    if not rules:
        return {"status": "normal", "messages": [], "matched_rules": []}

    messages = []
    matched_rules = []
    statuses = ["normal"]
    for rule in rules:
        field = rule.get("field")
        value, error = payload_number(row_or_payload, field)
        if error:
            messages.append(error)
            statuses.append("unconfigured")
            continue
        try:
            matched = judgment_rule_matches(value, rule)
        except (TypeError, ValueError) as exc:
            messages.append(f"Invalid judgment rule {rule.get('id')}: {exc}")
            statuses.append("unconfigured")
            continue
        if matched:
            level = coerce_status(rule.get("level"), "warning")
            statuses.append(level)
            matched_rules.append(
                {
                    "id": rule.get("id"),
                    "name": rule.get("name"),
                    "field": field,
                    "level": level,
                    "message": rule.get("message") or rule.get("name") or rule.get("id"),
                }
            )
            if rule.get("message"):
                messages.append(rule["message"])
    return {
        "status": highest_status(statuses),
        "messages": messages,
        "matched_rules": matched_rules,
    }


def latest_date_to_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    parsed = parse_date(value)
    return datetime.combine(parsed, datetime.min.time()) if parsed else None


def add_months(value: datetime, months: int) -> datetime:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    month_lengths = [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    day = min(value.day, month_lengths[month - 1])
    return value.replace(year=year, month=month, day=day)


def evaluate_recording_cycle_status(machine_code: str, sheet_code: str, latest_record_date: Any) -> dict:
    config = get_recording_cycle_config(machine_code, sheet_code)
    validation = validate_recording_cycle_config(machine_code, sheet_code, config)
    if not validation.ok:
        return {"status": "unconfigured", "messages": [validation.error or "Recording cycle is invalid"]}
    config = validation.data
    if not config.get("enabled"):
        return {"status": "normal", "messages": []}
    cycle = config.get("cycle") or {}
    cycle_type = cycle.get("type")
    if cycle_type == "manual":
        return {"status": "normal", "messages": []}
    latest_dt = latest_date_to_datetime(latest_record_date)
    if not latest_dt:
        return {"status": coerce_status(config.get("status_when_overdue"), "pending"), "messages": ["No baseline record found"]}
    interval = float(cycle.get("interval") or 1)
    grace_days = float(cycle.get("grace_days") or 0)
    now = datetime.now()
    if cycle_type == "daily":
        due_at = latest_dt + timedelta(days=interval + grace_days)
    elif cycle_type == "weekly":
        due_at = latest_dt + timedelta(days=interval * 7 + grace_days)
    elif cycle_type == "monthly":
        due_at = add_months(latest_dt, int(interval)) + timedelta(days=grace_days)
    elif cycle_type == "hours":
        due_at = latest_dt + timedelta(hours=interval, days=grace_days)
    else:
        return {"status": "unconfigured", "messages": [f"Unsupported recording cycle type: {cycle_type}"]}
    if now > due_at:
        return {
            "status": coerce_status(config.get("status_when_overdue"), "pending"),
            "messages": [f"Recording cycle overdue since {due_at.strftime('%Y-%m-%d %H:%M:%S')}"],
        }
    return {"status": "normal", "messages": []}


def field_template_status(machine_code: str, sheet_code: str) -> dict:
    try:
        columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    except Exception as exc:
        return {"status": "unconfigured", "messages": [f"Field template invalid: {exc}"]}
    if not columns:
        return {"status": "unconfigured", "messages": ["Field template is empty"]}
    return {"status": "normal", "messages": []}


def evaluate_project_status(machine_code: str, sheet_code: str) -> dict:
    template = field_template_status(machine_code, sheet_code)
    rows = list_rows(machine_code, sheet_code)
    latest = rows[0] if rows else {}
    latest_date = latest.get("date") if latest else ""
    cycle = evaluate_recording_cycle_status(machine_code, sheet_code, latest_date)
    record = evaluate_record_status(machine_code, sheet_code, latest) if latest else {
        "status": "normal",
        "messages": [],
        "matched_rules": [],
    }
    statuses = [template["status"], cycle["status"], record["status"]]
    return {
        "status": highest_status(statuses),
        "messages": [*template.get("messages", []), *cycle.get("messages", []), *record.get("messages", [])],
        "latest_record_date": latest_date or "",
        "matched_rules": record.get("matched_rules", []),
    }


def validate_judgment_rules_config(machine_code: str, sheet_code: str, config: dict) -> ServiceResult:
    rules = config.get("rules")
    if not isinstance(rules, list):
        return ServiceResult(False, error="Judgment config must include rules")
    default_status = clean_text(config.get("default_status") or "normal")
    if default_status not in ALLOWED_BASELINE_STATUSES:
        return ServiceResult(False, error="Default status is invalid")
    columns = all_columns(machine_code, sheet_code, get_page_config(machine_code, sheet_code, "columns"))
    field_keys = {col["key"] for col in columns}
    seen_ids = set()
    cleaned = []
    for rule in rules:
        rule_id = clean_text(rule.get("id"))
        name = clean_text(rule.get("name"))
        field = clean_text(rule.get("field"))
        operator = clean_text(rule.get("operator"))
        level = clean_text(rule.get("level") or "warning")
        message = clean_text(rule.get("message"))
        enabled = bool(rule.get("enabled", True))
        if not rule_id:
            return ServiceResult(False, error="Judgment rule id is required")
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", rule_id):
            return ServiceResult(False, error="Judgment rule id is invalid")
        if rule_id in seen_ids:
            return ServiceResult(False, error="Judgment rule id must be unique")
        seen_ids.add(rule_id)
        if not name:
            return ServiceResult(False, error="Judgment rule name is required")
        if not field:
            return ServiceResult(False, error="Judgment rule field is required")
        if field not in field_keys:
            return ServiceResult(False, error=f"Unknown judgment field: {field}")
        if operator not in ALLOWED_JUDGMENT_OPERATORS:
            return ServiceResult(False, error="Judgment operator is invalid")
        if level not in ALLOWED_BASELINE_STATUSES:
            return ServiceResult(False, error="Judgment level is invalid")
        value = rule.get("value")
        lower = rule.get("lower")
        upper = rule.get("upper")
        if operator in {"<", "<=", ">", ">=", "==", "!="}:
            if clean_text(value) == "":
                return ServiceResult(False, error="Judgment rule value is required")
            value = parse_number(value, "value")
            lower = None
            upper = None
        else:
            if clean_text(lower) == "" or clean_text(upper) == "":
                return ServiceResult(False, error="Judgment rule lower and upper are required")
            lower = parse_number(lower, "lower")
            upper = parse_number(upper, "upper")
            if lower > upper:
                return ServiceResult(False, error="Judgment rule lower cannot exceed upper")
            value = None
        cleaned.append(
            {
                "id": rule_id,
                "name": name,
                "field": field,
                "operator": operator,
                "value": value,
                "lower": lower,
                "upper": upper,
                "level": level,
                "message": message,
                "enabled": enabled,
            }
        )
    return ServiceResult(True, {"rules": cleaned, "default_status": default_status})


def validate_recording_cycle_config(machine_code: str, sheet_code: str, config: dict) -> ServiceResult:
    cycle = config.get("cycle") or {}
    if not isinstance(cycle, dict):
        return ServiceResult(False, error="Recording cycle config must include cycle")
    allowed_types = {"daily", "weekly", "monthly", "hours", "manual"}
    cycle_type = clean_text(cycle.get("type") or "daily")
    if cycle_type not in allowed_types:
        return ServiceResult(False, error="Recording cycle type is invalid")
    try:
        interval = float(cycle.get("interval", 1))
        grace_days = float(cycle.get("grace_days", 0))
    except (TypeError, ValueError):
        return ServiceResult(False, error="Recording cycle interval and grace days must be numeric")
    if interval <= 0:
        return ServiceResult(False, error="Recording cycle interval must be positive")
    if grace_days < 0:
        return ServiceResult(False, error="Recording cycle grace days cannot be negative")
    timezone = clean_text(cycle.get("timezone") or "Asia/Shanghai")
    status_when_overdue = clean_text(config.get("status_when_overdue") or "pending")
    if status_when_overdue not in ALLOWED_BASELINE_STATUSES:
        return ServiceResult(False, error="Recording cycle overdue status is invalid")
    return ServiceResult(
        True,
        {
            "cycle": {
                "type": cycle_type,
                "interval": interval,
                "grace_days": grace_days,
                "timezone": timezone,
            },
            "status_when_overdue": status_when_overdue,
            "enabled": bool(config.get("enabled", True)),
        },
    )


def validate_formula_syntax(formula: str) -> ServiceResult:
    try:
        tree = ast.parse(normalize_formula_functions(formula), mode="eval")
    except SyntaxError:
        return ServiceResult(False, error="Formula syntax is invalid")
    allowed_nodes = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Call,
        ast.Name,
        ast.Load,
        ast.Constant,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.UAdd,
        ast.USub,
    )
    for node in ast.walk(tree):
        if not isinstance(node, allowed_nodes):
            return ServiceResult(False, error="Formula contains unsupported syntax")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id.upper() not in FORMULA_FUNCTIONS:
                return ServiceResult(False, error="Formula contains unsupported function")
            if node.keywords:
                return ServiceResult(False, error="Formula contains unsupported syntax")
    return ServiceResult(True)


def normalize_column_order(columns: list[dict]) -> list[dict]:
    return [
        {**col, "order": index}
        for index, col in enumerate(
            sorted(columns, key=lambda col: (int(col.get("order") or 999), columns.index(col))),
            start=1,
        )
    ]


def validate_chart_config(machine_code: str, sheet_code: str, config: dict) -> ServiceResult:
    charts = config.get("charts")
    if not isinstance(charts, list):
        return ServiceResult(False, error="Chart config must include charts")
    column_keys = {col["key"] for col in all_columns(machine_code, sheet_code)}
    numeric_keys = numeric_column_keys(all_columns(machine_code, sheet_code))
    seen_ids = set()
    for index, chart in enumerate(charts, start=1):
        chart.setdefault("order", index)
        chart.setdefault("enabled", True)
        chart_id = chart.get("id") or f"chart-{index}"
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", chart_id):
            return ServiceResult(False, error="Chart id is invalid")
        if chart_id in seen_ids:
            return ServiceResult(False, error="Chart id must be unique")
        seen_ids.add(chart_id)
        chart["id"] = chart_id
        if chart.get("x_field") not in column_keys:
            return ServiceResult(False, error="Invalid chart X field")
        if chart.get("y_field") not in numeric_keys:
            return ServiceResult(False, error="Invalid chart Y field")
        if chart.get("filter_field") and chart.get("filter_field") not in column_keys:
            return ServiceResult(False, error="Invalid chart filter field")
        for key in ["y_min", "y_max", "y_step", "warning_min", "warning_target", "warning_max"]:
            if chart.get(key) not in (None, ""):
                parse_number(chart[key], key)
        if chart.get("format") not in {"integer", "decimal", "percentage"}:
            return ServiceResult(False, error="Invalid chart number format")
        decimals = chart.get("decimals", 2)
        try:
            decimals = int(decimals)
        except (TypeError, ValueError):
            return ServiceResult(False, error="Chart decimals must be an integer")
        if decimals < 0 or decimals > 8:
            return ServiceResult(False, error="Chart decimals must be between 0 and 8")
        chart["decimals"] = decimals
    layout = str(config.get("layout", "2"))
    if layout not in {"1", "2"}:
        return ServiceResult(False, error="Invalid chart layout")
    return ServiceResult(True, {"layout": layout, "charts": sorted(charts, key=lambda item: int(item.get("order") or 999))})


def validate_tab_config(machine_code: str, sheet_code: str, config: dict) -> ServiceResult:
    tabs = config.get("tabs")
    if not isinstance(tabs, list):
        return ServiceResult(False, error="Tab config must include tabs")
    column_keys = {col["key"] for col in all_columns(machine_code, sheet_code)}
    chart_ids = {chart["id"] for chart in default_chart_configs(machine_code, sheet_code)}
    saved_chart_config = get_page_config(machine_code, sheet_code, "charts")
    chart_ids.update(str(chart.get("id")) for chart in saved_chart_config.get("charts", []) if chart.get("id"))
    seen_ids = set()
    normalized = []
    for index, tab in enumerate(tabs, start=1):
        tab_id = clean_text(tab.get("id")) or f"tab_{index}"
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", tab_id):
            return ServiceResult(False, error="Invalid tab id")
        if tab_id in seen_ids:
            return ServiceResult(False, error="Duplicate tab id")
        seen_ids.add(tab_id)
        label = clean_text(tab.get("label")) or f"Tab {index}"
        columns = [key for key in (tab.get("columns") or []) if key in column_keys]
        charts = [str(chart_id) for chart_id in (tab.get("charts") or []) if str(chart_id) in chart_ids]
        filter_field = clean_text(tab.get("filter_field"))
        if filter_field and filter_field not in column_keys:
            return ServiceResult(False, error="Invalid tab filter field")
        normalized.append(
            {
                "id": tab_id,
                "label": label,
                "columns": columns,
                "charts": charts,
                "filter_field": filter_field,
                "filter_value": clean_text(tab.get("filter_value")),
                "order": parse_positive_int(tab.get("order"), index),
                "default": bool(tab.get("default")),
            }
        )
    if not normalized:
        normalized = default_view_tabs(machine_code, sheet_code)
    if not any(tab.get("default") for tab in normalized):
        normalized[0]["default"] = True
    else:
        found_default = False
        for tab in normalized:
            if tab.get("default") and not found_default:
                found_default = True
            elif tab.get("default"):
                tab["default"] = False
    return ServiceResult(True, {"tabs": sorted(normalized, key=lambda item: int(item.get("order") or 999))})


def parse_positive_int(value: Any, fallback: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return fallback
    return parsed if parsed > 0 else fallback

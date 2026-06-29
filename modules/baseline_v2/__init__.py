from flask import Blueprint


baseline_v2_bp = Blueprint(
    "baseline_v2",
    __name__,
    template_folder="../../templates",
)

from . import routes  # noqa: E402,F401

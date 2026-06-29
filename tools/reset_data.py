from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from extensions import db
from modules.baseline_v2.models import BaselinePageConfig, BaselineRecord
from modules.core.models import ChemicalBatch


def clear_baseline_records() -> int:
    count = BaselineRecord.query.count()
    BaselineRecord.query.delete()
    return count


def clear_chemical_batches() -> int:
    count = ChemicalBatch.query.count()
    ChemicalBatch.query.delete()
    return count


def reset_baseline_configs() -> int:
    count = BaselinePageConfig.query.count()
    BaselinePageConfig.query.delete()
    return count


def main() -> int:
    app = create_app()
    with app.app_context():
        import modules.baseline_v2.models  # noqa: F401
        import modules.core.models  # noqa: F401

        db.create_all()
        baseline_records = clear_baseline_records()
        chemical_batches = clear_chemical_batches()
        deleted_configs = reset_baseline_configs()
        db.session.commit()

        print(f"baseline_v2_record deleted: {baseline_records}")
        print(f"chemical_batch deleted: {chemical_batches}")
        print(f"baseline page configs deleted: {deleted_configs}")
        print("baseline page configs will be regenerated from code defaults")
        print("master data preserved: chemical_type, machines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

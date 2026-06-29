from datetime import datetime

from extensions import db


class BaselineRecord(db.Model):
    __tablename__ = "baseline_v2_record"

    id = db.Column(db.Integer, primary_key=True)
    machine_code = db.Column(db.String(64), nullable=False, index=True)
    sheet_code = db.Column(db.String(64), nullable=False, index=True)
    record_date = db.Column(db.Date, nullable=True, index=True)
    recipe = db.Column(db.String(128), nullable=True, index=True)
    remark = db.Column(db.String(300), nullable=True)
    data_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.Index(
            "ix_baseline_v2_record_page_key",
            "machine_code",
            "sheet_code",
            "record_date",
            "recipe",
        ),
    )


class BaselinePageConfig(db.Model):
    __tablename__ = "baseline_v2_page_config"

    id = db.Column(db.Integer, primary_key=True)
    machine_code = db.Column(db.String(64), nullable=False, index=True)
    sheet_code = db.Column(db.String(64), nullable=False, index=True)
    config_type = db.Column(db.String(32), nullable=False)
    config_json = db.Column(db.Text, nullable=False, default="{}")
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint(
            "machine_code",
            "sheet_code",
            "config_type",
            name="uq_baseline_v2_page_config",
        ),
    )

from datetime import date

from extensions import db


class Machine(db.Model):
    __tablename__ = "machines"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)


class ChemicalType(db.Model):
    __tablename__ = "chemical_type"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    batches = db.relationship("ChemicalBatch", backref="type", lazy=True)


class ChemicalBatch(db.Model):
    __tablename__ = "chemical_batch"

    id = db.Column(db.Integer, primary_key=True)
    type_id = db.Column(db.Integer, db.ForeignKey("chemical_type.id"), nullable=False)

    batch_no = db.Column(db.String(50), nullable=False)
    qty = db.Column(db.Float, nullable=False)

    in_date = db.Column(db.Date, default=date.today)
    out_date = db.Column(db.Date, nullable=True)

    remark = db.Column(db.String(200))

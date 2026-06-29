from dataclasses import dataclass
from typing import List, Mapping

from extensions import db
from .models import ChemicalBatch, ChemicalType, Machine
from .utils import parse_date


@dataclass
class ServiceResult:
    ok: bool
    message: str

    @property
    def category(self) -> str:
        return "success" if self.ok else "warning"


def _success(message: str) -> ServiceResult:
    return ServiceResult(True, message)


def _failure(message: str) -> ServiceResult:
    return ServiceResult(False, message)


def add_machine(name: str) -> ServiceResult:
    name = (name or "").strip()
    if not name:
        return _failure("机台名称不能为空")
    if Machine.query.filter_by(name=name).first():
        return _failure("该机台已存在")
    db.session.add(Machine(name=name))
    db.session.commit()
    return _success("机台添加成功")


def delete_machine(mid: int) -> ServiceResult:
    m = Machine.query.get_or_404(mid)
    db.session.delete(m)
    db.session.commit()
    return _success("机台已删除")


def add_chemical(name: str) -> ServiceResult:
    name = (name or "").strip()
    if not name:
        return _failure("化学品名称不能为空")
    if ChemicalType.query.filter_by(name=name).first():
        return _failure("该化学品已存在")
    db.session.add(ChemicalType(name=name))
    db.session.commit()
    return _success("化学品添加成功")


def delete_chemical(cid: int) -> ServiceResult:
    c = ChemicalType.query.get_or_404(cid)
    if ChemicalBatch.query.filter_by(type_id=c.id).first():
        return _failure("该化学品仍有关联出库记录，无法删除")
    db.session.delete(c)
    db.session.commit()
    return _success("化学品已删除")


def record_chem_delete_bulk(ids: List[int]) -> int:
    if not ids:
        return 0
    ChemicalBatch.query.filter(ChemicalBatch.id.in_(ids)).delete(synchronize_session=False)
    db.session.commit()
    return len(ids)


def record_chem_delete(rid: int) -> bool:
    r = ChemicalBatch.query.get_or_404(rid)
    db.session.delete(r)
    db.session.commit()
    return True


def record_chem_update(rid: int, form: Mapping[str, str]) -> bool:
    r = ChemicalBatch.query.get_or_404(rid)
    chem_id = form.get("chemical_id")
    if chem_id and str(chem_id).isdigit():
        r.type_id = int(chem_id)

    r.out_date = parse_date(form.get("out_date"), default=None)

    amount_raw = form.get("amount")
    try:
        r.qty = float(amount_raw) if amount_raw is not None else r.qty
    except (ValueError, TypeError):
        pass

    remark = (form.get("remark") or "").strip() or None
    r.remark = remark

    db.session.commit()
    return True


def reset_chemical_records() -> bool:
    ChemicalBatch.query.delete()
    db.session.commit()
    return True

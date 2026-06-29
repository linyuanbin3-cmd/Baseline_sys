from datetime import date

from modules.core import services as core_services
from modules.core.models import ChemicalBatch, ChemicalType, Machine


def test_add_and_delete_machine(session):
    result = core_services.add_machine("CHEM-01")
    assert result.ok
    machine = Machine.query.filter_by(name="CHEM-01").first()
    assert machine is not None

    delete_result = core_services.delete_machine(machine.id)
    assert delete_result.ok
    assert Machine.query.count() == 0


def test_reset_chemical_records_clears_chemical_batches(session):
    chem = ChemicalType(name="H2SO4")
    session.add(chem)
    session.flush()
    session.add(
        ChemicalBatch(
            type=chem,
            batch_no="C1",
            qty=1.0,
            in_date=date(2024, 1, 2),
            out_date=date(2024, 1, 3),
        )
    )
    session.commit()

    core_services.reset_chemical_records()
    assert ChemicalBatch.query.count() == 0

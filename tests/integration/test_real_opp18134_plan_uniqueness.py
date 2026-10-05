from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

GAEB_X83 = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "TestenoudelaStefi.x83"
)

PENKA_PDF = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "Preisedelastefi.pdf"
)

EXPECTED_NOT_READY_POSITIONS = {
    "10110130",
    "10210120",
}


@pytest.mark.integration
def test_real_opp18134_inspects_plan_uniqueness() -> None:
    assert GAEB_X83.is_file(), GAEB_X83
    assert PENKA_PDF.is_file(), PENKA_PDF

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF,
        gaeb_x83=GAEB_X83,
    )

    rows_by_position_number = defaultdict(list)

    for row in plan.material_rows:
        rows_by_position_number[row.position_number].append(row)

    duplicate_position_numbers = {
        position_number: rows
        for position_number, rows in rows_by_position_number.items()
        if len(rows) > 1
    }

    not_ready_rows = tuple(
        row
        for row in plan.material_rows
        if not row.is_ready
    )

    gaeb_indices = tuple(
        row.gaeb_position_index
        for row in plan.material_rows
    )

    print()
    print("=" * 120)
    print("OPP18134 PLAN UNIQUENESS")
    print("=" * 120)
    print(f"Material rows             : {len(plan.material_rows)}")
    print(f"Ready rows                : {plan.material_written_count}")
    print(f"Not ready rows            : {len(not_ready_rows)}")
    print(f"Unique TAIFUN numbers     : {len(rows_by_position_number)}")
    print(f"Duplicate TAIFUN numbers  : {len(duplicate_position_numbers)}")
    print(f"First TAIFUN PosNr        : {plan.material_rows[0].position_number}")
    print(f"First GAEB index          : {plan.material_rows[0].gaeb_position_index}")
    print()
    print("NOT READY ROWS")
    print("-" * 120)

    for row in not_ready_rows:
        print(
            f"{row.position_number} | "
            f"gaeb_index={row.gaeb_position_index} | "
            f"material_price={row.material_price!r} | "
            f"is_ready={row.is_ready}"
        )

    print("=" * 120)

    assert len(plan.material_rows) == 181
    assert plan.material_written_count == 179
    assert len(not_ready_rows) == 2
    assert not duplicate_position_numbers

    assert plan.material_rows[0].position_number == "10110010"
    assert plan.material_rows[0].gaeb_position_index == 0

    assert {
        row.position_number
        for row in not_ready_rows
    } == EXPECTED_NOT_READY_POSITIONS

    assert all(
        position_number.isdigit()
        and len(position_number) == 8
        for position_number in rows_by_position_number
    )

    assert all(index is not None for index in gaeb_indices)
    assert tuple(sorted(gaeb_indices)) == gaeb_indices
    assert len(set(gaeb_indices)) == len(gaeb_indices)
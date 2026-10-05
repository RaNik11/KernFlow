from __future__ import annotations

from decimal import Decimal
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


@pytest.mark.integration
def test_real_opp18134_nsa_preview_data() -> None:
    assert GAEB_X83.is_file(), GAEB_X83
    assert PENKA_PDF.is_file(), PENKA_PDF

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF,
        gaeb_x83=GAEB_X83,
    )

    ready_rows = tuple(
        row
        for row in plan.material_rows
        if row.is_ready
    )

    skipped_rows = tuple(
        row
        for row in plan.material_rows
        if not row.is_ready
    )

    preview_position_numbers = tuple(
        row.position_number
        for row in plan.material_rows
    )

    skipped_by_position = {
        row.position_number: row
        for row in skipped_rows
    }

    print()
    print("=" * 120)
    print("OPP18134 NSA PREVIEW")
    print("=" * 120)
    print(f"Preview rows       : {len(plan.material_rows)}")
    print(f"Ready rows         : {len(ready_rows)}")
    print(f"Skipped rows       : {len(skipped_rows)}")
    print(f"Unique positions   : {len(set(preview_position_numbers))}")
    print(f"First TAIFUN PosNr : {preview_position_numbers[0]}")
    print("-" * 120)

    for row in skipped_rows:
        print(
            f"SKIPPED | {row.position_number} | "
            f"GAEB index={row.gaeb_position_index} | "
            f"Mat.-EK={row.material_price}"
        )

    print("=" * 120)

    assert len(plan.material_rows) == 181
    assert len(ready_rows) == 179
    assert len(skipped_rows) == 2
    assert len(set(preview_position_numbers)) == 181

    assert preview_position_numbers[0] == "10110010"

    assert set(skipped_by_position) == {
        "10110130",
        "10210120",
    }

    assert (
        skipped_by_position["10110130"].material_price
        == Decimal("0")
    )
    assert (
        skipped_by_position["10210120"].material_price
        == Decimal("0")
    )

    assert all(
        row.material_price is not None
        and row.material_price > Decimal("0")
        for row in ready_rows
    )
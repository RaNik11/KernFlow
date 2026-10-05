from __future__ import annotations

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
def test_real_opp18134_position_number_mapping() -> None:
    assert GAEB_X83.is_file(), GAEB_X83
    assert PENKA_PDF.is_file(), PENKA_PDF

    builder = OfferCalculationPlanBuilder()

    assert builder._read_taifun_breakdown_lengths(
        GAEB_X83
    ) == (1, 2, 1, 4)

    assert builder._build_taifun_position_number(
        title_number="1.1.1",
        item_number="10",
        breakdown_lengths=(1, 2, 1, 4),
    ) == "10110010"

    assert builder._build_taifun_position_number(
        title_number="1.2.1",
        item_number="120",
        breakdown_lengths=(1, 2, 1, 4),
    ) == "10210120"

    plan = builder.build(
        manufacturer_pdf=PENKA_PDF,
        gaeb_x83=GAEB_X83,
    )

    position_numbers = tuple(
        row.position_number
        for row in plan.material_rows
    )

    print()
    print("=" * 120)
    print("OPP18134 EXACT TAIFUN POSITION MAPPING")
    print("=" * 120)
    print("GAEB BoQBkdn numeric lengths: (1, 2, 1, 4)")
    print("GAEB 1.1.1 / Item 10  -> TAIFUN 10110010")
    print("GAEB 1.2.1 / Item 120 -> TAIFUN 10210120")
    print(f"Plan rows:                    {len(position_numbers)}")
    print(f"Unique exact PosNr:           {len(set(position_numbers))}")
    print(f"First exact PosNr:            {position_numbers[0]}")
    print("=" * 120)

    assert len(position_numbers) == 181
    assert len(set(position_numbers)) == 181
    assert position_numbers[0] == "10110010"

    assert "10110130" in position_numbers
    assert "10210120" in position_numbers

    assert "01010010" not in position_numbers
    assert "01010130" not in position_numbers
    assert "02010120" not in position_numbers
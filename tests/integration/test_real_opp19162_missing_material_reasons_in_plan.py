from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PENKA_PDF_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "OPP19162.pdf"
)

GAEB_X83_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "430_Lüftung.X83"
)

ABSENT_REASON = "Nicht im Preisangebot enthalten"
ZERO_PRICE_REASON = "Im Preisangebot enthalten, aber Preis ist 0"

EXPECTED_ZERO_PRICE_POSITIONS = {
    "01010130",
    "01020120",
}


@pytest.mark.integration
def test_real_opp19162_missing_material_reasons_in_plan() -> None:
    """
    Confirms the two real reasons for positions without writable Mat.-EK:

    - position is absent from the Penka price offer;
    - position exists in Penka, but its calculated price is 0.

    No OfferPage.
    No TAIFUN interaction.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    rows_by_position_number = {
        row.position_number: row
        for row in plan.material_rows
    }

    missing_positions = plan.missing_material_positions

    absent_positions = tuple(
        position
        for position in missing_positions
        if position.reason == ABSENT_REASON
    )

    zero_price_positions = tuple(
        position
        for position in missing_positions
        if position.reason == ZERO_PRICE_REASON
    )

    print()
    print("=" * 150)
    print("OPP19162 — MISSING MATERIAL POSITIONS WITH BUSINESS REASONS")
    print("=" * 150)

    print()
    print("NICHT IM PREISANGEBOT ENTHALTEN")
    print()

    for position in absent_positions:
        row = rows_by_position_number[position.position_number]

        print(
            f"{position.position_number} | "
            f"{position.description} | "
            f"{position.quantity} {position.unit} | "
            f"{position.reason}"
        )

        assert row.material_price is None
        assert row.is_ready is False

    print()
    print("IM PREISANGEBOT ENTHALTEN, ABER PREIS IST 0")
    print()

    for position in zero_price_positions:
        row = rows_by_position_number[position.position_number]

        print(
            f"{position.position_number} | "
            f"{position.description} | "
            f"{position.quantity} {position.unit} | "
            f"{position.reason}"
        )

        assert row.material_price == Decimal("0")
        assert row.is_ready is False

    print()
    print("=" * 150)
    print(f"Penka eindeutig:              {plan.unique_position_count}")
    print(f"Bereit zur TAIFUN-Schreibung: {plan.material_written_count}")
    print(f"Nicht im Preisangebot:        {len(absent_positions)}")
    print(f"Preis ist 0:                  {len(zero_price_positions)}")
    print(f"Gesamt zu prüfen:             {len(missing_positions)}")
    print("=" * 150)

    assert plan.extracted_position_count == 337
    assert plan.unique_position_count == 218
    assert plan.gaeb_position_count == 273

    assert plan.material_written_count == 216
    assert plan.material_skipped_count == 23
    assert plan.missing_material_price_count == 23

    assert len(missing_positions) == 23
    assert len(absent_positions) == 21
    assert len(zero_price_positions) == 2

    assert {
        position.position_number
        for position in zero_price_positions
    } == EXPECTED_ZERO_PRICE_POSITIONS

    assert {
        position.position_number
        for position in absent_positions
    }.isdisjoint(EXPECTED_ZERO_PRICE_POSITIONS)

    assert {
        position.position_number
        for position in missing_positions
    } == {
        row.position_number
        for row in plan.material_rows
        if not row.is_ready
    }

    for position in missing_positions:
        assert position.position_number.isdigit()
        assert len(position.position_number) == 8
        assert position.description.strip()
        assert position.quantity >= 0
        assert position.unit.strip()
        assert position.reason in {
            ABSENT_REASON,
            ZERO_PRICE_REASON,
        }
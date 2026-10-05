from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.extractors.penka_component_offer_extractor import (
    PenkaComponentOfferExtractor,
)
from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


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

EXPECTED_ZERO_PRICE_POSITIONS = {
    "01010130": "1.1.130",
    "01020120": "1.2.120",
}


@pytest.mark.integration
def test_real_opp19162_research_missing_material_reasons() -> None:
    """
    Research only.

    Separates:
    - GAEB positions absent from the Penka price map;
    - Penka positions present with material price 0.

    Prints:
    - OZ;
    - description;
    - quantity;
    - unit;
    - material price;
    - current reason.

    No production changes.
    No OfferPage.
    No TAIFUN interaction.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    extracted_text = PdfReader().read(PENKA_PDF_FILE)

    extractor = PenkaComponentOfferExtractor()
    extracted_positions = extractor.extract(extracted_text)
    price_by_oz = extractor.build_price_map(extracted_positions)

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    missing_details_by_position_number = {
        position.position_number: position
        for position in plan.missing_material_positions
    }

    not_ready_rows = tuple(
        row
        for row in plan.material_rows
        if not row.is_ready
    )

    zero_price_rows = tuple(
        row
        for row in not_ready_rows
        if row.material_price == Decimal("0")
    )

    absent_rows = tuple(
        row
        for row in not_ready_rows
        if row.material_price is None
    )

    print()
    print("=" * 140)
    print("OPP19162 — RESEARCH MISSING MATERIAL REASONS")
    print("=" * 140)

    print()
    print("PENKA POSITIONS WITH PRICE 0")

    for position_number, canonical_oz in (
        EXPECTED_ZERO_PRICE_POSITIONS.items()
    ):
        row = next(
            row
            for row in plan.material_rows
            if row.position_number == position_number
        )

        details = missing_details_by_position_number[position_number]

        print()
        print(f"TAIFUN-OZ:       {position_number}")
        print(f"Penka-OZ:        {canonical_oz}")
        print(f"Beschreibung:    {details.description}")
        print(f"Menge:           {details.quantity}")
        print(f"Einheit:         {details.unit}")
        print(f"In price map:    {canonical_oz in price_by_oz}")
        print(f"Penka price:     {price_by_oz.get(canonical_oz)}")
        print(f"material_price:  {row.material_price}")
        print(f"is_ready:        {row.is_ready}")
        print(f"Aktueller Grund: {details.reason}")

        assert canonical_oz in price_by_oz
        assert price_by_oz[canonical_oz] == Decimal("0")
        assert row.material_price == Decimal("0")
        assert row.is_ready is False

    print()
    print("-" * 140)
    print(f"Penka unique positions:       {len(price_by_oz)}")
    print(f"Ready rows:                   {plan.material_written_count}")
    print(f"All not-ready rows:           {len(not_ready_rows)}")
    print(f"Absent from Penka:            {len(absent_rows)}")
    print(f"Present with zero price:      {len(zero_price_rows)}")
    print("-" * 140)

    print()
    print("POSITIONS ABSENT FROM PENKA")
    print()

    for row in absent_rows:
        details = missing_details_by_position_number[
            row.position_number
        ]

        print(
            f"{row.position_number} | "
            f"{details.description} | "
            f"{details.quantity} {details.unit} | "
            f"material_price={row.material_price} | "
            f"Grund={details.reason}"
        )

    print()
    print("POSITIONS PRESENT WITH ZERO PRICE")
    print()

    for row in zero_price_rows:
        details = missing_details_by_position_number[
            row.position_number
        ]

        print(
            f"{row.position_number} | "
            f"{details.description} | "
            f"{details.quantity} {details.unit} | "
            f"material_price={row.material_price} | "
            f"Grund={details.reason}"
        )

    print()
    print("=" * 140)

    assert plan.extracted_position_count == 337
    assert plan.unique_position_count == 218
    assert plan.gaeb_position_count == 273

    assert plan.material_written_count == 216

    assert len(not_ready_rows) == 23
    assert len(absent_rows) == 21
    assert len(zero_price_rows) == 2

    assert len(missing_details_by_position_number) == 23

    assert {
        row.position_number
        for row in zero_price_rows
    } == set(EXPECTED_ZERO_PRICE_POSITIONS)

    assert {
        row.position_number
        for row in not_ready_rows
    } == set(missing_details_by_position_number)

    for row in not_ready_rows:
        details = missing_details_by_position_number[
            row.position_number
        ]

        assert details.position_number == row.position_number
        assert details.description.strip()
        assert details.quantity >= 0
        assert details.unit.strip()
        assert details.reason == "Nicht im Penka-Angebot enthalten"
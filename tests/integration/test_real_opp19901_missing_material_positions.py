from __future__ import annotations

from dataclasses import fields, is_dataclass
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
    / "Penka_preise.pdf"
)

GAEB_X83_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "1671-1 LV Lüftung MBS BA1 - E-Bau_V33_ohne angaben.X83"
)

EXPECTED_MISSING_POSITION_NUMBERS = {
    "01000032",
    "01000034",
    "02000006",
    "03000008",
}

REQUIRED_REQUEST_FIELDS = {
    "description",
    "quantity",
    "unit",
}


@pytest.mark.integration
def test_real_opp19901_check_data_available_directly_in_plan() -> None:
    """
    Research only.

    Checks which information is available directly after
    OfferCalculationPlanBuilder.build().

    No additional GAEB read.
    No production changes.
    No TAIFUN interaction.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    missing_rows = tuple(
        row
        for row in plan.material_rows
        if not row.is_ready
    )

    actual_missing_position_numbers = {
        row.position_number
        for row in missing_rows
    }

    assert actual_missing_position_numbers == (
        EXPECTED_MISSING_POSITION_NUMBERS
    )

    assert is_dataclass(plan)
    assert missing_rows
    assert all(is_dataclass(row) for row in missing_rows)

    plan_field_names = {
        field.name
        for field in fields(plan)
    }

    material_row_field_names = {
        field.name
        for field in fields(missing_rows[0])
    }

    available_request_fields = (
        plan_field_names
        | material_row_field_names
    ) & REQUIRED_REQUEST_FIELDS

    missing_request_fields = (
        REQUIRED_REQUEST_FIELDS
        - available_request_fields
    )

    print()
    print("=" * 120)
    print("OPP19901 — DATA AVAILABLE DIRECTLY IN OFFER CALCULATION PLAN")
    print("=" * 120)

    print()
    print("OfferCalculationPlan fields:")
    for field_name in sorted(plan_field_names):
        print(f"  - {field_name}")

    print()
    print("MaterialPriceRow fields:")
    for field_name in sorted(material_row_field_names):
        print(f"  - {field_name}")

    print()
    print("Missing rows available directly in plan:")

    for row in missing_rows:
        print()
        print(f"OZ:             {row.position_number}")
        print(f"material_price: {row.material_price}")
        print(f"is_ready:       {row.is_ready}")

    print()
    print("Required fields for Anfrageliste:")
    print(f"  description available: {'description' in available_request_fields}")
    print(f"  quantity available:    {'quantity' in available_request_fields}")
    print(f"  unit available:        {'unit' in available_request_fields}")

    print()
    print(f"Missing required fields: {sorted(missing_request_fields)}")
    print("=" * 120)

    assert plan.material_written_count == 52
    assert plan.material_skipped_count == 4

    assert material_row_field_names == {
        "position_number",
        "material_price",
    }

    assert missing_request_fields == {
        "description",
        "quantity",
        "unit",
    }
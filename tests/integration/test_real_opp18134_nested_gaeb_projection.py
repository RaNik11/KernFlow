from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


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


def _project_gaeb_group_id(position) -> str | None:
    category_parts = [
        part.strip()
        for part in position.title_number.split(".")
        if part.strip()
    ]

    if len(category_parts) != 3:
        return None

    wrapper_number, plant_number, group_number = (
        category_parts
    )

    if wrapper_number != "1":
        return None

    return ".".join(
        (
            str(int(group_number)),
            str(int(plant_number)),
            str(int(position.item_number)),
        )
    )


@pytest.mark.integration
def test_real_opp18134_projects_nested_gaeb_to_penka_numbers() -> None:
    assert GAEB_X83.is_file()
    assert PENKA_PDF.is_file()

    builder = OfferCalculationPlanBuilder()

    gaeb_positions = builder._read_nested_gaeb_positions(
        GAEB_X83
    )

    extracted_text = PdfReader().read(PENKA_PDF)

    extracted_positions = (
        builder._component_extractor.extract(
            extracted_text
        )
    )

    price_by_oz = (
        builder._component_extractor.build_price_map(
            extracted_positions
        )
    )

    projected_gaeb_by_oz = {
        projected_oz: position
        for position in gaeb_positions
        if (
            projected_oz := _project_gaeb_group_id(
                position
            )
        )
    }

    penka_oz_values = set(price_by_oz)
    projected_gaeb_oz_values = set(projected_gaeb_by_oz)

    unexpected_penka = sorted(
        penka_oz_values - projected_gaeb_oz_values
    )

    matched_oz = sorted(
        penka_oz_values & projected_gaeb_oz_values
    )

    print()
    print("=" * 120)
    print("OPP18134 NESTED GAEB -> PENKA PROJECTION")
    print("=" * 120)
    print(f"GAEB positions total : {len(gaeb_positions)}")
    print(f"Projected GAEB rows  : {len(projected_gaeb_by_oz)}")
    print(f"Penka price groups   : {len(penka_oz_values)}")
    print(f"Matched groups       : {len(matched_oz)}")
    print(f"Unexpected Penka     : {len(unexpected_penka)}")
    print()

    inspected_mappings = {
        "1.1.1.10": "1.1.10",
        "1.1.2.10": "2.1.10",
        "1.2.1.10": "1.2.10",
        "1.4.3.20": "3.4.20",
    }

    gaeb_by_full_id = {
        (
            f"{position.title_number}."
            f"{position.item_number}"
        ): position
        for position in gaeb_positions
    }

    for full_gaeb_id, expected_penka_oz in (
        inspected_mappings.items()
    ):
        position = gaeb_by_full_id[full_gaeb_id]

        actual_penka_oz = _project_gaeb_group_id(
            position
        )

        print(
            f"{full_gaeb_id:<14}"
            f" -> {actual_penka_oz:<12}"
            f" | {position.short_text}"
        )

        assert actual_penka_oz == expected_penka_oz

    print()
    print("FIRST UNEXPECTED PENKA VALUES:")

    for oz in unexpected_penka[:30]:
        print(f"  {oz}")

    print("=" * 120)

    assert not unexpected_penka
    assert matched_oz
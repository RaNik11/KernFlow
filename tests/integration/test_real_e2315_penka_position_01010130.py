from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.extractors.penka_component_offer_extractor import (
    PenkaComponentOfferExtractor,
)
from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_x83_reader import (
    GaebX83Reader,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


ROOT = Path(__file__).resolve().parents[2]

PENKA_PDF = (
    ROOT
    / "data"
    / "input"
    / "Angebot_139067_20251126_152232.pdf"
)

GAEB_X83 = (
    ROOT
    / "data"
    / "input"
    / "E2315_GEB_Ausgabe-LV_VE43-Lueftung.X83"
)

TARGET_PENKA_OZ = "1.1.130"
EXPECTED_PRICE = Decimal("1984.50")


@pytest.mark.integration
def test_real_e2315_position_01010130_pipeline() -> None:
    print()
    print("=" * 120)
    print("E2315 / PENKA DEBUG")
    print("TARGET: 01.01.0130")
    print("=" * 120)

    assert PENKA_PDF.is_file(), PENKA_PDF
    assert GAEB_X83.is_file(), GAEB_X83

    pdf_reader = PdfReader()
    component_extractor = PenkaComponentOfferExtractor()
    gaeb_reader = GaebX83Reader()
    builder = OfferCalculationPlanBuilder()

    # ------------------------------------------------------------
    # STEP 1 - PDF
    # ------------------------------------------------------------

    extracted_text = pdf_reader.read(
        PENKA_PDF,
    )

    print()
    print("STEP 1 - PDF")
    print("-" * 120)
    print("Text length:", len(extracted_text.text))
    print(
        "Component offer detected:",
        component_extractor.supports(
            extracted_text.text,
        ),
    )

    assert component_extractor.supports(
        extracted_text.text,
    )

    # ------------------------------------------------------------
    # STEP 2 - PENKA COMPONENTS
    # ------------------------------------------------------------

    components = component_extractor.extract(
        extracted_text,
    )

    price_by_oz = component_extractor.build_price_map(
        components,
    )

    print()
    print("STEP 2 - PENKA")
    print("-" * 120)
    print("Extracted components:", len(components))
    print("Price-map entries:", len(price_by_oz))
    print(
        f"Price for {TARGET_PENKA_OZ}:",
        price_by_oz.get(TARGET_PENKA_OZ),
    )

    target_components = [
        component
        for component in components
        if str(component.base_oz) == TARGET_PENKA_OZ
    ]

    print()
    print("TARGET PENKA COMPONENTS:")
    for component in target_components:
        print(component)

    assert TARGET_PENKA_OZ in price_by_oz

    assert (
        price_by_oz[TARGET_PENKA_OZ]
        == EXPECTED_PRICE
    )

    # ------------------------------------------------------------
    # STEP 3 - GAEB
    # ------------------------------------------------------------

    raw_gaeb_positions = gaeb_reader.read_positions(
        GAEB_X83,
    )

    gaeb_positions = builder._normalize_gaeb_positions(
        raw_gaeb_positions,
    )

    if not gaeb_positions:
        gaeb_positions = builder._repair_nested_gaeb_positions(
            raw_positions=raw_gaeb_positions,
            gaeb_x83=GAEB_X83,
        )

    print()
    print("STEP 3 - GAEB")
    print("-" * 120)
    print("GAEB positions:", len(gaeb_positions))

    target_gaeb_positions = [
        position
        for position in gaeb_positions
        if (
            builder._component_gaeb_oz(
                position,
            )
            == TARGET_PENKA_OZ
        )
    ]

    print()
    print("TARGET GAEB POSITIONS:")

    for position in target_gaeb_positions:
        print(
            "title_number =",
            position.title_number,
        )
        print(
            "item_number  =",
            position.item_number,
        )
        print(
            "component OZ =",
            builder._component_gaeb_oz(
                position,
            ),
        )
        print(
            "description  =",
            position.short_text,
        )
        print(
            "quantity     =",
            position.quantity,
        )
        print(
            "unit         =",
            position.unit,
        )
        print("-" * 120)

    assert target_gaeb_positions, (
        f"GAEB position for {TARGET_PENKA_OZ} not found"
    )

    # ------------------------------------------------------------
    # STEP 4 - COMPLETE PLAN
    # ------------------------------------------------------------

    plan = builder.build(
        manufacturer_pdf=PENKA_PDF,
        gaeb_x83=GAEB_X83,
    )

    print()
    print("STEP 4 - PLAN")
    print("-" * 120)
    print(
        "Extracted:",
        plan.extracted_position_count,
    )
    print(
        "Unique:",
        plan.unique_position_count,
    )
    print(
        "GAEB:",
        plan.gaeb_position_count,
    )
    print(
        "Matched:",
        plan.matched_position_count,
    )
    print(
        "Rows:",
        len(plan.material_rows),
    )
    print(
        "Ready:",
        plan.material_written_count,
    )

    breakdown_lengths = (
        builder._read_taifun_breakdown_lengths(
            GAEB_X83,
        )
    )

    expected_taifun_positions = set()

    for position in target_gaeb_positions:
        taifun_position = (
            builder._build_taifun_position_number(
                title_number=position.title_number,
                item_number=position.item_number,
                breakdown_lengths=breakdown_lengths,
            )
        )

        expected_taifun_positions.add(
            taifun_position,
        )

        print(
            "Expected TAIFUN OZ:",
            taifun_position,
        )

    target_rows = [
        row
        for row in plan.material_rows
        if (
            row.position_number
            in expected_taifun_positions
        )
    ]

    print()
    print("TARGET PLAN ROWS:")

    for row in target_rows:
        print(
            "position_number    =",
            row.position_number,
        )
        print(
            "material_price     =",
            row.material_price,
        )
        print(
            "gaeb_position_index=",
            row.gaeb_position_index,
        )
        print(
            "is_ready           =",
            row.is_ready,
        )
        print("-" * 120)

    # ------------------------------------------------------------
    # FINAL ASSERTIONS
    # ------------------------------------------------------------

    assert target_rows, (
        "Position exists in Penka + GAEB, "
        "but disappeared from calculation plan."
    )

    assert any(
        row.material_price == EXPECTED_PRICE
        for row in target_rows
    ), (
        "Position reached calculation plan, "
        "but Mat.-EK is wrong or None."
    )

    assert any(
        row.is_ready
        for row in target_rows
    ), (
        "Position has a Penka price, "
        "but calculation row is not ready."
    )

    print()
    print("=" * 120)
    print("RESULT: POSITION 01.01.0130 IS READY")
    print("=" * 120)
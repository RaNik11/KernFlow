from __future__ import annotations
import inspect

import nole_smart_assistant.application.extractors.penka_component_offer_extractor as penka_module
from decimal import Decimal
from pathlib import Path
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader
import pytest
from nole_smart_assistant.application.extractors.penka_component_offer_extractor import (
    PenkaComponentOfferExtractor,
)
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


EXPECTED_SKIPPED_POSITIONS = {
    "01000032",
    "01000034",
    "02000006",
    "03000008",
}


EXPECTED_CONTROL_PRICES = {
    "01000001": Decimal("11.51"),
    "01000031": Decimal("1.85"),
    "02000001": Decimal("1.82"),
    "03000001": Decimal("45.72"),
    "03000004": Decimal("157.50"),
    "03000005": Decimal("620.75"),

    # 3.6:
    # (1.268,64 + 391,68 + 115,20 + 737,28) / 6
    "03000006": Decimal("418.80"),

    # 3.7:
    # (2.115,84 + 979,20 + 307,20 + 1.082,88) / 16
    "03000007": Decimal("280.32"),

    "03000009": Decimal("77.35"),
    "03000010": Decimal("92.75"),
    "03000011": Decimal("142.52"),
    "03000015": Decimal("245.52"),
    "03000016": Decimal("711.72"),
}


@pytest.mark.integration
def test_real_opp19901_calculation_plan() -> None:
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    extracted_text = PdfReader().read(PENKA_PDF_FILE)

    print()
    print("=" * 120)
    print("REAL PDF LINES CONTAINING STK")
    print("=" * 120)

    for line in extracted_text.text.splitlines():
        if "Stk" in line:
            print(repr(line))
            print(
                "MATCH:",
                bool(penka_module._PRICE_ROW_PATTERN.search(line)),
            )

    print("=" * 120)

    component_extractor = PenkaComponentOfferExtractor()

    raw_components = component_extractor.extract(
        extracted_text
    )

    print()
    print("=" * 120)
    print("DIRECT COMPONENT EXTRACTION")
    print("=" * 120)
    print(f"Extracted directly: {len(raw_components)}")

    extracted_ids = {
        component.position_id
        for component in raw_components
    }

    for line in extracted_text.text.splitlines():
        stripped_line = line.strip()

        if not stripped_line:
            continue

        first_token = stripped_line.split(maxsplit=1)[0]

        if not first_token.replace(".", "").isdigit():
            continue

        if first_token.count(".") != 2:
            continue

        status = (
            "FOUND"
            if first_token in extracted_ids
            else "MISSING"
        )

        print(f"{status:7} | {first_token} | {repr(line)}")

    print("=" * 120)

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    rows_by_position = {
        row.position_number: row
        for row in plan.material_rows
    }

    actual_skipped_positions = {
        row.position_number
        for row in plan.material_rows
        if not row.is_ready
    }

    problems: list[str] = []

    _check(
        problems,
        name="Extracted Penka rows",
        actual=plan.extracted_position_count,
        expected=93,
    )
    _check(
        problems,
        name="Aggregated Penka groups",
        actual=plan.unique_position_count,
        expected=52,
    )
    _check(
        problems,
        name="GAEB positions",
        actual=plan.gaeb_position_count,
        expected=77,
    )
    _check(
        problems,
        name="Matched positions",
        actual=plan.matched_position_count,
        expected=52,
    )
    _check(
        problems,
        name="TAIFUN plan rows",
        actual=len(plan.material_rows),
        expected=56,
    )
    _check(
        problems,
        name="Mat.-EK ready",
        actual=plan.material_written_count,
        expected=52,
    )
    _check(
        problems,
        name="Mat.-EK skipped",
        actual=plan.material_skipped_count,
        expected=4,
    )
    _check(
        problems,
        name="Missing material prices",
        actual=plan.missing_material_price_count,
        expected=4,
    )
    _check(
        problems,
        name="Skipped positions",
        actual=actual_skipped_positions,
        expected=EXPECTED_SKIPPED_POSITIONS,
    )

    for position_number, expected_price in EXPECTED_CONTROL_PRICES.items():
        row = rows_by_position.get(position_number)
        actual_price = (
            row.material_price
            if row is not None
            else None
        )

        _check(
            problems,
            name=f"Mat.-EK {position_number}",
            actual=actual_price,
            expected=expected_price,
        )

    print()
    print("=" * 120)
    print("OPP19901 - REAL PENKA / GAEB CALCULATION PLAN")
    print("=" * 120)
    print(f"Penka extracted: {plan.extracted_position_count}")
    print(f"Penka groups:    {plan.unique_position_count}")
    print(f"GAEB positions:  {plan.gaeb_position_count}")
    print(f"TAIFUN rows:     {len(plan.material_rows)}")
    print(f"Mat.-EK ready:   {plan.material_written_count}")
    print(f"Mat.-EK skipped: {plan.material_skipped_count}")
    print("-" * 120)

    for position_number, expected_price in EXPECTED_CONTROL_PRICES.items():
        row = rows_by_position.get(position_number)
        actual_price = (
            row.material_price
            if row is not None
            else None
        )

        print(
            f"{position_number} | "
            f"EXPECTED={str(expected_price):>10} | "
            f"ACTUAL={str(actual_price):>10}"
        )

    print("-" * 120)
    print(
        "Expected skips: "
        + ", ".join(sorted(EXPECTED_SKIPPED_POSITIONS))
    )
    print(
        "Actual skips:   "
        + ", ".join(sorted(actual_skipped_positions))
    )
    print("-" * 120)

    for problem in problems:
        print(f"ERROR: {problem}")

    print("=" * 120)

    assert not problems, (
        "OPP19901 calculation plan is incomplete:\n"
        + "\n".join(problems)
    )


def _check(
    problems: list[str],
    *,
    name: str,
    actual: object,
    expected: object,
) -> None:
    if actual == expected:
        return

    problems.append(
        f"{name}: expected={expected!r}, actual={actual!r}"
    )

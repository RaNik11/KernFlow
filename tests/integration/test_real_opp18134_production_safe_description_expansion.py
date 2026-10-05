from __future__ import annotations

from collections import defaultdict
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
    / "Preisedelastefi.pdf"
)

GAEB_X83_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "TestenoudelaStefi.x83"
)

EXPECTED_COMPLETE_GAEB_POSITION_COUNT = 1194
EXPECTED_SAFE_PLAN_ROW_COUNT = 473
EXPECTED_ADDITIONAL_SAFE_MATCH_COUNT = 294
EXPECTED_READY_SEED_COUNT = 179

CONTROL_PRICES = {
    "10120150": Decimal("4.66"),
    "10120160": Decimal("8.02"),
    "10120170": Decimal("8.02"),
    "10120180": Decimal("6.50"),
    "10120190": Decimal("9.69"),
    "10210120": Decimal("83.64"),
}

EXPECTED_ROWS_BY_GROUP = {
    "101": 90,
    "102": 86,
    "103": 61,
    "104": 37,
    "105": 71,
    "106": 38,
    "107": 1,
    "108": 23,
    "109": 37,
    "110": 22,
    "111": 0,
    "112": 0,
    "113": 7,
    "114": 0,
    "201": 0,
    "202": 0,
    "203": 0,
    "301": 0,
    "401": 0,
}


@pytest.mark.integration
@pytest.mark.real_data
def test_real_opp18134_production_safe_description_expansion() -> None:
    """Verify the production all-source safe description expansion."""
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    builder = OfferCalculationPlanBuilder()

    seed_plan = builder.build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )
    ready_seed_rows = tuple(
        row
        for row in seed_plan.material_rows
        if row.is_ready
    )

    assert len(ready_seed_rows) == EXPECTED_READY_SEED_COUNT

    plan = builder.build_safe_description_expanded(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )
    rows = tuple(plan.material_rows)
    indexes = tuple(
        row.gaeb_position_index
        for row in rows
    )
    prices = {
        row.position_number: row.material_price
        for row in rows
    }

    assert plan.gaeb_position_count == EXPECTED_COMPLETE_GAEB_POSITION_COUNT
    assert len(rows) == EXPECTED_SAFE_PLAN_ROW_COUNT
    assert plan.matched_position_count == EXPECTED_SAFE_PLAN_ROW_COUNT
    assert plan.material_written_count == EXPECTED_SAFE_PLAN_ROW_COUNT
    assert plan.material_skipped_count == 0
    assert plan.missing_material_price_count == 0
    assert plan.missing_material_positions == ()

    assert len({row.position_number for row in rows}) == len(rows)
    assert len(set(indexes)) == len(rows)
    assert indexes == tuple(sorted(indexes))
    assert all(row.is_ready for row in rows)

    ready_seed_position_numbers = {
        row.position_number
        for row in ready_seed_rows
    }
    plan_position_numbers = {
        row.position_number
        for row in rows
    }

    assert ready_seed_position_numbers <= plan_position_numbers
    assert (
        len(rows) - len(ready_seed_rows)
        == EXPECTED_ADDITIONAL_SAFE_MATCH_COUNT
    )

    for position_number, expected_price in CONTROL_PRICES.items():
        assert prices[position_number] == expected_price

    assert "10110130" not in prices

    # Original conflicting seed prices stay untouched.
    assert prices["10110110"] == Decimal("8.25")
    assert prices["10210110"] == Decimal("83.64")

    # The same conflicting key must not expand to non-seed targets.
    assert "10310130" not in prices
    assert "10410140" not in prices
    assert "10510120" not in prices

    rows_by_group: dict[str, int] = defaultdict(int)
    for row in rows:
        rows_by_group[row.position_number[:3]] += 1

    for group, expected_count in EXPECTED_ROWS_BY_GROUP.items():
        assert rows_by_group[group] == expected_count

    assert sum(rows_by_group.values()) == EXPECTED_SAFE_PLAN_ROW_COUNT

    print()
    print("=" * 120)
    print("OPP18134 - PRODUCTION SAFE DESCRIPTION EXPANSION")
    print("=" * 120)
    print(f"Complete GAEB rows: {plan.gaeb_position_count}")
    print(f"Ready seed rows:    {len(ready_seed_rows)}")
    print(f"Safe plan rows:     {len(rows)}")
    print(
        "Additional rows:    "
        f"{len(rows) - len(ready_seed_rows)}"
    )
    print("TAIFUN writes:      0")
    print("=" * 120)
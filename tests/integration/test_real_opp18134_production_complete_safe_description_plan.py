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
EXPECTED_READY_SEED_COUNT = 179
EXPECTED_READY_PLAN_ROW_COUNT = 473
EXPECTED_SKIPPED_PLAN_ROW_COUNT = 721
EXPECTED_ADDITIONAL_SAFE_MATCH_COUNT = 294

CONTROL_PRICES = {
    "10120150": Decimal("4.66"),
    "10120160": Decimal("8.02"),
    "10120170": Decimal("8.02"),
    "10120180": Decimal("6.50"),
    "10120190": Decimal("9.69"),
    "10210120": Decimal("83.64"),
}

EXPECTED_ALL_ROWS_BY_GROUP = {
    "101": 162,
    "102": 147,
    "103": 114,
    "104": 81,
    "105": 249,
    "106": 97,
    "107": 21,
    "108": 68,
    "109": 90,
    "110": 61,
    "111": 20,
    "112": 18,
    "113": 19,
    "114": 8,
    "201": 5,
    "202": 4,
    "203": 28,
    "301": 1,
    "401": 1,
}

EXPECTED_READY_ROWS_BY_GROUP = {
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
def test_real_opp18134_production_complete_safe_description_plan() -> None:
    """Verify the complete 1194-row TAIFUN plan without writing to TAIFUN."""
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
    ready_rows = tuple(row for row in rows if row.is_ready)
    skipped_rows = tuple(row for row in rows if not row.is_ready)
    indexes = tuple(row.gaeb_position_index for row in rows)
    position_numbers = tuple(row.position_number for row in rows)
    prices = {
        row.position_number: row.material_price
        for row in rows
    }

    assert plan.gaeb_position_count == EXPECTED_COMPLETE_GAEB_POSITION_COUNT
    assert len(rows) == EXPECTED_COMPLETE_GAEB_POSITION_COUNT
    assert len(ready_rows) == EXPECTED_READY_PLAN_ROW_COUNT
    assert len(skipped_rows) == EXPECTED_SKIPPED_PLAN_ROW_COUNT

    assert plan.matched_position_count == EXPECTED_READY_PLAN_ROW_COUNT
    assert plan.material_written_count == EXPECTED_READY_PLAN_ROW_COUNT
    assert plan.material_skipped_count == EXPECTED_SKIPPED_PLAN_ROW_COUNT
    assert plan.missing_material_price_count == EXPECTED_SKIPPED_PLAN_ROW_COUNT
    assert (
        len(plan.missing_material_positions)
        == EXPECTED_SKIPPED_PLAN_ROW_COUNT
    )

    assert indexes == tuple(range(EXPECTED_COMPLETE_GAEB_POSITION_COUNT))
    assert len(set(indexes)) == len(rows)
    assert len(set(position_numbers)) == len(rows)
    assert position_numbers == tuple(sorted(position_numbers))

    ready_seed_position_numbers = {
        row.position_number
        for row in ready_seed_rows
    }
    ready_plan_position_numbers = {
        row.position_number
        for row in ready_rows
    }

    assert ready_seed_position_numbers <= ready_plan_position_numbers
    assert (
        len(ready_rows) - len(ready_seed_rows)
        == EXPECTED_ADDITIONAL_SAFE_MATCH_COUNT
    )

    for position_number, expected_price in CONTROL_PRICES.items():
        assert prices[position_number] == expected_price

    assert prices["10110130"] is None

    # Original conflicting seed prices stay untouched.
    assert prices["10110110"] == Decimal("8.25")
    assert prices["10210110"] == Decimal("83.64")

    # The same conflicting key must not expand to non-seed targets.
    assert prices["10310130"] is None
    assert prices["10410140"] is None
    assert prices["10510120"] is None

    missing_by_position = {
        row.position_number: row
        for row in plan.missing_material_positions
    }
    assert (
        "Mehrere unterschiedliche Mat.-EK"
        in missing_by_position["10310130"].reason
    )

    all_rows_by_group: dict[str, int] = defaultdict(int)
    ready_rows_by_group: dict[str, int] = defaultdict(int)

    for row in rows:
        group = row.position_number[:3]
        all_rows_by_group[group] += 1

        if row.is_ready:
            ready_rows_by_group[group] += 1

    assert dict(all_rows_by_group) == EXPECTED_ALL_ROWS_BY_GROUP

    for group, expected_count in EXPECTED_READY_ROWS_BY_GROUP.items():
        assert ready_rows_by_group[group] == expected_count

    assert sum(ready_rows_by_group.values()) == EXPECTED_READY_PLAN_ROW_COUNT

    print()
    print("=" * 120)
    print("OPP18134 - PRODUCTION COMPLETE SAFE DESCRIPTION PLAN")
    print("=" * 120)
    print(f"Complete GAEB rows: {len(rows)}")
    print(f"Ready seed rows:    {len(ready_seed_rows)}")
    print(f"Mat.-EK ready:      {len(ready_rows)}")
    print(f"Mat.-EK unchanged:  {len(skipped_rows)}")
    print(f"Additional prices:  {len(ready_rows) - len(ready_seed_rows)}")
    print(f"Global-value rows:  {len(rows)}")
    print("TAIFUN writes:      0")
    print("=" * 120)


from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PENKA_PDF_FILE = PROJECT_ROOT / "data" / "input" / "OPP19162.pdf"
GAEB_X83_FILE = PROJECT_ROOT / "data" / "input" / "430_Lüftung.X83"


def test_real_opp19162_production_calculation_plan_builder() -> None:
    """
    Production builder regression for the second real Penka offer.

    No OfferPage interaction and no TAIFUN write.
    """
    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    assert plan.extracted_position_count == 337
    assert plan.unique_position_count == 218
    assert plan.gaeb_position_count == 273
    assert plan.matched_position_count == 218
    assert plan.missing_material_price_count == 55

    assert len(plan.material_rows) == 273
    assert plan.material_written_count == 218
    assert plan.material_skipped_count == 55

    prices = {
        row.position_number: row.material_price
        for row in plan.material_rows
    }

    assert prices["1110"] == Decimal("14232.60")
    assert prices["1160"] == Decimal("2168.00")
    assert prices["1380"] == Decimal("226.44")
    assert prices["3450"] == Decimal("274.75")

    assert prices["1510"] is None
    assert prices["2410"] is None
    assert prices["31250"] is None

    print()
    print("=" * 140)
    print("SECOND PENKA OFFER - PRODUCTION PLAN BUILDER")
    print("=" * 140)
    print(f"Extracted Penka rows:     {plan.extracted_position_count}")
    print(f"Aggregated Penka groups:  {plan.unique_position_count}")
    print(f"GAEB rows:                {plan.gaeb_position_count}")
    print(f"READY prices:             {plan.material_written_count}")
    print(f"Explicit SKIP rows:       {plan.material_skipped_count}")
    print("-" * 140)
    print(f"1.1.10 -> {prices['1110']} EUR")
    print(f"1.1.60 -> {prices['1160']} EUR")
    print(f"1.3.80 -> {prices['1380']} EUR")
    print(f"3.4.50 -> {prices['3450']} EUR")
    print("=" * 140)
    print(
        "RESULT: production OfferCalculationPlanBuilder creates "
        "273 ordered rows with 218 prices and 55 skips. "
        "TAIFUN writer was not called."
    )
    print("=" * 140)
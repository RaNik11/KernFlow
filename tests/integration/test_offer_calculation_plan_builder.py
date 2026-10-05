from decimal import Decimal
from pathlib import Path

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PENKA_PDF = PROJECT_ROOT / "data" / "input" / "Penka_preise.pdf"
GAEB_X83 = PROJECT_ROOT / "data" / "input" / "Schule_angebot.X83"


def test_build_real_offer_calculation_plan() -> None:
    assert PENKA_PDF.is_file()
    assert GAEB_X83.is_file()

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF,
        gaeb_x83=GAEB_X83,
    )

    assert plan.extracted_position_count == 77
    assert plan.unique_position_count == 47
    assert plan.gaeb_position_count == 77
    assert plan.matched_position_count == 47
    assert len(plan.material_rows) == 56
    assert plan.material_written_count == 47
    assert plan.material_skipped_count == 9
    assert plan.missing_material_price_count == 9

    first_rows = plan.material_rows[:4]
    assert [row.position_number for row in first_rows] == [
        "01000001",
        "01000002",
        "01000003",
        "01000004",
    ]
    assert [row.material_price for row in first_rows] == [
        Decimal("11.51"),
        Decimal("14.57"),
        Decimal("18.48"),
        Decimal("28.00"),
    ]

    skipped_positions = {
        row.position_number
        for row in plan.material_rows
        if not row.is_ready
    }
    assert skipped_positions == {
        "01000031",
        "01000032",
        "01000034",
        "02000001",
        "02000006",
        "03000001",
        "03000007",
        "03000008",
        "03000016",
    }

    print()
    print("=" * 100)
    print("PRODUCTION OFFER CALCULATION PLAN")
    print("=" * 100)
    print(f"Penka extracted: {plan.extracted_position_count}")
    print(f"Penka unique:    {plan.unique_position_count}")
    print(f"GAEB positions:  {plan.gaeb_position_count}")
    print(f"TAIFUN rows:     {len(plan.material_rows)}")
    print(f"Mat.-EK ready:   {plan.material_written_count}")
    print(f"Mat.-EK skip:    {plan.material_skipped_count}")
from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

GAEB_X83 = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "TestenoudelaStefi.x83"
)


@pytest.mark.integration
def test_real_opp18134_reads_nested_gaeb_positions_directly() -> None:
    assert GAEB_X83.is_file()

    positions = (
        OfferCalculationPlanBuilder
        ._read_nested_gaeb_positions(GAEB_X83)
    )

    print()
    print("=" * 110)
    print("OPP18134 NESTED GAEB READER")
    print("=" * 110)
    print(f"Positions: {len(positions)}")
    print()

    positions_by_group_id = {
        (
            f"{position.title_number}."
            f"{position.item_number}"
        ): position
        for position in positions
    }

    inspected_group_ids = (
        "1.1.1.10",
        "1.2.1.10",
        "2.1.10",
        "3.1.1.10",
    )

    for group_id in inspected_group_ids:
        position = positions_by_group_id[group_id]

        print(
            f"{group_id:<12} | "
            f"title={position.title_number!r:<10} | "
            f"item={position.item_number!r:<6} | "
            f"qty={position.quantity!r:<18} | "
            f"unit={position.unit!r:<8} | "
            f"text={position.short_text!r}"
        )

    print("=" * 110)

    assert len(positions) == 1194

    assert positions_by_group_id["1.1.1.10"].short_text == (
        "Lüftungsgerät RLT Nord"
    )

    assert positions_by_group_id["1.2.1.10"].short_text == (
        "Lüftungsgerät RLT Süd"
    )

    assert positions_by_group_id["2.1.10"].short_text == (
        "Baustelleneinrichtung"
    )

    assert positions_by_group_id["3.1.1.10"].short_text == (
        "Nachweis und Dokumentation"
    )
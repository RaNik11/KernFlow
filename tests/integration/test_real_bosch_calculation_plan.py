from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlan,
)
from nole_smart_assistant.ui.pages.offers.offer_page import (
    OfferTaifunWorker,
)
from taifun.offer_calculation_writer import (
    MaterialPriceRow,
)


def test_offer_taifun_worker_writes_only_ready_rows() -> None:
    plan = OfferCalculationPlan(
        material_rows=(
            MaterialPriceRow(
                position_number="01101",
                material_price=Decimal("32500.00"),
                gaeb_position_index=0,
            ),
            MaterialPriceRow(
                position_number="01102",
                material_price=None,
                gaeb_position_index=1,
            ),
            MaterialPriceRow(
                position_number="01104",
                material_price=Decimal("17600.00"),
                gaeb_position_index=3,
            ),
            MaterialPriceRow(
                position_number="01105",
                material_price=None,
                gaeb_position_index=4,
            ),
        ),
        extracted_position_count=2,
        unique_position_count=2,
        gaeb_position_count=4,
        matched_position_count=2,
        missing_material_price_count=2,
    )

    worker = OfferTaifunWorker(
        plan=plan,
        material_multi=Decimal("1.15"),
        work_time_minutes=Decimal("0.30"),
        wage_group=9,
    )

    with patch(
        "nole_smart_assistant.ui.pages.offers.offer_page."
        "TaifunOfferCalculationWriter"
    ) as writer_class:
        writer = writer_class.return_value
        writer.write.return_value = object()

        worker.run()

    writer.write.assert_called_once()

    kwargs = writer.write.call_args.kwargs
    written_rows = kwargs["material_plan"]

    assert [
        row.position_number
        for row in written_rows
    ] == [
        "01101",
        "01104",
    ]

    assert all(
        row.is_ready
        for row in written_rows
    )

    assert kwargs["material_multi"] == Decimal("1.15")
    assert kwargs["work_time_minutes"] == Decimal("0.30")
    assert kwargs["wage_group"] == 9
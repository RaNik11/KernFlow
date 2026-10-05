from decimal import Decimal

from nole_smart_assistant.domain.models.offer_position import OfferPosition
from nole_smart_assistant.domain.models.penka_position_group import (
    PenkaPositionGroup,
)


def test_calculate_unit_price_with_different_component_quantities() -> None:
    positions = (
        _make_position(
            position_id="3.6.3",
            quantity="6",
            unit_price="211.44",
            total_price="1268.64",
        ),
        _make_position(
            position_id="3.6.4",
            quantity="6",
            unit_price="65.28",
            total_price="391.68",
        ),
        _make_position(
            position_id="3.6.5",
            quantity="6",
            unit_price="19.20",
            total_price="115.20",
        ),
        _make_position(
            position_id="3.6.6",
            quantity="12",
            unit_price="61.44",
            total_price="737.28",
        ),
    )

    group = PenkaPositionGroup(
        group_id="3.6",
        positions=positions,
    )

    assert group.total_price == Decimal("2512.80")
    assert group.calculate_unit_price(
        gaeb_quantity=Decimal("6"),
    ) == Decimal("418.80")


def test_calculate_unit_price_for_round_brandschutzklappe() -> None:
    positions = (
        _make_position(
            position_id="3.7.3",
            quantity="16",
            unit_price="132.24",
            total_price="2115.84",
        ),
        _make_position(
            position_id="3.7.4",
            quantity="16",
            unit_price="61.20",
            total_price="979.20",
        ),
        _make_position(
            position_id="3.7.5",
            quantity="16",
            unit_price="19.20",
            total_price="307.20",
        ),
        _make_position(
            position_id="3.7.6",
            quantity="32",
            unit_price="33.84",
            total_price="1082.88",
        ),
    )

    group = PenkaPositionGroup(
        group_id="3.7",
        positions=positions,
    )

    assert group.total_price == Decimal("4485.12")
    assert group.calculate_unit_price(
        gaeb_quantity=Decimal("16"),
    ) == Decimal("280.32")


def _make_position(
    position_id: str,
    quantity: str,
    unit_price: str,
    total_price: str,
) -> OfferPosition:
    return OfferPosition(
        position_id=position_id,
        article_number="test-article",
        description="Test position",
        quantity=Decimal(quantity),
        unit="St",
        unit_price=Decimal(unit_price),
        total_price=Decimal(total_price),
        page_number=1,
    )
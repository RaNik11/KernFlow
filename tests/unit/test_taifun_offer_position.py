from decimal import Decimal

import pytest

from nole_smart_assistant.domain.models.taifun_offer_position import (
    GaebPositionKey,
    TaifunOfferPosition,
)


def test_gaeb_position_key_builds_full_display_number() -> None:
    key = GaebPositionKey(
        title_number="4",
        item_number="6",
    )

    assert key.display_number == "04.000006"


def test_gaeb_position_key_keeps_different_titles_separate() -> None:
    first_key = GaebPositionKey(
        title_number="01",
        item_number="6",
    )
    second_key = GaebPositionKey(
        title_number="04",
        item_number="6",
    )

    assert first_key != second_key
    assert first_key.display_number == "01.000006"
    assert second_key.display_number == "04.000006"


def test_empty_title_number_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="Titelnummer",
    ):
        GaebPositionKey(
            title_number="   ",
            item_number="1",
        )


def test_empty_item_number_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="Positionsnummer",
    ):
        GaebPositionKey(
            title_number="01",
            item_number="   ",
        )


def test_none_values_mean_do_not_transfer() -> None:
    position = TaifunOfferPosition(
        key=GaebPositionKey(
            title_number="01",
            item_number="1",
        ),
        description="Testposition",
        material_purchase_price=None,
        surcharge_percent=None,
        work_time=None,
        hourly_rate=None,
    )

    assert position.material_purchase_price is None
    assert position.surcharge_percent is None
    assert position.work_time is None
    assert position.hourly_rate is None
    assert position.has_values_for_transfer is False


def test_explicit_zero_is_a_real_transfer_value() -> None:
    position = TaifunOfferPosition(
        key=GaebPositionKey(
            title_number="01",
            item_number="1",
        ),
        description="Testposition",
        material_purchase_price=Decimal("0"),
        surcharge_percent=None,
        work_time=None,
        hourly_rate=None,
    )

    assert position.material_purchase_price == Decimal("0")
    assert position.has_values_for_transfer is True


def test_all_values_are_preserved_without_calculation() -> None:
    position = TaifunOfferPosition(
        key=GaebPositionKey(
            title_number="04",
            item_number="6",
        ),
        description="Lüftungsgerät",
        material_purchase_price=Decimal("123.45"),
        surcharge_percent=Decimal("15"),
        work_time=Decimal("2.5"),
        hourly_rate=Decimal("59.90"),
    )

    assert position.key.display_number == "04.000006"
    assert position.material_purchase_price == Decimal("123.45")
    assert position.surcharge_percent == Decimal("15")
    assert position.work_time == Decimal("2.5")
    assert position.hourly_rate == Decimal("59.90")


@pytest.mark.parametrize(
    ("field_name", "field_value"),
    [
        ("material_purchase_price", Decimal("-1")),
        ("surcharge_percent", Decimal("-1")),
        ("work_time", Decimal("-1")),
        ("hourly_rate", Decimal("-1")),
    ],
)
def test_negative_values_are_rejected(
    field_name: str,
    field_value: Decimal,
) -> None:
    values = {
        "material_purchase_price": None,
        "surcharge_percent": None,
        "work_time": None,
        "hourly_rate": None,
    }
    values[field_name] = field_value

    with pytest.raises(
        ValueError,
        match="darf nicht negativ sein",
    ):
        TaifunOfferPosition(
            key=GaebPositionKey(
                title_number="01",
                item_number="1",
            ),
            description="Testposition",
            **values,
        )


def test_surcharge_above_50_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="größer als 50",
    ):
        TaifunOfferPosition(
            key=GaebPositionKey(
                title_number="01",
                item_number="1",
            ),
            description="Testposition",
            material_purchase_price=None,
            surcharge_percent=Decimal("50.01"),
            work_time=None,
            hourly_rate=None,
        )


def test_work_time_above_9_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="größer als 9",
    ):
        TaifunOfferPosition(
            key=GaebPositionKey(
                title_number="01",
                item_number="1",
            ),
            description="Testposition",
            material_purchase_price=None,
            surcharge_percent=None,
            work_time=Decimal("9.01"),
            hourly_rate=None,
        )

from decimal import Decimal

from nole_smart_assistant.domain.models.taifun_offer_position import (
    GaebPositionKey,
    TaifunOfferPosition,
)


def test_debug_print_position() -> None:
    position = TaifunOfferPosition(
        key=GaebPositionKey(
            title_number="04",
            item_number="6",
        ),
        description="Lüftungsgerät",
        material_purchase_price=Decimal("123.45"),
        surcharge_percent=Decimal("15"),
        work_time=Decimal("2.5"),
        hourly_rate=Decimal("59.90"),
    )

    print()
    print("=" * 70)
    print("TAIFUN OFFER POSITION")
    print("=" * 70)
    print(f"GAEB Position : {position.key.display_number}")
    print(f"Titel         : {position.key.title_number}")
    print(f"Position      : {position.key.item_number}")
    print(f"Beschreibung  : {position.description}")
    print()
    print("Übertragene Werte")
    print("-" * 70)
    print(f"Mat.-EK       : {position.material_purchase_price}")
    print(f"Zuschlag      : {position.surcharge_percent}")
    print(f"Arbeitszeit   : {position.work_time}")
    print(f"Stundenlohn   : {position.hourly_rate}")
    print()
    print(f"Transfer?     : {position.has_values_for_transfer}")
    print("=" * 70)

    assert True



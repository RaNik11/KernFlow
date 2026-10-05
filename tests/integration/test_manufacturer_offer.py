from decimal import Decimal
from pathlib import Path

from nole_smart_assistant.domain.models.manufacturer_offer import (
    ManufacturerOfferDocument,
    ManufacturerOfferGroup,
    ManufacturerOfferItem,
)


def test_manufacturer_offer_document_counts_groups_and_items() -> None:
    document = ManufacturerOfferDocument(
        source_file=Path("offer.pdf"),
        supplier="Example Supplier",
        groups=(
            ManufacturerOfferGroup(
                source_reference="5",
                lv_reference="1.1.20",
                description="Lüftungsgerät",
                items=(
                    ManufacturerOfferItem(
                        source_id="5.1",
                        description="Grundgerät",
                        quantity=Decimal("1"),
                        unit="St",
                        unit_price=Decimal("25804.58"),
                        total_price=Decimal("25804.58"),
                    ),
                    ManufacturerOfferItem(
                        source_id="5.2",
                        description="Regelungszubehör",
                        quantity=Decimal("1"),
                        unit="St",
                        unit_price=Decimal("362.00"),
                        total_price=Decimal("362.00"),
                        is_included=True,
                    ),
                    ManufacturerOfferItem(
                        source_id="5.3",
                        description="Green Steel",
                        quantity=Decimal("1"),
                        unit="St",
                        unit_price=Decimal("369.00"),
                        total_price=Decimal("369.00"),
                        is_optional=True,
                    ),
                ),
            ),
            ManufacturerOfferGroup(
                source_reference="10",
                description="Gerade Kanäle",
                items=(
                    ManufacturerOfferItem(
                        source_id="10.1",
                        description="Gerade Kanäle",
                        quantity=Decimal("90"),
                        unit="m2",
                        unit_price=Decimal("26.00"),
                        total_price=Decimal("2340.00"),
                    ),
                ),
            ),
        ),
    )

    assert document.group_count == 2
    assert document.item_count == 4


def test_manufacturer_offer_item_flags_are_independent() -> None:
    item = ManufacturerOfferItem(
        source_id="1.1.10.3",
        description="Optionale Komponente",
        quantity=Decimal("1"),
        unit="St",
        unit_price=Decimal("262.70"),
        total_price=Decimal("262.70"),
        is_alternative=True,
    )

    assert item.is_alternative is True
    assert item.is_optional is False
    assert item.is_included is False
from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.extractors.price_summary_offer_extractor import (
    PriceSummaryOfferExtractor,
)
from nole_smart_assistant.application.services.offer_structure_detector import (
    OfferStructure,
    OfferStructureDetector,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "input"


@pytest.mark.integration
def test_real_wolf_price_summary_is_extracted_to_manufacturer_offer_document() -> None:
    pdf_file = (
        INPUT_DIR
        / "A_98837703_01.PDF"
    )

    assert pdf_file.is_file(), pdf_file

    extracted_text = PdfReader().read(
        pdf_file
    )

    detection = OfferStructureDetector.detect(
        extracted_text.text
    )

    assert (
        detection.structure
        == OfferStructure.PRICE_SUMMARY
    )

    document = PriceSummaryOfferExtractor().extract(
        extracted_text
    )

    assert document.source_file == pdf_file
    assert document.currency == "EUR"
    assert document.group_count == 1
    assert document.item_count == 4

    group = document.groups[0]

    assert group.lv_reference == "1.1.20"
    assert group.source_reference == "1.1.20"
    assert group.description == "CKL 3300 evo"
    assert group.total_price == Decimal("26548.58")

    base, included, service, optional = group.items

    assert base.description == "CKL 3300 evo"
    assert base.quantity == Decimal("1.0")
    assert base.unit.upper() == "ST"
    assert base.unit_price == Decimal("25804.58")
    assert base.total_price == Decimal("25804.58")
    assert base.is_included is False
    assert base.is_optional is False

    assert included.description.startswith(
        "Regelungszubehör"
    )
    assert included.quantity == Decimal("1.0")
    assert included.unit_price == Decimal("362.00")
    assert included.total_price == Decimal("362.00")
    assert included.is_included is True
    assert included.is_optional is False

    assert service.description == (
        "Inbetriebnahme C Klasse"
    )
    assert service.article_number == "99796"
    assert service.quantity == Decimal("1.0")
    assert service.unit_price == Decimal("744.00")
    assert service.total_price == Decimal("744.00")
    assert service.is_included is False
    assert service.is_optional is False

    assert optional.description.startswith(
        "Green Steel:"
    )
    assert optional.quantity == Decimal("1.0")
    assert optional.unit_price == Decimal("369.00")
    assert optional.total_price == Decimal("369.00")
    assert optional.is_included is False
    assert optional.is_optional is True

    calculated_group_total = sum(
        item.total_price
        for item in group.items
        if (
            item.total_price is not None
            and not item.is_included
            and not item.is_optional
        )
    )

    assert calculated_group_total == Decimal(
        "26548.58"
    )
    assert calculated_group_total == group.total_price
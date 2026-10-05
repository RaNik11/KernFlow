from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.extractors.explicit_lv_offer_extractor import (
    ExplicitLvOfferExtractor,
)
from nole_smart_assistant.application.services.offer_structure_detector import (
    OfferStructure,
    OfferStructureDetector,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "input"


@pytest.mark.integration
def test_real_boesch_offer_is_extracted_to_manufacturer_offer_document() -> None:
    pdf_file = (
        INPUT_DIR
        / "Angebot_IEA MIL-OPTICS_GmbH-Nagold_BOESCH.pdf"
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
        == OfferStructure.EXPLICIT_LV_REFERENCE
    )

    document = ExplicitLvOfferExtractor().extract(
        extracted_text
    )

    assert document.source_file == pdf_file
    assert document.currency == "EUR"
    assert document.group_count == 4
    assert document.item_count == 4

    actual = [
        (
            group.source_reference,
            group.lv_reference,
            group.items[0].unit_price,
            group.items[0].quantity,
        )
        for group in document.groups
    ]

    assert actual == [
        (
            "10.010",
            "1.1.1",
            Decimal("32500.00"),
            Decimal("1.000"),
        ),
        (
            "10.020",
            "1.1.4",
            Decimal("17600.00"),
            Decimal("1.000"),
        ),
        (
            "10.030",
            "1.1.7",
            Decimal("1950.00"),
            Decimal("1.000"),
        ),
        (
            "10.040",
            "1.1.8",
            Decimal("1750.00"),
            Decimal("1.000"),
        ),
    ]

    descriptions = [
        group.description
        for group in document.groups
    ]

    assert descriptions == [
        "Schießstandlüftung",
        "Kompaktlüftungsgerät",
        "Zonenkühler 1",
        "Zonenkühler 2",
    ]
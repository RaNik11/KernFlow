from pathlib import Path
from decimal import Decimal
from nole_smart_assistant.application.extractors.penka_offer_extractor import (
    PenkaOfferExtractor,
)
from nole_smart_assistant.domain.models import extracted_text
from nole_smart_assistant.infrastructure.pdf.pdf_reader import (
    PdfReader,
)

def test_extract_description() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "1.1.1 f06057ea-482d-410e- "
        "Aero-ALUSTRETCH Rohr NW 100, L 5m "
        "3 m 11,51 € 34,53 €"
    )

    description = extractor._extract_description(
        position,
    )

    assert (
        description
        == "Aero-ALUSTRETCH Rohr NW 100, L 5m"
    )


def test_extract_description_with_degrees() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "2.4.1 abc123 "
        "Bogen 90° NW 160 "
        "4 St 18,50 € 74,00 €"
    )

    description = extractor._extract_description(
        position,
    )

    assert description == "Bogen 90° NW 160"


def test_extract_multiline_description() -> None:
    extractor = PenkaOfferExtractor()

    position = """
3.6.1 abc123
Brandschutzklappe 0–90°
mit Federrücklaufantrieb NW 250
6 St 327,60 € 1.965,60 €
"""

    description = extractor._extract_description(
        position,
    )

    assert (
        description
        == (
            "Brandschutzklappe 0–90° "
            "mit Federrücklaufantrieb NW 250"
        )
    )

def test_extract_article_number_from_single_line() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "1.1.1 f06057ea-482d-410e-8aa786a1fea08f46 "
        "Aero-ALUSTRETCH Rohr NW 100 "
        "3 m 11,51 € 34,53 €"
    )

    article_number = extractor._extract_article_number(
        position,
    )

    assert (
        article_number
        == "f06057ea-482d-410e-8aa786a1fea08f46"
    )


def test_extract_article_number_from_wrapped_line() -> None:
    extractor = PenkaOfferExtractor()

    position = """
1.1.1 f06057ea-482d-410e-
8aa7 86a1fea08f46
Aero-ALUSTRETCH Rohr NW 100
3 m 11,51 € 34,53 €
"""

    article_number = extractor._extract_article_number(
        position,
    )

    assert (
        article_number
        == "f06057ea-482d-410e-8aa7"
    )

def test_extract_prices() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "1.1.1 f06057ea-482d-410e- "
        "Aero-ALUSTRETCH Rohr NW 100, L 5m "
        "3 m 11,51 € 34,53 €"
    )

    unit_price, total_price = extractor._extract_prices(
        position,
    )

    assert unit_price == Decimal("11.51")
    assert total_price == Decimal("34.53")


def test_extract_prices_with_thousands_separator() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "3.6.1 Artikelnummer "
        "Brandschutzklappe 16 St "
        "237,30 € 3.796,80 €"
    )

    unit_price, total_price = extractor._extract_prices(
        position,
    )

    assert unit_price == Decimal("237.30")
    assert total_price == Decimal("3796.80")

def test_extract_quantity_and_unit_in_metres() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "1.1.1 f06057ea-482d-410e- "
        "Aero-ALUSTRETCH Rohr NW 100, L 5m "
        "3 m 11,51 € 34,53 €"
    )

    quantity, unit = extractor._extract_quantity_and_unit(
        position,
    )

    assert quantity == Decimal("3")
    assert unit == "m"


def test_extract_quantity_and_unit_in_pieces() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "3.6.1 Artikelnummer "
        "Brandschutzklappe Standardvariante "
        "16 St 237,30 € 3.796,80 €"
    )

    quantity, unit = extractor._extract_quantity_and_unit(
        position,
    )

    assert quantity == Decimal("16")
    assert unit == "St"

def test_split_penka_into_positions() -> None:
    pdf = Path(
        "data/input/Penka_preise.pdf",
    )

    extracted_text = PdfReader().read(
        pdf,
    )

    extractor = PenkaOfferExtractor()

    offer_positions = extractor.extract(
        extracted_text,
    )

    assert len(
        offer_positions,
    ) > 80

    print()

    print(
        f"Gefundene Positionen: {len(offer_positions)}",
    )

    print()

    print(
        offer_positions[0],
    )

def test_extract_position_id() -> None:
    extractor = PenkaOfferExtractor()

    position = """
1.1.1 f06057ea-482d-410e-
8aa7 86a1fea08f46
Aero-ALUSTRETCH Rohr NW 100
3 m
11,51 €
34,53 €
"""

    assert (
        extractor._extract_position_id(
            position,
        )
        == "1.1.1"
    )

def test_normalize_null_characters_from_pdf() -> None:
    extractor = PenkaOfferExtractor()

    raw_text = (
        "1.2.1 c5e5f024\x009c6e-4b8b- "
        "Aero-ALUSTRETCH\x00Rohr NW 125, L \x00 5m "
        "1 m 14,57 € 14,57 €"
    )

    normalized_text = extractor._normalize_text(
        raw_text,
    )

    assert "\x00" not in normalized_text
    assert "c5e5f0249c6e-4b8b-" in normalized_text
    assert "Aero-ALUSTRETCH Rohr" in normalized_text

def test_extract_quantity_and_unit_in_pieces_stk() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "1.31.1 e71becd84cea-4f5c- "
        "Enddeckel NW 125 "
        "3 Stk 1,85 € 5,55 €"
    )

    quantity, unit = extractor._extract_quantity_and_unit(
        position,
    )

    assert quantity == Decimal("3")
    assert unit == "Stk"

def test_extract_position_with_zero_prices() -> None:
    extractor = PenkaOfferExtractor()

    position = (
        "3.16.4 b00396f28e434cfe- "
        "Regler-/Antrieb f. Volumenstromregelung "
        "A006 BELIMO LMV 16 Stk 0 0"
    )

    description = extractor._extract_description(
        position,
    )

    quantity, unit = extractor._extract_quantity_and_unit(
        position,
    )

    unit_price, total_price = extractor._extract_prices(
        position,
    )

    assert description == (
        "Regler-/Antrieb f. Volumenstromregelung "
        "A006 BELIMO LMV"
    )
    assert quantity == Decimal("16")
    assert unit == "Stk"
    assert unit_price == Decimal("0")
    assert total_price == Decimal("0")


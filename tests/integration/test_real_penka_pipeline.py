from pathlib import Path

from nole_smart_assistant.application.extractors.penka_offer_extractor import (
    PenkaOfferExtractor,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import (
    PdfReader,
)


def test_real_penka_pipeline() -> None:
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

    print()

    print(f"Positionen: {len(offer_positions)}")

    print()

    for position in offer_positions:
        print(position)

    assert len(offer_positions) == 93


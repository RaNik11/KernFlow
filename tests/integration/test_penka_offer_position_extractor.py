from decimal import Decimal
from pathlib import Path

from nole_smart_assistant.application.extractors.penka_offer_position_extractor import (
    PenkaOfferPositionExtractor,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PDF_PATH = PROJECT_ROOT / "data" / "input" / "Penka_preise.pdf"


def test_extract_real_penka_positions() -> None:
    extracted_text = PdfReader().read(PDF_PATH)

    positions = PenkaOfferPositionExtractor().extract(
        extracted_text
    )

    print()
    print("=" * 80)
    print("PENKA OFFER POSITIONS")
    print("=" * 80)
    print(f"Positionen: {len(positions)}")
    print("-" * 80)

    for position in positions[:10]:
        print(
            f"{position.title_number}."
            f"{position.item_number} | "
            f"{position.quantity} "
            f"{position.unit} | "
            f"{position.unit_price} EUR | "
            f"{position.description}"
        )

    print("=" * 80)

    position_1_6 = next(
        position
        for position in positions
        if position.title_number == "1"
        and position.item_number == "6"
    )

    assert position_1_6.quantity == Decimal("45")
    assert position_1_6.unit == "m"
    assert position_1_6.unit_price == Decimal("4.08")
    assert position_1_6.total_price == Decimal("183.60")
    assert "Wickelfalzrohr" in position_1_6.description
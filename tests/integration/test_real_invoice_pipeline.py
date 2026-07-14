from pathlib import Path

from nole_smart_assistant.application.extractors.invoice_extractor import (
    InvoiceExtractor,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


def test_real_invoice_pipeline() -> None:
    pdf_path = Path("data/input/Kälberer_2026_05_31.pdf")

    reader = PdfReader()
    extractor = InvoiceExtractor()

    extracted_text = reader.read(pdf_path)

    print()
    print("=" * 80)
    print("RAW EXTRACTED TEXT")
    print("=" * 80)
    print(extracted_text.text)

    normalized_text = extractor._normalizer.normalize(
        extracted_text.text
    )

    print()
    print("=" * 80)
    print("NORMALIZED TEXT")
    print("=" * 80)
    print(normalized_text)

    invoice_number = extractor.extract_invoice_number(
        extracted_text
    )

    print()
    print("=" * 80)
    print("RESULT")
    print("=" * 80)
    print(f"Invoice number: {invoice_number}")

    assert invoice_number


from pathlib import Path

from nole_smart_assistant.application.classifiers.document_classifier import (
    DocumentClassifier,
)
from nole_smart_assistant.domain.enums.document_type import DocumentType
from nole_smart_assistant.domain.models.extracted_text import ExtractedText


def test_detect_invoice() -> None:
    classifier = DocumentClassifier()

    extracted_text = ExtractedText(
        text="Rechnung Nr. RE-2026-001",
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = classifier.classify(extracted_text)

    assert result is DocumentType.INVOICE

def test_detect_invoice_with_spaced_heading() -> None:
    classifier = DocumentClassifier()

    extracted_text = ExtractedText(
        text="R E C H N U N G Nr. S5 - 5406341",
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = classifier.classify(extracted_text)

    assert result is DocumentType.INVOICE
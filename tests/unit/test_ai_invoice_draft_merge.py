from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from nole_smart_assistant.application.extractors.ai_invoice_extractor import (
    AiInvoiceExtractor,
)
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)
from nole_smart_assistant.infrastructure.ai.ai_client import AiClient


class FullReviewAiClient(AiClient):
    """Predictable AI client for testing a full document recheck."""

    def extract_invoice(self, text: str) -> dict[str, Any]:
        return {
            "document_number": "AI-98765",
            "document_date": "2026-07-10",
            "supplier": "Correct Supplier GmbH",
            "amount": "197.96",
        }


def test_ai_rechecks_and_replaces_all_fields() -> None:
    extracted_text = ExtractedText(
        text="Test invoice text",
        source_file=Path("invoice.pdf"),
        page_count=1,
    )

    current_draft = InvoiceDraft(
        pdf_path=Path("invoice.pdf"),
        document_number="RULE-12345",
        document_date=date(2026, 7, 9),
        supplier="Supplier with www.example.com",
        amount=Decimal("31.61"),
    )

    validation_result = InvoiceValidationResult(
        missing_fields=[],
        invalid_fields=["supplier"],
    )

    extractor = AiInvoiceExtractor(
        FullReviewAiClient(),
    )

    improved_draft = extractor.improve_draft(
        extracted_text=extracted_text,
        current_draft=current_draft,
        validation_result=validation_result,
    )

    assert improved_draft.document_number == "AI-98765"
    assert improved_draft.document_date == date(2026, 7, 10)
    assert improved_draft.supplier == "Correct Supplier GmbH"
    assert improved_draft.amount == Decimal("197.96")
    assert improved_draft.pdf_path == Path("invoice.pdf")



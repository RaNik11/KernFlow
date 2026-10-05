from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from nole_smart_assistant.application.services.document_review_service import (
    DocumentReviewService,
)
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)


def test_open_document_returns_document_review() -> None:
    pdf_path = Path("invoice.pdf")

    extracted_text = ExtractedText(
        text="Rechnung",
        page_count=1,
        source_file=pdf_path,
    )

    draft = InvoiceDraft(
        pdf_path=pdf_path,
        document_number="RE-2026-001",
        document_date=date(2026, 7, 21),
        supplier="Müller GmbH",
        amount=Decimal("119.00"),
        description="Materiallieferung",
    )

    validation = InvoiceValidationResult()

    pdf_reader = Mock()
    pdf_reader.read.return_value = extracted_text

    document_processor = Mock()
    document_processor.process_extracted_text.return_value = draft

    validator = Mock()
    validator.validate.return_value = validation

    service = DocumentReviewService(
        pdf_reader=pdf_reader,
        document_processor=document_processor,
        validator=validator,
    )

    review = service.open_document(
        pdf_path,
    )

    assert review.extracted_text == extracted_text
    assert review.draft == draft
    assert review.validation == validation
    assert review.validation.is_valid()

    pdf_reader.read.assert_called_once_with(
        pdf_path,
    )

    document_processor.process_extracted_text.assert_called_once_with(
        extracted_text,
    )

    validator.validate.assert_called_once_with(
        draft,
    )
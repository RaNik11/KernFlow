from datetime import date
from decimal import Decimal
from pathlib import Path

from nole_smart_assistant.application.extractors.ai_invoice_extractor import (
    AiInvoiceExtractor,
)
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.infrastructure.ai.mock_ai_client import (
    MockAiClient,
)


def test_extract_draft_from_ai_result() -> None:
    extracted_text = ExtractedText(
        text="Test invoice text",
        source_file=Path("Frigotechnik.pdf"),
        page_count=1,
    )

    extractor = AiInvoiceExtractor(
        MockAiClient(),
    )

    draft = extractor.extract_draft(extracted_text)

    assert draft.pdf_path == Path("Frigotechnik.pdf")
    assert draft.document_number == "0808363"
    assert draft.document_date == date(2026, 6, 12)
    assert draft.supplier == "Frigotechnik Handels-GmbH"
    assert draft.amount == Decimal("698.78")
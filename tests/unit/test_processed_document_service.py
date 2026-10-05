from datetime import date
from pathlib import Path

from nole_smart_assistant.application.services.processed_document_service import (
    ProcessedDocumentService,
)
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.infrastructure.filesystem.pdf_file_renamer import (
    PdfFileRenamer,
)


def test_rename_verified_document_returns_updated_draft(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "attachment.pdf"
    pdf_path.write_bytes(b"pdf")

    service = ProcessedDocumentService(
        PdfFileRenamer(),
    )

    draft = InvoiceDraft(
        pdf_path=pdf_path,
        supplier="Amazon",
        document_date=date(2026, 7, 16),
        document_number="123",
        description="Bohrer",
    )

    renamed_draft = service.rename_verified_document(
        draft,
    )

    assert renamed_draft.pdf_path.name == (
        "Amazon_2026_07_16.pdf"
    )

    assert renamed_draft.document_number == "123"
    assert renamed_draft.description == "Bohrer"

    assert renamed_draft.pdf_path.exists()
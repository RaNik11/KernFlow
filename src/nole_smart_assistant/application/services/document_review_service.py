from pathlib import Path

from nole_smart_assistant.application.services.document_processor import (
    DocumentProcessor,
)
from nole_smart_assistant.application.validators.invoice_draft_validator import (
    InvoiceDraftValidator,
)
from nole_smart_assistant.domain.models.document_review import (
    DocumentReview,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import (
    PdfReader,
)


class DocumentReviewService:
    def __init__(
        self,
        pdf_reader: PdfReader,
        document_processor: DocumentProcessor,
        validator: InvoiceDraftValidator,
    ) -> None:
        self._pdf_reader = pdf_reader
        self._document_processor = document_processor
        self._validator = validator

    def open_document(
        self,
        pdf_path: Path,
    ) -> DocumentReview:
        extracted_text = self._pdf_reader.read(
            pdf_path,
        )

        draft = self._document_processor.process_extracted_text(
            extracted_text,
        )

        validation = self._validator.validate(
            draft,
        )

        return DocumentReview(
            extracted_text=extracted_text,
            draft=draft,
            validation=validation,
        )
from pathlib import Path

from nole_smart_assistant.application.classifiers.document_classifier import (
    DocumentClassifier,
)
from nole_smart_assistant.application.extractors.invoice_extractor import (
    InvoiceExtractor,
)
from nole_smart_assistant.domain.enums.document_type import DocumentType
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


class DocumentProcessor:
    """
    Coordinates PDF processing.

    Reads a PDF, determines its document type
    and creates an InvoiceDraft.
    """

    def __init__(
        self,
        pdf_reader: PdfReader,
        document_classifier: DocumentClassifier,
        invoice_extractor: InvoiceExtractor,
    ) -> None:
        self._pdf_reader = pdf_reader
        self._document_classifier = document_classifier
        self._invoice_extractor = invoice_extractor

    def process(
        self,
        pdf_path: Path,
    ) -> InvoiceDraft:
        """
        Read and process a PDF file.
        """
        self._validate_pdf_path(pdf_path)

        extracted_text = self._pdf_reader.read(
            pdf_path,
        )

        return self.process_extracted_text(
            extracted_text,
        )

    def process_extracted_text(
            self,
            extracted_text: ExtractedText,
    ) -> InvoiceDraft:
        document_type = self._document_classifier.classify(
            extracted_text,
        )

        if document_type is not DocumentType.INVOICE:
            raise ValueError(
                "Only invoice documents are currently supported. "
                f"Detected document type: {document_type.value}"
            )

        return self._invoice_extractor.extract_draft(
            extracted_text,
        )

    @staticmethod
    def _validate_pdf_path(
        pdf_path: Path,
    ) -> None:
        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF file was not found: {pdf_path}"
            )

        if not pdf_path.is_file():
            raise ValueError(
                f"The provided path is not a file: {pdf_path}"
            )

        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"The selected file is not a PDF: {pdf_path.name}"
            )


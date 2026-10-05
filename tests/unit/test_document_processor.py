from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from nole_smart_assistant.application.services.document_processor import (
    DocumentProcessor,
)
from nole_smart_assistant.domain.enums.document_type import DocumentType
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft


def test_process_creates_invoice_draft(
    tmp_path,
) -> None:
    pdf_path = tmp_path / "invoice.pdf"
    pdf_path.write_bytes(b"%PDF-1.4")

    extracted_text = ExtractedText(
        text="Rechnung",
        page_count=1,
        source_file=pdf_path,
    )

    expected_draft = InvoiceDraft(
        pdf_path=pdf_path,
        document_number="RE-2026-001",
        document_date=date(2026, 7, 21),
        supplier="Müller GmbH",
        amount=Decimal("119.00"),
        description="Materiallieferung",
    )

    pdf_reader = Mock()
    pdf_reader.read.return_value = extracted_text

    document_classifier = Mock()
    document_classifier.classify.return_value = DocumentType.INVOICE

    invoice_extractor = Mock()
    invoice_extractor.extract_draft.return_value = expected_draft

    processor = DocumentProcessor(
        pdf_reader=pdf_reader,
        document_classifier=document_classifier,
        invoice_extractor=invoice_extractor,
    )

    draft = processor.process(pdf_path)

    assert draft == expected_draft
    assert draft.is_complete()

    pdf_reader.read.assert_called_once_with(pdf_path)
    document_classifier.classify.assert_called_once_with(
        extracted_text,
    )
    invoice_extractor.extract_draft.assert_called_once_with(
        extracted_text,
    )
    invoice_extractor.extract.assert_not_called()


def test_process_extracted_text_creates_invoice_draft() -> None:
    pdf_path = Path("invoice.pdf")

    extracted_text = ExtractedText(
        text="Rechnung",
        page_count=1,
        source_file=pdf_path,
    )

    expected_draft = InvoiceDraft(
        pdf_path=pdf_path,
        document_number="RE-2026-002",
        document_date=date(2026, 7, 21),
        supplier="NOLE Test Supplier GmbH",
        amount=Decimal("250.50"),
        description="Testrechnung",
    )

    pdf_reader = Mock()

    document_classifier = Mock()
    document_classifier.classify.return_value = DocumentType.INVOICE

    invoice_extractor = Mock()
    invoice_extractor.extract_draft.return_value = expected_draft

    processor = DocumentProcessor(
        pdf_reader=pdf_reader,
        document_classifier=document_classifier,
        invoice_extractor=invoice_extractor,
    )

    draft = processor.process_extracted_text(
        extracted_text,
    )

    assert draft == expected_draft

    pdf_reader.read.assert_not_called()
    document_classifier.classify.assert_called_once_with(
        extracted_text,
    )
    invoice_extractor.extract_draft.assert_called_once_with(
        extracted_text,
    )
    invoice_extractor.extract.assert_not_called()


def test_process_raises_error_when_pdf_does_not_exist() -> None:
    pdf_reader = Mock()
    document_classifier = Mock()
    invoice_extractor = Mock()

    processor = DocumentProcessor(
        pdf_reader=pdf_reader,
        document_classifier=document_classifier,
        invoice_extractor=invoice_extractor,
    )

    missing_pdf_path = Path("missing_invoice.pdf")

    with pytest.raises(
        FileNotFoundError,
        match="PDF file was not found",
    ):
        processor.process(missing_pdf_path)

    pdf_reader.read.assert_not_called()
    document_classifier.classify.assert_not_called()
    invoice_extractor.extract_draft.assert_not_called()
    invoice_extractor.extract.assert_not_called()


def test_process_raises_error_when_file_is_not_pdf(
    tmp_path,
) -> None:
    text_file_path = tmp_path / "invoice.txt"
    text_file_path.write_text(
        "Rechnung",
        encoding="utf-8",
    )

    pdf_reader = Mock()
    document_classifier = Mock()
    invoice_extractor = Mock()

    processor = DocumentProcessor(
        pdf_reader=pdf_reader,
        document_classifier=document_classifier,
        invoice_extractor=invoice_extractor,
    )

    with pytest.raises(
        ValueError,
        match="The selected file is not a PDF",
    ):
        processor.process(text_file_path)

    pdf_reader.read.assert_not_called()
    document_classifier.classify.assert_not_called()
    invoice_extractor.extract_draft.assert_not_called()
    invoice_extractor.extract.assert_not_called()


def test_process_rejects_non_invoice_document(
    tmp_path,
) -> None:
    pdf_path = tmp_path / "offer.pdf"
    pdf_path.write_bytes(b"%PDF-1.4")

    extracted_text = ExtractedText(
        text="Angebot",
        page_count=1,
        source_file=pdf_path,
    )

    pdf_reader = Mock()
    pdf_reader.read.return_value = extracted_text

    document_classifier = Mock()
    document_classifier.classify.return_value = DocumentType.OFFER

    invoice_extractor = Mock()

    processor = DocumentProcessor(
        pdf_reader=pdf_reader,
        document_classifier=document_classifier,
        invoice_extractor=invoice_extractor,
    )

    with pytest.raises(
        ValueError,
        match="Only invoice documents are currently supported",
    ):
        processor.process(pdf_path)

    pdf_reader.read.assert_called_once_with(pdf_path)
    document_classifier.classify.assert_called_once_with(
        extracted_text,
    )
    invoice_extractor.extract_draft.assert_not_called()
    invoice_extractor.extract.assert_not_called()


def test_process_raises_error_when_path_is_directory(
    tmp_path,
) -> None:
    directory_path = tmp_path / "documents"
    directory_path.mkdir()

    pdf_reader = Mock()
    document_classifier = Mock()
    invoice_extractor = Mock()

    processor = DocumentProcessor(
        pdf_reader=pdf_reader,
        document_classifier=document_classifier,
        invoice_extractor=invoice_extractor,
    )

    with pytest.raises(
        ValueError,
        match="The provided path is not a file",
    ):
        processor.process(directory_path)

    pdf_reader.read.assert_not_called()
    document_classifier.classify.assert_not_called()
    invoice_extractor.extract_draft.assert_not_called()
    invoice_extractor.extract.assert_not_called()
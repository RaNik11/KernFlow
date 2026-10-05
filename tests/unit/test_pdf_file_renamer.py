from datetime import date
from pathlib import Path

from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.infrastructure.filesystem.pdf_file_renamer import (
    PdfFileRenamer,
)


def test_generate_target_path_uses_supplier_and_date(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "attachment.pdf"
    pdf_path.write_bytes(b"pdf")

    draft = InvoiceDraft(
        pdf_path=pdf_path,
        supplier="Müller GmbH",
        document_date=date(2026, 7, 16),
    )

    renamer = PdfFileRenamer()

    target_path = renamer.generate_target_path(
        draft,
    )

    assert target_path == (
        tmp_path / "Müller_GmbH_2026_07_16.pdf"
    )


def test_generate_target_path_adds_counter_for_duplicates(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "attachment.pdf"
    pdf_path.write_bytes(b"pdf")

    existing_file = tmp_path / "Amazon_2026_07_16.pdf"
    existing_file.write_bytes(b"existing")

    draft = InvoiceDraft(
        pdf_path=pdf_path,
        supplier="Amazon",
        document_date=date(2026, 7, 16),
    )

    renamer = PdfFileRenamer()

    target_path = renamer.generate_target_path(
        draft,
    )

    assert target_path == (
        tmp_path / "Amazon_2026_07_16_1.pdf"
    )


def test_rename_moves_pdf_to_generated_filename(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "invoice.pdf"
    pdf_path.write_bytes(b"pdf")

    draft = InvoiceDraft(
        pdf_path=pdf_path,
        supplier="Würth Industrie Service GmbH",
        document_date=date(2026, 5, 18),
    )

    renamer = PdfFileRenamer()

    renamed_path = renamer.rename(
        draft,
    )

    assert renamed_path.exists()
    assert not pdf_path.exists()
    assert renamed_path.name == (
        "Würth_Industrie_Service_GmbH_2026_05_18.pdf"
    )


def test_invalid_windows_characters_are_removed(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "invoice.pdf"
    pdf_path.write_bytes(b"pdf")

    draft = InvoiceDraft(
        pdf_path=pdf_path,
        supplier='Test:/Firma*?"<>| GmbH',
        document_date=date(2026, 7, 16),
    )

    renamer = PdfFileRenamer()

    target_path = renamer.generate_target_path(
        draft,
    )

    assert target_path.name == (
        "TestFirma_GmbH_2026_07_16.pdf"
    )
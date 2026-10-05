from pathlib import Path

import pytest

from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


def test_pdf_reader_rejects_missing_file() -> None:
    reader = PdfReader()

    with pytest.raises(
        FileNotFoundError,
        match="PDF document does not exist",
    ):
        reader.read(Path("data/input/missing.pdf"))


def test_pdf_reader_rejects_non_pdf_file(tmp_path: Path) -> None:
    text_file = tmp_path / "document.txt"
    text_file.write_text("Test document", encoding="utf-8")

    reader = PdfReader()

    with pytest.raises(
        ValueError,
        match="Expected a PDF document",
    ):
        reader.read(text_file)


def test_read_preserves_page_texts() -> None:
    pdf = Path(
        "data/input/Penka_preise.pdf",
    )

    extracted_text = PdfReader().read(
        pdf,
    )

    assert extracted_text.page_count > 1

    assert len(
        extracted_text.pages,
    ) == extracted_text.page_count

    assert all(
        page.strip()
        for page in extracted_text.pages
    )

    assert (
        extracted_text.pages[0]
        in extracted_text.text
    )

    assert (
        extracted_text.pages[-1]
        in extracted_text.text
    )


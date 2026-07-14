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

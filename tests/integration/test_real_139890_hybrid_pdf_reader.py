from __future__ import annotations

from pathlib import Path
import re

import pytest

from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "data" / "input" / "Angebot 139890.pdf"

OZ_PATTERN = re.compile(
    r"\b\d{1,2}(?:\.\d{1,4}){3}\b"
)


@pytest.mark.integration
@pytest.mark.real_data
def test_real_139890_hybrid_pdf_reader_recovers_visual_oz() -> None:
    assert PDF.is_file(), PDF

    result = PdfReader(
        ocr_mode="always",
        ocr_languages="deu+eng",
        ocr_resolution=300,
        ocr_min_confidence=20.0,
        strict_ocr=True,
    ).read(PDF)

    oz_values = OZ_PATTERN.findall(result.text)

    print()
    print("=" * 120)
    print("HYBRID PDF READER - VISUAL OZ")
    print("=" * 120)
    print("Pages:", result.page_count)
    print("Text length:", len(result.text))
    print("OZ count:", len(oz_values))

    for value in oz_values[:100]:
        print(value)

    print("=" * 120)

    assert result.page_count == 29
    assert len(result.text) > 49_455
    assert oz_values
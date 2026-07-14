from pathlib import Path

from nole_smart_assistant.domain.models.extracted_text import ExtractedText


def test_extracted_text_is_not_empty() -> None:
    result = ExtractedText(
        text="Rechnung RE-2026-001",
        page_count=1,
        source_file=Path("data/input/rechnung.pdf"),
    )

    assert result.is_empty() is False


def test_extracted_text_is_empty_for_whitespace() -> None:
    result = ExtractedText(
        text="   \n\t",
        page_count=1,
        source_file=Path("data/input/rechnung.pdf"),
    )

    assert result.is_empty() is True
from pathlib import Path

from nole_smart_assistant.infrastructure.ai.ai_result_cache import (
    AiResultCache,
)


def test_ai_result_cache_stores_and_reads_result(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "invoice.pdf"
    pdf_path.write_bytes(
        b"test pdf content",
    )

    cache = AiResultCache(
        tmp_path / "cache",
    )

    expected_result = {
        "document_number": "RE-123",
        "document_date": "2026-07-16",
        "supplier": "Muster GmbH",
        "amount": "125.50",
        "description": "Bohrer,Schrauben",
    }

    cache.set(
        pdf_path,
        expected_result,
    )

    cached_result = cache.get(
        pdf_path,
    )

    assert cached_result == expected_result


def test_ai_result_cache_returns_none_for_unknown_pdf(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "invoice.pdf"
    pdf_path.write_bytes(
        b"unknown pdf",
    )

    cache = AiResultCache(
        tmp_path / "cache",
    )

    assert cache.get(pdf_path) is None

    
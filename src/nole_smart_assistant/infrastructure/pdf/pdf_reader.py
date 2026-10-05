from pathlib import Path

import pdfplumber

from nole_smart_assistant.domain.models.extracted_text import ExtractedText


class PdfReadError(Exception):
    """Raised when a PDF document cannot be read."""


class PdfReader:
    """Extracts text from text-based PDF documents."""

    def read(
        self,
        pdf_path: Path,
    ) -> ExtractedText:
        self._validate_path(
            pdf_path,
        )

        try:
            with pdfplumber.open(
                pdf_path,
            ) as pdf:
                pages_text = tuple(
                    page.extract_text() or ""
                    for page in pdf.pages
                )

        except Exception as exc:
            raise PdfReadError(
                f"Failed to read PDF document: {pdf_path}"
            ) from exc

        text = "\n\n".join(
            pages_text,
        ).strip()

        return ExtractedText(
            text=text,
            page_count=len(pages_text),
            source_file=pdf_path,
            pages=pages_text,
        )

    @staticmethod
    def _validate_path(
        pdf_path: Path,
    ) -> None:
        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF document does not exist: {pdf_path}"
            )

        if not pdf_path.is_file():
            raise ValueError(
                f"PDF path is not a file: {pdf_path}"
            )

        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"Expected a PDF document: {pdf_path}"
            )
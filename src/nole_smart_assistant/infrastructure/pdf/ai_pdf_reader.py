from __future__ import annotations

import base64
from pathlib import Path

from openai import OpenAI


class AiPdfReadError(Exception):
    """Raised when a PDF document cannot be read by AI."""


class AiPdfReader:
    def __init__(
        self,
        client: OpenAI,
        *,
        model: str = "gpt-5.5",
    ) -> None:
        self._client = client
        self._model = model

    def read(
        self,
        pdf_path: Path,
        *,
        instruction: str,
    ) -> str:
        pdf_path = Path(pdf_path)

        self._validate_path(pdf_path)

        try:
            pdf_bytes = pdf_path.read_bytes()
        except OSError as exc:
            raise AiPdfReadError(
                f"Failed to read PDF: {pdf_path}"
            ) from exc

        encoded_pdf = base64.b64encode(
            pdf_bytes
        ).decode("ascii")

        try:
            response = self._client.responses.create(
                model=self._model,
                input=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "input_file",
                                "filename": pdf_path.name,
                                "file_data": (
                                    "data:application/pdf;base64,"
                                    f"{encoded_pdf}"
                                ),
                            },
                            {
                                "type": "input_text",
                                "text": instruction,
                            },
                        ],
                    }
                ],
            )
        except Exception as exc:
            raise AiPdfReadError(
                f"AI failed to read PDF: {pdf_path}"
            ) from exc

        text = response.output_text.strip()

        if not text:
            raise AiPdfReadError(
                f"AI returned empty result: {pdf_path}"
            )

        return text

    @staticmethod
    def _validate_path(pdf_path: Path) -> None:
        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF does not exist: {pdf_path}"
            )

        if not pdf_path.is_file():
            raise ValueError(
                f"PDF path is not a file: {pdf_path}"
            )

        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"Expected PDF file: {pdf_path}"
            )
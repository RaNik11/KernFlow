from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Document:
    document_number: str
    document_date: date
    pdf_path: Path

    def __post_init__(self) -> None:
        if not self.document_number.strip():
            raise ValueError("Document number cannot be empty.")

        if self.pdf_path.suffix.lower() != ".pdf":
            raise ValueError("Document must be a PDF file.")
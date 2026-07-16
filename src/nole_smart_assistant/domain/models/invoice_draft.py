from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True)
class InvoiceDraft:
    pdf_path: Path
    document_number: str | None = None
    document_date: date | None = None
    supplier: str | None = None
    amount: Decimal | None = None
    description: str | None = None

    def missing_fields(self) -> list[str]:
        missing: list[str] = []

        if not self.document_number:
            missing.append("document_number")

        if not self.document_date:
            missing.append("document_date")

        if not self.supplier:
            missing.append("supplier")

        if self.amount is None:
            missing.append("amount")

        if not self.description:
            missing.append("description")

        return missing

    def is_complete(self) -> bool:
        return not self.missing_fields()
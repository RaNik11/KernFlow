from dataclasses import dataclass
from decimal import Decimal

from nole_smart_assistant.domain.models.document import Document


@dataclass(frozen=True)
class Invoice(Document):
    supplier: str
    amount: Decimal
    project: str | None = None
    cost_center: str | None = None

    def __post_init__(self) -> None:
        super().__post_init__()

        if not self.supplier.strip():
            raise ValueError("Supplier cannot be empty.")

        if self.amount <= Decimal("0"):
            raise ValueError("Invoice amount must be greater than zero.")
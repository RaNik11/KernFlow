from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class GaebItem:
    index: int
    rno_part: str
    quantity: Decimal
    unit: str
    description: str
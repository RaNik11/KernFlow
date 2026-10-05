from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class OfferPosition:
    """Eine Position aus einem Herstellerangebot."""

    position_id: str
    article_number: str
    description: str
    quantity: Decimal
    unit: str
    unit_price: Decimal
    total_price: Decimal
    page_number: int
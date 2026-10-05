from dataclasses import dataclass
from decimal import Decimal

from nole_smart_assistant.domain.models.offer_position import OfferPosition


@dataclass(frozen=True)
class PenkaPositionGroup:
    group_id: str
    positions: tuple[OfferPosition, ...]

    def __post_init__(self) -> None:
        if not self.group_id.strip():
            raise ValueError("group_id must not be empty.")

        if not self.positions:
            raise ValueError("positions must not be empty.")

    @property
    def total_price(self) -> Decimal:
        return sum(
            (position.total_price for position in self.positions),
            start=Decimal("0"),
        )

    def calculate_unit_price(
        self,
        gaeb_quantity: Decimal,
    ) -> Decimal:
        if gaeb_quantity <= Decimal("0"):
            raise ValueError("gaeb_quantity must be greater than zero.")

        return self.total_price / gaeb_quantity
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class GaebPosition:
    position_id: str
    description: str
    quantity: Decimal
    unit: str

    material_unit_price: Decimal = Decimal("0.00")
    labor_unit_price: Decimal = Decimal("0.00")
    equipment_unit_price: Decimal = Decimal("0.00")
    other_unit_price: Decimal = Decimal("0.00")

    @property
    def calculated_unit_price(self) -> Decimal:
        return (
            self.material_unit_price
            + self.labor_unit_price
            + self.equipment_unit_price
            + self.other_unit_price
        )

    @property
    def calculated_total_price(self) -> Decimal:
        return self.quantity * self.calculated_unit_price
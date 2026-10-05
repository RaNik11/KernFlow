from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ManufacturerOfferItem:
    source_id: str | None
    description: str
    quantity: Decimal
    unit: str
    unit_price: Decimal | None = None
    total_price: Decimal | None = None
    article_number: str | None = None
    is_optional: bool = False
    is_alternative: bool = False
    is_included: bool = False


@dataclass(frozen=True, slots=True)
class ManufacturerOfferGroup:
    source_reference: str
    description: str
    items: tuple[ManufacturerOfferItem, ...]
    lv_reference: str | None = None
    total_price: Decimal | None = None
    is_unavailable: bool = False


@dataclass(frozen=True, slots=True)
class ManufacturerOfferDocument:
    source_file: Path
    groups: tuple[ManufacturerOfferGroup, ...]
    supplier: str | None = None
    currency: str = "EUR"

    @property
    def group_count(self) -> int:
        return len(self.groups)

    @property
    def item_count(self) -> int:
        return sum(
            len(group.items)
            for group in self.groups
        )
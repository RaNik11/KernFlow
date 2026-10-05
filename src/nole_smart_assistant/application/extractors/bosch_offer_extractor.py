from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal


_BOSCH_POSITION_PATTERN = re.compile(
    r"(?m)^"
    r"(?P<offer_position>\d+(?:\.\d+)+)\s+"
    r"LV-Position:\s*"
    r"(?P<lv_position>\d+(?:\.\d+)+)"
    r"\.?\s+"
    r"(?P<quantity>\d+(?:[.,]\d+)?)\s+"
    r"(?P<unit_price>\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})"
    r"\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class BoschOfferPosition:
    offer_position: str
    lv_position: str
    quantity: Decimal
    unit_price: Decimal


class BoschOfferExtractor:
    @staticmethod
    def supports(text: str) -> bool:
        normalized = str(text or "").casefold()

        has_bosch_identity = (
            "walter bösch gmbh" in normalized
            or "walter boesch gmbh" in normalized
            or "boesch.at" in normalized
        )

        return (
            has_bosch_identity
            and "lv-position:" in normalized
        )

    def extract(
        self,
        extracted_text,
    ) -> list[BoschOfferPosition]:
        text = (
            extracted_text.text
            if hasattr(extracted_text, "text")
            else str(extracted_text)
        )

        return self.extract_text(text)

    def extract_text(
        self,
        text: str,
    ) -> list[BoschOfferPosition]:
        normalized_text = (
            str(text or "")
            .replace("\u00a0", " ")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )

        positions: list[BoschOfferPosition] = []

        for match in _BOSCH_POSITION_PATTERN.finditer(
            normalized_text
        ):
            positions.append(
                BoschOfferPosition(
                    offer_position=(
                        match.group("offer_position").strip()
                    ),
                    lv_position=self._normalize_lv_position(
                        match.group("lv_position")
                    ),
                    quantity=self._parse_decimal(
                        match.group("quantity")
                    ),
                    unit_price=self._parse_decimal(
                        match.group("unit_price")
                    ),
                )
            )

        return positions

    def build_price_map(
        self,
        positions: list[BoschOfferPosition],
    ) -> dict[str, Decimal]:
        price_map: dict[str, Decimal] = {}

        for position in positions:
            current = price_map.get(
                position.lv_position
            )

            if (
                current is not None
                and current != position.unit_price
            ):
                raise ValueError(
                    "Bösch-Angebot enthält mehrere "
                    "unterschiedliche Preise für "
                    f"LV-Position {position.lv_position}: "
                    f"{current} und {position.unit_price}."
                )

            price_map[
                position.lv_position
            ] = position.unit_price

        return price_map

    @staticmethod
    def _normalize_lv_position(
        value: str,
    ) -> str:
        return ".".join(
            str(int(part))
            for part in value.strip().split(".")
            if part.strip()
        )

    @staticmethod
    def _parse_decimal(
        raw_value: str,
    ) -> Decimal:
        return Decimal(
            raw_value
            .strip()
            .replace(".", "")
            .replace(",", ".")
        )
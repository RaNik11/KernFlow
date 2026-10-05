import re
from dataclasses import dataclass
from decimal import Decimal

from nole_smart_assistant.domain.models.extracted_text import ExtractedText


@dataclass(frozen=True)
class PenkaOfferPosition:
    title_number: str
    item_number: str
    description: str
    quantity: Decimal
    unit: str
    unit_price: Decimal
    total_price: Decimal


class PenkaOfferPositionExtractor:
    _POSITION_PATTERN = re.compile(
        r"""
        ^(?P<title>\d+)\.(?P<item>\d+)\.\d+
        \s+
        (?P<body>.+?)
        \s+
        (?P<quantity>\d+(?:[.,]\d+)?)
        \s+
        (?P<unit>m²|m³|m|St|kg|h)
        \s+
        (?P<unit_price>\d+(?:\.\d{3})*,\d{2})
        \s*€
        \s+
        (?P<total_price>\d+(?:\.\d{3})*,\d{2})
        \s*€
        $
        """,
        re.MULTILINE | re.VERBOSE,
    )

    def extract(
        self,
        extracted_text: ExtractedText,
    ) -> tuple[PenkaOfferPosition, ...]:
        positions: list[PenkaOfferPosition] = []

        for match in self._POSITION_PATTERN.finditer(extracted_text.text):
            body = match.group("body")
            description = self._extract_description(body)

            positions.append(
                PenkaOfferPosition(
                    title_number=match.group("title"),
                    item_number=match.group("item"),
                    description=description,
                    quantity=self._parse_decimal(match.group("quantity")),
                    unit=match.group("unit"),
                    unit_price=self._parse_decimal(
                        match.group("unit_price")
                    ),
                    total_price=self._parse_decimal(
                        match.group("total_price")
                    ),
                )
            )

        return tuple(positions)

    @staticmethod
    def _extract_description(body: str) -> str:
        parts = body.split()

        description_start = 1

        while (
            description_start < len(parts)
            and PenkaOfferPositionExtractor._looks_like_article_id(
                parts[description_start]
            )
        ):
            description_start += 1

        return " ".join(parts[description_start:]).strip()

    @staticmethod
    def _looks_like_article_id(value: str) -> bool:
        return bool(
            re.fullmatch(
                r"[A-Fa-f0-9-]{4,}",
                value,
            )
        )

    @staticmethod
    def _parse_decimal(value: str) -> Decimal:
        normalized_value = (
            value
            .replace(".", "")
            .replace(",", ".")
        )

        return Decimal(normalized_value)
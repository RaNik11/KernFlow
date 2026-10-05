from __future__ import annotations

import re
from decimal import Decimal

from nole_smart_assistant.domain.models.manufacturer_offer import (
    ManufacturerOfferDocument,
    ManufacturerOfferGroup,
    ManufacturerOfferItem,
)


class LvGroupWithArticlesOfferExtractor:
    """
    Extracts manufacturer offers structured as:

        ( 1.1.20 ) Angebotsposition 20 ...
        130 ARTICLE 1 Stück 493,44 493,44

    A group may contain multiple articles, optional articles,
    or be explicitly unavailable.
    """

    _GROUP_START_PATTERN = re.compile(
        r"(?m)^\s*"
        r"\(\s*(?P<lv_reference>\d+(?:\.\d+)+)\s*\)"
    )

    _OFFER_POSITION_PATTERN = re.compile(
        r"Angebotsposition\s+\d+(?:\s+bis\s+\d+)?\s*(?P<description>.*)",
        re.IGNORECASE,
    )

    _ITEM_PATTERN = re.compile(
        r"(?m)^\s*"
        r"(?P<source_id>\d+)\s+"
        r"(?P<article_number>\S+)\s+"
        r"(?P<quantity>\d+(?:[.,]\d+)?)\s+"
        r"(?P<unit>Stück|Stk|St|Meter|m|kg|Psch)\s+"
        r"(?P<unit_price>\d{1,3}(?:\.\d{3})*,\d{2})\s+"
        r"(?P<total_price>\d{1,3}(?:\.\d{3})*,\d{2})"
        r"\s*$",
        re.IGNORECASE,
    )

    _OPTIONAL_MARKER = "optional bieten wir ihnen an:"
    _UNAVAILABLE_MARKER = (
        "diese ausschreibungsposition können wir ihnen nicht anbieten."
    )

    def extract(self, extracted_text) -> ManufacturerOfferDocument:
        text = self._normalize_text(
            extracted_text.text
            if hasattr(extracted_text, "text")
            else str(extracted_text)
        )

        group_starts = list(
            self._GROUP_START_PATTERN.finditer(text)
        )

        if not group_starts:
            raise ValueError(
                "No LV groups with articles found."
            )

        groups: list[ManufacturerOfferGroup] = []

        for index, group_match in enumerate(group_starts):
            block_start = group_match.start()
            block_end = (
                group_starts[index + 1].start()
                if index + 1 < len(group_starts)
                else len(text)
            )

            block = text[block_start:block_end]
            lv_reference = self._normalize_lv_reference(
                group_match.group("lv_reference")
            )

            description = self._extract_group_description(
                block
            )
            is_unavailable = (
                self._UNAVAILABLE_MARKER
                in block.casefold()
            )

            items = self._extract_items(
                block
            )

            groups.append(
                ManufacturerOfferGroup(
                    source_reference=lv_reference,
                    lv_reference=lv_reference,
                    description=description,
                    items=items,
                    is_unavailable=is_unavailable,
                )
            )

        return ManufacturerOfferDocument(
            source_file=extracted_text.source_file,
            groups=tuple(groups),
            currency="EUR",
        )

    @classmethod
    def _extract_items(
        cls,
        block: str,
    ) -> tuple[ManufacturerOfferItem, ...]:
        matches = list(
            cls._ITEM_PATTERN.finditer(block)
        )

        items: list[ManufacturerOfferItem] = []

        for index, match in enumerate(matches):
            previous_end = (
                matches[index - 1].end()
                if index > 0
                else 0
            )

            prefix = block[
                previous_end:match.start()
            ]

            is_optional = (
                cls._OPTIONAL_MARKER
                in prefix.casefold()
            )

            next_start = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(block)
            )

            item_block = block[
                match.end():next_start
            ]

            description = cls._extract_item_description(
                item_block
            )

            items.append(
                ManufacturerOfferItem(
                    source_id=match.group("source_id"),
                    article_number=match.group(
                        "article_number"
                    ),
                    description=description,
                    quantity=cls._parse_decimal(
                        match.group("quantity")
                    ),
                    unit=match.group("unit"),
                    unit_price=cls._parse_decimal(
                        match.group("unit_price")
                    ),
                    total_price=cls._parse_decimal(
                        match.group("total_price")
                    ),
                    is_optional=is_optional,
                )
            )

        return tuple(items)

    @classmethod
    def _extract_group_description(
        cls,
        block: str,
    ) -> str:
        match = cls._OFFER_POSITION_PATTERN.search(
            block
        )

        if match is None:
            return ""

        return " ".join(
            match.group("description").split()
        )

    @staticmethod
    def _extract_item_description(
        block: str,
    ) -> str:
        for raw_line in block.splitlines():
            line = " ".join(raw_line.split())

            if not line:
                continue

            lower = line.casefold()

            if lower == "optional bieten wir ihnen an:":
                continue

            if line.startswith("("):
                break

            if line.startswith("Angebot "):
                continue

            if line.startswith("Pfeiffer & May "):
                continue

            if line.startswith("Pos. Artikel "):
                continue

            return line

        return ""

    @staticmethod
    def _normalize_text(text: str) -> str:
        return (
            text.replace("\x00", "-")
            .replace("\ufffe", "-")
            .replace("\u00a0", " ")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )

    @staticmethod
    def _normalize_lv_reference(value: str) -> str:
        return ".".join(
            str(int(part))
            for part in value.split(".")
        )

    @staticmethod
    def _parse_decimal(value: str) -> Decimal:
        normalized = (
            value.strip()
            .replace(".", "")
            .replace(",", ".")
        )
        return Decimal(normalized)
from __future__ import annotations

import re
from decimal import Decimal

from nole_smart_assistant.domain.models.manufacturer_offer import (
    ManufacturerOfferDocument,
    ManufacturerOfferGroup,
    ManufacturerOfferItem,
)


class PriceSummaryOfferExtractor:
    """
    Extracts configuration-style price summaries.

    Example structure:

        / 1.1.20 CKL 3300 evo
        ...
        1,0 ST Netto 25.804,58 25.804,58

        (inklusive) Regelungszubehör, ...
        1,0 ST Netto 362,00 (362,00) i

        Inbetriebnahme C Klasse
        99796
        1,0 ST Netto / Netto 744,00 744,00

        (Optionale Position) Green Steel: ...
        1,0 ST Netto / Netto 369,00 (369,00) O

        Summe Position 26.548,58
    """

    _GROUP_HEADER_PATTERN = re.compile(
        r"(?m)^\s*/\s*"
        r"(?P<lv_reference>\d+(?:\.\d+)+)"
        r"\s+"
        r"(?P<description>.+?)\s*$"
    )

    _PRICE_LINE_PATTERN = re.compile(
        r"(?P<quantity>\d+(?:[.,]\d+)?)"
        r"\s+"
        r"(?P<unit>ST|St|Stk|Stück|m|Meter|kg|Psch)"
        r"\s+"
        r".*?"
        r"(?P<unit_price>\d{1,3}(?:\.\d{3})*,\d{2})"
        r"\s+"
        r"\(?(?P<total_price>\d{1,3}(?:\.\d{3})*,\d{2})\)?"
        r"(?:\s+[iIoO])?",
        re.IGNORECASE,
    )

    _GROUP_TOTAL_PATTERN = re.compile(
        r"(?m)^\s*Summe Position\s+"
        r"(?P<total>\d{1,3}(?:\.\d{3})*,\d{2})"
        r"\s*$",
        re.IGNORECASE,
    )

    def extract(self, extracted_text) -> ManufacturerOfferDocument:
        text = self._normalize_text(
            extracted_text.text
            if hasattr(extracted_text, "text")
            else str(extracted_text)
        )

        summary_start = text.casefold().find(
            "preisaufstellung"
        )

        if summary_start < 0:
            raise ValueError(
                "Price summary section not found."
            )

        summary_text = text[summary_start:]

        group_matches = list(
            self._GROUP_HEADER_PATTERN.finditer(
                summary_text
            )
        )

        if not group_matches:
            raise ValueError(
                "No price-summary groups found."
            )

        groups: list[ManufacturerOfferGroup] = []

        for index, match in enumerate(group_matches):
            block_end = (
                group_matches[index + 1].start()
                if index + 1 < len(group_matches)
                else len(summary_text)
            )

            block = summary_text[
                match.end():block_end
            ]

            total_match = self._GROUP_TOTAL_PATTERN.search(
                block
            )

            if total_match is None:
                continue

            priced_block = block[
                :total_match.start()
            ]

            lv_reference = self._normalize_lv_reference(
                match.group("lv_reference")
            )
            group_description = " ".join(
                match.group("description").split()
            )

            items = self._extract_items(
                priced_block,
                group_description=group_description,
            )

            if not items:
                continue

            groups.append(
                ManufacturerOfferGroup(
                    source_reference=lv_reference,
                    lv_reference=lv_reference,
                    description=group_description,
                    items=items,
                    total_price=self._parse_decimal(
                        total_match.group("total")
                    ),
                )
            )

        if not groups:
            raise ValueError(
                "No complete price-summary groups found."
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
        *,
        group_description: str,
    ) -> tuple[ManufacturerOfferItem, ...]:
        lines = block.splitlines()

        items: list[ManufacturerOfferItem] = []
        segment_lines: list[str] = []

        for raw_line in lines:
            line = " ".join(raw_line.split())

            if not line:
                continue

            price_match = cls._PRICE_LINE_PATTERN.search(
                line
            )

            if price_match is None:
                segment_lines.append(line)
                continue

            line_prefix = line[
                :price_match.start()
            ].strip()

            segment_text = " ".join(
                (
                    *segment_lines,
                    line_prefix,
                )
            ).strip()

            item_index = len(items)

            description = cls._clean_description(
                segment_text,
                fallback=(
                    group_description
                    if item_index == 0
                    else ""
                ),
            )

            is_included = (
                "(inklusive)" in segment_text.casefold()
            )
            is_optional = (
                "(optionale position)"
                in segment_text.casefold()
            )

            article_number = (
                cls._extract_article_number(
                    segment_text
                )
            )

            items.append(
                ManufacturerOfferItem(
                    source_id=None,
                    article_number=article_number,
                    description=description,
                    quantity=cls._parse_decimal(
                        price_match.group("quantity")
                    ),
                    unit=price_match.group("unit"),
                    unit_price=cls._parse_decimal(
                        price_match.group("unit_price")
                    ),
                    total_price=cls._parse_decimal(
                        price_match.group("total_price")
                    ),
                    is_included=is_included,
                    is_optional=is_optional,
                )
            )

            segment_lines = []

        return tuple(items)

    @staticmethod
    def _clean_description(
        value: str,
        *,
        fallback: str,
    ) -> str:
        if not value:
            return fallback

        cleaned = re.sub(
            r"^\(inklusive\)\s*",
            "",
            value,
            flags=re.IGNORECASE,
        )

        cleaned = re.sub(
            r"^\(Optionale Position\)\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )

        cleaned = re.sub(
            r"\b\d{5,}\b",
            "",
            cleaned,
        )

        cleaned = " ".join(
            cleaned.split()
        ).strip(" ,")

        return cleaned or fallback

    @staticmethod
    def _extract_article_number(
        value: str,
    ) -> str | None:
        match = re.search(
            r"\b(?P<number>\d{5,})\b",
            value,
        )

        if match is None:
            return None

        return match.group("number")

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
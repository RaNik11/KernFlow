from __future__ import annotations

import re
from decimal import Decimal

from nole_smart_assistant.domain.models.manufacturer_offer import (
    ManufacturerOfferDocument,
    ManufacturerOfferGroup,
    ManufacturerOfferItem,
)


class ExplicitLvOfferExtractor:
    """
    Extracts offers where priced rows contain an explicit LV reference.

    Example:
        10.020 LV-Position: 01.1.4. 1,000 17.600,00
    """

    _POSITION_PATTERN = re.compile(
        r"(?m)^\s*"
        r"(?P<source_id>\d+(?:\.\d+)+)"
        r"\s+LV-Position\s*:\s*"
        r"(?P<lv_reference>\d+(?:\.\d+)+)\.?"
        r"\s+"
        r"(?P<quantity>\d+(?:,\d+)?)"
        r"\s+"
        r"(?P<unit_price>\d{1,3}(?:\.\d{3})*,\d{2})"
        r"\s*$",
        re.IGNORECASE,
    )

    def extract(self, extracted_text) -> ManufacturerOfferDocument:
        text = self._normalize_text(
            extracted_text.text
            if hasattr(extracted_text, "text")
            else str(extracted_text)
        )

        matches = list(
            self._POSITION_PATTERN.finditer(text)
        )

        if not matches:
            raise ValueError(
                "No offer positions with explicit LV reference found."
            )

        groups: list[ManufacturerOfferGroup] = []

        for index, match in enumerate(matches):
            block_start = match.end()
            block_end = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(text)
            )

            block = text[
                block_start:block_end
            ].strip()

            source_id = match.group("source_id")
            lv_reference = self._normalize_lv_reference(
                match.group("lv_reference")
            )
            quantity = self._parse_decimal(
                match.group("quantity")
            )
            unit_price = self._parse_decimal(
                match.group("unit_price")
            )
            description = self._extract_description(
                block
            )

            item = ManufacturerOfferItem(
                source_id=source_id,
                description=description,
                quantity=quantity,
                unit="",
                unit_price=unit_price,
                total_price=unit_price * quantity,
            )

            groups.append(
                ManufacturerOfferGroup(
                    source_reference=source_id,
                    lv_reference=lv_reference,
                    description=description,
                    items=(item,),
                )
            )

        return ManufacturerOfferDocument(
            source_file=extracted_text.source_file,
            groups=tuple(groups),
            currency="EUR",
        )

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
        parts = [
            str(int(part))
            for part in value.rstrip(".").split(".")
        ]
        return ".".join(parts)

    @staticmethod
    def _extract_description(block: str) -> str:
        for raw_line in block.splitlines():
            line = " ".join(raw_line.split())

            if not line:
                continue

            if re.fullmatch(
                r"\d{1,3}(?:\.\d{3})*,\d{2}",
                line,
            ):
                continue

            if re.fullmatch(
                r"\d+(?:,\d+)?",
                line,
            ):
                continue

            if re.match(
                r"^\d+(?:\.\d+){2,}\s+",
                line,
            ):
                continue

            line = re.sub(
                r"\s+\d{1,3}(?:\.\d{3})*,\d{2}$",
                "",
                line,
            ).strip()

            return line

        return ""

    @staticmethod
    def _parse_decimal(value: str) -> Decimal:
        normalized = (
            value.strip()
            .replace(".", "")
            .replace(",", ".")
        )
        return Decimal(normalized)


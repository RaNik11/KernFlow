import re
from decimal import Decimal

from nole_smart_assistant.domain.models.extracted_text import (
    ExtractedText,
)
from nole_smart_assistant.domain.models.offer_position import (
    OfferPosition,
)


class PenkaOfferExtractor:
    """Extrahiert Positionen aus einem Penka-Angebot."""

    _DESCRIPTION_PATTERN = re.compile(
        r"^\s*\d+\.\d+\.\d+\s+"
        r"[a-f0-9-]+\s+"
        r"(?P<description>.*?)"
        r"\s+"
        r"\d+(?:[.,]\d+)?"
        r"\s*"
        r"(?:Stk|St|m²|m2|m|kg|h|Std\.?|Psch\.?)"
        r"\s+"
        r"(?:\d{1,3}(?:\.\d{3})*,\d{2}\s*€|0)",
        re.IGNORECASE | re.DOTALL,
    )

    _ARTICLE_NUMBER_PATTERN = re.compile(
        r"^\s*\d+\.\d+\.\d+\s+"
        r"(?P<article_number>[a-f0-9-]+)"
        r"(?:[ \t]*\n[ \t]*"
        r"(?P<article_number_rest>[a-f0-9]+))?",
        re.IGNORECASE,
    )

    _PRICE_PAIR_PATTERN = re.compile(
        r"\d+(?:[.,]\d+)?"
        r"\s*"
        r"(?:Stk|St|m²|m2|m|kg|h|Std\.?|Psch\.?)"
        r"\s+"
        r"(?P<unit_price>"
        r"\d{1,3}(?:\.\d{3})*,\d{2}|0"
        r")"
        r"\s*€?"
        r"\s+"
        r"(?P<total_price>"
        r"\d{1,3}(?:\.\d{3})*,\d{2}|0"
        r")"
        r"\s*€?",
        re.IGNORECASE,
    )

    _QUANTITY_AND_UNIT_PATTERN = re.compile(
        r"(?P<quantity>\d+(?:[.,]\d+)?)"
        r"\s*"
        r"(?P<unit>Stk|St|m²|m2|m|kg|h|Std\.?|Psch\.?)"
        r"\s+"
        r"(?:\d{1,3}(?:\.\d{3})*,\d{2}\s*€|0)",
        re.IGNORECASE,
    )

    _POSITION_ID_PATTERN = re.compile(
        r"^\s*(\d+\.\d+\.\d+)",
        re.MULTILINE,
    )

    _POSITION_PATTERN = re.compile(
        r"^\s*\d+\.\d+\.\d+\b",
        re.MULTILINE,
    )

    def extract(
        self,
        extracted_text: ExtractedText,
    ) -> list[OfferPosition]:
        if extracted_text.pages:
            return self._extract_from_pages(
                extracted_text.pages,
            )

        positions = self._split_into_positions(
            extracted_text.text,
        )

        return [
            self._parse_position(
                position=position,
                page_number=0,
            )
            for position in positions
        ]

    def _extract_from_pages(
        self,
        pages: tuple[str, ...],
    ) -> list[OfferPosition]:
        offer_positions: list[OfferPosition] = []

        for page_number, page_text in enumerate(
            pages,
            start=1,
        ):
            positions = self._split_into_positions(
                page_text,
            )

            for position in positions:
                offer_position = self._parse_position(
                    position=position,
                    page_number=page_number,
                )

                offer_positions.append(
                    offer_position,
                )

        return offer_positions

    def _parse_position(
        self,
        position: str,
        page_number: int,
    ) -> OfferPosition:
        position_id = self._extract_position_id(
            position,
        )

        article_number = self._extract_article_number(
            position,
        )

        description = self._extract_description(
            position,
        )

        quantity, unit = self._extract_quantity_and_unit(
            position,
        )

        unit_price, total_price = self._extract_prices(
            position,
        )

        return OfferPosition(
            position_id=position_id,
            article_number=article_number,
            description=description,
            quantity=quantity,
            unit=unit,
            unit_price=unit_price,
            total_price=total_price,
            page_number=page_number,
        )

    def _extract_description(
        self,
        position: str,
    ) -> str:
        match = self._DESCRIPTION_PATTERN.search(
            position,
        )

        if match is None:
            raise ValueError(
                "Description could not be extracted."
            )

        description = match.group(
            "description",
        )

        return " ".join(
            description.split(),
        )

    def _extract_article_number(
        self,
        position: str,
    ) -> str:
        match = self._ARTICLE_NUMBER_PATTERN.search(
            position,
        )

        if match is None:
            raise ValueError(
                "Article number could not be extracted."
            )

        article_number = match.group(
            "article_number",
        )

        article_number_rest = match.group(
            "article_number_rest",
        )

        if article_number_rest:
            article_number += article_number_rest

        return article_number

    def _extract_prices(
        self,
        position: str,
    ) -> tuple[Decimal, Decimal]:
        match = self._PRICE_PAIR_PATTERN.search(
            position,
        )

        if match is None:
            raise ValueError(
                "Unit price and total price could not be extracted."
            )

        unit_price = self._parse_decimal(
            match.group(
                "unit_price",
            ),
        )

        total_price = self._parse_decimal(
            match.group(
                "total_price",
            ),
        )

        return unit_price, total_price

    def _extract_quantity_and_unit(
        self,
        position: str,
    ) -> tuple[Decimal, str]:
        match = self._QUANTITY_AND_UNIT_PATTERN.search(
            position,
        )

        if match is None:
            raise ValueError(
                "Quantity and unit could not be extracted."
            )

        raw_quantity = match.group(
            "quantity",
        )

        quantity = Decimal(
            raw_quantity.replace(
                ",",
                ".",
            ),
        )

        unit = match.group(
            "unit",
        )

        return quantity, unit

    def _extract_position_id(
        self,
        position: str,
    ) -> str:
        match = self._POSITION_ID_PATTERN.search(
            position,
        )

        if match is None:
            raise ValueError(
                "Position ID could not be extracted."
            )

        return match.group(
            1,
        )

    def _split_into_positions(
        self,
        text: str,
    ) -> list[str]:
        normalized_text = self._normalize_text(
            text,
        )

        matches = list(
            self._POSITION_PATTERN.finditer(
                normalized_text,
            ),
        )

        if not matches:
            return []

        positions: list[str] = []

        for index, match in enumerate(
            matches,
        ):
            start = match.start()

            if index + 1 < len(matches):
                end = matches[index + 1].start()
            else:
                end = len(normalized_text)

            position = normalized_text[
                start:end
            ].strip()

            positions.append(
                position,
            )

        return positions

    @staticmethod
    def _parse_decimal(
        raw_value: str,
    ) -> Decimal:
        normalized_value = raw_value.replace(
            ".",
            "",
        ).replace(
            ",",
            ".",
        )

        return Decimal(
            normalized_value,
        )

    @staticmethod
    def _normalize_text(
        text: str,
    ) -> str:
        normalized_text = text.replace(
            "\r\n",
            "\n",
        ).replace(
            "\r",
            "\n",
        )

        normalized_text = re.sub(
            r"(?<=[a-fA-F0-9-])\x00(?=[a-fA-F0-9-])",
            "",
            normalized_text,
        )

        return normalized_text.replace(
            "\x00",
            " ",
        )
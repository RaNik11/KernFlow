from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal


_POSITION_ID_PATTERN = re.compile(
    r"(?m)^(?P<position_id>\d+(?:\.\d+){1,3})\s+"
)

_PRICE_ROW_PATTERN = re.compile(
    r"(?P<alternative>✔\s*)?"
    r"(?P<quantity>\d+(?:[.,]\d+)?)\s+"
    r"(?:(?P<unit>Stk|St\.?|m²|m2|m³|m3|m|kg|Psch|psch)\s+)?"
    r"(?P<unit_price>\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2}|0)"
    r"(?:\s*€?\s*"
    r"(?P<total_price>\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2}|0)"
    r")?\s*€?\s*$",
    re.MULTILINE,
)

_UUID_PREFIX_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f-]{4,}\s*",
    re.IGNORECASE,
)

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[/-][a-z0-9]+)*")

_GENERIC_WORDS = {
    "air1",
    "typ",
    "siehe",
    "standardvariante",
    "technische",
    "details",
    "der",
    "die",
    "das",
    "mit",
    "und",
    "oder",
    "fuer",
    "fur",
    "von",
    "zur",
    "zum",
    "aus",
}

_COMPONENT_FAMILIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("rauchausloeseeinrichtung", ("rauchausloeseeinrichtung",)),
    ("kanalrauchmelder", ("kanalrauchmelder", "rmk")),
    (
        "lueftungsgeraet",
        ("lueftungsgeraet", "kompaktgeraet", "rlt-kompaktgeraet"),
    ),
    ("inbetriebnahme", ("inbetriebnahme", "geraeteinbetriebnahme")),
    ("vorheizregister", ("vorheizung", "vorheizregister")),
    ("nachheizregister", ("nachheizung", "nachheizregister")),
    ("hydraulikeinheit", ("hydraulikeinheit",)),
    ("bedienelement", ("bedienelement",)),
    ("anschlussleitung", ("anschlussleitung",)),
    ("siphon", ("siphon", "kugelsiphon")),
    ("kondensatpumpe", ("kondensatpumpe",)),
    ("brandschutzklappe", ("brandschutzklappe",)),
    ("mehrpreis-brandschutzklappe", ("mehrpreis brandschutzklappe",)),
    ("volumenstromregler", ("volumenstromregler",)),
    ("regelgeraet", ("regelgeraet", "vvs-regelgeraet")),
    ("regler-antrieb", ("regler-antrieb", "antrieb")),
    ("schalldaempfer", ("schalldaempfer",)),
    ("kulissenschalldaempfer", ("kulissenschalldaempfer",)),
    ("rohrschalldaempfer", ("rohrschalldaempfer",)),
    ("tellerventil", ("tellerventil", "metall-tellerventil")),
    ("lueftungsventil", ("lueftungsventil",)),
    ("einbauring", ("einbauring",)),
    ("schlitzdurchlass", ("schlitzdurchlass", "wandschlitzdurchlass")),
    ("anschlusskasten", ("anschlusskasten",)),
    ("endstueck", ("endstueck",)),
    ("drosselklappe", ("drosselklappe",)),
    ("mehrpreis", ("mehrpreis",)),
    ("drallauslass", ("drallauslass", "deckendrallauslass", "dralldurchlass")),
    ("lueftungsgitter", ("lueftungsgitter",)),
    ("einbaurahmen", ("einbaurahmen",)),
)


@dataclass(frozen=True, slots=True)
class PenkaComponentPosition:
    position_id: str
    base_oz: str
    description: str
    quantity: Decimal
    unit: str
    unit_price: Decimal
    total_price: Decimal
    is_alternative: bool


@dataclass(frozen=True, slots=True)
class PenkaSelectedComponent:
    component_key: str
    selected_position: PenkaComponentPosition
    alternatives: tuple[PenkaComponentPosition, ...]


@dataclass(frozen=True, slots=True)
class PenkaAggregatedPosition:
    base_oz: str
    components: tuple[PenkaSelectedComponent, ...]
    material_unit_price: Decimal


class PenkaComponentOfferExtractor:
    """
    Extract and aggregate Penka offers using four-level IDs.

    Example:
        1.1.60.1
        1.1.60.2
        1.1.60.3

    Business rule:
    - repeated component family: keep the highest EP;
    - different component families: add their selected EP values.
    """

    @staticmethod
    def supports(text: str) -> bool:
        normalized_text = text.casefold()

        is_penka_offer = (
            "penka gmbh" in normalized_text
            or "penka.de" in normalized_text
        )

        return (
            is_penka_offer
            and _POSITION_ID_PATTERN.search(text) is not None
        )

    def extract(self, extracted_text) -> list[PenkaComponentPosition]:
        text = (
            extracted_text.text
            if hasattr(extracted_text, "text")
            else str(extracted_text)
        )
        return self.extract_text(text)

    def extract_text(
            self,
            text: str,
    ) -> list[PenkaComponentPosition]:
        normalized_text = (
            text.replace("\x00", "-")
            .replace("\ufffe", "-")
            .replace("\u00a0", " ")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )

        matches = list(
            _POSITION_ID_PATTERN.finditer(normalized_text)
        )

        positions: list[PenkaComponentPosition] = []

        for index, match in enumerate(matches):
            position_id = match.group("position_id")

            block_start = match.end()
            block_end = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(normalized_text)
            )

            block = normalized_text[
                block_start:block_end
            ].strip()

            price_matches = list(
                _PRICE_ROW_PATTERN.finditer(block)
            )

            if not price_matches:
                raise ValueError(
                    "Keine Preiszeile für Penka-Komponente erkannt.\n"
                    f"Position: {position_id}\n"
                    f"Block:\n{block[:1200]}"
                )

            price_match = price_matches[-1]
            position_parts = position_id.split(".")

            if len(position_parts) not in (2, 3, 4):
                raise ValueError(
                    "Unsupported Penka position structure: "
                    f"{position_id!r}"
                )

            if len(position_parts) == 2:
                # New Penka table format: 10.1, 10.2, ...
                # The first number is the offered LV row group, while the
                # second number is its component/variant. It is not a GAEB OZ.
                base_oz = str(int(position_parts[0]))
            elif len(position_parts) == 4:
                base_oz = ".".join(
                    str(int(part))
                    for part in position_parts[:-1]
                )
            else:
                base_oz = ".".join(
                    str(int(part))
                    for part in position_parts
                )

            positions.append(
                PenkaComponentPosition(
                    position_id=position_id,
                    base_oz=base_oz,
                    description=self._build_description(
                        block[:price_match.start()]
                    ),
                    quantity=self._parse_decimal(
                        price_match.group("quantity")
                    ),
                    unit=self._normalize_unit(
                        price_match.group("unit") or ""
                    ),
                    unit_price=self._parse_decimal(
                        price_match.group("unit_price")
                    ),
                    total_price=self._parse_total_price(
                        quantity=self._parse_decimal(
                            price_match.group("quantity")
                        ),
                        unit_price=self._parse_decimal(
                            price_match.group("unit_price")
                        ),
                        raw_total_price=price_match.group("total_price"),
                    ),
                    is_alternative=bool(
                        price_match.group("alternative")
                    ),
                )
            )

        return positions

    def aggregate(
        self,
        positions: list[PenkaComponentPosition],
    ) -> list[PenkaAggregatedPosition]:
        positions_by_oz: dict[
            str,
            list[PenkaComponentPosition],
        ] = defaultdict(list)

        for position in positions:
            positions_by_oz[position.base_oz].append(position)

        aggregated = [
            self._aggregate_group(
                base_oz=base_oz,
                positions=group_positions,
            )
            for base_oz, group_positions in positions_by_oz.items()
        ]
        aggregated.sort(key=lambda item: self._oz_sort_key(item.base_oz))
        return aggregated

    def build_price_map(
        self,
        positions: list[PenkaComponentPosition],
    ) -> dict[str, Decimal]:
        return {
            position.base_oz: position.material_unit_price
            for position in self.aggregate(positions)
        }

    def _aggregate_group(
            self,
            *,
            base_oz: str,
            positions: list[PenkaComponentPosition],
    ) -> PenkaAggregatedPosition:
        included_positions = sorted(
            (
                position
                for position in positions
                if not position.is_alternative
            ),
            key=lambda position: self._variant_number(
                position.position_id
            ),
        )

        selected_components = tuple(
            PenkaSelectedComponent(
                component_key=position.position_id,
                selected_position=position,
                alternatives=(position,),
            )
            for position in included_positions
        )

        material_unit_price = sum(
            (
                position.unit_price
                for position in included_positions
            ),
            start=Decimal("0"),
        )

        return PenkaAggregatedPosition(
            base_oz=base_oz,
            components=selected_components,
            material_unit_price=material_unit_price,
        )

    @staticmethod
    def _component_key(description: str) -> str:
        normalized = PenkaComponentOfferExtractor._normalize_text(
            description
        )

        # "Mehrpreis" is only a generic prefix. Different surcharge
        # descriptions are separate components and must be added together.
        if normalized.startswith("mehrpreis "):
            return normalized

        for family_name, aliases in _COMPONENT_FAMILIES:
            for alias in aliases:
                normalized_alias = (
                    PenkaComponentOfferExtractor._normalize_text(alias)
                )
                if normalized_alias in normalized:
                    return family_name

        tokens = [
            token
            for token in _TOKEN_PATTERN.findall(normalized)
            if token not in _GENERIC_WORDS
            and not token.isdigit()
        ]

        return tokens[0] if tokens else "unknown"

    @staticmethod
    def _build_description(raw_block: str) -> str:
        lines = [
            " ".join(line.split())
            for line in raw_block.splitlines()
            if line.strip()
        ]
        description = " ".join(lines).strip()
        return _UUID_PREFIX_PATTERN.sub("", description)

    @staticmethod
    def _normalize_text(raw_text: str) -> str:
        text = raw_text.lower()
        text = (
            text.replace("ä", "ae")
            .replace("ö", "oe")
            .replace("ü", "ue")
            .replace("ß", "ss")
        )
        text = unicodedata.normalize("NFKD", text)
        text = "".join(
            character
            for character in text
            if not unicodedata.combining(character)
        )
        text = text.replace("×", "x")
        text = re.sub(r"[^a-z0-9/-]+", " ", text)
        return " ".join(text.split())

    @staticmethod
    def _parse_decimal(raw_value: str) -> Decimal:
        return Decimal(
            raw_value.strip().replace(".", "").replace(",", ".")
        )

    @classmethod
    def _parse_total_price(
        cls,
        *,
        quantity: Decimal,
        unit_price: Decimal,
        raw_total_price: str | None,
    ) -> Decimal:
        if raw_total_price is not None:
            return cls._parse_decimal(
                raw_total_price
            )

        return quantity * unit_price

    @staticmethod
    def _normalize_unit(raw_unit: str) -> str:
        replacements = {
            "St.": "St",
            "m2": "m²",
            "m3": "m³",
            "psch": "Psch",
        }
        return replacements.get(raw_unit.strip(), raw_unit.strip())

    @staticmethod
    def _variant_number(position_id: str) -> int:
        return int(position_id.rsplit(".", maxsplit=1)[1])

    @staticmethod
    def _oz_sort_key(oz: str) -> tuple[int, ...]:
        return tuple(int(part) for part in oz.split("."))
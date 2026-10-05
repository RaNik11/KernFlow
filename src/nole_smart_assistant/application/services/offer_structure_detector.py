from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class OfferStructure(StrEnum):
    HIERARCHICAL_COMPONENT = "HIERARCHICAL_COMPONENT"
    COMPACT_COMPONENT = "COMPACT_COMPONENT"
    EXPLICIT_LV_REFERENCE = "EXPLICIT_LV_REFERENCE"
    LV_GROUP_WITH_ARTICLES = "LV_GROUP_WITH_ARTICLES"
    PRICE_SUMMARY = "PRICE_SUMMARY"
    FLAT_POSITION_TABLE = "FLAT_POSITION_TABLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class DetectionResult:
    structure: OfferStructure
    evidence: tuple[str, ...]


class OfferStructureDetector:
    """
    Classifies manufacturer offers by document structure,
    not by supplier/company name.
    """

    _HIERARCHICAL_COMPONENT_PATTERN = re.compile(
        r"(?m)^\s*\d+\.\d+\.\d+\.\d+\s+"
    )

    _COMPACT_COMPONENT_PATTERN = re.compile(
        r"(?m)^\s*\d+\.\d+\s+"
    )

    _EXPLICIT_LV_PATTERN = re.compile(
        r"\bLV-Position\s*:\s*\d+(?:\.\d+)+",
        re.IGNORECASE,
    )

    _LV_GROUP_PATTERN = re.compile(
        r"\(\s*\d+(?:\.\d+)+\s*\)\s*"
        r"(?:Angebotsposition|Unterabschnitt|Titel)",
        re.IGNORECASE,
    )

    _FLAT_LV_POSITION_PATTERN = re.compile(
        r"(?m)^\s*"
        r"\d+(?:\.\d+){2,3}"
        r"\s+"
        r"\d+(?:[.,]\d+)?"
        r"\s+"
        r"(?:St|Stk|Stück|m|Meter|m²|m2|m³|m3|kg|Psch)\b",
        re.IGNORECASE,
    )

    @classmethod
    def detect(
        cls,
        text: str,
    ) -> DetectionResult:
        normalized = cls._normalize_text(text)

        explicit_lv_matches = cls._EXPLICIT_LV_PATTERN.findall(
            normalized
        )

        if explicit_lv_matches:
            return DetectionResult(
                structure=OfferStructure.EXPLICIT_LV_REFERENCE,
                evidence=tuple(explicit_lv_matches[:5]),
            )

        lv_group_matches = cls._LV_GROUP_PATTERN.findall(
            normalized
        )

        if lv_group_matches:
            evidence = cls._matching_lines(
                normalized,
                patterns=(
                    "Angebotsposition",
                    "Optional bieten wir Ihnen an",
                    (
                        "Diese Ausschreibungsposition können "
                        "wir Ihnen nicht anbieten"
                    ),
                ),
            )

            return DetectionResult(
                structure=OfferStructure.LV_GROUP_WITH_ARTICLES,
                evidence=evidence,
            )

        price_summary_markers = (
            "Preisaufstellung",
            "LV-Pos. / Anlage",
            "Summe Position",
        )

        if all(
            marker.casefold() in normalized.casefold()
            for marker in price_summary_markers
        ):
            evidence = cls._matching_lines(
                normalized,
                patterns=(
                    "Preisaufstellung",
                    "LV-Pos. / Anlage",
                    "Summe Position",
                    "Optionale Position",
                    "inklusive",
                ),
            )

            return DetectionResult(
                structure=OfferStructure.PRICE_SUMMARY,
                evidence=evidence,
            )

        hierarchical_matches = (
            cls._HIERARCHICAL_COMPONENT_PATTERN.findall(
                normalized
            )
        )

        if hierarchical_matches:
            evidence = cls._first_matching_lines(
                normalized,
                cls._HIERARCHICAL_COMPONENT_PATTERN,
                limit=5,
            )

            return DetectionResult(
                structure=OfferStructure.HIERARCHICAL_COMPONENT,
                evidence=evidence,
            )

        compact_table_header = all(
            marker in normalized
            for marker in (
                "ID",
                "ARTIKEL",
                "MENGE",
                "EINHEIT",
                "PREIS",
                "GESAMT",
            )
        )

        compact_matches = (
            cls._COMPACT_COMPONENT_PATTERN.findall(
                normalized
            )
        )

        if compact_table_header and compact_matches:
            evidence = cls._first_matching_lines(
                normalized,
                cls._COMPACT_COMPONENT_PATTERN,
                limit=5,
            )

            return DetectionResult(
                structure=OfferStructure.COMPACT_COMPONENT,
                evidence=evidence,
            )

        reisser_markers = (
            "Materialnr.",
            "Hersteller Nr.",
            "LV.Pos.",
        )

        is_reisser_table = all(
            marker.casefold() in normalized.casefold()
            for marker in reisser_markers
        )

        flat_lv_matches = list(
            cls._FLAT_LV_POSITION_PATTERN.finditer(
                normalized
            )
        )

        is_flat_lv_table = len(flat_lv_matches) >= 3

        if is_reisser_table or is_flat_lv_table:
            evidence = cls._matching_lines(
                normalized,
                patterns=(
                    "Materialnr.",
                    "Hersteller Nr.",
                    "LV.Pos.",
                    "Pos. Menge Bezeichnung",
                    "E-Preis",
                    "G-Preis",
                ),
            )

            if is_flat_lv_table:
                evidence = (
                    *evidence,
                    *cls._first_matching_lines(
                        normalized,
                        cls._FLAT_LV_POSITION_PATTERN,
                        limit=3,
                    ),
                )

            return DetectionResult(
                structure=OfferStructure.FLAT_POSITION_TABLE,
                evidence=tuple(dict.fromkeys(evidence)),
            )

        return DetectionResult(
            structure=OfferStructure.UNKNOWN,
            evidence=(),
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
    def _matching_lines(
        text: str,
        *,
        patterns: tuple[str, ...],
    ) -> tuple[str, ...]:
        result: list[str] = []

        for line in text.splitlines():
            stripped = " ".join(line.split())

            if not stripped:
                continue

            if any(
                pattern.casefold() in stripped.casefold()
                for pattern in patterns
            ):
                result.append(stripped)

            if len(result) >= 8:
                break

        return tuple(result)

    @staticmethod
    def _first_matching_lines(
        text: str,
        pattern: re.Pattern[str],
        *,
        limit: int,
    ) -> tuple[str, ...]:
        result: list[str] = []

        for line in text.splitlines():
            if pattern.search(line):
                result.append(
                    " ".join(line.split())
                )

            if len(result) >= limit:
                break

        return tuple(result)
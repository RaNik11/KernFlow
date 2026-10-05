from dataclasses import dataclass

from nole_smart_assistant.infrastructure.gaeb.gaeb_x83_reader import (
    GaebX83Position,
)


@dataclass(frozen=True)
class PdfOfferPosition:
    title_number: str
    item_number: str
    description: str


@dataclass(frozen=True)
class GaebPositionMatch:
    source_position: PdfOfferPosition
    target_position: GaebX83Position


@dataclass(frozen=True)
class GaebPositionMatchResult:
    matches: tuple[GaebPositionMatch, ...]
    missing_positions: tuple[PdfOfferPosition, ...]

    @property
    def matched_count(self) -> int:
        return len(self.matches)

    @property
    def missing_count(self) -> int:
        return len(self.missing_positions)


class GaebPositionMatcher:
    def match(
        self,
        source_positions: tuple[PdfOfferPosition, ...],
        target_positions: tuple[GaebX83Position, ...],
    ) -> GaebPositionMatchResult:
        target_by_key = {
            (
                self._normalize_number(position.title_number),
                self._normalize_number(position.item_number),
            ): position
            for position in target_positions
        }

        matches: list[GaebPositionMatch] = []
        missing_positions: list[PdfOfferPosition] = []

        for source_position in source_positions:
            key = (
                self._normalize_number(source_position.title_number),
                self._normalize_number(source_position.item_number),
            )

            target_position = target_by_key.get(key)

            if target_position is None:
                missing_positions.append(source_position)
                continue

            matches.append(
                GaebPositionMatch(
                    source_position=source_position,
                    target_position=target_position,
                )
            )

        return GaebPositionMatchResult(
            matches=tuple(matches),
            missing_positions=tuple(missing_positions),
        )

    @staticmethod
    def _normalize_number(value: str) -> str:
        normalized_value = value.strip()

        if normalized_value.isdigit():
            return str(int(normalized_value))

        return normalized_value
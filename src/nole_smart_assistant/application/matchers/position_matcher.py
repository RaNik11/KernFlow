from __future__ import annotations

from nole_smart_assistant.domain.models.matched_gaeb_position import (
    MatchedGaebPosition,
)
from nole_smart_assistant.domain.models.penka_position_group import (
    PenkaPositionGroup,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_x83_reader import (
    GaebX83Position,
)


class PositionMatcher:
    """
    Точно сопоставляет группу Penka с GAEB-позицией.

    Пример:

        Penka group_id: 1.1.50
        GAEB group_id:  1.1.50
        TAIFUN OZ:      01010050
    """

    def match(
        self,
        penka_groups: list[PenkaPositionGroup],
        gaeb_positions: list[GaebX83Position],
    ) -> list[MatchedGaebPosition]:
        if not penka_groups:
            raise ValueError(
                "No Penka position groups were provided."
            )

        if not gaeb_positions:
            raise ValueError(
                "No GAEB positions were provided."
            )

        gaeb_by_group_id = self._create_gaeb_index(
            gaeb_positions
        )

        matches: list[MatchedGaebPosition] = []

        for penka_group in sorted(
            penka_groups,
            key=lambda group: self._position_sort_key(
                group.group_id
            ),
        ):
            normalized_group_id = self._normalize_group_id(
                penka_group.group_id
            )

            gaeb_position = gaeb_by_group_id.get(
                normalized_group_id
            )

            if gaeb_position is None:
                continue

            matches.append(
                MatchedGaebPosition(
                    penka_group=penka_group,
                    gaeb_position=gaeb_position,
                )
            )

        return matches

    def _create_gaeb_index(
        self,
        gaeb_positions: list[GaebX83Position],
    ) -> dict[str, GaebX83Position]:
        result: dict[str, GaebX83Position] = {}

        for position in gaeb_positions:
            group_id = self._normalize_group_id(
                position.group_id
            )

            if group_id in result:
                raise RuntimeError(
                    "Duplicate GAEB group ID: "
                    f"{group_id!r}"
                )

            result[group_id] = position

        return result

    @classmethod
    def _normalize_group_id(
        cls,
        group_id: str,
    ) -> str:
        parts = group_id.strip().split(".")

        if not parts or any(
            not part.strip()
            for part in parts
        ):
            raise ValueError(
                f"Invalid position group ID: {group_id!r}"
            )

        normalized_parts = [
            cls._normalize_number(part)
            for part in parts
        ]

        return ".".join(
            normalized_parts
        )

    @staticmethod
    def _normalize_number(
        value: str,
    ) -> str:
        normalized_value = value.strip()

        if not normalized_value.isdigit():
            raise ValueError(
                "Position number part must contain digits only: "
                f"{value!r}"
            )

        return str(
            int(normalized_value)
        )

    @staticmethod
    def _position_sort_key(
        group_id: str,
    ) -> tuple[int, ...]:
        try:
            return tuple(
                int(part)
                for part in group_id.split(".")
            )

        except ValueError as error:
            raise ValueError(
                f"Invalid Penka group ID: {group_id!r}"
            ) from error
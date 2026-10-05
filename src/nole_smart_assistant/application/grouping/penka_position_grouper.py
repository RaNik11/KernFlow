from collections import defaultdict

from nole_smart_assistant.domain.models.offer_position import OfferPosition
from nole_smart_assistant.domain.models.penka_position_group import (
    PenkaPositionGroup,
)


class PenkaPositionGrouper:
    def group(
        self,
        positions: list[OfferPosition],
    ) -> list[PenkaPositionGroup]:
        grouped_positions: dict[str, list[OfferPosition]] = defaultdict(list)

        for position in positions:
            if self._is_ignored_position(position):
                continue

            group_id = self._extract_group_id(position.position_id)
            grouped_positions[group_id].append(position)

        return [
            PenkaPositionGroup(
                group_id=group_id,
                positions=tuple(group_positions),
            )
            for group_id, group_positions in grouped_positions.items()
        ]

    @staticmethod
    def _is_ignored_position(position: OfferPosition) -> bool:
        return "✔" in position.description

    @staticmethod
    def _extract_group_id(position_id: str) -> str:
        parts = position_id.split(".")

        if len(parts) < 2:
            raise ValueError(
                f"Invalid Penka position ID: {position_id!r}"
            )

        return ".".join(parts[:2])
from dataclasses import dataclass

from nole_smart_assistant.domain.models.penka_position_group import (
    PenkaPositionGroup,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_x83_reader import (
    GaebX83Position,
)


@dataclass(frozen=True)
class MatchedGaebPosition:
    penka_group: PenkaPositionGroup
    gaeb_position: GaebX83Position
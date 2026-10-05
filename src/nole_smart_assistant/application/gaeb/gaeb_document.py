from dataclasses import dataclass

from nole_smart_assistant.application.gaeb.gaeb_position import (
    GaebPosition,
)


@dataclass(frozen=True)
class GaebDocument:
    """Repräsentiert ein komplettes GAEB-Dokument."""

    project_name: str
    positions: tuple[GaebPosition, ...]
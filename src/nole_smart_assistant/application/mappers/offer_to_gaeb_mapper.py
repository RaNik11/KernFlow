from decimal import Decimal

from nole_smart_assistant.application.gaeb.gaeb_document import (
    GaebDocument,
)
from nole_smart_assistant.application.gaeb.gaeb_position import (
    GaebPosition,
)
from nole_smart_assistant.domain.models.offer_position import (
    OfferPosition,
)


class OfferToGaebMapper:
    """Konvertiert extrahierte Angebotspositionen in GAEB-Daten."""

    def map_position(
        self,
        offer_position: OfferPosition,
        surcharge_percent: Decimal,
        working_time_hours: Decimal,
        wage_group: str,
    ) -> GaebPosition:
        return GaebPosition(
            position_id=offer_position.position_id,
            description=offer_position.description,
            quantity=offer_position.quantity,
            unit=offer_position.unit,
            purchase_price=offer_position.unit_price,
            surcharge_percent=surcharge_percent,
            working_time_hours=working_time_hours,
            wage_group=wage_group,
        )

    def map_document(
        self,
        project_name: str,
        offer_positions: list[OfferPosition],
        surcharge_percent: Decimal,
        working_time_hours: Decimal,
        wage_group: str,
    ) -> GaebDocument:
        gaeb_positions = tuple(
            self.map_position(
                offer_position=offer_position,
                surcharge_percent=surcharge_percent,
                working_time_hours=working_time_hours,
                wage_group=wage_group,
            )
            for offer_position in offer_positions
        )

        return GaebDocument(
            project_name=project_name,
            positions=gaeb_positions,
        )
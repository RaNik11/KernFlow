from pathlib import Path
import xml.etree.ElementTree as ET

from nole_smart_assistant.domain.models.matched_gaeb_position import (
    MatchedGaebPosition,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_template_reader import (
    GaebTemplateReader,
)


class GaebTemplateUpdater:
    """
    Überträgt Preise aus dem Penka-Angebot in eine bestehende
    GAEB-X83-Vorlage.

    Es werden keine Preise berechnet.
    Der vorhandene Penka-Einheitspreis wird direkt in das XML-Feld
    <UP> geschrieben.
    """

    def __init__(
        self,
        reader: GaebTemplateReader | None = None,
    ) -> None:
        self._reader = reader or GaebTemplateReader()

    def update_prices(
        self,
        template_path: Path,
        output_path: Path,
        matches: list[MatchedGaebPosition],
    ) -> Path:
        if not matches:
            raise ValueError(
                "Es wurden keine Positionen zum Aktualisieren übergeben."
            )

        tree = self._reader.read_tree(template_path)
        namespace = self._reader.get_namespace(tree)

        namespace_uri = namespace["gaeb"]

        ET.register_namespace(
            "",
            namespace_uri,
        )

        xml_items = self._reader.get_xml_items(
            tree=tree,
            namespace=namespace,
        )

        for match in matches:
            self._update_item_price(
                xml_items=xml_items,
                match=match,
                namespace_uri=namespace_uri,
            )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        tree.write(
            output_path,
            encoding="utf-8",
            xml_declaration=True,
        )

        return output_path

    @staticmethod
    def _update_item_price(
        xml_items: list[ET.Element],
        match: MatchedGaebPosition,
        namespace_uri: str,
    ) -> None:
        gaeb_index = match.gaeb_item.index

        if gaeb_index < 1 or gaeb_index > len(xml_items):
            raise ValueError(
                f"Ungültiger GAEB-Index: {gaeb_index}. "
                f"Vorhandene Positionen: {len(xml_items)}."
            )

        if not match.penka_group.positions:
            raise ValueError(
                f"Penka-Gruppe {match.penka_group.group_id!r} "
                "enthält keine Positionen."
            )

        xml_item = xml_items[gaeb_index - 1]

        penka_position = match.penka_group.positions[0]
        penka_unit_price = penka_position.unit_price

        up_element = xml_item.find(
            f"{{{namespace_uri}}}UP"
        )

        if up_element is None:
            up_element = ET.SubElement(
                xml_item,
                f"{{{namespace_uri}}}UP",
            )

        up_element.text = GaebTemplateUpdater._decimal_to_xml(
            penka_unit_price
        )

    @staticmethod
    def _decimal_to_xml(
        value: object,
    ) -> str:
        return format(
            value,
            "f",
        )
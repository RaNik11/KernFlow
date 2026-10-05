from decimal import Decimal, InvalidOperation
from pathlib import Path
import xml.etree.ElementTree as ET

from nole_smart_assistant.domain.models.gaeb_item import GaebItem


class GaebTemplateReader:
    """Liest Positionen aus einer bestehenden GAEB-X83-Datei."""

    def read_tree(
        self,
        file_path: Path,
    ) -> ET.ElementTree:
        if not file_path.exists():
            raise FileNotFoundError(file_path)

        if not file_path.is_file():
            raise ValueError(
                f"Der Pfad ist keine Datei: {file_path}"
            )

        try:
            return ET.parse(file_path)
        except ET.ParseError as error:
            raise ValueError(
                f"Die GAEB-Datei enthält ungültiges XML: {file_path}"
            ) from error

    def read_items(
        self,
        file_path: Path,
    ) -> list[GaebItem]:
        tree = self.read_tree(file_path)
        namespace = self.get_namespace(tree)
        xml_items = self.get_xml_items(
            tree=tree,
            namespace=namespace,
        )

        return [
            self._to_gaeb_item(
                index=index,
                xml_item=xml_item,
                namespace=namespace,
            )
            for index, xml_item in enumerate(
                xml_items,
                start=1,
            )
        ]

    @staticmethod
    def get_namespace(
        tree: ET.ElementTree,
    ) -> dict[str, str]:
        root = tree.getroot()

        if not root.tag.startswith("{"):
            raise ValueError(
                "Die GAEB-Datei enthält keinen XML-Namespace."
            )

        namespace_uri = root.tag.split(
            "}",
            maxsplit=1,
        )[0].strip("{")

        return {
            "gaeb": namespace_uri,
        }

    @staticmethod
    def get_xml_items(
        tree: ET.ElementTree,
        namespace: dict[str, str],
    ) -> list[ET.Element]:
        return tree.getroot().findall(
            ".//gaeb:Item",
            namespace,
        )

    def _to_gaeb_item(
        self,
        index: int,
        xml_item: ET.Element,
        namespace: dict[str, str],
    ) -> GaebItem:
        return GaebItem(
            index=index,
            rno_part=self._get_position_number(xml_item),
            quantity=self._get_quantity(
                xml_item=xml_item,
                namespace=namespace,
            ),
            unit=self._get_text(
                xml_item=xml_item,
                path="gaeb:QU",
                namespace=namespace,
            ),
            description=self._get_description(
                xml_item=xml_item,
                namespace=namespace,
            ),
        )

    @staticmethod
    def _get_position_number(
        xml_item: ET.Element,
    ) -> str:
        return xml_item.attrib.get(
            "RNoPart",
            "",
        ).strip()

    def _get_quantity(
        self,
        xml_item: ET.Element,
        namespace: dict[str, str],
    ) -> Decimal:
        raw_quantity = self._get_text(
            xml_item=xml_item,
            path="gaeb:Qty",
            namespace=namespace,
        )

        if not raw_quantity:
            raise ValueError(
                "Eine GAEB-Position enthält keine Menge."
            )

        normalized_quantity = raw_quantity.replace(
            ",",
            ".",
        )

        try:
            return Decimal(normalized_quantity)
        except InvalidOperation as error:
            raise ValueError(
                f"Ungültige GAEB-Menge: {raw_quantity}"
            ) from error

    @staticmethod
    def _get_description(
        xml_item: ET.Element,
        namespace: dict[str, str],
    ) -> str:
        description_element = xml_item.find(
            "gaeb:Description",
            namespace,
        )

        if description_element is None:
            return ""

        text_parts = [
            text.strip()
            for text in description_element.itertext()
            if text.strip()
        ]

        return " ".join(text_parts)

    @staticmethod
    def _get_text(
        xml_item: ET.Element,
        path: str,
        namespace: dict[str, str],
    ) -> str:
        element = xml_item.find(
            path,
            namespace,
        )

        if element is None or element.text is None:
            return ""

        return element.text.strip()
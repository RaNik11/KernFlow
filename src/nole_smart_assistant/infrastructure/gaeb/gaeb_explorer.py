from pathlib import Path
import xml.etree.ElementTree as ET


class GaebExplorer:
    """Hilfsklasse zum Analysieren von GAEB-XML-Dateien."""

    def print_positions(self, file_path: Path) -> None:
        tree = ET.parse(file_path)
        root = tree.getroot()

        namespace = self._extract_namespace(root.tag)

        items = root.findall(f".//{{{namespace}}}Item")

        print(f"Gefundene Positionen: {len(items)}")

        for item in items:
            position_number = item.attrib.get("RNoPart", "")
            quantity = self._find_text(item, "Qty", namespace)
            unit = self._find_text(item, "QU", namespace)
            unit_price = self._find_text(item, "UP", namespace)
            description = self._extract_description(item, namespace)

            print()
            print(f"Position: {position_number}")
            print(f"Menge: {quantity}")
            print(f"Einheit: {unit}")
            print(f"Einheitspreis: {unit_price}")
            print(f"Beschreibung: {description}")

    def _extract_description(
        self,
        item: ET.Element,
        namespace: str,
    ) -> str:
        description = item.find(
            f"./{{{namespace}}}Description",
        )

        if description is None:
            return ""

        text_parts = [
            text.strip()
            for text in description.itertext()
            if text.strip()
        ]

        return " ".join(text_parts)

    @staticmethod
    def _find_text(
        element: ET.Element,
        tag_name: str,
        namespace: str,
    ) -> str:
        child = element.find(f"./{{{namespace}}}{tag_name}")

        if child is None or child.text is None:
            return ""

        return child.text.strip()

    @staticmethod
    def _extract_namespace(tag: str) -> str:
        if tag.startswith("{") and "}" in tag:
            return tag[1:].split("}", 1)[0]

        return ""
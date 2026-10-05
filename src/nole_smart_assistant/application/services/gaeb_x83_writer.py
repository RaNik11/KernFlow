from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import xml.etree.ElementTree as ET


@dataclass(frozen=True)
class GaebX83Position:
    title_number: str
    item_number: str
    quantity: Decimal | None
    unit: str | None
    short_text: str

    @property
    def display_number(self) -> str:
        return (
            f"{self.title_number.zfill(2)}."
            f"{self.item_number.zfill(6)}"
        )

    @property
    def taifun_oz(self) -> str:
        oz = (
            self.title_number.zfill(2)
            + self.item_number.zfill(6)
        )

        if len(oz) != 8 or not oz.isdigit():
            raise ValueError(
                f"Invalid TAIFUN OZ: {oz!r}"
            )

        return oz


class GaebX83Reader:
    _NAMESPACE = {
        "gaeb": "http://www.gaeb.de/GAEB_DA_XML/DA83/3.3",
    }

    def read_positions(
        self,
        source_path: Path,
    ) -> tuple[GaebX83Position, ...]:
        if not source_path.exists():
            raise FileNotFoundError(
                f"GAEB-Datei wurde nicht gefunden: {source_path}"
            )

        tree = ET.parse(source_path)
        root = tree.getroot()

        positions: list[GaebX83Position] = []

        for boq_body in root.findall(
            ".//gaeb:BoQBody",
            self._NAMESPACE,
        ):
            self._collect_positions(
                element=boq_body,
                current_title_number="",
                positions=positions,
            )

        return tuple(positions)

    def _collect_positions(
        self,
        element: ET.Element,
        current_title_number: str,
        positions: list[GaebX83Position],
    ) -> None:
        for child in element:
            tag_name = self._local_name(child.tag)

            if tag_name == "BoQCtgy":
                title_number = self._normalize_number(
                    child.get("RNoPart", "")
                )

                self._collect_positions(
                    element=child,
                    current_title_number=title_number,
                    positions=positions,
                )

            elif tag_name == "Item":
                positions.append(
                    self._create_position(
                        item=child,
                        title_number=current_title_number,
                    )
                )

            else:
                self._collect_positions(
                    element=child,
                    current_title_number=current_title_number,
                    positions=positions,
                )

    def _create_position(
        self,
        item: ET.Element,
        title_number: str,
    ) -> GaebX83Position:
        item_number = self._normalize_number(
            item.get("RNoPart", "")
        )

        quantity = self._read_decimal(
            item.find(
                "gaeb:Qty",
                self._NAMESPACE,
            )
        )

        unit = self._read_text(
            item.find(
                "gaeb:QU",
                self._NAMESPACE,
            )
        )

        short_text = self._extract_short_text(item)

        return GaebX83Position(
            title_number=title_number,
            item_number=item_number,
            quantity=quantity,
            unit=unit,
            short_text=short_text,
        )

    def _extract_short_text(
        self,
        item: ET.Element,
    ) -> str:
        outline_text = item.find(
            (
                "gaeb:Description/"
                "gaeb:CompleteText/"
                "gaeb:OutlineText/"
                "gaeb:OutlTxt/"
                "gaeb:TextOutlTxt"
            ),
            self._NAMESPACE,
        )

        if outline_text is None:
            return ""

        text_parts = [
            text.strip()
            for text in outline_text.itertext()
            if text.strip()
        ]

        return " ".join(text_parts)

    @staticmethod
    def _read_text(
        element: ET.Element | None,
    ) -> str | None:
        if element is None or element.text is None:
            return None

        value = element.text.strip()

        return value or None

    @staticmethod
    def _read_decimal(
        element: ET.Element | None,
    ) -> Decimal | None:
        if element is None or element.text is None:
            return None

        value = element.text.strip()

        if not value:
            return None

        return Decimal(value)

    @staticmethod
    def _normalize_number(
        value: str,
    ) -> str:
        normalized_value = value.strip()

        if normalized_value.isdigit():
            return str(int(normalized_value))

        return normalized_value

    @staticmethod
    def _local_name(
        tag: str,
    ) -> str:
        return tag.rsplit("}", maxsplit=1)[-1]
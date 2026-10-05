from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import xml.etree.ElementTree as ET
import time


@dataclass(frozen=True, slots=True)
class GaebX83Position:
    category_numbers: tuple[str, ...]
    item_number: str
    quantity: Decimal | None
    unit: str | None
    short_text: str

    @property
    def group_id(self) -> str:
        """
        Бизнес-номер позиции без Penka-компонента.

        Пример:

            category_numbers = ("1", "1")
            item_number = "50"

            group_id = "1.1.50"
        """
        return ".".join(
            (
                *self.category_numbers,
                self.item_number,
            )
        )

    @property
    def title_number(self) -> str:
        """
        Совместимое представление полного GAEB-пути категории.

        Примеры:

            ("1",)
            -> "1"

            ("1", "1")
            -> "1.1"
        """
        return ".".join(
            self.category_numbers
        )

    @property
    def oz(self) -> str:
        """
        Построить восьмизначную OZ TAIFUN.

        Для текущего X83 структура должна быть:

            раздел       2 цифры
            подраздел    2 цифры
            позиция      4 цифры

        Пример:

            1 / 1 / 50
            -> 01 01 0050
            -> 01010050
        """
        if len(self.category_numbers) == 1:
            raw_title_number = self.category_numbers[0]
            raw_sub_title_number = "0"

        elif len(self.category_numbers) == 2:
            raw_title_number = self.category_numbers[0]
            raw_sub_title_number = self.category_numbers[1]

        else:
            raise RuntimeError(
                "TAIFUN OZ requires one or two GAEB category levels. "
                f"Position {self.group_id!r} contains "
                f"{len(self.category_numbers)} levels."
            )

        title_number = self._normalize_numeric_part(
            raw_title_number,
            description="GAEB title number",
        )

        sub_title_number = self._normalize_numeric_part(
            raw_sub_title_number,
            description="GAEB sub-title number",
        )

        item_number = self._normalize_numeric_part(
            self.item_number,
            description="GAEB item number",
        )

        if len(title_number) > 2:
            raise RuntimeError(
                f"GAEB title number is too long for TAIFUN OZ: "
                f"{title_number!r}"
            )

        if len(sub_title_number) > 2:
            raise RuntimeError(
                f"GAEB sub-title number is too long for TAIFUN OZ: "
                f"{sub_title_number!r}"
            )

        if len(item_number) > 4:
            raise RuntimeError(
                f"GAEB item number is too long for TAIFUN OZ: "
                f"{item_number!r}"
            )

        return (
                title_number.zfill(2)
                + sub_title_number.zfill(2)
                + item_number.zfill(4)
        )

    @property
    def display_number(self) -> str:
        oz = self.oz

        return (
            f"{oz[:2]}."
            f"{oz[2:4]}."
            f"{oz[4:]}"
        )

    @staticmethod
    def _normalize_numeric_part(
        value: str,
        *,
        description: str,
    ) -> str:
        normalized_value = value.strip()

        if not normalized_value or not normalized_value.isdigit():
            raise RuntimeError(
                f"{description} must contain digits only: "
                f"{value!r}"
            )

        return str(
            int(normalized_value)
        )


class GaebX83Reader:
    """
    Читает реальные позиции GAEB X83.

    Namespace определяется непосредственно из файла, поэтому
    поддерживаются как DA83/3.2, так и DA83/3.3.

    Обход начинается только с главного BoQBody. Вложенные BoQBody
    не обходятся повторно, поэтому позиции не дублируются.
    """

    def read_positions(
        self,
        source_path: Path,
    ) -> tuple[GaebX83Position, ...]:
        if not source_path.is_file():
            raise FileNotFoundError(
                f"GAEB file was not found: {source_path}"
            )

        total_started_at = time.perf_counter()

        stage_started_at = time.perf_counter()
        tree = ET.parse(source_path)
        root = tree.getroot()
        print(
            f"[GAEB TIMING] XML parse: "
            f"{time.perf_counter() - stage_started_at:.3f}s",
            flush=True,
        )

        stage_started_at = time.perf_counter()
        namespace_uri = self._namespace_uri(root)

        namespace = {
            "gaeb": namespace_uri,
        }

        boq = root.find(
            ".//gaeb:BoQ",
            namespace,
        )

        if boq is None:
            raise RuntimeError(
                "GAEB X83 contains no BoQ element."
            )

        boq_body = boq.find(
            "gaeb:BoQBody",
            namespace,
        )

        if boq_body is None:
            raise RuntimeError(
                "GAEB X83 contains no main BoQBody element."
            )

        positions: list[GaebX83Position] = []

        stage_started_at = time.perf_counter()
        self._collect_positions(
            element=boq_body,
            category_numbers=(),
            positions=positions,
            namespace=namespace,
        )
        print(
            f"[GAEB TIMING] Collect positions: "
            f"{time.perf_counter() - stage_started_at:.3f}s "
            f"({len(positions)} rows)",
            flush=True,
        )

        if not positions:
            raise RuntimeError(
                "No GAEB positions were found in the X83 file."
            )

        stage_started_at = time.perf_counter()
        self._assert_unique_group_ids(
            positions
        )

        # TAIFUN OZ is intentionally not generated or validated here.
        # The X83 reader only returns the real GAEB hierarchy.
        # TAIFUN position numbers are built later from the file's BoQBkdn
        # structure by OfferCalculationPlanBuilder.
        print(
            f"[GAEB TIMING] Validation: "
            f"{time.perf_counter() - stage_started_at:.3f}s",
            flush=True,
        )
        print(
            f"[GAEB TIMING] TOTAL read_positions: "
            f"{time.perf_counter() - total_started_at:.3f}s",
            flush=True,
        )

        return tuple(positions)

    def _collect_positions(
        self,
        *,
        element: ET.Element,
        category_numbers: tuple[str, ...],
        positions: list[GaebX83Position],
        namespace: dict[str, str],
    ) -> None:
        for child in element:
            tag_name = self._local_name(
                child.tag
            )

            if tag_name == "BoQCtgy":
                category_number = self._normalize_number(
                    child.get(
                        "RNoPart",
                        "",
                    )
                )

                if not category_number:
                    raise RuntimeError(
                        "GAEB category contains no RNoPart."
                    )

                self._collect_positions(
                    element=child,
                    category_numbers=(
                        *category_numbers,
                        category_number,
                    ),
                    positions=positions,
                    namespace=namespace,
                )

                continue

            if tag_name == "Item":
                positions.append(
                    self._create_position(
                        item=child,
                        category_numbers=category_numbers,
                        namespace=namespace,
                    )
                )

                continue

            self._collect_positions(
                element=child,
                category_numbers=category_numbers,
                positions=positions,
                namespace=namespace,
            )

    def _create_position(
        self,
        *,
        item: ET.Element,
        category_numbers: tuple[str, ...],
        namespace: dict[str, str],
    ) -> GaebX83Position:
        item_number = self._normalize_number(
            item.get(
                "RNoPart",
                "",
            )
        )

        if not item_number:
            raise RuntimeError(
                "GAEB item contains no RNoPart."
            )

        quantity = self._read_decimal(
            item.find(
                "gaeb:Qty",
                namespace,
            )
        )

        unit = self._read_text(
            item.find(
                "gaeb:QU",
                namespace,
            )
        )

        short_text = self._extract_short_text(
            item=item,
            namespace=namespace,
        )

        return GaebX83Position(
            category_numbers=category_numbers,
            item_number=item_number,
            quantity=quantity,
            unit=unit,
            short_text=short_text,
        )

    def _extract_short_text(
        self,
        *,
        item: ET.Element,
        namespace: dict[str, str],
    ) -> str:
        outline_text = item.find(
            (
                "gaeb:Description/"
                "gaeb:CompleteText/"
                "gaeb:OutlineText/"
                "gaeb:OutlTxt/"
                "gaeb:TextOutlTxt"
            ),
            namespace,
        )

        if outline_text is None:
            return ""

        text_parts = [
            text.strip()
            for text in outline_text.itertext()
            if text.strip()
        ]

        return " ".join(
            text_parts
        )

    @staticmethod
    def _assert_unique_group_ids(
        positions: list[GaebX83Position],
    ) -> None:
        seen_group_ids: set[str] = set()

        for position in positions:
            if position.group_id in seen_group_ids:
                raise RuntimeError(
                    "Duplicate GAEB group ID found: "
                    f"{position.group_id!r}"
                )

            seen_group_ids.add(
                position.group_id
            )

    @staticmethod
    def _assert_unique_oz(
        positions: list[GaebX83Position],
    ) -> None:
        seen_oz: set[str] = set()

        for position in positions:
            oz = position.oz

            if oz in seen_oz:
                raise RuntimeError(
                    "Duplicate TAIFUN OZ generated from GAEB: "
                    f"{oz!r}"
                )

            seen_oz.add(oz)

    @staticmethod
    def _namespace_uri(
        root: ET.Element,
    ) -> str:
        tag = root.tag

        if not tag.startswith("{") or "}" not in tag:
            raise RuntimeError(
                "GAEB root element contains no XML namespace."
            )

        return tag[
            1:tag.index("}")
        ]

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
            return str(
                int(normalized_value)
            )

        return normalized_value

    @staticmethod
    def _local_name(
        tag: str,
    ) -> str:
        return tag.rsplit(
            "}",
            maxsplit=1,
        )[-1]
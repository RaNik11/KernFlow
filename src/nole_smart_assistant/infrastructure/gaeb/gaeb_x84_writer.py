from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Mapping

from lxml import etree


DA83_NAMESPACE = "http://www.gaeb.de/GAEB_DA_XML/DA83/3.3"
DA84_NAMESPACE = "http://www.gaeb.de/GAEB_DA_XML/DA84/3.3"

NS83 = {"gaeb": DA83_NAMESPACE}

ZERO_BOQ_ID = "00000000000000000000000000000000"


class GaebX84Writer:
    """
    Creates a GAEB DA84 file from a GAEB DA83 file.

    Confirmed behaviour:

    - DA83 namespace becomes DA84.
    - DP changes from 83 to 84.
    - Project structure, category IDs and item IDs remain unchanged.
    - Priced items receive:
        UP = unit price
        IT = quantity * unit price
    - Category and document totals are calculated.

    Price keys may be:

    - GAEB item ID:
        "id6448"

    - Position path:
        "01.1"
    """

    def __init__(
        self,
        *,
        bidder_name: str = "",
        dp_number: str = "",
        vat_rate: Decimal | str = Decimal("19.00"),
    ) -> None:
        self._bidder_name = bidder_name
        self._dp_number = dp_number
        self._vat_rate = self._to_decimal(
            vat_rate,
            field_name="vat_rate",
        )

    def write(
        self,
        source_x83: Path,
        output_x84: Path,
        prices: Mapping[str, Decimal | str | int | float],
    ) -> Path:
        source_x83 = Path(source_x83)
        output_x84 = Path(output_x84)

        if not source_x83.is_file():
            raise FileNotFoundError(
                f"GAEB X83 file not found: {source_x83}"
            )

        source_tree = etree.parse(str(source_x83))
        source_root = source_tree.getroot()

        self._validate_source(source_tree, source_root)

        price_map = self._normalise_prices(prices)

        root = etree.Element(
            self._q84("GAEB"),
            nsmap={None: DA84_NAMESPACE},
        )

        self._create_gaeb_info(
            root=root,
            source_tree=source_tree,
        )

        self._create_project_info(
            root=root,
            source_tree=source_tree,
        )

        award = etree.SubElement(
            root,
            self._q84("Award"),
        )

        etree.SubElement(
            award,
            self._q84("DP"),
        ).text = "84"

        self._create_award_info(
            award=award,
            source_tree=source_tree,
        )

        self._create_contractor(award)

        source_boq = source_tree.find(
            ".//gaeb:Award/gaeb:BoQ",
            namespaces=NS83,
        )

        if source_boq is None:
            raise ValueError(
                "Source X83 contains no Award/BoQ element."
            )

        boq = etree.SubElement(
            award,
            self._q84("BoQ"),
            self._copy_attributes(source_boq),
        )

        boq_info = etree.SubElement(
            boq,
            self._q84("BoQInfo"),
        )

        self._copy_boq_info(
            source_boq=source_boq,
            target_boq_info=boq_info,
        )

        source_boq_body = source_boq.find(
            "gaeb:BoQBody",
            namespaces=NS83,
        )

        if source_boq_body is None:
            raise ValueError(
                "Source X83 contains no BoQBody element."
            )

        boq_body = etree.SubElement(
            boq,
            self._q84("BoQBody"),
        )

        net_total = Decimal("0.00")

        for source_category in source_boq_body.findall(
            "gaeb:BoQCtgy",
            namespaces=NS83,
        ):
            category, category_total = self._create_category(
                source_category=source_category,
                parent_position="",
                prices=price_map,
            )

            boq_body.append(category)
            net_total += category_total

        net_total = self._money(net_total)

        vat_amount = self._money(
            net_total * self._vat_rate / Decimal("100")
        )

        gross_total = self._money(
            net_total + vat_amount
        )

        totals = etree.SubElement(
            boq_info,
            self._q84("Totals"),
        )

        etree.SubElement(
            totals,
            self._q84("Total"),
        ).text = self._format_money(net_total)

        etree.SubElement(
            totals,
            self._q84("VAT"),
        ).text = self._format_vat(self._vat_rate)

        etree.SubElement(
            totals,
            self._q84("TotalGross"),
        ).text = self._format_money(gross_total)

        output_x84.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        etree.ElementTree(root).write(
            str(output_x84),
            encoding="UTF-8",
            xml_declaration=True,
            pretty_print=True,
        )

        return output_x84

    def _create_category(
        self,
        *,
        source_category: etree._Element,
        parent_position: str,
        prices: Mapping[str, Decimal],
    ) -> tuple[etree._Element, Decimal]:
        category = etree.Element(
            self._q84("BoQCtgy"),
            self._copy_attributes(source_category),
        )

        category_number = (
            source_category.get("RNoPart") or ""
        ).strip()

        category_position = ".".join(
            part
            for part in (
                parent_position,
                category_number,
            )
            if part
        )

        source_body = source_category.find(
            "gaeb:BoQBody",
            namespaces=NS83,
        )

        category_total = Decimal("0.00")

        if source_body is not None:
            target_body = etree.SubElement(
                category,
                self._q84("BoQBody"),
            )

            source_itemlist = source_body.find(
                "gaeb:Itemlist",
                namespaces=NS83,
            )

            if source_itemlist is not None:
                target_itemlist = etree.SubElement(
                    target_body,
                    self._q84("Itemlist"),
                )

                for source_item in source_itemlist.findall(
                    "gaeb:Item",
                    namespaces=NS83,
                ):
                    target_item, item_total = self._create_item(
                        source_item=source_item,
                        category_position=category_position,
                        prices=prices,
                    )

                    target_itemlist.append(target_item)
                    category_total += item_total

            for child_category in source_body.findall(
                "gaeb:BoQCtgy",
                namespaces=NS83,
            ):
                target_child, child_total = self._create_category(
                    source_category=child_category,
                    parent_position=category_position,
                    prices=prices,
                )

                target_body.append(target_child)
                category_total += child_total

        category_total = self._money(category_total)

        totals = etree.SubElement(
            category,
            self._q84("Totals"),
        )

        etree.SubElement(
            totals,
            self._q84("Total"),
        ).text = self._format_money(category_total)

        return category, category_total

    def _create_item(
        self,
        *,
        source_item: etree._Element,
        category_position: str,
        prices: Mapping[str, Decimal],
    ) -> tuple[etree._Element, Decimal]:
        target_item = self._copy_to_da84(source_item)

        item_id = (
            source_item.get("ID") or ""
        ).strip()

        item_number = (
            source_item.get("RNoPart") or ""
        ).strip()

        position = ".".join(
            part
            for part in (
                category_position,
                item_number,
            )
            if part
        )

        unit_price = self._find_unit_price(
            prices=prices,
            item_id=item_id,
            position=position,
        )

        if unit_price is None:
            return target_item, Decimal("0.00")

        quantity_text = source_item.findtext(
            "gaeb:Qty",
            namespaces=NS83,
        )

        if not quantity_text:
            raise ValueError(
                f"Position {position!r} has a price but no Qty."
            )

        quantity = self._to_decimal(
            quantity_text,
            field_name=f"Qty of {position}",
        )

        item_total = self._money(
            quantity * unit_price
        )

        for tag_name in ("UP", "IT"):
            existing_element = target_item.find(
                self._q84(tag_name)
            )

            if existing_element is not None:
                target_item.remove(existing_element)

        description = target_item.find(
            self._q84("Description")
        )

        insert_index = (
            target_item.index(description)
            if description is not None
            else len(target_item)
        )

        up_element = etree.Element(
            self._q84("UP")
        )
        up_element.text = self._format_unit_price(
            unit_price
        )
        target_item.insert(
            insert_index,
            up_element,
        )

        it_element = etree.Element(
            self._q84("IT")
        )
        it_element.text = self._format_money(
            item_total
        )
        target_item.insert(
            insert_index + 1,
            it_element,
        )

        return target_item, item_total

    @staticmethod
    def _find_unit_price(
        *,
        prices: Mapping[str, Decimal],
        item_id: str,
        position: str,
    ) -> Decimal | None:
        if item_id and item_id in prices:
            return prices[item_id]

        if position and position in prices:
            return prices[position]

        return None

    def _create_gaeb_info(
        self,
        *,
        root: etree._Element,
        source_tree: etree._ElementTree,
    ) -> None:
        now = datetime.now()

        source_info = source_tree.find(
            ".//gaeb:GAEBInfo",
            namespaces=NS83,
        )

        info = etree.SubElement(
            root,
            self._q84("GAEBInfo"),
        )

        version = (
            source_info.findtext(
                "gaeb:Version",
                namespaces=NS83,
            )
            if source_info is not None
            else None
        )

        version_date = (
            source_info.findtext(
                "gaeb:VersDate",
                namespaces=NS83,
            )
            if source_info is not None
            else None
        )

        etree.SubElement(
            info,
            self._q84("Version"),
        ).text = version or "3.3"

        etree.SubElement(
            info,
            self._q84("VersDate"),
        ).text = version_date or "2021-05"

        etree.SubElement(
            info,
            self._q84("Date"),
        ).text = now.strftime("%Y-%m-%d")

        etree.SubElement(
            info,
            self._q84("Time"),
        ).text = now.strftime("%H:%M:%S")

        etree.SubElement(
            info,
            self._q84("ProgSystem"),
        ).text = "NOLE Smart Assistant"

        etree.SubElement(
            info,
            self._q84("ProgName"),
        ).text = "NOLE Smart Assistant"

    def _create_project_info(
        self,
        *,
        root: etree._Element,
        source_tree: etree._ElementTree,
    ) -> None:
        source_project = source_tree.find(
            ".//gaeb:PrjInfo",
            namespaces=NS83,
        )

        project = etree.SubElement(
            root,
            self._q84("PrjInfo"),
        )

        for tag_name in ("NamePrj", "LblPrj"):
            value = (
                source_project.findtext(
                    f"gaeb:{tag_name}",
                    namespaces=NS83,
                )
                if source_project is not None
                else None
            )

            etree.SubElement(
                project,
                self._q84(tag_name),
            ).text = value or ""

    def _create_award_info(
            self,
            *,
            award: etree._Element,
            source_tree: etree._ElementTree,
    ) -> None:
        source_info = source_tree.find(
            ".//gaeb:Award/gaeb:AwardInfo",
            namespaces=NS83,
        )

        award_info = etree.SubElement(
            award,
            self._q84("AwardInfo"),
        )

        source_boq_id = None

        if source_info is not None:
            source_boq_id = source_info.findtext(
                "gaeb:BoQID",
                namespaces=NS83,
            )

        etree.SubElement(
            award_info,
            self._q84("BoQID"),
        ).text = source_boq_id or ZERO_BOQ_ID

        currency = (
            source_info.findtext(
                "gaeb:Cur",
                namespaces=NS83,
            )
            if source_info is not None
            else None
        )

        currency_label = (
            source_info.findtext(
                "gaeb:CurLbl",
                namespaces=NS83,
            )
            if source_info is not None
            else None
        )

        etree.SubElement(
            award_info,
            self._q84("Cur"),
        ).text = currency or "EUR"

        etree.SubElement(
            award_info,
            self._q84("CurLbl"),
        ).text = currency_label or "Euro"

    def _create_contractor(
        self,
        award: etree._Element,
    ) -> None:
        contractor = etree.SubElement(
            award,
            self._q84("CTR"),
        )

        address = etree.SubElement(
            contractor,
            self._q84("Address"),
        )

        etree.SubElement(
            address,
            self._q84("Name1"),
        ).text = self._bidder_name

        etree.SubElement(
            contractor,
            self._q84("DPNo"),
        ).text = self._dp_number

    def _copy_boq_info(
        self,
        *,
        source_boq: etree._Element,
        target_boq_info: etree._Element,
    ) -> None:
        source_info = source_boq.find(
            "gaeb:BoQInfo",
            namespaces=NS83,
        )

        if source_info is None:
            return

        name = source_info.findtext(
            "gaeb:Name",
            namespaces=NS83,
        )

        etree.SubElement(
            target_boq_info,
            self._q84("Name"),
        ).text = self._dp_number or name or ""

        for source_breakdown in source_info.findall(
            "gaeb:BoQBkdn",
            namespaces=NS83,
        ):
            target_boq_info.append(
                self._copy_to_da84(source_breakdown)
            )

    def _validate_source(
        self,
        source_tree: etree._ElementTree,
        source_root: etree._Element,
    ) -> None:
        expected_root = f"{{{DA83_NAMESPACE}}}GAEB"

        if source_root.tag != expected_root:
            raise ValueError(
                "Expected GAEB DA83 version 3.3, "
                f"but got: {source_root.tag!r}"
            )

        data_phase = source_tree.findtext(
            ".//gaeb:Award/gaeb:DP",
            namespaces=NS83,
        )

        if data_phase != "83":
            raise ValueError(
                f"Expected GAEB DP 83, but got: {data_phase!r}"
            )

    def _normalise_prices(
        self,
        prices: Mapping[str, Decimal | str | int | float],
    ) -> dict[str, Decimal]:
        result: dict[str, Decimal] = {}

        for raw_key, raw_value in prices.items():
            key = str(raw_key).strip()

            if not key:
                raise ValueError(
                    "Price key must not be empty."
                )

            unit_price = self._to_decimal(
                raw_value,
                field_name=f"price of {key}",
            )

            if unit_price < 0:
                raise ValueError(
                    f"Unit price must not be negative: {key!r}"
                )

            result[key] = unit_price

        return result

    def _copy_to_da84(
        self,
        source: etree._Element,
    ) -> etree._Element:
        target = etree.Element(
            self._q84(etree.QName(source).localname),
            self._copy_attributes(source),
        )

        target.text = source.text

        for source_child in source:
            target.append(
                self._copy_to_da84(source_child)
            )

        return target

    @staticmethod
    def _copy_attributes(
        element: etree._Element,
    ) -> dict[str, str]:
        return dict(element.attrib)

    @staticmethod
    def _q84(tag_name: str) -> str:
        return f"{{{DA84_NAMESPACE}}}{tag_name}"

    @staticmethod
    def _to_decimal(
        value: Decimal | str | int | float,
        *,
        field_name: str,
    ) -> Decimal:
        try:
            return Decimal(
                str(value)
                .strip()
                .replace(",", ".")
            )
        except InvalidOperation as exc:
            raise ValueError(
                f"Invalid decimal value for {field_name}: {value!r}"
            ) from exc

    @staticmethod
    def _money(value: Decimal) -> Decimal:
        return value.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    @staticmethod
    def _format_money(value: Decimal) -> str:
        rounded = GaebX84Writer._money(value)
        return f"{rounded:.2f}"

    @staticmethod
    def _format_unit_price(value: Decimal) -> str:
        rounded = value.quantize(
            Decimal("0.001"),
            rounding=ROUND_HALF_UP,
        )

        return f"{rounded:.3f}"

    @staticmethod
    def _format_vat(value: Decimal) -> str:
        rounded = value.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

        return f"{rounded:.2f}"
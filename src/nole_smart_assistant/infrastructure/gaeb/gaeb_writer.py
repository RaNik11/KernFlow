from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import xml.etree.ElementTree as ET

from nole_smart_assistant.application.gaeb.gaeb_document import (
    GaebDocument,
)
from nole_smart_assistant.application.gaeb.gaeb_position import (
    GaebPosition,
)


class GaebWriter:
    """Schreibt ein GAEB-DA-XML-Dokument mit Mengen und Preisen."""

    _NAMESPACE = "http://www.gaeb.de/GAEB_DA_XML/DA83/3.3"

    def write(
        self,
        document: GaebDocument,
        output_path: Path,
    ) -> None:
        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        ET.register_namespace("", self._NAMESPACE)

        root = self._create_root(document)
        tree = ET.ElementTree(root)

        ET.indent(tree, space="    ")

        tree.write(
            output_path,
            encoding="utf-8",
            xml_declaration=True,
        )

    def _create_root(
        self,
        document: GaebDocument,
    ) -> ET.Element:
        root = self._element("GAEB")

        self._add_gaeb_info(root)
        self._add_project_info(root, document)
        self._add_award(root, document)

        return root

    def _add_gaeb_info(
        self,
        root: ET.Element,
    ) -> None:
        now = datetime.now()

        gaeb_info = self._sub_element(
            root,
            "GAEBInfo",
        )

        self._add_text(
            gaeb_info,
            "Version",
            "3.3",
        )
        self._add_text(
            gaeb_info,
            "VersDate",
            "2021-05",
        )
        self._add_text(
            gaeb_info,
            "Date",
            now.strftime("%Y-%m-%d"),
        )
        self._add_text(
            gaeb_info,
            "Time",
            now.strftime("%H:%M:%S"),
        )
        self._add_text(
            gaeb_info,
            "ProgSystem",
            "NOLE Smart Assistant",
        )
        self._add_text(
            gaeb_info,
            "ProgName",
            "NOLE Smart Assistant",
        )

    def _add_project_info(
        self,
        root: ET.Element,
        document: GaebDocument,
    ) -> None:
        project_info = self._sub_element(
            root,
            "PrjInfo",
        )

        self._add_text(
            project_info,
            "NamePrj",
            document.project_name,
        )
        self._add_text(
            project_info,
            "LblPrj",
            document.project_name,
        )
        self._add_text(
            project_info,
            "Cur",
            "EUR",
        )
        self._add_text(
            project_info,
            "CurLbl",
            "Euro",
        )

    def _add_award(
        self,
        root: ET.Element,
        document: GaebDocument,
    ) -> None:
        award = self._sub_element(
            root,
            "Award",
        )

        self._add_text(
            award,
            "DP",
            "83",
        )

        award_info = self._sub_element(
            award,
            "AwardInfo",
        )

        self._add_text(
            award_info,
            "Cur",
            "EUR",
        )
        self._add_text(
            award_info,
            "CurLbl",
            "Euro",
        )

        boq = self._sub_element(
            award,
            "BoQ",
            attributes={
                "ID": "boq-1",
            },
        )

        self._add_boq_info(boq)
        self._add_boq_body(
            boq=boq,
            document=document,
        )

    def _add_boq_info(
        self,
        boq: ET.Element,
    ) -> None:
        boq_info = self._sub_element(
            boq,
            "BoQInfo",
        )

        self._add_text(
            boq_info,
            "Name",
            "01",
        )
        self._add_text(
            boq_info,
            "LblBoQ",
            "NOLE Angebot",
        )
        self._add_text(
            boq_info,
            "OutlCompl",
            "AllTxt",
        )

        self._add_boq_breakdown(
            boq_info=boq_info,
            breakdown_type="BoQLevel",
            label="Titel",
            length="2",
        )

        self._add_boq_breakdown(
            boq_info=boq_info,
            breakdown_type="Item",
            label=None,
            length="4",
        )

    def _add_boq_breakdown(
        self,
        boq_info: ET.Element,
        breakdown_type: str,
        label: str | None,
        length: str,
    ) -> None:
        breakdown = self._sub_element(
            boq_info,
            "BoQBkdn",
        )

        self._add_text(
            breakdown,
            "Type",
            breakdown_type,
        )

        if label is not None:
            self._add_text(
                breakdown,
                "LblBoQBkdn",
                label,
            )

        self._add_text(
            breakdown,
            "Length",
            length,
        )
        self._add_text(
            breakdown,
            "Num",
            "Yes",
        )

    def _add_boq_body(
        self,
        boq: ET.Element,
        document: GaebDocument,
    ) -> None:
        boq_body = self._sub_element(
            boq,
            "BoQBody",
        )

        category = self._sub_element(
            boq_body,
            "BoQCtgy",
            attributes={
                "ID": "category-1",
                "RNoPart": "01",
            },
        )

        self._add_category_label(
            category=category,
            label=document.project_name,
        )

        category_body = self._sub_element(
            category,
            "BoQBody",
        )

        item_list = self._sub_element(
            category_body,
            "Itemlist",
        )

        for index, position in enumerate(
            document.positions,
            start=1,
        ):
            self._add_position(
                item_list=item_list,
                position=position,
                index=index,
            )

    def _add_category_label(
        self,
        category: ET.Element,
        label: str,
    ) -> None:
        label_text = self._sub_element(
            category,
            "LblTx",
        )

        paragraph = self._sub_element(
            label_text,
            "p",
        )

        span = self._sub_element(
            paragraph,
            "span",
        )

        span.text = label

    def _add_position(
        self,
        item_list: ET.Element,
        position: GaebPosition,
        index: int,
    ) -> None:
        item = self._sub_element(
            item_list,
            "Item",
            attributes={
                "ID": f"item-{index}",
                "RNoPart": self._normalize_position_number(
                    position.position_id,
                    index,
                ),
            },
        )

        self._add_text(
            item,
            "Qty",
            self._format_quantity(position.quantity),
        )

        self._add_text(
            item,
            "QU",
            position.unit,
        )

        self._add_description(
            item=item,
            description=position.description,
        )

        self._add_price_data(
            item=item,
            position=position,
        )

    def _add_price_data(
        self,
        item: ET.Element,
        position: GaebPosition,
    ) -> None:
        price_components = self._sub_element(
            item,
            "PriceComponents",
        )

        self._add_price_component(
            parent=price_components,
            component_type="Material",
            label="Mat. EK",
            value=position.material_unit_price,
        )

        self._add_price_component(
            parent=price_components,
            component_type="Labor",
            label="Lohn",
            value=position.labor_unit_price,
        )

        self._add_price_component(
            parent=price_components,
            component_type="Equipment",
            label="Gerät",
            value=position.equipment_unit_price,
        )

        self._add_price_component(
            parent=price_components,
            component_type="Other",
            label="Sonstiges",
            value=position.other_unit_price,
        )

        self._add_text(
            item,
            "UP",
            self._format_money(
                position.calculated_unit_price,
            ),
        )

        self._add_text(
            item,
            "TotalPrice",
            self._format_money(
                position.calculated_total_price,
            ),
        )

    def _add_price_component(
        self,
        parent: ET.Element,
        component_type: str,
        label: str,
        value: Decimal,
    ) -> None:
        component = self._sub_element(
            parent,
            "PriceComponent",
            attributes={
                "Type": component_type,
            },
        )

        self._add_text(
            component,
            "Label",
            label,
        )

        self._add_text(
            component,
            "Value",
            self._format_money(value),
        )

    def _add_description(
        self,
        item: ET.Element,
        description: str,
    ) -> None:
        description_element = self._sub_element(
            item,
            "Description",
        )

        complete_text = self._sub_element(
            description_element,
            "CompleteText",
        )

        detail_text = self._sub_element(
            complete_text,
            "DetailTxt",
        )

        text = self._sub_element(
            detail_text,
            "Text",
        )

        paragraph = self._sub_element(
            text,
            "p",
        )

        span = self._sub_element(
            paragraph,
            "span",
        )

        span.text = description

        outline_text = self._sub_element(
            complete_text,
            "OutlineText",
        )

        outl_txt = self._sub_element(
            outline_text,
            "OutlTxt",
        )

        text_outl_txt = self._sub_element(
            outl_txt,
            "TextOutlTxt",
        )

        outline_paragraph = self._sub_element(
            text_outl_txt,
            "p",
        )

        outline_span = self._sub_element(
            outline_paragraph,
            "span",
        )

        outline_span.text = description

    @staticmethod
    def _normalize_position_number(
        position_id: str,
        fallback_index: int,
    ) -> str:
        normalized = position_id.strip()

        if not normalized:
            return str(fallback_index)

        return normalized

    @staticmethod
    def _format_quantity(
        value: Decimal,
    ) -> str:
        return str(
            value.quantize(
                Decimal("0.001"),
                rounding=ROUND_HALF_UP,
            )
        )

    @staticmethod
    def _format_money(
        value: Decimal,
    ) -> str:
        return str(
            value.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )
        )

    def _element(
        self,
        tag_name: str,
        attributes: dict[str, str] | None = None,
    ) -> ET.Element:
        return ET.Element(
            self._qualified_tag(tag_name),
            attributes or {},
        )

    def _sub_element(
        self,
        parent: ET.Element,
        tag_name: str,
        attributes: dict[str, str] | None = None,
    ) -> ET.Element:
        return ET.SubElement(
            parent,
            self._qualified_tag(tag_name),
            attributes or {},
        )

    def _add_text(
        self,
        parent: ET.Element,
        tag_name: str,
        value: str,
    ) -> ET.Element:
        element = self._sub_element(
            parent,
            tag_name,
        )

        element.text = value

        return element

    def _qualified_tag(
        self,
        tag_name: str,
    ) -> str:
        return f"{{{self._NAMESPACE}}}{tag_name}"
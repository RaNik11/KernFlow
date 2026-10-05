from decimal import Decimal
from pathlib import Path
import xml.etree.ElementTree as ET

from nole_smart_assistant.application.gaeb.gaeb_document import (
    GaebDocument,
)
from nole_smart_assistant.application.gaeb.gaeb_position import (
    GaebPosition,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_writer import (
    GaebWriter,
)


def test_write_penka_price_as_material_ek(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "Penka_angebot.X83"

    position = GaebPosition(
        position_id="000006",
        description="Wickelfalzrohr EN 12237 NW 100 à 3m",
        quantity=Decimal("45"),
        unit="m",

        # PREIS из Penka:
        material_unit_price=Decimal("4.08"),
    )

    document = GaebDocument(
        project_name="Penka Test",
        positions=(position,),
    )

    writer = GaebWriter()

    writer.write(
        document=document,
        output_path=output_path,
    )

    assert output_path.exists()

    namespace = {
        "gaeb": "http://www.gaeb.de/GAEB_DA_XML/DA83/3.3",
    }

    root = ET.parse(output_path).getroot()

    item = root.find(
        ".//gaeb:Item[@RNoPart='000006']",
        namespace,
    )

    assert item is not None

    quantity = item.findtext(
        "gaeb:Qty",
        namespaces=namespace,
    )

    unit = item.findtext(
        "gaeb:QU",
        namespaces=namespace,
    )

    material_price = item.findtext(
        (
            "gaeb:PriceComponents/"
            "gaeb:PriceComponent[@Type='Material']/"
            "gaeb:Value"
        ),
        namespaces=namespace,
    )

    unit_price = item.findtext(
        "gaeb:UP",
        namespaces=namespace,
    )

    total_price = item.findtext(
        "gaeb:TotalPrice",
        namespaces=namespace,
    )

    assert Decimal(quantity) == Decimal("45.000")
    assert unit == "m"

    # Penka PREIS -> GAEB Mat. EK
    assert Decimal(material_price) == Decimal("4.08")

    # EP = Material + Lohn + Gerät + Sonstiges
    assert Decimal(unit_price) == Decimal("4.08")

    # GP = Menge × EP
    assert Decimal(total_price) == Decimal("183.60")
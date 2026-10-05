from decimal import Decimal
from pathlib import Path

from lxml import etree

from nole_smart_assistant.infrastructure.gaeb.gaeb_x84_writer import (
    DA84_NAMESPACE,
    GaebX84Writer,
    ZERO_BOQ_ID,
)



NS84 = {"gaeb": DA84_NAMESPACE}


def test_gaeb_x84_writer_creates_priced_x84() -> None:
    project_root = Path(__file__).resolve().parents[2]

    source_x83 = (
        project_root
        / "data"
        / "input"
        / "1671-1 LV Lüftung MBS BA1 - E-Bau_V33.X83"
    )

    output_x84 = (
        project_root
        / "data"
        / "output"
        / "generated_offer.X84"
    )

    assert source_x83.is_file(), (
        f"Source X83 file not found: {source_x83}"
    )

    writer = GaebX84Writer(
        bidder_name="NOLE Service GmbH",
        dp_number="220034",
        vat_rate=Decimal("19.00"),
    )

    result_path = writer.write(
        source_x83=source_x83,
        output_x84=output_x84,
        prices={
            "01.1": Decimal("12.890"),
        },
    )

    assert result_path == output_x84
    assert output_x84.is_file()

    tree = etree.parse(str(output_x84))
    source_tree = etree.parse(str(source_x83))

    source_boq_id = source_tree.findtext(
        ".//gaeb:Award/gaeb:AwardInfo/gaeb:BoQID",
        namespaces={
            "gaeb": "http://www.gaeb.de/GAEB_DA_XML/DA83/3.3",
        },
    )

    generated_boq_id = tree.findtext(
        ".//gaeb:Award/gaeb:AwardInfo/gaeb:BoQID",
        namespaces=NS84,
    )

    print(f"SOURCE BoQID:    {source_boq_id}")
    print(f"GENERATED BoQID: {generated_boq_id}")

    root = tree.getroot()
    assert generated_boq_id == ZERO_BOQ_ID
    assert root.tag == f"{{{DA84_NAMESPACE}}}GAEB"

    data_phase = tree.findtext(
        ".//gaeb:Award/gaeb:DP",
        namespaces=NS84,
    )

    assert data_phase == "84"

    priced_item = _find_item(
        tree=tree,
        category_number="01",
        item_number="1",
    )

    assert priced_item is not None

    unit_price = priced_item.findtext(
        "gaeb:UP",
        namespaces=NS84,
    )

    item_total = priced_item.findtext(
        "gaeb:IT",
        namespaces=NS84,
    )

    assert unit_price == "12.890"
    assert item_total == "193.35"

    category_total = tree.findtext(
        (
            ".//gaeb:BoQCtgy[@RNoPart='01']"
            "/gaeb:Totals"
            "/gaeb:Total"
        ),
        namespaces=NS84,
    )

    net_total = tree.findtext(
        (
            ".//gaeb:BoQ"
            "/gaeb:BoQInfo"
            "/gaeb:Totals"
            "/gaeb:Total"
        ),
        namespaces=NS84,
    )

    vat_rate = tree.findtext(
        (
            ".//gaeb:BoQ"
            "/gaeb:BoQInfo"
            "/gaeb:Totals"
            "/gaeb:VAT"
        ),
        namespaces=NS84,
    )

    gross_total = tree.findtext(
        (
            ".//gaeb:BoQ"
            "/gaeb:BoQInfo"
            "/gaeb:Totals"
            "/gaeb:TotalGross"
        ),
        namespaces=NS84,
    )

    assert category_total == "193.35"
    assert net_total == "193.35"
    assert vat_rate == "19.00"
    assert gross_total == "230.09"

    print()
    print("=" * 100)
    print(f"GENERATED X84: {output_x84}")
    print("=" * 100)
    print(f"UP: {unit_price}")
    print(f"IT: {item_total}")
    print(f"NET TOTAL: {net_total}")
    print(f"VAT: {vat_rate}")
    print(f"GROSS TOTAL: {gross_total}")


def _find_item(
    *,
    tree: etree._ElementTree,
    category_number: str,
    item_number: str,
) -> etree._Element | None:
    result = tree.xpath(
        (
            ".//gaeb:BoQCtgy[@RNoPart=$category_number]"
            "/gaeb:BoQBody"
            "/gaeb:Itemlist"
            "/gaeb:Item[@RNoPart=$item_number]"
        ),
        namespaces=NS84,
        category_number=category_number,
        item_number=item_number,
    )

    return result[0] if result else None
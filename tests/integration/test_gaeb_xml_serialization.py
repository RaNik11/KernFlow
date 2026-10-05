from pathlib import Path

from lxml import etree


def test_find_up_components() -> None:
    project_root = Path(__file__).resolve().parents[2]

    source = (
        project_root
        / "data"
        / "input"
        / "Schule_angebot.X83"
    )

    tree = etree.parse(str(source))
    root = tree.getroot()

    print()

    for tag in (
        "UPComp1",
        "UPComp2",
        "UPComp3",
        "UPComp4",
        "UPComp5",
        "UPComp6",
    ):
        elements = root.xpath(
            f".//*[local-name()='{tag}']"
        )

        print(f"{tag}: {len(elements)}")

        for element in elements[:5]:
            print(
                etree.tostring(
                    element,
                    encoding="unicode",
                    pretty_print=True,
                )
            )
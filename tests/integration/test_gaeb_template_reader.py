from decimal import Decimal
from pathlib import Path

from nole_smart_assistant.infrastructure.gaeb.gaeb_template_reader import (
    GaebTemplateReader,
)


def test_read_gaeb_template_items() -> None:
    project_root = Path(__file__).resolve().parents[2]

    input_directory = (
        project_root
        / "data"
        / "input"
    )

    gaeb_files = tuple(
        path
        for path in input_directory.iterdir()
        if path.is_file()
        and path.suffix.lower() == ".x83"
        and "schule_angebot" in path.stem.lower()
    )

    assert gaeb_files, (
        "Keine Schule-Angebot-X83-Datei gefunden.\n"
        f"Ordner: {input_directory}"
    )

    assert len(gaeb_files) == 1, (
        "Mehrere Schule-Angebot-X83-Dateien gefunden:\n"
        + "\n".join(
            str(path)
            for path in gaeb_files
        )
    )

    gaeb_file = gaeb_files[0]

    reader = GaebTemplateReader()
    items = reader.read_items(gaeb_file)

    print()
    print("============================================================")
    print(f"Datei: {gaeb_file.name}")
    print(f"Items gefunden: {len(items)}")
    print("============================================================")

    for item in items:
        short_description = " ".join(
            item.description.split()
        )[:120]

        print(
            f"{item.index:02d} | "
            f"RNoPart={item.rno_part:<6} | "
            f"Qty={str(item.quantity):<10} | "
            f"QU={item.unit:<5} | "
            f"{short_description}"
        )

    print("============================================================")

    assert len(items) == 77

    first_item = items[0]

    assert first_item.index == 1
    assert first_item.rno_part == "1"
    assert first_item.quantity == Decimal("15.000")
    assert first_item.unit == "m"
    assert first_item.description
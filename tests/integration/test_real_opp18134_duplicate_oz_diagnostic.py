from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from nole_smart_assistant.infrastructure.gaeb.gaeb_x83_reader import (
    GaebX83Position,
    GaebX83Reader,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

GAEB_X83 = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "TestenoudelaStefi.x83"
)


@pytest.mark.integration
def test_real_opp18134_duplicate_oz_diagnostic() -> None:
    assert GAEB_X83.is_file()

    reader = GaebX83Reader()

    tree = ET.parse(GAEB_X83)
    root = tree.getroot()

    namespace_uri = reader._namespace_uri(root)

    namespace = {
        "gaeb": namespace_uri,
    }

    boq = root.find(
        ".//gaeb:BoQ",
        namespace,
    )

    assert boq is not None

    boq_body = boq.find(
        "gaeb:BoQBody",
        namespace,
    )

    assert boq_body is not None

    positions: list[GaebX83Position] = []

    reader._collect_positions(
        element=boq_body,
        category_numbers=(),
        positions=positions,
        namespace=namespace,
    )

    assert positions

    positions_by_oz: dict[
        str,
        list[GaebX83Position],
    ] = defaultdict(list)

    for position in positions:
        positions_by_oz[position.oz].append(position)

    duplicate_groups = {
        oz: grouped_positions
        for oz, grouped_positions in positions_by_oz.items()
        if len(grouped_positions) > 1
    }

    print()
    print("=" * 120)
    print("OPP18134 DUPLICATE OZ DIAGNOSTIC")
    print("=" * 120)
    print(f"GAEB positions  : {len(positions)}")
    print(f"Unique OZ       : {len(positions_by_oz)}")
    print(f"Duplicate OZ    : {len(duplicate_groups)}")
    print()

    for oz, grouped_positions in list(
        duplicate_groups.items()
    )[:30]:
        print(f"OZ: {oz}")

        for position in grouped_positions:
            print(
                "  "
                f"group_id={position.group_id!r} | "
                f"categories={position.category_numbers!r} | "
                f"item={position.item_number!r} | "
                f"quantity={position.quantity!r} | "
                f"unit={position.unit!r} | "
                f"text={position.short_text!r}"
            )

        print("-" * 120)

    assert duplicate_groups
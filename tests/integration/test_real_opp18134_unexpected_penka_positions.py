from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
import re

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[2]

GAEB_X83 = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "TestenoudelaStefi.x83"
)

PENKA_PDF = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "Preisedelastefi.pdf"
)


def _project_gaeb_group_id(position) -> str | None:
    category_parts = [
        part.strip()
        for part in position.title_number.split(".")
        if part.strip()
    ]

    if len(category_parts) != 3:
        return None

    wrapper_number, plant_number, group_number = (
        category_parts
    )

    if wrapper_number != "1":
        return None

    return ".".join(
        (
            str(int(group_number)),
            str(int(plant_number)),
            str(int(position.item_number)),
        )
    )


def _normalize_text(value: str) -> str:
    normalized = value.casefold()

    normalized = normalized.replace("ue", "u")
    normalized = normalized.replace("oe", "o")
    normalized = normalized.replace("ae", "a")
    normalized = normalized.replace("ß", "ss")

    normalized = re.sub(
        r"[^a-z0-9]+",
        " ",
        normalized,
    )

    return " ".join(normalized.split())


def _description_similarity(
    penka_description: str,
    gaeb_description: str,
) -> float:
    normalized_penka = _normalize_text(
        penka_description
    )
    normalized_gaeb = _normalize_text(
        gaeb_description
    )

    if not normalized_penka or not normalized_gaeb:
        return 0.0

    return SequenceMatcher(
        None,
        normalized_penka,
        normalized_gaeb,
    ).ratio()


@pytest.mark.integration
def test_real_opp18134_prints_gaeb_candidates_for_unexpected_penka() -> None:
    assert GAEB_X83.is_file()
    assert PENKA_PDF.is_file()

    builder = OfferCalculationPlanBuilder()

    gaeb_positions = builder._read_nested_gaeb_positions(
        GAEB_X83
    )

    extracted_text = PdfReader().read(
        PENKA_PDF
    )

    extracted_positions = (
        builder._component_extractor.extract(
            extracted_text
        )
    )

    price_by_oz = (
        builder._component_extractor.build_price_map(
            extracted_positions
        )
    )

    components_by_base_oz = defaultdict(list)

    for component in extracted_positions:
        components_by_base_oz[
            component.base_oz
        ].append(component)

    projected_gaeb_positions = []

    for position in gaeb_positions:
        projected_oz = _project_gaeb_group_id(
            position
        )

        if projected_oz is None:
            continue

        projected_gaeb_positions.append(
            (
                projected_oz,
                position,
            )
        )

    projected_gaeb_oz_values = {
        projected_oz
        for projected_oz, _ in projected_gaeb_positions
    }

    unexpected_penka = sorted(
        set(price_by_oz) - projected_gaeb_oz_values,
        key=lambda value: tuple(
            int(part)
            for part in value.split(".")
        ),
    )

    print()
    print("=" * 150)
    print("OPP18134 UNEXPECTED PENKA -> GAEB CANDIDATES")
    print("=" * 150)
    print(f"Unexpected Penka groups: {len(unexpected_penka)}")
    print()

    for penka_oz in unexpected_penka:
        penka_parts = penka_oz.split(".")
        penka_title = ".".join(
            penka_parts[:2]
        )

        penka_description = " | ".join(
            component.description
            for component in components_by_base_oz[
                penka_oz
            ]
        )

        candidates = []

        for projected_oz, gaeb_position in (
            projected_gaeb_positions
        ):
            projected_parts = projected_oz.split(".")

            if ".".join(projected_parts[:2]) != penka_title:
                continue

            similarity = _description_similarity(
                penka_description,
                gaeb_position.short_text,
            )

            candidates.append(
                (
                    similarity,
                    projected_oz,
                    gaeb_position,
                )
            )

        candidates.sort(
            key=lambda value: value[0],
            reverse=True,
        )

        print(
            f"PENKA {penka_oz} | "
            f"Mat.-EK={price_by_oz[penka_oz]}"
        )
        print(
            f"  TEXT: {penka_description}"
        )

        for (
            similarity,
            projected_oz,
            gaeb_position,
        ) in candidates[:3]:
            print(
                "  CANDIDATE "
                f"{projected_oz:<12} | "
                f"score={similarity:.3f} | "
                f"qty={gaeb_position.quantity!r:<16} | "
                f"{gaeb_position.short_text}"
            )

        print("-" * 150)

    assert len(unexpected_penka) == 37
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PENKA_PDF_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "Preisedelastefi.pdf"
)

GAEB_X83_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "TestenoudelaStefi.x83"
)

TEST_VERSION = (
    "2026-08-06-v1-all-source-description-expansion-read-only"
)

EXPECTED_COMPLETE_GAEB_POSITION_COUNT = 1194
EXPECTED_SEED_ROW_COUNT = 181
EXPECTED_READY_SEED_COUNT = 179
EXPECTED_UNRESOLVED_SEED_COUNT = 2

CONTROL_PRICES = {
    "10120150": Decimal("4.66"),
    "10120160": Decimal("8.02"),
    "10120170": Decimal("8.02"),
    "10120180": Decimal("6.50"),
    "10120190": Decimal("9.69"),
}

CONTROL_SOURCE_POSITIONS = {
    "10120150": "10220100",
    "10120160": "10220110",
    "10120170": "10220120",
    "10120180": "10220130",
    "10120190": "10220140",
}

_MAX_PRINTED_CONFLICT_TARGETS = 30


@dataclass(frozen=True, slots=True)
class _GaebRow:
    gaeb_index: int
    position_number: str
    description: str
    quantity: Decimal
    unit: str


@dataclass(frozen=True, slots=True)
class _MergedRow:
    gaeb_index: int
    position_number: str
    description: str
    quantity: Decimal
    unit: str
    material_price: Decimal
    source_positions: tuple[str, ...]
    is_ready_seed: bool


@pytest.mark.integration
@pytest.mark.real_data
def test_real_opp18134_all_source_description_expansion_read_only() -> None:
    """
    Build a safe read-only Mat.-EK expansion from every ready seed position.

    Source of truth:

    - the existing production ``build()`` plan;
    - every ready seed row, independent of its top group;
    - the complete nested GAEB position sequence;
    - normalized Beschreibung + Einheit as the expansion key.

    Safety rules:

    - quantity and OZ are not part of the matching key;
    - original ready seed rows always keep their own Mat.-EK;
    - a key with exactly one source price may expand to every GAEB row;
    - a key with multiple source prices must not expand to non-seed rows;
    - empty Beschreibung or Einheit must not be used for expansion;
    - the result stays unique and ordered by the real GAEB index;
    - TAIFUN is never opened and no production file is changed.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    builder = OfferCalculationPlanBuilder()

    seed_plan = builder.build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    seed_rows = tuple(seed_plan.material_rows)
    ready_seed_rows = tuple(
        row
        for row in seed_rows
        if row.is_ready
    )
    unresolved_seed_rows = tuple(
        row
        for row in seed_rows
        if not row.is_ready
    )

    assert len(seed_rows) == EXPECTED_SEED_ROW_COUNT
    assert len(ready_seed_rows) == EXPECTED_READY_SEED_COUNT
    assert len(unresolved_seed_rows) == EXPECTED_UNRESOLVED_SEED_COUNT

    breakdown_lengths = (
        builder._read_taifun_breakdown_lengths(  # noqa: SLF001
            GAEB_X83_FILE
        )
    )
    complete_gaeb_positions = (
        builder._normalize_gaeb_positions(  # noqa: SLF001
            builder._read_nested_gaeb_positions(  # noqa: SLF001
                GAEB_X83_FILE
            )
        )
    )

    gaeb_rows = _build_gaeb_rows(
        builder=builder,
        gaeb_positions=complete_gaeb_positions,
        breakdown_lengths=breakdown_lengths,
    )

    assert (
        len(gaeb_rows)
        == EXPECTED_COMPLETE_GAEB_POSITION_COUNT
    )

    gaeb_row_by_position = {
        row.position_number: row
        for row in gaeb_rows
    }

    assert len(gaeb_row_by_position) == len(gaeb_rows)

    missing_seed_positions = tuple(
        sorted(
            row.position_number
            for row in seed_rows
            if row.position_number
            not in gaeb_row_by_position
        )
    )

    assert not missing_seed_positions, (
        "Seed positions are missing from the complete GAEB structure: "
        f"{missing_seed_positions!r}"
    )

    ready_seed_by_position = {
        row.position_number: row
        for row in ready_seed_rows
    }

    assert len(ready_seed_by_position) == len(ready_seed_rows)

    prices_by_key: dict[
        tuple[str, str],
        set[Decimal],
    ] = defaultdict(set)
    source_positions_by_key: dict[
        tuple[str, str],
        list[str],
    ] = defaultdict(list)
    display_description_by_key: dict[
        tuple[str, str],
        str,
    ] = {}
    display_unit_by_key: dict[
        tuple[str, str],
        str,
    ] = {}
    unusable_source_positions: list[str] = []

    for seed_row in ready_seed_rows:
        gaeb_row = gaeb_row_by_position[
            seed_row.position_number
        ]
        description_key = (
            builder._description_key(  # noqa: SLF001
                description=gaeb_row.description,
                unit=gaeb_row.unit,
            )
        )

        if not all(description_key):
            unusable_source_positions.append(
                seed_row.position_number
            )
            continue

        assert seed_row.material_price is not None

        prices_by_key[description_key].add(
            Decimal(seed_row.material_price)
        )
        source_positions_by_key[description_key].append(
            seed_row.position_number
        )
        display_description_by_key.setdefault(
            description_key,
            gaeb_row.description,
        )
        display_unit_by_key.setdefault(
            description_key,
            gaeb_row.unit,
        )

    conflicting_prices_by_key = {
        description_key: tuple(sorted(prices))
        for description_key, prices
        in prices_by_key.items()
        if len(prices) > 1
    }
    safe_price_by_key = {
        description_key: next(iter(prices))
        for description_key, prices
        in prices_by_key.items()
        if len(prices) == 1
    }

    merged_rows = _build_merged_rows(
        builder=builder,
        gaeb_rows=gaeb_rows,
        ready_seed_by_position=ready_seed_by_position,
        safe_price_by_key=safe_price_by_key,
        source_positions_by_key=source_positions_by_key,
    )

    merged_position_numbers = {
        row.position_number
        for row in merged_rows
    }
    ready_seed_position_numbers = set(
        ready_seed_by_position
    )
    additional_rows = tuple(
        row
        for row in merged_rows
        if not row.is_ready_seed
    )
    additional_position_numbers = {
        row.position_number
        for row in additional_rows
    }

    assert len(merged_position_numbers) == len(merged_rows)
    assert len({row.gaeb_index for row in merged_rows}) == len(
        merged_rows
    )
    assert tuple(row.gaeb_index for row in merged_rows) == tuple(
        sorted(row.gaeb_index for row in merged_rows)
    )
    assert (
        ready_seed_position_numbers
        <= merged_position_numbers
    )
    assert additional_rows

    _assert_seed_prices_are_preserved(
        merged_rows=merged_rows,
        ready_seed_by_position=ready_seed_by_position,
    )
    _assert_all_safe_targets_are_present(
        builder=builder,
        gaeb_rows=gaeb_rows,
        merged_position_numbers=merged_position_numbers,
        safe_price_by_key=safe_price_by_key,
    )
    _assert_conflicts_do_not_expand(
        builder=builder,
        gaeb_rows=gaeb_rows,
        additional_position_numbers=(
            additional_position_numbers
        ),
        conflicting_prices_by_key=(
            conflicting_prices_by_key
        ),
    )

    merged_row_by_position = {
        row.position_number: row
        for row in merged_rows
    }

    _assert_control_rows(
        merged_row_by_position=merged_row_by_position,
    )

    resolved_unresolved_rows = tuple(
        row
        for row in unresolved_seed_rows
        if row.position_number in merged_position_numbers
    )
    still_unresolved_rows = tuple(
        row
        for row in unresolved_seed_rows
        if row.position_number not in merged_position_numbers
    )

    conflict_target_positions = (
        _conflict_target_positions(
            builder=builder,
            gaeb_rows=gaeb_rows,
            conflicting_prices_by_key=(
                conflicting_prices_by_key
            ),
        )
    )
    blocked_conflict_target_positions = (
        conflict_target_positions
        - ready_seed_position_numbers
    )

    _print_summary(
        seed_rows=seed_rows,
        ready_seed_rows=ready_seed_rows,
        unresolved_seed_rows=unresolved_seed_rows,
        gaeb_rows=gaeb_rows,
        usable_source_key_count=len(prices_by_key),
        unusable_source_positions=tuple(
            sorted(unusable_source_positions)
        ),
        safe_price_by_key=safe_price_by_key,
        conflicting_prices_by_key=(
            conflicting_prices_by_key
        ),
        merged_rows=merged_rows,
        additional_rows=additional_rows,
        resolved_unresolved_rows=(
            resolved_unresolved_rows
        ),
        still_unresolved_rows=still_unresolved_rows,
        blocked_conflict_target_positions=(
            blocked_conflict_target_positions
        ),
    )
    _print_control_rows(
        merged_row_by_position=merged_row_by_position,
    )
    _print_conflicts(
        builder=builder,
        gaeb_rows=gaeb_rows,
        conflicting_prices_by_key=(
            conflicting_prices_by_key
        ),
        source_positions_by_key=(
            source_positions_by_key
        ),
        display_description_by_key=(
            display_description_by_key
        ),
        display_unit_by_key=display_unit_by_key,
    )
    _print_group_coverage(
        gaeb_rows=gaeb_rows,
        ready_seed_rows=ready_seed_rows,
        merged_rows=merged_rows,
    )


def _build_gaeb_rows(
    *,
    builder: OfferCalculationPlanBuilder,
    gaeb_positions: list,
    breakdown_lengths: tuple[int, ...],
) -> tuple[_GaebRow, ...]:
    rows: list[_GaebRow] = []
    seen_position_numbers: set[str] = set()

    for gaeb_index, position in enumerate(
        gaeb_positions
    ):
        position_number = (
            builder._build_taifun_position_number(  # noqa: SLF001
                title_number=str(
                    position.title_number
                ),
                item_number=str(
                    position.item_number
                ),
                breakdown_lengths=(
                    breakdown_lengths
                ),
            )
        )

        if position_number in seen_position_numbers:
            raise AssertionError(
                "Duplicate complete TAIFUN position number in GAEB: "
                f"{position_number}"
            )

        seen_position_numbers.add(position_number)
        rows.append(
            _GaebRow(
                gaeb_index=gaeb_index,
                position_number=position_number,
                description=" ".join(
                    str(position.short_text).split()
                ),
                quantity=Decimal(position.quantity),
                unit=" ".join(
                    str(position.unit).split()
                ),
            )
        )

    return tuple(rows)


def _build_merged_rows(
    *,
    builder: OfferCalculationPlanBuilder,
    gaeb_rows: tuple[_GaebRow, ...],
    ready_seed_by_position: dict[str, object],
    safe_price_by_key: dict[
        tuple[str, str],
        Decimal,
    ],
    source_positions_by_key: dict[
        tuple[str, str],
        list[str],
    ],
) -> tuple[_MergedRow, ...]:
    merged_rows: list[_MergedRow] = []

    for gaeb_row in gaeb_rows:
        seed_row = ready_seed_by_position.get(
            gaeb_row.position_number
        )
        description_key = (
            builder._description_key(  # noqa: SLF001
                description=gaeb_row.description,
                unit=gaeb_row.unit,
            )
        )

        if seed_row is not None:
            material_price = getattr(
                seed_row,
                "material_price",
            )
            assert material_price is not None

            merged_rows.append(
                _MergedRow(
                    gaeb_index=gaeb_row.gaeb_index,
                    position_number=(
                        gaeb_row.position_number
                    ),
                    description=gaeb_row.description,
                    quantity=gaeb_row.quantity,
                    unit=gaeb_row.unit,
                    material_price=Decimal(
                        material_price
                    ),
                    source_positions=(
                        tuple(
                            source_positions_by_key.get(
                                description_key,
                                [gaeb_row.position_number],
                            )
                        )
                    ),
                    is_ready_seed=True,
                )
            )
            continue

        if not all(description_key):
            continue

        material_price = safe_price_by_key.get(
            description_key
        )

        if material_price is None:
            continue

        merged_rows.append(
            _MergedRow(
                gaeb_index=gaeb_row.gaeb_index,
                position_number=gaeb_row.position_number,
                description=gaeb_row.description,
                quantity=gaeb_row.quantity,
                unit=gaeb_row.unit,
                material_price=material_price,
                source_positions=tuple(
                    source_positions_by_key[
                        description_key
                    ]
                ),
                is_ready_seed=False,
            )
        )

    return tuple(merged_rows)


def _assert_seed_prices_are_preserved(
    *,
    merged_rows: tuple[_MergedRow, ...],
    ready_seed_by_position: dict[str, object],
) -> None:
    merged_row_by_position = {
        row.position_number: row
        for row in merged_rows
    }

    for position_number, seed_row in (
        ready_seed_by_position.items()
    ):
        merged_row = merged_row_by_position[
            position_number
        ]
        seed_material_price = getattr(
            seed_row,
            "material_price",
        )

        assert seed_material_price is not None
        assert merged_row.is_ready_seed
        assert merged_row.material_price == Decimal(
            seed_material_price
        )


def _assert_all_safe_targets_are_present(
    *,
    builder: OfferCalculationPlanBuilder,
    gaeb_rows: tuple[_GaebRow, ...],
    merged_position_numbers: set[str],
    safe_price_by_key: dict[
        tuple[str, str],
        Decimal,
    ],
) -> None:
    expected_safe_target_positions = {
        row.position_number
        for row in gaeb_rows
        if builder._description_key(  # noqa: SLF001
            description=row.description,
            unit=row.unit,
        )
        in safe_price_by_key
    }

    assert (
        expected_safe_target_positions
        <= merged_position_numbers
    )


def _assert_conflicts_do_not_expand(
    *,
    builder: OfferCalculationPlanBuilder,
    gaeb_rows: tuple[_GaebRow, ...],
    additional_position_numbers: set[str],
    conflicting_prices_by_key: dict[
        tuple[str, str],
        tuple[Decimal, ...],
    ],
) -> None:
    for gaeb_row in gaeb_rows:
        description_key = (
            builder._description_key(  # noqa: SLF001
                description=gaeb_row.description,
                unit=gaeb_row.unit,
            )
        )

        if description_key not in (
            conflicting_prices_by_key
        ):
            continue

        assert (
            gaeb_row.position_number
            not in additional_position_numbers
        ), (
            "A conflicting description key was expanded to a non-seed "
            f"position: {gaeb_row.position_number}"
        )


def _assert_control_rows(
    *,
    merged_row_by_position: dict[
        str,
        _MergedRow,
    ],
) -> None:
    for position_number, expected_price in (
        CONTROL_PRICES.items()
    ):
        assert position_number in merged_row_by_position

        row = merged_row_by_position[
            position_number
        ]

        assert not row.is_ready_seed
        assert row.material_price == expected_price
        assert (
            CONTROL_SOURCE_POSITIONS[position_number]
            in row.source_positions
        )


def _conflict_target_positions(
    *,
    builder: OfferCalculationPlanBuilder,
    gaeb_rows: tuple[_GaebRow, ...],
    conflicting_prices_by_key: dict[
        tuple[str, str],
        tuple[Decimal, ...],
    ],
) -> set[str]:
    return {
        row.position_number
        for row in gaeb_rows
        if builder._description_key(  # noqa: SLF001
            description=row.description,
            unit=row.unit,
        )
        in conflicting_prices_by_key
    }


def _print_summary(
    *,
    seed_rows: tuple,
    ready_seed_rows: tuple,
    unresolved_seed_rows: tuple,
    gaeb_rows: tuple[_GaebRow, ...],
    usable_source_key_count: int,
    unusable_source_positions: tuple[str, ...],
    safe_price_by_key: dict[
        tuple[str, str],
        Decimal,
    ],
    conflicting_prices_by_key: dict[
        tuple[str, str],
        tuple[Decimal, ...],
    ],
    merged_rows: tuple[_MergedRow, ...],
    additional_rows: tuple[_MergedRow, ...],
    resolved_unresolved_rows: tuple,
    still_unresolved_rows: tuple,
    blocked_conflict_target_positions: set[str],
) -> None:
    print()
    print("=" * 140)
    print(
        "OPP18134 - ALL-SOURCE DESCRIPTION EXPANSION READ-ONLY"
    )
    print("=" * 140)
    print(f"TEST VERSION:                     {TEST_VERSION}")
    print(f"Complete GAEB positions:          {len(gaeb_rows)}")
    print(f"Seed plan rows:                   {len(seed_rows)}")
    print(f"Ready seed rows:                  {len(ready_seed_rows)}")
    print(f"Unresolved seed rows:             {len(unresolved_seed_rows)}")
    print(f"Usable source description keys:   {usable_source_key_count}")
    print(f"Unusable ready source rows:       {len(unusable_source_positions)}")
    print(f"Safe unique-price keys:           {len(safe_price_by_key)}")
    print(f"Conflicting description keys:     {len(conflicting_prices_by_key)}")
    print(f"Merged ready rows:                {len(merged_rows)}")
    print(f"Additional safe matches:          {len(additional_rows)}")
    print(f"Resolved original unresolved:     {len(resolved_unresolved_rows)}")
    print(f"Still unresolved original rows:   {len(still_unresolved_rows)}")
    print(
        "Blocked non-seed conflict rows:    "
        f"{len(blocked_conflict_target_positions)}"
    )
    print("TAIFUN writes performed:           0")
    print("Production files changed:          0")

    if unusable_source_positions:
        print("-" * 140)
        print("UNUSABLE READY SOURCE POSITIONS")

        for position_number in unusable_source_positions:
            print(position_number)

    print("-" * 140)
    print("ORIGINAL UNRESOLVED SEED POSITIONS")

    for row in unresolved_seed_rows:
        if row in resolved_unresolved_rows:
            status = "RESOLVED BY SAFE SOURCE"
        else:
            status = "STILL UNRESOLVED"

        print(f"{row.position_number} | {status}")

    print("=" * 140)


def _print_control_rows(
    *,
    merged_row_by_position: dict[
        str,
        _MergedRow,
    ],
) -> None:
    print()
    print("=" * 140)
    print("CONTROL EXPANDED ROWS")
    print("=" * 140)

    for position_number in CONTROL_PRICES:
        row = merged_row_by_position[position_number]
        print(
            f"{row.position_number} | "
            f"gaeb_index={row.gaeb_index} | "
            f"Mat.-EK={row.material_price} | "
            f"unit={row.unit!r} | "
            f"sources={row.source_positions!r} | "
            f"{row.description}"
        )

    print("=" * 140)


def _print_conflicts(
    *,
    builder: OfferCalculationPlanBuilder,
    gaeb_rows: tuple[_GaebRow, ...],
    conflicting_prices_by_key: dict[
        tuple[str, str],
        tuple[Decimal, ...],
    ],
    source_positions_by_key: dict[
        tuple[str, str],
        list[str],
    ],
    display_description_by_key: dict[
        tuple[str, str],
        str,
    ],
    display_unit_by_key: dict[
        tuple[str, str],
        str,
    ],
) -> None:
    print()
    print("=" * 140)
    print("CONFLICTING DESCRIPTION KEYS - EXPANSION BLOCKED")
    print("=" * 140)

    if not conflicting_prices_by_key:
        print("NONE")
        print("=" * 140)
        return

    gaeb_rows_by_key: dict[
        tuple[str, str],
        list[_GaebRow],
    ] = defaultdict(list)

    for gaeb_row in gaeb_rows:
        description_key = (
            builder._description_key(  # noqa: SLF001
                description=gaeb_row.description,
                unit=gaeb_row.unit,
            )
        )

        if description_key in conflicting_prices_by_key:
            gaeb_rows_by_key[description_key].append(
                gaeb_row
            )

    for conflict_number, description_key in enumerate(
        sorted(conflicting_prices_by_key),
        start=1,
    ):
        target_positions = [
            row.position_number
            for row in gaeb_rows_by_key[
                description_key
            ]
        ]
        printed_targets = target_positions[
            :_MAX_PRINTED_CONFLICT_TARGETS
        ]
        remaining_count = (
            len(target_positions)
            - len(printed_targets)
        )
        remaining_suffix = (
            f", ... +{remaining_count}"
            if remaining_count > 0
            else ""
        )

        print(
            f"[{conflict_number:03d}] "
            f"prices={conflicting_prices_by_key[description_key]!r} | "
            f"unit={display_unit_by_key[description_key]!r}"
        )
        print(
            "      Beschreibung: "
            f"{display_description_by_key[description_key]}"
        )
        print(
            "      Seed positions: "
            + ", ".join(
                source_positions_by_key[description_key]
            )
        )
        print(
            "      GAEB targets:    "
            + ", ".join(printed_targets)
            + remaining_suffix
        )
        print("-" * 140)

    print("=" * 140)


def _print_group_coverage(
    *,
    gaeb_rows: tuple[_GaebRow, ...],
    ready_seed_rows: tuple,
    merged_rows: tuple[_MergedRow, ...],
) -> None:
    gaeb_count_by_group: dict[str, int] = defaultdict(int)
    seed_count_by_group: dict[str, int] = defaultdict(int)
    merged_count_by_group: dict[str, int] = defaultdict(int)

    for row in gaeb_rows:
        gaeb_count_by_group[
            _top_group(row.position_number)
        ] += 1

    for row in ready_seed_rows:
        seed_count_by_group[
            _top_group(row.position_number)
        ] += 1

    for row in merged_rows:
        merged_count_by_group[
            _top_group(row.position_number)
        ] += 1

    all_groups = sorted(
        set(gaeb_count_by_group)
        | set(seed_count_by_group)
        | set(merged_count_by_group)
    )

    print()
    print("=" * 140)
    print("GROUP COVERAGE")
    print("=" * 140)
    print(
        "GROUP | ALL GAEB | READY SEED | MERGED READY | ADDITIONAL"
    )
    print("-" * 140)

    for group in all_groups:
        seed_count = seed_count_by_group[group]
        merged_count = merged_count_by_group[group]
        print(
            f"{group:>5} | "
            f"{gaeb_count_by_group[group]:>8} | "
            f"{seed_count:>10} | "
            f"{merged_count:>12} | "
            f"{merged_count - seed_count:>10}"
        )

    print("=" * 140)


def _top_group(position_number: str) -> str:
    normalized = str(position_number).strip()

    if len(normalized) != 8 or not normalized.isdigit():
        raise ValueError(
            "TAIFUN position number must contain exactly 8 digits: "
            f"{position_number!r}"
        )

    return normalized[:3]
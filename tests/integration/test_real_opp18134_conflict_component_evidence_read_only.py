from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re
import unicodedata

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from taifun.offer_calculation_writer import (
    MaterialPriceRow,
    TaifunOfferCalculationWriter,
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

TEST_VERSION = "2026-08-03-v1-write-complete-expanded-description-plan"

EXPECTED_PROJECT_TITLE = "Angebot: 220080"
SOURCE_TOP_GROUP = "101"

MATERIAL_MULTI = Decimal("1.15")
WORK_TIME = Decimal("0.30")
WAGE_GROUP = 9

EXPECTED_COMPLETE_GAEB_POSITION_COUNT = 1194
EXPECTED_SEED_ROW_COUNT = 181
EXPECTED_READY_SEED_COUNT = 179
EXPECTED_UNRESOLVED_SEED_COUNT = 2
EXPECTED_SOURCE_READY_ROW_COUNT = 38
EXPECTED_UNIQUE_SOURCE_DESCRIPTION_COUNT = 38
EXPECTED_EXPANDED_PLAN_ROW_COUNT = 155
EXPECTED_SOURCE_ROWS_IN_EXPANDED_PLAN = 38
EXPECTED_NEW_TARGET_ROW_COUNT = 117
EXPECTED_NEW_CROSS_GROUP_ROW_COUNT = 115
EXPECTED_NEW_SAME_GROUP_ROW_COUNT = 2
EXPECTED_FIRST_POSITION = "10110010"


@dataclass(frozen=True, slots=True)
class _GaebRow:
    gaeb_index: int
    position_number: str
    description: str
    quantity: str
    unit: str


@dataclass(frozen=True, slots=True)
class _ExpandedRow:
    gaeb_position_index: int
    position_number: str
    description: str
    quantity: str
    unit: str
    material_price: Decimal
    source_position: str
    is_source_seed: bool


@pytest.mark.integration
@pytest.mark.manual
@pytest.mark.taifun
@pytest.mark.real_data
def test_real_opp18134_writes_complete_expanded_description_plan_to_taifun() -> None:
    """
    Записать и read-back проверить весь безопасный expanded plan OPP18134.

    Источник Mat.-EK:

        только готовые позиции top group 101
        + точное нормализованное Beschreibung
        + Einheit

    В план входят все GAEB-позиции проекта, для которых найден тот же ключ
    Beschreibung + Einheit. Position/OZ не участвует в matching и используется
    только для точной CHintPanel-навигации после построения плана.

    Ожидаемый план:

        38 source-позиций группы 101
        + 117 дополнительных совпадений
        = 155 строк

    Во время countdown пользователь выбирает только первую позицию 10110010
    в колонке Mat.-EK. Все остальные строки writer достигает автоматически,
    записывает четыре расчётных поля и немедленно проверяет их read-back.

    Проект TAIFUN не сохраняется и не закрывается.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    builder = OfferCalculationPlanBuilder()
    seed_plan = builder.build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    seed_rows = tuple(seed_plan.material_rows)
    ready_seed_rows = tuple(row for row in seed_rows if row.is_ready)
    unresolved_seed_rows = tuple(row for row in seed_rows if not row.is_ready)
    source_ready_rows = tuple(
        row
        for row in ready_seed_rows
        if _top_group(row.position_number) == SOURCE_TOP_GROUP
    )

    assert len(seed_rows) == EXPECTED_SEED_ROW_COUNT
    assert len(ready_seed_rows) == EXPECTED_READY_SEED_COUNT
    assert len(unresolved_seed_rows) == EXPECTED_UNRESOLVED_SEED_COUNT
    assert len(source_ready_rows) == EXPECTED_SOURCE_READY_ROW_COUNT

    breakdown_lengths = builder._read_taifun_breakdown_lengths(  # noqa: SLF001
        GAEB_X83_FILE
    )
    raw_gaeb_positions = builder._read_nested_gaeb_positions(  # noqa: SLF001
        GAEB_X83_FILE
    )
    gaeb_positions = builder._normalize_gaeb_positions(  # noqa: SLF001
        raw_gaeb_positions
    )

    assert len(gaeb_positions) == EXPECTED_COMPLETE_GAEB_POSITION_COUNT

    gaeb_rows = _build_gaeb_rows(
        builder=builder,
        gaeb_positions=gaeb_positions,
        breakdown_lengths=breakdown_lengths,
    )
    gaeb_row_by_position = {
        row.position_number: row
        for row in gaeb_rows
    }

    assert len(gaeb_row_by_position) == len(gaeb_rows)

    missing_seed_positions = sorted(
        row.position_number
        for row in seed_rows
        if row.position_number not in gaeb_row_by_position
    )
    assert not missing_seed_positions, (
        "Seed positions are missing from complete GAEB: "
        f"{missing_seed_positions}"
    )

    source_prices_by_key: dict[tuple[str, str], set[Decimal]] = defaultdict(set)
    source_positions_by_key: dict[tuple[str, str], list[str]] = defaultdict(list)

    for source_row in source_ready_rows:
        assert source_row.material_price is not None

        gaeb_row = gaeb_row_by_position[source_row.position_number]
        key = _description_key(
            description=gaeb_row.description,
            unit=gaeb_row.unit,
        )

        assert key[0], (
            "Source seed has no usable Beschreibung: "
            f"{source_row.position_number}"
        )

        source_prices_by_key[key].add(Decimal(source_row.material_price))
        source_positions_by_key[key].append(source_row.position_number)

    assert len(source_prices_by_key) == EXPECTED_UNIQUE_SOURCE_DESCRIPTION_COUNT

    conflicting_source_keys = {
        key: tuple(sorted(prices))
        for key, prices in source_prices_by_key.items()
        if len(prices) > 1
    }
    assert not conflicting_source_keys, (
        "Source group 101 contains different Mat.-EK values for the same "
        f"Beschreibung + Einheit: {conflicting_source_keys}"
    )

    ambiguous_source_positions = {
        key: tuple(sorted(positions))
        for key, positions in source_positions_by_key.items()
        if len(positions) != 1
    }
    assert not ambiguous_source_positions, (
        "Every source description key must resolve to exactly one source row: "
        f"{ambiguous_source_positions}"
    )

    source_price_by_key = {
        key: next(iter(prices))
        for key, prices in source_prices_by_key.items()
    }
    source_position_by_key = {
        key: positions[0]
        for key, positions in source_positions_by_key.items()
    }
    source_position_numbers = {
        row.position_number
        for row in source_ready_rows
    }

    expanded_rows: list[_ExpandedRow] = []

    for gaeb_row in gaeb_rows:
        key = _description_key(
            description=gaeb_row.description,
            unit=gaeb_row.unit,
        )
        material_price = source_price_by_key.get(key)

        if material_price is None:
            continue

        expanded_rows.append(
            _ExpandedRow(
                gaeb_position_index=gaeb_row.gaeb_index,
                position_number=gaeb_row.position_number,
                description=gaeb_row.description,
                quantity=gaeb_row.quantity,
                unit=gaeb_row.unit,
                material_price=material_price,
                source_position=source_position_by_key[key],
                is_source_seed=(
                    gaeb_row.position_number in source_position_numbers
                ),
            )
        )

    expanded_plan = tuple(expanded_rows)
    source_rows_in_plan = tuple(row for row in expanded_plan if row.is_source_seed)
    new_target_rows = tuple(row for row in expanded_plan if not row.is_source_seed)
    new_cross_group_rows = tuple(
        row
        for row in new_target_rows
        if _top_group(row.position_number) != SOURCE_TOP_GROUP
    )
    new_same_group_rows = tuple(
        row
        for row in new_target_rows
        if _top_group(row.position_number) == SOURCE_TOP_GROUP
    )

    assert len(expanded_plan) == EXPECTED_EXPANDED_PLAN_ROW_COUNT
    assert len(source_rows_in_plan) == EXPECTED_SOURCE_ROWS_IN_EXPANDED_PLAN
    assert len(new_target_rows) == EXPECTED_NEW_TARGET_ROW_COUNT
    assert len(new_cross_group_rows) == EXPECTED_NEW_CROSS_GROUP_ROW_COUNT
    assert len(new_same_group_rows) == EXPECTED_NEW_SAME_GROUP_ROW_COUNT

    position_numbers = tuple(row.position_number for row in expanded_plan)
    gaeb_indices = tuple(row.gaeb_position_index for row in expanded_plan)

    assert len(set(position_numbers)) == len(expanded_plan)
    assert len(set(gaeb_indices)) == len(expanded_plan)
    assert gaeb_indices == tuple(sorted(gaeb_indices))
    assert position_numbers[0] == EXPECTED_FIRST_POSITION

    for row in expanded_plan:
        key = _description_key(
            description=row.description,
            unit=row.unit,
        )
        assert row.material_price == source_price_by_key[key]
        assert row.source_position == source_position_by_key[key]
        assert _top_group(row.source_position) == SOURCE_TOP_GROUP

    material_plan = [
        MaterialPriceRow(
            position_number=row.position_number,
            material_price=row.material_price,
            gaeb_position_index=row.gaeb_position_index,
        )
        for row in expanded_plan
    ]

    assert len(material_plan) == EXPECTED_EXPANDED_PLAN_ROW_COUNT
    assert all(row.is_ready for row in material_plan)

    _print_plan_summary(
        expanded_plan=expanded_plan,
        source_rows_in_plan=source_rows_in_plan,
        new_target_rows=new_target_rows,
        new_cross_group_rows=new_cross_group_rows,
        new_same_group_rows=new_same_group_rows,
    )

    result = TaifunOfferCalculationWriter().write(
        material_plan=material_plan,
        material_multi=MATERIAL_MULTI,
        work_time_minutes=WORK_TIME,
        wage_group=WAGE_GROUP,
        expected_window_title_contains=EXPECTED_PROJECT_TITLE,
    )

    assert result.material_written == EXPECTED_EXPANDED_PLAN_ROW_COUNT
    assert result.material_skipped == 0
    assert result.material_multi_written == EXPECTED_EXPANDED_PLAN_ROW_COUNT
    assert result.work_time_written == EXPECTED_EXPANDED_PLAN_ROW_COUNT
    assert result.wage_group_written == EXPECTED_EXPANDED_PLAN_ROW_COUNT
    assert result.fixed_write_count == EXPECTED_EXPANDED_PLAN_ROW_COUNT * 3
    assert result.final_focus_class in {
        "CBindingBrowse",
        "CBindingBrowseEdit",
    }


def _build_gaeb_rows(
    *,
    builder: OfferCalculationPlanBuilder,
    gaeb_positions: list | tuple,
    breakdown_lengths: tuple[int, ...],
) -> tuple[_GaebRow, ...]:
    rows: list[_GaebRow] = []

    for gaeb_index, position in enumerate(gaeb_positions):
        position_number = builder._build_taifun_position_number(  # noqa: SLF001
            title_number=str(position.title_number),
            item_number=str(position.item_number),
            breakdown_lengths=breakdown_lengths,
        )

        rows.append(
            _GaebRow(
                gaeb_index=gaeb_index,
                position_number=position_number,
                description=_clean_text(position.short_text),
                quantity=str(position.quantity),
                unit=_clean_text(position.unit),
            )
        )

    return tuple(rows)


def _print_plan_summary(
    *,
    expanded_plan: tuple[_ExpandedRow, ...],
    source_rows_in_plan: tuple[_ExpandedRow, ...],
    new_target_rows: tuple[_ExpandedRow, ...],
    new_cross_group_rows: tuple[_ExpandedRow, ...],
    new_same_group_rows: tuple[_ExpandedRow, ...],
) -> None:
    rows_by_group: dict[str, list[_ExpandedRow]] = defaultdict(list)

    for row in expanded_plan:
        rows_by_group[_top_group(row.position_number)].append(row)

    print()
    print("=" * 150)
    print("OPP18134 - WRITE COMPLETE EXPANDED DESCRIPTION PLAN")
    print("=" * 150)
    print(f"TEST VERSION:                    {TEST_VERSION}")
    print(f"Expected window:                 {EXPECTED_PROJECT_TITLE}")
    print(f"Source top group:                {SOURCE_TOP_GROUP}")
    print(f"Complete expanded plan rows:     {len(expanded_plan)}")
    print(f"Source rows in plan:             {len(source_rows_in_plan)}")
    print(f"New target rows:                 {len(new_target_rows)}")
    print(f"New target rows, other groups:   {len(new_cross_group_rows)}")
    print(f"New target rows, source group:   {len(new_same_group_rows)}")
    print("-" * 150)
    print("During the countdown select exactly:")
    print()
    print(f"Position: {expanded_plan[0].position_number}")
    print("Column:   Mat.-EK")
    print()
    print(f"Material Multi: {MATERIAL_MULTI}")
    print(f"Arbeitszeit:    {WORK_TIME}")
    print(f"Lohngruppe:     {WAGE_GROUP}")
    print("Every one of the 155 rows is read-back verified.")
    print("The TAIFUN project will NOT be saved or closed.")
    print("-" * 150)
    print("ROWS BY TOP GROUP")

    for group in sorted(rows_by_group):
        group_rows = rows_by_group[group]
        source_count = sum(row.is_source_seed for row in group_rows)
        target_count = len(group_rows) - source_count
        print(
            f"GROUP {group} | rows={len(group_rows)} | "
            f"source={source_count} | target={target_count}"
        )

    print("-" * 150)
    print("CONTROL ROWS")

    for position_number in (
        "10110010",
        "10120920",
        "10210020",
        "10230020",
        "10330050",
        "10430020",
        "10530030",
        "11120030",
    ):
        matches = [
            row
            for row in expanded_plan
            if row.position_number == position_number
        ]

        if not matches:
            print(f"{position_number} | NOT IN EXPANDED PLAN")
            continue

        row = matches[0]
        print(
            f"{row.position_number} | gaeb_index={row.gaeb_position_index} | "
            f"Mat.-EK={row.material_price} | source={row.source_position} | "
            f"unit={row.unit!r} | {row.description}"
        )

    print("=" * 150)


def _description_key(*, description: str, unit: str) -> tuple[str, str]:
    return (
        _normalize_description(description),
        _normalize_unit(unit),
    )


def _normalize_description(value: str) -> str:
    text = unicodedata.normalize("NFKC", _clean_text(value)).casefold()
    text = text.replace("ß", "ss")
    text = text.replace("ø", "o")
    text = text.replace("Ø", "o")
    text = re.sub(r"[^0-9a-zäöü]+", " ", text)
    return " ".join(text.split())


def _normalize_unit(value: str) -> str:
    text = unicodedata.normalize("NFKC", _clean_text(value)).casefold()
    text = text.replace("²", "2").replace("³", "3")
    text = re.sub(r"\s+", "", text)
    return text


def _clean_text(value: object) -> str:
    return " ".join(str(value or "").replace("\xa0", " ").split())


def _top_group(position_number: str) -> str:
    normalized = str(position_number).strip()
    assert len(normalized) == 8 and normalized.isdigit(), normalized
    return normalized[:3]
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from taifun.offer_calculation_writer import (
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

TEST_VERSION = "2026-07-31-v1-all-181-exact-oz-one-pass-write"

MATERIAL_MULTI = Decimal("1.15")
WORK_TIME = Decimal("0.30")
WAGE_GROUP = 9

EXPECTED_PROJECT_TITLE = "Angebot: 220077"

EXPECTED_PLAN_ROW_COUNT = 181
EXPECTED_MATERIAL_WRITTEN_COUNT = 179
EXPECTED_MATERIAL_SKIPPED_COUNT = 2
EXPECTED_FIRST_POSITION = "10110010"
EXPECTED_FIRST_GAEB_INDEX = 0

EXPECTED_SKIPPED_ROWS = {
    "10110130": 12,
    "10210120": 173,
}


@pytest.mark.integration
@pytest.mark.manual
@pytest.mark.taifun
@pytest.mark.real_data
def test_real_opp18134_writes_complete_verified_plan_by_exact_oz() -> None:
    """
    Записать и проверить весь Calculation Plan OPP18134 в TAIFUN Test.

    Пользователь вручную выбирает только первую позицию 10110010 в колонке
    Mat.-EK. Все следующие позиции достигаются автоматически через точную OZ
    из CHintPanel. Пустые, TV, title и continuation-строки пропускаются.

    Для каждой из 181 позиций writer:
    - записывает Material Multi, Arbeitszeit и Lohngruppe 9;
    - записывает Mat.-EK для 179 готовых позиций;
    - оставляет Mat.-EK без изменений у двух нулевых позиций;
    - выполняет один общий forward read-back всех четырёх полей;
    - останавливается немедленно при первом несовпадении.

    Проект не сохраняется и не закрывается.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    material_rows = tuple(plan.material_rows)

    ready_rows = tuple(
        row
        for row in material_rows
        if row.is_ready
    )

    skipped_rows = tuple(
        row
        for row in material_rows
        if not row.is_ready
    )

    assert len(material_rows) == EXPECTED_PLAN_ROW_COUNT
    assert len(ready_rows) == EXPECTED_MATERIAL_WRITTEN_COUNT
    assert len(skipped_rows) == EXPECTED_MATERIAL_SKIPPED_COUNT

    assert (
        material_rows[0].position_number
        == EXPECTED_FIRST_POSITION
    )

    assert (
        material_rows[0].gaeb_position_index
        == EXPECTED_FIRST_GAEB_INDEX
    )

    position_numbers = tuple(
        row.position_number
        for row in material_rows
    )

    gaeb_indices = tuple(
        row.gaeb_position_index
        for row in material_rows
    )

    assert len(set(position_numbers)) == EXPECTED_PLAN_ROW_COUNT
    assert len(set(gaeb_indices)) == EXPECTED_PLAN_ROW_COUNT

    assert position_numbers == tuple(
        sorted(position_numbers)
    )

    assert gaeb_indices == tuple(
        sorted(gaeb_indices)
    )

    actual_skipped_rows = {
        row.position_number: row.gaeb_position_index
        for row in skipped_rows
    }

    assert actual_skipped_rows == EXPECTED_SKIPPED_ROWS

    print()
    print("=" * 120)
    print("OPP18134 - COMPLETE EXACT OZ ONE-PASS VERIFIED WRITE")
    print("=" * 120)
    print(f"TEST VERSION: {TEST_VERSION}")
    print("During the countdown select only:")
    print()
    print(f"Position: {EXPECTED_FIRST_POSITION}")
    print("Column:   Mat.-EK")
    print("-" * 120)
    print(f"Calculation Plan rows:  {len(material_rows)}")
    print(f"Mat.-EK written:        {len(ready_rows)}")
    print(f"Mat.-EK skipped:        {len(skipped_rows)}")
    print(f"Material Multi rows:    {len(material_rows)}")
    print(f"Arbeitszeit rows:       {len(material_rows)}")
    print(f"Lohngruppe rows:        {len(material_rows)}")
    print()
    print("SKIPPED Mat.-EK ROWS")

    for row in skipped_rows:
        print(
            f"  {row.position_number} | "
            f"GAEB index={row.gaeb_position_index} | "
            f"Mat.-EK remains unchanged"
        )

    print("-" * 120)
    print(f"Material Multi: {MATERIAL_MULTI}")
    print(f"Arbeitszeit:    {WORK_TIME}")
    print(f"Lohngruppe:     {WAGE_GROUP}")
    print()
    print(
        "Every row uses exact CHintPanel OZ navigation and one complete "
        "forward read-back pass."
    )
    print("The test stops immediately on the first verification error.")
    print("The TAIFUN project will NOT be saved or closed.")
    print("=" * 120)

    result = TaifunOfferCalculationWriter().write(
        material_plan=list(material_rows),
        material_multi=MATERIAL_MULTI,
        work_time_minutes=WORK_TIME,
        wage_group=WAGE_GROUP,
        expected_window_title_contains=EXPECTED_PROJECT_TITLE,
    )

    assert (
        result.material_written
        == EXPECTED_MATERIAL_WRITTEN_COUNT
    )

    assert (
        result.material_skipped
        == EXPECTED_MATERIAL_SKIPPED_COUNT
    )

    assert (
        result.material_multi_written
        == EXPECTED_PLAN_ROW_COUNT
    )

    assert (
        result.work_time_written
        == EXPECTED_PLAN_ROW_COUNT
    )

    assert (
        result.wage_group_written
        == EXPECTED_PLAN_ROW_COUNT
    )

    assert (
        result.fixed_write_count
        == EXPECTED_PLAN_ROW_COUNT * 3
    )

    assert result.final_focus_class in {
        "CBindingBrowse",
        "CBindingBrowseEdit",
    }
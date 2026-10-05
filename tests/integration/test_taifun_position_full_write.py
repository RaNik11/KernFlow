from __future__ import annotations

import os
import time
from time import perf_counter
from decimal import Decimal

import pytest

from taifun.taifun_editor import TaifunEditor
from taifun.taifun_navigation import TaifunNavigation
from taifun.taifun_position_reader import (
    TaifunPositionReader,
    TaifunPositionValues,
)
from taifun.taifun_position_writer import TaifunPositionWriter


TAIFUN_OZ = "01010050"
MANUAL_SELECTION_SECONDS = int(os.getenv("TAIFUN_MANUAL_SELECTION_SECONDS", "0"))


@pytest.mark.integration
def test_write_and_restore_all_taifun_position_values() -> None:
    """
    Проверить полный реальный цикл записи одной позиции TAIFUN.

    Тест:

        1. Считывает исходные значения четырёх полей.
        2. Формирует временные значения, отличающиеся от исходных.
        3. Записывает все четыре значения одним вызовом write_position().
        4. Повторно считывает позицию и проверяет каждое поле.
        5. В finally восстанавливает исходные значения.
        6. Повторно считывает позицию и проверяет восстановление.

    Изменяемые поля:

        Einkaufspreis Material
        Material Multi
        Lohn: Zeit in Minuten
        Lohngruppe
    """
    print()
    print("=" * 120)
    print("REAL TAIFUN FULL POSITION WRITE")
    print("=" * 120)
    print(f"TAIFUN OZ:           {TAIFUN_OZ}")
    print("=" * 120)
    print()
    print(
        "Open TAIFUN and place the cursor "
        "inside the positions table."
    )

    if MANUAL_SELECTION_SECONDS > 0:
        for remaining in range(
            MANUAL_SELECTION_SECONDS,
            0,
            -1,
        ):
            print(
                f"Starting in {remaining}...",
                flush=True,
            )
            time.sleep(1)

    started_at = perf_counter()

    navigation = TaifunNavigation()
    editor = TaifunEditor()

    writer = TaifunPositionWriter(
        navigation=navigation,
        editor=editor,
    )

    reader = TaifunPositionReader(
        navigation=navigation,
        editor=editor,
    )

    original_values = reader.read_position(
        oz=TAIFUN_OZ,
    )

    test_values = TaifunPositionValues(
        oz=TAIFUN_OZ,
        material_price=_different_decimal_value(
            original_values.material_price,
            primary="32,00",
            fallback="31,00",
        ),
        material_multi=_different_decimal_value(
            original_values.material_multi,
            primary="1,25",
            fallback="1,20",
        ),
        work_time=_different_decimal_value(
            original_values.work_time,
            primary="12,00",
            fallback="11,00",
        ),
        wage_group=_different_wage_group(
            original_values.wage_group,
        ),
    )

    _print_values(
        title="ORIGINAL TAIFUN VALUES",
        values=original_values,
    )

    _print_values(
        title="TEST VALUES TO WRITE",
        values=test_values,
    )

    write_error: BaseException | None = None

    try:
        writer.write_position(
            oz=TAIFUN_OZ,
            material_price=test_values.material_price,
            material_multi=test_values.material_multi,
            work_time=test_values.work_time,
            wage_group=test_values.wage_group,
        )

        written_values = reader.read_position(
            oz=TAIFUN_OZ,
        )

        _print_values(
            title="WRITTEN TAIFUN VALUES",
            values=written_values,
        )

        _assert_values_equal(
            actual=written_values,
            expected=test_values,
        )

        print()
        print("=" * 120)
        print("RESULT: ALL FOUR TAIFUN VALUES WERE WRITTEN")
        print("=" * 120)

    except BaseException as error:
        write_error = error
        raise

    finally:
        print()
        print("=" * 120)
        print("RESTORING ORIGINAL TAIFUN VALUES")
        print("=" * 120)

        try:
            writer.write_position(
                oz=TAIFUN_OZ,
                material_price=original_values.material_price,
                material_multi=original_values.material_multi,
                work_time=original_values.work_time,
                wage_group=original_values.wage_group,
            )

            restored_values = reader.read_position(
                oz=TAIFUN_OZ,
            )

            _print_values(
                title="RESTORED TAIFUN VALUES",
                values=restored_values,
            )

            _assert_values_equal(
                actual=restored_values,
                expected=original_values,
            )

            elapsed_seconds = perf_counter() - started_at
            print(f"Full write/read/restore cycle: {elapsed_seconds:.3f} s")

        except BaseException as restore_error:
            if write_error is not None:
                raise RuntimeError(
                    "The TAIFUN write failed and restoring the original "
                    "position values also failed."
                ) from restore_error

            raise


def _different_decimal_value(
    original: str,
    primary: str,
    fallback: str,
) -> str:
    original_decimal = _parse_decimal(original)
    primary_decimal = _parse_decimal(primary)

    if original_decimal != primary_decimal:
        return primary

    return fallback


def _different_wage_group(original: str) -> str:
    normalized_original = original.strip()

    for candidate in ("8", "9", "7"):
        if candidate != normalized_original:
            return candidate

    raise RuntimeError(
        "Could not select a temporary wage group that differs "
        f"from the original value {original!r}."
    )


def _assert_values_equal(
    actual: TaifunPositionValues,
    expected: TaifunPositionValues,
) -> None:
    assert actual.oz == expected.oz

    assert (
        _parse_decimal(actual.material_price)
        == _parse_decimal(expected.material_price)
    )

    assert (
        _parse_decimal(actual.material_multi)
        == _parse_decimal(expected.material_multi)
    )

    assert (
        _parse_decimal(actual.work_time)
        == _parse_decimal(expected.work_time)
    )

    assert actual.wage_group == expected.wage_group


def _parse_decimal(value: str) -> Decimal:
    return Decimal(
        value.strip().replace(",", ".")
    )


def _print_values(
    title: str,
    values: TaifunPositionValues,
) -> None:
    print()
    print("=" * 120)
    print(title)
    print("=" * 120)
    print(f"Material price:      {values.material_price}")
    print(f"Material Multi:      {values.material_multi}")
    print(f"Work time:           {values.work_time}")
    print(f"Wage group:          {values.wage_group}")
    print("=" * 120)
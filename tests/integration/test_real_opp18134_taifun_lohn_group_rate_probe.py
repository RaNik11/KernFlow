from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import pytest

from taifun.taifun_editor import TaifunEditor
from taifun.taifun_navigation import TaifunNavigation
from taifun.taifun_position_writer import TaifunPositionWriter


TEST_VERSION = "2026-07-31-v1-lohn-group-rate-probe"

TAIFUN_FOCUS_SECONDS = 5
TARGET_POSITION = "10110110"
EXPECTED_PROJECT_TITLE = "Angebot: 220077"
TEST_WAGE_GROUP = "9"

MATERIAL_PRICE_FIELD = "Einkaufspreis Material"
MATERIAL_MULTI_FIELD = "Material Multi"
WORK_TIME_FIELD = "Lohn: Zeit in Minuten"
WAGE_GROUP_FIELD = "Lohngruppe"

MAX_FIELDS_TO_SCAN = 12


@dataclass(frozen=True, slots=True)
class _FieldSnapshot:
    field_name: str
    value: str


@pytest.mark.integration
@pytest.mark.manual
@pytest.mark.taifun
def test_real_opp18134_researches_std_lohn_for_wage_group_9() -> None:
    """
    Исследовать связь Lohngruppe -> Std.Lohn на одной нетронутой позиции.

    Перед запуском:
    - открыть TAIFUN Test;
    - открыть Angebot 220077;
    - открыть Kalkulation;
    - во время countdown выбрать позицию 10110110 в колонке Mat.-EK.

    Тест:
    - читает цепочку полей от Mat.-EK до Lohngruppe;
    - определяет Std.Lohn как поле непосредственно перед Arbeitszeit;
    - временно устанавливает Lohngruppe 9;
    - повторно читает Std.Lohn;
    - обязательно восстанавливает исходную Lohngruppe;
    - проверяет, что исходный Std.Lohn восстановился;
    - ничего не сохраняет и не закрывает.
    """
    print()
    print("=" * 120)
    print("OPP18134 - LOHNGRUPPE / STD.LOHN RESEARCH")
    print("=" * 120)
    print(f"TEST VERSION: {TEST_VERSION}")
    print("During the countdown select exactly:")
    print()
    print(f"Position: {TARGET_POSITION}")
    print("Column:   Mat.-EK")
    print("-" * 120)
    print(
        "The test temporarily changes only Lohngruppe, reads Std.Lohn, "
        "and restores the original Lohngruppe."
    )
    print("The TAIFUN project will NOT be saved or closed.")
    print("=" * 120)

    for remaining in range(TAIFUN_FOCUS_SECONDS, 0, -1):
        print(f"Starting in {remaining}...", flush=True)
        time.sleep(1)

    navigation = TaifunNavigation()
    navigation.connect_from_focused_grid(
        require_position_hint=True,
    )

    connected_window = navigation.connected_window_name()

    assert EXPECTED_PROJECT_TITLE in connected_window, (
        "Wrong TAIFUN project window is connected. "
        f"Expected {EXPECTED_PROJECT_TITLE!r}, "
        f"received {connected_window!r}."
    )

    current_position = navigation.current_oz()

    assert current_position == TARGET_POSITION, (
        "Wrong TAIFUN position is selected. "
        f"Expected {TARGET_POSITION!r}, received {current_position!r}."
    )

    editor = TaifunEditor(navigation=navigation)
    editor.connect_from_focused_grid()
    editor.move_grid_to_field(MATERIAL_PRICE_FIELD)

    writer = TaifunPositionWriter(
        navigation=navigation,
        editor=editor,
    )

    original_snapshot = _read_fields_to_wage_group(editor)
    _print_snapshot("ORIGINAL VALUES", original_snapshot)

    original_wage_group = _value_of(
        original_snapshot,
        WAGE_GROUP_FIELD,
        editor,
    )
    original_work_time = _value_of(
        original_snapshot,
        WORK_TIME_FIELD,
        editor,
    )
    original_std_lohn_field = _field_before(
        original_snapshot,
        WORK_TIME_FIELD,
        editor,
    )
    original_std_lohn = original_std_lohn_field.value

    changed_snapshot: tuple[_FieldSnapshot, ...] | None = None
    restored_snapshot: tuple[_FieldSnapshot, ...] | None = None

    try:
        writer.write_current_wage_group(TEST_WAGE_GROUP)

        assert navigation.current_oz() == TARGET_POSITION

        changed_snapshot = _read_fields_to_wage_group(editor)
        _print_snapshot(
            f"AFTER LOHNGRUPPE {TEST_WAGE_GROUP}",
            changed_snapshot,
        )

        changed_wage_group = _value_of(
            changed_snapshot,
            WAGE_GROUP_FIELD,
            editor,
        )
        changed_work_time = _value_of(
            changed_snapshot,
            WORK_TIME_FIELD,
            editor,
        )
        changed_std_lohn_field = _field_before(
            changed_snapshot,
            WORK_TIME_FIELD,
            editor,
        )
        changed_std_lohn = changed_std_lohn_field.value

        assert _normalize_integer(changed_wage_group) == TEST_WAGE_GROUP
        assert _parse_decimal(changed_work_time) == _parse_decimal(
            original_work_time
        )
        assert editor.field_names_equal(
            changed_std_lohn_field.field_name,
            original_std_lohn_field.field_name,
        )

    finally:
        editor.move_grid_to_field(MATERIAL_PRICE_FIELD)
        writer.write_current_wage_group(original_wage_group)

        assert navigation.current_oz() == TARGET_POSITION

        restored_snapshot = _read_fields_to_wage_group(editor)
        _print_snapshot("RESTORED ORIGINAL VALUES", restored_snapshot)

    assert changed_snapshot is not None
    assert restored_snapshot is not None

    restored_wage_group = _value_of(
        restored_snapshot,
        WAGE_GROUP_FIELD,
        editor,
    )
    restored_work_time = _value_of(
        restored_snapshot,
        WORK_TIME_FIELD,
        editor,
    )
    restored_std_lohn_field = _field_before(
        restored_snapshot,
        WORK_TIME_FIELD,
        editor,
    )
    restored_std_lohn = restored_std_lohn_field.value

    changed_std_lohn = _field_before(
        changed_snapshot,
        WORK_TIME_FIELD,
        editor,
    ).value

    assert _normalize_integer(restored_wage_group) == _normalize_integer(
        original_wage_group
    )
    assert _parse_decimal(restored_work_time) == _parse_decimal(
        original_work_time
    )
    assert _parse_decimal(restored_std_lohn) == _parse_decimal(
        original_std_lohn
    )

    print()
    print("=" * 120)
    print("LOHNGRUPPE / STD.LOHN RESULT")
    print("=" * 120)
    print(f"Connected window:       {connected_window!r}")
    print(f"Position:               {TARGET_POSITION}")
    print(f"Std.Lohn field:         {original_std_lohn_field.field_name!r}")
    print(
        f"Original Lohngruppe:    "
        f"{_normalize_integer(original_wage_group)}"
    )
    print(f"Original Std.Lohn:      {original_std_lohn}")
    print(f"Test Lohngruppe:        {TEST_WAGE_GROUP}")
    print(f"Std.Lohn for group 9:   {changed_std_lohn}")
    print(
        f"Restored Lohngruppe:    "
        f"{_normalize_integer(restored_wage_group)}"
    )
    print(f"Restored Std.Lohn:      {restored_std_lohn}")
    print("-" * 120)

    if _parse_decimal(changed_std_lohn) == Decimal("0"):
        print(
            "RESULT: Lohngruppe 9 is configured in this TAIFUN test "
            "environment with Std.Lohn 0,00."
        )
        print(
            "Therefore Arbeitszeit cannot add labor cost while "
            "Lohngruppe 9 remains selected."
        )
    else:
        print(
            "RESULT: Lohngruppe 9 has a non-zero Std.Lohn. "
            "The next experiment must inspect the Lohn calculation fields."
        )

    print("The original Lohngruppe and Std.Lohn were restored.")
    print("The project was not saved and was not closed.")
    print("=" * 120)


def _read_fields_to_wage_group(
    editor: TaifunEditor,
) -> tuple[_FieldSnapshot, ...]:
    editor.move_grid_to_field(MATERIAL_PRICE_FIELD)
    editor.open_editor()

    snapshots: list[_FieldSnapshot] = []

    try:
        for _ in range(MAX_FIELDS_TO_SCAN):
            field_name = str(editor.current_field_name()).strip()
            value = str(editor.current_value()).strip()

            snapshots.append(
                _FieldSnapshot(
                    field_name=field_name,
                    value=value,
                )
            )

            if editor.field_names_equal(
                field_name,
                WAGE_GROUP_FIELD,
            ):
                break

            editor.move_to_next_field()
        else:
            raise RuntimeError(
                "Lohngruppe was not reached while scanning the current "
                f"TAIFUN row. Fields: {snapshots!r}."
            )
    finally:
        if editor.is_open():
            editor.cancel()

    required_fields = (
        MATERIAL_PRICE_FIELD,
        MATERIAL_MULTI_FIELD,
        WORK_TIME_FIELD,
        WAGE_GROUP_FIELD,
    )

    for required_field in required_fields:
        _value_of(
            tuple(snapshots),
            required_field,
            editor,
        )

    return tuple(snapshots)


def _field_before(
    snapshot: tuple[_FieldSnapshot, ...],
    target_field_name: str,
    editor: TaifunEditor,
) -> _FieldSnapshot:
    for index, field in enumerate(snapshot):
        if editor.field_names_equal(
            field.field_name,
            target_field_name,
        ):
            if index == 0:
                raise RuntimeError(
                    f"Field {target_field_name!r} has no previous field."
                )
            return snapshot[index - 1]

    raise RuntimeError(
        f"Field {target_field_name!r} was not found in snapshot: "
        f"{snapshot!r}."
    )


def _value_of(
    snapshot: tuple[_FieldSnapshot, ...],
    target_field_name: str,
    editor: TaifunEditor,
) -> str:
    for field in snapshot:
        if editor.field_names_equal(
            field.field_name,
            target_field_name,
        ):
            return field.value

    raise RuntimeError(
        f"Field {target_field_name!r} was not found in snapshot: "
        f"{snapshot!r}."
    )


def _print_snapshot(
    title: str,
    snapshot: tuple[_FieldSnapshot, ...],
) -> None:
    print()
    print("-" * 120)
    print(title)
    print("-" * 120)

    for index, field in enumerate(snapshot, start=1):
        print(
            f"{index:02d}. "
            f"{field.field_name:<40} = {field.value!r}"
        )


def _parse_decimal(value: str) -> Decimal:
    normalized = (
        str(value)
        .strip()
        .replace(" ", "")
        .replace(".", "")
        .replace(",", ".")
    )

    if not normalized:
        raise RuntimeError("TAIFUN returned an empty decimal value.")

    try:
        return Decimal(normalized)
    except InvalidOperation as error:
        raise RuntimeError(
            f"Could not parse TAIFUN decimal value: {value!r}."
        ) from error


def _normalize_integer(value: str) -> str:
    decimal_value = _parse_decimal(value)

    if decimal_value != decimal_value.to_integral_value():
        raise RuntimeError(
            f"Expected an integer TAIFUN value, received {value!r}."
        )

    return str(int(decimal_value))

from __future__ import annotations

import time

import pytest

from taifun.taifun_editor import TaifunEditor


MANUAL_SELECTION_SECONDS = 8
MAX_FIELD_STEPS = 30


@pytest.mark.integration
def test_print_complete_taifun_editor_field_map() -> None:
    print()
    print("=" * 120)
    print("TAIFUN EDITOR FIELD MAP")
    print("=" * 120)
    print()
    print(
        "Open TAIFUN and place the cursor inside "
        "the required position row."
    )
    print()
    print(
        "The test will open the inline editor and "
        "walk through its fields using ENTER."
    )
    print()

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

    editor = TaifunEditor()

    editor.connect_from_focused_grid()
    editor.open_editor()

    visited_fields: list[tuple[int, str, str]] = []

    try:
        initial_field_name = editor.current_field_name()
        initial_value = editor.current_value()

        visited_fields.append(
            (
                0,
                initial_field_name,
                initial_value,
            )
        )

        print()
        print("=" * 120)
        print("FIELD 0")
        print("=" * 120)
        print(f"Name:  {initial_field_name!r}")
        print(f"Value: {initial_value!r}")
        print("=" * 120)

        for step in range(1, MAX_FIELD_STEPS + 1):
            editor.move_to_next_field()

            field_name = editor.current_field_name()
            field_value = editor.current_value()

            print()
            print("=" * 120)
            print(f"FIELD {step}")
            print("=" * 120)
            print(f"Name:  {field_name!r}")
            print(f"Value: {field_value!r}")
            print("=" * 120)

            if field_name == initial_field_name:
                print()
                print("=" * 120)
                print("FIELD CYCLE COMPLETED")
                print("=" * 120)
                print(
                    f"The editor returned to the initial field "
                    f"after {step} ENTER steps."
                )
                print("=" * 120)
                break

            visited_fields.append(
                (
                    step,
                    field_name,
                    field_value,
                )
            )

        else:
            print()
            print("=" * 120)
            print("MAXIMUM STEP LIMIT REACHED")
            print("=" * 120)
            print(
                f"The editor did not return to the initial field "
                f"within {MAX_FIELD_STEPS} ENTER steps."
            )
            print("=" * 120)

    finally:
        editor.cancel()

    print()
    print()
    print("=" * 120)
    print("COMPLETE FIELD MAP")
    print("=" * 120)

    for step, field_name, field_value in visited_fields:
        print(
            f"{step:>2}. "
            f"{field_name!r:<45} "
            f"value={field_value!r}"
        )

    print("=" * 120)
    print()
    print(
        f"Unique fields discovered: {len(visited_fields)}"
    )
    print("=" * 120)

    assert visited_fields, (
        "No TAIFUN editor fields were discovered."
    )

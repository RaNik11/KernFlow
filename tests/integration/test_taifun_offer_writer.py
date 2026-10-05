from __future__ import annotations

import os
import time

from taifun.taifun_offer_writer import TaifunOfferWriter


TARGET_OZ = os.getenv("TAIFUN_TARGET_OZ", "01010080")
TEMP_VALUE = os.getenv("TAIFUN_TEST_MAT_EK", "123,45")
MANUAL_COLUMN_SECONDS = 8


def test_offer_writer_set_value_then_cancel() -> None:
    """
    Safe integration test for the production TaifunOfferWriter.

    The writer navigates to TARGET_OZ. During the countdown, manually
    place the grid cursor on the Mat.-EK column of that row.


    The test applies TEMP_VALUE and cancels with Escape.
    No value is committed and no project save action is executed.
    """
    writer = TaifunOfferWriter()
    writer.connect()

    print()
    print("=" * 160)
    print("TAIFUN OFFER WRITER - SETVALUE + CANCEL")
    print("=" * 160)
    print(f"Current OZ: {writer.current_oz()}")
    print(f"Target OZ:  {TARGET_OZ}")

    down_steps = writer.goto_oz(TARGET_OZ)
    print(f"Target reached after {down_steps} DOWN steps.")
    print(f"Confirmed OZ: {writer.current_oz()}")

    print()
    print(
        "Place the grid cursor on the Mat.-EK column of the "
        "current row. Do not change the row."
    )

    for remaining in range(MANUAL_COLUMN_SECONDS, 0, -1):
        print(f"Select Mat.-EK column: {remaining}...", flush=True)
        time.sleep(1)

    original_value = writer.open_current_cell_editor()
    print(f"Original value: {original_value!r}")

    writer.set_open_editor_value(TEMP_VALUE)
    editor_value = writer.read_open_editor_value()

    print(f"Temporary editor value: {editor_value!r}")

    assert editor_value == TEMP_VALUE

    writer.cancel_open_editor()

    reopened_value = writer.open_current_cell_editor()
    print(f"Value after Escape and reopen: {reopened_value!r}")

    try:
        assert reopened_value == original_value
    finally:
        writer.cancel_open_editor()

    print()
    print("RESULT: production writer successfully used SetValue.")
    print("Escape restored the original value.")
    print("Nothing was committed or saved.")
    print("=" * 160)

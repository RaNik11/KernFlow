from __future__ import annotations

import time
from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from taifun.taifun_editor import TaifunEditor
from taifun.taifun_navigation import TaifunNavigation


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

TEST_VERSION = "2026-07-31-v2-exact-chintpanel-oz"
TAIFUN_FOCUS_SECONDS = 5
MAX_DOWN_PRESSES = 20
ROW_PROBE_TIMEOUT_SECONDS = 0.20

EXPECTED_PROJECT_TITLE = "Angebot: 220077"
EXPECTED_START_POSITION = "10110010"
EXPECTED_NEXT_POSITION = "10110020"
EXPECTED_START_GAEB_INDEX = 0
EXPECTED_NEXT_GAEB_INDEX = 1

MATERIAL_PRICE_FIELD_NAME = "Einkaufspreis Material"


@pytest.mark.integration
@pytest.mark.manual
@pytest.mark.taifun
def test_real_opp18134_moves_to_next_exact_oz_read_only() -> None:
    """
    Перейти от 10110010 к точной следующей OZ 10110020.

    Пустые строки и строки продолжения сохраняют прежнюю OZ в CHintPanel.
    Поэтому они автоматически пропускаются до тех пор, пока TAIFUN сам не
    покажет точную целевую OZ 10110020.

    Тест ничего не записывает, не сохраняет и не закрывает.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    ready_rows = tuple(
        row
        for row in plan.material_rows
        if row.is_ready
    )

    assert len(plan.material_rows) == 181
    assert len(ready_rows) == 179

    first_row = ready_rows[0]
    second_row = ready_rows[1]

    assert first_row.position_number == EXPECTED_START_POSITION
    assert second_row.position_number == EXPECTED_NEXT_POSITION
    assert first_row.gaeb_position_index == EXPECTED_START_GAEB_INDEX
    assert second_row.gaeb_position_index == EXPECTED_NEXT_GAEB_INDEX

    print()
    print("=" * 120)
    print("OPP18134 - EXACT CHINTPANEL OZ NAVIGATION")
    print("=" * 120)
    print(f"TEST VERSION:   {TEST_VERSION}")
    print("During the countdown select exactly:")
    print()
    print(f"Start position: {EXPECTED_START_POSITION}")
    print("Column:         Mat.-EK")
    print(f"Expected next:  {EXPECTED_NEXT_POSITION}")
    print("-" * 120)
    print("The test will NOT stop on an empty editable row.")
    print("It stops only when CHintPanel reports exact OZ 10110020.")
    print("No values will be written.")
    print("The TAIFUN project will NOT be saved or closed.")
    print("=" * 120)

    for remaining in range(
        TAIFUN_FOCUS_SECONDS,
        0,
        -1,
    ):
        print(
            f"Starting in {remaining}...",
            flush=True,
        )
        time.sleep(1)

    navigation = TaifunNavigation()
    navigation.connect_from_focused_grid(
        require_position_hint=True,
    )

    connected_window_name = navigation.connected_window_name()

    assert EXPECTED_PROJECT_TITLE in connected_window_name, (
        "Wrong TAIFUN project window is connected. "
        f"Expected {EXPECTED_PROJECT_TITLE!r}, "
        f"received {connected_window_name!r}."
    )

    start_position = navigation.current_oz()

    assert start_position == EXPECTED_START_POSITION, (
        "The selected TAIFUN row is not the expected start position. "
        f"Expected {EXPECTED_START_POSITION!r}, "
        f"received {start_position!r}."
    )

    editor = TaifunEditor(
        navigation=navigation,
    )
    editor.connect_from_focused_grid()

    start_field = editor.probe_current_field_name(
        timeout_seconds=ROW_PROBE_TIMEOUT_SECONDS,
    )

    assert start_field == MATERIAL_PRICE_FIELD_NAME, (
        "The selected TAIFUN cell is not Mat.-EK. "
        f"Received field: {start_field!r}."
    )

    down_presses = navigation.goto_oz(
        EXPECTED_NEXT_POSITION,
        max_steps=MAX_DOWN_PRESSES,
    )

    reached_position = navigation.current_oz()

    assert reached_position == EXPECTED_NEXT_POSITION, (
        "TAIFUN did not stop on the expected next real position. "
        f"Expected {EXPECTED_NEXT_POSITION!r}, "
        f"received {reached_position!r}."
    )

    editor.connect_from_focused_grid()

    reached_field = editor.probe_current_field_name(
        timeout_seconds=ROW_PROBE_TIMEOUT_SECONDS,
    )

    assert reached_field == MATERIAL_PRICE_FIELD_NAME, (
        "TAIFUN reached the next OZ but left the Mat.-EK column. "
        f"Received field: {reached_field!r}."
    )

    print()
    print("=" * 120)
    print("NEXT EXACT OZ REACHED")
    print("=" * 120)
    print(f"TEST VERSION:       {TEST_VERSION}")
    print(f"Connected window:   {connected_window_name!r}")
    print(f"Start position:     {start_position}")
    print(f"Reached position:   {reached_position}")
    print(f"DOWN key presses:   {down_presses}")
    print(f"Current field:      {reached_field!r}")
    print("-" * 120)
    print("Empty and continuation rows were skipped by exact OZ tracking.")
    print("No values were written. The project was not saved or closed.")
    print("=" * 120)
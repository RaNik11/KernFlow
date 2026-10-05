from __future__ import annotations

import os
import re
import time

import pytest
import uiautomation as auto


TARGET_OZ = os.getenv("TAIFUN_TARGET_OZ", "01010080")

HINT_PANEL_CLASS_NAME = "CHintPanel"

MANUAL_SELECTION_SECONDS = 8
NAVIGATION_TIMEOUT_SECONDS = 2.0
POLL_INTERVAL_SECONDS = 0.05

POSITION_PATTERN = re.compile(r"Position:\s*(\d+)")


@pytest.mark.integration
def test_navigate_to_target_oz_via_hint_panel() -> None:
    """
    Navigate through a TAIFUN Angebot using CHintPanel as source of truth.

    Manual preparation:
    - Open the required Angebot in the TAIFUN test environment.
    - Click one cell inside the positions grid.
    - Select a row before TARGET_OZ.

    The test:
    - uses GetFocusedControl only once as the initial entry point;
    - verifies that the focused control is CBindingBrowse;
    - finds the containing TAIFUN window;
    - finds the position CHintPanel inside that window;
    - navigates only with DOWN;
    - ignores duplicate OZ values;
    - ignores headings whose OZ is not exactly 8 digits;
    - stops immediately when TARGET_OZ is reached;
    - confirms TARGET_OZ with two consecutive CHintPanel reads.

    No editor is opened.
    No value is changed.
    Nothing is committed or saved.
    """
    print()
    print("=" * 160)
    print("TAIFUN OFFER NAVIGATION TEST")
    print("=" * 160)
    print(f"Target OZ: {TARGET_OZ}")
    print()
    print("Select one cell inside the TAIFUN positions grid.")
    print("Select a row before the target position.")

    for remaining in range(MANUAL_SELECTION_SECONDS, 0, -1):
        print(f"Select grid cell: {remaining}...", flush=True)
        time.sleep(1)

    grid = auto.GetFocusedControl()

    assert grid.Exists(0), "Focused UIA control does not exist."

    assert grid.ClassName == "CBindingBrowse", (
        "Expected focused control ClassName='CBindingBrowse', "
        f"but received {grid.ClassName!r}."
    )

    print()
    print("Focused grid found:")
    print(f"  Name:         {grid.Name!r}")
    print(f"  ClassName:    {grid.ClassName!r}")
    print(f"  AutomationId: {grid.AutomationId!r}")

    taifun_window = find_parent_window(grid)

    print()
    print("Parent window found:")
    print(f"  Name:         {taifun_window.Name!r}")
    print(f"  ClassName:    {taifun_window.ClassName!r}")
    print(f"  AutomationId: {taifun_window.AutomationId!r}")

    hint_panel = find_hint_panel(taifun_window)

    print()
    print("CHintPanel found:")
    print(f"  Name:         {hint_panel.Name!r}")
    print(f"  ClassName:    {hint_panel.ClassName!r}")
    print(f"  AutomationId: {hint_panel.AutomationId!r}")

    current_oz = read_oz(hint_panel)

    print()
    print(f"Start OZ:  {current_oz}")
    print(f"Target OZ: {TARGET_OZ}")
    print()

    assert is_real_position_oz(TARGET_OZ), (
        f"TARGET_OZ must contain exactly 8 digits, "
        f"but received {TARGET_OZ!r}."
    )

    assert current_oz != TARGET_OZ, (
        f"Start OZ is already TARGET_OZ {TARGET_OZ}. "
        "Select an earlier row before starting the test."
    )

    assert current_oz < TARGET_OZ, (
        f"Start OZ {current_oz} is after target OZ {TARGET_OZ}. "
        "Select an earlier row before starting the test."
    )

    down_steps = 0
    accepted_positions: list[str] = []
    previous_observed_oz = current_oz

    while previous_observed_oz != TARGET_OZ:
        grid.SetFocus()
        auto.SendKeys("{Down}")

        down_steps += 1

        observed_oz = wait_for_hint_panel_read(
            hint_panel=hint_panel,
            previous_oz=previous_observed_oz,
        )

        print(
            f"DOWN {down_steps:03d}: "
            f"{previous_observed_oz!r} -> {observed_oz!r}"
        )

        if observed_oz == previous_observed_oz:
            print("             ignored: duplicate OZ / text row")
            continue

        previous_observed_oz = observed_oz

        if not is_real_position_oz(observed_oz):
            print("             ignored: heading or non-position OZ")
            continue

        accepted_positions.append(observed_oz)
        print("             accepted: real 8-digit position")

        assert observed_oz <= TARGET_OZ, (
            f"Navigation passed target OZ {TARGET_OZ}. "
            f"Current OZ is {observed_oz}."
        )

    print()
    print("Target reached. Confirming CHintPanel without navigation...")

    first_confirmation = read_oz(hint_panel)

    time.sleep(0.2)

    second_confirmation = read_oz(hint_panel)

    print(f"First confirmation:  {first_confirmation}")
    print(f"Second confirmation: {second_confirmation}")

    assert first_confirmation == TARGET_OZ, (
        "First target confirmation failed. "
        f"Expected {TARGET_OZ}, received {first_confirmation}."
    )

    assert second_confirmation == TARGET_OZ, (
        "Second target confirmation failed. "
        f"Expected {TARGET_OZ}, received {second_confirmation}."
    )

    assert accepted_positions, (
        "No real 8-digit position was accepted during navigation."
    )

    assert TARGET_OZ in accepted_positions, (
        f"TARGET_OZ {TARGET_OZ} was not recorded as an accepted position."
    )

    print()
    print("=" * 160)
    print("RESULT: NAVIGATION PASSED")
    print(f"DOWN steps:          {down_steps}")
    print(f"Accepted positions:  {len(accepted_positions)}")
    print(f"Confirmed target OZ: {second_confirmation}")
    print("Target was confirmed by two consecutive CHintPanel reads.")
    print("No additional DOWN was sent after reaching the target.")
    print("No editor was opened.")
    print("No value was changed.")
    print("Nothing was committed or saved.")
    print("=" * 160)


def find_parent_window(control: auto.Control) -> auto.Control:
    """
    Walk upwards from CBindingBrowse until its containing WindowControl
    is found.

    GetFocusedControl is not used after the initial grid discovery.
    """
    current = control

    for _ in range(30):
        parent = current.GetParentControl()

        assert parent is not None, (
            "Could not find a parent window for CBindingBrowse."
        )

        if parent.ControlTypeName == "WindowControl":
            return parent

        current = parent

    raise AssertionError(
        "No WindowControl was found within 30 parent levels."
    )


def find_hint_panel(taifun_window: auto.Control) -> auto.Control:
    """
    Find the position CHintPanel inside the resolved TAIFUN window.

    AutomationId is intentionally ignored because TAIFUN can assign
    different AutomationId values between application sessions.

    The required panel is identified by:
    - ClassName == CHintPanel
    - Name containing "Position: <digits>"
    """
    controls_to_check: list[tuple[auto.Control, int]] = [
        (taifun_window, 0)
    ]

    checked_controls = 0
    discovered_hint_panels: list[str] = []
    max_depth = 30

    while controls_to_check:
        current_control, depth = controls_to_check.pop(0)
        checked_controls += 1

        try:
            class_name = current_control.ClassName or ""
            automation_id = str(current_control.AutomationId or "")
            name = current_control.Name or ""
        except Exception:
            continue

        if class_name == HINT_PANEL_CLASS_NAME:
            description = (
                f"depth={depth}, "
                f"AutomationId={automation_id!r}, "
                f"Name={name!r}"
            )

            discovered_hint_panels.append(description)

            print()
            print(f"Discovered CHintPanel: {description}")

            if POSITION_PATTERN.search(name) is not None:
                print(
                    "Position CHintPanel found after checking "
                    f"{checked_controls} UIA controls."
                )
                return current_control

        if depth >= max_depth:
            continue

        try:
            children = current_control.GetChildren()
        except Exception:
            continue

        for child in children:
            controls_to_check.append((child, depth + 1))

    print()
    print("UIA TREE SEARCH RESULT")
    print(f"Checked controls: {checked_controls}")

    if discovered_hint_panels:
        print("CHintPanel elements discovered:")

        for panel in discovered_hint_panels:
            print(f"  {panel}")
    else:
        print("No CHintPanel was found inside the TAIFUN window.")

    raise AssertionError(
        "No position CHintPanel was found inside the resolved "
        "TAIFUN window. Expected ClassName='CHintPanel' and "
        "Name containing 'Position: <digits>'."
    )


def read_oz(hint_panel: auto.Control) -> str:
    """
    Read the current OZ from CHintPanel.Name.

    Expected text example:
        Position: 01010080 Description...
    """
    hint_text = hint_panel.Name or ""

    match = POSITION_PATTERN.search(hint_text)

    assert match is not None, (
        "Could not extract OZ from CHintPanel.Name. "
        f"Current Name: {hint_text!r}"
    )

    return match.group(1)


def wait_for_hint_panel_read(
    hint_panel: auto.Control,
    previous_oz: str,
) -> str:
    """
    Wait briefly for CHintPanel after DOWN.

    A duplicate OZ is valid because TAIFUN can move to a text row
    underneath the current position.
    """
    deadline = time.monotonic() + NAVIGATION_TIMEOUT_SECONDS
    last_oz = previous_oz

    while time.monotonic() < deadline:
        last_oz = read_oz(hint_panel)

        if last_oz != previous_oz:
            return last_oz

        time.sleep(POLL_INTERVAL_SECONDS)

    return last_oz


def is_real_position_oz(oz: str) -> bool:
    """
    Real TAIFUN positions contain exactly eight digits.

    Examples:
        01        -> heading
        0101      -> heading
        01010080  -> real position
    """
    return len(oz) == 8 and oz.isdigit()
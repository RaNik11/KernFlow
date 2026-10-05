from __future__ import annotations

import os
import re
import time
from typing import Any, Iterator

import uiautomation as auto


TARGET_OZ = os.getenv("TAIFUN_TARGET_OZ", "01010080")

MANUAL_FOCUS_SECONDS = 8
MAX_DOWN_PRESSES = 500

HINT_UPDATE_TIMEOUT_SECONDS = 2.0
HINT_POLL_INTERVAL_SECONDS = 0.05
TARGET_CONFIRM_WAIT_SECONDS = 0.25

GRID_CLASS_NAME = "CBindingBrowse"
HINT_CLASS_NAME = "CHintPanel"
HINT_AUTOMATION_ID = "526608"

POSITION_PATTERN = re.compile(r"Position:\s*([0-9]+)")


def _safe(callable_obj: Any, default: Any = "") -> Any:
    try:
        value = callable_obj()
    except Exception:
        return default

    return default if value is None else value


def _text(value: Any) -> str:
    try:
        return str(value).strip()
    except Exception:
        return ""


def _control_line(control: auto.Control | None) -> str:
    if control is None:
        return "<None>"

    return (
        f"ClassName={_text(_safe(lambda: control.ClassName))!r} | "
        f"ControlType={_text(_safe(lambda: control.ControlTypeName))!r} | "
        f"AutomationId={_text(_safe(lambda: control.AutomationId))!r} | "
        f"Name={_text(_safe(lambda: control.Name))!r} | "
        f"Handle={int(_safe(lambda: control.NativeWindowHandle, 0) or 0)!r}"
    )


def _countdown() -> None:
    print()
    print(
        "Click exactly one TAIFUN offer-grid cell and keep TAIFUN "
        "in the foreground."
    )

    for remaining in range(MANUAL_FOCUS_SECONDS, 0, -1):
        print(
            f"Focus CBindingBrowse: {remaining}...",
            flush=True,
        )
        time.sleep(1)


def _focused_grid() -> auto.Control:
    focused = auto.GetFocusedControl()

    assert focused is not None, "No focused UIA control found."

    class_name = _text(_safe(lambda: focused.ClassName))

    assert class_name == GRID_CLASS_NAME, (
        f"Expected focused {GRID_CLASS_NAME}, "
        f"got {_control_line(focused)}"
    )

    return focused


def _walk_ancestors(
    control: auto.Control,
    *,
    max_depth: int = 20,
) -> Iterator[auto.Control]:
    current: auto.Control | None = control

    for _ in range(max_depth):
        if current is None:
            return

        yield current

        try:
            parent = current.GetParentControl()
        except Exception:
            return

        if parent is None or parent == current:
            return

        current = parent


def _walk_descendants(
    root: auto.Control,
    *,
    max_depth: int = 20,
) -> Iterator[auto.Control]:
    stack: list[tuple[auto.Control, int]] = [(root, 0)]

    while stack:
        control, depth = stack.pop()
        yield control

        if depth >= max_depth:
            continue

        try:
            children = control.GetChildren()
        except Exception:
            children = []

        for child in reversed(children):
            stack.append((child, depth + 1))


def _find_offer_root(grid: auto.Control) -> auto.Control:
    """
    Find the nearest ancestor that contains the known CHintPanel.

    This binds navigation to the exact TAIFUN window containing the
    manually focused grid and avoids selecting another TAIFUN window.
    """
    inspected: list[str] = []

    for ancestor in _walk_ancestors(grid):
        inspected.append(_control_line(ancestor))

        hint = _find_hint_panel(ancestor)

        if hint is not None:
            print("\nBound TAIFUN root:")
            print(f"  {_control_line(ancestor)}")
            return ancestor

    details = "\n  ".join(inspected)

    raise AssertionError(
        "Could not find CHintPanel in any ancestor of the focused "
        f"{GRID_CLASS_NAME}.\nInspected ancestors:\n  {details}"
    )


def _find_hint_panel(root: auto.Control) -> auto.Control | None:
    class_match: auto.Control | None = None

    for control in _walk_descendants(root):
        automation_id = _text(
            _safe(lambda: control.AutomationId)
        )
        class_name = _text(
            _safe(lambda: control.ClassName)
        )

        if automation_id == HINT_AUTOMATION_ID:
            return control

        if class_name == HINT_CLASS_NAME and class_match is None:
            class_match = control

    return class_match


def _read_hint_candidates(hint: auto.Control) -> list[str]:
    candidates: list[str] = []

    getters = (
        lambda: hint.Name,
        lambda: hint.GetLegacyIAccessiblePattern().Name,
        lambda: hint.GetLegacyIAccessiblePattern().Value,
        lambda: hint.GetLegacyIAccessiblePattern().Description,
    )

    for getter in getters:
        value = _text(_safe(getter))

        if value and value not in candidates:
            candidates.append(value)

    return candidates


def _read_oz(hint: auto.Control) -> tuple[str, str]:
    candidates = _read_hint_candidates(hint)

    for candidate in candidates:
        match = POSITION_PATTERN.search(candidate)

        if match is not None:
            return match.group(1), candidate

    raise AssertionError(
        "CHintPanel was found, but Position could not be parsed. "
        f"Candidates={candidates!r}; control={_control_line(hint)}"
    )


def _wait_for_hint_after_down(
    hint: auto.Control,
    *,
    previous_text: str,
) -> tuple[str, str, bool]:
    """
    Wait until CHintPanel text changes after DOWN.

    A duplicate OZ can still be returned because TAIFUN may move through
    a text/comment row belonging to the same position.
    """
    deadline = time.monotonic() + HINT_UPDATE_TIMEOUT_SECONDS
    latest_oz = ""
    latest_text = previous_text

    while time.monotonic() < deadline:
        latest_oz, latest_text = _read_oz(hint)

        if latest_text != previous_text:
            return latest_oz, latest_text, True

        time.sleep(HINT_POLL_INTERVAL_SECONDS)

    # Some TAIFUN rows may keep exactly the same hint string.
    # Return the latest readable state and report no visible hint change.
    latest_oz, latest_text = _read_oz(hint)
    return latest_oz, latest_text, False


def _confirm_target(hint: auto.Control, target_oz: str) -> None:
    first_oz, first_text = _read_oz(hint)
    time.sleep(TARGET_CONFIRM_WAIT_SECONDS)
    second_oz, second_text = _read_oz(hint)

    print()
    print("TARGET CONFIRMATION")
    print(f"  first:  OZ={first_oz!r} text={first_text!r}")
    print(f"  second: OZ={second_oz!r} text={second_text!r}")

    assert first_oz == target_oz
    assert second_oz == target_oz


def test_navigate_offer_to_target_oz_via_bound_hint_panel() -> None:
    """
    Navigation-only TAIFUN integration test.

    Safety:
    - no F2;
    - no ValuePattern;
    - no SetValue;
    - no Enter-based edit commit;
    - no project Save command.

    The test binds itself to the exact TAIFUN grid selected manually,
    finds CHintPanel in the same ancestor window, and navigates downward
    until TARGET_OZ is confirmed twice.
    """
    assert TARGET_OZ.isdigit(), (
        f"TAIFUN_TARGET_OZ must contain digits only: {TARGET_OZ!r}"
    )

    print()
    print("=" * 180)
    print("TAIFUN OFFER NAVIGATION - BOUND GRID + CHINTPANEL")
    print("=" * 180)
    print(f"Target OZ: {TARGET_OZ}")

    _countdown()

    grid = _focused_grid()
    print("\nFocused grid:")
    print(f"  {_control_line(grid)}")

    offer_root = _find_offer_root(grid)
    hint = _find_hint_panel(offer_root)

    assert hint is not None

    print("\nBound hint panel:")
    print(f"  {_control_line(hint)}")

    grid.SetFocus()
    time.sleep(0.20)

    current_oz, current_text = _read_oz(hint)

    print()
    print(f"START: OZ={current_oz!r} text={current_text!r}")

    if current_oz == TARGET_OZ:
        _confirm_target(hint, TARGET_OZ)
        print("\nTARGET ALREADY SELECTED AND CONFIRMED TWICE")
        return

    unique_real_positions: list[str] = []
    last_recorded_oz: str | None = None

    for press_number in range(1, MAX_DOWN_PRESSES + 1):
        # Restore focus every time so a console/IDE cannot steal keyboard
        # input between iterations.
        grid.SetFocus()
        time.sleep(0.03)

        auto.SendKeys("{DOWN}", waitTime=0.03)

        new_oz, new_text, text_changed = _wait_for_hint_after_down(
            hint,
            previous_text=current_text,
        )

        oz_kind = (
            "POSITION"
            if len(new_oz) == 8
            else "HEADING"
        )
        duplicate = new_oz == current_oz

        print(
            f"{press_number:03d} | "
            f"OZ={new_oz:<8} | "
            f"{oz_kind:<8} | "
            f"duplicate={str(duplicate):<5} | "
            f"hint_changed={str(text_changed):<5}"
        )

        current_oz = new_oz
        current_text = new_text

        if len(new_oz) == 8 and new_oz != last_recorded_oz:
            unique_real_positions.append(new_oz)
            last_recorded_oz = new_oz

        if new_oz == TARGET_OZ:
            _confirm_target(hint, TARGET_OZ)

            print()
            print("TARGET FOUND AND CONFIRMED TWICE")
            print(f"DOWN presses: {press_number}")
            print(
                "Unique real positions visited: "
                f"{len(unique_real_positions)}"
            )
            print(
                "Last real positions: "
                f"{unique_real_positions[-10:]}"
            )
            print("=" * 180)
            return

    raise AssertionError(
        f"Target OZ {TARGET_OZ!r} was not reached after "
        f"{MAX_DOWN_PRESSES} DOWN presses. "
        f"Last OZ={current_oz!r}; "
        f"last real positions={unique_real_positions[-10:]!r}."
    )
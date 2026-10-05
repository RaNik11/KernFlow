from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any

import uiautomation as auto


_OZ_PATTERN = re.compile(r"Position:\s*([0-9]+)")


@dataclass(frozen=True)
class TaifunOfferWriterConfig:
    project_window_classes: tuple[str, ...] = ("TFormVBh", "TFormPh")
    grid_class_name: str = "CBindingBrowse"
    hint_panel_class_name: str = "CHintPanel"
    editor_class_name: str = "CBindingBrowseEdit"

    editor_wait_seconds: float = 3.0
    navigation_wait_seconds: float = 0.15
    focus_wait_seconds: float = 0.20
    max_down_steps: int = 1000


class TaifunOfferWriter:
    """
    Production gateway for the currently opened TAIFUN Angebot.

    Proven capabilities:
    - connect to the active TAIFUN project/offer window;
    - find CBindingBrowse and CHintPanel;
    - read the current OZ from CHintPanel;
    - navigate downward to a target OZ;
    - open the current cell editor with F2;
    - read/write via UIA ValuePattern;
    - commit with Enter or cancel with Escape.

    Important:
    This class does not yet choose a specific column. The caller must first
    place the grid cursor on the required column/cell.
    """

    def __init__(
        self,
        config: TaifunOfferWriterConfig | None = None,
    ) -> None:
        self._config = config or TaifunOfferWriterConfig()

        self._project_window: auto.Control | None = None
        self._grid: auto.Control | None = None
        self._hint_panel: auto.Control | None = None
        self._editor: auto.Control | None = None
        self._value_pattern: Any | None = None

    @property
    def is_connected(self) -> bool:
        return (
            self._project_window is not None
            and self._grid is not None
            and self._hint_panel is not None
        )

    @property
    def project_window(self) -> auto.Control:
        return self._require_control(
            self._project_window,
            "TAIFUN project window",
        )

    @property
    def grid(self) -> auto.Control:
        return self._require_control(
            self._grid,
            "TAIFUN offer grid",
        )

    @property
    def hint_panel(self) -> auto.Control:
        return self._require_control(
            self._hint_panel,
            "TAIFUN hint panel",
        )

    def connect(self) -> None:
        """
        Connect to one visible TAIFUN project/offer window.

        Raises:
            RuntimeError: if no matching window, grid or hint panel is found.
        """
        project_window = self._find_project_window()
        grid = self._find_descendant_by_class(
            project_window,
            self._config.grid_class_name,
        )
        hint_panel = self._find_descendant_by_class(
            project_window,
            self._config.hint_panel_class_name,
        )

        if grid is None:
            raise RuntimeError(
                "TAIFUN CBindingBrowse grid was not found."
            )

        if hint_panel is None:
            raise RuntimeError(
                "TAIFUN CHintPanel was not found."
            )

        self._project_window = project_window
        self._grid = grid
        self._hint_panel = hint_panel
        self._clear_editor_state()

    def current_hint_text(self) -> str:
        """
        Return the current CHintPanel text.
        """
        self._ensure_connected()

        hint = self.hint_panel

        for getter in (
            lambda: hint.Name,
            lambda: hint.GetLegacyIAccessiblePattern().Name,
            lambda: hint.GetLegacyIAccessiblePattern().Value,
            lambda: hint.GetLegacyIAccessiblePattern().Description,
        ):
            value = self._safe_text(getter)

            if "Position:" in value:
                return value

        raise RuntimeError(
            "CHintPanel was found, but no 'Position:' text "
            "could be read from it."
        )

    def current_oz(self) -> str:
        """
        Read the current OZ from CHintPanel.
        """
        hint_text = self.current_hint_text()
        match = _OZ_PATTERN.search(hint_text)

        if match is None:
            raise RuntimeError(
                f"Could not extract OZ from hint text: {hint_text!r}"
            )

        return match.group(1)

    def goto_oz(
        self,
        target_oz: str,
        *,
        max_down_steps: int | None = None,
    ) -> int:
        """
        Move downward until CHintPanel reports target_oz.

        Returns:
            Number of DOWN presses performed.

        Notes:
            - navigation is downward only;
            - duplicate OZ values and text rows are tolerated;
            - the target is confirmed twice before returning.
        """
        self._ensure_connected()
        self._validate_oz(target_oz)

        limit = (
            max_down_steps
            if max_down_steps is not None
            else self._config.max_down_steps
        )

        if limit < 0:
            raise ValueError("max_down_steps must be >= 0.")

        self.focus_grid()

        current = self.current_oz()

        if current == target_oz:
            self._confirm_current_oz(target_oz)
            return 0

        for step in range(1, limit + 1):
            auto.SendKeys("{DOWN}", waitTime=0.03)
            time.sleep(self._config.navigation_wait_seconds)

            current = self.current_oz()

            if current == target_oz:
                self._confirm_current_oz(target_oz)
                return step

        raise RuntimeError(
            f"Target OZ {target_oz!r} was not reached after "
            f"{limit} DOWN steps. Last OZ: {current!r}."
        )

    def focus_grid(self) -> None:
        """
        Put keyboard focus on CBindingBrowse.
        """
        self._ensure_connected()
        self.grid.SetFocus()
        time.sleep(self._config.focus_wait_seconds)

    def open_current_cell_editor(self) -> str:
        """
        Open the editor for the currently selected grid cell.

        Returns:
            Current cell value.
        """
        self._ensure_connected()
        self.focus_grid()

        auto.SendKeys("{F2}", waitTime=0.05)

        editor = self._wait_for_editor()
        value_pattern = editor.GetValuePattern()

        if value_pattern.IsReadOnly:
            auto.SendKeys("{ESC}", waitTime=0.05)
            raise RuntimeError(
                "TAIFUN CBindingBrowseEdit is read-only."
            )

        self._editor = editor
        self._value_pattern = value_pattern

        return self.read_open_editor_value()

    def read_open_editor_value(self) -> str:
        """
        Read the value from the currently opened editor.
        """
        pattern = self._require_value_pattern()
        return str(pattern.Value).strip()

    def set_open_editor_value(self, value: str) -> None:
        """
        Set the value in the currently opened editor without committing.
        """
        if not isinstance(value, str):
            raise TypeError("value must be a string.")

        pattern = self._require_value_pattern()
        pattern.SetValue(value)

    def commit_open_editor(self) -> None:
        """
        Commit the current editor value with Enter.
        """
        self._require_value_pattern()
        auto.SendKeys("{ENTER}", waitTime=0.05)
        time.sleep(self._config.focus_wait_seconds)
        self._clear_editor_state()

    def cancel_open_editor(self) -> None:
        """
        Cancel the current editor value with Escape.
        """
        self._require_value_pattern()
        auto.SendKeys("{ESC}", waitTime=0.05)
        time.sleep(self._config.focus_wait_seconds)
        self._clear_editor_state()

    def write_current_cell(
        self,
        value: str,
        *,
        verify_before_commit: bool = True,
    ) -> str:
        """
        Write and commit the currently selected grid cell.

        Returns:
            Original value.

        This method does not choose a column.
        """
        original_value = self.open_current_cell_editor()

        try:
            self.set_open_editor_value(value)

            if verify_before_commit:
                editor_value = self.read_open_editor_value()

                if editor_value != value:
                    raise RuntimeError(
                        "TAIFUN editor read-back does not match the "
                        f"requested value. Expected={value!r}, "
                        f"actual={editor_value!r}."
                    )

            self.commit_open_editor()
            return original_value

        except Exception:
            if self._value_pattern is not None:
                try:
                    self.cancel_open_editor()
                except Exception:
                    self._clear_editor_state()

            raise

    def write_current_cell_and_verify(
        self,
        value: str,
    ) -> str:
        """
        Commit value and verify it by reopening the same current cell.

        Returns:
            Original value.

        Warning:
            This assumes Enter leaves the grid cursor on the same cell.
            If TAIFUN configuration moves the cursor after Enter, use
            write_current_cell() and verify through a higher-level workflow.
        """
        original_value = self.write_current_cell(value)

        reopened_value = self.open_current_cell_editor()

        try:
            if reopened_value != value:
                raise RuntimeError(
                    "Committed value could not be verified. "
                    f"Expected={value!r}, actual={reopened_value!r}."
                )
        finally:
            self.cancel_open_editor()

        return original_value

    def _confirm_current_oz(self, expected_oz: str) -> None:
        first = self.current_oz()
        time.sleep(self._config.navigation_wait_seconds)
        second = self.current_oz()

        if first != expected_oz or second != expected_oz:
            raise RuntimeError(
                "OZ confirmation failed. "
                f"Expected={expected_oz!r}, "
                f"first={first!r}, second={second!r}."
            )

    def _find_project_window(self) -> auto.Control:
        root = auto.GetRootControl()

        for control in self._walk_descendants(
            root,
            max_depth=3,
        ):
            class_name = self._safe_text(
                lambda: control.ClassName
            )
            is_offscreen = bool(
                self._safe(
                    lambda: control.IsOffscreen,
                    True,
                )
            )

            if (
                class_name in self._config.project_window_classes
                and not is_offscreen
            ):
                return control

        classes = ", ".join(
            self._config.project_window_classes
        )
        raise RuntimeError(
            "No visible TAIFUN project/offer window was found. "
            f"Expected one of: {classes}."
        )

    def _find_descendant_by_class(
        self,
        root: auto.Control,
        class_name: str,
    ) -> auto.Control | None:
        for control in self._walk_descendants(
            root,
            max_depth=20,
        ):
            current_class = self._safe_text(
                lambda: control.ClassName
            )

            if current_class == class_name:
                return control

        return None

    def _wait_for_editor(self) -> auto.Control:
        deadline = (
            time.monotonic()
            + self._config.editor_wait_seconds
        )

        while time.monotonic() < deadline:
            focused = auto.GetFocusedControl()

            if focused is not None:
                class_name = self._safe_text(
                    lambda: focused.ClassName
                )

                if class_name == self._config.editor_class_name:
                    return focused

            editor = self._find_descendant_by_class(
                self.project_window,
                self._config.editor_class_name,
            )

            if editor is not None:
                return editor

            time.sleep(0.05)

        raise RuntimeError(
            "TAIFUN CBindingBrowseEdit did not appear after F2."
        )

    def _walk_descendants(
        self,
        root: auto.Control,
        *,
        max_depth: int,
    ) -> list[auto.Control]:
        result: list[auto.Control] = []
        stack: list[tuple[auto.Control, int]] = [(root, 0)]

        while stack:
            control, depth = stack.pop()
            result.append(control)

            if depth >= max_depth:
                continue

            try:
                children = control.GetChildren()
            except Exception:
                children = []

            for child in reversed(children):
                stack.append((child, depth + 1))

        return result

    def _ensure_connected(self) -> None:
        if not self.is_connected:
            raise RuntimeError(
                "TaifunOfferWriter is not connected. "
                "Call connect() first."
            )

    def _require_value_pattern(self) -> Any:
        if self._value_pattern is None:
            raise RuntimeError(
                "No TAIFUN cell editor is open."
            )

        return self._value_pattern

    @staticmethod
    def _require_control(
        control: auto.Control | None,
        description: str,
    ) -> auto.Control:
        if control is None:
            raise RuntimeError(f"{description} is not available.")

        return control

    @staticmethod
    def _validate_oz(value: str) -> None:
        if not value.isdigit():
            raise ValueError(
                f"OZ must contain digits only: {value!r}"
            )

    @staticmethod
    def _safe(
        callable_obj: Any,
        default: Any = None,
    ) -> Any:
        try:
            value = callable_obj()
        except Exception:
            return default

        return default if value is None else value

    @classmethod
    def _safe_text(cls, callable_obj: Any) -> str:
        value = cls._safe(callable_obj, "")

        try:
            return str(value).strip()
        except Exception:
            return ""

    def _clear_editor_state(self) -> None:
        self._editor = None
        self._value_pattern = None

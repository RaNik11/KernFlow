from __future__ import annotations

import re
import time
from collections import deque

import uiautomation as auto

from taifun.taifun_navigation import TaifunNavigation


_EDITOR_CLASS_NAME = "CBindingBrowseEdit"
_HINT_PANEL_CLASS_NAME = "CHintPanel"
_TAIFUN_OFFER_WINDOW_CLASS = "TFormVBh"
_PREFERRED_HINT_PANEL_AUTOMATION_ID = "526608"

_MAX_PARENT_LEVELS = 30
_MAX_TREE_DEPTH = 30
_MAX_COLUMN_STEPS = 30

_EDITOR_TIMEOUT_SECONDS = 1.0
_ROW_PROBE_TIMEOUT_SECONDS = 0.12
_MOVE_SETTLE_SECONDS = 0.02
_POLL_INTERVAL_SECONDS = 0.005

_POSITION_HINT_PATTERN = re.compile(
    r"Position:\s*\d+",
    re.IGNORECASE,
)

_MATERIAL_PRICE_FIELD_NAME = "Einkaufspreis Material"
_MATERIAL_MULTI_FIELD_NAME = "Material Multi"
_WORK_TIME_FIELD_NAME = "Lohn: Zeit in Minuten"
_WAGE_GROUP_FIELD_NAME = "Lohngruppe"

_FIELD_NAME_ALIASES = {
    "einkaufspreis material": _MATERIAL_PRICE_FIELD_NAME,
    "mat.-ek": _MATERIAL_PRICE_FIELD_NAME,
    "mat. ek": _MATERIAL_PRICE_FIELD_NAME,
    "material multi": _MATERIAL_MULTI_FIELD_NAME,
    "lohn: zeit in minuten": _WORK_TIME_FIELD_NAME,
    "arbeitszeit": _WORK_TIME_FIELD_NAME,
    "lohngruppe": _WAGE_GROUP_FIELD_NAME,
}

_KNOWN_CALCULATION_FIELDS = {
    _MATERIAL_PRICE_FIELD_NAME,
    _MATERIAL_MULTI_FIELD_NAME,
    _WORK_TIME_FIELD_NAME,
    _WAGE_GROUP_FIELD_NAME,
}


class TaifunEditor:
    """
    Работает с inline-editor TAIFUN через существующий TaifunNavigation.

    Для чтения имени активной колонки используется CHintPanel, который
    определяется динамически только после открытия CBindingBrowseEdit.
    Поэтому последовательная запись не зависит от position-CHintPanel и OZ.
    """

    def __init__(
        self,
        navigation: TaifunNavigation,
    ) -> None:
        self._navigation = navigation
        self._editor: auto.Control | None = None
        self._field_hint_panel: auto.Control | None = None

    def connect_from_focused_grid(
        self,
        *,
        force: bool = False,
    ) -> None:
        """
        Подключиться к текущей таблице TAIFUN.

        Если Navigation уже содержит живой grid-control, существующее
        подключение используется повторно. force=True нужен только после
        реального перехода в другую таблицу или другое окно TAIFUN.
        """
        if (
            not force
            and self._has_live_grid_binding()
        ):
            return

        self._navigation.connect_from_focused_grid()
        self._field_hint_panel = None

    def open_editor(self) -> None:
        """Открыть inline-editor текущей ячейки через F2."""
        editor = self._open_editor_control(
            timeout_seconds=_EDITOR_TIMEOUT_SECONDS,
        )

        if editor is None:
            raise RuntimeError(
                "CBindingBrowseEdit did not receive focus."
            )

        self._editor = editor

    def try_open_editor(
        self,
        *,
        timeout_seconds: float = _ROW_PROBE_TIMEOUT_SECONDS,
    ) -> bool:
        """
        Попробовать открыть editor без исключения.

        False означает, что текущая визуальная строка/ячейка не является
        редактируемой. Метод используется при проходе через заголовки и
        текстовые строки больших GAEB-таблиц.
        """
        if timeout_seconds <= 0:
            raise ValueError(
                "timeout_seconds must be greater than zero."
            )

        editor = self._open_editor_control(
            timeout_seconds=timeout_seconds,
        )

        if editor is None:
            self._editor = None
            self._restore_grid_focus()
            return False

        self._editor = editor
        return True

    def probe_current_field_name(
        self,
        *,
        timeout_seconds: float = _ROW_PROBE_TIMEOUT_SECONDS,
    ) -> str | None:
        """
        Вернуть имя активного поля текущей редактируемой строки.

        Для структурной/текстовой строки вернуть None. Никакие значения не
        меняются: editor всегда закрывается через ESC.
        """
        if not self.try_open_editor(
            timeout_seconds=timeout_seconds,
        ):
            return None

        try:
            return self.current_field_name()
        finally:
            if self.is_open():
                self.cancel()

    def current_value(self) -> str:
        """Прочитать значение текущего editor-поля."""
        editor = self._require_editor()
        pattern = self._value_pattern(editor)
        return pattern.Value

    def current_value_is_read_only(self) -> bool:
        """Вернуть True, если текущее editor-поле нельзя изменять.

        TAIFUN может открыть CBindingBrowseEdit и для TV/текстовой строки.
        Имя колонки при этом остаётся корректным, но ValuePattern помечен
        как read-only. Проверка выполняется до любого SetValue.
        """
        editor = self._require_editor()
        pattern = self._value_pattern(editor)
        return bool(pattern.IsReadOnly)

    def current_field_name(self) -> str:
        """
        Прочитать и нормализовать имя текущего поля из field-CHintPanel.

        Position-CHintPanel здесь не используется.
        """
        self._require_editor()

        hint_panel = self._require_field_hint_panel()
        raw_field_name = self._read_hint_panel_text(
            hint_panel,
        )

        if not raw_field_name:
            self._field_hint_panel = None
            hint_panel = self._require_field_hint_panel()
            raw_field_name = self._read_hint_panel_text(
                hint_panel,
            )

        if not raw_field_name:
            raise RuntimeError(
                "TAIFUN field hint panel has an empty field name."
            )

        return self.normalize_field_name(
            raw_field_name,
        )

    def set_value(
        self,
        value: str,
    ) -> None:
        """Записать значение в текущее поле и проверить результат."""
        editor = self._require_editor()
        pattern = self._value_pattern(editor)

        pattern.SetValue(value)

        deadline = (
            time.monotonic()
            + _EDITOR_TIMEOUT_SECONDS
        )

        while time.monotonic() < deadline:
            if pattern.Value == value:
                return

            time.sleep(_POLL_INTERVAL_SECONDS)

        raise RuntimeError(
            f"TAIFUN did not accept value {value!r}."
        )

    def current_grid_column_offset_from_left(
        self,
        max_steps: int = _MAX_COLUMN_STEPS,
    ) -> int:
        """Вернуть offset активной колонки от левой границы grid.

        Старый вариант открывал и закрывал editor несколько десятков раз:
        сначала при поиске влево, затем при полном возврате вправо. Новый
        вариант один раз переходит HOME и идёт только вправо до исходного
        поля. Это быстрее и не посылает лишние ESC в TAIFUN.
        """
        if max_steps <= 0:
            raise ValueError(
                "max_steps must be greater than zero."
            )

        target_field = self._read_grid_field_name()
        self._send_grid_key("{Home}")

        for offset in range(max_steps + 1):
            current_field = self._read_grid_field_name()

            if current_field == target_field:
                return offset

            if offset == max_steps:
                break

            self._send_grid_key("{Right}")

        raise RuntimeError(
            "TAIFUN could not locate the originally selected field "
            "after moving to the first grid column. "
            f"Expected: {target_field!r}."
        )

    def move_grid_to_field(
        self,
        target_field_name: str,
        max_steps: int = _MAX_COLUMN_STEPS,
    ) -> int:
        """
        Найти колонку в закрытой таблице.

        Сначала ищет влево. После достижения левой границы возвращается
        в исходную колонку и ищет вправо.
        """
        target = self._normalize_target(
            target_field_name,
            max_steps,
        )

        starting_field = self._read_grid_field_name()

        if starting_field == target:
            return 0

        successful_left_steps = 0
        visited_left = {starting_field}

        for step in range(1, max_steps + 1):
            previous_field = self._read_grid_field_name()
            self._send_grid_key("{Left}")
            current_field = self._read_grid_field_name()

            if current_field == previous_field:
                break

            successful_left_steps += 1

            if current_field == target:
                return -step

            if current_field in visited_left:
                raise RuntimeError(
                    "TAIFUN grid navigation cycled while moving left. "
                    f"Current field: {current_field!r}."
                )

            visited_left.add(current_field)

        for _ in range(successful_left_steps):
            previous_field = self._read_grid_field_name()
            self._send_grid_key("{Right}")
            current_field = self._read_grid_field_name()

            if current_field == previous_field:
                raise RuntimeError(
                    "TAIFUN could not return to the starting column "
                    "after the left search."
                )

        returned_field = self._read_grid_field_name()

        if returned_field != starting_field:
            raise RuntimeError(
                "TAIFUN returned to an unexpected grid field. "
                f"Expected: {starting_field!r}. "
                f"Received: {returned_field!r}."
            )

        visited_right = {starting_field}

        for step in range(1, max_steps + 1):
            previous_field = self._read_grid_field_name()
            self._send_grid_key("{Right}")
            current_field = self._read_grid_field_name()

            if current_field == previous_field:
                break

            if current_field == target:
                return step

            if current_field in visited_right:
                raise RuntimeError(
                    "TAIFUN grid navigation cycled while moving right. "
                    f"Current field: {current_field!r}."
                )

            visited_right.add(current_field)

        raise RuntimeError(
            f"TAIFUN field {target!r} was not found within "
            f"{max_steps} columns."
        )

    def move_to_field(
        self,
        target_field_name: str,
        max_steps: int = _MAX_COLUMN_STEPS,
    ) -> int:
        """Перейти к полю внутри открытого editor через ENTER."""
        target = self._normalize_target(
            target_field_name,
            max_steps,
        )

        current_field = self.current_field_name()

        if current_field == target:
            return 0

        visited = {current_field}

        for step in range(1, max_steps + 1):
            self.move_to_next_field()
            current_field = self.current_field_name()

            if current_field == target:
                return step

            if current_field in visited:
                raise RuntimeError(
                    "TAIFUN editor navigation cycled before reaching "
                    f"{target!r}."
                )

            visited.add(current_field)

        raise RuntimeError(
            f"TAIFUN field {target!r} was not reached after "
            f"{max_steps} ENTER steps."
        )

    def move_to_next_field(self) -> None:
        self._send_editor_key("{Enter}")

    def commit_and_move_down(self) -> None:
        self._send_editor_key("{Down}")

    def commit_and_move_up(self) -> None:
        self._send_editor_key("{Up}")

    def cancel(self) -> None:
        """Безопасно закрыть только реально сфокусированный inline-editor.

        ESC никогда не отправляется в grid или окно Angebot. Это защищает
        открытый проект от случайного закрытия при устаревшем UIA-control.
        """
        editor = self._editor

        if not self._control_exists(editor):
            self._editor = None
            self._restore_grid_focus()
            return

        try:
            editor.SetFocus()
        except Exception as error:
            self._editor = None
            raise RuntimeError(
                "Could not focus the TAIFUN inline editor; "
                "ESC was not sent for safety."
            ) from error

        focus_deadline = time.monotonic() + 0.20

        while time.monotonic() < focus_deadline:
            if self._is_editor(auto.GetFocusedControl()):
                break
            time.sleep(_POLL_INTERVAL_SECONDS)
        else:
            self._editor = None
            raise RuntimeError(
                "TAIFUN inline editor did not receive focus; "
                "ESC was not sent for safety."
            )

        auto.SendKeys(
            "{Esc}",
            waitTime=0,
        )

        deadline = (
            time.monotonic()
            + _EDITOR_TIMEOUT_SECONDS
        )

        while time.monotonic() < deadline:
            focused = auto.GetFocusedControl()

            if not self._is_editor(focused):
                self._editor = None
                self._restore_grid_focus()
                return

            time.sleep(_POLL_INTERVAL_SECONDS)

        self._editor = None

        raise RuntimeError(
            "TAIFUN inline editor remained open after ESC."
        )

    def is_open(self) -> bool:
        return self._control_exists(self._editor)

    @classmethod
    def field_names_equal(
        cls,
        left: str,
        right: str,
    ) -> bool:
        return (
            cls.normalize_field_name(left)
            == cls.normalize_field_name(right)
        )

    @staticmethod
    def normalize_field_name(
        field_name: str,
    ) -> str:
        normalized = " ".join(
            str(field_name).strip().split()
        )

        if not normalized:
            return ""

        return _FIELD_NAME_ALIASES.get(
            normalized.casefold(),
            normalized,
        )

    def _read_grid_field_name(self) -> str:
        """Коротко открыть editor, прочитать имя поля и закрыть editor."""
        self.open_editor()

        try:
            return self.current_field_name()
        finally:
            if self.is_open():
                self.cancel()

    def _send_grid_key(
        self,
        key: str,
    ) -> None:
        grid = self._require_grid()
        grid.SetFocus()
        auto.SendKeys(
            key,
            waitTime=0,
        )
        time.sleep(_MOVE_SETTLE_SECONDS)

    def _send_editor_key(
        self,
        key: str,
    ) -> None:
        editor = self._require_editor()
        editor.SetFocus()
        auto.SendKeys(
            key,
            waitTime=0,
        )
        time.sleep(_MOVE_SETTLE_SECONDS)

        next_editor = self._wait_for_focused_editor(
            timeout_seconds=_EDITOR_TIMEOUT_SECONDS,
        )

        if next_editor is None:
            raise RuntimeError(
                "CBindingBrowseEdit did not receive focus."
            )

        self._editor = next_editor

    def _open_editor_control(
        self,
        *,
        timeout_seconds: float,
    ) -> auto.Control | None:
        if self.is_open():
            return self._editor

        grid = self._require_grid()
        root = self._find_taifun_window(grid)

        grid.SetFocus()
        auto.SendKeys(
            "{F2}",
            waitTime=0,
        )

        deadline = time.monotonic() + timeout_seconds
        fast_deadline = min(
            deadline,
            time.monotonic() + 0.06,
        )

        # Нормальный путь: TAIFUN сразу переводит фокус в editor.
        while time.monotonic() < fast_deadline:
            focused_editor = self._focused_editor()

            if focused_editor is not None:
                return focused_editor

            time.sleep(_POLL_INTERVAL_SECONDS)

        # Медленный поиск по дереву выполняется только один раз, а не каждые
        # 5 ms. На больших GAEB это существенно сокращает время сканирования.
        tree_editor = self._find_editor(root)

        if tree_editor is not None:
            try:
                tree_editor.SetFocus()
            except Exception:
                pass

            focused_editor = self._focused_editor()

            if focused_editor is not None:
                return focused_editor

        while time.monotonic() < deadline:
            focused_editor = self._focused_editor()

            if focused_editor is not None:
                return focused_editor

            time.sleep(_POLL_INTERVAL_SECONDS)

        return None

    def _wait_for_focused_editor(
        self,
        *,
        timeout_seconds: float,
    ) -> auto.Control | None:
        deadline = time.monotonic() + timeout_seconds

        while time.monotonic() < deadline:
            focused_editor = self._focused_editor()

            if focused_editor is not None:
                return focused_editor

            time.sleep(_POLL_INTERVAL_SECONDS)

        return None

    def _focused_editor(self) -> auto.Control | None:
        focused = auto.GetFocusedControl()

        if self._is_editor(focused):
            return focused

        return None

    def _find_editor(
        self,
        root: auto.Control,
    ) -> auto.Control | None:
        controls: deque[
            tuple[auto.Control, int]
        ] = deque([(root, 0)])

        while controls:
            control, depth = controls.popleft()

            if self._is_editor(control):
                return control

            if depth >= _MAX_TREE_DEPTH:
                continue

            try:
                children = control.GetChildren()
            except Exception:
                continue

            controls.extend(
                (child, depth + 1)
                for child in children
            )

        return None

    def _require_field_hint_panel(self) -> auto.Control:
        cached = self._field_hint_panel

        if self._control_exists(cached):
            cached_text = self._read_hint_panel_text(cached)

            if cached_text:
                return cached

        self._field_hint_panel = self._find_field_hint_panel()
        return self._field_hint_panel

    def _find_field_hint_panel(self) -> auto.Control:
        grid = self._require_grid()
        root = self._find_taifun_window(grid)

        controls: deque[
            tuple[auto.Control, int]
        ] = deque([(root, 0)])

        candidates: list[
            tuple[auto.Control, str, str]
        ] = []

        while controls:
            control, depth = controls.popleft()

            class_name = self._safe_control_text(
                control,
                "ClassName",
            )

            if class_name == _HINT_PANEL_CLASS_NAME:
                text = self._read_hint_panel_text(control)

                if (
                    text
                    and _POSITION_HINT_PATTERN.search(text) is None
                ):
                    automation_id = self._safe_control_text(
                        control,
                        "AutomationId",
                    )
                    candidates.append(
                        (control, text, automation_id)
                    )

            if depth >= _MAX_TREE_DEPTH:
                continue

            try:
                children = control.GetChildren()
            except Exception:
                continue

            controls.extend(
                (child, depth + 1)
                for child in children
            )

        if not candidates:
            raise RuntimeError(
                "No non-empty field CHintPanel was found inside "
                "the connected TAIFUN offer window."
            )

        known_candidates = [
            candidate
            for candidate in candidates
            if self.normalize_field_name(candidate[1])
            in _KNOWN_CALCULATION_FIELDS
        ]

        if len(known_candidates) == 1:
            return known_candidates[0][0]

        preferred_candidates = [
            candidate
            for candidate in (
                known_candidates or candidates
            )
            if candidate[2]
            == _PREFERRED_HINT_PANEL_AUTOMATION_ID
        ]

        if len(preferred_candidates) == 1:
            return preferred_candidates[0][0]

        effective_candidates = known_candidates or candidates

        if len(effective_candidates) == 1:
            return effective_candidates[0][0]

        details = [
            {
                "text": text,
                "automation_id": automation_id,
            }
            for _, text, automation_id in effective_candidates
        ]

        raise RuntimeError(
            "More than one possible TAIFUN field CHintPanel was found. "
            f"Candidates: {details!r}."
        )

    def _read_hint_panel_text(
        self,
        hint_panel: auto.Control,
    ) -> str:
        candidates: list[str] = []

        name = self._safe_control_text(
            hint_panel,
            "Name",
        )

        if name:
            candidates.append(name)

        try:
            legacy_pattern = (
                hint_panel.GetLegacyIAccessiblePattern()
            )
        except Exception:
            legacy_pattern = None

        if legacy_pattern is not None:
            for attribute_name in (
                "Name",
                "Value",
                "Description",
            ):
                try:
                    value = self._safe_text(
                        getattr(
                            legacy_pattern,
                            attribute_name,
                        )
                    )
                except Exception:
                    continue

                if value and value not in candidates:
                    candidates.append(value)

        if not candidates:
            return ""

        return candidates[0]

    def _find_taifun_window(
        self,
        control: auto.Control,
    ) -> auto.Control:
        current: auto.Control | None = control
        first_window: auto.Control | None = None

        for _ in range(_MAX_PARENT_LEVELS):
            if current is None:
                break

            class_name = self._safe_control_text(
                current,
                "ClassName",
            )
            control_type = self._safe_control_text(
                current,
                "ControlTypeName",
            )

            if class_name == _TAIFUN_OFFER_WINDOW_CLASS:
                return current

            if (
                first_window is None
                and control_type == "WindowControl"
            ):
                first_window = current

            try:
                parent = current.GetParentControl()
            except Exception:
                parent = None

            if parent is None or parent == current:
                break

            current = parent

        if first_window is not None:
            return first_window

        raise RuntimeError(
            "Could not find the TAIFUN offer window from the grid."
        )

    def _has_live_grid_binding(self) -> bool:
        try:
            self._require_grid()
        except RuntimeError:
            return False

        return True

    def _restore_grid_focus(self) -> None:
        try:
            self._require_grid().SetFocus()
        except Exception:
            pass

    def _require_grid(self) -> auto.Control:
        return self._navigation._require_grid()

    def _require_hint_panel(self) -> auto.Control:
        return self._require_field_hint_panel()

    def _require_editor(self) -> auto.Control:
        if not self._control_exists(self._editor):
            raise RuntimeError(
                "TAIFUN editor is not open."
            )

        return self._editor

    @staticmethod
    def _value_pattern(
        editor: auto.Control,
    ) -> auto.ValuePattern:
        pattern = editor.GetPattern(
            auto.PatternId.ValuePattern
        )

        if pattern is None:
            raise RuntimeError(
                "CBindingBrowseEdit has no ValuePattern."
            )

        return pattern

    @staticmethod
    def _is_editor(
        control: auto.Control | None,
    ) -> bool:
        if control is None:
            return False

        try:
            return (
                bool(control.Exists(0))
                and control.ClassName == _EDITOR_CLASS_NAME
            )
        except Exception:
            return False

    @staticmethod
    def _control_exists(
        control: auto.Control | None,
    ) -> bool:
        if control is None:
            return False

        try:
            return bool(control.Exists(0))
        except Exception:
            return False

    @staticmethod
    def _safe_control_text(
        control: auto.Control | None,
        attribute_name: str,
    ) -> str:
        if control is None:
            return ""

        try:
            value = getattr(
                control,
                attribute_name,
            )
        except Exception:
            return ""

        return TaifunEditor._safe_text(value)

    @staticmethod
    def _safe_text(
        value: object,
    ) -> str:
        if value is None:
            return ""

        try:
            return str(value).strip()
        except Exception:
            return ""

    @classmethod
    def _normalize_target(
        cls,
        target: str,
        max_steps: int,
    ) -> str:
        normalized = cls.normalize_field_name(target)

        if not normalized:
            raise ValueError(
                "Target field name must not be empty."
            )

        if max_steps <= 0:
            raise ValueError(
                "max_steps must be greater than zero."
            )

        return normalized
from __future__ import annotations

import re
import time
from collections import deque

import uiautomation as auto

_GRID_CLASS_NAME = "CBindingBrowse"
_PROJECT_WINDOW_CLASS_NAME = "TFormVBh"
_HINT_PANEL_CLASS_NAME = "CHintPanel"
_PREFERRED_HINT_PANEL_AUTOMATION_ID = "526608"

_POSITION_PATTERN = re.compile(
    r"Position:\s*(\d+)",
    re.IGNORECASE,
)

_MAX_PARENT_LEVELS = 30
_MAX_TREE_DEPTH = 30
_READ_TIMEOUT_SECONDS = 2.0
_MOVE_TIMEOUT_SECONDS = 0.25
_SAME_OZ_SETTLE_SECONDS = 0.08
_CONFIRM_TIMEOUT_SECONDS = 0.30
_POLL_INTERVAL_SECONDS = 0.01


class TaifunNavigation:
    """
    Навигация по таблице позиций TAIFUN.

    Поддерживает OZ-навигацию через position-CHintPanel и независимый
    последовательный проход по grid без CHintPanel.
    """

    def __init__(self) -> None:
        self._grid: auto.Control | None = None
        self._taifun_root: auto.Control | None = None
        self._hint_panel: auto.Control | None = None
        self._last_known_oz: str | None = None
        self._require_position_hint_on_rebind = True
        self._last_grid_automation_id = ""

    def connect_from_focused_grid(
            self,
            *,
            require_position_hint: bool = True,
    ) -> None:
        """
        Подключиться к таблице позиций TAIFUN.

        По умолчанию сохраняется прежний режим навигации по OZ через
        CHintPanel. Для последовательной массовой записи можно отключить
        обязательный CHintPanel через require_position_hint=False.
        """
        self._require_position_hint_on_rebind = require_position_hint

        grid = self._existing_grid()

        if grid is not None:
            self._bind_to_grid(
                grid,
                require_position_hint=require_position_hint,
            )
            grid.SetFocus()
            return

        focused_control = auto.GetFocusedControl()

        if not self._control_exists(focused_control):
            raise RuntimeError(
                "The focused UI Automation control does not exist."
            )

        grid = self._find_grid_from_control(focused_control)

        if grid is None:
            grid = self._find_grid_in_connected_root()

        if grid is None:
            class_name = self._safe_control_text(
                focused_control,
                "ClassName",
            )

            raise RuntimeError(
                "Could not find the TAIFUN positions grid from the "
                "focused control or the connected project window. "
                f"Expected ClassName={_GRID_CLASS_NAME!r}, "
                f"received ClassName={class_name!r}."
            )

        self._bind_to_grid(
            grid,
            require_position_hint=require_position_hint,
        )
        grid.SetFocus()

    def move_to_first_grid_row(self) -> None:
        """Перейти к первой визуальной строке и первой колонке grid.

        ESC здесь принципиально не используется: когда inline-editor уже
        закрыт, ESC в TAIFUN может закрыть всё окно Angebot.
        """
        grid = self._require_grid()
        grid.SetFocus()

        auto.SendKeys(
            "^{HOME}",
            waitTime=0,
        )
        time.sleep(_MOVE_TIMEOUT_SECONDS)

        self._last_known_oz = None
        self._refresh_grid_binding_after_action()

    def move_grid_to_first_column(self) -> None:
        """Перейти к первой колонке текущей визуальной строки."""
        self._send_grid_key(
            "{HOME}",
            settle_seconds=_SAME_OZ_SETTLE_SECONDS,
        )

    def move_grid_down_once(self) -> None:
        """Перейти на одну визуальную строку вниз без чтения OZ."""
        self._send_grid_key(
            "{DOWN}",
            settle_seconds=_SAME_OZ_SETTLE_SECONDS,
        )
        self._last_known_oz = None

    def connected_window_name(self) -> str:
        """Вернуть имя TAIFUN-окна, связанного с текущей таблицей."""
        return self._safe_control_text(
            self._require_taifun_root(),
            "Name",
        )

    def move_grid_left_once(self) -> None:
        """Перейти на одну колонку влево без чтения OZ."""
        self._send_grid_key(
            "{LEFT}",
            settle_seconds=_SAME_OZ_SETTLE_SECONDS,
        )

    def move_grid_right_once(self) -> None:
        """Перейти на одну колонку вправо без чтения OZ."""
        self._send_grid_key(
            "{RIGHT}",
            settle_seconds=_SAME_OZ_SETTLE_SECONDS,
        )

    def move_grid_right_steps(
        self,
        steps: int,
    ) -> None:
        """Перейти вправо на заданное число колонок без чтения OZ."""
        if steps < 0:
            raise ValueError(
                "steps must not be negative."
            )

        for _ in range(steps):
            self.move_grid_right_once()

    def _send_grid_key(
        self,
        key: str,
        *,
        settle_seconds: float,
    ) -> None:
        grid = self._require_grid()
        grid.SetFocus()
        auto.SendKeys(
            key,
            waitTime=0,
        )
        time.sleep(settle_seconds)
        self._refresh_grid_binding_after_action()

    def current_oz(self) -> str:
        """Вернуть текущую реальную OZ из связанного CHintPanel."""
        hint_panel = self._require_hint_panel()
        deadline = time.monotonic() + _READ_TIMEOUT_SECONDS
        last_hint_text = ""

        while True:
            last_hint_text = self._read_hint_panel_text(
                hint_panel,
            )

            oz = self._extract_real_oz(
                last_hint_text,
            )

            if oz is not None:
                self._last_known_oz = oz
                return oz

            # На строках продолжения Beschreibung CHintPanel временно не содержит
            # Position. Это не потеря подключения: такая строка принадлежит той же
            # реальной позиции. Возвращаем последнюю подтвержденную OZ, чтобы
            # goto_oz() нажал DOWN еще раз и перешел к следующей позиции.
            if self._last_known_oz is not None:
                return self._last_known_oz

            if time.monotonic() >= deadline:
                break

            time.sleep(_POLL_INTERVAL_SECONDS)

        raise RuntimeError(
            "Could not extract a valid OZ from the connected "
            "CHintPanel. "
            f"Current text: {last_hint_text!r}."
        )

    def move_down_once(self) -> tuple[str, str]:
        """
        Нажать DOWN один раз.

        Одинаковая OZ до и после нажатия допустима: TAIFUN мог перейти на
        текстовую строку, относящуюся к той же позиции.
        """
        return self._move_once("{Down}")

    def goto_oz(
            self,
            target_oz: str,
            max_steps: int = 1000,
    ) -> int:
        """
        Перейти к target OZ и вернуть число фактических нажатий UP/DOWN.

        Заголовки и текстовые строки не считаются позициями. Повторяющаяся OZ
        после нажатия не является ошибкой и пропускается следующим нажатием.
        """
        normalized_target = self._normalize_oz(
            target_oz,
        )

        if max_steps <= 0:
            raise ValueError(
                "max_steps must be greater than zero."
            )

        grid = self._require_grid()
        grid.SetFocus()

        current_oz = self.current_oz()

        if current_oz == normalized_target:
            self._confirm_target_oz(
                normalized_target,
            )
            return 0

        direction_key = (
            "{Down}"
            if current_oz < normalized_target
            else "{Up}"
        )

        last_distinct_oz = current_oz
        same_oz_steps_since_distinct = 0
        visited_distinct_oz = {
            current_oz,
        }

        for step in range(
                1,
                max_steps + 1,
        ):
            previous_oz, observed_oz = self._move_once(
                direction_key,
            )

            current_oz = observed_oz

            if current_oz == normalized_target:
                self._confirm_target_oz(
                    normalized_target,
                )
                self._last_known_oz = normalized_target
                return step

            if current_oz == previous_oz:
                # A single GAEB position may occupy many visual TAIFUN rows:
                # TV text, wrapped descriptions, alternatives and component
                # details can all keep the same CHintPanel OZ. There is no
                # safe fixed per-OZ limit. The caller's max_steps remains the
                # absolute navigation safety bound.
                same_oz_steps_since_distinct += 1
                continue

            same_oz_steps_since_distinct = 0

            if (
                    direction_key == "{Down}"
                    and current_oz > normalized_target
            ):
                raise RuntimeError(
                    "TAIFUN navigation passed the target while "
                    "moving down. "
                    f"Previous distinct OZ: {last_distinct_oz}, "
                    f"current OZ: {current_oz}, "
                    f"target OZ: {normalized_target}."
                )

            if (
                    direction_key == "{Up}"
                    and current_oz < normalized_target
            ):
                raise RuntimeError(
                    "TAIFUN navigation passed the target while "
                    "moving up. "
                    f"Previous distinct OZ: {last_distinct_oz}, "
                    f"current OZ: {current_oz}, "
                    f"target OZ: {normalized_target}."
                )

            if current_oz in visited_distinct_oz:
                raise RuntimeError(
                    "TAIFUN navigation entered a cycle between real "
                    "positions. "
                    f"Current OZ: {current_oz}, "
                    f"target OZ: {normalized_target}."
                )

            visited_distinct_oz.add(
                current_oz,
            )

            last_distinct_oz = current_oz

        raise RuntimeError(
            "Target OZ was not reached after "
            f"{max_steps} navigation steps. "
            f"Current OZ: {current_oz}, "
            f"same-OZ steps since last distinct position: "
            f"{same_oz_steps_since_distinct}, "
            f"target OZ: {normalized_target}."
        )

    def _move_once(
            self,
            key: str,
    ) -> tuple[str, str]:
        grid = self._require_grid()
        previous_oz = self.current_oz()

        grid.SetFocus()
        auto.SendKeys(
            key,
            waitTime=0,
        )

        deadline = (
                time.monotonic()
                + _MOVE_TIMEOUT_SECONDS
        )

        same_oz_deadline = (
                time.monotonic()
                + _SAME_OZ_SETTLE_SECONDS
        )

        last_observed_oz = previous_oz

        while True:
            try:
                last_observed_oz = self.current_oz()
            except RuntimeError:
                last_observed_oz = previous_oz

            if last_observed_oz != previous_oz:
                return (
                    previous_oz,
                    last_observed_oz,
                )

            now = time.monotonic()

            if now >= same_oz_deadline:
                return (
                    previous_oz,
                    last_observed_oz,
                )

            if now >= deadline:
                return (
                    previous_oz,
                    last_observed_oz,
                )

            time.sleep(_POLL_INTERVAL_SECONDS)

    def _bind_to_grid(
            self,
            grid: auto.Control,
            *,
            require_position_hint: bool,
    ) -> None:
        if not self._control_exists(grid):
            raise RuntimeError(
                "The TAIFUN grid control does not exist."
            )

        class_name = self._safe_control_text(
            grid,
            "ClassName",
        )

        if class_name != _GRID_CLASS_NAME:
            raise RuntimeError(
                "Expected the TAIFUN grid to have "
                f"ClassName={_GRID_CLASS_NAME!r}, "
                f"but received {class_name!r}."
            )

        if require_position_hint:
            taifun_root, hint_panel = (
                self._find_bound_root_and_hint_panel(
                    grid,
                )
            )
        else:
            taifun_root = self._find_taifun_root(grid)
            hint_panel = None

        self._grid = grid
        self._taifun_root = taifun_root
        self._hint_panel = hint_panel
        self._last_known_oz = None
        self._require_position_hint_on_rebind = require_position_hint
        self._last_grid_automation_id = self._safe_control_text(
            grid,
            "AutomationId",
        )

    def _find_taifun_root(
        self,
        grid: auto.Control,
    ) -> auto.Control:
        """Найти ближайшее окно проекта TAIFUN для связанной таблицы."""
        current: auto.Control | None = grid
        fallback_window: auto.Control | None = None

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

            if class_name == _PROJECT_WINDOW_CLASS_NAME:
                return current

            if (
                fallback_window is None
                and control_type == "WindowControl"
            ):
                fallback_window = current

            try:
                parent = current.GetParentControl()
            except Exception:
                parent = None

            if parent is None or parent == current:
                break

            current = parent

        if fallback_window is not None:
            return fallback_window

        raise RuntimeError(
            "Could not find a TAIFUN project window for the "
            "focused positions grid."
        )

    def _find_bound_root_and_hint_panel(
            self,
            grid: auto.Control,
    ) -> tuple[auto.Control, auto.Control]:
        current: auto.Control | None = grid
        inspected_ancestors: list[str] = []

        for _ in range(_MAX_PARENT_LEVELS):
            if current is None:
                break

            inspected_ancestors.append(
                self._control_description(
                    current,
                )
            )

            hint_panel = self._find_position_hint_panel(
                current,
            )

            if hint_panel is not None:
                return (
                    current,
                    hint_panel,
                )

            try:
                parent = current.GetParentControl()
            except Exception:
                parent = None

            if (
                    parent is None
                    or parent == current
            ):
                break

            current = parent

        raise RuntimeError(
            "Could not bind the focused TAIFUN grid to a valid "
            "CHintPanel containing a position OZ. "
            f"Inspected ancestors: {inspected_ancestors!r}."
        )

    def _find_position_hint_panel(
            self,
            root: auto.Control,
    ) -> auto.Control | None:
        controls: deque[
            tuple[auto.Control, int]
        ] = deque(
            [(root, 0)]
        )

        preferred_panel: auto.Control | None = None
        fallback_panel: auto.Control | None = None

        while controls:
            control, depth = controls.popleft()

            class_name = self._safe_control_text(
                control,
                "ClassName",
            )

            if class_name == _HINT_PANEL_CLASS_NAME:
                panel_text = self._read_hint_panel_text(
                    control,
                )

                panel_oz = self._extract_real_oz(
                    panel_text,
                )

                if panel_oz is not None:
                    automation_id = self._safe_control_text(
                        control,
                        "AutomationId",
                    )

                    if (
                            automation_id
                            == _PREFERRED_HINT_PANEL_AUTOMATION_ID
                    ):
                        preferred_panel = control
                    elif fallback_panel is None:
                        fallback_panel = control

            if depth >= _MAX_TREE_DEPTH:
                continue

            try:
                children = control.GetChildren()
            except Exception:
                continue

            controls.extend(
                (
                    child,
                    depth + 1,
                )
                for child in children
            )

        return (
                preferred_panel
                or fallback_panel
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
            candidates.append(
                name,
            )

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

                if (
                        value
                        and value not in candidates
                ):
                    candidates.append(
                        value,
                    )

        for candidate in candidates:
            if (
                    self._extract_real_oz(candidate)
                    is not None
            ):
                return candidate

        return " | ".join(
            candidates,
        )

    def _confirm_target_oz(
            self,
            target_oz: str,
    ) -> None:
        deadline = (
                time.monotonic()
                + _CONFIRM_TIMEOUT_SECONDS
        )

        successful_reads = 0
        last_read = ""

        while time.monotonic() < deadline:
            last_read = self.current_oz()

            if last_read == target_oz:
                successful_reads += 1

                if successful_reads >= 2:
                    return
            else:
                successful_reads = 0

            time.sleep(_POLL_INTERVAL_SECONDS)

        raise RuntimeError(
            "Target OZ confirmation failed. "
            f"Expected {target_oz}, "
            f"last read was {last_read!r}."
        )

    def _find_grid_from_control(
            self,
            control: auto.Control,
    ) -> auto.Control | None:
        current: auto.Control | None = control

        for _ in range(_MAX_PARENT_LEVELS):
            if current is None:
                return None

            class_name = self._safe_control_text(
                current,
                "ClassName",
            )

            if class_name == _GRID_CLASS_NAME:
                return current

            try:
                parent = current.GetParentControl()
            except Exception:
                return None

            if (
                    parent is None
                    or parent == current
            ):
                return None

            current = parent

        return None

    def _refresh_grid_binding_after_action(self) -> None:
        """Обновить ссылку, если TAIFUN пересоздал CBindingBrowse."""
        if self._existing_grid() is not None:
            return

        focused_control = auto.GetFocusedControl()
        grid = None

        if self._control_exists(focused_control):
            grid = self._find_grid_from_control(
                focused_control,
            )

        if grid is None:
            grid = self._find_grid_in_connected_root()

        if grid is None:
            raise RuntimeError(
                "TAIFUN recreated or removed the positions grid and "
                "no replacement CBindingBrowse could be found."
            )

        self._bind_to_grid(
            grid,
            require_position_hint=(
                self._require_position_hint_on_rebind
            ),
        )

    def _find_grid_in_connected_root(
        self,
    ) -> auto.Control | None:
        """Найти актуальный CBindingBrowse внутри связанного окна."""
        root = self._taifun_root

        if not self._control_exists(root):
            return None

        controls: deque[
            tuple[auto.Control, int]
        ] = deque([(root, 0)])
        candidates: list[auto.Control] = []

        while controls:
            control, depth = controls.popleft()

            if (
                self._safe_control_text(
                    control,
                    "ClassName",
                )
                == _GRID_CLASS_NAME
                and self._control_exists(control)
            ):
                automation_id = self._safe_control_text(
                    control,
                    "AutomationId",
                )

                if (
                    self._last_grid_automation_id
                    and automation_id
                    == self._last_grid_automation_id
                ):
                    return control

                candidates.append(control)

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
            return None

        return max(
            candidates,
            key=self._control_area,
        )

    @staticmethod
    def _control_area(
        control: auto.Control,
    ) -> int:
        try:
            rectangle = control.BoundingRectangle
            width = max(
                0,
                int(rectangle.right)
                - int(rectangle.left),
            )
            height = max(
                0,
                int(rectangle.bottom)
                - int(rectangle.top),
            )
            return width * height
        except Exception:
            return 0

    def _existing_grid(
            self,
    ) -> auto.Control | None:
        grid = self._grid

        if not self._control_exists(grid):
            return None

        if (
                self._safe_control_text(
                    grid,
                    "ClassName",
                )
                != _GRID_CLASS_NAME
        ):
            return None

        return grid

    def _refresh_hint_panel(
            self,
    ) -> None:
        grid = self._existing_grid()

        if grid is None:
            raise RuntimeError(
                "The previously connected TAIFUN grid "
                "is no longer available."
            )

        taifun_root, hint_panel = (
            self._find_bound_root_and_hint_panel(
                grid,
            )
        )

        self._taifun_root = taifun_root
        self._hint_panel = hint_panel

    def _require_taifun_root(
        self,
    ) -> auto.Control:
        root = self._taifun_root

        if not self._control_exists(root):
            grid = self._existing_grid()

            if grid is None:
                raise RuntimeError(
                    "TaifunNavigation is not connected to a live grid."
                )

            root = self._find_taifun_root(grid)
            self._taifun_root = root

        return root

    def _require_grid(
            self,
    ) -> auto.Control:
        grid = self._existing_grid()

        if grid is None:
            self._refresh_grid_binding_after_action()
            grid = self._existing_grid()

        if grid is None:
            raise RuntimeError(
                "TaifunNavigation is not connected to a live "
                "CBindingBrowse."
            )

        return grid

    def _require_hint_panel(
            self,
    ) -> auto.Control:
        hint_panel = self._hint_panel

        if self._control_exists(hint_panel):
            return hint_panel

        self._refresh_hint_panel()

        hint_panel = self._hint_panel

        if not self._control_exists(hint_panel):
            raise RuntimeError(
                "TaifunNavigation is not connected to "
                "a valid CHintPanel."
            )

        return hint_panel

    @staticmethod
    def _normalize_oz(
            oz: str,
    ) -> str:
        normalized = oz.strip()

        if (
                len(normalized) < 5
                or not normalized.isdigit()
        ):
            raise ValueError(
                "Target OZ must contain at least 5 digits: "
                f"{normalized!r}."
            )

        return normalized

    @staticmethod
    def _extract_real_oz(
            text: str,
    ) -> str | None:
        match = _POSITION_PATTERN.search(
            text,
        )

        if match is None:
            return None

        oz = match.group(1)

        if (
                len(oz) >= 5
                and oz.isdigit()
        ):
            return oz

        return None

    def _control_description(
            self,
            control: auto.Control,
    ) -> str:
        return (
            "ControlType="
            f"{self._safe_control_text(control, 'ControlTypeName')!r}, "
            "ClassName="
            f"{self._safe_control_text(control, 'ClassName')!r}, "
            "AutomationId="
            f"{self._safe_control_text(control, 'AutomationId')!r}, "
            "Name="
            f"{self._safe_control_text(control, 'Name')!r}"
        )

    @staticmethod
    def _control_exists(
            control: auto.Control | None,
    ) -> bool:
        if control is None:
            return False

        try:
            return bool(
                control.Exists(0)
            )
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

        return TaifunNavigation._safe_text(
            value,
        )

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


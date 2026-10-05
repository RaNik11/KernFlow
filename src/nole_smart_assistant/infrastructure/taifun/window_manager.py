from __future__ import annotations

import logging
from dataclasses import dataclass

import uiautomation as auto


logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ControlInfo:
    name: str
    automation_id: str
    control_type: str
    class_name: str
    bounding_rectangle: str


class WindowManager:
    """
    Управляет элементами TAIFUN внутри удалённой AVD-сессии.

    Поиск выполняется только внутри окна SessionDesktop, чтобы исключить
    ложные совпадения в PyCharm, Edge, ChatGPT и других локальных окнах.
    """

    SESSION_DESKTOP_NAME = "SessionDesktop"
    SESSION_DESKTOP_CLASS_NAME = "TscShellContainerClass"

    TAIFUN_NAME = "TAIFUN openBusiness"
    TAIFUN_AUTOMATION_ID = r"C:\TAIFUN\TFO\TFW.exe"

    DEFAULT_TIMEOUT = 20
    SEARCH_INTERVAL = 0.5
    SEARCH_DEPTH = 50

    def __init__(
        self,
        timeout: int = DEFAULT_TIMEOUT,
        search_interval: float = SEARCH_INTERVAL,
    ) -> None:
        self._timeout = timeout
        self._search_interval = search_interval

        auto.SetGlobalSearchTimeout(timeout)

    def get_session_desktop(self) -> auto.Control:
        """
        Возвращает UIA-контейнер удалённой сессии SessionDesktop.
        """

        session_desktop = auto.WindowControl(
            searchDepth=1,
            Name=self.SESSION_DESKTOP_NAME,
            ClassName=self.SESSION_DESKTOP_CLASS_NAME,
        )

        exists = session_desktop.Exists(
            maxSearchSeconds=self._timeout,
            searchIntervalSeconds=self._search_interval,
        )

        if not exists:
            raise RuntimeError(
                "Окно SessionDesktop не найдено.\n\n"
                "Проверьте, что Windows App открыт и AVD-сеанс запущен."
            )

        self._print_control_info(
            session_desktop,
            title="SessionDesktop найден",
        )

        return session_desktop

    def get_taifun_control(self) -> auto.Control:
        """
        Ищет элемент TAIFUN только внутри SessionDesktop.

        Сначала выполняется поиск по AutomationId, затем по точному имени.
        """

        session_desktop = self.get_session_desktop()

        control = self._find_by_automation_id(session_desktop)

        if control is not None:
            self._print_control_info(
                control,
                title="TAIFUN найден по AutomationId",
            )
            return control

        control = self._find_by_name(session_desktop)

        if control is not None:
            self._print_control_info(
                control,
                title="TAIFUN найден по имени",
            )
            return control

        raise RuntimeError(
            "Элемент TAIFUN не найден внутри SessionDesktop.\n\n"
            "Проверьте, что:\n"
            "• удалённый рабочий стол полностью загрузился;\n"
            "• панель задач удалённой сессии видна;\n"
            "• TAIFUN openBusiness присутствует на панели задач."
        )

    def launch_taifun(self) -> None:
        """
        Активирует найденный элемент TAIFUN.

        Сначала пробует InvokePattern, затем обычный Click.
        """

        control = self.get_taifun_control()

        try:
            invoke_pattern = control.GetInvokePattern()
            invoke_pattern.Invoke()

            logger.info("TAIFUN активирован через InvokePattern.")
            print("TAIFUN активирован через InvokePattern.")
            return

        except Exception as error:
            logger.warning(
                "InvokePattern недоступен: %s",
                error,
            )

        try:
            control.Click(
                simulateMove=False,
                waitTime=1,
            )

            logger.info("TAIFUN активирован через Click.")
            print("TAIFUN активирован через Click.")
            return

        except Exception as error:
            raise RuntimeError(
                "TAIFUN найден, но активировать его не удалось."
            ) from error

    def print_session_tree(
        self,
        max_depth: int = 8,
    ) -> None:
        """
        Печатает дерево элементов внутри SessionDesktop.

        Используется только для диагностики.
        """

        session_desktop = self.get_session_desktop()

        print("\nДерево SessionDesktop:\n")

        self._print_tree(
            control=session_desktop,
            current_depth=0,
            max_depth=max_depth,
        )

    def _find_by_automation_id(
        self,
        parent: auto.Control,
    ) -> auto.Control | None:
        print(
            "Поиск TAIFUN внутри SessionDesktop по AutomationId:",
            repr(self.TAIFUN_AUTOMATION_ID),
        )

        control = auto.Control(
            searchFromControl=parent,
            searchDepth=self.SEARCH_DEPTH,
            AutomationId=self.TAIFUN_AUTOMATION_ID,
        )

        if not control.Exists(
            maxSearchSeconds=self._timeout,
            searchIntervalSeconds=self._search_interval,
        ):
            print("Внутри SessionDesktop по AutomationId элемент не найден.")
            return None

        return control

    def _find_by_name(
        self,
        parent: auto.Control,
    ) -> auto.Control | None:
        print(
            "Поиск TAIFUN внутри SessionDesktop по имени:",
            repr(self.TAIFUN_NAME),
        )

        control = auto.Control(
            searchFromControl=parent,
            searchDepth=self.SEARCH_DEPTH,
            Name=self.TAIFUN_NAME,
        )

        if not control.Exists(
            maxSearchSeconds=self._timeout,
            searchIntervalSeconds=self._search_interval,
        ):
            print("Внутри SessionDesktop по имени элемент не найден.")
            return None

        return control

    def _print_tree(
        self,
        control: auto.Control,
        current_depth: int,
        max_depth: int,
    ) -> None:
        if current_depth > max_depth:
            return

        indent = "    " * current_depth
        info = self._build_control_info(control)

        print(
            f"{indent}"
            f"{info.control_type} | "
            f"Name={info.name!r} | "
            f"AutomationId={info.automation_id!r} | "
            f"ClassName={info.class_name!r} | "
            f"Rect={info.bounding_rectangle!r}"
        )

        if current_depth == max_depth:
            return

        try:
            children = control.GetChildren()
        except Exception as error:
            print(
                f"{indent}    "
                f"Не удалось получить дочерние элементы: {error}"
            )
            return

        for child in children:
            self._print_tree(
                control=child,
                current_depth=current_depth + 1,
                max_depth=max_depth,
            )

    def _print_control_info(
        self,
        control: auto.Control,
        title: str,
    ) -> None:
        info = self._build_control_info(control)

        print("=" * 80)
        print(title)
        print(f"Name         : {info.name!r}")
        print(f"AutomationId : {info.automation_id!r}")
        print(f"ControlType  : {info.control_type!r}")
        print(f"ClassName    : {info.class_name!r}")
        print(f"BoundingRect : {info.bounding_rectangle!r}")
        print("=" * 80)

    def _build_control_info(
        self,
        control: auto.Control,
    ) -> ControlInfo:
        return ControlInfo(
            name=self._safe_property(lambda: control.Name),
            automation_id=self._safe_property(
                lambda: control.AutomationId
            ),
            control_type=self._safe_property(
                lambda: control.ControlTypeName
            ),
            class_name=self._safe_property(
                lambda: control.ClassName
            ),
            bounding_rectangle=self._safe_property(
                lambda: control.BoundingRectangle
            ),
        )

    @staticmethod
    def _safe_property(getter) -> str:
        try:
            value = getter()
        except Exception:
            return ""

        if value is None:
            return ""

        return str(value)
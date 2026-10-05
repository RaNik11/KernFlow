from __future__ import annotations

import time

import uiautomation as auto


REMOTE_DESKTOP_NAME = "Desktop 1"
REMOTE_DESKTOP_CLASS_NAME = "#32769"

TAIFUN_SHORTCUT_NAME = "taifunautomat"

MAX_PARENT_LEVELS = 20
MAX_TREE_DEPTH = 15


def safe_value(getter, default=""):
    try:
        value = getter()
    except Exception:
        return default

    return default if value is None else value


def capture_remote_desktop() -> auto.Control:
    print("Через 5 секунд наведи курсор внутрь удалённого рабочего стола.")
    print("Курсор можно оставить в любом месте внутри AVD.\n")

    for seconds in range(5, 0, -1):
        print(f"Осталось: {seconds}")
        time.sleep(1)

    current = auto.ControlFromCursor()

    if current is None:
        raise RuntimeError(
            "Не удалось получить UI Automation элемент под курсором."
        )

    for level in range(MAX_PARENT_LEVELS):
        name = safe_value(lambda: current.Name)
        class_name = safe_value(lambda: current.ClassName)
        control_type = safe_value(lambda: current.ControlTypeName)

        print(
            f"Уровень {level}: "
            f"Name={name!r}, "
            f"ControlType={control_type!r}, "
            f"ClassName={class_name!r}"
        )

        if (
            name == REMOTE_DESKTOP_NAME
            and class_name == REMOTE_DESKTOP_CLASS_NAME
            and control_type == "PaneControl"
        ):
            return current

        try:
            current = current.GetParentControl()
        except Exception as error:
            raise RuntimeError(
                "Не удалось получить родительский UIA-элемент."
            ) from error

        if current is None:
            break

    raise RuntimeError(
        "Настоящий удалённый Desktop 1 не найден."
    )


def is_visible_on_screen(
    control: auto.Control,
) -> bool:
    rect = safe_value(
        lambda: control.BoundingRectangle,
        default=None,
    )

    if rect is None:
        return False

    try:
        left = rect.left
        top = rect.top
        right = rect.right
        bottom = rect.bottom
    except Exception:
        return False

    if right <= left or bottom <= top:
        return False

    is_offscreen = safe_value(
        lambda: control.IsOffscreen,
        default=None,
    )

    if is_offscreen is False:
        return True

    # Не отбрасываем отрицательные координаты:
    # второй монитор может находиться слева от основного.
    return (
        abs(left) < 10000
        and abs(top) < 10000
        and abs(right) < 10000
        and abs(bottom) < 10000
    )

def find_taifun_shortcut(
    remote_desktop: auto.Control,
) -> auto.Control:
    print("\nВсе видимые ярлыки рабочего стола:\n")

    def get_first_child(
        control: auto.Control,
    ) -> auto.Control | None:
        try:
            return control.GetFirstChildControl()
        except Exception:
            return None

    def get_next_sibling(
        control: auto.Control,
    ) -> auto.Control | None:
        try:
            return control.GetNextSiblingControl()
        except Exception:
            return None

    desktop_items: list[auto.Control] = []

    for control, depth in auto.WalkTree(
        remote_desktop,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=True,
        maxDepth=MAX_TREE_DEPTH,
    ):
        control_type = str(
            safe_value(lambda: control.ControlTypeName)
        )

        if control_type != "ListItemControl":
            continue

        if not is_visible_on_screen(control):
            continue

        desktop_items.append(control)

        print("-" * 80)
        print(f"Depth        : {depth}")
        print(f"Name         : {safe_value(lambda: control.Name)!r}")
        print(
            f"AutomationId : "
            f"{safe_value(lambda: control.AutomationId)!r}"
        )
        print(f"ControlType  : {control_type!r}")
        print(
            f"ClassName    : "
            f"{safe_value(lambda: control.ClassName)!r}"
        )
        print(
            f"BoundingRect : "
            f"{safe_value(lambda: control.BoundingRectangle)!r}"
        )
        print(
            f"Offscreen    : "
            f"{safe_value(lambda: control.IsOffscreen)!r}"
        )

    print("\n" + "=" * 80)
    print(f"Всего найдено ярлыков: {len(desktop_items)}")
    print("=" * 80)

    raise RuntimeError(
        "Диагностика завершена. Посмотри список ярлыков выше."
    )
    def get_first_child(
        control: auto.Control,
    ) -> auto.Control | None:
        try:
            return control.GetFirstChildControl()
        except Exception:
            return None

    def get_next_sibling(
        control: auto.Control,
    ) -> auto.Control | None:
        try:
            return control.GetNextSiblingControl()
        except Exception:
            return None

    found_candidates: list[auto.Control] = []

    for control, depth in auto.WalkTree(
        remote_desktop,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=True,
        maxDepth=MAX_TREE_DEPTH,
    ):
        name = str(
            safe_value(lambda: control.Name)
        ).strip()

        if "taifun" not in name.lower():
            continue

        print("-" * 80)
        print(f"Кандидат TAIFUN на глубине {depth}")
        print(f"Name         : {name!r}")
        print(
            "ControlType  :",
            repr(
                safe_value(
                    lambda: control.ControlTypeName
                )
            ),
        )
        print(
            "ClassName    :",
            repr(
                safe_value(
                    lambda: control.ClassName
                )
            ),
        )
        print(
            "BoundingRect :",
            repr(
                safe_value(
                    lambda: control.BoundingRectangle
                )
            ),
        )
        print(
            "Offscreen    :",
            repr(
                safe_value(
                    lambda: control.IsOffscreen,
                    default=None,
                )
            ),
        )

        if name.lower() != TAIFUN_SHORTCUT_NAME.lower():
            continue

        if not is_visible_on_screen(control):
            print("Кандидат пропущен: UIA считает его невидимым.")
            continue

        found_candidates.append(control)

    if not found_candidates:
        raise RuntimeError(
            "Видимый ярлык taifunautomat не найден "
            "на удалённом рабочем столе."
        )

    shortcut = found_candidates[0]

    print("=" * 80)
    print("Ярлык taifunautomat найден")
    print(f"Name         : {shortcut.Name!r}")
    print(f"ControlType  : {shortcut.ControlTypeName!r}")
    print(f"BoundingRect : {shortcut.BoundingRectangle!r}")
    print("=" * 80)

    return shortcut


def print_supported_patterns(
    control: auto.Control,
) -> None:
    print("\nПроверяем поддерживаемые UI Automation patterns:\n")

    method_names = [
        "GetInvokePattern",
        "GetSelectionItemPattern",
        "GetLegacyIAccessiblePattern",
        "GetValuePattern",
        "GetExpandCollapsePattern",
    ]

    for method_name in method_names:
        try:
            method = getattr(control, method_name)
            pattern = method()

            print(f"{method_name}: поддерживается -> {pattern}")

        except Exception as error:
            print(f"{method_name}: недоступен -> {error}")


def launch_taifun(
    shortcut: auto.Control,
) -> None:
    print("\nПробуем запустить TAIFUN без физического двойного клика...\n")

    try:
        invoke_pattern = shortcut.GetInvokePattern()
        invoke_pattern.Invoke()

        print("TAIFUN запущен через InvokePattern.")
        return

    except Exception as error:
        print(f"InvokePattern не сработал: {error}")

    try:
        selection_pattern = shortcut.GetSelectionItemPattern()
        selection_pattern.Select()

        print("Ярлык выбран через SelectionItemPattern.")

    except Exception as error:
        print(f"SelectionItemPattern не сработал: {error}")

    try:
        shortcut.SetFocus()
        print("Фокус установлен на ярлык.")
    except Exception as error:
        print(f"Не удалось установить фокус: {error}")

    try:
        auto.SendKeys("{Enter}", waitTime=1)
        print("Нажат Enter.")
    except Exception as error:
        raise RuntimeError(
            "Не удалось отправить Enter в удалённую сессию."
        ) from error


def main() -> None:
    from pathlib import Path

    from nole_smart_assistant.application.services.gaeb_pricing_service import (
        GaebPricingService,
    )

    project_root = Path(__file__).resolve().parent

    pdf_file = (
        project_root
        / "data"
        / "input"
        / "Penka_preise.pdf"
    )

    x83_file = (
        project_root
        / "data"
        / "input"
        / "Schule_angebot.X83"
    )

    output_file = (
        project_root
        / "data"
        / "output"
        / "Schule_angebot_REEEAL.X83"
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 60)
    print("NOLE SMART ASSISTANT — GAEB PRICING")
    print("=" * 60)

    service = GaebPricingService()

    result = service.create_priced_x84(
        pdf_file=pdf_file,
        x83_file=x83_file,
        output_file=output_file,
        dp_number="220010",
        bidder_name="NOLE Service GmbH",
    )

    write_result = result.write_result

    print("\nRESULT")
    print("-" * 60)
    print("Extracted positions:", result.extracted_position_count)
    print("Unique positions   :", result.unique_position_count)
    print("Matched positions  :", result.matched_position_count)
    print("Missing positions  :", result.missing_position_count)
    print("Priced items       :", write_result.priced_item_count)
    print("Net total          :", write_result.net_total)
    print("Gross total        :", write_result.gross_total)
    print("Output file        :", write_result.output_path)
    print("-" * 60)
    print("X84 created successfully.")

def list_remote_taskbar_items(
    remote_desktop: auto.Control,
) -> None:
    print("\nИщем элементы удалённой панели задач...\n")

    def get_first_child(
        control: auto.Control,
    ) -> auto.Control | None:
        try:
            return control.GetFirstChildControl()
        except Exception:
            return None

    def get_next_sibling(
        control: auto.Control,
    ) -> auto.Control | None:
        try:
            return control.GetNextSiblingControl()
        except Exception:
            return None

    desktop_rect = safe_value(
        lambda: remote_desktop.BoundingRectangle,
        default=None,
    )

    if desktop_rect is None:
        raise RuntimeError(
            "Не удалось получить размеры удалённого рабочего стола."
        )

    desktop_bottom = desktop_rect.bottom
    taskbar_top_limit = desktop_bottom - 150

    print(f"Remote desktop rect : {desktop_rect}")
    print(f"Проверяем область Y >= {taskbar_top_limit}\n")

    found_count = 0

    interesting_types = {
        "ButtonControl",
        "ListItemControl",
        "MenuItemControl",
        "TabItemControl",
        "TextControl",
    }

    for control, depth in auto.WalkTree(
        remote_desktop,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=True,
        maxDepth=20,
    ):
        control_type = str(
            safe_value(
                lambda: control.ControlTypeName,
                default="",
            )
        )

        if control_type not in interesting_types:
            continue

        if not is_visible_on_screen(control):
            continue

        rect = safe_value(
            lambda: control.BoundingRectangle,
            default=None,
        )

        if rect is None:
            continue

        try:
            # Оставляем элементы, находящиеся около нижнего края экрана.
            if rect.bottom < taskbar_top_limit:
                continue
        except Exception:
            continue

        name = str(
            safe_value(
                lambda: control.Name,
                default="",
            )
        ).strip()

        automation_id = str(
            safe_value(
                lambda: control.AutomationId,
                default="",
            )
        ).strip()

        class_name = str(
            safe_value(
                lambda: control.ClassName,
                default="",
            )
        ).strip()

        found_count += 1

        print("-" * 80)
        print(f"Depth        : {depth}")
        print(f"Name         : {name!r}")
        print(f"ControlType  : {control_type!r}")
        print(f"AutomationId : {automation_id!r}")
        print(f"ClassName    : {class_name!r}")
        print(f"BoundingRect : {rect!r}")
        print(
            f"ProcessId    : "
            f"{safe_value(lambda: control.ProcessId, default=None)!r}"
        )

    print("\n" + "=" * 80)
    print(f"Найдено элементов панели задач: {found_count}")
    print("=" * 80)


if __name__ == "__main__":
    main()
import ctypes
import time

import uiautomation as auto

SCRIPT_VERSION = "2026-07-20-select-supplier-v1"
TEST_SUPPLIER_NAME = "pfeffer"
WAIT_AFTER_SUPPLIER_TYPING = 1.50


# -----------------------------------------------------------------------------
# Подтверждённые значения TAIFUN
# -----------------------------------------------------------------------------

MAIN_WINDOW_CLASS = "TFormMain"
APPLICATION_MENU_NAME = "Anwendungsmenü"

EINKAUF_MENU_INDEX = 4
RECHNUNGEN_MENU_INDEX = 3
RECHNUNGEN_AUTOMATION_ID = "206"


INVOICE_SEARCH_WINDOW_TEXT = "Eingangsrechnung suchen"
INVOICE_CREATE_WINDOW_TEXT = "Eingangsrechnung anlegen"
SUPPLIER_OVERVIEW_WINDOW_TEXT = "Lieferanten blättern"

WAIT_BEFORE_MOUSE_DOWN = 0.20
WAIT_BETWEEN_MOUSE_DOWN_UP = 0.08
WAIT_AFTER_WINDOW_ACTIVATION = 0.50
WAIT_AFTER_MENU_CLICK = 1.00
WAIT_AFTER_RECHNUNGEN_CLICK = 0.50
WAIT_AFTER_NAMED_CLICK = 0.25
WAIT_FOR_WINDOW = 15.0
ACTION_VERIFY_TIMEOUT = 5.0
POLL_INTERVAL = 0.20


# -----------------------------------------------------------------------------
# Безопасные UI Automation helpers
# -----------------------------------------------------------------------------


def get_first_child(control):
    return control.GetFirstChildControl()


def get_next_sibling(control):
    return control.GetNextSiblingControl()


def walk_tree(root, max_depth=8, include_top=True):
    return auto.WalkTree(
        root,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=include_top,
        maxDepth=max_depth,
    )


def safe_name(control):
    try:
        return control.Name or ""
    except Exception:
        return ""


def safe_class_name(control):
    try:
        return control.ClassName or ""
    except Exception:
        return ""


def safe_control_type(control):
    try:
        return control.ControlTypeName or ""
    except Exception:
        return ""


def safe_automation_id(control):
    try:
        return control.AutomationId or ""
    except Exception:
        return ""


def safe_rectangle(control):
    try:
        rectangle = control.BoundingRectangle
        return (
            rectangle.left,
            rectangle.top,
            rectangle.right,
            rectangle.bottom,
        )
    except Exception:
        return None


def safe_is_enabled(control):
    try:
        return bool(control.IsEnabled)
    except Exception:
        return False


def safe_is_offscreen(control):
    try:
        return bool(control.IsOffscreen)
    except Exception:
        return True


def safe_is_keyboard_focusable(control):
    try:
        return bool(control.IsKeyboardFocusable)
    except Exception:
        # Legacy Delphi controls sometimes do not expose the property reliably.
        return True


def rectangle_is_valid(rectangle):
    if rectangle is None:
        return False

    left, top, right, bottom = rectangle
    return right > left and bottom > top


def rectangle_area(rectangle):
    if not rectangle_is_valid(rectangle):
        return float("inf")

    left, top, right, bottom = rectangle
    return (right - left) * (bottom - top)


# -----------------------------------------------------------------------------
# Физический одиночный клик
# -----------------------------------------------------------------------------

def press_ctrl_a():
    user32 = ctypes.windll.user32

    VK_CONTROL = 0x11
    VK_A = 0x41
    KEYEVENTF_KEYUP = 0x0002

    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    time.sleep(0.05)

    user32.keybd_event(VK_A, 0, 0, 0)
    time.sleep(0.05)

    user32.keybd_event(VK_A, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.05)

    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

def single_left_click(x, y):
    """Переместить курсор, подождать AVD и выполнить ровно один клик."""
    user32 = ctypes.windll.user32

    user32.SetCursorPos(int(x), int(y))
    time.sleep(WAIT_BEFORE_MOUSE_DOWN)

    user32.mouse_event(
        0x0002,  # MOUSEEVENTF_LEFTDOWN
        0,
        0,
        0,
        0,
    )

    time.sleep(WAIT_BETWEEN_MOUSE_DOWN_UP)

    user32.mouse_event(
        0x0004,  # MOUSEEVENTF_LEFTUP
        0,
        0,
        0,
        0,
    )


def click_control_center(control, description, require_enabled=True):
    rectangle = safe_rectangle(control)

    if not rectangle_is_valid(rectangle):
        raise RuntimeError(
            f"У элемента '{description}' некорректный Rectangle: {rectangle}"
        )

    if require_enabled and not safe_is_enabled(control):
        raise RuntimeError(f"Элемент '{description}' найден, но отключён.")

    left, top, right, bottom = rectangle
    center_x = (left + right) // 2
    center_y = (top + bottom) // 2

    print(f"Rectangle '{description}':", rectangle)
    print("Точка одиночного клика:", (center_x, center_y))

    single_left_click(center_x, center_y)


# -----------------------------------------------------------------------------
# Главное окно и верхнее меню
# -----------------------------------------------------------------------------


def find_main_window():
    root = auto.GetRootControl()

    try:
        for control, depth in walk_tree(root, max_depth=8, include_top=True):
            try:
                if safe_class_name(control) == MAIN_WINDOW_CLASS:
                    return control
            except Exception:
                continue
    except Exception as error:
        print("Ошибка при поиске главного окна TAIFUN:")
        print(error)

    return None


def activate_main_window(main_window):
    try:
        main_window.SetActive()
        time.sleep(WAIT_AFTER_WINDOW_ACTIVATION)
        return
    except Exception:
        pass

    try:
        main_window.SetFocus()
        time.sleep(WAIT_AFTER_WINDOW_ACTIVATION)
        return
    except Exception as error:
        raise RuntimeError(
            "Не удалось активировать главное окно TAIFUN: "
            f"{error}"
        ) from error


def find_application_menu(main_window):
    try:
        for control, depth in walk_tree(
            main_window,
            max_depth=5,
            include_top=False,
        ):
            try:
                name = safe_name(control)
                control_type = safe_control_type(control)

                if (
                    name == APPLICATION_MENU_NAME
                    and control_type == "MenuBarControl"
                ):
                    return control

                if name == APPLICATION_MENU_NAME:
                    return control
            except Exception:
                continue
    except Exception as error:
        print("Ошибка при поиске Anwendungsmenü:")
        print(error)

    return None


def get_direct_children(parent_control):
    children = []

    try:
        child = parent_control.GetFirstChildControl()

        while child is not None:
            children.append(child)
            child = child.GetNextSiblingControl()
    except Exception as error:
        raise RuntimeError(
            "Не удалось получить дочерние элементы: "
            f"{error}"
        ) from error

    return children


def get_top_menu_items(application_menu):
    menu_items = []

    for child in get_direct_children(application_menu):
        try:
            if safe_control_type(child) == "MenuItemControl":
                menu_items.append(child)
        except Exception:
            continue

    return menu_items


def print_top_menu_items(menu_items):
    print()
    print("Элементы верхнего меню:")

    for index, item in enumerate(menu_items):
        print(
            f"  [{index}] "
            f"Name={safe_name(item)!r}, "
            f"Type={safe_control_type(item)!r}, "
            f"Rect={safe_rectangle(item)}"
        )

    print()


def get_einkauf_menu_item(menu_items):
    required_count = EINKAUF_MENU_INDEX + 1

    if len(menu_items) < required_count:
        raise RuntimeError(
            "В верхнем меню найдено недостаточно элементов.\n"
            f"Найдено: {len(menu_items)}\n"
            f"Необходимо минимум: {required_count}"
        )

    valid_rectangles = [
        safe_rectangle(item)
        for item in menu_items
        if rectangle_is_valid(safe_rectangle(item))
    ]

    if not valid_rectangles:
        raise RuntimeError(
            "Не удалось определить координаты строки верхнего меню."
        )

    expected_top = min(rectangle[1] for rectangle in valid_rectangles)
    expected_bottom = max(rectangle[3] for rectangle in valid_rectangles)

    einkauf_item = menu_items[EINKAUF_MENU_INDEX]
    rectangle = safe_rectangle(einkauf_item)

    if not rectangle_is_valid(rectangle):
        raise RuntimeError(
            "У пункта Einkauf некорректный Rectangle: "
            f"{rectangle}"
        )

    left, top, right, bottom = rectangle

    if top < expected_top - 3 or bottom > expected_bottom + 3:
        raise RuntimeError(
            "Выбранный элемент не совпадает со строкой верхнего меню.\n"
            f"Rectangle Einkauf: {rectangle}\n"
            f"Диапазон строки меню: y={expected_top}-{expected_bottom}"
        )

    return einkauf_item


def get_top_menu_row_bottom(menu_items):
    bottoms = []

    for item in menu_items:
        rectangle = safe_rectangle(item)

        if rectangle_is_valid(rectangle):
            bottoms.append(rectangle[3])

    if not bottoms:
        raise RuntimeError(
            "Не удалось определить нижнюю границу строки верхнего меню."
        )

    return max(bottoms)


def click_einkauf_menu(einkauf_item):
    print("Открываю меню Einkauf...")

    if not safe_is_enabled(einkauf_item):
        print(
            "ПРЕДУПРЕЖДЕНИЕ: UI Automation сообщает, "
            "что Einkauf отключён."
        )
        print(
            "Для legacy-меню TAIFUN свойство IsEnabled ненадёжно. "
            "Продолжаю по подтверждённому индексу и Rectangle."
        )

    click_control_center(
        einkauf_item,
        "Einkauf",
        require_enabled=False,
    )
    time.sleep(WAIT_AFTER_MENU_CLICK)
    print("По Einkauf выполнен один физический клик.")


# -----------------------------------------------------------------------------
# Выпадающее меню Einkauf → Rechnungen
# -----------------------------------------------------------------------------


def collect_visible_popup_menu_items_once(top_menu_row_bottom):
    root = auto.GetRootControl()
    menu_items = []

    try:
        for control, depth in walk_tree(root, max_depth=12, include_top=True):
            try:
                if safe_control_type(control) != "MenuItemControl":
                    continue

                rectangle = safe_rectangle(control)

                if not rectangle_is_valid(rectangle):
                    continue

                left, top, right, bottom = rectangle

                # Исключаем строку верхнего меню независимо от
                # положения окна TAIFUN на экране или втором мониторе.
                if bottom <= top_menu_row_bottom + 2:
                    continue

                if safe_is_offscreen(control):
                    continue

                menu_items.append(control)
            except Exception:
                continue
    except Exception as error:
        print(
            "UI Automation Tree изменился во время "
            "чтения выпадающего меню:"
        )
        print(error)

    return menu_items


def sort_menu_items_by_position(menu_items):
    def sort_key(control):
        rectangle = safe_rectangle(control)

        if rectangle is None:
            return 999999, 999999

        left, top, right, bottom = rectangle
        return top, left

    return sorted(menu_items, key=sort_key)


def remove_duplicate_menu_items(menu_items):
    unique_items = []
    used_keys = set()

    for control in menu_items:
        key = (
            safe_name(control),
            safe_class_name(control),
            safe_control_type(control),
            safe_automation_id(control),
            safe_rectangle(control),
        )

        if key in used_keys:
            continue

        used_keys.add(key)
        unique_items.append(control)

    return unique_items


def wait_for_popup_menu_items(top_menu_row_bottom, timeout=5.0):
    print("Жду появления пунктов меню Einkauf...")
    deadline = time.time() + timeout
    attempt = 0

    while time.time() < deadline:
        attempt += 1

        menu_items = collect_visible_popup_menu_items_once(top_menu_row_bottom)
        menu_items = remove_duplicate_menu_items(menu_items)
        menu_items = sort_menu_items_by_position(menu_items)

        if menu_items:
            print(f"Пункты меню появились. Найдено: {len(menu_items)}")
            return menu_items

        print(f"Пункты пока не найдены... попытка {attempt}")
        time.sleep(POLL_INTERVAL)

    return []


def print_popup_menu_items(menu_items):
    print()
    print("=" * 70)
    print("Элементы выпадающего меню после открытия Einkauf:")
    print("=" * 70)

    if not menu_items:
        print("Выпадающие MenuItemControl не найдены.")
        print()
        return

    for index, control in enumerate(menu_items):
        print(
            f"[{index}] "
            f"Name={safe_name(control)!r}, "
            f"ClassName={safe_class_name(control)!r}, "
            f"Type={safe_control_type(control)!r}, "
            f"AutomationId={safe_automation_id(control)!r}, "
            f"Enabled={safe_is_enabled(control)}, "
            f"Rect={safe_rectangle(control)}"
        )

    print()


def find_rechnungen_menu_item(menu_items):
    if len(menu_items) <= RECHNUNGEN_MENU_INDEX:
        print(
            "В меню Einkauf недостаточно элементов.\n"
            f"Найдено: {len(menu_items)}\n"
            f"Ожидался элемент с индексом: {RECHNUNGEN_MENU_INDEX}"
        )
        return None

    indexed_candidate = menu_items[RECHNUNGEN_MENU_INDEX]
    indexed_automation_id = safe_automation_id(indexed_candidate).strip()

    if indexed_automation_id != RECHNUNGEN_AUTOMATION_ID:
        print("Защита остановила выбор Rechnungen.")
        print(
            "У элемента с индексом "
            f"{RECHNUNGEN_MENU_INDEX} другой AutomationId."
        )
        print("Ожидалось:", repr(RECHNUNGEN_AUTOMATION_ID))
        print("Получено :", repr(indexed_automation_id))
        return None

    automation_id_candidates = [
        control
        for control in menu_items
        if safe_automation_id(control).strip() == RECHNUNGEN_AUTOMATION_ID
    ]

    if len(automation_id_candidates) != 1:
        print("Защита остановила выбор Rechnungen.")
        print(
            "Количество элементов с AutomationId "
            f"{RECHNUNGEN_AUTOMATION_ID!r}: "
            f"{len(automation_id_candidates)}"
        )
        return None

    automation_id_candidate = automation_id_candidates[0]

    if automation_id_candidate != indexed_candidate:
        print("Защита остановила выбор Rechnungen.")
        print(
            "Элемент по индексу и элемент по "
            "AutomationId не совпадают."
        )
        return None

    rectangle = safe_rectangle(indexed_candidate)

    if not rectangle_is_valid(rectangle):
        print(
            "У подтверждённого пункта Rechnungen "
            "некорректный Rectangle:"
        )
        print(rectangle)
        return None

    print()
    print("Пункт Rechnungen подтверждён:")
    print("Индекс       :", RECHNUNGEN_MENU_INDEX)
    print("AutomationId :", repr(indexed_automation_id))
    print("Rectangle    :", rectangle)

    return indexed_candidate


def click_rechnungen_menu_item(rechnungen_item):
    automation_id = safe_automation_id(rechnungen_item).strip()
    rectangle = safe_rectangle(rechnungen_item)

    if automation_id != RECHNUNGEN_AUTOMATION_ID:
        raise RuntimeError(
            "Защита остановила нажатие Rechnungen.\n"
            "AutomationId не совпадает.\n"
            f"Ожидалось: {RECHNUNGEN_AUTOMATION_ID!r}\n"
            f"Получено: {automation_id!r}"
        )

    if not rectangle_is_valid(rectangle):
        raise RuntimeError(
            "У пункта Rechnungen некорректный "
            f"Rectangle: {rectangle}"
        )

    if not safe_is_enabled(rechnungen_item):
        raise RuntimeError(
            "Пункт Rechnungen найден, но он отключён."
        )

    print()
    print("Нажимаю подтверждённый пункт Rechnungen.")
    print("AutomationId:", repr(automation_id))
    print("Rectangle   :", rectangle)

    # Этот Click уже подтверждён рабочим логом. Не меняем его.
    try:
        rechnungen_item.Click()
    except Exception as error:
        raise RuntimeError(
            "Не удалось нажать пункт Rechnungen: "
            f"{error}"
        ) from error

    time.sleep(WAIT_AFTER_RECHNUNGEN_CLICK)
    print("Пункт Rechnungen нажат через Click.")


# -----------------------------------------------------------------------------
# Поиск окон TAIFUN
# -----------------------------------------------------------------------------


def find_taifun_window(title_fragment):
    root = auto.GetRootControl()

    try:
        for control, depth in walk_tree(root, max_depth=10, include_top=True):
            try:
                name = safe_name(control)

                if title_fragment not in name:
                    continue

                rectangle = safe_rectangle(control)

                if not rectangle_is_valid(rectangle):
                    continue

                if safe_is_offscreen(control):
                    continue

                # Ищем именно окно/форму, а не дочерний текстовый элемент.
                control_type = safe_control_type(control)
                class_name = safe_class_name(control)

                if (
                    control_type == "WindowControl"
                    or class_name.startswith("TForm")
                ):
                    return control
            except Exception:
                continue
    except Exception:
        return None

    return None


def wait_for_taifun_window(
    title_fragment,
    timeout=WAIT_FOR_WINDOW,
    announce=True,
):
    if announce:
        print()
        print(f"Жду окно, содержащее '{title_fragment}'...")

    deadline = time.time() + timeout

    while time.time() < deadline:
        window = find_taifun_window(title_fragment)

        if window is not None:
            print("Окно найдено.")
            print("Name      :", safe_name(window))
            print("ClassName :", safe_class_name(window))
            print("Type      :", safe_control_type(window))
            print("Rectangle :", safe_rectangle(window))
            return window

        time.sleep(POLL_INTERVAL)

    return None


# -----------------------------------------------------------------------------
# Кнопки Neu → Suchen → Übersicht
# -----------------------------------------------------------------------------


def collect_named_action_candidates(
    parent_control,
    expected_name,
    max_depth=12,
):
    candidates = []

    try:
        for control, depth in walk_tree(
            parent_control,
            max_depth=max_depth,
            include_top=False,
        ):
            try:
                if safe_name(control).strip() != expected_name:
                    continue

                rectangle = safe_rectangle(control)

                if not rectangle_is_valid(rectangle):
                    continue

                if safe_is_offscreen(control):
                    continue

                if not safe_is_enabled(control):
                    continue

                candidates.append(control)
            except Exception:
                continue
    except Exception as error:
        raise RuntimeError(
            f"Ошибка при поиске элемента '{expected_name}': {error}"
        ) from error

    return candidates


def print_action_candidates(candidates, expected_name):
    print()
    print(f"Диагностика элементов с Name={expected_name!r}:")

    if not candidates:
        print("  Совпадений не найдено.")
        return

    for index, control in enumerate(candidates):
        print(
            f"  [{index}] "
            f"Type={safe_control_type(control)!r}, "
            f"ClassName={safe_class_name(control)!r}, "
            f"AutomationId={safe_automation_id(control)!r}, "
            f"Enabled={safe_is_enabled(control)}, "
            f"Focusable={safe_is_keyboard_focusable(control)}, "
            f"Offscreen={safe_is_offscreen(control)}, "
            f"Rect={safe_rectangle(control)}"
        )


def find_confirmed_action_control(parent_control, expected_name):
    candidates = collect_named_action_candidates(
        parent_control,
        expected_name,
    )

    # По Inspect подтверждено: Neu, Suchen и Übersicht являются
    # областями PaneControl класса CToolButton.
    exact_candidates = [
        control
        for control in candidates
        if safe_control_type(control) == "PaneControl"
        and safe_class_name(control) == "CToolButton"
        and safe_is_keyboard_focusable(control)
    ]

    if len(exact_candidates) != 1:
        print_action_candidates(candidates, expected_name)
        raise RuntimeError(
            f"Защита остановила действие '{expected_name}'.\n"
            "Ожидался ровно один активный элемент "
            "PaneControl / CToolButton / Focusable.\n"
            f"Найдено точных совпадений: {len(exact_candidates)}"
        )

    control = exact_candidates[0]
    rectangle = safe_rectangle(control)

    if not rectangle_is_valid(rectangle):
        raise RuntimeError(
            f"У подтверждённого элемента '{expected_name}' "
            f"некорректный Rectangle: {rectangle}"
        )

    print()
    print(f"Элемент '{expected_name}' подтверждён:")
    print("Name        :", safe_name(control))
    print("Type        :", safe_control_type(control))
    print("ClassName   :", safe_class_name(control))
    print("AutomationId:", repr(safe_automation_id(control)))
    print("Focusable   :", safe_is_keyboard_focusable(control))
    print("Rectangle   :", rectangle)

    return control


def perform_uia_click(control, description):
    print(f"Попытка UI Automation Click для '{description}'...")
    control.Click()


def perform_legacy_default_action(control, description):
    print(f"Попытка LegacyIAccessible DoDefaultAction для '{description}'...")
    pattern = control.GetLegacyIAccessiblePattern()
    pattern.DoDefaultAction()


def perform_physical_click(control, description):
    print(f"Попытка физического одиночного клика для '{description}'...")
    click_control_center(control, description)


def click_action_and_verify(
    parent_control,
    action_name,
    expected_window_text,
    method_order,
):
    control = find_confirmed_action_control(
        parent_control,
        action_name,
    )

    # Если целевое окно уже открыто, повторно ничего не нажимаем.
    already_open = find_taifun_window(expected_window_text)
    if already_open is not None:
        print(
            f"Целевое окно '{expected_window_text}' уже открыто. "
            f"'{action_name}' повторно не нажимается."
        )
        return already_open

    methods = {
        "uia": perform_uia_click,
        "legacy": perform_legacy_default_action,
        "physical": perform_physical_click,
    }
    errors = []

    for method_name in method_order:
        method = methods[method_name]

        try:
            method(control, action_name)
        except Exception as error:
            errors.append(f"{method_name}: {error}")
            print(f"Метод {method_name!r} завершился ошибкой: {error}")
            continue

        target_window = wait_for_taifun_window(
            expected_window_text,
            timeout=ACTION_VERIFY_TIMEOUT,
            announce=False,
        )

        if target_window is not None:
            print(
                f"Действие '{action_name}' подтверждено: "
                f"открылось окно '{safe_name(target_window)}'."
            )
            return target_window

        print(
            f"После метода {method_name!r} окно "
            f"'{expected_window_text}' не появилось за "
            f"{ACTION_VERIFY_TIMEOUT:.1f} сек."
        )

        # Перед следующей попыткой заново подтверждаем, что кнопка
        # всё ещё существует в исходном окне и не изменилась.
        control = find_confirmed_action_control(
            parent_control,
            action_name,
        )

    detail = "\n".join(errors) if errors else "Ошибок вызова не было."
    raise RuntimeError(
        f"Действие '{action_name}' не подтверждено.\n"
        f"Окно '{expected_window_text}' не открылось после всех "
        f"безопасных методов.\n{detail}"
    )


# -----------------------------------------------------------------------------
# Последовательность сценария
# -----------------------------------------------------------------------------


def require_window(title_fragment, previous_action):
    window = wait_for_taifun_window(title_fragment)

    if window is None:
        raise RuntimeError(
            f"После действия '{previous_action}' окно, содержащее "
            f"'{title_fragment}', не появилось за {WAIT_FOR_WINDOW} секунд."
        )

    return window

def focus_supplier_quick_search(supplier_window):
    """
    Физически ставит фокус в строку быстрого поиска
    в нижней части окна 'Lieferanten blättern'.
    """
    rectangle = safe_rectangle(supplier_window)

    if not rectangle_is_valid(rectangle):
        raise RuntimeError(
            "У окна 'Lieferanten blättern' "
            f"некорректный Rectangle: {rectangle}"
        )

    left, top, right, bottom = rectangle

    # Строка быстрого поиска находится над нижней панелью кнопок.
    search_x = (left + right) // 2
    search_y = bottom - 84

    print(
        "Кликаю в строку быстрого поиска:",
        (search_x, search_y),
    )

    single_left_click(search_x, search_y)
    time.sleep(0.40)

def main():
    print("=" * 70)
    print("NOLE Smart Assistant")
    print("Версия скрипта:", SCRIPT_VERSION)
    print("Einkauf → Rechnungen → Neu → Suchen → Übersicht → поставщик → Enter")
    print("=" * 70)

    main_window = find_main_window()

    if main_window is None:
        print("Главное окно TFormMain не найдено.")
        print("Сначала войди в TAIFUN.")
        raise SystemExit(1)

    print("Главное окно TAIFUN найдено.")
    print("Name:", safe_name(main_window))

    activate_main_window(main_window)

    application_menu = find_application_menu(main_window)

    if application_menu is None:
        print("Панель Anwendungsmenü не найдена.")
        raise SystemExit(1)

    print("Anwendungsmenü найдено.")
    print("Rectangle:", safe_rectangle(application_menu))

    top_menu_items = get_top_menu_items(application_menu)
    print_top_menu_items(top_menu_items)

    einkauf_item = get_einkauf_menu_item(top_menu_items)

    print(
        "Пункт Einkauf определён как "
        f"элемент с индексом {EINKAUF_MENU_INDEX}."
    )

    top_menu_row_bottom = get_top_menu_row_bottom(top_menu_items)
    print(
        "Нижняя граница строки верхнего меню:",
        top_menu_row_bottom,
    )

    click_einkauf_menu(einkauf_item)

    popup_menu_items = wait_for_popup_menu_items(
        top_menu_row_bottom
    )
    print_popup_menu_items(popup_menu_items)

    rechnungen_item = find_rechnungen_menu_item(popup_menu_items)

    if rechnungen_item is None:
        print("=" * 70)
        print("Пункт Rechnungen не был безопасно подтверждён.")
        print("Ничего в выпадающем меню больше не нажималось.")
        print("=" * 70)
        raise SystemExit(1)

    click_rechnungen_menu_item(rechnungen_item)

    invoice_search_window = require_window(
        INVOICE_SEARCH_WINDOW_TEXT,
        "Rechnungen",
    )

    print()
    print("=" * 70)
    print("ШАГ 1: Neu")
    print("=" * 70)

    invoice_create_window = click_action_and_verify(
        invoice_search_window,
        "Neu",
        INVOICE_CREATE_WINDOW_TEXT,
        method_order=("physical", "uia", "legacy"),
    )

    print()
    print("=" * 70)
    print("ШАГ 2: Suchen")
    print("=" * 70)

    # В TAIFUN кнопка Suchen сразу открывает окно
    # "001- Lieferanten blättern". Отдельного окна
    # "Lieferanten suchen" в этом маршруте нет.
    supplier_overview_window = click_action_and_verify(
        invoice_create_window,
        "Suchen",
        SUPPLIER_OVERVIEW_WINDOW_TEXT,
        method_order=("physical", "uia", "legacy"),
    )

    print()
    print("=" * 70)
    print("ШАГ 3: Übersicht")
    print("=" * 70)

    # Übersicht переключает представление внутри уже открытого окна
    # "Lieferanten blättern", поэтому нового окна ждать нельзя.
    overview_control = find_confirmed_action_control(
        supplier_overview_window,
        "Übersicht",
    )
    perform_physical_click(overview_control, "Übersicht")
    time.sleep(1.0)

    # Минимальная безопасная проверка текущего шага: исходное окно
    # по-прежнему существует и доступно после переключения режима.
    supplier_overview_window = find_taifun_window(
        SUPPLIER_OVERVIEW_WINDOW_TEXT
    )
    if supplier_overview_window is None:
        raise RuntimeError(
            "После нажатия 'Übersicht' окно "
            "'Lieferanten blättern' больше не найдено."
        )

    print(
        "Кнопка 'Übersicht' нажата. "
        "Окно 'Lieferanten blättern' осталось открытым."
    )

    print()
    print("=" * 70)
    print("ШАГ 4: Ввод поставщика и подтверждение Enter")
    print("=" * 70)
    print("Тестовый поставщик:", repr(TEST_SUPPLIER_NAME))

    if not TEST_SUPPLIER_NAME.strip():
        raise RuntimeError("TEST_SUPPLIER_NAME не должен быть пустым.")

    try:
        supplier_overview_window.SetActive()
    except Exception:
        try:
            supplier_overview_window.SetFocus()
        except Exception:
            pass

    time.sleep(0.30)

    # Обязательно ставим фокус непосредственно
    # в строку быстрого поиска.
    focus_supplier_quick_search(
        supplier_overview_window
    )

    # Удаляем текст, который мог остаться от прошлого поиска.
    print("Очищаю строку быстрого поиска...")
    press_ctrl_a()
    time.sleep(0.15)
    auto.SendKeys("{BACKSPACE}")
    time.sleep(0.20)

    print("Печатаю название поставщика...")
    auto.SendKeys(
        TEST_SUPPLIER_NAME,
        interval=0.08,
    )

    time.sleep(WAIT_AFTER_SUPPLIER_TYPING)

    print(
        "Нажимаю Enter для выбора первой строки..."
    )
    auto.SendKeys("{ENTER}")

    deadline = time.time() + ACTION_VERIFY_TIMEOUT
    selected = False

    while time.time() < deadline:
        supplier_window = find_taifun_window(
            SUPPLIER_OVERVIEW_WINDOW_TEXT
        )
        create_window = find_taifun_window(
            INVOICE_CREATE_WINDOW_TEXT
        )

        if supplier_window is None and create_window is not None:
            invoice_create_window = create_window
            selected = True
            break

        time.sleep(POLL_INTERVAL)

    if not selected:
        raise RuntimeError(
            "Выбор поставщика не подтверждён. После Enter окно "
            "'Lieferanten blättern' не закрылось или окно "
            "'Eingangsrechnung anlegen' не найдено."
        )

    print()
    print("=" * 70)
    print("УСПЕХ.")
    print("Поставщик выбран через быстрый поиск и Enter.")
    print("=" * 70)
    print("Поставщик :", TEST_SUPPLIER_NAME)
    print("Окно      :", safe_name(invoice_create_window))
    print("ClassName :", safe_class_name(invoice_create_window))
    print("Rectangle :", safe_rectangle(invoice_create_window))
    print()
    print("Speichern не нажимался. Сценарий завершён безопасно.")
    print("=" * 70)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nСценарий остановлен пользователем.")
        raise SystemExit(130)
    except Exception as error:
        print()
        print("=" * 70)
        print("ОШИБКА.")
        print(error)
        print("=" * 70)
        raise SystemExit(1)
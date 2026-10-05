import ctypes
import time

import uiautomation as auto
import re
import unicodedata

SCRIPT_VERSION = "2026-07-20-select-supplier-v4"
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
SUPPLIER_EDIT_WINDOW_TEXT = "Lieferanten ändern"

# Подтверждено через Accessibility Insights:
# строка быстрого поиска поставщика является PaneControl класса CHintPanel.
SUPPLIER_QUICK_SEARCH_CLASS = "CHintPanel"
SUPPLIER_QUICK_SEARCH_CONTROL_TYPE = "PaneControl"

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

KEYEVENTF_KEYUP = 0x0002
VK_BACK = 0x08
VK_RETURN = 0x0D


def press_virtual_key(virtual_key, hold_time=0.05):
    """Нажать и отпустить одну служебную клавишу через Windows API."""
    user32 = ctypes.windll.user32

    user32.keybd_event(int(virtual_key), 0, 0, 0)
    time.sleep(hold_time)
    user32.keybd_event(int(virtual_key), 0, KEYEVENTF_KEYUP, 0)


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


def collect_visible_popup_menu_items_once(
    top_menu_row_bottom,
    einkauf_rectangle,
):
    root = auto.GetRootControl()
    menu_items = []

    if not rectangle_is_valid(einkauf_rectangle):
        raise RuntimeError(
            "Не удалось определить Rectangle пункта Einkauf."
        )

    einkauf_left, _, einkauf_right, _ = einkauf_rectangle

    # Выпадающее меню TAIFUN начинается около левой границы Einkauf
    # и имеет ширину примерно 230 px. Допуски оставлены намеренно.
    expected_left_min = einkauf_left - 20
    expected_left_max = einkauf_right + 40
    expected_top_min = top_menu_row_bottom + 1
    expected_top_max = top_menu_row_bottom + 350

    try:
        for control, depth in walk_tree(root, max_depth=12, include_top=True):
            try:
                if safe_control_type(control) != "MenuItemControl":
                    continue

                rectangle = safe_rectangle(control)

                if not rectangle_is_valid(rectangle):
                    continue

                left, top, right, bottom = rectangle

                # Оставляем только пункты выпадающего меню Einkauf.
                # Это исключает Systemmenü, PyCharm и другие MenuItemControl
                # из общего UI Automation Tree Windows.
                if not (expected_left_min <= left <= expected_left_max):
                    continue

                if not (expected_top_min <= top <= expected_top_max):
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


def wait_for_popup_menu_items(
    top_menu_row_bottom,
    einkauf_rectangle,
    timeout=5.0,
):
    print("Жду появления пунктов меню Einkauf...")
    deadline = time.time() + timeout
    attempt = 0

    while time.time() < deadline:
        attempt += 1

        menu_items = collect_visible_popup_menu_items_once(
            top_menu_row_bottom,
            einkauf_rectangle,
        )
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

def collect_supplier_quick_search_candidates(supplier_window):
    """
    Найти видимые CHintPanel-контролы в нижней части окна поставщиков.

    По Accessibility Insights подтверждено, что строка быстрого поиска
    представлена как PaneControl класса CHintPanel. AutomationId не
    используется, потому что он меняется между запусками TAIFUN.
    """
    window_rectangle = safe_rectangle(supplier_window)

    if not rectangle_is_valid(window_rectangle):
        raise RuntimeError(
            "У окна 'Lieferanten blättern' "
            f"некорректный Rectangle: {window_rectangle}"
        )

    window_left, window_top, window_right, window_bottom = window_rectangle
    window_width = window_right - window_left
    candidates = []

    try:
        for control, depth in walk_tree(
            supplier_window,
            max_depth=12,
            include_top=False,
        ):
            try:
                if safe_class_name(control) != SUPPLIER_QUICK_SEARCH_CLASS:
                    continue

                if safe_control_type(control) != SUPPLIER_QUICK_SEARCH_CONTROL_TYPE:
                    continue

                rectangle = safe_rectangle(control)

                if not rectangle_is_valid(rectangle):
                    continue

                if safe_is_offscreen(control):
                    continue

                left, top, right, bottom = rectangle
                width = right - left
                height = bottom - top

                # Подтверждённая строка поиска находится внутри окна,
                # в его нижней части, имеет небольшую высоту и большую ширину.
                is_inside_window = (
                    left >= window_left - 2
                    and right <= window_right + 2
                    and top >= window_top - 2
                    and bottom <= window_bottom + 2
                )
                is_near_bottom = bottom >= window_bottom - 120
                has_expected_height = 10 <= height <= 60
                has_expected_width = width >= window_width * 0.50

                if not (
                    is_inside_window
                    and is_near_bottom
                    and has_expected_height
                    and has_expected_width
                ):
                    continue

                candidates.append(control)

            except Exception:
                continue

    except Exception as error:
        raise RuntimeError(
            "Ошибка при поиске строки быстрого поиска поставщика: "
            f"{error}"
        ) from error

    return candidates


def print_supplier_quick_search_candidates(candidates):
    print()
    print("Диагностика кандидатов строки быстрого поиска:")

    if not candidates:
        print("  Совпадений не найдено.")
        return

    for index, control in enumerate(candidates):
        print(
            f"  [{index}] "
            f"Name={safe_name(control)!r}, "
            f"Type={safe_control_type(control)!r}, "
            f"ClassName={safe_class_name(control)!r}, "
            f"AutomationId={safe_automation_id(control)!r}, "
            f"Enabled={safe_is_enabled(control)}, "
            f"Focusable={safe_is_keyboard_focusable(control)}, "
            f"Rect={safe_rectangle(control)}"
        )


def find_supplier_quick_search_control(supplier_window, announce=True):
    candidates = collect_supplier_quick_search_candidates(supplier_window)

    if len(candidates) != 1:
        print_supplier_quick_search_candidates(candidates)
        raise RuntimeError(
            "Защита остановила ввод поставщика.\n"
            "Ожидался ровно один видимый PaneControl класса CHintPanel "
            "в нижней части окна 'Lieferanten blättern'.\n"
            f"Найдено точных совпадений: {len(candidates)}"
        )

    control = candidates[0]

    if announce:
        print()
        print("Строка быстрого поиска подтверждена:")
        print("Name        :", repr(safe_name(control)))
        print("Type        :", safe_control_type(control))
        print("ClassName   :", safe_class_name(control))
        print("AutomationId:", repr(safe_automation_id(control)))
        print("Rectangle   :", safe_rectangle(control))

    return control


def focus_supplier_quick_search(supplier_window):
    """Физически поставить фокус в подтверждённую строку быстрого поиска."""
    control = find_supplier_quick_search_control(
        supplier_window,
        announce=True,
    )

    click_control_center(
        control,
        "строка быстрого поиска поставщика",
        require_enabled=False,
    )
    time.sleep(0.40)

    # После физического клика перечитываем контрол: TAIFUN может
    # перестроить UI Automation Tree.
    return find_supplier_quick_search_control(
        supplier_window,
        announce=False,
    )


def wait_for_supplier_quick_search_text(
    supplier_window,
    expected_text,
    timeout=3.0,
):
    """Убедиться, что TAIFUN действительно принял введённый текст."""
    expected_normalized = expected_text.strip().casefold()
    deadline = time.time() + timeout
    last_actual_text = ""

    while time.time() < deadline:
        control = find_supplier_quick_search_control(
            supplier_window,
            announce=False,
        )
        actual_text = safe_name(control).strip()
        last_actual_text = actual_text

        if actual_text.casefold() == expected_normalized:
            return control, actual_text

        time.sleep(POLL_INTERVAL)

    raise RuntimeError(
        "TAIFUN не подтвердил ввод текста в строку быстрого поиска.\n"
        f"Ожидалось: {expected_text!r}\n"
        f"Получено : {last_actual_text!r}\n"
        "Enter не нажимался, чтобы случайно не выбрать неверного поставщика."
    )


def clear_supplier_quick_search(supplier_window):
    """
    Очистить уже существующий текст последовательными Backspace.

    Ctrl+A здесь намеренно не используется: это legacy-контрол TAIFUN,
    а не обычное поле Edit. В новом окне строка обычно уже пустая.
    """
    control = find_supplier_quick_search_control(
        supplier_window,
        announce=False,
    )
    current_text = safe_name(control).strip()

    if not current_text:
        print("Строка быстрого поиска уже пустая.")
        return control

    print("В строке быстрого поиска найден старый текст:", repr(current_text))
    print("Очищаю его клавишей Backspace...")

    # После каждого Backspace заново читаем контрол и прекращаем
    # сразу после подтверждённого очищения.
    max_attempts = max(len(current_text) + 5, 10)

    for _ in range(max_attempts):
        control = find_supplier_quick_search_control(
            supplier_window,
            announce=False,
        )
        current_text = safe_name(control).strip()

        if not current_text:
            print("Строка быстрого поиска очищена.")
            return control

        press_virtual_key(VK_BACK)
        time.sleep(0.08)

    control = find_supplier_quick_search_control(
        supplier_window,
        announce=False,
    )
    remaining_text = safe_name(control).strip()

    raise RuntimeError(
        "Не удалось безопасно очистить строку быстрого поиска.\n"
        f"Остался текст: {remaining_text!r}\n"
        "Ввод нового поставщика и Enter не выполнялись."
    )


def type_supplier_search_text(supplier_window, supplier_name):
    """Ввести только обычный текст и подтвердить его по Name CHintPanel."""
    search_text = supplier_name.strip()

    if not search_text:
        raise RuntimeError("Имя поставщика не должно быть пустым.")

    print("Печатаю название поставщика...")

    # Отправляем символы по одному. Так auto.SendKeys получает только
    # обычные символы и не пытается разбирать строки вида {BACKSPACE}.
    for character in search_text:
        auto.SendKeys(character)
        time.sleep(0.01)

    control, actual_text = wait_for_supplier_quick_search_text(
        supplier_window,
        search_text,
    )

    print("Ввод поставщика подтверждён строкой быстрого поиска:")
    print("Ожидалось:", repr(search_text))
    print("Получено :", repr(actual_text))

    return control



def safe_has_keyboard_focus(control):
    try:
        return bool(control.HasKeyboardFocus)
    except Exception:
        return False


def print_current_focused_control():
    """Диагностика: показать, куда TAIFUN поставил клавиатурный фокус."""
    print()
    print("Текущий клавиатурный фокус после Übersicht:")

    try:
        control = auto.GetFocusedControl()
    except Exception as error:
        print("  Не удалось прочитать focused control:", error)
        return None

    print("  Name        :", repr(safe_name(control)))
    print("  Type        :", safe_control_type(control))
    print("  ClassName   :", safe_class_name(control))
    print("  AutomationId:", repr(safe_automation_id(control)))
    print("  Rectangle   :", safe_rectangle(control))
    return control

def normalize_supplier_search_text(value):
    text = str(value or "").strip().casefold()

    text = (
        text
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )

    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        character
        for character in text
        if not unicodedata.combining(character)
    )

    return re.sub(r"[^a-z0-9]", "", text)


def collect_global_supplier_search_text_candidates(expected_text):
    """
    Найти CHintPanel с введённым текстом во всём UI Automation Tree.

    Сравнение выполняется в нормализованном виде, потому что TAIFUN может:
    - переводить текст в верхний регистр;
    - отображать ü как UE;
    - добавлять служебные пробелы или символы.
    """
    expected_normalized = normalize_supplier_search_text(
        expected_text,
    )

    root = auto.GetRootControl()
    candidates = []
    used_keys = set()

    try:
        for control, depth in walk_tree(
            root,
            max_depth=18,
            include_top=True,
        ):
            try:
                if (
                    safe_class_name(control)
                    != SUPPLIER_QUICK_SEARCH_CLASS
                ):
                    continue

                if (
                    safe_control_type(control)
                    != SUPPLIER_QUICK_SEARCH_CONTROL_TYPE
                ):
                    continue

                actual_text = safe_name(control).strip()
                actual_normalized = normalize_supplier_search_text(
                    actual_text,
                )

                if not actual_normalized:
                    continue

                if actual_normalized != expected_normalized:
                    continue

                rectangle = safe_rectangle(control)

                if not rectangle_is_valid(rectangle):
                    continue

                key = (
                    actual_normalized,
                    safe_class_name(control),
                    safe_control_type(control),
                    rectangle,
                )

                if key in used_keys:
                    continue

                used_keys.add(key)
                candidates.append(control)

            except Exception:
                continue

    except Exception as error:
        raise RuntimeError(
            "Ошибка при глобальном поиске CHintPanel "
            f"с введённым текстом: {error}"
        ) from error

    return candidates


def wait_for_global_supplier_search_text(expected_text, timeout=3.0):
    """Подтвердить, что TAIFUN реально показал введенный текст в CHintPanel."""
    deadline = time.time() + timeout
    last_candidates = []

    while time.time() < deadline:
        last_candidates = collect_global_supplier_search_text_candidates(
            expected_text
        )

        if len(last_candidates) == 1:
            control = last_candidates[0]
            print()
            print("Ввод подтвержден глобально найденным CHintPanel:")
            print("  Name        :", repr(safe_name(control)))
            print("  Type        :", safe_control_type(control))
            print("  ClassName   :", safe_class_name(control))
            print("  AutomationId:", repr(safe_automation_id(control)))
            print("  HasFocus    :", safe_has_keyboard_focus(control))
            print("  Rectangle   :", safe_rectangle(control))
            return control

        time.sleep(POLL_INTERVAL)

    print()
    print("Диагностика глобального поиска CHintPanel:")
    print("  Ожидался Name:", repr(expected_text))
    print("  Найдено точных совпадений:", len(last_candidates))

    raise RuntimeError(
        "TAIFUN не подтвердил ввод текста в строку быстрого поиска.\n"
        f"Ожидалось: {expected_text!r}\n"
        "Enter не нажимался, поэтому неверный поставщик не выбран."
    )


def type_supplier_text_using_overview_focus(supplier_name):
    """
    Ввести поставщика в фокус, который TAIFUN сам устанавливает после Übersicht.

    После Übersicht нельзя повторно вызывать SetActive/SetFocus и нельзя
    кликать по приблизительным координатам: это может убрать фокус со строки.
    """
    search_text = supplier_name.strip()

    if not search_text:
        raise RuntimeError("Имя поставщика не должно быть пустым.")

    print("Печатаю название поставщика в автоматический фокус Übersicht...")

    for character in search_text:
        auto.SendKeys(character)
        time.sleep(0.08)

    return wait_for_global_supplier_search_text(search_text)


def select_supplier(supplier_name: str):
    supplier_name = supplier_name.strip()

    if not supplier_name:
        raise ValueError("Имя поставщика не должно быть пустым.")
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
        top_menu_row_bottom,
        safe_rectangle(einkauf_item),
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
    print("Поставщик:", repr(supplier_name))

    # КРИТИЧНО: после Übersicht TAIFUN сам ставит фокус в быстрый поиск.
    # Не вызываем SetActive/SetFocus и не кликаем мышью, чтобы не украсть фокус.
    time.sleep(0.40)
    print_current_focused_control()

    type_supplier_text_using_overview_focus(
        supplier_name
    )

    # Даём TAIFUN закончить сортировку списка после подтверждённого ввода.
    time.sleep(WAIT_AFTER_SUPPLIER_TYPING)

    print("Нажимаю Enter для открытия выбранного поставщика...")
    press_virtual_key(VK_RETURN)

    supplier_edit_window = wait_for_taifun_window(
        SUPPLIER_EDIT_WINDOW_TEXT,
        timeout=ACTION_VERIFY_TIMEOUT,
        announce=True,
    )

    if supplier_edit_window is None:
        raise RuntimeError(
            "После Enter не появилось окно 'Lieferanten ändern'.\n"
            "Кнопка 'Speichern & Auswählen' не нажималась."
        )

    print()
    print("=" * 70)
    print("ШАГ 5: Speichern & Auswählen")
    print("=" * 70)

    save_and_select_control = find_confirmed_action_control(
        supplier_edit_window,
        "Speichern & Auswählen",
    )

    # Выполняем ровно один физический клик. Повторные попытки здесь опасны,
    # потому что действие сохраняет/выбирает поставщика.
    perform_physical_click(
        save_and_select_control,
        "Speichern & Auswählen",
    )

    deadline = time.time() + ACTION_VERIFY_TIMEOUT
    completed = False

    while time.time() < deadline:
        edit_window = find_taifun_window(
            SUPPLIER_EDIT_WINDOW_TEXT
        )
        create_window = find_taifun_window(
            INVOICE_CREATE_WINDOW_TEXT
        )

        if edit_window is None and create_window is not None:
            invoice_create_window = create_window
            completed = True
            break

        time.sleep(POLL_INTERVAL)

    if not completed:
        raise RuntimeError(
            "Действие 'Speichern & Auswählen' не подтверждено.\n"
            "Окно 'Lieferanten ändern' не закрылось или окно "
            "'Eingangsrechnung anlegen' не найдено.\n"
            "Повторный клик намеренно не выполнялся."
        )

    print()
    print("=" * 70)
    print("УСПЕХ. ПЕРВАЯ ЧАСТЬ ЗАВЕРШЕНА.")
    print("Поставщик найден, открыт и подтверждён через Speichern & Auswählen.")
    print("=" * 70)
    print("Поиск     :", supplier_name)
    print("Окно      :", safe_name(invoice_create_window))
    print("ClassName :", safe_class_name(invoice_create_window))
    print("Rectangle :", safe_rectangle(invoice_create_window))
    print()
    print("Счёт не сохранялся. Выполнен только выбор поставщика.")
    print("=" * 70)


if __name__ == "__main__":
    try:
        select_supplier("BUNDESAMT")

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
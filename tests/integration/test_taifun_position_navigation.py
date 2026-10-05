from __future__ import annotations
import time
import re
from dataclasses import dataclass
from decimal import Decimal

import uiautomation as auto


PROJECT_WINDOW_CLASS = "TFormPh"
PROJECT_WINDOW_TITLE_PART = "Projekt ändern"

POSITION_HINT_CLASS = "CHintPanel"
POSITION_HINT_PREFIX = "Position:"

MAT_EK_X_OFFSET = 954
FIRST_POSITION_Y_OFFSET = 622

INITIAL_TAB_COUNT = 18
MAX_EXTRA_TABS = 40

MAX_POSITION_COUNT = 1000
END_CONFIRMATION_DOWN_PRESSES = 3
SPECIAL_DOWN_LIMITS = {
    "Isolierung": 7,
    "Vorbemerkungen": 20,
}

POSITION_PATTERN = re.compile(
    r"^Position:\s*(\d+)(?:\s+(.*))?$",
)


PENKA_PRICES = {
    "01.4": Decimal("28.00"),
    "01.5": Decimal("32.00"),
    "01.6": Decimal("4.08"),
    "01.7": Decimal("4.32"),
    "01.8": Decimal("5.52"),
    "01.9": Decimal("6.85"),
    "01.10": Decimal("9.09"),
    "01.11": Decimal("3.81"),
    "01.12": Decimal("4.66"),
    "01.13": Decimal("6.50"),
    "01.14": Decimal("9.69"),
    "01.15": Decimal("16.03"),
    "01.16": Decimal("5.52"),
    "01.17": Decimal("5.77"),
    "01.18": Decimal("8.79"),
    "01.19": Decimal("11.59"),
    "01.20": Decimal("13.41"),
    "01.21": Decimal("1.60"),
    "01.22": Decimal("2.31"),
    "01.23": Decimal("3.16"),
    "01.24": Decimal("4.02"),
    "01.25": Decimal("4.38"),
    "01.26": Decimal("5.16"),
    "01.27": Decimal("5.33"),
    "01.28": Decimal("5.96"),
}


def safe_name(
    control: auto.Control | None,
) -> str:
    if control is None:
        return ""

    try:
        return str(
            control.Name or "",
        ).strip()
    except Exception:
        return ""


def safe_class_name(
    control: auto.Control | None,
) -> str:
    if control is None:
        return ""

    try:
        return str(
            control.ClassName or "",
        ).strip()
    except Exception:
        return ""


def safe_children(
    control: auto.Control | None,
) -> list[auto.Control]:
    if control is None:
        return []

    try:
        return list(
            control.GetChildren(),
        )
    except Exception:
        return []


def find_project_window() -> auto.Control:
    project_window = auto.WindowControl(
        searchDepth=3,
        ClassName=PROJECT_WINDOW_CLASS,
        SubName=PROJECT_WINDOW_TITLE_PART,
    )

    if not project_window.Exists(
        maxSearchSeconds=1,
        searchIntervalSeconds=0.05,
    ):
        raise RuntimeError(
            "Окно 'Projekt ändern' не найдено."
        )

    return project_window


def activate_project_window(
    project_window: auto.Control,
) -> None:
    try:
        project_window.SetActive()
    except Exception:
        rectangle = project_window.BoundingRectangle

        auto.Click(
            x=int(rectangle.left) + 100,
            y=int(rectangle.top) + 50,
        )


def walk_tree(
    root_control: auto.Control,
    max_depth: int = 15,
):
    stack = [
        (
            root_control,
            0,
        ),
    ]

    while stack:
        control, depth = stack.pop()

        yield control

        if depth >= max_depth:
            continue

        children = safe_children(
            control,
        )

        for child in reversed(
            children,
        ):
            stack.append(
                (
                    child,
                    depth + 1,
                )
            )


def find_position_hint_once(
    project_window: auto.Control,
) -> auto.Control:
    max_attempts = 20

    for attempt in range(
        1,
        max_attempts + 1,
    ):
        for control in walk_tree(
            project_window,
        ):
            if safe_class_name(
                control,
            ) != POSITION_HINT_CLASS:
                continue

            name = safe_name(
                control,
            )

            if name.startswith(
                POSITION_HINT_PREFIX,
            ):
                print(
                    "Position CHintPanel найден: "
                    f"{name!r} "
                    f"(попытка {attempt})"
                )

                return control

        time.sleep(0.1)

    raise RuntimeError(
        "Position CHintPanel не найден после клика "
        f"по Mat.-EK и {max_attempts} попыток поиска."
    )


def parse_position_hint(
    position_hint_text: str,
) -> tuple[str, str]:
    match = POSITION_PATTERN.match(
        position_hint_text.strip(),
    )

    if match is None:
        raise RuntimeError(
            "Не удалось разобрать Position Hint: "
            f"{position_hint_text!r}"
        )

    position_number = match.group(1)

    position_name = (
        match.group(2)
        or ""
    ).strip()

    return (
        position_number,
        position_name,
    )


def click_first_material_ek(
    project_window: auto.Control,
) -> None:
    rectangle = project_window.BoundingRectangle

    auto.Click(
        x=(
            int(rectangle.left)
            + MAT_EK_X_OFFSET
        ),
        y=(
            int(rectangle.top)
            + FIRST_POSITION_Y_OFFSET
        ),
    )


def send_tab_fast(
    count: int = 1,
) -> None:
    if count <= 0:
        return

    if count == 1:
        auto.SendKeys(
            "{TAB}",
            waitTime=0,
        )
        return

    auto.SendKeys(
        f"{{TAB {count}}}",
        waitTime=0,
    )


def send_down_fast() -> None:
    auto.SendKeys(
        "{DOWN}",
        waitTime=0,
    )


def read_position_hint(
    position_hint: auto.Control,
) -> tuple[str, str, str]:
    full_text = safe_name(
        position_hint,
    )

    position_number, position_name = (
        parse_position_hint(
            full_text,
        )
    )

    return (
        full_text,
        position_number,
        position_name,
    )


def try_move_with_tabs(
    position_hint: auto.Control,
    previous_hint_text: str,
) -> tuple[str, str, str, int] | None:
    send_tab_fast(
        INITIAL_TAB_COUNT,
    )

    for extra_tabs in range(
        MAX_EXTRA_TABS + 1,
    ):
        (
            current_hint_text,
            position_number,
            position_name,
        ) = read_position_hint(
            position_hint,
        )

        if current_hint_text != previous_hint_text:
            return (
                current_hint_text,
                position_number,
                position_name,
                extra_tabs,
            )

        if extra_tabs < MAX_EXTRA_TABS:
            send_tab_fast()

    return None


def try_move_with_down(
    position_hint: auto.Control,
    previous_hint_text: str,
    previous_position_name: str,
) -> tuple[str, str, str, int] | None:
    max_down_presses = SPECIAL_DOWN_LIMITS.get(
        previous_position_name,
        END_CONFIRMATION_DOWN_PRESSES,
    )

    for down_count in range(
        1,
        max_down_presses + 1,
    ):
        send_down_fast()

        (
            current_hint_text,
            position_number,
            position_name,
        ) = read_position_hint(
            position_hint,
        )

        if current_hint_text != previous_hint_text:
            return (
                current_hint_text,
                position_number,
                position_name,
                down_count,
            )

    return None


def move_to_next_position(
    position_hint: auto.Control,
    previous_hint_text: str,
    previous_position_name: str,
) -> tuple[str, str, str, str, int] | None:
    tab_result = try_move_with_tabs(
        position_hint=position_hint,
        previous_hint_text=previous_hint_text,
    )

    if tab_result is not None:
        (
            hint_text,
            position_number,
            position_name,
            extra_tabs,
        ) = tab_result

        return (
            hint_text,
            position_number,
            position_name,
            "TAB",
            INITIAL_TAB_COUNT + extra_tabs,
        )

    down_result = try_move_with_down(
        position_hint=position_hint,
        previous_hint_text=previous_hint_text,
        previous_position_name=previous_position_name,
    )

    if down_result is None:
        return None

    (
        hint_text,
        position_number,
        position_name,
        down_count,
    ) = down_result

    return (
        hint_text,
        position_number,
        position_name,
        "DOWN",
        down_count,
    )



@dataclass(frozen=True, slots=True)
class TaifunPosition:
    number: str
    name: str
    hint_text: str


def scan_all_positions(
    project_window: auto.Control,
) -> list[TaifunPosition]:
    activate_project_window(
        project_window,
    )

    # Сначала ставим фокус в Mat.-EK.
    # После этого TAIFUN показывает актуальный Position Hint.
    click_first_material_ek(
        project_window,
    )

    position_hint = find_position_hint_once(
        project_window,
    )

    (
        current_hint_text,
        current_position_number,
        current_position_name,
    ) = read_position_hint(
        position_hint,
    )

    positions = [
        TaifunPosition(
            number=current_position_number,
            name=current_position_name,
            hint_text=current_hint_text,
        )
    ]

    scanned_hint_texts = {
        current_hint_text,
    }

    print(
        f"001 | "
        f"POSITION={current_position_number} | "
        f"METHOD=START | "
        f"KEYS=0  | "
        f"NAME={current_position_name!r}"
    )

    for index in range(
        2,
        MAX_POSITION_COUNT + 1,
    ):
        result = move_to_next_position(
            position_hint=position_hint,
            previous_hint_text=current_hint_text,
            previous_position_name=current_position_name,
        )

        if result is None:
            print("-" * 140)
            print(
                "КОНЕЦ СПИСКА: "
                f"позиция {current_position_number}, "
                f"{current_position_name!r}"
            )

            down_limit = SPECIAL_DOWN_LIMITS.get(
                current_position_name,
                END_CONFIRMATION_DOWN_PRESSES,
            )

            print(
                "DOWN не изменил Position Hint "
                f"{down_limit} раз подряд."
            )

            print(
                "ВСЕГО ПРОСКАНИРОВАНО: "
                f"{len(positions)} строк."
            )
            print("=" * 140)

            return positions

        (
            next_hint_text,
            next_position_number,
            next_position_name,
            method,
            key_count,
        ) = result

        duplicate = (
            next_hint_text
            in scanned_hint_texts
        )

        print(
            f"{index:03d} | "
            f"POSITION={next_position_number} | "
            f"METHOD={method:<4} | "
            f"KEYS={key_count:<2} | "
            f"DUPLICATE={str(duplicate):<5} | "
            f"NAME={next_position_name!r}"
        )

        if duplicate:
            raise RuntimeError(
                "TAIFUN вернулся к уже просмотренной строке: "
                f"{next_hint_text!r}"
            )

        scanned_hint_texts.add(
            next_hint_text,
        )

        positions.append(
            TaifunPosition(
                number=next_position_number,
                name=next_position_name,
                hint_text=next_hint_text,
            )
        )

        current_hint_text = (
            next_hint_text
        )

        current_position_number = (
            next_position_number
        )

        current_position_name = (
            next_position_name
        )

    raise RuntimeError(
        "Достигнут защитный лимит "
        f"{MAX_POSITION_COUNT} позиций. "
        "Сканирование остановлено."
    )


def penka_number_to_taifun_number(
    penka_number: str,
) -> str:
    title_number, item_number = penka_number.split(
        ".",
        maxsplit=1,
    )

    return (
        f"{int(title_number):02d}"
        f"{int(item_number):06d}"
    )


def build_price_map() -> dict[str, Decimal]:
    return {
        penka_number_to_taifun_number(
            penka_number,
        ): price
        for penka_number, price in PENKA_PRICES.items()
    }


def print_price_dry_run(
    positions: list[TaifunPosition],
    price_map: dict[str, Decimal],
) -> None:
    seen_position_numbers: set[str] = set()
    scanned_position_numbers = {
        position.number
        for position in positions
    }

    ready_count = 0
    description_count = 0
    skip_count = 0

    print()
    print("DRY RUN: PENKA PRICES -> TAIFUN")
    print("-" * 140)

    for index, position in enumerate(
        positions,
        start=1,
    ):
        is_repeated_number = (
            position.number
            in seen_position_numbers
        )

        if is_repeated_number:
            description_count += 1

            print(
                f"{index:03d} | "
                f"DESCRIPTION | "
                f"POSITION={position.number} | "
                f"NAME={position.name!r}"
            )
            continue

        seen_position_numbers.add(
            position.number,
        )

        price = price_map.get(
            position.number,
        )

        if price is None:
            skip_count += 1

            print(
                f"{index:03d} | "
                f"SKIP        | "
                f"POSITION={position.number} | "
                f"NAME={position.name!r}"
            )
            continue

        ready_count += 1

        print(
            f"{index:03d} | "
            f"READY       | "
            f"POSITION={position.number} | "
            f"PRICE={price:.2f} | "
            f"NAME={position.name!r}"
        )

    unused_price_numbers = sorted(
        set(price_map)
        - scanned_position_numbers
    )

    print("-" * 140)
    print(
        f"TAIFUN ROWS:       {len(positions)}"
    )
    print(
        f"PRICE MAP:         {len(price_map)}"
    )
    print(
        f"READY:             {ready_count}"
    )
    print(
        f"DESCRIPTION:       {description_count}"
    )
    print(
        f"SKIP:              {skip_count}"
    )
    print(
        f"UNUSED PRICES:     {len(unused_price_numbers)}"
    )

    for position_number in unused_price_numbers:
        print(
            "UNUSED      | "
            f"POSITION={position_number} | "
            f"PRICE={price_map[position_number]:.2f}"
        )

    print("=" * 140)


def test_taifun_scan_all_positions() -> None:
    print()
    print("=" * 140)
    print("TAIFUN FULL POSITION SCAN")
    print("=" * 140)

    project_window = find_project_window()

    positions = scan_all_positions(
        project_window,
    )

    assert positions

    print()
    print("СТРУКТУРИРОВАННЫЙ СПИСОК ПОЗИЦИЙ")
    print("-" * 140)

    for index, position in enumerate(
        positions,
        start=1,
    ):
        print(
            f"{index:03d} | "
            f"POSITION={position.number} | "
            f"NAME={position.name!r} | "
            f"HINT={position.hint_text!r}"
        )

    price_map = build_price_map()

    print_price_dry_run(
        positions=positions,
        price_map=price_map,
    )


SINGLE_WRITE_POSITION = "01000004"
SINGLE_WRITE_PRICE = Decimal("28.00")


def navigate_to_position(
    project_window: auto.Control,
    target_position_number: str,
) -> TaifunPosition:
    activate_project_window(
        project_window,
    )

    click_first_material_ek(
        project_window,
    )

    position_hint = find_position_hint_once(
        project_window,
    )

    (
        current_hint_text,
        current_position_number,
        current_position_name,
    ) = read_position_hint(
        position_hint,
    )

    visited_hint_texts = {
        current_hint_text,
    }

    print(
        "START       | "
        f"POSITION={current_position_number} | "
        f"NAME={current_position_name!r}"
    )

    if current_position_number == target_position_number:
        return TaifunPosition(
            number=current_position_number,
            name=current_position_name,
            hint_text=current_hint_text,
        )

    for _ in range(
        MAX_POSITION_COUNT,
    ):
        result = move_to_next_position(
            position_hint=position_hint,
            previous_hint_text=current_hint_text,
            previous_position_name=current_position_name,
        )

        if result is None:
            raise RuntimeError(
                "Целевая позиция не найдена до конца списка: "
                f"{target_position_number}"
            )

        (
            next_hint_text,
            next_position_number,
            next_position_name,
            method,
            key_count,
        ) = result

        if next_hint_text in visited_hint_texts:
            raise RuntimeError(
                "TAIFUN вернулся к уже просмотренной строке: "
                f"{next_hint_text!r}"
            )

        visited_hint_texts.add(
            next_hint_text,
        )

        print(
            f"MOVE        | METHOD={method:<4} | "
            f"KEYS={key_count:<2} | "
            f"POSITION={next_position_number} | "
            f"NAME={next_position_name!r}"
        )

        current_hint_text = next_hint_text
        current_position_number = next_position_number
        current_position_name = next_position_name

        if current_position_number == target_position_number:
            return TaifunPosition(
                number=current_position_number,
                name=current_position_name,
                hint_text=current_hint_text,
            )

    raise RuntimeError(
        "Достигнут защитный лимит при поиске позиции "
        f"{target_position_number}."
    )


def format_price_for_taifun(
    price: Decimal,
) -> str:
    return f"{price:.2f}".replace(
        ".",
        ",",
    )


def read_selected_text_from_clipboard() -> str:
    auto.SendKeys(
        "{Ctrl}c",
        waitTime=0,
    )
    time.sleep(0.2)

    try:
        return str(
            auto.GetClipboardText()
            or ""
        ).strip()
    except Exception as error:
        raise RuntimeError(
            "Не удалось прочитать введённое значение "
            "из буфера обмена."
        ) from error


def write_price_to_focused_material_ek(
    price: Decimal,
) -> str:
    price_text = format_price_for_taifun(
        price,
    )

    auto.SendKeys(
        "{Ctrl}a",
        waitTime=0,
    )
    auto.SendKeys(
        price_text,
        waitTime=0,
    )

    auto.SendKeys(
        "{Ctrl}a",
        waitTime=0,
    )

    copied_text = read_selected_text_from_clipboard()

    if copied_text != price_text:
        raise RuntimeError(
            "TAIFUN получил неожиданное значение: "
            f"ожидалось {price_text!r}, "
            f"прочитано {copied_text!r}."
        )

    # TAB покидает Mat.-EK и фиксирует отредактированное значение.
    auto.SendKeys(
        "{TAB}",
        waitTime=0,
    )
    time.sleep(0.5)

    return copied_text


def disabled_taifun_write_single_price() -> None:
    print()
    print("=" * 140)
    print("TAIFUN SINGLE PRICE WRITE")
    print("=" * 140)
    print(
        "ВНИМАНИЕ: тест реально изменяет Mat.-EK в TAIFUN."
    )

    project_window = find_project_window()

    target_position = navigate_to_position(
        project_window=project_window,
        target_position_number=SINGLE_WRITE_POSITION,
    )

    assert target_position.number == SINGLE_WRITE_POSITION

    print("-" * 140)
    print(
        "TARGET      | "
        f"POSITION={target_position.number} | "
        f"NAME={target_position.name!r} | "
        f"PRICE={SINGLE_WRITE_PRICE:.2f}"
    )

    written_text = write_price_to_focused_material_ek(
        SINGLE_WRITE_PRICE,
    )

    assert written_text == format_price_for_taifun(
        SINGLE_WRITE_PRICE,
    )

    print(
        "WRITTEN     | "
        f"POSITION={target_position.number} | "
        f"MAT.-EK={written_text}"
    )
    print(
        "STOP        | Выполнена только одна запись."
    )
    print("=" * 140)


def _safe_control_attribute(control, attribute_name: str) -> str:
    try:
        value = getattr(control, attribute_name, "")
        return str(value or "")
    except Exception as error:
        return f"<ERROR: {error}>"


def _safe_control_rectangle(control) -> str:
    try:
        rectangle = control.BoundingRectangle
        return (
            f"({rectangle.left}, {rectangle.top}, "
            f"{rectangle.right}, {rectangle.bottom})"
        )
    except Exception as error:
        return f"<ERROR: {error}>"


def print_focused_control(step: int) -> None:
    try:
        focused_control = auto.GetFocusedControl()
    except Exception as error:
        print(
            f"{step:02d} | FOCUSED CONTROL ERROR | {error}"
        )
        return

    if focused_control is None:
        print(
            f"{step:02d} | FOCUSED CONTROL=None"
        )
        return

    print(
        f"{step:02d} | "
        f"NAME={_safe_control_attribute(focused_control, 'Name')!r} | "
        f"CLASS={_safe_control_attribute(focused_control, 'ClassName')!r} | "
        f"TYPE={_safe_control_attribute(focused_control, 'ControlTypeName')!r} | "
        f"AUTOMATION_ID={_safe_control_attribute(focused_control, 'AutomationId')!r} | "
        f"RECT={_safe_control_rectangle(focused_control)}"
    )


def test_taifun_find_material_ek_field() -> None:
    print()
    print("=" * 140)
    print("TAIFUN FOCUS DIAGNOSTIC: FIND MAT.-EK")
    print("=" * 140)
    print(
        "Этот тест ничего не вводит и не изменяет. "
        "Он только перемещает фокус клавишей TAB."
    )

    project_window = find_project_window()

    target_position = navigate_to_position(
        project_window=project_window,
        target_position_number=SINGLE_WRITE_POSITION,
    )

    assert target_position.number == SINGLE_WRITE_POSITION

    print("-" * 140)
    print(
        "TARGET      | "
        f"POSITION={target_position.number} | "
        f"NAME={target_position.name!r}"
    )
    print("-" * 140)

    # Шаг 00 показывает контрол, который имеет фокус сразу после
    # достижения нужной позиции. Затем печатается контрол после каждого TAB.
    print_focused_control(step=0)

    for step in range(1, 41):
        auto.SendKeys(
            "{TAB}",
            waitTime=0,
        )
        time.sleep(0.15)
        print_focused_control(step=step)

    print("-" * 140)
    print(
        "STOP        | Диагностика завершена. "
        "Никакие значения не вводились."
    )
    print("=" * 140)

# -----------------------------------------------------------------------------
# SAFE MOUSE COORDINATE DIAGNOSTIC
# -----------------------------------------------------------------------------

def get_mouse_position() -> tuple[int, int]:
    """Read the current Windows mouse cursor position without clicking."""
    import ctypes
    from ctypes import wintypes

    point = wintypes.POINT()
    success = ctypes.windll.user32.GetCursorPos(ctypes.byref(point))

    if not success:
        raise RuntimeError("Не удалось получить координаты курсора Windows.")

    return point.x, point.y


def test_taifun_capture_material_ek_coordinates() -> None:
    """
    Navigate to 01000004 and capture the cursor coordinates over Mat.-EK.

    The test does not click and does not enter any value.
    During the countdown, manually place the mouse over the Mat.-EK cell
    belonging to position 01000004 and keep it still.
    """
    print()
    print("=" * 140)
    print("TAIFUN SAFE MOUSE DIAGNOSTIC: CAPTURE MAT.-EK COORDINATES")
    print("=" * 140)
    print(
        "Тест ничего не кликает и ничего не вводит. "
        "После достижения позиции наведи мышь на ячейку Mat.-EK этой строки."
    )

    project_window = find_project_window()

    target_position = navigate_to_position(
        project_window=project_window,
        target_position_number=SINGLE_WRITE_POSITION,
    )

    assert target_position.number == SINGLE_WRITE_POSITION

    print("-" * 140)
    print(
        "TARGET      | "
        f"POSITION={target_position.number} | "
        f"NAME={target_position.name!r}"
    )
    print("-" * 140)
    print(
        "СЕЙЧАС: наведи курсор точно в центр ячейки Mat.-EK "
        "для позиции 01000004 и не двигай его."
    )

    for seconds_left in range(8, 0, -1):
        print(f"CAPTURE IN  | {seconds_left} сек.")
        time.sleep(1)

    x, y = get_mouse_position()

    try:
        window_rectangle = project_window.BoundingRectangle
        relative_x = x - window_rectangle.left
        relative_y = y - window_rectangle.top
        window_rect_text = (
            f"({window_rectangle.left}, {window_rectangle.top}, "
            f"{window_rectangle.right}, {window_rectangle.bottom})"
        )
    except Exception as error:
        relative_x = None
        relative_y = None
        window_rect_text = f"<ERROR: {error}>"

    print("-" * 140)
    print(f"CURSOR      | SCREEN_X={x} | SCREEN_Y={y}")
    print(f"WINDOW RECT | {window_rect_text}")
    print(
        "RELATIVE    | "
        f"X={relative_x} | Y={relative_y}"
    )
    print("-" * 140)
    print(
        "STOP        | Координаты считаны. "
        "Кликов и ввода не было."
    )
    print("=" * 140)


# -----------------------------------------------------------------------------
# SAFE MAT.-EK CLICK DIAGNOSTIC
# -----------------------------------------------------------------------------

MAT_EK_SCREEN_X = 945
MAT_EK_SCREEN_Y = 674


def test_taifun_click_material_ek_cell() -> None:
    """
    Navigate to 01000004 and click once in its Mat.-EK cell.

    The test does not type, paste, press Delete, Enter, or Tab after the click.
    It verifies only that the current TAIFUN position remains 01000004.
    """
    print()
    print("=" * 140)
    print("TAIFUN SAFE CLICK DIAGNOSTIC: ACTIVATE MAT.-EK CELL")
    print("=" * 140)
    print(
        "Тест выполняет один клик по Mat.-EK позиции 01000004. "
        "Никакие значения не вводятся."
    )

    project_window = find_project_window()

    target_position = navigate_to_position(
        project_window=project_window,
        target_position_number=SINGLE_WRITE_POSITION,
    )

    assert target_position.number == SINGLE_WRITE_POSITION

    print("-" * 140)
    print(
        "TARGET      | "
        f"POSITION={target_position.number} | "
        f"NAME={target_position.name!r}"
    )
    print(
        "CLICK       | "
        f"SCREEN_X={MAT_EK_SCREEN_X} | "
        f"SCREEN_Y={MAT_EK_SCREEN_Y}"
    )

    auto.Click(
        x=MAT_EK_SCREEN_X,
        y=MAT_EK_SCREEN_Y,
    )
    time.sleep(0.5)

    position_hint = find_position_hint_once(project_window)
    position_number, position_name = parse_position_hint(
        safe_name(position_hint),
    )

    print(
        "AFTER CLICK | "
        f"POSITION={position_number} | "
        f"NAME={position_name!r}"
    )
    print_focused_control(step=0)

    assert position_number == SINGLE_WRITE_POSITION

    print("-" * 140)
    print(
        "STOP        | Ячейка была только активирована кликом. "
        "Ввода и изменения значения не было."
    )
    print("=" * 140)

# -----------------------------------------------------------------------------
# CONTROLLED SINGLE-CELL WRITE
# -----------------------------------------------------------------------------

def test_taifun_write_single_price_by_click() -> None:
    """
    Navigate to 01000004, click its Mat.-EK cell, write 28,00 and verify the
    editable text through the clipboard before committing with Enter.

    WARNING: this test intentionally changes one Mat.-EK value in TAIFUN.
    """
    print()
    print("=" * 140)
    print("TAIFUN CONTROLLED WRITE: 01000004 -> 28,00")
    print("=" * 140)
    print("ВНИМАНИЕ: тест реально изменяет одно поле Mat.-EK в TAIFUN.")

    project_window = find_project_window()

    target_position = navigate_to_position(
        project_window=project_window,
        target_position_number=SINGLE_WRITE_POSITION,
    )

    assert target_position.number == SINGLE_WRITE_POSITION

    price_text = format_price_for_taifun(SINGLE_WRITE_PRICE)

    print("-" * 140)
    print(
        "TARGET      | "
        f"POSITION={target_position.number} | "
        f"NAME={target_position.name!r} | "
        f"PRICE={price_text!r}"
    )
    print(
        "CLICK       | "
        f"SCREEN_X={MAT_EK_SCREEN_X} | "
        f"SCREEN_Y={MAT_EK_SCREEN_Y}"
    )

    auto.Click(
        x=MAT_EK_SCREEN_X,
        y=MAT_EK_SCREEN_Y,
    )
    time.sleep(0.4)

    position_hint = find_position_hint_once(project_window)
    position_number, position_name = parse_position_hint(
        safe_name(position_hint),
    )

    assert position_number == SINGLE_WRITE_POSITION

    auto.SendKeys("{Ctrl}a", waitTime=0)
    auto.SendKeys(price_text, waitTime=0)
    time.sleep(0.3)

    auto.SendKeys("{Ctrl}a", waitTime=0)
    copied_text = read_selected_text_from_clipboard()

    print(
        "VERIFY      | "
        f"EXPECTED={price_text!r} | "
        f"COPIED={copied_text!r}"
    )

    if copied_text != price_text:
        auto.SendKeys("{ESC}", waitTime=0)
        raise RuntimeError(
            "После клика TAIFUN не подтвердил ввод в Mat.-EK: "
            f"ожидалось {price_text!r}, прочитано {copied_text!r}. "
            "Нажат ESC; Enter не отправлялся."
        )

    auto.SendKeys("{ENTER}", waitTime=0)
    time.sleep(0.5)

    final_position_number, final_position_name = parse_position_hint(
        safe_name(position_hint),
    )

    print(
        "COMMITTED   | "
        f"POSITION={final_position_number} | "
        f"NAME={final_position_name!r} | "
        f"PRICE={price_text!r}"
    )
    print("-" * 140)
    print("STOP        | Записана только цена позиции 01000004.")
    print("=" * 140)
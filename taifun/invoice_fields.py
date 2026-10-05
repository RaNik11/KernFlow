import time

import uiautomation as auto

from .invoice_data import InvoiceData


WINDOW_TITLE = "Eingangsrechnung anlegen"

FIELD_SPECS = {
    "invoice_number": {
        "display_name": "Fremdbelegsnr.",
        "left": 118,
        "top": 146,
        "width": 220,
        "height": 18,
    },
    "invoice_date": {
        "display_name": "Datum",
        "left": 118,
        "top": 106,
        "width": 90,
        "height": 18,
    },
    "description": {
        "display_name": "Beschreibung",
        "left": 118,
        "top": 166,
        "width": 590,
        "height": 18,
    },
    "gross_amount": {
        "display_name": "Brutto",
        "left": 443,
        "top": 461,
        "width": 80,
        "height": 18,
    },
}


def get_first_child(control):
    return control.GetFirstChildControl()


def get_next_sibling(control):
    return control.GetNextSiblingControl()


def walk_tree(root, max_depth=15):
    return auto.WalkTree(
        root,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=True,
        maxDepth=max_depth,
    )


def get_absolute_rectangle(control):
    rect = control.BoundingRectangle
    return rect.left, rect.top, rect.right, rect.bottom


def get_relative_rectangle(control, window):
    control_rect = control.BoundingRectangle
    window_rect = window.BoundingRectangle

    return (
        control_rect.left - window_rect.left,
        control_rect.top - window_rect.top,
        control_rect.right - window_rect.left,
        control_rect.bottom - window_rect.top,
    )


def get_value(control):
    try:
        return control.GetValuePattern().Value
    except Exception:
        return None


def find_invoice_window():
    root = auto.GetRootControl()

    for control, _depth in walk_tree(root, max_depth=10):
        try:
            if (
                WINDOW_TITLE in (control.Name or "")
                and control.ControlTypeName == "WindowControl"
            ):
                return control
        except Exception:
            continue

    raise RuntimeError(
        "Окно 'Eingangsrechnung anlegen' не найдено."
    )


def collect_binding_edits(window):
    result = []

    for control, _depth in walk_tree(window, max_depth=15):
        try:
            if control.ClassName != "CDbBindingEdit":
                continue

            if control.ControlTypeName != "EditControl":
                continue

            result.append(control)
        except Exception:
            continue

    return result


def find_field(
    controls,
    window,
    field_name,
    expected_left,
    expected_top,
    expected_width,
    expected_height,
    tolerance=3,
):
    candidates = []

    for control in controls:
        left, top, right, bottom = get_relative_rectangle(control, window)
        width = right - left
        height = bottom - top

        if abs(left - expected_left) > tolerance:
            continue
        if abs(top - expected_top) > tolerance:
            continue
        if abs(width - expected_width) > tolerance:
            continue
        if abs(height - expected_height) > tolerance:
            continue

        candidates.append(control)

    if len(candidates) != 1:
        print()
        print(f"Кандидаты для поля {field_name}:")

        for candidate in candidates:
            print(
                get_relative_rectangle(candidate, window),
                repr(get_value(candidate)),
            )

        raise RuntimeError(
            f"Поле '{field_name}' не подтверждено.\n"
            f"Ожидалось: left={expected_left}, top={expected_top}, "
            f"width={expected_width}, height={expected_height}\n"
            f"Найдено кандидатов: {len(candidates)}"
        )

    return candidates[0]


def prepare_value(field_key, value):
    if value is None:
        raise ValueError(f"Значение для поля '{field_key}' не задано.")

    text = str(value).strip()

    if field_key == "gross_amount":
        # TAIFUN в немецкой локали ожидает десятичную запятую.
        text = text.replace(".", ",")

    return text


def set_and_verify(control, window, field_name, new_value):
    old_value = get_value(control)

    print()
    print("=" * 70)
    print("Поле:", field_name)
    print("Absolute Rectangle:", get_absolute_rectangle(control))
    print("Relative Rectangle:", get_relative_rectangle(control, window))
    print("До записи:", repr(old_value))
    print("Новое значение:", repr(new_value))

    value_pattern = control.GetValuePattern()
    value_pattern.SetValue(new_value)

    time.sleep(0.5)

    actual_value = get_value(control)
    print("После записи:", repr(actual_value))

    if actual_value != new_value:
        raise RuntimeError(
            f"TAIFUN не подтвердил поле '{field_name}'.\n"
            f"Ожидалось: {new_value!r}\n"
            f"Получено: {actual_value!r}"
        )

    print("Подтверждено.")


def fill_invoice_fields(invoice: InvoiceData):
    window = find_invoice_window()
    edits = collect_binding_edits(window)

    print()
    print("=" * 70)
    print("ЗАПОЛНЕНИЕ ДАННЫХ СЧЁТА")
    print("=" * 70)
    print("Окно найдено:", window.Name)
    print("Window Rectangle:", get_absolute_rectangle(window))
    print("Найдено CDbBindingEdit:", len(edits))

    values = {
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date,
        "description": invoice.description,
        "gross_amount": invoice.gross_amount,
    }

    found_fields = {}

    for key, spec in FIELD_SPECS.items():
        found_fields[key] = find_field(
            controls=edits,
            window=window,
            field_name=spec["display_name"],
            expected_left=spec["left"],
            expected_top=spec["top"],
            expected_width=spec["width"],
            expected_height=spec["height"],
        )

    print()
    print("Все четыре поля найдены:")

    for key, control in found_fields.items():
        print(
            FIELD_SPECS[key]["display_name"],
            "->",
            get_relative_rectangle(control, window),
            repr(get_value(control)),
        )

    # Сначала обычные текстовые поля, Brutto последним.
    field_order = (
        "invoice_date",
        "invoice_number",
        "description",
        "gross_amount",
    )

    for key in field_order:
        spec = FIELD_SPECS[key]
        prepared_value = prepare_value(key, values[key])

        set_and_verify(
            control=found_fields[key],
            window=window,
            field_name=spec["display_name"],
            new_value=prepared_value,
        )

    print()
    print("=" * 70)
    print("УСПЕХ. ДАННЫЕ СЧЁТА ЗАПОЛНЕНЫ.")
    print("Счёт не сохранялся.")
    print("=" * 70)


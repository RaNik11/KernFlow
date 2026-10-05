import time
import uiautomation as auto


def safe_value(func, default=""):
    try:
        return func()
    except Exception:
        return default


def main() -> None:
    print("Через 5 секунд наведи курсор внутрь окна TAIFUN.")
    print("Лучше на верхнюю часть окна или на любой элемент внутри TAIFUN.\n")

    for seconds in range(5, 0, -1):
        print(f"Осталось: {seconds}")
        time.sleep(1)

    control = auto.ControlFromCursor()

    level = 0

    while control is not None and level < 20:
        print("=" * 80)
        print(f"Level        : {level}")
        print(
            f"Name         : "
            f"{safe_value(lambda: control.Name)!r}"
        )
        print(
            f"ControlType  : "
            f"{safe_value(lambda: control.ControlTypeName)!r}"
        )
        print(
            f"ClassName    : "
            f"{safe_value(lambda: control.ClassName)!r}"
        )
        print(
            f"AutomationId : "
            f"{safe_value(lambda: control.AutomationId)!r}"
        )
        print(
            f"ProcessId    : "
            f"{safe_value(lambda: control.ProcessId, None)!r}"
        )
        print(
            f"BoundingRect : "
            f"{safe_value(lambda: control.BoundingRectangle, None)!r}"
        )

        try:
            control = control.GetParentControl()
        except Exception:
            break

        level += 1


if __name__ == "__main__":
    main()
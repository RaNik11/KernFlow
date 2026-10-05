import time

import uiautomation as auto

from config import TAIFUN_USERNAME, TAIFUN_PASSWORD


def get_first_child(control):
    return control.GetFirstChildControl()


def get_next_sibling(control):
    return control.GetNextSiblingControl()


def find_login_window():
    root = auto.GetRootControl()

    for control, depth in auto.WalkTree(
        root,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=True,
        maxDepth=8,
    ):
        try:
            if (control.ClassName or "") == "TFormLogin":
                return control
        except Exception:
            continue

    return None


def find_login_fields(login_window):
    edit_controls = []

    for control, depth in auto.WalkTree(
        login_window,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=False,
        maxDepth=2,
    ):
        try:
            if (control.ClassName or "") == "CEdit":
                edit_controls.append(control)
        except Exception:
            continue

    if len(edit_controls) < 2:
        return None, None

    edit_controls.sort(
        key=lambda control: control.BoundingRectangle.top
    )

    matchcode_field = edit_controls[0]
    password_field = edit_controls[1]

    return matchcode_field, password_field


def find_anmelden_button(login_window):
    for control, depth in auto.WalkTree(
        login_window,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=False,
        maxDepth=2,
    ):
        try:
            if (control.Name or "") == "Anmelden":
                return control
        except Exception:
            continue

    return None


def main():
    print("Ищу окно входа TAIFUN...")

    login_window = find_login_window()

    if login_window is None:
        print("❌ Окно входа TFormLogin не найдено")
        raise SystemExit(1)

    matchcode_field, password_field = find_login_fields(login_window)

    if matchcode_field is None or password_field is None:
        print("❌ Поля Matchcode и Password не найдены")
        raise SystemExit(1)

    print("✅ Matchcode найден:", matchcode_field.BoundingRectangle)
    print("✅ Password найден :", password_field.BoundingRectangle)

    try:
        login_window.SetFocus()
        time.sleep(0.5)

        matchcode_field.Click()
        time.sleep(0.2)
        auto.SendKeys("{Ctrl}a")
        auto.SendKeys(TAIFUN_USERNAME)
        print("✅ Matchcode введён")

        password_field.Click()
        time.sleep(0.2)
        auto.SendKeys("{Ctrl}a")
        auto.SendKeys(TAIFUN_PASSWORD)
        print("✅ Password введён")

        anmelden_button = find_anmelden_button(login_window)

        if anmelden_button is None:
            print("❌ Кнопка Anmelden не найдена")
            raise SystemExit(1)

        anmelden_button.Click()
        print("✅ Кнопка Anmelden нажата")

    except Exception as error:
        print("❌ Ошибка при вводе:")
        print(error)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
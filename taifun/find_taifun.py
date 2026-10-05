import os
import subprocess
import time

import uiautomation as auto


TAIFUN_EXE = r"C:\TAIFUN\TFO\TFW.exe"


def get_first_child(control):
    return control.GetFirstChildControl()


def get_next_sibling(control):
    return control.GetNextSiblingControl()


def find_taifun():
    root = auto.GetRootControl()

    main_window = None
    login_window = None
    splash_window = None

    for control, depth in auto.WalkTree(
        root,
        getFirstChild=get_first_child,
        getNextSibling=get_next_sibling,
        includeTop=True,
        maxDepth=8
    ):
        try:
            class_name = control.ClassName or ""

            if class_name == "TFormMain":
                main_window = control
                break

            if class_name == "TFormLogin":
                login_window = control

            if class_name == "TFormSplash":
                splash_window = control

        except Exception:
            continue

    return main_window, login_window, splash_window


def print_control_info(control):
    print("Name      :", control.Name)
    print("ClassName :", control.ClassName)
    print("ProcessId :", control.ProcessId)
    print("Rect      :", control.BoundingRectangle)


print("Проверяю состояние TAIFUN...")

main_window, login_window, splash_window = find_taifun()

print("=" * 70)

if main_window:
    print("✅ TAIFUN открыт и пользователь уже вошёл")
    print_control_info(main_window)

    try:
        main_window.SetActive()
        print("✅ Главное окно активировано")
    except Exception as error:
        print("⚠ Не удалось активировать окно:")
        print(error)

elif login_window:
    print("🔐 TAIFUN открыт, но пользователь ещё не вошёл")
    print_control_info(login_window)

    try:
        login_window.SetFocus()
        print("✅ Окно входа получило фокус")
    except Exception as error:
        print("⚠ Не удалось установить фокус:")
        print(error)

elif splash_window:
    print("⏳ TAIFUN уже запускается")
    print_control_info(splash_window)

else:
    print("❌ TAIFUN не найден")

    if not os.path.isfile(TAIFUN_EXE):
        print("❌ Файл запуска TAIFUN не найден:")
        print(TAIFUN_EXE)
        raise SystemExit(1)

    print("🚀 Запускаю TAIFUN...")

    try:
        subprocess.Popen([TAIFUN_EXE])
    except Exception as error:
        print("❌ Не удалось запустить TAIFUN:")
        print(error)
        raise SystemExit(1)

    print("Жду появления окна TAIFUN...")

    found = False

    for second in range(1, 31):
        time.sleep(1)

        main_window, login_window, splash_window = find_taifun()

        if main_window:
            print("=" * 70)
            print("✅ TAIFUN запущен, пользователь уже вошёл")
            print_control_info(main_window)

            try:
                main_window.SetActive()
            except Exception:
                pass

            found = True
            break

        if login_window:
            print("=" * 70)
            print("🔐 TAIFUN запущен, открыто окно входа")
            print_control_info(login_window)

            try:
                login_window.SetFocus()
            except Exception:
                pass

            found = True
            break

        if splash_window:
            print(f"⏳ TAIFUN запускается... {second}/30")
        else:
            print(f"Ожидание... {second}/30")

    if not found:
        print("=" * 70)
        print("❌ За 30 секунд окно TAIFUN не появилось")
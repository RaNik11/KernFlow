from nole_smart_assistant.infrastructure.taifun.window_manager import (
    WindowManager,
)


def main() -> None:
    wm = WindowManager()

    control = wm.get_taifun_control()

    print(control)
    print(control.window_text())
    print(control.element_info)


if __name__ == "__main__":
    main()
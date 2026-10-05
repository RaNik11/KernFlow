"""Единый безопасный запуск этапа 1 NOLE Smart Assistant.

Последовательность:
1. Запуск TAIFUN и вход, если это требуется.
2. Открытие Einkauf -> Rechnungen -> Neu.
3. Выбор поставщика существующим стабильным сценарием.
4. Остановка без сохранения входящего счета.

Рабочая логика модулей входа и выбора поставщика не изменяется.
"""

import sys

import taifun_login
import open_eingangsrechnung_select_supplier_v4 as supplier_workflow


SCRIPT_VERSION = "2026-07-20-login-and-select-supplier-v1"


def main() -> None:
    print("=" * 70)
    print("NOLE Smart Assistant")
    print("Единый сценарий:", SCRIPT_VERSION)
    print("Login -> Einkauf -> Rechnungen -> Neu -> выбор поставщика")
    print("=" * 70)

    print()
    print("ЭТАП 1: Проверка запуска и входа в TAIFUN")
    print("-" * 70)
    taifun_login.main()

    print()
    print("ЭТАП 2: Создание входящего счета и выбор поставщика")
    print("-" * 70)
    supplier_workflow.main()

    print()
    print("=" * 70)
    print("ЕДИНЫЙ СЦЕНАРИЙ УСПЕШНО ЗАВЕРШЕН.")
    print("Счет не сохранялся. Выполнен только вход и выбор поставщика.")
    print("=" * 70)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nСценарий остановлен пользователем.")
        raise SystemExit(130)
    except SystemExit:
        raise
    except Exception as error:
        print()
        print("=" * 70)
        print("ОШИБКА ЕДИНОГО СЦЕНАРИЯ.")
        print(error)
        print("=" * 70)
        raise SystemExit(1) from error
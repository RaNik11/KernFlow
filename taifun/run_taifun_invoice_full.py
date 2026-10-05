from taifun_login import main as login_main
from supplier import select_supplier
from .invoice_data import InvoiceData
from invoice_fields import fill_invoice_fields


def main():
    invoice = InvoiceData(
        supplier="B2Mobility",
        invoice_number="TEST-INV-2026",
        invoice_date="21.07.2026",
        description="TEST Rechnung",
        gross_amount="1.123,00",
    )

    print("=" * 70)
    print("NOLE Smart Assistant")
    print("Полный сценарий: Login -> поставщик -> данные счета")
    print("=" * 70)

    print()
    print("=== 1. Login ===")
    login_main()

    print()
    print("=== 2. Lieferant auswählen ===")
    select_supplier(invoice.supplier)

    print()
    print("=== 3. Rechnungsdaten eingeben ===")
    fill_invoice_fields(invoice)

    print()
    print("=" * 70)
    print("ЕДИНЫЙ СЦЕНАРИЙ УСПЕШНО ЗАВЕРШЕН.")
    print("Счет не сохранялся.")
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
        print("ОШИБКА")
        print(error)
        print("=" * 70)
        raise SystemExit(1)
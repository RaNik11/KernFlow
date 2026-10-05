from .invoice_data import InvoiceData
from taifun_login import main as login_to_taifun
from supplier import select_supplier
from invoice_fields import fill_invoice_fields


def main():
    invoice = InvoiceData(
        supplier="BUNDESAMT",
        invoice_number="RE-12345",
        invoice_date="20.07.2026",
        description="Testrechnung",
        gross_amount="120.00",
    )

    print("=== 1. Login ===")
    login_to_taifun()

    print("=== 2. Lieferant auswählen ===")
    select_supplier(invoice.supplier)

    print("=== 3. Rechnungsfelder ausfüllen ===")
    fill_invoice_fields(invoice)

    print("✅ End-to-end abgeschlossen")


if __name__ == "__main__":
    main()
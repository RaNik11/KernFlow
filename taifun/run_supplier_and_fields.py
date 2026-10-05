from taifun.invoice_data import InvoiceData
from taifun.supplier import select_supplier
from taifun.invoice_fields import fill_invoice_fields


def main():
    invoice = InvoiceData(
        supplier="BUNDESAMT",
        invoice_number="TEST-COMB-001",
        invoice_date="21.07.2026",
        description="Kombinierter Modultest",
        gross_amount="333,44",
    )

    select_supplier(invoice.supplier)
    fill_invoice_fields(invoice)


if __name__ == "__main__":
    main()
from taifun.invoice_data import InvoiceData
from taifun.invoice_fields import fill_invoice_fields


def main():
    invoice = InvoiceData(
        supplier="BUNDESAMT",
        invoice_number="TEST-NEW-001",
        invoice_date="21.07.2026",
        description="Test aus invoice_fields.py",
        gross_amount="222,33",
    )

    fill_invoice_fields(invoice)


if __name__ == "__main__":
    main()
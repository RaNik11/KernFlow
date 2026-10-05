from dataclasses import dataclass


@dataclass
class InvoiceData:
    supplier: str
    invoice_number: str
    invoice_date: str
    description: str
    gross_amount: str
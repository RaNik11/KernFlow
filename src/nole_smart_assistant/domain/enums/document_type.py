from enum import StrEnum


class DocumentType(StrEnum):
    INVOICE = "invoice"
    OFFER = "offer"
    DELIVERY_NOTE = "delivery_note"
    CONTRACT = "contract"

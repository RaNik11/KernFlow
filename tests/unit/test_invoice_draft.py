from datetime import date
from decimal import Decimal
from pathlib import Path

from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft


def test_invoice_draft_is_complete_with_description() -> None:
    draft = InvoiceDraft(
        pdf_path=Path("invoice.pdf"),
        document_number="9014275826",
        document_date=date(2026, 7, 14),
        supplier="Sonepar Deutschland GmbH",
        amount=Decimal("239.71"),
        description=(
            "Starkstromkabel,Steuerleitung,"
            "Abzweigkasten,Endstück"
        ),
    )

    assert draft.is_complete()
    assert draft.missing_fields() == []
    assert draft.description == (
        "Starkstromkabel,Steuerleitung,"
        "Abzweigkasten,Endstück"
    )


def test_invoice_draft_reports_missing_description() -> None:
    draft = InvoiceDraft(
        pdf_path=Path("invoice.pdf"),
        document_number="9014275826",
        document_date=date(2026, 7, 14),
        supplier="Sonepar Deutschland GmbH",
        amount=Decimal("239.71"),
    )

    assert not draft.is_complete()
    assert draft.missing_fields() == ["description"]
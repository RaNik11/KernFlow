from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.application.validators.invoice_draft_validator import (
    InvoiceDraftValidator,
)
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft


def test_valid_invoice_draft() -> None:
    validator = InvoiceDraftValidator()

    draft = InvoiceDraft(
        pdf_path=Path("invoice.pdf"),
        document_number="S5-5406341",
        document_date=date(2026, 5, 31),
        supplier="Helmut Kälberer GmbH",
        amount=Decimal("38.98"),
    )

    assert validator.is_valid(draft) is True
    assert validator.validate(draft) == []


@pytest.mark.parametrize(
    "invalid_number",
    [
        None,
        "",
        "70839",
        "DE64HH58ABEI DE Zahlbetrag 28",
        "Kundennummer 12855",
        "IBAN DE891234567890",
    ],
)
def test_reject_invalid_invoice_number(
    invalid_number: str | None,
) -> None:
    validator = InvoiceDraftValidator()

    draft = InvoiceDraft(
        pdf_path=Path("invoice.pdf"),
        document_number=invalid_number,
        document_date=date(2026, 5, 31),
        supplier="Example GmbH",
        amount=Decimal("100.00"),
    )

    assert "document_number" in validator.validate(draft)


def test_reject_supplier_with_url() -> None:
    validator = InvoiceDraftValidator()

    draft = InvoiceDraft(
        pdf_path=Path("invoice.pdf"),
        document_number="M26045049730",
        document_date=date(2026, 7, 9),
        supplier=(
            "Post: freenet DLS GmbH "
            "www.freenet.de/kontakt"
        ),
        amount=Decimal("31.61"),
    )

    assert "supplier" in validator.validate(draft)
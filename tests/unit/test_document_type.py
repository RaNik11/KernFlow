from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from nole_smart_assistant.domain.models.invoice import Invoice


def test_invoice_is_created_with_valid_data() -> None:
    invoice = Invoice(
        document_number="RE-2026-001",
        document_date=date(2026, 7, 10),
        pdf_path=Path("data/input/rechnung.pdf"),
        supplier="Muster Lieferant GmbH",
        amount=Decimal("1250.50"),
        project="Projekt Berlin",
        cost_center="KS-100",
    )

    assert invoice.document_number == "RE-2026-001"
    assert invoice.amount == Decimal("1250.50")
    assert invoice.supplier == "Muster Lieferant GmbH"


def test_invoice_rejects_empty_document_number() -> None:
    with pytest.raises(
        ValueError,
        match="Document number cannot be empty",
    ):
        Invoice(
            document_number=" ",
            document_date=date(2026, 7, 10),
            pdf_path=Path("data/input/rechnung.pdf"),
            supplier="Muster Lieferant GmbH",
            amount=Decimal("1250.50"),
        )


def test_invoice_rejects_non_positive_amount() -> None:
    with pytest.raises(
        ValueError,
        match="Invoice amount must be greater than zero",
    ):
        Invoice(
            document_number="RE-2026-001",
            document_date=date(2026, 7, 10),
            pdf_path=Path("data/input/rechnung.pdf"),
            supplier="Muster Lieferant GmbH",
            amount=Decimal("0"),
        )


def test_invoice_rejects_non_pdf_document() -> None:
    with pytest.raises(
        ValueError,
        match="Document must be a PDF file",
    ):
        Invoice(
            document_number="RE-2026-001",
            document_date=date(2026, 7, 10),
            pdf_path=Path("data/input/rechnung.txt"),
            supplier="Muster Lieferant GmbH",
            amount=Decimal("1250.50"),
        )
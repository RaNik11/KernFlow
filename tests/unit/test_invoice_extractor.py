from pathlib import Path
from decimal import Decimal
import pytest
from datetime import date

from nole_smart_assistant.application.extractors.invoice_extractor import (
    InvoiceExtractor,
)
from nole_smart_assistant.domain.models.extracted_text import ExtractedText


@pytest.mark.parametrize(
    ("text", "expected_number"),
    [
        (
            "Rechnungsnummer: RE-2026-001",
            "RE-2026-001",
        ),
        (
            "Rechnungs-Nr. RG240615-01",
            "RG240615-01",
        ),
        (
            "Rechnung Nr. 2026/4711",
            "2026/4711",
        ),
        (
            "Belegnummer: INV-8842",
            "INV-8842",
        ),
    ],
)
def test_extract_invoice_number_from_explicit_label(
    text: str,
    expected_number: str,
) -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text=text,
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = extractor.extract_invoice_number(extracted_text)

    assert result == expected_number


def test_extract_invoice_number_near_payment_reference() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="""
        RECHNUNG
        Bitte bei Zahlung angeben
        Frigotechnik, Schillerstraße 49
        0808363
        """,
        page_count=1,
        source_file=Path("frigotechnik.pdf"),
    )

    result = extractor.extract_invoice_number(extracted_text)

    assert result == "0808363"


def test_raise_error_when_invoice_number_is_missing() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="Rechnung ohne erkennbare Nummer",
        page_count=1,
        source_file=Path("unknown.pdf"),
    )

    with pytest.raises(
        ValueError,
        match="Invoice number could not be extracted",
    ):
        extractor.extract_invoice_number(extracted_text)

def test_extract_supplier_from_explicit_label() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="Firma: Bosch GmbH",
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = extractor.extract_supplier(extracted_text)

    assert result == "Bosch GmbH"

def test_extract_supplier_from_company_name() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="""
        RECHNUNG

        Nole Service GmbH
        Hermannstraße 4
        73033 Göppingen

        Frigotechnik Handels-GmbH, Schillerstraße 49
        """,
        page_count=1,
        source_file=Path("frigotechnik.pdf"),
    )

    result = extractor.extract_supplier(extracted_text)

    assert result == "Frigotechnik Handels-GmbH"

def test_raise_error_when_supplier_is_missing() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="Rechnung ohne erkennbare Lieferantenangabe",
        page_count=1,
        source_file=Path("unknown.pdf"),
    )

    with pytest.raises(
        ValueError,
        match="Supplier could not be extracted",
    ):
        extractor.extract_supplier(extracted_text)


@pytest.mark.parametrize(
    ("text", "expected_amount"),
    [
        (
            "Rechnungsbetrag EUR 698,78",
            Decimal("698.78"),
        ),
        (
            "Gesamtbetrag: 1.250,50 EUR",
            Decimal("1250.50"),
        ),
        (
            "Endbetrag 1250.50 EUR",
            Decimal("1250.50"),
        ),
        (
            "Bruttobetrag: EUR 2.499,99",
            Decimal("2499.99"),
        ),
    ],
)
def test_extract_amount_from_total_line(
    text: str,
    expected_amount: Decimal,
) -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text=text,
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = extractor.extract_amount(extracted_text)

    assert result == expected_amount

def test_extract_amount_from_following_line() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="""
        Gesamtbetrag
        1.250,50 EUR
        """,
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = extractor.extract_amount(extracted_text)

    assert result == Decimal("1250.50")

def test_extract_invoice_total_instead_of_net_and_tax() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="""
        Nettobetrag EUR 587,21
        MwSt 19,0 % EUR 111,57
        Rechnungsbetrag EUR 698,78
        """,
        page_count=1,
        source_file=Path("frigotechnik.pdf"),
    )

    result = extractor.extract_amount(extracted_text)

    assert result == Decimal("698.78")

def test_raise_error_when_invoice_amount_is_missing() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="Rechnung ohne erkennbare Gesamtsumme",
        page_count=1,
        source_file=Path("unknown.pdf"),
    )

    with pytest.raises(
        ValueError,
        match="Invoice amount could not be extracted",
    ):
        extractor.extract_amount(extracted_text)

@pytest.mark.parametrize(
    ("text", "expected_date"),
    [
        (
            "Datum: 12.06.26",
            date(2026, 6, 12),
        ),
        (
            "Rechnungsdatum: 12.06.2026",
            date(2026, 6, 12),
        ),
        (
            "Belegdatum 2026-06-12",
            date(2026, 6, 12),
        ),
        (
            "Invoice Date: 12/06/2026",
            date(2026, 6, 12),
        ),
    ],
)
def test_extract_invoice_date_from_labeled_line(
    text: str,
    expected_date: date,
) -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text=text,
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = extractor.extract_invoice_date(extracted_text)

    assert result == expected_date#

def test_extract_invoice_date_from_following_line() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="""
        Rechnungsdatum
        12.06.2026
        """,
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    result = extractor.extract_invoice_date(extracted_text)

    assert result == date(2026, 6, 12)

def test_raise_error_when_invoice_date_is_missing() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="Rechnung ohne erkennbares Datum",
        page_count=1,
        source_file=Path("unknown.pdf"),
    )

    with pytest.raises(
        ValueError,
        match="Invoice date could not be extracted",
    ):
        extractor.extract_invoice_date(extracted_text)
def test_extract_invoice() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="""
        Rechnungsnummer: RE-2026-001

        Bosch GmbH

        Rechnungsdatum: 10.07.2026

        Rechnungsbetrag EUR 1250,50
        """,
        page_count=1,
        source_file=Path("invoice.pdf"),
    )

    invoice = extractor.extract(extracted_text)

    assert invoice.document_number == "RE-2026-001"
    assert invoice.supplier == "Bosch GmbH"
    assert invoice.document_date == date(2026, 7, 10)
    assert invoice.amount == Decimal("1250.50")
    assert invoice.pdf_path == Path("invoice.pdf")


def test_extract_invoice_number_from_spaced_invoice_heading() -> None:
    extractor = InvoiceExtractor()

    extracted_text = ExtractedText(
        text="R E C H N U N G Nr. S5 - 5406341",
        page_count=1,
        source_file=Path("kaelberer.pdf"),
    )

    result = extractor.extract_invoice_number(extracted_text)

    assert result == "S5-5406341"
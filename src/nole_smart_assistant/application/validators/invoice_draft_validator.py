import re

from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft

from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)


class InvoiceDraftValidator:
    """Validates extracted invoice draft fields."""

    _FORBIDDEN_NUMBER_WORDS = (
        "zahlbetrag",
        "kundennummer",
        "kundennr",
        "vorgangsnummer",
        "bestellnummer",
        "auftragsnummer",
        "lieferscheinnummer",
        "iban",
        "telefon",
        "datum",
        "eur",
    )

    def validate(
            self,
            draft: InvoiceDraft,
    ) -> InvoiceValidationResult:
        missing_fields = draft.missing_fields()
        invalid_fields: list[str] = []

        if (
                draft.document_number is not None
                and not self._is_valid_invoice_number(draft.document_number)
        ):
            invalid_fields.append("document_number")

        if (
                draft.supplier is not None
                and not self._is_valid_supplier(draft.supplier)
        ):
            invalid_fields.append("supplier")

        if (
                draft.amount is not None
                and draft.amount <= 0
        ):
            invalid_fields.append("amount")

        return InvoiceValidationResult(
            missing_fields=missing_fields,
            invalid_fields=invalid_fields,
        )

    def is_valid(self, draft: InvoiceDraft) -> bool:
        return self.validate(draft).is_valid()

    def _is_valid_invoice_number(
        self,
        value: str | None,
    ) -> bool:
        if value is None:
            return False

        normalized = " ".join(value.split()).strip()

        if len(normalized) < 4 or len(normalized) > 40:
            return False

        if re.search(r"\d", normalized) is None:
            return False

        lower_value = normalized.casefold()

        if any(
            forbidden_word in lower_value
            for forbidden_word in self._FORBIDDEN_NUMBER_WORDS
        ):
            return False

        # Reject a plain German postal code.
        if re.fullmatch(r"\d{5}", normalized):
            return False

        # Reject values containing too many separate words.
        if len(normalized.split()) > 3:
            return False

        # Allow letters, digits and common invoice-number separators.
        if re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9./_-]*",
            normalized,
        ) is None:
            return False

        return True

    @staticmethod
    def _is_valid_supplier(value: str | None) -> bool:
        if value is None:
            return False

        normalized = " ".join(value.split()).strip()

        if len(normalized) < 3 or len(normalized) > 120:
            return False

        if "http://" in normalized.casefold():
            return False

        if "https://" in normalized.casefold():
            return False

        if "www." in normalized.casefold():
            return False

        return True
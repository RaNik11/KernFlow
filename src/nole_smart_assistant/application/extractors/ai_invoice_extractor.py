import json
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.infrastructure.ai.ai_client import AiClient
from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)


class AiInvoiceExtractor:
    """Converts a structured AI JSON response into an InvoiceDraft."""

    def improve_draft(
            self,
            extracted_text: ExtractedText,
            current_draft: InvoiceDraft,
            validation_result: InvoiceValidationResult,
    ) -> InvoiceDraft:
        """
        Recheck all invoice fields with AI.

        When the user explicitly requests an AI review, every non-empty
        AI value may replace the current rule-based value, even when the
        current draft was previously considered valid.
        """
        ai_draft = self.extract_draft(extracted_text)

        return InvoiceDraft(
            pdf_path=current_draft.pdf_path,
            document_number=(
                ai_draft.document_number
                if ai_draft.document_number is not None
                else current_draft.document_number
            ),
            description=(
                ai_draft.description
                if ai_draft.description is not None
                else current_draft.description
            ),
            document_date=(
                ai_draft.document_date
                if ai_draft.document_date is not None
                else current_draft.document_date
            ),
            supplier=(
                ai_draft.supplier
                if ai_draft.supplier is not None
                else current_draft.supplier
            ),
            amount=(
                ai_draft.amount
                if ai_draft.amount is not None
                else current_draft.amount
            ),
        )

    def __init__(self, client: AiClient) -> None:
        self._client = client

    def extract_draft(
        self,
        extracted_text: ExtractedText,
    ) -> InvoiceDraft:
        raw_result = self._client.extract_invoice(
            extracted_text.text,
        )

        result = self._parse_result(raw_result)

        return InvoiceDraft(
            pdf_path=extracted_text.source_file,
            document_number=self._parse_optional_string(
                result.get("document_number"),
            ),
            description=self._parse_optional_string(
                result.get("description"),
            ),
            document_date=self._parse_date(
                result.get("document_date"),
            ),
            supplier=self._parse_optional_string(
                result.get("supplier"),
            ),
            amount=self._parse_amount(
                result.get("amount"),
            ),
        )

    @staticmethod
    def _parse_result(
        raw_result: str | dict[str, Any],
    ) -> dict[str, Any]:
        if isinstance(raw_result, dict):
            return raw_result

        try:
            parsed = json.loads(raw_result)
        except json.JSONDecodeError as error:
            raise ValueError(
                "AI response is not valid JSON."
            ) from error

        if not isinstance(parsed, dict):
            raise ValueError(
                "AI response must be a JSON object."
            )

        return parsed

    @staticmethod
    def _parse_optional_string(
        value: Any,
    ) -> str | None:
        if value is None:
            return None

        normalized = str(value).strip()

        return normalized or None

    @staticmethod
    def _parse_date(
        value: Any,
    ) -> date | None:
        if value is None:
            return None

        try:
            return date.fromisoformat(
                str(value).strip(),
            )
        except ValueError:
            return None

    @staticmethod
    def _parse_amount(
        value: Any,
    ) -> Decimal | None:
        if value is None:
            return None

        normalized = (
            str(value)
            .strip()
            .replace(" ", "")
            .replace(",", ".")
        )

        try:
            return Decimal(normalized)
        except InvalidOperation:
            return None
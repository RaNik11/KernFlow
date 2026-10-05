import json
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any
import logging
from nole_smart_assistant.infrastructure.ai.invoice_ai_context_builder import (
    InvoiceAiContextBuilder,
)

from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)
from nole_smart_assistant.infrastructure.ai.ai_client import AiClient
from nole_smart_assistant.infrastructure.ai.ai_result_cache import (
    AiResultCache,
)

logger = logging.getLogger(__name__)
class AiInvoiceExtractor:
    """Converts a structured AI response into an InvoiceDraft."""

    def __init__(
        self,
        client: AiClient,
        cache: AiResultCache | None = None,
    ) -> None:
        self._client = client
        self._cache = cache
        self._last_result_from_cache = False
        self._context_builder = InvoiceAiContextBuilder()

    @property
    def last_result_from_cache(self) -> bool:
        return self._last_result_from_cache

    def improve_draft(
        self,
        extracted_text: ExtractedText,
        current_draft: InvoiceDraft,
        validation_result: InvoiceValidationResult,
    ) -> InvoiceDraft:
        """
        Recheck all invoice fields with AI.

        Every non-empty AI value may replace the current rule-based
        value, even when the current value was previously considered
        valid.
        """
        ai_draft = self.extract_draft(
            extracted_text,
        )

        return InvoiceDraft(
            pdf_path=current_draft.pdf_path,
            document_number=(
                ai_draft.document_number
                if ai_draft.document_number is not None
                else current_draft.document_number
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
            description=(
                ai_draft.description
                if ai_draft.description is not None
                else current_draft.description
            ),
            amount=(
                ai_draft.amount
                if ai_draft.amount is not None
                else current_draft.amount
            ),
        )

    def extract_draft(
        self,
        extracted_text: ExtractedText,
    ) -> InvoiceDraft:
        result = self._load_or_extract_result(
            extracted_text,
        )

        return InvoiceDraft(
            pdf_path=extracted_text.source_file,
            document_number=self._parse_optional_string(
                result.get("document_number"),
            ),
            document_date=self._parse_date(
                result.get("document_date"),
            ),
            supplier=self._parse_optional_string(
                result.get("supplier"),
            ),
            description=self._parse_optional_string(
                result.get("description"),
            ),
            amount=self._parse_amount(
                result.get("amount"),
            ),
        )

    def _load_or_extract_result(
            self,
            extracted_text: ExtractedText,
    ) -> dict[str, Any]:
        self._last_result_from_cache = False

        if self._cache is not None:
            cached_result = self._cache.get(
                extracted_text.source_file,
            )

            if cached_result is not None:
                self._last_result_from_cache = True

                logger.info(
                    "AI cache hit: %s",
                    extracted_text.source_file.name,
                )

                return cached_result

        context = self._context_builder.build(
            extracted_text.text,
        )

        raw_result = self._client.extract_invoice(
            context,
        )

        result = self._parse_result(
            raw_result,
        )

        if self._cache is not None:
            self._cache.set(
                extracted_text.source_file,
                result,
            )

            logger.info(
                "AI cache saved: %s",
                extracted_text.source_file.name,
            )
            logger.info(
                "OCR length: %d → AI context: %d Zeichen",
                len(extracted_text.text),
                len(context),
            )

        return result

    @staticmethod
    def _parse_result(
        raw_result: str | dict[str, Any],
    ) -> dict[str, Any]:
        if isinstance(raw_result, dict):
            return raw_result

        try:
            parsed = json.loads(
                raw_result,
            )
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
            return Decimal(
                normalized,
            )
        except InvalidOperation:
            return None


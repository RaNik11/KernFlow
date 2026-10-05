from dataclasses import dataclass

from nole_smart_assistant.domain.models.extracted_text import (
    ExtractedText,
)
from nole_smart_assistant.domain.models.invoice_draft import (
    InvoiceDraft,
)
from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)


@dataclass(frozen=True)
class DocumentReview:
    extracted_text: ExtractedText
    draft: InvoiceDraft
    validation: InvoiceValidationResult
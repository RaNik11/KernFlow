from PySide6.QtCore import QObject, Signal, Slot

from nole_smart_assistant.application.extractors.ai_invoice_extractor import (
    AiInvoiceExtractor,
)
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)


class AiWorker(QObject):
    """Runs invoice AI processing outside the main UI thread."""

    finished = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        ai_extractor: AiInvoiceExtractor,
        extracted_text: ExtractedText,
        current_draft: InvoiceDraft,
        validation_result: InvoiceValidationResult,
    ) -> None:
        super().__init__()

        self._ai_extractor = ai_extractor
        self._extracted_text = extracted_text
        self._current_draft = current_draft
        self._validation_result = validation_result

    @Slot()
    def run(self) -> None:
        try:
            improved_draft = self._ai_extractor.improve_draft(
                extracted_text=self._extracted_text,
                current_draft=self._current_draft,
                validation_result=self._validation_result,
            )
        except Exception as error:
            self.failed.emit(str(error))
            return

        self.finished.emit(improved_draft)
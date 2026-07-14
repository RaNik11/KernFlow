from nole_smart_assistant.application.normalizers.text_normalizer import (
    TextNormalizer,
)
from nole_smart_assistant.domain.enums.document_type import DocumentType
from nole_smart_assistant.domain.models.extracted_text import ExtractedText


class DocumentClassifier:
    """Determines the document type based on extracted text."""

    def __init__(
        self,
        normalizer: TextNormalizer | None = None,
    ) -> None:
        self._normalizer = normalizer or TextNormalizer()

    def classify(
        self,
        extracted_text: ExtractedText,
    ) -> DocumentType:
        normalized_text = self._normalizer.normalize(
            extracted_text.text
        )

        text = normalized_text.casefold()

        if "rechnung" in text:
            return DocumentType.INVOICE

        if "angebot" in text:
            return DocumentType.OFFER

        if "lieferschein" in text:
            return DocumentType.DELIVERY_NOTE

        if "vertrag" in text:
            return DocumentType.CONTRACT

        raise ValueError("Unsupported document type.")
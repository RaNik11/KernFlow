from typing import Any

from nole_smart_assistant.infrastructure.ai.ai_client import AiClient


class MockAiClient(AiClient):
    """Temporary AI implementation for local development."""

    def extract_invoice(
        self,
        text: str,
    ) -> str:
        return """
        {
            "document_number": "0808363",
            "document_date": "2026-06-12",
            "supplier": "Frigotechnik Handels-GmbH",
            "amount": "698.78"
        }
        """
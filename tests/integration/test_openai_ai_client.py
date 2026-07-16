import os

from dotenv import load_dotenv

from nole_smart_assistant.infrastructure.ai.openai_ai_client import (
    OpenAIAiClient,
)


load_dotenv()


def test_openai_ai_client_extracts_invoice_data() -> None:
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not found in .env")

    client = OpenAIAiClient(api_key=api_key)

    text = """
    Rechnung

    Lieferant: Mustertechnik GmbH
    Rechnungsnummer: RE-2026-0015
    Rechnungsdatum: 15.07.2026
    Gesamtbetrag: 1.249,90 EUR
    """

    result = client.extract_invoice(text)

    print(result)

    assert result["document_number"] == "RE-2026-0015"
    assert result["document_date"] == "2026-07-15"
    assert result["supplier"] == "Mustertechnik GmbH"
    assert result["amount"] == "1249.90"
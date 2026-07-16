import json
import logging
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI,
    RateLimitError,
)

from nole_smart_assistant.infrastructure.ai.ai_client import AiClient


logger = logging.getLogger(__name__)


class OpenAIAiClient(AiClient):
    """OpenAI implementation for extracting invoice fields."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-5.6",
        timeout: float = 30.0,
    ) -> None:
        if not api_key:
            raise ValueError("OpenAI API key must not be empty.")

        self._model = model
        self._client = OpenAI(
            api_key=api_key,
            timeout=timeout,
        )

    def extract_invoice(self, text: str) -> dict[str, Any]:
        if not text.strip():
            raise ValueError("Document text must not be empty.")

        try:
            response = self._client.responses.create(
                model=self._model,
                instructions=(
                    "You extract accounting data from German invoices. "
                    "Return only one valid JSON object. "
                    "Do not use Markdown, explanations or comments. "
                    "Use null when a value cannot be determined. "
                    "Do not invent any values."
                ),
                input=(
                    "Extract the following invoice fields:\n"
                    "\n"
                    "- document_number: invoice number as a string or null\n"
                    "- document_date: invoice date in YYYY-MM-DD format or null\n"
                    "- supplier: supplier company name as a string or null\n"
                    "- amount: final gross invoice amount as a decimal string "
                    "using a dot as decimal separator, or null\n"
                    "- description: a concise German description of the "
                    "purchased products or services, or null\n"
                    "\n"
                    "Rules for description:\n"
                    "- Return ONLY the most important German product or service nouns.\n"
                    "- Maximum 4 words.\n"
                    "- Separate multiple words with commas.\n"
                    "- Use singular nouns whenever possible.\n"
                    "- Keep only the core product or service names.\n"
                    "- Remove adjectives, dimensions, sizes, colors, brands and marketing text.\n"
                    "- Remove numbers, measurements (mm, cm, m, kg, l), article numbers and model names.\n"
                    '- Remove words such as "für", "mit", "inkl.", "Set" and "Stück".\n'
                    "- Do not return complete product titles.\n"
                    "- Do not summarize into generic categories.\n"
                    "- Prefer the actual product or material names found in the invoice.\n"
                    "- Do not invent products or services.\n"
                    "- Return null if no meaningful product or service can be identified.\n"
                    "\n"
                    "Examples:\n"
                    '"300-mm-Verlängerung für Lochsägen mit Arretier-Mechanismus" -> "Verlängerung,Lochsäge"\n'
                    '"Starkstromkabel NYY-J 3x1,5" -> "Starkstromkabel"\n'
                    '"Steuerleitung YSLY-JZ" -> "Steuerleitung"\n'
                    '"Rohr DN50 mit Fitting" -> "Rohr,Fitting"\n'
                    '"Microsoft 365 Business Standard" -> "Softwarelizenz"\n'
                    '"Mobilfunk Business Tarif" -> "Mobilfunkvertrag"\n'
                    "\n"
                    "Expected JSON structure:\n"
                    "{\n"
                    '  "document_number": "string or null",\n'
                    '  "document_date": "YYYY-MM-DD or null",\n'
                    '  "supplier": "string or null",\n'
                    '  "amount": "decimal string or null",\n'
                    '  "description": "string or null"\n'
                    "}\n"
                    "\n"
                    f"Document text:\n{text}"
                ),
            )

            output_text = response.output_text.strip()

            if not output_text:
                raise RuntimeError("OpenAI returned an empty response.")

            result = json.loads(output_text)

            if not isinstance(result, dict):
                raise RuntimeError(
                    "OpenAI response is not a JSON object."
                )

            return {
                "document_number": result.get("document_number"),
                "document_date": result.get("document_date"),
                "supplier": result.get("supplier"),
                "amount": result.get("amount"),
                "description": result.get("description"),
            }

        except json.JSONDecodeError as exc:
            logger.error("OpenAI returned invalid JSON.")
            raise RuntimeError(
                "OpenAI returned invalid JSON."
            ) from exc

        except APITimeoutError as exc:
            logger.error("OpenAI request timed out.")
            raise RuntimeError(
                "OpenAI request timed out."
            ) from exc

        except RateLimitError as exc:
            logger.error("OpenAI rate limit or quota exceeded.")
            raise RuntimeError(
                "OpenAI rate limit or quota exceeded."
            ) from exc

        except APIConnectionError as exc:
            logger.error("Could not connect to OpenAI.")
            raise RuntimeError(
                "Could not connect to OpenAI."
            ) from exc

        except APIStatusError as exc:
            logger.error(
                "OpenAI API returned status code %s.",
                exc.status_code,
            )
            raise RuntimeError(
                f"OpenAI API error: HTTP {exc.status_code}"
            ) from exc
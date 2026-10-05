from __future__ import annotations

import json
import os
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv
from openai import OpenAI

from nole_smart_assistant.infrastructure.pdf.ai_pdf_reader import (
    AiPdfReader,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _find_test_pdf() -> Path:
    matches = list(
        PROJECT_ROOT.rglob("Angebot 139890.pdf")
    )

    assert matches, (
        "Angebot 139890.pdf was not found inside:\n"
        f"{PROJECT_ROOT}"
    )

    assert len(matches) == 1, (
        "Multiple Angebot 139890.pdf files found:\n"
        + "\n".join(
            str(path)
            for path in matches
        )
    )

    return matches[0]


def _extract_json(raw_text: str) -> dict:
    text = raw_text.strip()

    if text.startswith("```"):
        lines = text.splitlines()

        if lines:
            lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        text = "\n".join(lines).strip()

    return json.loads(text)


def test_ai_pdf_reader_reads_structured_positions() -> None:
    env_path = PROJECT_ROOT / ".env"

    assert env_path.exists(), (
        f".env file does not exist: {env_path}"
    )

    load_dotenv(
        dotenv_path=env_path,
        override=True,
    )

    api_key = os.getenv(
        "OPENAI_API_KEY"
    )

    assert api_key, (
        f"OPENAI_API_KEY is missing in: {env_path}"
    )

    test_pdf = _find_test_pdf()

    print()
    print("PDF:", test_pdf)

    client = OpenAI(
        api_key=api_key,
    )

    reader = AiPdfReader(
        client=client,
    )

    instruction = """
Analyze the complete PDF visually and textually.

This is a supplier offer.

Extract ONLY the offered article rows.

Return ONLY valid JSON.
No markdown.
No explanation.
No introductory text.

Preserve all identifiers and numbers exactly as visible.

For every offered article return:

- page
- oz
- position_number
- article_number
- description
- quantity
- unit
- unit_price
- total_price

Important rules:

1. Read the complete PDF, including visual content that is not present
   in the native PDF text layer.

2. OZ is the dotted position identifier such as:
   04.03.02.0060

3. Never invent an OZ.

4. If multiple article rows visually belong to the same OZ,
   each article row may contain the same OZ.

5. If an article row has no safely identifiable OZ,
   return oz as an empty string.

6. Do not calculate or modify prices.

7. Keep decimal formatting exactly as printed in the document.

Return exactly this structure:

{
  "positions": [
    {
      "page": 2,
      "oz": "04.03.02.0060",
      "position_number": "010",
      "article_number": "D10000245",
      "description": "visible description",
      "quantity": "130",
      "unit": "m²",
      "unit_price": "33,00",
      "total_price": "4.290,00"
    }
  ]
}
""".strip()

    started = perf_counter()

    raw_result = reader.read(
        test_pdf,
        instruction=instruction,
    )

    elapsed = (
        perf_counter()
        - started
    )

    print()
    print("=" * 120)
    print("AI STRUCTURED PDF RESULT")
    print("=" * 120)
    print(raw_result)
    print("=" * 120)
    print(
        f"Elapsed: {elapsed:.2f} s"
    )
    print("=" * 120)

    payload = _extract_json(
        raw_result
    )

    positions = payload[
        "positions"
    ]

    assert positions

    by_oz: dict[
        str,
        list[dict],
    ] = {}

    for position in positions:
        oz = str(
            position.get("oz")
            or ""
        )

        if oz:
            by_oz.setdefault(
                oz,
                [],
            ).append(
                position
            )

    assert "04.03.01.0010" in by_oz
    assert "04.03.02.0060" in by_oz
    assert "04.03.03.0090" in by_oz

    position_0060 = by_oz[
        "04.03.02.0060"
    ][0]

    assert (
        position_0060[
            "position_number"
        ]
        == "010"
    )

    assert (
        position_0060[
            "article_number"
        ]
        == "D10000245"
    )

    assert (
        position_0060[
            "quantity"
        ]
        == "130"
    )

    assert (
        position_0060[
            "unit_price"
        ]
        == "33,00"
    )

    assert (
        position_0060[
            "total_price"
        ]
        == "4.290,00"
    )

    print()
    print(
        "Positions:",
        len(positions),
    )

    print(
        "Positions with OZ:",
        sum(
            1
            for position in positions
            if position.get("oz")
        ),
    )
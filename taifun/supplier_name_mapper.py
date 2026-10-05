from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Final

import nole_smart_assistant


_SUPPLIER_ALIASES_FILE: Final[Path] = (
    Path(nole_smart_assistant.__file__).resolve().parent
    / "config"
    / "supplier_aliases.json"
)


def _normalize_supplier_name(value: str) -> str:
    normalized_value = unicodedata.normalize(
        "NFKC",
        value,
    )

    return " ".join(
        normalized_value
        .strip()
        .casefold()
        .split()
    )


@lru_cache(maxsize=1)
def _load_supplier_aliases() -> dict[str, str]:
    if not _SUPPLIER_ALIASES_FILE.is_file():
        raise FileNotFoundError(
            "Die Lieferanten-Aliasdatei wurde nicht gefunden: "
            f"{_SUPPLIER_ALIASES_FILE}"
        )

    try:
        raw_content = _SUPPLIER_ALIASES_FILE.read_text(
            encoding="utf-8",
        )
        loaded_aliases = json.loads(raw_content)
    except json.JSONDecodeError as error:
        raise ValueError(
            "Die Lieferanten-Aliasdatei enthält ungültiges JSON: "
            f"{_SUPPLIER_ALIASES_FILE}"
        ) from error

    if not isinstance(loaded_aliases, dict):
        raise ValueError(
            "Die Lieferanten-Aliasdatei muss ein JSON-Objekt enthalten."
        )

    normalized_aliases: dict[str, str] = {}

    for pdf_supplier_name, taifun_supplier_name in loaded_aliases.items():
        if not isinstance(pdf_supplier_name, str):
            raise ValueError(
                "Jeder Lieferantenname in der Aliasdatei muss Text sein."
            )

        if not isinstance(taifun_supplier_name, str):
            raise ValueError(
                "Jeder TAIFUN-Suchname in der Aliasdatei muss Text sein."
            )

        cleaned_pdf_supplier_name = pdf_supplier_name.strip()
        cleaned_taifun_supplier_name = taifun_supplier_name.strip()

        if not cleaned_pdf_supplier_name:
            raise ValueError(
                "Ein Lieferantenname in der Aliasdatei ist leer."
            )

        if not cleaned_taifun_supplier_name:
            raise ValueError(
                "Ein TAIFUN-Suchname in der Aliasdatei ist leer."
            )

        normalized_aliases[
            _normalize_supplier_name(cleaned_pdf_supplier_name)
        ] = cleaned_taifun_supplier_name

    return normalized_aliases


def get_taifun_supplier_search_name(
    supplier_name: str,
) -> str:
    cleaned_supplier_name = supplier_name.strip()

    if not cleaned_supplier_name:
        raise ValueError(
            "Der Lieferantenname ist leer."
        )

    normalized_supplier_name = _normalize_supplier_name(
        cleaned_supplier_name,
    )

    for supplier_alias, taifun_search_name in (
        _load_supplier_aliases().items()
    ):
        if supplier_alias in normalized_supplier_name:
            return taifun_search_name

    return cleaned_supplier_name.split(maxsplit=1)[0]
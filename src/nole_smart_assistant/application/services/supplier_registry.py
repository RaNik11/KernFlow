from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path


_SUPPLIERS_FILE = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "suppliers.json"
)

_FALLBACK_MAX_LENGTH = 35


def get_supplier_short_name(
    supplier_name: str,
) -> str:
    supplier = _find_supplier(
        supplier_name,
    )

    if supplier is not None:
        short_name = str(
            supplier.get("short_name", ""),
        ).strip()

        if short_name:
            return short_name

    return _build_fallback_name(
        supplier_name,
    )


def get_taifun_supplier_search_name(
    supplier_name: str,
) -> str:
    supplier = _find_supplier(
        supplier_name,
    )

    if supplier is not None:
        taifun_search = str(
            supplier.get("taifun_search", ""),
        ).strip()

        if taifun_search:
            return taifun_search

        short_name = str(
            supplier.get("short_name", ""),
        ).strip()

        if short_name:
            return short_name

    return _build_fallback_name(
        supplier_name,
    )


def _find_supplier(
    supplier_name: str,
) -> dict | None:
    normalized_input = _normalize_supplier_name(
        supplier_name,
    )

    if not normalized_input:
        return None

    suppliers = _load_suppliers()

    for supplier in suppliers.values():
        aliases = supplier.get(
            "aliases",
            [],
        )

        candidates = [
            supplier.get("short_name", ""),
            supplier.get("taifun_search", ""),
            *aliases,
        ]

        for candidate in candidates:
            if not isinstance(candidate, str):
                continue

            normalized_candidate = (
                _normalize_supplier_name(
                    candidate,
                )
            )

            if (
                normalized_candidate
                and normalized_candidate
                == normalized_input
            ):
                return supplier

    return None


def _load_suppliers() -> dict[str, dict]:
    if not _SUPPLIERS_FILE.is_file():
        return {}

    try:
        with _SUPPLIERS_FILE.open(
            "r",
            encoding="utf-8",
        ) as file:
            data = json.load(file)
    except (
        OSError,
        json.JSONDecodeError,
    ):
        return {}

    if not isinstance(data, dict):
        return {}

    result: dict[str, dict] = {}

    for key, value in data.items():
        if not isinstance(key, str):
            continue

        if not isinstance(value, dict):
            continue

        result[key] = value

    return result


def _normalize_supplier_name(
    value: str,
) -> str:
    if not value:
        return ""

    normalized = value.casefold()

    replacements = {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "ß": "ss",
    }

    for source, target in replacements.items():
        normalized = normalized.replace(
            source,
            target,
        )

    normalized = unicodedata.normalize(
        "NFKD",
        normalized,
    )

    normalized = "".join(
        char
        for char in normalized
        if not unicodedata.combining(char)
    )

    normalized = re.sub(
        r"[^a-z0-9]+",
        " ",
        normalized,
    )

    normalized = re.sub(
        r"\s+",
        " ",
        normalized,
    )

    return normalized.strip()


def _build_fallback_name(
    supplier_name: str,
) -> str:
    value = supplier_name.strip()

    if not value:
        return ""

    replacements = {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "Ä": "Ae",
        "Ö": "Oe",
        "Ü": "Ue",
        "ß": "ss",
    }

    for source, target in replacements.items():
        value = value.replace(
            source,
            target,
        )

    legal_forms = (
        r"\bgmbh\b",
        r"\bmbh\b",
        r"\bag\b",
        r"\bkg\b",
        r"\bug\b",
        r"\bhaftungsbeschraenkt\b",
        r"\bco\b",
        r"\bholding\b",
    )

    for pattern in legal_forms:
        value = re.sub(
            pattern,
            " ",
            value,
            flags=re.IGNORECASE,
        )

    value = re.sub(
        r"&",
        " ",
        value,
    )

    value = re.sub(
        r"[^A-Za-z0-9]+",
        "_",
        value,
    )

    value = re.sub(
        r"_+",
        "_",
        value,
    )

    value = value.strip("_")

    if not value:
        return ""

    return value[
        :_FALLBACK_MAX_LENGTH
    ].rstrip("_")
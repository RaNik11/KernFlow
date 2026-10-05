import pytest

from nole_smart_assistant.application.services.supplier_registry import (
    get_supplier_short_name,
    get_taifun_supplier_search_name,
)


@pytest.mark.parametrize(
    (
        "supplier_name",
        "expected_short_name",
        "expected_taifun_search",
    ),
    [
        (
            "Adolf Würth GmbH & Co. KG",
            "Würth",
            "Würth",
        ),
        (
            "ADOLF WÜRTH GMBH & CO. KG",
            "Würth",
            "Würth",
        ),
        (
            "Adolf Wuerth GmbH & Co. KG",
            "Würth",
            "Würth",
        ),
        (
            "Amazon Business EU S.à r.l.",
            "Amazon",
            "Amazon",
        ),
        (
            "Münzinger + Frieser Holding GmbH",
            "Münzinger",
            "Münzinger",
        ),
        (
            "Frigotechnik Handels-GmbH",
            "Frigotechnik",
            "Frigotechnik",
        ),
        (
            "Penka GmbH",
            "Penka",
            "Penka",
        ),
        (
            "Walter Bösch GmbH & Co KG",
            "Bösch",
            "Bösch",
        ),
        (
            "Walter Boesch GmbH & Co KG",
            "Bösch",
            "Bösch",
        ),
    ],
)
def test_known_supplier_mapping(
    supplier_name: str,
    expected_short_name: str,
    expected_taifun_search: str,
) -> None:
    assert (
        get_supplier_short_name(
            supplier_name,
        )
        == expected_short_name
    )

    assert (
        get_taifun_supplier_search_name(
            supplier_name,
        )
        == expected_taifun_search
    )


def test_unknown_supplier_uses_safe_fallback() -> None:
    supplier_name = (
        "Super Mega Lüftungstechnik GmbH & Co. KG"
    )

    short_name = get_supplier_short_name(
        supplier_name,
    )

    taifun_search = get_taifun_supplier_search_name(
        supplier_name,
    )

    assert short_name
    assert len(short_name) <= 35
    assert "GmbH" not in short_name
    assert "KG" not in short_name
    assert " " not in short_name

    assert taifun_search == short_name


def test_empty_supplier_returns_empty_string() -> None:
    assert get_supplier_short_name("") == ""
    assert get_taifun_supplier_search_name("") == ""
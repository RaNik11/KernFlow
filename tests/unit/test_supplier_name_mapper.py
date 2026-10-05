import pytest

from taifun.supplier_name_mapper import (
    get_taifun_supplier_search_name,
)


@pytest.mark.parametrize(
    ("supplier_name", "expected_search_name"),
    [
        (
            "Adolf Würth GmbH & Co. KG",
            "Würth",
        ),
        (
            "ADOLF WÜRTH GMBH & CO. KG",
            "Würth",
        ),
        (
            "Adolf Wuerth GmbH & Co. KG",
            "Würth",
        ),
        (
            "Amazon Business EU S.à r.l.",
            "Amazon",
        ),
        (
            "Münzinger + Frieser Holding GmbH",
            "Münzinger",
        ),
    ],
)
def test_get_taifun_supplier_search_name(
    supplier_name: str,
    expected_search_name: str,
) -> None:
    result = get_taifun_supplier_search_name(
        supplier_name,
    )

    assert result == expected_search_name


def test_get_taifun_supplier_search_name_rejects_empty_name() -> None:
    with pytest.raises(
        ValueError,
        match="Der Lieferantenname ist leer.",
    ):
        get_taifun_supplier_search_name("   ")
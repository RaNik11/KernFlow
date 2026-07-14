from nole_smart_assistant.application.normalizers.text_normalizer import (
    TextNormalizer,
)


def test_normalize_spaced_invoice_word() -> None:
    normalizer = TextNormalizer()

    result = normalizer.normalize("R E C H N U N G")

    assert result == "RECHNUNG"


def test_normalize_spaced_invoice_header_with_number() -> None:
    normalizer = TextNormalizer()

    result = normalizer.normalize(
        "R E C H N U N G Nr. S5 - 5406341"
    )

    assert result == "RECHNUNG Nr. S5 - 5406341"


def test_normalize_multiple_spaces() -> None:
    normalizer = TextNormalizer()

    result = normalizer.normalize("Helmut    Kälberer   GmbH")

    assert result == "Helmut Kälberer GmbH"
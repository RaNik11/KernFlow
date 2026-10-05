from __future__ import annotations

from pathlib import Path

import pytest

from nole_smart_assistant.application.services.offer_structure_detector import (
    OfferStructure,
    OfferStructureDetector,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "data" / "input"


REAL_OFFERS = (
    (
        "20260618_2000604317_PDF_0001.PDF",
        OfferStructure.FLAT_POSITION_TABLE,
    ),
    (
        "OPP19903.pdf",
        OfferStructure.HIERARCHICAL_COMPONENT,
    ),
    (
        "PuM_10_613331-1_1_1.pdf",
        OfferStructure.LV_GROUP_WITH_ARTICLES,
    ),
    (
        "A_98837703_01.PDF",
        OfferStructure.PRICE_SUMMARY,
    ),
    (
        "OPP20077(2).pdf",
        OfferStructure.COMPACT_COMPONENT,
    ),
    (
        "Angebot_IEA MIL-OPTICS_GmbH-Nagold_BOESCH.pdf",
        OfferStructure.EXPLICIT_LV_REFERENCE,
    ),
    (
        "OPP19942.pdf",
        OfferStructure.HIERARCHICAL_COMPONENT,
    ),
    (
        "Angebot-AN260267-6.pdf",
        OfferStructure.FLAT_POSITION_TABLE,
    ),
)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("filename", "expected_structure"),
    REAL_OFFERS,
)
def test_real_manufacturer_offer_structure(
    filename: str,
    expected_structure: OfferStructure,
) -> None:
    pdf_file = INPUT_DIR / filename

    assert pdf_file.is_file(), (
        f"Real manufacturer offer not found: {pdf_file}"
    )

    extracted_text = PdfReader().read(
        pdf_file
    )

    assert extracted_text.text.strip(), (
        f"PdfReader returned empty text: {pdf_file}"
    )

    result = OfferStructureDetector.detect(
        extracted_text.text
    )

    print()
    print("=" * 120)
    print(f"FILE:      {filename}")
    print(f"PAGES:     {extracted_text.page_count}")
    print(f"EXPECTED:  {expected_structure}")
    print(f"DETECTED:  {result.structure}")
    print()
    print("EVIDENCE:")

    if result.evidence:
        for evidence in result.evidence:
            print(f"  - {evidence}")
    else:
        print("  - NONE")

    print("=" * 120)

    assert result.structure == expected_structure, (
        f"\nWrong offer structure for {filename}\n"
        f"Expected: {expected_structure}\n"
        f"Detected: {result.structure}\n"
        f"Evidence: {result.evidence!r}"
    )


@pytest.mark.integration
def test_all_real_manufacturer_offer_structures_are_known() -> None:
    unknown_files: list[str] = []

    print()
    print("=" * 120)
    print("REAL MANUFACTURER OFFER STRUCTURE MATRIX")
    print("=" * 120)

    for filename, expected_structure in REAL_OFFERS:
        pdf_file = INPUT_DIR / filename

        assert pdf_file.is_file(), pdf_file

        extracted_text = PdfReader().read(
            pdf_file
        )

        result = OfferStructureDetector.detect(
            extracted_text.text
        )

        print(
            f"{filename:<55} "
            f"{result.structure.value:<30} "
            f"expected={expected_structure.value}"
        )

        if result.structure == OfferStructure.UNKNOWN:
            unknown_files.append(filename)

        assert result.structure == expected_structure

    print("=" * 120)

    assert not unknown_files, (
        "Unknown manufacturer offer structures:\n"
        + "\n".join(unknown_files)
    )
from __future__ import annotations

from pathlib import Path
import re

import pdfplumber
import pytest


ROOT = Path(__file__).resolve().parents[2]
PENKA_PDF = ROOT / "data" / "input" / "Angebot 139890.pdf"

# Typical four-level GAEB/Penka OZ as printed in the document UI/PDF.
OZ_PATTERN = re.compile(r"^\d{1,2}(?:\.\d{1,4}){3}$")


@pytest.mark.integration
def test_real_139890_find_oz_by_pdf_coordinates_read_only() -> None:
    print()
    print("=" * 150)
    print("PENKA 139890 -> PDF WORD COORDINATES / OZ DIAGNOSTIC")
    print("=" * 150)

    assert PENKA_PDF.is_file(), PENKA_PDF

    found_oz: list[tuple[int, str, float, float, float, float]] = []
    global_min_x: float | None = None

    with pdfplumber.open(PENKA_PDF) as pdf:
        print(f"Pages: {len(pdf.pages)}")

        for page_number, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(
                x_tolerance=1,
                y_tolerance=3,
                keep_blank_chars=False,
                use_text_flow=False,
            )

            if words:
                page_min_x = min(float(word["x0"]) for word in words)
                global_min_x = (
                    page_min_x
                    if global_min_x is None
                    else min(global_min_x, page_min_x)
                )
            else:
                page_min_x = -1.0

            page_oz = []

            for word in words:
                text = str(word["text"]).strip()

                if OZ_PATTERN.fullmatch(text):
                    item = (
                        page_number,
                        text,
                        float(word["x0"]),
                        float(word["top"]),
                        float(word["x1"]),
                        float(word["bottom"]),
                    )
                    page_oz.append(item)
                    found_oz.append(item)

            # First pages are enough to inspect the physical layout.
            if page_number <= 4:
                print()
                print("-" * 150)
                print(
                    f"PAGE {page_number} | "
                    f"size={page.width:.1f} x {page.height:.1f} | "
                    f"words={len(words)} | "
                    f"min_x={page_min_x:.2f}"
                )
                print("-" * 150)

                left_words = sorted(
                    (
                        word
                        for word in words
                        if float(word["x0"]) <= 130.0
                    ),
                    key=lambda word: (
                        float(word["top"]),
                        float(word["x0"]),
                    ),
                )

                print("LEFT COLUMN WORDS (x0 <= 130):")

                for word in left_words[:120]:
                    print(
                        f"text={word['text']!r:<35} "
                        f"x0={float(word['x0']):7.2f} "
                        f"x1={float(word['x1']):7.2f} "
                        f"top={float(word['top']):7.2f} "
                        f"bottom={float(word['bottom']):7.2f}"
                    )

                print()
                print(
                    "PAGE OBJECTS: "
                    f"chars={len(page.chars)}, "
                    f"lines={len(page.lines)}, "
                    f"rects={len(page.rects)}, "
                    f"curves={len(page.curves)}, "
                    f"images={len(page.images)}"
                )

                if page.chars:
                    char_min_x = min(float(char["x0"]) for char in page.chars)
                    print(f"CHAR min_x: {char_min_x:.2f}")

                    chars_left_of_words = [
                        char
                        for char in page.chars
                        if float(char["x0"]) < page_min_x - 0.5
                    ]
                    print(
                        "Chars left of leftmost extracted word: "
                        f"{len(chars_left_of_words)}"
                    )

                    for char in chars_left_of_words[:50]:
                        print(
                            f"    char={char['text']!r} "
                            f"x0={float(char['x0']):.2f} "
                            f"top={float(char['top']):.2f}"
                        )

            if page_oz:
                print()
                print(f"PAGE {page_number} OZ CANDIDATES:")
                for item in page_oz:
                    _, text, x0, top, x1, bottom = item
                    print(
                        f"    {text:<20} "
                        f"x0={x0:.2f} x1={x1:.2f} "
                        f"top={top:.2f} bottom={bottom:.2f}"
                    )

    print()
    print("=" * 150)
    print("SUMMARY")
    print("=" * 150)
    print(f"Global leftmost text x0: {global_min_x}")
    print(f"OZ candidates found as real PDF text: {len(found_oz)}")

    if found_oz:
        print()
        print("FIRST 50 OZ CANDIDATES")
        print("-" * 150)
        for page_number, text, x0, top, x1, bottom in found_oz[:50]:
            print(
                f"page={page_number:02d} | {text:<20} | "
                f"x0={x0:7.2f} x1={x1:7.2f} "
                f"top={top:7.2f} bottom={bottom:7.2f}"
            )
    else:
        print()
        print(
            "NO OZ FOUND IN THE PDF TEXT OBJECTS. "
            "If OZ is visibly present on screen, it is probably rendered as "
            "vector graphics/image content or belongs to another document layer/view."
        )

    print()
    print("TAIFUN writes performed: 0")
    print("Production files changed: 0")
    print("=" * 150)

    # Diagnostic test only: it should pass even when no OZ is found.
    # The result itself decides the next step.
    assert global_min_x is not None
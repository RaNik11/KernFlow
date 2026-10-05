from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import load_workbook
from typing import Any
from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from nole_smart_assistant.infrastructure.export.missing_material_excel_exporter import (
    MissingMaterialExcelExporter,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PENKA_PDF_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "OPP19162.pdf"
)

GAEB_X83_FILE = (
    PROJECT_ROOT
    / "data"
    / "input"
    / "430_Lüftung.X83"
)


@pytest.mark.integration
def test_real_opp19162_exports_missing_positions_to_excel(
    tmp_path: Path,
) -> None:
    """
    Creates a real Excel Anfrageliste from OPP19162.

    No UI.
    No TAIFUN interaction.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    target_file = (
        tmp_path
        / "OPP19162_Fehlende_Positionen.xlsx"
    )

    exported_file = MissingMaterialExcelExporter().export(
        positions=plan.missing_material_positions,
        target_file=target_file,
        gaeb_file=GAEB_X83_FILE,
        price_file=PENKA_PDF_FILE,
    )

    assert exported_file == target_file
    assert exported_file.is_file()
    assert exported_file.stat().st_size > 0

    workbook = load_workbook(exported_file)
    worksheet = workbook["Fehlende Positionen"]

    try:
        assert worksheet["A1"].value == (
            "Anfrageliste – Fehlende Positionen"
        )

        assert worksheet["A2"].value == "GAEB-Datei"
        assert worksheet["B2"].value == "430_Lüftung.X83"

        assert worksheet["A3"].value == "Preisangebot"
        assert worksheet["B3"].value == "OPP19162.pdf"

        assert worksheet["A5"].value == "Artikelnummer"
        assert worksheet["B5"].value == "Beschreibung"
        assert worksheet["C5"].value == "Anzahl"
        assert worksheet["D5"].value == "Einheit"
        assert worksheet["E5"].value == "Grund"

        exported_rows = list(
            worksheet.iter_rows(
                min_row=6,
                max_row=worksheet.max_row,
                values_only=True,
            )
        )

        assert len(exported_rows) == 23

        rows_by_article_number: dict[str, tuple[Any, ...]] = {}

        for row in exported_rows:
            article_number = row[0]

            assert isinstance(article_number, str)

            rows_by_article_number[article_number] = row

        assert rows_by_article_number["03010250"] == (
            "03010250",
            "Mörtelschott für BSK F90",
            15,
            "m",
            "Nicht im Preisangebot enthalten",
        )

        assert rows_by_article_number["01010130"] == (
            "01010130",
            (
                "Schwingungsdämpfer druckbelast. "
                "Gummifederelem. Schutzkappe"
            ),
            1,
            "St",
            (
                "Im Preisangebot enthalten, "
                "aber Preis ist 0"
            ),
        )

        assert worksheet.freeze_panes == "A6"
        assert worksheet.auto_filter.ref == "A5:E28"

        print()
        print("=" * 120)
        print("OPP19162 — EXCEL EXPORT")
        print("=" * 120)
        print(f"Datei:              {exported_file}")
        print(f"Exportierte Zeilen: {len(exported_rows)}")
        print(f"Tabellenblatt:      {worksheet.title}")
        print("=" * 120)

    finally:
        workbook.close()
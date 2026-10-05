from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault(
    "QT_QPA_PLATFORM",
    "offscreen",
)

from PySide6.QtWidgets import QApplication

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlanBuilder,
)
from nole_smart_assistant.ui.pages.analysis.analysis_page import (
    AnalysisPage,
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


def _get_application() -> QApplication:
    application = QApplication.instance()

    if application is None:
        application = QApplication([])

    return application


@pytest.mark.integration
def test_real_opp19162_analysis_page_shows_missing_positions() -> None:
    """
    Safe UI integration test.

    Builds the real OPP19162 production plan and displays it
    in the separate AnalysisPage.

    No TAIFUN interaction.
    No file dialogs.
    No export.
    """
    assert PENKA_PDF_FILE.is_file(), PENKA_PDF_FILE
    assert GAEB_X83_FILE.is_file(), GAEB_X83_FILE

    application = _get_application()

    plan = OfferCalculationPlanBuilder().build(
        manufacturer_pdf=PENKA_PDF_FILE,
        gaeb_x83=GAEB_X83_FILE,
    )

    page = AnalysisPage()

    try:
        page._selected_gaeb_file = GAEB_X83_FILE
        page._selected_price_file = PENKA_PDF_FILE

        page._gaeb_file_input.setText(
            str(GAEB_X83_FILE)
        )
        page._price_file_input.setText(
            str(PENKA_PDF_FILE)
        )

        page._show_summary(plan)
        page._show_missing_positions(
            plan.missing_material_positions
        )

        application.processEvents()

        assert page._ready_value_label.text() == "216"
        assert page._missing_value_label.text() == "23"
        assert page._absent_value_label.text() == "21"
        assert page._zero_price_value_label.text() == "2"

        assert page._results_table.columnCount() == 4
        assert page._results_table.rowCount() == 23

        assert (
            page._results_table.horizontalHeaderItem(0).text()
            == "Artikelnummer"
        )
        assert (
            page._results_table.horizontalHeaderItem(1).text()
            == "Beschreibung"
        )
        assert (
            page._results_table.horizontalHeaderItem(2).text()
            == "Anzahl"
        )
        assert (
            page._results_table.horizontalHeaderItem(3).text()
            == "Grund"
        )

        rows_by_article_number = {
            page._results_table.item(
                row_index,
                0,
            ).text(): row_index
            for row_index in range(
                page._results_table.rowCount()
            )
        }

        assert "01010130" in rows_by_article_number
        assert "01020120" in rows_by_article_number
        assert "01050010" in rows_by_article_number
        assert "03010250" in rows_by_article_number

        zero_price_row = rows_by_article_number[
            "01010130"
        ]

        assert (
            page._results_table.item(
                zero_price_row,
                1,
            ).text()
            == (
                "Schwingungsdämpfer druckbelast. "
                "Gummifederelem. Schutzkappe"
            )
        )
        assert (
            page._results_table.item(
                zero_price_row,
                2,
            ).text()
            == "1 St"
        )
        assert (
            page._results_table.item(
                zero_price_row,
                3,
            ).text()
            == (
                "Im Preisangebot enthalten, "
                "aber Preis ist 0"
            )
        )

        absent_row = rows_by_article_number[
            "03010250"
        ]

        assert (
            page._results_table.item(
                absent_row,
                1,
            ).text()
            == "Mörtelschott für BSK F90"
        )
        assert (
            page._results_table.item(
                absent_row,
                2,
            ).text()
            == "15 m"
        )
        assert (
            page._results_table.item(
                absent_row,
                3,
            ).text()
            == "Nicht im Preisangebot enthalten"
        )

        print()
        print("=" * 140)
        print("OPP19162 — ANALYSIS PAGE")
        print("=" * 140)
        print(f"Bereit:               {page._ready_value_label.text()}")
        print(f"Zu prüfen:            {page._missing_value_label.text()}")
        print(f"Nicht im Angebot:     {page._absent_value_label.text()}")
        print(f"Preis ist 0:          {page._zero_price_value_label.text()}")
        print(f"Tabellenzeilen:       {page._results_table.rowCount()}")
        print("=" * 140)

    finally:
        page.close()
        page.deleteLater()
        application.processEvents()
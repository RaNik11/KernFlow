from __future__ import annotations

import os

import pytest

os.environ.setdefault(
    "QT_QPA_PLATFORM",
    "offscreen",
)

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
)

from nole_smart_assistant.ui.main_window import MainWindow
from nole_smart_assistant.ui.pages.analysis.analysis_page import (
    AnalysisPage,
)


def _get_application() -> QApplication:
    application = QApplication.instance()

    if application is None:
        application = QApplication([])

    return application


@pytest.mark.integration
def test_analysis_page_is_after_offers_in_main_window() -> None:
    """
    Confirms the module order in MainWindow.

    Heavy production pages are replaced with simple QWidget instances.
    No PDF processing.
    No TAIFUN interaction.
    """
    application = _get_application()

    window = MainWindow.__new__(MainWindow)
    QMainWindow.__init__(window)

    window._invoice_page = QWidget()
    window._offer_page = QWidget()
    window._analysis_page = AnalysisPage()
    window._project_page = QWidget()
    window._order_page = QWidget()
    window._warehouse_page = QWidget()

    window._create_widgets()
    window._build_ui()

    try:
        application.processEvents()

        tab_names = [
            window._module_tabs.tabText(index)
            for index in range(window._module_tabs.count())
        ]

        print()
        print("=" * 100)
        print("MAIN WINDOW — MODULE ORDER")
        print("=" * 100)

        for index, tab_name in enumerate(tab_names):
            print(f"{index}: {tab_name}")

        print("=" * 100)

        assert tab_names == [
            "Rechnungen",
            "Angebote",
            "Analyse",
            "Projekte",
            "Aufträge",
            "Lager",
        ]

        offers_index = tab_names.index("Angebote")
        analysis_index = tab_names.index("Analyse")

        assert analysis_index == offers_index + 1

        assert window._module_tabs.widget(
            analysis_index
        ) is window._analysis_page

        assert isinstance(
            window.analysis_page,
            AnalysisPage,
        )

    finally:
        window.close()
        window.deleteLater()
        application.processEvents()
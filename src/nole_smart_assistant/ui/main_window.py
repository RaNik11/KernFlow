from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from nole_smart_assistant.application.extractors.ai_invoice_extractor import (
    AiInvoiceExtractor,
)
from nole_smart_assistant.ui.pages.analysis.analysis_page import (
    AnalysisPage,
)
from nole_smart_assistant.ui.pages.invoice.invoice_page import (
    InvoicePage,
)
from nole_smart_assistant.ui.pages.offers.offer_page import (
    OfferPage,
)
from nole_smart_assistant.ui.pages.orders.order_page import (
    OrderPage,
)
from nole_smart_assistant.ui.pages.projects.project_page import (
    ProjectPage,
)
from nole_smart_assistant.ui.pages.warehouse.warehouse_page import (
    WarehousePage,
)
from nole_smart_assistant.ui.widgets.refresh_button import (
    RefreshButton,
)


_ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_LOGO_PATH = _ASSETS_DIR / "Nole_logo.png"


class MainWindow(QMainWindow):
    """Hauptfenster des NOLE Smart Assistant."""

    def __init__(
        self,
        theme_manager,
        ai_extractor: AiInvoiceExtractor | None = None,
    ) -> None:
        super().__init__()

        self._theme_manager = theme_manager
        self._ai_extractor = ai_extractor

        self.setWindowTitle(
            "NOLE Smart Assistant",
        )

        if _LOGO_PATH.exists():
            self.setWindowIcon(
                QIcon(str(_LOGO_PATH)),
            )

        self.resize(
            1450,
            820,
        )

        self._create_pages()
        self._create_widgets()
        self._connect_signals()
        self._build_ui()

    def _create_pages(self) -> None:
        self._invoice_page = InvoicePage(
            theme_manager=self._theme_manager,
            ai_extractor=self._ai_extractor,
        )

        self._offer_page = OfferPage()
        self._analysis_page = AnalysisPage()
        self._project_page = ProjectPage()
        self._order_page = OrderPage()
        self._warehouse_page = WarehousePage()

    def _create_widgets(self) -> None:
        self._module_tabs = QTabWidget()
        self._module_tabs.setDocumentMode(True)
        self._module_tabs.setMovable(False)
        self._module_tabs.setTabsClosable(False)

        self._refresh_button = RefreshButton()
        self._refresh_button.setToolTip(
            "Aktuelle Seite aktualisieren",
        )

    def _connect_signals(self) -> None:
        self._refresh_button.refresh_clicked.connect(
            self._refresh_current_page,
        )

    def _build_ui(self) -> None:
        self._module_tabs.addTab(
            self._invoice_page,
            "Rechnungen",
        )

        self._module_tabs.addTab(
            self._offer_page,
            "Angebote",
        )

        self._module_tabs.addTab(
            self._analysis_page,
            "Analyse",
        )

        self._module_tabs.addTab(
            self._project_page,
            "Projekte",
        )

        self._module_tabs.addTab(
            self._order_page,
            "Aufträge",
        )

        self._module_tabs.addTab(
            self._warehouse_page,
            "Lager",
        )

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(
            12,
            8,
            12,
            4,
        )

        header_layout.addStretch(1)

        header_layout.addWidget(
            self._refresh_button,
        )

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        main_layout.setSpacing(
            0,
        )

        main_layout.addLayout(
            header_layout,
        )

        main_layout.addWidget(
            self._module_tabs,
            1,
        )

        central_widget = QWidget()
        central_widget.setLayout(
            main_layout,
        )

        self.setCentralWidget(
            central_widget,
        )

    def _refresh_current_page(self) -> None:
        current_page = self._module_tabs.currentWidget()

        if current_page is None:
            return

        refresh_method = getattr(
            current_page,
            "refresh_page",
            None,
        )

        if refresh_method is None:
            refresh_method = getattr(
                current_page,
                "_refresh_page",
                None,
            )

        if callable(refresh_method):
            refresh_method()

    @property
    def invoice_page(self) -> InvoicePage:
        return self._invoice_page

    @property
    def offer_page(self) -> OfferPage:
        return self._offer_page

    @property
    def analysis_page(self) -> AnalysisPage:
        return self._analysis_page

    @property
    def project_page(self) -> ProjectPage:
        return self._project_page

    @property
    def order_page(self) -> OrderPage:
        return self._order_page

    @property
    def warehouse_page(self) -> WarehousePage:
        return self._warehouse_page
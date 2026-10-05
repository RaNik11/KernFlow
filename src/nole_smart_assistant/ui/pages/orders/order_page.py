from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


class OrderPage(QWidget):
    """Hauptseite für die Arbeit mit Aufträgen."""

    def __init__(self) -> None:
        super().__init__()

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._load_settings()

    def _create_widgets(self) -> None:
        self._tabs = QTabWidget()

        self._overview_page = QWidget()
        self._create_order_page = QWidget()
        self._processing_page = QWidget()

        self._create_overview_widgets()
        self._create_order_widgets()
        self._create_processing_widgets()

    def _create_overview_widgets(self) -> None:
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(
            "Auftragsnummer, Kunde oder Projekt suchen ...",
        )

        self._refresh_button = QPushButton(
            "Aktualisieren",
        )

        self._order_list = QListWidget()

        self._overview_status_label = QLabel(
            "Keine Aufträge geladen.",
        )

    def _create_order_widgets(self) -> None:
        self._order_number_input = QLineEdit()
        self._order_number_input.setPlaceholderText(
            "Wird später automatisch vergeben",
        )

        self._customer_input = QLineEdit()
        self._customer_input.setPlaceholderText(
            "Kunde",
        )

        self._project_input = QLineEdit()
        self._project_input.setPlaceholderText(
            "Projekt oder Bauvorhaben",
        )

        self._description_input = QPlainTextEdit()
        self._description_input.setPlaceholderText(
            "Beschreibung des Auftrags ...",
        )

        self._clear_form_button = QPushButton(
            "Felder leeren",
        )

        self._create_order_button = QPushButton(
            "Auftrag erstellen",
        )

        self._create_status_label = QLabel(
            "Bereit.",
        )

    def _create_processing_widgets(self) -> None:
        self._processing_order_number_input = QLineEdit()
        self._processing_order_number_input.setPlaceholderText(
            "Auftragsnummer",
        )

        self._processing_customer_input = QLineEdit()
        self._processing_customer_input.setPlaceholderText(
            "Kunde",
        )

        self._processing_project_input = QLineEdit()
        self._processing_project_input.setPlaceholderText(
            "Projekt",
        )

        self._processing_notes_input = QPlainTextEdit()
        self._processing_notes_input.setPlaceholderText(
            "Bearbeitungsnotizen ...",
        )

        self._load_order_button = QPushButton(
            "Auftrag laden",
        )

        self._save_changes_button = QPushButton(
            "Änderungen speichern",
        )

        self._processing_status_label = QLabel(
            "Kein Auftrag geladen.",
        )

    def _connect_signals(self) -> None:
        self._search_input.textChanged.connect(
            self._filter_orders,
        )

        self._refresh_button.clicked.connect(
            self._refresh_orders,
        )

        self._clear_form_button.clicked.connect(
            self._clear_order_form,
        )

        self._create_order_button.clicked.connect(
            self._create_order,
        )

        self._load_order_button.clicked.connect(
            self._load_order,
        )

        self._save_changes_button.clicked.connect(
            self._save_order_changes,
        )

    def _build_ui(self) -> None:
        self._build_overview_page()
        self._build_create_order_page()
        self._build_processing_page()

        self._tabs.addTab(
            self._overview_page,
            "Übersicht",
        )

        self._tabs.addTab(
            self._create_order_page,
            "Erstellen",
        )

        self._tabs.addTab(
            self._processing_page,
            "Bearbeiten",
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tabs)

    def _build_overview_page(self) -> None:
        title_label = self._create_title_label(
            "Auftragsübersicht",
        )

        search_layout = QHBoxLayout()
        search_layout.addWidget(
            self._search_input,
        )
        search_layout.addWidget(
            self._refresh_button,
        )

        layout = QVBoxLayout(
            self._overview_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addLayout(search_layout)
        layout.addWidget(self._order_list)
        layout.addWidget(self._overview_status_label)

    def _build_create_order_page(self) -> None:
        title_label = self._create_title_label(
            "Auftrag erstellen",
        )

        form_group = QGroupBox(
            "Auftragsdaten",
        )

        form_layout = QFormLayout(form_group)
        form_layout.addRow(
            "Auftragsnummer:",
            self._order_number_input,
        )
        form_layout.addRow(
            "Kunde:",
            self._customer_input,
        )
        form_layout.addRow(
            "Projekt:",
            self._project_input,
        )
        form_layout.addRow(
            "Beschreibung:",
            self._description_input,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._clear_form_button,
        )
        button_layout.addWidget(
            self._create_order_button,
        )

        layout = QVBoxLayout(
            self._create_order_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addWidget(form_group)
        layout.addLayout(button_layout)
        layout.addWidget(self._create_status_label)
        layout.addStretch()

    def _build_processing_page(self) -> None:
        title_label = self._create_title_label(
            "Auftrag bearbeiten",
        )

        form_group = QGroupBox(
            "Auftragsdaten",
        )

        form_layout = QFormLayout(form_group)
        form_layout.addRow(
            "Auftragsnummer:",
            self._processing_order_number_input,
        )
        form_layout.addRow(
            "Kunde:",
            self._processing_customer_input,
        )
        form_layout.addRow(
            "Projekt:",
            self._processing_project_input,
        )
        form_layout.addRow(
            "Notizen:",
            self._processing_notes_input,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._load_order_button,
        )
        button_layout.addWidget(
            self._save_changes_button,
        )

        layout = QVBoxLayout(
            self._processing_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addWidget(form_group)
        layout.addLayout(button_layout)
        layout.addWidget(
            self._processing_status_label,
        )
        layout.addStretch()

    def _refresh_orders(self) -> None:
        self._overview_status_label.setText(
            "Die Auftragsliste wird später aus Taifun geladen.",
        )

    def _filter_orders(
        self,
        search_text: str,
    ) -> None:
        normalized_search_text = search_text.strip().lower()

        for index in range(
            self._order_list.count(),
        ):
            item = self._order_list.item(index)

            item.setHidden(
                normalized_search_text
                not in item.text().lower(),
            )

    def _clear_order_form(self) -> None:
        self._order_number_input.clear()
        self._customer_input.clear()
        self._project_input.clear()
        self._description_input.clear()

        self._create_status_label.setText(
            "Felder wurden geleert.",
        )

    def _create_order(self) -> None:
        self._create_status_label.setText(
            "Die Auftragserstellung wird später implementiert.",
        )

    def _load_order(self) -> None:
        self._processing_status_label.setText(
            "Das Laden eines Auftrags wird später implementiert.",
        )

    def _save_order_changes(self) -> None:
        self._processing_status_label.setText(
            "Das Speichern wird später implementiert.",
        )

    def _load_settings(self) -> None:
        """Lädt gespeicherte Einstellungen des Auftragsmoduls."""

    def _save_settings(self) -> None:
        """Speichert Einstellungen des Auftragsmoduls."""

    @staticmethod
    def _create_title_label(
        title: str,
    ) -> QLabel:
        title_label = QLabel(title)
        title_label.setStyleSheet(
            "font-size: 24px; font-weight: bold;",
        )

        return title_label


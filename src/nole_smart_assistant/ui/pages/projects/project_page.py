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


class ProjectPage(QWidget):
    """Hauptseite für die Arbeit mit Projekten."""

    def __init__(self) -> None:
        super().__init__()

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._load_settings()

    def _create_widgets(self) -> None:
        self._tabs = QTabWidget()

        self._overview_page = QWidget()
        self._create_project_page = QWidget()
        self._project_details_page = QWidget()

        self._create_overview_widgets()
        self._create_project_widgets()
        self._create_project_details_widgets()

    def _create_overview_widgets(self) -> None:
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(
            "Projektnummer, Kunde oder Projektname suchen ...",
        )

        self._refresh_button = QPushButton(
            "Aktualisieren",
        )

        self._project_list = QListWidget()

        self._overview_status_label = QLabel(
            "Keine Projekte geladen.",
        )

    def _create_project_widgets(self) -> None:
        self._project_number_input = QLineEdit()
        self._project_number_input.setPlaceholderText(
            "Wird später automatisch vergeben",
        )

        self._project_name_input = QLineEdit()
        self._project_name_input.setPlaceholderText(
            "Projektname oder Bauvorhaben",
        )

        self._customer_input = QLineEdit()
        self._customer_input.setPlaceholderText(
            "Kunde",
        )

        self._project_location_input = QLineEdit()
        self._project_location_input.setPlaceholderText(
            "Projektstandort",
        )

        self._project_description_input = QPlainTextEdit()
        self._project_description_input.setPlaceholderText(
            "Projektbeschreibung ...",
        )

        self._clear_project_form_button = QPushButton(
            "Felder leeren",
        )

        self._create_project_button = QPushButton(
            "Projekt erstellen",
        )

        self._create_status_label = QLabel(
            "Bereit.",
        )

    def _create_project_details_widgets(self) -> None:
        self._details_project_number_input = QLineEdit()
        self._details_project_number_input.setPlaceholderText(
            "Projektnummer",
        )

        self._details_project_name_input = QLineEdit()
        self._details_project_name_input.setPlaceholderText(
            "Projektname",
        )

        self._details_customer_input = QLineEdit()
        self._details_customer_input.setPlaceholderText(
            "Kunde",
        )

        self._details_location_input = QLineEdit()
        self._details_location_input.setPlaceholderText(
            "Projektstandort",
        )

        self._details_notes_input = QPlainTextEdit()
        self._details_notes_input.setPlaceholderText(
            "Projektinformationen und Notizen ...",
        )

        self._load_project_button = QPushButton(
            "Projekt laden",
        )

        self._save_project_button = QPushButton(
            "Änderungen speichern",
        )

        self._details_status_label = QLabel(
            "Kein Projekt geladen.",
        )

    def _connect_signals(self) -> None:
        self._search_input.textChanged.connect(
            self._filter_projects,
        )

        self._refresh_button.clicked.connect(
            self._refresh_projects,
        )

        self._clear_project_form_button.clicked.connect(
            self._clear_project_form,
        )

        self._create_project_button.clicked.connect(
            self._create_project,
        )

        self._load_project_button.clicked.connect(
            self._load_project,
        )

        self._save_project_button.clicked.connect(
            self._save_project_changes,
        )

    def _build_ui(self) -> None:
        self._build_overview_page()
        self._build_create_project_page()
        self._build_project_details_page()

        self._tabs.addTab(
            self._overview_page,
            "Übersicht",
        )

        self._tabs.addTab(
            self._create_project_page,
            "Erstellen",
        )

        self._tabs.addTab(
            self._project_details_page,
            "Projektdetails",
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tabs)

    def _build_overview_page(self) -> None:
        title_label = self._create_title_label(
            "Projektübersicht",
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
        layout.addWidget(self._project_list)
        layout.addWidget(
            self._overview_status_label,
        )

    def _build_create_project_page(self) -> None:
        title_label = self._create_title_label(
            "Projekt erstellen",
        )

        form_group = QGroupBox(
            "Projektdaten",
        )

        form_layout = QFormLayout(form_group)
        form_layout.addRow(
            "Projektnummer:",
            self._project_number_input,
        )
        form_layout.addRow(
            "Projektname:",
            self._project_name_input,
        )
        form_layout.addRow(
            "Kunde:",
            self._customer_input,
        )
        form_layout.addRow(
            "Standort:",
            self._project_location_input,
        )
        form_layout.addRow(
            "Beschreibung:",
            self._project_description_input,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._clear_project_form_button,
        )
        button_layout.addWidget(
            self._create_project_button,
        )

        layout = QVBoxLayout(
            self._create_project_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addWidget(form_group)
        layout.addLayout(button_layout)
        layout.addWidget(
            self._create_status_label,
        )
        layout.addStretch()

    def _build_project_details_page(self) -> None:
        title_label = self._create_title_label(
            "Projektdetails",
        )

        form_group = QGroupBox(
            "Projektinformationen",
        )

        form_layout = QFormLayout(form_group)
        form_layout.addRow(
            "Projektnummer:",
            self._details_project_number_input,
        )
        form_layout.addRow(
            "Projektname:",
            self._details_project_name_input,
        )
        form_layout.addRow(
            "Kunde:",
            self._details_customer_input,
        )
        form_layout.addRow(
            "Standort:",
            self._details_location_input,
        )
        form_layout.addRow(
            "Notizen:",
            self._details_notes_input,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._load_project_button,
        )
        button_layout.addWidget(
            self._save_project_button,
        )

        layout = QVBoxLayout(
            self._project_details_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addWidget(form_group)
        layout.addLayout(button_layout)
        layout.addWidget(
            self._details_status_label,
        )
        layout.addStretch()

    def _refresh_projects(self) -> None:
        self._overview_status_label.setText(
            "Die Projektliste wird später aus Taifun geladen.",
        )

    def _filter_projects(
        self,
        search_text: str,
    ) -> None:
        normalized_search_text = search_text.strip().lower()

        for index in range(
            self._project_list.count(),
        ):
            item = self._project_list.item(index)

            item.setHidden(
                normalized_search_text
                not in item.text().lower(),
            )

    def _clear_project_form(self) -> None:
        self._project_number_input.clear()
        self._project_name_input.clear()
        self._customer_input.clear()
        self._project_location_input.clear()
        self._project_description_input.clear()

        self._create_status_label.setText(
            "Felder wurden geleert.",
        )

    def _create_project(self) -> None:
        self._create_status_label.setText(
            "Die Projekterstellung wird später implementiert.",
        )

    def _load_project(self) -> None:
        self._details_status_label.setText(
            "Das Laden eines Projekts wird später implementiert.",
        )

    def _save_project_changes(self) -> None:
        self._details_status_label.setText(
            "Das Speichern wird später implementiert.",
        )

    def _load_settings(self) -> None:
        """Lädt gespeicherte Einstellungen des Projektmoduls."""

    def _save_settings(self) -> None:
        """Speichert Einstellungen des Projektmoduls."""

    @staticmethod
    def _create_title_label(
        title: str,
    ) -> QLabel:
        title_label = QLabel(title)
        title_label.setStyleSheet(
            "font-size: 24px; font-weight: bold;",
        )

        return title_label
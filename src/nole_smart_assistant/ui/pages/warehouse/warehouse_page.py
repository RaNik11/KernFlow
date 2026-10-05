from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class WarehousePage(QWidget):
    """Hauptseite für Lager, Material und Projektlieferungen."""

    def __init__(self) -> None:
        super().__init__()

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._load_initial_data()
        self._load_settings()

    def _create_widgets(self) -> None:
        self._tabs = QTabWidget()

        self._dashboard_page = QWidget()
        self._locations_page = QWidget()
        self._goods_receipt_page = QWidget()
        self._transfer_page = QWidget()
        self._project_deliveries_page = QWidget()
        self._stock_page = QWidget()
        self._movements_page = QWidget()
        self._inventory_page = QWidget()

        self._create_dashboard_widgets()
        self._create_location_widgets()
        self._create_goods_receipt_widgets()
        self._create_transfer_widgets()
        self._create_project_delivery_widgets()
        self._create_stock_widgets()
        self._create_movement_widgets()
        self._create_inventory_widgets()

    def _create_dashboard_widgets(self) -> None:
        self._main_warehouse_status = QLabel(
            "Hauptlager\n0 Materialpositionen",
        )
        self._main_warehouse_status.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )

        self._company_warehouse_status = QLabel(
            "Firmenlager\n0 Materialpositionen",
        )
        self._company_warehouse_status.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )

        self._project_warehouse_status = QLabel(
            "Projektlager\n0 aktive Projekte",
        )
        self._project_warehouse_status.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )

        self._open_orders_status = QLabel(
            "Bestellungen\n0 offen",
        )
        self._open_orders_status.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )

        self._dashboard_status_label = QLabel(
            "Lagerdaten wurden noch nicht geladen.",
        )

    def _create_location_widgets(self) -> None:
        self._location_list = QListWidget()

        self._location_name_input = QLineEdit()
        self._location_name_input.setPlaceholderText(
            "Bezeichnung des Lagerorts",
        )

        self._location_type_combo = QComboBox()
        self._location_type_combo.addItems(
            [
                "Hauptlager",
                "Firmenlager",
                "Projektlager",
                "Baustellencontainer",
                "Fahrzeug",
                "Sonstiger Lagerort",
            ],
        )

        self._location_description_input = QPlainTextEdit()
        self._location_description_input.setPlaceholderText(
            "Adresse, Beschreibung oder Hinweise ...",
        )

        self._add_location_button = QPushButton(
            "Lagerort hinzufügen",
        )

        self._location_status_label = QLabel(
            "Zwei feste Lagerorte sind eingerichtet.",
        )

    def _create_goods_receipt_widgets(self) -> None:
        self._supplier_input = QLineEdit()
        self._supplier_input.setPlaceholderText(
            "Lieferant",
        )

        self._delivery_note_input = QLineEdit()
        self._delivery_note_input.setPlaceholderText(
            "Lieferscheinnummer",
        )

        self._invoice_reference_input = QLineEdit()
        self._invoice_reference_input.setPlaceholderText(
            "Rechnungsnummer, falls vorhanden",
        )

        self._delivery_destination_combo = QComboBox()
        self._delivery_destination_combo.addItems(
            [
                "Hauptlager",
                "Firmenlager",
                "Direktlieferung zum Projekt",
            ],
        )

        self._goods_receipt_project_combo = QComboBox()
        self._goods_receipt_project_combo.setEnabled(False)
        self._goods_receipt_project_combo.addItem(
            "Projekt auswählen ...",
        )

        self._goods_receipt_material_input = QLineEdit()
        self._goods_receipt_material_input.setPlaceholderText(
            "Materialnummer oder Bezeichnung",
        )

        self._goods_receipt_quantity_input = QSpinBox()
        self._goods_receipt_quantity_input.setRange(
            1,
            1_000_000,
        )

        self._goods_receipt_unit_combo = QComboBox()
        self._goods_receipt_unit_combo.addItems(
            [
                "Stück",
                "Meter",
                "Kilogramm",
                "Liter",
                "Packung",
                "Palette",
            ],
        )

        self._goods_receipt_notes_input = QPlainTextEdit()
        self._goods_receipt_notes_input.setPlaceholderText(
            "Bemerkungen zur Lieferung ...",
        )

        self._book_goods_receipt_button = QPushButton(
            "Wareneingang buchen",
        )

        self._clear_goods_receipt_button = QPushButton(
            "Felder leeren",
        )

        self._goods_receipt_status_label = QLabel(
            "Bereit.",
        )

    def _create_transfer_widgets(self) -> None:
        self._transfer_source_combo = QComboBox()
        self._transfer_source_combo.addItems(
            [
                "Hauptlager",
                "Firmenlager",
            ],
        )

        self._transfer_destination_combo = QComboBox()
        self._transfer_destination_combo.addItems(
            [
                "Firmenlager",
                "Hauptlager",
                "Projektlager",
            ],
        )

        self._transfer_project_combo = QComboBox()
        self._transfer_project_combo.setEnabled(False)
        self._transfer_project_combo.addItem(
            "Projekt auswählen ...",
        )

        self._transfer_material_input = QLineEdit()
        self._transfer_material_input.setPlaceholderText(
            "Materialnummer oder Bezeichnung",
        )

        self._transfer_quantity_input = QSpinBox()
        self._transfer_quantity_input.setRange(
            1,
            1_000_000,
        )

        self._transfer_employee_input = QLineEdit()
        self._transfer_employee_input.setPlaceholderText(
            "Mitarbeiter",
        )

        self._transfer_notes_input = QPlainTextEdit()
        self._transfer_notes_input.setPlaceholderText(
            "Bemerkungen zur Umlagerung ...",
        )

        self._execute_transfer_button = QPushButton(
            "Material umbuchen",
        )

        self._transfer_status_label = QLabel(
            "Bereit.",
        )

    def _create_project_delivery_widgets(self) -> None:
        self._project_delivery_search_input = QLineEdit()
        self._project_delivery_search_input.setPlaceholderText(
            "Projekt, Lieferant, Material oder Lieferschein suchen ...",
        )

        self._refresh_project_deliveries_button = QPushButton(
            "Aktualisieren",
        )

        self._project_delivery_table = self._create_table(
            [
                "Datum",
                "Projekt",
                "Material",
                "Menge",
                "Lieferant",
                "Lieferschein",
                "Status",
            ],
        )

        self._project_delivery_status_label = QLabel(
            "Keine Projektlieferungen geladen.",
        )

    def _create_stock_widgets(self) -> None:
        self._stock_location_filter = QComboBox()
        self._stock_location_filter.addItems(
            [
                "Alle Lagerorte",
                "Hauptlager",
                "Firmenlager",
                "Projektlager",
            ],
        )

        self._stock_search_input = QLineEdit()
        self._stock_search_input.setPlaceholderText(
            "Materialnummer oder Bezeichnung suchen ...",
        )

        self._refresh_stock_button = QPushButton(
            "Bestand aktualisieren",
        )

        self._stock_table = self._create_table(
            [
                "Materialnummer",
                "Bezeichnung",
                "Lagerort",
                "Bestand",
                "Reserviert",
                "Verfügbar",
                "Mindestbestand",
            ],
        )

        self._stock_status_label = QLabel(
            "Keine Bestandsdaten geladen.",
        )

    def _create_movement_widgets(self) -> None:
        self._movement_search_input = QLineEdit()
        self._movement_search_input.setPlaceholderText(
            "Material, Projekt, Mitarbeiter oder Lagerort suchen ...",
        )

        self._refresh_movements_button = QPushButton(
            "Aktualisieren",
        )

        self._movement_table = self._create_table(
            [
                "Datum",
                "Typ",
                "Von",
                "Nach",
                "Material",
                "Menge",
                "Mitarbeiter",
                "Dokument",
            ],
        )

        self._movement_status_label = QLabel(
            "Keine Materialbewegungen geladen.",
        )

    def _create_inventory_widgets(self) -> None:
        self._inventory_location_combo = QComboBox()
        self._inventory_location_combo.addItems(
            [
                "Hauptlager",
                "Firmenlager",
            ],
        )

        self._start_inventory_button = QPushButton(
            "Inventur starten",
        )

        self._inventory_table = self._create_table(
            [
                "Materialnummer",
                "Bezeichnung",
                "Soll-Bestand",
                "Ist-Bestand",
                "Differenz",
            ],
        )

        self._save_inventory_button = QPushButton(
            "Inventur übernehmen",
        )
        self._save_inventory_button.setEnabled(False)

        self._inventory_status_label = QLabel(
            "Keine Inventur gestartet.",
        )

    def _connect_signals(self) -> None:
        self._add_location_button.clicked.connect(
            self._add_location,
        )

        self._delivery_destination_combo.currentTextChanged.connect(
            self._handle_delivery_destination_changed,
        )

        self._book_goods_receipt_button.clicked.connect(
            self._book_goods_receipt,
        )

        self._clear_goods_receipt_button.clicked.connect(
            self._clear_goods_receipt_form,
        )

        self._transfer_destination_combo.currentTextChanged.connect(
            self._handle_transfer_destination_changed,
        )

        self._execute_transfer_button.clicked.connect(
            self._execute_transfer,
        )

        self._project_delivery_search_input.textChanged.connect(
            self._filter_project_deliveries,
        )

        self._refresh_project_deliveries_button.clicked.connect(
            self._refresh_project_deliveries,
        )

        self._stock_search_input.textChanged.connect(
            self._filter_stock,
        )

        self._stock_location_filter.currentTextChanged.connect(
            self._filter_stock,
        )

        self._refresh_stock_button.clicked.connect(
            self._refresh_stock,
        )

        self._movement_search_input.textChanged.connect(
            self._filter_movements,
        )

        self._refresh_movements_button.clicked.connect(
            self._refresh_movements,
        )

        self._start_inventory_button.clicked.connect(
            self._start_inventory,
        )

        self._save_inventory_button.clicked.connect(
            self._save_inventory,
        )

    def _build_ui(self) -> None:
        self._build_dashboard_page()
        self._build_locations_page()
        self._build_goods_receipt_page()
        self._build_transfer_page()
        self._build_project_deliveries_page()
        self._build_stock_page()
        self._build_movements_page()
        self._build_inventory_page()

        self._tabs.addTab(
            self._dashboard_page,
            "Dashboard",
        )
        self._tabs.addTab(
            self._locations_page,
            "Lagerorte",
        )
        self._tabs.addTab(
            self._goods_receipt_page,
            "Wareneingang",
        )
        self._tabs.addTab(
            self._transfer_page,
            "Umlagerung",
        )
        self._tabs.addTab(
            self._project_deliveries_page,
            "Projektlieferungen",
        )
        self._tabs.addTab(
            self._stock_page,
            "Bestand",
        )
        self._tabs.addTab(
            self._movements_page,
            "Bewegungen",
        )
        self._tabs.addTab(
            self._inventory_page,
            "Inventur",
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tabs)

    def _build_dashboard_page(self) -> None:
        title_label = self._create_title_label(
            "Lagerübersicht",
        )

        cards_layout = QHBoxLayout()
        cards_layout.addWidget(
            self._create_dashboard_card(
                "Hauptlager",
                self._main_warehouse_status,
            ),
        )
        cards_layout.addWidget(
            self._create_dashboard_card(
                "Firmenlager",
                self._company_warehouse_status,
            ),
        )
        cards_layout.addWidget(
            self._create_dashboard_card(
                "Projektlager",
                self._project_warehouse_status,
            ),
        )
        cards_layout.addWidget(
            self._create_dashboard_card(
                "Bestellungen",
                self._open_orders_status,
            ),
        )

        layout = QVBoxLayout(
            self._dashboard_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(16)
        layout.addLayout(cards_layout)
        layout.addWidget(
            self._dashboard_status_label,
        )
        layout.addStretch()

    def _build_locations_page(self) -> None:
        title_label = self._create_title_label(
            "Lagerorte",
        )

        form_group = QGroupBox(
            "Neuen Lagerort anlegen",
        )

        form_layout = QFormLayout(form_group)
        form_layout.addRow(
            "Bezeichnung:",
            self._location_name_input,
        )
        form_layout.addRow(
            "Typ:",
            self._location_type_combo,
        )
        form_layout.addRow(
            "Beschreibung:",
            self._location_description_input,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._add_location_button,
        )

        layout = QVBoxLayout(
            self._locations_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addWidget(self._location_list)
        layout.addWidget(form_group)
        layout.addLayout(button_layout)
        layout.addWidget(
            self._location_status_label,
        )

    def _build_goods_receipt_page(self) -> None:
        title_label = self._create_title_label(
            "Wareneingang",
        )

        document_group = QGroupBox(
            "Lieferung",
        )

        document_layout = QFormLayout(document_group)
        document_layout.addRow(
            "Lieferant:",
            self._supplier_input,
        )
        document_layout.addRow(
            "Lieferschein:",
            self._delivery_note_input,
        )
        document_layout.addRow(
            "Rechnung:",
            self._invoice_reference_input,
        )
        document_layout.addRow(
            "Lieferziel:",
            self._delivery_destination_combo,
        )
        document_layout.addRow(
            "Projekt:",
            self._goods_receipt_project_combo,
        )

        material_group = QGroupBox(
            "Material",
        )

        material_layout = QFormLayout(material_group)
        material_layout.addRow(
            "Material:",
            self._goods_receipt_material_input,
        )
        material_layout.addRow(
            "Menge:",
            self._goods_receipt_quantity_input,
        )
        material_layout.addRow(
            "Einheit:",
            self._goods_receipt_unit_combo,
        )
        material_layout.addRow(
            "Bemerkung:",
            self._goods_receipt_notes_input,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._clear_goods_receipt_button,
        )
        button_layout.addWidget(
            self._book_goods_receipt_button,
        )

        layout = QVBoxLayout(
            self._goods_receipt_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addWidget(document_group)
        layout.addWidget(material_group)
        layout.addLayout(button_layout)
        layout.addWidget(
            self._goods_receipt_status_label,
        )
        layout.addStretch()

    def _build_transfer_page(self) -> None:
        title_label = self._create_title_label(
            "Material umlagern",
        )

        form_group = QGroupBox(
            "Materialbewegung",
        )

        form_layout = QFormLayout(form_group)
        form_layout.addRow(
            "Von:",
            self._transfer_source_combo,
        )
        form_layout.addRow(
            "Nach:",
            self._transfer_destination_combo,
        )
        form_layout.addRow(
            "Projekt:",
            self._transfer_project_combo,
        )
        form_layout.addRow(
            "Material:",
            self._transfer_material_input,
        )
        form_layout.addRow(
            "Menge:",
            self._transfer_quantity_input,
        )
        form_layout.addRow(
            "Mitarbeiter:",
            self._transfer_employee_input,
        )
        form_layout.addRow(
            "Bemerkung:",
            self._transfer_notes_input,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._execute_transfer_button,
        )

        layout = QVBoxLayout(
            self._transfer_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addWidget(form_group)
        layout.addLayout(button_layout)
        layout.addWidget(
            self._transfer_status_label,
        )
        layout.addStretch()

    def _build_project_deliveries_page(self) -> None:
        title_label = self._create_title_label(
            "Direktlieferungen zu Projekten",
        )

        search_layout = QHBoxLayout()
        search_layout.addWidget(
            self._project_delivery_search_input,
        )
        search_layout.addWidget(
            self._refresh_project_deliveries_button,
        )

        layout = QVBoxLayout(
            self._project_deliveries_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addLayout(search_layout)
        layout.addWidget(
            self._project_delivery_table,
        )
        layout.addWidget(
            self._project_delivery_status_label,
        )

    def _build_stock_page(self) -> None:
        title_label = self._create_title_label(
            "Materialbestand",
        )

        filter_layout = QHBoxLayout()
        filter_layout.addWidget(
            self._stock_location_filter,
        )
        filter_layout.addWidget(
            self._stock_search_input,
        )
        filter_layout.addWidget(
            self._refresh_stock_button,
        )

        layout = QVBoxLayout(
            self._stock_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addLayout(filter_layout)
        layout.addWidget(
            self._stock_table,
        )
        layout.addWidget(
            self._stock_status_label,
        )

    def _build_movements_page(self) -> None:
        title_label = self._create_title_label(
            "Materialbewegungen",
        )

        search_layout = QHBoxLayout()
        search_layout.addWidget(
            self._movement_search_input,
        )
        search_layout.addWidget(
            self._refresh_movements_button,
        )

        layout = QVBoxLayout(
            self._movements_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addLayout(search_layout)
        layout.addWidget(
            self._movement_table,
        )
        layout.addWidget(
            self._movement_status_label,
        )

    def _build_inventory_page(self) -> None:
        title_label = self._create_title_label(
            "Inventur",
        )

        controls_layout = QHBoxLayout()
        controls_layout.addWidget(
            self._inventory_location_combo,
        )
        controls_layout.addWidget(
            self._start_inventory_button,
        )
        controls_layout.addStretch()

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(
            self._save_inventory_button,
        )

        layout = QVBoxLayout(
            self._inventory_page,
        )
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addWidget(title_label)
        layout.addSpacing(12)
        layout.addLayout(controls_layout)
        layout.addWidget(
            self._inventory_table,
        )
        layout.addLayout(button_layout)
        layout.addWidget(
            self._inventory_status_label,
        )

    def _load_initial_data(self) -> None:
        self._location_list.addItem(
            "Hauptlager — Lager ca. 500 m von der Firma",
        )
        self._location_list.addItem(
            "Firmenlager — Lager am Firmenstandort",
        )

    def _add_location(self) -> None:
        location_name = self._location_name_input.text().strip()

        if not location_name:
            self._location_status_label.setText(
                "Bitte eine Bezeichnung eingeben.",
            )
            return

        location_type = self._location_type_combo.currentText()

        self._location_list.addItem(
            f"{location_name} — {location_type}",
        )

        self._location_name_input.clear()
        self._location_description_input.clear()

        self._location_status_label.setText(
            f"Lagerort „{location_name}“ wurde vorbereitet.",
        )

    def _handle_delivery_destination_changed(
        self,
        destination: str,
    ) -> None:
        project_selected = (
            destination
            == "Direktlieferung zum Projekt"
        )

        self._goods_receipt_project_combo.setEnabled(
            project_selected,
        )

    def _book_goods_receipt(self) -> None:
        destination = (
            self._delivery_destination_combo.currentText()
        )

        if destination == "Direktlieferung zum Projekt":
            self._goods_receipt_status_label.setText(
                "Projektlieferung vorbereitet. "
                "Die Speicherung wird später angebunden.",
            )
            return

        self._goods_receipt_status_label.setText(
            f"Wareneingang für {destination} vorbereitet. "
            "Die Speicherung wird später angebunden.",
        )

    def _clear_goods_receipt_form(self) -> None:
        self._supplier_input.clear()
        self._delivery_note_input.clear()
        self._invoice_reference_input.clear()
        self._goods_receipt_material_input.clear()
        self._goods_receipt_notes_input.clear()
        self._goods_receipt_quantity_input.setValue(1)

        self._goods_receipt_status_label.setText(
            "Felder wurden geleert.",
        )

    def _handle_transfer_destination_changed(
        self,
        destination: str,
    ) -> None:
        self._transfer_project_combo.setEnabled(
            destination == "Projektlager",
        )

    def _execute_transfer(self) -> None:
        source = self._transfer_source_combo.currentText()
        destination = (
            self._transfer_destination_combo.currentText()
        )

        if source == destination:
            self._transfer_status_label.setText(
                "Quell- und Ziellager dürfen nicht identisch sein.",
            )
            return

        self._transfer_status_label.setText(
            f"Umlagerung von {source} nach {destination} "
            "wurde vorbereitet.",
        )

    def _refresh_project_deliveries(self) -> None:
        self._project_delivery_status_label.setText(
            "Projektlieferungen werden später "
            "aus Projekten und Taifun geladen.",
        )

    def _filter_project_deliveries(
        self,
        search_text: str,
    ) -> None:
        self._filter_table(
            self._project_delivery_table,
            search_text,
        )

    def _refresh_stock(self) -> None:
        self._stock_status_label.setText(
            "Bestandsdaten werden später aus "
            "der Lagerverwaltung geladen.",
        )

    def _filter_stock(self) -> None:
        search_text = self._stock_search_input.text()
        selected_location = (
            self._stock_location_filter.currentText()
        )

        for row in range(
            self._stock_table.rowCount(),
        ):
            row_text = self._get_table_row_text(
                self._stock_table,
                row,
            )

            matches_search = (
                search_text.strip().lower()
                in row_text.lower()
            )

            matches_location = (
                selected_location == "Alle Lagerorte"
                or selected_location.lower()
                in row_text.lower()
            )

            self._stock_table.setRowHidden(
                row,
                not (
                    matches_search
                    and matches_location
                ),
            )

    def _refresh_movements(self) -> None:
        self._movement_status_label.setText(
            "Materialbewegungen werden später geladen.",
        )

    def _filter_movements(
        self,
        search_text: str,
    ) -> None:
        self._filter_table(
            self._movement_table,
            search_text,
        )

    def _start_inventory(self) -> None:
        location = self._inventory_location_combo.currentText()

        self._save_inventory_button.setEnabled(
            True,
        )

        self._inventory_status_label.setText(
            f"Inventur für {location} wurde vorbereitet.",
        )

    def _save_inventory(self) -> None:
        self._inventory_status_label.setText(
            "Die Inventurergebnisse werden später gespeichert.",
        )

    def _load_settings(self) -> None:
        """Lädt gespeicherte Einstellungen des Lagermoduls."""

    def _save_settings(self) -> None:
        """Speichert Einstellungen des Lagermoduls."""

    @staticmethod
    def _create_table(
        headers: list[str],
    ) -> QTableWidget:
        table = QTableWidget()
        table.setColumnCount(
            len(headers),
        )
        table.setHorizontalHeaderLabels(
            headers,
        )
        table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows,
        )
        table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers,
        )
        table.verticalHeader().setVisible(False)

        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch,
        )

        return table

    @staticmethod
    def _create_title_label(
        title: str,
    ) -> QLabel:
        label = QLabel(title)
        label.setStyleSheet(
            "font-size: 24px; font-weight: bold;",
        )

        return label

    @staticmethod
    def _create_dashboard_card(
        title: str,
        content: QLabel,
    ) -> QGroupBox:
        group = QGroupBox(title)

        layout = QVBoxLayout(group)
        layout.addWidget(content)

        return group

    @staticmethod
    def _filter_table(
        table: QTableWidget,
        search_text: str,
    ) -> None:
        normalized_search = search_text.strip().lower()

        for row in range(
            table.rowCount(),
        ):
            row_text = WarehousePage._get_table_row_text(
                table,
                row,
            )

            table.setRowHidden(
                row,
                normalized_search
                not in row_text.lower(),
            )

    @staticmethod
    def _get_table_row_text(
        table: QTableWidget,
        row: int,
    ) -> str:
        values: list[str] = []

        for column in range(
            table.columnCount(),
        ):
            item: QTableWidgetItem | None = table.item(
                row,
                column,
            )

            if item is not None:
                values.append(
                    item.text(),
                )

        return " ".join(values)
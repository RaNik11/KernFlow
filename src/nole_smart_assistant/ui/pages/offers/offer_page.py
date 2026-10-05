from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
import xml.etree.ElementTree as ET
from PySide6.QtWidgets import QTreeWidgetItemIterator
from ...shared.pdf_viewer import PdfViewer
from nole_smart_assistant.ui.widgets.refresh_button import RefreshButton
from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    OfferCalculationPlan,
    OfferCalculationPlanBuilder,
)
from taifun.offer_calculation_writer import (
    OfferCalculationWriteResult,
    TaifunOfferCalculationWriter,
)
from PySide6.QtCore import QObject, QLocale, QThread, Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QDoubleSpinBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class GaebPosition:
    position_number: str
    quantity: Decimal
    unit: str
    short_text: str
    long_text: str


@dataclass(frozen=True)
class GaebTitle:
    number: str
    name: str
    positions: tuple[GaebPosition, ...]


@dataclass(frozen=True)
class GaebDocument:
    project_number: str
    project_name: str
    currency: str
    titles: tuple[GaebTitle, ...]

    @property
    def position_count(self) -> int:
        return sum(
            len(title.positions)
            for title in self.titles
        )


class OfferPlanWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(
            self,
            *,
            manufacturer_pdf: Path,
            gaeb_x83: Path,
    ) -> None:
        super().__init__()
        self._manufacturer_pdf = manufacturer_pdf
        self._gaeb_x83 = gaeb_x83

    def run(self) -> None:
        try:
            plan = (
                OfferCalculationPlanBuilder()
                .build(
                    manufacturer_pdf=self._manufacturer_pdf,
                    gaeb_x83=self._gaeb_x83,
                )
            )
        except Exception as error:
            self.failed.emit(str(error))
            return

        self.finished.emit(plan)


class OfferTaifunWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(
            self,
            *,
            plan: OfferCalculationPlan,
            material_multi: Decimal,
            work_time_minutes: Decimal,
            wage_group: int,
    ) -> None:
        super().__init__()
        self._plan = plan
        self._material_multi = material_multi
        self._work_time_minutes = work_time_minutes
        self._wage_group = wage_group

    def run(self) -> None:
        try:
            ready_rows = [
                row
                for row in self._plan.material_rows
                if row.is_ready
            ]

            if not ready_rows:
                raise ValueError(
                    "Keine Position mit Mat.-EK zum Schreiben gefunden."
                )

            result = TaifunOfferCalculationWriter().write(
                material_plan=ready_rows,
                material_multi=self._material_multi,
                work_time_minutes=self._work_time_minutes,
                wage_group=self._wage_group,
            )
        except Exception as error:
            self.failed.emit(str(error))
            return

        self.finished.emit(result)


class OfferPage(QWidget):
    """Arbeitsbereich für die automatische Angebotskalkulation."""

    POSITION_ROLE = Qt.ItemDataRole.UserRole

    def __init__(self) -> None:
        super().__init__()

        self._selected_gaeb_file: Path | None = None
        self._selected_manufacturer_file: Path | None = None
        self._gaeb_document: GaebDocument | None = None
        self._manufacturer_panel_is_enlarged = False
        self._plan_builder = OfferCalculationPlanBuilder()
        self._plan_thread: QThread | None = None
        self._plan_worker: OfferPlanWorker | None = None
        self._taifun_thread: QThread | None = None
        self._taifun_worker: OfferTaifunWorker | None = None

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._reset_page()

    def _create_widgets(self) -> None:
        self._title_label = QLabel(
            "Angebotskalkulation",
        )
        self._title_label.setStyleSheet(
            "font-size: 24px; font-weight: bold;",
        )

        self._refresh_button = RefreshButton()
        self._refresh_button.setToolTip("Aktualisieren")

        self._project_summary_label = QLabel(
            "Kein Projekt geladen.",
        )

        german_locale = QLocale(
            QLocale.Language.German,
            QLocale.Country.Germany,
        )

        self._material_multi_spinbox = QDoubleSpinBox()
        self._material_multi_spinbox.setLocale(
            german_locale,
        )
        self._material_multi_spinbox.setDecimals(
            2,
        )
        self._material_multi_spinbox.setRange(
            0.01,
            99.99,
        )
        self._material_multi_spinbox.setSingleStep(
            0.01,
        )
        self._material_multi_spinbox.setValue(
            1.15,
        )
        self._material_multi_spinbox.setMaximumWidth(
            120,
        )
        self._material_multi_spinbox.setToolTip(
            (
                "Wert für das TAIFUN-Feld Material Multi. "
                "Der Wert wird unverändert auf die Positionen übernommen."
            ),
        )

        self._arbeitszeit_spinbox = QDoubleSpinBox()
        self._arbeitszeit_spinbox.setLocale(
            german_locale,
        )
        self._arbeitszeit_spinbox.setDecimals(
            2,
        )
        self._arbeitszeit_spinbox.setRange(
            0.00,
            999.99,
        )
        self._arbeitszeit_spinbox.setSingleStep(
            0.05,
        )
        self._arbeitszeit_spinbox.setValue(
            0.30,
        )
        self._arbeitszeit_spinbox.setMaximumWidth(
            120,
        )
        self._arbeitszeit_spinbox.setToolTip(
            (
                "Wert für das TAIFUN-Feld Lohn: Zeit in Minuten. "
                "Der Wert wird unverändert auf die Positionen übernommen."
            ),
        )

        self._lohngruppe_spinbox = QSpinBox()
        self._lohngruppe_spinbox.setRange(
            1,
            99,
        )
        self._lohngruppe_spinbox.setSingleStep(
            1,
        )
        self._lohngruppe_spinbox.setValue(
            9,
        )
        self._lohngruppe_spinbox.setMaximumWidth(
            100,
        )
        self._lohngruppe_spinbox.setToolTip(
            (
                "Wert für das TAIFUN-Feld Lohngruppe. "
                "Der Wert wird unverändert auf die Positionen übernommen."
            ),
        )

        self._apply_global_values_button = QPushButton(
            "Werte auf alle Positionen übernehmen",
        )
        self._apply_global_values_button.setEnabled(False)

        self._select_gaeb_button = QPushButton(
            "GAEB-Datei auswählen",
        )

        self._enlarge_gaeb_button = QPushButton(
            "Größer",
        )
        self._enlarge_gaeb_button.setEnabled(False)

        self._gaeb_file_label = QLabel(
            "Keine GAEB-Datei ausgewählt.",
        )
        self._gaeb_file_label.setWordWrap(True)

        self._gaeb_tree = QTreeWidget()
        self._gaeb_tree.setColumnCount(1)
        self._gaeb_tree.setHeaderLabels(
            ["GAEB-Leistungsverzeichnis"],
        )
        self._gaeb_tree.setAlternatingRowColors(True)
        self._gaeb_tree.setRootIsDecorated(True)
        self._gaeb_tree.setUniformRowHeights(True)
        self._gaeb_tree.setStyleSheet(
            """
            QTreeWidget {
                background-color: #18233f;
                alternate-background-color: #202d4d;
                color: #ffffff;
                border: 1px solid #33456f;
                outline: none;
            }

            QTreeWidget::item {
                min-height: 24px;
                padding: 2px 4px;
                color: #ffffff;
            }

            QTreeWidget::item:selected {
                background-color: #2f6fed;
                color: #ffffff;
            }

            QTreeWidget::item:hover {
                background-color: #29395e;
            }

            QHeaderView::section {
                background-color: #202d4d;
                color: #ffffff;
                border: 1px solid #33456f;
                padding: 6px;
                font-weight: bold;
            }
            """,
        )

        self._gaeb_tree.header().setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch,
        )

        self._select_manufacturer_button = QPushButton(
            "Hersteller-PDF auswählen",
        )

        self._enlarge_manufacturer_button = QPushButton(
            "Größer",
        )
        self._enlarge_manufacturer_button.setEnabled(False)

        self._manufacturer_file_label = QLabel(
            "Kein Herstellerangebot ausgewählt.",
        )
        self._manufacturer_file_label.setWordWrap(True)

        self._manufacturer_pdf_viewer = PdfViewer()

        self._calculation_table = QTableWidget()
        self._calculation_table.setColumnCount(9)
        self._calculation_table.setHorizontalHeaderLabels(
            [
                "Position",
                "Beschreibung",
                "Menge",
                "Einheit",
                "Mat.-EK",
                "Material Multi",
                "Arbeitszeit",
                "Lohngruppe",
                "Status",
            ],
        )

        self._calculation_table.setAlternatingRowColors(True)
        self._calculation_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows,
        )
        self._calculation_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection,
        )
        self._calculation_table.verticalHeader().setVisible(False)

        calculation_header = self._calculation_table.horizontalHeader()
        calculation_header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        calculation_header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch,
        )

        for column in range(2, 9):
            calculation_header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents,
            )

        self._ready_count_label = QLabel(
            "0 / 0 Positionen bereit",
        )

        self._transfer_to_taifun_button = QPushButton(
            "In Taifun übernehmen",
        )
        self._transfer_to_taifun_button.setEnabled(False)

        self._status_label = QLabel(
            "Bereit.",
        )

    def _connect_signals(self) -> None:
        self._refresh_button.refresh_clicked.connect(
            self._refresh_page,
        )

        self._select_gaeb_button.clicked.connect(
            self._select_gaeb_file,
        )
        self._enlarge_manufacturer_button.clicked.connect(
            self._toggle_manufacturer_panel,
        )
        self._select_manufacturer_button.clicked.connect(
            self._select_manufacturer_file,
        )

        self._gaeb_tree.currentItemChanged.connect(
            self._select_position_in_table,
        )

        self._calculation_table.itemSelectionChanged.connect(
            self._select_position_in_tree,
        )

        self._apply_global_values_button.clicked.connect(
            self._apply_global_values,
        )
        self._transfer_to_taifun_button.clicked.connect(
            self._transfer_to_taifun,
        )

    def _refresh_page(self) -> None:
        if self._plan_thread is not None or self._taifun_thread is not None:
            self._status_label.setText(
                "Aktualisieren ist während eines laufenden Vorgangs nicht möglich.",
            )
            return

        if (
                self._selected_gaeb_file is None
                and self._selected_manufacturer_file is None
        ):
            self._status_label.setText(
                "Keine Daten zum Aktualisieren geladen.",
            )
            return

        self._refresh_button.setEnabled(False)
        self._status_label.setText(
            "Daten werden aktualisiert ...",
        )

        try:
            if self._selected_gaeb_file is not None:
                self._load_gaeb_file()

            if self._selected_manufacturer_file is not None:
                loaded = self._manufacturer_pdf_viewer.load_file(
                    self._selected_manufacturer_file,
                )

                if not loaded:
                    self._status_label.setText(
                        "Herstellerangebot konnte nicht aktualisiert werden.",
                    )
                    return

                self._manufacturer_file_label.setText(
                    self._selected_manufacturer_file.name,
                )
                self._enlarge_manufacturer_button.setEnabled(True)

            self._ready_count_label.setText(
                f"0 / {self._calculation_table.rowCount()} Positionen bereit",
            )
            self._status_label.setText(
                "Daten wurden aktualisiert.",
            )
            self._update_transfer_button_state()
        finally:
            self._refresh_button.setEnabled(True)

    def _build_ui(self) -> None:
        top_layout = QHBoxLayout()
        top_layout.addWidget(
            self._title_label,
        )
        top_layout.addWidget(
            self._refresh_button,
        )
        top_layout.addStretch()
        top_layout.addWidget(
            self._project_summary_label,
        )

        self._global_settings_panel = (
            self._build_global_settings_panel()
        )

        self._main_splitter = QSplitter(
            Qt.Orientation.Horizontal,
        )

        self._gaeb_panel = self._build_gaeb_panel()
        self._calculation_panel = self._build_calculation_panel()
        self._manufacturer_panel = self._build_manufacturer_panel()

        self._main_splitter.addWidget(
            self._gaeb_panel,
        )

        self._main_splitter.addWidget(
            self._calculation_panel,
        )

        self._main_splitter.addWidget(
            self._manufacturer_panel,
        )

        self._main_splitter.setStretchFactor(
            0,
            2,
        )
        self._main_splitter.setStretchFactor(
            1,
            5,
        )
        self._main_splitter.setStretchFactor(
            2,
            2,
        )

        self._main_splitter.setSizes(
            [280, 650, 520],
        )

        bottom_layout = QHBoxLayout()
        bottom_layout.addWidget(
            self._status_label,
        )
        bottom_layout.addStretch()
        bottom_layout.addWidget(
            self._ready_count_label,
        )
        bottom_layout.addWidget(
            self._transfer_to_taifun_button,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            20,
            20,
            20,
            20,
        )
        layout.setSpacing(12)

        layout.addLayout(
            top_layout,
        )
        layout.addWidget(
            self._global_settings_panel,
        )
        layout.addWidget(
            self._main_splitter,
            1,
        )
        layout.addLayout(
            bottom_layout,
        )

    def _build_global_settings_panel(self) -> QGroupBox:
        panel = QGroupBox(
            "Globale Angebotswerte",
        )
        panel.setStyleSheet(
            """
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                border: 1px solid #33456f;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
            }

            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
            }
            """,
        )

        material_multi_label = QLabel(
            "Material Multi:",
        )
        arbeitszeit_label = QLabel(
            "Arbeitszeit:",
        )
        lohngruppe_label = QLabel(
            "Lohngruppe:",
        )

        hint_label = QLabel(
            (
                "Die Werte werden nicht berechnet. "
                "Sie werden nur in die Positionsfelder übernommen."
            ),
        )
        hint_label.setWordWrap(True)
        hint_label.setStyleSheet(
            "color: #aebbd6;",
        )

        layout = QHBoxLayout(panel)
        layout.setContentsMargins(
            14,
            16,
            14,
            12,
        )
        layout.setSpacing(10)

        layout.addWidget(
            material_multi_label,
        )
        layout.addWidget(
            self._material_multi_spinbox,
        )
        layout.addSpacing(12)
        layout.addWidget(
            arbeitszeit_label,
        )
        layout.addWidget(
            self._arbeitszeit_spinbox,
        )
        layout.addSpacing(12)
        layout.addWidget(
            lohngruppe_label,
        )
        layout.addWidget(
            self._lohngruppe_spinbox,
        )
        layout.addSpacing(18)
        layout.addWidget(
            hint_label,
            1,
        )
        layout.addWidget(
            self._apply_global_values_button,
        )

        return panel

    def _apply_global_values(self) -> None:
        if self._gaeb_document is None:
            QMessageBox.warning(
                self,
                "Keine GAEB-Datei",
                "Bitte zuerst eine GAEB-Datei laden.",
            )
            return

        material_multi = self._format_calculation_value(
            self._material_multi_spinbox.value(),
        )
        arbeitszeit = self._format_calculation_value(
            self._arbeitszeit_spinbox.value(),
        )
        lohngruppe = str(
            self._lohngruppe_spinbox.value(),
        )

        for row in range(
                self._calculation_table.rowCount(),
        ):
            self._set_table_item(
                row,
                5,
                material_multi,
                editable=True,
            )
            self._set_table_item(
                row,
                6,
                arbeitszeit,
                editable=True,
            )
            self._set_table_item(
                row,
                7,
                lohngruppe,
                editable=True,
            )

        self._status_label.setText(
            (
                f"Material Multi {material_multi}, "
                f"Arbeitszeit {arbeitszeit} und "
                f"Lohngruppe {lohngruppe} wurden "
                "auf alle Positionen übernommen."
            ),
        )

    @staticmethod
    def _format_calculation_value(
            value: float,
    ) -> str:
        return format(
            Decimal(str(value)).quantize(
                Decimal("0.01"),
            ),
            ".2f",
        ).replace(
            ".",
            ",",
        )

    def _update_transfer_button_state(self) -> None:
        is_running = (
                self._plan_thread is not None
                or self._taifun_thread is not None
        )
        self._transfer_to_taifun_button.setEnabled(
            self._gaeb_document is not None
            and self._selected_gaeb_file is not None
            and self._selected_manufacturer_file is not None
            and not is_running
        )

    def _transfer_to_taifun(self) -> None:
        if self._selected_gaeb_file is None or self._gaeb_document is None:
            QMessageBox.warning(
                self,
                "Keine GAEB-Datei",
                "Bitte zuerst eine GAEB-Datei laden.",
            )
            return

        if self._selected_manufacturer_file is None:
            QMessageBox.warning(
                self,
                "Kein Herstellerangebot",
                "Bitte zuerst ein Herstellerangebot laden.",
            )
            return

        if (
                self._plan_thread is not None
                or self._taifun_thread is not None
        ):
            return

        self._apply_global_values()
        self._set_transfer_controls_enabled(False)
        self._status_label.setText(
            "Herstellerangebot und GAEB werden im Hintergrund abgeglichen ...",
        )

        thread = QThread(self)
        worker = OfferPlanWorker(
            manufacturer_pdf=self._selected_manufacturer_file,
            gaeb_x83=self._selected_gaeb_file,
        )
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.finished.connect(self._offer_plan_finished)
        worker.failed.connect(self._offer_plan_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._clear_plan_worker)

        self._plan_thread = thread
        self._plan_worker = worker
        self._update_transfer_button_state()
        thread.start()

    def _offer_plan_finished(
            self,
            plan: OfferCalculationPlan,
    ) -> None:
        table_row_count = self._calculation_table.rowCount()
        plan_row_count = len(plan.material_rows)
        self._show_material_plan_in_table(plan)
        self._status_label.setText(
            (
                f"{plan.material_written_count} Mat.-EK bereit, "
                f"{plan.material_skipped_count} Mat.-EK bleiben unverändert. "
                f"Globale Werte: {plan_row_count} Positionen."
            ),
        )

        answer = QMessageBox.question(
            self,
            "In TAIFUN übernehmen",
            (
                "Das passende TAIFUN-Projekt muss geöffnet sein.\n\n"
                f"Mat.-EK schreiben: {plan.material_written_count}\n"
                f"Mat.-EK unverändert lassen: "
                f"{plan.material_skipped_count}\n"
                f"Globale Werte schreiben: {plan_row_count} Positionen\n"
                f"Material Multi: "
                f"{self._format_calculation_value(self._material_multi_spinbox.value())}\n"
                f"Arbeitszeit: "
                f"{self._format_calculation_value(self._arbeitszeit_spinbox.value())}\n"
                f"Lohngruppe: {self._lohngruppe_spinbox.value()}\n\n"
                "Jetzt in TAIFUN schreiben?"
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            self._status_label.setText(
                "TAIFUN-Übernahme wurde abgebrochen.",
            )
            return

        self._start_taifun_writer(plan)

    def _offer_plan_failed(
            self,
            message: str,
    ) -> None:
        QMessageBox.critical(
            self,
            "Angebotsdaten konnten nicht vorbereitet werden",
            message,
        )
        self._status_label.setText(
            "Angebotsdaten konnten nicht vorbereitet werden.",
        )

    def _clear_plan_worker(self) -> None:
        self._plan_thread = None
        self._plan_worker = None

        if self._taifun_thread is None:
            self._set_transfer_controls_enabled(True)

        self._update_transfer_button_state()

    def _show_material_plan_in_table(
            self,
            plan: OfferCalculationPlan,
    ) -> None:
        table_row_count = self._calculation_table.rowCount()
        ready_count = 0

        previous_updates_enabled = (
            self._calculation_table.updatesEnabled()
        )
        previous_signals_blocked = (
            self._calculation_table.blockSignals(True)
        )
        self._calculation_table.setUpdatesEnabled(False)

        try:
            for material_row in plan.material_rows:
                gaeb_position_index = material_row.gaeb_position_index

                if gaeb_position_index is None:
                    raise ValueError(
                        "Materialposition ohne GAEB-Index: "
                        f"{material_row.position_number}"
                    )

                row_index = int(gaeb_position_index)

                if not 0 <= row_index < table_row_count:
                    raise ValueError(
                        "GAEB-Index liegt außerhalb der NSA-Tabelle: "
                        f"Position={material_row.position_number}, "
                        f"Index={row_index}, "
                        f"Tabellenzeilen={table_row_count}."
                    )

                if material_row.material_price is None:
                    self._set_table_item(
                        row_index,
                        4,
                        "",
                        editable=True,
                    )
                    self._set_table_item(
                        row_index,
                        8,
                        "Ohne Mat.-EK",
                        editable=False,
                    )
                    continue

                self._set_table_item(
                    row_index,
                    4,
                    self._format_calculation_value(
                        float(material_row.material_price),
                    ),
                    editable=True,
                )
                self._set_table_item(
                    row_index,
                    8,
                    "Bereit",
                    editable=False,
                )
                ready_count += 1
        finally:
            self._calculation_table.blockSignals(
                previous_signals_blocked,
            )
            self._calculation_table.setUpdatesEnabled(
                previous_updates_enabled,
            )
            self._calculation_table.viewport().update()

        self._ready_count_label.setText(
            f"{ready_count} / {table_row_count} Positionen bereit",
        )

    def _start_taifun_writer(
            self,
            plan: OfferCalculationPlan,
    ) -> None:
        material_multi = Decimal(
            str(self._material_multi_spinbox.value()),
        )
        work_time_minutes = Decimal(
            str(self._arbeitszeit_spinbox.value()),
        )
        wage_group = self._lohngruppe_spinbox.value()

        thread = QThread(self)
        worker = OfferTaifunWorker(
            plan=plan,
            material_multi=material_multi,
            work_time_minutes=work_time_minutes,
            wage_group=wage_group,
        )
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.finished.connect(self._taifun_write_finished)
        worker.failed.connect(self._taifun_write_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._clear_taifun_worker)

        self._taifun_thread = thread
        self._taifun_worker = worker
        self._set_transfer_controls_enabled(False)
        self._status_label.setText(
            "TAIFUN wird beschrieben. Bitte nicht in TAIFUN klicken ...",
        )
        thread.start()

    def _taifun_write_finished(
            self,
            result: OfferCalculationWriteResult,
    ) -> None:
        self._status_label.setText(
            (
                f"TAIFUN fertig: {result.material_written} Mat.-EK "
                f"geschrieben, {result.material_skipped} unverändert, "
                f"globale Werte auf {result.material_multi_written} "
                "Positionen geprüft."
            ),
        )
        QMessageBox.information(
            self,
            "TAIFUN-Übernahme abgeschlossen",
            (
                f"Mat.-EK geschrieben: {result.material_written}\n"
                f"Mat.-EK unverändert: {result.material_skipped}\n"
                f"Material Multi geschrieben: "
                f"{result.material_multi_written}\n"
                f"Arbeitszeit geschrieben: {result.work_time_written}\n"
                f"Lohngruppe geschrieben: {result.wage_group_written}"
            ),
        )

    def _taifun_write_failed(self, message: str) -> None:
        self._status_label.setText(
            "TAIFUN-Übernahme ist fehlgeschlagen.",
        )
        QMessageBox.critical(
            self,
            "TAIFUN-Übernahme fehlgeschlagen",
            message,
        )

    def _clear_taifun_worker(self) -> None:
        self._taifun_thread = None
        self._taifun_worker = None
        self._set_transfer_controls_enabled(True)
        self._update_transfer_button_state()

    def _set_transfer_controls_enabled(self, enabled: bool) -> None:
        self._select_gaeb_button.setEnabled(enabled)
        self._select_manufacturer_button.setEnabled(enabled)
        self._apply_global_values_button.setEnabled(
            enabled and self._gaeb_document is not None,
        )
        self._material_multi_spinbox.setEnabled(enabled)
        self._arbeitszeit_spinbox.setEnabled(enabled)
        self._lohngruppe_spinbox.setEnabled(enabled)
        self._transfer_to_taifun_button.setEnabled(False)

    def _toggle_manufacturer_panel(self) -> None:
        if not self._manufacturer_panel_is_enlarged:
            self._main_splitter.setSizes(
                [0, 0, 1400],
            )

            self._gaeb_panel.setVisible(
                False,
            )

            self._calculation_panel.setVisible(
                False,
            )

            self._enlarge_manufacturer_button.setText(
                "Zurück",
            )

            self._manufacturer_panel_is_enlarged = True
            return

        self._gaeb_panel.setVisible(
            True,
        )

        self._calculation_panel.setVisible(
            True,
        )

        self._main_splitter.setSizes(
            [280, 650, 520],
        )

        self._enlarge_manufacturer_button.setText(
            "Größer",
        )

        self._manufacturer_panel_is_enlarged = False

    def _build_gaeb_panel(self) -> QFrame:
        panel = self._create_panel()

        title = QLabel(
            "GAEB / LV",
        )
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold;",
        )

        button_layout = QHBoxLayout()
        button_layout.addWidget(
            self._select_gaeb_button,
        )
        button_layout.addWidget(
            self._enlarge_gaeb_button,
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            12,
            12,
            12,
            12,
        )
        layout.addWidget(
            title,
        )
        layout.addLayout(
            button_layout,
        )
        layout.addWidget(
            self._gaeb_file_label,
        )
        layout.addWidget(
            self._gaeb_tree,
            1,
        )

        return panel

    def _build_calculation_panel(self) -> QFrame:
        panel = self._create_panel()

        title = QLabel(
            "Alle richtigen Daten für Taifun",
        )
        title.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )
        title.setStyleSheet(
            "font-size: 22px; font-weight: bold;",
        )

        hint = QLabel(
            (
                "GAEB-Struktur, Materialpreise, Material Multi, "
                "Arbeitszeiten und Lohngruppen"
            ),
        )
        hint.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            12,
            12,
            12,
            12,
        )
        layout.addWidget(
            title,
        )
        layout.addWidget(
            hint,
        )
        layout.addWidget(
            self._calculation_table,
            1,
        )

        return panel

    def _build_manufacturer_panel(self) -> QFrame:
        panel = self._create_panel()

        title = QLabel(
            "Herstellerangebot",
        )
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold;",
        )

        button_layout = QHBoxLayout()
        button_layout.addWidget(
            self._select_manufacturer_button,
        )
        button_layout.addWidget(
            self._enlarge_manufacturer_button,
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            12,
            12,
            12,
            12,
        )
        layout.addWidget(
            title,
        )
        layout.addLayout(
            button_layout,
        )
        layout.addWidget(
            self._manufacturer_file_label,
        )
        layout.addWidget(
            self._manufacturer_pdf_viewer,
            1,
        )

        return panel

    @staticmethod
    def _create_panel() -> QFrame:
        panel = QFrame()
        panel.setFrameShape(
            QFrame.Shape.StyledPanel,
        )

        return panel

    def _select_gaeb_file(self) -> None:
        selected_file, _ = QFileDialog.getOpenFileName(
            self,
            "GAEB-Datei auswählen",
            "",
            (
                "GAEB-Dateien "
                "(*.x83 *.X83 *.d83 *.D83 *.p83 *.P83);;"
                "Alle Dateien (*)"
            ),
        )

        if not selected_file:
            return

        self._selected_gaeb_file = Path(
            selected_file,
        )

        self._load_gaeb_file()

    def _select_manufacturer_file(self) -> None:
        selected_file, _ = QFileDialog.getOpenFileName(
            self,
            "Herstellerangebot auswählen",
            "",
            "PDF-Dateien (*.pdf *.PDF);;Alle Dateien (*)",
        )

        if not selected_file:
            return

        selected_path = Path(
            selected_file,
        )

        loaded = self._manufacturer_pdf_viewer.load_file(
            selected_path,
        )

        if not loaded:
            return

        self._selected_manufacturer_file = selected_path

        self._manufacturer_file_label.setText(
            selected_path.name,
        )

        self._enlarge_manufacturer_button.setEnabled(
            True,
        )

        self._status_label.setText(
            "Herstellerangebot wurde geladen.",
        )

        self._update_transfer_button_state()

    def _load_gaeb_file(self) -> None:
        if self._selected_gaeb_file is None:
            return

        self._status_label.setText(
            "GAEB-Datei wird gelesen ...",
        )

        try:
            document = self._parse_gaeb_file(
                self._selected_gaeb_file,
            )
        except (
                ET.ParseError,
                OSError,
                ValueError,
        ) as error:
            QMessageBox.critical(
                self,
                "GAEB-Datei konnte nicht gelesen werden",
                str(error),
            )

            self._status_label.setText(
                "GAEB-Datei konnte nicht geladen werden.",
            )
            return

        self._gaeb_document = document

        self._gaeb_file_label.setText(
            self._selected_gaeb_file.name,
        )

        self._project_summary_label.setText(
            (
                f"{document.project_name}  |  "
                f"{document.position_count} Positionen  |  "
                f"{document.currency}"
            ),
        )

        self._populate_gaeb_tree(
            document,
        )

        self._populate_calculation_table(
            document,
        )

        self._enlarge_gaeb_button.setEnabled(
            True,
        )

        self._apply_global_values_button.setEnabled(
            True,
        )

        self._ready_count_label.setText(
            f"0 / {document.position_count} Positionen bereit",
        )

        self._status_label.setText(
            (
                f"GAEB geladen: "
                f"{len(document.titles)} Titel, "
                f"{document.position_count} Positionen."
            ),
        )

        self._update_transfer_button_state()

    def _populate_gaeb_tree(
            self,
            document: GaebDocument,
    ) -> None:
        self._gaeb_tree.clear()

        for title in document.titles:
            title_item = QTreeWidgetItem(
                [
                    f"{title.number} - {title.name}",
                ],
            )

            title_font = title_item.font(
                0,
            )
            title_font.setBold(
                True,
            )
            title_item.setFont(
                0,
                title_font,
            )

            self._gaeb_tree.addTopLevelItem(
                title_item,
            )

            for position in title.positions:
                position_item = QTreeWidgetItem(
                    [
                        (
                            f"{position.position_number} - "
                            f"{position.short_text}"
                        ),
                    ],
                )

                position_item.setData(
                    0,
                    self.POSITION_ROLE,
                    position.position_number,
                )

                title_item.addChild(
                    position_item,
                )

            title_item.setExpanded(
                True,
            )

    def _populate_calculation_table(
            self,
            document: GaebDocument,
    ) -> None:
        self._calculation_table.setRowCount(
            document.position_count,
        )

        row = 0

        for title in document.titles:
            for position in title.positions:
                self._set_table_item(
                    row,
                    0,
                    position.position_number,
                    editable=False,
                )

                self._set_table_item(
                    row,
                    1,
                    position.short_text,
                    editable=True,
                )

                self._set_table_item(
                    row,
                    2,
                    self._format_quantity(
                        position.quantity,
                    ),
                    editable=False,
                )

                self._set_table_item(
                    row,
                    3,
                    position.unit,
                    editable=False,
                )

                self._set_table_item(
                    row,
                    4,
                    "",
                    editable=True,
                )

                self._set_table_item(
                    row,
                    5,
                    "",
                    editable=True,
                )

                self._set_table_item(
                    row,
                    6,
                    "",
                    editable=True,
                )

                self._set_table_item(
                    row,
                    7,
                    "",
                    editable=True,
                )

                self._set_table_item(
                    row,
                    8,
                    "Offen",
                    editable=False,
                )

                row += 1

    def _set_table_item(
            self,
            row: int,
            column: int,
            text: str,
            *,
            editable: bool,
    ) -> None:
        item = QTableWidgetItem(
            text,
        )

        if not editable:
            item.setFlags(
                item.flags()
                & ~Qt.ItemFlag.ItemIsEditable,
            )

        self._calculation_table.setItem(
            row,
            column,
            item,
        )

    def _select_position_in_table(
            self,
            current_item: QTreeWidgetItem | None,
            previous_item: QTreeWidgetItem | None,
    ) -> None:
        del previous_item

        if current_item is None:
            return

        position_number = current_item.data(
            0,
            self.POSITION_ROLE,
        )

        if not position_number:
            return

        for row in range(
                self._calculation_table.rowCount(),
        ):
            item = self._calculation_table.item(
                row,
                0,
            )

            if (
                    item is not None
                    and item.text() == position_number
            ):
                self._calculation_table.selectRow(
                    row,
                )
                self._calculation_table.scrollToItem(
                    item,
                )
                return

    def _select_position_in_tree(self) -> None:
        selected_rows = (
            self._calculation_table
            .selectionModel()
            .selectedRows()
        )

        if not selected_rows:
            return

        row = selected_rows[0].row()

        position_item = self._calculation_table.item(
            row,
            0,
        )

        if position_item is None:
            return

        position_number = position_item.text()

        iterator = QTreeWidgetItemIterator(
            self._gaeb_tree,
        )

        while iterator.value():
            tree_item = iterator.value()

            if (
                    tree_item.data(
                        0,
                        self.POSITION_ROLE,
                    )
                    == position_number
            ):
                self._gaeb_tree.setCurrentItem(
                    tree_item,
                )
                return

            iterator += 1

    def _reset_page(self) -> None:
        self._gaeb_tree.clear()
        self._calculation_table.setRowCount(
            0,
        )

        self._manufacturer_pdf_viewer.clear()
        self._project_summary_label.setText(
            "Kein Projekt geladen.",
        )

        self._gaeb_file_label.setText(
            "Keine GAEB-Datei ausgewählt.",
        )

        self._manufacturer_file_label.setText(
            "Kein Herstellerangebot ausgewählt.",
        )

        self._ready_count_label.setText(
            "0 / 0 Positionen bereit",
        )

        self._transfer_to_taifun_button.setEnabled(
            False,
        )

        self._apply_global_values_button.setEnabled(
            False,
        )
        self._material_multi_spinbox.setValue(
            1.15,
        )
        self._arbeitszeit_spinbox.setValue(
            0.30,
        )
        self._lohngruppe_spinbox.setValue(
            9,
        )

        self._status_label.setText(
            "Bereit.",
        )

    @classmethod
    def _parse_gaeb_file(
            cls,
            file_path: Path,
    ) -> GaebDocument:
        if not file_path.exists():
            raise ValueError(
                f"Datei wurde nicht gefunden:\n{file_path}",
            )

        root = ET.parse(
            file_path,
        ).getroot()

        project_info = cls._find_first_child(
            root,
            "PrjInfo",
        )

        project_number = cls._child_text(
            project_info,
            "NamePrj",
        )

        project_name = cls._child_text(
            project_info,
            "LblPrj",
        )

        award_info = cls._find_first_child(
            root,
            "AwardInfo",
        )

        currency = cls._child_text(
            award_info,
            "Cur",
        )

        titles = tuple(
            cls._parse_titles(
                root,
            ),
        )

        if not titles:
            raise ValueError(
                "Die GAEB-Datei enthält keine Titel.",
            )

        return GaebDocument(
            project_number=project_number,
            project_name=project_name,
            currency=currency,
            titles=titles,
        )

    @classmethod
    def _parse_titles(
            cls,
            root: ET.Element,
    ) -> list[GaebTitle]:
        titles: list[GaebTitle] = []
        parent_by_element = {
            child: parent
            for parent in root.iter()
            for child in parent
        }

        for category_element in cls._iter_elements(
                root,
                "BoQCtgy",
        ):
            title_parts: list[str] = []
            current: ET.Element | None = category_element

            while current is not None:
                if cls._local_name(current.tag) == "BoQCtgy":
                    number_part = current.attrib.get(
                        "RNoPart",
                        "",
                    ).strip()
                    if number_part:
                        title_parts.append(number_part)

                current = parent_by_element.get(current)

            title_number = ".".join(reversed(title_parts))
            title_name = cls._child_text(
                category_element,
                "LblTx",
            )

            positions = tuple(
                cls._parse_positions(
                    category_element,
                    title_number,
                ),
            )

            if not positions:
                continue

            titles.append(
                GaebTitle(
                    number=title_number,
                    name=title_name,
                    positions=positions,
                ),
            )

        return titles

    @classmethod
    def _parse_positions(
            cls,
            category_element: ET.Element,
            title_number: str,
    ) -> list[GaebPosition]:
        positions: list[GaebPosition] = []
        parent_by_element = {
            child: parent
            for parent in category_element.iter()
            for child in parent
        }

        for item_element in cls._iter_elements(
                category_element,
                "Item",
        ):
            current = parent_by_element.get(item_element)
            nearest_category: ET.Element | None = None

            while current is not None:
                if cls._local_name(current.tag) == "BoQCtgy":
                    nearest_category = current
                    break
                current = parent_by_element.get(current)

            if nearest_category is not category_element:
                continue

            item_number = (
                item_element.attrib.get(
                    "RNoPart",
                    "",
                ).strip()
            )

            quantity = cls._parse_decimal(
                cls._child_text(
                    item_element,
                    "Qty",
                ),
            )

            unit = cls._child_text(
                item_element,
                "QU",
            )

            description_element = cls._find_direct_child(
                item_element,
                "Description",
            )

            short_text = cls._extract_description_text(
                description_element,
                "OutlineText",
            )

            long_text = cls._extract_description_text(
                description_element,
                "DetailTxt",
            )

            if not short_text:
                short_text = long_text

            if not long_text:
                long_text = short_text

            positions.append(
                GaebPosition(
                    position_number=(
                        cls._build_position_number(
                            title_number,
                            item_number,
                        )
                    ),
                    quantity=quantity,
                    unit=unit,
                    short_text=short_text,
                    long_text=long_text,
                ),
            )

        return positions

    @staticmethod
    def _build_position_number(
            title_number: str,
            item_number: str,
    ) -> str:
        if (
                "." not in title_number
                and title_number.isdigit()
                and item_number.isdigit()
        ):
            return (
                    title_number.zfill(2)
                    + item_number.zfill(6)
            )

        if title_number:
            return f"{title_number}.{item_number}"

        return item_number

    @classmethod
    def _extract_description_text(
            cls,
            description_element: ET.Element | None,
            element_name: str,
    ) -> str:
        if description_element is None:
            return ""

        target_element = cls._find_first_child(
            description_element,
            element_name,
        )

        if target_element is None:
            return ""

        return cls._normalize_text(
            " ".join(
                target_element.itertext(),
            ),
        )

    @staticmethod
    def _parse_decimal(
            raw_value: str,
    ) -> Decimal:
        normalized_value = (
            raw_value
            .strip()
            .replace(" ", "")
            .replace(",", ".")
        )

        if not normalized_value:
            return Decimal("0")

        try:
            return Decimal(
                normalized_value,
            )
        except InvalidOperation as error:
            raise ValueError(
                f"Ungültige GAEB-Menge: {raw_value}",
            ) from error

    @staticmethod
    def _format_quantity(
            quantity: Decimal,
    ) -> str:
        normalized_quantity = quantity.normalize()

        if normalized_quantity == normalized_quantity.to_integral():
            return str(
                normalized_quantity.quantize(
                    Decimal("1"),
                ),
            )

        return format(
            normalized_quantity,
            "f",
        ).replace(
            ".",
            ",",
        )

    @staticmethod
    def _normalize_text(
            raw_text: str,
    ) -> str:
        return " ".join(
            raw_text.split(),
        )

    @classmethod
    def _child_text(
            cls,
            parent: ET.Element | None,
            child_name: str,
    ) -> str:
        if parent is None:
            return ""

        child = cls._find_direct_child(
            parent,
            child_name,
        )

        if child is None:
            return ""

        return cls._normalize_text(
            " ".join(
                child.itertext(),
            ),
        )

    @classmethod
    def _find_direct_child(
            cls,
            parent: ET.Element,
            element_name: str,
    ) -> ET.Element | None:
        for child in parent:
            if cls._local_name(
                    child.tag,
            ) == element_name:
                return child

        return None

    @classmethod
    def _find_first_child(
            cls,
            parent: ET.Element,
            element_name: str,
    ) -> ET.Element | None:
        for element in parent.iter():
            if cls._local_name(
                    element.tag,
            ) == element_name:
                return element

        return None

    @classmethod
    def _iter_elements(
            cls,
            parent: ET.Element,
            element_name: str,
    ):
        for element in parent.iter():
            if cls._local_name(
                    element.tag,
            ) == element_name:
                yield element

    @staticmethod
    def _local_name(
            tag: str,
    ) -> str:
        return tag.rsplit(
            "}",
            maxsplit=1,
        )[-1]

    @staticmethod
    def _to_taifun_position_number(
            displayed_position: str,
    ) -> str:
        parts = [
            part.strip()
            for part in displayed_position.split(".")
            if part.strip()
        ]

        if len(parts) == 3:
            first_category = int(parts[0])
            second_category = int(parts[1])
            item_number = int(parts[2])

            return (
                f"{first_category:02d}"
                f"{second_category:02d}"
                f"{item_number:04d}"
            )

        compact = "".join(
            character
            for character in displayed_position
            if character.isdigit()
        )

        if len(compact) == 8:
            return compact

        raise ValueError(
            "Ungültige Positionsnummer in der NSA-Tabelle: "
            f"{displayed_position!r}"
        )

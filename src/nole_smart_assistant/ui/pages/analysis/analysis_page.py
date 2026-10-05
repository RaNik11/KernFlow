from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QThread,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    MissingMaterialPosition,
    OfferCalculationPlan,
    OfferCalculationPlanBuilder,
)
from nole_smart_assistant.infrastructure.export.missing_material_excel_exporter import (
    MissingMaterialExcelExporter,
)
from nole_smart_assistant.ui.shared.pdf_viewer import (
    PdfViewer,
)


ABSENT_REASON = "Nicht im Preisangebot enthalten"
ZERO_PRICE_REASON = (
    "Im Preisangebot enthalten, aber Preis ist 0"
)


class AnalysisPlanWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        *,
        manufacturer_pdf: Path,
        gaeb_x83: Path,
        plan_builder: OfferCalculationPlanBuilder,
    ) -> None:
        super().__init__()

        self._manufacturer_pdf = manufacturer_pdf
        self._gaeb_x83 = gaeb_x83
        self._plan_builder = plan_builder

    @Slot()
    def run(self) -> None:
        try:
            plan = self._plan_builder.build(
                manufacturer_pdf=self._manufacturer_pdf,
                gaeb_x83=self._gaeb_x83,
            )
        except Exception as error:
            self.failed.emit(str(error))
            return

        self.finished.emit(plan)


class AnalysisPage(QWidget):
    """
    Arbeitsbereich für den Vergleich von GAEB und Preisangebot.

    Funktionen:
    - GAEB X83 auswählen;
    - Hersteller-Preisangebot als PDF auswählen;
    - fehlende Materialpositionen erkennen;
    - Positionen mit Preis 0 erkennen;
    - Anfrageliste nach Excel exportieren.

    Keine TAIFUN-Interaktion.
    """

    def __init__(self) -> None:
        super().__init__()

        self._selected_gaeb_file: Path | None = None
        self._selected_price_file: Path | None = None

        self._plan: OfferCalculationPlan | None = None
        self._plan_builder = OfferCalculationPlanBuilder()
        self._excel_exporter = MissingMaterialExcelExporter()

        self._analysis_thread: QThread | None = None
        self._analysis_worker: AnalysisPlanWorker | None = None

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._reset_page()

    def _create_widgets(self) -> None:
        self._title_label = QLabel(
            "Angebotsanalyse",
        )
        self._title_label.setStyleSheet(
            "font-size: 24px; font-weight: bold;",
        )

        self._project_summary_label = QLabel(
            "Keine Analyse durchgeführt.",
        )
        self._project_summary_label.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter,
        )

        self._select_gaeb_button = QPushButton(
            "GAEB-Datei auswählen",
        )

        self._gaeb_file_input = QLineEdit()
        self._gaeb_file_input.setReadOnly(True)
        self._gaeb_file_input.setPlaceholderText(
            "Keine GAEB-X83-Datei ausgewählt",
        )

        self._select_price_button = QPushButton(
            "Preis-PDF auswählen",
        )

        self._price_file_input = QLineEdit()
        self._price_file_input.setReadOnly(True)
        self._price_file_input.setPlaceholderText(
            "Kein Preisangebot ausgewählt",
        )

        self._start_analysis_button = QPushButton(
            "Analyse starten",
        )
        self._start_analysis_button.setMinimumHeight(
            38,
        )

        self._export_excel_button = QPushButton(
            "Nach Excel exportieren",
        )
        self._export_excel_button.setMinimumHeight(
            38,
        )
        self._export_excel_button.setEnabled(
            False,
        )

        self._ready_title_label = QLabel(
            "Bereit",
        )
        self._ready_value_label = QLabel(
            "0",
        )

        self._missing_title_label = QLabel(
            "Zu prüfen",
        )
        self._missing_value_label = QLabel(
            "0",
        )

        self._absent_title_label = QLabel(
            "Nicht im Preisangebot",
        )
        self._absent_value_label = QLabel(
            "0",
        )

        self._zero_price_title_label = QLabel(
            "Preis ist 0",
        )
        self._zero_price_value_label = QLabel(
            "0",
        )

        self._configure_summary_label(
            self._ready_title_label,
            self._ready_value_label,
        )
        self._configure_summary_label(
            self._missing_title_label,
            self._missing_value_label,
        )
        self._configure_summary_label(
            self._absent_title_label,
            self._absent_value_label,
        )
        self._configure_summary_label(
            self._zero_price_title_label,
            self._zero_price_value_label,
        )

        self._gaeb_info_title = QLabel(
            "GAEB / Leistungsverzeichnis",
        )
        self._gaeb_info_title.setStyleSheet(
            "font-size: 18px; font-weight: bold;",
        )

        self._gaeb_info_label = QLabel(
            "Noch keine GAEB-Datei ausgewählt.",
        )
        self._gaeb_info_label.setWordWrap(
            True,
        )
        self._gaeb_info_label.setAlignment(
            Qt.AlignmentFlag.AlignTop
            | Qt.AlignmentFlag.AlignLeft,
        )

        self._gaeb_hint_label = QLabel(
            (
                "Die GAEB-Datei enthält alle benötigten "
                "Leistungspositionen des Angebots."
            ),
        )
        self._gaeb_hint_label.setWordWrap(
            True,
        )
        self._gaeb_hint_label.setStyleSheet(
            "color: #aebbd6;",
        )

        self._results_table = QTableWidget()
        self._results_table.setColumnCount(
            4,
        )
        self._results_table.setHorizontalHeaderLabels(
            [
                "Artikelnummer",
                "Beschreibung",
                "Anzahl",
                "Grund",
            ],
        )
        self._results_table.setAlternatingRowColors(
            True,
        )
        self._results_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers,
        )
        self._results_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows,
        )
        self._results_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection,
        )
        self._results_table.verticalHeader().setVisible(
            False,
        )

        self._results_table.setStyleSheet(
            """
            QTableWidget {
                background-color: #18233f;
                alternate-background-color: #202d4d;
                color: #ffffff;
                border: 1px solid #33456f;
                gridline-color: #33456f;
                outline: none;
            }

            QTableWidget::item {
                min-height: 26px;
                padding: 4px 6px;
                color: #ffffff;
            }

            QTableWidget::item:selected {
                background-color: #2f6fed;
                color: #ffffff;
            }

            QTableWidget::item:hover {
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

        results_header = (
            self._results_table.horizontalHeader()
        )
        results_header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        results_header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch,
        )
        results_header.setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        results_header.setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.Stretch,
        )

        self._price_pdf_viewer = PdfViewer()

        self._status_label = QLabel(
            "Bereit.",
        )
        self._status_label.setWordWrap(
            True,
        )

        self._result_count_label = QLabel(
            "0 Positionen zu prüfen",
        )

    @staticmethod
    def _configure_summary_label(
        title_label: QLabel,
        value_label: QLabel,
    ) -> None:
        title_label.setStyleSheet(
            "font-size: 12px; color: #aebbd6;",
        )

        value_label.setStyleSheet(
            "font-size: 25px; font-weight: bold;",
        )

    def _connect_signals(self) -> None:
        self._select_gaeb_button.clicked.connect(
            self._select_gaeb_file,
        )
        self._select_price_button.clicked.connect(
            self._select_price_file,
        )
        self._start_analysis_button.clicked.connect(
            self._start_analysis,
        )
        self._export_excel_button.clicked.connect(
            self._export_to_excel,
        )

    def _build_ui(self) -> None:
        top_layout = QHBoxLayout()
        top_layout.addWidget(
            self._title_label,
        )
        top_layout.addStretch()
        top_layout.addWidget(
            self._project_summary_label,
        )

        self._summary_panel = (
            self._build_summary_panel()
        )

        self._main_splitter = QSplitter(
            Qt.Orientation.Horizontal,
        )

        self._gaeb_panel = (
            self._build_gaeb_panel()
        )
        self._results_panel = (
            self._build_results_panel()
        )
        self._price_panel = (
            self._build_price_panel()
        )

        self._main_splitter.addWidget(
            self._gaeb_panel,
        )
        self._main_splitter.addWidget(
            self._results_panel,
        )
        self._main_splitter.addWidget(
            self._price_panel,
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
            3,
        )

        self._main_splitter.setSizes(
            [
                300,
                720,
                430,
            ],
        )

        bottom_layout = QHBoxLayout()
        bottom_layout.addWidget(
            self._status_label,
            1,
        )
        bottom_layout.addWidget(
            self._result_count_label,
        )
        bottom_layout.addWidget(
            self._export_excel_button,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            20,
            20,
            20,
            20,
        )
        layout.setSpacing(
            12,
        )

        layout.addLayout(
            top_layout,
        )
        layout.addWidget(
            self._summary_panel,
        )
        layout.addWidget(
            self._main_splitter,
            1,
        )
        layout.addLayout(
            bottom_layout,
        )

    def _build_summary_panel(self) -> QGroupBox:
        panel = QGroupBox(
            "Analyseübersicht",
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

        ready_card = self._build_summary_card(
            title_label=self._ready_title_label,
            value_label=self._ready_value_label,
        )

        missing_card = self._build_summary_card(
            title_label=self._missing_title_label,
            value_label=self._missing_value_label,
        )

        absent_card = self._build_summary_card(
            title_label=self._absent_title_label,
            value_label=self._absent_value_label,
        )

        zero_price_card = self._build_summary_card(
            title_label=self._zero_price_title_label,
            value_label=self._zero_price_value_label,
        )

        hint_label = QLabel(
            (
                "Die GAEB-Positionen werden mit dem "
                "Hersteller-Preisangebot abgeglichen."
            ),
        )
        hint_label.setWordWrap(
            True,
        )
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
        layout.setSpacing(
            10,
        )

        layout.addWidget(
            ready_card,
        )
        layout.addWidget(
            missing_card,
        )
        layout.addWidget(
            absent_card,
        )
        layout.addWidget(
            zero_price_card,
        )
        layout.addSpacing(
            12,
        )
        layout.addWidget(
            hint_label,
            1,
        )
        layout.addWidget(
            self._start_analysis_button,
        )

        return panel

    @staticmethod
    def _build_summary_card(
        *,
        title_label: QLabel,
        value_label: QLabel,
    ) -> QFrame:
        card = QFrame()
        card.setFrameShape(
            QFrame.Shape.StyledPanel,
        )
        card.setMinimumWidth(
            125,
        )
        card.setMinimumHeight(
            72,
        )

        card.setStyleSheet(
            """
            QFrame {
                background-color: #18233f;
                border: 1px solid #33456f;
                border-radius: 6px;
            }

            QLabel {
                border: none;
                background-color: transparent;
            }
            """,
        )

        layout = QVBoxLayout(card)
        layout.setContentsMargins(
            12,
            8,
            12,
            8,
        )
        layout.setSpacing(
            2,
        )

        layout.addWidget(
            title_label,
        )
        layout.addWidget(
            value_label,
        )

        return card

    def _build_gaeb_panel(self) -> QFrame:
        panel = self._create_panel()

        title = QLabel(
            "GAEB / LV",
        )
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold;",
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            12,
            12,
            12,
            12,
        )
        layout.setSpacing(
            10,
        )

        layout.addWidget(
            title,
        )
        layout.addWidget(
            self._select_gaeb_button,
        )
        layout.addWidget(
            self._gaeb_file_input,
        )
        layout.addSpacing(
            6,
        )
        layout.addWidget(
            self._gaeb_info_title,
        )
        layout.addWidget(
            self._gaeb_info_label,
        )
        layout.addStretch()
        layout.addWidget(
            self._gaeb_hint_label,
        )

        return panel

    def _build_results_panel(self) -> QFrame:
        panel = self._create_panel()

        title = QLabel(
            "Fehlende Positionen",
        )
        title.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )
        title.setStyleSheet(
            "font-size: 22px; font-weight: bold;",
        )

        hint = QLabel(
            (
                "Artikelnummer, Beschreibung, Anzahl "
                "und Grund für die weitere Bearbeitung"
            ),
        )
        hint.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )
        hint.setStyleSheet(
            "color: #aebbd6;",
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            12,
            12,
            12,
            12,
        )
        layout.setSpacing(
            8,
        )

        layout.addWidget(
            title,
        )
        layout.addWidget(
            hint,
        )
        layout.addWidget(
            self._results_table,
            1,
        )

        return panel

    def _build_price_panel(self) -> QFrame:
        panel = self._create_panel()

        title = QLabel(
            "Hersteller-Preisangebot",
        )
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold;",
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            12,
            12,
            12,
            12,
        )
        layout.setSpacing(
            10,
        )

        layout.addWidget(
            title,
        )
        layout.addWidget(
            self._select_price_button,
        )
        layout.addWidget(
            self._price_file_input,
        )
        layout.addWidget(
            self._price_pdf_viewer,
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

    @Slot()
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

        selected_path = Path(
            selected_file,
        )

        self._selected_gaeb_file = selected_path
        self._gaeb_file_input.setText(
            str(selected_path),
        )

        self._gaeb_info_label.setText(
            (
                f"Datei:\n{selected_path.name}\n\n"
                f"Ordner:\n{selected_path.parent}"
            ),
        )

        self._clear_analysis_result()
        self._update_start_button_state()

        self._status_label.setText(
            "GAEB-Datei wurde ausgewählt.",
        )

    @Slot()
    def _select_price_file(self) -> None:
        selected_file, _ = QFileDialog.getOpenFileName(
            self,
            "Hersteller-Preisangebot auswählen",
            "",
            "PDF-Dateien (*.pdf *.PDF);;Alle Dateien (*)",
        )

        if not selected_file:
            return

        selected_path = Path(
            selected_file,
        )

        loaded = self._price_pdf_viewer.load_file(
            selected_path,
        )

        if not loaded:
            return

        self._selected_price_file = selected_path
        self._price_file_input.setText(
            str(selected_path),
        )

        self._clear_analysis_result()
        self._update_start_button_state()

        self._status_label.setText(
            "Hersteller-Preisangebot wurde geladen.",
        )

    @Slot()
    def _start_analysis(self) -> None:
        if self._analysis_thread is not None:
            return

        if self._selected_gaeb_file is None:
            QMessageBox.warning(
                self,
                "GAEB fehlt",
                "Bitte zuerst eine GAEB-Datei auswählen.",
            )
            return

        if self._selected_price_file is None:
            QMessageBox.warning(
                self,
                "Preisangebot fehlt",
                "Bitte zuerst ein Preis-PDF auswählen.",
            )
            return

        self._clear_analysis_result()
        self._set_analysis_running(
            True,
        )

        self._status_label.setText(
            (
                "GAEB und Herstellerangebot werden "
                "im Hintergrund abgeglichen ..."
            ),
        )

        thread = QThread(
            self,
        )

        worker = AnalysisPlanWorker(
            manufacturer_pdf=self._selected_price_file,
            gaeb_x83=self._selected_gaeb_file,
            plan_builder=self._plan_builder,
        )

        worker.moveToThread(
            thread,
        )

        thread.started.connect(
            worker.run,
        )

        worker.finished.connect(
            self._analysis_finished,
        )
        worker.failed.connect(
            self._analysis_failed,
        )

        worker.finished.connect(
            thread.quit,
        )
        worker.failed.connect(
            thread.quit,
        )

        thread.finished.connect(
            self._analysis_thread_finished,
        )
        thread.finished.connect(
            worker.deleteLater,
        )
        thread.finished.connect(
            thread.deleteLater,
        )

        self._analysis_thread = thread
        self._analysis_worker = worker

        thread.start()

    @Slot(object)
    def _analysis_finished(
        self,
        plan: OfferCalculationPlan,
    ) -> None:
        self._plan = plan

        self._show_summary(
            plan,
        )
        self._show_missing_positions(
            plan.missing_material_positions,
        )

        missing_count = len(
            plan.missing_material_positions,
        )

        self._export_excel_button.setEnabled(
            missing_count > 0,
        )

        self._result_count_label.setText(
            f"{missing_count} Positionen zu prüfen",
        )

        self._project_summary_label.setText(
            (
                f"{plan.gaeb_position_count} GAEB-Positionen"
                f"  |  {plan.material_written_count} bereit"
                f"  |  {missing_count} zu prüfen"
            ),
        )

        if missing_count:
            self._status_label.setText(
                (
                    "Analyse abgeschlossen: "
                    f"{missing_count} Positionen müssen "
                    "geprüft oder angefragt werden."
                ),
            )
        else:
            self._status_label.setText(
                (
                    "Analyse abgeschlossen. "
                    "Es wurden keine fehlenden "
                    "Positionen gefunden."
                ),
            )

    @Slot(str)
    def _analysis_failed(
        self,
        message: str,
    ) -> None:
        self._status_label.setText(
            "Analyse fehlgeschlagen.",
        )

        QMessageBox.critical(
            self,
            "Analyse fehlgeschlagen",
            message,
        )

    @Slot()
    def _analysis_thread_finished(self) -> None:
        self._analysis_thread = None
        self._analysis_worker = None

        self._set_analysis_running(
            False,
        )
        self._update_start_button_state()

    def _show_summary(
        self,
        plan: OfferCalculationPlan,
    ) -> None:
        absent_count = sum(
            position.reason == ABSENT_REASON
            for position
            in plan.missing_material_positions
        )

        zero_price_count = sum(
            position.reason == ZERO_PRICE_REASON
            for position
            in plan.missing_material_positions
        )

        self._ready_value_label.setText(
            str(plan.material_written_count),
        )
        self._missing_value_label.setText(
            str(len(plan.missing_material_positions)),
        )
        self._absent_value_label.setText(
            str(absent_count),
        )
        self._zero_price_value_label.setText(
            str(zero_price_count),
        )

    def _show_missing_positions(
        self,
        positions: tuple[MissingMaterialPosition, ...],
    ) -> None:
        self._results_table.setRowCount(
            len(positions),
        )

        for row_index, position in enumerate(
            positions,
        ):
            article_item = QTableWidgetItem(
                position.position_number,
            )

            description_item = QTableWidgetItem(
                position.description,
            )

            quantity_item = QTableWidgetItem(
                self._format_quantity(
                    quantity=position.quantity,
                    unit=position.unit,
                ),
            )

            reason_item = QTableWidgetItem(
                position.reason,
            )

            if position.reason == ABSENT_REASON:
                reason_item.setToolTip(
                    (
                        "Diese Position wurde im "
                        "Herstellerangebot nicht gefunden."
                    ),
                )

            if position.reason == ZERO_PRICE_REASON:
                reason_item.setToolTip(
                    (
                        "Diese Position ist vorhanden, "
                        "hat aber keinen verwendbaren Preis."
                    ),
                )

            self._results_table.setItem(
                row_index,
                0,
                article_item,
            )
            self._results_table.setItem(
                row_index,
                1,
                description_item,
            )
            self._results_table.setItem(
                row_index,
                2,
                quantity_item,
            )
            self._results_table.setItem(
                row_index,
                3,
                reason_item,
            )

        self._results_table.resizeRowsToContents()

    @staticmethod
    def _format_quantity(
        *,
        quantity: Decimal,
        unit: str,
    ) -> str:
        normalized_quantity = quantity.normalize()

        if (
            normalized_quantity
            == normalized_quantity.to_integral()
        ):
            quantity_text = str(
                normalized_quantity.quantize(
                    Decimal("1"),
                ),
            )
        else:
            quantity_text = format(
                normalized_quantity,
                "f",
            ).replace(
                ".",
                ",",
            )

        return (
            f"{quantity_text} {unit}".strip()
        )

    @Slot()
    def _export_to_excel(self) -> None:
        if self._plan is None:
            QMessageBox.warning(
                self,
                "Keine Analyse",
                "Bitte zuerst eine Analyse durchführen.",
            )
            return

        if not self._plan.missing_material_positions:
            QMessageBox.information(
                self,
                "Keine fehlenden Positionen",
                (
                    "Es sind keine Positionen "
                    "für den Export vorhanden."
                ),
            )
            return

        default_file_name = (
            self._build_default_export_file_name()
        )

        selected_file, _ = QFileDialog.getSaveFileName(
            self,
            "Anfrageliste als Excel speichern",
            default_file_name,
            "Excel-Arbeitsmappe (*.xlsx)",
        )

        if not selected_file:
            return

        target_file = Path(
            selected_file,
        )

        try:
            exported_file = (
                self._excel_exporter.export(
                    positions=(
                        self._plan
                        .missing_material_positions
                    ),
                    target_file=target_file,
                    gaeb_file=self._selected_gaeb_file,
                    price_file=self._selected_price_file,
                )
            )
        except Exception as error:
            QMessageBox.critical(
                self,
                "Excel-Export fehlgeschlagen",
                str(error),
            )
            return

        self._status_label.setText(
            (
                "Excel-Anfrageliste exportiert: "
                f"{exported_file.name}"
            ),
        )

        QMessageBox.information(
            self,
            "Excel-Export abgeschlossen",
            (
                "Die Anfrageliste wurde "
                "erfolgreich gespeichert:\n\n"
                f"{exported_file}"
            ),
        )

    def _build_default_export_file_name(self) -> str:
        if self._selected_gaeb_file is not None:
            base_name = self._selected_gaeb_file.stem
        elif self._selected_price_file is not None:
            base_name = self._selected_price_file.stem
        else:
            base_name = "Angebot"

        return (
            f"{base_name}_Fehlende_Positionen.xlsx"
        )

    def _set_analysis_running(
        self,
        running: bool,
    ) -> None:
        self._select_gaeb_button.setEnabled(
            not running,
        )
        self._select_price_button.setEnabled(
            not running,
        )

        if running:
            self._start_analysis_button.setEnabled(
                False,
            )
            self._start_analysis_button.setText(
                "Analyse läuft...",
            )
            self._export_excel_button.setEnabled(
                False,
            )
            return

        self._start_analysis_button.setText(
            "Analyse starten",
        )

    def _update_start_button_state(self) -> None:
        files_are_selected = (
            self._selected_gaeb_file is not None
            and self._selected_price_file is not None
        )

        self._start_analysis_button.setEnabled(
            files_are_selected
            and self._analysis_thread is None,
        )

    def _clear_analysis_result(self) -> None:
        self._plan = None

        self._export_excel_button.setEnabled(
            False,
        )

        self._ready_value_label.setText(
            "0",
        )
        self._missing_value_label.setText(
            "0",
        )
        self._absent_value_label.setText(
            "0",
        )
        self._zero_price_value_label.setText(
            "0",
        )

        self._results_table.setRowCount(
            0,
        )

        self._result_count_label.setText(
            "0 Positionen zu prüfen",
        )
        self._project_summary_label.setText(
            "Keine Analyse durchgeführt.",
        )

        if (
            self._selected_gaeb_file is not None
            and self._selected_price_file is not None
        ):
            self._status_label.setText(
                (
                    "Dateien ausgewählt. "
                    "Analyse kann gestartet werden."
                ),
            )

    def _reset_page(self) -> None:
        self._selected_gaeb_file = None
        self._selected_price_file = None
        self._plan = None

        self._analysis_thread = None
        self._analysis_worker = None

        self._gaeb_file_input.clear()
        self._price_file_input.clear()

        self._gaeb_info_label.setText(
            "Noch keine GAEB-Datei ausgewählt.",
        )

        self._price_pdf_viewer.clear()

        self._ready_value_label.setText(
            "0",
        )
        self._missing_value_label.setText(
            "0",
        )
        self._absent_value_label.setText(
            "0",
        )
        self._zero_price_value_label.setText(
            "0",
        )

        self._results_table.setRowCount(
            0,
        )

        self._project_summary_label.setText(
            "Keine Analyse durchgeführt.",
        )
        self._status_label.setText(
            "Bereit.",
        )
        self._result_count_label.setText(
            "0 Positionen zu prüfen",
        )

        self._export_excel_button.setEnabled(
            False,
        )

        self._update_start_button_state()
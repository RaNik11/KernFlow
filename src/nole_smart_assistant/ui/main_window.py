from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from PySide6.QtCore import QThread

from nole_smart_assistant.ui.ai_worker import AiWorker
from PySide6.QtCore import Qt
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QTabWidget,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from nole_smart_assistant.application.extractors.ai_invoice_extractor import (
    AiInvoiceExtractor,
)
from nole_smart_assistant.application.extractors.invoice_extractor import (
    InvoiceExtractor,
)
from nole_smart_assistant.application.validators.invoice_draft_validator import (
    InvoiceDraftValidator,
)
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.domain.models.invoice_validation_result import (
    InvoiceValidationResult,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


class MainWindow(QMainWindow):
    """Hauptfenster zur Prüfung von Eingangsrechnungen."""

    _FIELD_NAMES = {
        "document_number": "Rechnungsnummer",
        "document_date": "Rechnungsdatum",
        "supplier": "Lieferant",
        "amount": "Rechnungsbetrag",
    }

    _VALID_STYLE = """
        QLineEdit {
            border: 2px solid #2e8b57;
            border-radius: 5px;
            padding: 6px;
            background-color: #24352d;
            color: #f0f0f0;
            selection-background-color: #2e8b57;
        }
    """

    _REVIEW_STYLE = """
        QLineEdit {
            border: 2px solid #d69e00;
            border-radius: 5px;
            padding: 6px;
            background-color: #3a321f;
            color: #f0f0f0;
            selection-background-color: #d69e00;
        }
    """

    _MISSING_STYLE = """
        QLineEdit {
            border: 2px solid #c0392b;
            border-radius: 5px;
            padding: 6px;
            background-color: #3a2423;
            color: #f0f0f0;
            selection-background-color: #c0392b;
        }
    """

    _DEFAULT_STYLE = """
        QLineEdit {
            border: 1px solid #666666;
            border-radius: 5px;
            padding: 6px;
            background-color: #2b2b2b;
            color: #f0f0f0;
            selection-background-color: #555555;
        }
    """

    def __init__(
        self,
        theme_manager,
        ai_extractor: AiInvoiceExtractor | None = None,
    ) -> None:
        super().__init__()

        self._theme_manager = theme_manager

        self._pdf_reader = PdfReader()
        self._invoice_extractor = InvoiceExtractor()
        self._validator = InvoiceDraftValidator()
        self._ai_extractor = ai_extractor
        self._ai_thread: QThread | None = None
        self._ai_worker: AiWorker | None = None
        self._ai_request_pdf_path: Path | None = None

        self._documents: list[Path] = []
        self._document_statuses: dict[Path, str] = {}

        self._current_pdf_path: Path | None = None
        self._current_extracted_text: ExtractedText | None = None
        self._current_draft: InvoiceDraft | None = None
        self._current_validation: InvoiceValidationResult | None = None

        self._field_sources: dict[str, str] = {
            "document_number": "—",
            "document_date": "—",
            "supplier": "—",
            "amount": "—",
        }

        self.setWindowTitle("NOLE Smart Assistant")
        self.resize(1450, 820)

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._reset_document_state()

    def _create_widgets(self) -> None:
        self._pdf_document = QPdfDocument(self)

        self._pdf_view = QPdfView()
        self._pdf_view.setDocument(self._pdf_document)
        self._pdf_view.setPageMode(
            QPdfView.PageMode.MultiPage,
        )
        self._pdf_view.setZoomMode(
            QPdfView.ZoomMode.FitToWidth,
        )

        self._extracted_text_view = QPlainTextEdit()
        self._extracted_text_view.setReadOnly(True)
        self._extracted_text_view.setPlaceholderText(
            "Der extrahierte PDF-Text wird hier angezeigt.",
        )
        self._extracted_text_view.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard,
        )
        self._extracted_text_view.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus,
        )
        self._extracted_text_view.viewport().setCursor(
            Qt.CursorShape.IBeamCursor,
        )

        self._document_tabs = QTabWidget()
        self._document_tabs.addTab(
            self._pdf_view,
            "PDF",
        )
        self._document_tabs.addTab(
            self._extracted_text_view,
            "Extrahierter Text",
        )

        self._document_list = QListWidget()
        self._document_list.setMinimumWidth(240)
        self._document_list.setMaximumWidth(330)

        self._document_counter = QLabel("0 / 0")
        self._document_counter.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )
        self._document_counter.setStyleSheet(
            "font-size: 13px; color: #888888;",
        )

        self._inbox_search = QLineEdit()
        self._inbox_search.setPlaceholderText(
            "Dokumente durchsuchen...",
        )
        self._inbox_search.setClearButtonEnabled(True)

        self._document_number_input = QLineEdit()
        self._document_date_input = QLineEdit()
        self._supplier_input = QLineEdit()
        self._description_input = QLineEdit()
        self._amount_input = QLineEdit()

        self._document_date_input.setPlaceholderText(
            "JJJJ-MM-TT",
        )

        self._document_number_source = QLabel("Quelle: —")
        self._document_date_source = QLabel("Quelle: —")
        self._supplier_source = QLabel("Quelle: —")
        self._description_source = QLabel("Quelle: —")
        self._amount_source = QLabel("Quelle: —")

        self._status_title = QLabel(
            "Kein Dokument geladen",
        )
        self._status_title.setStyleSheet(
            "font-size: 16px; font-weight: bold;",
        )

        self._status_details = QLabel(
            "Wählen Sie ein PDF-Dokument aus dem Posteingang aus.",
        )
        self._status_details.setWordWrap(True)

        self._rule_status_label = QLabel(
            "Regelprüfung: nicht ausgeführt",
        )
        self._ai_status_label = QLabel(
            "KI: nicht verwendet",
        )

        self._previous_button = QPushButton("◀ Zurück")
        self._next_button = QPushButton("Weiter ▶")
        self._theme_button = QPushButton("🌙")

        self._save_button = QPushButton(
            "In Taifun speichern",
        )
        self._try_ai_button = QPushButton(
            "KI verwenden",
        )
        self._skip_button = QPushButton(
            "Überspringen",
        )

        self._save_button.setMinimumHeight(38)
        self._try_ai_button.setMinimumHeight(38)
        self._skip_button.setMinimumHeight(38)

        self._save_button.setToolTip(
            "Prüft die bearbeiteten Daten und bereitet "
            "das Dokument für Taifun vor.",
        )
        self._try_ai_button.setToolTip(
            "Verwendet KI zur Verbesserung fehlender "
            "oder ungültiger Angaben.",
        )
        self._skip_button.setToolTip(
            "Überspringt das aktuelle Dokument "
            "und öffnet das nächste.",
        )

    def _connect_signals(self) -> None:
        self._document_list.currentRowChanged.connect(
            self._document_selected,
        )

        self._inbox_search.textChanged.connect(
            self._filter_inbox,
        )

        self._theme_button.clicked.connect(
            self._toggle_theme,
        )
        self._previous_button.clicked.connect(
            self._open_previous_document,
        )
        self._next_button.clicked.connect(
            self._open_next_document,
        )
        self._save_button.clicked.connect(
            self._save_to_taifun,
        )
        self._try_ai_button.clicked.connect(
            self._try_ai,
        )
        self._skip_button.clicked.connect(
            self._skip_document,
        )

        self._document_number_input.editingFinished.connect(
            lambda: self._field_editing_finished(
                "document_number",
            ),
        )
        self._document_date_input.editingFinished.connect(
            lambda: self._field_editing_finished(
                "document_date",
            ),
        )
        self._supplier_input.editingFinished.connect(
            lambda: self._field_editing_finished(
                "supplier",
            ),
        )
        self._amount_input.editingFinished.connect(
            lambda: self._field_editing_finished(
                "amount",
            ),
        )

    def _build_ui(self) -> None:
        form_layout = QFormLayout()
        form_layout.setVerticalSpacing(12)

        form_layout.addRow(
            "Rechnungsnummer:",
            self._create_field_widget(
                self._document_number_input,
                self._document_number_source,
            ),
        )
        form_layout.addRow(
            "Rechnungsdatum:",
            self._create_field_widget(
                self._document_date_input,
                self._document_date_source,
            ),
        )
        form_layout.addRow(
            "Lieferant:",
            self._create_field_widget(
                self._supplier_input,
                self._supplier_source,
            ),
        )
        form_layout.addRow(
            "Beschreibung:",
            self._create_field_widget(
                self._description_input,
                self._description_source,
            ),
        )
        form_layout.addRow(
            "Rechnungsbetrag:",
            self._create_field_widget(
                self._amount_input,
                self._amount_source,
            ),
        )

        status_frame = QFrame()
        status_frame.setFrameShape(
            QFrame.Shape.StyledPanel,
        )

        status_layout = QVBoxLayout(status_frame)
        status_layout.addWidget(self._status_title)
        status_layout.addWidget(self._status_details)
        status_layout.addSpacing(8)
        status_layout.addWidget(self._rule_status_label)
        status_layout.addWidget(self._ai_status_label)

        action_layout = QVBoxLayout()
        action_layout.addWidget(self._save_button)
        action_layout.addWidget(self._try_ai_button)
        action_layout.addWidget(self._skip_button)

        top_layout = QHBoxLayout()
        top_layout.addWidget(self._previous_button)
        top_layout.addWidget(self._next_button)
        top_layout.addStretch()
        top_layout.addWidget(self._theme_button)

        right_layout = QVBoxLayout()
        right_layout.addLayout(top_layout)
        right_layout.addSpacing(12)
        right_layout.addLayout(form_layout)
        right_layout.addSpacing(16)
        right_layout.addWidget(status_frame)
        right_layout.addStretch()
        right_layout.addLayout(action_layout)

        right_panel = QWidget()
        right_panel.setMinimumWidth(390)
        right_panel.setLayout(right_layout)

        inbox_title = QLabel("Posteingang")
        inbox_title.setStyleSheet(
            "font-size: 16px; font-weight: bold;",
        )

        inbox_layout = QVBoxLayout()
        inbox_layout.addWidget(inbox_title)
        inbox_layout.addWidget(self._document_counter)
        inbox_layout.addWidget(self._inbox_search)
        inbox_layout.addWidget(self._document_list)

        inbox_panel = QWidget()
        inbox_panel.setLayout(inbox_layout)

        invoice_layout = QHBoxLayout()
        invoice_layout.addWidget(inbox_panel, 1)
        invoice_layout.addWidget(self._document_tabs, 3)
        invoice_layout.addWidget(right_panel, 1)

        invoice_page = QWidget()
        invoice_page.setLayout(invoice_layout)

        def create_placeholder_page(
                title: str,
                message: str,
        ) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)

            layout.addStretch()

            title_label = QLabel(title)
            title_label.setStyleSheet(
                "font-size: 28px; font-weight: bold;",
            )

            message_label = QLabel(message)
            message_label.setStyleSheet(
                "font-size: 16px;",
            )

            layout.addWidget(
                title_label,
                alignment=Qt.AlignmentFlag.AlignCenter,
            )
            layout.addSpacing(12)
            layout.addWidget(
                message_label,
                alignment=Qt.AlignmentFlag.AlignCenter,
            )

            layout.addStretch()

            return page

        offers_page = create_placeholder_page(
            "Angebote",
            "Dieses Modul befindet sich im Aufbau.",
        )

        projects_page = create_placeholder_page(
            "Projekte",
            "Dieses Modul befindet sich im Aufbau.",
        )

        orders_page = create_placeholder_page(
            "Aufträge",
            "Dieses Modul befindet sich im Aufbau.",
        )

        module_tabs = QTabWidget()
        module_tabs.setDocumentMode(True)
        module_tabs.addTab(
            invoice_page,
            "Rechnungen",
        )
        module_tabs.addTab(
            offers_page,
            "Angebote",
        )
        module_tabs.addTab(
            projects_page,
            "Projekte",
        )
        module_tabs.addTab(
            orders_page,
            "Aufträge",
        )

        self.setCentralWidget(module_tabs)

    @staticmethod
    def _create_field_widget(
        input_widget: QLineEdit,
        source_label: QLabel,
    ) -> QWidget:
        source_label.setStyleSheet(
            "font-size: 11px; color: #777777;",
        )

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        layout.addWidget(input_widget)
        layout.addWidget(source_label)

        widget = QWidget()
        widget.setLayout(layout)

        return widget

    def load_inbox(
        self,
        folder: Path,
    ) -> None:
        self._documents = sorted(
            folder.glob("*.pdf"),
        )

        self._document_statuses.clear()
        self._document_list.clear()

        for pdf_path in self._documents:
            item = QListWidgetItem(pdf_path.name)
            self._document_list.addItem(item)

        self._update_document_counter()

        if self._documents:
            self._document_list.setCurrentRow(0)
            return

        self._status_title.setText(
            "Posteingang ist leer",
        )
        self._status_details.setText(
            "In diesem Ordner wurden keine PDF-Dateien gefunden:\n"
            f"{folder}",
        )

    def _document_selected(
        self,
        row: int,
    ) -> None:
        if row < 0 or row >= len(self._documents):
            return

        self._update_document_counter()
        self.load_pdf(
            self._documents[row],
        )

    def load_pdf(
            self,
            pdf_path: Path,
    ) -> None:
        self._reset_document_state(
            close_pdf=False,
        )

        pdf_error = self._pdf_document.load(
            str(pdf_path),
        )

        if pdf_error != QPdfDocument.Error.None_:
            self._show_error_status(
                (
                    "Die PDF-Datei konnte nicht geöffnet werden:\n"
                    f"{pdf_path.name}"
                ),
            )
            return

        try:
            extracted_text = self._pdf_reader.read(
                pdf_path,
            )

            self._extracted_text_view.setPlainText(
                extracted_text.text,
            )

            draft = self._invoice_extractor.extract_draft(
                extracted_text,
            )

            validation_result = self._validator.validate(
                draft,
            )

            self._current_pdf_path = pdf_path
            self._current_extracted_text = extracted_text
            self._current_draft = draft
            self._current_validation = validation_result

            self._field_sources = {
                "document_number": "Regeln",
                "document_date": "Regeln",
                "supplier": "Regeln",
                "description": "—",
                "amount": "Regeln",
            }

            self._fill_invoice_fields(
                draft,
            )
            self._refresh_source_labels()
            self._apply_validation_state(
                validation_result,
            )
            self._show_document_status(
                pdf_path,
                validation_result,
            )
            self._update_inbox_status(
                pdf_path,
                validation_result,
            )

            self._rule_status_label.setText(
                "Regelprüfung: abgeschlossen",
            )
            self._ai_status_label.setText(
                "KI: nicht verwendet",
            )

            self._save_button.setEnabled(True)
            self._skip_button.setEnabled(True)

            self._try_ai_button.setEnabled(
                self._ai_extractor is not None
                and self._current_extracted_text is not None,
            )

            if (
                    validation_result.requires_review()
                    and self._ai_extractor is not None
                    and self._ai_thread is None
            ):
                self._start_ai()

        except Exception as error:
            self._show_error_status(
                str(error),
            )

    def _fill_invoice_fields(
        self,
        draft: InvoiceDraft,
    ) -> None:
        self._document_number_input.setText(
            draft.document_number or "",
        )
        self._document_date_input.setText(
            draft.document_date.isoformat()
            if draft.document_date is not None
            else "",
        )
        self._supplier_input.setText(
            draft.supplier or "",
        )
        self._description_input.setText(
            draft.description or "",
        )
        self._amount_input.setText(
            str(draft.amount)
            if draft.amount is not None
            else "",
        )

    def _apply_validation_state(
        self,
        validation_result: InvoiceValidationResult,
    ) -> None:
        missing_fields = set(
            validation_result.missing_fields,
        )
        invalid_fields = set(
            validation_result.invalid_fields,
        )

        field_widgets = {
            "document_number": self._document_number_input,
            "document_date": self._document_date_input,
            "supplier": self._supplier_input,
            "amount": self._amount_input,
        }

        for field_name, widget in field_widgets.items():
            if field_name in missing_fields:
                widget.setStyleSheet(
                    self._MISSING_STYLE,
                )
            elif field_name in invalid_fields:
                widget.setStyleSheet(
                    self._REVIEW_STYLE,
                )
            else:
                widget.setStyleSheet(
                    self._VALID_STYLE,
                )

    def _show_document_status(
        self,
        pdf_path: Path,
        validation_result: InvoiceValidationResult,
    ) -> None:
        if validation_result.is_valid():
            self._status_title.setText(
                "Dokument vollständig",
            )
            self._status_title.setStyleSheet(
                "font-size: 16px; "
                "font-weight: bold; "
                "color: #2e8b57;",
            )
            self._status_details.setText(
                f"{pdf_path.name}\n\n"
                "Alle erforderlichen Angaben wurden "
                "erfolgreich geprüft.",
            )
            return

        missing_fields = validation_result.missing_fields
        invalid_fields = validation_result.invalid_fields

        if missing_fields:
            self._status_title.setText(
                "Dokument unvollständig",
            )
            self._status_title.setStyleSheet(
                "font-size: 16px; "
                "font-weight: bold; "
                "color: #c0392b;",
            )
        else:
            self._status_title.setText(
                "Prüfung erforderlich",
            )
            self._status_title.setStyleSheet(
                "font-size: 16px; "
                "font-weight: bold; "
                "color: #d69e00;",
            )

        details = [
            pdf_path.name,
        ]

        if missing_fields:
            details.append(
                "Fehlende Angaben:\n"
                + self._format_field_names(
                    missing_fields,
                ),
            )

        if invalid_fields:
            details.append(
                "Ungültige Angaben:\n"
                + self._format_field_names(
                    invalid_fields,
                ),
            )

        self._status_details.setText(
            "\n\n".join(details),
        )

    @classmethod
    def _format_field_names(
        cls,
        field_names: list[str],
    ) -> str:
        return "\n".join(
            f"• {cls._FIELD_NAMES.get(field_name, field_name)}"
            for field_name in field_names
        )

    def _field_editing_finished(
        self,
        field_name: str,
    ) -> None:
        if self._current_pdf_path is None:
            return

        self._field_sources[field_name] = "Benutzer"
        self._refresh_source_labels()

        try:
            edited_draft = self._build_draft_from_form()
        except ValueError as error:
            self._status_title.setText(
                "Ungültige Eingabe",
            )
            self._status_title.setStyleSheet(
                "font-size: 16px; "
                "font-weight: bold; "
                "color: #c0392b;",
            )
            self._status_details.setText(
                str(error),
            )
            return

        validation_result = self._validator.validate(
            edited_draft,
        )

        self._current_draft = edited_draft
        self._current_validation = validation_result

        self._apply_validation_state(
            validation_result,
        )
        self._show_document_status(
            self._current_pdf_path,
            validation_result,
        )
        self._update_inbox_status(
            self._current_pdf_path,
            validation_result,
        )

    def _refresh_source_labels(self) -> None:
        self._document_number_source.setText(
            "Quelle: "
            + self._field_sources["document_number"],
        )
        self._document_date_source.setText(
            "Quelle: "
            + self._field_sources["document_date"],
        )
        self._supplier_source.setText(
            "Quelle: "
            + self._field_sources["supplier"],
        )
        self._amount_source.setText(
            "Quelle: "
            + self._field_sources["amount"],
        )

    def _start_ai(self) -> None:
        if (
                self._ai_extractor is None
                or self._current_extracted_text is None
                or self._current_draft is None
                or self._current_validation is None
        ):
            QMessageBox.information(
                self,
                "KI nicht verfügbar",
                (
                    "Die KI ist noch nicht konfiguriert.\n\n"
                    "Ein echter API-Client muss zuerst "
                    "angeschlossen werden."
                ),
            )
            return

        if self._ai_thread is not None:
            return

        self._ai_request_pdf_path = self._current_pdf_path
        self._try_ai_button.setEnabled(False)
        self._previous_button.setEnabled(False)
        self._next_button.setEnabled(False)
        self._document_list.setEnabled(False)
        self._inbox_search.setEnabled(False)
        self._skip_button.setEnabled(False)
        self._ai_status_label.setText(
            "KI: Dokument wird analysiert...",
        )

        self._ai_thread = QThread(self)

        self._ai_worker = AiWorker(
            ai_extractor=self._ai_extractor,
            extracted_text=self._current_extracted_text,
            current_draft=self._current_draft,
            validation_result=self._current_validation,
        )
        assert self._ai_worker is not None
        assert self._ai_thread is not None
        self._ai_worker.moveToThread(
            self._ai_thread,
        )

        self._ai_thread.started.connect(
            self._ai_worker.run,
        )

        self._ai_worker.finished.connect(
            self._on_ai_finished,
        )
        self._ai_worker.failed.connect(
            self._on_ai_failed,
        )

        self._ai_worker.finished.connect(
            self._ai_thread.quit,
        )
        self._ai_worker.failed.connect(
            self._ai_thread.quit,
        )

        self._ai_thread.finished.connect(
            self._on_ai_thread_finished,
        )

        self._ai_thread.start()

    def _try_ai(self) -> None:
        self._start_ai()

    def _on_ai_finished(
            self,
            improved_draft: InvoiceDraft,
    ) -> None:
        if (
                self._ai_request_pdf_path is None
                or self._current_pdf_path != self._ai_request_pdf_path
        ):
            self._ai_status_label.setText(
                "KI: Ergebnis verworfen – Dokument wurde gewechselt",
            )
            return

        if self._current_draft is None:
            return

        improved_validation = self._validator.validate(
            improved_draft,
        )

        changed_fields = self._find_changed_fields(
            before=self._current_draft,
            after=improved_draft,
        )

        for field_name in changed_fields:
            self._field_sources[field_name] = "KI"

        self._current_draft = improved_draft
        self._current_validation = improved_validation

        self._fill_invoice_fields(
            improved_draft,
        )

        self._refresh_source_labels()

        self._apply_validation_state(
            improved_validation,
        )

        if self._current_pdf_path is not None:
            self._show_document_status(
                self._current_pdf_path,
                improved_validation,
            )

            self._update_inbox_status(
                self._current_pdf_path,
                improved_validation,
            )

        self._ai_status_label.setText(
            "KI: abgeschlossen",
        )

    def _on_ai_failed(
            self,
            error_message: str,
    ) -> None:
        self._ai_status_label.setText(
            "KI: Fehler",
        )

        QMessageBox.critical(
            self,
            "KI-Fehler",
            error_message,
        )

    def _on_ai_thread_finished(self) -> None:
        if self._ai_worker is not None:
            self._ai_worker.deleteLater()

        if self._ai_thread is not None:
            self._ai_thread.deleteLater()

        self._ai_worker = None
        self._ai_thread = None
        self._ai_request_pdf_path = None

        self._previous_button.setEnabled(True)
        self._next_button.setEnabled(True)
        self._document_list.setEnabled(True)
        self._inbox_search.setEnabled(True)
        self._skip_button.setEnabled(True)

        self._try_ai_button.setEnabled(
            self._ai_extractor is not None
            and self._current_extracted_text is not None
        )

    @staticmethod
    def _find_changed_fields(
        before: InvoiceDraft,
        after: InvoiceDraft,
    ) -> set[str]:
        changed_fields: set[str] = set()

        if before.document_number != after.document_number:
            changed_fields.add("document_number")

        if before.document_date != after.document_date:
            changed_fields.add("document_date")

        if before.supplier != after.supplier:
            changed_fields.add("supplier")

        if before.amount != after.amount:
            changed_fields.add("amount")

        return changed_fields

    def _save_to_taifun(self) -> None:
        if self._current_pdf_path is None:
            return

        try:
            edited_draft = self._build_draft_from_form()
        except ValueError as error:
            QMessageBox.warning(
                self,
                "Ungültige Daten",
                str(error),
            )
            return

        validation_result = self._validator.validate(
            edited_draft,
        )

        self._current_draft = edited_draft
        self._current_validation = validation_result

        self._apply_validation_state(
            validation_result,
        )
        self._show_document_status(
            self._current_pdf_path,
            validation_result,
        )
        self._update_inbox_status(
            self._current_pdf_path,
            validation_result,
        )

        if validation_result.requires_review():
            QMessageBox.warning(
                self,
                "Prüfung erforderlich",
                (
                    "Das Dokument kann noch nicht in Taifun "
                    "gespeichert werden.\n\n"
                    "Bitte korrigieren Sie alle fehlenden "
                    "oder ungültigen Angaben."
                ),
            )
            return

        QMessageBox.information(
            self,
            "Taifun noch nicht verbunden",
            (
                "Die Rechnungsdaten sind gültig.\n\n"
                "Die automatische Taifun-Integration "
                "wird in einem späteren Schritt angeschlossen."
            ),
        )

        self._status_title.setText(
            "Bereit für Taifun",
        )
        self._status_title.setStyleSheet(
            "font-size: 16px; "
            "font-weight: bold; "
            "color: #2e8b57;",
        )
        self._status_details.setText(
            f"{self._current_pdf_path.name}\n\n"
            "Das Dokument wurde geprüft und ist bereit "
            "für die zukünftige Taifun-Schnittstelle.",
        )

    def _build_draft_from_form(self) -> InvoiceDraft:
        if self._current_pdf_path is None:
            raise ValueError(
                "Es ist kein Dokument geladen.",
            )

        raw_date = self._document_date_input.text().strip()
        raw_amount = self._amount_input.text().strip()

        document_date: date | None = None
        amount: Decimal | None = None

        if raw_date:
            try:
                document_date = date.fromisoformat(
                    raw_date,
                )
            except ValueError as error:
                raise ValueError(
                    "Das Rechnungsdatum muss im Format "
                    "JJJJ-MM-TT eingegeben werden.",
                ) from error

        if raw_amount:
            normalized_amount = (
                raw_amount
                .replace(" ", "")
                .replace(",", ".")
            )

            try:
                amount = Decimal(
                    normalized_amount,
                )
            except InvalidOperation as error:
                raise ValueError(
                    "Der Rechnungsbetrag muss eine gültige Zahl sein.",
                ) from error

        return InvoiceDraft(
            pdf_path=self._current_pdf_path,
            document_number=(
                self._document_number_input.text().strip()
                or None
            ),
            document_date=document_date,
            supplier=(
                self._supplier_input.text().strip()
                or None
            ),
            amount=amount,
        )

    def _skip_document(self) -> None:
        if self._current_pdf_path is None:
            return

        answer = QMessageBox.question(
            self,
            "Dokument überspringen",
            (
                "Möchten Sie dieses Dokument ohne Speichern "
                "überspringen?\n\n"
                f"{self._current_pdf_path.name}"
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self._move_document_selection(1)

    def _open_previous_document(self) -> None:
        self._move_document_selection(-1)

    def _open_next_document(self) -> None:
        self._move_document_selection(1)

    def _move_document_selection(
        self,
        step: int,
    ) -> None:
        count = self._document_list.count()

        if count == 0:
            return

        current_row = self._document_list.currentRow()

        if current_row < 0:
            current_row = 0

        for offset in range(1, count + 1):
            candidate_row = (
                current_row + step * offset
            ) % count

            item = self._document_list.item(
                candidate_row,
            )

            if item is not None and not item.isHidden():
                self._document_list.setCurrentRow(
                    candidate_row,
                )
                return

    def _update_document_counter(self) -> None:
        total = self._document_list.count()

        if total == 0:
            self._document_counter.setText(
                "0 / 0",
            )
            return

        current = self._document_list.currentRow() + 1

        if current <= 0:
            current = 1

        self._document_counter.setText(
            f"📄 {current} / {total}",
        )

    def _update_inbox_status(
        self,
        pdf_path: Path,
        validation_result: InvoiceValidationResult,
    ) -> None:
        if validation_result.missing_fields:
            icon = "🔴"
            status = "UNVOLLSTÄNDIG"
        elif validation_result.invalid_fields:
            icon = "🟡"
            status = "PRÜFUNG"
        else:
            icon = "🟢"
            status = "GÜLTIG"

        self._document_statuses[pdf_path] = status

        try:
            row = self._documents.index(
                pdf_path,
            )
        except ValueError:
            return

        item = self._document_list.item(row)

        if item is not None:
            item.setText(
                f"{icon} {pdf_path.name}",
            )

    def _filter_inbox(
        self,
        query: str,
    ) -> None:
        normalized_query = query.strip().casefold()

        for row in range(
            self._document_list.count(),
        ):
            item = self._document_list.item(row)

            if item is None:
                continue

            pdf_name = (
                self._documents[row].name.casefold()
                if row < len(self._documents)
                else item.text().casefold()
            )

            matches = (
                not normalized_query
                or normalized_query in pdf_name
            )

            item.setHidden(
                not matches,
            )

        current_item = self._document_list.currentItem()

        if (
            current_item is None
            or current_item.isHidden()
        ):
            self._select_first_visible_document()

    def _select_first_visible_document(self) -> None:
        for row in range(
            self._document_list.count(),
        ):
            item = self._document_list.item(row)

            if item is not None and not item.isHidden():
                self._document_list.setCurrentRow(row)
                return

    def _show_error_status(
        self,
        message: str,
    ) -> None:
        self._reset_document_state(
            close_pdf=False,
        )

        self._status_title.setText(
            "Verarbeitungsfehler",
        )
        self._status_title.setStyleSheet(
            "font-size: 16px; "
            "font-weight: bold; "
            "color: #c0392b;",
        )
        self._status_details.setText(
            message,
        )

    def _reset_document_state(
        self,
        close_pdf: bool = True,
    ) -> None:
        if close_pdf:
            self._pdf_document.close()

        self._current_pdf_path = None
        self._current_extracted_text = None
        self._current_draft = None
        self._current_validation = None

        self._extracted_text_view.clear()

        self._field_sources = {
            "document_number": "—",
            "document_date": "—",
            "supplier": "—",
            "amount": "—",
        }

        self._clear_invoice_fields()
        self._refresh_source_labels()

        self._status_title.setText(
            "Kein Dokument geladen",
        )
        self._status_title.setStyleSheet(
            "font-size: 16px; font-weight: bold;",
        )
        self._status_details.setText(
            "Wählen Sie ein PDF-Dokument aus dem Posteingang aus.",
        )

        self._rule_status_label.setText(
            "Regelprüfung: nicht ausgeführt",
        )
        self._ai_status_label.setText(
            "KI: nicht verwendet",
        )

        self._save_button.setEnabled(False)
        self._try_ai_button.setEnabled(False)
        self._skip_button.setEnabled(False)

    def _clear_invoice_fields(self) -> None:
        inputs = (
            self._document_number_input,
            self._document_date_input,
            self._supplier_input,
            self._amount_input,
        )

        for input_widget in inputs:
            input_widget.blockSignals(True)
            input_widget.clear()
            input_widget.setStyleSheet(
                self._DEFAULT_STYLE,
            )
            input_widget.blockSignals(False)

    def _toggle_theme(self) -> None:
        self._theme_manager.toggle()

        if self._theme_manager.current_theme() == "dark":
            self._theme_button.setText("🌙")
        else:
            self._theme_button.setText("☀")
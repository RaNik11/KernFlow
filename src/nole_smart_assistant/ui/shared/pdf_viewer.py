from pathlib import Path

from PySide6.QtCore import QPointF, Signal
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class PdfViewer(QWidget):
    """Einfacher eingebetteter PDF-Viewer."""

    document_loaded = Signal(Path)

    MIN_ZOOM_FACTOR = 0.25
    MAX_ZOOM_FACTOR = 4.0
    ZOOM_STEP = 0.15

    def __init__(self) -> None:
        super().__init__()

        self._current_file: Path | None = None

        self._document = QPdfDocument(self)
        self._view = QPdfView(self)
        self._view.setDocument(self._document)

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._reset_controls()

    def _create_widgets(self) -> None:
        self._previous_page_button = QPushButton("◀")
        self._previous_page_button.setToolTip(
            "Vorherige Seite",
        )

        self._next_page_button = QPushButton("▶")
        self._next_page_button.setToolTip(
            "Nächste Seite",
        )

        self._page_label = QLabel("Seite 0 / 0")

        self._zoom_out_button = QPushButton("−")
        self._zoom_out_button.setToolTip(
            "Verkleinern",
        )

        self._zoom_in_button = QPushButton("+")
        self._zoom_in_button.setToolTip(
            "Vergrößern",
        )

        self._fit_width_button = QPushButton(
            "Breite",
        )
        self._fit_width_button.setToolTip(
            "An Fensterbreite anpassen",
        )

        self._fit_page_button = QPushButton(
            "Seite",
        )
        self._fit_page_button.setToolTip(
            "Ganze Seite anzeigen",
        )

        self._zoom_label = QLabel("100 %")

        self._view.setPageMode(
            QPdfView.PageMode.SinglePage,
        )

        self._view.setZoomMode(
            QPdfView.ZoomMode.FitInView,
        )

    def _connect_signals(self) -> None:
        self._previous_page_button.clicked.connect(
            self._show_previous_page,
        )

        self._next_page_button.clicked.connect(
            self._show_next_page,
        )

        self._zoom_out_button.clicked.connect(
            self._zoom_out,
        )

        self._zoom_in_button.clicked.connect(
            self._zoom_in,
        )

        self._fit_width_button.clicked.connect(
            self._fit_to_width,
        )

        self._fit_page_button.clicked.connect(
            self._fit_page,
        )

        self._document.statusChanged.connect(
            self._handle_document_status,
        )

        self._view.zoomFactorChanged.connect(
            self._update_zoom_label,
        )

        navigator = self._view.pageNavigator()

        navigator.currentPageChanged.connect(
            self._update_page_controls,
        )

    def _build_ui(self) -> None:
        toolbar_layout = QHBoxLayout()
        toolbar_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        toolbar_layout.addWidget(
            self._previous_page_button,
        )
        toolbar_layout.addWidget(
            self._page_label,
        )
        toolbar_layout.addWidget(
            self._next_page_button,
        )

        toolbar_layout.addStretch()

        toolbar_layout.addWidget(
            self._zoom_out_button,
        )
        toolbar_layout.addWidget(
            self._zoom_label,
        )
        toolbar_layout.addWidget(
            self._zoom_in_button,
        )
        toolbar_layout.addWidget(
            self._fit_width_button,
        )
        toolbar_layout.addWidget(
            self._fit_page_button,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        layout.setSpacing(6)

        layout.addLayout(
            toolbar_layout,
        )
        layout.addWidget(
            self._view,
            1,
        )

    def load_file(
        self,
        file_path: Path,
    ) -> bool:
        if not file_path.exists():
            QMessageBox.warning(
                self,
                "PDF nicht gefunden",
                f"Die Datei wurde nicht gefunden:\n{file_path}",
            )
            return False

        if not file_path.is_file():
            QMessageBox.warning(
                self,
                "Ungültiger Pfad",
                f"Der ausgewählte Pfad ist keine Datei:\n{file_path}",
            )
            return False

        self._document.close()
        self._current_file = file_path

        error = self._document.load(
            str(file_path),
        )

        if error != QPdfDocument.Error.None_:
            self._current_file = None

            QMessageBox.warning(
                self,
                "PDF konnte nicht geladen werden",
                self._error_message(error),
            )
            return False

        return True

    def clear(self) -> None:
        self._document.close()
        self._current_file = None
        self._reset_controls()

    @property
    def current_file(self) -> Path | None:
        return self._current_file

    def _handle_document_status(
        self,
        status: QPdfDocument.Status,
    ) -> None:
        if status == QPdfDocument.Status.Ready:
            self._view.setZoomMode(
                QPdfView.ZoomMode.FitToWidth,
            )

            self._view.pageNavigator().jump(
                0,
                QPointF(0.0, 0.0),
                0.0,
            )

            self._update_page_controls()
            self._update_zoom_label()

            if self._current_file is not None:
                self.document_loaded.emit(
                    self._current_file,
                )

            return

        if status == QPdfDocument.Status.Error:
            self._reset_controls()

    def _show_previous_page(self) -> None:
        navigator = self._view.pageNavigator()
        current_page = navigator.currentPage()

        if current_page <= 0:
            return

        navigator.jump(
            current_page - 1,
            QPointF(0.0, 0.0),
            0.0,
        )

    def _show_next_page(self) -> None:
        navigator = self._view.pageNavigator()
        current_page = navigator.currentPage()
        page_count = self._document.pageCount()

        if current_page >= page_count - 1:
            return

        navigator.jump(
            current_page + 1,
            QPointF(0.0, 0.0),
            0.0,
        )

    def _zoom_out(self) -> None:
        current_zoom = self._view.zoomFactor()
        new_zoom = max(
            self.MIN_ZOOM_FACTOR,
            current_zoom - self.ZOOM_STEP,
        )

        self._set_custom_zoom(
            new_zoom,
        )

    def _zoom_in(self) -> None:
        current_zoom = self._view.zoomFactor()
        new_zoom = min(
            self.MAX_ZOOM_FACTOR,
            current_zoom + self.ZOOM_STEP,
        )

        self._set_custom_zoom(
            new_zoom,
        )

    def _set_custom_zoom(
        self,
        zoom_factor: float,
    ) -> None:
        self._view.setZoomMode(
            QPdfView.ZoomMode.Custom,
        )

        self._view.setZoomFactor(
            zoom_factor,
        )

    def _fit_to_width(self) -> None:
        self._view.setZoomMode(
            QPdfView.ZoomMode.FitToWidth,
        )

        self._update_zoom_label()

    def _fit_page(self) -> None:
        self._view.setZoomMode(
            QPdfView.ZoomMode.FitInView,
        )

        self._update_zoom_label()

    def _update_page_controls(self) -> None:
        page_count = self._document.pageCount()

        if page_count <= 0:
            self._page_label.setText(
                "Seite 0 / 0",
            )

            self._previous_page_button.setEnabled(
                False,
            )

            self._next_page_button.setEnabled(
                False,
            )
            return

        current_page = (
            self._view
            .pageNavigator()
            .currentPage()
        )

        current_page = max(
            0,
            min(
                current_page,
                page_count - 1,
            ),
        )

        self._page_label.setText(
            f"Seite {current_page + 1} / {page_count}",
        )

        self._previous_page_button.setEnabled(
            current_page > 0,
        )

        self._next_page_button.setEnabled(
            current_page < page_count - 1,
        )

    def _update_zoom_label(self) -> None:
        zoom_percent = round(
            self._view.zoomFactor() * 100,
        )

        self._zoom_label.setText(
            f"{zoom_percent} %",
        )

    def _reset_controls(self) -> None:
        self._page_label.setText(
            "Seite 0 / 0",
        )

        self._zoom_label.setText(
            "100 %",
        )

        self._previous_page_button.setEnabled(
            False,
        )

        self._next_page_button.setEnabled(
            False,
        )

        self._zoom_out_button.setEnabled(
            False,
        )

        self._zoom_in_button.setEnabled(
            False,
        )

        self._fit_width_button.setEnabled(
            False,
        )

        self._fit_page_button.setEnabled(
            False,
        )

    def _enable_viewer_controls(self) -> None:
        self._zoom_out_button.setEnabled(
            True,
        )

        self._zoom_in_button.setEnabled(
            True,
        )

        self._fit_width_button.setEnabled(
            True,
        )

        self._fit_page_button.setEnabled(
            True,
        )

    @staticmethod
    def _error_message(
        error: QPdfDocument.Error,
    ) -> str:
        messages = {
            QPdfDocument.Error.Unknown:
                "Unbekannter PDF-Fehler.",

            QPdfDocument.Error.DataNotYetAvailable:
                "Die PDF-Daten sind noch nicht verfügbar.",

            QPdfDocument.Error.FileNotFound:
                "Die PDF-Datei wurde nicht gefunden.",

            QPdfDocument.Error.InvalidFileFormat:
                "Die Datei besitzt kein gültiges PDF-Format.",

            QPdfDocument.Error.IncorrectPassword:
                "Das Passwort der PDF-Datei ist falsch.",

            QPdfDocument.Error.UnsupportedSecurityScheme:
                "Die PDF-Sicherheitsmethode wird nicht unterstützt.",
        }

        return messages.get(
            error,
            "Die PDF-Datei konnte nicht geöffnet werden.",
        )
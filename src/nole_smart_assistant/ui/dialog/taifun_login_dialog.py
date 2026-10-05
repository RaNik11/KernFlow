from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from nole_smart_assistant.infrastructure.security.taifun_credentials_store import (
    TaifunCredentials,
    TaifunCredentialsStore,
)


class TaifunLoginDialog(QDialog):
    """Dialog für die lokale Anmeldung an Taifun."""

    def __init__(self) -> None:
        super().__init__()

        self._store = TaifunCredentialsStore()

        self._create_widgets()
        self._connect_signals()
        self._build_ui()
        self._load_saved_credentials()

    @property
    def credentials(self) -> TaifunCredentials:
        return TaifunCredentials(
            username=self._username_input.text().strip(),
            password=self._password_input.text(),
        )

    def _create_widgets(self) -> None:
        self.setWindowTitle(
            "Taifun Anmeldung",
        )

        self.setModal(True)
        self.resize(420, 220)

        self._title_label = QLabel(
            "Taifun-Anmeldung",
        )

        self._delete_credentials_button = QPushButton(
            "Zugangsdaten löschen",
        )
        self._title_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )

        self._username_input = QLineEdit()

        self._password_input = QLineEdit()
        self._password_input.setEchoMode(
            QLineEdit.EchoMode.Password,
        )

        self._remember_checkbox = QCheckBox(
            "Zugangsdaten auf diesem Computer speichern",
        )

        self._login_button = QPushButton(
            "Anmelden",
        )

        self._cancel_button = QPushButton(
            "Abbrechen",
        )

        self._status_label = QLabel()
        self._login_button.setDefault(True)
        self._login_button.setAutoDefault(True)

    def _connect_signals(self) -> None:
        self._login_button.clicked.connect(
            self._login,
        )
        self._delete_credentials_button.clicked.connect(
            self._delete_credentials,
        )
        self._cancel_button.clicked.connect(
            self.reject,
        )

    def _build_ui(self) -> None:
        form = QFormLayout()

        form.addRow(
            "Benutzername:",
            self._username_input,
        )

        form.addRow(
            "Passwort:",
            self._password_input,
        )

        button_layout = QHBoxLayout()

        button_layout.addStretch()

        button_layout.addWidget(
            self._cancel_button,
        )

        button_layout.addWidget(
            self._login_button,
        )

        layout = QVBoxLayout(self)

        layout.addWidget(
            self._title_label,
        )

        layout.addSpacing(12)

        layout.addLayout(
            form,
        )

        layout.addWidget(
            self._remember_checkbox,
        )
        layout.addWidget(
            self._delete_credentials_button,
        )
        layout.addSpacing(12)

        layout.addWidget(
            self._status_label,
        )

        layout.addStretch()

        layout.addLayout(
            button_layout,
        )

    def _load_saved_credentials(self) -> None:
        credentials = self._store.load()

        if credentials is None:
            self._username_input.setFocus()
            return

        self._username_input.setText(
            credentials.username,
        )

        self._password_input.setText(
            credentials.password,
        )

        self._remember_checkbox.setChecked(
            True,
        )

        self._login_button.setFocus()

    def _login(self) -> None:
        username = (
            self._username_input.text().strip()
        )

        password = (
            self._password_input.text()
        )

        if not username:
            self._status_label.setText(
                "Benutzername fehlt.",
            )
            return

        if not password:
            self._status_label.setText(
                "Passwort fehlt.",
            )
            return

        if self._remember_checkbox.isChecked():
            self._store.save(
                TaifunCredentials(
                    username=username,
                    password=password,
                ),
            )
        else:
            self._store.delete()

        self.accept()

    def _delete_credentials(self) -> None:
        self._store.delete()

        self._username_input.clear()
        self._password_input.clear()

        self._remember_checkbox.setChecked(False)

        self._status_label.setText(
            "Gespeicherte Zugangsdaten wurden gelöscht.",
        )

        self._username_input.setFocus()
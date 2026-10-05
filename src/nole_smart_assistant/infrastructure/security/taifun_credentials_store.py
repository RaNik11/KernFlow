from dataclasses import dataclass

import keyring
from keyring.errors import KeyringError, PasswordDeleteError
from PySide6.QtCore import QSettings


@dataclass(frozen=True)
class TaifunCredentials:
    username: str
    password: str


class TaifunCredentialsStore:
    """Speichert Taifun-Zugangsdaten lokal auf dem aktuellen Windows-Benutzerkonto."""

    _ORGANIZATION_NAME = "NOLE Service GmbH"
    _APPLICATION_NAME = "NOLE Smart Assistant"
    _SERVICE_NAME = "NOLE Smart Assistant - Taifun"

    _USERNAME_KEY = "taifun/username"
    _REMEMBER_KEY = "taifun/remember_credentials"

    def __init__(self) -> None:
        self._settings = QSettings(
            self._ORGANIZATION_NAME,
            self._APPLICATION_NAME,
        )

    def save(
        self,
        credentials: TaifunCredentials,
    ) -> None:
        username = credentials.username.strip()

        if not username:
            raise ValueError(
                "Der Taifun-Benutzername darf nicht leer sein.",
            )

        if not credentials.password:
            raise ValueError(
                "Das Taifun-Passwort darf nicht leer sein.",
            )

        try:
            keyring.set_password(
                self._SERVICE_NAME,
                username,
                credentials.password,
            )
        except KeyringError as error:
            raise RuntimeError(
                "Die Taifun-Zugangsdaten konnten nicht "
                "sicher gespeichert werden.",
            ) from error

        self._settings.setValue(
            self._USERNAME_KEY,
            username,
        )
        self._settings.setValue(
            self._REMEMBER_KEY,
            True,
        )
        self._settings.sync()

    def load(self) -> TaifunCredentials | None:
        remember_credentials = self._settings.value(
            self._REMEMBER_KEY,
            False,
            type=bool,
        )

        if not remember_credentials:
            return None

        username = str(
            self._settings.value(
                self._USERNAME_KEY,
                "",
            ),
        ).strip()

        if not username:
            return None

        try:
            password = keyring.get_password(
                self._SERVICE_NAME,
                username,
            )
        except KeyringError as error:
            raise RuntimeError(
                "Die gespeicherten Taifun-Zugangsdaten "
                "konnten nicht gelesen werden.",
            ) from error

        if password is None:
            return None

        return TaifunCredentials(
            username=username,
            password=password,
        )

    def delete(self) -> None:
        username = str(
            self._settings.value(
                self._USERNAME_KEY,
                "",
            ),
        ).strip()

        if username:
            try:
                keyring.delete_password(
                    self._SERVICE_NAME,
                    username,
                )
            except PasswordDeleteError:
                pass
            except KeyringError as error:
                raise RuntimeError(
                    "Die gespeicherten Taifun-Zugangsdaten "
                    "konnten nicht gelöscht werden.",
                ) from error

        self._settings.remove(
            self._USERNAME_KEY,
        )
        self._settings.remove(
            self._REMEMBER_KEY,
        )
        self._settings.sync()

    def has_saved_credentials(self) -> bool:
        return self.load() is not None
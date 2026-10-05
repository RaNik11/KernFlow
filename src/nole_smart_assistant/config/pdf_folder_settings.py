from __future__ import annotations

import json
import os
from pathlib import Path
from tkinter import Tk, filedialog
from typing import Final


_APPLICATION_DIRECTORY_NAME: Final[str] = "NOLE Smart Assistant"
_SETTINGS_FILE_NAME: Final[str] = "settings.json"


def _get_settings_file() -> Path:
    app_data_directory = os.getenv("APPDATA")

    if not app_data_directory:
        raise RuntimeError(
            "Der Windows-AppData-Ordner konnte nicht gefunden werden."
        )

    application_directory = (
        Path(app_data_directory)
        / _APPLICATION_DIRECTORY_NAME
    )

    application_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    return application_directory / _SETTINGS_FILE_NAME


def _load_settings() -> dict[str, str]:
    settings_file = _get_settings_file()

    if not settings_file.is_file():
        return {}

    try:
        loaded_settings = json.loads(
            settings_file.read_text(
                encoding="utf-8",
            )
        )
    except json.JSONDecodeError as error:
        raise ValueError(
            "Die Benutzereinstellungen enthalten ungültiges JSON: "
            f"{settings_file}"
        ) from error

    if not isinstance(loaded_settings, dict):
        raise ValueError(
            "Die Benutzereinstellungen müssen ein JSON-Objekt enthalten."
        )

    return loaded_settings


def _save_settings(settings: dict[str, str]) -> None:
    settings_file = _get_settings_file()

    settings_file.write_text(
        json.dumps(
            settings,
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )


def get_pdf_folder() -> Path | None:
    settings = _load_settings()
    configured_pdf_folder = settings.get("pdf_folder")

    if not configured_pdf_folder:
        return None

    pdf_folder = Path(configured_pdf_folder)

    if not pdf_folder.is_dir():
        return None

    return pdf_folder


def save_pdf_folder(pdf_folder: Path) -> None:
    resolved_pdf_folder = pdf_folder.expanduser().resolve()

    if not resolved_pdf_folder.is_dir():
        raise ValueError(
            "Der ausgewählte PDF-Ordner existiert nicht: "
            f"{resolved_pdf_folder}"
        )

    settings = _load_settings()
    settings["pdf_folder"] = str(resolved_pdf_folder)

    _save_settings(settings)


def choose_pdf_folder() -> Path | None:
    current_pdf_folder = get_pdf_folder()

    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    try:
        selected_folder = filedialog.askdirectory(
            title="PDF-Ordner auswählen",
            initialdir=(
                str(current_pdf_folder)
                if current_pdf_folder
                else str(Path.home())
            ),
            mustexist=True,
            parent=root,
        )
    finally:
        root.destroy()

    if not selected_folder:
        return None

    pdf_folder = Path(selected_folder)
    save_pdf_folder(pdf_folder)

    return pdf_folder
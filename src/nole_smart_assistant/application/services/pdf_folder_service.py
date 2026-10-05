from __future__ import annotations

from pathlib import Path

from nole_smart_assistant.config.pdf_folder_settings import (
    choose_pdf_folder,
    get_pdf_folder,
)


def get_pdf_directory() -> Path:
    pdf_folder = get_pdf_folder()

    if pdf_folder is not None:
        return pdf_folder

    selected_folder = choose_pdf_folder()

    if selected_folder is None:
        raise RuntimeError(
            "Es wurde kein PDF-Ordner ausgewählt."
        )

    return selected_folder
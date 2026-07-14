from pathlib import Path

import pytest

from nole_smart_assistant.infrastructure.filesystem.inbox_scanner import (
    InboxScanner,
)


def test_find_pdf_files(tmp_path: Path) -> None:
    (tmp_path / "invoice_1.pdf").touch()
    (tmp_path / "invoice_2.PDF").touch()
    (tmp_path / "notes.txt").touch()

    scanner = InboxScanner(tmp_path)

    result = scanner.find_pdf_files()

    assert result == [
        tmp_path / "invoice_1.pdf",
        tmp_path / "invoice_2.PDF",
    ]

    


def test_raise_error_when_inbox_does_not_exist(
    tmp_path: Path,
) -> None:
    missing_folder = tmp_path / "missing"

    scanner = InboxScanner(missing_folder)

    with pytest.raises(
        FileNotFoundError,
        match="Inbox folder does not exist",
    ):
        scanner.find_pdf_files()


def test_raise_error_when_inbox_path_is_not_directory(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "not_a_folder.txt"
    file_path.touch()

    scanner = InboxScanner(file_path)

    with pytest.raises(
        NotADirectoryError,
        match="Inbox path is not a directory",
    ):
        scanner.find_pdf_files()
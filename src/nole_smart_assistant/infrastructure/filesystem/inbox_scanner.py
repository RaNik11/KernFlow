from pathlib import Path


class InboxScanner:
    def __init__(self, inbox_path: Path) -> None:
        self._inbox_path = inbox_path

    def find_pdf_files(self) -> list[Path]:
        if not self._inbox_path.exists():
            raise FileNotFoundError(
                f"Inbox folder does not exist: {self._inbox_path}"
            )

        if not self._inbox_path.is_dir():
            raise NotADirectoryError(
                f"Inbox path is not a directory: {self._inbox_path}"
            )

        return sorted(self._inbox_path.glob("*.pdf"))


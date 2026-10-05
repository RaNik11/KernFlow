import re
from pathlib import Path
from time import sleep

from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft


class PdfFileRenamer:
    """Generates safe invoice filenames and renames PDF files."""

    INVALID_WINDOWS_CHARACTERS = r'[\\/:*?"<>|]'

    def rename(
            self,
            draft: InvoiceDraft,
    ) -> Path:
        if not draft.pdf_path.exists():
            raise FileNotFoundError(
                f"PDF file does not exist: {draft.pdf_path}"
            )

        target_path = self.generate_target_path(
            draft,
        )

        if target_path == draft.pdf_path:
            return draft.pdf_path

        attempts = 5

        for attempt in range(attempts):
            try:
                draft.pdf_path.rename(
                    target_path,
                )
                return target_path

            except PermissionError:
                if attempt == attempts - 1:
                    raise

                # QPdfDocument / OneDrive может освобождать файл не мгновенно.
                sleep(0.25)

        raise RuntimeError(
            "PDF file could not be renamed."
        )

    def generate_target_path(
        self,
        draft: InvoiceDraft,
    ) -> Path:
        if not draft.supplier:
            raise ValueError(
                "Supplier is required to rename the PDF."
            )

        if draft.document_date is None:
            raise ValueError(
                "Invoice date is required to rename the PDF."
            )

        supplier = self._sanitize_supplier(
            draft.supplier,
        )

        date_part = draft.document_date.strftime(
            "%Y_%m_%d",
        )

        stem = f"{supplier}_{date_part}"

        return self._find_available_path(
            directory=draft.pdf_path.parent,
            stem=stem,
        )

    def _find_available_path(
        self,
        directory: Path,
        stem: str,
    ) -> Path:
        candidate = directory / f"{stem}.pdf"

        if not candidate.exists():
            return candidate

        counter = 1

        while True:
            candidate = directory / f"{stem}_{counter}.pdf"

            if not candidate.exists():
                return candidate

            counter += 1

    def _sanitize_supplier(
        self,
        supplier: str,
    ) -> str:
        sanitized = re.sub(
            self.INVALID_WINDOWS_CHARACTERS,
            "",
            supplier,
        )

        sanitized = re.sub(
            r"\s+",
            "_",
            sanitized.strip(),
        )

        sanitized = re.sub(
            r"_+",
            "_",
            sanitized,
        )

        sanitized = sanitized.strip(
            "._ ",
        )

        if not sanitized:
            raise ValueError(
                "Supplier does not contain a valid filename."
            )

        return sanitized
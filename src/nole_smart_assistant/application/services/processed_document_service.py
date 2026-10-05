from dataclasses import replace

from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft
from nole_smart_assistant.infrastructure.filesystem.pdf_file_renamer import (
    PdfFileRenamer,
)


class ProcessedDocumentService:
    """Handles actions after successful manual document verification."""

    def __init__(
        self,
        pdf_file_renamer: PdfFileRenamer,
    ) -> None:
        self._pdf_file_renamer = pdf_file_renamer

    def rename_verified_document(
        self,
        draft: InvoiceDraft,
    ) -> InvoiceDraft:
        """
        Rename the PDF using supplier and invoice date.

        Returns a new InvoiceDraft containing the updated PDF path.
        """
        if not draft.supplier:
            raise ValueError(
                "Supplier is required to rename the document."
            )

        if draft.document_date is None:
            raise ValueError(
                "Invoice date is required to rename the document."
            )

        new_pdf_path = self._pdf_file_renamer.rename(
            draft,
        )

        if new_pdf_path == draft.pdf_path:
            return draft

        return replace(
            draft,
            pdf_path=new_pdf_path,
        )

    
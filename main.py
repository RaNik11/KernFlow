from nole_smart_assistant.application.classifiers.document_classifier import (
    DocumentClassifier,
)
from nole_smart_assistant.application.extractors.invoice_extractor import (
    InvoiceExtractor,
)
from nole_smart_assistant.config.settings import settings
from nole_smart_assistant.domain.enums.document_type import DocumentType
from nole_smart_assistant.infrastructure.filesystem.inbox_scanner import (
    InboxScanner,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader
from nole_smart_assistant.application.validators.invoice_draft_validator import (
    InvoiceDraftValidator,
)
from nole_smart_assistant.application.extractors.ai_invoice_extractor import (
    AiInvoiceExtractor,
)
from nole_smart_assistant.infrastructure.ai.mock_ai_client import (
    MockAiClient,
)

def main() -> None:
    scanner = InboxScanner(settings.document_inbox_path)
    reader = PdfReader()
    classifier = DocumentClassifier()
    extractor = InvoiceExtractor()
    validator = InvoiceDraftValidator()
    pdf_files = scanner.find_pdf_files()

    if not pdf_files:
        print("No PDF files found.")
        return

    print(f"Found {len(pdf_files)} PDF file(s).")

    for pdf_file in pdf_files:
        print()
        print(f"Processing: {pdf_file.name}")

        extracted_text = reader.read(pdf_file)

        document_type = classifier.classify(extracted_text)

        if document_type is not DocumentType.INVOICE:
            print(f"Skipped: {document_type}")
            continue

        draft = extractor.extract_draft(extracted_text)
        validation_result = validator.validate(draft)
        #if validation_result.requires_review():
        #    ai_extractor = AiInvoiceExtractor(
        #         MockAiClient(),
        #    )

        #   draft = ai_extractor.extract_draft(
        #        extracted_text,
        #    )

        #    validation_result = validator.validate(draft)



        print("=" * 80)
        print(f"File           : {draft.pdf_path.name}")
        print(f"Invoice number : {draft.document_number}")
        print(f"Invoice date   : {draft.document_date}")
        print(f"Supplier       : {draft.supplier}")
        print(f"Amount         : {draft.amount}")

        if validation_result.is_valid():
            print("Status         : VALID")
        else:
            print("Status         : REVIEW")

            if validation_result.missing_fields:
                print(
                    "Missing fields : "
                    + ", ".join(validation_result.missing_fields)
                )

            if validation_result.invalid_fields:
                print(
                    "Invalid fields : "
                    + ", ".join(validation_result.invalid_fields)
                )

        print("=" * 80)


if __name__ == "__main__":
    main()
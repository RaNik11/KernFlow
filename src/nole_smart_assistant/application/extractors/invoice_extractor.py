import re
from decimal import Decimal, InvalidOperation
from nole_smart_assistant.domain.models.extracted_text import ExtractedText
from datetime import date, datetime
from nole_smart_assistant.domain.models.invoice import Invoice
from nole_smart_assistant.application.normalizers.text_normalizer import (
    TextNormalizer,
)
from nole_smart_assistant.domain.models.invoice_draft import InvoiceDraft

class InvoiceExtractor:
    """Extracts invoice data from previously extracted document text."""

    def __init__(
            self,
            normalizer: TextNormalizer | None = None,
    ) -> None:
        self._normalizer = normalizer or TextNormalizer()

    def extract(
            self,
            extracted_text: ExtractedText,
    ) -> Invoice:
        return Invoice(
            document_number=self.extract_invoice_number(extracted_text),
            document_date=self.extract_invoice_date(extracted_text),
            supplier=self.extract_supplier(extracted_text),
            amount=self.extract_amount(extracted_text),
            pdf_path=extracted_text.source_file,
        )

    _EXPLICIT_LABEL_PATTERNS = (
        r"rechnungsnummer\s*[:\-]?\s*([A-Z0-9][A-Z0-9/_.\-\s]*\d)",
        r"rechnungs[-\s]?nr\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9/_.\-\s]*\d)",
        r"rechnung\s*nr\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9/_.\-\s]*\d)",
        r"belegnummer\s*[:\-]?\s*([A-Z0-9][A-Z0-9/_.\-\s]*\d)",
    )

    def extract_draft(
            self,
            extracted_text: ExtractedText,
    ) -> InvoiceDraft:
        return InvoiceDraft(
            pdf_path=extracted_text.source_file,
            document_number=self._try_extract(
                self.extract_invoice_number,
                extracted_text,
            ),
            document_date=self._try_extract(
                self.extract_invoice_date,
                extracted_text,
            ),
            supplier=self._try_extract(
                self.extract_supplier,
                extracted_text,
            ),
            amount=self._try_extract(
                self.extract_amount,
                extracted_text,
            ),
        )

    @staticmethod
    def _try_extract(
            extractor,
            extracted_text: ExtractedText,
    ):
        try:
            return extractor(extracted_text)
        except ValueError:
            return None

    def extract_invoice_number(
            self,
            extracted_text: ExtractedText,
    ) -> str:
        text = self._normalizer.normalize(extracted_text.text)

        number = self._find_by_explicit_label(text)
        if number is not None:
            return number

        number = self._find_near_payment_reference(text)
        if number is not None:
            return number

        raise ValueError("Invoice number could not be extracted.")

    def _find_by_explicit_label(self, text: str) -> str | None:
        normalized_text = " ".join(text.split())

        for pattern in self._EXPLICIT_LABEL_PATTERNS:
            match = re.search(
                pattern,
                normalized_text,
                flags=re.IGNORECASE,
            )

            if match is not None:
                candidate = self._clean_invoice_number(match.group(1))

                if self._is_valid_invoice_number(candidate):
                    return candidate

        return None

    @staticmethod
    def _clean_invoice_number(value: str) -> str:
        cleaned = " ".join(value.split()).strip(" .:-")

        cleaned = re.sub(
            r"\s*-\s*",
            "-",
            cleaned,
        )

        cleaned = re.sub(
            r"\s*/\s*",
            "/",
            cleaned,
        )

        return cleaned

    def _find_near_payment_reference(self, text: str) -> str | None:
        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        candidates: list[str] = []

        for index, line in enumerate(lines):
            if "bitte bei zahlung angeben" not in line.lower():
                continue

            nearby_lines = lines[index + 1:index + 4]

            for nearby_line in nearby_lines:

                # Existing invoice-like tokens
                for candidate in re.findall(
                        r"\b[A-Z0-9][A-Z0-9/_\-.]{3,}\b",
                        nearby_line,
                        flags=re.IGNORECASE,
                ):
                    if self._is_valid_invoice_number(candidate):
                        candidates.append(candidate)

                # Numbers split by pdfplumber
                for group in re.findall(
                        r"(?:\d+\s+){4,}\d+",
                        nearby_line,
                ):
                    digits = "".join(group.split())

                    candidates.append(digits)

                    if len(digits) % 2 == 0:
                        candidates.append(digits[::2])

        # Remove duplicates while preserving order
        unique_candidates = list(dict.fromkeys(candidates))

        # Prefer longer candidates.
        unique_candidates.sort(key=len, reverse=True)

        for candidate in unique_candidates:
            if self._is_valid_invoice_number(candidate):
                return candidate

        return None

    @staticmethod
    def _is_valid_invoice_number(candidate: str) -> bool:
        value = candidate.strip()

        if len(value) < 4 or len(value) > 40:
            return False

        # Invoice number must contain at least one digit.
        if re.search(r"\d", value) is None:
            return False

        # Reject dates.
        if re.fullmatch(r"\d{1,2}\.\d{1,2}\.\d{2,4}", value):
            return False

        # Reject plain German postal codes.
        if re.fullmatch(r"\d{5}", value):
            return False

        return True

    _COMPANY_SUFFIX_PATTERN = re.compile(
    r"\b(?:gmbh|ag|kg|ohg|ug)\b",
    flags=re.IGNORECASE,
        )

    _EXCLUDED_COMPANIES = (
        "nole service gmbh",
        "nole services gmbh",
    )

    def extract_supplier(
        self,
        extracted_text: ExtractedText,
    ) -> str:
        text = extracted_text.text

        supplier = self._find_supplier_by_explicit_label(text)
        if supplier is not None:
            return supplier

        supplier = self._find_supplier_by_company_name(text)
        if supplier is not None:
            return supplier

        raise ValueError("Supplier could not be extracted.")

    def _find_supplier_by_explicit_label(
        self,
        text: str,
    ) -> str | None:
        patterns = (
            r"lieferant\s*[:\-]\s*([^\n\r|]+)",
            r"firma\s*[:\-]\s*([^\n\r|]+)",
            r"aussteller\s*[:\-]\s*([^\n\r|]+)",
        )

        for pattern in patterns:
            match = re.search(
                pattern,
                text,
                flags=re.IGNORECASE,
            )

            if match is not None:
                candidate = self._clean_company_name(match.group(1))

                if self._is_valid_supplier(candidate):
                    return candidate

        return None


    def _find_supplier_by_company_name(
        self,
        text: str,
    ) -> str | None:
        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        for line in lines:
            if self._COMPANY_SUFFIX_PATTERN.search(line) is None:
                continue

            candidate = self._clean_company_name(line)

            if self._is_valid_supplier(candidate):
                return candidate

        return None

    @staticmethod
    def _clean_company_name(value: str) -> str:
        company_name = value.split(",", maxsplit=1)[0]
        company_name = company_name.split("|", maxsplit=1)[0]

        return " ".join(company_name.split()).strip(" -:")


    def _is_valid_supplier(self, candidate: str) -> bool:
        if len(candidate) < 3 or len(candidate) > 120:
            return False

        normalized_candidate = candidate.casefold()

        return not any(
            excluded_company in normalized_candidate
            for excluded_company in self._EXCLUDED_COMPANIES
        )

    def extract_amount(
            self,
            extracted_text: ExtractedText,
    ) -> Decimal:
        amount = self._find_total_amount(extracted_text.text)

        if amount is not None:
            return amount

        raise ValueError("Invoice amount could not be extracted.")


    def _find_total_amount(
            self,
            text: str,
    ) -> Decimal | None:
        labels = (
            "rechnungsbetrag",
            "gesamtbetrag",
            "endbetrag",
            "bruttobetrag",
        )

        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        for index, line in enumerate(lines):
            normalized_line = line.casefold()

            if not any(label in normalized_line for label in labels):
                continue

            amount = self._extract_amount_from_line(line)

            if amount is not None:
                return amount

            nearby_lines = lines[index + 1:index + 3]

            for nearby_line in nearby_lines:
                amount = self._extract_amount_from_line(nearby_line)

                if amount is not None:
                    return amount

        return None

    def _extract_amount_from_line(
            self,
            line: str,
    ) -> Decimal | None:
        matches = re.findall(
            r"(?<!\d)"
            r"(?:\d{1,3}(?:[.\s]\d{3})+|\d+)"
            r"(?:[,.]\d{2})"
            r"(?!\d)",
            line,
        )

        for raw_amount in reversed(matches):
            amount = self._parse_decimal_amount(raw_amount)

            if amount is not None and amount > Decimal("0"):
                return amount

        return None

    @staticmethod
    def _parse_decimal_amount(
            raw_amount: str,
    ) -> Decimal | None:
        value = raw_amount.replace(" ", "").strip()

        if "," in value and "." in value:
            if value.rfind(",") > value.rfind("."):
                normalized_value = value.replace(".", "").replace(",", ".")
            else:
                normalized_value = value.replace(",", "")

        elif "," in value:
            normalized_value = value.replace(".", "").replace(",", ".")

        else:
            normalized_value = value

        try:
            return Decimal(normalized_value)
        except InvalidOperation:
            return None


    def extract_invoice_date(
            self,
            extracted_text: ExtractedText,
    ) -> date:
        invoice_date = self._find_invoice_date(extracted_text.text)

        if invoice_date is not None:
            return invoice_date

        raise ValueError("Invoice date could not be extracted.")

    def _find_invoice_date(
            self,
            text: str,
    ) -> date | None:
        labels = (
            "rechnungsdatum",
            "belegdatum",
            "invoice date",
            "datum",
        )

        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        for index, line in enumerate(lines):
            normalized_line = line.casefold()

            if not any(label in normalized_line for label in labels):
                continue

            invoice_date = self._extract_date_from_line(line)

            if invoice_date is not None:
                return invoice_date

            nearby_lines = lines[index + 1:index + 3]

            for nearby_line in nearby_lines:
                invoice_date = self._extract_date_from_line(nearby_line)

                if invoice_date is not None:
                    return invoice_date

        return None

    def _extract_date_from_line(
            self,
            line: str,
    ) -> date | None:
        matches = re.findall(
            r"\b(?:"
            r"\d{1,2}\.\d{1,2}\.\d{2,4}"
            r"|"
            r"\d{4}-\d{1,2}-\d{1,2}"
            r"|"
            r"\d{1,2}/\d{1,2}/\d{2,4}"
            r")\b",
            line,
        )

        for raw_date in matches:
            parsed_date = self._parse_invoice_date(raw_date)

            if parsed_date is not None:
                return parsed_date

        return None

    @staticmethod
    def _parse_invoice_date(
            raw_date: str,
    ) -> date | None:
        formats = (
            "%d.%m.%Y",
            "%d.%m.%y",
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%d/%m/%y",
        )

        for date_format in formats:
            try:
                return datetime.strptime(
                    raw_date,
                    date_format,
                ).date()
            except ValueError:
                continue

        return None


import re


class InvoiceAiContextBuilder:
    """Builds a compact AI context from OCR text."""

    MAX_LENGTH = 12000

    KEYWORDS = (
        "rechnung",
        "invoice",
        "beleg",
        "datum",
        "date",
        "gesamt",
        "endbetrag",
        "betrag",
        "summe",
        "brutto",
        "netto",
        "mwst",
        "ust",
        "eur",
    )

    def build(
        self,
        text: str,
    ) -> str:
        lines = text.splitlines()

        selected: list[str] = []

        # First part (header)
        selected.extend(lines[:120])

        # Important lines
        for line in lines:
            lower = line.lower()

            if any(
                keyword in lower
                for keyword in self.KEYWORDS
            ):
                selected.append(line)

        # Last part (footer / totals)
        selected.extend(lines[-80:])

        # Remove duplicates
        seen: set[str] = set()
        unique: list[str] = []

        for line in selected:
            normalized = re.sub(
                r"\s+",
                " ",
                line.strip(),
            )

            if not normalized:
                continue

            if normalized in seen:
                continue

            seen.add(normalized)
            unique.append(normalized)

        context = "\n".join(unique)

        return context[: self.MAX_LENGTH]
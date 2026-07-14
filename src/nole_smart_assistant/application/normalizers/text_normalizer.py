import re


class TextNormalizer:
    """Normalizes text extracted from documents."""

    def normalize(self, text: str) -> str:
        text = self._normalize_spaced_words(text)
        text = self._normalize_abbreviations(text)
        text = self._normalize_spaces(text)
        text = self._normalize_empty_lines(text)

        return text.strip()

    @staticmethod
    def _normalize_spaced_words(text: str) -> str:
        pattern = r"\b(?:[A-Za-zÄÖÜäöüß]\s+){2,}[A-Za-zÄÖÜäöüß]\b"

        def remove_spaces(match: re.Match[str]) -> str:
            return re.sub(r"\s+", "", match.group(0))

        return re.sub(pattern, remove_spaces, text)

    @staticmethod
    def _normalize_abbreviations(text: str) -> str:
        text = re.sub(
            r"\bN\s*r\s*\.",
            "Nr.",
            text,
            flags=re.IGNORECASE,
        )

        return text

    @staticmethod
    def _normalize_spaces(text: str) -> str:
        lines = [
            re.sub(r"[ \t]+", " ", line).strip()
            for line in text.splitlines()
        ]

        return "\n".join(lines)

    @staticmethod
    def _normalize_empty_lines(text: str) -> str:
        return re.sub(r"\n{3,}", "\n\n", text)

    
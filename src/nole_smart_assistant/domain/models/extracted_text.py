from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtractedText:
    text: str
    page_count: int
    source_file: Path
    pages: tuple[str, ...] = ()

    def is_empty(self) -> bool:
        """Return True if no text was extracted."""
        return not self.text.strip()
from abc import ABC, abstractmethod
from typing import Any


class AiClient(ABC):
    """Abstract AI client."""

    @abstractmethod
    def extract_invoice(self, text: str) -> dict[str, Any]:
        """Extract invoice fields from document text."""
        raise NotImplementedError
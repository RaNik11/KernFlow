from dataclasses import dataclass, field


@dataclass(frozen=True)
class InvoiceValidationResult:
    missing_fields: list[str] = field(default_factory=list)
    invalid_fields: list[str] = field(default_factory=list)

    def is_valid(self) -> bool:
        return not self.missing_fields and not self.invalid_fields

    def requires_review(self) -> bool:
        return not self.is_valid()

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, computed_field


class ValidationSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class ValidationIssue(BaseModel):
    """Represent an individual business validation finding."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    code: str
    severity: ValidationSeverity
    message: str
    fields: list[str]


class InvoiceValidationResult(BaseModel):
    """Represent the complete invoice validation result."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    issues: list[ValidationIssue]

    @computed_field
    @property
    def requires_review(self) -> bool:
        """Determine whether human review is required."""
        return bool(self.issues)

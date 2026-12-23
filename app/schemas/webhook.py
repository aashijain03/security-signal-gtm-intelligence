"""The record shape shared by the webhook and CSV import, so both validate identically."""
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.evidence import EvidenceIn
from app.services.normalization import normalize_domain


class CompanyRecordIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    company_name: str = Field(min_length=1, max_length=200)
    domain: str | None = Field(default=None, max_length=500)
    industry: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    country: str | None = Field(default=None, max_length=80)
    employee_count: int | None = Field(default=None, ge=0, le=10_000_000)
    evidence: list[EvidenceIn] = Field(default_factory=list, max_length=100)

    @field_validator("domain", "industry", "description", "country", mode="before")
    @classmethod
    def blank_to_none(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("employee_count", mode="before")
    @classmethod
    def thousands_separators(cls, value):
        if isinstance(value, str):
            text = value.strip().replace(",", "")
            if not text:
                return None
            if not text.isdigit():
                raise ValueError("must be a whole number")
            return int(text)
        return value

    @field_validator("domain")
    @classmethod
    def valid_domain(cls, value: str | None) -> str | None:
        if value and normalize_domain(value) is None:
            raise ValueError("is not a valid domain")
        return value


class WebhookOut(BaseModel):
    account_id: int
    outcome: str  # created | updated | unchanged
    evidence_created: int
    duplicates_skipped: int
    pipeline_run_id: int

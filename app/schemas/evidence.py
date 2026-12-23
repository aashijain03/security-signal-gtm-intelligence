from datetime import date, datetime
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

EVIDENCE_TYPES = ("job_posting", "press_release", "company_blog", "trust_page", "news", "other")


class EvidenceIn(BaseModel):
    """One piece of evidence supplied by a CSV row or webhook sender (untrusted)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    evidence_text: str = Field(min_length=1, max_length=5000)
    source_url: str | None = Field(default=None, max_length=2000)
    evidence_type: str = "other"
    evidence_date: date | None = None

    @field_validator("source_url", "evidence_date", mode="before")
    @classmethod
    def blank_to_none(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("source_url")
    @classmethod
    def http_urls_only(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parts = urlsplit(value)
        # Rejecting other schemes keeps javascript: and file: links out of the UI.
        if parts.scheme.lower() not in ("http", "https") or not parts.netloc or " " in value:
            raise ValueError("must be a full http(s) URL")
        return value

    @field_validator("evidence_type", mode="before")
    @classmethod
    def known_type(cls, value):
        cleaned = str(value or "").strip().lower() or "other"
        if cleaned not in EVIDENCE_TYPES:
            raise ValueError(f"must be one of: {', '.join(EVIDENCE_TYPES)}")
        return cleaned

    @field_validator("evidence_date", mode="before")
    @classmethod
    def iso_date(cls, value):
        if isinstance(value, str):
            try:
                return date.fromisoformat(value.strip()) if value.strip() else None
            except ValueError:
                raise ValueError("must be an ISO date (YYYY-MM-DD)") from None
        return value

    @field_validator("evidence_date")
    @classmethod
    def not_in_future(cls, value: date | None) -> date | None:
        if value and value > date.today():
            raise ValueError("cannot be in the future")
        return value


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    source_url: str | None
    source_label: str | None
    evidence_text: str
    evidence_type: str
    source_date: date | None
    retrieved_at: datetime
    provenance: str
    reliability_note: str | None

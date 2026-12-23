from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.evidence import EvidenceOut
from app.schemas.research import ResearchRunOut


class ScoreLine(BaseModel):
    signal_type: str
    label: str
    points: int


class ScoreOut(BaseModel):
    score: int
    band: str
    breakdown: list[ScoreLine]


class SignalOut(BaseModel):
    signal_type: str
    label: str
    matched_phrase: str
    points: int
    evidence_id: int


class WhyNow(BaseModel):
    summary: str
    freshness: str  # recent | stale | undated | no_signals
    newest_signal_date: date | None
    unknowns: list[str]
    next_step: str
    last_researched_at: datetime | None
    research_outdated: bool


class AccountSummary(BaseModel):
    id: int
    company_name: str
    domain: str | None
    industry: str | None
    priority_score: int
    priority_band: str
    signal_types: list[str]
    last_researched_at: datetime | None
    is_illustrative: bool


class AccountDetail(AccountSummary):
    description: str | None
    country: str | None
    employee_count: int | None
    score: ScoreOut
    signals: list[SignalOut]
    evidence: list[EvidenceOut]
    why_now: WhyNow
    latest_research: ResearchRunOut | None  # latest usable result
    last_research_attempt: ResearchRunOut | None  # may be a failure


class ImportRowError(BaseModel):
    row: int
    errors: list[str]


class ImportSummary(BaseModel):
    status: str  # success | partial | failed | preview
    rows_received: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
    importable_rows: int = 0
    accounts_created: int = 0
    accounts_updated: int = 0
    evidence_created: int = 0
    duplicates_skipped: int = 0
    name_only_matches: int = 0
    row_errors: list[ImportRowError] = []
    pipeline_run_id: int | None = None


class PipelineRunOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    run_type: str
    status: str
    account_id: int | None
    records_received: int
    records_created: int
    records_updated: int
    records_skipped: int
    error_summary: str | None
    started_at: datetime
    completed_at: datetime | None

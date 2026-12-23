"""Structured research output. This is both the Claude output schema and the validator."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VerifiedFact(_Strict):
    claim: str
    evidence_ids: list[str] = Field(min_length=1)
    supporting_quote: str = Field(description="Exact text copied from one of the cited evidence records")


class Inference(_Strict):
    claim: str
    reasoning: str
    evidence_ids: list[str] = Field(min_length=1)


class PainPoint(_Strict):
    pain_point: str
    evidence_ids: list[str] = Field(min_length=1)
    confidence: Literal["low", "medium", "high"]


class NextAction(_Strict):
    action: str
    reason: str
    evidence_ids: list[str]


class OutreachDraft(_Strict):
    subject: str
    body: str


class ResearchResult(_Strict):
    company_summary: str
    verified_facts: list[VerifiedFact]
    inferences: list[Inference]
    unknowns: list[str]
    potential_pain_points: list[PainPoint]
    recommended_next_action: NextAction
    outreach_draft: OutreachDraft


class ResearchRunOut(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    research_run_id: int
    account_id: int
    provider: str
    model_name: str | None
    status: str
    result: ResearchResult | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class OutreachDraftOut(BaseModel):
    label: str = "AI-generated draft — review before use"
    provider: str
    research_run_id: int
    subject: str
    body: str

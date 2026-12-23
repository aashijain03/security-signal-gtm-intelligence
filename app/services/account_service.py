"""Read queries shared by the API and the dashboard."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Account, ResearchRun, Signal
from app.schemas.account import AccountDetail, AccountSummary, SignalOut
from app.schemas.evidence import EvidenceOut
from app.services.research_service import to_run_out
from app.services.scoring import calculate_score
from app.services.signal_rules import SIGNAL_RULES
from app.services.why_now import build_why_now


def _summary_fields(account: Account) -> dict:
    present = {s.signal_type for s in account.signals}
    return {
        "id": account.id,
        "company_name": account.company_name,
        "domain": account.normalized_domain,
        "industry": account.industry,
        "priority_score": account.priority_score,
        "priority_band": account.priority_band,
        "signal_types": [t for t in SIGNAL_RULES if t in present],
        "last_researched_at": account.last_researched_at,
        "is_illustrative": account.is_illustrative,
    }


def list_accounts(
    db: Session,
    band: str | None = None,
    signal_type: str | None = None,
    industry: str | None = None,
    search: str | None = None,
    limit: int = 500,
    offset: int = 0,
) -> list[AccountSummary]:
    query = select(Account).options(selectinload(Account.signals), selectinload(Account.evidence))
    if band:
        query = query.where(Account.priority_band == band.capitalize())
    if signal_type:
        query = query.where(Account.signals.any(Signal.signal_type == signal_type))
    if industry:
        query = query.where(Account.industry == industry)
    if search:
        term = search.strip()
        query = query.where(
            or_(
                Account.company_name.icontains(term, autoescape=True),
                Account.normalized_domain.icontains(term, autoescape=True),
            )
        )
    query = query.order_by(Account.priority_score.desc(), Account.company_name)
    return [AccountSummary(**_summary_fields(a)) for a in db.scalars(query.limit(limit).offset(offset))]


def get_account(db: Session, account_id: int) -> Account | None:
    return db.get(Account, account_id)


def latest_successful(account: Account) -> ResearchRun | None:
    return next((r for r in reversed(account.research_runs) if r.status == "success"), None)


def account_detail(account: Account) -> AccountDetail:
    success = latest_successful(account)
    attempt = account.research_runs[-1] if account.research_runs else None
    return AccountDetail(
        **_summary_fields(account),
        description=account.description,
        country=account.country,
        employee_count=account.employee_count,
        score=calculate_score(s.signal_type for s in account.signals),
        signals=[
            SignalOut(
                signal_type=s.signal_type, label=SIGNAL_RULES[s.signal_type].label,
                matched_phrase=s.matched_phrase, points=s.points, evidence_id=s.evidence_id,
            )
            for s in account.signals
            if s.signal_type in SIGNAL_RULES
        ],
        evidence=[EvidenceOut.model_validate(e) for e in account.evidence],
        why_now=build_why_now(account, success),
        latest_research=to_run_out(success) if success else None,
        last_research_attempt=to_run_out(attempt) if attempt else None,
    )

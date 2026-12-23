from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import DbSession, ExistingAccount
from app.schemas.account import AccountDetail, AccountSummary, ScoreOut
from app.schemas.evidence import EvidenceOut
from app.services import account_service
from app.services.pipeline_service import tracked_run
from app.services.scoring import analyze_account

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountSummary])
def list_accounts(
    db: DbSession,
    band: Literal["High", "Medium", "Low"] | None = None,
    signal_type: str | None = None,
    industry: str | None = None,
    q: str | None = Query(None, max_length=200, description="Company name or domain"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    return account_service.list_accounts(db, band, signal_type, industry, q, limit, offset)


@router.get("/{account_id}", response_model=AccountDetail)
def get_account(account: ExistingAccount):
    return account_service.account_detail(account)


@router.get("/{account_id}/evidence", response_model=list[EvidenceOut])
def get_evidence(account: ExistingAccount):
    return account.evidence


@router.post("/{account_id}/analyze", response_model=ScoreOut)
def analyze(account: ExistingAccount, db: DbSession):
    with tracked_run(db, "analysis", account.id) as run:
        run.records_received = 1
        result = analyze_account(db, account)
        run.records_updated = 1
    return result

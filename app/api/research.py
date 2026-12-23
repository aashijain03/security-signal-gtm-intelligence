from fastapi import APIRouter, HTTPException, Response

from app.api.deps import DbSession, ExistingAccount
from app.schemas.research import OutreachDraftOut, ResearchRunOut
from app.services import account_service
from app.services.research_service import run_research, to_run_out

router = APIRouter(prefix="/api/accounts", tags=["research"])


@router.post("/{account_id}/research", response_model=ResearchRunOut)
def research(account: ExistingAccount, db: DbSession, response: Response):
    result = run_research(db, account)
    if result.status == "failed":
        response.status_code = 502  # account data is preserved; the failure is recorded
    return result


@router.post("/{account_id}/outreach-draft", response_model=OutreachDraftOut)
def outreach_draft(account: ExistingAccount):
    """Return the draft from the latest successful research. Nothing is ever sent."""
    run = account_service.latest_successful(account)
    if run is None:
        raise HTTPException(409, "Run research for this account first.")
    research_run = to_run_out(run)
    return OutreachDraftOut(
        provider=research_run.provider,
        research_run_id=research_run.research_run_id,
        subject=research_run.result.outreach_draft.subject,
        body=research_run.result.outreach_draft.body,
    )

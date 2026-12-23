import hmac
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response

from app.api.deps import DbSession
from app.config import get_settings
from app.schemas.webhook import CompanyRecordIn, WebhookOut
from app.services.deduplication import upsert_record
from app.services.pipeline_service import tracked_run
from app.services.scoring import analyze_account

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


def verify_secret(x_webhook_secret: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().webhook_secret.get_secret_value()
    if not expected:
        # Fail closed: an unconfigured webhook must not be openly writable.
        raise HTTPException(503, "Webhook is disabled. Set WEBHOOK_SECRET to enable it.")
    if not hmac.compare_digest((x_webhook_secret or "").encode(), expected.encode()):
        logger.warning("webhook rejected: bad or missing secret")
        raise HTTPException(401, "Invalid or missing X-Webhook-Secret header.")


@router.post(
    "/accounts",
    response_model=WebhookOut,
    status_code=201,
    dependencies=[Depends(verify_secret)],
    responses={200: {"description": "Existing account updated or unchanged"}},
)
def receive_account(record: CompanyRecordIn, db: DbSession, response: Response):
    with tracked_run(db, "webhook") as run:
        run.records_received = 1
        result = upsert_record(db, record, "webhook_sender_supplied")
        analyze_account(db, result.account)
        run.account_id = result.account.id
        run.records_created = int(result.created)
        run.records_updated = int(result.updated)
        run.records_skipped = int(result.outcome == "unchanged")
    if not result.created:
        response.status_code = 200
    logger.info("webhook account=%s outcome=%s", result.account.id, result.outcome)
    return WebhookOut(
        account_id=result.account.id,
        outcome=result.outcome,
        evidence_created=result.evidence_created,
        duplicates_skipped=result.evidence_skipped,
        pipeline_run_id=run.id,
    )

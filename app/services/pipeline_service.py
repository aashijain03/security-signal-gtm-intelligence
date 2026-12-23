import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import utcnow
from app.models import PipelineRun

logger = logging.getLogger(__name__)


@contextmanager
def tracked_run(db: Session, run_type: str, account_id: int | None = None) -> Iterator[PipelineRun]:
    """Record a run. The record is committed first so failures stay visible."""
    run = PipelineRun(run_type=run_type, status="running", account_id=account_id)
    db.add(run)
    db.commit()
    try:
        yield run
    except Exception as exc:
        db.rollback()
        run.status = "failed"
        # Exception type only: messages can contain SQL parameters or payload data.
        run.error_summary = f"Unexpected error ({type(exc).__name__}). See server logs."
        run.completed_at = utcnow()
        db.commit()
        logger.exception("pipeline run %s (%s) failed", run.id, run_type)
        raise
    if run.status == "running":
        run.status = "success"
    run.completed_at = utcnow()
    db.commit()
    logger.info("pipeline run %s (%s) finished: %s", run.id, run_type, run.status)


def list_runs(db: Session, limit: int = 100) -> list[PipelineRun]:
    return list(db.scalars(select(PipelineRun).order_by(PipelineRun.id.desc()).limit(limit)))

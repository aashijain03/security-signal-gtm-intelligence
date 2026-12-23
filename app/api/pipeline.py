from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.schemas.account import PipelineRunOut
from app.services.pipeline_service import list_runs

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


@router.get("/runs", response_model=list[PipelineRunOut])
def runs(db: DbSession, limit: int = Query(100, ge=1, le=500)):
    return list_runs(db, limit)

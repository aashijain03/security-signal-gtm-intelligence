from fastapi import APIRouter, HTTPException, Query, UploadFile

from app.api.deps import DbSession
from app.config import get_settings
from app.schemas.account import ImportSummary
from app.services.csv_import import CSVError, import_csv, parse_csv, preview_import

router = APIRouter(prefix="/api/accounts", tags=["import"])


@router.post("/import", response_model=ImportSummary)
def import_accounts(
    file: UploadFile,
    db: DbSession,
    dry_run: bool = Query(False, description="Validate and count without saving"),
):
    content = file.file.read(get_settings().max_csv_bytes + 1)  # never read more than the limit
    try:
        parsed = parse_csv(content, file.filename or "")
    except CSVError as exc:
        raise HTTPException(400, str(exc)) from None
    return preview_import(db, parsed) if dry_run else import_csv(db, parsed)

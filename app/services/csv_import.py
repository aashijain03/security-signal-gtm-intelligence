import csv
import io
import logging
from dataclasses import dataclass, field

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.schemas.account import ImportRowError, ImportSummary
from app.schemas.webhook import CompanyRecordIn
from app.services.deduplication import upsert_record
from app.services.pipeline_service import tracked_run
from app.services.scoring import analyze_account

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ("company_name",)
ACCOUNT_COLUMNS = ("company_name", "domain", "industry", "description", "country", "employee_count")
EVIDENCE_COLUMNS = ("evidence_url", "evidence_text", "evidence_type", "evidence_date")
TEMPLATE_HEADER = ",".join(ACCOUNT_COLUMNS + EVIDENCE_COLUMNS + ("provenance",))


class CSVError(ValueError):
    """The file as a whole cannot be processed."""


@dataclass
class ParsedRow:
    row: int
    record: CompanyRecordIn
    provenance: str


@dataclass
class ParsedCSV:
    rows: list[ParsedRow] = field(default_factory=list)
    errors: list[ImportRowError] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.rows) + len(self.errors)


def _describe(error: ValidationError) -> list[str]:
    messages = []
    for item in error.errors():
        name = str(item["loc"][-1]) if item["loc"] else "row"
        name = "evidence_url" if name == "source_url" else name  # report the CSV column
        messages.append(f"{name}: {item['msg'].removeprefix('Value error, ')}")
    return messages


def _parse_row(row: dict[str, str]) -> tuple[CompanyRecordIn, str]:
    provenance = row.get("provenance", "").lower() or "csv_user_supplied"
    if provenance not in ("csv_user_supplied", "illustrative_sample"):
        raise ValueError("provenance: must be empty or 'illustrative_sample'")

    data: dict = {name: row.get(name, "") for name in ACCOUNT_COLUMNS}
    if any(row.get(name) for name in EVIDENCE_COLUMNS):
        if not row.get("evidence_text"):
            raise ValueError("evidence_text: required when other evidence columns are filled")
        data["evidence"] = [
            {
                "evidence_text": row["evidence_text"],
                "source_url": row.get("evidence_url"),
                "evidence_type": row.get("evidence_type"),
                "evidence_date": row.get("evidence_date"),
            }
        ]
    return CompanyRecordIn.model_validate(data), provenance


def parse_csv(content: bytes, filename: str) -> ParsedCSV:
    settings = get_settings()
    if not filename.lower().endswith(".csv"):
        raise CSVError("Only .csv files are accepted.")
    if len(content) > settings.max_csv_bytes:
        raise CSVError(f"File is larger than the {settings.max_csv_bytes // 1024} KB limit.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CSVError("File is not UTF-8 encoded. Re-save it as 'CSV UTF-8'.") from None
    if "\x00" in text:
        raise CSVError("File contains binary data.")

    reader = csv.reader(io.StringIO(text), strict=True)
    parsed = ParsedCSV()
    try:
        header = [column.strip().lower() for column in next(reader, [])]
        if not header:
            raise CSVError("File is empty.")
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing:
            raise CSVError(f"Missing required column(s): {', '.join(missing)}")
        if len(set(header)) != len(header):
            raise CSVError("Header contains duplicate column names.")

        for values in reader:
            if not any(v.strip() for v in values):
                continue
            number = reader.line_num
            if parsed.total >= settings.max_csv_rows:
                raise CSVError(f"File has more than {settings.max_csv_rows} rows.")
            if len(values) != len(header):
                message = f"expected {len(header)} columns but found {len(values)}"
                parsed.errors.append(ImportRowError(row=number, errors=[message]))
                continue
            row = dict(zip(header, (v.strip() for v in values)))
            try:
                record, provenance = _parse_row(row)
            except ValidationError as exc:
                parsed.errors.append(ImportRowError(row=number, errors=_describe(exc)))
            except ValueError as exc:
                parsed.errors.append(ImportRowError(row=number, errors=[str(exc)]))
            else:
                parsed.rows.append(ParsedRow(number, record, provenance))
    except csv.Error as exc:
        raise CSVError(f"Malformed CSV near line {reader.line_num}: {exc}") from None
    return parsed


def _apply(db: Session, parsed: ParsedCSV) -> tuple[ImportSummary, dict]:
    summary = ImportSummary(
        status="preview",
        rows_received=parsed.total,
        valid_rows=len(parsed.rows),
        invalid_rows=len(parsed.errors),
        row_errors=parsed.errors,
    )
    created: set[int] = set()
    updated: set[int] = set()
    touched: dict = {}
    for item in parsed.rows:
        result = upsert_record(db, item.record, item.provenance)
        account_id = result.account.id
        touched[account_id] = result.account
        if result.created:
            created.add(account_id)
        elif result.updated and account_id not in created:
            updated.add(account_id)
        summary.evidence_created += result.evidence_created
        summary.name_only_matches += int(result.name_only)
        if result.outcome == "unchanged":
            summary.duplicates_skipped += 1
    summary.accounts_created = len(created)
    summary.accounts_updated = len(updated)
    summary.importable_rows = summary.valid_rows - summary.duplicates_skipped
    return summary, touched


def preview_import(db: Session, parsed: ParsedCSV) -> ImportSummary:
    """Run the real import logic, then roll it back, so preview and import always agree."""
    try:
        summary, _ = _apply(db, parsed)
    finally:
        db.rollback()
    return summary


def import_csv(db: Session, parsed: ParsedCSV) -> ImportSummary:
    with tracked_run(db, "csv_import") as run:
        summary, touched = _apply(db, parsed)
        for account in touched.values():
            analyze_account(db, account)

        summary.status = (
            "success" if not parsed.errors else "partial" if parsed.rows else "failed"
        )
        run.status = summary.status
        run.records_received = summary.rows_received
        run.records_created = summary.accounts_created
        run.records_updated = summary.accounts_updated
        run.records_skipped = summary.duplicates_skipped + summary.invalid_rows
        if parsed.errors:
            run.error_summary = f"{len(parsed.errors)} invalid row(s): " + "; ".join(
                f"line {e.row}: {', '.join(e.errors)}" for e in parsed.errors[:5]
            )
    summary.pipeline_run_id = run.id
    return summary

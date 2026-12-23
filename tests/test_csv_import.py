import pytest

from app.models import Account, Evidence
from app.services.csv_import import CSVError, import_csv, parse_csv, preview_import
from tests.conftest import SAMPLE_CSV


def test_sample_imports(db):
    summary = import_csv(db, parse_csv(SAMPLE_CSV.read_bytes(), "sample.csv"))
    assert summary.status == "success"
    assert summary.invalid_rows == 0
    assert db.query(Account).count() == summary.accounts_created == 9
    assert db.query(Evidence).count() == summary.evidence_created == 13


def test_missing_required_column():
    with pytest.raises(CSVError, match="company_name"):
        parse_csv(b"domain\nexample.com\n", "a.csv")


@pytest.mark.parametrize(
    ("content", "filename"),
    [(b"company_name\nA\n", "a.txt"), (b"", "a.csv"), (b"\xff\xfe\x00", "a.csv")],
)
def test_unusable_files(content, filename):
    with pytest.raises(CSVError):
        parse_csv(content, filename)


def test_size_limit(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("MAX_CSV_BYTES", "10")
    get_settings.cache_clear()
    with pytest.raises(CSVError, match="limit"):
        parse_csv(b"company_name\nSomebody\n", "a.csv")


def test_invalid_rows_are_reported_not_dropped(db):
    content = (
        b"company_name,domain,employee_count,evidence_url,evidence_text,evidence_date\n"
        b"Good,good.example,12,,Fine text,2026-01-05\n"
        b",noname.example,,,,\n"
        b"BadCount,a.example,lots,,,\n"
        b"BadDate,b.example,,,Text,05/01/2026\n"
        b"BadUrl,c.example,,javascript:alert(1),Text,\n"
        b"NoText,d.example,,https://d.example/x,,\n"
        b"TooMany,e.example,,,,,extra\n"
    )
    parsed = parse_csv(content, "a.csv")
    summary = import_csv(db, parsed)
    assert summary.status == "partial"
    assert (summary.valid_rows, summary.invalid_rows, summary.rows_received) == (1, 6, 7)
    assert [e.row for e in summary.row_errors] == [3, 4, 5, 6, 7, 8]
    problems = " ".join(m for e in summary.row_errors for m in e.errors)
    for expected in ("company_name", "employee_count", "evidence_date", "evidence_url",
                     "evidence_text", "columns"):
        assert expected in problems
    assert db.query(Account).count() == 1


def test_preview_saves_nothing_and_matches_import(db):
    parsed = parse_csv(SAMPLE_CSV.read_bytes(), "sample.csv")
    preview = preview_import(db, parsed)
    assert db.query(Account).count() == 0
    result = import_csv(db, parsed)
    for name in ("accounts_created", "evidence_created", "duplicates_skipped", "importable_rows"):
        assert getattr(preview, name) == getattr(result, name)

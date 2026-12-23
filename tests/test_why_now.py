from app.services.why_now import build_why_now
from tests.helpers import make_account


def test_stale_evidence_is_called_out(db):
    account = make_account(db)
    account.evidence[0].source_date = __import__("datetime").date(2024, 1, 1)
    why = build_why_now(account, None)
    assert why.freshness == "stale" and "out of date" in why.summary


def test_no_signals_manufactures_no_urgency(db):
    why = build_why_now(make_account(db, texts=("We had a picnic.",)), None)
    assert why.freshness == "no_signals" and "no evidence-based reason" in why.summary

import pytest

from app.models import Signal
from app.services.scoring import analyze_account
from app.services.signal_detection import detect_signals
from tests.helpers import make_account


@pytest.mark.parametrize(
    ("text", "signal_type"),
    [
        ("Hiring a SECURITY ENGINEER now", "security_hiring"),
        ("We need a Privacy Officer", "security_hiring"),
        ("Pursuing ISO/IEC 27001", "compliance_mention"),
        ("Our SOC2 report", "compliance_mention"),
        ("Serving enterprise customers", "enterprise_expansion"),
        ("We are expanding into Europe", "geographic_expansion"),
        ("Closed a Series B", "funding_growth"),
    ],
)
def test_each_category(text, signal_type):
    assert signal_type in detect_signals(text)


def test_no_partial_word_matches():
    assert detect_signals("The GRCX series about SOC 20 meals") == {}


def test_matched_phrase_and_evidence_link_and_no_duplicates(db):
    account = make_account(db, texts=("Audit readiness matters, GDPR too.",))
    analyze_account(db, account)
    analyze_account(db, account)
    db.commit()
    signal = db.query(Signal).one()
    assert signal.matched_phrase == "Audit readiness"
    assert signal.evidence_id == account.evidence[0].id
    assert signal.points == 25

from app.services.scoring import calculate_score, priority_band
from app.services.signal_rules import SIGNAL_RULES
from tests.helpers import make_account


def test_breakdown_adds_up_and_is_deterministic():
    first = calculate_score(["security_hiring", "compliance_mention", "geographic_expansion"])
    second = calculate_score(["geographic_expansion", "compliance_mention", "security_hiring"])
    assert first == second
    assert first.score == sum(line.points for line in first.breakdown) == 65
    assert first.band == "Medium"


def test_bounds_and_bands(monkeypatch):
    assert calculate_score([]).score == 0
    assert calculate_score(SIGNAL_RULES).score == 95
    assert [priority_band(s) for s in (0, 39, 40, 69, 70, 100)] == [
        "Low", "Low", "Medium", "Medium", "High", "High"
    ]
    from app.services.signal_rules import SignalRule

    monkeypatch.setitem(SIGNAL_RULES, "extra", SignalRule("Extra", 50, ("x",)))
    capped = calculate_score(SIGNAL_RULES)
    assert capped.score == 100 == sum(line.points for line in capped.breakdown)


def test_repeated_evidence_does_not_inflate(db):
    account = make_account(
        db, texts=("Hiring a security engineer.", "Also hiring an information security lead.")
    )
    assert len(account.signals) == 2
    assert account.priority_score == 25

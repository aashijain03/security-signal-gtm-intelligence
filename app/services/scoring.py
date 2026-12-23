"""Deterministic score: each signal category counts once, however much evidence repeats it."""
from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.models import Account
from app.schemas.account import ScoreLine, ScoreOut
from app.services.signal_detection import sync_signals
from app.services.signal_rules import HIGH_THRESHOLD, MAX_SCORE, MEDIUM_THRESHOLD, SIGNAL_RULES


def priority_band(score: int) -> str:
    return "High" if score >= HIGH_THRESHOLD else "Medium" if score >= MEDIUM_THRESHOLD else "Low"


def calculate_score(signal_types: Iterable[str]) -> ScoreOut:
    present = set(signal_types)
    lines = [
        ScoreLine(signal_type=name, label=rule.label, points=rule.points)
        for name, rule in SIGNAL_RULES.items()
        if name in present
    ]
    raw = sum(line.points for line in lines)
    score = max(0, min(MAX_SCORE, raw))
    if score != raw:  # keep the breakdown adding up if rules are reconfigured
        lines.append(ScoreLine(signal_type="cap", label="Capped to range", points=score - raw))
    return ScoreOut(score=score, band=priority_band(score), breakdown=lines)


def analyze_account(db: Session, account: Account) -> ScoreOut:
    """Detect signals and store the score. Does not commit."""
    sync_signals(db, account)
    result = calculate_score(s.signal_type for s in account.signals)
    account.priority_score, account.priority_band = result.score, result.band
    db.flush()
    return result

import logging
import re

from sqlalchemy.orm import Session

from app.models import Account, Signal
from app.services.signal_rules import SIGNAL_RULES

logger = logging.getLogger(__name__)

# Lookarounds rather than \b so that "GRC" does not match inside a longer word.
_COMPILED = {
    name: re.compile(rf"(?<!\w)(?:{'|'.join(rule.patterns)})(?!\w)", re.IGNORECASE)
    for name, rule in SIGNAL_RULES.items()
}


def detect_signals(text: str) -> dict[str, str]:
    """Return {signal_type: first matched phrase} for one piece of text."""
    found = {}
    for name, pattern in _COMPILED.items():
        match = pattern.search(text)
        if match:
            found[name] = match.group(0)
    return found


def sync_signals(db: Session, account: Account) -> int:
    """Make stored signals match the current rules. Safe to run repeatedly."""
    wanted = {
        (evidence.id, signal_type): (evidence, phrase)
        for evidence in account.evidence
        for signal_type, phrase in detect_signals(evidence.evidence_text).items()
    }
    current = {(s.evidence_id, s.signal_type): s for s in account.signals}

    for key, signal in current.items():
        if key not in wanted:
            account.signals.remove(signal)
    for key, (evidence, phrase) in wanted.items():
        points = SIGNAL_RULES[key[1]].points
        signal = current.get(key)
        if signal is None:
            account.signals.append(
                Signal(evidence=evidence, evidence_id=evidence.id, signal_type=key[1],
                       matched_phrase=phrase, points=points)
            )
        else:
            signal.matched_phrase, signal.points = phrase, points
    db.flush()
    return len(wanted)

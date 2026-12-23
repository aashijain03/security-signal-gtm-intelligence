"""The 'Why might this account deserve attention now?' answer. Deterministic, no model call."""
from datetime import date

from app.config import get_settings
from app.models import Account, ResearchRun
from app.schemas.account import WhyNow
from app.services.research_service import STANDARD_UNKNOWNS
from app.services.signal_rules import SIGNAL_RULES


def build_why_now(account: Account, research: ResearchRun | None, today: date | None = None) -> WhyNow:
    today = today or date.today()
    stale_after = get_settings().stale_after_days
    types = [t for t in SIGNAL_RULES if any(s.signal_type == t for s in account.signals)]
    dates = [s.evidence.source_date for s in account.signals if s.evidence.source_date]
    newest = max(dates, default=None)

    if not types:
        freshness = "no_signals"
        summary = (
            "No potential buying signals were detected in the supplied evidence, so there is "
            "no evidence-based reason to prioritise this account now."
            if account.evidence else
            "No evidence has been supplied for this account, so nothing can be concluded."
        )
        next_step = "Gather recent public evidence (job posts, trust page, announcements)."
    else:
        names = ", ".join(SIGNAL_RULES[t].label.lower() for t in types)
        if newest is None:
            freshness = "undated"
            timing = "The supporting evidence is undated, so its timeliness is unknown."
        elif (today - newest).days > stale_after:
            freshness = "stale"
            timing = (
                f"The newest supporting evidence is from {newest}, more than {stale_after} days "
                "ago. It may be out of date; verify before acting."
            )
        else:
            freshness = "recent"
            timing = f"The newest supporting evidence is dated {newest}."
        summary = (
            f"This account may be worth researching because the supplied evidence indicates "
            f"{names}. {timing} Priority score: {account.priority_score}/100 "
            f"({account.priority_band})."
        )
        next_step = "Verify the cited evidence and look for a public trust or security page."

    unknowns = list(STANDARD_UNKNOWNS)
    outdated = False
    if research and research.structured_result_json:
        unknowns = research.structured_result_json["unknowns"]
        next_step = research.structured_result_json["recommended_next_action"]["action"]
        outdated = any(e.created_at > research.created_at for e in account.evidence)

    return WhyNow(
        summary=summary,
        freshness=freshness,
        newest_signal_date=newest,
        unknowns=unknowns,
        next_step=next_step,
        last_researched_at=account.last_researched_at,
        research_outdated=outdated,
    )

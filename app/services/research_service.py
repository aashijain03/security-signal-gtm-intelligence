import logging

import anthropic
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import utcnow
from app.models import Account, ResearchRun
from app.schemas.research import (
    Inference, NextAction, OutreachDraft, PainPoint, ResearchResult, ResearchRunOut, VerifiedFact,
)
from app.services.anthropic_client import (
    OutputValidationError, ResearchError, build_client, request_research,
)
from app.services.pipeline_service import tracked_run
from app.services.scoring import analyze_account
from app.services.signal_rules import SIGNAL_RULES
from app.utils.text_hashing import collapse

logger = logging.getLogger(__name__)

MAX_EVIDENCE_PER_REQUEST = 50
STANDARD_UNKNOWNS = [
    "Whether the company is actively buying or evaluating any compliance tooling is unknown.",
    "Which certifications the company already holds is unknown unless stated in the evidence.",
    "Budget, timeline and decision makers are unknown.",
]
SOURCE_NOUNS = {
    "job_posting": "job posting",
    "press_release": "press release",
    "company_blog": "company blog post",
    "trust_page": "trust page",
    "news": "news item",
}
# How the demo draft refers to a signal. Deliberately vague: a keyword match proves little.
OUTREACH_TOPICS = {
    "security_hiring": "hiring for security or compliance roles",
    "compliance_mention": "security or compliance standards",
    "enterprise_expansion": "serving enterprise customers",
    "geographic_expansion": "expanding into new markets",
    "funding_growth": "funding and growth",
}
PAIN_POINTS = {
    "security_hiring": "Security or compliance work may currently depend on limited staff.",
    "compliance_mention": "Preparing and maintaining compliance evidence may take team time.",
    "enterprise_expansion": "Larger customers may ask for security assurances during procurement.",
    "geographic_expansion": "Entering a new market may raise new data-protection questions.",
    "funding_growth": "Growth may outpace existing internal processes.",
}


def evidence_ref(evidence_id: int) -> str:
    return f"ev-{evidence_id}"


def selected_evidence(account: Account) -> list:
    """Most recent evidence first, capped to keep requests bounded."""
    ordered = sorted(
        account.evidence,
        key=lambda e: (e.source_date is not None, e.source_date or e.retrieved_at.date(), e.id),
        reverse=True,
    )
    return ordered[:MAX_EVIDENCE_PER_REQUEST]


def build_payload(account: Account) -> dict:
    """Everything sent to Claude: this account only, no secrets."""
    return {
        "company": {
            "name": account.company_name,
            "domain": account.normalized_domain,
            "industry": account.industry,
            "description": account.description,
        },
        "detected_signals": [
            {"type": s.signal_type, "matched_phrase": s.matched_phrase,
             "evidence_id": evidence_ref(s.evidence_id)}
            for s in account.signals
        ],
        "priority_score": {
            "total": account.priority_score,
            "breakdown": {
                name: rule.points for name, rule in SIGNAL_RULES.items()
                if any(s.signal_type == name for s in account.signals)
            },
        },
        "evidence": [
            {"id": evidence_ref(e.id), "type": e.evidence_type,
             "source_date": e.source_date.isoformat() if e.source_date else None,
             "provenance": e.provenance, "source_url": e.source_url, "text": e.evidence_text}
            for e in selected_evidence(account)
        ],
    }


def validate_result(result: ResearchResult, evidence_texts: dict[str, str]) -> None:
    """Reject citations to other accounts' evidence and quotes that are not really there."""
    cited = [
        *result.verified_facts, *result.inferences, *result.potential_pain_points,
        result.recommended_next_action,
    ]
    unknown = sorted({ref for item in cited for ref in item.evidence_ids} - set(evidence_texts))
    if unknown:
        raise OutputValidationError(
            f"Output cited evidence that does not belong to this account: {', '.join(unknown[:5])}"
        )
    for fact in result.verified_facts:
        quote = collapse(fact.supporting_quote).strip(" \"'.")
        if not quote or not any(quote in collapse(evidence_texts[r]) for r in fact.evidence_ids):
            raise OutputValidationError("A fact's supporting quote is not in its cited evidence.")


def demo_research(account: Account) -> ResearchResult:
    """Deterministic template output. No model is called."""
    name = account.company_name
    evidence = selected_evidence(account)
    by_type: dict[str, list[str]] = {}
    for signal in account.signals:
        by_type.setdefault(signal.signal_type, []).append(evidence_ref(signal.evidence_id))
    signal_ids = {s.evidence_id for s in account.signals}

    facts = []
    for item in [e for e in evidence if e.id in signal_ids] or evidence:
        dated = f"dated {item.source_date}" if item.source_date else "undated"
        snippet = item.evidence_text[:200]
        facts.append(
            VerifiedFact(
                claim=f"A supplied {SOURCE_NOUNS.get(item.evidence_type, 'source')} ({dated}) states: "
                f"\u201c{snippet}\u201d",
                evidence_ids=[evidence_ref(item.id)],
                supporting_quote=snippet,
            )
        )

    labels = [SIGNAL_RULES[t].label.lower() for t in SIGNAL_RULES if t in by_type]
    summary = (
        f"{len(evidence)} evidence record(s) were supplied for {name}. "
        + (f"Potential signals detected: {', '.join(labels)}." if labels
           else "No potential buying signals were detected.")
    )
    if labels:
        first = next(t for t in SIGNAL_RULES if t in by_type)
        action = NextAction(
            action="Open the cited sources, confirm they are current, then look for a public "
            "trust or security page.",
            reason=f"The strongest detected signal is {SIGNAL_RULES[first].label.lower()}; "
            "it should be confirmed before any outreach.",
            evidence_ids=by_type[first],
        )
        body = (
            f"Hello,\n\nI came across a mention of {name} in connection with "
            f"{OUTREACH_TOPICS[first]}. If security or compliance work is on your agenda, would a "
            "short conversation be useful? If not, no problem at all.\n\nBest regards"
        )
    else:
        action = NextAction(
            action="Gather more public evidence before spending time on outreach.",
            reason="The supplied evidence contains no detected signals.",
            evidence_ids=[],
        )
        body = (
            f"Hello,\n\nI am looking into {name} and would like to understand whether security "
            "or compliance is currently a topic for you.\n\nBest regards"
        )

    return ResearchResult(
        company_summary=summary,
        verified_facts=facts,
        inferences=[
            Inference(
                claim=PAIN_POINTS[t],
                reasoning=f"Keyword match for {SIGNAL_RULES[t].label.lower()}. This is a rule-based "
                "interpretation, not a confirmed need.",
                evidence_ids=ids,
            )
            for t, ids in by_type.items()
        ],
        unknowns=list(STANDARD_UNKNOWNS),
        potential_pain_points=[
            PainPoint(pain_point=PAIN_POINTS[t], evidence_ids=ids, confidence="low")
            for t, ids in by_type.items()
        ],
        recommended_next_action=action,
        outreach_draft=OutreachDraft(subject=f"Question for {name}", body=body),
    )


def to_run_out(run: ResearchRun) -> ResearchRunOut:
    return ResearchRunOut(
        research_run_id=run.id,
        account_id=run.account_id,
        provider=run.provider,
        model_name=run.model_name,
        status=run.status,
        result=ResearchResult.model_validate(run.structured_result_json)
        if run.structured_result_json else None,
        error_message=run.error_message,
        created_at=run.created_at,
        completed_at=run.completed_at,
    )


def _live_result(
    account: Account, settings: Settings, client: anthropic.Anthropic | None
) -> tuple[ResearchResult, str]:
    payload = build_payload(account)
    texts = {item["id"]: item["text"] for item in payload["evidence"]}
    client = client or build_client(settings)
    attempts = max(1, settings.anthropic_output_attempts)
    for attempt in range(1, attempts + 1):
        try:
            result, model = request_research(client, settings, payload)
            validate_result(result, texts)
            return result, model
        except OutputValidationError as exc:
            logger.warning("research output rejected (attempt %s/%s): %s", attempt, attempts, exc)
            if attempt == attempts:
                raise
    raise AssertionError("unreachable")


def run_research(
    db: Session, account: Account, client: anthropic.Anthropic | None = None
) -> ResearchRunOut:
    """Research one account. A failure is recorded; account data is never touched by it."""
    settings = get_settings()
    live = settings.live_research_enabled
    with tracked_run(db, "ai_research", account.id) as pipeline:
        pipeline.records_received = 1
        analyze_account(db, account)
        run = ResearchRun(
            account_id=account.id,
            provider="anthropic" if live else "demo",
            model_name=settings.anthropic_model if live else None,
            status="running",
        )
        account.research_runs.append(run)
        db.commit()  # visible as running, and no write lock held during the API call

        try:
            if not account.evidence:
                run.status = "insufficient_evidence"
                run.error_message = "No evidence has been supplied for this account."
            else:
                if live:
                    result, run.model_name = _live_result(account, settings, client)
                else:
                    result = demo_research(account)
                    validate_result(
                        result, {evidence_ref(e.id): e.evidence_text for e in account.evidence}
                    )
                omitted = len(account.evidence) - MAX_EVIDENCE_PER_REQUEST
                if omitted > 0:
                    result.unknowns.append(f"{omitted} older evidence record(s) were not analysed.")
                run.status = "success"
                run.company_summary = result.company_summary
                run.structured_result_json = result.model_dump(mode="json")
                account.last_researched_at = utcnow()
                pipeline.records_created = 1
        except ResearchError as exc:
            run.status, run.error_message = "failed", str(exc)
        except Exception as exc:
            logger.exception("unexpected research failure for account %s", account.id)
            run.status = "failed"
            run.error_message = f"Unexpected error ({type(exc).__name__}). See server logs."

        run.completed_at = utcnow()
        if run.status != "success":
            # Having nothing to analyse is not a failure, and retrying it would not help.
            pipeline.status = "failed" if run.status == "failed" else "partial"
            pipeline.error_summary = run.error_message
    return to_run_out(run)

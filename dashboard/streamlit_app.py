import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.models import ResearchRun  # noqa: E402
from app.services import account_service  # noqa: E402
from app.services.csv_import import (  # noqa: E402
    TEMPLATE_HEADER, CSVError, import_csv, parse_csv, preview_import,
)
from app.services.pipeline_service import list_runs  # noqa: E402
from app.services.research_service import run_research  # noqa: E402
from app.services.signal_rules import SIGNAL_RULES  # noqa: E402
from app.utils.logging import setup_logging  # noqa: E402
from dashboard.components.account_table import account_table  # noqa: E402
from dashboard.components.evidence_view import evidence_view  # noqa: E402
from dashboard.components.safe import md  # noqa: E402
from dashboard.components.score_breakdown import score_breakdown  # noqa: E402

SAMPLE_CSV = ROOT / "data" / "sample_companies.csv"
ILLUSTRATIVE_BANNER = (
    "Illustrative data: these companies and evidence snippets are fictional demonstration "
    "records, not real public statements."
)


def signal_chart(counts: pd.DataFrame) -> None:
    chart = (
        alt.Chart(counts)
        .mark_bar(color="#0F766E")
        .encode(
            x=alt.X("Accounts:Q", axis=alt.Axis(tickMinStep=1, format="d")),
            y=alt.Y("Signal:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
            tooltip=["Signal", "Accounts"],
        )
        .properties(height=220)
    )
    st.altair_chart(chart, width="stretch")


def overview_page() -> None:
    st.title("Security Signal")
    st.caption("Know which account deserves attention — and why.")
    with SessionLocal() as db:
        everything = account_service.list_accounts(db, limit=10_000)
        if not everything:
            st.info("No accounts yet. Upload a CSV to get started.")
            st.page_link(PAGES["import"], label="Go to Import data")
            return
        statuses = [r.status for r in db.query(ResearchRun.status)]

        if any(a.is_illustrative for a in everything):
            st.warning(ILLUSTRATIVE_BANNER)
        cols = st.columns(5)
        cols[0].metric("Accounts", len(everything))
        cols[1].metric("High priority", sum(a.priority_band == "High" for a in everything))
        cols[2].metric("With signals", sum(bool(a.signal_types) for a in everything))
        cols[3].metric("Research succeeded", statuses.count("success"))
        cols[4].metric("Research failed", statuses.count("failed"))

        st.subheader("Accounts per potential signal")
        signal_chart(
            pd.DataFrame(
                {
                    "Signal": [r.label for r in SIGNAL_RULES.values()],
                    "Accounts": [sum(t in a.signal_types for a in everything) for t in SIGNAL_RULES],
                }
            )
        )

        st.subheader("Account priority")
        f1, f2, f3, f4 = st.columns(4)
        band = f1.selectbox("Priority band", ["All", "High", "Medium", "Low"])
        signal = f2.selectbox(
            "Signal type", ["All", *SIGNAL_RULES],
            format_func=lambda t: t if t == "All" else SIGNAL_RULES[t].label,
        )
        industry = f3.selectbox(
            "Industry", ["All", *sorted({a.industry for a in everything if a.industry})]
        )
        search = f4.text_input("Search company or domain")
        filtered = account_service.list_accounts(
            db,
            band=None if band == "All" else band,
            signal_type=None if signal == "All" else signal,
            industry=None if industry == "All" else industry,
            search=search or None,
            limit=10_000,
        )
    if not filtered:
        st.info("No accounts match these filters.")
        return
    account_table(filtered)
    names = {a.id: f"{a.company_name} ({a.domain or 'no domain'})" for a in filtered}
    chosen = st.selectbox("Account to open", list(names), format_func=names.get)
    if st.button("Open account", type="primary"):
        st.session_state.account_id = chosen
        st.session_state.pop("account_pick", None)
        st.switch_page(PAGES["account"])


def import_page() -> None:
    st.title("Import data")
    st.markdown(
        "Required column: `company_name`. Recommended: `domain` (needed for reliable "
        "deduplication). Optional: `industry`, `description`, `country`, `employee_count`, "
        "`evidence_url`, `evidence_text`, `evidence_type` (job_posting, press_release, "
        "company_blog, trust_page, news, other), `evidence_date` (YYYY-MM-DD). "
        "Use one row per piece of evidence."
    )
    c1, c2, _ = st.columns([1, 1, 2])
    c1.download_button("Download blank template", TEMPLATE_HEADER + "\n", "template.csv", "text/csv")
    c2.download_button(
        "Download illustrative sample", SAMPLE_CSV.read_bytes(), SAMPLE_CSV.name, "text/csv"
    )

    upload = st.file_uploader("Company CSV", type=["csv"])
    use_sample = st.toggle("Use the bundled illustrative sample instead")
    if use_sample:
        content, filename = SAMPLE_CSV.read_bytes(), SAMPLE_CSV.name
    elif upload:
        content, filename = upload.getvalue(), upload.name
    else:
        return

    try:
        parsed = parse_csv(content, filename)
    except CSVError as exc:
        st.error(str(exc))
        return

    with SessionLocal() as db:
        preview = preview_import(db, parsed)
    st.subheader("Preview")
    if parsed.rows:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Line": r.row,
                        "Company": r.record.company_name,
                        "Domain": r.record.domain,
                        "Evidence": r.record.evidence[0].evidence_text if r.record.evidence else None,
                    }
                    for r in parsed.rows[:50]
                ]
            ),
            hide_index=True,
            width="stretch",
        )
    cols = st.columns(4)
    cols[0].metric("Valid rows", preview.valid_rows)
    cols[1].metric("Invalid rows", preview.invalid_rows)
    cols[2].metric("Duplicate rows", preview.duplicates_skipped)
    cols[3].metric("Importable rows", preview.importable_rows)
    if preview.name_only_matches:
        st.caption(
            f"{preview.name_only_matches} row(s) have no domain and are matched by company name "
            "only, which is less reliable."
        )
    if preview.row_errors:
        st.error("Invalid rows will not be imported:")
        st.dataframe(
            pd.DataFrame(
                [{"Line": e.row, "Problem": "; ".join(e.errors)} for e in preview.row_errors]
            ),
            hide_index=True,
            width="stretch",
        )

    if st.button("Confirm import", type="primary", disabled=not parsed.rows):
        with st.spinner("Importing and analysing..."), SessionLocal() as db:
            result = import_csv(db, parsed)
        st.success(
            f"Import {result.status}: {result.accounts_created} accounts created, "
            f"{result.accounts_updated} updated, {result.evidence_created} evidence records added, "
            f"{result.duplicates_skipped} duplicate rows skipped, {result.invalid_rows} invalid."
        )


def show_research(account) -> None:
    attempt, research = account.last_research_attempt, account.latest_research
    if attempt and attempt.status == "failed":
        st.error(
            "Research failed. Your account data has been preserved. Check the error and retry. "
            f"({md(attempt.error_message)})"
        )
    elif attempt and attempt.status == "insufficient_evidence":
        st.info("Insufficient evidence: add evidence before generating research.")
    if research is None:
        if not attempt or attempt.status != "insufficient_evidence":
            st.info("No research yet.")
        return

    result = research.result
    source = (
        f"Claude ({research.model_name})" if research.provider == "anthropic"
        else "Demo mode (rule-based template, Claude was not called)"
    )
    st.caption(f"{source} · {research.completed_at:%Y-%m-%d %H:%M} UTC")
    st.markdown(f"**Summary:** {md(result.company_summary)}")

    st.markdown("#### Evidence-backed facts")
    st.caption("What the supplied sources state. The sources themselves are not verified.")
    for fact in result.verified_facts:
        st.markdown(f"- {md(fact.claim)}  `{', '.join(fact.evidence_ids)}`")
    if not result.verified_facts:
        st.write("None.")

    st.markdown("#### Inferences")
    for item in result.inferences:
        st.markdown(
            f"- **Inference:** {md(item.claim)} — _{md(item.reasoning)}_  "
            f"`{', '.join(item.evidence_ids)}`"
        )
    if not result.inferences:
        st.write("None.")

    st.markdown("#### Unknowns")
    for item in result.unknowns:
        st.markdown(f"- **Unknown:** {md(item)}")

    st.markdown("#### Potential pain points")
    for item in result.potential_pain_points:
        st.markdown(
            f"- {md(item.pain_point)} (confidence: {item.confidence})  "
            f"`{', '.join(item.evidence_ids)}`"
        )
    if not result.potential_pain_points:
        st.write("None.")

    st.markdown("#### Suggested next action")
    action = result.recommended_next_action
    st.markdown(f"{md(action.action)}")
    st.caption(md(action.reason))

    st.markdown("#### Outreach draft")
    st.warning("AI-generated draft — review before use. Nothing is sent from this application.")
    key = f"draft-{research.research_run_id}"
    subject = st.text_input("Subject", result.outreach_draft.subject, key=f"{key}-subject")
    body = st.text_area("Body", result.outreach_draft.body, height=200, key=f"{key}-body")
    st.caption("Copy the edited draft with the icon on the box below.")
    st.code(f"Subject: {subject}\n\n{body}", language=None, wrap_lines=True)


def account_page() -> None:
    st.title("Account intelligence")
    settings = get_settings()
    with SessionLocal() as db:
        accounts = account_service.list_accounts(db, limit=10_000)
        if not accounts:
            st.info("No accounts yet. Upload a CSV to get started.")
            return
        names = {a.id: f"{a.company_name} ({a.domain or 'no domain'})" for a in accounts}
        ids = list(names)
        # A stable key matters: computing `index` from the last choice gives the widget a new
        # identity on the next run, which silently discards the user's next selection.
        if st.session_state.get("account_pick") not in names:
            saved = st.session_state.get("account_id")
            st.session_state.account_pick = saved if saved in names else ids[0]
        chosen = st.selectbox("Account", ids, format_func=names.get, key="account_pick")
        st.session_state.account_id = chosen
        record = account_service.get_account(db, chosen)
        account = account_service.account_detail(record)

    if account.is_illustrative:
        st.warning(ILLUSTRATIVE_BANNER)
    st.header(md(account.company_name))
    meta = [account.domain, account.industry, account.country]
    if account.employee_count is not None:
        meta.append(f"{account.employee_count} employees")
    st.caption(md(" · ".join(m for m in meta if m)) or "No metadata supplied.")
    if account.description:
        st.text(account.description)

    why = account.why_now
    with st.container(border=True):
        st.subheader("Why now?")
        st.markdown(md(why.summary))
        st.markdown(f"**Recommended next step:** {md(why.next_step)}")
        st.markdown("**Known unknowns:** " + md(" ".join(why.unknowns[:3])))
        researched = (
            f"{why.last_researched_at:%Y-%m-%d %H:%M} UTC" if why.last_researched_at else "never"
        )
        st.caption(f"Evidence freshness: {why.freshness.replace('_', ' ')} · Last research: {researched}")
        if why.research_outdated:
            st.caption("New evidence has been added since the last research. Regenerate it.")

    left, right = st.columns([1, 2])
    with left:
        score_breakdown(account.score)
    with right:
        st.subheader("Evidence and potential signals")
        if account.evidence and not account.signals:
            st.info("No buying signals detected from the supplied evidence.")
        evidence_view(account)

    st.divider()
    st.subheader("AI research")
    if not settings.live_research_enabled:
        st.info(
            "Claude API key not configured. You can still use import, signal detection, "
            "scoring, and demo mode."
        )
    attempt = account.last_research_attempt
    if attempt and attempt.status == "failed":
        label = "Retry research"
    else:
        label = "Regenerate research" if account.latest_research else "Generate research"
    if not settings.live_research_enabled:
        label += " (demo)"
    if st.button(label, type="primary"):
        with st.spinner("Researching..."), SessionLocal() as db:
            run_research(db, account_service.get_account(db, chosen))
        st.rerun()
    show_research(account)


def pipeline_page() -> None:
    st.title("Pipeline activity")
    with SessionLocal() as db:
        runs = list_runs(db)
        if not runs:
            st.info("No pipeline runs yet.")
            return
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Run": r.id,
                        "Type": r.run_type,
                        "Status": r.status,
                        "Started (UTC)": r.started_at,
                        "Ended (UTC)": r.completed_at,
                        "Processed": r.records_received,
                        "Created": r.records_created,
                        "Updated": r.records_updated,
                        "Skipped": r.records_skipped,
                        "Error summary": r.error_summary or "",
                    }
                    for r in runs
                ]
            ),
            hide_index=True,
            width="stretch",
        )

        # Only research is retried: it is safe to repeat and needs no original payload.
        latest: dict[int, str] = {}
        for run in runs:  # newest first
            if run.run_type == "ai_research" and run.account_id is not None:
                latest.setdefault(run.account_id, run.status)
        failed = [account_id for account_id, status in latest.items() if status == "failed"]
        for account_id in failed:
            account = account_service.get_account(db, account_id)
            if account and st.button(
                f"Retry research for {account.company_name}", key=f"retry-{account_id}"
            ):
                with st.spinner("Researching..."):
                    run_research(db, account)
                st.rerun()


st.set_page_config(page_title="Security Signal", page_icon="🛡️", layout="wide")
setup_logging()
init_db()
PAGES = {
    "overview": st.Page(overview_page, title="Overview", url_path="overview", default=True),
    "import": st.Page(import_page, title="Import data", url_path="import"),
    "account": st.Page(account_page, title="Account intelligence", url_path="account"),
    "pipeline": st.Page(pipeline_page, title="Pipeline activity", url_path="pipeline"),
}
current_page = st.navigation(list(PAGES.values()))
st.sidebar.caption("Independent portfolio demonstration. Not an official Secfix product.")
current_page.run()

import streamlit as st

from app.schemas.account import AccountDetail
from app.services.deduplication import PROVENANCE_LABELS
from dashboard.components.safe import md


def evidence_view(account: AccountDetail) -> None:
    if not account.evidence:
        st.info("No evidence has been supplied for this account.")
        return
    for item in account.evidence:
        with st.container(border=True):
            st.markdown(
                f"**ev\\-{item.id}** · {md(item.evidence_type.replace('_', ' '))} · "
                f"{item.source_date or 'undated'}"
            )
            st.text(item.evidence_text)
            matches = [s for s in account.signals if s.evidence_id == item.id]
            for signal in matches:
                st.markdown(
                    f":blue[Potential signal] {md(signal.label)} — matched "
                    f"“{md(signal.matched_phrase)}”"
                )
            st.caption(
                f"{PROVENANCE_LABELS.get(item.provenance, item.provenance)} · imported "
                f"{item.retrieved_at:%Y-%m-%d} · not independently verified"
            )
            if item.source_url:
                st.link_button("Open source", item.source_url)
            else:
                st.caption("No source URL supplied.")

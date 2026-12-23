import streamlit as st

from app.schemas.account import ScoreOut

BAND_COLOURS = {"High": "green", "Medium": "orange", "Low": "gray"}

def score_breakdown(score: ScoreOut) -> None:
    st.metric("Priority score", f"{score.score}/100")
    st.badge(f"{score.band} priority", color=BAND_COLOURS[score.band])
    for line in score.breakdown:
        st.markdown(f"- {line.label}: **{line.points:+d}**")
    if not score.breakdown:
        st.caption("No signal categories matched.")
    st.caption(
        "Prototype rule weights, not validated against sales conversion data. "
        "This is not a purchase probability."
    )

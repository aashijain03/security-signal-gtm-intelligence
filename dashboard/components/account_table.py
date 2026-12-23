import pandas as pd
import streamlit as st

from app.schemas.account import AccountSummary
from app.services.signal_rules import SIGNAL_RULES


def account_table(accounts: list[AccountSummary]) -> None:
    frame = pd.DataFrame(
        [
            {
                "Company": a.company_name,
                "Domain": a.domain or "—",
                "Industry": a.industry or "—",
                "Priority score": a.priority_score,
                "Priority band": a.priority_band,
                "Detected signals": ", ".join(
                    SIGNAL_RULES[t].short_label or SIGNAL_RULES[t].label for t in a.signal_types
                ) or "None",
                "Last researched": a.last_researched_at.strftime("%Y-%m-%d")
                if a.last_researched_at else "Never",
                "Data": "Illustrative" if a.is_illustrative else "Supplied",
            }
            for a in accounts
        ]
    )
    # The page banner already covers this unless illustrative and supplied records are mixed.
    if frame["Data"].nunique() == 1:
        frame = frame.drop(columns="Data")
    st.dataframe(
        frame,
        hide_index=True,
        width="stretch",
        column_config={
            "Priority score": st.column_config.ProgressColumn(
                "Priority score", min_value=0, max_value=100, format="%d", width=110
            ),
            "Priority band": st.column_config.TextColumn("Band", width="small"),
            "Last researched": st.column_config.TextColumn("Researched"),
            "Detected signals": st.column_config.TextColumn(width="medium"),
        },
    )

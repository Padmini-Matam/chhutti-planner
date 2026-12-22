"""Welcome screen for new sessions."""

from datetime import date
from pathlib import Path

import streamlit as st

from chhutti.ui.setup import load_sample


def render_welcome(rule_dir: Path, today: date) -> None:
    """Introduce the planner and point to the existing setup flow."""
    st.markdown(
        """<div class="ch-illustration">
        <svg viewBox="0 0 180 120" width="180" height="120" role="img"
             aria-label="Calendar and books illustration">
          <rect x="23" y="20" width="113" height="85" rx="12" fill="#0F766E"/>
          <rect x="30" y="28" width="99" height="69" rx="8" fill="#FFFFFF"/>
          <path d="M30 45h99M49 14v23M111 14v23" stroke="#005C55" stroke-width="5"/>
          <path d="m59 72 12 11 27-28" fill="none" stroke="#0F766E" stroke-width="6"/>
          <rect x="122" y="72" width="34" height="10" rx="3" fill="#005C55"/>
          <rect x="126" y="84" width="36" height="10" rx="3" fill="#80D5CB"/>
        </svg>
        </div><div class="ch-welcome">
        <h2>Can I take leave without falling short?</h2>
        <p>Plan your leave around your timetable and your college's attendance rules.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    with st.container(key="welcome-actions"):
        first, second = st.columns(2)
        with first:
            if st.button("Set up my semester", type="primary", width="stretch"):
                st.session_state.pending_navigation = "Setup"
                st.rerun()
        with second:
            if st.button("Try a sample", width="stretch"):
                load_sample(rule_dir, today)

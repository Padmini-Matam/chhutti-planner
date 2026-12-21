"""Welcome screen for new sessions."""

import streamlit as st


def render_welcome() -> None:
    """Introduce the planner and point to the existing setup flow."""
    st.markdown(
        """<div class="ch-card">
        <svg viewBox="0 0 120 90" width="120" height="90" role="img"
             aria-label="Calendar with a check mark">
          <rect x="12" y="15" width="96" height="66" rx="12" fill="#C5E6E1"/>
          <path d="M12 36h96M38 10v16M82 10v16" stroke="#005C55" stroke-width="5"/>
          <path d="m42 59 11 10 25-26" fill="none" stroke="#005C55" stroke-width="6"/>
        </svg>
        <h2>Can I take leave without falling short?</h2>
        <p>Plan around your timetable and your college's attendance rules.</p>
        <p>Choose Setup above to get started or try the made-up sample.</p>
        </div>""",
        unsafe_allow_html=True,
    )

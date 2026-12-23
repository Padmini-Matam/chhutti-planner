"""Welcome screen for new sessions."""

from datetime import date
from pathlib import Path

import streamlit as st

from chhutti.ui._session import confirm_sample_replacement
from chhutti.ui.setup import load_sample


def render_welcome(rule_dir: Path, today: date) -> None:
    """Introduce the planner and point to the existing setup flow."""
    st.markdown(
        """<div class="ch-illustration">
        <svg viewBox="0 0 220 130" width="220" height="130" role="img"
             aria-label="Calendar, travel case and leaves illustration">
          <ellipse cx="110" cy="116" rx="91" ry="8" fill="#D9E5E2"/>
          <path d="M160 110q12-30 40-45M170 96q20 1 28-13M177 89q0-17 12-24"
            fill="none" stroke="#0F766E" stroke-width="3" stroke-linecap="round"/>
          <rect x="24" y="24" width="130" height="87" rx="12" fill="#0F766E"/>
          <rect x="30" y="30" width="118" height="74" rx="8" fill="#FFFFFF"/>
          <path d="M30 49h118M48 18v22M72 18v22M96 18v22M120 18v22"
            stroke="#005C55" stroke-width="5" stroke-linecap="round"/>
          <path d="M47 63h10m14 0h10m14 0h10m14 0h10M47 77h10m14 0h10m14 0h10"
            stroke="#80D5CB" stroke-width="4" stroke-linecap="round"/>
          <rect x="132" y="70" width="45" height="42" rx="7" fill="#005C55"/>
          <path d="M145 70v-8h19v8M140 83h30" fill="none" stroke="#80D5CB" stroke-width="3"/>
        </svg>
        </div><div class="ch-welcome">
        <h2>Can I take leave without falling short?</h2>
        <p>Plan your leave around your timetable and your college's attendance rules.</p>
        <p><strong>Works with your college's own rules.</strong><br>
        In Setup → Rules, choose My college's rules to enter your attendance requirements.</p>
        <p>Set up once per class — classmates can import your timetable.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    with st.container(key="welcome-actions"):
        sample_allowed = confirm_sample_replacement("welcome")
        first, second = st.columns([3, 2])
        with first:
            if st.button("Set up my semester", type="primary", width="stretch"):
                st.session_state.pending_navigation = "Setup"
                st.rerun()
        with second:
            if (
                st.button("Try a sample", width="stretch", disabled=not sample_allowed)
                and sample_allowed
            ):
                load_sample(rule_dir, today)

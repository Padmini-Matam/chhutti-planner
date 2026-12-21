"""Streamlit entry point for Chhutti."""

from pathlib import Path

import streamlit as st

from chhutti.engine.calculate import calculate_dashboard
from chhutti.ui._session import DATE_FORMAT, DATE_INPUT_FORMAT
from chhutti.ui.dashboard import attendance_inputs, render_dashboard, render_rule_note
from chhutti.ui.planner import render_planner
from chhutti.ui.setup import local_today, render_setup
from chhutti.ui.theme import apply_theme
from chhutti.ui.welcome import render_welcome

st.set_page_config(page_title="Chhutti")
apply_theme()
st.title("Chhutti")
st.write(
    "Your data is processed temporarily in server memory during this session and is never "
    "saved, logged or shared."
)
if pending := st.session_state.pop("pending_navigation", None):
    st.session_state.navigation = pending
page = st.radio(
    "Navigation",
    ("Overview", "Plan leave", "Setup"),
    index=None,
    horizontal=True,
    key="navigation",
)
planner_keys = {
    key: value
    for key, value in st.session_state.items()
    if key.startswith("planner_") and key != "planner_submission"
}
if page != "Plan leave" and planner_keys:
    st.session_state.saved_planner_widgets = planner_keys
elif page == "Plan leave":
    for key, value in st.session_state.get("saved_planner_widgets", {}).items():
        if key not in st.session_state:
            st.session_state[key] = value
today = local_today()
with st.expander("Check a different date"):
    if st.checkbox("Use a different as-of date"):
        today = st.date_input("As of", today, format=DATE_INPUT_FORMAT) or today

state = st.session_state.get("setup_state")
ready = state is not None and bool(state.timetable.subjects)
if page is None:
    render_welcome()
elif page == "Setup":
    render_setup(Path(__file__).resolve().parent / "rule_packs", today)
elif not ready:
    st.info("Choose Setup to add your semester and timetable before planning leave.")
elif today < state.snapshot.as_of:
    st.info(
        "Not enough information. The snapshot covers a later date. "
        f"Choose an as-of date on or after {state.snapshot.as_of:{DATE_FORMAT}}."
    )
    render_rule_note(state.rule_pack)
else:
    ledger, schedule = attendance_inputs(state, today)
    if page == "Overview":
        dashboard = calculate_dashboard(
            ledger,
            state.rule_pack,
            subjects=state.timetable.subjects,
            upcoming_occurrences=schedule,
            exam_cutoff_date=state.semester.exam_cutoff_date,
        )
        render_dashboard(state, dashboard, ledger, schedule)
    else:
        render_planner(state, ledger, schedule)

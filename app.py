"""Streamlit entry point for Chhutti."""

from pathlib import Path

import streamlit as st

from chhutti.engine.calculate import calculate_dashboard
from chhutti.ui._session import DATE_FORMAT, DATE_INPUT_FORMAT
from chhutti.ui.dashboard import attendance_inputs, render_dashboard, render_rule_note
from chhutti.ui.planner import render_planner
from chhutti.ui.setup import local_today, render_setup

st.set_page_config(page_title="Chhutti")
st.title("Chhutti")
st.write(
    "Your data is processed temporarily in server memory during this session and is never "
    "saved, logged or shared."
)
state = st.session_state.get("setup_state")
ready = state is not None and bool(state.timetable.subjects)
attendance = st.container()
today = local_today()
with st.expander("Check a different date"):
    if st.checkbox("Use a different as-of date"):
        today = st.date_input("As of", today, format=DATE_INPUT_FORMAT) or today

if ready:
    with attendance:
        if today < state.snapshot.as_of:
            st.header("Dashboard")
            st.info(
                "Not enough information. The snapshot covers a later date. "
                f"Choose an as-of date on or after {state.snapshot.as_of:{DATE_FORMAT}}."
            )
            render_rule_note(state.rule_pack)
        else:
            ledger, schedule = attendance_inputs(state, today)
            dashboard = calculate_dashboard(
                ledger,
                state.rule_pack,
                subjects=state.timetable.subjects,
                upcoming_occurrences=schedule,
                exam_cutoff_date=state.semester.exam_cutoff_date,
            )
            render_dashboard(state, dashboard, ledger)
            render_planner(state, ledger, schedule)

rule_dir = Path(__file__).resolve().parent / "rule_packs"
if ready:
    with st.expander("Setup"):
        render_setup(rule_dir, today)
else:
    render_setup(rule_dir, today)

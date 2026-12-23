"""Streamlit entry point for Chhutti."""

# ruff: noqa: E402 -- Chhutti imports must follow the checkout path setup.
import sys
from pathlib import Path

import streamlit as st

# Streamlit Cloud may reuse an installed wheel across repository updates.
# Prefer the checkout on every run, without accumulating duplicate path entries.
source_dir = str(Path(__file__).resolve().parent / "src")
sys.path[:] = [source_dir, *(path for path in sys.path if path != source_dir)]

from chhutti.engine.calculate import calculate_dashboard
from chhutti.ui._session import (
    DATE_FORMAT,
    DATE_INPUT_FORMAT,
    confirm_sample_replacement,
    process_setup_navigation,
    request_setup_navigation,
)
from chhutti.ui.components import card, header, header_chip, privacy_footer
from chhutti.ui.dashboard import attendance_inputs, render_dashboard, render_rule_note
from chhutti.ui.planner import render_planner
from chhutti.ui.setup import load_sample, local_today, render_setup
from chhutti.ui.theme import apply_theme
from chhutti.ui.welcome import render_welcome


def _select_page() -> None:
    """Record a navigation choice only after the student selects it."""
    selection = st.session_state.navigation
    if st.session_state.route == "Setup" and selection != "Setup":
        request_setup_navigation("page", selection)
    else:
        st.session_state.route = selection


def _change_date_enabled() -> None:
    if st.session_state.use_other_date and st.session_state.chosen_as_of is not None:
        st.session_state.evaluation_override = st.session_state.chosen_as_of
    else:
        st.session_state.pop("evaluation_override", None)


def _change_date_value() -> None:
    if st.session_state.chosen_as_of is None:
        st.session_state.pop("evaluation_override", None)
    else:
        st.session_state.evaluation_override = st.session_state.chosen_as_of


st.set_page_config(page_title="Chhutti")
apply_theme()
state = st.session_state.get("setup_state")
if "route" not in st.session_state:
    st.session_state.route = "Welcome"
process_setup_navigation()
if pending := st.session_state.pop("pending_navigation", None):
    st.session_state.navigation = pending
    st.session_state.route = pending
with st.container(key="shared-header"):
    brand, navigation, chip = st.columns([1, 2, 2], vertical_alignment="center")
    with brand:
        header(None, None)
    with navigation, st.container(key="ch-nav"):
        st.radio(
            "Navigation",
            ("Overview", "Plan leave", "Setup"),
            index=None,
            horizontal=True,
            key="navigation",
            on_change=_select_page,
            label_visibility="collapsed",
        )
    with chip:
        header_chip(
            state.rule_pack.label if state else None,
            state.semester.exam_cutoff_date if state else None,
        )
page = st.session_state.route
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
real_today = local_today()
state = st.session_state.get("setup_state")
ready = state is not None and bool(state.timetable.subjects)
is_sample = bool(state and st.session_state.get("sample_semester_id") == state.semester.id)
default_date = state.snapshot.as_of if is_sample else real_today
today = st.session_state.get("evaluation_override", default_date)
rule_dir = Path(__file__).resolve().parent / "rule_packs"
if ready and is_sample and page in {"Overview", "Plan leave"}:
    st.caption(f"Sample shown as of {today:{DATE_FORMAT}}")

if page == "Welcome":
    with st.container(key="welcome-body"):
        render_welcome(rule_dir, today)
elif page == "Setup":
    render_setup(rule_dir, real_today)
elif not ready:
    card(
        "Let's get started",
        ["Set up your semester and timetable, or explore with a made-up sample."],
    )
    with st.container(key="welcome-actions"):
        sample_allowed = confirm_sample_replacement(page)
        first, second = st.columns(2)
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
        render_dashboard(state, dashboard, ledger, schedule, sample=is_sample)
    else:
        render_planner(state, ledger, schedule, sample=is_sample)

if ready and page == "Overview":
    st.session_state.use_other_date = "evaluation_override" in st.session_state
    st.session_state.chosen_as_of = today
    with st.container(key="date-control"):
        with st.expander("Check a different date"):
            if st.checkbox(
                "Use a different as-of date", key="use_other_date", on_change=_change_date_enabled
            ):
                st.date_input(
                    "As of",
                    format=DATE_INPUT_FORMAT,
                    key="chosen_as_of",
                    on_change=_change_date_value,
                )

privacy_footer()

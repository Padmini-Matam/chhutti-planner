"""Guide students through setup and manage personal backups in memory."""

from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import streamlit as st
from pydantic import ValidationError

from chhutti.adapters.json_files import (
    BackupState,
    export_backup,
    import_backup,
    scheduled_record_keys,
    validate_restored_snapshot,
)
from chhutti.adapters.timetable_share import semester_reset_warning
from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.models import RulePack, Semester
from chhutti.engine.rules import build_custom_rule_pack, unverified_items
from chhutti.samples import per_subject_sample, stanley_sample
from chhutti.ui._session import (
    DATE_FORMAT,
    DATE_INPUT_FORMAT,
    SETUP_SECTIONS,
    SETUP_STEPS,
    clear_prepared_backup,
    confirm_sample_replacement,
    confirm_setup_discard,
    empty_state,
    finish_setup_step,
    json_upload,
    mark_setup_dirty,
    refresh_setup_widgets,
    request_setup_navigation,
    save_state,
    unknown_snapshot,
    widget_key,
)
from chhutti.ui.components import PRIVACY_NOTICE, plain_html, plain_markdown
from chhutti.ui.snapshot import render_snapshot
from chhutti.ui.timetable import render_cancellations, render_timetable

_STANLEY = "Stanley 2023–24"
_EXAMPLE = "Per-subject example"
_CUSTOM = "My college's rules"
_ALL_SECTIONS = tuple(SETUP_SECTIONS.values())
_SAMPLE_DATE = date(2026, 12, 11)


def _save_rule(state: BackupState, rule: RulePack, *, advance: bool) -> None:
    original = state.rule_pack
    changed_units = (original.scope, original.counting.mode) != (rule.scope, rule.counting.mode)
    semester = state.semester.model_copy(
        update={"rule_pack_id": rule.id, "rule_pack_version": rule.version}
    )
    snapshot = state.snapshot
    if changed_units:
        snapshot = unknown_snapshot(rule, snapshot.as_of, state.timetable.subjects)
    applicable = scheduled_record_keys(
        semester, state.timetable, rule, (record.date for record in state.records)
    )
    records = [
        record
        for record in state.records
        if (record.occurrence_id, record.date, record.subject_id) in applicable
    ]
    message = (
        "Rules saved. Enter a new attendance snapshot in step 4."
        if changed_units
        else "Rules saved."
    )
    save_state(
        state.model_copy(
            update={
                "semester": semester,
                "rule_pack": rule,
                "snapshot": snapshot,
                "records": records,
            }
        ),
        message,
        "rules",
        "snapshot",
        "cancellations",
        reset_evaluation=changed_units,
        setup_saved=True,
        advance=advance,
    )


def _custom_form(saved: RulePack | None, *, advance: bool) -> RulePack | None:
    key = widget_key("rules", "custom")
    threshold = None
    if saved:
        threshold = (
            saved.thresholds.aggregate_pct
            if saved.scope == "aggregate"
            else saved.thresholds.theory_pct
        )
    condonation = saved.condonation if saved else None
    scope = st.radio(
        "Attendance rule applies to",
        ["Overall", "Each subject"],
        index=int(saved is not None and saved.scope == "per_subject"),
        key=f"{key}_scope",
        on_change=mark_setup_dirty,
        persist_state="session",
    )
    minimum = st.text_input(
        "Minimum attendance (%)",
        value=str(threshold) if threshold is not None else "",
        key=f"{key}_min",
        on_change=mark_setup_dirty,
        persist_state="session",
    ).strip()
    threshold_error = st.empty()
    lab_periods = st.number_input(
        "Periods counted for a lab",
        min_value=1,
        value=saved.counting.default_lab_periods if saved else None,
        key=f"{key}_labs",
        on_change=mark_setup_dirty,
        persist_state="session",
    )
    lab_error = st.empty()
    allow_condonation = st.checkbox(
        "My college allows condonation",
        value=bool(condonation and condonation.enabled),
        key=f"{key}_allow_condonation",
        on_change=mark_setup_dirty,
        persist_state="session",
    )
    condonation_minimum = None
    fee = None
    if allow_condonation:
        previous_minimum = condonation.minimum_pct if condonation else None
        condonation_minimum = st.text_input(
            "Minimum for condonation (%)",
            value=str(previous_minimum) if previous_minimum is not None else "",
            key=f"{key}_condonation",
            on_change=mark_setup_dirty,
            persist_state="session",
        ).strip()
        condonation_error = st.empty()
        fee = st.number_input(
            "Condonation fee (₹, optional)",
            min_value=0,
            value=condonation.fee_inr if condonation else None,
            key=f"{key}_fee",
            on_change=mark_setup_dirty,
            persist_state="session",
        )
    od_enabled = st.checkbox(
        "My college excludes approved on-duty absences",
        value=saved.od.enabled if saved else False,
        key=f"{key}_od",
        on_change=mark_setup_dirty,
        persist_state="session",
    )
    if not (st.button("Use my college's rules", key=f"{key}_save") or advance):
        return None

    if not minimum:
        threshold_error.error("Enter the minimum attendance your college requires.")
    if lab_periods is None:
        lab_error.error("Enter how many periods your college counts for a lab.")
    if condonation_minimum == "":
        condonation_error.error("Enter the minimum attendance required for condonation.")
    if not minimum or lab_periods is None or condonation_minimum == "":
        return None
    try:
        return build_custom_rule_pack(
            minimum_pct=minimum,
            scope="aggregate" if scope == "Overall" else "per_subject",
            lab_periods=lab_periods,
            condonation_minimum_pct=condonation_minimum,
            condonation_fee_inr=fee,
            od_enabled=od_enabled,
        )
    except ValidationError as error:
        for issue in error.errors(include_input=False, include_url=False):
            if issue["loc"][:1] == ("thresholds",):
                threshold_error.error("Enter a percentage from 0 to 100 with up to two decimals.")
            elif allow_condonation:
                condonation_error.error(
                    "Enter a condonation percentage from 0 to 100 with up to two decimals, below "
                    "the normal minimum."
                )
        return None


def _render_rules(
    state: BackupState | None, choices: dict[str, RulePack], *, advance: bool
) -> None:
    title, badge = st.columns([3, 2], vertical_alignment="center")
    with title:
        st.header("1. Rules")
    with badge:
        st.markdown('<span class="ch-chip">Not yet confirmed</span>', unsafe_allow_html=True)
    active = state.rule_pack if state else st.session_state.get("setup_draft_rule")
    labels = [*choices, _CUSTOM]
    initial = next(
        (label for label, rule in choices.items() if active and rule.id == active.id),
        _CUSTOM if active else _STANLEY,
    )
    selection = st.selectbox(
        "College rules",
        labels,
        index=labels.index(initial),
        key=widget_key("rules", "choice"),
        on_change=mark_setup_dirty,
    )
    if selection == _CUSTOM:
        rule = active if active and active.status == "custom" else None
        if state is None:
            rule = st.session_state.get("custom_setup_rule")
        custom = _custom_form(rule, advance=advance)
        if custom is not None:
            if state and custom != active:
                _save_rule(state, custom, advance=advance)
            st.session_state.custom_setup_rule = custom
            st.session_state.setup_draft_rule = custom
            refresh_setup_widgets("rules")
            finish_setup_step(advance=advance)
            st.rerun()
    else:
        rule = choices[selection]

    if rule is None:
        st.caption("Enter your college's rules to see which details need confirmation.")
    else:
        items = unverified_items(rule)
        with st.expander("Rule details"):
            for item in items:
                st.markdown(
                    f'<p class="ch-rule-detail">{plain_html(item)}</p>', unsafe_allow_html=True
                )
        if not items:
            st.caption("No unconfirmed items are listed for these rules.")
    if state and (
        rule is None or (rule.scope, rule.counting.mode) != (active.scope, active.counting.mode)
    ):
        st.caption("Changing the attendance scope or counting unit clears the saved snapshot.")
    if selection != _CUSTOM:
        if state and rule != active:
            st.text(f"Currently in use · {active.label}")
        save = st.button("Use these rules") if rule != active else False
        if save or advance:
            if state and rule != active:
                _save_rule(state, rule, advance=advance)
            st.session_state.setup_draft_rule = rule
            refresh_setup_widgets("rules")
            finish_setup_step(advance=advance)
            st.rerun()


def _render_semester(state: BackupState | None, rule: RulePack | None, *, advance: bool) -> None:
    st.header("2. Semester")
    if rule is None:
        (st.error if advance else st.info)("Enter your college's rules first.")
        return
    semester = state.semester if state else None
    key = widget_key("semester", "dates")
    first, second = st.columns(2)
    with first:
        start = st.date_input(
            "Start date",
            semester.start_date if semester else None,
            format=DATE_INPUT_FORMAT,
            key=f"{key}_start",
            on_change=mark_setup_dirty,
        )
        start_error = st.empty()
    with second:
        end = st.date_input(
            "End date",
            semester.end_date if semester else None,
            format=DATE_INPUT_FORMAT,
            key=f"{key}_end",
            on_change=mark_setup_dirty,
        )
        end_error = st.empty()
    cutoff = st.date_input(
        "Exam cutoff",
        semester.exam_cutoff_date if semester else None,
        format=DATE_INPUT_FORMAT,
        key=f"{key}_cutoff",
        on_change=mark_setup_dirty,
    )
    cutoff_error = st.empty()
    entered_holidays = st.text_area(
        "Holidays (one DD/MM/YYYY date per line)",
        "\n".join(day.strftime(DATE_FORMAT) for day in semester.holidays) if semester else "",
        key=f"{key}_holidays",
        on_change=mark_setup_dirty,
    )
    holiday_error = st.empty()
    reset = semester is not None and st.checkbox(
        "Reset my attendance",
        help="Required when changing the semester dates.",
        key=f"{key}_reset",
    )
    reset_warning = st.empty()
    submitted = st.button("Save semester") or advance
    if not submitted:
        return
    if start is None:
        start_error.error("Choose the first day of your semester.")
    if end is None:
        end_error.error("Choose the last day of your semester.")
    if cutoff is None:
        cutoff_error.error("Choose the exam cutoff given by your college.")
    if start is None or end is None or cutoff is None:
        return
    if end < start:
        end_error.error("Choose an end date on or after the start date.")
        return
    if not start <= cutoff <= end:
        cutoff_error.error("Choose an exam cutoff between the start and end dates.")
        return
    try:
        holidays = sorted(
            {
                datetime.strptime(line.strip(), DATE_FORMAT).date()
                for line in entered_holidays.splitlines()
                if line.strip()
            }
        )
    except ValueError:
        holiday_error.error("Enter each holiday as DD/MM/YYYY, for example 25/12/2026.")
        return
    if any(not start <= holiday <= end for holiday in holidays):
        holiday_error.error("Enter holiday dates within the semester.")
        return
    warning = semester_reset_warning(semester, start, end, cutoff) if semester else None
    if warning and not reset:
        reset_warning.warning(f"{warning}. Select Reset my attendance to save these dates.")
        return
    updated = Semester(
        id=semester.id if semester else uuid4().hex,
        label=(
            semester.label
            if semester
            and not (warning and st.session_state.get("sample_semester_id") == semester.id)
            else "My semester"
        ),
        start_date=start,
        end_date=end,
        exam_cutoff_date=cutoff,
        timezone=semester.timezone if semester else "Asia/Kolkata",
        rule_pack_id=rule.id,
        rule_pack_version=rule.version,
        holidays=holidays,
    )
    if not state:
        save_state(
            empty_state(updated, rule),
            "Semester saved.",
            "semester",
            "timetable",
            "snapshot",
            setup_saved=True,
            advance=advance,
        )
        return
    if updated == semester:
        finish_setup_step(advance=advance)
        st.rerun()
    if warning:
        snapshot = unknown_snapshot(rule, start, state.timetable.subjects)
        records = []
        leave_plans = [
            plan for plan in state.leave_plans if start <= plan.start_date <= plan.end_date <= end
        ]
    else:
        snapshot = state.snapshot
        applicable = scheduled_record_keys(
            updated, state.timetable, rule, (record.date for record in state.records)
        )
        records = [
            record
            for record in state.records
            if (record.occurrence_id, record.date, record.subject_id) in applicable
        ]
        leave_plans = state.leave_plans
    save_state(
        state.model_copy(
            update={
                "semester": updated,
                "snapshot": snapshot,
                "records": records,
                "leave_plans": leave_plans,
            }
        ),
        "Semester saved. Attendance reset for the new semester." if warning else "Semester saved.",
        "semester",
        "snapshot",
        "cancellations",
        reset_evaluation=bool(warning),
        setup_saved=True,
        advance=advance,
    )


def _set_backup_downloaded() -> None:
    clear_prepared_backup()
    st.session_state.backup_downloaded_at = datetime.now(UTC)


def _render_backup_body(state: BackupState | None, today: date, *, advance: bool) -> None:
    st.header("6. Backup")
    st.caption("Keep this personal file to continue later. Prepare it first, then download it.")
    if state:
        if st.button("Prepare my backup", disabled=bool(st.session_state.get("setup_dirty"))):
            try:
                st.session_state.prepared_backup = export_backup(
                    state.model_copy(update={"exported_at": datetime.now(UTC)})
                )
            except ValueError as error:
                st.error(plain_markdown(str(error)))
        data = st.session_state.get("prepared_backup")
        downloaded = st.session_state.get("backup_downloaded_at")
        if downloaded:
            local = downloaded.astimezone(ZoneInfo("Asia/Kolkata"))
            st.caption(f"Last download requested {local:{DATE_FORMAT}, %H:%M} IST")
    else:
        data = None
        st.info("Save a semester or import a class timetable before downloading a backup.")
    st.download_button(
        "Download my backup",
        data or b"",
        file_name="my.chhutti-backup.json",
        mime="application/json",
        on_click=_set_backup_downloaded,
        type="primary",
        icon=":material/download:",
        disabled=data is None,
    )
    uploaded = json_upload("Load my backup", "backup")
    if uploaded is not None and st.button("Restore backup"):
        try:
            restored = import_backup(uploaded.getvalue())
            validate_restored_snapshot(restored, today)
        except ValueError as error:
            st.error(plain_markdown(str(error)))
        else:
            st.session_state.pop("custom_setup_rule", None)
            st.session_state.pop("setup_draft_rule", None)
            st.session_state.pop("setup_draft_choice", None)
            st.session_state.setup_completed = set()
            save_state(
                restored,
                "Backup loaded.",
                *_ALL_SECTIONS,
                reset_evaluation=True,
                setup_saved=True,
            )
    elif advance:
        if uploaded is not None:
            mark_setup_dirty()
            request_setup_navigation("page", "Overview")
        else:
            finish_setup_step(advance=True, complete=False)
        st.rerun()


def _select_step() -> None:
    request_setup_navigation("step", st.session_state.setup_step)


def _keep_editing() -> None:
    st.session_state.pop("setup_discard_destination", None)


def _render_step_navigation(step: str) -> bool:
    index = SETUP_STEPS.index(step)
    with st.container(horizontal=True, horizontal_alignment="distribute"):
        st.button(
            "Back",
            disabled=index == 0,
            on_click=request_setup_navigation,
            args=("step", SETUP_STEPS[max(0, index - 1)]),
            key="setup_back",
        )
        return st.button(
            "Done" if index == len(SETUP_STEPS) - 1 else "Next",
            type="primary",
            key="setup_next",
        )


def local_today() -> date:
    """Return today's date in India for setup and engine evaluation."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def load_sample(rule_dir: Path, today: date) -> None:
    """Load the existing synthetic Stanley example into the current session."""
    rule = load_rule_pack(rule_dir / "stanley-ou-2023.yaml")
    st.session_state.pop("custom_setup_rule", None)
    st.session_state.pop("setup_draft_rule", None)
    st.session_state.pop("setup_draft_choice", None)
    st.session_state.setup_completed = set()
    st.session_state.pending_navigation = "Overview"
    sample = stanley_sample(rule, _SAMPLE_DATE)
    save_state(sample, "Loaded a made-up Stanley semester.", *_ALL_SECTIONS, sample=True)


def render_setup(rule_dir: Path, today: date) -> None:
    """Render the complete setup and snapshot update flow."""
    st.header("Setup")
    st.caption(f"{PRIVACY_NOTICE} No name or account needed.")
    completed = st.session_state.setdefault("setup_completed", set()).copy()
    if st.session_state.get("setup_dirty"):
        completed.discard(st.session_state.get("setup_active_step"))
    step = st.radio(
        "Setup steps",
        SETUP_STEPS,
        horizontal=True,
        format_func=lambda name: f"✓ {name}" if name in completed else name,
        key="setup_step",
        persist_state="session",
        on_change=_select_step,
    )
    st.session_state.setup_active_step = step
    st.caption("Next saves and validates your changes. You can also select any step above.")
    if st.session_state.get("setup_discard_destination"):
        st.warning("Discard unsaved changes? Your saved setup will be kept.")
        with st.container(horizontal=True):
            st.button("Keep editing", on_click=_keep_editing)
            st.button("Discard unsaved changes", on_click=confirm_setup_discard)
    elif st.session_state.get("setup_dirty"):
        st.button(
            "Discard edits",
            on_click=request_setup_navigation,
            args=("step", step),
        )
    clear_prepared_backup()
    choices = {
        _STANLEY: load_rule_pack(rule_dir / "stanley-ou-2023.yaml"),
        _EXAMPLE: load_rule_pack(rule_dir / "per-subject-example.yaml"),
    }
    state = st.session_state.get("setup_state")
    notice = st.session_state.pop("setup_notice", None)
    if notice:
        st.success(notice)
    with st.container(key="sample-actions"):
        st.caption("Try a sample")
        sample_allowed = confirm_sample_replacement("setup")
        first, second = st.columns(2)
        with first:
            if (
                st.button(
                    "Try with sample data",
                    disabled=not sample_allowed,
                    icon=":material/science:",
                    width="content",
                )
                and sample_allowed
            ):
                load_sample(rule_dir, today)
        with second:
            if (
                st.button(
                    "Made-up per-subject college",
                    disabled=not sample_allowed,
                    icon=":material/school:",
                    width="content",
                )
                and sample_allowed
            ):
                st.session_state.pop("custom_setup_rule", None)
                st.session_state.pop("setup_draft_rule", None)
                st.session_state.pop("setup_draft_choice", None)
                st.session_state.setup_completed = set()
                st.session_state.pending_navigation = "Overview"
                sample = per_subject_sample(choices[_EXAMPLE], _SAMPLE_DATE)
                save_state(
                    sample,
                    "Loaded the made-up per-subject college.",
                    *_ALL_SECTIONS,
                    sample=True,
                )
    if state:
        st.text(state.semester.label)

    rule = state.rule_pack if state else st.session_state.get("setup_draft_rule", choices[_STANLEY])
    with st.container(border=True, key=f"setup-card-{SETUP_SECTIONS[step]}"):
        body = st.container()
        advance = _render_step_navigation(step)
        with body:
            if step == "Rules":
                _render_rules(state, choices, advance=advance)
            elif step == "Semester":
                _render_semester(state, rule, advance=advance)
            elif step == "Timetable":
                render_timetable(state, rule, advance=advance)
            elif step == "Starting attendance":
                render_snapshot(state, today, advance=advance)
            elif step == "Cancellations":
                render_cancellations(state, today, advance=advance)
            else:
                _render_backup_body(state, today, advance=advance)

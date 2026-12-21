# Plan

Plan stage only. One developer; Python 3.12, Streamlit, Pydantic, PyYAML, icalendar, pytest, Hypothesis and ruff. Feature freeze: **18 Dec 2026**. Submission: **26 Dec 2026**. Research: [Understand](01_understand.md), [Findings](02_findings.md).

## Scope and assumptions

Must-have: subject/overall dashboard, margin in classes, date-range leave simulation, “attend everything until X”, presets and custom rules, safety buffer warnings, recovery date, show the math, estimate setup, class-in-charge message, shared timetable and cancellations. The MVP baseline is an attendance snapshot from the class in-charge, updated whenever the student gets new figures.

Should-have, only after must-haves pass: daily one-tap tracking (post-MVP, with browser local storage), medical/OD controls, best-days finder, holiday ICS import, must-attend ICS export, and condonation cost display. The engine must model medical/OD policy even if its UI is deferred. Stretch after submission: group trips and a Codex policy-to-rule-pack skill. Teacher-driven live timetable changes remain out of scope.

**Assumptions:** dates are inclusive and use Asia/Kolkata; the exam cutoff is the last counted teaching day; future classes follow the timetable unless explicitly changed; blank attendance is unknown, never absent. A 2 percentage-point safety buffer is a configurable product default, not a university rule. Interview verdicts are directional evidence, not proof that numerical research targets were met.

## Architecture and flow

| Module | Responsibility |
| --- | --- |
| `engine/models` | Pydantic models and validation; versioned input/result contracts. |
| `engine/rules` | Validate rule packs; select aggregate or per-subject checks, weights, rounding and exception policies. |
| `engine/schedule` | Expand weekly slots into dated occurrences through cutoff; apply holidays, cancellations and explicit make-up sessions. |
| `engine/ledger` | Combine an opening attendance snapshot with later records without double counting. |
| `engine/calculate` | Percentages, margins, compliance, safe skips and explanation traces. |
| `engine/simulate` | Project leave, attendance-until-X, recovery and optional best-day searches. |
| `adapters` | Safe YAML loading, JSON backup/sharing, ICS parsing/export; no policy calculations. |
| `ui` | Collect inputs, call engine, display results and explanations; session state and downloads. |

Flow: form/upload → adapter → validated models → schedule + ledger → rule checks → typed results with calculation traces → UI/download. The engine is deterministic pure Python: no Streamlit imports, network, filesystem, hidden clock or global state. Pass the evaluation date explicitly. UI contains no attendance arithmetic. Cache only public presets, never student inputs/results.

## Data models

All IDs are stable strings; dates are ISO dates; times are local; percentages use Decimal; periods are nonnegative integers. Reject unknown fields, duplicate IDs, invalid references, overlapping slots, reversed dates and attended totals exceeding counted totals.

| Model | Fields |
| --- | --- |
| Semester | `id`, `label`, `start_date`, `end_date`, `exam_cutoff_date`, `timezone`, `rule_pack_id`, `rule_pack_version`, `holidays[]`. Require start ≤ cutoff ≤ end. |
| Subject | `id`, `name`, `kind: theory/lab`. Separate linked theory/lab components get separate IDs. |
| Timetable | `schema_version`, `id`, `revision`, `semester_id`, `subjects[]`, `slots[] {id, subject_id, weekday, start_time, end_time, periods}`, `extra_sessions[] {id, subject_id, date, start_time, periods}`. |
| RulePack | `schema_version`, `id`, `version`, `label`, `status`, `sources[]`, `scope`, `thresholds`, `counting`, `rounding`, `condonation`, `od`, `cutoff`, `assumptions[]`; structures below. |
| AttendanceSnapshot | `as_of`, `scope`, `buckets[] {subject_id/null, attended_periods/null, counted_periods/null, excluded_od_periods}`, `quality: exact/estimate/unknown`, `source`, `od_days_used/null`. Estimate adds `attended_range` and `counted_range`; only feasible pairs with A ≤ T are evaluated. |
| AttendanceRecord | `occurrence_id`, `date`, `subject_id`, `status: present/absent/cancelled/medical/od/unknown`, `approved: bool` (yes/no, default no), `note` (optional). Period weight comes from the occurrence. No medical documents stored. |
| LeavePlan | `id`, `start_date`, `end_date`, `leave_type`, `approved: bool` (yes/no, default no), `attend_until_date/null`, `horizon_date`, `safety_buffer_pp`. |
| CalculationTrace | `metric`, `formula`, `inputs`, `units`, `rule_path`, `source`, `assumptions[]`, `value/null`. Every displayed numeric result references a trace. |
| BucketResult | `bucket_id`, `A`, `T`, `raw_pct/null`, `eligibility_pct/null`, `threshold_pct`, `margin_periods`, `safe_skip_periods`, `next_class_skip_count`, `quality`, `status`, `traces[]`. |
| DashboardResult | `evaluated_at`, `buckets[]`, `overall_status`, `warnings[]`, `conditional_fee_inr/null`, `traces[]`. Status: compliant/conditional/below_minimum/unknown. |
| SimulationResult | `baseline`, `projected`, `missed_occurrences[]`, `timeline[]`, `recovery_date/null`, `recovery_reason`, `warnings[]`, `traces[]`. |
| BestDaysResult / CalendarResult | Ranked `{start, end, missed_periods, limiting_buckets, status, traces}` / `{occurrences[], reasons[], assumptions[]}`. |

Aggregate-only history is accepted for Stanley; subject history stays unknown. When daily tracking is added, new records will allow subject tracking going forward without inventing past figures. Snapshot includes history through `as_of`; only later records extend it. Replacing a snapshot supersedes covered records in calculations, while retaining them in the student's backup.

Estimate setup accepts rough attended/total ranges, or starts with unknown history. A percentage alone cannot determine skip capacity: ask for a rough total or show “unknown”. Estimated outputs show ranges and never claim verified eligibility; safe advice uses the worst feasible case. Ready message: “Could you please share my attended and total counted periods as of [date], per subject or overall as applicable, including approved OD exclusions?”

## Rule pack YAML schema

Required keys and allowed values are illustrated below. `scope`: aggregate/per_subject; thresholds: percentages in [0,100], aggregate may be null only for per-subject scope. Under aggregate scope, theory/lab thresholds are optional additional checks, null means none. Under per-subject scope each subject uses its kind's threshold. `counting.mode`: periods/sessions; weight is the slot's periods or 1 respectively. Defaults fill new slots only, never multiply an already weighted slot.

`rounding.eligibility`: exact/floor/ceil/half_up; `digits` ≥ 0; display rounding is separate. Condonation uses an inclusive lower bound and exclusive normal threshold, never automatic approval. OD cap basis: calendar_days/teaching_days; unconfirmed basis prevents a definitive OD verdict. Cutoff is required from the semester, not hard-coded in a reusable preset. Missing or unverified rules must be visible. Custom form produces this same validated model; use `yaml.safe_load`, bounded uploads and no executable YAML tags.

Stanley draft, based on the supplied research, with unknowns explicitly labelled:

```yaml
schema_version: 1
id: stanley-ou-2023
version: 1
label: Stanley College (Autonomous, OU), 2023–24
status: draft
sources:
  - kind: official
    url: https://www.stanley.edu.in/_files/ugd/d15c6e_70850352057e42f1b20071753139de4f.pdf
    note: Recorded in Understand; this preset uses the 2023–24 regulations.
  - kind: interview
    note: 2026 graduate reports a lab counts as three periods.
scope: aggregate
thresholds:
  aggregate_pct: 75
  theory_pct: null
  lab_pct: null
counting:
  mode: periods
  default_theory_periods: 1
  default_lab_periods: 3
rounding:
  eligibility: exact
  digits: 0
  display_digits: 2
  confirmed: false
condonation:
  enabled: true
  minimum_pct: 65
  grounds: [medical]
  fee_inr: 2000
  requires_approval: true
  requires_certificate: true
od:
  enabled: true
  treatment: exclude_denominator
  requires_prior_approval: true
  max_weeks_per_semester: 4
  cap_basis: calendar_days
  cap_basis_confirmed: false
cutoff:
  source: semester.exam_cutoff_date
  inclusive: true
assumptions:
  - Exact comparison until rounding is confirmed.
  - Four weeks provisionally means 28 distinct calendar days; confirm before OD advice.
```

Illustrative per-subject preset, not a verified regulation for every JNTU college:

```yaml
schema_version: 1
id: per-subject-example
version: 1
label: JNTU-style example — confirm with your college
status: illustrative
sources:
  - kind: assumption
    note: User-supplied 75 percent per-subject example; no official source verified.
scope: per_subject
thresholds:
  aggregate_pct: null
  theory_pct: 75
  lab_pct: 75
counting:
  mode: sessions
  default_theory_periods: 1
  default_lab_periods: 1
rounding:
  eligibility: exact
  digits: 0
  display_digits: 2
  confirmed: false
condonation:
  enabled: false
  minimum_pct: null
  grounds: []
  fee_inr: null
  requires_approval: true
  requires_certificate: true
od:
  enabled: false
  treatment: exclude_denominator
  requires_prior_approval: true
  max_weeks_per_semester: null
  cap_basis: calendar_days
  cap_basis_confirmed: false
cutoff:
  source: semester.exam_cutoff_date
  inclusive: true
assumptions:
  - Theory and labs both require 75 percent separately.
  - One session counts once regardless of duration; confirm locally.
  - Medical and OD exceptions disabled until documented.
```

## Core calculations

For each enforced bucket, A = attended weighted periods, T = counted weighted periods, and p = required percentage / 100. All arithmetic uses exact ratios/Decimal, not binary floating-point comparisons. Empty T gives unknown, never 100%.

- **Percentage:** 100 × A / T. Apply eligibility rounding only for the rule comparison; display rounding cannot change eligibility. Aggregate uses sum(A) / sum(T), never an average of subject percentages. Per-subject eligibility requires every enforced bucket to pass.
- **Margin:** A − pT, in weighted periods. Positive is headroom; negative is deficit. Divide by the selected class weight w to express a signed class equivalent, explicitly labelled. One Stanley lab has w = 3, one theory period w = 1; there is no universal class count for a mixed timetable.
- **Safe skips, exact comparison:** max(0, floor(A/p − T)) additional absent periods when p > 0. For identical classes of weight w: max(0, floor((A/p − T)/w)). Example: 30/36 at 75% allows 4 theory periods or 1 three-period lab. If already below threshold, return zero with a shortage warning.
- **Rounded/mixed cases:** enumerate actual candidate occurrences through cutoff, find the largest consecutive prefix that still passes every affected bucket using the rule's comparison. Label it “next classes you can miss”; arbitrary date selections must use simulation. For p = 0 capacity is limited only by scheduled classes. Report the exact-comparison margin separately when rounding changes eligibility.
- **Leave forecast:** A' = A + attended future weights; T' = T + all future counted weights. Leave occurrences contribute to T', not A'. Outside leave, assume attendance through the selected horizon. “Attend until X” runs that assumption through X, then the selected leave plan; reject overlap between forced attendance and leave. Dates beyond cutoff contribute nothing.
- **Recovery:** for exact p < 1, required additional attended periods r = max(0, ceil((pT − A)/(1 − p))). Walk the actual schedule to find the first date when every enforced bucket passes. With p = 1 and any past absence, finite recovery is impossible. Rounded rules use the same schedule walk with their eligibility predicate. Return “not before cutoff” if no date works. A numeric period target alone is not a recovery date.
- **OD:** approved, within-cap absent periods are excluded from the denominator, never added to A: T' = T − O. Count distinct covered dates for the cap, including earlier OD in the semester; reject over-cap requests rather than silently choosing days. Missing approval, cap history or confirmed cap basis makes an OD projection conditional. Do not subtract exclusions twice from an already adjusted snapshot.
- **Cancellation:** remove that occurrence from both schedule totals and any attendance contribution. If previously marked present, subtract w from both A and T; if absent, subtract w only from T. Cancellations inside snapshot history require a corrected snapshot. Holidays behave like cancellations, not absences.
- **Medical/condonation:** medical absence normally remains in T. At Stanley, 65% ≤ eligibility < 75% is potentially condonable with medical evidence and approval, at ₹2000; it is not ordinary compliance. Below 65% is below the stated minimum. Never use condonation to inflate the normal safe-skip count.

Safety warnings repeat calculations at min(100%, normal threshold + buffer). Show legal shortage, buffer shortage, estimate uncertainty and approval conditions separately. Sunday make-ups count only when entered as confirmed extra sessions; report required periods and possible fee as costs, never promise that paying or attending a Sunday guarantees eligibility.

## Decision record: student-owned persistence

**Decision:** versioned JSON download/upload is the MVP source of truth; transient session state holds the working copy. Downloads include semester, rule-pack snapshot, timetable, attendance snapshot, records and plans. Imports validate fully before replacing state; unsupported versions fail with a clear message. Prompt to download after changes; refreshing may lose unsaved work.

**Consequence:** daily tracking would require upload, tap, then download every day, which is too much friction. The MVP uses an attendance snapshot from the class in-charge, updated when new figures arrive. Daily one-tap tracking is a should-have for after the MVP, with browser local storage as its persistence path.

| Option | Trade-off | Decision |
| --- | --- | --- |
| JSON files | Portable, inspectable, no account; manual save and possible stale copies. | MVP; explicit export/import and last-save indicator. |
| Browser local storage | Convenient per device; clearable, unavailable across devices, needs browser integration. | Post-MVP path for daily tracking; retain JSON export as backup. |
| Share links | Convenient but can leak via forwarding/history and face URL-size limits; short IDs need storage. | No personal data links; timetable-only files for v1. |

**Decision: transient Cloud processing is acceptable.** Hosted Streamlit executes Python on its server and uploads enter server memory ([architecture](https://docs.streamlit.io/develop/concepts/architecture/architecture), [uploads](https://docs.streamlit.io/knowledge-base/using-streamlit/where-file-uploader-store-when-deleted)). Store no student data, logs or analytics; use no database, student files on disk or shared student-data caches. State this in the README. [Session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state) is temporary, not durable storage.

## Timetable sharing

Use `.chhutti-timetable.json`: `schema_version`, `kind: timetable`, `timetable_id`, `revision`, optional `college_label/class_label`, `timezone`, semester dates, subjects, slots and confirmed class-wide holidays. Exclude personal attendance, leave, notes and approvals. One student enters the shared WhatsApp image manually and exports; classmates preview subjects, weights and dates before importing. No OCR in v1. Stable slot IDs plus date identify occurrences; importing a new timetable replaces the old one after a preview. Personal cancellation marks are excluded from timetable exports.

## Repository layout

```text
app.py                     # Streamlit entrypoint
src/chhutti/engine/         # models, rules, schedule, ledger, calculate, simulate
src/chhutti/adapters/       # yaml_rules, json_files, timetable_share, calendars
src/chhutti/ui/             # setup, dashboard, tracking, planner, explanations
rule_packs/                # reviewed YAML and clearly labelled drafts
tests/                     # unit/, properties/, golden/, fixtures/ (no real student data)
docs/                      # research, plan, evidence, Codex log
pyproject.toml             # Python 3.12, dependencies, pytest and ruff configuration
requirements.txt           # pinned deployment dependencies
.github/workflows/checks.yml
```

## Testing strategy

Unit tests: scope and theory/lab checks; three-period labs; 65/75 boundaries and fee; all rounding modes; zero history; OD cap, approval and deduplication; cancellations; cutoff inclusion; weekly expansion; unknown/estimated history; snapshot replacement; JSON validation; sharing privacy; ICS timezone/all-day boundaries if included. CI runs pytest and ruff; engine import check rejects Streamlit dependencies.

Hypothesis invariants: 0 ≤ A ≤ T; percentages stay in [0,100]; attendance cannot reduce percentage; absence cannot increase it; approved absence exclusion cannot lower it; cancellation is idempotent; ordering records changes nothing; each occurrence counts once; equivalent weighted totals agree; aggregate equals the ratio of sums; no post-cutoff effect; raising thresholds cannot increase safe skips; exact safe-skip boundary passes and one extra period fails when capacity is not schedule-limited; reported recovery is the earliest passing date; serialization preserves models; original inputs remain unchanged by simulation. Exempt undefined T = 0 and explicitly conditional cases as appropriate.

Golden semesters use small, hand-calculated synthetic fixtures: Stanley with three-period labs and overall-only history; per-subject student with one failing lab hidden by a healthy overall ratio; Stanley with OD at/over cap and medical band boundaries; rounding near 75%; an estimate/unknown baseline; holiday, cancelled class and confirmed Sunday recovery before/after cutoff. Store expected totals, status, dates and traces independently of engine output. Test two simultaneous UI sessions for isolation and one full export/reload/import journey.

## Build order: one item per GitHub issue

All dates below are Dec 2026. P1–P11 are GitHub issues #2–#12 (PR #1 took number 1). Must-haves take priority over optional rows.

| Issue / date | Depends on | Model / effort | Acceptance criteria |
| --- | --- | --- | --- |
| P1 · 10 Dec · Contracts and skeleton | — | GPT-6.2-Sol medium | Models and validation defined; Python 3.12 packaging, pytest and ruff run; engine imports without Streamlit. |
| P2 · 11 Dec · Rule packs | P1 | GPT-6.2-Sol medium | Both examples validate; custom rules use same schema; unknown policy fields surfaced; per-kind thresholds and rounding covered. |
| P3 · 11 Dec · Schedule and ledger | P1, P2 | GPT-6.2-Sol medium | Weighted occurrences, snapshots, unknown records, cutoff, cancellation and extra sessions behave as specified. |
| P4 · 12 Dec · Calculation engine | P2, P3 | GPT-6.2-Sol high (calculation correctness) | Both scopes, margins, skips, safety buffer, medical bands, OD exclusions/cap and traces pass unit and property tests. |
| P5 · 13 Dec · Leave and recovery | P4 | GPT-6.2-Sol high (calculation correctness) | Inclusive date ranges, attendance-until-X and earliest recovery work on goldens; impossible/unknown results explained. |
| P6 · 13 Dec · JSON and timetable sharing | P1, P3 | GPT-6.2-Sol medium | Round trips preserve state; timetable-only export excludes personal data; new timetable replaces the old one after a preview; invalid import leaves state intact. |
| P7 · 14 Dec · Setup and snapshot updates | P2, P3, P6 | GPT-6.2-Sol medium | Preset/custom forms, overall-only and estimate/unknown start, request message, timetable import, snapshot updates and editable cancellations work. |
| P8 · 15 Dec · Dashboard and planner UI | P4, P5, P7 | GPT-6.2-Sol medium; GPT-6.1 Terra medium for UI screenshots | All must-have outputs visible, including class units, uncertainty and show-the-math; no UI arithmetic; phone-width flow usable. |
| P9 · 16 Dec · Optional medical/OD and costs | P8 | GPT-6.2-Sol medium | If capacity permits: approval-aware modes, cap messages, conditional fee and confirmed make-up costs; otherwise explicitly deferred. |
| P10 · 16 Dec · Optional calendar and best days | P5, P6, P8 | GPT-6.2-Sol medium | If capacity permits: bounded holiday ICS import, scenario-labelled must-attend export, requested-duration search ranked by missed periods; otherwise deferred. |
| P11 · 18 Dec · Freeze and deploy | P1–P8; included optional work | GPT-6.2-Sol medium | Goldens/properties and ruff pass; Community Cloud smoke check, isolated sessions, mobile demo and backup round trip pass; no student persistence; tag frozen MVP. |

**17 Dec: spare day** for overruns and integration fixes; no planned feature work.

19–25 Dec: bug fixes, classmate walkthroughs, evidence, demo recording and submission text only. 26 Dec: submit. If behind on 16 Dec, drop P9/P10 immediately and use 17 Dec for integration. Stretch work is outside this schedule.

## Development workflow

Every issue gets its own branch and pull request. Each PR gets @codex review. CI (pytest + ruff) must pass before merging. Log every Codex session in `docs/CODEX_LOG.md`.

## Risks and decisions

- **Privacy decision:** transient processing on Streamlit Cloud is acceptable; no stored student data, logs or analytics. State this in the README.
- **Policy decisions:** the Stanley preset uses the 2023–24 regulations. Use exact rounding until confirmed, so students get warned early. The OD cap is 28 calendar days, labelled provisional. Still confirm OD cap history and the exam cutoff. Verify a specific JNTU college's regulation before calling its preset official.
- **Future schema work — pregnancy-related condonation:** Osmania University's B.E. 2018–19 regulations, clause 3.3(b), provide conditional medical relief from 60% up to (but excluding) 75% for pregnancy-related attendance shortages, with certification, approval and a once-per-degree fee provision. Support a distinct condonation band and its conditions alongside the ordinary band from 65% to below 75%. The draft preset covers ordinary medical condonation only. [Osmania University B.E. 2018–19 regulations](https://www.osmania.ac.in/Syllabus_2019/EngineeringNew/BE-12-Rules_and_regulations-2018-19.pdf#page=4).
- **Future schema work — programme-wide approved leave limits:** clause 3.5 of the same regulations permits qualifying approved activity absences for up to four weeks of instruction and restricts their use to one occasion across the degree. Extend the semester-only OD model to represent this programme-wide restriction and confirm the counting and cap rules before enabling OD for the draft. [Osmania University B.E. 2018–19 regulations](https://www.osmania.ac.in/Syllabus_2019/EngineeringNew/BE-12-Rules_and_regulations-2018-19.pdf#page=4).
- **Baseline decision:** students get attended/total periods from the class in-charge; overall totals are enough at Stanley. Still confirm how historical OD and lab weights are reflected in portal totals.
- **Schedule decision and risk:** Sunday make-ups count only when entered as extra sessions. Who confirms cancellations remains open. The student owns corrections in v1; stale timetables mean conditional forecasts.
- **Scope:** the short build window is tight. Shared timetable import is essential; live teacher updates, OCR, accounts and group trips are excluded.
- **Validation:** one-college group evidence cannot establish per-person pass targets. Test setup time, forecast comprehension and recovery warnings individually with Stanley and another college before making trust claims.

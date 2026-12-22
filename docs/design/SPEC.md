# P12 UI redesign specification

This is a design and implementation specification, not an implementation. The approved PNGs and HTML are visual references; example data and fixed 75% labels in them are not rules. Preserve all existing setup, cancellation, attendance correction, planner, trace, import and backup capabilities. `app.py` currently renders dashboard and planner together and setup in an expander; the redesign reorganizes these, without changing engine calculations or inventing rule values.

## Design tokens

The following tokens reproduce `chhutti_design_system.md`; the design uses the same semantic success and warning palette in both themes. Use explicit paired text tokens, never assume an arbitrary foreground is readable on an arbitrary surface. `max-w-3xl` in the HTML is 768px; the 768px navigation breakpoint follows the mockup's `md` convention. Radius and spacing are pixels, not rem-dependent approximations.

```css
:root {
  --font-display: 'Wix Madefor Display', sans-serif;
  --font-body: 'Instrument Sans', sans-serif;
  --font-mono: 'Source Code Pro', monospace;
  --display-lg: 700 40px/46px var(--font-display); --display-lg-tracking: -0.5px;
  --display-mobile: 700 32px/38px var(--font-display); --display-mobile-tracking: -0.4px;
  --headline-lg: 700 28px/34px var(--font-display); --headline-lg-tracking: -0.3px;
  --headline-md: 600 22px/28px var(--font-display); --headline-md-tracking: -0.2px;
  --title-lg: 600 18px/24px var(--font-display);
  --title-md: 600 16px/22px var(--font-body);
  --body-lg: 400 16px/24px var(--font-body);
  --body-md: 400 14px/20px var(--font-body);
  --label-lg: 600 14px/20px var(--font-body); --label-lg-tracking: 0.1px;
  --label-md: 600 12px/16px var(--font-body); --label-md-tracking: 0.2px;
  --label-sm: 500 12px/14px var(--font-body); --label-sm-tracking: 0.2px;
  --mono-sm: 500 12px/16px var(--font-mono);
  --space-xs: 4px; --space-sm: 8px; --space-md: 12px;
  --space-lg: 16px; --space-xl: 24px; --space-section: 32px;
  --page-margin: 16px; --content-max: 768px;
  --radius-sm: 8px; --radius-default: 12px; --radius-md: 12px;
  --radius-lg: 16px; --radius-xl: 20px; --radius-full: 9999px;
  --shadow-sm: 0 2px 10px rgba(24, 28, 28, .04);
  --motion-state: 150ms ease-out; --motion-enter: 240ms cubic-bezier(.2, 0, 0, 1);
  --success: #15803D; --on-success: #FFFFFF; --success-container: #DCFCE7; --on-success-container: #14532D;
  --warning: #B45309; --on-warning: #FFFFFF; --warning-container: #FEF3C7; --on-warning-container: #78350F;
  --primary: #005C55; --on-primary: #FFFFFF; --primary-container: #0F766E; --on-primary-container: #A3FAEF;
  --secondary: #466460; --on-secondary: #FFFFFF; --secondary-container: #C5E6E1; --on-secondary-container: #4A6864;
  --tertiary: #7F4025; --on-tertiary: #FFFFFF; --tertiary-container: #9C573A; --on-tertiary-container: #FFE5DB;
  --error: #BA1A1A; --on-error: #FFFFFF; --error-container: #FFDAD6; --on-error-container: #93000A;
  --background: #F7FAF8; --on-background: #181C1C;
  --surface: #F7FAF8; --surface-dim: #D7DBD9; --surface-bright: #F7FAF8;
  --surface-container-lowest: #FFFFFF; --surface-container-low: #F1F4F3; --surface-container: #EBEFED;
  --surface-container-high: #E5E9E7; --surface-container-highest: #E0E3E1;
  --on-surface: #181C1C; --surface-variant: #D9E5E2; --on-surface-variant: #3E4947;
  --outline: #6E7977; --outline-variant: #BDC9C6;
  --inverse-surface: #2D3130; --inverse-on-surface: #EEF1F0; --inverse-primary: #80D5CB;
}
[data-theme='dark'] {
  --primary: #80D5CB; --on-primary: #003733; --primary-container: #0F766E; --on-primary-container: #A3FAEF;
  --secondary: #ACCDC8; --on-secondary: #173532; --secondary-container: #304E4B; --on-secondary-container: #9EBFBA;
  --tertiary: #FFB598; --on-tertiary: #552007; --tertiary-container: #9C573A; --on-tertiary-container: #FFE5DB;
  --error: #FFB4AB; --on-error: #690005; --error-container: #93000A; --on-error-container: #FFDAD6;
  --background: #101414; --on-background: #E0E3E1;
  --surface: #101414; --surface-dim: #101414; --surface-bright: #363A39;
  --surface-container-lowest: #0B0F0E; --surface-container-low: #181C1C; --surface-container: #1C2020;
  --surface-container-high: #262B2A; --surface-container-highest: #313635;
  --on-surface: #E0E3E1; --surface-variant: #3E4947; --on-surface-variant: #BDC9C6;
  --outline: #889391; --outline-variant: #3E4947;
  --inverse-surface: #E0E3E1; --inverse-on-surface: #2D3130; --inverse-primary: #006A63;
}
```

Numbers and dates use `font-variant-numeric: tabular-nums`. Respect reduced-motion preferences. The dark selector is an implementation hook; reliably synchronize it with the Streamlit theme or offer an accessible explicit theme control. Do not assume CSS can read Streamlit's theme state.

## Local assets and privacy

Bundle Wix Madefor Display (600, 700), Instrument Sans (400, 500, 600), Source Code Pro (500), and the required Material Symbols Outlined icons or equivalent licensed local SVGs, including complete applicable license and attribution files in the repository. Use local `@font-face` and local icon assets. Configure Streamlit-supported local static serving and verify deployed paths, font loading, licensing and offline behavior. Do not copy the HTML's Google Fonts, Material Symbols, Tailwind CDN, remote images, or any other external runtime asset request. Package any welcome illustration locally with its license or replace it with a locally authored illustration. Audit browser network requests including Streamlit and chart resources with a fresh cache; do not add telemetry.

**Privacy copy must be accurate:** Streamlit sends widget data to the Streamlit server over its session connection and processes it in server memory. Local assets do not make the app browser-only. Replace “nothing leaves your browser” and “stays in this browser session” with the existing accurate server-session wording in `app.py`, subject to the actual hosting policy. Downloads are explicitly initiated by the student. True browser-only operation requires a separate client-side architecture and is outside a CSS redesign.

## Components and implementation

Use semantic, escaped `st.markdown` HTML/CSS for noninteractive cards and simple SVG visuals; never interpolate unescaped student input into HTML. Provide a text equivalent for every SVG. Keep actions in native, labelled Streamlit widgets, not inert HTML links or JavaScript injected into markdown. CSS selectors targeting Streamlit internals are version-sensitive; isolate them, preserve focus states and test on the pinned version. `show_math` in `ui/dashboard.py` remains the accessible trace disclosure for every computed result.

| Component | Construction and replacement |
|---|---|
| Status card and gauge | HTML card, badge and accessible SVG ring with actual `display_pct` and `threshold_pct`; use a textual value and threshold alongside it. Replaces the top summary in `ui/dashboard.py` `render_dashboard`/`render_bucket`. Do not draw an exact gauge for unknown or estimated attendance. |
| Metric tile | HTML card with labelled engine value and trace access; replaces dashboard summary output in `ui/dashboard.py`. Respect class versus weighted-period units. |
| Subject card and threshold marker | HTML card, progress bar with text equivalent, marker at that bucket's actual `threshold_pct`; replaces per-bucket `render_bucket` in `ui/dashboard.py`. Preserve separate theory/lab thresholds. |
| Chart card | Native `st.line_chart` if a properly traced series is added; no separately declared chart library exists in `requirements.txt`. Use a table/text alternative and labelled threshold. Current simulation timeline is unpopulated, so show a traced baseline/post-leave/cutoff comparison without connecting invented points, or omit chart pending engine support. Replaces/extends forecast presentation in `ui/dashboard.py` and `ui/planner.py`. |
| Verdict card | HTML status content plus native trace disclosure; use existing `_cutoff_verdict` logic in `ui/planner.py`, retaining OD uncertainty, conditional language and forecast assumptions. |
| Impact tiles | HTML cards for baseline, post-leave, projected and recovery, with each bucket and trace; reorganize `ui/planner.py` `_render_forecast` and `_recovery`. |
| Missed-classes list | HTML text rows or native containers; use existing `_missed_classes` in `ui/planner.py`, matching IDs to timetable for times and names. Keep separate pre-leave absences and show weighted units and traces. |
| Provisional note | HTML note plus native disclosure/button for details; replace `render_rule_note` in `ui/dashboard.py`, reused by planner. Show actual `unverified_items(rule_pack)` and warnings. |
| Stepper | Native navigation buttons or segmented control and session state; visual progress via HTML with text/current-step semantics. Reorganize `ui/setup.py`, `ui/timetable.py` and `ui/snapshot.py`, retaining validation and ability to revisit steps. |
| Backup card | Native download/upload widgets in styled container; reorganize backup controls in `ui/setup.py` and session helpers in `ui/_session.py`. Do not imply an account or automatic persistence. |
| Privacy note | Static text in `app.py` and setup/welcome; accurately describe server memory and explicitly initiated downloads. |

## Screen mapping and trace contract

**Every computed attendance number** must be an engine result with a corresponding `CalculationTrace` available via “Show the math”; display formatting and joining an existing ID to its input name are allowed, arithmetic and eligibility comparisons in UI are not. Dates, labels and values directly entered by a student, and static step numbers, are input/wayfinding rather than computed results; identify their source below. Do not invent calculation traces for them. Where no result/trace exists, omit the number until the engine supplies one. Render unavailable values as “Unknown”, never zero. Trace sources, rule paths, assumptions, exact/estimate quality and rounding must remain inspectable. Aggregate and per-subject results never substitute for one another.

| Screen / mockup content | Authoritative source and treatment |
|---|---|
| Welcome: app name, question, buttons, illustration | Static copy; setup/sample actions must actually work. The sample preview percentage, “3 days”, and 75% rule are illustrative only: label an isolated synthetic sample explicitly and derive any displayed numerical result from its own traced engine result; otherwise omit. Never imply one institution's rule applies to everyone. |
| Shared header: degree/college and cutoff | `RulePack.label` or `Semester.label` as appropriate; `Semester.exam_cutoff_date` is input, not a calculated recovery date. Do not invent “B.E.”. Tab labels are navigation. |
| Overview aggregate: status, percentage, minimum | `DashboardResult.overall_status`; single `buckets[0].display_pct`, `threshold_pct`, `threshold_met`, `close_to_line`, `in_condonation_band`, `quality` and matching `BucketResult.traces` (`display_pct`/percentage and `threshold_pct`); use trace metrics as actually emitted, not rounded display values for decisions. Aggregate scope comes from `RulePack.scope`. |
| Overview per subject: failing subject, percentage, marker, count | Each enforced `BucketResult.bucket_id` joins `Subject.id`/`name`; `display_pct`, `A`, `T`, `threshold_pct`, `threshold_met`, `next_class_skip_count`, `recovery_class_count` and matching traces. `A`/`T` are counted weighted periods or sessions per `RulePack.counting.mode`, not always “classes”. “Weakest subject” ranking is not a result: omit until engine supplies a traced selection, or show all failing buckets without ranking. Overall percentage in a per-subject mockup is not an enforced bucket and must not imply eligibility; omit unless a separately traced informational aggregate is produced. Subject count is not traced: omit pending a result. |
| Overview safety, classes missable | `DashboardResult.next_class_skip_count` and corresponding dashboard trace, or a bucket's `next_class_skip_count` and trace when clearly labelled; this is the safe prefix of the actual upcoming schedule, not arbitrary days off. `buffer_next_class_skip_count` is separate and must be labelled as the safety-buffer scenario. |
| Overview recovery | Call `engine.simulate.recovery_date` with current ledger, schedule, rules, evaluation date and cutoff; `RecoveryResult.date`, `status`, `reason`, `trace`, and `requirements[*].required_periods`/`trace`. Distinguish already passing, unknown and horizon/cutoff failure. Do not show a date when none exists. |
| Overview chart: today, leave, recovery, cutoff, percentages, threshold and axis ticks | The cutoff is `Semester.exam_cutoff_date`, today `DashboardResult.evaluated_at`; current and forecast point sources are the corresponding bucket results and traces. `SimulationResult.timeline` is declared but `simulate_leave` does not populate it. No complete time series, plotted recovery percentage, shaded interval or traced tick values are currently produced. Do not fabricate the graph; use the chart fallback above. Dates of a selected leave are `LeavePlan.start_date`/`end_date`. |
| Subject list: subject type and timetable | `Subject.name`/`kind`, `Timetable.slots` and `extra_sessions`; subject percentages and marker from that subject's bucket and traces. “Attend next N” only if the appropriate `recovery_class_count` and trace exist; otherwise show traced `RecoveryRequirement.required_periods`, correctly labelled. |
| Provisional: number and review | `engine.rules.unverified_items(rule_pack)` returns strings, not a traced count of rules. Show “Rules need confirmation” with the actual list and `DashboardResult.warnings`/`SimulationResult.warnings`; omit “6 rules”. This is distinct from conditional eligibility and provisional OD. |
| Plan leave: dates, type, approval | User inputs become `LeavePlan.start_date`, `end_date`, `leave_type`, `approved`, optional `attend_until_date`; use existing validation. Medical absence and OD treatment retain current warnings. |
| Plan leave: verdict | `SimulationResult.projected` at its `evaluated_at`, its bucket threshold/OD flags and traces; existing `_cutoff_verdict` accounts for provisional OD. State the forecast horizon accurately: only call it exam cutoff when it actually is the cutoff. College determines eligibility; condonation is not normal compliance. |
| Plan leave: before, right after, at exam | `SimulationResult.baseline`, `post_leave`, `projected`, respectively; for each enforced bucket use `display_pct`, quality and traces. Do not fall back from absent `post_leave` to projected while labelling it right after leave. `bucket_changes[*].percentage_points` and its trace supply any change, not UI subtraction. |
| Plan leave: recovery | `SimulationResult.recovery.date`, `status`, `reason`, `trace` and requirement traces; it assumes attendance after leave through the forecast horizon. `recovery_date` is an alias value, without a separate trace. |
| Plan leave: missed list | `SimulationResult.missed_occurrences` and `pre_leave_missed_occurrences`: `date`, `subject_id`, `periods`, `occurrence_id`; matching `SimulationResult.traces` keyed by occurrence ID explain weight. Join subject name/kind and slot or extra-session `start_time` by occurrence ID, as in `ui/timetable.py`. Do not infer a lab-specific percentage from `Subject.kind`. List length and remaining-class count have no aggregate trace; omit mockup counts pending traced engine totals. |
| Plan leave: “if extended past [date]” | No existing result identifies the first unsafe extension. Omit until an engine-produced, traced search result exists; never infer it from the current plan. |
| Setup: college, semester, holidays, timetable, starting attendance | Inputs are `RulePack.label`, `status`, `thresholds`, `od`, `condonation`; `Semester.start_date`, `exam_cutoff_date`, `holidays`; `Timetable.subjects`, `slots`, `extra_sessions`; `AttendanceSnapshot.as_of`, `quality`, `buckets`. Holiday names are not in `Semester.holidays`; show dates only. Step numbers are fixed navigation labels. Use existing setup, snapshot and timetable modules, including cancellations, imports and validation. |
| Setup: backup, share, message | Existing local download/upload and timetable-sharing adapters; message comes from `ui.snapshot.class_in_charge_message`. Clipboard support is not supplied by native Streamlit: use selectable text/download or an accessible supported component, subject to privacy and local-asset requirements. |
| Status examples: range and unrecorded list | `BucketResult.worst_case_pct`, `best_case_pct`, `unrecorded_only_count` and corresponding bucket traces where supplied. `LedgerResult` and schedule/records identify unrecorded occurrences; do not present a guessed list or offer bulk confirmation without an actual supported action. If provenance is unavailable, show the range and guidance to update attendance. |

## State selection

Use engine flags/status, not comparisons of formatted percentages. Estimate/unknown are quality qualifiers and take precedence over exact-looking presentation. In per-subject scope, describe each relevant bucket and do not let one passing bucket hide another failing or unknown bucket. For a summary, use `DashboardResult.overall_status` and show the affected buckets; calculate recovery independently using the engine.

| Display state | Trigger and copy |
|---|---|
| Unknown | Any required result has `quality == 'unknown'`, `threshold_met is None`, or overall status unknown: “Not enough information”; no exact gauge or verdict. |
| Estimate | Any relevant `quality == 'estimate'`: show traced worst/best range and explicitly label estimate and any worst-case assumptions. A conditional/safety outcome remains qualified, not a guaranteed exact result. |
| Can't recover | When relevant recovery `status == 'not before cutoff'` or `impossible`, say it cannot reach the normal minimum by the cutoff under the stated attend-all assumption. `not before horizon` means only not within that horizon; never call it cutoff failure unless the horizon is the cutoff. |
| Condonation band | `BucketResult.in_condonation_band`, with engine `status == 'conditional'` where applicable: conditional relief may be possible, never normal compliance. Display configured `RulePack.condonation` grounds, approval/certificate and fee only when known, and corresponding traces. |
| Below minimum | `threshold_met is False` / `status == 'below_minimum'`, unless a more specific recovery or condonation state applies. Show the relevant bucket and traced recovery result. |
| Close to the line | A compliant bucket has `close_to_line == True`, defined by engine's configured safety buffer, not necessarily zero skips. Say “can't miss any class” only when the relevant traced `next_class_skip_count == 0`; otherwise report the actual count. |
| Safe | Normal `overall_status == 'compliant'`, all required buckets known/exact and no applicable close-to-line flag; show traced capacity if known. Provisional OD and rule uncertainty must remain visible. |

Recovery failure and condonation can coexist: show the recovery outcome and conditional relief separately. Never suppress an unknown bucket behind a safe badge. Preserve the engine's exact eligibility and rounding rules, including provisional OD flags; UI status selection must not recalculate the threshold.

## Responsive layout and Streamlit constraints

At approximately 380px use 16px page gutters, stacked cards, 12–16px vertical gaps, and three compact metric tiles only if their labels remain readable; otherwise wrap. The approved mockup places Overview, Plan leave and Setup in a persistent bottom bar. At 768px and wider use a centered maximum 768px shell, header and top tabs, with wider card padding and the same ordered content. Provide bottom safe-area spacing and enough scroll padding so controls are not obscured. Welcome and setup must remain usable at 200% zoom and narrow widths.

Streamlit renders widgets in its own DOM, reruns on interaction, and native `st.tabs` are top-oriented; markdown HTML cannot directly host working native widgets or reliably implement a fixed, stateful native bottom navigation. Closest approach is a native `st.radio`/segmented control or buttons with session-state routing, CSS positioned only if verified in the pinned version and responsive viewport. If stable fixed placement cannot be achieved without fragile DOM tricks or an added component, use accessible native in-flow navigation with repeated navigation at the end; document the difference. Preserve keyboard order, focus and selected state across reruns. Avoid relying on CSS reordering to create a misleading keyboard order. Native charts/widgets may constrain exact styling; prioritize readable function and traces.

## Accessibility and contrast

WCAG AA requires at least 4.5:1 for normal text and 3:1 for large text; target 4.5:1 for all text, including small badges. Non-text controls, focus indicators and meaningful graph marks need 3:1 against adjacent colors. Status uses an explicit label and icon/pattern as well as color. Gauges and bars require visible numerical text and accessible names; charts require a table or text alternative. Native controls need programmatic labels, visible keyboard focus, sufficient touch targets, logical heading order, error text and reduced-motion support. Do not use outline-variant hairlines as the sole control boundary or focus indicator.

Approved text/background combinations below have contrast ratios calculated from the exact token hex values, rounded to two decimals. Restrict components to these pairs; any other pair, including translucent overlays or hover/disabled states, must be measured on its composited background before release. Do not put small colored status text on dark surfaces using the unchanged light status colors; use the paired container text or verified dark error/primary pairs below.

| Text / background | Ratio | Use |
|---|---:|---|
| `#181C1C` / `#F7FAF8` | 16.36 | Light body on page |
| `#181C1C` / `#FFFFFF` | 17.19 | Light card text |
| `#3E4947` / `#FFFFFF` | 9.34 | Light card secondary text |
| `#005C55` / `#FFFFFF` | 7.89 | Light card link/brand |
| `#FFFFFF` / `#005C55` | 7.89 | Primary button |
| `#FFFFFF` / `#0F766E` | 5.47 | Primary container button |
| `#A3FAEF` / `#0F766E` | 4.56 | Primary container text |
| `#4A6864` / `#C5E6E1` | 4.57 | Light secondary container |
| `#FFE5DB` / `#9C573A` | 4.56 | Tertiary container |
| `#FFFFFF` / `#15803D` | 5.02 | Success filled |
| `#FFFFFF` / `#B45309` | 5.02 | Warning filled |
| `#15803D` / `#FFFFFF` | 5.02 | Success on white |
| `#B45309` / `#FFFFFF` | 5.02 | Warning on white |
| `#BA1A1A` / `#FFFFFF` | 6.46 | Error on white |
| `#FFFFFF` / `#BA1A1A` | 6.46 | Error filled |
| `#14532D` / `#DCFCE7` | 8.30 | Success badge |
| `#78350F` / `#FEF3C7` | 8.15 | Warning badge |
| `#93000A` / `#FFDAD6` | 7.24 | Light error badge |
| `#E0E3E1` / `#101414` | 14.35 | Dark page text |
| `#E0E3E1` / `#0B0F0E` | 14.92 | Dark card text |
| `#BDC9C6` / `#1C2020` | 9.66 | Dark secondary text |
| `#003733` / `#80D5CB` | 7.71 | Dark primary button |
| `#9EBFBA` / `#304E4B` | 4.58 | Dark secondary container |
| `#FFDAD6` / `#93000A` | 7.24 | Dark error badge |
| `#FFB4AB` / `#101414` | 10.92 | Dark error text on page |
| `#80D5CB` / `#101414` | 10.86 | Dark primary text on page |

Use the listed pairs exactly; the full palette is not a blanket approval to combine other tokens. Test all actual rendered pairs, charts and native widget states in both themes, including borders, markers, focus, overlays and disabled text; revise foreground or background where needed.

## Gaps and decisions required

1. **Browser-only promise:** incompatible with current hosted Streamlit architecture. Use accurate server-session copy; a browser-only build requires a separately scoped architecture decision.
2. **Projection timeline/chart:** `TimelinePoint` exists but `simulate_leave` never fills `timeline`; no traced full series, recovery-point value, axis ticks or leave shading. Prefer a traced comparison table until engine support is designed and tested; never interpolate values.
3. **Weakest subject, informational overall, list/remaining counts, and unsafe extension:** no traced result contract for these mockup claims. Omit pending explicit engine results; subject scope must remain distinct.
4. **Estimate and recovery:** unknown or estimated data cannot produce an exact promise. Show engine ranges, quality and assumptions. A bulk “I attended all” action requires explicit implementation and confirmation semantics; use existing record-entry controls until then.
5. **Mockup copy and data:** 75%, fixed fee, course names, calendar examples, and specific condonation conditions are examples, not defaults. Show actual rule pack and input values only. Holiday names and lab percentage are not available from the relevant models.
6. **Fixed mobile tabs and exact styling:** native Streamlit cannot guarantee the mockup's fixed bar or embed native controls inside arbitrary HTML. Use the accessible native navigation fallback above, and test real devices.
7. **Local assets and network:** fonts, icons, licenses and local static configuration must be added during implementation, not this spec step. Audit the deployed app for all outbound asset requests; Streamlit session traffic to its host remains necessary.
8. **Trace coverage:** some mockup counts and chart annotations have no `CalculationTrace`; the implementation must either add a tested pure-engine result/trace or omit them. Input values and static navigation labels should be identified as such.
9. **Visual token contrast:** some paired design tokens are close to the AA threshold; use exact approved pairs and verify every rendered state. Additional dark status combinations need measured foregrounds, not unverified reuse of light text colors.

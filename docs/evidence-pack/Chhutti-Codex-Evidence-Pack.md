# Chhutti | Codex Evidence Pack

**Build with Codex challenge · v1.2.0**

Attendance leave planning for Indian college students.

Builder — Matam Padmini (solo)

Workshop — GeeksforGeeks × OpenAI “Build with Codex”, 28 Nov 2026

Live app — [chhutti.streamlit.app](https://chhutti.streamlit.app/)

Repository — [Padmini-Matam/chhutti-planner](https://github.com/Padmini-Matam/chhutti-planner)

Releases — [v1.0.0, v1.1.0, v1.2.0](https://github.com/Padmini-Matam/chhutti-planner/releases)

![Live desktop overview](../evidence/40-live-redesign-overview.png)

<div class="pagebreak"></div>

## Executive summary

Chhutti answers the question “Can I take this leave without falling below my college's attendance minimum?” It plans against a student's own timetable and rules, shows projected attendance, safety margin and recovery dates, and explains every displayed number.

<div class="metrics"><div><strong>411</strong>tests</div><div><strong>22</strong>merged PRs</div><div><strong>29</strong>recorded local sessions</div><div><strong>3</strong>releases</div><div><strong>3</strong>student testers</div></div>

The numbers reflect the v1.2.0 evidence snapshot, including the original 29 local session records and the 22 merged PRs retrieved for that snapshot.

| Stage | Result |
|---|---|
| Understand | Nine interviews tested assumptions. Three students subsequently validated v1.1.0. |
| Plan | Pure, exact-arithmetic engine and a staged, reviewable build plan. |
| Build | Engine, adapters, Streamlit UI, setup workflow and timetable upload. |
| Test | Unit, property, golden, UI and deployment regressions. |
| Review | GitHub and private Codex reviews, with explicit decisions and fixes. |
| Document | Project instructions, design spec, README, log and evidence pack. |
| Ship | Three releases, deployed live and checked on desktop and phone. |
| Automate | Nightly browser checks, automated failure issues, policy skill and weekly health check. |

**Open the evidence**

- [Live app](https://chhutti.streamlit.app/)
- [Repository](https://github.com/Padmini-Matam/chhutti-planner)
- [Evidence index](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/EVIDENCE.md)
- [77-second captioned demo](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/evidence/43-demo.mp4)

<div class="pagebreak"></div>

## 1. Lifecycle coverage

### 1. Understand

Problem statement, two personas (per-subject and aggregate colleges), assumptions with "Pass if" targets, university rules table. Interviews with 9 students (1st–4th year, AI&DS, IT, CSE, AI&ML, EEE). Findings: A1 and A2 failed (students don't know their college's rule or how labs are weighted), which changed the design.

**Codex surface and model** — Written by me; Codex not used for the interviews. The session log records GPT-6-Luna CLI assistance with research-document drafts and revisions.

**Evidence** — [01_understand.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/01_understand.md), [02_findings.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/02_findings.md)

#### P14 student validation (23 Dec)

Three students tried v1.1.0 on their own devices (CSE 5th sem, AI&DS 4th sem, AI&ML 2nd sem; recorded without names, see the "Validate" section of [02_findings.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/02_findings.md)). All three said they would use it and named privacy as a reason (*"having it private is super… We all will definitely use it"*), so assumption A7 moved to **Pass**. They also showed where setup hurt:

| Student said| What it revealed | Built |
|---|---|---|
| Typing the whole timetable takes too long; upload Excel or a photo | Manual entry is the biggest setup cost | **PR #35:** Excel/CSV upload with downloadable templates, row-numbered errors, sheet picker, preview before applying. Photo reading deliberately **not** built: unreliable, and it would send images to an outside service |
| 70 students typing the same timetable | "Share with classmates" already existed but nobody found it | **PR #34:** import/share shown first on the Timetable step and on Welcome |
| No Next button after step 1 | The stepper was only a visual guide | **PR #34:** working Next/Back with progress |
| Is my data stored? No field for my name? | Privacy by design, but unexplained | **PR #34:** "Nothing is saved… download your backup"; "No name or account needed" |
| Only for Stanley? | Custom college rules already existed | **PR #34:** Welcome says it works with your college's own rules |

### 2. Plan

Architecture: a pure engine (no I/O, no clock, Decimal/Fraction only, traces for every number), strict YAML rule packs, build order P1–P11 with a model and effort chosen per step. Revised after my review.

**Codex surface and model** — Codex · GPT-6.2-Astra · High

**Evidence** — [03_plan.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/03_plan.md), `03-astra-high.png`

#### P12 redesign planning

**Plan before build:** GPT-6.2-Sol (High) gave a file-by-file plan; I asked for a more concrete one before saying "go".

### 3. Build

Engine (models, rules, schedule, ledger, calculate, simulate), adapters (strict YAML, JSON backup, timetable sharing), Streamlit UI. One issue → branch → PR per step.

**Codex surface and model** — Codex app + CLI · GPT-6.2-Sol

**Evidence** — `08-app-sol62.png`, PR history

#### P12 redesign (22–23 Dec, PR #29)

I wasn't satisfied with the first UI (plain text on a dark background), so the redesign went through its own mini-lifecycle:

**Build** in staged commits, engine untouched.

#### P14 implementation (PRs #34 and #35)

The five changes in the student validation table above were delivered through PRs #34 and #35.

**Check before building:** for P14a, Codex first reported what already existed (custom rules: yes; timetable import: JSON only), which changed what I asked it to build. For P14b it proposed the template columns and the new `openpyxl` dependency and waited for "go"; I adjusted four points (engineering examples, sheet picker, extra-session warning, a test proving labs can't be counted twice).

### 4. Test

Unit, property-based (Hypothesis; nightly profile 500 examples), hand-calculated golden cases (e.g. 66/89 = 74.16%; 73/96 = 76.04%; recovery 21 Dec 2026), Streamlit AppTests for every display state, a CI smoke test that installs the app exactly as Streamlit Cloud does, a regression that runs the current app against the previous installed package, a test that blocks external asset URLs, and robustness tests for uploaded files (limits, malformed workbooks, formula-like cells, multi-line names, overlaps). 250 tests at v1.0.0 → 291 at v1.1.0 → **411** at v1.2.0.

**Codex surface and model** — Codex · GPT-6.2-Sol

**Evidence** — `tests/`, CI runs

#### P12 browser and package tests

**Human test in a real browser** found a mixed dark/light theme that made labels invisible for anyone in dark mode. The automated tests could not see this.

**CI caught a deployment-only bug:** fonts were found relative to the repo, which works on my laptop but crashes on Streamlit Cloud's normal install. Fixed by packaging the fonts with the code.

### 5. Review

The project generally used two reviews: `@codex review` on GitHub plus a private review in the Codex app's Code Review tab, then a written decisions comment (accept / fix / reject with a reason). Visual reviews by the visual model for UI work. PR #32 was a documented exception (GitHub review only); the merged PR inventory records the available review metadata.

**Codex surface and model** — GitHub Codex review; Codex app Code Review; GPT-6.1-Terra

**Evidence** — `09-github-codex-review.png`, [Section 7](#7-review-decisions-by-pr)

#### P12 visual and correctness reviews

**Visual diff:** GPT-6.1-Terra (High) measured every difference from the mockups → [design/VISUAL_DIFF.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/design/VISUAL_DIFF.md); Sol fixed from that list.

**My review** found the sample was evaluated against the real date, so it would have degraded every day for judges; it is now pinned to its own snapshot date, with a test. A focused declutter round used **Medium** effort.

**Two reviews** found four P1 bugs (one also in the engine); all fixed with regression tests that failed first; the re-review was clean.

#### P14 reviews

**Reviews mattered most here:** on PR #35 the GitHub review found no major issues, but the private review at **High** effort found **six P1s** in how unusual uploads were handled (unbounded error output, double-counted overlaps, silently dropped classes, formula-like cells in exported files, multi-line names rendered as headings, setups too large to back up). On PR #34 it found that Next/Back could silently discard edits and leave attendance stale. All were fixed with regression tests that failed first (36 cases for PR #35). The PR #35 fixes added input validation to `engine/models.py` and overlap detection to `engine/schedule.py`; no calculation changed and all golden tests pass unchanged.

### 6. Document

Project instructions, README, design documents, session log and evidence pack. Repository setup and branch protection are also recorded here. AGENTS.md specifies no guessed rule values, no student data, append-only log and no external runtime assets. CI and branch protection required a PR and a passing checks job, prohibited force pushes, and supported one issue per step.

**Codex surface and model** — Codex CLI and app · GPT-6-Luna · Low for docs

**Evidence** — [AGENTS.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/AGENTS.md), [README](https://github.com/Padmini-Matam/chhutti-planner/blob/main/README.md), [CODEX_LOG](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/CODEX_LOG.md), [design](https://github.com/Padmini-Matam/chhutti-planner/tree/main/docs/design), [evidence pack](https://github.com/Padmini-Matam/chhutti-planner/tree/main/docs/evidence-pack), `05-branch-protection.png`, `06-branch-rules.png`

#### P12 design documents

**Design:** mockups in Google Stitch (used as design inspiration; all code was written with Codex), revised three times so they only show things the engine can actually calculate → `docs/design/stitch-*.png`.

**Spec:** GPT-6.1-Terra (Medium) mapped every number in the mockups to an engine field → [design/SPEC.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/design/SPEC.md). It flagged two problems I had missed: the mockup's "stays in your browser" privacy line was **untrue** for a server-hosted app, and the chart had no real data behind it. Both were removed rather than faked.

Evidence: `33-terra-design-spec.png`, `34-redesign-local-*.png`, `35-network-local-only.png`, `36-compare-*.png`, `37-terra-current-*.png`, `38-after-*.jpg`, `39-final-*.png`.

The index refers to 33-terra-design-spec.png, which was unavailable in the checkout. The design specification itself is present.

### 7. Ship

Streamlit Community Cloud, Python 3.12, pinned `requirements.txt`, smoke-tested by hand on desktop and phone after each release.

**Codex surface and model** — —

**Evidence** — `26-live-deployed.png`, `27-live-dashboard.png`, `28-live-phone.jpeg`, `40-live-redesign-*.png`, `41-live-phone-*.jpeg`

#### P13 deploy hardening (23 Dec, PR #31)

Right after merging P12 I opened the live site: for about a minute it showed an ImportError while Streamlit Cloud redeployed (the new `app.py` briefly ran against the previously installed package), then recovered by itself. Two gaps followed from that: the app could be briefly out of step with its package, and the nightly check only tested that the site answered (an error page still returns HTTP 200). Fixed with GPT-6.2-Sol at **Medium** effort: `app.py` now imports the repository's own code; CI runs the current app against the real pre-P12 package; the nightly check now opens the site in headless Chromium and fails on any error box. My first explanation of the cause was wrong (I assumed Cloud never reinstalls). It was corrected openly on issue #30 rather than left in place.

Releases: [v1.0.0](https://github.com/Padmini-Matam/chhutti-planner/releases/tag/v1.0.0), [v1.1.0](https://github.com/Padmini-Matam/chhutti-planner/releases/tag/v1.1.0), [v1.2.0](https://github.com/Padmini-Matam/chhutti-planner/releases/tag/v1.2.0).

### 8. Automate

Nightly GitHub Action: full tests plus a **real-browser** live-site check (headless Chromium) that fails if the page shows an error, and opens an issue on failure. It caught a real failure (issue #25 → PR #26). A `rulepack-from-policy` Codex skill turned the Osmania University regulations into a draft rule pack; Codex **stopped and asked** instead of guessing values the policy doesn't state. Weekly scheduled Codex health check. Three post-launch iterations driven by feedback and monitoring (P12 redesign, P13 deploy hardening, P14 student-feedback setup and upload).

**Codex surface and model** — GitHub Actions; repo skill · GPT-6.2-Sol; Codex scheduled task · GPT-6-Luna · Low

**Evidence** — `29-nightly-run.png`, `29b-auto-issue.png`, `30-codex-asks-q1.png`, `31-codex-asks-q2.png`, `32-scheduled-task.png`, `42-nightly-browser-check.png`

#### P13 live monitoring

The real-browser nightly check now opens the site in headless Chromium and fails on any error box, including HTTP 200 error pages. CI runs the current app against the real pre-P12 package. Issue #30 records the corrected explanation of the redeploy failure. See PR #31 and 42-nightly-browser-check.png.

## 2. Codex capabilities used

| Capability | How it was used | Evidence |
|---|---|---|
| Codex CLI | Setup, early build steps, docs | `02-low-effort.png` |
| Codex desktop app (local project) | Most build work, linked to the local repo and GitHub | `08-app-sol62.png` |
| Code Review tab (app) | Private reviews before merge (PR #32 was a documented exception) | PR decisions comments |
| GitHub cloud review (`@codex review`) | Second, independent review on reviewed PRs, plus a re-review after fixes | `09-github-codex-review.png` |
| `AGENTS.md` | Project rules Codex follows (no guessed rule values, privacy, append-only log, local assets only) | [AGENTS.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/AGENTS.md) |
| Repo skill | `.agents/skills/rulepack-from-policy/`: policy PDF → cited, draft YAML rule pack | `30-…`, `31-…` |
| Asking instead of guessing | Codex stopped on unstated Osmania values; I chose labelled conservative placeholders | `30-codex-asks-q1.png`, `31-codex-asks-q2.png` |
| Plan before build | For P12, Codex gave a file-by-file plan and waited for "go"; for P14b it proposed the template and dependency and waited | P12 thread, [SPEC.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/design/SPEC.md), PR #35 |
| Check before building | For P14a, Codex reported what already existed before changing anything | PR #34 description |
| Image input (visual model) | Terra read the mockup PNGs to write the spec and the measured visual diff | [SPEC.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/design/SPEC.md), [VISUAL_DIFF.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/design/VISUAL_DIFF.md) |
| Browser capture / visual checking | Codex ran the app, captured desktop and phone screenshots and compared them with mockups | `18–25`, `34-…`, `36-…`, `37-…`, `38-…`, `39-…` |
| Demo recording | Recording of the PR #18 behaviour; the final 77-second captioned demo, produced by a Codex-built scripted-browser tool | `11-pr18-demo.webm`, `43-demo.mp4`, [tools/demo/](https://github.com/Padmini-Matam/chhutti-planner/tree/main/tools/demo) |
| Scheduled task | Weekly read-only health check (tests, nightly runs, open issues, draft rules) | `32-scheduled-task.png` |
| Automation it built | Nightly Action with real-browser check and automatic issues | `29-…`, `29b-…`, `42-…` |

## 3. Models and reasoning effort

The rule I followed: **the most capable model only where a mistake is expensive, the visual model for anything judged by eye, High effort for multi-file or correctness-critical work, Medium for focused fixes, Low for routine docs and checks.** The exact model and effort for every session is in [CODEX_LOG.md](https://github.com/Padmini-Matam/chhutti-planner/blob/main/docs/CODEX_LOG.md).

| Model | Effort | Used for | Why |
|---|---|---|---|
| GPT-6.2-Astra (most capable) | High | Architecture plan | Wrong architecture is the most expensive mistake to undo |
| GPT-6.2-Sol (main coding model) | High | Engine and UI builds, the P12 redesign, the four eligibility bugs from the PR #29 review, the Next/Back data-loss fix (PR #34), Excel/CSV upload and its six fixes (PR #35), the private review of PR #35 | Multi-file changes, untrusted uploaded files, and bugs that could tell a student the wrong thing |
| GPT-6.2-Sol | Medium | Nightly redirect fix (PR #26), P12 declutter round, P13 deploy hardening, P14a setup flow, private reviews of PRs #31 and #34, the demo-video tool | Small, well-scoped changes and tooling; High would have cost more for no benefit |
| GPT-6.1-Terra (visual) | Medium → High | Design spec from mockups (Medium); element-by-element visual diff (High) | Reads images; High where every pixel difference had to be measured |
| GPT-6-Luna | Low | Docs; weekly scheduled health check | Routine text and read-only checks |

**Honest notes:** for P1 I picked the legacy GPT-6-Sol by mistake; it is logged as it happened. Some early log rows used a lowercase model name, and one session (the Terra visual review) was logged by the agent as GPT-6.2-Sol because it could not see its own model name. Each is corrected by an appended row rather than by rewriting history.

**Private-review correction (24 Dec)** — The builder confirmed the Code Review picker settings for PR #31 (GPT-6.2-Sol, Medium), PR #34 (GPT-6.2-Sol, Medium), and PR #35 (GPT-6.2-Sol, High). The original reviewing agents could not see their settings. The append-only correction in CODEX_LOG.md is authoritative for these rows.

## 4. Local session inventory

These are the 29 records from the original local inventory. Early CLI sessions (8–10 Dec) are not in this local inventory. Dates are UTC starts, and logged dates may refer to completion or local calendar dates. Indexed titles or shortened task descriptions, date, model, effort and chronological context were used to match log summaries. A likely match is an inference. Several entries are automated approval or review subagents; no individual log outcome was found for those. Token figures are client-reported cumulative totals, not per-turn or billing totals.

| # | UTC start | Surface | Recorded model / effort | Tokens | What it did |
|---|---|---|---|---:|---|
| 1 | 2026-12-11 16:32:49.740 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 1,327,253 | Freeze and deploy Chhutti. Implement the code for issue #12 on p11-deploy (likely match). |
| 2 | 2026-12-21 10:07:12.343 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 1,525,909 | Add nightly checks workflow. Add nightly checks on p-automate; Create rulepack-from-policy skill on p-automate (likely match). |
| 3 | 2026-12-21 10:15:04.587 UTC | subagent | codex-auto-review / low | 20,323 | Automated approval/review subagent. Individual log outcome: not available. |
| 4 | 2026-12-21 10:19:44.449 UTC | Codex app / VS Code | gpt-6.2-sol / high | 2,490,187 | Create Osmania BE 2018 rule pack. Apply rulepack-from-policy to Osmania University B.E. 2018–19 on p-automate; Use rulepack-from-policy on Osmania B.E. 2018 regulations (likely match). |
| 5 | 2026-12-21 10:50:33.625 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 750,453 | Fix nightly live-site redirects. Fix issue #25 on nightly-fix (likely match). |
| 6 | 2026-12-21 18:45:09.010 UTC | Codex app / VS Code | gpt-6.1-terra / medium | 399,798 | Write Chhutti UI redesign spec. Write UI design spec from Stitch mockups mapped to engine fields (likely match). Thread starts 21 Dec UTC; log dated 22 Dec. |
| 7 | 2026-12-21 19:00:19.883 UTC | Codex app / VS Code | gpt-6.1-terra / high | 185,860,019 | Implement P12 UI redesign. Visual diff of P12 build vs Stitch mockups at 1280/390px (likely match). Thread title describes implementation, but recorded Terra High matches the 22 Dec visual review. The implementation log records Sol High. Association is tentative. 185,860,019 is the client-reported cumulative count and likely includes repeated or cached context, so it is not comparable to other rows. |
| 8 | 2026-12-21 19:07:12.437 UTC | subagent | codex-auto-review / low | 619,202 | Automated approval/review subagent. Individual log outcome: not available. |
| 9 | 2026-12-22 06:05:03.183 UTC | subagent | codex-auto-review / low | 277,778 | Automated approval/review subagent. Individual log outcome: not available. |
| 10 | 2026-12-22 07:05:58.187 UTC | subagent | codex-auto-review / low | 112,279 | Automated approval/review subagent. Individual log outcome: not available. |
| 11 | 2026-12-22 14:09:08.372 UTC | subagent | codex-auto-review / low | 1,732,766 | Automated approval/review subagent. Individual log outcome: not available. |
| 12 | 2026-12-22 18:36:03.618 UTC | Codex app / VS Code | gpt-6.2-sol / high | 4,427,936 | Review Chhutti PR 29 for defects. Address all four PR #29 review findings on p12-ui-redesign (likely match). Thread title is review; closest related log is the fix on the next day. |
| 13 | 2026-12-22 18:36:24.565 UTC | subagent | gpt-6.2-sol / high | 2,343,448 | Subagent associated with the PR #29 review thread (based on start time and model). Separate log outcome: not available. |
| 14 | 2026-12-22 19:07:14.347 UTC | subagent | codex-auto-review / low | 340,037 | Automated approval/review subagent. Individual log outcome: not available. |
| 15 | 2026-12-23 05:16:18.782 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 7,436,255 | P13 deployment hardening. Harden deployment and nightly live-site checks on p13-deploy-hardening; Verify deployment CI and the rendered live site (likely match). |
| 16 | 2026-12-23 05:21:02.081 UTC | subagent | codex-auto-review / low | 538,811 | Automated approval/review subagent. Individual log outcome: not available. |
| 17 | 2026-12-23 07:24:28.984 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 1,264,169 | Private review of PR #31. Privately review PR #31 for P0/P1 deployment risks (likely match). Picker correction confirms model and effort. |
| 18 | 2026-12-23 13:23:48.118 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 4,632,676 | P14a setup feedback. Improve Setup from v1.1.0 student feedback (likely match). |
| 19 | 2026-12-23 13:29:23.689 UTC | subagent | codex-auto-review / low | 172,924 | Automated approval/review subagent. Individual log outcome: not available. |
| 20 | 2026-12-23 13:48:02.899 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 12,188,836 | Private review of PR #34. Privately review PR #34 for P0/P1 setup, privacy and sharing risks (likely match). Picker correction confirms model and effort. |
| 21 | 2026-12-23 14:02:37.473 UTC | subagent | codex-auto-review / low | 397,988 | Automated approval/review subagent. Individual log outcome: not available. |
| 22 | 2026-12-23 14:40:38.226 UTC | Codex app / VS Code | gpt-6.2-sol / high | 10,581,544 | P14b timetable upload. Add Excel and CSV timetable upload for issue #33 (likely match). |
| 23 | 2026-12-23 14:46:26.117 UTC | subagent | codex-auto-review / low | 489,835 | Automated approval/review subagent. Individual log outcome: not available. |
| 24 | 2026-12-23 17:26:19.206 UTC | Codex app / VS Code | gpt-6.2-sol / high | 14,287,655 | Private review of PR #35. Privately review PR #35 for P0/P1 upload validation, replacement, text handling and deployment risks (likely match). Picker correction confirms model and effort. |
| 25 | 2026-12-23 17:29:57.187 UTC | subagent | codex-auto-review / low | 64,471 | Automated approval/review subagent. Individual log outcome: not available. |
| 26 | 2026-12-23 18:17:57.458 UTC | Codex app / VS Code | gpt-6.2-sol / medium | 8,806,409 | Automated v1.2 demo. Automate and caption the Chhutti demo (likely match). |
| 27 | 2026-12-23 18:18:43.353 UTC | subagent | codex-auto-review / low | 122,240 | Automated approval/review subagent. Individual log outcome: not available. |
| 28 | 2026-12-23 18:49:52.985 UTC | Codex app / VS Code | gpt-6-luna / low | 738,597 | README for v1.2.0. Update README for v1.2.0 (likely match). |
| 29 | 2026-12-23 18:50:47.768 UTC | subagent | codex-auto-review / low | 40,453 | Automated approval/review subagent. Individual log outcome: not available. |

## 5. Logged sessions and corrections

The append-only log provides work, outcomes and builder corrections for historical sessions, including those missing from local metadata. Exact times and token counts unavailable in the log are listed as such; likely associations are in the inventory above. Manual entries and corrections are retained as historical context. The corrected picker values are shown in the relevant private-review headings.

### 8 Dec · Understand · GPT-6-Luna · Medium · CLI

**Work** — Draft problem statement, personas, interview questions, assumptions, rules table

**Outcome** — 3 files created

**Correction** — Personas too thin; 2 hypothetical questions; no pass/fail criteria; theory and lab thresholds merged and no source column

Time / tokens in log — not available.

### 8 Dec · Understand · GPT-6-Luna · Low · CLI

**Work** — Revise understand doc per my review

**Outcome** — All 5 requested changes made

**Correction** — None

Time / tokens in log — not available.

### 8 Dec · Understand · GPT-6-Luna · Low · CLI

**Work** — Align understand doc with Stanley's all-subjects rule

**Outcome** — 5 of 6 changes made

**Correction** — Codex skipped restoring the title (step 1); I caught it from the +6 -6 edit count and fixed it. Lesson: check every numbered step, not just the summary

Time / tokens in log — not available.

### 8 Dec · Understand · GPT-6-Luna · Medium · CLI

**Work** — Interview log (9 students) + findings summary

**Outcome** — 9 log rows added; 02_findings.md created

**Correction** — Codex marked A1 and A7 Pass without meeting their "Pass if" targets, and A6 Not tested despite condonation-fee evidence; fixed in a follow-up session

Time / tokens in log — not available.

### 8 Dec · Understand · GPT-6-Luna · Low · CLI

**Work** — Fix assumption verdicts to match Pass-if targets

**Outcome** — All 5 fixes made (+7 -5 matches)

**Correction** — None

Time / tokens in log — not available.

### 8 Dec · Plan · GPT-6.2-Astra · High · CLI

**Work** — Architecture plan: models, rule schema, formulas, persistence, tests, build order

**Outcome** — 03_plan.md created; formulas checked by hand and correct

**Correction** — Daily tracking contradicted JSON-only persistence; plan too heavy for 8 days (revisions, valid_from/to, 3 approval states); no PR/review workflow; no per-issue model plan

Time / tokens in log — not available.

### 8 Dec · Plan · GPT-6.2-Astra · Medium · CLI

**Work** — Revise plan with my decisions

**Outcome** — All 6 changes made; first edit attempt failed (substring not found) and Codex retried successfully

**Correction** — None

Time / tokens in log — not available.

### 8 Dec · Plan · GPT-6-Luna · Medium · CLI

**Work** — Create AGENTS.md from plan

**Outcome** — 65-line AGENTS.md

**Correction** — Codex read only the first 30 lines of the plan; missing project layout, 5 review checks from my research, Windows activation fix, "ask don't guess" rule

Time / tokens in log — not available.

### 8 Dec · Plan · GPT-6-Luna · Low · CLI

**Work** — Add layout, review checks, Windows fix to AGENTS.md

**Outcome** — All 5 additions made (+18 lines matches); 83 lines

**Correction** — None

Time / tokens in log — not available.

### 8 Dec · Build P1 · GPT-6-Sol (legacy, picked by mistake) · Medium · CLI

**Work** — P1: skeleton, models, validation tests, CI

**Outcome** — Packaging, models, CI and 13 passing tests; pip install needed network approval

**Correction** — Fixed one Ruff B905 lint finding. Picked legacy GPT-6-Sol instead of GPT-6.2-Sol (caught from status bar). Codex also committed, pushed, opened PR #1 and requested @codex review on its own; I approved each step. Its log row was appended without a newline; fixed

Time / tokens in log — not available.

### 8 Dec · Plan · GPT-6-Luna · Medium · CLI

**Work** — Create issues P1–P11 via gh

**Outcome** — 11 issues (#2–#12), labels must/should created

**Correction** — First attempt never ran because I sent the P1 prompt before approving; PR #1 took number 1, so P1 = issue #2

Time / tokens in log — not available.

### 9 Dec · Build P1 · GPT-6.2-Sol · Medium · App

**Work** — Fix three PR #1 review findings

**Outcome** — Added strict Decimal percentage parsing, shared class ID validation and inclusive leave date checks. All 24 tests passed.

**Correction** — —

Time / tokens in log — not available.

### 9 Dec · Build P2 · GPT-6.2-Sol · Medium · App

**Work** — Implement issue #3 rule packs

**Outcome** — Added both planned presets, bounded YAML loading, and helpers for thresholds, eligibility rounding, unconfirmed rules, and custom packs. Ruff checks and all 44 tests passed.

**Correction** — —

Time / tokens in log — not available.

### 9 Dec · Build P2 · GPT-6.2-Sol · Medium · App

**Work** — Fix rule-pack review findings

**Outcome** — Added strict YAML loading, exact Decimal parsing, rounding and condonation validation, and complete unverified items. Ruff checks and all 65 tests passed.

**Correction** — Adjusted the top-level duplicate-key test to work with Windows line endings.

Time / tokens in log — not available.

### 9 Dec · Build P3 · GPT-6.2-Sol · Medium · App

**Work** — Implement issue #4 schedule and ledger

**Outcome** — Added weighted occurrences, snapshot and record reconciliation, OD tracking, and golden, property, and unit tests. The Stanley golden case yielded 66/89 (74.16%). Ruff checks and all 86 tests passed.

**Correction** — —

Time / tokens in log — not available.

### 9 Dec · Build P3 · GPT-6.2-Sol · High · App

**Work** — Fix six schedule and ledger review findings

**Outcome** — Added weighted unknown-record estimates, a disabled-OD warning, schedule cancellation filtering, and paired aggregate worst-case totals. Tested cancellation transitions and the exclusive exam cutoff. The Stanley golden case still yields 66/89. Both Ruff checks and all 91 tests passed.

**Correction** — —

Time / tokens in log — not available.

### 9 Dec · Build P4 · GPT-6.2-Sol · High · App

**Work** — Implement issue #5 calculation engine

**Outcome** — Added traced aggregate and per-subject eligibility, rounding, margins, skip capacity, safety buffers, OD cap handling, and condonation fees. Both Ruff checks and all 119 tests passed.

**Correction** — Renamed the unit test module to resolve a pytest collection conflict with the golden tests.

Time / tokens in log — not available.

### 9 Dec · Build P4 · GPT-6.2-Sol · High · App

**Work** — Fix four calculation-engine review findings

**Outcome** — Kept approved OD exclusions in ledger totals, used eligibility rounding for safe skips, reported traced estimate ranges, and limited rule thresholds to two decimal places. Both Ruff checks and all 134 tests passed.

**Correction** — Updated YAML tests to require rejection of over-precision thresholds.

Time / tokens in log — not available.

### 10 Dec · Test · — · — · Manual

**Work** — Audit golden cases for P4

**Outcome** — All 5 hand-calculated cases present (case 1 extends the P3 golden file)

**Correction** — None

Time / tokens in log — not available.

### 10 Dec · Build · GPT-6.2-Sol · High · App

**Work** — P5: leave simulation and recovery date

**Outcome** — 153 tests pass (was 134)

**Correction** — Hand-calculated golden totals first used 24 future periods; corrected to 20 before running. Skipped the app's suggested self-review in favour of independent PR reviews

Time / tokens in log — not available.

### 9 Dec · Review · GPT-6.2-Sol · Medium · App (Code Review)

**Work** — Review PR #1

**Outcome** — 1 P1 + 2 P2, all valid

**Correction** — Accepted 3; deferred pinning to P11; refined P1 fix to keep floats rejected

Time / tokens in log — not available.

### 9 Dec · Review · Codex code review · — · GitHub (cloud)

**Work** — @codex review on PR #13

**Outcome** — No findings

**Correction** — First working cloud review

Time / tokens in log — not available.

### 9 Dec · Review · GPT-6.2-Sol · Medium · App (Code Review)

**Work** — Deep review PR #13

**Outcome** — 1 P1, 3 P2, 2 P3

**Correction** — Cloud review missed the P1 (duplicate YAML keys); accepted 5, rejected 1

Time / tokens in log — not available.

### 9 Dec · Review · GPT-6.2-Sol · Medium · App (Code Review)

**Work** — Deep review PR #14

**Outcome** — 3 P1, 1 P2, 1 P3

**Correction** — All accepted; aggregate simplified to worst case

Time / tokens in log — not available.

### 9 Dec · Review · GPT-6.2-Sol · Medium · App (Code Review)

**Work** — Deep review PR #15

**Outcome** — 1 P1, 2 P2, 1 P3

**Correction** — P1 matched a concern I raised before review; P3 fixed at source

Time / tokens in log — not available.

### 10 Dec · Review · GPT-6.2-Sol · High · App (Code Review)

**Work** — Deep review PR #16

**Outcome** — 2 P1, 3 P2, 1 P3

**Correction** — P3: Codex had deleted 6 log rows; restored

Time / tokens in log — not available.

### 10 Dec · Build · GPT-6.2-Sol · High · App

**Work** — Fix PR #16 findings

**Outcome** — 163 tests pass

**Correction** — Log restored from main; append-only rule added to AGENTS.md

Time / tokens in log — not available.

### 10 Dec · Review · Codex code review · — · GitHub (cloud)

**Work** — @codex review on PR #16

**Outcome** — 1 P1 (same as app review); re-review clean

**Correction** — Two independent reviewers found the same bug

Time / tokens in log — not available.

### 10 Dec · Build P6 · gpt-6.2-sol · Medium · App

**Work** — Implement issue #7 JSON backups and timetable sharing

**Outcome** — Added versioned backups, validated timetable previews, and record reconciliation on replacement. Both Ruff checks and all 184 tests passed.

**Correction** — Backup state carries the supplied export timestamp. Timetable shares use the semester calendar and recurring slots.

Time / tokens in log — not available.

### 10 Dec · Build P6 · gpt-6.2-sol · Medium · App

**Work** — Fix six JSON sharing review findings

**Outcome** — Added semester reset confirmation, reconciled attendance with timetable changes, validated backup records, enforced the shared JSON size limit, and normalized aware timestamps to UTC. Both Ruff checks and all 199 tests passed.

**Correction** — Kept legacy timetable shares readable and verified dashboard outcomes through the engine.

Time / tokens in log — not available.

### 10 Dec · Review · Codex code review · — · GitHub (cloud)

**Work** — @codex review on PR #17

**Outcome** — 1 P1 (log rows edited), 1 P2 (cancelled-record validation)

**Correction** — P1 partly accepted (one-time correction, note added); P2 fixed

Time / tokens in log — not available.

### 10 Dec · Build P7 · GPT-6.2-Sol · Medium · App

**Work** — Implement issue #8 setup and snapshot updates

**Outcome** — Added session-only setup, synthetic Stanley sample, timetable sharing, snapshot updates, cancellations, and backups. Both Ruff checks and all 208 tests passed.

**Correction** — Verified with Streamlit AppTest.

Time / tokens in log — not available.

### 10 Dec · Demo P7 · GPT-6.2-Sol · Medium · App

**Work** — Record a local PR #18 demo

**Outcome** — Verified a 32-second captioned draft from PR head 0226337 using synthetic data.

**Correction** — Confirmed the downloaded sample backup contained an unknown snapshot and a cancelled class.

Time / tokens in log — not available.

### 11 Dec · Build P7 · GPT-6.2-Sol · High · App

**Work** — Fix PR #18 private review findings for issue #8

**Outcome** — Added on-demand backups, setup confirmations, snapshot validation, mobile class entry, upload limits, and date formatting. Both Ruff checks and all 224 tests passed.

**Correction** — Added AppTests and repaired the duplicate log table header and model casing.

Time / tokens in log — not available.

### 11 Dec · Docs · — · — · Manual

**Work** — Log casing correction

**Outcome** — Rows for 10 Dec P6 and P7 record the model as "gpt-6.2-sol" / "medium"; the correct names are GPT-6.2-Sol / Medium

**Correction** — Recorded as a correction row instead of editing history

Time / tokens in log — not available.

### 11 Dec · Build P7 · GPT-6.2-Sol · Medium · App

**Work** — Fix PR #19 review findings

**Outcome** — Restored historical log rows and allowed backups of future semesters with an unknown opening snapshot

**Correction** — Added restore tests for unknown and exact snapshots in a future semester

Time / tokens in log — not available.

### 11 Dec · Review · GPT-6.2-Sol · Medium · App (Code Review)

**Work** — Deep review PR #18 (setup UI, privacy, resets)

**Outcome** — 3 P1, 4 P2, 2 P3

**Correction** — PR #18 merged before fixes (my mistake); all fixed in follow-up PR #19; backup P1 accepted with scoped fix

Time / tokens in log — not available.

### 11 Dec · Review · Codex code review · — · GitHub (cloud)

**Work** — @codex review on PR #18 and PR #19

**Outcome** — #18: 1 P1 (log note) rejected; #19: 1 P1 (row casing) accepted, 1 P2 (pre-semester backup) accepted

**Correction** — Rule clarified; corrections appended, not edited

Time / tokens in log — not available.

### 11 Dec · Build P8 · GPT-6.2-Sol · Medium · App

**Work** — Implement issue #9 on p8-dashboard

**Outcome** — Added the traced dashboard and leave planner, demo date, and per-subject sample. Both Ruff checks and all 237 tests passed.

**Correction** — Added 11 AppTest cases and checked both samples at a 390 px viewport.

Time / tokens in log — not available.

### 11 Dec · Build P8 · GPT-6.2-Sol · High · App

**Work** — Fix PR #20 findings for issue #9

**Outcome** — Counted unresolved classes conservatively, led with the cutoff verdict, clarified OD and condonation, and simplified attendance and calculation displays. Both Ruff checks and all 246 tests passed.

**Correction** — Added planner and dashboard regressions, kept attendance arithmetic in the engine, and left changes uncommitted.

Time / tokens in log — not available.

### 11 Dec · Evidence P8 · GPT-6.2-Sol · Medium · App

**Work** — Capture six dashboard and planner screenshots on p8-dashboard

**Outcome** — Verified six browser PNGs in docs/evidence, including the 390 px per-subject view, and stopped Streamlit.

**Correction** — The below-threshold warning leaves the worst-case qualifier implicit, condonation terms repeat, and the math table shows raw upcoming-class IDs.

Time / tokens in log — not available.

### 11 Dec · Build P8 · GPT-6.2-Sol · Medium · App

**Work** — Fix three dashboard evidence findings

**Outcome** — Clarified estimated threshold warnings, displayed condonation terms once per result, and replaced raw class lists with traced counts and dated details. Both Ruff checks and all 247 tests passed.

**Correction** — Added an AppTest for the three unrecorded classes and refreshed evidence PNGs 19 and 20. Verified both in the browser and stopped Streamlit.

Time / tokens in log — not available.

### 11 Dec · Build P8 · GPT-6.2-Sol · Medium · App

**Work** — Polish dashboard and planner on p8-polish

**Outcome** — Clarified worst-case recovery, added the planner's provisional rule note, labeled math inputs and both kinds of rounding, and aligned warning text with body text. Both Ruff checks and all 249 tests passed.

**Correction** — Added two AppTests and captured the Stanley sample at a 390 px viewport.

Time / tokens in log — not available.

### 11 Dec · Build P11 · GPT-6.2-Sol · Medium · App

**Work** — Implement the code for issue #12 on p11-deploy

**Outcome** — Pinned four Cloud dependencies, documented the student workflow, disabled Streamlit startup telemetry and prompts, and added a clean-install CI import. Both Ruff checks and all 249 tests passed.

**Correction** — Verified startup and sample load with no secrets, outbound connections, or disk writes.

Time / tokens in log — not available.

### 21 Dec · Ship · — · — · Manual

**Work** — Deploy on Streamlit Community Cloud

**Outcome** — Live at https://chhutti.streamlit.app/; smoke test: sample data, leave plan, backup round trip, per-subject alert, phone view

**Correction** — Deploy portal was unreachable on 12 Dec (site stuck loading; TCP check passed); retried on 21 Dec

Time / tokens in log — not available.

### 21 Dec · Build · GPT-6.2-Sol · Medium · App

**Work** — Add nightly checks on p-automate

**Outcome** — Added daily and manual checks, a 500-example Hypothesis profile, live-site retries, and failure issues with scoped permissions. Ruff and both pytest runs passed (249 tests each).

**Correction** — Used IST for issue dates; workflow execution on GitHub remains unverified. Left changes uncommitted.

Time / tokens in log — not available.

### 21 Dec · Build · GPT-6.2-Sol · Medium · App

**Work** — Create rulepack-from-policy skill on p-automate

**Outcome** — Added a repository-scoped skill for cited draft rule packs, policy checklists, loader tests, and unconfirmed rules. Skill validation passed.

**Correction** — Required clarification when the schema cannot represent missing policy values. Left changes uncommitted.

Time / tokens in log — not available.

### 21 Dec · Build · GPT-6.2-Sol · High · App

**Work** — Apply rulepack-from-policy to Osmania University B.E. 2018–19 on p-automate

**Outcome** — Retrieved the official archive PDF and extracted clauses 3.2–3.6. Found 75% aggregate attendance, general and pregnancy-specific medical condonation, a Rs. 1,000 fee, and approved-absence limits.

**Correction** — Draft YAML and test deferred pending counting, rounding, OD and cutoff clarification and resolution of schema limitations for special condonation and programme-wide leave limits. No commit.

Time / tokens in log — not available.

### 21 Dec · Automate · GPT-6.2-Sol · High · App

**Work** — Use rulepack-from-policy on Osmania B.E. 2018 regulations

**Outcome** — Draft pack with cited values

**Correction** — Codex stopped and asked about unstated values and unsupported provisions (AGENTS.md "ask, don't guess"); I chose labelled conservative placeholders and scoped out pregnancy condonation and programme-wide limits

Time / tokens in log — not available.

### 21 Dec · Build · GPT-6.2-Sol · Medium · App

**Work** — Fix issue #25 on nightly-fix

**Outcome** — Added a temporary curl cookie jar, capped redirects at ten, preserved retries and final HTTP 200 validation, and upgraded both actions to v7 (Node.js 24). Ruff and all 250 tests passed.

**Correction** — Local curl checks covered cookie redirects, HTTP 204, redirect loops and HTTP 503. GitHub execution remains unverified. Left changes uncommitted.

Time / tokens in log — not available.

### 2026-12-22 · Design · GPT-6.1 Terra · Medium · Codex app

**Work** — Write UI design spec from Stitch mockups mapped to engine fields

**Outcome** — SPEC.md: tokens, components, field mapping, states, a11y; flagged untrue privacy copy + unpopulated timeline

**Correction** — Decided gaps: no chart line, accurate privacy copy, native top nav

Time / tokens in log — not available.

### 2026-12-22 · Build P12 · GPT-6.2-Sol · High · Codex app

**Work** — Implement the P12 UI redesign

**Outcome** — Added local fonts, navigation, traced overview and leave journey, setup styling, UI state tests and local screenshots; 267 tests and Ruff checks passed.

**Correction** — Used embedded WOFF2 because the static endpoint returned application/octet-stream; selected light theme because Streamlit theme changes update context only on rerun. Cloud validation remains after merge.

Time / tokens in log — not available.

### 2026-12-22 · Fix P12 · GPT-6.2-Sol · High · Codex app

**Work** — Fix mixed theme contrast and Welcome routing

**Outcome** — Used one light theme, styled native controls, added explicit session routing and empty states, and tested a dark browser preference and saved Dark setting.

**Correction** — Added fresh-session and theme configuration regression tests; captured local screenshots.

Time / tokens in log — not available.

### 2026-12-22 · Build P12 · GPT-6.2-Sol · High · Codex app

**Work** — Match the approved P12 mockups

**Outcome** — Updated the header, navigation, cards, traced gauge and leave journey, setup stepper, and math labels; Ruff and all 273 tests passed.

**Correction** — Compared desktop and phone screenshots locally; retained native controls, accurate privacy wording, and the approved no-chart and no-ranking decisions.

Time / tokens in log — not available.

### 2026-12-22 · Review P12 · GPT-6.2-Sol · High · Codex app

**Work** — Review visual fidelity against Stitch without app changes

**Outcome** — Captured both sample overviews, Welcome, a three-day leave plan and Setup at desktop and phone widths; documented measurements and proposed fixes in VISUAL_DIFF.md.

**Correction** — Retained earlier data, privacy and navigation overrides; native widget limitations and viewport-only screenshot coverage are noted.

Time / tokens in log — not available.

### 2026-12-22 · Review · GPT-6.1 Terra · High · Codex app

**Work** — Visual diff of P12 build vs Stitch mockups at 1280/390px

**Outcome** — VISUAL_DIFF.md: per-screen element table with exact CSS fixes and P1-P3 priorities; captures 37-terra-current-*

**Correction** — Added owner's complaints (divider, tabs, Welcome width, Setup headings/stepper)

Time / tokens in log — not available.

### 2026-12-22 · Build and fix P12 · GPT-6.2-Sol · High · Codex app

**Work** — Apply Terra visual diff and package local fonts

**Outcome** — Updated responsive cards, navigation and setup; captured desktop and phone screens. Bundled fonts and OFL licences in the wheel; Ruff and 274 tests passed.

**Correction** — CI deployment smoke test caught the font-path bug; verified the wheel and apply_theme in a fresh temporary venv outside the repository.

Time / tokens in log — not available.

### 2026-12-22 · Fix P12 · GPT-6.2-Sol · Medium · Codex app

**Work** — Declutter Overview and pin sample evaluation date

**Outcome** — Fixed both demos to a stable snapshot date; simplified traced status, estimate, recovery and date controls; captured both layouts at desktop and phone widths.

**Correction** — Ruff and 279 tests passed; preserved conditional OD warnings, trace details and the existing untracked evidence image.

Time / tokens in log — not available.

### 2026-12-22 · Correction · — · — · —

**Work** — Correct the "Review P12" row (visual fidelity review)

**Outcome** — That session ran on GPT-6.1 Terra, High; the agent could not see its model name and wrote GPT-6.2-Sol. The following Terra row is the accurate record.

**Correction** — Append-only: corrected with a new row, not by editing

Time / tokens in log — not available.

### 2026-12-23 · Fix P12 · GPT-6.2-Sol · High · Codex app

**Work** — Address all four PR #29 review findings on p12-ui-redesign

**Outcome** — Guarded the recovery verdict, preserved exact eligibility comparisons in calculation traces, cleared sample dates when switching to personal data, and required confirmation before replacing saved data with a sample. Ruff and all 291 tests passed.

**Correction** — Reproduced all four regressions before fixing them. Fixed the opening-compliance engine defect in a separate commit with a hand-calculated golden regression. Verified the running Streamlit sample overview and replacement confirmation locally.

Time / tokens in log — not available.

### 2026-12-23 · Fix P13 · GPT-6.2-Sol · Medium · Codex app

**Work** — Harden deployment and nightly live-site checks on p13-deploy-hardening

**Outcome** — Prioritized checkout imports, retained the normal wheel and its resource smoke check, and added a regression using the installed pre-PR #29 package. Ruff and all 291 tests passed.

**Correction** — Reproduced the ImportError before the fix and passed the same test afterward. Local headless Chromium accepted Welcome and rejected the actual HTTP 200 ImportError page, an error alongside the headline, and a missing headline. Playwright is installed by the nightly workflow; GitHub workflow execution remains to be verified.

Time / tokens in log — not available.

### 2026-12-23 · Verify P13 · GPT-6.2-Sol · Medium · Codex app

**Work** — Verify deployment CI and the rendered live site

**Outcome** — GitHub checks passed, including both the current and stale wheel smoke tests. Found the Community Cloud app's iframe and updated the browser probe to check it. The corrected probe passed against the public site.

**Correction** — Verified direct local rendering and Cloud iframe rendering using headless Chrome with Playwright. The scheduled nightly job itself remains to run.

Time / tokens in log — not available.

### 2026-12-23 · Private review P13 · GPT-6.2-Sol · Medium · Codex app

**Work** — Privately review PR #31 for P0/P1 deployment risks

**Outcome** — Current-head GitHub checks passed, all 291 local tests passed and Ruff passed. Stale-wheel smoke test passed with the fix and failed when the path change was removed.

**Correction** — Reviewed import caching, browser error and wake-up behavior, and dependency isolation. No PR review or comment submitted. Picker settings confirmed by builder in 24 Dec append-only correction.

Time / tokens in log — not available.

### 2026-12-23 · Fix P14a · GPT-6.2-Sol · Medium · Codex app

**Work** — Improve Setup from v1.1.0 student feedback

**Outcome** — Added six selectable steps with Next, Back and Done, class timetable sharing choices, backup download and restore at the finish, and accurate Welcome and privacy copy. Ruff and all 294 tests passed.

**Correction** — Confirmed custom rules use period counting with a configurable lab weight, and timetable imports accept the Chhutti class-only JSON format. Verified the live Setup navigation with the Streamlit agent API.

Time / tokens in log — not available.

### 2026-12-23 · Private review P14a · GPT-6.2-Sol · Medium · Codex app

**Work** — Privately review PR #34 for P0/P1 setup, privacy and sharing risks

**Outcome** — Matched the GitHub PR diff to local HEAD; all 294 tests and Ruff passed. Reproduced Next/Back discarding pending rule, semester and attendance edits while marking steps reviewed.

**Correction** — Verified fresh class timetable import and export availability; identified existing unescaped timetable timezone Markdown in import preview. No review or comment submitted to GitHub. Picker settings confirmed by builder in 24 Dec append-only correction.

Time / tokens in log — not available.

### 2026-12-23 · Fix P14a review · GPT-6.2-Sol · High · Codex app

**Work** — Fix both private P1 findings on PR #34

**Outcome** — Next validates and saves each editable step; Back, step jumps, page navigation and Done preserve drafts until an explicit discard. Imported timetable text is displayed literally in previews and escaped in calculation and planner displays. Ruff and all 302 tests passed.

**Correction** — Reproduced the navigation and crafted Markdown regressions before fixing them; verified the running wizard via the Streamlit agent API. Preserved the preceding private review row.

Time / tokens in log — not available.

### 2026-12-23 · Build P14b · GPT-6.2-Sol · High · Codex app

**Work** — Add Excel and CSV timetable upload for issue #33

**Outcome** — Added two in-memory templates, strict row validation, worksheet selection, grouped preview, shared replacement confirmation and extra-session retention. Ruff and all 369 tests passed.

**Correction** — Verified openpyxl 3.1.5 on Python 3.12.10, checked the upload controls in the running app and extended deployment smoke coverage. Both import methods have confirmation tests. Lab periods match manual entry without double weighting. Engine untouched.

Time / tokens in log — not available.

### 2026-12-23 · Private review P14b · GPT-6.2-Sol · High · Codex app

**Work** — Privately review PR #35 for P0/P1 upload validation, replacement, text handling and deployment risks

**Outcome** — Verified the current PR head, all 369 tests, Ruff, pip check and successful clean/stale-wheel deployment CI. Reproduced resource amplification, weekly/extra-session double counting, malformed XLSX row loss, formula-like literal CSV export exposure and accepted uploads exceeding backup capacity.

**Correction** — Synthetic in-memory inputs only. No review or comments submitted to GitHub. Picker settings confirmed by builder in 24 Dec append-only correction.

Time / tokens in log — not available.

### 2026-12-23 · Fix P14b review · GPT-6.2-Sol · High · Codex app

**Work** — Fix all six P1 findings from the private PR #35 review

**Outcome** — Bounded spreadsheet work and diagnostics; rejected inconsistent XLSX coordinates, formula-like and control text; required resolution of weekly/extra conflicts; disabled raw table CSV exports and preflighted backup/share exportability.

**Correction** — Confirmed 36 regression cases failed before the fixes; all 411 tests, Ruff, pip check and local deployment smoke passed. Preserved the private review log row.

Time / tokens in log — not available.

### 2026-12-23 · Evidence v1.2 · GPT-6.2-Sol · Medium · Codex app

**Work** — Automate and caption the Chhutti demo

**Outcome** — Added isolated Playwright and FFmpeg tooling, 77-second silent 1280×720 MP4, three decoded stills and a renderer timing regression test. All 411 app tests, the demo test and Ruff passed.

**Correction** — Recorded only stable synthetic-data browser states; gave the timetable upload scene four extra seconds to meet the duration target. Spot-checked all eight scenes, including the deliberate row 2 error and successful class timetable import preview. Initial app test run loaded the stale installed wheel; reran against the checkout with PYTHONPATH=src.

Time / tokens in log — not available.

### 2026-12-23 · README v1.2 · GPT-6-Luna · Low · Codex app

**Work** — Update README for v1.2.0

**Outcome** — Updated app labels, screenshots, judges guide, timetable options, rules and privacy.

**Correction** — Checked UI labels and relative paths.

Time / tokens in log — not available.

### 2026-12-23 · Evidence pack final · GPT-6.2-Sol · Medium · Codex app

**Work** — Assemble submission evidence pack

**Outcome** — Restructured lifecycle and generated PDF and Markdown from local metadata, log and merged PRs

**Correction** — Marked missing data unavailable and excluded raw chat content

Time / tokens in log — not available.

### 2026-12-24 · Correction · — · — · —

**Work** — Correct the three "GPT-6 (exact variant unavailable) · Unavailable" private-review rows

**Outcome** — I selected the model and effort myself in the Code Review picker: PR #31 GPT-6.2-Sol, Medium; PR #34 GPT-6.2-Sol, Medium; PR #35 GPT-6.2-Sol, High. The reviewing agent could not see its own settings.

**Correction** — Append-only: corrected with a new row, not by editing

Time / tokens in log — not available.

## 6. Merged PR inventory

PR #1 — P1: Contracts and skeleton. GitHub review states: not available. Issue comments: 2.

PR #13 — P2: Rule packs. GitHub review states: COMMENTED. Issue comments: 5.

PR #14 — P3: Schedule and ledger. GitHub review states: COMMENTED, COMMENTED. Issue comments: 4.

PR #15 — P4: Calculation engine. GitHub review states: COMMENTED. Issue comments: 5.

PR #16 — P5: Leave and recovery. GitHub review states: COMMENTED, COMMENTED. Issue comments: 5.

PR #17 — P6: JSON and timetable sharing. GitHub review states: COMMENTED, COMMENTED, COMMENTED, COMMENTED, COMMENTED. Issue comments: 5.

PR #18 — P7: Setup and snapshot updates. GitHub review states: COMMENTED, COMMENTED. Issue comments: 3.

PR #19 — P7 follow-up: review fixes. GitHub review states: COMMENTED, COMMENTED, COMMENTED. Issue comments: 5.

PR #20 — P8: Dashboard and planner. GitHub review states: COMMENTED, COMMENTED. Issue comments: 6.

PR #21 — P8 polish: visual review follow-up. GitHub review states: not available. Issue comments: 4.

PR #22 — P11: Prepare deployment. GitHub review states: not available. Issue comments: 6.

PR #23 — P11: Live URL and deployment evidence. GitHub review states: not available. Issue comments: 5.

PR #24 — Automate: nightly checks, Codex skill, Osmania rule pack. GitHub review states: not available. Issue comments: 4.

PR #26 — Fix nightly live-site check. GitHub review states: not available. Issue comments: 5.

PR #29 — P12: UI redesign from Stitch mockups. GitHub review states: COMMENTED. Issue comments: 6.

PR #31 — P13: Deploy hardening and browser-based live check. GitHub review states: not available. Issue comments: 4.

PR #32 — Evidence pack for v1.1.0. GitHub review states: not available. Issue comments: 3.

PR #34 — P14a: Setup flow from student feedback. GitHub review states: not available. Issue comments: 6.

PR #35 — P14b: Excel and CSV timetable upload. GitHub review states: not available. Issue comments: 7.

PR #36 — Evidence pack and demo video for v1.2.0. GitHub review states: not available. Issue comments: 3.

PR #37 — README for v1.2.0. GitHub review states: not available. Issue comments: 3.

PR #38 — README: remove phone screenshot. GitHub review states: not available. Issue comments: 0.

## 7. Review decisions by PR

Source: docs/EVIDENCE.md section 4. GitHub PR metadata and review states were retrieved with gh pr list and gh pr view; private reviews are summarized from the log.

#1 — P1: Contracts and skeleton — Two reviews; decisions on the PR. Built with the legacy GPT-6-Sol by mistake (logged honestly)

#13 — P2: Rule packs — Two reviews; decisions on the PR

#14 — P3: Schedule and ledger — Two reviews; decisions on the PR

#15 — P4: Calculation engine — Two reviews; decisions on the PR

#16 — P5: Leave and recovery — Two reviews; decisions on the PR

#17 — P6: JSON and timetable sharing — Two reviews; decisions on the PR

#18 — P7: Setup and snapshot updates — Merged before the app-review P1 fixes were applied; **follow-up PR #19 fixed all 9 app-review findings plus 2 GitHub findings**

#19 — Fixes from #18 reviews — 11 findings fixed

#20 — P8: Dashboard and planner — Two reviews plus a Terra visual review; decisions on the PR

#21 — P8 polish: visual review follow-up — Fixes from the Terra visual review

#22 — P11: Prepare deployment — Two reviews; decisions on the PR

#23 — P11: live URL and deployment evidence — No major issues

#24 — Automate: nightly checks, Codex skill, Osmania rule pack — No major issues; Osmania values checked by me against the official PDF

#26 — Fix nightly live-site check — Root cause: missing cookie jar → redirect loop; fixed; actions moved to v7

#29 — P12: UI redesign — Private review: 4 × P1; GitHub review: 1 × P2 (same as one P1). All fixed with regression tests (one in the engine, separate commit); re-review clean

#31 — P13: deploy hardening and browser-based live check — Both reviews clean; three known limitations accepted and recorded

#32 — Evidence pack for v1.1.0 — Docs only: GitHub review only, a deliberate effort choice

#34 — P14a: setup flow from student feedback — GitHub review clean; private review found 2 × P1 (Next/Back discarding edits; imported text rendered as Markdown). Both fixed with regression tests; re-review clean

#35 — P14b: Excel and CSV timetable upload — GitHub review clean; private review (High) found 6 × P1 in upload handling. All fixed; 36 regression cases failed first; re-review clean

## 8. Bugs caught

Duplicate keys in a YAML rule pack silently overwrote values, e.g. lowering a threshold — A student could be told they're safe when they're not — Codex review → strict loader that rejects duplicate keys

On-duty (OD) leave handled incorrectly — OD must reduce the counted total, never add attendance — Codex review

Unknown attendance shown as an exact number — False precision; now shown as a range, worst case drives the verdict — Codex review

Recovery target rounded to an impossible 100% — Wrong advice — Codex review

Starting a new semester kept the old attendance — Wrong numbers for the whole semester — Codex review

Classes since the last update ignored — Over-optimistic result — Codex review

Backup download / session problem — Students could lose their setup — Codex review

Live-site check failing (redirect loop) — Monitoring would have stayed red — Nightly Action → auto issue #25 → PR #26

Mixed dark/light theme, invisible labels — Unusable for anyone in dark mode — Me, testing in a real browser

Fonts not found on a normal install — Live site would have crashed after merge — CI deployment smoke test

Sample evaluated against the real date — The demo would have degraded every day for judges — Me, reviewing the build

"Can't recover" shown to compliant students after the cutoff (UI and engine) — A passing student told the minimum was out of reach — Private review + GitHub review (PR #29)

"Show the math" rounded 75.2% and 75.25% to the same value — Hid why the engine failed a student; caused by my own instruction — Private review (PR #29)

Resetting a sample kept the sample date pinned — The student's own data evaluated on the wrong date — Private review (PR #29)

"Try a sample" could overwrite saved data without asking — Data loss — Private review (PR #29)

App briefly out of step with its package during redeploy; nightly check blind to error pages — Visitors could see an error page, and monitoring wouldn't notice — Me, checking the live site after merge → P13

Setup Next/Back silently discarded edits; attendance could revert to old figures behind a ✓ — Stale attendance → wrong leave advice — Private review (PR #34)

Imported timetable text rendered as Markdown, able to load an outside image — Broke the privacy and local-assets promise — Private review (PR #34)

Small uploads could produce huge error output — Could slow the live app for everyone — Private review (PR #35)

An uploaded lab overlapping an extra session counted twice — Wrong attendance numbers — Private review (PR #35)

A malformed workbook silently dropped a class — Wrong timetable with no error shown — Private review (PR #35)

Formula-like cells survived into downloaded files — Spreadsheet apps would evaluate them — Private review (PR #35)

Multi-line names rendered as headings that could look like a verdict — Misleading results page — Private review (PR #35)

An upload could create a setup too large to back up or share — Student could lose their setup — Private review (PR #35)

## 9. Limitations

I used an AI chat assistant to help plan steps and draft prompts; all project code was written by Codex.

No complete cross-device chat archive was available. Indexed titles were recovered for primary local threads; early CLI records, exact times for older log entries, and per-turn token usage are unavailable where not recorded. No secrets or raw chat transcripts are included. Student validation is small. Draft rules require college confirmation.


## 10. Selected screenshots

![Live phone overview](../evidence/41-live-phone-overview.jpeg)

![Captioned demo still](../evidence/43-demo-still-2.png)

## Evidence file index

| File | Shows |
|---|---|
| `01-model-menu.png` | Models available in Codex |
| `02-low-effort.png` | Low effort chosen for a routine task |
| `03-astra-high.png` | Plan with GPT-6.2-Astra, High |
| `05-branch-protection.png`, `06-branch-rules.png` | Main branch protection |
| `08-app-sol62.png` | Codex app with GPT-6.2-Sol |
| `09-github-codex-review.png` | `@codex review` on GitHub |
| `11-pr18-demo.webm` | Demo recording |
| `18`–`25` | v1 UI screenshots captured by Codex |
| `26-live-deployed.png`, `27-live-dashboard.png`, `28-live-phone.jpeg` | v1 live deployment, desktop and phone |
| `29-nightly-run.png`, `29b-auto-issue.png` | Nightly run; failure auto-opened issue #25 |
| `30-codex-asks-q1.png`, `31-codex-asks-q2.png` | Codex asking instead of guessing |
| `32-scheduled-task.png` | Weekly scheduled Codex health check |
| `33-terra-design-spec.png` | Terra writing the design spec |
| `34-redesign-local-*.png` | First redesign build, incl. dark-mode check |
| `35-network-local-only.png` | No external requests in the Network tab |
| `36-compare-*.png` | Build vs mockup, side by side |
| `37-terra-current-*.png`, `38-after-*.jpg` | Visual diff before and after the fixes |
| `39-final-*.png` | Decluttered Overview, both samples, desktop and phone |
| `40-live-redesign-*.png`, `41-live-phone-*.jpeg` | Redesign live on desktop and phone |
| `42-nightly-browser-check.png` | Nightly real-browser check passing on the live site |
| `43-demo.mp4`, `43-demo-still-*.png` | Captioned demo video recorded by Codex, and stills from it |

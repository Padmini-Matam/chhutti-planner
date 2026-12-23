# Chhutti — Codex evidence pack

**Chhutti** is an attendance leave planner for Indian college students. It answers one question: *"Can I take this leave without falling below my college's attendance minimum?"* It plans against the student's real timetable and their college's own rules (aggregate or per-subject counting, lab weighting, condonation, on-duty leave, recovery date), and every number has a **Show the math** explanation.

| | |
|---|---|
| Live app | https://chhutti.streamlit.app/ |
| Repository | https://github.com/Padmini-Matam/chhutti-planner |
| Releases | [v1.0.0](https://github.com/Padmini-Matam/chhutti-planner/releases/tag/v1.0.0) (first deploy) · [v1.1.0](https://github.com/Padmini-Matam/chhutti-planner/releases/tag/v1.1.0) (redesign + hardening) · [v1.2.0](https://github.com/Padmini-Matam/chhutti-planner/releases/tag/v1.2.0) (student feedback: setup flow + Excel/CSV upload) |
| Demo video | [docs/evidence/43-demo.mp4](evidence/43-demo.mp4): ~90 s captioned walkthrough, recorded by Codex with a scripted browser ([tools/demo/](../tools/demo/)) |
| Builder | Matam Padmini (solo) |
| Workshop | GeeksforGeeks × OpenAI "Build with Codex", 28 Nov 2026 |
| Session log | [docs/CODEX_LOG.md](CODEX_LOG.md): every Codex session with surface, exact model, effort, prompt, result and what I corrected (append-only) |

## Where to look, by judging criterion

| Criterion | Weight | Where the evidence is |
|---|---:|---|
| Lifecycle coverage | 30 | [Section 1](#1-lifecycle-coverage): eight stages, each with artefacts in the repo, plus three post-launch iterations: P12 (my feedback), P13 (monitoring), P14 (student feedback) |
| Codex capability use | 25 | [Section 2](#2-codex-capabilities-used): CLI, app, Code Review, GitHub review, repo skill, image input, browser capture, scheduled task, scripted demo video |
| Model / reasoning-effort discipline | 20 | [Section 3](#3-models-and-reasoning-effort) and [CODEX_LOG.md](CODEX_LOG.md) |
| Working result / craft | 15 | Live app, 411 tests, [Section 5](#5-bugs-caught-before-users-saw-them) |
| Problem / originality | 10 | [docs/01_understand.md](01_understand.md), [docs/02_findings.md](02_findings.md) (incl. the student validation of v1.1.0) |

---

## 1. Lifecycle coverage

| # | Stage | What happened | Codex surface · model | Evidence |
|---|---|---|---|---|
| 1 | **Understand** | Problem statement, two personas (per-subject and aggregate colleges), assumptions with "Pass if" targets, university rules table. Interviews with 9 students (1st–4th year, AI&DS, IT, CSE, AI&ML, EEE). Findings: A1 and A2 failed (students don't know their college's rule or how labs are weighted), which changed the design. | Written by me; Codex not used for the interviews | [01_understand.md](01_understand.md), [02_findings.md](02_findings.md) |
| 2 | **Plan** | Architecture: a pure engine (no I/O, no clock, Decimal/Fraction only, traces for every number), strict YAML rule packs, build order P1–P11 with a model and effort chosen per step. Revised after my review. | Codex · GPT-6.2-Astra · High | [03_plan.md](03_plan.md), `03-astra-high.png` |
| 3 | **Set up** | `AGENTS.md` (rules Codex must follow: never guess a rule value, no student data, append-only log, no external runtime assets), CI, branch protection (PR required, `checks` must pass, no force pushes), one issue per step. | Codex CLI · GPT-6-Luna · Low for docs | [AGENTS.md](../AGENTS.md), `05-branch-protection.png`, `06-branch-rules.png` |
| 4 | **Build** | Engine (models, rules, schedule, ledger, calculate, simulate), adapters (strict YAML, JSON backup, timetable sharing), Streamlit UI. One issue → branch → PR per step. | Codex app + CLI · GPT-6.2-Sol | `08-app-sol62.png`, PR history |
| 5 | **Test** | Unit, property-based (Hypothesis; nightly profile 500 examples), hand-calculated golden cases (e.g. 66/89 = 74.16%; 73/96 = 76.04%; recovery 21 Dec 2026), Streamlit AppTests for every display state, a CI smoke test that installs the app exactly as Streamlit Cloud does, a regression that runs the current app against the previous installed package, a test that blocks external asset URLs, and robustness tests for uploaded files (limits, malformed workbooks, formula-like cells, multi-line names, overlaps). 250 tests at v1.0.0 → 291 at v1.1.0 → **411** at v1.2.0. | Codex · GPT-6.2-Sol | `tests/`, CI runs |
| 6 | **Review** | Every PR had two reviews: `@codex review` on GitHub plus a private review in the Codex app's Code Review tab, then a written decisions comment (accept / fix / reject with a reason). Visual reviews by the visual model for UI work. | GitHub Codex review; Codex app Code Review; GPT-6.1-Terra | `09-github-codex-review.png`, [Section 4](#4-review-decisions) |
| 7 | **Deploy** | Streamlit Community Cloud, Python 3.12, pinned `requirements.txt`, smoke-tested by hand on desktop and phone after each release. | — | `26-live-deployed.png`, `27-live-dashboard.png`, `28-live-phone.jpeg`, `40-live-redesign-*.png`, `41-live-phone-*.jpeg` |
| 8 | **Automate & maintain** | Nightly GitHub Action: full tests plus a **real-browser** live-site check (headless Chromium) that fails if the page shows an error, and opens an issue on failure. It caught a real failure (issue #25 → PR #26). A `rulepack-from-policy` Codex skill turned the Osmania University regulations into a draft rule pack; Codex **stopped and asked** instead of guessing values the policy doesn't state. Weekly scheduled Codex health check. Three post-launch iterations driven by feedback and monitoring (P12 redesign, P13 deploy hardening, P14 student-feedback setup and upload). | GitHub Actions; repo skill · GPT-6.2-Sol; Codex scheduled task · GPT-6-Luna · Low | `29-nightly-run.png`, `29b-auto-issue.png`, `30-codex-asks-q1.png`, `31-codex-asks-q2.png`, `32-scheduled-task.png`, `42-nightly-browser-check.png` |

### P12: redesign driven by user feedback (22–23 Dec, PR #29)

I wasn't satisfied with the first UI (plain text on a dark background), so the redesign went through its own mini-lifecycle:

1. **Design:** mockups in Google Stitch (used as design inspiration; all code was written with Codex), revised three times so they only show things the engine can actually calculate → `docs/design/stitch-*.png`.
2. **Spec:** GPT-6.1-Terra (Medium) mapped every number in the mockups to an engine field → [design/SPEC.md](design/SPEC.md). It flagged two problems I had missed: the mockup's "stays in your browser" privacy line was **untrue** for a server-hosted app, and the chart had no real data behind it. Both were removed rather than faked.
3. **Plan before build:** GPT-6.2-Sol (High) gave a file-by-file plan; I asked for a more concrete one before saying "go".
4. **Build** in staged commits, engine untouched.
5. **Human test in a real browser** found a mixed dark/light theme that made labels invisible for anyone in dark mode. The automated tests could not see this.
6. **Visual diff:** GPT-6.1-Terra (High) measured every difference from the mockups → [design/VISUAL_DIFF.md](design/VISUAL_DIFF.md); Sol fixed from that list.
7. **CI caught a deployment-only bug:** fonts were found relative to the repo, which works on my laptop but crashes on Streamlit Cloud's normal install. Fixed by packaging the fonts with the code.
8. **My review** found the sample was evaluated against the real date, so it would have degraded every day for judges; it is now pinned to its own snapshot date, with a test. A focused declutter round used **Medium** effort.
9. **Two reviews** found four P1 bugs (one also in the engine); all fixed with regression tests that failed first; the re-review was clean.

Evidence: `33-terra-design-spec.png`, `34-redesign-local-*.png`, `35-network-local-only.png`, `36-compare-*.png`, `37-terra-current-*.png`, `38-after-*.jpg`, `39-final-*.png`.

### P13: deploy hardening found by checking the live site (23 Dec, PR #31)

Right after merging P12 I opened the live site: for about a minute it showed an ImportError while Streamlit Cloud redeployed (the new `app.py` briefly ran against the previously installed package), then recovered by itself. Two gaps followed from that: the app could be briefly out of step with its package, and the nightly check only tested that the site answered (an error page still returns HTTP 200). Fixed with GPT-6.2-Sol at **Medium** effort: `app.py` now imports the repository's own code; CI runs the current app against the real pre-P12 package; the nightly check now opens the site in headless Chromium and fails on any error box. My first explanation of the cause was wrong (I assumed Cloud never reinstalls). It was corrected openly on issue #30 rather than left in place.

### P14: validate with students, then iterate (23 Dec, PRs #34 and #35)

Three students tried v1.1.0 on their own devices (CSE 5th sem, AI&DS 4th sem, AI&ML 2nd sem; recorded without names, see the "Validate" section of [02_findings.md](02_findings.md)). All three said they would use it and named privacy as a reason (*"having it private is super… We all will definitely use it"*), so assumption A7 moved to **Pass**. They also showed where setup hurt:

| Student said | What it revealed | Built |
|---|---|---|
| Typing the whole timetable takes too long; upload Excel or a photo | Manual entry is the biggest setup cost | **PR #35:** Excel/CSV upload with downloadable templates, row-numbered errors, sheet picker, preview before applying. Photo reading deliberately **not** built: unreliable, and it would send images to an outside service |
| 70 students typing the same timetable | "Share with classmates" already existed but nobody found it | **PR #34:** import/share shown first on the Timetable step and on Welcome |
| No Next button after step 1 | The stepper was only a visual guide | **PR #34:** working Next/Back with progress |
| Is my data stored? No field for my name? | Privacy by design, but unexplained | **PR #34:** "Nothing is saved… download your backup"; "No name or account needed" |
| Only for Stanley? | Custom college rules already existed | **PR #34:** Welcome says it works with your college's own rules |

**Check before building:** for P14a, Codex first reported what already existed (custom rules: yes; timetable import: JSON only), which changed what I asked it to build. For P14b it proposed the template columns and the new `openpyxl` dependency and waited for "go"; I adjusted four points (engineering examples, sheet picker, extra-session warning, a test proving labs can't be counted twice).

**Reviews mattered most here:** on PR #35 the GitHub review found no major issues, but the private review at **High** effort found **six P1s** in how unusual uploads were handled (unbounded error output, double-counted overlaps, silently dropped classes, formula-like cells in exported files, multi-line names rendered as headings, setups too large to back up). On PR #34 it found that Next/Back could silently discard edits and leave attendance stale. All were fixed with regression tests that failed first (36 cases for PR #35). The PR #35 fixes added input validation to `engine/models.py` and overlap detection to `engine/schedule.py`; no calculation changed and all golden tests pass unchanged.

---

## 2. Codex capabilities used

| Capability | How it was used | Evidence |
|---|---|---|
| Codex CLI | Setup, early build steps, docs | `02-low-effort.png` |
| Codex desktop app (local project) | Most build work, linked to the local repo and GitHub | `08-app-sol62.png` |
| Code Review tab (app) | Private review of every PR before merge | PR decisions comments |
| GitHub cloud review (`@codex review`) | Second, independent review on every PR, plus a re-review after fixes | `09-github-codex-review.png` |
| `AGENTS.md` | Project rules Codex follows (no guessed rule values, privacy, append-only log, local assets only) | [AGENTS.md](../AGENTS.md) |
| Repo skill | `.agents/skills/rulepack-from-policy/`: policy PDF → cited, draft YAML rule pack | `30-…`, `31-…` |
| Asking instead of guessing | Codex stopped on unstated Osmania values; I chose labelled conservative placeholders | `30-codex-asks-q1.png`, `31-codex-asks-q2.png` |
| Plan before build | For P12, Codex gave a file-by-file plan and waited for "go"; for P14b it proposed the template and dependency and waited | P12 thread, [SPEC.md](design/SPEC.md), PR #35 |
| Check before building | For P14a, Codex reported what already existed before changing anything | PR #34 description |
| Image input (visual model) | Terra read the mockup PNGs to write the spec and the measured visual diff | [SPEC.md](design/SPEC.md), [VISUAL_DIFF.md](design/VISUAL_DIFF.md) |
| Browser capture / visual checking | Codex ran the app, captured desktop and phone screenshots and compared them with mockups | `18–25`, `34-…`, `36-…`, `37-…`, `38-…`, `39-…` |
| Demo recording | Recording of the PR #18 behaviour; the final ~90 s captioned demo, produced by a Codex-built scripted-browser tool | `11-pr18-demo.webm`, `43-demo.mp4`, [tools/demo/](../tools/demo/) |
| Scheduled task | Weekly read-only health check (tests, nightly runs, open issues, draft rules) | `32-scheduled-task.png` |
| Automation it built | Nightly Action with real-browser check and automatic issues | `29-…`, `29b-…`, `42-…` |

---

## 3. Models and reasoning effort

The rule I followed: **the most capable model only where a mistake is expensive, the visual model for anything judged by eye, High effort for multi-file or correctness-critical work, Medium for focused fixes, Low for routine docs and checks.** The exact model and effort for every session is in [CODEX_LOG.md](CODEX_LOG.md).

| Model | Effort | Used for | Why |
|---|---|---|---|
| GPT-6.2-Astra (most capable) | High | Architecture plan | Wrong architecture is the most expensive mistake to undo |
| GPT-6.2-Sol (main coding model) | High | Engine and UI builds, the P12 redesign, the four eligibility bugs from the PR #29 review, the Next/Back data-loss fix (PR #34), Excel/CSV upload and its six fixes (PR #35), the private review of PR #35 | Multi-file changes, untrusted uploaded files, and bugs that could tell a student the wrong thing |
| GPT-6.2-Sol | Medium | Nightly redirect fix (PR #26), P12 declutter round, P13 deploy hardening, P14a setup flow, private reviews of PRs #31 and #34, the demo-video tool | Small, well-scoped changes and tooling; High would have cost more for no benefit |
| GPT-6.1-Terra (visual) | Medium → High | Design spec from mockups (Medium); element-by-element visual diff (High) | Reads images; High where every pixel difference had to be measured |
| GPT-6-Luna | Low | Docs; weekly scheduled health check | Routine text and read-only checks |

**Honest notes:** for P1 I picked the legacy GPT-6-Sol by mistake; it is logged as it happened. Some early log rows used a lowercase model name, and one session (the Terra visual review) was logged by the agent as GPT-6.2-Sol because it could not see its own model name. Each is corrected by an appended row rather than by rewriting history.

---

## 4. Review decisions

Every PR has a decisions comment (finding → accept / fix / reject with a reason).

| PR | What | Review outcome |
|---|---|---|
| #1 | P1: Contracts and skeleton | Two reviews; decisions on the PR. Built with the legacy GPT-6-Sol by mistake (logged honestly) |
| #13 | P2: Rule packs | Two reviews; decisions on the PR |
| #14 | P3: Schedule and ledger | Two reviews; decisions on the PR |
| #15 | P4: Calculation engine | Two reviews; decisions on the PR |
| #16 | P5: Leave and recovery | Two reviews; decisions on the PR |
| #17 | P6: JSON and timetable sharing | Two reviews; decisions on the PR |
| #18 | P7: Setup and snapshot updates | Merged before the app-review P1 fixes were applied; **follow-up PR #19 fixed all 9 app-review findings plus 2 GitHub findings** |
| #19 | Fixes from #18 reviews | 11 findings fixed |
| #20 | P8: Dashboard and planner | Two reviews plus a Terra visual review; decisions on the PR |
| #21 | P8 polish: visual review follow-up | Fixes from the Terra visual review |
| #22 | P11: Prepare deployment | Two reviews; decisions on the PR |
| #23 | P11: live URL and deployment evidence | No major issues |
| #24 | Automate: nightly checks, Codex skill, Osmania rule pack | No major issues; Osmania values checked by me against the official PDF |
| #26 | Fix nightly live-site check | Root cause: missing cookie jar → redirect loop; fixed; actions moved to v7 |
| #29 | P12: UI redesign | Private review: 4 × P1; GitHub review: 1 × P2 (same as one P1). All fixed with regression tests (one in the engine, separate commit); re-review clean |
| #31 | P13: deploy hardening and browser-based live check | Both reviews clean; three known limitations accepted and recorded |
| #32 | Evidence pack for v1.1.0 | Docs only: GitHub review only, a deliberate effort choice |
| #34 | P14a: setup flow from student feedback | GitHub review clean; private review found 2 × P1 (Next/Back discarding edits; imported text rendered as Markdown). Both fixed with regression tests; re-review clean |
| #35 | P14b: Excel and CSV timetable upload | GitHub review clean; private review (High) found 6 × P1 in upload handling. All fixed; 36 regression cases failed first; re-review clean |

---

## 5. Bugs caught before users saw them

| Bug | Why it mattered | Caught by |
|---|---|---|
| Duplicate keys in a YAML rule pack silently overwrote values, e.g. lowering a threshold | A student could be told they're safe when they're not | Codex review → strict loader that rejects duplicate keys |
| On-duty (OD) leave handled incorrectly | OD must reduce the counted total, never add attendance | Codex review |
| Unknown attendance shown as an exact number | False precision; now shown as a range, worst case drives the verdict | Codex review |
| Recovery target rounded to an impossible 100% | Wrong advice | Codex review |
| Starting a new semester kept the old attendance | Wrong numbers for the whole semester | Codex review |
| Classes since the last update ignored | Over-optimistic result | Codex review |
| Backup download / session problem | Students could lose their setup | Codex review |
| Live-site check failing (redirect loop) | Monitoring would have stayed red | Nightly Action → auto issue #25 → PR #26 |
| Mixed dark/light theme, invisible labels | Unusable for anyone in dark mode | Me, testing in a real browser |
| Fonts not found on a normal install | Live site would have crashed after merge | CI deployment smoke test |
| Sample evaluated against the real date | The demo would have degraded every day for judges | Me, reviewing the build |
| "Can't recover" shown to compliant students after the cutoff (UI and engine) | A passing student told the minimum was out of reach | Private review + GitHub review (PR #29) |
| "Show the math" rounded 75.2% and 75.25% to the same value | Hid why the engine failed a student; caused by my own instruction | Private review (PR #29) |
| Resetting a sample kept the sample date pinned | The student's own data evaluated on the wrong date | Private review (PR #29) |
| "Try a sample" could overwrite saved data without asking | Data loss | Private review (PR #29) |
| App briefly out of step with its package during redeploy; nightly check blind to error pages | Visitors could see an error page, and monitoring wouldn't notice | Me, checking the live site after merge → P13 |
| Setup Next/Back silently discarded edits; attendance could revert to old figures behind a ✓ | Stale attendance → wrong leave advice | Private review (PR #34) |
| Imported timetable text rendered as Markdown, able to load an outside image | Broke the privacy and local-assets promise | Private review (PR #34) |
| Small uploads could produce huge error output | Could slow the live app for everyone | Private review (PR #35) |
| An uploaded lab overlapping an extra session counted twice | Wrong attendance numbers | Private review (PR #35) |
| A malformed workbook silently dropped a class | Wrong timetable with no error shown | Private review (PR #35) |
| Formula-like cells survived into downloaded files | Spreadsheet apps would evaluate them | Private review (PR #35) |
| Multi-line names rendered as headings that could look like a verdict | Misleading results page | Private review (PR #35) |
| An upload could create a setup too large to back up or share | Student could lose their setup | Private review (PR #35) |

---

## 6. Honest limitations

- Rule values that a policy doesn't state are **labelled placeholders**, never guesses; the app shows "Rules need confirmation" with the list.
- The app runs on Streamlit's server: data is processed in server memory for the session and is not saved, logged or shared. It is not a browser-only app, and the copy says so.
- No line chart of attendance over time: the engine has no day-by-day timeline, and drawing one would mean inventing points. The leave journey shows three traced points instead.
- The UI matches the mockups closely but not pixel for pixel (content width, some native Streamlit widgets); the accepted differences are listed in PR #29.
- The nightly browser check confirms the page renders without errors; it does not test a long session's connection, and an unusually slow wake-up can raise a false alarm (accepted in PR #31).
- Timetable upload uses a list template (one row per class). Reading a college's own grid-shaped timetable, or a photo of it, is not supported: both would mean guessing, and a photo would have to go to an outside service.
- The demo video has captions but no voice-over.
- Interviews were recorded as a group summary, not per student; the v1.1.0 validation had three students.
- Live teacher updates and portal integration are out of scope (see [02_findings.md](02_findings.md)).

---

## Evidence file index (`docs/evidence/`)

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

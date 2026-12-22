# Chhutti — Codex evidence pack

**Chhutti** is an attendance leave planner for Indian college students. It answers one question: *"Can I take this leave without falling below my college's attendance minimum?"* It plans against the student's real timetable and their college's own rules (aggregate or per-subject counting, lab weighting, condonation, on-duty leave, recovery date), and every number has a **Show the math** explanation.

| | |
|---|---|
| Live app | https://chhutti.streamlit.app/ |
| Repository | https://github.com/Padmini-Matam/chhutti-planner |
| Release | [v1.0.0](https://github.com/Padmini-Matam/chhutti-planner/releases/tag/v1.0.0) |
| Builder | Matam Padmini (solo) |
| Workshop | GeeksforGeeks × OpenAI "Build with Codex", 28 Nov 2026 |
| Session log | [docs/CODEX_LOG.md](CODEX_LOG.md): every Codex session with surface, exact model, effort, prompt, result and what I corrected (append-only) |

## Where to look, by judging criterion

| Criterion | Weight | Where the evidence is |
|---|---:|---|
| Lifecycle coverage | 30 | [Section 1](#1-lifecycle-coverage): eight stages, each with artefacts in the repo |
| Codex capability use | 25 | [Section 2](#2-codex-capabilities-used): CLI, app, Code Review, GitHub review, repo skill, browser capture, automation |
| Model / reasoning-effort discipline | 20 | [Section 3](#3-models-and-reasoning-effort) and [CODEX_LOG.md](CODEX_LOG.md) |
| Working result / craft | 15 | Live app, [Section 5](#5-bugs-caught-before-users-saw-them), tests (TODO: final count) |
| Problem / originality | 10 | [docs/01_understand.md](01_understand.md), [docs/02_findings.md](02_findings.md) |

---

## 1. Lifecycle coverage

| # | Stage | What happened | Codex surface · model | Evidence |
|---|---|---|---|---|
| 1 | **Understand** | Problem statement, two personas (per-subject and aggregate colleges), assumptions with "Pass if" targets, university rules table. Interviews with 9 students (1st–4th year, AI&DS, IT, CSE, AI&ML, EEE). Findings: A1 and A2 failed (students don't know their college's rule or how labs are weighted), which changed the design. | Written by me; Codex not used for the interviews | [01_understand.md](01_understand.md), [02_findings.md](02_findings.md) |
| 2 | **Plan** | Architecture: a pure engine (no I/O, no clock, Decimal/Fraction only, traces for every number), strict YAML rule packs, build order P1–P11 with a model and effort chosen per step. Revised after my review. | Codex · GPT-6.2-Astra · High | [03_plan.md](03_plan.md), `03-astra-high.png` |
| 3 | **Set up** | `AGENTS.md` (rules Codex must follow: never guess a rule value, no student data, append-only log), CI, branch protection (PR required, `checks` must pass, no force pushes), issues P1–P11. | Codex CLI · GPT-6-Luna · Low for docs | [AGENTS.md](../AGENTS.md), `05-branch-protection.png`, `06-branch-rules.png` |
| 4 | **Build** | Engine (models, rules, schedule, ledger, calculate, simulate), adapters (strict YAML, JSON backup, timetable sharing), Streamlit UI. One issue → branch → PR per step. | Codex app + CLI · GPT-6.2-Sol | `08-app-sol62.png`, PR history |
| 5 | **Test** | Unit, property-based (Hypothesis; nightly profile 500 examples), hand-calculated golden cases (e.g. 66/89 = 74.16%; 73/96 = 76.04%; recovery 21 Dec 2026), Streamlit AppTests, a CI smoke test that installs the app exactly as Streamlit Cloud does, and a test that blocks external asset URLs. 250 tests at v1.0.0; TODO final count after P12. | Codex · GPT-6.2-Sol | `tests/`, CI runs |
| 6 | **Review** | Every PR had two reviews: `@codex review` on GitHub plus a deeper review in the Codex app's Code Review tab, then a written decisions comment (accept / fix / reject with a reason). Visual reviews by the visual model before and after UI changes. | GitHub Codex review; Codex app Code Review; GPT-6.1-Terra | `09-github-codex-review.png`, [Section 4](#4-review-decisions) |
| 7 | **Deploy** | Streamlit Community Cloud, Python 3.12, pinned `requirements.txt`, smoke-tested by hand on desktop and phone; release v1.0.0. | — | `26-live-deployed.png`, `27-live-dashboard.png`, `28-live-phone.jpeg` |
| 8 | **Automate & maintain** | Nightly GitHub Action (full tests + live-site check) that opens an issue on failure. It caught a real failure (issue #25), fixed through PR #26. A `rulepack-from-policy` Codex skill turned the Osmania University regulations into a draft rule pack; Codex **stopped and asked** instead of guessing values the policy doesn't state. Weekly scheduled Codex health check (TODO). P12 UI redesign from user feedback. | GitHub Actions; repo skill · GPT-6.2-Sol; Codex scheduled task · GPT-6-Luna · Low | `29-nightly-run.png`, `29b-auto-issue.png`, `30-codex-asks-q1.png`, `31-codex-asks-q2.png`, `32-scheduled-task.png` (TODO) |

### P12 — redesign driven by user feedback (22 Dec)

I wasn't satisfied with the first UI (plain text on a dark background), so the redesign went through its own mini-lifecycle:

1. **Design:** mockups in Google Stitch (used as design inspiration; all code was written with Codex), revised three times so they only show things the engine can actually calculate → `docs/design/stitch-*.png`.
2. **Spec:** GPT-6.1-Terra (Medium) mapped every number in the mockups to an engine field → [design/SPEC.md](design/SPEC.md). It flagged two problems I had missed: the mockup's "stays in your browser" privacy line was **untrue** for a server-hosted app, and the chart had no real data behind it. Both were removed rather than faked.
3. **Plan before build:** GPT-6.2-Sol (High) gave a file-by-file plan; I asked for a more concrete one before saying "go".
4. **Build** in staged commits, engine untouched.
5. **Human test in a real browser** found a mixed dark/light theme that made labels invisible for anyone in dark mode. The automated tests could not see this.
6. **Visual diff:** GPT-6.1-Terra (High) measured every difference from the mockups → [design/VISUAL_DIFF.md](design/VISUAL_DIFF.md); Sol fixed from that list.
7. **CI caught a deployment-only bug:** fonts were found relative to the repo, which works on my laptop but crashes on Streamlit Cloud's normal install. Fixed by packaging the fonts with the code.

Evidence: `33-terra-design-spec.png`, `34-redesign-local-*.png`, `36-compare-*.png`, `37-terra-current-*.png`, `38-after-*.png`.

---

## 2. Codex capabilities used

| Capability | How it was used | Evidence |
|---|---|---|
| Codex CLI | Setup, early build steps, docs | `02-low-effort.png` |
| Codex desktop app (local project) | Most build work, linked to the local repo and GitHub | `08-app-sol62.png` |
| Code Review tab (app) | Deep review of every PR before merge | PR decisions comments |
| GitHub cloud review (`@codex review`) | Second, independent review on every PR | `09-github-codex-review.png` |
| `AGENTS.md` | Project rules Codex follows (no guessed rule values, privacy, append-only log, local assets only) | [AGENTS.md](../AGENTS.md) |
| Repo skill | `.agents/skills/rulepack-from-policy/`: policy PDF → cited, draft YAML rule pack | `30-…`, `31-…` |
| Asking instead of guessing | Codex stopped on unstated Osmania values; I chose labelled conservative placeholders | `30-codex-asks-q1.png`, `31-codex-asks-q2.png` |
| Browser capture / visual checking | Codex ran the app, captured screenshots and compared them with mockups | `18–25`, `34-…`, `37-…`, `38-…` |
| Image input (visual model) | Terra read the mockup PNGs to write the spec and the visual diff | [SPEC.md](design/SPEC.md), [VISUAL_DIFF.md](design/VISUAL_DIFF.md) |
| Demo recording | Recording of the PR #18 behaviour | `11-pr18-demo.webm` |
| Automation | Nightly Action with automatic issues; weekly scheduled Codex task (TODO) | `29-…`, `29b-…`, `32-…` |

---

## 3. Models and reasoning effort

The rule I followed: **the most capable model only where a mistake is expensive, the visual model for anything judged by eye, low effort for routine docs.** The exact model and effort for every session is in [CODEX_LOG.md](CODEX_LOG.md).

| Model | Effort | Used for | Why |
|---|---|---|---|
| GPT-6.2-Astra (most capable) | High | Architecture plan | Wrong architecture is the most expensive mistake to undo |
| GPT-6.2-Sol (main coding model) | Medium / High (TODO: check per step in the log) | Engine, adapters, UI, fixes | Strong coding at lower cost; High for the big multi-file redesign and bug fixes with tricky edge cases |
| GPT-6.1-Terra (visual) | Medium → High | Design spec from mockups; visual reviews; visual diff | Reads images; High for the element-by-element diff |
| GPT-6-Luna | Low | Docs, scheduled health check | Routine text; no reasoning depth needed |

**Honest note:** for P1 I picked the legacy GPT-6-Sol by mistake. It is logged as it happened, and GPT-6.2-Sol was used from then on. Some early log rows used a lowercase model name; a correction row records this rather than rewriting history.

---

## 4. Review decisions

Every PR has a decisions comment (finding → accept / fix / reject with a reason).

| PR | What | Review outcome |
|---|---|---|
| TODO #… | P1–P7 build steps | TODO: one line each from the PR decisions comments |
| #18 | TODO title | Merged before the app-review P1 fixes were applied; **follow-up PR #19 fixed all 9 app-review findings plus 2 GitHub findings** |
| #19 | Fixes from #18 reviews | 11 findings fixed |
| #23 | P11: live URL and deployment evidence | No major issues |
| #24 | Automate: nightly checks, Codex skill, Osmania rule pack | No major issues; Osmania values checked by me against the official PDF |
| #26 | Fix nightly live-site check | Root cause: missing cookie jar → redirect loop; fixed; actions moved to v7 |
| TODO #… | P12 UI redesign | TODO |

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

---

## 6. Honest limitations

- Rule values that a policy doesn't state are **labelled placeholders**, never guesses; the app shows "Rules need confirmation" with the list.
- The app runs on Streamlit's server: data is processed in server memory for the session and is not saved, logged or shared. It is not a browser-only app, and the copy says so.
- No line chart of attendance over time yet: the engine has no day-by-day timeline, and drawing one would mean inventing points.
- Interviews were recorded as a group summary, not per student.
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
| `18`–`25` | UI screenshots captured by Codex |
| `26-live-deployed.png`, `27-live-dashboard.png`, `28-live-phone.jpeg` | Live deployment, desktop and phone |
| `29-nightly-run.png`, `29b-auto-issue.png` | Nightly run; failure auto-opened issue #25 |
| `30-codex-asks-q1.png`, `31-codex-asks-q2.png` | Codex asking instead of guessing |
| `32-scheduled-task.png` | TODO: weekly scheduled Codex task |
| `33-terra-design-spec.png` | Terra writing the design spec |
| `34-redesign-local-*.png` | First redesign build, incl. dark-mode check |
| `35-network-local-only.png` | TODO: no external requests in the Network tab |
| `36-compare-*.png` | Build vs mockup, side by side |
| `37-terra-current-*.png`, `38-after-*.png` | Visual diff before and after the fixes |

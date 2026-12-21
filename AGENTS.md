# AGENTS.md

## Project

Chhutti is an attendance leave planner for Indian college students who need to meet university attendance rules to sit exams. It plans real leave dates against each student's timetable and rule pack, showing attendance impact, safety margin, recovery dates and the math behind results. Rules may apply per subject or across the semester, and students retain control of their data.

## Setup and commands (Windows PowerShell)

Run these from the repository root.
If activation is blocked, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
streamlit run app.py
pytest
ruff check .
ruff format .
```

## Project layout

- `app.py`: Streamlit entry point.
- `src/chhutti/engine/`: models, rules, schedule, ledger, calculate, simulate; pure Python.
- `src/chhutti/adapters/`: YAML, JSON, timetable sharing, ICS.
- `src/chhutti/ui/`: Streamlit pages only.
- `rule_packs/`: YAML presets with cited sources.
- `tests/unit/`, `tests/properties/`, `tests/golden/`: unit, property-based and golden tests.
- `docs/`: research, plan, evidence and Codex log.

## Architecture rules

- The calculation engine is pure Python: no Streamlit imports, network, filesystem or hidden clock.
- Pass the evaluation date into the engine.
- Use `Decimal` or exact ratios for all percentages and eligibility comparisons.
- Keep attendance arithmetic out of the UI.
- Every displayed number must have a calculation trace.
- Keep aggregate and per-subject rule evaluation distinct.
- If a university rule is ambiguous or missing, stop and ask; never guess a rule value.

## Data and privacy rules

- No external runtime assets (fonts, icons, scripts, images); bundle locally with licences.
- Never put real student data anywhere in the repository; use synthetic test fixtures.
- Do not store or log student data. Do not add analytics.
- Load YAML only with `yaml.SafeLoader` or the project's strict subclass of it; never the full Loader.

## Coding conventions

- Add type hints everywhere.
- Prefer small, pure functions; add docstrings to public functions.
- Include tests in the same PR as code changes.
- Golden fixtures must have hand-calculated expected values.

## Workflow

- Use one branch and one pull request per issue.
- Use conventional commit messages: `feat:`, `fix:`, `test:`, or `docs:`.
- CI must pass before merging.
- Update `docs/CODEX_LOG.md` after each Codex session.
- Never delete or rewrite existing rows in `docs/CODEX_LOG.md`; append new rows. Layout fixes (notes, headers) are allowed and must be named in the commit message. Always record the exact model name (e.g. GPT-6.2-Sol) and effort (Low/Medium/High).

## Review guidelines

Treat these as P0/P1 defects:

- Incorrect attendance calculations.
- Mixing aggregate and per-subject rules.
- Adding OD absences to attended periods instead of removing them from the total.
- Using floats for eligibility comparisons.
- Persisting or logging any student data.
- Importing Streamlit in the engine.
- A per-subject rule passing on the overall percentage while one subject fails.
- Showing estimated or unknown attendance as exact.
- Treating condonation (for example, 65–75%) as normal compliance.
- Counting classes after the exam cutoff.
- Counting holidays or cancelled classes as absences.

## Don't

- Add accounts, databases, OCR or live teacher updates.
- Change rule-pack values without a cited source.
- Weaken tests to make them pass.
- Commit `.venv`, `.env` files or any secrets.

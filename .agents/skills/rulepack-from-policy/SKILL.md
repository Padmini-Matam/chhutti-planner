---
name: rulepack-from-policy
description: Turn a college or university attendance policy supplied as PDF text or pasted rules into a cited Chhutti draft YAML rule pack, a unit test, and a summary of unconfirmed rules. Use when creating a preset from policy evidence.
---

# Create a rule pack from a policy

Work from the repository root. Follow `AGENTS.md` and inspect the current `RulePack` and nested models in `src/chhutti/engine/models.py`, the loader in `src/chhutti/adapters/yaml_rules.py`, existing presets in `rule_packs/`, and `tests/unit/test_yaml_rules.py`. The current models and engine behavior define the supported schema.

## Extract and cite the rules

Identify the institution, applicable course or cohort, policy edition/effective date, and any amendments. Use the supplied attendance text as evidence. If given a PDF, inspect the relevant clauses, tables and footnotes together. Ask for readable text if a passage cannot be extracted reliably.

For each policy-derived field, record its exact supporting quotation and location (document title, page/section or clause, or numbered lines of pasted text). Keep the underlying meaning, units, boundary conditions and qualifications intact. In the YAML `sources` list, use `RuleSource` entries with `kind`, `note`, and `url` when a real source URL is provided or verified. Put the YAML field path(s), location and verbatim quotation in each `note` so that every policy value can be traced to its supporting line. Cite all applicable fields, including booleans and period weights. Identify unattributed pasted text as unverified evidence with the appropriate supported source kind. Record technical metadata such as `schema_version`, pack ID, local version, `status` and display formatting as repository choices where applicable.

### Policy checklist

- [ ] Thresholds and scope: aggregate percentage, per-subject theory percentage and per-subject lab percentage. Confirm which apply and whether the threshold is inclusive.
- [ ] Counting: periods or sessions, including the default number of periods for theory and lab. Check whether a multi-period lab counts once or by its periods.
- [ ] Condonation: whether available, band (lower and upper boundaries), fee in INR, permitted grounds, approval and certificate requirements. Treat condonation as conditional relief.
- [ ] On-duty (OD): whether allowed, treatment of approved absences, prior approval, maximum allowance per semester and its basis (calendar or teaching days). The schema supports exclusion from the denominator for approved OD.
- [ ] Rounding: whether eligibility uses an exact comparison, floor, ceiling or half-up rounding, and the required precision. Distinguish display rounding from eligibility and set `rounding.confirmed` only with policy evidence.
- [ ] Exam cutoff: the event or date that ends the attendance count and whether the cutoff day is included. Confirm whether `semester.exam_cutoff_date` represents it correctly.

## Handle gaps before selecting values

For every missing, ambiguous, conflicting or unsupported rule, add an explicit item to the draft's `assumptions` list naming the field, the uncertainty, and what must be confirmed. Mark relevant confirmation flags false, such as `rounding.confirmed` and `od.cap_basis_confirmed`. Use `null` for an unknown or inapplicable field only where the schema permits it and the engine interpretation is accurate. Explain which meaning applies in `assumptions`.

Per `AGENTS.md`, stop and ask the user to clarify missing or ambiguous policy values. Show the extracted evidence and proposed assumptions while awaiting clarification. Never fill a required field with a guessed threshold, counting mode, period count, rounding rule, cutoff, disabled exception, or model default merely to make validation pass. If the existing schema cannot represent an unresolved or unsupported rule (for example, a policy that requires both aggregate and per-subject compliance), explain the limitation and defer saving the new loadable preset until the rule is resolved. Resume after clarification, keeping any remaining representable uncertainties in `assumptions` and in the summary. Do not alter engine behavior, validation, or existing presets to force a fit.

## Produce the deliverables

1. Write `rule_packs/<pack-id>.yaml` with a unique, descriptive ID and `status: draft`. Use schema-supported fields and types for `schema_version`, `id`, `version`, `label`, `status`, `sources`, `scope`, `thresholds`, `counting`, `rounding`, `condonation`, `od`, `cutoff` and `assumptions`. Keep aggregates and per-subject rules distinct. Preserve exact percentage values and use the existing strict loader for validation. Keep the pack in draft status even when all fields have evidence.
2. Add a typed unit test in `tests/unit/` (extend `test_yaml_rules.py` where appropriate). Load the actual YAML using `chhutti.adapters.yaml_rules.load_rule_pack` and assert the ID, draft status, scope, sourced thresholds, counting, condonation, OD, rounding and cutoff values, including relevant confirmation flags and assumptions. Derive expected values independently from the quoted policy, using `Decimal` for percentages. Check that citations are present for the rules. Use synthetic data only.
3. Run the relevant unit test, `ruff check .` and `pytest` from the repository root. Resolve validation or test failures without inventing policy or weakening tests.
4. Report the YAML and test paths, verification results, and a short list of all unconfirmed rules and specific clarifying questions, including unsupported or blocked values. If a required field is unresolved, report which deliverable must wait. Follow the repository's append-only log convention in `docs/CODEX_LOG.md`.

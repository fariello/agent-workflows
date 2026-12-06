---
id: 91fig-cok22
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/91fig-cok22.jsonl; use `aw show 91fig-cok22`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: See CI fail again and keep it from going unseen

## Concern

GitHub CI (`.github/workflows/tests.yml`) has failed on every push since 2026-09-27: the last green run is `f69ad318a`, and 1,623 first-parent commits have landed on main since (measured 2026-10-12 with `gh run list --workflow tests.yml`). Nothing on this machine reads CI, so nobody saw it. Separately, plan `12mag-rip14` proposed gating stale spec line pointers in CI, which would add one more check that nobody sees.

## Scope

Coordinates four children. Order 01 makes CI pass again. Order 02 adds a periodic checkup (every N main commits, default 100) that reads CI's result and runs slow checks, shown by `aw attention` and `aw doctor`. Order 03 makes runs refuse to start new work when CI has not passed in N commits, with an override. Order 04 refuses to merge a lane that makes a spec line pointer stale, replacing `12mag-rip14`'s CI step.

## Goal

CI passes again, and from then on a failing CI is shown to the maintainer within 100 commits of main without anyone visiting GitHub, and blocks new run work until it is fixed or deliberately overridden.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: children

- [ ] E-01 CONFIRM 62tew-bom35 REACHED executed
  - Depends on: none
  Confirm child 01 (`62tew-bom35`, make CI pass again) reached `executed`, with a green `tests.yml` run on main.
  - Expected outcome: `62tew-bom35` is under `plans/executed/`; `gh run list --workflow tests.yml` shows a `success` run whose head commit contains `62tew-bom35`'s commits (the same containment check `62tew-bom35` V-06 demands).
  - Execution state: pending

- [ ] E-02 CONFIRM 24coq-bop80 REACHED executed
  - Depends on: none
  Confirm child 02 (`24coq-bop80`, periodic checkup) reached `executed`.
  - Expected outcome: `24coq-bop80` is under `plans/executed/`; `aw attention` prints a checkup line.
  - Execution state: pending

- [ ] E-03 CONFIRM 36guv-mow72 REACHED executed
  - Depends on: E-02
  Confirm child 03 (`36guv-mow72`, hard stop with override) reached `executed`.
  - Expected outcome: `36guv-mow72` is under `plans/executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 45waf-bat75 REACHED executed
  - Depends on: none
  Confirm child 04 (`45waf-bat75`, merge-check gate on stale spec pointers) reached `executed`.
  - Expected outcome: `45waf-bat75` is under `plans/executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `62tew-bom35` | `20261012-cihealth-01-62tew-bom35-make-ci-pass-again-on-every-leg.ipd.md` | Fixes the install, test, type-check and records failures so every `tests.yml` job passes. | none |
| 02 | `24coq-bop80` | `20261012-cihealth-02-24coq-bop80-run-a-periodic-checkup-every-n-commits-and-show-its-result.ipd.md` | Every N main commits, one run reads CI's latest result from GitHub and runs the slow checks; saves it; `aw attention` and `aw doctor` show it. | none |
| 03 | `36guv-mow72` | `20261012-cihealth-03-36guv-mow72-stop-starting-new-run-work-when-ci-has-not-passed-in-n-commi.ipd.md` | Runs refuse to start new work when CI has not passed in N commits, unless `--allow-red-ci "<why>"`; CI-repair plans always run. | `executed:24coq-bop80, executed:62tew-bom35` |
| 04 | `45waf-bat75` | `20261012-cihealth-04-45waf-bat75-refuse-to-merge-a-lane-that-makes-a-spec-line-pointer-stale.ipd.md` | At the runner's merge check, refuses a lane that makes a spec line pointer stale; replaces `12mag-rip14`. | `executed:95gav-rag40` |

Order 04 waits on `95gav-rag40` (Set `40jig-vit57`), which makes the detector accurate. Order 03 must not ship before Order 01: shipping the hard stop while CI is red would stop every run.

## Completion criteria (the whole Set is done only when)

- CI passes on main. OWNER: `62tew-bom35`.
- `aw attention` and `aw doctor` show the last checkup and CI state, refreshed at most every N main commits by exactly one of any number of parallel runs. OWNER: `24coq-bop80`.
- A run refuses to start new work when CI has not passed in N commits, records an override reason when given one, and always lets a CI-repair plan run. OWNER: `36guv-mow72`.
- A lane that makes a spec line pointer stale is not merged. OWNER: `45waf-bat75`.

## Cross-IPD validation

- ONE NUMBER, ONE PLACE. Orders 02 and 03 read the same setting (`ci_checkup_interval_commits` in `.aw/config/project.json`, default 100) and the same saved checkup record. Order 03 does not read GitHub itself. OWNER: `36guv-mow72` V-items demonstrate it.
- THE STOP CANNOT BLOCK ITS OWN FIX. Order 03's always-allowed set is the project setting `ci_red_exempt_sets`, which Order 03 sets to `["cihealth"]` in `.aw/config/project.json` (its OQ resolving the exemption), so this Set's plans always run. OWNER: `36guv-mow72`.

## Deferred / out of scope (with reason)

- Running the full CI matrix locally: CI is the place for other OSes and Pythons; this Set makes its result visible instead.
  - Carrier-Declined: the checkup reads CI's real result, which is the cross-platform answer.

## Scope check

- Over-scope: none.
- Under-scope: none known.

## Required tests / validation

NONE OWNED BY THIS PLAN: each child carries its own tests and the bare suite. This plan confirms each child executed (E-01..E-04).

## Spec / documentation sync

N/A here; each child records its own.

## Open questions

### OQ-01: Where should stale spec pointers be gated, given nobody watches CI?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: At the runner's merge check (Order 04), plus the periodic checkup (Order 02) for changes made by hand; not in CI alone (maintainer, 2026-10-12, during /plan-review of Set gradfix). This answers plan `12mag-rip14` OQ-01, which is retired as superseded by this Set.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: the pasted `- Status: executed` line of `62tew-bom35`, the pasted `gh run list --workflow tests.yml` row showing `success`, and the pasted `git merge-base --is-ancestor <62tew-bom35's last commit> <that run's headSha>` exit status 0. FAILS if the green run predates `62tew-bom35`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: the pasted `- Status: executed` line of `24coq-bop80` and an `aw attention` excerpt with the checkup line.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: the pasted `- Status: executed` line of `36guv-mow72`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: the pasted `- Status: executed` line of `45waf-bat75`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Sequencing is the child table's `Depends on` column: Orders 01, 02 and 04 have no edge to each other (Order 04 waits only on `95gav-rag40`); Order 03 waits on 01 and 02. Each child needs its own human approval. Open questions: OQ-01 is `resolved` and not blocking.

Execution contract: this plan writes no code, test or record of its own; commit only through `aw commit` and never push; paste the ACTUAL `aw find plans`, `gh run list` and `git merge-base` output for every `V-*` item and never claim a child executed from memory. Lifecycle: under `aw oc run` / `aw agy run` the runner retires this orchestrator once every child is `executed`; executing by hand, confirm each child and finish with `aw ipd finalize <plan> --actor <agent/model> --message <summary> --apply`, never a hand `git mv`.

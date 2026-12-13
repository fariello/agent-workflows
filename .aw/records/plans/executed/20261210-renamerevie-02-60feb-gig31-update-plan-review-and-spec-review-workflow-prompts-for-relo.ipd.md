---
id: 60feb-gig31
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/60feb-gig31.jsonl; use `aw show 60feb-gig31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update plan-review and spec-review workflow prompts for relocated review-event writer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Replace every stale `aw reviews record` invocation and reference across the `/plan-review`, `/spec-review`, and `plans-README.md` workflow files under `.aw/system/workflows/` with `aw meta log-review` (shipped by prerequisite child `66kos-fij26`, Order 01), so reviewing agents invoke the live schema-2 review-event writer without failing on the retired top-level `aw reviews` command.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update workflow prompt files and template

- [x] E-01 Update the `/plan-review` entry prompt and step files (`.aw/system/workflows/plan-review/plan-review.md`, `.aw/system/workflows/plan-review/steps/r2-executability.md`, `.aw/system/workflows/plan-review/steps/s6-rereview.md`, and `.aw/system/workflows/plan-review/steps/s7-finalize.md`) to invoke `aw meta log-review`.
  1. Confirm the shipped subcommand name from `agent_workflows/command_surface.py::COMMAND_INVENTORY` (delivered by `66kos-fij26`; `aw meta log-review`).
  2. Replace every `aw reviews record` occurrence in `plan-review.md`, `steps/r2-executability.md`, `steps/s6-rereview.md`, and `steps/s7-finalize.md` with `aw meta log-review`, preserving every flag (`--round`, `--kind`, `--verdict`, `--readiness`, `--review-depth`, `--reviewer`, `--review-ref`, `--findings-summary`), step ordering rule (write review event before `aw ipd set reviewed`), and S6/R2 prohibition.
  - Depends on: none
  - Expected outcome: All four `/plan-review` files reference `aw meta log-review` consistently, with zero occurrences of `aw reviews record` or `aw reviews` remaining.
  - Execution state: performed

- [x] E-02 Update the `/spec-review` prompt and rationale document (`.aw/system/workflows/spec-review/spec-review.md` and `.aw/system/workflows/spec-review/README.md`) to invoke `aw meta log-review` while preserving every load-bearing element tested by `tests/test_spec_review_attestation.py`.
  1. Replace all 14 `aw reviews record` occurrences (across 13 lines, including both occurrences on line 65) in `.aw/system/workflows/spec-review/spec-review.md` and both occurrences (on line 27) in `.aw/system/workflows/spec-review/README.md` with `aw meta log-review`.
  2. Preserve every prohibition against passing `--readiness` on a spec subject and every load-bearing token asserted by `tests/test_spec_review_attestation.py::WorkflowPackageTests.REQUIRED` (body tokens `aw specs set reviewed`, `aw specs note`, `aw specs check`, `aw specs set approved`, `subject:`, `subject_type:`, `- Readiness:`, `` `status` front-matter mirror ``, `subject_gating_blocks`, `review_findings.SEVERITIES`, `plan_readiness.VERDICTS`, `review_findings.is_gating`, and `## What is SHARED and must not be re-stated here`; README tokens `review_findings`, `plan_readiness.VERDICTS`, and `/spec-review`).
  - Depends on: E-01
  - Expected outcome: Both `/spec-review` files use `aw meta log-review`, pass all attestation and feasibility tests, and contain zero `aw reviews record` references.
  - Execution state: performed

- [x] E-03 Update `.aw/system/workflows/templates/plans-README.md` so newly scaffolded target repositories document `aw meta log-review` instead of `aw reviews record`.
  1. Replace both `aw reviews record` references in `.aw/system/workflows/templates/plans-README.md` with `aw meta log-review` without introducing em or en dashes.
  - Depends on: E-01
  - Expected outcome: The installer template `.aw/system/workflows/templates/plans-README.md` matches `aw meta log-review` and carries zero `aw reviews record` references.
  - Execution state: performed

### Task group 2: Validation and scoped commit

- [x] E-04 Verify zero stale `aw reviews` references remain under `.aw/system/workflows/`, run workflow and full repository validation suites, and commit path-scoped with `aw commit 60feb-gig31 -- <paths>`.
  1. Run `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/` and confirm 0 matches.
  2. Run `python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_installer.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only the modified files in declared `scope_paths` (plus this plan) using `aw commit 60feb-gig31 -- <paths>`.
  - Depends on: E-02, E-03
  - Expected outcome: Zero stale references remain in `.aw/system/workflows/`, all workflow and full-suite checks pass cleanly, and a path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `.aw/system/workflows/` contains the single authoritative copy of `/plan-review`, `/spec-review`, and installer templates (`.agents/skills/` shims point into `.aw/system/workflows/` and contain zero `aw reviews record` references).
- `tests/test_plan_review_step_files.py`, `tests/test_plan_review_feasibility_rule.py`, and `tests/test_spec_review_attestation.py` enforce structural invariants on `plan-review/steps/s7-finalize.md`, `spec-review/spec-review.md`, and `spec-review/README.md` (including preserving every token in `test_spec_review_attestation.py` `REQUIRED` and not duplicating the feasibility rule).
- `tests/test_agents_section_records.py` checks `AGENTS.md` section records only and does not gate `.aw/system/workflows/` content hashes.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/system/workflows/plan-review/plan-review.md` (1 occurrence on 1 line), `steps/r2-executability.md` (2 occurrences on 2 lines), `steps/s6-rereview.md` (3 occurrences on 3 lines), `steps/s7-finalize.md` (8 occurrences across 7 lines, with 2 on line 100) | 14 occurrences across 13 lines in four `/plan-review` files instruct reviewing agents to run `aw reviews record`, which exits 2 once `66kos-fij26` lands. |
| F-02 | `.aw/system/workflows/spec-review/spec-review.md` (14 occurrences across 13 lines, with 2 on line 65) and `.aw/system/workflows/spec-review/README.md` (2 occurrences on line 27) | 16 occurrences across 14 lines in `/spec-review` instruct reviewing agents to run `aw reviews record` and document its `--readiness` refusal on specs. |
| F-03 | `.aw/system/workflows/templates/plans-README.md` (2 occurrences across 2 lines) | The `plans-README.md` installer template copies `aw reviews record` into target repositories during `aw install`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Update all four `/plan-review` files under `.aw/system/workflows/plan-review/` to use `aw meta log-review`.
2. `E-02`: Update `.aw/system/workflows/spec-review/spec-review.md` and `.aw/system/workflows/spec-review/README.md` to use `aw meta log-review` while preserving all tested invariants.
3. `E-03`: Update `.aw/system/workflows/templates/plans-README.md` to use `aw meta log-review`.
4. `E-04`: Verify zero stale hits under `.aw/system/workflows/`, run workflow tests, bare pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart LR
    C1["Child 66kos-fij26 landed:<br/>aw meta log-review"] --> E1["E-01: plan-review prompts<br/>(4 files)"]
    E1 --> E2["E-02: spec-review prompt & README<br/>(2 files)"]
    E1 --> E3["E-03: templates/plans-README.md<br/>(1 file)"]
    E2 --> E4["E-04: Zero-hit grep, workflow tests,<br/>pytest, attention, sanitize"]
    E3 --> E4
```

## Deferred / out of scope (with reason)

- Updating `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/AGENT_QUICKSTART.md`, `agent_workflows/ipd_schema.py`, and `agent_workflows/check_engine.py`: assigned to sibling child `88net-zih61` (Order 03).
  - Carrier: 88net-zih61
- Updating `docs/`, `.aw/records/*/README.md`, and `CHANGELOG.md`: assigned to sibling child `80dew-xag29` (Order 04).
  - Carrier: 80dew-xag29
- Updating implemented specs and remaining test fixture `actor.tool` strings: assigned to sibling child `62gaz-ver17` (Order 05).
  - Carrier: 62gaz-ver17

## Scope check

- Over-scope: none. Only the seven workflow and template files under `.aw/system/workflows/` that contain `aw reviews record` references are modified.
- Under-scope: none. Every file under `.aw/system/workflows/` matching `aw reviews`, `reviews record`, or `reviews-record` is included in declared `scope_paths`.

## Required tests / validation

- `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/` returning 0 matches (`V-01`, `V-02`, `V-04`).
- `python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_installer.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-02`, `V-04`).

## Spec / documentation sync

- Synchronizes `.aw/system/workflows/plan-review/`, `.aw/system/workflows/spec-review/`, and `.aw/system/workflows/templates/plans-README.md` with `aw meta log-review` shipped by `66kos-fij26`.
- Specifications and `docs/` are updated by sibling children `80dew-xag29` and `62gaz-ver17`.

## Open questions

None open. (Prerequisite child `66kos-fij26` owns non-blocking `OQ-01` confirming `aw meta log-review`; this plan runs after `66kos-fij26` is `executed` and matches the exact subcommand shipped there.)

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff .aw/system/workflows/plan-review/` and `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/plan-review/` (0 matches), confirming all 14 `aw reviews record` occurrences across 13 lines in `plan-review.md`, `steps/r2-executability.md`, `steps/s6-rereview.md`, and `steps/s7-finalize.md` now name `aw meta log-review` with all flags and step-ordering rules intact.
  - Observed evidence: `git diff aade56742 303ddee3f -- .aw/system/workflows/plan-review/` changed 4 files (plan-review.md 1 line, steps/r2-executability.md 2 lines, steps/s6-rereview.md 3 lines, steps/s7-finalize.md 7 lines). Token census of removed/added lines: `14 aw reviews record` removed, `14 aw meta log-review` added; every other token on those lines (`aw ipd set` x14 counting both sides, `aw show`, `aw oc review`, `aw agy review`) is unchanged, so flags, the "BEFORE `aw ipd set reviewed`" ordering rule, and the S6/R2 prohibitions are preserved verbatim. Example hunk (s7-finalize.md:60): `-aw reviews record <subject-id6> --round <n> --kind gate --verdict "<verdict>" \` / `+aw meta log-review <subject-id6> --round <n> --kind gate --verdict "<verdict>" \`. `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/plan-review/`: no output (exit 1, 0 matches). Subcommand confirmed live: `python3 -m agent_workflows meta log-review --help` prints `usage: agent-workflows meta log-review ... --round ROUND --kind {gate,refinement} --verdict VERDICT [--readiness READINESS] [--review-depth REVIEW_DEPTH] [--reviewer REVIEWER] [--review-ref REVIEW_REF] [--findings-summary FINDINGS_SUMMARY]`; `agent_workflows/command_surface.py:784` declares `command="meta log-review"`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff .aw/system/workflows/spec-review/`, `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/spec-review/` (0 matches), and `python3 -m pytest tests/test_spec_review_attestation.py tests/test_plan_review_feasibility_rule.py` pass output confirming all 16 occurrences across 14 lines use `aw meta log-review` and every load-bearing prohibition and token check passes.
  - Observed evidence: `git diff aade56742 303ddee3f -- .aw/system/workflows/spec-review/` changed spec-review.md (13 lines) and README.md (1 line, both occurrences on line 27); token census: `16 aw reviews record` removed, `16 aw meta log-review` added, nothing else on those lines changed, so every `--readiness` prohibition remains (6 `--readiness` mentions still in spec-review.md). `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/spec-review/`: no output (0 matches). `python3 -m pytest -o addopts="" -q -n 6 tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_installer.py` (includes the two named files): `195 passed in 49.48s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff .aw/system/workflows/templates/plans-README.md` confirming both occurrences use `aw meta log-review` with zero em or en dashes.
  - Observed evidence: `git diff aade56742 303ddee3f -- .aw/system/workflows/templates/plans-README.md`:
    @@ -41 +41 @@
    -  `aw reviews record`; awaiting human sign-off.
    +  `aw meta log-review`; awaiting human sign-off.
    @@ -50 +50 @@
    -through `aw reviews record` (never hand-edit `.aw/records/meta/<id6>.jsonl` or the front-matter
    +through `aw meta log-review` (never hand-edit `.aw/records/meta/<id6>.jsonl` or the front-matter
  `grep -nP '[\x{2013}\x{2014}]' .aw/system/workflows/templates/plans-README.md`: exit 1 (zero em or en dashes).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/` (0 matches), `python3 -m pytest tests/test_plan_review_step_files.py tests/test_plan_review_feasibility_rule.py tests/test_spec_review_attestation.py tests/test_workflow_bodies_writing_standard.py tests/test_installer.py` pass output, bare `python3 -m pytest` pass summary, `aw attention --check` (exit 0), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), and the `aw commit 60feb-gig31` commit hash.
  - Observed evidence: `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/system/workflows/`: no output, exit 1 (0 matches). Named workflow tests (default addopts): `40 passed in 7.54s`; with slow tests included (`-o addopts=""`): `195 passed in 49.48s`. Bare `python3 -m pytest`: `4736 passed, 1 skipped, 11 warnings in 189.45s (0:03:09)`. `aw attention --check`: exit 0. `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12172,"findings":0,...}`. Commit via `aw commit 60feb-gig31 -- <7 workflow paths>`: `aw commit: committed 7 path(s): 303ddee3fc4761d61fcc9f38d4ad1ed6012324f8`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after prerequisite child `66kos-fij26` reaches `executed`; open questions: none open on this child. Work in an isolated git worktree, never directly on `main`. Scope fence (declared `scope_paths` in `.aw/records/meta/60feb-gig31.jsonl`, inspected with `aw show 60feb-gig31`): only the seven declared workflow files plus this plan file; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for every command named in `V-01` through `V-04`; never claim a check passed without running it. Commit only through `aw commit 60feb-gig31 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 60feb-gig31 --actor <agent/model> --message "<summary>" --apply` (never use a raw `git mv` to `executed/`).

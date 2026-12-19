---
id: 43fuv-pec81
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/43fuv-pec81.jsonl; use `aw show 43fuv-pec81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Author aw synth documentation, update runner-profiles and research README, and run whole-Set validation

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Author user-facing documentation for `aw synth` (`docs/synth.md`), update `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` for all changes delivered by Set `awsynth`, and execute whole-Set end-to-end validation (`tests/test_synth_e2e.py` plus full repository test, lint, metadata, and leak-sanitizer gates) proving specification `37jip-mej96` works end to end across both spec and research workflows.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User-facing documentation and repository READMEs

- [ ] E-01 Write `docs/synth.md` and update `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` (`37jip-mej96 R-11`, `37jip-mej96 R-72`, `37jip-mej96 R-130`).
  1. Author `docs/synth.md` following `.aw/system/workflows/technical-writing/technical-writing.md` (with zero em or en dashes in user-facing prose): explain quick vs thorough modes, concise vs explicit syntax, rosters and `aw synth config`, `--gates exceptions|each`, `--from-spec`, `--research-from`, `--prepare-only` plus `import --returns`, stage recovery (`resume`, `accept`, `reject`, `decide`, `cancel`), finalization rules (`to-review` multi-model gate vs `draft`), isolation honesty (`enforced` vs `instruction-only`), and research evidence caps. Include a Mermaid flowchart of the user-facing lifecycle.
  2. Update `docs/runner-profiles.md` for `37jip-mej96 R-11`: document `agy` profile `variant` support (`low|medium|high|xhigh|max`, passed as `--effort <variant>` by `aw synth`) and single-segment `agy` model IDs alongside existing `oc` rules, with zero em or en dashes.
  3. Update `.aw/records/research/README.md` with documentation rows for the new `aw synth` research fields (`run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, `assurance`), relations (`assessment_subject`, `reused_from`), D177 `[.<ace>][.<model>]` filename facet grammar, and the R-97 status-aware pipeline position rule.
  4. Add an entry in `CHANGELOG.md` summarizing the `aw synth` feature, D177 ACE facet grammar, `agy` variant support, `aw specs set --from-spec`, and MS registry amendment, with zero em or en dashes.
  - Depends on: none
  - Expected outcome: All user-facing docs, research README, and changelog are accurate, proofread, and pass prose-dash and docs checks.
  - Execution state: pending

### Task group 2: End-to-end integration tests across the complete Set

- [ ] E-02 Create `tests/test_synth_e2e.py` exercising complete CLI-level spec and research runs through scripted `oc` and `agy` ACE doubles (`37jip-mej96 R-03`, `37jip-mej96 R-64`, `37jip-mej96 R-100`, `37jip-mej96 R-117`).
  1. Scenario 1 (multi-model thorough spec run with `--gates each`, split candidate, conflict decision, and clean finalize): run `aw synth spec ... --gates each --apply`, accept candidate gate, decide `needs: maintainer` conflict, run `synth-refine` + `verify`, accept final gate, run `aw synth finalize --apply`, verify `to-review` auto-advance (`auto_advance: multi-model`), verify `aw runs` lists the run with zero missing artifacts, verify `aw check meta`, `aw research index --check`, and `aw specs check` pass, and walk `## Synthesis provenance` links end to end with zero dangling references.
  2. Scenario 2 (single-participant quick spec run): run `aw synth spec ... --only opus --mode quick --apply`, observe `capped-unverified` + `fixes-unverified`, run `aw synth accept --by-human --message ...`, run `aw synth finalize --apply`, verify spec stays `draft` (`auto_advance: not-multi-model`, exit 0, `Next  aw specs set to-review <id6>`).
  3. Scenario 3 (multi-model thorough research run): run `aw synth research ... --apply`, exercise origin deduplication, citation checks, post-citation-check `synth-refine` confidence capping, and finalize to `reference` with `informational` intermediates and zero spec lifecycle fields.
  4. Scenario 4 (multi-backend check): run the clean spec lifecycle across `repository`, `companion`, and `home` record placements verifying zero reliance on private runtime caches.
  - Depends on: E-01
  - Expected outcome: `tests/test_synth_e2e.py` proves all twelve code children interoperate cleanly end to end through the real CLI.
  - Execution state: pending

### Task group 3: Whole-Set validation and path-scoped commit

- [ ] E-03 Run whole-Set tests, documentation checks, type checks, metadata/plan/research checks, leak sanitizer, and commit path-scoped.
  1. Run all Set `awsynth` tests: `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_*.py tests/test_cli_quality_gates.py tests/test_runner_profiles.py tests/test_research_index.py`.
  2. Run `python3 -m mypy agent_workflows/synth_*.py agent_workflows/artifact_naming.py agent_workflows/research_contract.py agent_workflows/runner_profiles.py agent_workflows/artifact_meta.py`.
  3. Run bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw check prompts --all`, `aw research index --check`, `aw check docs` (or repo docs/dash check), and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only declared scope paths plus this plan via `aw commit 43fuv-pec81 -- <paths>`.
  - Depends on: E-02
  - Expected outcome: Every Set test, full test suite, type check, docs/dash check, metadata check, and sanitizer passes cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- User-facing documentation (`docs/*.md`, `CHANGELOG.md`) must contain zero em or en dashes (`prose_dash.py` and `GEMINI.md` rule 3).
- `tests/test_cli_quality_gates.py` and `docs_check.py` verify CLI help, command declarations, and documentation consistency across the repository.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` Section 11 item 12 | Grouping `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, `CHANGELOG.md`, and whole-Set E2E validation into the terminal child ensures docs reflect the final shipped behavior and whole-Set validation runs after all 12 code children land. |

## Proposed changes (ordered, validatable)

1. `E-01`: Write `docs/synth.md` and update `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md`.
2. `E-02`: Create `tests/test_synth_e2e.py` exercising full CLI spec, research, gate, recovery, traceability, and multi-backend scenarios.
3. `E-03`: Run whole-Set validation, full pytest suite, mypy, repo checks, and leak sanitizer, and commit path-scoped.

```mermaid
flowchart LR
    Code["Orders 01-12 executed"] --> Docs["Write docs/synth.md + update runner-profiles, research README, CHANGELOG"]
    Docs --> E2E["Create tests/test_synth_e2e.py (spec, research, gates, 3 backends)"]
    E2E --> Gate["Run full pytest, mypy, aw check meta/plans/prompts/docs, aw sanitize"]
    Gate --> Commit["aw commit 43fuv-pec81"]
```

## Deferred / out of scope (with reason)

- Filing post-approval deferred backlog items (Codex/Claude Code ACE adapters, `OQ-17` `example-ids` fence handling, `OQ-7` `--detach`) is outside this implementation Set and belongs to follow-up backlog triage once `37jip-mej96` is implemented.

## Scope check

- Over-scope: none. Only the four documentation/changelog files and `tests/test_synth_e2e.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_*.py tests/test_cli_quality_gates.py` (`V-02`, `V-03`).
- `python3 -m mypy agent_workflows/synth_*.py` (`V-03`).
- Bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw check prompts --all`, `aw research index --check`, and `aw sanitize --agent` (`V-03`).

## Spec / documentation sync

- Synchronizes `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` with specification `37jip-mej96` and executes final whole-Set verification.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste prose-dash check output confirming zero em or en dashes in `docs/synth.md`, `docs/runner-profiles.md`, and `CHANGELOG.md`, plus `git diff --stat` confirming all four documentation files were updated cleanly.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_e2e.py` confirming all four CLI end-to-end scenarios pass, including provenance link walking (`37jip-mej96 AC-58`), all three storage backends (`37jip-mej96 AC-105`), and CLI help/declarations (`37jip-mej96 AC-107`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste final summary lines of `tests/test_synth_*.py`, `python3 -m mypy`, bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw check prompts --all`, `aw research index --check`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 43fuv-pec81`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `12boz-zix68` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 43fuv-pec81`): `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, `CHANGELOG.md`, `tests/test_synth_e2e.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 43fuv-pec81 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 43fuv-pec81 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

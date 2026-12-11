---
id: 99yeq-guw46
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99yeq-guw46.jsonl; use `aw show 99yeq-guw46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update runner dispatch, classifiers, CLI hints, and repo shims and skills to /aw-<verb>

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update all runtime slash-command producers, review-history classifiers, and CLI/doctor/attention/partition remediation messages to the `/aw-<verb>` syntax decided in `DECISIONS.md` D178 (backlog `50gov-zib19`), and synchronize this repository's live `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` atomically in the same plan.
Pairing runner prompt updates with this repository's live shim/skill regeneration eliminates any transient window on `main` where `aw oc review`, `aw agy review`, `aw oc validate`, or `aw agy validate` dispatches a slash command absent from `.opencode/commands/`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner prompts and review-record classifiers

- [ ] E-01 Update runner prompt builders and runner help/remediation strings in `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py`:
  1. In `agent_workflows/runner_shared.py::build_review_prompt`, keep `review_handler_for(item)` returning `"plan-review"` or `"spec-review"` (preserving run-state `review_handler` schema and analytics), and emit `command = f"/aw-{handler} {rel_path}"` (via `engine.shim_command_name(handler)` or `f"aw-{handler}"`).
  2. In `agent_workflows/runner_shared.py::build_validate_prompt`, emit `command = f"/aw-verify-execution {rel_path}"`.
  3. Update operator-facing remediation, preflight, and answer-classification messages in `agent_workflows/runner_shared.py` (`build_answer_notice` examples `"/aw-askme that again"` / `"use /aw-askme"`, `IPD-M113` preflight hints naming `/aw-plan-review`, `plan_audit_target` refusal naming `/aw-plan-review`, `remedy = f"/aw-spec-review {rel_target}"`, and `nogo` answer prompt instruction naming `/aw-plan-review`).
  4. Update CLI help text and module docstrings in `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` from `/plan-review` and `/verify-execution` to `/aw-plan-review` and `/aw-verify-execution`.
  - Depends on: none
  - Expected outcome: `build_review_prompt` emits `/aw-plan-review <path>` for IPDs and `/aw-spec-review <path>` for specs, `build_validate_prompt` emits `/aw-verify-execution <path>`, `review_handler_for` still returns `"plan-review"` / `"spec-review"`, and runner help/error messages reference `/aw-<verb>`.
  - Execution state: pending

- [ ] E-02 Widen review-history classifiers and lint remediation messages in `agent_workflows/plan_readiness.py` and `agent_workflows/ipd_lint.py` while preserving backward compatibility for all historical records:
  1. In `agent_workflows/plan_readiness.py`, widen `_WORKFLOW_LABEL_RE` to `re.compile(r"/(?:aw[\s-]+)?(?:plan|spec)-review", re.IGNORECASE)` and `_WORKFLOW_NAME_CLAUSE_RE` to `re.compile(r"(?:/aw[\s-]+|/)?(?:plan|spec)-review", re.IGNORECASE)`, and update docstrings/comments to list `/aw-plan-review` and `/aw-spec-review` alongside legacy forms.
  2. In `agent_workflows/ipd_lint.py`, widen `_REVIEW_EVIDENCE_RE` to accept `/?(?:aw-)?plan-review(?:-long)?\b` alongside `APPROVE`, `NO-GO`, and `REJECT`, and update `check_open_questions_list` and `check_readiness_attestation` diagnostic hints from `/askme` and `/plan-review` to `/aw-askme` and `/aw-plan-review`.
  - Depends on: none
  - Expected outcome: Both classifiers accept historical `/plan-review`, `/spec-review`, `/plan-review-long`, and `/aw plan-review` entries AND new `/aw-plan-review` and `/aw-spec-review` entries, with zero regressions on existing tracked history records.
  - Execution state: pending

### Task group 2: CLI, doctor, attention, partition, specs, and review hints

- [ ] E-03 Update user-facing slash-command hints across `agent_workflows/attention.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `agent_workflows/partition.py`, `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, and `agent_workflows/review_rereview.py`:
  1. `agent_workflows/attention.py`: change `TODO: Run \`/aw setup-repo\`` to `TODO: Run \`/aw-setup-repo\` (or ask your agent to "run setup-repo") to set up this repo.`.
  2. `agent_workflows/doctor.py`: update `doctor.setup-needed` remediation `cmd = "/aw-setup-repo"`, `detailed_fix` wording, and `resolve_next_actions` priority check `if action.command == "/aw-setup-repo":`.
  3. `agent_workflows/cli.py`: update help text and post-setup hints (`/setup-repo`, `/release-review`, `/assess`, `/advise`, `/verify`, `/verify-execution`, `/plan-review`) to `/aw-<verb>`.
  4. `agent_workflows/partition.py`: update `/plan-review` fix/suggestion output to `/aw-plan-review`.
  5. `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, and `agent_workflows/review_rereview.py`: update `/spec-review` and `/plan-review` recovery/progress guidance strings to `/aw-spec-review` and `/aw-plan-review`.
  - Depends on: none
  - Expected outcome: `aw attention`, `aw doctor`, `aw cli`, `aw partition`, `aw specs set`, and review error outputs all direct operators to `/aw-<verb>` with zero remaining `/aw <verb>` or bare `/setup-repo` / `/plan-review` / `/spec-review` hints in those modules.
  - Execution state: pending

### Task group 3: Atomic repo shim/skill sync and test suite alignment

- [ ] E-04 Synchronize this repository's live `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` from the Order 01 (`77pim-zab17`) generators without running full `aw install .` self-commit side effects or editing `GEMINI.md`:
  1. Remove `.opencode/commands/aw.md`, `.claude/commands/aw.md`, all 26 bare `.opencode/commands/<verb>.md`, all 26 bare `.claude/commands/<verb>.md`, and `.agents/skills/aw/` (`SKILL.md` and `reference/canonical-body.md`).
  2. Write all 26 `.opencode/commands/aw-<verb>.md` and 26 `.claude/commands/aw-<verb>.md` files (plus `README.md` unchanged) from `engine.generate_shim_members(engine.parse_manifest(Path(".aw/system/workflows")), Path(".aw/system/workflows"), target_layout="aw")`.
  3. Write all 64 `.agents/skills/<name>/` packages from `host_adapters.generate_adapter_bundle(...)` (carrying the `/aw-<verb>` trigger descriptions for non-catalog workflows).
  4. Update `.aw/system/managed-sections.json` by removing retired `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/*` entries and recording fresh `sha256` hashes for every generated `aw-<verb>.md` shim and updated skill file while preserving `AGENTS.md` section records (`python3 -m tools.regen_agents_block --check` must pass).
  - Depends on: E-01
  - Expected outcome: This repository's `.opencode/commands/` and `.claude/commands/` each contain `README.md` plus exactly 26 `aw-<verb>.md` shims (zero `aw.md`, zero bare `<verb>.md`), `.agents/skills/` contains 64 workflow skill packages and zero `aw/` directory, every generated shim passes `validate_shim_grammar`, and `.aw/system/managed-sections.json` matches every generated file and `AGENTS.md` section.
  - Execution state: pending

- [ ] E-05 Update affected runtime, classifier, and diagnostic tests and add new coverage for `/aw-plan-review`, `/aw-spec-review`, `/aw-verify-execution`, and `/aw-setup-repo`:
  - `tests/test_review_record_classifier.py`: add positive test cases for `/aw-plan-review` and `/aw-spec-review` alongside existing `/plan-review`, `/spec-review`, and `/aw plan-review` historical cases.
  - `tests/test_ipd_lint.py`: add test coverage verifying `_REVIEW_EVIDENCE_RE` accepts `/aw-plan-review` and diagnostic hints name `/aw-askme` / `/aw-plan-review`.
  - `tests/test_attention.py`: update setup-needed footer assertions to `/aw-setup-repo`.
  - `tests/test_doctor.py`: verify `doctor.setup-needed` remediation returns `/aw-setup-repo` as primary action.
  - `tests/test_validate_action.py`, `tests/test_spec_review_dispatch.py`, `tests/test_companion_runner_integration.py`, `tests/test_question_carrier.py`, `tests/test_question_resume.py`, `tests/test_production_prompt_writing_standard.py`, `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_review_sequence_runner.py`, `tests/test_partition_set_cohesion.py`: update prompt-dispatch assertions and fake-host prompt prefix checks from `/plan-review`, `/spec-review`, `/verify-execution`, and `/askme` to `/aw-plan-review`, `/aw-spec-review`, `/aw-verify-execution`, and `/aw-askme` while keeping historical workflow-history fixtures intact where they test backward compatibility.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All updated and new tests pass under pytest, bare `python3 -m pytest` passes, and `python3 -m mypy agent_workflows` passes with zero errors.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::review_handler_for` populates `attempt["review_handler"]` in durable run state (`"plan-review"` / `"spec-review"`); keep its return value as the bare workflow verb and apply the `/aw-` prefix only when formatting the slash command in `build_review_prompt`.
- `agent_workflows/plan_readiness.py::is_review_history_entry` and `agent_workflows/ipd_lint.py::_REVIEW_EVIDENCE_RE` read historical plans dating back to 2026-07; regex widening must remain strictly additive so historical `/plan-review`, `/spec-review`, `/plan-review-long`, and `/aw plan-review` records continue classifying identically.
- `tests/test_agents_section_records.py` enforces exact sync between `AGENTS.md` and `.aw/system/managed-sections.json`, and `tools/regen_agents_block.py` avoids `aw install .` side effects on `GEMINI.md`; update `.aw/system/managed-sections.json` programmatically through `agent_workflows/manifest.py` rather than running `aw install .`.
- Cite code by symbol (`module.function`) rather than bare line numbers (`IPD-C801`). Test observable behavior only (`P16`).

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `runner_shared.py::build_review_prompt` and `build_validate_prompt` emit `/plan-review`, `/spec-review`, and `/verify-execution`, which would fail on OpenCode once `.opencode/commands/` switches to `aw-<verb>.md`. | `agent_workflows/runner_shared.py::build_review_prompt`, `agent_workflows/runner_shared.py::build_validate_prompt` |
| F-02 | `plan_readiness.py::_WORKFLOW_LABEL_RE`, `_WORKFLOW_NAME_CLAUSE_RE`, and `ipd_lint.py::_REVIEW_EVIDENCE_RE` match `/plan-review`, `/spec-review`, and `/aw plan-review` but do not match `/aw-plan-review` or `/aw-spec-review`. | `agent_workflows/plan_readiness.py::_WORKFLOW_LABEL_RE`, `agent_workflows/ipd_lint.py::_REVIEW_EVIDENCE_RE` |
| F-03 | `attention.py`, `doctor.py`, `cli.py`, `partition.py`, `specs.py`, `review_findings.py`, and `review_rereview.py` emit bare `/setup-repo`, `/aw setup-repo`, `/plan-review`, `/spec-review`, and `/verify-execution` guidance strings. | `agent_workflows/attention.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `agent_workflows/partition.py` |
| F-04 | Switching `.opencode/commands/` and `runner_shared.py` in separate plans would create a broken window on `main` for live `aw oc review` and `aw oc validate` runs; landing them together eliminates that gap. | `agent_workflows/runners/oc.py`, `.opencode/commands/` |

## Proposed changes (ordered, validatable)

1. Update `runner_shared.py`, `runners/oc.py`, and `runners/agy.py` prompt builders and help/error strings.
2. Widen `plan_readiness.py` and `ipd_lint.py` regexes additively and update diagnostic hints.
3. Update user-facing slash-command hints in `attention.py`, `doctor.py`, `cli.py`, `partition.py`, `specs.py`, `review_findings.py`, and `review_rereview.py`.
4. Atomically sync `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` from the Order 01 generators.
5. Update all affected tests and add new coverage for `/aw-*` prompts, classifiers, and diagnostics.

### Component relationships and dispatch alignment

```mermaid
erDiagram
    ENGINE_SHIM_GEN ||--o{ REPO_SHIMS : "writes .opencode/commands/aw-*.md and .claude/commands/aw-*.md"
    HOST_ADAPTERS ||--o{ REPO_SKILLS : "writes .agents/skills/<verb>/SKILL.md and drops skills/aw"
    RUNNER_PROMPTS ||--o{ REPO_SHIMS : "dispatches /aw-plan-review, /aw-spec-review, /aw-verify-execution"
    RUNNER_PROMPTS ||--o{ REPO_SKILLS : "triggers skill routing on Antigravity and Codex"
    REVIEW_CLASSIFIERS ||--o{ HISTORY_RECORDS : "accepts legacy /plan-review, /aw plan-review, and new /aw-plan-review"
    CLI_DIAGNOSTICS ||--o{ REPO_SHIMS : "suggests /aw-setup-repo, /aw-plan-review, /aw-spec-review, /aw-askme"
```

```mermaid
flowchart TD
    Item[Queued review or validate item] --> Kind{Action type?}
    Kind -->|review ipd| RevIPD["build_review_prompt emits /aw-plan-review <path>"]
    Kind -->|review spec| RevSpec["build_review_prompt emits /aw-spec-review <path>"]
    Kind -->|validate ipd| ValIPD["build_validate_prompt emits /aw-verify-execution <path>"]
    RevIPD --> Host{Target host?}
    RevSpec --> Host
    ValIPD --> Host
    Host -->|OpenCode| OCShim["Resolves .opencode/commands/aw-<verb>.md"]
    Host -->|Antigravity| AgySkill["Matches .agents/skills/<verb>/SKILL.md trigger"]
```

## Deferred / out of scope (with reason)

- Updating `.aw/system/workflows/index.md`, remaining workflow bodies/READMEs/templates, user docs (`README.md`, `CONTRIBUTING.md`, `docs/`, `CHANGELOG.md`), resyncing shims/skills after `index.md` description edits, and running whole-Set validation: owned by Order 03.
  - Carrier: 33neb-cev11

## Scope check

- Over-scope: none. Every listed module either produces slash-command prompts/hints, classifies review history labels, holds generated repo shims/skills, or tests those behaviors.
- Under-scope: none. Workflow docs and final resync are carried by Order 03 (`33neb-cev11`).

## Required tests / validation

- Targeted test run covering all modified modules:
  ```sh
  python3 -m pytest tests/test_review_record_classifier.py tests/test_ipd_lint.py tests/test_attention.py tests/test_doctor.py tests/test_validate_action.py tests/test_spec_review_dispatch.py tests/test_companion_runner_integration.py tests/test_question_carrier.py tests/test_question_resume.py tests/test_production_prompt_writing_standard.py tests/test_oc_runipd.py tests/test_ipdrunner_runagy_shim.py tests/test_review_sequence_runner.py tests/test_partition_set_cohesion.py tests/test_agents_section_records.py -m ""
  ```
- Routine core suite: `python3 -m pytest`
- Static type gate: `python3 -m mypy agent_workflows`
- `python3 -m tools.regen_agents_block --check`

## Spec / documentation sync

- Synchronizes this repository's generated `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` with the Order 01 generators and Order 02 runner prompt dispatch.
- Full workflow manifest, workflow bodies, `README.md`, `docs/`, and `CHANGELOG.md` updates run in Order 03 (`33neb-cev11`).

## Open questions

No open questions. Maintainer rulings are recorded in `DECISIONS.md` D178 and backlog `50gov-zib19`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted Python command output verifying `runner_shared.review_handler_for` still returns `"plan-review"` and `"spec-review"`, `runner_shared.build_review_prompt` starts with `/aw-plan-review ` for an IPD and `/aw-spec-review ` for a spec, and `runner_shared.build_validate_prompt` starts with `/aw-verify-execution `, plus pasted output of `tests/test_validate_action.py` and `tests/test_spec_review_dispatch.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted Python command output confirming `plan_readiness.is_review_history_entry` returns `True` for `/plan-review`, `/spec-review`, `/aw plan-review`, `/aw-plan-review`, and `/aw-spec-review`, and `ipd_lint._REVIEW_EVIDENCE_RE.search` matches `/aw-plan-review` and `/plan-review`, plus pasted `python3 -m pytest tests/test_review_record_classifier.py tests/test_ipd_lint.py` pass output.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted grep output over `agent_workflows/attention.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `agent_workflows/partition.py`, `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, and `agent_workflows/review_rereview.py` confirming zero `/aw setup-repo` or bare `/setup-repo` / `/plan-review` / `/spec-review` user-facing remediation strings remain, plus pasted `tests/test_attention.py`, `tests/test_doctor.py`, and `tests/test_partition_set_cohesion.py` pass output.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted directory listings/counts of `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` confirming 26 `aw-<verb>.md` + `README.md` in each command dir, zero `aw.md` and zero bare `<verb>.md`, 64 packages in `.agents/skills/` with `.agents/skills/aw` absent, pasted Python validation checking `engine.validate_shim_grammar` on all 52 committed shims, and pasted `python3 -m tools.regen_agents_block --check` exit-0 output.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted pytest output with `-m ""` confirming passing checks across each updated unit (`tests/test_review_record_classifier.py`, `tests/test_ipd_lint.py`, `tests/test_attention.py`, `tests/test_doctor.py`, `tests/test_validate_action.py`, `tests/test_spec_review_dispatch.py`, `tests/test_companion_runner_integration.py`, `tests/test_question_carrier.py`, `tests/test_question_resume.py`, `tests/test_production_prompt_writing_standard.py`, `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_review_sequence_runner.py`, `tests/test_partition_set_cohesion.py`, and `tests/test_agents_section_records.py`), pasted bare `python3 -m pytest` pass summary, and pasted `python3 -m mypy agent_workflows` exit-0 output.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Runner prompt dispatch (`runner_shared.py::build_review_prompt`, `build_validate_prompt`), review-history classifiers (`plan_readiness.py`, `ipd_lint.py`), and this repository's committed `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` must land atomically so `main` never enters a state where live runners dispatch a slash command missing from `.opencode/commands/`, and the corresponding runner/CLI tests must update in the same commit to keep the merge gate green.

Execution contract:
1. All open questions are resolved (`DECISIONS.md` D178).
2. Scope fence: restrict edits to the declared `scope_paths`; do not expand scope casually. If the work genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize.
3. Honesty rule: paste actual runner command outputs in `V-01`..`V-05`; never claim un-run checks passed.
4. Commit only this plan's changed files through `aw commit 99yeq-guw46 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: run `aw ipd finalize 99yeq-guw46 --actor <agent/model> --message "<summary>" --apply`.

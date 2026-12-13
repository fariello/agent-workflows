---
id: 99yeq-guw46
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/99yeq-guw46.jsonl; use `aw show 99yeq-guw46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update runner dispatch, classifiers, CLI hints, and repo shims and skills to /aw-<verb>

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update all runtime slash-command producers, lane-containment prompt-purity allowlists, review-history classifiers, and CLI/doctor/attention/partition/status/check remediation messages to the `/aw-<verb>` syntax decided in `DECISIONS.md` D178 (backlog `50gov-zib19`), and synchronize this repository's live `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` atomically in the same plan.
Pairing runner prompt updates with this repository's live shim/skill regeneration eliminates any transient window on `main` where `aw oc review`, `aw agy review`, `aw oc validate`, or `aw agy validate` dispatches a slash command absent from `.opencode/commands/`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner prompts, lane containment, and review-record classifiers

- [x] E-01 Update runner prompt builders, lane-containment slash-command allowlist, and runner help/remediation strings in `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py`:
  1. In `agent_workflows/runner_shared.py::build_review_prompt`, keep `review_handler_for(item)` returning `"plan-review"` or `"spec-review"` (preserving run-state `review_handler` schema and analytics), and emit `command = f"/{engine.shim_command_name(handler)} {rel_path}"` (producing `/aw-plan-review <path>` and `/aw-spec-review <path>`).
  2. In `agent_workflows/runner_shared.py::build_validate_prompt`, emit `command = f"/{engine.shim_command_name('verify-execution')} {rel_path}"` (producing `/aw-verify-execution <path>`).
  3. In `agent_workflows/lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS`, widen the leading slash-command exemption additively to include `"/aw-plan-review"`, `"/aw-spec-review"`, and `"/aw-verify-execution"` alongside legacy `"/plan-review"`, `"/spec-review"`, and `"/verify-execution"` so `absolute_paths_outside_lane` never flags isolated review or validate prompt commands as out-of-lane absolute paths.
  4. Update operator-facing remediation, preflight, and answer-classification messages in `agent_workflows/runner_shared.py` (`build_answer_notice` examples `"/aw-askme that again"` / `"use /aw-askme"`, `IPD-M113` preflight hints naming `/aw-plan-review`, `plan_audit_target` refusal naming `/aw-plan-review`, `remedy = f"/aw-spec-review {rel_target}"`, and `nogo` answer prompt instruction naming `/aw-plan-review`).
  5. Update CLI help text and module docstrings in `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` from `/plan-review` and `/verify-execution` to `/aw-plan-review` and `/aw-verify-execution`.
  - Depends on: none
  - Expected outcome: `build_review_prompt` emits `/aw-plan-review <path>` for IPDs and `/aw-spec-review <path>` for specs, `build_validate_prompt` emits `/aw-verify-execution <path>`, `lane_containment.absolute_paths_outside_lane` returns `[]` for isolated review and validate prompts, `review_handler_for` still returns `"plan-review"` / `"spec-review"`, and runner help/error messages reference `/aw-<verb>`.
  - Execution state: performed

- [x] E-02 Widen review-history classifiers and update lint/readiness remediation messages in `agent_workflows/plan_readiness.py` and `agent_workflows/ipd_lint.py` while preserving backward compatibility for all historical records:
  1. In `agent_workflows/plan_readiness.py`, widen `_WORKFLOW_LABEL_RE` to `re.compile(r"/(?:aw[\s-]+)?(?:plan|spec)-review", re.IGNORECASE)` and `_WORKFLOW_NAME_CLAUSE_RE` to `re.compile(r"(?:/aw[\s-]+|/)?(?:plan|spec)-review", re.IGNORECASE)`, update `approval_refusals` (`"(re-run /aw-plan-review) rather than forcing the approval."`), and update docstrings/comments to list `/aw-plan-review` and `/aw-spec-review` alongside legacy forms.
  2. In `agent_workflows/ipd_lint.py`, widen `_REVIEW_EVIDENCE_RE` to accept `/?(?:aw-)?plan-review(?:-long)?\b` alongside `APPROVE`, `NO-GO`, and `REJECT`, and update `check_open_questions_list` and `check_readiness_attestation` diagnostic hints from `/askme` and `/plan-review` to `/aw-askme` and `/aw-plan-review`.
  - Depends on: none
  - Expected outcome: Both classifiers accept historical `/plan-review`, `/spec-review`, `/plan-review-long`, and `/aw plan-review` entries AND new `/aw-plan-review` and `/aw-spec-review` entries, with zero regressions on existing tracked history records, and readiness/lint refusal hints reference `/aw-plan-review` and `/aw-askme`.
  - Execution state: performed

### Task group 2: CLI, doctor, attention, partition, status, check, and session hints

- [x] E-03 Update user-facing slash-command hints across `agent_workflows/attention.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/partition.py`, `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, `agent_workflows/review_rereview.py`, `agent_workflows/status_set.py`, `agent_workflows/check_engine.py`, `agent_workflows/attended_session.py`, and `agent_workflows/leak_sanitizer.py`:
  1. `agent_workflows/attention.py`: change `TODO: Run \`/aw setup-repo\`` to `TODO: Run \`/aw-setup-repo\` (or ask your agent to "run setup-repo") to set up this repo.`.
  2. `agent_workflows/doctor.py`: update `doctor.setup-needed` remediation `cmd = "/aw-setup-repo"`, `detailed_fix` wording, and `resolve_next_actions` priority check (`if action.command == "/aw-setup-repo": primary_cmd = "/aw-setup-repo"`).
  3. `agent_workflows/cli.py` and `agent_workflows/run_dispatch.py`: update CLI help text and post-setup hints (`/setup-repo`, `/release-review`, `/assess`, `/advise`, `/verify`, `/verify-execution`, `/plan-review`) to `/aw-<verb>`.
  4. `agent_workflows/partition.py`: update `/plan-review` fix/suggestion output to `/aw-plan-review`.
  5. `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, `agent_workflows/review_rereview.py`, `agent_workflows/status_set.py`, and `agent_workflows/check_engine.py`: update user-facing `/spec-review` and `/plan-review` refusal, recovery, `NextAction`, and diagnostic guidance strings to `/aw-spec-review` and `/aw-plan-review`.
  6. `agent_workflows/attended_session.py` and `agent_workflows/leak_sanitizer.py`: update attended-session prompt guidance from `(use /askme)` to `(use /aw-askme)` and advisory candidate guidance from `/assess local-leaks` to `/aw-assess local-leaks`.
  - Depends on: none
  - Expected outcome: `aw attention`, `aw doctor`, `aw` CLI help/setup output, `aw validate --help`, `aw partition`, `aw specs set`, `aw set`, `aw check`, attended-session prompts, leak-sanitizer output, and review error outputs all direct operators to `/aw-<verb>` with zero remaining `/aw <verb>` or bare `/setup-repo` / `/plan-review` / `/spec-review` / `/verify-execution` / `/askme` / `/assess local-leaks` live hints in those modules.
  - Execution state: performed

### Task group 3: Atomic repo shim/skill sync and test suite alignment

- [x] E-04 Synchronize this repository's live `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` from the Order 01 (`77pim-zab17`) generators without running full `aw install .` self-commit side effects or editing `GEMINI.md`:
  1. Remove `.opencode/commands/aw.md`, `.claude/commands/aw.md`, every legacy bare `.opencode/commands/<verb>.md` and `.claude/commands/<verb>.md` shim, and `.agents/skills/aw/` (`SKILL.md` and `reference/canonical-body.md`).
  2. Derive the full expected shim map from `engine.generate_shim_members(engine.parse_manifest(Path(".aw/system/workflows")), Path(".aw/system/workflows"), target_layout="aw")` (currently 26 `aw-<verb>.md` shims plus `README.md` per host dir) and write every generated `.opencode/commands/` and `.claude/commands/` file.
  3. Derive the full expected skill package map from `host_adapters.generate_adapter_bundle(...)` (currently 64 workflow skill packages, with zero `aw/` router package) and write every generated `.agents/skills/<name>/` file carrying the updated `/aw-<verb>` trigger descriptions for non-catalog workflows.
  4. Update `.aw/system/managed-sections.json` through `agent_workflows/manifest.py`: remove retired `aw.md`, bare `<verb>.md`, and any `.agents/skills/aw/*` entries, record fresh `sha256` hashes for every generated `aw-<verb>.md` shim and `README.md` using `engine._manifest_kind_and_host` (`kind="shim"`, `host="opencode"|"claude"`, `logical_id="<stem>"`), and preserve all `AGENTS.md` and `.gitignore` section records (`python3 -m tools.regen_agents_block --check` must pass).
  - Depends on: E-01
  - Expected outcome: This repository's `.opencode/commands/` and `.claude/commands/` match `engine.generate_shim_members(...)` byte-for-byte (zero `aw.md`, zero bare `<verb>.md`), `.agents/skills/` matches `host_adapters.generate_adapter_bundle(...)` with `.agents/skills/aw` absent, every generated shim passes `engine.validate_shim_grammar`, and `.aw/system/managed-sections.json` matches every generated shim and `AGENTS.md` section.
  - Execution state: performed

- [x] E-05 Update affected runtime, containment, classifier, and diagnostic tests and add new coverage for `/aw-plan-review`, `/aw-spec-review`, `/aw-verify-execution`, `/aw-setup-repo`, and `/aw-askme`:
  - `tests/test_review_record_classifier.py`: add positive test cases for `/aw-plan-review` and `/aw-spec-review` alongside existing `/plan-review`, `/spec-review`, and `/aw plan-review` historical cases.
  - `tests/test_ipd_lint.py`: add test coverage verifying `_REVIEW_EVIDENCE_RE` accepts `/aw-plan-review` and diagnostic hints name `/aw-askme` / `/aw-plan-review`.
  - `tests/test_lane_prompt_purity.py`: add test coverage verifying `lane_containment.absolute_paths_outside_lane` returns `[]` for isolated `/aw-plan-review`, `/aw-spec-review`, and `/aw-verify-execution` prompts while still catching injected out-of-lane absolute paths.
  - `tests/test_attention.py`: update setup-needed footer assertions to `/aw-setup-repo`.
  - `tests/test_doctor.py`: verify `doctor.setup-needed` remediation returns `/aw-setup-repo` as primary action (`primary_cmd == "/aw-setup-repo"`).
  - `tests/test_spec_review_attestation.py`: update live committed shim checks (`test_generated_shims_match_what_the_manifest_generates`) from `spec-review.md` / `spec.md` to `aw-spec-review.md` / `aw-spec.md`, and update the `specs.py` recovery needle in `CASES` from `"/spec-review"` to `"/aw-spec-review"` (leave the `.aw/system/workflows/spec-review/README.md` assertion intact for Order 03 `33neb-cev11`).
  - `tests/test_agy_runipd_cli.py`, `tests/test_cli_verbs.py`, `tests/test_attended_session.py`, `tests/test_freeze_time_refusal.py`, `tests/test_question_parking.py`, `tests/test_validate_action.py`, `tests/test_spec_review_dispatch.py`, `tests/test_companion_runner_integration.py`, `tests/test_question_carrier.py`, `tests/test_question_resume.py`, `tests/test_production_prompt_writing_standard.py`, `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_review_sequence_runner.py`, and `tests/test_partition_set_cohesion.py`: update prompt-dispatch assertions, CLI help assertions, attended-session prompt assertions, preflight recovery assertions, and fake-host prompt prefix checks from `/plan-review`, `/spec-review`, `/verify-execution`, and `/askme` to `/aw-plan-review`, `/aw-spec-review`, `/aw-verify-execution`, and `/aw-askme` while keeping historical workflow-history fixtures intact where they test backward compatibility.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All 21 updated test modules plus `tests/test_agents_section_records.py` pass under pytest (`-m ""`), bare `python3 -m pytest` passes, and `python3 -m mypy agent_workflows` passes with zero errors.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::review_handler_for` populates `attempt["review_handler"]` in durable run state (`"plan-review"` / `"spec-review"`); keep its return value as the bare workflow verb and apply `engine.shim_command_name(handler)` only when formatting the slash command in `build_review_prompt`.
- `agent_workflows/lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS` exempts leading prompt slash commands from `_ABS_PATH_RE` so isolated review and validate turns pass `absolute_paths_outside_lane` (`R1.1`); widening it additively preserves compatibility for legacy callers while accepting `/aw-plan-review`, `/aw-spec-review`, and `/aw-verify-execution`.
- `agent_workflows/plan_readiness.py::is_review_history_entry` and `agent_workflows/ipd_lint.py::_REVIEW_EVIDENCE_RE` read historical plans dating back to 2026-07; regex widening must remain strictly additive so historical `/plan-review`, `/spec-review`, `/plan-review-long`, and `/aw plan-review` records continue classifying identically.
- `tests/test_agents_section_records.py` enforces exact sync between `AGENTS.md` and `.aw/system/managed-sections.json`, and `tools/regen_agents_block.py` avoids `aw install .` side effects on `GEMINI.md`; update `.aw/system/managed-sections.json` programmatically through `agent_workflows/manifest.py` using `engine._manifest_kind_and_host` rather than running `aw install .`.
- Cite code by symbol (`module.function`) rather than bare line numbers (`IPD-C801`). Test observable behavior only (`P16`).

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `runner_shared.py::build_review_prompt` and `build_validate_prompt` emit `/plan-review`, `/spec-review`, and `/verify-execution`, which would fail on OpenCode once `.opencode/commands/` switches to `aw-<verb>.md`. | `agent_workflows/runner_shared.py::build_review_prompt`, `agent_workflows/runner_shared.py::build_validate_prompt` |
| F-02 | `lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS` exempts only `/plan-review` and `/spec-review`; switching runner prompts to `/aw-plan-review`, `/aw-spec-review`, and `/aw-verify-execution` without widening it causes `absolute_paths_outside_lane` to flag those tokens as out-of-lane absolute paths. | `agent_workflows/lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS`, `agent_workflows/lane_containment.py::absolute_paths_outside_lane` |
| F-03 | `plan_readiness.py::_WORKFLOW_LABEL_RE`, `_WORKFLOW_NAME_CLAUSE_RE`, and `ipd_lint.py::_REVIEW_EVIDENCE_RE` match `/plan-review`, `/spec-review`, and `/aw plan-review` but do not match `/aw-plan-review` or `/aw-spec-review`; `plan_readiness.py::approval_refusals` also still names `/plan-review`. | `agent_workflows/plan_readiness.py::_WORKFLOW_LABEL_RE`, `agent_workflows/plan_readiness.py::approval_refusals`, `agent_workflows/ipd_lint.py::_REVIEW_EVIDENCE_RE` |
| F-04 | `attention.py`, `doctor.py` (including `resolve_next_actions` `primary_cmd`), `cli.py`, `run_dispatch.py`, `partition.py`, `specs.py`, `review_findings.py`, `review_rereview.py`, `status_set.py`, `check_engine.py`, `attended_session.py`, and `leak_sanitizer.py` emit bare `/setup-repo`, `/aw setup-repo`, `/plan-review`, `/spec-review`, `/verify-execution`, `/askme`, and `/assess local-leaks` guidance strings. | `agent_workflows/attention.py`, `agent_workflows/doctor.py::resolve_next_actions`, `agent_workflows/cli.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/status_set.py`, `agent_workflows/check_engine.py`, `agent_workflows/attended_session.py`, `agent_workflows/leak_sanitizer.py` |
| F-05 | Switching `.opencode/commands/` and `runner_shared.py` in separate plans would create a broken window on `main` for live `aw oc review` and `aw oc validate` runs; landing them together eliminates that gap. | `agent_workflows/runners/oc.py`, `.opencode/commands/` |

## Proposed changes (ordered, validatable)

1. Update `runner_shared.py`, `lane_containment.py`, `runners/oc.py`, and `runners/agy.py` prompt builders, slash-command allowlist, and help/error strings.
2. Widen `plan_readiness.py` and `ipd_lint.py` regexes additively and update readiness/lint refusal hints.
3. Update user-facing slash-command hints in `attention.py`, `doctor.py`, `cli.py`, `run_dispatch.py`, `partition.py`, `specs.py`, `review_findings.py`, `review_rereview.py`, `status_set.py`, `check_engine.py`, `attended_session.py`, and `leak_sanitizer.py`.
4. Atomically sync `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` from the Order 01 generators.
5. Update all 21 affected test modules and add new coverage for `/aw-*` prompts, lane containment, classifiers, and diagnostics.

### Component relationships and dispatch alignment

```mermaid
erDiagram
    ENGINE_SHIM_GEN ||--o{ REPO_SHIMS : "writes .opencode/commands/aw-*.md and .claude/commands/aw-*.md"
    HOST_ADAPTERS ||--o{ REPO_SKILLS : "writes .agents/skills/<verb>/SKILL.md and drops skills/aw"
    RUNNER_PROMPTS ||--o{ REPO_SHIMS : "dispatches /aw-plan-review, /aw-spec-review, /aw-verify-execution"
    RUNNER_PROMPTS ||--o{ LANE_CONTAINMENT : "exempts leading /aw-* slash commands in absolute_paths_outside_lane"
    RUNNER_PROMPTS ||--o{ REPO_SKILLS : "triggers skill routing on Antigravity and Codex"
    REVIEW_CLASSIFIERS ||--o{ HISTORY_RECORDS : "accepts legacy /plan-review, /aw plan-review, and new /aw-plan-review"
    CLI_DIAGNOSTICS ||--o{ REPO_SHIMS : "suggests /aw-setup-repo, /aw-plan-review, /aw-spec-review, /aw-verify-execution, /aw-askme"
```

```mermaid
flowchart TD
    Item[Queued review or validate item] --> Kind{Action type?}
    Kind -->|review ipd| RevIPD["build_review_prompt emits /aw-plan-review <path>"]
    Kind -->|review spec| RevSpec["build_review_prompt emits /aw-spec-review <path>"]
    Kind -->|validate ipd| ValIPD["build_validate_prompt emits /aw-verify-execution <path>"]
    RevIPD --> Purity["lane_containment allows leading /aw-* command token"]
    RevSpec --> Purity
    ValIPD --> Purity
    Purity --> Host{Target host?}
    Host -->|OpenCode| OCShim["Resolves .opencode/commands/aw-<verb>.md"]
    Host -->|Antigravity| AgySkill["Matches .agents/skills/<verb>/SKILL.md trigger"]
```

## Deferred / out of scope (with reason)

- Updating `.aw/system/workflows/index.md`, remaining workflow bodies/READMEs/templates (including the `.aw/system/workflows/spec-review/README.md` invocation assertion in `tests/test_spec_review_attestation.py`), user docs (`README.md`, `CONTRIBUTING.md`, `docs/`, `CHANGELOG.md`), resyncing shims/skills after `index.md` description edits, and running whole-Set validation: owned by Order 03.
  - Carrier: 33neb-cev11

## Scope check

- Over-scope: none. Every listed module either produces slash-command prompts/hints, validates prompt purity, classifies review history labels, holds generated repo shims/skills, or tests those behaviors.
- Under-scope: none. All runtime prompt/hint producers, `lane_containment.py`, live shims/skills, and all 21 affected test modules are declared in `scope_paths`; workflow docs and final resync are carried by Order 03 (`33neb-cev11`).

## Required tests / validation

- Targeted test run covering all 21 modified test modules plus the live `AGENTS.md` manifest guard:
  ```sh
  python3 -m pytest tests/test_review_record_classifier.py tests/test_ipd_lint.py tests/test_lane_prompt_purity.py tests/test_attention.py tests/test_doctor.py tests/test_spec_review_attestation.py tests/test_agy_runipd_cli.py tests/test_cli_verbs.py tests/test_attended_session.py tests/test_freeze_time_refusal.py tests/test_question_parking.py tests/test_validate_action.py tests/test_spec_review_dispatch.py tests/test_companion_runner_integration.py tests/test_question_carrier.py tests/test_question_resume.py tests/test_production_prompt_writing_standard.py tests/test_oc_runipd.py tests/test_ipdrunner_runagy_shim.py tests/test_review_sequence_runner.py tests/test_partition_set_cohesion.py tests/test_agents_section_records.py -m ""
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

- [x] V-01 validates E-01
  - Required evidence: Pasted Python command output verifying `runner_shared.review_handler_for` still returns `"plan-review"` and `"spec-review"`, `runner_shared.build_review_prompt` starts with `/aw-plan-review ` for an IPD and `/aw-spec-review ` for a spec, `runner_shared.build_validate_prompt` starts with `/aw-verify-execution `, and `lane_containment.absolute_paths_outside_lane` returns `[]` for isolated review and validate prompts, plus pasted output of `tests/test_validate_action.py`, `tests/test_spec_review_dispatch.py`, and `tests/test_lane_prompt_purity.py`.
  - Observed evidence:
    ```text
$ python3 - (runner_shared.build_review_prompt / build_validate_prompt over tests/test_lane_prompt_purity._build_fixture, isolated lane)
ipd/review: handler='plan-review' first_line='/aw-plan-review .aw/records/plans/pending/20261207-demo-01-abc123-sample.ipd.md' outside_lane=[]
spec/review: handler='spec-review' first_line='/aw-spec-review .aw/records/plans/pending/20261207-demo-01-abc123-sample.ipd.md' outside_lane=[]
ipd/validate: handler='-' first_line='/aw-verify-execution .aw/records/plans/pending/20261207-demo-01-abc123-sample.ipd.md' outside_lane=[]
$ python3 -m pytest tests/test_validate_action.py tests/test_spec_review_dispatch.py tests/test_lane_prompt_purity.py -m "" -p no:cacheprovider
38 passed in 3.79s
```
    Removing the `/aw-*` tokens from `_REVIEW_SLASH_COMMAND_TOKENS` in a scratch interpreter made `absolute_paths_outside_lane("/aw-verify-execution a.md\n", lane)` return `['/aw-verify-execution']`, so the widening is load-bearing.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted Python command output confirming `plan_readiness.is_review_history_entry` returns `True` for `/plan-review`, `/spec-review`, `/aw plan-review`, `/aw-plan-review`, and `/aw-spec-review`, `plan_readiness.approval_refusals` names `/aw-plan-review`, and `ipd_lint._REVIEW_EVIDENCE_RE.search` matches `/aw-plan-review` and `/plan-review`, plus pasted `python3 -m pytest tests/test_review_record_classifier.py tests/test_ipd_lint.py` pass output.
  - Observed evidence:
    ```text
is_review_history_entry True '- 2026-09-10 /plan-review (a/m): x'
is_review_history_entry True '- 2026-09-10 reviewed (oc): /spec-review x'
is_review_history_entry True '- 2026-09-10 /aw plan-review (a/m): x'
is_review_history_entry True '- 2026-12-12 /aw-plan-review (a/m): x'
is_review_history_entry True '- 2026-12-12 reviewed (oc): /aw-spec-review x'
approval_refusals: ["review recorded `- Readiness: no-go`, which does not clear this plan for execution. This refusal has NO override: get the review's readiness changed (re-run /aw-plan-review) rather than forcing the approval."]
_REVIEW_EVIDENCE_RE '/aw-plan-review round 1' True
_REVIEW_EVIDENCE_RE '/plan-review round 1' True
_REVIEW_EVIDENCE_RE '/plan-review-long' True
$ python3 -m pytest tests/test_review_record_classifier.py tests/test_ipd_lint.py -m "" -p no:cacheprovider
110 passed in 15.34s
```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted grep output over `agent_workflows/attention.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/partition.py`, `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, `agent_workflows/review_rereview.py`, `agent_workflows/status_set.py`, `agent_workflows/check_engine.py`, `agent_workflows/attended_session.py`, and `agent_workflows/leak_sanitizer.py` confirming zero `/aw setup-repo` or bare `/setup-repo` / `/plan-review` / `/spec-review` / `/verify-execution` / `/askme` / `/assess local-leaks` user-facing remediation strings remain, plus pasted `tests/test_attention.py`, `tests/test_doctor.py`, `tests/test_cli_verbs.py`, `tests/test_attended_session.py`, and `tests/test_partition_set_cohesion.py` pass output.
  - Observed evidence:
    ```text
$ grep -nE "(^|[^a-zA-Z0-9_./-])/(aw )?(setup-repo|plan-review|spec-review|verify-execution|askme)\b|/assess local-leaks" agent_workflows/attention.py agent_workflows/doctor.py agent_workflows/cli.py agent_workflows/run_dispatch.py agent_workflows/partition.py agent_workflows/specs.py agent_workflows/review_findings.py agent_workflows/review_rereview.py agent_workflows/status_set.py agent_workflows/check_engine.py agent_workflows/attended_session.py agent_workflows/leak_sanitizer.py
agent_workflows/review_findings.py:34:ROUNDS. Plans are demonstrably re-reviewed (the corpus carries far more ``/plan-review`` history
agent_workflows/status_set.py:1720:    # `reviewed` with a parenthesized actor and the message `/plan-review: REJECT - NEEDS REPLAN`,
$ python3 -m pytest tests/test_attention.py tests/test_doctor.py tests/test_cli_verbs.py tests/test_attended_session.py tests/test_partition_set_cohesion.py -m "" -p no:cacheprovider
220 passed in 8.65s
```
    The two remaining grep hits are not remediation strings: one is a docstring describing the historical record corpus, the other a code comment quoting a past history-message shape the classifier must still parse. Zero `/aw setup-repo` and zero bare live hints remain.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted Python verification output comparing live `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` against fresh `engine.generate_shim_members(engine.parse_manifest(Path(".aw/system/workflows")), Path(".aw/system/workflows"), target_layout="aw")` and `host_adapters.generate_adapter_bundle(...)` outputs (confirming exact file-set and byte equality, zero `aw.md`, zero bare `<verb>.md`, `.agents/skills/aw` absent, and `engine.validate_shim_grammar` passing on every committed shim), plus pasted `python3 -m tools.regen_agents_block --check` exit-0 output.
  - Observed evidence:
    ```text
$ python3 - (compare live dirs against engine.generate_shim_members(..., target_layout="aw") and engine._build_skill_members(...), which wraps host_adapters.generate_adapter_bundle)
.opencode/commands live 27 generated 27 set_equal True bytes_equal True
  aw.md present: False  bare <verb>.md: []
  validate_shim_grammar failures: []
.claude/commands live 27 generated 27 set_equal True bytes_equal True
  aw.md present: False  bare <verb>.md: []
  validate_shim_grammar failures: []
.agents/skills live 128 generated 128 set_equal True bytes_equal True
  skill packages: 64  .agents/skills/aw exists: False
managed-sections shim entries == generated: True  hashes match: True
$ python3 -m tools.regen_agents_block --check; echo "rc=$?"
Up to date: AGENTS.md managed block and section records.
rc=0
```
    All 57 removed files were tracked (`git status` showed them as `D`); no untracked or user-authored skill or command was removed.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted pytest output with `-m ""` confirming passing checks across all 21 updated test modules (`tests/test_review_record_classifier.py`, `tests/test_ipd_lint.py`, `tests/test_lane_prompt_purity.py`, `tests/test_attention.py`, `tests/test_doctor.py`, `tests/test_spec_review_attestation.py`, `tests/test_agy_runipd_cli.py`, `tests/test_cli_verbs.py`, `tests/test_attended_session.py`, `tests/test_freeze_time_refusal.py`, `tests/test_question_parking.py`, `tests/test_validate_action.py`, `tests/test_spec_review_dispatch.py`, `tests/test_companion_runner_integration.py`, `tests/test_question_carrier.py`, `tests/test_question_resume.py`, `tests/test_production_prompt_writing_standard.py`, `tests/test_oc_runipd.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_review_sequence_runner.py`, and `tests/test_partition_set_cohesion.py`) plus `tests/test_agents_section_records.py`, pasted bare `python3 -m pytest` pass summary, and pasted `python3 -m mypy agent_workflows` exit-0 output.
  - Observed evidence:
    ```text
$ python3 -m pytest <the 21 modules listed above> tests/test_agents_section_records.py -m "" -p no:cacheprovider
817 passed in 61.33s (0:01:01)
$ aw suite   (bare core tier)
4872 passed, 1 skipped, 11 warnings in 118.65s (0:01:58)
$ python3 -m mypy agent_workflows; echo rc
Success: no issues found in 243 source files
rc=0
```
    Thorough tier for information (`python3 -m pytest tests/ -m ""`): `2 failed, 15102 passed, 8 skipped, 1 xpassed`. Both failures are in `tests/test_ipd_scope_cli.py` (`invalid choice: 'reviews'`), and they reproduce identically on an unmodified `git archive HEAD` export of `ab3f83ecb`, so they predate this plan. Filed as backlog `82tad-xar27` (bug, gates next release).
  - Result: pass


## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Runner prompt dispatch (`runner_shared.py::build_review_prompt`, `build_validate_prompt`), lane-containment prompt purity (`lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS`), review-history classifiers (`plan_readiness.py`, `ipd_lint.py`), live CLI/diagnostic hints, and this repository's committed `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` must land atomically so `main` never enters a state where live runners dispatch a slash command missing from `.opencode/commands/` or blocked by prompt containment, and the corresponding tests must update in the same commit to keep the merge gate green.

Execution contract:
1. All open questions are resolved (`DECISIONS.md` D178).
2. Scope fence: restrict edits to the declared `scope_paths`; do not expand scope casually. If the work genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize.
3. Honesty rule: paste actual runner command outputs in `V-01`..`V-05`; never claim un-run checks passed.
4. Commit only this plan's changed files through `aw commit 99yeq-guw46 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), leave lifecycle finalization to the runner after filling `E-*`/`V-*` and committing code and plan edits; when running standalone outside a runner, run `aw ipd finalize 99yeq-guw46 --actor <agent/model> --message "<summary>" --apply`.

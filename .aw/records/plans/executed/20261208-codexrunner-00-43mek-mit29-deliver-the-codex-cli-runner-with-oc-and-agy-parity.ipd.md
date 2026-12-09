---
id: 43mek-mit29
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/43mek-mit29.jsonl; use `aw show 43mek-mit29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deliver the Codex CLI runner with oc and agy parity

## Goal

Coordinate the `codexrunner` implementation plan set to add an OpenAI Codex command-line interface (CLI) runner (`aw codex` and `agent_workflows/runners/codex.py`). Deliver functional, safety, workflow, observability, and documentation parity with the existing OpenCode (`oc`) and Antigravity (`agy`) runners through the eight child plans below.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 CONFIRM 74pig-kuh18 REACHED executed
  - Depends on: none
  - Expected outcome: Child `74pig-kuh18` updates the `codex` host contract in `.aw/system/workflows/conformance/tools/host_matrix.json` and `agent_workflows/host_capability_registry.py::load_host_matrix`, adds offline version parsing and qualification (`parse_codex_version` and `qualify_codex_cli`), implements fresh and resume argument-vector (`argv`) construction (`build_codex_exec_argv`) and fail-closed JSON Lines (JSONL) stream classification (`CodexStreamClassification` and `classify_codex_jsonl_stream`), and delivers the offline fake Codex CLI fixture (`tests/fake_codex_cli.py`) with behavioral tests (`tests/test_codex_capability_probes.py`).
  - Execution state: pending
- [ ] E-02 CONFIRM 17tux-bos32 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `17tux-bos32` implements `agent_workflows/runners/codex.py` on `agent_workflows/runner_shared.py::HostQueueBinding`, wires Codex capability probes into `agent_workflows/host_sandbox_profile.py`, and verifies isolated multi-lane queue execution, ad-hoc prompts, 64 KiB prompt bounding, and fail-closed containment in `tests/test_codex_runipd.py` and `tests/test_host_sandbox_profile.py`.
  - Execution state: pending
- [ ] E-03 CONFIRM 14yif-qoj11 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `14yif-qoj11` registers `codex` in `agent_workflows/runner_profiles.py` (`RUNNER_REGISTRY`, `validate_model` `FLAT_MODEL_RE` eligibility, and `HOST_BINARIES`), adds Codex model discovery to `agent_workflows/runner_profile_wizard.py`, wires lazy dispatch in `agent_workflows/run_dispatch.py`, and updates `tests/test_codex_profiles_dispatch.py`, `tests/test_runner_profiles.py`, and `tests/test_runner_profiles_verbs.py`.
  - Execution state: pending
- [ ] E-04 CONFIRM 42kuw-rib95 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `42kuw-rib95` registers the `aw codex` (alias `openai-codex`) CLI namespace in `agent_workflows/cli.py`, declares all ten Codex commands in `agent_workflows/command_surface.py`, adds lazy parser-driven shell completion in `agent_workflows/completion.py`, and updates the CLI conformance, boundary, and completion guard tests.
  - Execution state: pending
- [ ] E-05 CONFIRM 27viy-qeb81 REACHED executed
  - Depends on: E-04
  - Expected outcome: Child `27viy-qeb81` integrates `codex` into `agent_workflows/prompt_run.py`, `agent_workflows/research_run.py`, `agent_workflows/attended_session.py`, `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, `agent_workflows/status_set.py`, and `agent_workflows/cli.py` (`aw work begin --host` and `aw partition --run`), and verifies them in `tests/test_codex_workflows_parity.py`.
  - Execution state: pending
- [ ] E-06 CONFIRM 83rev-fig13 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `83rev-fig13` integrates `codex` into `agent_workflows/render_stream.py`, `agent_workflows/verifier_corroboration.py`, and `agent_workflows/aw_profile.py`, adds `tests/test_codex_corroboration_profile.py`, updates `tests/test_aw_profile.py`, and extends `tests/test_runner_parity_capabilities.py` and `tests/test_action_table_runner_parity.py` to cover Codex alongside OpenCode and Antigravity.
  - Execution state: pending
- [ ] E-07 CONFIRM 44zay-yeh26 REACHED executed
  - Depends on: E-02, E-06
  - Expected outcome: Child `44zay-yeh26` promotes `CODEX_HOST_LABELS` into `agent_workflows/runner_shared.py` (with Codex state-profile handling in `initialize_run_core` and re-import in `agent_workflows/runners/codex.py`), registers `codex_runipd` across `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, and `agent_workflows/run_dashboard.py`, adds `tests/test_codex_observability.py`, and extends `tests/test_hostdedup_third_host.py`, `tests/test_runner_queue_binding.py`, and `tests/test_set_review_implicit_orchestrator.py`.
  - Execution state: pending
- [ ] E-08 CONFIRM 24sit-mit41 REACHED executed
  - Depends on: E-04, E-05, E-07
  - Expected outcome: Child `24sit-mit41` integrates Codex into `agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/git_commit_helper.py`, and `agent_workflows/host_cmd.py`, adds `tests/test_codex_monitor_and_docs.py`, updates `tests/test_kiro_capability_probes.py`, updates `docs/runner-profiles.md`, `README.md`, and `CHANGELOG.md`, and runs whole-Set validation.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | Purpose | Depends on |
|---|---|---|---|---|
| 01 | `74pig-kuh18` | `20261208-codexrunner-01-74pig-kuh18-qualify-the-codex-cli-host-contract-stream-classifier-and-fa.ipd.md` | Updates `host_matrix.json` and `host_capability_registry.py` (`load_host_matrix`, version/qualification helpers, argv builder, fail-closed JSONL classifier) and adds the offline fake CLI fixture. | none |
| 02 | `17tux-bos32` | `20261208-codexrunner-02-17tux-bos32-implement-the-codex-queue-driver-prompt-driver-and-lane-cont.ipd.md` | Implements `agent_workflows/runners/codex.py`, lane containment, ad-hoc prompts, and `host_sandbox_profile.py` probes. | 01 |
| 03 | `14yif-qoj11` | `20261208-codexrunner-03-14yif-qoj11-register-codex-runner-profiles-wizard-discovery-and-host-dis.ipd.md` | Registers `codex` in runner profiles, profile wizard discovery, and lazy host dispatch. | 02 |
| 04 | `42kuw-rib95` | `20261208-codexrunner-04-42kuw-rib95-register-the-aw-codex-cli-namespace-command-surface-and-shel.ipd.md` | Registers `aw codex` CLI subcommands, command-surface declarations, shell completion, and CLI guard tests. | 03 |
| 05 | `27viy-qeb81` | `20261208-codexrunner-05-27viy-qeb81-integrate-codex-into-prompt-research-attended-and-workflow-s.ipd.md` | Wires Codex across `prompt_run`, `research_run`, `attended_session`, `partition`, `review_basis`, `coverage_record`, and `status_set`. | 04 |
| 06 | `83rev-fig13` | `20261208-codexrunner-06-83rev-fig13-integrate-codex-stream-normalization-verifier-corroboration.ipd.md` | Adds Codex support to `render_stream`, `verifier_corroboration`, `aw_profile`, and cross-host parity suites. | 02 |
| 07 | `44zay-yeh26` | `20261208-codexrunner-07-44zay-yeh26-promote-codex-host-labels-and-integrate-analytics-viewer-and.ipd.md` | Promotes `CODEX_HOST_LABELS` into `runner_shared.py` and wires analytics, viewer, dashboard, and closure guards. | 02, 06 |
| 08 | `24sit-mit41` | `20261208-codexrunner-08-24sit-mit41-integrate-codex-monitor-watch-trailers-host-capabilities-and.ipd.md` | Wires `runs_watch`, `runners_monitor`, `git_commit_helper`, `host_cmd`, documentation, and whole-Set verification. | 04, 05, 07 |

```mermaid
flowchart LR
    C1["01 74pig-kuh18 (contract & fake CLI)"] --> C2["02 17tux-bos32 (runners/codex.py & probes)"]
    C2 --> C3["03 14yif-qoj11 (profiles, wizard, dispatch)"]
    C3 --> C4["04 42kuw-rib95 (aw codex CLI & completion)"]
    C4 --> C5["05 27viy-qeb81 (prompt, research, attended, workflows)"]
    C2 --> C6["06 83rev-fig13 (render_stream, corroboration, aw_profile, parity)"]
    C6 --> C7["07 44zay-yeh26 (CODEX_HOST_LABELS, analytics, viewer, dashboard)"]
    C2 --> C7
    C4 --> C8["08 24sit-mit41 (monitor, watch, trailers, docs, full gate)"]
    C5 --> C8
    C7 --> C8
```

## Completion criteria (the whole Set is done only when)

- The `codex` host contract in `.aw/system/workflows/conformance/tools/host_matrix.json` and `agent_workflows/host_capability_registry.py` (`load_host_matrix`, `parse_codex_version`, `qualify_codex_cli`, `build_codex_exec_argv`, `CodexStreamClassification`, and `classify_codex_jsonl_stream`) and the offline fake CLI fixture (`tests/fake_codex_cli.py`) are verified by automated tests. Owner: `74pig-kuh18`.
- `agent_workflows/runners/codex.py` delivers queue, prompt, `--add-dir`, Turn-2 audit, 64 KiB prompt bounding, cross-worktree session refusal, fresh verifier session, secret redaction, and `agent_workflows/host_sandbox_profile.py` probe parity on `agent_workflows/runner_shared.py::HostQueueBinding`. Owner: `17tux-bos32`.
- Runner profiles, profile wizard model discovery, and host-neutral dispatch (`aw run as`, `aw review`, `aw exec`, `aw plan`) support `codex` with `FLAT_MODEL_RE` model slugs, reasoning `effort`, and Tier-5 `HOST_BINARIES` detection. Owner: `14yif-qoj11`.
- The `aw codex` (alias `openai-codex`) CLI namespace (`runipd`, `run`, `prompt`, `review`, `integrate`, `profile`/`profiles`), all ten command-surface declarations, lazy shell completion, and CLI guard tests are complete and green. Owner: `42kuw-rib95`.
- Cross-runner workflows (`aw prompt --host codex`, `aw research run --with codex:...`, `agent_workflows/attended_session.py`, `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, `agent_workflows/status_set.py`, and `aw work begin --host` / `aw partition --run` in `agent_workflows/cli.py`) support `codex` at parity with `oc` and `agy`. Owner: `27viy-qeb81`.
- Stream normalization (`agent_workflows/render_stream.py`), `agent_workflows/verifier_corroboration.py`, `agent_workflows/aw_profile.py` trace extraction, `--add-dir`/Turn-2 parity tests, and action-table parity tests cover `codex` at parity with `oc` and `agy`. Owner: `83rev-fig13`.
- `CODEX_HOST_LABELS` is promoted to `agent_workflows/runner_shared.py` alongside `initialize_run_core` Codex state-profile handling, and `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `tests/test_hostdedup_third_host.py`, `tests/test_runner_queue_binding.py`, and `tests/test_set_review_implicit_orchestrator.py` recognize `codex_runipd`. Owner: `44zay-yeh26`.
- Process monitoring (`agent_workflows/runners_monitor.py`), live run watch (`agent_workflows/runs_watch.py`), commit trailers (`AW-Runner: aw codex run`), `agent_workflows/host_cmd.py::DEFAULT_HOSTS` (with `tests/test_kiro_capability_probes.py` updated), user documentation, and whole-Set test, type-check, and leak gates pass. Owner: `24sit-mit41`.

## Cross-IPD validation

- Child `17tux-bos32` must drive `tests/fake_codex_cli.py` and call `agent_workflows/host_capability_registry.py::build_codex_exec_argv` and `agent_workflows/host_capability_registry.py::classify_codex_jsonl_stream` created by `74pig-kuh18` without duplicating CLI or JSONL parsers. Owner: `17tux-bos32`.
- Child `42kuw-rib95` must forward `aw codex` subcommands directly to `agent_workflows/runners/codex.py` created by `17tux-bos32` and use the `codex` profile specification registered by `14yif-qoj11`. Owner: `42kuw-rib95`.
- Child `27viy-qeb81` must route `aw prompt --host codex` and `aw research run --with codex:...` through the driver from `17tux-bos32` and the profile registry from `14yif-qoj11`, and extend `agent_workflows/cli.py` (`aw work begin --host` and `aw partition --run`) after `42kuw-rib95` lands `aw codex`. Owner: `27viy-qeb81`.
- Child `44zay-yeh26` must promote `CODEX_HOST_LABELS` from `agent_workflows/runners/codex.py` (`17tux-bos32`) into `agent_workflows/runner_shared.py` and wire `agent_workflows/runner_shared.py::initialize_run_core` Codex state-profile resolution in the same change that wires `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_dashboard.py`, `tests/test_hostdedup_third_host.py`, and `tests/test_runner_queue_binding.py`. Because `44zay-yeh26` does not depend on `14yif-qoj11`, its `initialize_run_core` unit test stubs `runner_profiles` when run in parallel before `14yif-qoj11` lands. Owner: `44zay-yeh26`.
- Child `24sit-mit41` must verify that `aw host capabilities --agent`, `agent_workflows/git_commit_helper.py::KNOWN_RUNNERS`, `agent_workflows/runs_watch.py`, `agent_workflows/runners_monitor.py`, documentation, and the full repository test suite pass after all preceding children (including both `14yif-qoj11` and `44zay-yeh26`) execute. Owner: `24sit-mit41`.

## Deferred / out of scope (with reason)

- Codex Cloud remote tasks (`codex cloud`) and experimental `codex app-server` daemon orchestration are excluded.
  - Carrier-Declined: the requested parity target is local non-interactive queue, prompt, research, and attended execution matching `oc` and `agy`.
- Live paid OpenAI API turns in automated test suites are excluded.
  - Carrier-Declined: all automated tests run offline against `tests/fake_codex_cli.py` so CI remains deterministic and zero-cost.
- One-shot Codex model probing in `agent_workflows/runner_shared.py::probe_argv` / `probe_reply_text` and exposing `aw ipd coverage --host codex` are excluded from this Set (matching child `27viy-qeb81`).
  - Carrier-Declined: `agent_workflows/coverage_record.py` records Codex attribution cleanly when called, while standalone `aw ipd coverage --host` probing remains `oc` and `agy` until a dedicated Codex probe builder is requested.

## Scope check

- Over-scope: this orchestrator owns no code or documentation edits.
- Under-scope: every delivery obligation, cross-IPD check, and whole-Set verification gate is assigned to one of the eight child plans (`74pig-kuh18`, `17tux-bos32`, `14yif-qoj11`, `42kuw-rib95`, `27viy-qeb81`, `83rev-fig13`, `44zay-yeh26`, or `24sit-mit41`). Concrete `scope_paths` is recorded in `.aw/records/meta/43mek-mit29.jsonl`.

## Required tests / validation

This orchestrator executes no tests itself. Child `24sit-mit41` executes the whole-Set validation suite (`python3 -m pytest`, `python3 -m mypy agent_workflows`, `ruff check --no-cache --select F811 --target-version py312 --config 'lint.dummy-variable-rgx="^$"' agent_workflows/ tests/ tools/`, `aw host capabilities --agent`, `aw attention --check --agent`, and `aw sanitize --agent`) after all preceding children reach `executed`.

## Open questions

### OQ-01: Are all Set obligations assigned to right-sized children with no uncovered parent work?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Across the eight reviewed children, each declares 4 to 9 work `scope_paths` (at most 9 work files plus the plan file; the four 9-file children `42kuw-rib95`, `27viy-qeb81`, `44zay-yeh26`, and `24sit-mit41` carry justified `IPD-Z603` advisories for atomic guard and regression test updates) and 4 to 5 `E-*` items. Every completion and cross-IPD requirement names its owning child `id6`, parallel branches (`14yif-qoj11`..`27viy-qeb81` vs `83rev-fig13`..`44zay-yeh26`) have zero overlapping files, and the two shared work files (`agent_workflows/runners/codex.py` across `17tux-bos32` -> `44zay-yeh26` and `agent_workflows/cli.py` across `42kuw-rib95` -> `27viy-qeb81`) are serialized by `item_dependencies`.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw show 74pig-kuh18` (or `aw ipd board --set codexrunner`) confirming child `74pig-kuh18` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-04` probe and fake-CLI test evidence.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `aw show 17tux-bos32` (or `aw ipd board --set codexrunner`) confirming child `17tux-bos32` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-05` queue-driver, prompt-driver, containment, and `host_sandbox_profile` probe evidence.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `aw show 14yif-qoj11` (or `aw ipd board --set codexrunner`) confirming child `14yif-qoj11` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-04` profile, wizard, and dispatch evidence.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `aw show 42kuw-rib95` (or `aw ipd board --set codexrunner`) confirming child `42kuw-rib95` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-04` CLI, command-surface, completion, and guard-test evidence.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste `aw show 27viy-qeb81` (or `aw ipd board --set codexrunner`) confirming child `27viy-qeb81` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-04` prompt, research, attended-session, and workflow parity evidence.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: Paste `aw show 83rev-fig13` (or `aw ipd board --set codexrunner`) confirming child `83rev-fig13` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-04` stream normalization, verifier corroboration, `aw_profile`, and parity-suite evidence.
  - Observed evidence:
  - Result: pending
- [ ] V-07 validates E-07
  - Required evidence: Paste `aw show 44zay-yeh26` (or `aw ipd board --set codexrunner`) confirming child `44zay-yeh26` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-04` `CODEX_HOST_LABELS`, analytics, viewer, dashboard, and third-host closure evidence.
  - Observed evidence:
  - Result: pending
- [ ] V-08 validates E-08
  - Required evidence: Paste `aw show 24sit-mit41` (or `aw ipd board --set codexrunner`) confirming child `24sit-mit41` reached `executed` under `.aw/records/plans/executed/` with passing `V-01`..`V-05` monitor, watch, commit-trailer, `host_cmd`, documentation, and whole-Set validation evidence.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval and after `aw ipd coverage 43mek-mit29` records that every parent obligation is covered by its children. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/43mek-mit29.jsonl`): `.aw/records/plans/pending/20261208-codexrunner-00-43mek-mit29-deliver-the-codex-cli-runner-with-oc-and-agy-parity.ipd.md`. Hard-MUST honesty rule: paste the actual command output for any verification claimed in `V-01`..`V-08`; never claim child execution without verifying it on disk. Commit only scoped changes with `aw commit 43mek-mit29 -- <paths>`. Do not push. Under a managed runner, the runner retires this orchestrator automatically once every child in `## Child IPDs, sequence, and dependencies` reaches a terminal status (`executed`, `superseded`, or `not-executed`) on disk (with `E-01`..`E-08` expecting `executed`); outside a managed runner lane, finalize only through `aw ipd finalize 43mek-mit29 --actor <agent/model> --message <summary> --apply` after every child plan is `executed` and every validation item passes.

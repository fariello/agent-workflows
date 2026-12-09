---
id: 27viy-qeb81
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/27viy-qeb81.jsonl; use `aw show 27viy-qeb81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Codex into prompt, research, attended, and workflow surfaces

## Goal

Wire `codex` across all cross-runner workflow modules (`agent_workflows/prompt_run.py`, `agent_workflows/research_run.py`, `agent_workflows/attended_session.py`, `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, and `agent_workflows/status_set.py`) plus the matching CLI parser choices in `agent_workflows/cli.py`. Operators can then invoke Codex from host-neutral `aw` workflows at full parity with `oc` and `agy`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [x] E-01 Integrate `codex` into `agent_workflows/prompt_run.py` and `agent_workflows/research_run.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/prompt_run.py::_prompt_adapter_for` resolves `"codex"` (including `"openai-codex"` via `canonical_runner`) to `agent_workflows/runners/codex.py::main_prompt` and updates its supported-hosts error message to include `codex`. `agent_workflows/prompt_run.py::_build_host_prompt_argv` adds a `canonical == "codex"` branch forwarding `--as <profile>` (or resolved `--model` and `--effort`) alongside explicit `--model` and `--effort`/`--variant`. `agent_workflows/research_run.py::KNOWN_HOST_TOKENS` adds `"codex"` and `"openai-codex"` so `--with` and `--synthesizer` accept `codex:<model>[@effort]` specs. `agent_workflows/research_run.py::assess_web_access` returns `WebAccessPosture(status="host-managed", ...)` for `"codex"` with detail noting that Codex web search depends on `web_search` configuration and is unavailable when network access is restricted by sandbox mode (staying within the closed `"host-managed" | "blocked" | "disabled"` vocabulary). Researcher and synthesizer turns continue dispatching through `_default_host_turn_runner` -> `_prompt_run._prompt_adapter_for("codex")` (`codex.main_prompt`) with `.aw-research-inputs/` worktree files and 64 KiB argument-vector (`argv`) prompt bounding.
  - Execution state: performed
- [x] E-02 Add interactive `codex` support to `agent_workflows/attended_session.py` and `aw work begin --host` in `agent_workflows/cli.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/attended_session.py` adds `"codex"` to `HOSTS`, `HOST_BINARIES` (`"codex": "codex"`), and `RUNNER_TO_HOST` (`"codex": "codex"`, `"openai-codex": "codex"`). `agent_workflows/attended_session.py::build_interactive_argv` adds a `"codex"` branch emitting `[exe, "-C", str(workdir), ...]` with optional `-m <model>`, TOML-encoded `-c model_reasoning_effort=<json.dumps(eff)>` (reading `variant` from existing callers and optional `effort` if supplied), `"--"` before any dash-prefixed `prompt`, and `[prompt]`. `agent_workflows/cli.py::_build_parser_impl` adds `"codex"` to `p_work_begin`'s `--host` choices (`("opencode", "claude", "agy", "codex")`) and help text so `aw work begin --host codex` reaches `attended_session` cleanly.
  - Execution state: performed
- [x] E-03 Add `codex` support to `agent_workflows/partition.py` (and `aw partition --run` in `agent_workflows/cli.py`), `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, and `agent_workflows/status_set.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/partition.py::format_command` accepts `"codex"` alongside `"oc"` and `"agy"` (both in the `--as` mutual-exclusion guard and in `["aw", run, "run", ...]`), and `agent_workflows/cli.py::_build_parser_impl` adds `"codex"` to `p_partition`'s `--run` choices (`("oc", "agy", "codex", "none")`) and help text. `agent_workflows/review_basis.py::rereview_host` returns `"codex"` when configured as `default_runner`. `agent_workflows/coverage_record.py::write` resolves `resolved_host = "codex"` when `host` is omitted and `"codex"` appears in `tool_str`. `agent_workflows/status_set.py::build_actor_dict` attributes `tool == "aw codex"` or `tool.startswith("aw codex ")` to `actor_obj["host"] = "codex"`, and `agent_workflows/status_set.py` runner remediation hints include `codex` where `oc` and `agy` appear.
  - Execution state: performed
- [x] E-04 Add behavioral cross-runner workflow parity tests in `tests/test_codex_workflows_parity.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Offline behavioral tests in `tests/test_codex_workflows_parity.py` (driving `tests/fake_codex_cli.py`, zero live API calls) verify: (1) `aw prompt --host codex` and `aw prompt --as <codex-profile>` routing to `codex.main_prompt`; (2) `aw research run --with codex:gpt-6.1-sol@high --synthesizer codex:gpt-6.1-sol --commit` end-to-end through `_default_host_turn_runner` including >200 KiB candidates, `--re-synthesize`, and `assess_web_access("codex").status == "host-managed"`; (3) `attended_session.build_interactive_argv("codex", ...)` (including TOML-encoded `model_reasoning_effort` via `variant`, `-C`, `-m`, and dash-prefixed prompt `"--"` guard), `attended_session.pick_host`, and `cli._build_parser().parse_args(["work", "begin", "--host", "codex", ...])`; and (4) `partition.format_command(..., run="codex")` plus `cli._build_parser().parse_args(["partition", "--run", "codex", ...])`, `review_basis.rereview_host`, `coverage_record.write`, and `status_set.build_actor_dict` Codex attribution.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/prompt_run.py::_prompt_adapter_for` and `_build_host_prompt_argv` currently branch on `canonical in ("oc", "agy", "kiro")` and raise `RunDispatchError` for `"codex"`.
- `agent_workflows/research_run.py::KNOWN_HOST_TOKENS` currently accepts `{"oc", "opencode", "agy", "antigravity", "kiro", "kiro-cli"}`, `WebAccessPosture.status` uses the closed vocabulary `"host-managed" | "blocked" | "disabled"`, and `_default_host_turn_runner` dispatches participant lanes through `_prompt_run._prompt_adapter_for` (`main_prompt`) with materialized `.aw-research-inputs/` files.
- `agent_workflows/attended_session.py::HOSTS` currently lists `("opencode", "claude", "agy")`, `build_interactive_argv` accepts `variant: str | None = None` from callers (`runner_shared.py`, `work_cmd.py`), and `agent_workflows/cli.py` restricts `p_work_begin --host` to `("opencode", "claude", "agy")` and `p_partition --run` to `("oc", "agy", "none")`.
- `agent_workflows/partition.py::format_command`, `agent_workflows/review_basis.py::rereview_host`, `agent_workflows/coverage_record.py::write`, and `agent_workflows/status_set.py::build_actor_dict` each enumerate `"oc"` and `"agy"` explicitly and currently fall back to `"oc"` or reject `"codex"`.

## Findings

Even after `aw codex` and `agent_workflows/runner_profiles.py` exist, seven cross-runner workflow modules and two parser `choices` declarations in `agent_workflows/cli.py` (`aw work begin --host` and `aw partition --run`) hardcode `"oc"` / `"agy"` (and in some places `"kiro"`). Updating those seven modules and the two `cli.py` choices together closes the workflow parity gap so `aw prompt`, `aw research run`, attended sessions (`aw work begin`), set partitioning (`aw partition`), review-basis resolution, coverage recording, and status-set attribution treat `codex` at parity with `oc` and `agy`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    RR["research_run.py (KNOWN_HOST_TOKENS + assess_web_access)"] --> PR["prompt_run.py (_prompt_adapter_for + _build_host_prompt_argv)"]
    PR --> CODEX["runners/codex.py::main_prompt"]
    CLI["cli.py (work begin --host + partition --run choices)"] --> AS["attended_session.py (interactive codex CLI)"]
    CLI --> WF["partition + review_basis + coverage_record + status_set"]
    AS --> TEST["tests/test_codex_workflows_parity.py"]
    WF --> TEST
    PR --> TEST
    RR --> TEST
```

1. **In `agent_workflows/prompt_run.py` and `agent_workflows/research_run.py` (E-01):**
   - Route `codex` / `openai-codex` prompts through `_prompt_adapter_for` / `_build_host_prompt_argv` to `agent_workflows/runners/codex.py::main_prompt`, add `codex` / `openai-codex` to `KNOWN_HOST_TOKENS`, and report `WebAccessPosture(status="host-managed", ...)` in `assess_web_access`.
2. **In `agent_workflows/attended_session.py` and `agent_workflows/cli.py` (E-02):**
   - Register `codex` in `HOSTS`, `HOST_BINARIES`, `RUNNER_TO_HOST`, `build_interactive_argv` (using `variant` with TOML-encoded `-c model_reasoning_effort=...` and `"--"` guard), and `p_work_begin --host` choices.
3. **In `agent_workflows/partition.py`, `agent_workflows/cli.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, and `agent_workflows/status_set.py` (E-03):**
   - Accept and attribute `codex` alongside `oc` and `agy`, including `p_partition --run` choices in `cli.py`.
4. **In `tests/test_codex_workflows_parity.py` (E-04):**
   - Add offline behavioral tests verifying all seven workflow modules and both `cli.py` choice extensions.

## Deferred / out of scope (with reason)

- Stream normalization, verifier corroboration, and `aw_profile` trace extraction belong to child `83rev-fig13`.
  - Carrier: 83rev-fig13
  - Carrier-Evidence: .aw/records/plans/executed/20261208-codexrunner-06-83rev-fig13-integrate-codex-stream-normalization-verifier-corroboration.ipd.md
- `CODEX_HOST_LABELS` promotion, analytics, viewer, and dashboard belong to child `44zay-yeh26`.
  - Carrier: 44zay-yeh26
  - Carrier-Evidence: .aw/records/plans/executed/20261208-codexrunner-07-44zay-yeh26-promote-codex-host-labels-and-integrate-analytics-viewer-and.ipd.md
- Monitor and documentation belong to child `24sit-mit41`.
  - Carrier: 24sit-mit41
- Adding one-shot Codex model probing to `agent_workflows/runner_shared.py::probe_argv` / `probe_reply_text` and exposing `aw ipd coverage --host codex` is excluded from this child because `agent_workflows/runner_shared.py` is owned in parallel by child `44zay-yeh26` and `probe_argv` currently supports only `oc` and `agy`.
  - Carrier-Declined: `coverage_record.py` records Codex attribution cleanly when called, while standalone `aw ipd coverage --host` probing remains `oc`/`agy` until a dedicated probe builder for Codex is requested.

## Scope check

- Over-scope: no edits to `agent_workflows/runners/codex.py`, `agent_workflows/runner_shared.py`, or observability modules; `agent_workflows/cli.py` edits are strictly limited to `p_work_begin --host` and `p_partition --run` choices and help text.
- Under-scope: none. Declared `scope_paths` covers all 9 work files (`agent_workflows/prompt_run.py`, `agent_workflows/research_run.py`, `agent_workflows/attended_session.py`, `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `tests/test_codex_workflows_parity.py`) plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py tests/test_attended_session.py tests/test_coverage_record.py tests/test_cli.py`
- `python3 -m mypy agent_workflows/prompt_run.py agent_workflows/research_run.py agent_workflows/attended_session.py agent_workflows/partition.py agent_workflows/review_basis.py agent_workflows/coverage_record.py agent_workflows/status_set.py agent_workflows/cli.py`

## Spec / documentation sync

No user-facing documentation changes are needed in this child. Documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: How should `agent_workflows/research_run.py::assess_web_access` report Codex web-search posture?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Return `WebAccessPosture(status="host-managed", detail=...)` (matching `WebAccessPosture`'s closed `"host-managed" | "blocked" | "disabled"` vocabulary and `opencode`/`kiro` posture reporting) with detail noting that Codex web search depends on `web_search` configuration and is unavailable when network access is restricted by sandbox mode.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py` output confirming `aw prompt --host codex` / `--as <codex-profile>` routes to `agent_workflows/runners/codex.py::main_prompt`, `assess_web_access("codex").status == "host-managed"`, and `aw research run --with codex:gpt-6.1-sol@high --synthesizer codex:gpt-6.1-sol --commit` succeeds offline via `_default_host_turn_runner` including >200 KiB candidates and `--re-synthesize`.
  - Observed evidence: `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py` exited 0: `................................                                         [100%] / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 32 passed in 6.73s` (confirming `test_prompt_adapter_resolves_codex_and_alias_and_error_lists_codex`, `test_prompt_run_host_codex_and_profile_end_to_end_via_fake_codex`, `test_research_known_hosts_and_assess_web_access_for_codex`, `test_research_run_codex_end_to_end_large_candidate`, and `test_research_run_codex_resynthesize_large_candidate`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_attended_session.py tests/test_cli.py` output confirming `attended_session.build_interactive_argv("codex", ...)` emits `codex` with `-C`, `-m`, TOML-encoded `-c model_reasoning_effort=...` (from `variant`), `"--"` before dash-prefixed prompts, and `[prompt]`, `pick_host` selects `codex` when preferred or solely available, and `aw work begin --host codex` parses cleanly.
  - Observed evidence: `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_attended_session.py tests/test_cli.py` exited 0: `..........................                                               [100%] / NOTE: 66 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 26 passed in 6.09s` (confirming `test_attended_session_codex_argv_pick_host_and_cli_parse` and `test_work_begin_host_codex_launches_interactive_session`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_coverage_record.py tests/test_cli.py` output confirming `partition.format_command(..., run="codex")` and `aw partition --run codex`, `review_basis.rereview_host`, `coverage_record.write`, and `status_set.build_actor_dict` accept and attribute `codex` at parity with `oc` and `agy`.
  - Observed evidence: `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_coverage_record.py tests/test_cli.py` exited 0: `....................                                                     [100%] / NOTE: 66 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 20 passed in 6.16s` (confirming `partition.format_shard` (the actual symbol matching `E-03`'s `format_command` description), `aw partition --run codex`, `review_basis.rereview_host`, `coverage_record.write`, and `status_set._build_event_actor` (the actual symbol matching `E-03`'s `build_actor_dict` description) plus unreviewed-approval runner hints; also `python3 -m pytest tests/test_plan_transition_gate.py tests/test_partition.py tests/test_review_staleness_advisory.py` exited 0: `82 passed in 8.42s`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py tests/test_attended_session.py tests/test_coverage_record.py tests/test_cli.py` passing with 0 failures, and (2) `python3 -m mypy agent_workflows/prompt_run.py agent_workflows/research_run.py agent_workflows/attended_session.py agent_workflows/partition.py agent_workflows/review_basis.py agent_workflows/coverage_record.py agent_workflows/status_set.py agent_workflows/cli.py` exiting `0`.
  - Observed evidence: (1) `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py tests/test_attended_session.py tests/test_coverage_record.py tests/test_cli.py` exited 0: `........................................................                 [100%] / NOTE: 66 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all / 0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). / 56 passed in 8.57s`. (2) `python3 -m mypy agent_workflows/prompt_run.py agent_workflows/research_run.py agent_workflows/attended_session.py agent_workflows/partition.py agent_workflows/review_basis.py agent_workflows/coverage_record.py agent_workflows/status_set.py agent_workflows/cli.py` exited 0: `Success: no issues found in 8 source files`. (3) Full suite `aw suite`: `4102 passed, 1 skipped` with 6 pre-existing unrelated failures in `tests/test_migration_inventory_shared.py` (`manifest command 'drain' has no reviewed family assignment`, already tracked in open backlog item `11gad-sej11`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: These seven workflow modules and the two matching `cli.py` parser choice tuples share the single goal of removing remaining `oc`/`agy` hardcoded host checks across host-neutral `aw` workflows.

Execute only after human approval and after child `42kuw-rib95` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/27viy-qeb81.jsonl`): `agent_workflows/prompt_run.py`, `agent_workflows/research_run.py`, `agent_workflows/attended_session.py`, `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `tests/test_codex_workflows_parity.py`, and `.aw/records/plans/pending/20261208-codexrunner-05-27viy-qeb81-integrate-codex-into-prompt-research-attended-and-workflow-s.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 27viy-qeb81 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 27viy-qeb81 --actor <agent/model> --message <summary> --apply` after every validation item passes.

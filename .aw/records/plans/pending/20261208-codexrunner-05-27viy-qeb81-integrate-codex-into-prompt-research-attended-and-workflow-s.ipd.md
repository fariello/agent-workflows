---
id: 27viy-qeb81
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/27viy-qeb81.jsonl; use `aw show 27viy-qeb81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Codex into prompt, research, attended, and workflow surfaces

## Goal

Wire `codex` across all cross-runner workflow modules (`prompt_run`, `research_run`, `attended_session`, `partition`, `review_basis`, `coverage_record`, and `status_set`) so operators can invoke Codex from every host-neutral `aw` workflow at 100% parity with `oc` and `agy`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Integrate `codex` into `agent_workflows/prompt_run.py` and `agent_workflows/research_run.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/prompt_run.py` resolves `codex` and `openai-codex` (via `--host codex` or `--as <codex-profile>`) to `agent_workflows.runners.codex.main_prompt` and forwards `--model` and `--effort`. `agent_workflows/research_run.py` accepts `codex` and `openai-codex` in `--with` and `--synthesizer` specs (`codex:<model>[@effort]`), reports honest Codex web-search posture (noting sandbox and `web_search` configuration), and dispatches researcher and synthesizer lanes through `agent_workflows.runners.codex.run_codex_turn` using `.aw-research-inputs/` worktree files and 64 KiB prompt bounding.
  - Execution state: pending
- [ ] E-02 Add interactive `codex` support to `agent_workflows/attended_session.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/attended_session.py` adds `"codex"` to `HOSTS`, `HOST_BINARIES`, and `RUNNER_TO_HOST` (`"codex": "codex"`, `"openai-codex": "codex"`), and updates `build_interactive_argv` to emit `["codex", ...]` with optional `-m <model>`, `-c model_reasoning_effort=<effort>`, `-C <workdir>`, and `[prompt]` so attended execution works on Codex at parity with OpenCode and Antigravity.
  - Execution state: pending
- [ ] E-03 Add `codex` support to `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, and `agent_workflows/status_set.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/partition.py` accepts `"codex"` wherever `"oc"` and `"agy"` are accepted for runner dispatch; `agent_workflows/review_basis.py` returns `"codex"` when configured as the user's default runner host; `agent_workflows/coverage_record.py` resolves `"codex"` when the tool string identifies Codex; and `agent_workflows/status_set.py` attributes `tool == "aw codex"` / `"aw codex ..."` to `actor_obj["host"] = "codex"` and includes `codex` in runner remediation hints where host lists appear.
  - Execution state: pending
- [ ] E-04 Add behavioral cross-runner workflow parity tests in `tests/test_codex_workflows_parity.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Offline behavioral tests (driving `tests/fake_codex_cli.py`, zero live API calls) verify: (1) `aw prompt --host codex` and `aw prompt --as <codex-profile>` routing; (2) `aw research run --with codex:gpt-6.1-sol@high --synthesizer codex:gpt-6.1-sol --commit` end-to-end with >200 KiB candidates and `--re-synthesize`; (3) `attended_session.build_interactive_argv("codex", ...)` and `pick_host`; and (4) `partition`, `review_basis`, `coverage_record`, and `status_set` Codex attribution and host selection.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/prompt_run.py` currently branches on `canonical in ("oc", "agy", "kiro")` and raises a usage error for `"codex"`.
- `agent_workflows/research_run.py` currently accepts `{"oc", "opencode", "agy", "antigravity", "kiro", "kiro-cli"}` and dispatches participant lanes through each host's `run_*_turn` function with materialized `.aw-research-inputs/` files.
- `agent_workflows/attended_session.py::HOSTS` currently lists `("opencode", "claude", "agy")` and `build_interactive_argv` builds per-host interactive launch commands.
- `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, and `agent_workflows/status_set.py` each enumerate `"oc"` and `"agy"` explicitly and currently fall back to `"oc"` or ignore `"codex"`.

## Findings

Even after `aw codex` and `runner_profiles` exist, seven cross-runner workflow modules hardcode `"oc"` / `"agy"` (and in some places `"kiro"`) host checks. Updating all seven modules together closes the workflow parity gap so `aw prompt`, `aw research run`, attended sessions, set partitioning, review-basis resolution, coverage recording, and status-set attribution treat `codex` identically to `oc` and `agy`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    PR["prompt_run.py (aw prompt --host codex)"] --> CODEX["runners/codex.py"]
    RR["research_run.py (--with codex:... & --synthesizer codex:...)"] --> CODEX
    AS["attended_session.py (interactive codex CLI)"] --> TEST["tests/test_codex_workflows_parity.py"]
    WF["partition + review_basis + coverage_record + status_set"] --> TEST
    PR --> TEST
    RR --> TEST
```

1. **In `agent_workflows/prompt_run.py` and `agent_workflows/research_run.py` (E-01):**
   - Route `codex` / `openai-codex` prompts to `codex.main_prompt` and research lanes to `codex.run_codex_turn` with honest web-search posture reporting.
2. **In `agent_workflows/attended_session.py` (E-02):**
   - Register `codex` in `HOSTS`, `HOST_BINARIES`, `RUNNER_TO_HOST`, and `build_interactive_argv`.
3. **In `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, and `agent_workflows/status_set.py` (E-03):**
   - Accept and attribute `codex` alongside `oc` and `agy`.
4. **In `tests/test_codex_workflows_parity.py` (E-04):**
   - Add offline behavioral tests verifying all seven workflow modules.

## Deferred / out of scope (with reason)

- Stream normalization, verifier corroboration, and `aw_profile` trace extraction belong to child `83rev-fig13`.
  - Carrier: 83rev-fig13
- `CODEX_HOST_LABELS` promotion, analytics, viewer, dashboard, monitor, and docs belong to children `44zay-yeh26` and `24sit-mit41`.
  - Carrier: 44zay-yeh26

## Scope check

- Over-scope: no edits to `runners/codex.py`, `cli.py`, `runner_shared.py`, or observability modules.
- Under-scope: none. Declared `scope_paths` covers all 8 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py`
- `python3 -m mypy agent_workflows/prompt_run.py agent_workflows/research_run.py agent_workflows/attended_session.py agent_workflows/partition.py agent_workflows/review_basis.py agent_workflows/coverage_record.py agent_workflows/status_set.py`

## Spec / documentation sync

N/A for user-facing documentation in this child; documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: How should `research_run.py` report Codex web-search posture?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Report `"configurable"` with detail noting that Codex web search depends on `web_search` configuration and is unavailable when network access is restricted by sandbox mode (mirroring `opencode` and `kiro` honest posture reporting without assuming network availability).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py` output confirming `aw prompt --host codex` / `--as <codex-profile>` routes to `codex.main_prompt` and `aw research run --with codex:gpt-6.1-sol@high --synthesizer codex:gpt-6.1-sol --commit` succeeds offline including >200 KiB candidates and `--re-synthesize`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_codex_workflows_parity.py` output confirming `attended_session.build_interactive_argv("codex", ...)` emits `codex` with `-m`, `-c model_reasoning_effort=...`, `-C`, and prompt, and `pick_host` selects `codex` when preferred or solely available.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_codex_workflows_parity.py` output confirming `partition`, `review_basis`, `coverage_record`, and `status_set` accept and attribute `codex` at parity with `oc` and `agy`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_codex_workflows_parity.py tests/test_research_run.py tests/test_prompt_runner.py` passing with 0 failures, and (2) `python3 -m mypy agent_workflows/prompt_run.py agent_workflows/research_run.py agent_workflows/attended_session.py agent_workflows/partition.py agent_workflows/review_basis.py agent_workflows/coverage_record.py agent_workflows/status_set.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: These seven workflow modules share the single goal of removing remaining `oc`/`agy` hardcoded host checks across host-neutral `aw` workflows.

Execute only after human approval and after child `42kuw-rib95` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/27viy-qeb81.jsonl`): `agent_workflows/prompt_run.py`, `agent_workflows/research_run.py`, `agent_workflows/attended_session.py`, `agent_workflows/partition.py`, `agent_workflows/review_basis.py`, `agent_workflows/coverage_record.py`, `agent_workflows/status_set.py`, `tests/test_codex_workflows_parity.py`, and `.aw/records/plans/pending/20261208-codexrunner-05-27viy-qeb81-integrate-codex-into-prompt-research-attended-and-workflow-s.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 27viy-qeb81 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 27viy-qeb81 --actor <agent/model> --message <summary> --apply` after every validation item passes.

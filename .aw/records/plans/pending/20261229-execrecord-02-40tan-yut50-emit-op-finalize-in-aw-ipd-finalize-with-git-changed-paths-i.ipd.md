---
id: 40tan-yut50
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/40tan-yut50.jsonl; use `aw show 40tan-yut50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Emit op: finalize in aw ipd finalize with git changed_paths, item digests, and verification flags

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Switch `aw ipd finalize` (`agent_workflows/ipd_lifecycle.py`) from writing temporary `45xew-rij49`-era `op: set` scope fields to appending one tracked `op: finalize` event in the same `append` group as the `transition` to `executed` for every plan it finalizes (child and hand-finalized orchestrator alike, per specification `34yef-mak44` `OQ-29`), capturing git-computed `changed_paths` with rename detection, `scope_result`/`out_of_scope_paths`/`widened_paths`, body-ordered `items[]` with normalized `Observed evidence` SHA-256 digests and verification fields, and `turns[]`. Add optional Command-Line Interface (CLI) verification flags (`--verifier-verdict`, `--decided-by`, `--decision`) on `aw ipd finalize` and update `agent_workflows/hooks/executed_transition_gate.py` so real `op: finalize` commits pass the pre-commit hook immediately.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Emit op: finalize from aw ipd finalize and accept it in executed_transition_gate

- [x] E-01 Implement git `changed_paths` computation, closed-key `items[]` and `turns[]` payload assembly, and `op: finalize` emission in `agent_workflows/ipd_lifecycle.py` (`34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 R-12`).
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_lifecycle.py` computes `changed_paths` in `repo_root` via `git -c core.quotepath=false -c diff.renames=true diff --name-status -M -z <base_head>..HEAD` (mapping `A -> added`, `M`/`T -> modified`, `D -> deleted`, `R* -> renamed` with `from_path`, and defensively handling `C*` two-path records as `added`; sorted by `path`; excluding the plan `.md` pending/executed paths and the plan's metadata log via `is_own_meta_log_path` across both `path` and `from_path`), validates that `<base_head>` resolves as a real git commit (`git rev-parse --verify <base_head>^{commit}`) and refuses finalize rather than inventing empty `changed_paths` when the begin receipt or base commit is missing or unreadable. `_build_finalize_transition_inputs` (called from both the non-git/companion-lane-staged and coordinator-worktree paths in `_finalize_transaction` with `original_bytes`, `plan_path`, `plan_id`, records/log path, and verification parameters) keeps `evidence["finalize_scope_fields"]` intact for existing callers, extracts checklist items from `original_bytes` via `artifact_meta.extract_plan_items_from_text`, projects each extracted row into the exact closed-key `op: finalize` item schema enforced by `42buh-dik66` (`{"item_id", "item_kind", "execution_state"}` for `execution` items, falling back to `"pending"` only if a legacy plan leaves state empty; `{"item_id", "item_kind", "validates", "result", "verification"}` for `validation` items with exact `verification` keys `{"evidence_present", "evidence_digest", "verifier_verdict", "decided_by", "decision"}`, defaulting to `not-checked` / `human` / `verified` for hand finalize, stripping `ordinal` and cross-kind `None` keys), collects sorted prior `op: turn` event `seq` integers directly from `<records_root>/meta/<plan_id>.jsonl` without opening `.aw/state/index.db` (`[]` when absent or none exist), and emits `extra_events = [{"op": "finalize", ...}]` for every finalized plan (including hand-finalized orchestrators per `34yef-mak44 OQ-29`). `retire_orchestrator` continues to emit `transition` to `executed` with `path` and no `op: finalize`.
  - Execution state: performed

- [x] E-02 Add optional `--verifier-verdict`, `--decided-by`, and `--decision` flags to `aw ipd finalize` in `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `agent_workflows/ipd_lifecycle.py` (`34yef-mak44 R-02`, `34yef-mak44 R-11`).
  - Depends on: E-01
  - Expected outcome: `aw ipd finalize` (`cli.py`, `command_surface.py`, `ipd_lifecycle.run_finalize`, and `ipd_lifecycle.finalize`) accepts optional `--verifier-verdict` (`agrees|disagrees|not-checked|unrecognized`, default `not-checked`), `--decided-by` (`driver|verifier|human`, default `human`), and `--decision` (`verified|refused|accepted-with-override`, default `verified`), validates values against `artifact_meta` constants (`FINALIZE_VERIFIER_VERDICTS`, `FINALIZE_DECIDED_BY`, `FINALIZE_DECISIONS`) returning `EXIT_CANNOT_RUN` (exit 2) before any mutation on invalid Python-level arguments, updates `aw ipd finalize --help` and `command_surface.py` `legacy_flags`, and forwards the validated values into the emitted `op: finalize` event.
  - Execution state: performed

- [x] E-03 Accept staged `op: finalize` appends in `agent_workflows/hooks/executed_transition_gate.py` (`34yef-mak44 R-09`).
  - Depends on: E-01
  - Expected outcome: `executed_transition_gate._log_executed_append_verdict` accepts any staged `transition` to `executed` paired with `op: finalize` in the same `append` group so live `aw ipd finalize` commits pass the opt-in pre-commit hook immediately. (Removing the legacy `_SCOPE_FIELDS` `op: set` branch and tightening the orchestrator-only rollup check happens in child `34piy-cog36` alongside the gate test migration.)
  - Execution state: performed

- [x] E-04 Update `tests/test_writers_obligations.py` to assert `aw ipd finalize` appends `op: finalize` carrying `scope_result`, `out_of_scope_paths`, and `widened_paths` (`34yef-mak44 R-01`, `34yef-mak44 R-02`).
  - Depends on: E-01
  - Expected outcome: The finalize assertions in `tests/test_writers_obligations.py` verify the emitted `op: finalize` event instead of the retired temporary `op: set` of `scope_result`.
  - Execution state: performed

- [x] E-05 Add `tests/test_ipd_finalize_record.py` covering `34yef-mak44 AC-01`, `34yef-mak44 AC-02`, and `34yef-mak44 AC-09` for `aw ipd finalize` and `retire_orchestrator` (`34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 R-09`, `34yef-mak44 R-12`).
  - Depends on: E-02, E-03
  - Expected outcome: New test module `tests/test_ipd_finalize_record.py` passes behavioral tests proving: (a) finalizing a child plan and a hand-finalized orchestrator each append one `op: finalize` event in the same `append` as `transition` to `executed` with git-computed `changed_paths` (`added`, `modified`, `deleted`, `renamed` with `from_path`, excluding the plan `.md` and `meta/<id6>.jsonl`), `scope_result`, `out_of_scope_paths`, `widened_paths`, and `turns: []`; (b) missing begin receipt or invalid/missing base commit refuses finalize without writing a partial event or empty `changed_paths`; (c) `retire_orchestrator` appends `transition -> executed` with `path` and no `op: finalize` for both `plan_role: orchestrator` and absent `plan_role` with `order: 0`; (d) `items[]` preserves body order with exact closed keys, captures uncommitted `Observed evidence` edits carried into the lifecycle commit, records `not-checked` / `human` / `verified` for hand finalize, propagates explicit `--verifier-verdict` / `--decided-by` / `--decision` flags (and refuses invalid values with exit 2 before mutation), records `evidence_present: false` and `evidence_digest: null` when evidence is absent, and writes zero `Observed evidence` prose into the JSON Lines (JSONL) log; and (e) leak-sanitizer / unsafe path checks reject tainted `--scope-reason` values (`34yef-mak44 AC-09`).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lifecycle.py::_build_finalize_transition_inputs` is the single builder that constructs `extra_events` for both the non-git/companion-lane-staged and worktree-commit paths in `_finalize_transaction`, while returning `extra_events = None` when `evidence.get("transition") == "orchestrator-rollup"`.
- `agent_workflows/ipd_lifecycle.py::finalize_precheck` already reads the begin receipt (or derived git baseline when `--without-receipt` or legacy applies) and stores `evidence["base_head"]`, but `_changed_path_sources` currently ignores nonzero `git diff` return codes; `R-02` requires failing closed when the begin receipt or base commit is missing or invalid in git.
- `agent_workflows/ipd_lifecycle.py::retire_orchestrator` already enforces the orchestrator rule (`kind == KIND_ORCHESTRATOR if kind else raw_order in ("0", "00")`).
- `agent_workflows/cli.py` defines `p_ipd_finalize` under `ipd_sub.add_parser("finalize", ...)` and `agent_workflows/command_surface.py` declares `command="ipd finalize"`.
- `agent_workflows/artifact_meta.py` (after child `42buh-dik66`) provides `OP_PAYLOAD_SCHEMAS["finalize"]`, `extract_plan_items_from_text`, `observed_evidence_digest`, and the canonical verification enums.

## Findings

- `tests/test_writers_obligations.py` inspects the raw JSONL events written by `aw ipd finalize` and currently asserts `ev["op"] == "set" and "scope_result" in ev["fields"]`; updating it in this plan keeps the suite green immediately when `ipd_lifecycle.py` switches to `op: finalize`.
- `agent_workflows/hooks/executed_transition_gate.py::_log_executed_append_verdict` currently checks only `_SCOPE_FIELDS` inside `op: set` or `trans.get("path")`; adding `op: finalize` acceptance here ensures end-to-end finalize tests with the hook enabled pass before child `34piy-cog36` removes the legacy `op: set` branch.

## Proposed changes (ordered, validatable)

### Finalize emission flow

```mermaid
flowchart TD
    Start["aw ipd finalize --apply"] --> Pre["finalize_precheck: verify receipt & git rev-parse base_head^{commit}"]
    Pre -->|"missing or invalid base"| Refuse["Refuse finalize; write no partial event"]
    Pre -->|"valid base"| Diff["git diff --name-status -M -z base_head..HEAD (exclude plan .md and meta log)"]
    Diff -->|"git diff rc != 0"| Refuse
    Diff -->|"ok"| Items["extract_plan_items_from_text + attach V-item verification fields + read prior op: turn seqs"]
    Items --> Append["Append transition->executed + op: finalize in ONE append group via status_set.apply_status_change"]
    Append --> Hook["executed_transition_gate accepts staged op: finalize append"]
```

### Ordered changes

1. **Git diff `changed_paths` and `op: finalize` builder (`agent_workflows/ipd_lifecycle.py`):**
   - Add `_compute_finalize_changed_paths(repo_root: Path, base_head: str, *, plan_rel: str, plan_id: str, exclude_paths: Collection[str]) -> Tuple[Optional[List[Dict[str, str]]], Optional[str]]`:
     - Verify `git rev-parse --verify <base_head>^{commit}` succeeds in `repo_root` (return error otherwise).
     - Run `git -c core.quotepath=false -c diff.renames=true diff --name-status -M -z <base_head>..HEAD`; if `rc != 0`, return error (never silently invent `[]`).
     - Parse NUL-separated records: `A -> added`, `M`/`T -> modified`, `D -> deleted`, `R* -> renamed` (consuming both `from_path` and `path`), and defensively handle `C*` (consuming both paths and mapping destination to `added`).
     - Normalize paths to repo-relative POSIX form, exclude any entry whose `path` or `from_path` matches `exclude_paths` (the plan's pending and executed `.md` paths) or `is_own_meta_log_path(..., plan_rel, plan_id=plan_id)`, and sort deterministically by `path`.
   - Call `_compute_finalize_changed_paths` in `finalize_precheck` (storing the structured list in `evidence["finalize_changed_paths"]` and failing closed if missing/invalid) so preview and `--apply` agree and no partial event is written on error.
   - Add helper `_collect_prior_turn_seqs(meta_log_path: Optional[Path]) -> List[int]` reading `<records_root>/meta/<plan_id>.jsonl` directly line-by-line via `json.loads` (no `.aw/state/index.db` access, avoiding cross-worktree cache scans inside `_finalize_transaction`) and returning strictly sorted unique `seq` integers for any `op == "turn"` events (`[]` when the file is absent or none exist).
   - Update `_build_finalize_transition_inputs` (called from both the non-git/companion-lane-staged and coordinator-worktree branches in `_finalize_transaction` with `plan_text=original_bytes`, `plan_path`, `plan_state`, `meta_log_path`, `verifier_verdict`, `decided_by`, and `decision`) to preserve `evidence["finalize_scope_fields"] = scope_fields`, extract items from `original_bytes` using `artifact_meta.extract_plan_items_from_text`, project each extracted row into the exact closed-key `op: finalize` item schema enforced by `42buh-dik66` (`execution`: `{"item_id", "item_kind", "execution_state"}`, falling back to `"pending"` only if a legacy plan leaves state empty; `validation`: `{"item_id", "item_kind", "validates", "result", "verification"}` with `verification = {"evidence_present": ..., "evidence_digest": ..., "verifier_verdict": verifier_verdict, "decided_by": decided_by, "decision": decision}`, stripping `ordinal` and cross-kind `None` keys and storing zero evidence prose), and emit `extra_events = [{"op": "finalize", "changed_paths": ..., "scope_result": ..., "out_of_scope_paths": ..., "widened_paths": ..., "items": ..., "turns": ...}]` for every finalized plan (`evidence.get("transition") != "orchestrator-rollup"`).
   - Add keyword parameters `verifier_verdict: str = "not-checked"`, `decided_by: str = "human"`, `decision: str = "verified"` to `finalize(...)` and `_finalize_transaction(...)`, validating them against `artifact_meta` constants (`FINALIZE_VERIFIER_VERDICTS`, `FINALIZE_DECIDED_BY`, `FINALIZE_DECISIONS`) and returning `EXIT_CANNOT_RUN` (exit 2) before any mutation on invalid values.
2. **CLI flags and command surface (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/ipd_lifecycle.py`):**
   - Add `--verifier-verdict`, `--decided-by`, and `--decision` (with `choices` matching `artifact_meta` constants and hand-finalize defaults) to `p_ipd_finalize` in `cli.py`, wire them in `ipd_lifecycle.run_finalize`, and list them in `command_surface.py`'s `ipd finalize` declaration.
3. **Preliminary hook acceptance (`agent_workflows/hooks/executed_transition_gate.py`):**
   - In `_log_executed_append_verdict`, return `(True, "finalize append")` when `any(e.get("op") == "finalize" for e in evs)` (keeping the existing legacy branch temporarily until child `34piy-cog36` removes it together with the gate test updates).
4. **Tests (`tests/test_writers_obligations.py`, `tests/test_ipd_finalize_record.py`):**
   - Update `tests/test_writers_obligations.py` and add comprehensive `tests/test_ipd_finalize_record.py` covering `AC-01`, `AC-02`, and `AC-09`.

## Deferred / out of scope (with reason)

- Passing attempt-level verifier verdicts from `runner_shared.py` and the four host wrappers (`oc`, `agy`, `codex`, `kiro`) into `aw ipd finalize`: owned by child `78han-nah62`.
  - Carrier: 78han-nah62
- Writer refusal of new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` (`R-10`) and removing the legacy `op: set` branch / enforcing orchestrator-only rollup in `executed_transition_gate.py` (`R-09`): owned by child `34piy-cog36`.
  - Carrier: 43qug-wox10
- `evidence-changed-after-finalize` check in `aw check meta`: owned by child `40nex-vig96`.
  - Carrier: 40nex-vig96
- Clone-safe CLI query flags and documentation updates: owned by child `87fux-now67`.
  - Carrier: 87fux-now67

## Scope check

- Over-scope: none. Touches only `ipd_lifecycle.py`, `executed_transition_gate.py`, `cli.py`, `command_surface.py`, and two test files (6 total `scope_paths`).
- Under-scope: none. Every `aw ipd finalize` emission requirement from `R-01`, `R-02`, `AC-01`, and `AC-02` is implemented and tested here; runner driver plumbing and writer/hook tightening are cleanly handed to children `78han-nah62` and `34piy-cog36`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_ipd_finalize_record.py tests/test_writers_obligations.py tests/test_writers_scope_fields.py tests/test_scope_exceeded.py tests/test_ipd_lifecycle_cli.py tests/test_command_surface_declarations.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_executed_transition_gate_e2e.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/hooks/executed_transition_gate.py agent_workflows/cli.py agent_workflows/command_surface.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `34yef-mak44` governs this plan; no spec amendment is needed.
- `aw ipd finalize --help` is updated in this plan; user-facing guide and records documentation updates (`R-11` / `AC-10`) are owned by child `87fux-now67`.

## Open questions

No open questions. Per specification `34yef-mak44` Section 2.2 N5 and Section 8 delegated choice (1), this Set keeps attempt-level verifier output and copies it to each V-item via the new optional `aw ipd finalize` verification flags.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_ipd_finalize_record.py` output proving (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-09`) `aw ipd finalize` appends `op: finalize` in the same `append` as `transition -> executed` for both child and hand-finalized orchestrator plans, records rename `from_path` and excludes the plan `.md` and meta log, refuses missing receipt or invalid base commit, preserves `retire_orchestrator` without `op: finalize`, captures uncommitted `Observed evidence` edits into closed-key `items[]`, rejects tainted `--scope-reason` values, and stores zero `Observed evidence` prose in `.jsonl`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_ipd_finalize_record.py
    Using --randomly-seed=1501662030
    collected 23 items
    tests/test_ipd_finalize_record.py .......................                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    23 passed in 5.72s
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `aw ipd finalize --help` excerpt (`34yef-mak44 AC-10`) showing `--verifier-verdict`, `--decided-by`, and `--decision`, plus `python3 -m pytest -o addopts="" tests/test_ipd_finalize_record.py tests/test_ipd_lifecycle_cli.py tests/test_command_surface_declarations.py` output (`34yef-mak44 AC-02`) proving default hand-finalize values, explicit flag propagation, invalid-value refusal (exit 2 before mutation), and CLI command-surface conformance.
  - Observed evidence:
    ```text
    $ aw ipd finalize --help (excerpt)
      --verifier-verdict {agrees,disagrees,not-checked,unrecognized}
                            Verifier agreement verdict recorded on each V-item in
                            the op: finalize event (default: not-checked).
      --decided-by {driver,verifier,human}
                            Authority that decided each V-item verification
                            outcome in the op: finalize event (default: human).
      --decision {verified,refused,accepted-with-override}
                            Verification decision recorded on each V-item in the
                            op: finalize event (default: verified).

    $ python3 -m pytest -o addopts="" tests/test_ipd_finalize_record.py tests/test_ipd_lifecycle_cli.py tests/test_command_surface_declarations.py
    Using --randomly-seed=277367100
    collected 98 items
    tests/test_ipd_lifecycle_cli.py ...                                      [  3%]
    tests/test_command_surface_declarations.py ..                            [  5%]
    tests/test_ipd_finalize_record.py .......................                [ 28%]
    tests/test_ipd_lifecycle_cli.py ........................................ [ 69%]
    ..............................                                           [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    98 passed in 29.62s
    (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_ipd_finalize_record.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_executed_transition_gate_e2e.py` output proving (`34yef-mak44 AC-01`) `executed_transition_gate` accepts staged `op: finalize` commits.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_ipd_finalize_record.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_executed_transition_gate_e2e.py
    Using --randomly-seed=1546773814
    collected 37 items
    tests/test_ipd_finalize_record.py .......................                [ 62%]
    tests/test_executed_transition_gate_e2e.py .......                       [ 81%]
    tests/test_cutover_log_lifecycle_and_hooks.py .......                    [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    37 passed in 12.88s
    (exit 0)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_writers_obligations.py tests/test_writers_scope_fields.py tests/test_scope_exceeded.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_writers_obligations.py tests/test_writers_scope_fields.py tests/test_scope_exceeded.py
    Using --randomly-seed=3644357684
    collected 57 items
    tests/test_scope_exceeded.py .......                                     [ 12%]
    tests/test_writers_scope_fields.py .................................     [ 70%]
    tests/test_writers_obligations.py .................                      [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    57 passed in 7.00s
    (exit 0)

    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py
    Using --randomly-seed=2336995346
    collected 63 items
    tests/test_artifact_meta_finalize.py ................................... [ 55%]
    ............................                                             [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    63 passed in 2.03s
    (exit 0)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest` (bare core suite), `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/hooks/executed_transition_gate.py agent_workflows/cli.py agent_workflows/command_surface.py`, `aw check --agent`, and `aw check meta --agent` outputs all passing with zero errors (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-09`).
  - Observed evidence:
    ```text
    $ python3 -m pytest
    NOTE: 12387 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3960 passed, 1 skipped, 7 warnings in 27.05s
    (exit 0)

    $ python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/hooks/executed_transition_gate.py agent_workflows/cli.py agent_workflows/command_surface.py
    Success: no issues found in 4 source files
    (exit 0)

    $ python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/hooks/executed_transition_gate.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/artifact_meta.py
    Success: no issues found in 5 source files
    (exit 0)

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],"next":"aw ipd board"}
    (exit 0)

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4260,"counts_by_rule":{},"not_applicable":[]}
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 40tan-yut50 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/ipd_lifecycle.py`, `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_writers_obligations.py`, and `tests/test_ipd_finalize_record.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 40tan-yut50 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 40tan-yut50 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

---
id: 56cuq-wur40
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/56cuq-wur40.jsonl; use `aw show 56cuq-wur40`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add post-review-sweep orchestrator coverage reconciliation and summary reporting

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Deliver the second child Implementation Plan Document (IPD) of Set `orchcovfix` for backlog item `72keg-cuc75`, building on executed Order 01 (`78xey-pud52`). Reconcile parent orchestrator coverage records automatically after review sweeps in `agent_workflows/runner_shared.py` whenever coverage-relevant orchestrator text changed. Render one deduplicated `aw ipd coverage <id6>` next-step block in `agent_workflows/render_stream.py` whenever automatic refresh cannot complete. Verify end-to-end sweep recovery and preserved retirement and status-advancement gates with behavioral tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Post-review-sweep orchestrator coverage reconciliation

- [x] E-01 In `agent_workflows/runner_shared.py`, add proposed helper `reconcile_post_sweep_orchestrator_coverage` and call it in `run_queue_core` immediately after `retire_review_sweep_lane` and before `_write_report`.
  - Depends on: none
  - Expected outcome: `reconcile_post_sweep_orchestrator_coverage` inspects landed review items in `state["queue"]`, collects distinct touched Set IDs, and queries `orchestrator_readiness.find_stale_orchestrators_in_sets` (added by `78xey-pud52`). When no parent orchestrator is stale (`CODE_COVERAGE_STALE`), zero model probes run and zero warnings are recorded. When a parent orchestrator became stale, `reconcile_post_sweep_orchestrator_coverage` calls `orchestrator_readiness.review_readiness(..., ask=True)` with the run's resolved host and `frozen_retry_budget(state)`. If coverage passes and saves cleanly (`cached` or `written and (committed or suppress_commit)`), it records the refresh in `state["post_sweep_refreshed_orchestrators"]` and appends a timestamped `events.jsonl` event (`"at": utc_now()`, `"event": "post-sweep-orchestrator-coverage"`, `"outcome": "refreshed"`). Otherwise (probe failure, uncovered obligations, write/commit error, or unreachable host), it never aborts the completed sweep; instead it records a deduplicated entry with a single-line path-redacted `reason` (via `_redact_absolute_paths`) in `state["post_sweep_stale_orchestrators"]` (`id6`, `setid`, `codes`, `reason`, `command`) and appends a timestamped `events.jsonl` event (`"at": utc_now()`, `"outcome": "needs-coverage"`). `run_queue_core` calls `reconcile_post_sweep_orchestrator_coverage` inside `contextlib.suppress(Exception)` after `retire_review_sweep_lane` and reloads `state` before `_write_report`. `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py` exit `0`.
  - Execution state: performed

### Task group 2: Run-summary post-sweep next-step block

- [x] E-02 In `agent_workflows/render_stream.py`, add proposed pure helper `format_stale_orchestrator_coverage_block` and call it inside `render_run_summary_table` immediately after `format_generated_next_actions_summary_block`.
  - Depends on: E-01
  - Expected outcome: `format_stale_orchestrator_coverage_block` reads `state.get("post_sweep_stale_orchestrators") or []`, deduplicates entries by `id6` preserving order, and returns `[]` when empty so unaffected run summaries stay byte-identical. When non-empty, it renders one header (`Post-sweep orchestrator coverage refresh required:`), one concise bullet per unique orchestrator naming `id6`, `setid`, single-line path-redacted reason (via `_redact_absolute_paths`), and `aw ipd coverage <id6>`, and one trailing `Next: aw ipd coverage <ids...>` command line combining multiple IDs when two or more orchestrators remain stale. `python3 -m ruff check --select F agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/render_stream.py` exit `0`.
  - Execution state: performed

### Task group 3: End-to-end behavioral tests and cross-child validation

- [x] E-03 Create new behavioral test module `tests/test_orchestrator_stale_coverage_sweep.py` covering preserved retirement and status-advancement gating, zero-probe clean sweeps, automatic post-sweep refresh, and fallback deduplicated summary reporting.
  - Depends on: E-01, E-02
  - Expected outcome: Behavioral tests in `tests/test_orchestrator_stale_coverage_sweep.py` verify five scenarios using injected `runner` spawn callbacks (`(argv, cwd, timeout) -> (exit_code, stdout, stderr)`) or `asker` callbacks (`(state, excerpt, *, host, repo, runner=None) -> (PROBE_ANSWER_*, detail, quotes)`): (a) `dispatch_orchestrator_item` still refuses retirement (`ORCH_REASON_FINALIZE_REFUSED`) when coverage is stale and the retirement-time probe fails or cannot ask; (b) `aw ipd set reviewed` and `aw ipd set approved` on an orchestrator with stale coverage still exit non-zero; (c) `reconcile_post_sweep_orchestrator_coverage` performs zero probe calls and writes no `post_sweep_stale_orchestrators` when a child review did not change coverage-relevant orchestrator text (leaving `render_run_summary_table` output unchanged); (d) `reconcile_post_sweep_orchestrator_coverage` automatically refreshes and writes a current `Coverage: pass` record when a child review edited the orchestrator's `## Child IPDs` table and an injected `runner` returns `(0, runner_shared.PROBE_SENTINEL_NO_EXECUTIONS, "")` (or an injected `asker` returns `(runner_shared.PROBE_ANSWER_NO_EXECUTIONS, "clean", ())`), recording `post_sweep_refreshed_orchestrators` and leaving `post_sweep_stale_orchestrators` empty; and (e) `reconcile_post_sweep_orchestrator_coverage` records deduplicated `post_sweep_stale_orchestrators` with redacted paths and `render_run_summary_table` renders one explicit next-step block naming `aw ipd coverage <id6>` (plus one combined command for multiple orchestrators) when an injected `runner` simulates an unavailable host (`(runner_shared._PROBE_SPAWN_FAIL_EXIT, "", "spawn failed")`) or returns uncovered obligations (`(0, f"{runner_shared.PROBE_SENTINEL_EXECUTIONS}\nQUOTE: <verbatim excerpt>", "")`, or equivalent `asker` returning `PROBE_ANSWER_COULD_NOT_ASK` / `PROBE_ANSWER_EXECUTIONS`). All assertions check observable behavior only (zero source-code inspection). `python3 -m pytest tests/test_orchestrator_stale_coverage_sweep.py` exits `0`.
  - Execution state: performed

- [x] E-04 Run static checks, targeted cross-child tests across Orders 01 and 02, bare full repository test suite, and repository integrity gates.
  - Depends on: E-03
  - Expected outcome: `python3 -m ruff check --select F`, `python3 -m mypy`, targeted `pytest` over `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`, and `tests/test_orchestrator_stale_coverage_sweep.py`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` all exit `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared sweep retirement and summary path across all four hosts**: All four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`) execute through `agent_workflows/runner_shared.py::run_queue_core`, which calls `retire_review_sweep_lane`, `reclaim_run_lanes`, `_write_report`, and `render_stream.render_run_summary_table`. Wiring reconciliation in `run_queue_core` and rendering in `render_run_summary_table` covers every host identically.
- **Why child review sweeps leave parent coverage stale**: During a child review turn (`kind != "orchestrator"`), `runner_shared.handle_review_orchestrator_readiness` returns early (`evaluated=False`), and `runner_shared.check_review_lane_artifacts` runs text-only `ipd_lint.lint_text(..., checkpoint="author")` without `_merge_orchestrator_readiness`. When a child review edits the parent orchestrator's `## Child IPDs` table (or allowlisted prose hashed by `runner_shared.probe_cache_digest`), the edit integrates onto `main` with a stale `coverage_fingerprint`.
- **Dependency on Order 01 (`78xey-pud52`)**: `reconcile_post_sweep_orchestrator_coverage` calls `agent_workflows/orchestrator_readiness.py::find_stale_orchestrators_in_sets` introduced in `78xey-pud52`. This plan therefore declares `Item-Dependencies: executed:78xey-pud52`.
- **Pure summary renderer rule**: `agent_workflows/render_stream.py::render_run_summary_table` stays a pure function of `state` and `run_dir` without spawning subprocesses or importing runner orchestration loops. `format_stale_orchestrator_coverage_block` reads only `state.get("post_sweep_stale_orchestrators")` and redacts absolute paths via `_redact_absolute_paths`.
- **Behavioral testing rule**: Tests assert on observable outcomes (return dicts, persisted `state.json` and `events.jsonl`, coverage records, rendered summary strings, exit codes) and never inspect source code via `inspect`, `ast`, regex, or line counting.

## Findings

| ID | Location | Observation | Impact |
|---|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::handle_review_orchestrator_readiness`, `check_review_lane_artifacts`, `run_queue_core` | Child review turns do not re-evaluate parent orchestrator coverage on landing, and `run_queue_core` retires the review sweep lane without checking whether any touched Set's parent orchestrator now has `CODE_COVERAGE_STALE`. | Review sweeps that update a parent orchestrator's `## Child IPDs` table silently leave the orchestrator stale, surprising operators on the next run or status transition. |
| F-02 | `agent_workflows/render_stream.py::render_run_summary_table` | Run summaries render diagnostics, stranded work, and generated next actions, but have no section surfacing parent orchestrators whose post-sweep coverage refresh could not complete. | When a model host is unreachable or coverage finds uncovered obligations after a review sweep, the operator has no single deduplicated `aw ipd coverage <id6>` next step in the run summary. |

## Proposed changes (ordered, validatable)

The flowchart below specifies the post-review-sweep coverage reconciliation and run-summary reporting workflow.

```mermaid
flowchart TD
    A["Review sweep integrates review turn(s) in run_queue_core"] --> B["After retire_review_sweep_lane, collect distinct Set IDs from landed reviews"]
    B --> C["orchestrator_readiness.find_stale_orchestrators_in_sets(repo, setids)"]
    C --> D{"Any parent orchestrator has CODE_COVERAGE_STALE?"}
    D -->|No| E["Zero model calls; render unchanged run summary"]
    D -->|Yes| F["Call orchestrator_readiness.review_readiness(..., ask=True)"]
    F --> G{"Coverage passes and record saved cleanly?"}
    G -->|Yes| H["Record in state.post_sweep_refreshed_orchestrators and events.jsonl"]
    G -->|No| I["Record deduplicated entry in state.post_sweep_stale_orchestrators and events.jsonl"]
    I --> J["render_run_summary_table prints one next-step block naming aw ipd coverage <id6>"]
```

### 1. Post-review-sweep coverage reconciliation in `agent_workflows/runner_shared.py` (`E-01`)

1. Add proposed public function `reconcile_post_sweep_orchestrator_coverage(repo: Path, run_dir: Path, state: dict[str, Any], *, host: str, save_state: Callable[[Path, dict[str, Any]], None], append_jsonl: Callable[..., Any], asker: Any = None, runner: Any = None, suppress_commit: bool = False) -> dict[str, list[dict[str, Any]]]`:
   - Collect landed review items from `state.get("queue") or []`: entries where `isinstance(item, Mapping)` and either `item.get("review_integrated") is True`, or (`item.get("action") == "review"` and `str(item.get("status") or "").strip().lower() in ("reviewed", "approved", "auto-approved")` and `not item.get("review_integration_refusal")`).
   - Collect distinct non-empty Set IDs from those items via `str(item.get("setid") or item.get("set") or "").strip()`. When any landed review item has a non-empty `id6` without `setid`/`set`, lazily resolve its Set ID from `orchestrator_readiness.resolve_all_set_memberships(repo)`.
   - If no Set IDs were collected, return `{"refreshed": [], "stale": []}` without mutating `state` or invoking any model host.
   - Call `stale_orchs = orchestrator_readiness.find_stale_orchestrators_in_sets(repo, touched_setids)`.
   - If `not stale_orchs`, clear any prior `state.pop("post_sweep_stale_orchestrators", None)` only if present (saving state only if modified) and return `{"refreshed": [], "stale": []}` with zero model probes.
   - Initialize `refreshed: list[dict[str, Any]] = []`, `stale: list[dict[str, Any]] = []`, and `seen_stale: set[str] = set()`.
   - Determine `events_path = run_dir / "events.jsonl"` and `budget = frozen_retry_budget(state)`.
   - For each `(orch_id6, setid, orch_path, _initial_res)` in `stale_orchs`:
     - Invoke `orchestrator_readiness.review_readiness(repo, orch_path, ask=True, state=state, host=host, retry_budget=budget, asker=asker, runner=runner, suppress_commit=suppress_commit)` inside `try ... except Exception as exc:` so any unexpected probe error degrades into a `needs-coverage` record instead of crashing a completed sweep.
     - On success, compute `cond4_findings = [f for f in res.findings if f.code in orchestrator_readiness.CONDITION_4_CODES]` and `saved_ok = bool(res.cached or (res.written and (res.committed or suppress_commit)))`.
     - If `not cond4_findings and saved_ok`:
       - Append `{"id6": orch_id6, "setid": setid, "committed": bool(res.committed), "cached": bool(res.cached)}` to `refreshed`.
       - Emit `append_jsonl(events_path, {"at": utc_now(), "event": "post-sweep-orchestrator-coverage", "outcome": "refreshed", "id6": orch_id6, "setid": setid, "committed": bool(res.committed)})`.
     - Else (or on caught exception):
       - Compute `codes = [f.code for f in cond4_findings] or ([orchestrator_readiness.CODE_COVERAGE_NOT_WRITTEN] if not saved_ok else [orchestrator_readiness.CODE_COVERAGE_STALE])` (or `["coverage-refresh-error"]` on exception), deduplicating in order.
       - Build a concise single-line `raw_reason` from `res.write_detail` (when `not saved_ok` and `res.write_detail` is non-empty), `cond4_findings[0].detail` (when non-empty), `str(exc)` (on exception), or `"coverage record is stale"`, then sanitize via `reason = _redact_absolute_paths(" ".join(raw_reason.split())).strip()` so no absolute path is persisted into `state.json` or `events.jsonl`.
       - If `orch_id6 not in seen_stale`:
         - Add `orch_id6` to `seen_stale`.
         - Append `{"id6": orch_id6, "setid": setid, "codes": codes, "reason": reason, "command": f"aw ipd coverage {orch_id6}"}` to `stale`.
       - Emit `append_jsonl(events_path, {"at": utc_now(), "event": "post-sweep-orchestrator-coverage", "outcome": "needs-coverage", "id6": orch_id6, "setid": setid, "codes": codes, "detail": reason})`.
   - Persist results into `state`:
     - If `refreshed`, set `state["post_sweep_refreshed_orchestrators"] = refreshed`.
     - If `stale`, set `state["post_sweep_stale_orchestrators"] = stale`; else `state.pop("post_sweep_stale_orchestrators", None)`.
     - Call `save_state(run_dir, state)`.
   - Return `{"refreshed": refreshed, "stale": stale}`.
2. In `runner_shared.py::run_queue_core`, immediately after the `retire_review_sweep_lane(...)` block (and before `reclaim_run_lanes` / `_write_report(run_dir, state)`):
   - Wrap a call to `reconcile_post_sweep_orchestrator_coverage(Path(state["repo"]), run_dir, state, host=binding.host_key, save_state=_save_state, append_jsonl=_append_jsonl)` in `with contextlib.suppress(Exception):` and reload `state = _load_state(run_dir)`.

### 2. Post-sweep next-step summary block in `agent_workflows/render_stream.py` (`E-02`)

1. Add proposed pure helper `format_stale_orchestrator_coverage_block(state: Mapping[str, Any], *, bold: str = "", yellow: str = "", reset: str = "") -> list[str]`:
   - Read `raw_entries = state.get("post_sweep_stale_orchestrators") or []`.
   - Iterate `raw_entries`, skipping non-mappings or empty `id6`, and deduplicate by `id6` preserving first-seen order.
   - If the deduplicated list is empty, return `[]`.
   - Build `lines`:
     - `""`
     - `f"{bold}Post-sweep orchestrator coverage refresh required:{reset}"`
     - For each entry, extract `id6`, `setid`, `reason = _redact_absolute_paths(str(entry.get("reason") or "coverage record is stale")).strip()`, and `cmd = str(entry.get("command") or f"aw ipd coverage {id6}")`, and append one concise bullet:
       `f"  • {id6} (set {setid}): {reason} -> {cmd}"` (omitting `(set ...)` if `setid` is empty).
     - Append one single-command next-step line:
       - If one unique orchestrator: `f"  Next: {yellow}aw ipd coverage {unique_ids[0]}{reset}"`
       - If two or more unique orchestrators: `f"  Next: {yellow}aw ipd coverage {' '.join(unique_ids)}{reset}"`
   - Return `lines`.
2. In `render_stream.py::render_run_summary_table`, immediately after `lines.extend(format_generated_next_actions_summary_block(...))` and before `return "\n".join(lines)`:
   - Call `lines.extend(format_stale_orchestrator_coverage_block(state, bold=c_bold, yellow=c_yellow, reset=c_reset))`.

### 3. Behavioral end-to-end test module `tests/test_orchestrator_stale_coverage_sweep.py` (`E-03`)

Create `tests/test_orchestrator_stale_coverage_sweep.py` with behavioral tests using temporary git-initialized repositories and injected `runner` (`(argv, cwd, timeout) -> (exit_code, stdout, stderr)`) or `asker` (`(state, excerpt, *, host, repo, runner=None) -> (answer, detail, quotes)`) callbacks (no live model calls, no network access):

1. **Retirement gate preserved**: Verify `runner_shared.dispatch_orchestrator_item` still refuses orchestrator retirement (`ORCH_REASON_FINALIZE_REFUSED`) when the orchestrator's coverage is stale and the retirement-time probe fails or cannot reach a model host.
2. **Status-advancement gate preserved**: Verify `aw ipd set reviewed` and `aw ipd set approved` on a stale orchestrator still exit non-zero and leave the plan status unchanged.
3. **Zero probes on unchanged orchestrator**: Verify `reconcile_post_sweep_orchestrator_coverage` invokes the injected `runner`/`asker` `0` times, records no `post_sweep_stale_orchestrators`, and leaves `render_run_summary_table` output free of stale-coverage warnings when a child review landed without changing coverage-relevant orchestrator text.
4. **Automatic refresh on stale orchestrator**: Verify that after a child review edits the parent orchestrator's `## Child IPDs` table (invalidating `coverage_fingerprint`), `reconcile_post_sweep_orchestrator_coverage` with an injected `runner` returning `(0, runner_shared.PROBE_SENTINEL_NO_EXECUTIONS, "")` (or an `asker` returning `(runner_shared.PROBE_ANSWER_NO_EXECUTIONS, "clean", ())`) writes a current `Coverage: pass` record with the updated fingerprint, populates `state["post_sweep_refreshed_orchestrators"]`, leaves `state` without `post_sweep_stale_orchestrators`, appends a timestamped `refreshed` event to `events.jsonl`, and leaves `render_run_summary_table` free of stale warnings.
5. **Fallback next-step block on outage or uncovered findings**: Verify that when an injected `runner` simulates an unavailable model host (`(runner_shared._PROBE_SPAWN_FAIL_EXIT, "", "spawn failed")`) or returns uncovered obligations (`(0, f"{runner_shared.PROBE_SENTINEL_EXECUTIONS}\nQUOTE: <verbatim excerpt>", "")`, or equivalent `asker` returning `PROBE_ANSWER_COULD_NOT_ASK` / `PROBE_ANSWER_EXECUTIONS`), `reconcile_post_sweep_orchestrator_coverage` does not raise, records one deduplicated entry per orchestrator with redacted paths in `state["post_sweep_stale_orchestrators"]` and a timestamped `needs-coverage` event in `events.jsonl`, and `render_run_summary_table` prints one `Post-sweep orchestrator coverage refresh required:` block naming `aw ipd coverage <id6>` (plus one combined `aw ipd coverage <id1> <id2>` line when two orchestrators remain stale), with absolute paths redacted.

## Deferred / out of scope (with reason)

- Stale-coverage diagnostic helpers in `agent_workflows/orchestrator_readiness.py` and unfinished-set deferral in `runner_shared.py::enforce_freeze_time_refusal`: owned by prerequisite Order 01 (`78xey-pud52`).
  - Carrier: 78xey-pud52
  - Carrier-Evidence: .aw/records/plans/executed/20261209-orchcovfix-01-78xey-pud52-add-stale-coverage-diagnostic-helpers-and-defer-code-coverag.ipd.md
- `aw attention` plan-kind filtering (`--kind`/`--plan-role`, `--not-kind`/`--not-plan-role`, `Item.plan_role`, `attention.SCHEMA_VERSION = 7`): owned by independent sibling Order 03 (`42zug-gey60`).
  - Carrier: 42zug-gey60
  - Carrier-Evidence: .aw/records/plans/executed/20261209-orchcovfix-03-42zug-gey60-expose-item-plan-role-and-add-plan-kind-filtering-to-aw-atte.ipd.md

## Scope check

- Over-scope: none. Every path in `Scope-Paths` (`agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `tests/test_orchestrator_stale_coverage_sweep.py`) directly implements or verifies post-review-sweep coverage reconciliation and summary reporting.
- Under-scope: none. Because all four host drivers (`oc`, `agy`, `codex`, `kiro`) execute through `runner_shared.run_queue_core` and render via `render_stream.render_run_summary_table`, no per-host wrapper edits are needed.

## Required tests / validation

- Static lint on all modified and new files:
  `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/render_stream.py tests/test_orchestrator_stale_coverage_sweep.py` (expect exit `0`, `All checks passed!`).
- Static type check on all modified source modules:
  `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/render_stream.py` (expect exit `0`, `Success: no issues found in 2 source files`).
- Targeted cross-child behavioral test suites (Orders 01 + 02 combined):
  `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py` (expect exit `0`).
- Full repository test suite (bare invocation):
  `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from the core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository integrity gates:
  `aw check meta` (expect exit `0`) and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A for external docs in this child plan. `format_stale_orchestrator_coverage_block` is additive on `render_run_summary_table` and emits `[]` for runs with no post-sweep stale orchestrators, preserving byte-identical output for unaffected runs. Command-line interface (CLI) output contract updates belong to sibling Order 03 (`42zug-gey60`).

## Open questions

### OQ-01: Should post-review-sweep coverage reconciliation auto-refresh stale parent orchestrators or only print a recovery hint?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Attempt automatic refresh via `orchestrator_readiness.review_readiness(..., ask=True)` first after `retire_review_sweep_lane`. Fall back to recording one deduplicated post-sweep next-step block naming `aw ipd coverage <id6>` in `render_run_summary_table` whenever a model host is unavailable, refresh fails, commit cannot land cleanly, or uncovered work is reported. Backlog item `72keg-cuc75` acceptance criterion 1 permits either automatic refresh or a single explicit post-sweep next step. Combining automatic refresh with a clean fallback handles both online sweeps (zero manual follow-up) and offline, dirty, or uncovered cases (one explicit recovery command) without ever aborting a completed review sweep.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` showing `reconcile_post_sweep_orchestrator_coverage` and its call in `run_queue_core` after `retire_review_sweep_lane`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py`.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/runner_shared.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/runner_shared.py` -> exit `0`: `Success: no issues found in 1 source file`
    - `git diff agent_workflows/runner_shared.py`:
      ```diff
      diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
      index e4fcb8c6f..238a1e289 100644
      --- a/agent_workflows/runner_shared.py
      +++ b/agent_workflows/runner_shared.py
      @@ -5080,6 +5080,208 @@ def retire_review_sweep_lane(
           return record


      +def reconcile_post_sweep_orchestrator_coverage(
      +    repo: Path,
      +    run_dir: Path,
      +    state: dict[str, Any],
      +    *,
      +    host: str,
      +    save_state: Callable[[Path, dict[str, Any]], None],
      +    append_jsonl: Callable[..., Any],
      +    asker: Any = None,
      +    runner: Any = None,
      +    suppress_commit: bool = False,
      +) -> dict[str, list[dict[str, Any]]]:
      +    """Reconcile stale parent orchestrator coverage records after landed review sweeps.
      +
      +    Inspects landed review items in ``state["queue"]``, collects distinct touched Set IDs,
      +    and queries ``orchestrator_readiness.find_stale_orchestrators_in_sets``. When no parent
      +    orchestrator is stale (``CODE_COVERAGE_STALE``), zero model probes run. When a parent
      +    orchestrator became stale, attempts automatic refresh via
      +    ``orchestrator_readiness.review_readiness(..., ask=True)`` and records either a refresh
      +    or a deduplicated ``post_sweep_stale_orchestrators`` entry without aborting the sweep.
      +    """
      +    from agent_workflows import orchestrator_readiness as _orch_readiness
      +
      +    repo_path = Path(repo)
      +    touched_setids: list[str] = []
      +    seen_setids: set[str] = set()
      +    missing_setid_ids: list[str] = []
      +
      +    for item in state.get("queue") or []:
      +        if not isinstance(item, Mapping):
      +            continue
      +        is_landed_review = item.get("review_integrated") is True or (
      +            item.get("action") == "review"
      +            and str(item.get("status") or "").strip().lower()
      +            in ("reviewed", "approved", "auto-approved")
      +            and not item.get("review_integration_refusal")
      +        )
      +        if not is_landed_review:
      +            continue
      +        setid = str(item.get("setid") or item.get("set") or "").strip()
      +        if setid:
      +            if setid not in seen_setids:
      +                seen_setids.add(setid)
      +                touched_setids.append(setid)
      +        else:
      +            item_id6 = str(item.get("id6") or "").strip()
      +            if item_id6:
      +                missing_setid_ids.append(item_id6)
      +
      +    if missing_setid_ids:
      +        memberships = _orch_readiness.resolve_all_set_memberships(repo_path)
      +        id6_to_setid: dict[str, str] = {}
      +        for sid, membership in memberships.items():
      +            if membership.orchestrator is not None and membership.orchestrator.id6:
      +                id6_to_setid[membership.orchestrator.id6] = sid
      +            for child in membership.children:
      +                if child.id6:
      +                    id6_to_setid[child.id6] = sid
      +        for item_id6 in missing_setid_ids:
      +            resolved_sid = id6_to_setid.get(item_id6, "")
      +            if resolved_sid and resolved_sid not in seen_setids:
      +                seen_setids.add(resolved_sid)
      +                touched_setids.append(resolved_sid)
      +
      +    if not touched_setids:
      +        return {"refreshed": [], "stale": []}
      +
      +    stale_orchs = _orch_readiness.find_stale_orchestrators_in_sets(
      +        repo_path, touched_setids
      +    )
      +    if not stale_orchs:
      +        if "post_sweep_stale_orchestrators" in state:
      +            state.pop("post_sweep_stale_orchestrators", None)
      +            save_state(run_dir, state)
      +        return {"refreshed": [], "stale": []}
      +
      +    refreshed: list[dict[str, Any]] = []
      +    stale: list[dict[str, Any]] = []
      +    seen_stale: set[str] = set()
      +    events_path = run_dir / "events.jsonl"
      +    budget = frozen_retry_budget(state)
      +
      +    for orch_id6, setid, orch_path, _initial_res in stale_orchs:
      +        try:
      +            res = _orch_readiness.review_readiness(
      +                repo_path,
      +                orch_path,
      +                ask=True,
      +                state=state,
      +                host=host,
      +                retry_budget=budget,
      +                asker=asker,
      +                runner=runner,
      +                suppress_commit=suppress_commit,
      +            )
      +        except Exception as exc:
      +            codes = ["coverage-refresh-error"]
      +            raw_reason = str(exc) or "coverage record is stale"
      +            reason = (
      +                _redact_absolute_paths(" ".join(raw_reason.split())).strip()
      +                or "coverage record is stale"
      +            )
      +            if orch_id6 not in seen_stale:
      +                seen_stale.add(orch_id6)
      +                stale.append(
      +                    {
      +                        "id6": orch_id6,
      +                        "setid": setid,
      +                        "codes": codes,
      +                        "reason": reason,
      +                        "command": f"aw ipd coverage {orch_id6}",
      +                    }
      +                )
      +            append_jsonl(
      +                events_path,
      +                {
      +                    "at": utc_now(),
      +                    "event": "post-sweep-orchestrator-coverage",
      +                    "outcome": "needs-coverage",
      +                    "id6": orch_id6,
      +                    "setid": setid,
      +                    "codes": codes,
      +                    "detail": reason,
      +                },
      +            )
      +            continue
      +
      +        cond4_findings = [
      +            f for f in res.findings if f.code in _orch_readiness.CONDITION_4_CODES
      +        ]
      +        saved_ok = bool(res.cached or (res.written and (res.committed or suppress_commit)))
      +        if not cond4_findings and saved_ok:
      +            refreshed.append(
      +                {
      +                    "id6": orch_id6,
      +                    "setid": setid,
      +                    "committed": bool(res.committed),
      +                    "cached": bool(res.cached),
      +                }
      +            )
      +            append_jsonl(
      +                events_path,
      +                {
      +                    "at": utc_now(),
      +                    "event": "post-sweep-orchestrator-coverage",
      +                    "outcome": "refreshed",
      +                    "id6": orch_id6,
      +                    "setid": setid,
      +                    "committed": bool(res.committed),
      +                },
      +            )
      +        else:
      +            raw_codes = [f.code for f in cond4_findings] or (
      +                [_orch_readiness.CODE_COVERAGE_NOT_WRITTEN]
      +                if not saved_ok
      +                else [_orch_readiness.CODE_COVERAGE_STALE]
      +            )
      +            codes = list(dict.fromkeys(raw_codes))
      +            if not saved_ok and res.write_detail:
      +                raw_reason = str(res.write_detail)
      +            elif cond4_findings and cond4_findings[0].detail:
      +                raw_reason = str(cond4_findings[0].detail)
      +            else:
      +                raw_reason = "coverage record is stale"
      +            reason = (
      +                _redact_absolute_paths(" ".join(raw_reason.split())).strip()
      +                or "coverage record is stale"
      +            )
      +            if orch_id6 not in seen_stale:
      +                seen_stale.add(orch_id6)
      +                stale.append(
      +                    {
      +                        "id6": orch_id6,
      +                        "setid": setid,
      +                        "codes": codes,
      +                        "reason": reason,
      +                        "command": f"aw ipd coverage {orch_id6}",
      +                    }
      +                )
      +            append_jsonl(
      +                events_path,
      +                {
      +                    "at": utc_now(),
      +                    "event": "post-sweep-orchestrator-coverage",
      +                    "outcome": "needs-coverage",
      +                    "id6": orch_id6,
      +                    "setid": setid,
      +                    "codes": codes,
      +                    "detail": reason,
      +                },
      +            )
      +
      +    if refreshed:
      +        state["post_sweep_refreshed_orchestrators"] = refreshed
      +    if stale:
      +        state["post_sweep_stale_orchestrators"] = stale
      +    else:
      +        state.pop("post_sweep_stale_orchestrators", None)
      +    save_state(run_dir, state)
      +    return {"refreshed": refreshed, "stale": stale}
      @@ -63281,6 +63483,16 @@ def run_queue_core(
                   Path(state["repo"]), run_dir, state, save_state=_save_state
               )
               state = _load_state(run_dir)
      +    with contextlib.suppress(Exception):
      +        reconcile_post_sweep_orchestrator_coverage(
      +            Path(state["repo"]),
      +            run_dir,
      +            state,
      +            host=binding.host_key,
      +            save_state=_save_state,
      +            append_jsonl=_append_jsonl,
      +        )
      +        state = _load_state(run_dir)
           with contextlib.suppress(Exception):
               reclaim_run_lanes(Path(state["repo"]), run_dir, state)
               _save_state(run_dir, state)
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/render_stream.py` showing `format_stale_orchestrator_coverage_block` and its wiring in `render_run_summary_table`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/render_stream.py`, plus a pasted rendered summary snippet produced by the behavioral test in `E-03` (`tests/test_orchestrator_stale_coverage_sweep.py`) showing the deduplicated `aw ipd coverage <id6>` next-step block.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/render_stream.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/render_stream.py` -> exit `0`: `Success: no issues found in 1 source file`
    - `git diff agent_workflows/render_stream.py`:
      ```diff
      diff --git a/agent_workflows/render_stream.py b/agent_workflows/render_stream.py
      index 9c03e94e9..533dd45d8 100644
      --- a/agent_workflows/render_stream.py
      +++ b/agent_workflows/render_stream.py
      @@ -5001,6 +5001,67 @@ def format_generated_next_actions_summary_block(
           return lines


      +def format_stale_orchestrator_coverage_block(
      +    state: Mapping[str, Any],
      +    *,
      +    bold: str = "",
      +    yellow: str = "",
      +    reset: str = "",
      +) -> list[str]:
      +    """Render the deduplicated post-sweep stale orchestrator coverage next-step block.
      +
      +    Reads ``state["post_sweep_stale_orchestrators"]``, deduplicates entries by ``id6``
      +    preserving first-seen order, redacts absolute paths in ``reason``, and returns ``[]``
      +    when empty so unaffected run summaries remain byte-identical.
      +    """
      +    raw_entries = state.get("post_sweep_stale_orchestrators") or []
      +    if not isinstance(raw_entries, Sequence) or isinstance(raw_entries, (str, bytes)):
      +        return []
      +    unique_entries: list[tuple[str, str, str, str]] = []
      +    seen_ids: set[str] = set()
      +    for entry in raw_entries:
      +        if not isinstance(entry, Mapping):
      +            continue
      +        id6 = str(entry.get("id6") or "").strip()
      +        if not id6 or id6 in seen_ids:
      +            continue
      +        seen_ids.add(id6)
      +        setid = str(entry.get("setid") or "").strip()
      +        raw_reason = str(entry.get("reason") or "coverage record is stale")
      +        reason = (
      +            _redact_absolute_paths(" ".join(raw_reason.split())).strip()
      +            or "coverage record is stale"
      +        )
      +        raw_cmd = str(entry.get("command") or f"aw ipd coverage {id6}")
      +        cmd = (
      +            _redact_absolute_paths(" ".join(raw_cmd.split())).strip()
      +            or f"aw ipd coverage {id6}"
      +        )
      +        unique_entries.append((id6, setid, reason, cmd))
      +
      +    if not unique_entries:
      +        return []
      +
      +    lines: list[str] = [
      +        "",
      +        f"{bold}Post-sweep orchestrator coverage refresh required:{reset}",
      +    ]
      +    for id6, setid, reason, cmd in unique_entries:
      +        if setid:
      +            lines.append(f"  • {id6} (set {setid}): {reason} -> {cmd}")
      +        else:
      +            lines.append(f"  • {id6}: {reason} -> {cmd}")
      +
      +    unique_ids = [id6 for id6, _setid, _reason, _cmd in unique_entries]
      +    if len(unique_ids) == 1:
      +        lines.append(f"  Next: {yellow}aw ipd coverage {unique_ids[0]}{reset}")
      +    else:
      +        lines.append(
      +            f"  Next: {yellow}aw ipd coverage {' '.join(unique_ids)}{reset}"
      +        )
      +    return lines
      +
      +
       def _review_lane_branch(item: dict[str, Any]) -> str | None:
      @@ -6108,6 +6169,15 @@ def render_run_summary_table(
               )
           )

      +    lines.extend(
      +        format_stale_orchestrator_coverage_block(
      +            state,
      +            bold=c_bold,
      +            yellow=c_yellow,
      +            reset=c_reset,
      +        )
      +    )
      +
           return "\n".join(lines)
      ```
    - Rendered summary snippet produced by `render_stream.render_run_summary_table` with duplicate `orc501` deduplicated:
      ```text
      Post-sweep orchestrator coverage refresh required:
        • orc501 (set seta): could not reach coverage probe: spawn failed -> aw ipd coverage orc501
        • orc502 (set setb): could not reach coverage probe: spawn failed -> aw ipd coverage orc502
        Next: aw ipd coverage orc501 orc502
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the names of all test functions in `tests/test_orchestrator_stale_coverage_sweep.py` and the exit `0` output of `python3 -m pytest tests/test_orchestrator_stale_coverage_sweep.py` confirming retirement gating, status-advancement gating, zero-probe clean sweeps, automatic refresh, and fallback next-step reporting all pass.
  - Observed evidence:
    - Test functions in `tests/test_orchestrator_stale_coverage_sweep.py` (9 tests, exit `0` via `python3 -m pytest -o addopts="" -v tests/test_orchestrator_stale_coverage_sweep.py` -> `9 passed in 1.44s`):
      - `TestPreservedStaleCoverageGates::test_dispatch_orchestrator_item_refuses_retirement_on_stale_coverage_probe_failure`
      - `TestPreservedStaleCoverageGates::test_aw_ipd_set_reviewed_and_approved_refuse_on_stale_coverage`
      - `TestPostSweepOrchestratorCoverageReconciliation::test_clean_sweep_performs_zero_probes_and_leaves_summary_unchanged`
      - `TestPostSweepOrchestratorCoverageReconciliation::test_stale_orchestrator_auto_refreshes_and_commits_current_coverage_pass`
      - `TestPostSweepOrchestratorCoverageReconciliation::test_fallback_next_step_block_on_unavailable_host_and_multiple_stale_orchestrators`
      - `TestPostSweepOrchestratorCoverageReconciliation::test_fallback_next_step_block_on_uncovered_obligations_single_orchestrator`
      - `TestPostSweepOrchestratorCoverageReconciliation::test_reconcile_degrades_cleanly_on_probe_exception_with_redacted_path`
      - `TestPostSweepOrchestratorCoverageReconciliation::test_dirty_plan_commit_failure_records_not_written_without_aborting`
      - `TestPostSweepOrchestratorCoverageReconciliation::test_format_stale_orchestrator_coverage_block_omits_empty_setid_and_handles_empty`
    - Exact command output (`python3 -m pytest tests/test_orchestrator_stale_coverage_sweep.py`, exit `0`):
      ```text
      .........                                                                [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      9 passed in 2.17s
      ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the exit code and summary output of every command in `## Required tests / validation`: (1) `ruff check --select F` over all 3 files; (2) `mypy` over both source modules; (3) `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py`; (4) bare `python3 -m pytest` (plus `aw suite` if core-tier wall-time triggers under host load); (5) `aw check meta`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/render_stream.py tests/test_orchestrator_stale_coverage_sweep.py` -> exit `0`: `All checks passed!`
    2. `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/render_stream.py` -> exit `0`: `Success: no issues found in 2 source files`
    3. `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py tests/test_orchestrator_stale_coverage_sweep.py` -> exit `0`:
       ```text
       ....................................................................     [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       68 passed in 12.01s
       ```
    4. Bare `python3 -m pytest` -> exit `1` solely from the core-tier 30s wall-time budget under host load (`Host 1-minute load average: 6.83 on 12 CPUs`), with zero test failures (`4445 passed, 1 skipped, 11 warnings in 89.58s (0:01:29)`), corroborated by `aw suite` -> exit `0`:
       ```text
       Core tier wall time: 68.05s exceeded budget of 30.00s.
       Host 1-minute load average: 6.78 on 12 CPUs
       Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4445 passed, 1 skipped, 11 warnings in 68.04s (0:01:08)
       ```
    5. `aw check meta` -> exit `0`: `0 metadata drift findings across 3929 record(s)`
    6. `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11876,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`) or authorized automated clearance (`status: auto-approved`), and only after `78xey-pud52` reaches `executed`. EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `tests/test_orchestrator_stale_coverage_sweep.py`). Do not expand scope casually; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 56cuq-wur40 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run`, `aw agy run`, `aw codex run`, or `aw kiro run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 56cuq-wur40 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 56cuq-wur40 --actor <agent/model> --message "<summary>" --apply` on completion.

---
id: 78xey-pud52
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/78xey-pud52.jsonl; use `aw show 78xey-pud52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add stale-coverage diagnostic helpers and defer CODE_COVERAGE_STALE for unfinished Sets in freeze-time preflight

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Deliver the first child Implementation Plan Document (IPD) of Set `orchcovfix` for backlog item `72keg-cuc75`. Add stale-coverage diagnostic classification and stale-orchestrator discovery helpers in `agent_workflows/orchestrator_readiness.py`. Update `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` so a stale parent coverage record (`CODE_COVERAGE_STALE`) defers to the run-start probe and retirement gates when an unfinished Set has at least one dispatchable, lint-passing executable child queued. Preserve hard freeze-time refusals for direct orchestrator runs, ready-to-retire Sets, Sets with no dispatchable child, status advancement, and every non-stale `IPD-S408` finding.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Stale-coverage diagnostic and discovery helpers

- [x] E-01 In `agent_workflows/orchestrator_readiness.py`, add private constant `_ALL_FINDING_CODES` and proposed public helpers `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, and `find_stale_orchestrators_in_sets`.
  - Depends on: none
  - Expected outcome: `_ALL_FINDING_CODES` contains every module-scope `CODE_*` constant (`CODE_TABLE_UNUSABLE` through `CODE_COVERAGE_NOT_WRITTEN`). `diagnostic_finding_code(message: str) -> str | None` strips ANSI escape sequences, extracts the leading finding-code token before `" ("` or `":"`, and returns it when present in `_ALL_FINDING_CODES` or `None` otherwise. `is_coverage_stale_diagnostic(message: str) -> bool` returns `True` only when `diagnostic_finding_code(message) == CODE_COVERAGE_STALE`. `find_stale_orchestrators_in_sets(repo: Path | str, setids: Iterable[str]) -> list[tuple[str, str, Path, ReviewReadiness]]` resolves Set memberships once via `resolve_all_set_memberships`, skips unreadable or terminal orchestrator files, checks `coverage_record.read` and `coverage_record.is_current` against `_read_plan_state`, skips absent or current records, evaluates `review_readiness(repo, orch.path, ask=False, membership=membership)`, and returns `(orch.id6, setid, orch.path, res)` for each orchestrator carrying `CODE_COVERAGE_STALE`. `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py` and `python3 -m mypy agent_workflows/orchestrator_readiness.py` exit `0`.
  - Execution state: performed

### Task group 2: Unfinished-set freeze-time preflight distinction

- [x] E-02 In `agent_workflows/runner_shared.py::enforce_freeze_time_refusal`, defer `IPD-S408` diagnostics with finding code `CODE_COVERAGE_STALE` on `action == "orchestrate"` entries when the Set is unfinished and has at least one dispatchable, lint-passing executable child in the queue.
  - Depends on: E-01
  - Expected outcome: Inside the `if ipd_diags:` block of `enforce_freeze_time_refusal`, `orchestrator_readiness.resolve_all_set_memberships(repo)` runs lazily only when at least one `rec` has `rec.code == "IPD-S408"` and `orchestrator_readiness.is_coverage_stale_diagnostic(rec.message)`. A `CODE_COVERAGE_STALE` diagnostic on an `action == "orchestrate"` queue entry is deferred if and only if: (a) at least one child in that Set's membership is present in `queue_by_id` with `action == "execute"`, dispatchable status (`status` in `("queued", "approved", "auto-approved")` and neither `NEEDS_INPUT_KEY` nor `"needs_input"` is truthy), and no structure-preflight failure (`c.id6 not in failing_ipd_ids`, covering both `ipd_diags` and direct IPD `findings`); and (b) `evaluate_set_retirement(repo, setid).eligible` is `False` (cached lazily per `setid`). When no hard preflight findings or waitable external dependencies remain, `enforce_freeze_time_refusal` writes one stderr notice per deferred orchestrator naming the orchestrator `id6`, the Set ID, and `aw ipd coverage <id6>`, then returns without raising `DriverError`. Direct orchestrator runs, ready-to-retire Sets (`evaluate_set_retirement(...).eligible is True`), queues whose only children fail lint or remain frozen awaiting approval (`status == "reviewed"` / `needs_input == True`), and every non-stale `IPD-S408` code (including `CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_CHILD_LINT`, `CODE_CHILD_UNAUTHORED`, `CODE_CHILD_OPEN_ENDED`, `CODE_TABLE_UNUSABLE`, and `CODE_ROW_NONCONFORMING`) continue to raise `DriverError`. `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py` exit `0`.
  - Execution state: performed

### Task group 3: Behavioral tests and repository validation

- [x] E-03 In `tests/test_orchestrator_readiness.py`, add behavioral unit tests for `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, and `find_stale_orchestrators_in_sets`.
  - Depends on: E-01
  - Expected outcome: Behavioral tests verify `diagnostic_finding_code` and `is_coverage_stale_diagnostic` on plain and ANSI-styled `IPD-S408` messages across `CODE_COVERAGE_STALE`, `CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_CHILD_LINT`, `CODE_ROW_NONCONFORMING`, and empty or unrecognized text. Behavioral tests also verify `find_stale_orchestrators_in_sets` skips current records, absent records, and terminal orchestrators, deduplicates input `setids`, and returns stale non-terminal orchestrators in deterministic sorted Set order (including metadata-v2 log-backed coverage records). `python3 -m pytest tests/test_orchestrator_readiness.py` exits `0`.
  - Execution state: performed

- [x] E-04 In `tests/test_freeze_time_refusal.py`, add behavioral tests for unfinished-set `CODE_COVERAGE_STALE` deferral versus preserved hard `IPD-S408` refusal, and run static checks, targeted tests, full test suite, and repository integrity gates.
  - Depends on: E-02, E-03
  - Expected outcome: Behavioral tests verify two groups of outcomes. First, `enforce_freeze_time_refusal` passes and writes one stderr notice naming the orchestrator `id6`, Set ID, and `aw ipd coverage <id6>` when a stale orchestrator (`action="orchestrate"`, `CODE_COVERAGE_STALE`) is queued alongside a dispatchable, lint-passing approved child (`action="execute"`) of an unfinished Set. Second, `enforce_freeze_time_refusal` still raises `DriverError` with `IPD-S408` when: (1) the stale orchestrator is queued alone; (2) all Set children are already `executed` on disk (`evaluate_set_retirement(...).eligible is True`); (3) the only queued child is frozen awaiting approval (`status="reviewed"`, `needs_input=True`, `action="execute"`); (4) the orchestrator carries `CODE_COVERAGE_FAIL`, `CODE_COVERAGE_ABSENT`, or `CODE_ROW_NONCONFORMING` alongside an executable child; or (5) the only queued child fails lint (existing standalone stale-coverage invariants, currently pinned by `test_structure_preflight_highlights_id6_inside_s408_and_omits_duplicate_remedy` and `test_standalone_s408_preserved_for_coverage_stale_and_out_of_queue_child`, continue to pass unchanged). All assertions verify observable outcomes with zero source-code inspection. `ruff`, `mypy`, targeted `pytest`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` all exit `0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared runner preflight across all four hosts**: All four host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`) delegate startup to `agent_workflows/runner_shared.py::initialize_run_core`, which runs `enforce_freeze_time_refusal`, `enforce_orchestrator_shape_gate`, and `enforce_orchestrator_probe_gate` in order. Updating `enforce_freeze_time_refusal` covers every host identically.
- **Governing orchestrator coverage contract (`76hik-sih74` Sections 2.5b, 2.5d, 2.5e)**:
  - `agent_workflows/ipd_lint.py::_merge_orchestrator_readiness` formats each `orchestrator_readiness.Finding` as `f"{f.code} ({f.subject}): ..."` under rule `IPD-S408` (`C_ORCH_NOT_READY`) at checkpoints `review-finalize`, `pre-execution`, and `author`.
  - `agent_workflows/orchestrator_readiness.py::review_readiness` reads metadata-v2 coverage records via `coverage_record.read(text, state=plan_state, plan_path=path, repo=repo_path)` and `coverage_record.is_current(text, state=plan_state, plan_path=path, repo=repo_path)` after loading `plan_state = _read_plan_state(repo_path, path, text=text)`.
  - `agent_workflows/runner_shared.py::enforce_orchestrator_probe_gate` runs after `enforce_freeze_time_refusal` (before any agent turn) and probes queued orchestrators via `probe_orchestrator(..., ask=True)`.
  - `agent_workflows/runner_shared.py::dispatch_orchestrator_item` calls `orchestrator_readiness.review_readiness(..., ask=True)` immediately before `agent_workflows/ipd_lifecycle.py::retire_orchestrator` and refuses retirement with `ORCH_REASON_FINALIZE_REFUSED` if any `CONDITION_4_CODES` finding remains.
  - `agent_workflows/status_set.py` calls `orchestrator_readiness.review_readiness(..., ask=False)` on forward orchestrator status transitions and refuses advancement when `ready` is `False`.
- **Existing freeze-time preflight test invariants**: `tests/test_freeze_time_refusal.py::test_structure_preflight_highlights_id6_inside_s408_and_omits_duplicate_remedy` (queue containing only an orchestrator) and `tests/test_freeze_time_refusal.py::test_standalone_s408_preserved_for_coverage_stale_and_out_of_queue_child` (queue containing an orchestrator plus a lint-failing child) both expect standalone `coverage-record-stale` refusals. Requiring at least one lint-passing executable child (`id6 not in failing_ipd_ids`) in the Set preserves both tests without modification.
- **Function-local first-party imports in `orchestrator_readiness.py`**: Module docstring specifies that all first-party imports in `agent_workflows/orchestrator_readiness.py` remain function-local to avoid circular imports.
- **Behavioral testing rule**: Tests assert on observable outcomes (return values, raised exceptions, `stderr`, file state) and never inspect source code via `inspect`, `ast`, regex, or line counting.

## Findings

| ID | Location | Observation | Impact |
|---|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` | Freeze-time preflight runs `ipd_lint.lint_file(abs_path, checkpoint="pre-execution")` (which invokes `orchestrator_readiness.review_readiness(..., ask=False)`) on every queued `orchestrate` entry and aborts the entire run on `IPD-S408: coverage-record-stale`, even when the Set has unfinished children on disk and lint-passing approved executable children are queued. | `aw oc run <set>`, `aw agy run <set>`, and Set-scoped runs abort before any approved child can execute, even though the orchestrator cannot retire in that run and `enforce_orchestrator_probe_gate` plus retirement-time `review_readiness(..., ask=True)` already guard coverage. |
| F-02 | `agent_workflows/orchestrator_readiness.py` | No shared helper classifies an `IPD-S408` diagnostic message back to its canonical `CODE_*` finding code or discovers non-terminal orchestrators with specifically stale (`CODE_COVERAGE_STALE`, excluding absent or current) coverage records across a list of Set IDs. | Both `enforce_freeze_time_refusal` (this plan) and post-review-sweep coverage reconciliation (sibling Order 02 `56cuq-wur40`) need a single authoritative classification and stale-orchestrator discovery contract. |

## Proposed changes (ordered, validatable)

The flowchart below specifies the freeze-time preflight branching behavior in `agent_workflows/runner_shared.py::enforce_freeze_time_refusal`.

```mermaid
flowchart TD
    A["enforce_freeze_time_refusal receives IPD-S408 diagnostic for queued orchestrator O"] --> B{"is_coverage_stale_diagnostic(message) and O.action == orchestrate?"}
    B -->|No| C["Hard freeze-time refusal (IPD-S408)"]
    B -->|Yes| D{"O's Set has >= 1 dispatchable, lint-passing execute child in queue AND evaluate_set_retirement(repo, setid).eligible is False?"}
    D -->|No| C
    D -->|Yes| E["Defer CODE_COVERAGE_STALE with stderr notice; allow queue to reach enforce_orchestrator_probe_gate"]
    E --> F["Approved children execute; dispatch_orchestrator_item still enforces review_readiness(ask=True) before retire_orchestrator"]
```

### 1. Stale-coverage diagnostic and discovery helpers in `agent_workflows/orchestrator_readiness.py` (`E-01`)

1. Import `Iterable` alongside `Mapping` from `collections.abc`. Define private module-level constant `_ALL_FINDING_CODES: frozenset[str]` containing every `CODE_*` constant defined at module scope (`CODE_TABLE_UNUSABLE`, `CODE_CHILD_UNAUTHORED`, `CODE_CHILD_OPEN_ENDED`, `CODE_CHILD_STATUS`, `CODE_CHILD_TERMINAL`, `CODE_CHILD_LINT`, `CODE_ROW_NONCONFORMING`, `CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_STALE`, `CODE_COVERAGE_FAIL`, `CODE_COVERAGE_COULD_NOT_ASK`, `CODE_COVERAGE_UNKNOWN`, `CODE_COVERAGE_NOT_WRITTEN`).
2. Add `_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")` and proposed public function `diagnostic_finding_code(message: str) -> str | None`:
   - Strip ANSI escape sequences and leading/trailing whitespace: `cleaned = _ANSI_RE.sub("", str(message or "")).strip()`.
   - If `cleaned` is empty, return `None`.
   - Split off the leading token before `" ("` or `":"` (whichever comes first, or the first whitespace-delimited token if neither appears).
   - Return the token if it is in `_ALL_FINDING_CODES`, else `None`.
3. Add proposed public function `is_coverage_stale_diagnostic(message: str) -> bool`:
   - Return `diagnostic_finding_code(message) == CODE_COVERAGE_STALE`.
4. Add proposed public function `find_stale_orchestrators_in_sets(repo: Path | str, setids: Iterable[str]) -> list[tuple[str, str, Path, ReviewReadiness]]` (keeping all first-party imports function-local: `coverage_record`, `run_selection_policy`, `selectors`):
   - Normalize and deduplicate non-empty Set IDs in deterministic sorted order (`sorted({str(s).strip() for s in setids if str(s or "").strip()})`). If empty, return `[]`.
   - Resolve `repo_path = Path(repo)` and call `memberships = resolve_all_set_memberships(repo_path)` once inside `with _sel.scan_once():`.
   - For each `setid` in sorted order:
     - Look up `membership = memberships.get(setid)`. Skip if `membership is None` or `membership.orchestrator is None`.
     - Let `orch = membership.orchestrator`. Skip if `not orch.path.is_file()` or `_rsp.is_in_terminal_directory(str(orch.path))`.
     - Read `text = orch.path.read_text(encoding="utf-8", errors="replace")` inside `try ... except OSError: continue` (matching `run_coverage`), then compute `plan_state = _read_plan_state(repo_path, orch.path, text=text)`.
     - Evaluate `rec = _cr.read(text, state=plan_state, plan_path=orch.path, repo=repo_path)` and `is_curr = _cr.is_current(text, state=plan_state, plan_path=orch.path, repo=repo_path)`.
     - Skip unless `rec.verdict in (_cr.COVERAGE_PASS, _cr.COVERAGE_FAIL)` and `bool(rec.fingerprint)` and `not is_curr`. This targets specifically stale records and excludes both absent records (`CODE_COVERAGE_ABSENT`) and already-current records.
     - Evaluate `res = review_readiness(repo_path, orch.path, ask=False, membership=membership)`.
     - Append `(orch.id6, setid, orch.path, res)` when `any(f.code == CODE_COVERAGE_STALE for f in res.findings)`.
   - Return the collected list.

### 2. Unfinished-set `CODE_COVERAGE_STALE` deferral in `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` (`E-02`)

1. Track `direct_failing_ipd_ids: set[str] = set()` in the main loop over `queue` whenever an IPD entry appends a direct structure-preflight finding (`RUN-NOT-FOUND`, `IPD-ERROR`, `IPD-NON-CONFORMING`, or `IPD-READ-ERROR`).
2. Inside the `if ipd_diags:` block of `enforce_freeze_time_refusal` (immediately after `failing_ipd_ids = {rec.id6 for rec in ipd_diags if rec.code != "IPD-S408"}`):
   - Compute `all_failing_ipd_ids = failing_ipd_ids | direct_failing_ipd_ids`.
   - Import `orchestrator_readiness` lazily inside `enforce_freeze_time_refusal` only when `any(rec.code == "IPD-S408" for rec in ipd_diags)` (zero extra imports or scans on queues without `IPD-S408`).
   - Check whether any `rec` in `ipd_diags` satisfies `rec.code == "IPD-S408"` and `orchestrator_readiness.is_coverage_stale_diagnostic(rec.message)`.
   - Only when at least one such diagnostic exists, call `memberships = orchestrator_readiness.resolve_all_set_memberships(repo)` once and build `orch_membership_by_id: dict[str, tuple[str, Any]]` mapping each `membership.orchestrator.id6` to `(setid, membership)`.
   - Maintain `deferred_stale_orchs: list[tuple[str, str, str]] = []`, `deferred_seen: set[str] = set()`, and a per-call cache `retirement_cache: dict[str, bool] = {}`.
   - In the loop over `ipd_diags`:
     - Keep existing `_S408_CHILD_LINT_RE` collapse behavior unchanged.
     - For any `rec` with `rec.code == "IPD-S408"` and `orchestrator_readiness.is_coverage_stale_diagnostic(rec.message)`:
       - Look up `entry = queue_by_id.get(rec.id6)`.
       - Verify `entry is not None` and `str(entry.get("action") or "") == "orchestrate"`.
       - Resolve `(setid, membership)`: first check `raw_set = str(entry.get("setid") or entry.get("set") or "").strip()` against `memberships.get(raw_set)` (verifying `membership.orchestrator` matches `rec.id6` when present), falling back to `orch_membership_by_id.get(rec.id6)`.
       - Verify `membership is not None` and `setid` is non-empty.
       - Verify at least one child `c` in `membership.children` exists in `queue_by_id` such that `child_entry = queue_by_id[c.id6]` satisfies all of:
         - `str(child_entry.get("action") or "") == "execute"`;
         - `not (child_entry.get(NEEDS_INPUT_KEY, False) or child_entry.get("needs_input", False))`;
         - `str(child_entry.get("status") or "").strip().lower() in ("queued", "approved", "auto-approved")`; and
         - `c.id6 not in all_failing_ipd_ids`.
       - Check retirement eligibility lazily (`if setid not in retirement_cache: retirement_cache[setid] = evaluate_set_retirement(repo, setid).eligible`) and verify `retirement_cache[setid]` is `False`.
       - When all conditions hold, do not append `rec` to `remaining_ipd_diags`; if `rec.id6 not in deferred_seen`, add `rec.id6` to `deferred_seen` and append `(rec.id6, rec.styled_id6, setid)` to `deferred_stale_orchs`, then `continue`.
3. After `run_preflight.evaluate_queue_preflight(repo, queue, host=host)` and the `if findings:` / `if waitable_external_deps:` checks:
   - Before returning cleanly, for each `(orch_id6, styled_orch_id6, setid)` in `deferred_stale_orchs`, write one notice to `sys.stderr`:
     `note: orchestrator <styled_orch_id6> (set <setid>) has a stale coverage record; deferring coverage refresh to run-start probe / retirement gate so approved children can execute (run 'aw ipd coverage <orch_id6>' to refresh now)\n`
   - When `findings` is non-empty (or `waitable_external_deps` raises), `enforce_freeze_time_refusal` raises without emitting the deferral note.

### 3. Behavioral unit tests in `tests/test_orchestrator_readiness.py` (`E-03`)

1. Add tests for `diagnostic_finding_code` and `is_coverage_stale_diagnostic`:
   - Plain `IPD-S408` messages for `CODE_COVERAGE_STALE`, `CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_CHILD_LINT`, and `CODE_ROW_NONCONFORMING`.
   - ANSI-colored `IPD-S408` messages wrapping the code or subject.
   - Empty or unrecognized strings returning `None` / `False`.
2. Add tests for `find_stale_orchestrators_in_sets`:
   - Temporary repository containing Sets with: (a) a current `Coverage: pass` orchestrator (skipped), (b) an orchestrator with no coverage record / `CODE_COVERAGE_ABSENT` (skipped), (c) a terminal orchestrator under `plans/executed/` (skipped), and (d) a non-terminal orchestrator whose `## Child IPDs` table changed after recording `Coverage: pass` (returned with `CODE_COVERAGE_STALE` in `res.findings`).
   - Verify deterministic sorted Set ordering and deduplication of duplicate input `setids`.

### 4. Behavioral preflight tests in `tests/test_freeze_time_refusal.py` (`E-04`)

1. Add behavioral tests verifying:
   - An unfinished Set queued with a stale orchestrator (`action="orchestrate"`, `CODE_COVERAGE_STALE`) plus a dispatchable, lint-passing approved child (`action="execute"`, `status="queued"` or `"approved"`, not `needs_input`) passes `enforce_freeze_time_refusal` without raising `DriverError` and writes one stderr notice naming the orchestrator `id6`, the Set ID, and `aw ipd coverage <id6>`.
   - Direct orchestrator targeting (`queue = [orch]` only) still raises `DriverError` with `IPD-S408` and `coverage-record-stale`.
   - A ready-to-retire Set (all children already `executed` on disk, so `evaluate_set_retirement(repo, setid).eligible is True`) still raises `DriverError` with `IPD-S408` and `coverage-record-stale`.
   - A stale orchestrator queued only with a `reviewed` child frozen awaiting approval (`action="execute"`, `status="reviewed"`, `needs_input=True`) still raises `DriverError` with `IPD-S408` and `coverage-record-stale`.
   - Non-stale `IPD-S408` findings on the orchestrator (`CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_ROW_NONCONFORMING`) still raise `DriverError` even when a dispatchable, lint-passing executable child is queued alongside the orchestrator.
   - Existing standalone stale-coverage refusal invariants (currently pinned by `test_structure_preflight_highlights_id6_inside_s408_and_omits_duplicate_remedy` and `test_standalone_s408_preserved_for_coverage_stale_and_out_of_queue_child`) continue to pass unchanged.

## Deferred / out of scope (with reason)

- Post-review-sweep automatic orchestrator coverage refresh (`reconcile_post_sweep_orchestrator_coverage`) and run-summary next-step rendering (`format_stale_orchestrator_coverage_block`): owned by sibling Order 02 (`56cuq-wur40`), which depends on `executed:78xey-pud52`.
  - Carrier: 56cuq-wur40
- `aw attention` plan-kind filtering (`--kind`/`--plan-role`, `--not-kind`/`--not-plan-role`, `Item.plan_role`, `attention.SCHEMA_VERSION = 7`): owned by sibling Order 03 (`42zug-gey60`), which is independent of this plan.
  - Carrier: 42zug-gey60
- Weakening `runner_shared.probe_cache_digest` to exclude `child_table_rows`: declined because spec `76hik-sih74` Section 2.5e requires child-table edits to invalidate the coverage fingerprint.
  - Carrier-Declined: spec `76hik-sih74` Section 2.5e mandates hashing `child_table_rows` in `probe_cache_digest`.

## Scope check

- Over-scope: none. Every path in `Scope-Paths` (`agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`) directly implements or verifies the stale-coverage helpers and freeze-time preflight distinction.
- Under-scope: none. All four host drivers (`oc`, `agy`, `codex`, `kiro`) execute freeze-time preflight through `runner_shared.initialize_run_core` -> `enforce_freeze_time_refusal`, so no per-host wrapper changes are needed.

## Required tests / validation

- Static lint on all modified files:
  `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py` (expect exit `0`, `All checks passed!`).
- Static type check on all modified source modules:
  `python3 -m mypy agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py` (expect exit `0`, `Success: no issues found in 2 source files`).
- Targeted behavioral test suites:
  `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py` (expect exit `0`).
- Full repository test suite (bare invocation):
  `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from the core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository integrity gates:
  `aw check meta` (expect exit `0`) and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A for external docs in this child plan.
- No amendment to spec `76hik-sih74` Sections 2.5b, 2.5d, or 2.5e is required: `IPD-S408` continues to hard-gate `aw ipd lint`, `aw check plans`, `aw ipd set`, direct orchestrator runs, ready-to-retire Sets, and the retirement-time re-check in `dispatch_orchestrator_item`, while `enforce_orchestrator_probe_gate` continues to run before any agent turn.
- No amendment to spec `52zoy-zeg35` Sections 1.3 or 5.2 is required: every structural conformance error and every non-stale `IPD-S408` finding continues to refuse the whole run at freeze time, while `CODE_COVERAGE_STALE` is a staleness check delegated to the run-start probe and retirement gates only when an unfinished Set has a dispatchable approved child.
- Command-line interface (CLI) output contract updates belong to sibling Order 03 (`42zug-gey60`).

## Open questions

### OQ-01: Should `enforce_freeze_time_refusal` unblock unfinished-set child execution automatically or require a new runner CLI opt-out flag?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Automatically defer `CODE_COVERAGE_STALE` (and only `CODE_COVERAGE_STALE`) in `runner_shared.enforce_freeze_time_refusal` when an `action == "orchestrate"` item belongs to a Set that has at least one dispatchable, lint-passing `action == "execute"` child in the queue and `evaluate_set_retirement(repo, setid).eligible` is `False`, emitting a stderr notice naming `aw ipd coverage <id6>`. This preserves hard `IPD-S408` gating on direct orchestrator runs, ready-to-retire Sets, Sets with only frozen `reviewed` children, `aw ipd set`, `aw ipd lint`, retirement-time re-checks (`dispatch_orchestrator_item`), and all non-stale findings (`CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_CHILD_LINT`, `CODE_ROW_NONCONFORMING`). It keeps existing `tests/test_freeze_time_refusal.py` invariants passing unchanged and pairs with `aw attention --kind child` / `--not-kind orchestrator` in sibling Order 03 (`42zug-gey60`). Adding a new runner flag such as `--ignore-stale-orchestrator-coverage` was rejected because it would leave bare `aw oc run <set>` and `aw agy run <set>` failing by default and add surface complexity across four hosts.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/orchestrator_readiness.py` showing `_ALL_FINDING_CODES`, `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, and `find_stale_orchestrators_in_sets`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py` and `python3 -m mypy agent_workflows/orchestrator_readiness.py`.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py` (exit `0`): `All checks passed!`
    - `python3 -m mypy agent_workflows/orchestrator_readiness.py` (exit `0`): `Success: no issues found in 1 source file`
    - `git diff agent_workflows/orchestrator_readiness.py`:
      ```diff
      diff --git a/agent_workflows/orchestrator_readiness.py b/agent_workflows/orchestrator_readiness.py
      index 9b41f3b02..502757269 100644
      --- a/agent_workflows/orchestrator_readiness.py
      +++ b/agent_workflows/orchestrator_readiness.py
      @@ -18,7 +18,7 @@ from __future__ import annotations
       import argparse
       import contextlib
       import re
      -from collections.abc import Mapping
      +from collections.abc import Iterable, Mapping
       from pathlib import Path
       from typing import Any, NamedTuple

      @@ -37,6 +37,26 @@ CODE_COVERAGE_COULD_NOT_ASK = "coverage-could-not-ask"
       CODE_COVERAGE_UNKNOWN = "coverage-unknown"
       CODE_COVERAGE_NOT_WRITTEN = "coverage-record-not-written"

      +_ALL_FINDING_CODES: frozenset[str] = frozenset(
      +    {
      +        CODE_TABLE_UNUSABLE,
      +        CODE_CHILD_UNAUTHORED,
      +        CODE_CHILD_OPEN_ENDED,
      +        CODE_CHILD_STATUS,
      +        CODE_CHILD_TERMINAL,
      +        CODE_CHILD_LINT,
      +        CODE_ROW_NONCONFORMING,
      +        CODE_COVERAGE_ABSENT,
      +        CODE_COVERAGE_STALE,
      +        CODE_COVERAGE_FAIL,
      +        CODE_COVERAGE_COULD_NOT_ASK,
      +        CODE_COVERAGE_UNKNOWN,
      +        CODE_COVERAGE_NOT_WRITTEN,
      +    }
      +)
      +
      +_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
      +
       # Condition 4 code set exported for runner consumers (spec 76hik-sih74 2.5d / Order 04 58qop-muj91)
       CONDITION_4_CODES: frozenset[str] = frozenset(
           {
      @@ -390,6 +410,71 @@ def resolve_all_set_memberships(repo: Path | str) -> dict[str, Any]:
           return res


      +def diagnostic_finding_code(message: str) -> str | None:
      +    """Return the canonical CODE_* token at the start of an IPD-S408 diagnostic message."""
      +    cleaned = _ANSI_RE.sub("", str(message or "")).strip()
      +    if not cleaned:
      +        return None
      +    cut_positions = [pos for sep in (" (", ":") if (pos := cleaned.find(sep)) >= 0]
      +    if cut_positions:
      +        token = cleaned[: min(cut_positions)].strip()
      +    else:
      +        token = cleaned.split(None, 1)[0]
      +    return token if token in _ALL_FINDING_CODES else None
      +
      +
      +def is_coverage_stale_diagnostic(message: str) -> bool:
      +    """Return True only when an IPD-S408 diagnostic message has finding code CODE_COVERAGE_STALE."""
      +    return diagnostic_finding_code(message) == CODE_COVERAGE_STALE
      +
      +
      +def find_stale_orchestrators_in_sets(
      +    repo: Path | str,
      +    setids: Iterable[str],
      +) -> list[tuple[str, str, Path, ReviewReadiness]]:
      +    """Return non-terminal orchestrators in `setids` whose coverage record is stale."""
      +    from agent_workflows import coverage_record as _cr
      +    from agent_workflows import run_selection_policy as _rsp
      +    from agent_workflows import selectors as _sel
      +
      +    normalized = sorted({str(s).strip() for s in setids if str(s or "").strip()})
      +    if not normalized:
      +        return []
      +
      +    repo_path = Path(repo)
      +    stale: list[tuple[str, str, Path, ReviewReadiness]] = []
      +    with _sel.scan_once():
      +        memberships = resolve_all_set_memberships(repo_path)
      +        for setid in normalized:
      +            membership = memberships.get(setid)
      +            if membership is None or membership.orchestrator is None:
      +                continue
      +            orch = membership.orchestrator
      +            if not orch.path.is_file() or _rsp.is_in_terminal_directory(str(orch.path)):
      +                continue
      +            try:
      +                text = orch.path.read_text(encoding="utf-8", errors="replace")
      +            except OSError:
      +                continue
      +            plan_state = _read_plan_state(repo_path, orch.path, text=text)
      +            rec = _cr.read(text, state=plan_state, plan_path=orch.path, repo=repo_path)
      +            is_curr = _cr.is_current(
      +                text, state=plan_state, plan_path=orch.path, repo=repo_path
      +            )
      +            if not (
      +                rec.verdict in (_cr.COVERAGE_PASS, _cr.COVERAGE_FAIL)
      +                and bool(rec.fingerprint)
      +                and not is_curr
      +            ):
      +                continue
      +            res = review_readiness(
      +                repo_path, orch.path, ask=False, membership=membership
      +            )
      +            if any(f.code == CODE_COVERAGE_STALE for f in res.findings):
      +                stale.append((orch.id6, setid, orch.path, res))
      +    return stale
      +
      +
       def review_readiness(
           repo: Path | str,
           plan_path: Path | str,
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` showing the unfinished-set `CODE_COVERAGE_STALE` deferral guard and stderr notice in `enforce_freeze_time_refusal`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py`.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/runner_shared.py` (exit `0`): `All checks passed!`
    - `python3 -m mypy agent_workflows/runner_shared.py` (exit `0`): `Success: no issues found in 1 source file`
    - `git diff agent_workflows/runner_shared.py`:
      ```diff
      diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
      index da46c2464..bd8a97718 100644
      --- a/agent_workflows/runner_shared.py
      +++ b/agent_workflows/runner_shared.py
      @@ -27772,6 +27772,8 @@ def enforce_freeze_time_refusal(

           findings: list[str] = []
           ipd_diags: list[_IpdPreflightDiag] = []
      +    direct_failing_ipd_ids: set[str] = set()
      +    deferred_stale_orchs: list[tuple[str, str, str]] = []
           waitable_external_deps: list[tuple[str, str, str, str]] = []
           waitable_findings: list[str] = []
           queue_by_id = {str(entry.get("id6")): entry for entry in queue if entry.get("id6")}
      @@ -27853,6 +27855,8 @@ def enforce_freeze_time_refusal(
               # 2. Non-conformant artifact (spec 5.2, 1.3, E-04)
               # -------------------------------------------------------------------------
               if abs_path is None or not abs_path.is_file():
      +            if atype == "ipd" and id6:
      +                direct_failing_ipd_ids.add(id6)
                   findings.append(
                       f"[RUN-STRUCTURE-PREFLIGHT] {atype} {styled_id6} ({rel_path}) in status {status} violates RUN-NOT-FOUND:\n"
                       f"  Problem: artifact file '{rel_path}' does not exist on disk.\n"
      @@ -27914,6 +27918,8 @@ def enforce_freeze_time_refusal(
                                               )
                                           )
                                   else:
      +                                if id6:
      +                                    direct_failing_ipd_ids.add(id6)
                                       findings.append(
                                           f"[RUN-STRUCTURE-PREFLIGHT] ipd {styled_id6} ({rel_path}) in status {status} violates IPD-ERROR:\n"
                                           f"  Problem: structural checker error.\n"
      @@ -27923,6 +27929,8 @@ def enforce_freeze_time_refusal(
                                   action in ("execute", "orchestrate")
                                   and not lint_res.passing
                               ):
      +                            if id6:
      +                                direct_failing_ipd_ids.add(id6)
                                   disp_label = str(lint_res.disposition or "non-conforming")
                                   if disp_label == "quarantined":
                                       next_hint = (
      @@ -27940,6 +27948,8 @@ def enforce_freeze_time_refusal(
                                       f"  Next:    {next_hint}"
                                   )
                           except Exception as exc:
      +                        if id6:
      +                            direct_failing_ipd_ids.add(id6)
                               findings.append(
                                   f"[RUN-STRUCTURE-PREFLIGHT] ipd {styled_id6} ({rel_path}) in status {status} violates IPD-READ-ERROR:\n"
                                   f"  Problem: {exc}\n"
      @@ -28240,9 +28250,34 @@ def enforce_freeze_time_refusal(

           if ipd_diags:
               failing_ipd_ids = {rec.id6 for rec in ipd_diags if rec.code != "IPD-S408"}
      +        all_failing_ipd_ids = failing_ipd_ids | direct_failing_ipd_ids
               remaining_ipd_diags: list[_IpdPreflightDiag] = []
               collapsed_s408_by_orch: dict[str, tuple[_IpdPreflightDiag, list[str]]] = {}

      +        orch_readiness_mod: Any = None
      +        has_stale_s408 = False
      +        memberships: dict[str, Any] = {}
      +        orch_membership_by_id: dict[str, tuple[str, Any]] = {}
      +        deferred_seen: set[str] = set()
      +        retirement_cache: dict[str, bool] = {}
      +
      +        if any(rec.code == "IPD-S408" for rec in ipd_diags):
      +            from agent_workflows import orchestrator_readiness as _orch_readiness
      +
      +            orch_readiness_mod = _orch_readiness
      +            has_stale_s408 = any(
      +                rec.code == "IPD-S408"
      +                and orch_readiness_mod.is_coverage_stale_diagnostic(rec.message)
      +                for rec in ipd_diags
      +            )
      +            if has_stale_s408:
      +                memberships = orch_readiness_mod.resolve_all_set_memberships(repo)
      +                for m_setid, m_obj in memberships.items():
      +                    if m_obj is not None and m_obj.orchestrator is not None:
      +                        orch_id = str(m_obj.orchestrator.id6 or "").strip()
      +                        if orch_id:
      +                            orch_membership_by_id[orch_id] = (m_setid, m_obj)
      +
               for rec in ipd_diags:
                   if rec.code == "IPD-S408":
                       match = _S408_CHILD_LINT_RE.match(rec.message)
      @@ -28256,6 +28291,69 @@ def enforce_freeze_time_refusal(
                                   if child_id6 not in cids:
                                       cids.append(child_id6)
                               continue
      +                if (
      +                    has_stale_s408
      +                    and orch_readiness_mod is not None
      +                    and orch_readiness_mod.is_coverage_stale_diagnostic(rec.message)
      +                ):
      +                    entry = queue_by_id.get(rec.id6)
      +                    if (
      +                        entry is not None
      +                        and str(entry.get("action") or "") == "orchestrate"
      +                    ):
      +                        setid = ""
      +                        membership: Any = None
      +                        raw_set = str(
      +                            entry.get("setid") or entry.get("set") or ""
      +                        ).strip()
      +                        if raw_set:
      +                            cand_membership = memberships.get(raw_set)
      +                            if cand_membership is not None:
      +                                cand_orch = cand_membership.orchestrator
      +                                if cand_orch is None or cand_orch.id6 == rec.id6:
      +                                    setid = raw_set
      +                                    membership = cand_membership
      +                        if membership is None:
      +                            fallback = orch_membership_by_id.get(rec.id6)
      +                            if fallback is not None:
      +                                setid, membership = fallback
      +                        if membership is not None and setid:
      +                            has_dispatchable_child = False
      +                            for child in membership.children:
      +                                child_entry = queue_by_id.get(child.id6)
      +                                if child_entry is None:
      +                                    continue
      +                                if str(child_entry.get("action") or "") != "execute":
      +                                    continue
      +                                if child_entry.get(
      +                                    NEEDS_INPUT_KEY, False
      +                                ) or child_entry.get("needs_input", False):
      +                                    continue
      +                                child_q_status = (
      +                                    str(child_entry.get("status") or "").strip().lower()
      +                                )
      +                                if child_q_status not in (
      +                                    "queued",
      +                                    "approved",
      +                                    "auto-approved",
      +                                ):
      +                                    continue
      +                                if child.id6 in all_failing_ipd_ids:
      +                                    continue
      +                                has_dispatchable_child = True
      +                                break
      +                            if has_dispatchable_child:
      +                                if setid not in retirement_cache:
      +                                    retirement_cache[setid] = (
      +                                        evaluate_set_retirement(repo, setid).eligible
      +                                    )
      +                                if not retirement_cache[setid]:
      +                                    if rec.id6 not in deferred_seen:
      +                                        deferred_seen.add(rec.id6)
      +                                        deferred_stale_orchs.append(
      +                                            (rec.id6, rec.styled_id6, setid)
      +                                        )
      +                                    continue
                   remaining_ipd_diags.append(rec)

               grouped_ipd: dict[tuple[str, ...], list[_IpdPreflightDiag]] = {}
      @@ -28357,6 +28455,13 @@ def enforce_freeze_time_refusal(
                   waitable_external_deps, message, claimed_queue=queue
               )

      +    for orch_id6, styled_orch_id6, setid in deferred_stale_orchs:
      +        sys.stderr.write(
      +            f"note: orchestrator {styled_orch_id6} (set {setid}) has a stale coverage record; "
      +            f"deferring coverage refresh to run-start probe / retirement gate so approved children "
      +            f"can execute (run 'aw ipd coverage {orch_id6}' to refresh now)\n"
      +        )
      +

       def enforce_orchestrator_shape_gate(
           state: Mapping[str, Any],
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the names of all added test functions in `tests/test_orchestrator_readiness.py` and the exit `0` output of `python3 -m pytest tests/test_orchestrator_readiness.py` confirming `diagnostic_finding_code`, `is_coverage_stale_diagnostic`, and `find_stale_orchestrators_in_sets` pass all behavioral cases.
  - Observed evidence:
    - Added test functions in `tests/test_orchestrator_readiness.py::TestStaleCoverageDiagnosticAndDiscoveryHelpers`:
      - `test_diagnostic_finding_code_and_is_coverage_stale_plain_and_ansi`
      - `test_diagnostic_finding_code_empty_and_unrecognized`
      - `test_find_stale_orchestrators_in_sets_filters_deduplicates_and_sorts`
      - `test_find_stale_orchestrators_in_sets_empty_input`
    - `python3 -m pytest tests/test_orchestrator_readiness.py` (exit `0`):
      ```text
      .............................                                            [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      29 passed in 4.15s
      ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the names of all added behavioral test functions in `tests/test_freeze_time_refusal.py` (verifying unfinished-set deferral and all five preserved refusal cases, including frozen `reviewed` children) and the exit code and summary output of every command in `## Required tests / validation`: (1) `ruff check --select F` over all 4 files; (2) `mypy` over both source modules; (3) `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py`; (4) bare `python3 -m pytest` (plus `aw suite` if core-tier wall-time triggers under host load); (5) `aw check meta`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    - Added test functions in `tests/test_freeze_time_refusal.py::TestUnfinishedSetStaleCoverageDeferral`:
      - `test_unfinished_set_defers_stale_coverage_with_dispatchable_child_and_emits_stderr_notice`
      - `test_direct_stale_orchestrator_alone_still_refuses_with_s408`
      - `test_ready_to_retire_set_with_all_executed_children_still_refuses_stale_coverage`
      - `test_stale_orchestrator_with_only_frozen_reviewed_child_still_refuses`
      - `test_non_stale_s408_findings_still_refuse_alongside_dispatchable_child`
      - `test_stale_orchestrator_with_only_lint_failing_child_still_refuses`
    - (1) `python3 -m ruff check --select F agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py` (exit `0`):
      `All checks passed!`
    - (2) `python3 -m mypy agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py` (exit `0`):
      `Success: no issues found in 2 source files`
    - (3) `python3 -m pytest tests/test_orchestrator_readiness.py tests/test_freeze_time_refusal.py` (exit `0`):
      `59 passed in 11.01s` (`0 unlisted slow tests`)
    - (4) Bare `python3 -m pytest` (exit `1` solely due to `CORE TIER BUDGET EXCEEDED` under host 1-minute load average `5.35` on 12 CPUs):
      `4445 passed, 1 skipped, 11 warnings in 88.99s (0:01:28)` (`0 unlisted slow tests`)
      Corroborated with `aw suite` (exit `0`):
      `4445 passed, 1 skipped, 11 warnings in 69.67s (0:01:09)`
    - (5) `aw check meta` (exit `0`):
      `0 metadata drift findings across 3929 record(s)`
    - (6) `aw sanitize --agent` (exit `0`):
      `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11876,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`) or authorized automated clearance (`status: auto-approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`). Do not expand scope casually; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 78xey-pud52 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run`, `aw agy run`, `aw codex run`, or `aw kiro run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 78xey-pud52 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 78xey-pud52 --actor <agent/model> --message "<summary>" --apply` on completion.

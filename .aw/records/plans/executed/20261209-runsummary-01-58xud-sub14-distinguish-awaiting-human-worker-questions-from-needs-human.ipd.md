---
id: 58xud-sub14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/58xud-sub14.jsonl; use `aw show 58xud-sub14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Distinguish awaiting-human worker questions from needs_human_approval in run summary

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the disposition classification bug in `agent_workflows/run_selection_policy.py::derive_item_disposition` where queue entries parked in `awaiting-human` status with `needs_input=True` are classified as `needs_human_approval` ("frozen awaiting human approval; reviewed but not approved, so it was never dispatched") and receive the `aw ipd set approved` remedy instead of `aw runs answer` and `aw <host> run resume`. This Implementation Plan Document (IPD) implements graduated backlog item `22sef-xux91` by introducing a distinct `DISPOSITION_AWAITING_HUMAN` classification and remedy in `agent_workflows/run_selection_policy.py`, reporting dispatched `awaiting-human` items accurately in the end-of-run verdict and totals, passing host and run identity from `agent_workflows/runner_shared.py::run_queue_core`, guarding `agent_workflows/render_stream.py::queue_performed_no_work` against dispatched queues, and adding behavioral unit and runner-exit tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Classify `awaiting-human` distinctly and render its remedy and verdict

- [x] E-01 In `agent_workflows/run_selection_policy.py`, add `_AWAITING_HUMAN_STATUS = "awaiting-human"`, `DISPOSITION_AWAITING_HUMAN = "awaiting_human"`, and `DISPOSITION_AWAITING_HUMAN_GLOSS = "parked awaiting human answers to open questions"` outside `SKIP_REASONS` and `SKIP_REASON_LABELS`, and add `DISPOSITION_REMEDIES[DISPOSITION_AWAITING_HUMAN]` recommending `aw runs answer <run-id>` and `aw <host> run resume <run-id>`. In `derive_item_disposition`, check `status == _AWAITING_HUMAN_STATUS` after recorded `Refusal` and before `bool(get("needs_input"))`. Add `_format_remedy` plus optional `host` and `run_id` keyword parameters on `summarize_dispositions` and `render_disposition_summary`. In `render_disposition_summary`, render `DISPOSITION_AWAITING_HUMAN_GLOSS` and track `dispatched_awaiting` separately from `dispatched_refused` in verdicts and `total:` lines.
  - Depends on: none
  - Expected outcome: `derive_item_disposition` returns `DISPOSITION_AWAITING_HUMAN` (never `SKIP_NEEDS_HUMAN_APPROVAL`) for any `status == "awaiting-human"` queue entry without a recorded `Refusal`. `SKIP_REASONS` and `SKIP_REASON_LABELS` retain spec `76hik-sih74`'s closed six-code vocabulary so `skip_reason_text(DISPOSITION_AWAITING_HUMAN)` raises `ValueError`. `render_queue_dispositions` and `render_disposition_summary` display `awaiting_human` with its gloss and `aw runs answer` plus `aw <host> run resume` remedy (substituting concrete `host` and `run_id` when supplied). Dispatched `awaiting-human` items do not trigger `NO WORK WAS PERFORMED` or `dispatched but refused`, and all `total:` components sum to `matched`. Both `python3 -m ruff check --select F agent_workflows/run_selection_policy.py` and `python3 -m mypy agent_workflows/run_selection_policy.py` exit `0`.
  - Execution state: performed

### Task group 2: Pass host and run ID from shared runner exit and guard zero-dispatch predicate

- [x] E-02 In `agent_workflows/runner_shared.py::run_queue_core`, pass `host=binding.host_key` and `run_id=str(state.get("run_id") or "") or None` to the shared `render_disposition_summary` call so all hosts (`oc`, `agy`, `codex`, `kiro`) print concrete `aw runs answer <run-id>` and `aw <host> run resume <run-id>` commands. In `agent_workflows/render_stream.py::queue_performed_no_work`, return `False` when any queue entry is a mapping with truthy `attempts`.
  - Depends on: E-01
  - Expected outcome: Live end-of-run summaries printed by `runner_shared.run_queue_core` substitute the active host key and run ID into `DISPOSITION_AWAITING_HUMAN` remedies. `render_stream.queue_performed_no_work` returns `False` for dispatched `awaiting-human` queues (`attempts` non-empty) and continues returning `True` for zero-dispatch queues (`attempts=[]`, including preflight-parked `awaiting-human` and `needs_human_approval` items). Both `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/render_stream.py` exit `0`.
  - Execution state: performed

### Task group 3: Add behavioral unit tests and runner end-of-run summary tests

- [x] E-03 Add behavioral tests in `tests/test_run_selection_policy.py`, `tests/test_zero_dispatch_outcome.py`, `tests/test_oc_runipd.py`, and `tests/test_agy_runipd_cli.py` covering five areas: (a) `derive_item_disposition` for dispatched `awaiting-human`, preflight-parked `awaiting-human`, `awaiting-human` without `needs_input`, recorded `Refusal` precedence over `awaiting-human`, and unchanged `reviewed` + `needs_input=True` classification as `SKIP_NEEDS_HUMAN_APPROVAL`; (b) closed-vocabulary invariants (`DISPOSITION_AWAITING_HUMAN` absent from `SKIP_REASONS`, `SKIP_REASON_LABELS`, and `DISPOSITIONS_NEEDING_NO_REMEDY`; `skip_reason_text` raises `ValueError`; `remedy_for_disposition` returns the `aw runs answer` and `aw <host> run resume` remedy); (c) `render_queue_dispositions`, `summarize_dispositions`, and `render_disposition_summary` for dispatched `awaiting-human` (with default placeholders, whitespace-only fallback, and concrete `host`/`run_id`), preflight-parked `awaiting-human`, and mixed queues (with `executed`, dispatched `Refusal`, and `needs_human_approval`), verifying partition sums and line/summary agreement; (d) `render_stream.queue_performed_no_work` returning `False` for dispatched `awaiting-human` and `True` for preflight-parked `awaiting-human`; and (e) `EndOfRunDispositionSummaryTests` (`tests/test_oc_runipd.py`, via `driver.run_queue`) and `AgyEndOfRunDispositionSummaryTests` (`tests/test_agy_runipd_cli.py`, via `agy_runipd.run_queue`) exercising a dispatched `awaiting-human` item and asserting concrete `aw runs answer run-test` and `aw oc run resume run-test` / `aw agy run resume run-test` remedies in stdout.
  - Depends on: E-01, E-02
  - Expected outcome: Every new and existing test in `tests/test_run_selection_policy.py`, `tests/test_zero_dispatch_outcome.py`, `tests/test_oc_runipd.py`, and `tests/test_agy_runipd_cli.py` passes via `python3 -m pytest`, asserting observable return values, rendered text, and counts without source inspection or code-pinning assertions; `python3 -m ruff check --select F tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` exits `0`.
  - Execution state: performed

### Task group 4: Verify across static checks, test suites, and repository integrity gates

- [x] E-04 Run static checks (`python3 -m ruff check --select F` on all modified files and `python3 -m mypy` on all modified source modules), targeted pytest suites (`python3 -m pytest tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_run_summary_table.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py`), bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and repository integrity checks (`aw check meta`, `aw check release-gates`, `aw sanitize --agent`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `21bis-mex58` (`midrun-question-surfacing.spec.md`, R3.1) and specification `40guz-bip54` (`cross-artifact-lifecycle-symbols-and-ansi-status-styling.spec.md`) define `awaiting-human` as a non-terminal queue item status where an item is parked waiting for human answers to open questions while its lane is preserved.
- `agent_workflows/runner_shared.py` sets `status = AWAITING_HUMAN_STATUS` (`"awaiting-human"`) together with `item[NEEDS_INPUT_KEY] = True` (and no `Refusal` record) at three production sites:
  - Preflight blocking open-question park in `agent_workflows/runner_shared.py::_initialize_run_core_once` (`preflight_parked = True`, `attempts = []`).
  - Execute-turn gating worker question park in `agent_workflows/runner_shared.py::execute_item_core` (`attempts` non-empty).
  - Review-turn gating worker question park in `agent_workflows/runner_shared.py::execute_item_core` (`emergent_parked = True`, `attempts` non-empty).
- `agent_workflows/run_selection_policy.py` intentionally imports only `selectors` and `status_set` at module level (never `runner_shared` or `render_stream`) to remain pure and cycle-free.
- `agent_workflows/run_selection_policy.py::SKIP_REASONS` and `SKIP_REASON_LABELS` mirror spec `76hik-sih74`'s closed six-code skip vocabulary (`needs_human_approval`, `dependency_not_met`, `dependency_not_met_external`, `ipd_already_executed`, `type_or_status_not_runnable`, `host_capability_unavailable`), pinned by `tests/test_run_selection_policy.py::test_the_skip_reason_set_is_closed_and_uses_the_spec_names`. Non-skip disposition codes (`DISPOSITION_ACTED_ON = "acted_on"` and `DISPOSITION_MALFORMED_ENTRY = "malformed_entry"`) live outside `SKIP_REASONS` and `SKIP_REASON_LABELS` so `skip_reason_text` stays fail-closed (F-13/F-14).
- All four runner hosts (`oc`, `agy`, `codex`, `kiro`) share the single end-of-run disposition summary call site in `agent_workflows/runner_shared.py::run_queue_core`, expose `binding.host_key` (`"oc"`, `"agy"`, `"codex"`, `"kiro"`), and support `aw <host> run resume <run-id>` alongside `aw runs answer <run-id>` (verified via `--help` on all four hosts and `aw runs answer --help`).
- Bare `python3 -m pytest` is the required full test invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `derive_item_disposition` classifies `awaiting-human` entries as `needs_human_approval`. | `agent_workflows/run_selection_policy.py::derive_item_disposition`, `agent_workflows/runner_shared.py::execute_item_core`, `agent_workflows/runner_shared.py::_initialize_run_core_once` | All three `AWAITING_HUMAN_STATUS` producers set `item["status"] = "awaiting-human"` and `item["needs_input"] = True` without a `Refusal` record. `derive_item_disposition` checks `if bool(get("needs_input")):` without checking `status == "awaiting-human"` first, returning `SKIP_NEEDS_HUMAN_APPROVAL` (`"frozen awaiting human approval; reviewed but not approved, so it was never dispatched"`). Observed in live trial plan `80pih-beh89` and reproduced directly against `render_queue_dispositions` and `render_disposition_summary`. | An approved, dispatched item parked on worker questions (or preflight open questions) is mislabeled as unapproved and never dispatched, and the summary instructs the operator to run `aw ipd set approved` instead of `aw runs answer` and `aw <host> run resume`. |
| `render_disposition_summary` counts dispatched `awaiting-human` items as `dispatched but refused`. | `agent_workflows/run_selection_policy.py::render_disposition_summary` | `render_disposition_summary` counts every dispatched entry (`bool(entry.get("attempts"))`) whose `decided.code != DISPOSITION_ACTED_ON` in `dispatched_refused`, printing `dispatched 1, but 1 ended refused/blocked before landing` and `total: 1 matched, 0 acted on, 1 dispatched but refused, 0 not acted on`. | Even after adding a distinct `awaiting_human` disposition code, the closing verdict and `total:` line would misreport a worker question park as a refusal unless `dispatched_awaiting` is tracked separately from `dispatched_refused`. |
| `render_disposition_summary` lacks host and run ID context from the live runner. | `agent_workflows/runner_shared.py::run_queue_core`, `agent_workflows/run_selection_policy.py::render_disposition_summary` | `run_queue_core` invokes `render_disposition_summary(state.get("queue", []), refusal_reader=..., in_queue_id6s=...)` without passing `binding.host_key` or `state.get("run_id")`, even though both are already in scope at that call site. | Operators running `aw oc run`, `aw agy run`, `aw codex run`, or `aw kiro run` would see generic `<host>` and `<run-id>` placeholders instead of copy-ready `aw runs answer <run-id>` and `aw <host> run resume <run-id>` commands. |
| `queue_performed_no_work` returns `True` for a dispatched `awaiting-human` queue. | `agent_workflows/render_stream.py::queue_performed_no_work` | `queue_performed_no_work` returns `True` whenever `acted == 0` and any disposition has a remedy, without checking whether any item has recorded `attempts`. Reproduced on a single-item dispatched `awaiting-human` queue (`attempts=[{"number": 1, "disposition": "awaiting-human"}]`), where it returns `True`. | The predicate contradicts its own contract ("True when this run dispatched nothing AND at least one artifact carries an actionable remedy") and disagrees with `render_disposition_summary` for dispatched `awaiting-human` runs. |

## Proposed changes (ordered, validatable)

### 1. Add `DISPOSITION_AWAITING_HUMAN` classification, remedy, and verdict handling in `agent_workflows/run_selection_policy.py` (`E-01`)

1. Beside `DISPOSITION_ACTED_ON` and `DISPOSITION_MALFORMED_ENTRY`, define three constants (deliberately outside `SKIP_REASONS` and `SKIP_REASON_LABELS` to preserve spec `76hik-sih74`'s closed six-code skip vocabulary and `skip_reason_text` fail-closed behavior, matching F-13/F-14):
   ```python
   #: Queue status token matching ``runner_shared.AWAITING_HUMAN_STATUS`` (literal to keep module purity).
   _AWAITING_HUMAN_STATUS = "awaiting-human"

   #: Disposition count key for an item parked in ``awaiting-human`` waiting on human answers.
   #: Deliberately outside SKIP_REASONS and SKIP_REASON_LABELS (spec 76hik-sih74 closed vocabulary, F-13/F-14).
   DISPOSITION_AWAITING_HUMAN = "awaiting_human"

   #: Human gloss for an item parked awaiting human answers to open questions.
   DISPOSITION_AWAITING_HUMAN_GLOSS = "parked awaiting human answers to open questions"
   ```
2. Add `DISPOSITION_AWAITING_HUMAN` to `DISPOSITION_REMEDIES`:
   ```python
   DISPOSITION_AWAITING_HUMAN: (
       "answer open questions with `aw runs answer <run-id>`, then resume the run with "
       "`aw <host> run resume <run-id>`"
   ),
   ```
   Leave `DISPOSITIONS_NEEDING_NO_REMEDY` unchanged so `remedy_for_disposition(DISPOSITION_AWAITING_HUMAN)` returns this remedy (not `None` and not `REMEDY_UNKNOWN_TEXT`).
3. Update `derive_item_disposition` precedence so `status == _AWAITING_HUMAN_STATUS` is checked immediately after step 1 (recorded `Refusal`) and before step 2 (`if bool(get("needs_input")):`):
   ```python
   if status == _AWAITING_HUMAN_STATUS:
       return ItemDisposition(
           DISPOSITION_AWAITING_HUMAN,
           "{0} ({1})".format(
               DISPOSITION_AWAITING_HUMAN,
               DISPOSITION_AWAITING_HUMAN_GLOSS,
           ),
       )
   ```
   Update the `derive_item_disposition` docstring to document the new step in the precedence order.
4. Add a pure helper `_format_remedy(remedy: Optional[str], *, host: Optional[str] = None, run_id: Optional[str] = None) -> Optional[str]` that returns `remedy` unchanged when `remedy is None`, substitutes `<host>` with `host.strip()` only when `isinstance(host, str) and host.strip()` (so whitespace-only values preserve `<host>`), and substitutes `<run-id>` with `run_id.strip()` only when `isinstance(run_id, str) and run_id.strip()` (so whitespace-only values preserve `<run-id>`).
5. Add optional keyword-only parameters `host: Optional[str] = None` and `run_id: Optional[str] = None` to `summarize_dispositions` and `render_disposition_summary` (defaulting to `None` for backwards compatibility). In `summarize_dispositions`, format each bucket's remedy through `_format_remedy(..., host=host, run_id=run_id)`. In `render_disposition_summary`, pass `host=host, run_id=run_id` to `summarize_dispositions`.
6. In `render_disposition_summary`:
   - Resolve `label` as `ACTED_REASON_LABEL` for `DISPOSITION_ACTED_ON`, `DISPOSITION_AWAITING_HUMAN_GLOSS` for `DISPOSITION_AWAITING_HUMAN`, and `SKIP_REASON_LABELS.get(code, "")` for all other codes (keeping `SKIP_REASON_LABELS` closed).
   - Add module-level verdict templates:
     ```python
     SUMMARY_DISPATCHED_AWAITING_HUMAN_VERDICT = (
         "This run matched {matched} artifact(s) and dispatched {dispatched}, "
         "with {awaiting} parked awaiting human answers. See the remedies below."
     )
     SUMMARY_DISPATCHED_MIXED_VERDICT = (
         "This run matched {matched} artifact(s) and dispatched {dispatched}: "
         "{awaiting} parked awaiting human answers and {refused} ended refused/blocked "
         "before landing. See the remedies below."
     )
     ```
   - Partition dispatched non-acted entries (`isinstance(entry, Mapping) and bool(entry.get("attempts"))`) into two disjoint counts:
     - `dispatched_awaiting`: entries with `decided.code == DISPOSITION_AWAITING_HUMAN`.
     - `dispatched_refused`: entries with `decided.code not in (DISPOSITION_ACTED_ON, DISPOSITION_AWAITING_HUMAN)`.
     - `not_dispatched = max(0, skipped - dispatched_awaiting - dispatched_refused)`.
   - Select the verdict line as follows:
     - `acted == 0 and dispatched_awaiting == 0 and dispatched_refused == 0`: `SUMMARY_NO_ACTION_VERDICT.format(matched=matched)` (unchanged).
     - `acted == 0 and dispatched_awaiting > 0 and dispatched_refused == 0`: `SUMMARY_DISPATCHED_AWAITING_HUMAN_VERDICT.format(matched=matched, dispatched=dispatched_awaiting, awaiting=dispatched_awaiting)`.
     - `acted == 0 and dispatched_refused > 0 and dispatched_awaiting == 0`: `SUMMARY_DISPATCHED_REFUSED_VERDICT.format(matched=matched, dispatched=dispatched_refused, refused=dispatched_refused)` (unchanged).
     - `acted == 0 and dispatched_awaiting > 0 and dispatched_refused > 0`: `SUMMARY_DISPATCHED_MIXED_VERDICT.format(matched=matched, dispatched=dispatched_awaiting + dispatched_refused, awaiting=dispatched_awaiting, refused=dispatched_refused)`.
     - `acted > 0 and dispatched_awaiting > 0`: compose a concise partial verdict naming `{matched}`, `{acted} acted on`, `{dispatched_awaiting} parked awaiting human answers`, plus `{dispatched_refused} ended refused/blocked` when `dispatched_refused > 0` and `{not_dispatched} not acted on` when `not_dispatched > 0`, ending with `"See the remedies below."`.
     - `acted > 0 and skipped > 0` (with `dispatched_awaiting == 0`): `SUMMARY_PARTIAL_VERDICT.format(matched=matched, acted=acted, skipped=skipped)` (unchanged).
     - Otherwise: `SUMMARY_ALL_ACTED_VERDICT.format(matched=matched)` (unchanged).
   - Format the `total:` line so every partition component sums to `matched` while keeping existing outputs byte-identical when `dispatched_awaiting == 0`:
     - `dispatched_awaiting == 0 and dispatched_refused == 0`: `"  total: {matched} matched, {acted} acted on, {skipped} not acted on"`.
     - `dispatched_awaiting == 0 and dispatched_refused > 0`: `"  total: {matched} matched, {acted} acted on, {dispatched_refused} dispatched but refused, {not_dispatched} not acted on"`.
     - `dispatched_awaiting > 0 and dispatched_refused == 0`: `"  total: {matched} matched, {acted} acted on, {dispatched_awaiting} awaiting human, {not_dispatched} not acted on"`.
     - `dispatched_awaiting > 0 and dispatched_refused > 0`: `"  total: {matched} matched, {acted} acted on, {dispatched_awaiting} awaiting human, {dispatched_refused} dispatched but refused, {not_dispatched} not acted on"`.

```mermaid
flowchart TD
    A["Queue entry arrives at derive_item_disposition"] --> B{"Mapping?"}
    B -->|No| C["DISPOSITION_MALFORMED_ENTRY"]
    B -->|Yes| D{"Recorded Refusal?"}
    D -->|Yes| E["Refusal code, reason, and remedy"]
    D -->|No| F{"status == awaiting-human?"}
    F -->|Yes| G["DISPOSITION_AWAITING_HUMAN with aw runs answer + resume remedy"]
    F -->|No| H{"needs_input truthy?"}
    H -->|Yes| I["SKIP_NEEDS_HUMAN_APPROVAL with aw ipd set approved remedy"]
    H -->|No| J["Existing dependency, executed, not-runnable, or DISPOSITION_ACTED_ON rules"]
    G --> K{"render_disposition_summary: attempts non-empty?"}
    K -->|Yes| L["Count in dispatched_awaiting; emit awaiting-human verdict and total"]
    K -->|No| M["Count in not_dispatched; preflight park keeps zero-dispatch verdict"]
```

### 2. Wire host and run ID at shared runner exit and guard `queue_performed_no_work` (`E-02`)

1. In `agent_workflows/runner_shared.py::run_queue_core`, update the shared `_mod("render_disposition_summary", _shared_render_disposition_summary)` call to pass:
   ```python
   host=binding.host_key,
   run_id=str(state.get("run_id") or "") or None,
   ```
   This single call site serves `oc`, `agy`, `codex`, and `kiro` runners uniformly.
2. In `agent_workflows/render_stream.py::queue_performed_no_work`, add an early guard after `if not queue: return False`:
   ```python
   if any(isinstance(it, Mapping) and bool(it.get("attempts")) for it in queue):
       return False
   ```
   Any run that dispatched at least one turn (`attempts` non-empty) cannot be classified as having performed no work, while zero-dispatch runs (`attempts=[]` or non-mapping entries) retain their exact existing behavior.

### 3. Add behavioral unit and end-of-run summary tests (`E-03`)

1. In `tests/test_run_selection_policy.py`:
   - Add tests verifying `derive_item_disposition` classifies `status="awaiting-human"` with `needs_input=True` and non-empty `attempts`, with `needs_input=True` and `attempts=[]` (preflight-parked), and without `needs_input` as `DISPOSITION_AWAITING_HUMAN` with `DISPOSITION_AWAITING_HUMAN_GLOSS`, and verifies a recorded `Refusal` still takes precedence over `status="awaiting-human"`.
   - Add a closed-vocabulary invariant test verifying `DISPOSITION_AWAITING_HUMAN` is absent from `SKIP_REASONS`, `SKIP_REASON_LABELS`, and `DISPOSITIONS_NEEDING_NO_REMEDY`, that `skip_reason_text(DISPOSITION_AWAITING_HUMAN)` raises `ValueError`, and that `remedy_for_disposition(DISPOSITION_AWAITING_HUMAN)` returns the `aw runs answer` and `aw <host> run resume` remedy (not `None` and not `REMEDY_UNKNOWN_TEXT`).
   - Add tests for `render_queue_dispositions`, `summarize_dispositions`, and `render_disposition_summary`:
     - Dispatched `awaiting-human` single item with default arguments (`aw runs answer <run-id>`, `aw <host> run resume <run-id>`) and with `host="oc", run_id="run-oc-1"` and `host="agy", run_id="run-agy-2"`: assert `awaiting_human (1): parked awaiting human answers to open questions`, `total: 1 matched, 0 acted on, 1 awaiting human, 0 not acted on`, and absence of `needs_human_approval`, `aw ipd set approved`, `NO WORK WAS PERFORMED`, `nothing was dispatched`, and `dispatched but refused`.
     - Preflight-parked `awaiting-human` single item (`attempts=[]`): assert `NO WORK WAS PERFORMED`, `awaiting_human (1)`, and `aw runs answer` plus `resume` remedy, and absence of `needs_human_approval`.
     - Mixed queues: (i) dispatched `awaiting-human` + `executed` (with `attempts`), (ii) dispatched `awaiting-human` + dispatched `fail-gate` `Refusal`, and (iii) dispatched `awaiting-human` + unapproved `reviewed` (`needs_input=True`, `attempts=[]`), asserting partition sums equal `len(queue)` and `render_queue_dispositions` agrees with `render_disposition_summary` on every code.
     - Regression assertion: `reviewed` item with `needs_input=True` and `attempts=[]` still classifies as `SKIP_NEEDS_HUMAN_APPROVAL` with `aw ipd set approved`.
2. In `tests/test_zero_dispatch_outcome.py`:
   - Add a behavioral test verifying `render_stream.queue_performed_no_work` returns `False` for a dispatched `awaiting-human` queue (`attempts=[{"number": 1, "disposition": "awaiting-human"}]`, `needs_input=True`) and `True` for a preflight-parked `awaiting-human` queue (`attempts=[]`, `needs_input=True`).
3. In `tests/test_oc_runipd.py::EndOfRunDispositionSummaryTests` and `tests/test_agy_runipd_cli.py::AgyEndOfRunDispositionSummaryTests`:
   - Add a behavioral end-of-run test via `self._run_and_capture` (which invokes `driver.run_queue` in `tests/test_oc_runipd.py` and `agy_runipd.run_queue` in `tests/test_agy_runipd_cli.py`, both with fixture `run_id="run-test"`) using a single approved, dispatched `awaiting-human` item (`needs_input=True`, `attempts=[{"number": 1, "disposition": "awaiting-human"}]`). Assert that captured stdout contains `awaiting_human (1)`, `aw runs answer run-test`, and `aw oc run resume run-test` (in `tests/test_oc_runipd.py`) or `aw agy run resume run-test` (in `tests/test_agy_runipd_cli.py`), and omits `needs_human_approval`, `aw ipd set approved`, `NO WORK WAS PERFORMED`, and `dispatched but refused`.

### 4. Verification pass (`E-04`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if host-load wall-time budget triggers), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path in `Scope-Paths` (`agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `tests/test_run_selection_policy.py`, `tests/test_zero_dispatch_outcome.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`) is directly required to classify `awaiting-human` separately from `needs_human_approval`, render accurate verdicts and host/run-aware remedies, keep `queue_performed_no_work` consistent on dispatched queues, and verify behavior at both unit and runner-exit levels.
- Under-scope: none. A repository-wide search across `agent_workflows/` confirmed that `agent_workflows/run_selection_policy.py::derive_item_disposition` is the single disposition classifier consumed by `render_queue_dispositions`, `summarize_dispositions`, `render_disposition_summary`, and `render_stream.queue_performed_no_work`, and that `agent_workflows/runner_shared.py::run_queue_core` is the single end-of-run summary print site shared by `oc`, `agy`, `codex`, and `kiro`.

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/render_stream.py tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source modules: `python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/render_stream.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_run_summary_table.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Specification `76hik-sih74` defines the closed six-code skip-reason set preserved in `SKIP_REASONS` and `SKIP_REASON_LABELS`, and specification `21bis-mex58` R3.1 already defines `awaiting-human` as a non-terminal run disposition answered via `aw runs answer` and resumed via `aw <host> run resume`. No spec or user-facing documentation changes are required; module docstrings and comments in `agent_workflows/run_selection_policy.py` are updated alongside the code in `E-01`.

## Open questions

### OQ-01: Should `DISPOSITION_AWAITING_HUMAN` remain outside `SKIP_REASONS` and `SKIP_REASON_LABELS`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. `tests/test_run_selection_policy.py::test_the_skip_reason_set_is_closed_and_uses_the_spec_names` pins `SKIP_REASONS` to spec `76hik-sih74`'s six skip-reason codes, and `agent_workflows/run_selection_policy.py` (F-13/F-14) establishes that non-skip disposition codes (`DISPOSITION_ACTED_ON`, `DISPOSITION_MALFORMED_ENTRY`) stay outside `SKIP_REASONS` and `SKIP_REASON_LABELS` so `skip_reason_text` remains fail-closed. `awaiting-human` is spec `21bis-mex58` R3.1's non-terminal question-park state rather than a spec `76hik-sih74` skip reason, so keeping `DISPOSITION_AWAITING_HUMAN = "awaiting_human"` beside `DISPOSITION_MALFORMED_ENTRY` follows the established module invariant without breaking existing contract tests. Recommendation strength: very strong.

### OQ-02: Should `derive_item_disposition` classify both dispatched worker-question parks and preflight-parked blocking open-question (OQ) entries as `DISPOSITION_AWAITING_HUMAN`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. All three `AWAITING_HUMAN_STATUS` producers in `agent_workflows/runner_shared.py` (`_initialize_run_core_once` preflight park, `execute_item_core` execute park, and `execute_item_core` review park) set `status = "awaiting-human"` and `needs_input = True` without a `Refusal` record, and all three require the same operator action (`aw runs answer` followed by `aw <host> run resume`), never `aw ipd set approved`. Distinguishing dispatched (`bool(entry.get("attempts"))`) from preflight (`not entry.get("attempts")`) in `render_disposition_summary` and `render_stream.queue_performed_no_work` ensures dispatched worker questions report `dispatched N` (not `NO WORK WAS PERFORMED` and not `dispatched but refused`) while preflight parks accurately report that nothing was dispatched yet. Recommendation strength: very strong.

### OQ-03: Should `render_disposition_summary` substitute `<host>` and `<run-id>` via optional keyword-only parameters passed from `agent_workflows/runner_shared.py::run_queue_core`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. All four runner hosts (`oc`, `agy`, `codex`, `kiro`) share `agent_workflows/runner_shared.py::run_queue_core`, expose `binding.host_key`, and support `aw <host> run resume <run-id>` (verified via `--help`). Optional keyword-only `host: Optional[str] = None` and `run_id: Optional[str] = None` preserve every existing pure call site (`render_disposition_summary(queue)`) with `<host>` and `<run-id>` placeholders while giving live operators exact copy-ready commands. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/run_selection_policy.py` showing `_AWAITING_HUMAN_STATUS`, `DISPOSITION_AWAITING_HUMAN`, `DISPOSITION_AWAITING_HUMAN_GLOSS`, `DISPOSITION_REMEDIES[DISPOSITION_AWAITING_HUMAN]`, the `derive_item_disposition` check before `bool(get("needs_input"))`, `_format_remedy`, optional `host`/`run_id` parameters on `summarize_dispositions` and `render_disposition_summary`, and separate `dispatched_awaiting` handling in verdicts and `total:` lines, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/run_selection_policy.py` and `python3 -m mypy agent_workflows/run_selection_policy.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/run_selection_policy.py b/agent_workflows/run_selection_policy.py
    index c4fdf4be9..66a7f0d52 100644
    --- a/agent_workflows/run_selection_policy.py
    +++ b/agent_workflows/run_selection_policy.py
    @@ -1809,6 +1809,16 @@ class ItemDisposition(NamedTuple):
     #: acted-on artifacts fall outside the partition.
     DISPOSITION_ACTED_ON = "acted_on"

    +#: Queue status token matching ``runner_shared.AWAITING_HUMAN_STATUS`` (literal to keep module purity).
    +_AWAITING_HUMAN_STATUS = "awaiting-human"
    +
    +#: Disposition count key for an item parked in ``awaiting-human`` waiting on human answers.
    +#: Deliberately outside SKIP_REASONS and SKIP_REASON_LABELS (spec 76hik-sih74 closed vocabulary, F-13/F-14).
    +DISPOSITION_AWAITING_HUMAN = "awaiting_human"
    +
    +#: Human gloss for an item parked awaiting human answers to open questions.
    +DISPOSITION_AWAITING_HUMAN_GLOSS = "parked awaiting human answers to open questions"
    +
     #: The count key for a queue entry that is not a mapping (malformed or unreadable).
     #: Deliberately NOT added to SKIP_REASONS (which mirrors spec 76hik-sih74's closed reason vocabulary, F-13)
     #: and deliberately NOT added to SKIP_REASON_LABELS (which skip_reason_text tests membership against,
    @@ -1886,13 +1896,16 @@ def derive_item_disposition(
           1. A recorded `Refusal` (`orchprobe` `47sav-zer94`) wins, because a producer that explicitly said why
              it refused THIS item is more specific than anything inferable from its status. Its own
              ``code`` becomes the count key and its own ``remedy`` travels with it.
    -      2. Then the durable needs-approval flag (`runnoop` `49bah-vox50`), which is the measured case this
    +      2. Then ``status == "awaiting-human"`` (spec `21bis-mex58` R3.1), which parks an item on
    +         open questions awaiting human answers (`DISPOSITION_AWAITING_HUMAN`) even though runner
    +         producers also set `needs_input=True`.
    +      3. Then the durable needs-approval flag (`runnoop` `49bah-vox50`), which is the measured case this
              whole Set exists for.
    -      3. Then the dependency reasons, which NAME the unmet edge.
    -      4. Then `executed`, which is a real disposition and not a defect.
    -      5. Then a queue status that is terminal without the run having acted, which is the honest
    +      4. Then the dependency reasons, which NAME the unmet edge.
    +      5. Then `executed`, which is a real disposition and not a defect.
    +      6. Then a queue status that is terminal without the run having acted, which is the honest
              "not runnable" answer.
    -      6. Otherwise the artifact was acted on (or is still in flight) and carries
    +      7. Otherwise the artifact was acted on (or is still in flight) and carries
              :data:`DISPOSITION_ACTED_ON`, whose line text is :data:`ACTED_REASON_LABEL`.

         ``in_queue_id6s`` is an optional membership signal (`31ned-waq94` `70feg-zeg88` E-01). When supplied,
    @@ -1931,6 +1944,15 @@ def derive_item_disposition(
                 str(remedy).strip() if isinstance(remedy, str) and remedy.strip() else None,
             )

    +    if status == _AWAITING_HUMAN_STATUS:
    +        return ItemDisposition(
    +            DISPOSITION_AWAITING_HUMAN,
    +            "{0} ({1})".format(
    +                DISPOSITION_AWAITING_HUMAN,
    +                DISPOSITION_AWAITING_HUMAN_GLOSS,
    +            ),
    +        )
    +
         if bool(get("needs_input")):
             return ItemDisposition(
                 SKIP_NEEDS_HUMAN_APPROVAL,
    @@ -2163,6 +2185,10 @@ DISPOSITION_REMEDIES: Mapping[str, str] = {
             "inspect the refused capability with `aw host capabilities`, then run the item on a host that "
             "satisfies it"
         ),
    +    DISPOSITION_AWAITING_HUMAN: (
    +        "answer open questions with `aw runs answer <run-id>`, then resume the run with "
    +        "`aw <host> run resume <run-id>`"
    +    ),
         DISPOSITION_MALFORMED_ENTRY: (
             "inspect the run record with `aw runs show <target>` to diagnose the corrupt or "
             "non-mapping entry; preserve the run directory as durable evidence rather than deleting it"
    @@ -2244,6 +2270,21 @@ SUMMARY_DISPATCHED_REFUSED_VERDICT = (
         "but {refused} ended refused/blocked before landing. See the remedies below."
     )

    +#: The verdict line when artifacts WERE dispatched (have recorded attempts) and ended parked
    +#: awaiting human answers to open questions rather than refused/blocked.
    +SUMMARY_DISPATCHED_AWAITING_HUMAN_VERDICT = (
    +    "This run matched {matched} artifact(s) and dispatched {dispatched}, "
    +    "with {awaiting} parked awaiting human answers. See the remedies below."
    +)
    +
    +#: The verdict line when artifacts WERE dispatched and some ended parked awaiting human answers
    +#: while others ended refused/blocked before landing.
    +SUMMARY_DISPATCHED_MIXED_VERDICT = (
    +    "This run matched {matched} artifact(s) and dispatched {dispatched}: "
    +    "{awaiting} parked awaiting human answers and {refused} ended refused/blocked "
    +    "before landing. See the remedies below."
    +)
    +
     #: The verdict line for a run that acted on some but not all of what it matched.
     SUMMARY_PARTIAL_VERDICT = "This run matched {matched} artifact(s) and acted on {acted}; {skipped} were not acted on."

    @@ -2253,11 +2294,30 @@ SUMMARY_ALL_ACTED_VERDICT = (
     )


    +def _format_remedy(
    +    remedy: Optional[str],
    +    *,
    +    host: Optional[str] = None,
    +    run_id: Optional[str] = None,
    +) -> Optional[str]:
    +    """Substitute concrete host and run ID into remedy placeholders when non-empty."""
    +    if remedy is None:
    +        return None
    +    formatted = remedy
    +    if isinstance(host, str) and host.strip():
    +        formatted = formatted.replace("<host>", host.strip())
    +    if isinstance(run_id, str) and run_id.strip():
    +        formatted = formatted.replace("<run-id>", run_id.strip())
    +    return formatted
    +
    +
     def summarize_dispositions(
         entries: Sequence[Mapping[str, object]],
         refusal_reader: Optional[Callable[..., object]] = None,
         *,
         in_queue_id6s: Optional[Iterable[object]] = None,
    +    host: Optional[str] = None,
    +    run_id: Optional[str] = None,
     ) -> "Tuple[Tuple[str, int, Optional[str]], ...]":
         """Count matched artifacts per DISPOSITION, with each disposition's remedy, in render order.

    @@ -2269,7 +2329,8 @@ def summarize_dispositions(
         ``remedy`` is the per-disposition remedy from :func:`remedy_for_disposition`, EXCEPT where a
         recorded `Refusal` supplied its own (`orchprobe` `47sav-zer94`), in which case that record's remedy is
         reported for its code. First record wins for a given code, so a second item refused under the
    -    same code cannot silently replace the remedy the reader is shown.
    +    same code cannot silently replace the remedy the reader is shown. When ``host`` or ``run_id``
    +    is a non-empty string, ``<host>`` and ``<run-id>`` placeholders in the remedy are substituted.

         ``in_queue_id6s`` is forwarded unchanged to :func:`derive_item_disposition`.

    @@ -2289,7 +2350,8 @@ def summarize_dispositions(
             if code not in counts:
                 counts[code] = 0
                 seen_order.append(code)
    -            remedies[code] = decided.remedy or remedy_for_disposition(code)
    +            raw_remedy = decided.remedy or remedy_for_disposition(code)
    +            remedies[code] = _format_remedy(raw_remedy, host=host, run_id=run_id)
             counts[code] += 1

         ordered: List[str] = [code for code in SKIP_REASONS if code in counts]
    @@ -2309,6 +2371,8 @@ def render_disposition_summary(
         header: str = SUMMARY_HEADER,
         refusal_reader: Optional[Callable[..., object]] = None,
         in_queue_id6s: Optional[Iterable[object]] = None,
    +    host: Optional[str] = None,
    +    run_id: Optional[str] = None,
     ) -> List[str]:
         """The closing block: an honest verdict, per-disposition counts, and each remedy.

    @@ -2327,13 +2391,20 @@ def render_disposition_summary(
         construction rather than by test.
         """

    -    rows = summarize_dispositions(entries, refusal_reader, in_queue_id6s=in_queue_id6s)
    +    rows = summarize_dispositions(
    +        entries,
    +        refusal_reader,
    +        in_queue_id6s=in_queue_id6s,
    +        host=host,
    +        run_id=run_id,
    +    )
         if not rows:
             return []

         matched = sum(count for _code, count, _remedy in rows)
         acted = sum(count for code, count, _remedy in rows if code == DISPOSITION_ACTED_ON)
         skipped = matched - acted
    +    dispatched_awaiting = 0
         dispatched_refused = 0
         for entry in entries:
             if not isinstance(entry, Mapping) or not entry.get("attempts"):
    @@ -2341,17 +2412,45 @@ def render_disposition_summary(
             decided = derive_item_disposition(
                 entry, refusal_reader, in_queue_id6s=in_queue_id6s
             )
    -        if decided.code != DISPOSITION_ACTED_ON:
    +        if decided.code == DISPOSITION_AWAITING_HUMAN:
    +            dispatched_awaiting += 1
    +        elif decided.code != DISPOSITION_ACTED_ON:
                 dispatched_refused += 1
    +    not_dispatched = max(0, skipped - dispatched_awaiting - dispatched_refused)

    -    if acted == 0 and dispatched_refused == 0:
    +    if acted == 0 and dispatched_awaiting == 0 and dispatched_refused == 0:
             verdict = SUMMARY_NO_ACTION_VERDICT.format(matched=matched)
    -    elif acted == 0 and dispatched_refused > 0:
    +    elif acted == 0 and dispatched_awaiting > 0 and dispatched_refused == 0:
    +        verdict = SUMMARY_DISPATCHED_AWAITING_HUMAN_VERDICT.format(
    +            matched=matched,
    +            dispatched=dispatched_awaiting,
    +            awaiting=dispatched_awaiting,
    +        )
    +    elif acted == 0 and dispatched_refused > 0 and dispatched_awaiting == 0:
             verdict = SUMMARY_DISPATCHED_REFUSED_VERDICT.format(
                 matched=matched,
                 dispatched=dispatched_refused,
                 refused=dispatched_refused,
             )
    +    elif acted == 0 and dispatched_awaiting > 0 and dispatched_refused > 0:
    +        verdict = SUMMARY_DISPATCHED_MIXED_VERDICT.format(
    +            matched=matched,
    +            dispatched=dispatched_awaiting + dispatched_refused,
    +            awaiting=dispatched_awaiting,
    +            refused=dispatched_refused,
    +        )
    +    elif acted > 0 and dispatched_awaiting > 0:
    +        verdict_parts = [
    +            "{0} acted on".format(acted),
    +            "{0} parked awaiting human answers".format(dispatched_awaiting),
    +        ]
    +        if dispatched_refused > 0:
    +            verdict_parts.append("{0} ended refused/blocked".format(dispatched_refused))
    +        if not_dispatched > 0:
    +            verdict_parts.append("{0} not acted on".format(not_dispatched))
    +        verdict = "This run matched {0} artifact(s): {1}. See the remedies below.".format(
    +            matched, ", ".join(verdict_parts)
    +        )
         elif skipped:
             verdict = SUMMARY_PARTIAL_VERDICT.format(
                 matched=matched, acted=acted, skipped=skipped
    @@ -2361,28 +2460,40 @@ def render_disposition_summary(

         lines: List[str] = [header, verdict]
         for code, count, remedy in rows:
    -        label = (
    -            ACTED_REASON_LABEL
    -            if code == DISPOSITION_ACTED_ON
    -            else SKIP_REASON_LABELS.get(code, "")
    -        )
    +        if code == DISPOSITION_ACTED_ON:
    +            label = ACTED_REASON_LABEL
    +        elif code == DISPOSITION_AWAITING_HUMAN:
    +            label = DISPOSITION_AWAITING_HUMAN_GLOSS
    +        else:
    +            label = SKIP_REASON_LABELS.get(code, "")
             head = "  {0} ({1})".format(code, count)
             lines.append("{0}: {1}".format(head, label) if label else head)
             if remedy:
                 lines.append("    remedy: {0}".format(remedy))
         # The counts are RESTATED as a total rather than left for the reader to add up, so the block's own
         # guarantee (nothing matched is omitted) is checkable on its face by a `tail` reader.
    -    if dispatched_refused > 0:
    -        not_dispatched = max(0, skipped - dispatched_refused)
    +    if dispatched_awaiting == 0 and dispatched_refused == 0:
    +        lines.append(
    +            "  total: {0} matched, {1} acted on, {2} not acted on".format(
    +                matched, acted, skipped
    +            )
    +        )
    +    elif dispatched_awaiting == 0 and dispatched_refused > 0:
             lines.append(
                 "  total: {0} matched, {1} acted on, {2} dispatched but refused, {3} not acted on".format(
                     matched, acted, dispatched_refused, not_dispatched
                 )
             )
    +    elif dispatched_awaiting > 0 and dispatched_refused == 0:
    +        lines.append(
    +            "  total: {0} matched, {1} acted on, {2} awaiting human, {3} not acted on".format(
    +                matched, acted, dispatched_awaiting, not_dispatched
    +            )
    +        )
         else:
             lines.append(
    -            "  total: {0} matched, {1} acted on, {2} not acted on".format(
    -                matched, acted, skipped
    +            "  total: {0} matched, {1} acted on, {2} awaiting human, {3} dispatched but refused, {4} not acted on".format(
    +                matched, acted, dispatched_awaiting, dispatched_refused, not_dispatched
                 )
             )
         return lines
    ```
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/run_selection_policy.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/run_selection_policy.py` -> exit `0`: `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/runner_shared.py agent_workflows/render_stream.py` showing `host=binding.host_key` and `run_id=...` passed in `run_queue_core` and the `attempts` guard in `queue_performed_no_work`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/render_stream.py` and `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/render_stream.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/render_stream.py b/agent_workflows/render_stream.py
    index 47cef3b5a..c74e97539 100644
    --- a/agent_workflows/render_stream.py
    +++ b/agent_workflows/render_stream.py
    @@ -4341,6 +4341,8 @@ def queue_performed_no_work(queue: Sequence[Mapping[str, Any]]) -> bool:
         """
         if not queue:
             return False
    +    if any(isinstance(it, Mapping) and bool(it.get("attempts")) for it in queue):
    +        return False
         in_queue_id6s = [
             str(it["id6"]) for it in queue if isinstance(it, Mapping) and it.get("id6")
         ]
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index c03e5c3d6..1e6b809a0 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -63008,6 +63008,8 @@ def run_queue_core(
             state.get("queue", []),
             refusal_reader=_mod("refusal_of_item", refusal_of_item),
             in_queue_id6s=in_queue_id6s,
    +        host=binding.host_key,
    +        run_id=str(state.get("run_id") or "") or None,
         ):
             print(_summary_line)
         if state.get("lanes_summary"):
    ```
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/render_stream.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/render_stream.py` -> exit `0`: `Success: no issues found in 2 source files`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff --stat tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` and the passing outputs (exit `0`) of `python3 -m pytest tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` and `python3 -m ruff check --select F tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py`, naming the new test functions covering `derive_item_disposition`, closed-vocabulary invariants, `render_queue_dispositions`, `render_disposition_summary` (single dispatched, preflight, mixed, and host/run substitution), `queue_performed_no_work`, and `oc`/`agy` `run_queue` end-of-run stdout.
  - Observed evidence:
    New behavioral test functions added:
    - `tests/test_run_selection_policy.py::test_derive_item_disposition_classifies_awaiting_human_distinctly`
    - `tests/test_run_selection_policy.py::test_awaiting_human_closed_vocabulary_and_remedy_invariants`
    - `tests/test_run_selection_policy.py::test_render_disposition_summary_and_queue_lines_for_awaiting_human`
    - `tests/test_run_selection_policy.py::test_render_disposition_summary_mixed_queues_with_awaiting_human`
    - `tests/test_zero_dispatch_outcome.py::ZeroDispatchOutcomeFalsifiableCoreTests::test_queue_performed_no_work_distinguishes_dispatched_and_preflight_awaiting_human`
    - `tests/test_oc_runipd.py::EndOfRunDispositionSummaryTests::test_dispatched_awaiting_human_prints_answer_and_oc_resume_remedies`
    - `tests/test_agy_runipd_cli.py::AgyEndOfRunDispositionSummaryTests::test_dispatched_awaiting_human_prints_answer_and_agy_resume_remedies`
    Diff stat:
    ```text
     tests/test_agy_runipd_cli.py        |  29 ++++
     tests/test_oc_runipd.py             |  22 +++
     tests/test_run_selection_policy.py  | 305 ++++++++++++++++++++++++++++++++++++
     tests/test_zero_dispatch_outcome.py |  26 +++
     4 files changed, 382 insertions(+)
    ```
    Checks:
    - `python3 -m pytest tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` -> exit `0`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 335 passed in 23.89s`
    - `python3 -m ruff check --select F tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` -> exit `0`: `All checks passed!`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/render_stream.py tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py`; (2) `python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/render_stream.py`; (3) `python3 -m pytest tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_run_summary_table.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta` and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/render_stream.py tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` -> exit `0`:
       `All checks passed!`
    2. `python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/render_stream.py` -> exit `0`:
       `Success: no issues found in 3 source files`
    3. `python3 -m pytest tests/test_run_selection_policy.py tests/test_zero_dispatch_outcome.py tests/test_run_summary_table.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py` -> exit `0`:
       `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 383 passed in 30.35s`
    4. Bare `python3 -m pytest` -> exit `1` solely from the 30.00s core-tier wall-time budget under host load (`Host 1-minute load average: 8.18 on 12 CPUs`, zero test failures):
       `Core tier wall time: 95.06s exceeded budget of 30.00s.`
       `4312 passed, 1 skipped, 11 warnings in 95.06s (0:01:35)`
       Corroborated with `aw suite` -> exit `0`:
       `4312 passed, 1 skipped, 11 warnings in 71.42s (0:01:11)`
    5. `aw check meta` -> exit `0`:
       `0 metadata drift findings across 3904 record(s)`
       `aw check release-gates` -> exit `0`:
       `✓ CONFORMS  83 release-gates checked (errors 0, warnings 0, info 0)`
    6. `aw sanitize --agent` -> exit `0`:
       `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11794,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`, `OQ-03`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `tests/test_run_selection_policy.py`, `tests/test_zero_dispatch_outcome.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, document it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 58xud-sub14 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 58xud-sub14 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 58xud-sub14 --actor <agent/model> --message "<summary>" --apply` on completion.

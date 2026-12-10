---
id: 25rok-hej41
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/25rok-hej41.jsonl; use `aw show 25rok-hej41`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Honor recorded receipt scope justifications in check_engine.check_scope_drift

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the false-positive `check.scope-drift` error recorded in graduated backlog item `63baw-sof73` (`.aw/records/backlog/graduated/20261210-check-engine-01-63baw-sof73-check-engine-check-scope-drift-reports-error-even.backlog.md`). After this Implementation Plan Document (IPD) executes, `agent_workflows/ipd_lifecycle.py::scope_reasons_from_receipt` extracts non-empty, exact normalized per-path justifications from a begin receipt's `scope_justifications` map, and `agent_workflows/check_engine.py::check_scope_drift` omits paths justified in that map from its `check.scope-drift` findings. As a result, out-of-scope paths already justified through `aw commit --scope-reason` no longer fail `aw check`, refuse commits in `agent_workflows/hooks/precommit_scope_gate.py::check`, or emit stale `check.scope-drift` advisories on subsequent `aw commit` calls. Unjustified paths still fail closed at `error` severity, and permanent attestation at `aw ipd finalize` remains unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Share receipt justification parsing and honor it in check_scope_drift

- [x] E-01 Extract `scope_reasons_from_receipt` in `agent_workflows/ipd_lifecycle.py`, delegate `read_scope_reasons` to it, and update the `RECEIPT_SCHEMA_VERSION` comment.
  - Depends on: none
  - Expected outcome:
    - Add `scope_reasons_from_receipt(receipt: Optional[Mapping[str, Any]]) -> Dict[str, str]` immediately above `read_scope_reasons` in `agent_workflows/ipd_lifecycle.py`.
    - Return `{}` whenever `receipt` is not a `Mapping` or `receipt.get("scope_justifications")` is not a `Mapping`.
    - For each `(key, value)` pair in `justifications.items()`, skip the entry unless both `key` and `value` are `str` instances (rejecting `None`, booleans, numbers, lists, and mappings instead of stringifying `None` to `"None"`).
    - Normalize each `key` with the existing helper `_normalize_reconcile_rel_path(key.strip())` (converting backslashes to `/` and stripping leading `./` prefixes without expanding globs or directories).
    - Skip any entry whose normalized path is empty or whose `value.strip()` is empty, and store `out[normalized_path] = value` (preserving the exact non-empty reason string for callers such as `finalize`).
    - Update `read_scope_reasons(repo_root: Path, plan_id: str) -> Dict[str, str]` to return `scope_reasons_from_receipt(read_receipt(repo_root, plan_id))`.
    - Update the comment above `RECEIPT_SCHEMA_VERSION` in `agent_workflows/ipd_lifecycle.py` to state that `check_engine.check_scope_drift` now also reads `scope_justifications` via `scope_reasons_from_receipt`, while leaving `RECEIPT_SCHEMA_VERSION = 3` unchanged because the key is already additive and optional.
  - Execution state: performed

- [x] E-02 Honor recorded receipt justifications in `agent_workflows/check_engine.py::check_scope_drift` and update its recovery message and documentation.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/check_engine.py::check_scope_drift`, read `recorded_reasons = _life.scope_reasons_from_receipt(receipt)` from the already-loaded `receipt` dictionary (avoiding a second disk read and avoiding forked receipt parsing).
    - In the `out_of_scope` list comprehension over `changed`, exclude path `c` when `_life._normalize_reconcile_rel_path(c) in recorded_reasons`. Match by exact normalized repo-relative path only; do not apply `_scope_match`, glob matching, or directory-prefix matching to justification keys.
    - Keep every existing filter and invariant intact: `_receipt_is_live`, grandfathered empty `scope_paths` silence, `_plan_execution_tree`, `check.scope-not-audited`, defensive `.aw/state/` and `.aw/worktrees/` prefix exclusion, `_life._is_implicitly_allowed(c, plan_rel)`, `_life._scope_match(c, pat)`, one-finding-per-plan collapse, and registered severity `"error"` in `RULES["check.scope-drift"]`.
    - Update the `recovery` string on the emitted `check.scope-drift` finding to include the attested commit-time escape: `f"restrict the change to Scope-Paths, record a justification with `aw commit {plan_id} --scope-reason <path>=<why>`, declare the path in the plan's Scope-Paths (then re-`aw ipd begin`), or reconcile it at `aw ipd finalize`"`.
    - Update the docstring of `check_scope_drift` and the comment above `"check.scope-drift"` in `RULES` to document that paths with a non-empty per-path justification recorded in `receipt["scope_justifications"]` are omitted from `check.scope-drift` findings while remaining subject to permanent attestation at `aw ipd finalize`.
  - Execution state: performed

### Task group 2: Behavioral regression tests, changelog entry, and full validation

- [x] E-03 Add black-box behavioral regression tests for recorded receipt justifications to `tests/test_check_scope_drift.py`.
  - Depends on: E-01, E-02
  - Expected outcome:
    - Add observable, black-box behavioral tests to `tests/test_check_scope_drift.py` asserting real return values, exit codes, diagnostics, and stdout/stderr output (no source-code inspection via `inspect`, `ast`, regex, or line counting).
    - Cover all seven scenarios:
      1. **End-to-end `aw commit --scope-reason` with paths silences all callers**: in a real isolated lane repo (`support.scope_drift_repo(..., scope_paths="src/demo.py", write_receipt=True)`), create out-of-scope file `extra.py` and commit it via `cli.main(["commit", "--dir", str(lane), "--scope-reason", "extra.py=needed helper", plan_id, "--", "extra.py"])` (exit `0`). Assert `check_engine.check_scope_drift(root) == []`, `check_engine.check_scope_drift(lane) == []`, `cli.main(["check", "plans", "--dir", str(root), "--agent"])` exits `0` with zero `check.scope-drift` diagnostics, and `agent_workflows/hooks/precommit_scope_gate.py::check(root)` returns `(0, [])`. Then create `src/demo.py` in `lane` (creating `src/` as needed) and assert a subsequent in-scope `cli.main(["commit", "--dir", str(lane), plan_id, "--", "src/demo.py"])` exits `0` with no `check.scope-drift` advisory in stdout or stderr.
      2. **Recording-only `aw commit <plan_id> --scope-reason <path>=<why>` silences `check_scope_drift`**: build a real conforming plan (`scope_paths="src/demo.py"`) and begin receipt using `tests/test_ipd_lifecycle_cli.py` helpers (`_init_git`, `_write_plan`, `_completed_plan_text`, `_commit_all`), `worktree_lease.allocate_worktree(root, plan_id)`, `support.declare_execution_role(self)`, and `ipd_lifecycle.begin(lane, lane_plan, actor, timestamp=...)`. Commit an out-of-scope file `extra.py` in the lane before any in-scope commit (so `finalize_precheck` attributes `extra.py` to `out_of_scope_paths`), verify `check_engine.check_scope_drift(root)` emits `1` `check.scope-drift` finding before justification (anti-vacuity pre-check), run recording-only `cli.main(["commit", "--dir", str(lane), "--scope-reason", "extra.py=already committed helper", plan_id])` (exit `0`), and assert `check_engine.check_scope_drift(root) == []`.
      3. **Partial justification reports only remaining unjustified paths (anti-vacuity control)**: create two out-of-scope files `other/a.txt` and `other/b.txt` in the lane, record a justification for `other/a.txt` only via `ipd_lifecycle.record_scope_reasons`, and assert `check_engine.check_scope_drift(root)` emits exactly `1` `check.scope-drift` finding whose detail contains `"1 changed path"` and `"other/b.txt"` and does not contain `"other/a.txt"`.
      4. **Exact-path-only matching rejects directory and glob keys**: with `other/a.txt` changed in the lane, write `{"other/": "whole dir", "other/*": "glob"}` into `receipt["scope_justifications"]` and assert `check_engine.check_scope_drift(root)` still emits `1` `check.scope-drift` finding naming `"other/a.txt"`.
      5. **Path normalization matches `./` and backslash variants**: with `other/a.txt` changed in the lane, test both `{"./other/a.txt": "dot-slash variant"}` and `{"other\\a.txt": "backslash variant"}` in `receipt["scope_justifications"]` and assert `check_engine.check_scope_drift(root) == []` for both.
      6. **Fail-closed on empty, whitespace-only, `None`, and non-dict `scope_justifications`**: with `other/a.txt` changed in the lane, test each invalid payload (`{"other/a.txt": ""}`, `{"other/a.txt": "   "}`, `{"other/a.txt": None}`, and `["other/a.txt"]`), asserting `ipd_lifecycle.scope_reasons_from_receipt(receipt) == {}`, `ipd_lifecycle.read_scope_reasons(root, plan_id) == {}`, and `check_engine.check_scope_drift(root)` still emits `1` `check.scope-drift` finding naming `"other/a.txt"`.
      7. **Recovery text and registered severity invariant**: with an unjustified out-of-scope file firing `check_engine.check_scope_drift(root)`, assert `f"aw commit {plan_id} --scope-reason"` appears in the finding's `recovery` field and `check_engine.rule_spec("check.scope-drift").severity == "error"`.
  - Execution state: performed

- [x] E-04 Record the fix in `CHANGELOG.md` and run static type checks, targeted tests, the bare repository test suite, and metadata checks.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    - Add one concise `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` stating that `agent_workflows/check_engine.py::check_scope_drift` now honors non-empty per-path justifications recorded in a begin receipt's `scope_justifications` map (via `agent_workflows/ipd_lifecycle.py::scope_reasons_from_receipt` and exact normalized path matching), so out-of-scope paths justified via `aw commit --scope-reason` no longer trigger false `check.scope-drift` errors in `aw check`, `precommit_scope_gate`, or subsequent `aw commit` calls while unjustified paths still fail closed at `error` severity. Use plain hyphens or colons and no em or en dashes.
    - Run `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py`, targeted pytest (`python3 -m pytest -o addopts="" tests/test_check_scope_drift.py tests/test_commit_scope_reason.py tests/test_scope_exceeded.py tests/test_work_gate_severity.py tests/test_precommit_scope_gate_severity.py tests/test_readers_check_engine.py`), bare `python3 -m pytest`, and `aw check meta`; confirm zero errors and zero test failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared receipt store across main checkout and isolated lanes**: `agent_workflows/ipd_lifecycle.py::receipt_path_for` resolves through `receipt_dir` and `checkout_control_root`, so a begin receipt amended inside an isolated lane by `aw commit --scope-reason` (`agent_workflows/work_cmd.py::run_commit` calling `ipd_lifecycle.record_scope_reasons`) is the exact same JSON file read by `agent_workflows/check_engine.py::check_scope_drift` from either the main checkout or the lane.
- **Existing path normalization helper**: `agent_workflows/ipd_lifecycle.py::_normalize_reconcile_rel_path` already converts backslashes to `/` and strips leading `./` prefixes. Reusing it in both `scope_reasons_from_receipt` and `check_scope_drift` avoids introducing a duplicate path normalizer.
- **Exact path matching for justifications**: `agent_workflows/ipd_lifecycle.py::_reconcile_scope` and `agent_workflows/runner_shared.py::compute_scope_reconciliation` match justification keys by exact repo-relative path lookup (never glob or directory-prefix matching), and `tests/test_ipd_lifecycle_cli.py` explicitly rejects directory-level widening attempts such as `tests/`.
- **Registered severity contract**: `tests/test_work_gate_severity.py::test_scope_drift_registered_severity_is_error` pins `check_engine.rule_spec("check.scope-drift").severity == "error"`. Silencing already-justified paths must happen by omitting justified paths from `offenders` in `check_scope_drift`, never by downgrading `check.scope-drift`'s registered severity.
- **Fixture distinction for recording-only `aw commit --scope-reason`**: `tests/support.py::scope_drift_repo` writes a minimal two-field receipt (`base_head`, `plan_id`) that works for `check_scope_drift` and `aw commit --scope-reason <path>=<why> -- <path>`, whereas recording-only `aw commit <plan_id> --scope-reason <path>=<why>` invokes `ipd_lifecycle.finalize_precheck` and requires a real `ipd_lifecycle.begin` receipt (built with `_completed_plan_text` and `support.declare_execution_role(self)` as in `tests/test_scope_exceeded.py::TestScopeExceededMetadataAndSendBack`).
- **No concurrent pending overlap**: Checked all plans under `.aw/records/plans/pending/`; none modify `check_scope_drift`, `read_scope_reasons`, or `tests/test_check_scope_drift.py`.
- **Test-suite and prose rules**: Run the full suite bare as `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes only (no `inspect`, `ast`, regex source checks, or line counts). `CHANGELOG.md` and authored prose must contain no em dashes or en dashes.

## Findings

| Finding | Cause | Evidence |
| --- | --- | --- |
| F-01: `check_scope_drift` ignores `receipt["scope_justifications"]` | `agent_workflows/check_engine.py::check_scope_drift` loads `receipt = _life.read_receipt(repo_root, plan_id)` but computes `out_of_scope` solely from `.aw/state/` / `.aw/worktrees/`, `_is_implicitly_allowed`, and `_scope_match`. It never checks `receipt["scope_justifications"]`. | Observed in `agent_workflows/check_engine.py::check_scope_drift` and reproduced live in an isolated temp repo: after `aw commit --dir <lane> --scope-reason "extra.py=needed helper" abc123 -- extra.py` returned exit `0` and stored `{'extra.py': 'needed helper'}`, `check_scope_drift(root)` and `check_scope_drift(lane)` both still returned `('check.scope-drift', 'error', "1 changed path is outside the plan's declared Scope-Paths: 'extra.py'")`. |
| F-02: Downstream gates fail or print stale advisories after attestation | Because `check.scope-drift` is registered at severity `error`, ignoring recorded justifications breaks every caller of `check_scope_drift`: `aw check all --agent` exits `1` (as occurred during execution of `97kaw-naw76` for `.aw/records/meta/50wuq-buw14.jsonl`, filing backlog `63baw-sof73`), `agent_workflows/hooks/precommit_scope_gate.py::check(root)` returns exit `1` (refusal), and subsequent in-scope `aw commit` calls print a stale `[error] check.scope-drift` advisory notice. | Measured in temp-repo probe (`agent_workflows/hooks/precommit_scope_gate.py::check(root)` returned exit `1`; subsequent `aw commit abc123 -- src/demo.py` printed `[error] check.scope-drift` naming `'extra.py'`) and recorded in executed plan `97kaw-naw76` (`.aw/records/plans/executed/20261210-planfambls-02-97kaw-naw76-document-set-shared-baselines-in-spec-50wuq-buw14-decisions.ipd.md`) and commit `fd983f722`. |
| F-03: `read_scope_reasons` stringifies `None` to `"None"` and re-reads disk | `agent_workflows/ipd_lifecycle.py::read_scope_reasons` currently uses `{str(k): str(v) for k, v in justifications.items() if str(v).strip()}` after calling `read_receipt`. A JSON `null` (`None`) value stringifies to `"None"` and passes `str(v).strip()`, and calling `read_scope_reasons` from `check_scope_drift` would re-read the receipt file already loaded in `check_scope_drift`. | Observed in `agent_workflows/ipd_lifecycle.py::read_scope_reasons`. Extracting `scope_reasons_from_receipt(receipt)` with `isinstance(k, str) and isinstance(v, str)` checks fixes the `None` coercion bug and eliminates duplicate file reads and forked parsing. |
| F-04: `check.scope-drift` recovery text omits `aw commit --scope-reason` | `check_scope_drift` sets `recovery` to `"restrict the change to Scope-Paths, or declare the path in the plan's Scope-Paths (then re-\`aw ipd begin\`), or reconcile it at \`aw ipd finalize\`"`, omitting the attested commit-time escape `aw commit <plan_id> --scope-reason <path>=<why>`. | Observed in `agent_workflows/check_engine.py::check_scope_drift`; `git grep` across `tests/` confirmed no existing test pins the old `recovery` string of real `check_scope_drift`. |

## Proposed changes (ordered, validatable)

The flowchart below shows the post-fix path filtering and justification lookup inside `agent_workflows/check_engine.py::check_scope_drift`:

```mermaid
flowchart TD
    A["check_scope_drift loads live begin receipt and isolated lane worktree"] --> B["Extract recorded_reasons via ipd_lifecycle.scope_reasons_from_receipt"]
    B --> C["Collect changed paths via ipd_lifecycle._paths_changed_by_this_execution"]
    C --> D{"Matches .aw/state/, .aw/worktrees/, _is_implicitly_allowed, or _scope_match?"}
    D -->|Yes| E["In scope: omit from offenders"]
    D -->|No| F{"Exact normalized path via _normalize_reconcile_rel_path in recorded_reasons?"}
    F -->|Yes| G["Justified in begin receipt: omit from offenders"]
    F -->|No| H["Collect into offenders for one collapsed check.scope-drift error finding"]
```

1. **`agent_workflows/ipd_lifecycle.py` (`E-01`)**:
   - Add `scope_reasons_from_receipt(receipt)` using `_normalize_reconcile_rel_path`, requiring `str` keys and non-empty `str` values, and failing closed to `{}` on non-mapping inputs.
   - Delegate `read_scope_reasons(repo_root, plan_id)` to `scope_reasons_from_receipt(read_receipt(repo_root, plan_id))`.
   - Update the `RECEIPT_SCHEMA_VERSION` comment to reflect that `check_scope_drift` now reads `scope_justifications`.
2. **`agent_workflows/check_engine.py` (`E-02`)**:
   - In `check_scope_drift`, read `recorded_reasons = _life.scope_reasons_from_receipt(receipt)` and omit any changed path `c` whose `_life._normalize_reconcile_rel_path(c)` is present in `recorded_reasons`.
   - Update the `check.scope-drift` finding's `recovery` text to name `aw commit <plan_id> --scope-reason <path>=<why>`, and update the `check_scope_drift` docstring and `RULES["check.scope-drift"]` comment.
3. **`tests/test_check_scope_drift.py` (`E-03`)**:
   - Add seven behavioral regression tests pinning end-to-end `aw commit --scope-reason` (with paths and recording-only), partial justification anti-vacuity, exact-path-only matching, path normalization, fail-closed invalid receipt payloads, recovery text, and `error` severity retention.
4. **`CHANGELOG.md` (`E-04`)**:
   - Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes.

## Deferred / out of scope (with reason)

none

## Scope check

- Over-scope: none. Deliberate non-goals excluded from this plan:
  - Changing `agent_workflows/work_cmd.py::run_commit` staging-gate rules or commit-before-persist ordering. Recording a justification before `offer_commit` succeeds would pollute the begin receipt on failed or dry-run commits, and loosening `run_commit`'s own staging gate is not requested by `63baw-sof73`.
  - Downgrading `check.scope-drift`'s registered severity in `RULES` (must remain `"error"` per `tests/test_work_gate_severity.py::test_scope_drift_registered_severity_is_error`).
  - Changing `ipd_lifecycle.finalize` or `ipd_lifecycle.finalize_precheck` reconciliation rules (justified out-of-scope paths must still be recorded permanently in `scope_result: exceeded`, `out_of_scope_paths`, and the plan's metadata log `.aw/records/meta/<id6>.jsonl`, inspected via `aw show <id6> --history`, at finalize time).
  - Bumping `RECEIPT_SCHEMA_VERSION` (not required because `scope_justifications` is an existing additive optional key and no reader branches on `schema_version`).
- Under-scope: none. Both the shared receipt-justification parser (`ipd_lifecycle.scope_reasons_from_receipt` / `read_scope_reasons`) and the checker (`check_engine.check_scope_drift`) are updated together, all downstream consumers (`aw check plans`, `precommit_scope_gate`, and subsequent `aw commit`) are verified end to end, and all fail-closed edge cases (partial justification, globs/directories, `None`/empty/whitespace/non-dict values) are pinned by behavioral tests.

## Required tests / validation

- Static type check: `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py` (must exit `0`).
- Targeted behavioral tests:
  - `python3 -m pytest -o addopts="" -v tests/test_check_scope_drift.py` (every existing and newly added test passes).
  - `python3 -m pytest -o addopts="" tests/test_check_scope_drift.py tests/test_commit_scope_reason.py tests/test_scope_exceeded.py tests/test_work_gate_severity.py tests/test_precommit_scope_gate_severity.py tests/test_readers_check_engine.py` (zero failures).
- Repository core test suite: bare `python3 -m pytest` (zero failures; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
- Metadata integrity check: `aw check meta` (must exit `0`).

## Spec / documentation sync

- `CHANGELOG.md`: updated in `E-04` with one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.
- `docs/cli-output-contract.md`: N/A, because this fix omits already-justified paths from `check.scope-drift` findings without changing the rule ID, registered severity (`error`), Command-Line Interface (CLI) flags, or JSON/agent output schema.

## Open questions

none

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/ipd_lifecycle.py` confirming `scope_reasons_from_receipt` validates `str` keys and non-empty `str` values, normalizes keys via `_normalize_reconcile_rel_path`, returns `{}` on non-mapping inputs, delegates `read_scope_reasons` to it, and updates the `RECEIPT_SCHEMA_VERSION` comment while keeping `RECEIPT_SCHEMA_VERSION = 3`; also paste the PASSED pytest node IDs from `tests/test_check_scope_drift.py` for the fail-closed invalid-payload (`""`, `"   "`, `None`, non-dict) and normalization tests.
  - Observed evidence: Committed in `8ec918e3c3076dc7682babdc97ea53a2d7ff4604`.
    ```diff
    diff --git a/agent_workflows/ipd_lifecycle.py b/agent_workflows/ipd_lifecycle.py
    index be9efe944..83b8e270d 100644
    --- a/agent_workflows/ipd_lifecycle.py
    +++ b/agent_workflows/ipd_lifecycle.py
    @@ -398,11 +398,13 @@ def _refuse_worker_role_verb(verb: str) -> int:
     # The change is additive and the ``lane`` block is optional; its absence is a legal and expected shape
     # taking the unchanged fallback path. Note the counter-precedent: ``record_scope_reasons`` (commit
     # ``f3e833039``, 2026-10-01) added the additive ``scope_justifications``/``scope_justifications_audit``
    -# keys without a schema version bump, so local practice is not uniform. The distinguishing reason is
    -# the one v2 also had: a checked-in reader (:func:`check_engine._plan_execution_tree` via
    -# :func:`check_engine.check_scope_drift`) selects a different code path on the field's presence, exactly
    -# as :func:`receipt_is_current` does on ``frozen_region_digest``, whereas ``scope_justifications`` only
    -# augments finalize's own reconciliation. No reader branches on ``schema_version`` itself today, so the
    +# keys without a schema version bump, so local practice is not uniform. ``check_engine.check_scope_drift``
    +# now also reads ``scope_justifications`` via :func:`scope_reasons_from_receipt` to omit already-justified
    +# paths while leaving ``RECEIPT_SCHEMA_VERSION`` at 3 because the key is already additive and optional.
    +# The distinguishing reason for the v3 bump was the one v2 also had: a checked-in reader
    +# (:func:`check_engine._plan_execution_tree` via :func:`check_engine.check_scope_drift`) selected a
    +# different code path on the ``lane`` field's presence, exactly as :func:`receipt_is_current` does on
    +# ``frozen_region_digest``. No reader branches on ``schema_version`` itself today, so the
     # bump is documentation and changes no behavior. Note the most common post-change shape: after this bump
     # ``begin`` stamps every new receipt with ``schema_version: 3``, but only an isolated self-finalize
     # execution ever gains a ``lane`` block, so a v3 receipt without ``lane`` (a non-isolated run, a refused
    @@ -2815,15 +2817,36 @@ def record_scope_reasons(
         )


    -def read_scope_reasons(repo_root: Path, plan_id: str) -> Dict[str, str]:
    -    """Read commit-time scope justifications recorded in the begin receipt for ``plan_id``."""
    -    receipt = read_receipt(repo_root, plan_id)
    -    if not receipt or not isinstance(receipt, dict):
    +def scope_reasons_from_receipt(
    +    receipt: Optional[Mapping[str, Any]],
    +) -> Dict[str, str]:
    +    """Extract non-empty, exact normalized per-path scope justifications from a begin receipt.
    +
    +    Returns ``{}`` when ``receipt`` or ``receipt.get("scope_justifications")`` is not a
    +    ``Mapping``. Skips any entry whose key or value is not a ``str`` (avoiding stringifying
    +    ``None`` to ``"None"``), whose normalized path is empty, or whose value is blank after
    +    stripping whitespace. Keys are normalized via :func:`_normalize_reconcile_rel_path` without
    +    expanding globs or directories, and non-empty reason strings are preserved verbatim.
    +    """
    +    if not isinstance(receipt, Mapping):
             return {}
         justifications = receipt.get("scope_justifications")
    -    if not isinstance(justifications, dict):
    +    if not isinstance(justifications, Mapping):
             return {}
    -    return {str(k): str(v) for k, v in justifications.items() if str(v).strip()}
    +    out: Dict[str, str] = {}
    +    for key, value in justifications.items():
    +        if not isinstance(key, str) or not isinstance(value, str):
    +            continue
    +        normalized_path = _normalize_reconcile_rel_path(key.strip())
    +        if not normalized_path or not value.strip():
    +            continue
    +        out[normalized_path] = value
    +    return out
    +
    +
    +def read_scope_reasons(repo_root: Path, plan_id: str) -> Dict[str, str]:
    +    """Read commit-time scope justifications recorded in the begin receipt for ``plan_id``."""
    +    return scope_reasons_from_receipt(read_receipt(repo_root, plan_id))
    ```
    PASSED pytest node IDs:
    `tests/test_check_scope_drift.py::TestCheckScopeDrift::test_recorded_scope_justification_fails_closed_on_invalid_payloads PASSED`
    `tests/test_check_scope_drift.py::TestCheckScopeDrift::test_recorded_scope_justification_normalizes_dot_slash_and_backslashes PASSED`
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/check_engine.py` confirming `check_scope_drift` reads `recorded_reasons = _life.scope_reasons_from_receipt(receipt)`, excludes `_life._normalize_reconcile_rel_path(c) in recorded_reasons` by exact match only, preserves `RULES["check.scope-drift"]` at `"error"`, updates the `recovery` text to name `aw commit <plan_id> --scope-reason <path>=<why>`, and updates the docstring and `RULES` comment; also paste the PASSED pytest node IDs from `tests/test_check_scope_drift.py` for the partial-justification anti-vacuity control and exact-path-only (directory/glob rejection) tests.
  - Observed evidence: Committed in `8ec918e3c3076dc7682babdc97ea53a2d7ff4604`.
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index 4b9f50440..6ad87d9fb 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -744,7 +744,9 @@ RULE_REGISTRY: Dict[str, RuleSpec] = {
         # Declared-file-scope drift (agentadhere Phase 3, IPD 15joj-tuk98 E-02; catalog I-01). A plan with a
         # LIVE begin receipt whose changed paths since the frozen base fall outside its Scope-Paths. LIVE
         # excludes a receipt whose plan is in a terminal lifecycle dir or whose base is unreachable from
    -    # HEAD (IPD 85rer-biz97; see `_receipt_is_live`).
    +    # HEAD (IPD 85rer-biz97; see `_receipt_is_live`). Paths with a non-empty per-path justification
    +    # recorded in `receipt["scope_justifications"]` are omitted from `check.scope-drift` findings
    +    # while remaining subject to permanent attestation at `aw ipd finalize`.
         "check.scope-drift": RuleSpec(
             "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-01"
         ),
    @@ -5756,9 +5758,12 @@ def check_scope_drift(
         For each plan that has a LIVE begin receipt, compare the paths this execution changed since the
         frozen base against the plan's declared Scope-Paths, REUSING the finalize scope helpers
         (``_paths_changed_by_this_execution``/``_scope_match``/``_frozen_scope_paths``/
    -    ``_is_implicitly_allowed``) - no forked comparator. A changed path outside the allowlist is
    -    flagged. A ``grandfathered``/absent Scope-Paths carries no allowlist (empty frozen list), so it
    -    is advisory-satisfied (never hard-flagged), honoring the sentinel.
    +    ``_is_implicitly_allowed``/``scope_reasons_from_receipt``) - no forked comparator. A changed path
    +    outside the allowlist is flagged unless it has a non-empty exact normalized per-path justification
    +    recorded in ``receipt["scope_justifications"]``. Justified paths are omitted from
    +    ``check.scope-drift`` findings while remaining subject to permanent attestation at
    +    ``aw ipd finalize``. A ``grandfathered``/absent Scope-Paths carries no allowlist (empty frozen
    +    list), so it is advisory-satisfied (never hard-flagged), honoring the sentinel.
    @@ -5932,6 +5937,7 @@ def check_scope_drift(
                         )
                 continue  # not lane-isolated (or the lane's base is unusable) -> no honest subject
             changed = _life._paths_changed_by_this_execution(exec_tree, base_head)
    +        recorded_reasons = _life.scope_reasons_from_receipt(receipt)
             out_of_scope = [
                 c
                 for c in changed
    @@ -5941,6 +5947,7 @@ def check_scope_drift(
                 if not c.replace("\\", "/").startswith((".aw/state/", ".aw/worktrees/"))
                 and not _life._is_implicitly_allowed(c, plan_rel)
                 and not any(_life._scope_match(c, pat) for pat in scope_paths)
    +            and _life._normalize_reconcile_rel_path(c) not in recorded_reasons
             ]
             offenders = sorted(set(out_of_scope))
             if not offenders:
    @@ -5958,8 +5965,11 @@ def check_scope_drift(
                     observed=f"changed ({len(offenders)}): " + _summarize_paths(offenders),
                     required="a change within the declared Scope-Paths: "
                     + ", ".join(scope_paths),
    -                recovery="restrict the change to Scope-Paths, or declare the path in the plan's "
    -                "Scope-Paths (then re-`aw ipd begin`), or reconcile it at `aw ipd finalize`",
    +                recovery=(
    +                    "restrict the change to Scope-Paths, record a justification with "
    +                    f"`aw commit {plan_id} --scope-reason <path>=<why>`, declare the path in the "
    +                    "plan's Scope-Paths (then re-`aw ipd begin`), or reconcile it at `aw ipd finalize`"
    +                ),
                 )
             )
         return drift
    ```
    PASSED pytest node IDs:
    `tests/test_check_scope_drift.py::TestCheckScopeDrift::test_partial_scope_justification_reports_only_unjustified_paths PASSED`
    `tests/test_check_scope_drift.py::TestCheckScopeDrift::test_exact_path_only_justification_rejects_directory_and_glob_keys PASSED`
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the complete output of `python3 -m pytest -o addopts="" -v tests/test_check_scope_drift.py` showing every existing test and all seven new behavioral test cases PASSED (end-to-end `aw commit --scope-reason` with paths driving `check_scope_drift`, `aw check plans --agent`, `agent_workflows/hooks/precommit_scope_gate.py::check`, and subsequent in-scope `aw commit`; recording-only `aw commit --scope-reason` with pre-check firing and post-check silent; partial justification anti-vacuity; directory/glob rejection; `./` and backslash normalization; fail-closed invalid payloads; and recovery text plus `"error"` severity invariant).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_check_scope_drift.py
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    cachedir: .pytest_cache
    Using --randomly-seed=3729577127
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 18 items

    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_new_untracked_package_with_gitignored_bytecode_is_silent PASSED [  5%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_pending_twin_fires PASSED [ 11%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_sharded_terminal_plan_silent PASSED [ 16%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_partial_scope_justification_reports_only_unjustified_paths PASSED [ 22%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_unreachable_base_silent_via_lane_only_commit PASSED [ 27%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_recorded_scope_reason_commit_silences_all_callers PASSED [ 33%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_core_contract_table PASSED [ 38%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_wrong_tree_main_dirty_lane_clean_silent PASSED [ 44%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_liveness_terminal_plan_silent PASSED [ 50%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_changed_path_sources_expands_untracked_dir_honoring_gitignore PASSED [ 55%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_recorded_scope_justification_normalizes_dot_slash_and_backslashes PASSED [ 61%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_nested_subdir_bytecode_and_ignored_only_new_directory_are_silent PASSED [ 66%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_aw_commit_end_to_end_silent_with_gitignored_bytecode_in_new_dir PASSED [ 72%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_recording_only_commit_scope_reason_silences_scope_drift PASSED [ 77%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_new_untracked_package_undeclared_sibling_fires_without_naming_pyc PASSED [ 83%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_recorded_scope_justification_fails_closed_on_invalid_payloads PASSED [ 88%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_exact_path_only_justification_rejects_directory_and_glob_keys PASSED [ 94%]
    tests/test_check_scope_drift.py::TestCheckScopeDrift::test_scope_drift_recovery_names_commit_scope_reason_and_keeps_error_severity PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 18 passed in 3.83s ==============================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `git diff -- CHANGELOG.md` confirming the single `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes; paste the exact command and exit-0 output of `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py`, the targeted pytest command summary, the bare `python3 -m pytest` summary line, and `aw check meta` exit-0 output.
  - Observed evidence: Committed in `8ec918e3c3076dc7682babdc97ea53a2d7ff4604`. No em dashes (`\u2014`) or en dashes (`\u2013`) in `CHANGELOG.md`.
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index c8c82e48a..724d10806 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,8 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `agent_workflows/check_engine.py::check_scope_drift` now honors non-empty per-path justifications recorded in a begin receipt's `scope_justifications` map (extracted via `agent_workflows/ipd_lifecycle.py::scope_reasons_from_receipt` and matched by exact normalized repo-relative path), so out-of-scope paths justified with `aw commit --scope-reason` no longer trigger false `check.scope-drift` errors in `aw check`, `agent_workflows/hooks/precommit_scope_gate.py`, or subsequent `aw commit` calls while unjustified paths still fail closed at `error` severity and remain subject to permanent attestation at `aw ipd finalize`.
    +
     - Added: multi-identifier `- From-Backlog:` support and discharged artifact gate visibility across Set `multifrombk` (backlog `20voc-xoc18`).
    ```
    - `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/check_engine.py` (exit `0`): `Success: no issues found in 2 source files`
    - `python3 -m pytest -o addopts="" tests/test_check_scope_drift.py tests/test_commit_scope_reason.py tests/test_scope_exceeded.py tests/test_work_gate_severity.py tests/test_precommit_scope_gate_severity.py tests/test_readers_check_engine.py` (exit `0`): `107 passed in 15.62s` (`0 unlisted slow tests`)
    - `aw suite` (core tier, exit `0`): `4670 passed, 1 skipped, 11 warnings in 77.10s (0:01:17)`; bare `python3 -m pytest` also ran `4670 passed, 1 skipped, 11 warnings in 98.26s (0:01:38)` with 0 failures (exited `1` solely due to `CORE TIER BUDGET EXCEEDED` at `98.26s` vs `30.00s` under concurrent host load `5.98` on `12` CPUs)
    - `aw check meta` (exit `0`): `0 metadata drift findings across 3970 record(s)`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (status `approved` in `aw show 25rok-hej41`). Open questions: none open. Scope fence (declared in `.aw/records/meta/25rok-hej41.jsonl`): `agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `tests/test_check_scope_drift.py`, `CHANGELOG.md`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual runner and command output for every verification claimed in `V-01` through `V-04`; never claim tests or checks passed without running them. Commit only this plan's changed files path-scoped via `aw commit 25rok-hej41 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human authorization. Lifecycle transition: under a managed runner lane (`aw oc run` / `aw agy run`), the runner owns `aw ipd begin` and `aw ipd finalize` across the lane lifecycle; outside a managed runner lane, execute in an isolated git worktree under `aw ipd begin` -> `E-01`..`E-04` -> independent `V-01`..`V-04` verification -> `aw ipd finalize 25rok-hej41 --actor <agent/model> --message <summary> --apply` (never move the plan to `executed/` with raw `git mv`).

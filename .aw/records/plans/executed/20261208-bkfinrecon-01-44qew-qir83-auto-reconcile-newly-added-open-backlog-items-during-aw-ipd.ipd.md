---
id: 44qew-qir83
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/44qew-qir83.jsonl; use `aw show 44qew-qir83`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Auto-reconcile newly added open backlog items during aw ipd finalize

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Auto-reconcile newly added open backlog items (`.aw/records/backlog/open/*.backlog.md`) and their matching newly added companion metadata logs (`.aw/records/meta/<id6>.jsonl`) during `agent_workflows/runner_shared.py::compute_scope_reconciliation` and `agent_workflows/ipd_lifecycle.py::finalize` (`aw ipd finalize`), while preserving fail-closed refusal for modifications or deletions of pre-existing files under `.aw/records/backlog/`. This implements backlog item `13vew-sab61` so valid executions that file newly discovered defects via `aw backlog new` finalize without manual `--scope-reason` flags or unnecessary retry attempts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Audited auto-reconciliation in `ipd_lifecycle`

- [x] E-01 Implement `auto_reconcile_new_open_backlog_paths` and wire it into `finalize` in `agent_workflows/ipd_lifecycle.py`.
  1. Add `auto_reconcile_new_open_backlog_paths(repo_root: Path, base_head: str, out_of_scope: Sequence[str], *, source_label: str = "aw ipd finalize") -> Dict[str, str]` in `agent_workflows/ipd_lifecycle.py`.
  2. Fail closed (return `{}`) when `base_head` is empty or `"unversioned"`, or when `out_of_scope` contains no candidate `.aw/records/backlog/open/<filename>.backlog.md` paths.
  3. Inspect each path `raw_path` in `out_of_scope` and admit a candidate open backlog item only when every local precondition below holds (catching `(OSError, UnicodeDecodeError, ValueError)` and `agent_workflows/artifact_meta.py::MetadataSchemaError` per path so malformed or unreadable files fail closed and are excluded rather than crashing `finalize`):
     - After normalizing path separators (`\` to `/`) and stripping leading `./`, the normalized path `norm_path` is a direct child matching `.aw/records/backlog/open/<filename>.backlog.md` with no nested subdirectories and no `..` segments. Paths under non-`open` backlog directories (`done/`, `graduated/`, `blocked/`, `parked/`) must not qualify.
     - The path exists on disk as a regular file (`full_path.is_file() and not full_path.is_symlink()`) and `full_path.resolve()` remains inside `repo_root.resolve()` (rejecting symlinked files, deleted files, and symlinked parent directories escaping the repository).
     - A valid canonical lowercase artifact identifier (`bid6`, supporting both 6-character legacy identifiers and 10-character `NNccc-cccNN` identifiers via `agent_workflows/artifact_core.py::is_valid_artifact_id`) resolves from the filename via `agent_workflows/artifact_naming.py::identity_parts` or from file content via `agent_workflows/artifact_meta.py::read_mirror_id6` / `agent_workflows/backlog.py::read_item_state` (using `st.id6` only when `not getattr(st, "id_derived", False)`). Normalize any resolved identifier with `.strip().lower()` before validating against `is_valid_artifact_id`. If both the filename and the file content declare an identifier and they disagree (case-insensitively), fail closed and exclude the path.
     - Call `agent_workflows/backlog.py::read_item_state(full_path, text, repo_root=repo_root)` directly before reading summary fields. If `log_error` is not `None`, fail closed and exclude both the backlog path and its companion metadata log (do not fall back to `item_from_text` on a corrupt companion metadata log).
  4. If no valid candidates survive step 3, return `{}` without invoking Git. Otherwise build `query_paths` as the sorted union of every surviving candidate's normalized backlog path and its expected companion metadata log path `.aw/records/meta/<bid6>.jsonl`, then run `_git(repo_root, ["ls-tree", "-r", "-z", "--name-only", base_head, "--", *query_paths])` once. If `_git` exits non-zero, fail closed and return `{}`. Parse NUL-delimited stdout entries into `existed_at_base`, and exclude any candidate whose normalized backlog path or `.aw/records/meta/<bid6>.jsonl` path is in `existed_at_base` (rejecting modified pre-existing backlog files and moved pre-existing backlog items whose metadata log already existed at `base_head`).
  5. For each surviving eligible backlog item, extract `Summary` from `agent_workflows/backlog.py::item_from_state(st).summary` when a companion log state loaded cleanly, else from `agent_workflows/backlog.py::item_from_text(text).summary`; if that summary is empty, fall back to the first non-empty paragraph under a `## Summary` heading in the file text. Sanitize the extracted summary for metadata-log output safety (`agent_workflows/artifact_meta.py::_check_string_safety` / `agent_workflows/attention_contract.py::refuse_unsafe_descriptive`): replace em dashes (`\u2014`) and en dashes (`\u2013`) with `-`, strip ASCII control characters (`\x00`..`\x1f`, `\x7f`), collapse whitespace to single spaces, drop or transliterate any remaining non-ASCII characters if needed so the reason is plain ASCII, and truncate summaries longer than 120 characters to 117 characters plus `...`. Format the auto-generated reason keyed by the original `raw_path` from `out_of_scope`:
     - When `Summary` is present: `f"newly added open backlog item {bid6}: {summary} (auto-reconciled by {source_label})"`.
     - When `Summary` is absent: `f"newly added open backlog item {bid6} (auto-reconciled by {source_label})"`.
  6. For each eligible newly added open backlog item, check whether `.aw/records/meta/<bid6>.jsonl` (matched after normalizing separators and stripping leading `./`) is also in `out_of_scope`. Include that `out_of_scope` key in the returned dictionary only when the file exists on disk as a regular non-symlink file inside `repo_root.resolve()` and `.aw/records/meta/<bid6>.jsonl` is not in `existed_at_base`, using a matching audited reason citing `<bid6>` and `Summary` (`f"metadata log for newly added open backlog item {bid6}: {summary} (auto-reconciled by {source_label})"` when `Summary` is present, else without `: {summary}`). Never auto-reconcile orphan `.aw/records/meta/<other>.jsonl` files, symlinked metadata logs, corrupt metadata logs, or pre-existing metadata logs.
  7. Keep `agent_workflows/ipd_schema.py::SCOPE_PATHS_IMPLICIT_ALLOWANCES` and `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` unchanged so backlog paths stay visible in `scope_audit["out_of_scope_paths"]` and `tests/test_scope_match.py::ScopeCallerFenceTests.test_is_implicitly_allowed` remains satisfied.
  8. In `agent_workflows/ipd_lifecycle.py::finalize`, call `auto_reconcile_new_open_backlog_paths(repo_root, str(evidence.get("base_head") or "").strip(), out_of_scope, source_label="aw ipd finalize")` before `_reconcile_scope`. Merge reasons with precedence `{**auto_backlog_reasons, **receipt_reasons, **{k: v for k, v in (scope_reasons or {}).items() if str(v).strip()}}` so non-empty explicit command-line interface (CLI) `--scope-reason` values and receipt-recorded reasons override auto-generated defaults while blank caller values cannot clobber them. Record `"auto_reconciled_backlog_paths": sorted(auto_backlog_reasons)` in `evidence["scope_reconciliation"]` (listing all eligible newly added open backlog and companion metadata paths detected at finalize, while `reasons` records the winning effective reason per path).
  - Depends on: none
  - Expected outcome: Direct `aw ipd finalize` succeeds without manual `--scope-reason` flags for newly added open backlog items (and optional newly added `.aw/records/meta/<id6>.jsonl`), writes the sanitized auto-generated reason citing `<id6>` and `Summary` into the finalize evidence, metadata log, and lifecycle commit message, and still refuses modified, deleted, moved, symlinked, or corrupt backlog files.
  - Execution state: performed

### Task group 2: Runner scope reconciliation alignment

- [x] E-02 Wire `compute_scope_reconciliation` and align `record_defect_report_backlog_scope_reasons` in `agent_workflows/runner_shared.py`.
  1. In `agent_workflows/runner_shared.py::compute_scope_reconciliation`, call `ipd_lifecycle.auto_reconcile_new_open_backlog_paths(repo, str(evidence.get("base_head") or "").strip(), out_of_scope, source_label=labels.command)` after `finalize_precheck` returns exit `0`.
  2. When classifying each path `p` in `out_of_scope` (after skipping `is_own_meta_log_path` and `widened_set`), apply precedence: if `p in agent_reasons`, set `reasons[p] = agent_reasons[p]`; else if `p in auto_backlog_reasons`, set `reasons[p] = auto_backlog_reasons[p]`; else append `p` to `unjustified_out_of_scope`.
  3. Update `agent_workflows/runner_shared.py::record_defect_report_backlog_scope_reasons` (and its docstring) so it calls `ipd_lifecycle.finalize_precheck(repo, plan_path)`, returns `{}` if `exit_code != 0`, filters `out_of_scope_paths` to exclude `is_own_meta_log_path` and `widened_paths`, calls `ipd_lifecycle.auto_reconcile_new_open_backlog_paths(repo, base_head, filtered_out_of_scope, source_label=labels.command)`, and reads `existing_reasons = ipd_lifecycle.read_scope_reasons(repo, plan_id)`. For each `.backlog.md` path in `auto_candidates` not already in `existing_reasons`, match its canonical `<bid6>` against `findings_text` (case-insensitive word-boundary match); when cited, record `"defect-report backlog carrier <bid6> filed per runner prompt (auto-reconciled by <labels.command>)"` for that backlog path and for its companion `.aw/records/meta/<bid6>.jsonl` path only when that companion metadata log path is also present in `auto_candidates` and not in `existing_reasons`. This preserves the specific defect-report carrier receipt reason for cited newly added backlog items while preventing `record_defect_report_backlog_scope_reasons` from reconciling pre-existing modified backlog files, pre-existing metadata logs, or widened paths.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_shared.py::compute_scope_reconciliation` populates `reasons` with the auto-generated reason citing `<id6>`, `Summary`, and `labels.command`, removes eligible newly added open backlog paths (and matching new metadata logs) from `unjustified_out_of_scope`, preserves explicit and defect-report carrier reasons, and leaves modified or deleted pre-existing backlog paths in `unjustified_out_of_scope`.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-03 Update the superseded uncited-backlog refusal assertion in `tests/test_finalize_sendback.py`.
  1. In `tests/test_finalize_sendback.py::ScopeAckFallbackAndRemedyAccuracyTests.test_defect_report_auto_reconcile_ignores_uncited_backlog_and_non_backlog`, keep the assertions that `record_defect_report_backlog_scope_reasons` returns `{}` for an uncited newly added open backlog item and that `driver_finalize` refuses (`fin_rc == 1`) with `src/extra.txt` named in `fin_msg`.
  2. Replace the obsolete assertion `self.assertIn(uncited_rel, fin_msg)` with assertions verifying that `uncited_rel` is auto-reconciled (not demanded in `fin_msg`) while a modified pre-existing backlog item under `.aw/records/backlog/open/` without an explicit `--scope-reason` is named in `fin_msg` and refused.
  - Depends on: E-02
  - Expected outcome: `tests/test_finalize_sendback.py` passes cleanly under the new contract without weakening fail-closed assertions on non-backlog or pre-existing backlog edits.
  - Execution state: performed

- [x] E-04 Add behavioral unit and integration tests for newly added, modified, and deleted backlog items in `tests/test_finalize_auto_reconcile_backlog.py`.
  1. Write behavioral tests only (no production source inspection, per `GUIDING_PRINCIPLES.md` P16). Add unit tests for `agent_workflows/ipd_lifecycle.py::auto_reconcile_new_open_backlog_paths` covering: newly added `.aw/records/backlog/open/*.backlog.md` with companion `.aw/records/meta/<id6>.jsonl` (both 6-character legacy IDs and 10-character `NNccc-cccNN` IDs); newly added open backlog file without a companion metadata log (using `## Summary` markdown fallback, including em/en dashes and control-character sanitization and 120-character truncation); modified pre-existing backlog files (`open/` and non-`open/`); deleted pre-existing backlog files; newly added backlog files in non-`open` directories (`done/`, `parked/`); moved pre-existing backlog item from `done/` to `open/` with pre-existing metadata log; orphan newly added `.aw/records/meta/<other>.jsonl`; malformed backlog file with missing or mismatched `id6`; corrupt companion metadata log (`log_error` or schema error); unreadable/invalid UTF-8 backlog file; symlinked file or symlinked companion metadata log; and invalid or `"unversioned"` `base_head`.
  2. Add unit tests for `agent_workflows/runner_shared.py::compute_scope_reconciliation` and `agent_workflows/runner_shared.py::record_defect_report_backlog_scope_reasons` verifying: auto-reconciliation populates `reasons` with `<id6>`, `Summary`, and `labels.command` and empties `unjustified_out_of_scope`; receipt-recorded reasons take precedence; modified or deleted pre-existing backlog files remain in `unjustified_out_of_scope` and are not reconciled even when cited in a defect report; and widened paths are not overwritten by `record_defect_report_backlog_scope_reasons`.
  3. Add integration tests running real git repositories through both direct `aw ipd finalize` (`agent_workflows/ipd_lifecycle.py::finalize` and CLI invocation) and `agent_workflows/runner_shared.py::driver_finalize` (`oc` and `agy` drivers) covering: newly added open backlog item with companion metadata log succeeding without `--scope-reason` and capturing `<id6>` and `Summary` in finalize evidence, `.aw/records/meta/<plan_id>.jsonl`, and the lifecycle commit message; newly added open backlog item without companion metadata log succeeding; modified pre-existing backlog file refusing (exit `1`, plan left in `pending/`); deleted pre-existing backlog file refusing (exit `1`, plan left in `pending/`); and explicit `--scope-reason` overriding the auto-generated reason.
  - Depends on: E-01, E-02
  - Expected outcome: All unit and integration tests in `tests/test_finalize_auto_reconcile_backlog.py` test observable outcomes and pass with zero failures.
  - Execution state: performed

- [x] E-05 Run static type checking, targeted test suites, the bare pytest suite, and leak scanning, then commit path-scoped via `aw commit 44qew-qir83 -- <changed paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: `python3 -m mypy`, targeted pytest, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_schema.py::SCOPE_PATHS_IMPLICIT_ALLOWANCES` is a pure pathspec tuple checked by `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` with no git history context and no audit trail. Adding `.aw/records/backlog/open/**` there would silently excuse modifications and deletions of pre-existing open backlog files and would break `tests/test_scope_match.py::ScopeCallerFenceTests.test_is_implicitly_allowed`, which asserts that `.aw/records/backlog/open/item.backlog.md` is not implicitly allowed.
- `agent_workflows/ipd_lifecycle.py::finalize_precheck` freezes the baseline commit in `evidence["base_head"]` and reports owned changed paths outside declared `Scope-Paths` in `evidence["scope_audit"]["out_of_scope_paths"]` using `_changed_path_sources` (`git diff --name-only --no-renames <base_head>..HEAD` plus `git status --porcelain --no-renames --untracked-files=all`). Because `--no-renames` is enabled, moving a pre-existing backlog file emits both the deleted old path and the new path.
- `agent_workflows/ipd_lifecycle.py::finalize` merges receipt-recorded reasons (`read_scope_reasons`) with CLI `--scope-reason` flags into `effective_scope_reasons`, passes them to `_reconcile_scope`, stores `reconcile.reasons` in `evidence["scope_reconciliation"]`, and writes them into the plan's metadata event log and lifecycle commit message via `_compose_finalize_history_message`.
- `agent_workflows/runner_shared.py::compute_scope_reconciliation` calls `ipd_lifecycle.finalize_precheck`, reads `agent_reasons` via `ipd_lifecycle.read_scope_reasons`, and returns `ScopeReconciliation(reasons, acks, unjustified_out_of_scope)`. All three host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py`) delegate `driver_finalize` to `agent_workflows/runner_shared.py::driver_finalize`, which passes `compute_scope_reconciliation` output to `aw ipd finalize`.
- `agent_workflows/runner_shared.py::record_defect_report_backlog_scope_reasons` (introduced in commit `37be2b0f9`) currently inspects `recon.unjustified_out_of_scope` and records receipt reasons only for open backlog items cited in a runner `defect_report`, without checking whether the file existed at `base_head`. `tests/test_finalize_sendback.py::ScopeAckFallbackAndRemedyAccuracyTests.test_defect_report_auto_reconcile_ignores_uncited_backlog_and_non_backlog` asserts that an uncited newly added open backlog file causes `driver_finalize` to refuse; that assertion predates `13vew-sab61` and must be updated.
- `agent_workflows/backlog.py::read_item_state` reads companion log state and returns `(st, has_history, log_error)` (propagating `agent_workflows/artifact_meta.py::MetadataSchemaError` and returning non-`None` `log_error` on a corrupt companion log), whereas `agent_workflows/backlog.py::_read_backlog_item` silently falls back to `agent_workflows/backlog.py::item_from_text` on `log_error`. Post-cutover backlog files without a companion log store their summary text under a `## Summary` heading.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/ipd_lifecycle.py::finalize` and `agent_workflows/runner_shared.py::compute_scope_reconciliation` | Neither function auto-reconciles newly added `.aw/records/backlog/open/*.backlog.md` files (or their matching newly added `.aw/records/meta/<id6>.jsonl` logs). Valid executions that file follow-up defects with `aw backlog new` without citing them in a `defect_report` or supplying manual `--scope-reason` flags fail at `aw ipd finalize`. |
| F-02 | `agent_workflows/ipd_schema.py::SCOPE_PATHS_IMPLICIT_ALLOWANCES` and `tests/test_scope_match.py::ScopeCallerFenceTests.test_is_implicitly_allowed` | Implicit pathspec allowances cannot distinguish newly added files from modified or deleted pre-existing files and produce no reconciliation audit entry. Auto-reconciliation must therefore operate on `out_of_scope_paths` using `base_head` git-tree membership rather than widening `SCOPE_PATHS_IMPLICIT_ALLOWANCES`. |
| F-03 | `agent_workflows/runner_shared.py::record_defect_report_backlog_scope_reasons` | Iterates `recon.unjustified_out_of_scope` and does not verify that the matched open backlog file is newly added since `base_head`. Once `compute_scope_reconciliation` auto-reconciles new open backlog items, `record_defect_report_backlog_scope_reasons` must source candidates from newly added open backlog paths in `finalize_precheck`'s `out_of_scope_paths` so cited defect-report carriers keep their specific receipt reason and pre-existing backlog modifications are never auto-reconciled. |
| F-04 | `tests/test_finalize_sendback.py::ScopeAckFallbackAndRemedyAccuracyTests.test_defect_report_auto_reconcile_ignores_uncited_backlog_and_non_backlog` | Asserts `self.assertIn(uncited_rel, fin_msg)` for a newly added open backlog item `zzzz99`, which directly reflects the pre-`13vew-sab61` behavior and must be updated alongside the implementation. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `agent_workflows/ipd_lifecycle.py::auto_reconcile_new_open_backlog_paths` (checking path shape, regular non-symlink file inside `repo_root`, readable UTF-8 content, valid canonical lowercase `id6`, non-corrupt companion log via `agent_workflows/backlog.py::read_item_state`, absence of both backlog file and companion metadata log at `base_head` via `git ls-tree -r -z --name-only`, sanitized `Summary` extraction, and companion `.aw/records/meta/<id6>.jsonl` pairing) and merge its output into `effective_scope_reasons` in `agent_workflows/ipd_lifecycle.py::finalize`.
2. `E-02`: Call `agent_workflows/ipd_lifecycle.py::auto_reconcile_new_open_backlog_paths` inside `agent_workflows/runner_shared.py::compute_scope_reconciliation` and align `agent_workflows/runner_shared.py::record_defect_report_backlog_scope_reasons` (excluding widened paths and pre-existing metadata logs) to operate on newly added open backlog candidates.
3. `E-03`: Update `tests/test_finalize_sendback.py::ScopeAckFallbackAndRemedyAccuracyTests.test_defect_report_auto_reconcile_ignores_uncited_backlog_and_non_backlog` to match the `13vew-sab61` contract while keeping fail-closed coverage for arbitrary files and modified pre-existing backlog items.
4. `E-04`: Create `tests/test_finalize_auto_reconcile_backlog.py` with behavioral unit and integration tests covering newly added open backlog items (with and without companion metadata logs), summary sanitization, modified pre-existing backlog items, deleted pre-existing backlog items, non-`open` backlog items, moved items, orphan metadata logs, corrupt companion logs, unreadable/malformed inputs, symlinks, and explicit `--scope-reason` precedence.
5. `E-05`: Run `mypy`, targeted pytest, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 44qew-qir83`.

```mermaid
flowchart TD
    A["Out-of-scope path p in scope_audit"] --> B{"Explicit --scope-reason or receipt reason exists?"}
    B -->|Yes| KEEP["Keep explicit or receipt reason"]
    B -->|No| C{"Matches .aw/records/backlog/open/*.backlog.md as regular file inside repo_root?"}
    C -->|No| META{"Matching newly added .aw/records/meta/id6.jsonl for eligible open backlog item?"}
    C -->|Yes| D{"Absent at base_head, valid matching id6, no corrupt log, and meta log absent at base_head?"}
    D -->|Yes| AUTO["Generate sanitized audited reason citing id6 and Summary (auto_reconcile_new_open_backlog_paths)"]
    D -->|No| REQ["Leave unjustified; require explicit --scope-reason"]
    META -->|Yes| AUTOM["Generate sanitized metadata log reason citing id6 and Summary"]
    META -->|No| REQ
    KEEP --> REC["_reconcile_scope accepts path and records reason"]
    AUTO --> REC
    AUTOM --> REC
    REQ --> REF["aw ipd finalize refuses (exit 1, plan stays in pending/)"]
```

## Deferred / out of scope (with reason)

- Modifying `agent_workflows/ipd_schema.py::SCOPE_PATHS_IMPLICIT_ALLOWANCES` or `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`: deliberately excluded because implicit pathspec allowances cannot distinguish newly added files from modified or deleted pre-existing files and omit the required audit reason.
  - Carrier-Declined: backlog `13vew-sab61` explicitly requires rejecting modifications and deletions of pre-existing backlog files and capturing an audited auto-generated reason citing `<id6>`, which pathspec implicit allowances cannot satisfy.
- Auto-reconciling newly added artifacts outside `.aw/records/backlog/open/*.backlog.md` (such as specs, plans, or research notes): outside the bounded scope of backlog item `13vew-sab61`.
  - Carrier-Declined: backlog `13vew-sab61` scopes auto-reconciliation strictly to newly added open backlog items and their matching newly added companion metadata logs.

## Scope check

- Over-scope: none. Only `agent_workflows/ipd_lifecycle.py`, `agent_workflows/runner_shared.py`, `tests/test_finalize_sendback.py`, and the new test file `tests/test_finalize_auto_reconcile_backlog.py` are touched.
- Under-scope: none. All three host drivers (`oc`, `agy`, `kiro`) delegate `driver_finalize` to `agent_workflows/runner_shared.py`, and direct CLI `aw ipd finalize` delegates to `agent_workflows/ipd_lifecycle.py::finalize`, so both runner-driven and direct finalizations share one authoritative helper.

## Required tests / validation

- `python3 -m pytest tests/test_finalize_auto_reconcile_backlog.py tests/test_finalize_sendback.py tests/test_scope_match.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_readers_runner.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

N/A: backlog item `13vew-sab61` modifies internal scope reconciliation behavior in `agent_workflows/ipd_lifecycle.py` and `agent_workflows/runner_shared.py` without changing CLI flags, metadata schemas, or external specifications.

## Open questions

None. All design details (git-tree baseline detection, precedence with explicit and defect-report reasons, companion metadata log pairing, and keeping `SCOPE_PATHS_IMPLICIT_ALLOWANCES` unchanged) are settled by backlog item `13vew-sab61` and verified repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_finalize_auto_reconcile_backlog.py` and `tests/test_scope_match.py` exercising `agent_workflows/ipd_lifecycle.py::auto_reconcile_new_open_backlog_paths`, `agent_workflows/ipd_lifecycle.py::finalize`, and `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` (`E-01`), proving: direct `aw ipd finalize` succeeds without `--scope-reason` for newly added `.aw/records/backlog/open/*.backlog.md` (with and without `.aw/records/meta/<id6>.jsonl`), records the sanitized auto-generated reason citing `<id6>` and `Summary` in finalize evidence, `.aw/records/meta/<plan_id>.jsonl`, and the lifecycle commit message, refuses modified or deleted pre-existing `.aw/records/backlog/` files, corrupt companion logs, symlinks, non-`open` paths, and orphan metadata paths, honors explicit non-empty `--scope-reason` precedence, and confirms `_is_implicitly_allowed` still refuses `.aw/records/backlog/open/*.backlog.md` (pointer: `tests/test_scope_match.py::ScopeCallerFenceTests.test_is_implicitly_allowed`).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_finalize_auto_reconcile_backlog.py tests/test_scope_match.py
    .....................                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    21 passed in 4.89s
    ```
    Verified `agent_workflows/ipd_lifecycle.py::auto_reconcile_new_open_backlog_paths`, `agent_workflows/ipd_lifecycle.py::finalize`, and `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`: direct `aw ipd finalize` (Python API and CLI) succeeds without `--scope-reason` for newly added open backlog items (with and without `.aw/records/meta/<id6>.jsonl`), writes sanitized reasons citing `<id6>` and `Summary` into finalize evidence (`auto_reconciled_backlog_paths` and `reasons`), `.aw/records/meta/<plan_id>.jsonl`, and the lifecycle commit message, refuses modified/deleted pre-existing backlog files, corrupt companion logs, symlinks, non-`open` paths, and orphan metadata logs, honors explicit non-empty `--scope-reason` precedence (without blank clobbering), and preserves `_is_implicitly_allowed` refusal for `.aw/records/backlog/open/item.backlog.md`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_finalize_auto_reconcile_backlog.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, and `tests/test_readers_runner.py` exercising `agent_workflows/runner_shared.py::compute_scope_reconciliation`, `agent_workflows/runner_shared.py::record_defect_report_backlog_scope_reasons`, and `agent_workflows/runner_shared.py::driver_finalize` (`E-02`), proving: newly added open backlog items (with and without `.aw/records/meta/<id6>.jsonl`) populate `reasons` citing `<id6>`, `Summary`, and `labels.command` and exit `unjustified_out_of_scope`; cited defect-report backlog carriers keep their receipt reason; widened paths are not overwritten; and modified or deleted pre-existing backlog items stay in `unjustified_out_of_scope` and are refused.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_finalize_auto_reconcile_backlog.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_readers_runner.py
    ........................................................................ [ 26%]
    ........................................................................ [ 53%]
    ........................................................................ [ 80%]
    ....................................................                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    268 passed in 24.81s
    ```
    Verified `agent_workflows/runner_shared.py::compute_scope_reconciliation`, `agent_workflows/runner_shared.py::record_defect_report_backlog_scope_reasons`, and `agent_workflows/runner_shared.py::driver_finalize` across both `oc` and `agy` host drivers.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the full `python3 -m pytest tests/test_finalize_sendback.py` output showing 0 failures (`E-03`), proving the sendback suite pins: cited newly added defect-report backlog carriers keep their receipt reason and finalize cleanly; uncited newly added open backlog items are auto-reconciled rather than demanded in refusal messages; and arbitrary out-of-scope files plus modified pre-existing `.aw/records/backlog/open/` files without `--scope-reason` are still refused and named in `fin_msg` (pointers: `tests/test_finalize_sendback.py::ScopeAckFallbackAndRemedyAccuracyTests.test_defect_report_backlog_carrier_is_auto_reconciled_for_finalize` and `tests/test_finalize_sendback.py::ScopeAckFallbackAndRemedyAccuracyTests.test_defect_report_auto_reconcile_ignores_uncited_backlog_and_non_backlog`).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_finalize_sendback.py
    ....................................................................     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    68 passed in 5.81s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_finalize_auto_reconcile_backlog.py` output showing all behavioral unit and integration tests pass with 0 failures (`E-04`), proving coverage of newly added open backlog items (with and without companion metadata logs, 6-character and 10-character IDs), summary sanitization (em/en dashes, control characters, 120-character truncation), modified pre-existing backlog items, deleted pre-existing backlog items, non-`open` backlog items, moved items, orphan metadata logs, corrupt companion logs, unreadable/malformed inputs, symlinks, and explicit `--scope-reason` precedence across direct `aw ipd finalize` and `agent_workflows/runner_shared.py::driver_finalize`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_finalize_auto_reconcile_backlog.py
    ...............                                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 5.53s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py` (0 issues), `python3 -m pytest tests/test_finalize_auto_reconcile_backlog.py tests/test_finalize_sendback.py tests/test_scope_match.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_readers_runner.py` (0 failures), bare `python3 -m pytest` (pass summary), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 44qew-qir83` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py
    Success: no issues found in 2 source files

    $ python3 -m pytest tests/test_finalize_auto_reconcile_backlog.py tests/test_finalize_sendback.py tests/test_scope_match.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_readers_runner.py
    ........................................................................ [ 21%]
    ........................................................................ [ 42%]
    ........................................................................ [ 63%]
    ........................................................................ [ 84%]
    ......................................................                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    342 passed in 26.71s

    $ aw suite
    NOTE: 9678 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 11 warnings in 91.43s (0:01:31)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11631,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 44qew-qir83 -m "Auto-reconcile newly added open backlog items during aw ipd finalize" -- agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py tests/test_finalize_sendback.py tests/test_finalize_auto_reconcile_backlog.py
    aw commit: committed 4 path(s): 073c2d4b73f50469f6230e1f3e9dd4774c2fb888

    $ git status --short
    (clean working tree after work commit 073c2d4b73f50469f6230e1f3e9dd4774c2fb888)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/44qew-qir83.jsonl`): only the declared work files plus this plan file; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 44qew-qir83 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 44qew-qir83 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).

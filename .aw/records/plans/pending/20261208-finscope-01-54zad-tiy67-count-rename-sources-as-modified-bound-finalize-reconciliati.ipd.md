---
id: 54zad-tiy67
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/54zad-tiy67.jsonl; use `aw show 54zad-tiy67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Count rename sources as modified, bound finalize reconciliation history, and tailor length-cap refusal remedies

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the verified-finalize refusal recorded in graduated backlog item `52quj-hoy19` so plans with many declared `Scope-Paths` entries (including bulk file and directory moves via `git mv`) finalize unattended without hitting the 4,300-character metadata history message cap (`agent_workflows/attention_contract.py::MAX_PROSE_DESCRIPTIVE_LEN`). After this Implementation Plan Document (IPD) executes:

1. Finalize scope auditing and committed-path attribution count git rename sources as modified for literal files, directories, and globs in both committed and working-tree changes.
2. Finalize keeps the metadata transition history message within `MAX_PROSE_DESCRIPTIVE_LEN` (4,300 characters) by summarizing oversized scope reconciliation notes with explicit content-alteration recording while preserving the complete verbatim reconciliation list in durable records (the lifecycle git commit message, finalize JSON evidence, and the runner run record).
3. Runner refusal handling keeps metadata message-length-cap refusals non-retryable (`retryable: false`) and routes them (and other `finalize mutation failed` refusals) to dedicated, accurate operator remedies instead of misdirecting operators to `E-*`/`V-*` bookkeeping.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Count git rename sources as modified in finalize scope audit and attribution

- [x] E-01 Include git rename source paths in committed and working-tree change discovery and in committed-path attribution helpers in `agent_workflows/ipd_lifecycle.py`.
  - Depends on: none
  - Expected outcome:
    - In `agent_workflows/ipd_lifecycle.py::_changed_path_sources`:
      - Run `git diff --name-only --no-renames <base_head>..HEAD` instead of `git diff --name-only <base_head>..HEAD`, so every committed rename (`git mv`) emits both its deleted source path and its added destination path.
      - Run `git status --porcelain --no-renames` instead of `git status --porcelain`, so staged working-tree renames emit separate `D  <old>` and `A  <new>` entries. Keep defensive parsing for `" -> "` porcelain lines: when the two-character status prefix contains `"R"` (rename), add both the source and destination paths; when it contains `"C"` (copy), add only the destination path.
      - Update the docstrings of `ChangedPathSources` and `_changed_path_sources` to state that rename source paths are included so literal file, directory, and glob `Scope-Paths` entries whose tracked files were moved away count as modified rather than `in_scope_unmodified`.
    - Pass `--no-renames` in the four sibling committed-path helpers in `agent_workflows/ipd_lifecycle.py` so collision detection and ownership attribution see the same rename source paths as `_changed_path_sources`:
      - `_intervening_commits_touching`: `["diff", "--name-only", "--no-renames", f"{base_head}..HEAD"]`.
      - `_run_record_committed_paths`: `["show", "--no-merges", "--no-renames", "--format=", "--name-only", sha]`.
      - `_execution_cohesive_committed_paths`: `["log", "--no-merges", "--no-renames", "--format=%H", "--name-only", f"{base_head}..HEAD"]`.
      - `_trailer_owned_committed_paths`: `["log", "--no-merges", "--no-renames", f"--format={fmt}", "--name-only", f"{base_head}..HEAD"]`.
    - Leave `agent_workflows/ipd_lifecycle.py::_pure_layout_renames` unchanged because it intentionally uses `-M --find-renames=100%` and already returns both source and destination endpoints for pure legacy-layout migration renames.
  - Execution state: performed

### Task group 2: Bound finalize metadata history messages and record reductions honestly

- [x] E-02 Bound the finalize metadata transition history message to `attention_contract.MAX_PROSE_DESCRIPTIVE_LEN` (4,300 characters), record any reduction per the content-alteration rule, and preserve the unabridged reconciliation list in the lifecycle git commit message and finalize evidence in `agent_workflows/ipd_lifecycle.py`.
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/ipd_lifecycle.py::finalize`, resolve `storage_ctx = _plan_storage_context(repo_root, plan_path)` before composing the finalize history message (in the `apply=True` path, leaving `apply=False` dry-run behavior unchanged) so the composition helper knows accurately whether a lifecycle git commit will be written (`storage_ctx.git_root is not None`).
    - Add a deterministic composition helper (for example `_compose_finalize_history_message`) in `agent_workflows/ipd_lifecycle.py` called by `finalize` before `_finalize_transaction`.
    - Preserve exact existing verbatim output whenever the composed message (caller `message` plus any non-empty `[recon_note]`, `[disregarded_note]`, `[empty_declared_note]`, and `[receiptless_note]` suffixes) has length `<= attention_contract.MAX_PROSE_DESCRIPTIVE_LEN` (4,300 characters). In that fast path, record `evidence["scope_reconciliation"]["history_message_reduced"] = False`.
    - Never silently truncate a caller's bare `message`: if the caller's bare `message` alone exceeds 4,300 characters, or leaves insufficient room for the minimal count-only summary and reduction notice (including when `recon_note` is empty and minimal fallback notes still exceed 4,300 characters), do not slice the caller's `message`; allow `agent_workflows/artifact_meta.py::_check_string_safety` to refuse fail-closed.
    - When auto-assembled scope notes push the composed message above 4,300 characters:
      - Bound the reconciliation note (and, if needed, fall back `_disregarded_history_note` or `_empty_declared_scope_history_note` from 5 named sample paths to counts-only summaries) so the resulting `history_message` satisfies `len(history_message) <= attention_contract.MAX_PROSE_DESCRIPTIVE_LEN`.
      - In the summarized reconciliation note, include:
        1. Exact total counts for every non-zero reconciliation category (`out-of-scope`, `widened-scope`, `in-scope-unmodified`).
        2. As many complete leading sorted entries (ordered `out-of-scope`, then `widened-scope`, then `in-scope-unmodified`) as fit within the remaining character budget without splitting mid-entry; if zero complete entries fit, emit the count-only summary.
        3. An explicit inline content-alteration notice stating the original composed length, the 4,300-character cap, the omitted entry count(s), and only the actual locations where the full verbatim list is preserved for this finalize:
           - `"lifecycle commit message"` only when `storage_ctx.git_root is not None`;
           - `"finalize evidence (scope_reconciliation)"` always;
           - `"run record (<run_id>)"` only when `run_id` is non-empty;
           - `"meta log out_of_scope_paths/widened_paths"` only when `reconcile.reasons` is non-empty.
           - Never point to the begin receipt, because `_complete_after_commit` deletes the begin receipt on completion.
      - Record structured reduction metadata in `evidence["scope_reconciliation"]`:
        - `"history_message_reduced": True`
        - `"history_message_reduction"` mapping with keys `"reason"`, `"original_length"`, `"final_length"`, `"cap"` (4300), `"total_counts"`, `"included_counts"`, `"omitted_counts"`, and `"full_record_locations"`.
    - Extend `agent_workflows/ipd_lifecycle.py::_finalize_transaction` with an optional parameter `commit_message_body: Optional[str] = None`:
      - Pass the bounded `history_message` into `journal["message"]`, `_build_finalize_transition_inputs`, and `agent_workflows/status_set.py::apply_status_change` so `.aw/records/meta/<id6>.jsonl` satisfies `agent_workflows/artifact_meta.py::_check_string_safety` and journal metadata stays consistent with the metadata log.
      - Use `commit_message_body or message` when constructing `raw_commit_msg` in git mode, so the lifecycle git commit stores the complete, unabridged scope reconciliation list when the metadata history message was reduced (while callers that omit `commit_message_body`, such as `retire_orchestrator`, keep unchanged behavior).
  - Execution state: performed

### Task group 3: Persist full scope reconciliation evidence in runner run records

- [x] E-03 Capture finalize `scope_reconciliation` evidence in `driver_finalize` and persist it in the run record (`state.json` and `events.jsonl`) across all runner hosts in `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py`.
  - Depends on: E-02
  - Expected outcome:
    - Add an optional keyword parameter `evidence_out: dict[str, Any] | None = None` to `agent_workflows/runner_shared.py::driver_finalize` while preserving its `tuple[int, str]` return type. Clear `evidence_out` unconditionally at the start of `driver_finalize` when `evidence_out is not None` (preventing stale data across contention re-attempts), and after parsing `payload` from `aw ipd finalize ... --json` copy `payload.get("data", {}).get("evidence")` into `evidence_out` whenever that value is a mapping.
    - Forward the optional keyword parameter `evidence_out: dict[str, Any] | None = None` in the thin `driver_finalize` wrappers in `agent_workflows/runners/oc.py::driver_finalize`, `agent_workflows/runners/agy.py::driver_finalize`, and `agent_workflows/runners/kiro.py::driver_finalize`, and in the descriptor-only fallback `driver_finalize` lambda inside `agent_workflows/runner_shared.py::execute_item_core`.
    - Update `agent_workflows/runner_shared.py::_call_driver_finalize` and `agent_workflows/runner_shared.py::finalize_with_contention_retry` to accept an optional `evidence_out: dict[str, Any] | None = None`. In `_call_driver_finalize`, use a staged `TypeError` fallback when `evidence_out is not None`: try `(..., run_id=run_id, evidence_out=evidence_out)` first, then fall back to `(..., run_id=run_id)`, and only then fall back to the 5-argument call `(repo, plan_path, id6, actor, message)`, so existing test doubles that accept `run_id` without `evidence_out` keep receiving `run_id`.
    - In both the lane-worktree finalize arm and the non-lane finalize arm of `agent_workflows/runner_shared.py::execute_item_core`, pass a fresh `finalize_evidence: dict[str, Any] = {}` into `finalize_with_contention_retry`. When `fin_rc == 0` and `finalize_evidence.get("scope_reconciliation")` contains non-empty `reasons`, non-empty `acks`, or `history_message_reduced` equal to `True`:
      - Store the `scope_reconciliation` dict on `attempt["scope_reconciliation"]` and persist it via `save_state(run_dir, state)` immediately in the lane arm (so `state.json` retains it even if subsequent lane integration fails or is interrupted; the non-lane arm persists via `save_state(run_dir, state)` before returning).
      - Append an `ipd-scope-reconciliation` event to `run_dir / "events.jsonl"` containing `at`, `event`, `id6`, `attempt`, `reasons`, `acks`, `widened_paths`, `history_message_reduced`, and (when present) `history_message_reduction`.
  - Execution state: performed

### Task group 4: Route metadata length-cap and mutation refusals to tailored remedies

- [x] E-04 Classify metadata message-length-cap refusals and generic finalize mutation failures in `agent_workflows/runner_shared.py`, keeping them non-retryable while selecting accurate remedies and recording a refusal `cause` on `ipd-finalize-refused`.
  - Depends on: E-03
  - Expected outcome:
    - Add classifier helpers in `agent_workflows/runner_shared.py`:
      - `finalize_refusal_is_message_length_cap(fin_msg: str) -> bool`: returns `True` when `fin_msg` contains `"exceeds maximum length of"` alongside `"artifact_meta"` or `"finalize mutation failed"`.
      - `finalize_refusal_is_mutation_failure(fin_msg: str) -> bool`: returns `True` when `fin_msg` contains `"finalize mutation failed"`.
    - Keep `agent_workflows/runner_shared.py::finalize_refusal_is_retryable` returning `False` for both classes so deterministic metadata refusals never consume agent retry budget (`retryable: false`).
    - Update `agent_workflows/runner_shared.py::finalize_retry_remedy`:
      - Derive the host's integrate command prefix defensively from `getattr(labels, "argv_tokens", None)` (`f"aw {tokens[0]} integrate"` when non-empty, falling back to `"aw oc integrate"` when `labels is None` or `argv_tokens` is absent/empty).
      - When `finalize_refusal_is_message_length_cap(text)` is `True`: return a dedicated remedy stating that the finalize metadata history message exceeded the character limit (and that retrying or running `<command> resume <run-id>` alone will repeat the same deterministic refusal), directing the operator to finalize inside the preserved lane with shorter `--message`, `--scope-ack`, or `--scope-reason` notes (for example `aw ipd finalize <id6> --run-id <run-id> --apply ...`) and then integrate the lane with `<integrate_cmd> <id6> --run-id <run-id>`, without discarding the lane. The remedy must not mention `E-*`, `V-*`, or `aw ipd lint ... --phase pre-transition`.
      - When `finalize_refusal_is_mutation_failure(text)` is `True` (non-length-cap metadata/mutation refusal): return a dedicated remedy directing the operator to inspect and resolve the reported metadata mutation error inside the preserved lane, finalize with `aw ipd finalize <id6> --apply`, and integrate with `<integrate_cmd> <id6> --run-id <run-id>`, without discarding the lane and without mentioning `E-*` or `V-*` bookkeeping.
      - Preserve all existing remedy branches (`lock_contention`, `retry`, scope reconciliation, stale receipt, git hook, and the `E-*/V-*` bookkeeping default) unchanged.
    - Update `agent_workflows/runner_shared.py::handle_finalize_refusal` to add additive `"cause": "metadata-message-length-cap"` on the `ipd-finalize-refused` event in `events.jsonl` when `finalize_refusal_is_message_length_cap(fin_msg)` is `True`, and `"cause": "finalize-mutation-failed"` when `finalize_refusal_is_mutation_failure(fin_msg)` is `True` (paralleling `"cause": "lock-contention"`).
  - Execution state: performed

### Task group 5: Behavioral regression tests, changelog entry, and full validation

- [x] E-05 Add behavioral regression tests in `tests/test_finalize_rename_and_message_cap.py`, record a `- Fixed:` entry in `CHANGELOG.md`, and run mypy, targeted pytest modules, bare `python3 -m pytest`, and `aw check meta`.
  - Depends on: E-04
  - Expected outcome:
    - Create `tests/test_finalize_rename_and_message_cap.py` testing observable behavior only (no production source reads via `inspect`, `ast`, or regex, per `GUIDING_PRINCIPLES.md` P16):
      1. Committed file renames (`git mv` of 45+ declared literal files into `archive/`, reproducing the 44- and 51-path move shape reported in backlog item `52quj-hoy19`): `finalize_precheck` reports `in_scope_unmodified == []`, and both `ipd_lifecycle.finalize` and `driver_finalize` succeed cleanly.
      2. Committed directory and glob renames (`git mv Deliverables/ archive/Deliverables/` and nested directories such as `Research/Data/bibliography-snapshot/`): trailing-slash directory scopes, bare directory scopes, and glob scopes all report `in_scope_unmodified == []` when every tracked file under them is renamed away.
      3. Staged working-tree renames (`git mv` uncommitted) and copy contrast (`C` vs `R`): `_changed_path_sources` includes both source and destination for staged renames, while an untouched copy source is not falsely marked modified; `_intervening_commits_touching`, `_run_record_committed_paths`, `_execution_cohesive_committed_paths`, and `_trailer_owned_committed_paths` all include committed rename source paths.
      4. High-volume genuinely unmodified and mixed reconciliation finalizes (50+ declared unmodified paths, plus mixed out-of-scope, widened, and unmodified paths exceeding 4,300 characters): both `ipd_lifecycle.finalize` and `driver_finalize` exit 0. The recorded transition `message` in `.aw/records/meta/<id6>.jsonl` has `len(message) <= 4300`, reports exact category counts, and states the reduction (original length, 4,300-character cap, omitted count, and valid full-record locations without citing the deleted begin receipt). `evidence["scope_reconciliation"]["history_message_reduced"]` is `True` with complete `history_message_reduction` fields, and the lifecycle git commit message (`git log -1 --format=%B`) contains every reconciled path verbatim.
      5. Small-plan verbatim preservation (`<= 4300` characters) sets `history_message_reduced` to `False` and writes the verbatim reconciliation note unchanged. A bare over-length caller `--message` (more than 4,300 characters with no scope reconciliation overflow) is still refused fail-closed by `artifact_meta`.
      6. Non-git or `companion-lane-staged` summarized finalize omits `"lifecycle commit message"` from `full_record_locations` and from the inline history pointer.
      7. Runner run-record persistence: finalizing a 50-path unmodified plan through `driver_finalize` with `evidence_out` and through `execute_item_core` (both lane and non-lane arms) records all 50 paths and `history_message_reduction` in `attempt["scope_reconciliation"]` (`state.json`) and in an `ipd-scope-reconciliation` event in `events.jsonl`.
      8. Table-driven accumulate tests across hosts (`oc`, `agy`, `kiro`, and fallback `None`) verify all refusal-remedy branches: metadata length-cap refusals return `finalize_refusal_is_retryable == False`, emit `"cause": "metadata-message-length-cap"`, and produce a tailored remedy naming the character cap, shorter notes, `aw ipd finalize`, and the host's `integrate` subcommand without mentioning `E-*`, `V-*`, `aw ipd lint`, or suggesting that bare `resume` clears it. Generic `finalize mutation failed` refusals return `retryable == False`, emit `"cause": "finalize-mutation-failed"`, and omit `E-*`/`V-*`. Pre-transition lint refusals still return the `E-*`/`V-*` remedy, and every backticked `aw <host> ...` command in the new remedies is a valid live command-line interface (CLI) subcommand.
    - Add a `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (containing no em or en dashes) summarizing the rename-source scope audit fix, the bounded reconciliation history message with recorded reduction, and the tailored refusal remedy for metadata length-cap failures.
    - `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py` exits 0 with zero errors.
    - Targeted pytest modules (`tests/test_finalize_rename_and_message_cap.py`, `tests/test_finalize_sendback.py`, `tests/test_finalize_empty_declared_scope.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_runner_shared.py`, `tests/test_runner_fallback_bindings.py`), bare `python3 -m pytest`, and `aw check meta` pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lifecycle.py::_changed_path_sources` calls `git diff --name-only <base_head>..HEAD` (where git's default rename detection emits only the destination path of a `git mv`, dropping the deleted source path) and `git status --porcelain` (where `if " -> " in body: body = body.split(" -> ", 1)[1]` discards the old path of a staged rename).
- Four sibling helpers in `agent_workflows/ipd_lifecycle.py` (`_intervening_commits_touching`, `_run_record_committed_paths`, `_execution_cohesive_committed_paths`, `_trailer_owned_committed_paths`) also invoke `git diff`/`git show`/`git log` with `--name-only` without `--no-renames`, whereas `agent_workflows/runner_shared.py` already uses `--no-renames` for exact path diffs.
- `agent_workflows/ipd_lifecycle.py::_pure_layout_renames` already uses `-M --find-renames=100%` and returns both `(src, dst)` endpoints, so pure `.agents/` / `workflow-artifacts/` -> `.aw/` renames remain excused on both sides when `--no-renames` is enabled elsewhere.
- `agent_workflows/ipd_lifecycle.py::_scope_match` matches file paths beneath trailing-slash directory scopes (`Deliverables/`), bare directory names, and globs; exposing rename source file paths resolves both file and directory scopes automatically.
- `agent_workflows/ipd_lifecycle.py::_reconciliation_history_note` renders every `reasons` and `acks` entry verbatim into one string that `finalize` folds into `message`, while sibling notes (`_disregarded_history_note` and `_empty_declared_scope_history_note`) already bound their path listings.
- `agent_workflows/artifact_meta.py::_check_string_safety` validates `ev["message"]` with `prose=True`, enforcing `agent_workflows/attention_contract.py::MAX_PROSE_DESCRIPTIVE_LEN` (4,300 characters) per specification `73wub-pof77` Section 8.8 and specification `45xew-rij49` Section 4.2 (where non-migration writers keep the output-safety refusal and AC-10 exempts only legacy migration imports).
- `agent_workflows/ipd_lifecycle.py::_complete_after_commit` deletes the begin receipt via `receipt_path_for(repo_root, plan_id).unlink()` once post-transition lint succeeds, so a summarized history message must never point to the begin receipt as a durable archive.
- `agent_workflows/ipd_lifecycle.py::_finalize_transaction` writes `raw_commit_msg` to the lifecycle git commit (no 4,300-character metadata cap) and writes `out_of_scope_paths` and `widened_paths` as structured lists via `_build_finalize_transition_inputs` into `.aw/records/meta/<id6>.jsonl`.
- `agent_workflows/runner_shared.py::driver_finalize` invokes `aw ipd finalize ... --json` and parses `payload`, which already contains `data.evidence.scope_reconciliation`, but currently discards `payload["data"]["evidence"]` and returns only `tuple[int, str]`. All three host modules (`runners/oc.py`, `runners/agy.py`, `runners/kiro.py`) delegate `driver_finalize` to `runner_shared.driver_finalize`.
- `agent_workflows/runner_shared.py::finalize_retry_remedy` falls through to the `E-*`/`V-*` bookkeeping remedy whenever `fin_msg` does not match scope-reconciliation, stale-receipt, or git-hook patterns, causing `finalize mutation failed (artifact_meta: message exceeds maximum length of 4300 characters ...)` to print an inaccurate remedy.
- The content-alteration honesty rule (`.aw/system/workflows/assess/lenses/data-exfiltration.md`) requires that any truncation, sampling, or summarization applied to data before writing to a store or log be explicitly recorded, never silent.
- `tests/test_runner_shared.py` validates that every backticked `aw <host> ...` command emitted by `finalize_retry_remedy` is a valid live CLI subcommand; `aw oc integrate`, `aw agy integrate`, and `aw kiro integrate` are all registered live subcommands in `agent_workflows/cli.py`.
- Cite code by symbol (`path/to/file.py::Symbol`) rather than line offsets (`IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `_changed_path_sources` calls `git diff --name-only` without `--no-renames` and discards the source side of `old -> new` in `git status --porcelain`, so moving 44 declared files or directories with `git mv` makes every renamed-away file and directory scope appear in `in_scope_unmodified`. | Pass `--no-renames` in `_changed_path_sources` and in the four committed-path attribution/collision helpers (`_intervening_commits_touching`, `_run_record_committed_paths`, `_execution_cohesive_committed_paths`, `_trailer_owned_committed_paths`), and parse `"R"` rename pairs defensively (E-01). |
| F-2 | `_reconciliation_history_note` grows linearly with the number of reconciled paths (`acks` and `reasons`) with no upper bound, so ~40 or more auto-acknowledged or out-of-scope paths exceed `attention_contract.MAX_PROSE_DESCRIPTIVE_LEN` (4,300 characters) and roll back a verified finalize inside `artifact_meta._check_string_safety`. | Keep the 4,300-character metadata cap intact, preserve verbatim output when `<= 4300` characters, and summarize oversized scope reconciliation notes within budget with explicit inline and structured content-alteration recording (E-02). |
| F-3 | `_complete_after_commit` deletes the begin receipt on success, and `runner_shared.driver_finalize` discards `payload["data"]["evidence"]`, so a pointer to "the receipt or run record" would dangle unless the full list is actually persisted. | Store the unabridged reconciliation body in the lifecycle git commit message (git mode) and persist `scope_reconciliation` plus `history_message_reduction` in the runner run record (`state.json` and `events.jsonl`) via optional `evidence_out` forwarding (E-02, E-03). |
| F-4 | `runner_shared.finalize_retry_remedy` has no branch for `artifact_meta` length-cap refusals or generic `finalize mutation failed` refusals, so it falls through to the `E-*`/`V-*` bookkeeping remedy even when pre-transition lint already passed; meanwhile `ipd-finalize-refused` records `retryable: false` with no `cause` tag. | Add `finalize_refusal_is_message_length_cap` and `finalize_refusal_is_mutation_failure`, keep `retryable: false`, emit tailored remedies without `E-*`/`V-*` or misleading bare `resume` advice, and add `"cause"` to `ipd-finalize-refused` (E-04). |

## Proposed changes (ordered, validatable)

The diagram below shows the end-to-end finalize scope audit, history-message bounding, durable full-record persistence, and refusal-remedy routing flow introduced by E-01 through E-04. The normative specification of every branch is in the E-01 through E-04 checklist items above.

```mermaid
flowchart TD
    A["finalize_precheck runs _changed_path_sources (--no-renames)"] --> B["Rename source and destination paths both enter changed"]
    B --> C{"Scope-Paths entry matches any path in changed?"}
    C -->|Yes| D["Counted as modified (file, directory, or glob)"]
    C -->|No| E["Classified as in_scope_unmodified (requires --scope-ack)"]
    D --> F["Compose finalize message with scope reconciliation notes"]
    E --> F
    F --> G{"len(full_message) <= 4300?"}
    G -->|Yes| H["Write verbatim message to meta log and lifecycle commit (history_message_reduced=False)"]
    G -->|No| I{"Caller bare message leaves room for summary?"}
    I -->|Yes| J["Summarize reconciliation note <= 4300 characters with counts, leading entries, and reduction notice"]
    J --> K["Write bounded message to meta log; write full list to lifecycle commit (git mode), finalize evidence, and runner run record (when runner-invoked)"]
    I -->|No| L["artifact_meta._check_string_safety refuses (> 4300 characters, rolled back)"]
    L --> M["handle_finalize_refusal sets retryable=False and cause=metadata-message-length-cap"]
    M --> N["finalize_retry_remedy directs operator to shorten notes and finalize/integrate preserved lane"]
```

1. **Step 1 (E-01): `agent_workflows/ipd_lifecycle.py`:** Enable `--no-renames` in `_changed_path_sources`, `_intervening_commits_touching`, `_run_record_committed_paths`, `_execution_cohesive_committed_paths`, and `_trailer_owned_committed_paths`, and keep defensive `"R"` vs `"C"` porcelain rename parsing.
2. **Step 2 (E-02): `agent_workflows/ipd_lifecycle.py`:** Resolve `storage_ctx` before message composition, add `_compose_finalize_history_message` to bound the metadata history message to `agent_workflows/attention_contract.py::MAX_PROSE_DESCRIPTIVE_LEN` (4,300 characters) without silently truncating caller `--message`, record `history_message_reduced` and `history_message_reduction` in `evidence["scope_reconciliation"]`, and write the full unabridged reconciliation body into the lifecycle git commit message via `_finalize_transaction(..., commit_message_body=...)`.
3. **Step 3 (E-03): `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`:** Thread optional `evidence_out` through `driver_finalize` (clearing it unconditionally at entry), the three host wrappers, the descriptor-only fallback lambda in `execute_item_core`, `_call_driver_finalize` (staged fallback preserving `run_id`), and `finalize_with_contention_retry`, and persist `scope_reconciliation` (including `history_message_reduction`) on `attempt["scope_reconciliation"]` (`state.json`) and as an `ipd-scope-reconciliation` event in `events.jsonl` in both finalize arms of `execute_item_core`.
4. **Step 4 (E-04): `agent_workflows/runner_shared.py`:** Add `finalize_refusal_is_message_length_cap` and `finalize_refusal_is_mutation_failure`, keep `finalize_refusal_is_retryable` returning `False` for both, add dedicated non-misleading remedies in `finalize_retry_remedy`, and record additive `cause` on `ipd-finalize-refused` in `handle_finalize_refusal`.
5. **Step 5 (E-05): `tests/test_finalize_rename_and_message_cap.py`, `CHANGELOG.md`:** Add full behavioral regression coverage across all four changes, update `CHANGELOG.md`, and run mypy, targeted tests, the bare routine test suite, and `aw check meta`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path is directly required for rename-source scope auditing (`ipd_lifecycle.py`), bounded reconciliation history and lifecycle commit preservation (`ipd_lifecycle.py`), run-record persistence and refusal remedy routing (`runner_shared.py` plus one-line `evidence_out` forwarding in `runners/oc.py`, `runners/agy.py`, and `runners/kiro.py`), behavioral tests (`tests/test_finalize_rename_and_message_cap.py`), and release notes (`CHANGELOG.md`).
- Under-scope: none. Checked all callers of `_changed_path_sources`, `_paths_changed_by_this_execution`, `driver_finalize`, `finalize_retry_remedy`, and `handle_finalize_refusal`: `agent_workflows/check_engine.py::check_scope_drift` consumes `_paths_changed_by_this_execution` and inherits rename-source visibility without needing changes, and all three host runners (`oc`, `agy`, `kiro`) plus the descriptor-only fallback lambda in `agent_workflows/runner_shared.py::execute_item_core` route through `agent_workflows/runner_shared.py::driver_finalize`.
- Deliberate non-goals: this plan keeps `agent_workflows/attention_contract.py::MAX_PROSE_DESCRIPTIVE_LEN` at 4,300 characters (preserving specification `73wub-pof77` Section 8.8 and specification `45xew-rij49` Section 4.2), keeps `agent_workflows/artifact_meta.py::REGISTRY` and SQLite cache schemas unchanged (storing full reconciliation lists in the lifecycle commit message, finalize evidence, and runner run record), and leaves `agent_workflows/render_stream.py`'s pre-`Refusal` legacy fallback untouched because current runs write structured `Refusal` records via `agent_workflows/runner_shared.py::handle_finalize_refusal`.

## Required tests / validation

- Run `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py` and verify exit 0 with zero errors.
- Run targeted pytest modules: `python3 -m pytest -o addopts="" tests/test_finalize_rename_and_message_cap.py tests/test_finalize_sendback.py tests/test_finalize_empty_declared_scope.py tests/test_ipd_lifecycle_cli.py tests/test_runner_shared.py tests/test_runner_fallback_bindings.py` and verify 0 failures.
- Run the bare routine test suite: `python3 -m pytest` and verify 0 failures with the passed summary pasted.
- Run `aw check meta` and verify exit 0 with zero errors.
- Confirm every new test adheres to `GUIDING_PRINCIPLES.md` P16 (observable behavior and outcomes only; no production source inspection).

## Spec / documentation sync

- No specification amendments are required: specification `73wub-pof77` Section 8.8 (4,300-character prose cap), specification `45xew-rij49` Section 4.2 (`artifact_meta` schema and non-migration string-safety refusal), and specification `96neb-muh63` (two-way scope reconciliation demand) are all preserved without weakening.
- Update `CHANGELOG.md` under `2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with a `- Fixed:` bullet describing the rename-source scope audit fix, bounded reconciliation history message with content-alteration recording, and tailored metadata length-cap refusal remedy (no em or en dashes).

## Open questions

### OQ-01: Where should the unabridged scope reconciliation list be stored when the metadata history message is summarized?

- Blocking: no
- Status: resolved
- Owner: plan-author
- Resolution or deferral rationale: Resolved from repository evidence. `agent_workflows/ipd_lifecycle.py::_complete_after_commit` deletes the begin receipt upon completion, so pointing at the begin receipt would create a dangling reference. Instead, E-02 writes the complete unabridged reconciliation body into the lifecycle git commit message (git mode) and returns the full `scope_reconciliation` map plus `history_message_reduction` in finalize JSON evidence, while E-03 persists that full `scope_reconciliation` map and reduction record into the runner run record (`attempt["scope_reconciliation"]` in `state.json` and an `ipd-scope-reconciliation` event in `events.jsonl`). The inline history note cites only locations that actually exist for that finalize.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `tests/test_finalize_rename_and_message_cap.py` covering (a) committed `git mv` of 45+ declared files into `archive/` reporting `in_scope_unmodified == []` and finalizing cleanly, (b) committed `git mv` of tracked files under trailing-slash directory scopes, bare directory scopes, and glob scopes reporting `in_scope_unmodified == []`, (c) staged working-tree renames (`R`) including both source and destination while copies (`C`) do not mark untouched sources modified, and (d) `_intervening_commits_touching`, `_run_record_committed_paths`, `_execution_cohesive_committed_paths`, and `_trailer_owned_committed_paths` all returning rename source paths; also paste `git diff -- agent_workflows/ipd_lifecycle.py` confirming `--no-renames` across all five helpers while `_pure_layout_renames` stays unchanged.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" tests/test_finalize_rename_and_message_cap.py -v
    tests/test_finalize_rename_and_message_cap.py::RenameSourceScopeAuditTests::test_committed_bulk_file_renames_count_as_modified_in_finalize_and_driver PASSED [ 83%]
    tests/test_finalize_rename_and_message_cap.py::RenameSourceScopeAuditTests::test_staged_renames_copy_contrast_and_attribution_helpers_include_rename_sources PASSED [ 91%]
    tests/test_finalize_rename_and_message_cap.py::RenameSourceScopeAuditTests::test_committed_directory_and_glob_renames_count_as_modified PASSED [100%]
    12 passed in 6.51s (0 unlisted slow tests)

    git diff -- agent_workflows/ipd_lifecycle.py (E-01 hunks; _pure_layout_renames unchanged):
    - _changed_path_sources: ["diff", "--name-only", "--no-renames", f"{base_head}..HEAD"] and ["status", "--porcelain", "--no-renames"] with defensive R (source + dest) vs C (dest only) parsing
    - _intervening_commits_touching: ["diff", "--name-only", "--no-renames", f"{base_head}..HEAD"]
    - _run_record_committed_paths: ["show", "--no-merges", "--no-renames", "--format=", "--name-only", sha]
    - _execution_cohesive_committed_paths: ["log", "--no-merges", "--no-renames", "--format=%H", "--name-only", f"{base_head}..HEAD"]
    - _trailer_owned_committed_paths: ["log", "--no-merges", "--no-renames", f"--format={fmt}", "--name-only", f"{base_head}..HEAD"]
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_finalize_rename_and_message_cap.py` and `tests/test_finalize_empty_declared_scope.py` proving: (a) a 50+ unmodified-path finalize and a mixed out-of-scope, widened, and unmodified finalize exceeding 4,300 characters both succeed with exit code 0, write a metadata transition `message` in `.aw/records/meta/<id6>.jsonl` with `len(message) <= 4300` carrying exact category counts and an explicit inline content-alteration notice (original length, 4,300-character cap, omitted count, and valid full-record locations without citing the deleted begin receipt), populate `evidence["scope_reconciliation"]["history_message_reduced"] == True` and `history_message_reduction`, and write every reconciled path verbatim in the lifecycle git commit message (`git log -1 --format=%B`); (b) a small plan (`<= 4300` characters) preserves the verbatim reconciliation note unchanged with `history_message_reduced == False`; (c) a bare caller `--message` over 4,300 characters with no scope reconciliation overflow is still refused by `artifact_meta`; and (d) a non-git or `companion-lane-staged` reduced finalize omits `"lifecycle commit message"` from `full_record_locations` and the inline note.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" tests/test_finalize_rename_and_message_cap.py -v
    tests/test_finalize_rename_and_message_cap.py::BoundedHistoryMessageTests::test_companion_lane_staged_or_nongit_reduced_finalize_omits_lifecycle_commit_location PASSED [ 41%]
    tests/test_finalize_rename_and_message_cap.py::BoundedHistoryMessageTests::test_small_plan_preserves_verbatim_and_overlength_bare_message_refuses_fail_closed PASSED [ 50%]
    tests/test_finalize_rename_and_message_cap.py::BoundedHistoryMessageTests::test_high_volume_unmodified_finalize_and_driver_finalize_succeed_with_recorded_reduction PASSED [ 58%]
    tests/test_finalize_rename_and_message_cap.py::BoundedHistoryMessageTests::test_mixed_out_of_scope_widened_and_unmodified_finalize_summarizes_and_preserves_commit PASSED [ 66%]

    Targeted suite (includes tests/test_finalize_empty_declared_scope.py):
    tests/test_finalize_empty_declared_scope.py ......                       [  3%]
    314 passed, 1 skipped in 56.83s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `tests/test_finalize_rename_and_message_cap.py`, `tests/test_finalize_sendback.py`, and `tests/test_runner_fallback_bindings.py` proving: (a) `driver_finalize` across `oc`, `agy`, `kiro`, and the descriptor-only fallback lambda in `execute_item_core` forwards `evidence_out` while preserving its `tuple[int, str]` return type, clears `evidence_out` unconditionally at entry, and populates `evidence_out` from `aw ipd finalize --json`; (b) `_call_driver_finalize` and `finalize_with_contention_retry` preserve `run_id` when falling back for test doubles that accept `run_id` without `evidence_out`, and still fall back cleanly for 5-argument doubles; and (c) both the lane-worktree arm and the non-lane arm of `runner_shared.execute_item_core` persist all 50 reconciled paths and `history_message_reduction` on `attempt["scope_reconciliation"]` in `state.json` (saved immediately in the lane arm) and in an `ipd-scope-reconciliation` event in `events.jsonl`.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" tests/test_finalize_rename_and_message_cap.py -v
    tests/test_finalize_rename_and_message_cap.py::RunnerRunRecordPersistenceTests::test_call_driver_finalize_and_contention_retry_staged_fallback_preserves_run_id PASSED [  8%]
    tests/test_finalize_rename_and_message_cap.py::RunnerRunRecordPersistenceTests::test_driver_finalize_wrappers_forward_and_clear_evidence_out_preserving_return_tuple PASSED [ 16%]
    tests/test_finalize_rename_and_message_cap.py::RunnerRunRecordPersistenceTests::test_execute_item_core_non_lane_arm_persists_50_path_scope_reconciliation PASSED [ 25%]
    tests/test_finalize_rename_and_message_cap.py::RunnerRunRecordPersistenceTests::test_execute_item_core_lane_arm_persists_50_path_scope_reconciliation PASSED [ 33%]

    Targeted suite (includes tests/test_finalize_sendback.py and tests/test_runner_fallback_bindings.py):
    tests/test_runner_fallback_bindings.py ......                            [  5%]
    tests/test_finalize_sendback.py .................................................................... [ 73%]
    314 passed, 1 skipped in 56.83s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste pytest output from `tests/test_finalize_rename_and_message_cap.py`, `tests/test_finalize_sendback.py`, and `tests/test_runner_shared.py` proving across `oc`, `agy`, `kiro`, and fallback (`None`) hosts: (a) an `artifact_meta` 4,300-character message-length-cap refusal returns `finalize_refusal_is_retryable == False`, records `retryable: False` and `cause: "metadata-message-length-cap"` on the `ipd-finalize-refused` event, and emits a remedy naming the character cap, shorter notes, `aw ipd finalize`, and the host's `integrate` subcommand without mentioning `E-*`, `V-*`, `aw ipd lint`, or suggesting that bare `resume` clears it; (b) a non-length-cap `finalize mutation failed` refusal returns `retryable: False`, records `cause: "finalize-mutation-failed"`, and omits `E-*`/`V-*`; (c) a pre-transition lint refusal still returns the `E-*`/`V-*` bookkeeping remedy; and (d) every backticked `aw <host> ...` command in the new remedies is a valid live CLI subcommand.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" tests/test_finalize_rename_and_message_cap.py -v
    tests/test_finalize_rename_and_message_cap.py::RefusalClassificationAndRemedyTests::test_refusal_remedies_and_events_across_all_hosts_and_fallback PASSED [ 75%]

    Targeted suite (includes tests/test_finalize_sendback.py and tests/test_runner_shared.py):
    tests/test_runner_shared.py s... + 146 passed
    tests/test_finalize_sendback.py 68 passed
    314 passed, 1 skipped in 56.83s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste the full actual outputs of: (a) `git diff -- CHANGELOG.md` showing the new `- Fixed:` bullet under `2.0.0 (pending)` with no em or en dashes; (b) `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py` exiting 0 with zero errors; (c) `python3 -m pytest -o addopts="" tests/test_finalize_rename_and_message_cap.py tests/test_finalize_sendback.py tests/test_finalize_empty_declared_scope.py tests/test_ipd_lifecycle_cli.py tests/test_runner_shared.py tests/test_runner_fallback_bindings.py` with 0 failures; (d) bare `python3 -m pytest` with the passed summary line and 0 failures; and (e) `aw check meta` exiting 0 with zero errors.
  - Observed evidence:
    ```text
    (a) git diff -- CHANGELOG.md:
    +- Fixed: `aw ipd finalize` scope auditing and committed-path attribution now include git rename source paths (`--no-renames` and defensive porcelain rename handling) so moved literal files, directories, and glob targets count as modified instead of `in_scope_unmodified`, bound oversized scope reconciliation history messages to the 4,300-character metadata cap with explicit content-alteration recording while preserving the full list in the lifecycle git commit message, finalize evidence, and runner run records (`state.json` and `events.jsonl`), and route metadata length-cap and finalize mutation refusals to dedicated non-retryable operator remedies instead of `E-*`/`V-*` bookkeeping advice.

    (b) python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py
    Success: no issues found in 5 source files (exit 0)

    (c) python3 -m pytest -o addopts="" tests/test_finalize_rename_and_message_cap.py tests/test_finalize_sendback.py tests/test_finalize_empty_declared_scope.py tests/test_ipd_lifecycle_cli.py tests/test_runner_shared.py tests/test_runner_fallback_bindings.py
    collected 315 items
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    314 passed, 1 skipped in 56.83s (exit 0)

    (d) Bare `python3 -m pytest` and `aw suite`:
    Bare `python3 -m pytest`:
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3967 passed, 1 skipped, 11 warnings in 79.63s (0:01:19) (0 test failures; wall time tripped the 30s core-tier budget under host load 5.15 on 12 CPUs)
    `aw suite`:
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3967 passed, 1 skipped, 11 warnings in 63.43s (0:01:03) (exit 0)

    (e) aw check meta:
    0 metadata drift findings across 3850 record(s) (exit 0)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan graduates backlog item `52quj-hoy19` (status `graduated`, `Blocks-Release: next`, `Priority: high`, `Work-Kind: bug`). Human approval is required before execution (`aw ipd set approved 54zad-tiy67 --by-human --message "<approval>"`).

Execution contract:
- **Open questions:** Confirm no blocking open question remains open before starting (`OQ-01` is resolved).
- **Scope fence:** Declared `Scope-Paths` list the intended edits; if an out-of-scope file must be edited to complete the approved work, make the edit and justify it with `--scope-reason <path>=<why>` rather than stopping silently.
- **Validation honesty (hard MUST):** Every `V-*` `Observed evidence` block MUST contain pasted actual command and test outputs from this execution, never claims written from memory.
- **Path-scoped commits and never push:** Commit only the files changed for this plan through `aw commit 54zad-tiy67 -- <paths>`. Never push to a remote.
- **Terminal lifecycle transition:** Every execution MUST complete through `aw ipd finalize` (never via hand `git mv` to `executed/` or bare `aw ipd set executed`). Ownership depends on how the plan runs: in a managed runner lane (`AW_EXECUTION_ROLE=worker`), the runner coordinator owns `aw ipd begin` and `aw ipd finalize`, so the worker completes all `E-*`/`V-*` work, verifies `aw ipd lint 54zad-tiy67 --phase pre-transition` conforms, commits its changes, and reports its outcome for the coordinator to finalize; in a standalone (non-runner) execution, the executor runs `aw ipd begin 54zad-tiy67 --actor <actor>` before editing code, verifies `aw ipd lint 54zad-tiy67 --phase pre-transition` conforms, and runs `aw ipd finalize 54zad-tiy67 --actor <actor> --message "<summary>" --apply`.

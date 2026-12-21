---
id: 92gum-yiz22
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/92gum-yiz22.jsonl; use `aw show 92gum-yiz22`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add append-only review_rebind repair, guard log-review bindings, and repair 62qez-yen27

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add an append-only `review_rebind` metadata event operation in `agent_workflows/artifact_meta.py`, teach `aw meta repair` to reconcile an unambiguous orphaned logged `review_ref` binding with explicit confirmation, and guard `aw meta log-review` against writing mismatched `review_ref` values for gate reviews. Apply `aw meta repair 62qez-yen27 --apply --confirm` so `.aw/records/meta/62qez-yen27.jsonl` preserves its immutable prefix byte-identically while resolving both `meta.review-rounds-drift` errors reported by `aw check meta` on `main` (backlog `56buf-zut96`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Append-only `review_rebind` event operation and cache projection

- [x] E-01 Register the append-only `review_rebind` event operation in `agent_workflows/artifact_meta.py`, permit it on terminal logs in `agent_workflows/hooks/meta_log_append_gate.py`, and project its rebound `review_ref` in `agent_workflows/meta_cli.py`.
  1. In `agent_workflows/artifact_meta.py`:
     - Add `"review_rebind"` to `COVERED_OPS` and register its schema in `OP_PAYLOAD_SCHEMAS` with `"target_seq": (int, True)` and `"review_ref": (str, False)`. Omit `"review_ref"` to rebind to the default (`None`) binding, matching specification `45xew-rij49` Section 4.2 (absent keys are omitted rather than written as `null`).
     - In `validate_event`, add an explicit `elif op == "review_rebind":` branch (because `validate_event` checks unknown keys against `OP_PAYLOAD_SCHEMAS` but enforces required keys and types per op): accept `"review_rebind"` only when `artifact_type` is `None`, `"ipd"`, or `"spec"`; require `"target_seq"` to be present and an `int` (not `bool`) with `target_seq >= 1`; and when `"review_ref"` is present, require a non-empty `str` with no leading or trailing whitespace (`isinstance(rref, str) and bool(rref) and rref == rref.strip()`, rejecting `None`, blank strings, and untrimmed values).
     - In `validate_new_events`, when `ev["op"] == "review_rebind"` and `"review_ref"` is present, run `_check_string_safety("review_ref", rref, prose=False, migration_import=migration_import)`, `_check_no_absolute_paths_in_text("review_ref", rref)`, and (when `not skip_leak_check`) `_check_leak_sanitizer(rref, "review_ref", ruleset)`.
     - In `replay`, handle `op == "review_rebind"`: require `target_seq < s` (strictly earlier sequence number in the same log); locate the single prior review row in `reviews_rows` with `r["seq"] == target_seq` (raising `ValueError` if none exists); normalize `new_ref = ev["review_ref"].strip()` when `"review_ref"` is present else `None`; raise `ValueError` if any other row in `reviews_rows` (`r["seq"] != target_seq`) already holds `(r["review_ref"], r["round"]) == (new_ref, target_row["round"])`; and update `target_row["review_ref"] = new_ref` without modifying `verdict`, `review_kind`, `readiness`, `review_depth`, `round`, `status`, or any other field.
     - Bump `LOADER_VERSION` monotonically by 1 from `HEAD`'s current version (`"log_v8"` to `"log_v9"`, or `"log_v<N+1>"` if a prior plan lands first) so existing Structured Query Language database (SQLite) caches automatically rebuild with replayed `review_rebind` bindings.
  2. In `agent_workflows/hooks/meta_log_append_gate.py`, add `"review_rebind"` to `_TERMINAL_FREE_OPS` (alongside `"note"`, `"review"`, and `"turn"`) and update the module docstring and terminal-log refusal messages to list `review_rebind`, so terminal logs (such as executed plan `62qez-yen27`) accept `review_rebind` appends while keeping status, verdicts, `readiness`, `approval`, `coverage`, and `scope_result` frozen.
  3. In `agent_workflows/meta_cli.py`:
     - In `_fmt_event_row`, add an `elif op == "review_rebind":` branch formatting `review_rebind seq <target_seq> -> <review_ref or 'default'>`.
     - In `check_meta`, populate `logged_review_rounds` from `SELECT subject_id6, review_ref, round FROM reviews WHERE source_path = '' ORDER BY subject_id6, seq` instead of `SELECT id6, raw FROM events WHERE op = 'review' ORDER BY id6, seq`, so `aw check meta` and all SQLite `reviews` readers share one authoritative replayed binding view.
  - Depends on: none
  - Expected outcome: `artifact_meta.replay` applies `review_rebind` to the target review row and refuses missing targets, forward `target_seq`, wrong artifact types, unsafe strings, or duplicate `(review_ref, round)` collisions; `meta_log_append_gate` accepts `review_rebind` on terminal logs; `aw show <id6> --history` renders `review_rebind` lines; and `aw check meta` reads effective replayed review bindings from the SQLite `reviews` table.
  - Execution state: performed

### Task group 2: Confirmed `review_rebind` repair in `aw meta repair` and prevention guard in `aw meta log-review`

- [x] E-02 Teach `agent_workflows/meta_cli.py::meta_repair` to detect unambiguous orphaned logged review bindings, preview `review_rebind` actions, require `--apply --confirm`, and append `review_rebind` events without rewriting prior log lines.
  1. Add a helper `_plan_review_rebind_actions(ctx, tok, art_type, replayed_reviews)` in `agent_workflows/meta_cli.py`. Return empty planned actions and empty unrepairable diagnostics when `art_type not in ("ipd", "spec")` or when `replayed_reviews` is empty.
  2. Scan tracked review files for `tok` under `ctx.records_root / "reviews"` (recursively via `rglob("*.review.md")`, skipping `README.md` and dot-prefixed subdirectories). For each file, wrap `_meta.load_legacy_review(path, ctx.records_root, repo_root=ctx.repo_root)` in `try ... except (OSError, ValueError): continue` so an unrelated malformed review file never crashes repair. Retain only files whose `rf_row["subject_id6"] == tok`, and only for those matching files parse `file_rounds = [r.number for r in review_findings.parse_review_text(text).rounds]`. Mark a matching file eligible as a rebind target only when `rf_row["parse_ok"] == 1` and `len(file_rounds) == len(set(file_rounds))` (no duplicate round headings).
  3. Build `existing_file_refs = {rf["review_ref"] for rf in subject_files}` and `claimed_rounds_by_ref: Dict[Optional[str], Set[int]]` seeded with every replayed review row whose `review_ref` is in `existing_file_refs`.
  4. For each replayed review row `r` (in `seq` order) whose `r["review_ref"]` is NOT in `existing_file_refs` (an orphaned logged review binding):
     - Find eligible candidate review files for `tok` whose `file_rounds` contains `r["round"]` and whose `rf["review_ref"]` does not already contain `r["round"]` in `claimed_rounds_by_ref`.
     - When there is **exactly one** candidate file (with `target_ref = cand["review_ref"]`, which may be a non-empty string or `None`), build one `review_rebind` event (`{"op": "review_rebind", "target_seq": r["seq"], ...}` with `"review_ref": target_ref` included only when `target_ref is not None`, plus a concise `message` naming `target_seq`, `round`, old ref, and new ref), add `r["round"]` to `claimed_rounds_by_ref[target_ref]`, and append a planned action dict (`kind: "review_rebind"`, `path: log_loc`, `detail`, `target_seq`, `round`, `from_ref`, `to_ref`, `review_path`) and a `Change(kind="modify", path=log_loc, applied=False)`.
     - When there are **0** or **more than 1** candidate files, fail closed: emit no rebind event for that row and record an unrepairable diagnostic naming `target_seq`, `round`, `r["review_ref"]`, and candidate count (`0` missing target or `>1` ambiguous target).
  5. Wire `_plan_review_rebind_actions` into `meta_repair` using the replayed `target_proj["reviews"]`:
     - Track `non_rebind_actions` (move, journal, mirror, or diverged-tail resequence) separately from review-rebind actions. When `unrepairable_diags` is non-empty: if `not non_rebind_actions`, fail closed with exit 2 (`status="cannot-run"`, reporting all `unrepairable_diags` with rule `"review-rebind-ambiguous"` when `>1` candidates or `"review-rebind-no-target"` when `0` candidates) without modifying any file (never partially rebind one orphan while silently dropping another); if `non_rebind_actions` is non-empty, omit partial `rebind_events` and attach `unrepairable_diags` to the returned `CommandResult.diagnostics` so unrepairable orphans remain visible.
     - Set `needs_confirm = has_duplicate_seq or bool(rebind_events)`. In preview mode (`not apply`), recommend `aw meta repair <tok> --apply --confirm` whenever `needs_confirm` is true.
     - In `--apply` mode without `--confirm`, refuse with exit 2 and rule `"review-rebind-confirm-required"` (or `"diverged-tail-confirm-required"` when `has_duplicate_seq` is true) without writing any file.
     - In `--apply --confirm` mode: apply any `non_rebind_actions` through `_meta.repair(...)` first only when `non_rebind_actions` is non-empty; then append all `rebind_events` in one atomic `_meta.append(tok, rebind_events, project_context=ctx, actor={"tool": "aw meta repair"})` call (catching `(ValueError, RuntimeError)` and verifying `append_res.get("committed")`, returning exit 2 `status="cannot-run"` on refusal); return `repaired=True`, `seq` from `append_res["seq"]` (or `rep["seq"]` when no rebinds ran), `status` from `rep.get("status")` or `target_state.status`, and `applied=True` changes.
  - Depends on: E-01
  - Expected outcome: `aw meta repair <id6>` previews unambiguous orphaned `review_ref` rebinds, refuses `--apply` without `--confirm` (exit 2), fails closed on 0 or >1 candidate review files (including mixed repairable + unrepairable orphans, exit 2, zero writes), applies confirmed repairs by appending `review_rebind` without altering any prior log line, and reports `nothing to repair` on a second run.
  - Execution state: performed

- [x] E-03 Guard `agent_workflows/reviews.py::record_review` (`aw meta log-review`) against writing a `gate` review event whose `review_ref` disagrees with existing tracked gate review files for the subject, and update `_scan_subject_log` to honor `review_rebind`.
  1. In `agent_workflows/reviews.py::_scan_subject_log`, track logged review rows by `seq` (`review_by_seq: Dict[int, Tuple[Optional[str], int, Optional[str]]]` storing `(review_ref, round_num, review_kind)`). When an event has `op == "review_rebind"`, normalize `new_ref = ev["review_ref"].strip() if isinstance(ev.get("review_ref"), str) else None` and update `review_by_seq[target_seq]` to `(new_ref, round_num, rkind)` when `target_seq` is present. Derive both `recorded_rounds = [(rref, rnd) for rref, rnd, _ in review_by_seq.values()]` and `logged_kinds_by_ref: Dict[Optional[str], Set[str]]` so duplicate-round checks and gate-file classification both reflect rebound bindings.
  2. Add a helper `_check_gate_review_ref_binding(ctx, tok, round_number, proposed_ref, recorded_rounds, logged_kinds_by_ref)` in `agent_workflows/reviews.py` invoked inside `record_review` only when `review_kind == "gate"`:
     - Scan existing tracked review files for `tok` under `ctx.records_root / "reviews"` (skipping `README.md` and dot-prefixed subdirectories), wrapping `_meta.load_legacy_review` in `try ... except (OSError, ValueError): continue`, keeping only files whose `rf_row["subject_id6"] == tok`, and parsing rounds with `review_findings.parse_review_text` only for those matching files.
     - If no tracked review file exists on disk for `tok`, return `None` (preserving existing workflows and unit tests that record events before creating a review file).
     - Classify each subject review file as `"refinement"` or `"gate"` using `logged_kinds_by_ref.get(file_ref)` first (`"gate"` if present, else `"refinement"` if present, else `_meta.review_kind_of_file(rf_path)`), and separate `gate_files` (files classified as `"gate"`) from all `subject_files`.
     - Check three mismatch conditions and return a refusal message plus suggested command (causing `record_review` to return exit 2 with rule `"meta-log-review.review-ref-mismatch"` and write nothing):
       (a) An existing file in `gate_files` contains `round_number` in its parsed rounds, `(file_ref, round_number)` is not yet in `recorded_rounds`, and `file_ref != proposed_ref` (catches both omitting `--review-ref` when the gate file carries `ref:` and passing `--review-ref` when the gate file carries no `ref:`).
       (b) `proposed_ref` is a non-empty string that equals the repo-relative or records-relative path of an existing file in `subject_files` whose front-matter `review_ref` differs from `proposed_ref` (for example, the file has no `ref:` line).
       (c) `proposed_ref is None` while `gate_files` is non-empty and every file in `gate_files` carries a non-empty `review_ref` (so no default `ref=None` gate review file exists on disk, while subjects with only `specflow` refinement files such as `60tad-deg11` can still record their first default gate review).
     - Leave `review_kind == "refinement"` unchecked by this review-file guard so refinement records targeting research assessments or multi-file refinement workflows remain unaffected.
  - Depends on: E-01
  - Expected outcome: `aw meta log-review` refuses mismatched `gate` review bindings before writing to `.aw/records/meta/<id6>.jsonl`, names the observed file `ref` and corrected command in its exit-2 diagnostic, allows default `gate` logging on subjects that have only refinement review files on disk, honors `review_rebind` in duplicate-round detection, and keeps existing no-file and `refinement` calls unchanged.
  - Execution state: performed

### Task group 3: Behavioral tests, specification sync, live `62qez-yen27` repair, and validation

- [x] E-04 Create `tests/test_review_rebind_repair.py` (`pytestmark = pytest.mark.core`) with behavioral tests (zero source-inspection assertions) covering `review_rebind`, `aw meta repair`, `aw check meta`, `meta-log-append-gate`, and `aw meta log-review`.
  1. `review_rebind` replay, validation, and cache rebuild:
     - Appending `review_rebind` updates the target row's `review_ref` in both `artifact_meta.replay` and the SQLite `reviews` table (both `None -> str` and `str -> None` directions) without altering `verdict`, `review_kind`, `readiness`, `review_depth`, or `status`.
     - `validate_event` and `replay` refuse unknown `target_seq`, `target_seq >= seq`, non-`ipd`/non-`spec` artifact types, blank `review_ref`, absolute paths or leak-sanitizer hits in `review_ref`, and duplicate `(review_ref, round)` collisions.
     - `artifact_meta.LOADER_VERSION` is `"log_v9"` (or higher) and automatically rebuilds a `"log_v8"` SQLite cache.
  2. `meta-log-append-gate` and `aw check meta`:
     - Staging an appended `review_rebind` on an `executed` (terminal) plan passes `hooks.meta_log_append_gate.staged_log_messages` and `aw check`.
     - `aw check meta --agent` exits 1 with two `meta.review-rounds-drift` findings before repair and exits 0 with zero findings after `review_rebind` is appended.
     - `aw show <id6> --history` renders the `review_rebind` line clearly.
  3. `aw meta repair` review-rebind Command-Line Interface (CLI) workflow:
     - Reproducing `62qez-yen27`'s exact shape (Round 1 with path `review_ref`, Round 2 with `review_ref=None`, single review file with `ref: <path>` and Rounds `[1, 2]`): preview (`aw meta repair <id6>`) reports the planned `review_rebind` and writes nothing; `--apply` without `--confirm` exits 2 with `review-rebind-confirm-required` and writes nothing; `--apply --confirm` exits 0, leaves the prior log lines byte-identical, appends one `review_rebind` event, makes `aw check meta --agent` exit 0, and makes a second `aw meta repair <id6>` report `nothing to repair`.
     - Reverse direction (`str -> None`, reproducing the `37juk-joh93`/`41jud-vog96` shape where a sole review file has no `ref:`): `--apply --confirm` appends `review_rebind` without a `review_ref` key, and `aw check meta --agent` exits 0.
     - Fail-closed cases: 0 matching review files exits 2 (`review-rebind-no-target`, zero writes); 2 candidate review files both containing the orphaned round exits 2 (`review-rebind-ambiguous`, zero writes); mixed repairable + unrepairable orphaned review rows exits 2 with zero writes; a malformed review file with duplicate round headings is not auto-rebound; and an unrelated malformed review file for another subject does not crash `aw meta repair`.
  4. `aw meta log-review` mismatch guard:
     - Refuses (`exit 2`, rule `meta-log-review.review-ref-mismatch`, zero log writes) when omitting `--review-ref` against an existing gate review file carrying `ref:` (Round 2 `62qez-yen27` scenario), when passing `--review-ref <path>` against a review file with no `ref:` (Round 1 `37juk-joh93` scenario), and when omitting `--review-ref` when all existing gate review files carry explicit `ref:` values.
     - Succeeds when `--review-ref` matches the existing gate review file's `ref:`, when no review file exists yet, when only `refinement` review files with explicit `ref:` values exist on disk (`60tad-deg11` shape), and for `review_kind == "refinement"` calls; also respects rebound rounds in duplicate-round detection.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_review_rebind_repair.py` passes under pytest along with all existing metadata, repair, check-meta, append-gate, and log-review test suites.
  - Execution state: performed

- [x] E-05 Amend specification `45xew-rij49`, update `CHANGELOG.md`, repair `.aw/records/meta/62qez-yen27.jsonl` via `aw meta repair 62qez-yen27 --apply --confirm`, and run full validation.
  1. Amend `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (with dated amendment notes citing backlog `56buf-zut96` and plan `92gum-yiz22`):
     - Section `4.1a` (K4): note that `aw meta log-review` validates `gate` review bindings against existing tracked review files on disk, and that an orphaned historical binding may be corrected append-only through `review_rebind` via `aw meta repair`.
     - Section `4.2`: add `review_rebind` to the `op` list and document its payload (`target_seq`, optional non-empty `review_ref`, omitted for default binding, duplicate `(review_ref, round)` refusal, no field/status/verdict mutation).
     - Section `4.6` (Review rounds row), Section `4.7`, and Section `4.8`: document confirmed `aw meta repair <id6> --apply --confirm` support for unambiguous orphaned review bindings (and fail-closed refusal when 0 or >1 candidate review files match).
     - `OQ-30`, `AC-16`, and Section `5.2` step 4a (terminal log rules): add `review_rebind` to the ops a terminal log accepts without changing status or frozen attestations.
  2. Add a concise `Fixed:` bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` documenting `review_rebind`, confirmed `aw meta repair` review-binding reconciliation, the `aw meta log-review` mismatch guard, and the `62qez-yen27` repair (backlog `56buf-zut96`, plan `92gum-yiz22`), with no em or en dashes.
  3. Run `aw meta repair 62qez-yen27 --agent` (preview), confirm it plans exactly one `review_rebind` targeting `seq 14` (round 2) to `.aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md`, then run `aw meta repair 62qez-yen27 --apply --confirm` and verify via `git diff .aw/records/meta/62qez-yen27.jsonl` that lines 1 through 20 are unchanged and line 21 appends the single `review_rebind` event.
  4. Run `aw check meta --agent`, `aw check --agent`, `aw sanitize --agent`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/meta_log_append_gate.py agent_workflows/meta_cli.py agent_workflows/reviews.py`, targeted pytest (`tests/test_review_rebind_repair.py tests/test_check_meta.py tests/test_meta_repair_cli.py tests/test_meta_log_append_gate.py tests/test_reviews_record_walkthrough_new.py tests/test_artifact_meta_registry.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_cache.py tests/test_rejected_review_recovery.py tests/test_review_orch_readiness_companion.py`), and bare `python3 -m pytest`, then commit path-scoped through `aw commit 92gum-yiz22 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Spec `45xew-rij49` and `CHANGELOG.md` are synchronized, `.aw/records/meta/62qez-yen27.jsonl` preserves lines 1-20 verbatim with `seq 21` appended, `aw check meta --agent` exits 0 with 0 findings across the repository, `aw check --agent` and `aw sanitize --agent` pass cleanly, mypy and bare `python3 -m pytest` pass, and changes land in a path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `.aw/records/meta/62qez-yen27.jsonl` currently has 20 lines (`seq 1..20`, terminal status `executed` at `seq 18`): `seq 7` logs `op: "review"`, `round: 1`, `review_kind: "gate"`, with `review_ref: ".aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md"`; `seq 14` logs `op: "review"`, `round: 2`, `review_kind: "gate"`, with no `review_ref` key (`None`).
- `.aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md` is the sole review file for `62qez-yen27`, carries YAML front matter `ref: .aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md`, and contains both `## Round 1` (with `PR-001` `HIGH / OPEN`) and `## Round 2` (with `PR-001` `HIGH / FIXED`).
- `aw check meta` currently exits 1 with two `meta.review-rounds-drift` findings on `62qez-yen27`: `logged review rounds [2] for 62qez-yen27 (ref=None) have no bound review file` and `review rounds [1, 2] disagree with logged review events [1] for 62qez-yen27`.
- `agent_workflows/artifact_meta.py::check_staged_log_append` and `agent_workflows/hooks/meta_log_append_gate.py` enforce specification `45xew-rij49` Section 2 (`O5`), Section `4.2`, Section `4.8`, and `OQ-30`: metadata logs are strictly append-only (no earlier committed line may be modified or deleted), and terminal plan logs accept only ops in `_TERMINAL_FREE_OPS` (plus documented `rename` / `short_description` / migration overrides).
- `agent_workflows/artifact_meta.py::_load_sources` already populates SQLite table `reviews` from `replay()`'s `projection_data["reviews"]` using `INSERT OR REPLACE` keyed by `(subject_id6, source_path, seq)`, where logged review events carry `source_path = ''` and legacy file-synthesized rows carry `source_path != ''`.
- `agent_workflows/meta_cli.py::check_meta` currently queries `SELECT id6, raw FROM events WHERE op = 'review' ORDER BY id6, seq` directly rather than reading the projected `reviews` table (`WHERE source_path = ''`).
- `agent_workflows/artifact_meta.py::LOADER_VERSION` is currently `"log_v8"`, and all existing cache-rebuild tests in `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_artifact_meta_body_cache.py`, and `tests/test_open_questions_index.py` assert `int(LOADER_VERSION.removeprefix("log_v")) >= N` (`N <= 8`).
- `agent_workflows/plan_readiness.py` (`_is_gate_review_log_event`, `_log_event_verdict_approves`, `_newest_log_review_verdict`), `agent_workflows/review_sequence.py::_log_event_verdict_summary`, and `agent_workflows/ipd_lint.py` filter strictly on `op == "review"`, so `op == "review_rebind"` cannot be mistaken for a new review verdict or readiness attestation.
- Pending plan `32wis-suh39` (Set `awsynth`) also plans an edit to `agent_workflows/meta_cli.py::check_meta`'s review-event query (skipping `refinement` events bound to research `assessment` records); querying `reviews WHERE source_path = ''` (which stores both `review_kind` and `review_ref`) stays compatible with `32wis-suh39`.
- Draft stub `31goq-xoy46` (`.aw/records/plans/pending/20261221-prop-28sut-fag42-01-31goq-xoy46-proposal-from-28sut-fag42-repair-the-missing-review-ref-bind.ipd.md`) was auto-scaffolded during `28sut-fag42`'s run as an unlinked draft proposal describing the same defect; this plan leaves `31goq-xoy46` untouched (outside scope).

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `aw check meta` on `HEAD`; `.aw/records/meta/62qez-yen27.jsonl` (`seq 7`, `seq 14`) and `.aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md` | Round 1 was logged with `review_ref` set to the review file path (matching the file's front-matter `ref:`), while Round 2 (`seq 14`) was logged without `review_ref` (`None`), causing two `meta.review-rounds-drift` errors that leave `aw check meta` failing on `main`. |
| F-02 | `agent_workflows/meta_cli.py::meta_repair` and `agent_workflows/artifact_meta.py::COVERED_OPS` | `aw meta repair 62qez-yen27` reports `nothing to repair` because no append-only repair event exists to rebind an orphaned logged `review_ref`, while rewriting line 14 in place violates specification `45xew-rij49`'s append-only log invariant (`check.meta-log-append`). |
| F-03 | `agent_workflows/reviews.py::record_review` | `aw meta log-review` validates only duplicate `(review_ref, round)` pairs in the log and never checks existing tracked review files on disk, allowing a `gate` review round to be logged with an omitted or mismatched `--review-ref` (causing both the `62qez-yen27` Round 2 drift and the earlier `37juk-joh93`/`41jud-vog96`/`69nih-xed58` Round 1 drift). |
| F-04 | `agent_workflows/review_findings.py::subject_gating_blocks` and `agent_workflows/check_engine.py::evaluate_review_finding_escalation` | Splitting Round 1 and Round 2 of `62qez-yen27` into two separate `.review.md` files would fail correctness because `subject_gating_blocks` evaluates `doc.current_findings()` per file, leaving Round 1's `PR-001` (`HIGH / OPEN`, later fixed in Round 2) permanently exposed as an open gating finding. |
| F-05 | `agent_workflows/meta_cli.py::check_meta` | `check_meta` reads `logged_review_rounds` directly from raw `events WHERE op = 'review'` instead of the replayed `reviews` table (`WHERE source_path = ''`), so any append-only `review_rebind` projection would be ignored unless `check_meta` reads from `reviews`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Register `review_rebind` in `agent_workflows/artifact_meta.py` (`COVERED_OPS`, `OP_PAYLOAD_SCHEMAS`, `validate_event`, `validate_new_events`, `replay`, monotonic `LOADER_VERSION` bump `>= "log_v9"`), add `"review_rebind"` to `_TERMINAL_FREE_OPS` (and refusal text) in `agent_workflows/hooks/meta_log_append_gate.py`, and update `agent_workflows/meta_cli.py` (`_fmt_event_row` and `check_meta` reading `reviews WHERE source_path = ''`).
2. `E-02`: Extend `agent_workflows/meta_cli.py::meta_repair` with `_plan_review_rebind_actions` to detect unambiguous orphaned logged review bindings, require `--apply --confirm`, fail closed on 0 or >1 candidate review files, and append `review_rebind` through `artifact_meta.append`.
3. `E-03`: Update `agent_workflows/reviews.py::_scan_subject_log` to honor `review_rebind` and add `_check_gate_review_ref_binding` in `record_review` to refuse mismatched `gate` review bindings with exit 2 (`meta-log-review.review-ref-mismatch`).
4. `E-04`: Add core-marked behavioral tests in `tests/test_review_rebind_repair.py` covering every new event rule, cache rebuild, terminal append-gate check, repair preview/confirm/fail-closed/idempotence path, and `aw meta log-review` guard.
5. `E-05`: Amend specification `45xew-rij49` (`4.1a`, `4.2`, `4.6`, `4.7`, `4.8`, `OQ-30`), add the `CHANGELOG.md` entry, repair `.aw/records/meta/62qez-yen27.jsonl` via `aw meta repair 62qez-yen27 --apply --confirm`, and run full validation (`aw check meta --agent`, `aw check --agent`, `aw sanitize --agent`, mypy, targeted pytest, and bare `python3 -m pytest`).

### Entity relationships

```mermaid
erDiagram
    METADATA_LOG ||--o{ REVIEW_EVENT : "records (op=review)"
    METADATA_LOG ||--o{ REVIEW_REBIND_EVENT : "appends (op=review_rebind)"
    REVIEW_REBIND_EVENT }o--|| REVIEW_EVENT : "rebinds target_seq"
    REVIEW_EVENT }o--|| SQLITE_REVIEWS_CACHE : "replays into (source_path='')"
    REVIEW_FILE }o--|| SQLITE_REVIEWS_CACHE : "checked by (subject_id6, review_ref)"
```

### Repair workflow

```mermaid
flowchart TD
    A["aw meta repair id6"] --> B["Replay log into effective review rows"]
    B --> C{"Orphaned logged review_ref with no matching review file?"}
    C -->|No| D["Run standard mirror, move, journal, or tail checks"]
    C -->|Yes| E["Find well-formed subject review files containing round with unclaimed slot"]
    E --> F{"Candidate count?"}
    F -->|"0 (no target)"| G["Exit 2: review-rebind-no-target (zero writes)"]
    F -->|">1 (ambiguous)"| H["Exit 2: review-rebind-ambiguous (zero writes)"]
    F -->|"1 (unambiguous)"| I{"Flags include --apply and --confirm?"}
    I -->|"Preview (no --apply)"| J["Exit 0: print planned review_rebind and --apply --confirm next action"]
    I -->|"--apply without --confirm"| K["Exit 2: review-rebind-confirm-required (zero writes)"]
    I -->|"--apply --confirm"| L["Append review_rebind event via artifact_meta.append and update SQLite cache"]
    L --> M["aw check meta reads reviews WHERE source_path='' and exits 0"]
```

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path is required for the append-only `review_rebind` event (`artifact_meta.py`, `meta_log_append_gate.py`), repair and drift checking (`meta_cli.py`), prevention guard (`reviews.py`), behavioral regression tests (`tests/test_review_rebind_repair.py`), specification and release notes sync (`45xew-rij49`, `CHANGELOG.md`), or the live append-only repair of `.aw/records/meta/62qez-yen27.jsonl`.
- Under-scope: none. `plan_readiness.py`, `review_sequence.py`, and `ipd_lint.py` already ignore non-`review` ops; all SQLite `reviews` readers (`review_rows`, `query_review_files`, `aw show`) automatically inherit the replayed `review_ref` once `artifact_meta.replay` and `LOADER_VERSION` are updated.

## Required tests / validation

- Targeted behavioral regression suite: `python3 -m pytest tests/test_review_rebind_repair.py tests/test_check_meta.py tests/test_meta_repair_cli.py tests/test_meta_log_append_gate.py tests/test_reviews_record_walkthrough_new.py tests/test_artifact_meta_registry.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_cache.py tests/test_rejected_review_recovery.py tests/test_review_orch_readiness_companion.py` (`V-01` through `V-05`).
- Static type checking: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/meta_log_append_gate.py agent_workflows/meta_cli.py agent_workflows/reviews.py` (`V-05`).
- Live repair and repository checks: `aw meta repair 62qez-yen27 --agent` (preview), `aw meta repair 62qez-yen27 --apply --confirm`, `git diff .aw/records/meta/62qez-yen27.jsonl` (verifying lines 1-20 unchanged and line 21 appended), `aw check meta --agent` (0 findings across the repository), `aw check --agent`, `aw sanitize --agent`, and bare `python3 -m pytest` (`V-05`).

## Spec / documentation sync

- Amend `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` Sections `4.1a` (K4), `4.2`, `4.6`, `4.7`, `4.8`, and `OQ-30` to register the append-only `review_rebind` event operation, confirmed `aw meta repair` review-binding reconciliation, terminal-log acceptance, and `aw meta log-review` gate binding validation (`E-05`).
- Add a `Fixed:` entry under `## 2.0.0 (pending)` in `CHANGELOG.md` (`E-05`).

## Open questions

### OQ-01: How should historical split `review_ref` drift on `62qez-yen27` be repaired without violating specification `45xew-rij49` invariants?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository specifications and code evidence. Three non-append-only alternatives violate existing contracts: (1) rewriting line 14 (or line 7) of `.aw/records/meta/62qez-yen27.jsonl` in place violates specification `45xew-rij49` Section 2 (`O5`), Section `4.2`, and Section `4.8` and is refused by `artifact_meta.check_staged_log_append` (`check.meta-log-append`); (2) relaxing `aw check meta` to silently match an unbound `ref=None` review event to a sole review file carrying an explicit `ref:` violates specification `45xew-rij49` Section `4.1a` K4 ("Missing files or unresolved bindings remain visible as defects; the loader never assigns them to another file") and leaves the SQLite `reviews` join broken; and (3) splitting Round 1 and Round 2 of `62qez-yen27` into two separate `.review.md` files exposes Round 1's `PR-001` (`HIGH / OPEN`, later fixed in Round 2) as a permanent gating block in `review_findings.subject_gating_blocks`, which evaluates `doc.current_findings()` per file. Adding an append-only `review_rebind` event with confirmed `aw meta repair` support and an `aw meta log-review` guard preserves every invariant of specification `45xew-rij49` and follows the existing precedent of `95dor-gud91` (`oq_*` events) for extending `COVERED_OPS`. Because this plan amends implemented specification `45xew-rij49`, human approval at the standard `reviewed -> approved` gate governs adoption of the schema amendment.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_review_rebind_repair.py`, `tests/test_check_meta.py`, `tests/test_meta_log_append_gate.py`, `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_replay.py`, and `tests/test_artifact_meta_cache.py` confirming that (a) `review_rebind` replays both `None -> str` and `str -> None` bindings onto the target review row without altering verdict, kind, readiness, review depth, or status; (b) invalid `target_seq`, wrong artifact type, blank/unsafe `review_ref`, and duplicate `(review_ref, round)` collisions raise `ValueError`; (c) `LOADER_VERSION` is `"log_v9"` (or higher) and rebuilds `"log_v8"` caches; (d) `meta_log_append_gate` accepts `review_rebind` on terminal logs; (e) `aw show <id6> --history` renders `review_rebind`; and (f) `aw check meta` reads effective bindings from `reviews WHERE source_path = ''`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_review_rebind_repair.py tests/test_check_meta.py tests/test_meta_log_append_gate.py tests/test_artifact_meta_registry.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_cache.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    138 passed in 5.79s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_review_rebind_repair.py` and `tests/test_meta_repair_cli.py` confirming that (a) `aw meta repair <id6>` previews the planned `review_rebind` action and writes nothing; (b) `aw meta repair <id6> --apply` without `--confirm` exits 2 with rule `review-rebind-confirm-required` and writes nothing; (c) `aw meta repair <id6> --apply --confirm` exits 0, preserves all earlier log lines byte-identically, appends one `review_rebind` event for both `None -> str` and `str -> None` directions, makes `aw check meta --agent` exit 0, and makes a second `aw meta repair <id6>` report `nothing to repair`; and (d) 0 matching review files (`review-rebind-no-target`), 2 candidate review files (`review-rebind-ambiguous`), mixed repairable + unrepairable orphans, and malformed review files with duplicate round headings fail closed with exit 2 and zero writes, while an unrelated malformed review file does not crash repair.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_review_rebind_repair.py tests/test_meta_repair_cli.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    16 passed in 2.38s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_review_rebind_repair.py`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_rejected_review_recovery.py`, and `tests/test_review_orch_readiness_companion.py` confirming that (a) `aw meta log-review` exits 2 with rule `meta-log-review.review-ref-mismatch` and writes nothing when omitting `--review-ref` against a gate review file carrying `ref:`, when passing `--review-ref <path>` against a review file with no `ref:`, or when omitting `--review-ref` while every existing gate review file carries an explicit `ref:`; (b) `aw meta log-review` succeeds when `--review-ref` matches the gate review file, when no review file exists yet, when only `refinement` review files with explicit `ref:` values exist on disk, and for `review_kind == "refinement"` calls; and (c) duplicate-round detection in `_scan_subject_log` reflects rebound bindings from `review_rebind`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_review_rebind_repair.py tests/test_reviews_record_walkthrough_new.py tests/test_rejected_review_recovery.py tests/test_review_orch_readiness_companion.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    53 passed in 4.20s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_review_rebind_repair.py` showing all new behavioral tests pass with zero failures, zero skips, and zero source-inspection assertions.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_review_rebind_repair.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 2.18s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste (a) `git diff --stat` covering `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` and `CHANGELOG.md`; (b) output of `aw meta repair 62qez-yen27 --agent` (preview) and `aw meta repair 62qez-yen27 --apply --confirm`; (c) full `git diff .aw/records/meta/62qez-yen27.jsonl` confirming lines 1 through 20 are untouched and line 21 appends the single `review_rebind` event targeting `seq 14`; (d) summary lines of `aw check meta --agent` (exit 0, 0 findings across the repository), `aw check --agent`, `aw sanitize --agent`, `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/meta_log_append_gate.py agent_workflows/meta_cli.py agent_workflows/reviews.py`, the targeted pytest run, and bare `python3 -m pytest`; and (e) `git diff --cached --name-only` recorded before `aw commit 92gum-yiz22`.
  - Observed evidence:
    (a) `git diff --stat` for spec `45xew-rij49` and `CHANGELOG.md`:
    ```text
     ...-01-45xew-rij49-artifact-metadata-store.spec.md | 33 ++++++++++++++++++----
     CHANGELOG.md                                       |  2 ++
     2 files changed, 29 insertions(+), 6 deletions(-)
    ```
    (b) `aw meta repair 62qez-yen27 --agent` (preview) and `aw meta repair 62qez-yen27 --apply --confirm`:
    ```text
    $ aw meta repair 62qez-yen27 --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"meta repair","outcome":"preview","exit":0,"verified":true,"complete":true,"applied":false,"findings":0,"changes":[{"kind":"modify","path":".aw/records/meta/62qez-yen27.jsonl"}],"next":"aw meta repair 62qez-yen27 --apply --confirm"}

    $ aw meta repair 62qez-yen27 --apply --confirm
    Applied:
      [review_rebind] .aw/records/meta/62qez-yen27.jsonl: rebind review seq 14 (round 2) from default to .aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md (.aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md)
    repaired 62qez-yen27: 1 action(s) applied

    $ aw meta repair 62qez-yen27
    nothing to repair: 62qez-yen27 mirrors and location match the log
    ```
    (c) `git diff .aw/records/meta/62qez-yen27.jsonl` (lines 1-20 untouched, line 21 appended):
    ```diff
    diff --git a/.aw/records/meta/62qez-yen27.jsonl b/.aw/records/meta/62qez-yen27.jsonl
    index 8b4abd696..27dfe6485 100644
    --- a/.aw/records/meta/62qez-yen27.jsonl
    +++ b/.aw/records/meta/62qez-yen27.jsonl
    @@ -18,3 +18,4 @@
     {"actor":{"host":"agy","model":"gemini-4-neon-high","run_id":"run-20261220T232021Z-2962121","tool":"aw agy run"},"append":18,"at":"2026-12-21T00:52:15.118549+00:00","from":"approved","message":"aw agy run self-finalize: 62qez-yen27 verified (set ctrlc-flake, attempt 1). [Scope reconciliation - in-scope-unmodified CHANGELOG.md: declared-but-unmodified (auto-acknowledged by aw agy run); in-scope-unmodified agent_workflows/runner_shared.py: declared-but-unmodified (auto-acknowledged by aw agy run); in-scope-unmodified agent_workflows/runner_shutdown.py: declared-but-unmodified (auto-acknowledged by aw agy run); in-scope-unmodified agent_workflows/runner_stop.py: declared-but-unmodified (auto-acknowledged by aw agy run); in-scope-unmodified agent_workflows/runners/agy.py: declared-but-unmodified (auto-acknowledged by aw agy run); in-scope-unmodified agent_workflows/runners/oc.py: declared-but-unmodified (auto-acknowledged by aw agy run)]","op":"transition","path":"plans/executed/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.ipd.md","seq":18,"to":"executed","v":1}
     {"actor":{"host":"agy","model":"gemini-4-neon-high","run_id":"run-20261220T232021Z-2962121","tool":"aw agy run"},"append":18,"at":"2026-12-21T00:52:15.118549+00:00","fields":["approval"],"op":"unset","seq":19,"v":1}
     {"actor":{"host":"agy","model":"gemini-4-neon-high","run_id":"run-20261220T232021Z-2962121","tool":"aw agy run"},"append":18,"at":"2026-12-21T00:52:15.118549+00:00","fields":{"out_of_scope_paths":[],"scope_result":"within","widened_paths":[]},"op":"set","seq":20,"v":1}
    +{"actor":{"tool":"aw meta repair"},"append":21,"at":"2026-12-21T15:50:01.678014+00:00","message":"rebind review seq 14 (round 2) from default to .aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md","op":"review_rebind","review_ref":".aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md","seq":21,"target_seq":14,"v":1}
    ```
    (d) Summary lines of repository checks, mypy, targeted pytest, and bare `python3 -m pytest`:
    ```text
    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4136,"counts_by_rule":{},"not_applicable":[]}

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":54,"findings_by_severity":{"error":0,"warning":0,"info":54},...}

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12476,"findings":0,"evidence":["leak-scan"],"next":null}

    $ python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/hooks/meta_log_append_gate.py agent_workflows/meta_cli.py agent_workflows/reviews.py
    Success: no issues found in 4 source files

    $ python3 -m pytest tests/test_review_rebind_repair.py tests/test_check_meta.py tests/test_meta_repair_cli.py tests/test_meta_log_append_gate.py tests/test_reviews_record_walkthrough_new.py tests/test_artifact_meta_registry.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_cache.py tests/test_rejected_review_recovery.py tests/test_review_orch_readiness_companion.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    189 passed in 8.41s

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3762 passed, 1 skipped, 7 warnings in 22.61s
    ```
    (e) `git diff --cached --name-only` before `aw commit 92gum-yiz22`: empty (0 pre-staged paths); `aw commit 92gum-yiz22 -- ...` staged and committed exclusively the 9 declared in-scope paths.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 92gum-yiz22`): `agent_workflows/artifact_meta.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/meta_cli.py`, `agent_workflows/reviews.py`, `tests/test_review_rebind_repair.py`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, `CHANGELOG.md`, `.aw/records/meta/62qez-yen27.jsonl`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking (`OQ-01` is resolved from repository rules and evidence). Because this plan amends implemented specification `45xew-rij49`, human sign-off at `reviewed -> approved` authorizes the specification and schema amendment before execution starts.
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test, lint, mypy, or `aw check meta` check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 92gum-yiz22 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-05`, record all `V-01` through `V-05` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 92gum-yiz22 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

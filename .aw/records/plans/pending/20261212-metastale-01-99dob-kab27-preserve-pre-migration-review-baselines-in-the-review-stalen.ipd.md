---
id: 99dob-kab27
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/99dob-kab27.jsonl; use `aw show 99dob-kab27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Preserve pre-migration review baselines in the review-staleness advisory

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

bugs (a false "review may be stale" advisory on plans converted by the metadata migration).

## Scope

Change how `agent_workflows/plan_readiness.py` picks and compares the review baseline for a plan that was reviewed or approved before the metadata migration. Bump the metadata cache loader version in `agent_workflows/artifact_meta.py` so cached false verdicts are discarded. Add behavioral tests in a new `tests/test_migrated_review_staleness.py`. Amend the honest-limits sentence of the review staleness paragraph in the IPD spec `37fer-pey79`, and add a `CHANGELOG.md` entry. EXCLUDES the runner no-go clearing path (`agent_workflows/plan_readiness.py::last_plan_review_baseline` with `agent_workflows/review_rereview.py::evaluate_nogo_clearing`), which has the same cause and is tracked separately by backlog `35reg-roq41` (graduated to sibling plan `70gun-juh43`, Order 02 in Set `metastale`).

## Goal

The review staleness advisory warns that a plan's review may be stale when the plan's reviewed contract changed after its review baseline. The reviewed contract is the plan's `Scope-Paths` plus its `E-*`/`V-*` action blocks. After the metadata migration (`m0001_metadata_v2`, spec `45xew-rij49`), a plan that was reviewed or approved before the migration and never edited is reported as `substantive-edit`. That is a false warning. This plan makes such a plan read as not stale after a successful migration, and keeps reporting a later committed edit as stale against the correct baseline commit. This satisfies backlog `42nik-xuq14`.

Terms used below:

- Legacy plan text: the pre-migration format, in which metadata such as `- Status:` and `- Scope-Paths:` are bullet lines in the `.ipd.md` file and history is a `## Workflow history` section.
- Metadata log: the post-migration companion file `.aw/records/meta/<id6>.jsonl`, an append-only event log that now holds `status`, `scope_paths`, and history. The `.ipd.md` keeps only an `id`/`status` front-matter mirror.
- Baseline commit: the commit whose copy of the plan is treated as "what was reviewed". Today it is the newest of the latest `plan-review:` commit and any later committed `--by-human` approval (plan `34pis-dup46`).
- Frozen-region digest: `agent_workflows/ipd_lifecycle.py::frozen_region_digest`, a sha256 over the plan's scope paths and requirement lines. A different digest means `substantive-edit`.

```mermaid
flowchart TD
    A[Walk git log newest-first back to the latest plan-review: commit] --> B{A log-touching commit whose committed log is a by-human approval?}
    B -->|Yes, newest one| C[Baseline is that commit. Reviewed state is the replayed committed log.]
    B -->|No| D{A pre-log commit whose committed plan text is a legacy by-human approval?}
    D -->|Yes, newest one| E[Baseline is that commit. Reviewed state is none. Reviewed Scope-Paths come from the legacy text.]
    D -->|No| F[Baseline is the plan-review: commit. Reviewed state is the committed log at that commit, or none if it had no log.]
    C --> G[Compare digest of reviewed text with reviewed state against digest of current text with current log state]
    E --> G
    F --> G
    G --> H{Digests or Scope-Paths differ?}
    H -->|Yes| I[Report substantive-edit with reviewed_commit set to the baseline commit]
    H -->|No| J[Not stale]
```

Node D is new (E-02). Passing the state on both sides of node G is new (E-01). Everything else exists today.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Fix the comparison and the baseline

- [ ] E-01 In `agent_workflows/plan_readiness.py::review_staleness_from_texts`, add two keyword-only parameters, `reviewed_state: Any = None` and `current_state: Any = None`. Update the `reviewed_text == current_text` early return and the `substantive_edit` guard so that passing non-`None` `reviewed_state` or `current_state` still evaluates the digest comparison even when `reviewed_text == current_text` (only short-circuiting on identical text when `not scope_paths_differ` and `reviewed_state is None and current_state is None`, or `reviewed_state is current_state`). In the `substantive_edit` check, call `agent_workflows/ipd_lifecycle.py::frozen_region_digest` as `_lifecycle.frozen_region_digest(reviewed_text, state=reviewed_state)` and `_lifecycle.frozen_region_digest(current_text, state=current_state)` in place of the two state-less calls. When both new parameters are `None`, the result must be identical to today's, so the existing callers (`agent_workflows/review_rereview.py::evaluate_nogo_clearing` and the tests in `tests/test_review_staleness_advisory.py`) are unaffected. Update the docstring to say that each side's digest is computed with that side's metadata state, because a migrated plan's `Scope-Paths` exist only in its metadata log.
  - Depends on: none
  - Expected outcome: `review_staleness_from_texts(legacy_text, migrated_text, sha, current_state=<log state of the migrated plan>)` returns `None` when the migrated plan is the unedited migration of `legacy_text`, and still returns `substantive-edit` when an `E-*` line was edited. Passing identical post-migration text with two states whose `scope_paths` differ returns `substantive-edit` even when `reviewed_scope_paths` and `current_scope_paths` are omitted. Calls that pass neither new parameter behave as before.
  - Execution state: pending

- [ ] E-02 In `agent_workflows/plan_readiness.py`, let a pre-migration approval be a baseline for a plan that now has a metadata log, and pass each side's state into the comparison:
  1. In `agent_workflows/plan_readiness.py::_parse_baseline_candidates_git_log`, collect all touched paths for each commit before classifying plans in that commit, so a commit touching both `rel` and `target.log_rel` (such as the migration commit) is never misclassified as a `.ipd.md`-only commit regardless of path sort order. For each plan whose `target.log_rel` is set, also collect the non-`plan-review:` commits newer than its latest `plan-review:` commit that modified the plan's `.ipd.md` path (`rel`) but not its `target.log_rel`. When at least one `log_rel` commit was collected for that plan, keep only `.ipd.md`-only commits strictly older than the oldest collected `log_rel` commit. When no `log_rel` commit was collected, keep none if the `plan-review:` commit itself touched `target.log_rel` (normal post-cutover case, avoiding extra blob reads), and otherwise keep the collected `.ipd.md`-only commits so an uncommitted migration (`commit=False`) still finds a committed pre-migration approval and step 3's missing-log-blob check filters out any post-log commit. Return these as a third mapping, `legacy_candidates[rel]`, in newest-first order, with the same discard rule as `approval_candidates` (dropped when the plan has no `plan-review:` commit). Update its one caller in `agent_workflows/plan_readiness.py::review_staleness_index` and its docstring.
  2. In `agent_workflows/plan_readiness.py::review_staleness_index`, add `(sha, rel)` and `(sha, target.log_rel)` for each legacy candidate to the existing single `agent_workflows/plan_readiness.py::_batch_read_git_blobs` call.
  3. In the `target.log_rel is not None` branch of `review_staleness_index`, after the existing `approval_candidates` loop finds no qualifying log approval, scan `legacy_candidates[rel]` oldest-to-newest exactly as the existing `target.log_rel is None` branch does: start `prev_newest` from `agent_workflows/plan_readiness.py::_newest_legacy_history_record` of the `plan-review:` blob, skip any candidate whose `(sha, target.log_rel)` blob is present (`is not None`, meaning the log already existed) or whose `(sha, rel)` blob is `None`, update `prev_newest = cand_newest` for each examined pre-log candidate, and accept a candidate only when `cand_newest != prev_newest` and `agent_workflows/plan_readiness.py::_qualifying_human_approval_from_legacy_blob` returns `True`. The newest accepted candidate becomes the baseline: set `reviewed_text` to its `(sha, rel)` blob, read `rev_sp` safely via `(artifact_meta.read_text(reviewed_text, record_type="ipd").fields or {}).get("scope_paths")` inside a `try...except Exception:` guard (setting `rev_sp = None` on failure so an absent `- Scope-Paths:` bullet never raises `KeyError` and blanks the whole batch), and set `cur_sp = (target.cur_log_state.fields or {}).get("scope_paths") if target.cur_log_state is not None else None`.
  4. Track a `rev_state` for the chosen baseline: the replayed `apprv_state` for a log approval, the replayed `pr_state` (or `artifact_meta.read_at` state) for a `plan-review:` baseline whose log blob exists, and `None` when the baseline blob predates the log. Pass `reviewed_state=rev_state` and `current_state=target.cur_log_state` to `agent_workflows/plan_readiness.py::review_staleness_from_texts`.
  5. Update the `review_staleness_index` docstring to state that a by-human approval committed before the plan had a metadata log is a valid baseline, and that the comparison uses each side's metadata state.
  The new code reuses `agent_workflows/plan_readiness.py::_qualifying_human_approval_from_legacy_blob` and `agent_workflows/plan_readiness.py::_newest_legacy_history_record`, which already exist in this module and read through `agent_workflows/artifact_meta.py::read_text` and `agent_workflows/artifact_meta.py::history_records`. Spec `45xew-rij49` Section 4.3 lists `read_text` as part of the single metadata interface for in-memory text, so this adds no new legacy reader outside `tools/migrations/m0001_metadata_v2.py` (Section 5.2).
  - Depends on: E-01
  - Expected outcome: after a real committed migration, a plan whose last pre-migration event was a `--by-human` approval reports no staleness, and a plan whose only baseline is a pre-migration `plan-review:` commit also reports no staleness. A later committed `E-*` edit reports `substantive-edit` with `reviewed_commit` equal to the pre-migration approval commit (or the `plan-review:` commit when there was no approval). Plans that had a metadata log at their baseline commit get the same verdicts as today. The command still runs one `git log` and one `git cat-file --batch` call per cold-cache group.
  - Execution state: pending

- [ ] E-03 In `agent_workflows/artifact_meta.py`, make cached staleness verdicts from before this fix unreachable:
  1. Bump `LOADER_VERSION` from `"log_v7"` to `"log_v8"` and add a `#: "log_v8" (99dob-kab27): ...` line to its comment block saying the bump discards `review_staleness_cache` rows computed before the migrated-baseline fix. `compute_schema_hash` folds `LOADER_VERSION` into the stored `schema_hash`, and `open_cache` deletes and rebuilds an `index.db` whose hash differs.
  2. In `_open_existing_staleness_db`, after connecting, read `SELECT value FROM meta WHERE key = 'schema_hash'` and compare it with `compute_schema_hash()`. When the row is missing, differs, or the read raises `sqlite3.Error`, close a connection this function opened and return `(None, False)`, so `read_review_staleness_cache` returns `{}` and `write_review_staleness_cache` and `clear_review_staleness_cache_rows` write nothing. Reuse of a `scan_once` connection keeps its current behavior, because `open_cache` already validated that connection's hash. Update the docstring.
  Step 2 is required, not optional. Measured on 2026-12-12: with `LOADER_VERSION` patched to a new value and the comparator patched to return `None`, `review_staleness_index` still returned the cached `substantive-edit` row, because `_open_existing_staleness_db` opens `index.db` without checking `schema_hash` and no `open_cache` call ran first. With a hash check patched in, the same call returned `{}`. A row is otherwise served until `HEAD` moves or the plan or log file changes (the row is keyed on `head_sha`, file mtimes, and file sizes; see `_encode_staleness_cache_row`).
  - Depends on: none
  - Expected outcome: a `review_staleness_cache` row in an `index.db` stamped with the `log_v7` schema hash is never returned by `review_staleness_index`, even when no other command has rebuilt the cache first; the next `open_cache` rebuilds the file.
  - Execution state: pending

### Task group 2: Tests and documentation

- [ ] E-04 Create `tests/test_migrated_review_staleness.py` with `pytestmark = pytest.mark.core`. Build each fixture with `tests/test_m0001_roundtrip.py::_init_git_repo` and `tests/test_m0001_roundtrip.py::_commit_all`, write a legacy bullet-format plan (`- Id:`, `- Status:`, `- Set:`, `- Order:`, `- Kind: child`, `- Priority: medium`, `- Work-Kind: chore`, `- Item-Dependencies: none`, `- Scope-Paths: README.md`, `- Short-Description:`, one `E-01` item, and a `## Workflow history` section; without `Priority` and `Work-Kind`, `aw ipd scope add` on the migrated plan refuses, as measured on 2026-12-12), and migrate it with the real `tools/migrations/m0001_metadata_v2.py::run(repo, apply=True, commit=True)`. Call `agent_workflows/plan_readiness.py::clear_review_staleness_cache(repo)` before each `agent_workflows/plan_readiness.py::review_staleness_index` call. Cover:
  1. approval-only: commit `plan-review: ...` with `Status: reviewed`, then commit an approval that sets `Status: approved` and adds `- 2026-11-02 approved (aw set, --by-human): ...` to the history, then migrate. Assert the plan is absent from `review_staleness_index`. Then commit an edit to the `E-01` line and assert `substantive-edit` with `reviewed_commit` equal to the approval commit SHA.
  2. reviewed-change-approved: the same, but the approval commit also changes the `E-01` line. Assert not stale after migration, then stale after a later committed `E-01` edit with `reviewed_commit` equal to the approval commit SHA.
  3. reviewed-only: commit only the `plan-review:` commit, then migrate. Assert not stale, then stale after a later committed `E-01` edit with `reviewed_commit` equal to the `plan-review:` commit SHA.
  4. later scope change: in the approval-only fixture after migration, add a path to the plan's logged `scope_paths` with `python3 -m agent_workflows ipd scope add <id6> docs/x.md --yes --dir <repo>` run as a subprocess in the fixture, and commit the result if that command did not already commit it. Assert `substantive-edit` with `reviewed_commit` equal to the approval commit SHA.
  5. stale cache row: in the approval-only fixture after migration, seed `.aw/state/index.db` with a `log_v7` `schema_hash` and a `review_staleness_cache` row marking the plan `substantive-edit` at the current `HEAD`, mtimes, and sizes (follow the seeding pattern in `tests/test_artifact_meta_cache.py::test_log_v6_cache_rebuilds_automatically_to_log_v7_with_declared_id6`). First assert `agent_workflows/artifact_meta.py::read_review_staleness_cache` returns `{}` against that `log_v7`-stamped database. Then, without clearing the cache and without any other `artifact_meta` read first, assert `review_staleness_index` reports the plan not stale.
  6. pure predicate: `review_staleness_from_texts` on the pre-migration approval blob and the migrated text returns `None` with `current_state` passed, and `substantive-edit` with neither state passed (today's behavior, kept for callers that pass no state). Also assert that identical post-migration text passed with two `State` objects whose `scope_paths` differ returns `substantive-edit` even when `reviewed_scope_paths` and `current_scope_paths` are omitted.
  Every test drives real functions against a real git repository and asserts on returned verdicts and commit SHAs. No test reads production source (`GUIDING_PRINCIPLES.md` P16).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: all six tests pass with the fix. Every test fails on the code before E-01 to E-03: tests 1, 2, 3, and 5 report `substantive-edit` straight after migration, test 4 reports the `plan-review:` commit instead of the approval commit, and test 6 fails because `current_state` does not exist yet.
  - Execution state: pending

- [ ] E-05 Sync the contract and changelog. In `.aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md`, in the "Review staleness advisory" paragraph's honest-limits text, after the sentence that defines the baseline, add: "For a plan converted by the metadata migration, a `plan-review:` commit or a `--by-human` approval in legacy `## Workflow history` committed before the plan had a metadata log remains a valid baseline, and the comparison uses each side's metadata state, so the migration alone never reports a substantive edit." Record it with `aw specs note .aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md --message "Migrated plans keep their pre-migration review baseline (plan 99dob-kab27)"`, which appends a `note` event to `.aw/records/meta/37fer-pey79.jsonl`. Add a `- Fixed:` bullet under `## 2.0.0 (pending)` in `CHANGELOG.md`, next to the other `- Fixed:` bullets, saying that plans reviewed or approved before the metadata migration are no longer reported as "review may be stale" by the migration alone, while later edits are still reported (backlog `42nik-xuq14`). Write the CHANGELOG bullet with no em or en dashes, because it is user-facing prose.
  - Depends on: E-02
  - Expected outcome: the spec states the migrated-baseline rule, its metadata log has a `note` event citing `99dob-kab27`, `aw specs check` passes, and `CHANGELOG.md` has one new `- Fixed:` bullet with no em or en dashes.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/plan_readiness.py::review_staleness_index` is the single authority for self-staleness (`[stale-review]` in `aw attention`, `check.ipd-review-may-be-stale` in `aw check`, `aw show stale-reviews`). On a cold cache it runs one `git log --format=%x01%H%x00%s --name-only` over plan and log paths, parsed by `_parse_baseline_candidates_git_log`, and one `git cat-file --batch` through `_batch_read_git_blobs`. Plan `34pis-dup46` (executed) defined the human-approval baseline and the `--by-human` qualification rules that this plan extends.
- Two qualification helpers exist: `_qualifying_human_approval_from_log_blob` (a committed log whose final `append` group is `by_human: true` with `transition` to `approved` or a `note`) and `_qualifying_human_approval_from_legacy_blob` (a legacy blob with status `approved` and a newest history record matching `_LEGACY_HUMAN_APPROVAL_HIST_RE`). Today the legacy helper is used only when the plan has no metadata log now (`target.log_rel is None`).
- `ipd_lifecycle.frozen_region_digest(text, *, state=None)` reads `Scope-Paths` from inline bullets when `state` is `None`, and from `state.fields["scope_paths"]` when a state is passed (`_frozen_scope_paths`, `_requirements_from_plan`). Other callers already pass state: `review_basis`, `runner_shared`, and the begin receipt code in `ipd_lifecycle`.
- `artifact_meta.read_at(id6, rev)` returns `kind="absent"` for a commit at which the log did not exist (measured in the fixture below), so it cannot supply reviewed `Scope-Paths` for a pre-migration baseline. `artifact_meta.read_text(text, record_type="ipd")` parses an in-memory legacy blob and returns `fields["scope_paths"] == "README.md"` for the fixture.
- `artifact_meta.compute_schema_hash` hashes `LAYOUT_VERSION`, `LOADER_VERSION`, and the registry; `open_cache` rebuilds `index.db` when the stored `schema_hash` differs. `tests/test_artifact_meta_cache.py` and `tests/test_artifact_meta_read.py` assert only `LOADER_VERSION >= log_v7` style lower bounds, so a bump to `log_v8` keeps them valid.
- `tests/test_m0001_roundtrip.py` (marked `core`) provides `_init_git_repo` and `_commit_all`, and other test modules already import helpers from sibling test modules.
- Testing convention: run `python3 -m pytest` bare for the core tier, or name test files explicitly. Never pass `-q` again or `-p no:randomly`. Tests assert behavior only (`GUIDING_PRINCIPLES.md` P16).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

Measured on 2026-12-12 in temporary git repositories built from the reproduction in research `91kig-nuy66` (fixtures built with `tests.test_m0001_roundtrip._init_git_repo` and `_commit_all`, one legacy plan `lg0001` with `- Scope-Paths: README.md` and one `E-01` item, migrated with `m0001_metadata_v2.run(repo, apply=True, commit=True)`). The research recorded the symptom but did not isolate the cause; these measurements isolate two defects.

| ID | Severity | Finding | Resolution |
| --- | --- | --- | --- |
| F-01 | High | The digest comparison drops a migrated plan's `Scope-Paths`. `review_staleness_from_texts` calls `frozen_region_digest(current_text)` with no state. A migrated `.ipd.md` has no `- Scope-Paths:` bullet (the value moved to the log), so its payload is `{'scope_paths': [], 'requirements': {'must': ['E-01 Original item']}}`. The legacy reviewed blob's payload is `{'scope_paths': ['README.md'], 'requirements': {'must': ['E-01 Original item'], 'scope': ['README.md']}}`. The digests differ (`472af72703d2` against `c5a6cf135c2f`), so the unedited plan reads as `substantive-edit`. With `state=<current log state>` the current digest is `c5a6cf135c2f`, an exact match. | E-01 and E-02 step 4 pass each side's state. |
| F-02 | High | A pre-migration `--by-human` approval is never a baseline once the plan has a log. The migrated log for the fixture has one `append` group (a `checkpoint` plus `legacy` history events) with no `by_human` event. The migration commit is the only commit that touches the log, so it is the only approval candidate, and `_qualifying_human_approval_from_log_blob` rejects it. The real approval commit touched only the `.ipd.md`, and the log branch never considers `.ipd.md`-only commits. The baseline falls back to the `plan-review:` commit. | E-02 steps 1 to 3 add pre-log `.ipd.md` commits as legacy candidates, accepted only when the log blob is missing at that commit. |
| F-03 | Medium | F-02 alone would not fix the approval case, and F-01 alone would not fix the reviewed-change-approved case. In the reviewed-change-approved fixture, a baseline at the approval commit still compares a legacy blob with migrated text and so needs F-01's fix. In the same fixture, a `plan-review:` baseline correctly differs, because the approval changed `E-01`. Measured with both fixes applied by hand: both fixtures give equal digests after migration, and both give different digests after a later `E-01` edit. | Both fixes ship together in this plan. |
| F-04 | Medium | A reviewed-only plan (a `plan-review:` commit, no approval) is also reported stale straight after migration: `review_staleness_index` returned `substantive-edit` with `reviewed_commit` equal to the `plan-review:` commit. The backlog item names only the approval cases, but the cause is F-01. | Fixed by E-01; covered by E-04 test 3. |
| F-05 | Medium | Verdicts are cached in the `review_staleness_cache` table of `.aw/state/index.db`, keyed on `head_sha` and the plan and log mtimes and sizes. A false verdict cached before the fix is served again until one of those changes. | E-03 bumps `LOADER_VERSION` and makes `_open_existing_staleness_db` ignore an `index.db` whose `schema_hash` is not current. The bump alone was measured to be insufficient. |
| F-06 | Low | The same comparison runs in the runner no-go clearing path. With an `AW-MATERIAL: no` reply on the unchanged migrated fixture, `review_rereview.evaluate_nogo_clearing` returned `action="targeted-rereview"`, `contract_changed=True`, because `last_plan_review_baseline` returns no reviewed `Scope-Paths` for a legacy baseline and the current digest has no state. The effect is one extra re-review turn; it never clears a changed plan. | Deferred to backlog `35reg-roq41`. |

`aw check` currently reports 0 `review-may-be-stale` findings in this repository and `aw show stale-reviews` prints `no stale reviews`, so the defect has no live instance here today. It affects any repository that runs the migration with reviewed or approved plans, which spec `45xew-rij49` section 5.2a makes the generic case.

## Proposed changes (ordered, validatable)

1. Give `review_staleness_from_texts` optional per-side metadata states and use them in the digest comparison (E-01).
2. Accept a pre-log legacy `--by-human` approval as the baseline for a plan that now has a log, and pass each side's state into the comparison (E-02).
3. Bump `artifact_meta.LOADER_VERSION` and check `schema_hash` in `_open_existing_staleness_db`, so cached verdicts from before the fix are never served (E-03).
4. Add migration-backed behavioral tests for the approval-only, reviewed-change-approved, and reviewed-only cases, later edits, and the stale cache row (E-04).
5. Amend the `37fer-pey79` honest-limits text and add a `CHANGELOG.md` bullet (E-05).

### Design decisions

- D1, compare with state rather than strip scope from the reviewed side. Stripping `Scope-Paths` from the legacy payload would also hide a real scope edit. Passing the current log state reproduces the exact pre-migration payload (F-01), and the separate `Scope-Paths` comparison in `review_staleness_from_texts` still reports scope changes.
- D2, find the pre-migration approval in git history rather than read it from the migration's `legacy` events. The migrated log does carry the old history line (`op: legacy`, `line: "- 2026-11-02 approved (aw set, --by-human): ..."`), but it carries no commit SHA, and the baseline must name the commit whose text was approved. The commit-level check also keeps the existing rule that only committed approvals count.
- D3, no new legacy reader. The fix calls the two existing helpers, which read through `artifact_meta.read_text`, the in-memory reader that spec `45xew-rij49` section 4.3 includes in the single metadata interface. Section 5.2 confines the bullet-format cache loader and its history to `migrations/m0001_metadata_v2.py`; it does not forbid parsing a historical blob through `read_text`, which `review_staleness_index` already does for plans without a log.
- D4, a legacy candidate counts only when the log blob is missing at that commit. This stops a post-migration `.ipd.md`-only edit from being read as an approval, since such a commit always has the log.

## Deferred / out of scope (with reason)

- The runner no-go clearing path (F-06): `agent_workflows/plan_readiness.py::last_plan_review_baseline` and `agent_workflows/review_rereview.py::evaluate_nogo_clearing` need their own reviewed and current state plumbing and their own tests. The symptom is an extra re-review turn, not a wrong clearance. Backlog `35reg-roq41` has graduated to sibling plan `70gun-juh43` (Order 02 in Set `metastale`).
  - Carrier: 35reg-roq41
- `aw show stale-reviews --diff` for a pre-migration baseline: no change needed. `agent_workflows/plan_readiness.py::review_contract_diff` already falls back to the inline `- Scope-Paths:` of the reviewed text when `reviewed_scope_paths` is `None`, so it reports correct deltas for a legacy baseline.
  - Carrier-Declined: verified as already correct; nothing to carry.

## Scope check

- Over-scope: none. Each path is either the fix (`plan_readiness.py`), the cache invalidation it needs (`artifact_meta.py`), the tests, or the contract text and changelog that describe the behavior.
- Under-scope: none known. `agent_workflows/cli.py` (`aw show stale-reviews`), `agent_workflows/check_engine.py`, and `agent_workflows/attention.py` consume `review_staleness_index` results unchanged. `agent_workflows/review_rereview.py` keeps today's behavior because it passes no state (E-01). The plan's own `.ipd.md` and `.aw/records/meta/99dob-kab27.jsonl` change through the lifecycle tools.

## Required tests / validation

- New tests: `python3 -m pytest tests/test_migrated_review_staleness.py`
- Regression suites: `python3 -m pytest tests/test_review_staleness_advisory.py tests/test_m0001_roundtrip.py tests/test_review_rereview.py tests/test_rereview_reviewed_plan.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_staleness_and_research_perf.py`
- Core tier: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/plan_readiness.py agent_workflows/artifact_meta.py`
- Live repository comparison: `aw show stale-reviews --json` before and after the change, with any difference explained.
- Records and hygiene: `aw specs check`, `aw attention --check`, `aw sanitize --agent`

## Spec / documentation sync

- `.aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md` (E-05): its honest-limits text defines the baseline but says nothing about plans converted by the migration. E-02 makes a pre-log commit a valid baseline, so the contract must say so. The note event goes to `.aw/records/meta/37fer-pey79.jsonl`, which is why that log is in `Scope-Paths`.
- `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`: no change. Decision D3 explains why sections 4.3 and 5.2 already permit the design.
- `CHANGELOG.md` (E-05): one user-visible fix.

## Open questions

None. Every design choice is settled by repository evidence: the measurements in Findings, the `read_text` interface in spec `45xew-rij49` section 4.3, and the existing approval rules from executed plan `34pis-dup46`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste the `git diff` hunk of `agent_workflows/plan_readiness.py::review_staleness_from_texts` showing the two new keyword parameters, the updated `reviewed_text == current_text` state guards, and both `frozen_region_digest` calls taking `state=`. Paste pytest output from `tests/test_migrated_review_staleness.py` naming E-04 test 6 as passed (covering both the legacy-vs-migrated pair and the equal-text-with-different-states pair), and pytest output of `tests/test_review_staleness_advisory.py tests/test_review_rereview.py tests/test_rereview_reviewed_plan.py` with its `N passed` line and 0 failures, showing callers that pass no state are unchanged.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste the `git diff` hunks of `agent_workflows/plan_readiness.py::_parse_baseline_candidates_git_log` (per-commit path collection, the third `legacy_candidates` mapping, its older-than-the-oldest-log-commit filter, and the no-`log_rel`-commit `plan-review:` check) and of `agent_workflows/plan_readiness.py::review_staleness_index` (the extra blob specs, the legacy-candidate loop in the `target.log_rel is not None` branch with the missing-log-blob check and guarded `.get("scope_paths")` read, and the `reviewed_state=`/`current_state=` arguments). Paste pytest output naming E-04 tests 1, 2, 3, and 4 as passed. Each test is observed through `agent_workflows/plan_readiness.py::review_staleness_index` in a repository migrated by `tools/migrations/m0001_metadata_v2.py::run(repo, apply=True, commit=True)`. Also paste a short run printing, for the approval-only fixture, the verdict after migration (`None`) and after the later `E-01` edit (`reasons=('substantive-edit',)` and a `reviewed_commit` equal to the printed approval commit SHA).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste the `git diff` of `agent_workflows/artifact_meta.py` showing `LOADER_VERSION = "log_v8"`, its comment line, and the `schema_hash` check in `agent_workflows/artifact_meta.py::_open_existing_staleness_db`. Paste pytest output naming E-04 test 5 (confirming `read_review_staleness_cache` returns `{}` on the `log_v7`-stamped DB and the seeded stale row is not served by `review_staleness_index`) as passed, and pytest output of `tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_body_cache.py tests/test_staleness_and_research_perf.py` with 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste the full output of `python3 -m pytest tests/test_migrated_review_staleness.py -o addopts="" -v` listing all six tests as passed. Paste output showing all six tests FAIL when run against the pre-change code, for example by running the new test file in a temporary `git worktree add` of the base commit with only the test file copied in (`git stash` is not allowed here), then removing the temporary worktree with `git worktree remove --force`. Paste the output of the regression suites command in "Required tests / validation" and of the bare core tier `python3 -m pytest`, each with its `N passed` line and 0 failures. Paste `python3 -m mypy agent_workflows/plan_readiness.py agent_workflows/artifact_meta.py` showing `Success`. Paste `aw show stale-reviews --json` output from this repository before and after the change and state whether the rows differ; any difference must be explained.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste the `git diff` of the `37fer-pey79` spec paragraph and of the new `CHANGELOG.md` bullet. Paste a command result showing the new CHANGELOG lines contain no em dash (U+2014) or en dash (U+2013). Paste `aw specs check` with exit 0, and the tail of `aw show 37fer-pey79 --history` showing the `note` event citing `99dob-kab27`. Paste `aw attention --check` and `aw sanitize --agent` with exit 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 99dob-kab27 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: none.
- Prerequisites: `agent_workflows/plan_readiness.py::review_staleness_index`, `agent_workflows/plan_readiness.py::_parse_baseline_candidates_git_log`, `agent_workflows/plan_readiness.py::_qualifying_human_approval_from_legacy_blob`, `agent_workflows/artifact_meta.py::read_text`, `agent_workflows/artifact_meta.py::LOADER_VERSION`, and `tools/migrations/m0001_metadata_v2.py::run` exist at authoring time. If any is missing at execution time, record the item as `blocked` with the missing symbol named, because the design depends on them.
- Scope fence: the declared `scope_paths` (see `aw show 99dob-kab27`) are `agent_workflows/plan_readiness.py`, `agent_workflows/artifact_meta.py`, `tests/test_migrated_review_staleness.py`, the `37fer-pey79` spec file, `.aw/records/meta/37fer-pey79.jsonl`, and `CHANGELOG.md`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: paste the actual command output for every `V-*` item; never claim tests or checks passed without running them after the final edit.
- Commit and push: commit only your own modified paths through `aw commit 99dob-kab27 -- <paths>`, never `git add -A`, and never push without explicit human instruction.
- Lifecycle transition: finalize once every `E-*` item is `performed` and every `V-*` item has pasted passing evidence. Under a runner (`AW_EXECUTION_ROLE=worker`) the runner owns `aw ipd finalize`; in a standalone session run `aw ipd finalize 99dob-kab27 --actor <agent/model> --message "<summary>" --apply`. Never hand-run `git mv` to `executed/`.

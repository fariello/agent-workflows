---
id: 39jug-vuj20
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/39jug-vuj20.jsonl; use `aw show 39jug-vuj20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Skip README.md in artifact_meta.check_freshness records_root walk

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Align the `records_root` walk in `agent_workflows/artifact_meta.py::check_freshness` with the `extra_root_dirs` walk and `agent_workflows/layout.py::RECORD_SCAN_SKIP_NAMES` so `README.md` files under `.aw/records/` are skipped instead of being indexed as id-less artifacts with derived `id6` values and `status=None`.

## Scope

Update `agent_workflows/artifact_meta.py::check_freshness` so its `records_root` `os.scandir` filter skips `_layout.RECORD_SCAN_SKIP_NAMES` (`README.md`, `INDEX.md`, `STATUS.md`, using the already-imported `layout as _layout`) alongside dotfiles and `INDEX.*`; verify `agent_workflows/artifact_meta.py::_load_sources`'s existing `if role == "removed" or not abs_p.exists():` branch evicts pre-existing cached `README.md` rows in `files` and `artifacts` cleanly even while the file remains on disk; add behavioral tests in `tests/test_artifact_meta_cache.py` and `tests/test_m0001_any_repo.py`; and record one `CHANGELOG.md` entry. EXCLUDES: modifying `artifact_core.iter_scan_files` citation scans (which intentionally scan `README.md`), modifying `m0001` migration conversion or layout movement rules, and changing non-`README.md` exclusions such as `notes/scratch.md` in the `idless_prose` fixture or research companion files.

## Goal

Prevent `artifact_meta.check_freshness` from indexing `README.md` files inside `records_root` (including `.aw/records/plans/README.md` migrated from `.agents/plans/README.md` by `m0001`) as id-less artifacts with derived `id6` values and `status=None`, and evict any previously cached `README.md` rows from `.aw/state/index.db`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update check_freshness skip filter, cache eviction tests, and gates

- [x] E-01 Before editing any tracked file, save `aw check --agent > .aw/state/39jug-vuj20/check-before.jsonl` (`mkdir -p .aw/state/39jug-vuj20`). In `agent_workflows/artifact_meta.py`, reuse the existing `from agent_workflows import layout as _layout` import (do NOT add a duplicate import), update the `records_root` `os.scandir` file filter in `agent_workflows/artifact_meta.py::check_freshness` from `or fname == "STATUS.md"` to `or fname in _layout.RECORD_SCAN_SKIP_NAMES` (while keeping `fname.startswith(".")` and `fname.startswith("INDEX.")`), and verify that `agent_workflows/artifact_meta.py::_load_sources` retains its existing `if role == "removed" or not abs_p.exists():` cleanup branch so newly skipped files that still exist on disk are deleted from the SQLite `files` table as well as `artifacts`.
  - Depends on: none
  - Expected outcome: `artifact_meta.check_freshness` skips `README.md` in `records_root` alongside `INDEX.*`, `STATUS.md`, and dotfiles, and `artifact_meta._load_sources`'s `role == "removed"` branch deletes any pre-existing `files` and `artifacts` rows for an on-disk `README.md`.
  - Execution state: performed

- [x] E-02 Add behavioral tests in `tests/test_artifact_meta_cache.py` driving `artifact_meta.query` and `artifact_meta.check_freshness` directly (without source-code inspection) to verify: (a) `README.md` files inside non-excluded directories of `records_root` (at `records_root / "README.md"` and under a record subdirectory such as `records_root / "plans" / "README.md"`, distinct from the existing excluded-dir `comms/README.md` test) are omitted from both `artifacts` and `files` while real records in those directories still index; and (b) pre-existing cached `files` and `artifacts` rows for an on-disk `plans/README.md` are deleted on the next freshness check with zero stale rows left on subsequent queries.
  - Depends on: E-01
  - Expected outcome: Both new tests and all existing tests in `tests/test_artifact_meta_cache.py` pass when run through `pytest`.
  - Execution state: performed

- [x] E-03 Update `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` so post-migration `artifact_meta.query(project_context=ctx)` assertions verify that zero rows in `q.rows` have `Path(r.path).name == "README.md"` across all five corpus shapes, and for `legacy_agents_layout` specifically (where `.agents/plans/README.md` moves to `.aw/records/plans/README.md`) verify `[r for r in q.rows if r.id_derived] == []` and `len(q.rows) == EXPECTED_RECORD_COUNTS["legacy_agents_layout"]`.
  - Depends on: E-01
  - Expected outcome: `tests/test_m0001_any_repo.py` passes all five corpus shapes and directly fails if migrated `plans/README.md` is indexed as an id-less artifact.
  - Execution state: performed

- [x] E-04 Add one `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` in `CHANGELOG.md` (using no em or en dashes): `artifact_meta.check_freshness` now skips `README.md` (via `layout.RECORD_SCAN_SKIP_NAMES`) in the `records_root` walk so repository and migrated `README.md` files are not indexed as id-less artifacts. Run `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_shapes.py tests/test_m0001_any_repo.py`, `aw suite`, `make typecheck`, `aw check --agent` (diffed by `(location, rule)` against `.aw/state/39jug-vuj20/check-before.jsonl` with zero added error or warning pairs), `aw ipd lint` on this plan, and `aw sanitize --agent`; commit only the modified `Scope-Paths` via `aw commit 39jug-vuj20 -- <paths>`. Never push.
  - Depends on: E-02, E-03
  - Expected outcome: All targeted and full-core tests, `make typecheck`, `aw check --agent`, `aw ipd lint`, and `aw sanitize --agent` pass with zero regressions, and one path-scoped commit is recorded.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/layout.py::RECORD_SCAN_SKIP_NAMES` defines the canonical skip tuple `("README.md", "INDEX.md", "STATUS.md")` for record walkers (`selectors._SKIP_NAMES` aliases this constant, and `specs.py`, `releases.py`, `ipd_lint.py`, `check_engine.py`, and `artifact_refs.py` consume it). `agent_workflows/artifact_meta.py` already imports `from agent_workflows import layout as _layout` at top level.
- `agent_workflows/artifact_meta.py::check_freshness` walks `records_root` via an iterative `os.scandir` `dir_stack` first and then `extra_root_dirs` via `os.walk`. The `extra_root_dirs` walk checks `fname in _sel._SKIP_NAMES` (`layout.RECORD_SCAN_SKIP_NAMES`), whereas the `records_root` `os.scandir` walk checks only `fname.startswith(".")`, `fname.startswith("INDEX.")`, and `fname == "STATUS.md"`.
- In the `records_root` walk, `meta/<id6>.jsonl` logs must continue to be visited (`_detect_file_role` returns `"log"` when `is_meta=is_meta_dir`), so filtering by `fname in _layout.RECORD_SCAN_SKIP_NAMES` rather than `not fname.endswith(".md")` keeps event-log indexing intact while skipping `README.md`, `INDEX.md`, and `STATUS.md`.
- `agent_workflows/artifact_meta.py::check_freshness` detects paths present in `known_files` (from SQLite `files`) that are absent from `current_files_set` and queues `{"path": old_path, "role": "removed", "id6": None}` for `artifact_meta._load_sources`. `agent_workflows/artifact_meta.py::_load_sources` already handles `if role == "removed" or not abs_p.exists():`, removing both the `artifacts` projection (when `owns_projection` is `True`) and the `files` row even when the skipped file still exists on disk.
- `tests/migration_corpus.py::legacy_agents_layout` creates `.agents/plans/INDEX.md` and `.agents/plans/README.md`. Before `m0001` migration, `.agents/plans/README.md` is visited in `extra_root_dirs` and skipped; after `m0001` migration moves it to `.aw/records/plans/README.md`, `records_root` visits it.
- `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` previously filtered `log_rows = [r for r in q.rows if not r.id_derived]`, which masked the extra `id_derived=True` row for `plans/README.md` on `legacy_agents_layout`. (Note: `idless_prose` intentionally keeps `.aw/records/notes/scratch.md`, which remains `id_derived=True`.)
- `AGENTS.md` forbids code-pinning tests (`inspect`, `ast`, regex, or source substring assertions) and forbids em or en dashes in user-facing prose (`CHANGELOG.md`).

## Findings

| Id | Finding | Evidence |
| --- | --- | --- |
| F-01 | `check_freshness` `records_root` `os.scandir` walk skips dotfiles, `INDEX.*`, and `STATUS.md`, but does not skip `README.md`. | `agent_workflows/artifact_meta.py::check_freshness` checks `fname.startswith(".") or fname.startswith("INDEX.") or fname == "STATUS.md"` in `records_root`, whereas `extra_root_dirs` checks `fname in _sel._SKIP_NAMES` (`layout.RECORD_SCAN_SKIP_NAMES`, which includes `"README.md"`). |
| F-02 | Unskipped `README.md` files inside `records_root` are indexed as id-less `ipd` or record artifacts with derived `id6` values and `status=None`. | `agent_workflows/artifact_meta.py::_detect_file_role` returns `("artifact", None, None)` for any `.md` file that reaches it, causing `_load_sources` to call `load_legacy_artifact` and derive an `id6`. |
| F-03 | `layout as _layout` and `_load_sources`'s `role == "removed"` eviction branch are already present at HEAD and must be reused without duplicate edits. | `agent_workflows/artifact_meta.py` already imports `from agent_workflows import layout as _layout` and already executes `if role == "removed" or not abs_p.exists():` in `agent_workflows/artifact_meta.py::_load_sources` (covered for excluded directories by `tests/test_artifact_meta_cache.py::test_check_freshness_purges_existing_excluded_dir_rows_from_files_table`). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    W["check_freshness walks records_root (os.scandir)"] --> F{"Dotfile, INDEX.*, or in _layout.RECORD_SCAN_SKIP_NAMES?"}
    F -->|Yes: includes README.md| S["Skip file; omit from current_files_set"]
    F -->|No| R["_detect_file_role and _load_sources"]
    S --> D{"old_path in known_files?"}
    D -->|Yes| E["Queue role='removed' to _load_sources"]
    E --> C{"Existing branch: role == 'removed' or not abs_p.exists()"}
    C -->|Yes| X["_delete_artifact_projection + DELETE FROM files"]
    D -->|No| N["Done; README.md not indexed"]
```

1. **Skip `README.md` via `_layout.RECORD_SCAN_SKIP_NAMES` (`E-01`)**: Using the existing `_layout` import in `agent_workflows/artifact_meta.py`, change `or fname == "STATUS.md"` to `or fname in _layout.RECORD_SCAN_SKIP_NAMES` in `check_freshness`'s `records_root` `os.scandir` walk, relying on `_load_sources`'s existing `if role == "removed" or not abs_p.exists():` branch to evict pre-existing `files` and `artifacts` rows.
2. **Verify cache skip and upgrade eviction (`E-02`)**: Add behavioral unit tests in `tests/test_artifact_meta_cache.py` covering `README.md` exclusion at `records_root` and in non-excluded record directories (`plans/README.md`) and clean cache eviction when a pre-fix `index.db` already contains `plans/README.md`.
3. **Verify migrated `legacy_agents_layout` parity (`E-03`)**: Strengthen `tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration` to assert zero `README.md` rows across all five corpus shapes and zero `id_derived` rows on migrated `legacy_agents_layout`.
4. **Update `CHANGELOG.md` and run gates (`E-04`)**: Add one user-facing `- Fixed:` line in `CHANGELOG.md` (no em or en dashes), run targeted pytest suites, `aw suite`, `make typecheck`, `aw check --agent`, `aw ipd lint`, and `aw sanitize --agent`, and commit via `aw commit 39jug-vuj20`.

## Deferred / out of scope (with reason)

- Citation scanning in `agent_workflows/artifact_core.py::iter_scan_files`: deliberately scans `README.md` for outbound record citations per `agent_workflows/layout.py` (`RECORD_SCAN_SKIP_NAMES` comment) and `agent_workflows/artifact_refs.py`.
  - Carrier-Declined: Intentionally out of scope; `iter_scan_files` must keep scanning `README.md` for outbound citations rather than skipping it.
- Non-`README.md` unclassifiable notes (such as `.aw/records/notes/scratch.md` in `tests/migration_corpus.py::idless_prose`) and research companion files in `records_root`: outside the `README.md` defect scope requested by backlog `87kod-yiz37`.
  - Carrier-Declined: Intentionally out of scope; unclassifiable notes are deliberately kept as id-derived records per `tests/migration_corpus.py::idless_prose` and backlog `87kod-yiz37` is scoped to `README.md` only.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_cache.py`, `tests/test_m0001_any_repo.py`, and `CHANGELOG.md` are modified.
- Under-scope: none. Pairing the `check_freshness` skip filter with `_load_sources`'s existing `role == "removed"` cleanup branch ensures both clean caches and pre-existing live `.aw/state/index.db` caches converge with zero stale `files` rows.

## Required tests / validation

- Targeted suite: `python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_shapes.py tests/test_m0001_any_repo.py`
- Full core suite: `aw suite`
- Static type check: `make typecheck`
- Repo integrity check: `aw check --agent` compared by `(location, rule)` against `.aw/state/39jug-vuj20/check-before.jsonl`
- Plan lint and leak check: `aw ipd lint` on this plan and `aw sanitize --agent`

## Spec / documentation sync

- Aligns `agent_workflows/artifact_meta.py::check_freshness` with spec `45xew-rij49` 4.4 / D-3 (`agent_workflows/layout.py::RECORD_SCAN_SKIP_NAMES`). User-facing note: one `- Fixed:` bullet in `CHANGELOG.md` (`E-04`).

## Open questions

None. Backlog item `87kod-yiz37` specifies the exact behavior change (`README.md` skipped in `records_root` walk of `check_freshness`) and `agent_workflows/layout.py::RECORD_SCAN_SKIP_NAMES` already defines the canonical filename set.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `fname == "STATUS.md"` replaced by `fname in _layout.RECORD_SCAN_SKIP_NAMES` in `check_freshness`'s `records_root` `os.scandir` walk, plus confirmation (line excerpt) that `from agent_workflows import layout as _layout` and `_load_sources`'s `if role == "removed" or not abs_p.exists():` branch remain intact.
  - Observed evidence:
    Note (decision `D-01`): commit `5079765c0` (plan `37fac-dib97` E-04, metadata-v2 cutover) retired `INDEX.*` and `STATUS.md` from `layout.RECORD_SCAN_SKIP_NAMES` (now `("README.md",)`) and removed them from both `check_freshness` walks, leaving `if fname.startswith("."):` in `records_root`. Updating that guard to `or fname in _layout.RECORD_SCAN_SKIP_NAMES` aligns `records_root` with `extra_root_dirs` without re-adding retired `INDEX.*`/`STATUS.md` entries.
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index 4e6a6047a..df5ee127b 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -4700,7 +4700,7 @@ def check_freshness(
                         ):
                             subdirs.append((entry.path, f"{rel_prefix}{fname}"))
                         continue
    -                if fname.startswith("."):
    +                if fname.startswith(".") or fname in _layout.RECORD_SCAN_SKIP_NAMES:
                         continue
                     rel_f = f"{rel_prefix}{fname}"
                     current_files_set.add(rel_f)
    ```
    Confirmed intact via `sed -n '45,48p;4069,4084p' agent_workflows/artifact_meta.py`:
    ```python
    from agent_workflows import ipd_schema as _ipd_schema
    from agent_workflows import layout as _layout
    from agent_workflows import leak_sanitizer as _leak
    from agent_workflows import lifecycle_dirs as _life_dirs

                if role == "removed" or not abs_p.exists():
                    prior_role = role
                    if role == "removed":
                        pr = conn.execute(
                            "SELECT file_role FROM files WHERE path = ?", (path_str,)
                        ).fetchone()
                        prior_role = pr[0] if pr else role
                    conn.execute("DELETE FROM files WHERE path = ?", (path_str,))
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_meta_cache.py` output showing the new `README.md` exclusion test node id(s) (root and `plans/README.md`) and pre-existing `plans/README.md` cache eviction test node id(s) PASSED with zero failures, plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_meta_cache.py` exiting 1 (no code-pinning imports).
  - Observed evidence:
    `python3 -m pytest -vv tests/test_artifact_meta_cache.py` (`-vv` overrides `-q` in `pyproject.toml` so xdist prints per-node PASS lines):
    ```text
    [gw1] [ 37%] PASSED tests/test_artifact_meta_cache.py::test_check_freshness_evicts_preexisting_readme_rows_while_file_stays_on_disk
    [gw1] [ 56%] PASSED tests/test_artifact_meta_cache.py::test_check_freshness_skips_readme_in_records_root_and_record_subdirs
    [gw4] [ 87%] PASSED tests/test_artifact_meta_cache.py::test_check_freshness_purges_existing_excluded_dir_rows_from_files_table
    ============================== 16 passed in 2.74s ==============================
    ```
    `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_meta_cache.py; echo "rg_exit=$?"`:
    ```text
    rg_exit=1
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_m0001_any_repo.py` output showing all five `test_ac42_corpus_shapes_end_to_end_migration` cases PASSED (including `legacy_agents_layout`) and the `git diff tests/test_m0001_any_repo.py` hunk asserting zero `README.md` rows and zero `id_derived` rows on `legacy_agents_layout`.
  - Observed evidence:
    `python3 -m pytest -vv tests/test_m0001_any_repo.py`:
    ```text
    [gw1] [ 20%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[no_sidecar]
    [gw2] [ 40%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[idless_prose]
    [gw4] [ 60%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[companion_backend]
    [gw3] [ 80%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[mixed_layout]
    [gw5] [100%] PASSED tests/test_m0001_any_repo.py::test_ac42_corpus_shapes_end_to_end_migration[legacy_agents_layout]
    ============================== 5 passed in 3.23s ===============================
    ```
    `git diff tests/test_m0001_any_repo.py`:
    ```diff
    diff --git a/tests/test_m0001_any_repo.py b/tests/test_m0001_any_repo.py
    index c8cf38a81..003be8267 100644
    --- a/tests/test_m0001_any_repo.py
    +++ b/tests/test_m0001_any_repo.py
    @@ -577,6 +577,12 @@ def test_ac42_corpus_shapes_end_to_end_migration(
         ctx = artifact_meta.legacy_context(repo)
         q = artifact_meta.query(project_context=ctx)
         assert not q.incomplete
    +    readme_rows = [r for r in q.rows if r.path and Path(r.path).name == "README.md"]
    +    assert readme_rows == [], f"Unexpected README.md rows in {shape}: {readme_rows}"
    +    if shape == "legacy_agents_layout":
    +        assert (records_root / "plans" / "README.md").is_file()
    +        assert [r for r in q.rows if r.id_derived] == []
    +        assert len(q.rows) == EXPECTED_RECORD_COUNTS["legacy_agents_layout"]
         log_rows = [r for r in q.rows if not r.id_derived]
         assert len(log_rows) == EXPECTED_RECORD_COUNTS[shape]
         log_by_id = {r.id6: r for r in log_rows}
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `CHANGELOG.md` diff hunk (confirming no em or en dashes), `aw suite` core tier summary, `make typecheck` output (0 new errors), the `(location, rule)` diff of `aw check --agent` against `.aw/state/39jug-vuj20/check-before.jsonl` (zero added errors or warnings), `aw ipd lint` output on this plan, `aw sanitize --agent` output (`outcome: "clean"`), and `aw commit 39jug-vuj20` output.
  - Observed evidence:
    `git diff CHANGELOG.md` (dash check confirmed zero U+2014 or U+2013 characters):
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 99b2f19be..c403158d6 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `artifact_meta.check_freshness` now skips `README.md` (via `layout.RECORD_SCAN_SKIP_NAMES`) in the `records_root` walk so repository and migrated `README.md` files are not indexed as id-less artifacts.
     - Changed: completed the attended metadata-v2 hard cutover (spec `45xew-rij49`, migration `m0001`, commit `5079765c0`).
    ```
    Targeted suite (`python3 -m pytest tests/test_artifact_meta_cache.py tests/test_artifact_meta_shapes.py tests/test_m0001_any_repo.py`):
    `24 passed in 3.16s`
    Core suite (`aw suite`):
    `3076 passed, 1 skipped, 11 warnings in 78.83s (0:01:18)` (exit 0)
    Static type check (`make typecheck`):
    ```text
    python3 -m mypy agent_workflows
    agent_workflows/cli.py:1142: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 234 source files
    ```
    `(location, rule)` diff of `aw check --agent` vs `.aw/state/39jug-vuj20/check-before.jsonl`:
    ```text
    before: {'error': 67, 'warning': 2, 'info': 95} after: {'error': 67, 'warning': 2, 'info': 95}
    added: []
    removed: []
    ```
    Plan lint (`aw ipd lint .aw/records/plans/pending/20261119-skipreadme-01-39jug-vuj20-skip-readme-md-in-artifact-meta-check-freshness-records-root.ipd.md`):
    ```text
    - >  ◕  approved     plan        20261119-87kod-yiz37-01-39jug-vuj20  [medium]  [blocking]  advisory
    ```
    (exit 0; only 2 non-blocking `IPD-C802` advisories on boilerplate line 115)
    Local leak scan (`aw sanitize --agent`):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11191,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    Path-scoped work commit (`aw commit 39jug-vuj20`):
    ```text
    aw commit: committed 4 path(s): 0efbb984514f205e66c876dbfb6b1e696a07cb99
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Preconditions: execute only after human approval (`Status: approved`) and with all blocking open questions resolved (zero open questions remain).

Scope fence: `Scope-Paths` declares the expected file set (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_cache.py`, `tests/test_m0001_any_repo.py`, `CHANGELOG.md`); do not expand scope casually. If execution genuinely requires editing a file outside `Scope-Paths`, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`). Only stop for genuinely unsafe conditions (for example an unresolvable conflict with a co-worker's concurrent edits).

Honesty rule: paste the ACTUAL output of each command; never claim test or check results you did not run after your final edit.

Commits and lifecycle: commit only the paths you changed for this plan using `aw commit 39jug-vuj20 -- <paths>`; never `git add -A`, bare `git add`, `git commit -a`, or `--no-verify`, and never push without explicit human direction. Never hand-roll a `git mv` of this plan into `.aw/records/plans/executed/`. Lifecycle transition is mandatory on completion with conditional ownership: when running inside a managed runner lane (`AW_EXECUTION_ROLE=worker`), leave `aw ipd finalize` and automatic `- From-Backlog` closure of `87kod-yiz37` to the runner after verification and integration; when executing standalone outside a managed lane, after `V-01` through `V-04` reach `pass`, finalize with `aw ipd finalize 39jug-vuj20 --actor <agent/model> --message "<summary>" --apply` and close backlog item `87kod-yiz37` via `aw backlog set done 87kod-yiz37 --carrier-evidence ...` once verified.

---
id: 20hes-yep53
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/20hes-yep53.jsonl; use `aw show 20hes-yep53`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Resolve companion records paths in check.scope-path-target-stale without absolute paths

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

In companion records mode (`public-target-private-companion`), `agent_workflows/check_engine.py::stale_record_scope_paths` tests `repo_root / entry` instead of the logical records root and falsely flags valid `.aw/records/...` `Scope-Paths` entries as moved. Downstream, `agent_workflows/check_engine.py::check_scope_path_target_stale` recommends replacing them with an absolute machine-local path into the companion repository.

## Scope

Update `agent_workflows/check_engine.py::stale_record_scope_paths` to resolve `.aw/records/...` entries against `agent_workflows/project_context.py::project_records_dir` and render every resolved hit (including the hits compared by the declared-move check) in logical `.aw/records/<rel>` form rather than an absolute filesystem path. Add behavioral tests in `tests/test_scope_path_stale_companion.py` and one `CHANGELOG.md` bullet.

## Goal

Make `check.scope-path-target-stale` companion-aware so valid `.aw/records/...` `Scope-Paths` entries in companion-mode repositories pass cleanly and genuinely moved companion records report portable `.aw/records/<rel>` paths rather than machine-local absolute paths.

```mermaid
flowchart TD
    A["Scope-Paths entry '.aw/records/<subpath>'"] --> B["Resolve records_dir = project_records_dir(repo_root)"]
    B --> C{"Does repo_root / entry or records_dir / subpath exist?"}
    C -->|Yes| D["Valid: not stale"]
    C -->|No| E["Locate the record elsewhere under the records root"]
    E --> N{"Any hit (selectors.resolve by id6, else basename search)?"}
    N -->|No| H["vanished (resolved: none)"]
    N -->|Yes| R["Render each hit with _logical_scope_rel"]
    R --> F{"Hit under records_dir?"}
    F -->|Yes| G["'.aw/records/' + hit.relative_to(records_dir)"]
    F -->|"No, under repo_root"| G2["hit.relative_to(repo_root)"]
    F -->|"No, elsewhere"| G3["_core.repo_relative_posix(hit, repo_root): records segment or bare name, never absolute"]
    G --> P{"Rendered hit is also a declared Scope-Paths entry?"}
    G2 --> P
    G3 --> P
    P -->|Yes| S["Declared move pair: not stale"]
    P -->|No| K["moved / moved-terminal with the rendered path"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Companion-aware existence and portable relative formatting

- [x] E-01 Update `agent_workflows/check_engine.py::stale_record_scope_paths` so a `Scope-Paths` entry starting with `.aw/records/` also counts as existing when its target exists under the logical records root:
  1. Before the `for entry in paths:` loop, compute `records_dir = project_records_dir(repo_root)` once (import `project_records_dir` from `agent_workflows.project_context` at the top of the function, and remove the import and the second `project_records_dir(repo_root)` call inside the basename-fallback branch so that branch reuses this `records_dir`).
  2. After the existing `if target.exists(): continue`, add `if (records_dir / entry[len(".aw/records/"):]).exists(): continue`. The `startswith` guard above makes the slice safe.
  3. Leave the `_status_set.detect_artifact_type(target, repo_root)` call unchanged. It detects the type from the `.ipd.md` facet or from the `.aw/records/<type>/` segment of `target`, so it already returns `plans` for a companion-mode entry (measured at HEAD).
  - Depends on: none
  - Expected outcome: A pending plan in a companion-mode repo whose `Scope-Paths` lists `.aw/records/plans/pending/<file>.ipd.md` is not flagged by `stale_record_scope_paths` when `<companion>/records/plans/pending/<file>.ipd.md` exists. At HEAD the same input is classified `moved` with an absolute resolved path.
  - Execution state: performed

- [x] E-02 Render every hit in `agent_workflows/check_engine.py::stale_record_scope_paths` through one new module-level helper, so that neither the declared-move check nor the reported path depends on the record living inside `repo_root`:
  1. Add `_logical_scope_rel(hit: Path, repo_root: Path, records_dir: Path) -> str` directly above `stale_record_scope_paths`. Resolve `hit`, `records_dir`, and `repo_root` once each (catching `OSError` and keeping the unresolved path). Return, in this order: `".aw/records/" + hit.relative_to(records_dir).as_posix()` when the hit is under `records_dir`; else `hit.relative_to(repo_root).as_posix()` when it is under `repo_root`; else `_core.repo_relative_posix(hit, repo_root)`, which returns the text from a `.aw/records/` or `.agents/` segment or the bare file name and never an absolute path (`agent_workflows/artifact_core.py::repo_relative_posix`, policy steps 3 and 4). `records_dir` is checked first so that a records root placed inside the checkout still renders in the `.aw/records/` form that `Scope-Paths` uses.
  2. Replace all three `relative_to(repo_root.resolve())` blocks in the function with this helper: the `hit_rels` set used by the `57had-quk33` declared-move check, the single-hit `rel`, and the multi-hit `resolved_paths` loop. Remove the `hit.as_posix()` and `h.as_posix()` fallbacks, which are the source of the absolute path.
  3. Make no change to `check_scope_path_target_stale`. It formats `detail`, `recovery`, and (through `enrich_drift`) the agent record's `next` field from `stale.resolved`, so a relative `resolved` makes all three relative. The runner's dispatch refusal message (`agent_workflows/runner_shared.py`, the `stale_record_scope_paths(repo, plan_text)` call) reads the same field and is fixed by the same change.
  - Depends on: E-01
  - Expected outcome: In companion mode, a record that moved from `pending/` to `executed/` is reported `moved-terminal` with resolved path `.aw/records/plans/executed/<file>.ipd.md`, and no absolute path appears in `detail`, `recovery`, or `aw check --agent` output. A declared move pair (`.aw/records/plans/pending/<file>` and `.aw/records/plans/executed/<file>` both listed) is not reported; at HEAD it is reported twice as `moved-terminal`, because `hit_rels` silently drops every hit outside `repo_root`.
  - Execution state: performed

### Task group 2: Behavioral tests

- [x] E-03 Add `tests/test_scope_path_stale_companion.py`, a `unittest.TestCase` module whose `setUp` calls `tests/support.py::declare_execution_role(self)` (matching `tests/test_scope_path_target_stale.py` so worker-lane role markers do not leak into the test). Provision each case with `_provision_lightweight_companion_repo(Path(tmp))` from `tests/test_companion_doctor_and_carriers.py` (which returns `(target, companion, env)` and creates `companion/records/plans/pending` and `executed`). Inside `with _patched_env(env):` (which clears the project-context caches), create companion plans with `RecordBuilder(target).plan(..., scope_paths=...)` from `tests/record_builder.py` (without `text_only=True`, so `artifact_meta.legacy_context(target)` writes both the companion plan file and its `<companion>/records/meta/<id6>.jsonl` metadata log), then call the predicates inside `_patched_env(env)`. Cases:
  (a) a pending companion plan whose `Scope-Paths` cites itself and a second existing companion plan as `.aw/records/plans/pending/<file>`: `stale_record_scope_paths(target, text)` returns `[]` and `check_scope_path_target_stale(target)` returns no finding;
  (b) the second plan moved with `Path.rename` from `pending/` to `executed/`: exactly one `StaleScopePath` with classification `moved-terminal` and `resolved == (".aw/records/plans/executed/<file>",)`; the matching finding's `detail` and `recovery` contain that string, and neither contains `str(companion)`, `str(target)`, or the temporary directory path;
  (c) a declared move pair (both the `pending/` and `executed/` spellings of the moved plan listed): `stale_record_scope_paths` returns `[]`;
  (d) end to end, after (b): `_run_aw_inproc(["check", "--dir", str(target), "--agent"], env=env)` returns rc 1, its output names `check.scope-path-target-stale`, and the output does not contain the temporary directory path (at HEAD the `next` field contains it);
  (e) `check_engine._logical_scope_rel(outside, target, records_dir)` for a path outside both roots returns a value that is not absolute (`not Path(v).is_absolute()`). Reach the helper by attribute access inside the test, not by a module-level `from ... import`, so that against unmodified `check_engine.py` only case (e) errors and cases (a) to (d) still run and fail on their assertions.
  Repository-backed behavior is covered by the existing `tests/test_scope_path_target_stale.py` (25 tests at review, including the `57had-quk33` move-pair cases) and `tests/test_scope_paths_status_agnostic.py`, which must still pass unchanged.
  - Depends on: E-01, E-02
  - Expected outcome: Cases (a) to (d) fail against unmodified `agent_workflows/check_engine.py` and pass after E-01 and E-02. The existing stale-scope tests pass unchanged. Measured at review: provisioning takes about 0.03s and one in-process `aw check` about 0.2s, so the module stays well inside the core tier and needs no `tests/slow_allowlist.txt` entry.
  - Execution state: performed

### Task group 3: User-facing note

- [x] E-04 Add one bullet to `CHANGELOG.md` under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (`## 2.0.0 (pending)`), in the existing `- Fixed:` style and with no em or en dashes: `- Fixed: in a repository whose records live in a companion repository, \`aw check\` no longer reports valid \`.aw/records/\` Scope-Paths entries as moved, and it never suggests an absolute path on this machine as the replacement.`
  - Depends on: E-02
  - Expected outcome: One new bullet exists, and `git diff -- CHANGELOG.md` shows no other change.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/check_engine.py::stale_record_scope_paths` currently checks `target = repo_root / entry; if target.exists(): continue`, then searches `project_records_dir(repo_root)`, then runs `hit.resolve().relative_to(repo_root.resolve())` and falls back to `hit.as_posix()` on `ValueError` (producing an absolute machine-local path whenever `records_dir` is outside `repo_root`, such as in companion or home backend mode).
- `check_scope_path_target_stale` interpolates `stale.resolved` directly into both `detail` and `recovery` (`target exists at {resolved_str}; ... or correct its Scope-Paths to {resolved_str}`).
- Leak-containment rule (`AGENTS.md` / `aw sanitize`; `docs/cli-output-contract.md`, "Path Sanitization and Leak Posture"): machine-local absolute paths must never be written into tracked plans, recommended as `Scope-Paths` values, or printed on any output surface. `agent_workflows/artifact_core.py::repo_relative_posix` is the shared leak-free renderer.
- `check.scope-path-target-stale` runs only in the full sweep (`aw check` or `aw check all`), not under `aw check plans` (measured: `aw check plans --agent` on the reproduction reports no such finding).
- `agent_workflows/runner_shared.py::_logical_record_file_rel` already renders a companion hit as `.aw/records/<rel>`; E-02 adds a small local helper instead of importing `runner_shared` into `check_engine`.

## Findings

| ID | Severity | Area | Finding |
|---|---|---|---|
| DF-03 | High | `agent_workflows/check_engine.py::stale_record_scope_paths`, `check_scope_path_target_stale` | Observed on `polyopen` (`p1f0or`): `aw check` flagged valid companion plan `.aw/records/plans/pending/20261121-perf-opt-00-p1f0or-...ipd.md` as `moved` and told the user to put the absolute path to `polyopen.aw/records/plans/pending/...` into `Scope-Paths:`. |
| DF-03a | High | same | Reproduced at Round 1 (HEAD `341d7137a`) and re-confirmed at Round 2 (HEAD `49076ed9b`, post-metadata-v2) with `_provision_lightweight_companion_repo` and `RecordBuilder(target).plan(...)`: an existing companion plan is classified `moved` with an absolute `resolved`; a moved one is `moved-terminal` with an absolute `resolved`; a declared move pair is reported twice as `moved-terminal`; and `aw check --dir <target> --agent` prints the temporary directory path in its `next` field. |

## Proposed changes (ordered, validatable)

1. `agent_workflows/check_engine.py::stale_record_scope_paths` (`E-01`): resolve `records_dir = project_records_dir(repo_root)` once and treat `.aw/records/<subpath>` as existing when `records_dir / subpath` exists.
2. `agent_workflows/check_engine.py::_logical_scope_rel` (`E-02`): render every hit as `.aw/records/<rel>`, else repo-relative, else through `_core.repo_relative_posix`, and use it for the declared-move check and both reported-path sites.
3. `tests/test_scope_path_stale_companion.py` (`E-03`): companion-mode predicate, check, declared-pair, end-to-end `aw check`, and helper tests.
4. `CHANGELOG.md` (`E-04`): one `- Fixed:` bullet.

## Deferred / out of scope (with reason)

None.

## Scope check

- Over-scope: none. Only `stale_record_scope_paths` and one new helper in `agent_workflows/check_engine.py`, one new test module, and one CHANGELOG bullet.
- Under-scope: corrected at review. The original plan fixed existence and formatting but left the `57had-quk33` declared-move check comparing repo-relative paths only, so a declared move pair stayed reported in companion mode. The `home` records backend is covered by the same code, because `project_records_dir(repo_root)` returns its stored records root too; it has no dedicated test here.

## Required tests / validation

- Run `python3 -m pytest -o addopts="" -v tests/test_scope_path_stale_companion.py tests/test_scope_path_target_stale.py tests/test_scope_paths_status_agnostic.py tests/test_companion_doctor_and_carriers.py`.
- Run `make typecheck` and `aw sanitize --agent`.

## Spec / documentation sync

No spec edit. Spec `76hik-sih74` (section 5, "Only literal `.aw/records/` scope paths are checked") defines the three classifications and the declared-move rule in logical `.aw/records/` terms and does not say where the records root lives; this plan makes the predicate honor that wording in companion mode. `docs/cli-output-contract.md` already forbids absolute paths on output surfaces. User documentation: one CHANGELOG bullet (E-04).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `stale_record_scope_paths` hunk of `git diff -- agent_workflows/check_engine.py` showing the single `records_dir` computation and the `records_dir / entry[len(".aw/records/"):]` existence check, plus the `PASSED` line for case (a) from the V-03 run.
  - Observed evidence:
    ```diff
    @@ -11256,6 +11283,7 @@ def stale_record_scope_paths(
         from agent_workflows import ipd_lint as _lint
         from agent_workflows import selectors as _selectors
         from agent_workflows import status_set as _status_set
    +    from agent_workflows.project_context import project_records_dir

         repo_root = Path(repo_root)
    @@ -11281,6 +11309,7 @@ def stale_record_scope_paths(
         # entry is the other half of a declared pair and is skipped. A missing entry with no declared
         # counterpart is still reported exactly as before.
         declared_rel = {Path(p).as_posix() for p in paths}
    +    records_dir = project_records_dir(repo_root)

         stale: List[StaleScopePath] = []
         for entry in paths:
    @@ -11291,6 +11320,8 @@ def stale_record_scope_paths(
             target = repo_root / entry
             if target.exists():
                 continue
    +        if (records_dir / entry[len(".aw/records/"):]).exists():
    +            continue

             entry_name = Path(entry).name
             m = _naming.parse_clustered(entry_name)
    @@ -11306,9 +11337,6 @@ def stale_record_scope_paths(
                     hits = list(resolution.paths)

             if not hits and entry_name.endswith(_RECORDS_ARTIFACT_FACETS):
    -            from agent_workflows.project_context import project_records_dir
    -
    -            records_dir = project_records_dir(repo_root)
                 if records_dir.exists():
    ```
    ```text
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_a_existing_companion_scope_paths_are_not_stale PASSED [  4%]
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste the `_logical_scope_rel` hunk and the three replaced call sites from `git diff -- agent_workflows/check_engine.py`, the output of `git diff -- agent_workflows/check_engine.py | grep -n "as_posix()"` showing no added `hit.as_posix()` or `h.as_posix()` fallback, and the `PASSED` lines for cases (b), (c), (d), and (e) from the V-03 run.
  - Observed evidence:
    ```diff
    @@ -11246,6 +11246,33 @@ class StaleScopePath(NamedTuple):
         resolved: Tuple[str, ...] = ()


    +def _logical_scope_rel(hit: Path, repo_root: Path, records_dir: Path) -> str:
    +    """Render a resolved scope-path hit as logical `.aw/records/<rel>`, repo-relative, or leak-free."""
    +    try:
    +        hit_res = hit.resolve()
    +    except OSError:
    +        hit_res = hit
    +    try:
    +        records_res = records_dir.resolve()
    +    except OSError:
    +        records_res = records_dir
    +    try:
    +        repo_res = repo_root.resolve()
    +    except OSError:
    +        repo_res = repo_root
    +
    +    try:
    +        rec_rel = hit_res.relative_to(records_res).as_posix()
    +        return f".aw/records/{rec_rel}"
    +    except ValueError:
    +        pass
    +    try:
    +        return hit_res.relative_to(repo_res).as_posix()
    +    except ValueError:
    +        pass
    +    return _core.repo_relative_posix(hit_res, repo_res)
    +
    +
    @@ -11320,12 +11348,7 @@ def stale_record_scope_paths(
                         ]
                     )

    -        hit_rels = set()
    -        for h in hits:
    -            try:
    -                hit_rels.add(h.resolve().relative_to(repo_root.resolve()).as_posix())
    -            except (ValueError, OSError):
    -                pass
    +        hit_rels = {_logical_scope_rel(h, repo_root, records_dir) for h in hits}
             if hit_rels & declared_rel:
                 continue  # 57had-quk33: the other half of a declared move pair.

    @@ -11336,19 +11359,12 @@ def stale_record_scope_paths(
                 classification = (
                     SCOPE_STALE_MOVED_TERMINAL if is_retired(hit) else SCOPE_STALE_MOVED
                 )
    -            try:
    -                rel = hit.resolve().relative_to(repo_root.resolve()).as_posix()
    -            except (ValueError, OSError):
    -                rel = hit.as_posix()
    +            rel = _logical_scope_rel(hit, repo_root, records_dir)
                 stale.append(StaleScopePath(entry, classification, (rel,)))
             else:
    -            resolved_paths: List[str] = []
    -            for h in hits:
    -                try:
    -                    rel = h.resolve().relative_to(repo_root.resolve()).as_posix()
    -                except (ValueError, OSError):
    -                    rel = h.as_posix()
    -                resolved_paths.append(rel)
    +            resolved_paths = [
    +                _logical_scope_rel(h, repo_root, records_dir) for h in hits
    +            ]
                 stale.append(
                     StaleScopePath(entry, SCOPE_STALE_MOVED, tuple(resolved_paths))
                 )
    ```
    Output of `git diff -- agent_workflows/check_engine.py | grep -n "as_posix()"`:
    ```text
    25:+        rec_rel = hit_res.relative_to(records_res).as_posix()
    30:+        return hit_res.relative_to(repo_res).as_posix()
    50:     declared_rel = {Path(p).as_posix() for p in paths}
    81:-                hit_rels.add(h.resolve().relative_to(repo_root.resolve()).as_posix())
    93:-                rel = hit.resolve().relative_to(repo_root.resolve()).as_posix()
    95:-                rel = hit.as_posix()
    102:-                    rel = h.resolve().relative_to(repo_root.resolve()).as_posix()
    104:-                    rel = h.as_posix()
    ```
    PASSED lines for cases (b), (c), (d), and (e):
    ```text
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_e_logical_scope_rel_outside_both_roots_never_absolute PASSED [  2%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_d_end_to_end_aw_check_agent_reports_portable_path PASSED [  6%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_b_moved_companion_plan_reports_logical_relative_path PASSED [  9%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_c_declared_move_pair_in_companion_is_not_stale PASSED [ 11%]
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the full output of `python3 -m pytest -o addopts="" -v tests/test_scope_path_stale_companion.py tests/test_scope_path_target_stale.py tests/test_scope_paths_status_agnostic.py tests/test_companion_doctor_and_carriers.py` showing every test `PASSED` and the `N passed` line; the output of `make typecheck` ending `Success: no issues found`; and the `aw sanitize --agent` result record with `"outcome":"clean"`. Also paste the result of running the new module's cases (a) to (d) against unmodified `agent_workflows/check_engine.py` (either run `python3 -m pytest -o addopts="" -v tests/test_scope_path_stale_companion.py` before editing `agent_workflows/check_engine.py`, or if `check_engine.py` is already edited, extract a read-only `git archive <base-sha>` snapshot into a temporary directory, copy only `tests/test_scope_path_stale_companion.py` into it, and run pytest there; do not use `git worktree add`, which writes to the shared `.git/worktrees` directory and fails in hardened lane sandboxes) showing cases (a) to (d) FAILED on assertions, which proves they detect the defect.
  - Observed evidence:
    Pre-fix run (`python3 -m pytest -o addopts="" -v --tb=short tests/test_scope_path_stale_companion.py` against unmodified `agent_workflows/check_engine.py`):
    ```text
    collected 5 items

    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_a_existing_companion_scope_paths_are_not_stale FAILED [ 20%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_b_moved_companion_plan_reports_logical_relative_path FAILED [ 40%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_e_logical_scope_rel_outside_both_roots_never_absolute FAILED [ 60%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_d_end_to_end_aw_check_agent_reports_portable_path FAILED [ 80%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_c_declared_move_pair_in_companion_is_not_stale FAILED [100%]

    _ ScopePathStaleCompanionTests.test_a_existing_companion_scope_paths_are_not_stale _
    tests/test_scope_path_stale_companion.py:77: in test_a_existing_companion_scope_paths_are_not_stale
        self.assertEqual(
    E   AssertionError: Lists differ: [StaleScopePath(path='.aw/records/plans/pe[391 chars]',))] != []
    E   First extra element 0:
    E   StaleScopePath(path='.aw/records/plans/pending/20261121-comp-02-sub001-subject.ipd.md', classification='moved', resolved=('/tmp/tmp24c9gv85/companion_repo/records/plans/pending/20261121-comp-02-sub001-subject.ipd.md',))

    _ ScopePathStaleCompanionTests.test_b_moved_companion_plan_reports_logical_relative_path _
    tests/test_scope_path_stale_companion.py:96: in test_b_moved_companion_plan_reports_logical_relative_path
        self.assertEqual(len(stale), 1)
    E   AssertionError: 2 != 1

    _ ScopePathStaleCompanionTests.test_e_logical_scope_rel_outside_both_roots_never_absolute _
    tests/test_scope_path_stale_companion.py:214: in test_e_logical_scope_rel_outside_both_roots_never_absolute
        rendered = check_engine._logical_scope_rel(outside, target, records_dir)
    E   AttributeError: module 'agent_workflows.check_engine' has no attribute '_logical_scope_rel'

    _ ScopePathStaleCompanionTests.test_d_end_to_end_aw_check_agent_reports_portable_path _
    tests/test_scope_path_stale_companion.py:185: in test_d_end_to_end_aw_check_agent_reports_portable_path
        self.assertNotIn(str(tmp_path), out)
    E   AssertionError: '/tmp/tmpczs2t3qa' unexpectedly found in '{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,...,"next":"target exists at /tmp/tmpczs2t3qa/companion_repo/records/plans/pending/20261121-comp-02-sub001-subject.ipd.md; ..."}'

    _ ScopePathStaleCompanionTests.test_c_declared_move_pair_in_companion_is_not_stale _
    tests/test_scope_path_stale_companion.py:160: in test_c_declared_move_pair_in_companion_is_not_stale
        self.assertEqual(
    E   AssertionError: Lists differ: [StaleScopePath(path='.aw/records/plans/pe[408 chars]',))] != []
    E   First list contains 2 additional elements.
    E   First extra element 0:
    E   StaleScopePath(path='.aw/records/plans/pending/20261121-comp-01-oth001-other.ipd.md', classification='moved-terminal', resolved=('/tmp/tmp4sn2ht26/companion_repo/records/plans/executed/20261121-comp-01-oth001-other.ipd.md',))

    ============================== 5 failed in 1.57s ===============================
    ```
    Post-fix targeted pytest run (`python3 -m pytest -o addopts="" -v tests/test_scope_path_stale_companion.py tests/test_scope_path_target_stale.py tests/test_scope_paths_status_agnostic.py tests/test_companion_doctor_and_carriers.py`):
    ```text
    collected 44 items

    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_e_logical_scope_rel_outside_both_roots_never_absolute PASSED [  2%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_a_existing_companion_scope_paths_are_not_stale PASSED [  4%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_d_end_to_end_aw_check_agent_reports_portable_path PASSED [  6%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_b_moved_companion_plan_reports_logical_relative_path PASSED [  9%]
    tests/test_scope_path_stale_companion.py::ScopePathStaleCompanionTests::test_c_declared_move_pair_in_companion_is_not_stale PASSED [ 11%]
    tests/test_scope_path_target_stale.py::DeclaredMovePairTests::test_dispatch_runs_a_plan_declaring_a_move_pair PASSED [ 13%]
    tests/test_scope_path_target_stale.py::DeclaredMovePairTests::test_rename_destination_with_source_declared_is_not_stale PASSED [ 15%]
    tests/test_scope_path_target_stale.py::DeclaredMovePairTests::test_stale_old_path_with_new_path_declared_is_not_stale PASSED [ 18%]
    tests/test_scope_path_target_stale.py::DeclaredMovePairTests::test_missing_destination_alone_is_still_stale PASSED [ 20%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_13_dispatch_new_code_file_not_refused PASSED [ 22%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_07_predicate_grandfathered_scope_paths PASSED [ 25%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_19_check_severity_vanished_error_and_exit_code_one PASSED [ 27%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_20_check_severity_mixed_tree_retains_exit_code_one PASSED [ 29%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_09_check_scope_path_target_stale PASSED [ 31%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_15_predicate_non_artifact_basename_vanished_empty_resolved PASSED [ 34%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_08_predicate_legacy_spec_basename_fallback PASSED [ 36%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_05_predicate_non_records_path_ignored PASSED [ 38%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_06_predicate_glob_and_existing_dir_ignored PASSED [ 40%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_16_dispatch_no_orphan_prompt_on_refusal PASSED [ 43%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_11_dispatch_agy_host_refusal_moved_terminal PASSED [ 45%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_02_predicate_moved_terminal_backlog PASSED [ 47%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_12_dispatch_two_item_queue_run_queue PASSED [ 50%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_14_dispatch_moved_negative_reaches_launcher_and_check_reports PASSED [ 52%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_04_predicate_vanished_records_path PASSED [ 54%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_18_check_severity_moved_terminal_error_and_exit_code_one PASSED [ 56%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_01_predicate_moved_terminal_plan PASSED [ 59%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_17_check_severity_plain_moved_info_and_exit_code_zero PASSED [ 61%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_03_predicate_moved_non_retired_spec PASSED [ 63%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_21_check_all_three_classifications_reported_count_and_detail PASSED [ 65%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_10_dispatch_oc_host_refusal_moved_terminal PASSED [ 68%]
    tests/test_scope_paths_status_agnostic.py::ScopePathsStatusAgnosticTests::test_04_stale_record_scope_paths_blind_spot_on_unmatched_glob PASSED [ 70%]
    tests/test_scope_paths_status_agnostic.py::ScopePathsStatusAgnosticTests::test_05_widening_asymmetry_from_frozen_receipt PASSED [ 72%]
    tests/test_scope_paths_status_agnostic.py::ScopePathsStatusAgnosticTests::test_06_predicate_moved_terminal_backlog_vs_glob PASSED [ 75%]
    tests/test_scope_paths_status_agnostic.py::ScopePathsStatusAgnosticTests::test_03_stale_record_scope_paths_reports_moved_literal_and_clean_glob PASSED [ 77%]
    tests/test_scope_paths_status_agnostic.py::ScopePathsStatusAgnosticTests::test_02_scope_match_exact_basename_across_statuses PASSED [ 79%]
    tests/test_scope_paths_status_agnostic.py::ScopePathsStatusAgnosticTests::test_01_glob_form_is_legal_entry PASSED [ 81%]
    tests/test_companion_doctor_and_carriers.py::TestCompanionCarriersAndEvidence::test_carriers_evidence_finished_remedy_and_stray_dir_from_primary_and_worktree PASSED [ 84%]
    tests/test_companion_doctor_and_carriers.py::TestCompanionDoctorDiagnostics::test_stray_target_records_warning_for_dir_file_and_symlinks PASSED [ 86%]
    tests/test_companion_doctor_and_carriers.py::TestCompanionDoctorDiagnostics::test_fresh_companion_install_has_zero_dangling_doc_refs_and_no_abs_leak PASSED [ 88%]
    tests/test_companion_doctor_and_carriers.py::TestLinkedWorktreeCompanionContext::test_absent_project_json_in_worktree_inherits_primary_config PASSED [ 90%]
    tests/test_companion_doctor_and_carriers.py::TestLinkedWorktreeCompanionContext::test_cache_invalidation_on_attachment_and_companion_git_changes PASSED [ 93%]
    tests/test_companion_doctor_and_carriers.py::TestLinkedWorktreeCompanionContext::test_non_worktree_and_submodule_isolation PASSED [ 95%]
    tests/test_companion_doctor_and_carriers.py::TestLinkedWorktreeCompanionContext::test_committed_project_json_with_gitignored_local_and_attachment PASSED [ 97%]
    tests/test_companion_doctor_and_carriers.py::TestLinkedWorktreeCompanionContext::test_attachment_only_default_fallback_user_repos_and_security PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 44 passed in 18.20s ==============================
    ```
    Output of `make typecheck`:
    ```text
    python3 -m mypy agent_workflows
    agent_workflows/cli.py:1146: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 236 source files
    ```
    Output of `aw sanitize --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11296,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git diff -- CHANGELOG.md` showing exactly one added `- Fixed:` line under `## 2.0.0 (pending)`, with no em or en dash in it.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 73f620245..4f7e2f936 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: in a repository whose records live in a companion repository, `aw check` no longer reports valid `.aw/records/` Scope-Paths entries as moved, and it never suggests an absolute path on this machine as the replacement.
     - Fixed: `aw install --no-interactive` (with or without `--dry-run`) no longer waits at the `Keep current policy and proceed?` prompt when run in a terminal.
     - Fixed: `aw oc run` and `aw agy run` now refuse a status selector (`reviews`, `review`, `to-review`, `all`) combined with another selector, and print the command to use instead, such as `aw oc review <set>`. Before, the run failed with a misleading "not found" or "ambiguous" message, or silently queued a plan whose filename contained the word.
     - Fixed: `aw checkup` (`checkup.read_ci_status`) now checks for a bare `.yml` or `.yaml` workflow file under `.github/workflows/` before invoking `gh`, returning CI `UNKNOWN` with an actionable reason naming the missing file instead of a raw GitHub API HTTP 404 when the file is absent.
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. Four E-items and four work Scope-Paths, all serving one user-visible fix.

Execution contract:
- Approval and open questions: this plan must reach `approved` with all blocking open questions resolved before execution.
- Scope fence: `scope_paths` (inspected via `aw show 20hes-yep53`) declares `agent_workflows/check_engine.py`, `tests/test_scope_path_stale_companion.py`, `CHANGELOG.md`, and this plan file. Any out-of-scope edit must be justified with `--scope-reason` and any unmodified declared path acknowledged with `--scope-ack` at finalize; stop only for genuinely unsafe conditions (such as an unresolvable concurrent-edit conflict or missing prerequisite symbols), not for a scope-boundary question.
- Honesty and evidence: paste actual command output into each `V-*` Observed evidence block; never claim a test or check passed without running it.
- Commits and push: execute inside an isolated worktree, commit only paths you modified via `aw commit 20hes-yep53 -- <paths>`, and never push without an explicit human request.
- Lifecycle transition: when run by a runner (`aw oc run` or `aw agy run`), leave finalization to the runner; when executed standalone outside a runner, run `aw ipd finalize 20hes-yep53` after all `E-*` items are `performed` and all `V-*` items are `pass`. Never hand-roll `git mv` to `.aw/records/plans/executed/`.

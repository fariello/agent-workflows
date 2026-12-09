---
id: 35gor-cik42
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/35gor-cik42.jsonl; use `aw show 35gor-cik42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Include companion-staged lane children in orchestrator Set membership

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

In a repository that stores records in a separate companion repository (`preset: public-target-private-companion`, `records_backend: companion`), `agent_workflows/runner_shared.py::read_set_membership` and `agent_workflows/orchestrator_readiness.py::resolve_all_set_memberships` must include Set plans present in an active companion-staged lane worktree (`.aw/records/plans/`). After this plan, `agent_workflows/orchestrator_readiness.py::review_readiness` recognizes a child Implementation Plan Document (IPD) authored only inside a review lane as authored (emitting no `CODE_CHILD_UNAUTHORED` finding for it) and checks that child's status and author lint on the lane copy. Staged lane copies shadow stale companion copies of the same artifact without overwriting `<lane>/.aw/state/index.db`, while non-staged worktrees and shared checkouts remain unchanged.

Terms used in this plan:

- **Companion records root**: the directory outside the target repository that stores `.aw/records` content, such as `<companion>/records/`. The target repository ignores its own `.aw/records/`.
- **Lane worktree** (`lane` or `tree`): the isolated git worktree where the runner executes a review or authoring turn.
- **Staged-baseline marker**: `<lane>/.aw/state/companion-staged-baseline.json`, written when the runner stages a companion artifact into the lane (`lane_containment.stage_companion_lane_artifact`). Record readers treat a directory as an active companion-staged lane only when `lane_containment.companion_staged_records_root` returns `<lane>/.aw/records`, which requires this marker, a real (non-symlink) `<lane>/.aw/records` directory, and an external records backend (`companion` or `home`) whose canonical records root differs from `<lane>/.aw/records`.
- **Companion copy**: the original record file and metadata log stored under the companion records root.
- **Lane-only child**: a child IPD written only inside `<lane>/.aw/records/plans/` (with its metadata log at `<lane>/.aw/records/meta/<id>.jsonl`) that has not yet been integrated back into the companion records root.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Overlay companion-staged lane plans in Set membership readers

- [x] E-01 First record the base commit with `git rev-parse HEAD`; E-05 needs it for the fail-without-fix check. Then update `agent_workflows/runner_shared.py` so staged lane reads stay isolated from `<lane>/.aw/state/index.db` and `read_set_membership(repo, setid)` overlays active companion-staged lane plans on top of companion records:
  1. In `_read_state_for_path`, whenever `ctx` is switched to `_StagedRunnerPathCtx` (staged lane path under `staged_root`), wrap the `_meta.read` and `_meta.query` cache lookup in `with _meta.force_in_memory_cache():` so staged lane reads through `_read_state_for_path` never overwrite `<lane>/.aw/state/index.db` regardless of caller.
  2. Extract a private helper `_set_member_from_state(path: Path, st: Any) -> SetMember | None` in `agent_workflows/runner_shared.py` using the existing `id6`/`loose_id`, `order` (checking `fields.get("order")` and falling back to `getattr(st, "order_nn", None)`), `plan_role`, and status normalization logic from `read_set_membership`, so companion and staged entries share one construction path.
  3. Keep the empty-`token` early return, the `selectors.resolve(repo, "plans", token, allow=frozenset({_selectors.MATCH_SETID}))` call, and the `resolution.rejected_kind` refusal path unchanged.
  4. When `not resolution.rejected_kind`, call `staged_root = lane_containment.companion_staged_records_root(repo)`. When `staged_root is None`, keep the existing path unchanged with no extra directory walk.
  5. When `staged_root is not None`:
     - Resolve `staged_root_res = staged_root.resolve()`, `records_root_res = project_context.project_records_dir(repo).resolve()`, and `baseline = lane_containment.read_companion_staged_baseline(repo)`.
     - Walk `staged_plans = staged_root / "plans"` (if `staged_plans.is_dir()`) over `sorted(staged_plans.rglob("*.md"))`, skipping filenames in `_selectors._SKIP_NAMES` and files whose path relative to `staged_plans` includes any directory in `layout.RECORD_SCAN_EXCLUDED_DIRS`.
     - For each staged plan file `sp`: compute `rel_rec = sp.resolve().relative_to(staged_root_res).as_posix()` (skipping on `OSError` or `ValueError`) and add `rel_rec` to `staged_rels`. Read `st, _raw = _read_state_for_path(repo, sp, record_type="ipd")` inside `with _meta.force_in_memory_cache():` so staged reads never overwrite `<lane>/.aw/state/index.db`. Build `member = _set_member_from_state(sp, st)` and skip if `member is None`.
     - Add `member.id6.lower()` to `staged_ids` before filtering by Set so a staged plan regrouped out of `token` in the lane still suppresses its stale companion copy. If `member.id6.lower() == token.lower()`, return an empty `SetMembership` carrying the `rejected_kind == "id6"` `resolution_note` (matching the existing `id6`-vs-`setid` collision guard).
     - Extract the staged plan's Set token via `_selectors._state_set_for_resolve(st)`, falling back to `plans_index.set_terse_id(str((getattr(st, "fields", None) or {}).get("set") or ""))`. If the Set token equals `token`, append `member` to `staged_members`.
     - While iterating `sorted(resolution.paths)`, compute `rel_rec = path.resolve().relative_to(records_root_res).as_posix()` inside `try`/`except (OSError, ValueError): rel_rec = None` (handling legacy paths outside `records_root_res`). Skip any companion path whose `rel_rec` is in `staged_rels`, or whose `rel_rec` is in `baseline` while `(staged_root / rel_rec)` does not exist (moved or deleted in the lane). After building `member = _set_member_from_state(path, st)`, also skip if `member.id6.lower() in staged_ids`.
     - Combine the kept companion members and `staged_members`, sort by `member.path`, select the first `member.is_orchestrator` as `orchestrator` and place the remaining members in `children`, and sort `children` by `(m.order is None, m.order or 0, m.id6)`.
  - Depends on: none
  - Expected outcome: In an active companion-staged lane, `runner_shared._read_state_for_path` and `runner_shared.read_set_membership(lane, setid)` never overwrite `<lane>/.aw/state/index.db`; `read_set_membership` returns lane-only children with their lane paths, retains non-shadowed companion children with their companion paths, lets staged lane copies shadow companion copies (including moved, retired, or regrouped plans), preserves the `id6`-vs-`setid` collision guard, and leaves non-staged worktrees and shared checkouts unchanged.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/orchestrator_readiness.py` so `_read_plan_state` isolates staged lane reads from `<lane>/.aw/state/index.db` and `resolve_all_set_memberships(repo)` applies the matching companion-staged lane overlay so batch callers (`orchestrator_readiness.run_coverage`, batch `ipd_lint.py`, and `check_engine.py`) agree with `runner_shared.read_set_membership`:
  1. In `_read_plan_state`, whenever `ctx` is switched to `_StagedOrchReadinessCtx` (staged lane path under `staged_root`), wrap the `_am.resolve`, `_am.read`, and `_am.query` block in `with _am.force_in_memory_cache():` so `review_readiness` (which calls `_read_plan_state` inside `with _sel.scan_once():` before calling `read_set_membership`) never opens an on-disk connection to `<lane>/.aw/state/index.db` or caches one in `_SCAN_ONCE_CONNS`.
  2. In `resolve_all_set_memberships`, after building the base `resolved_entries` list from `_am.query(type="ipd", project_context=ctx, include_fields=True)`, call `staged_root = lane_containment.companion_staged_records_root(root)`. When `staged_root is None`, run the existing sort and grouping logic unchanged.
  3. When `staged_root is not None`:
     - Resolve `staged_root_res = staged_root.resolve()`, `records_root_res = records_root.resolve()`, and `baseline = lane_containment.read_companion_staged_baseline(root)`.
     - Walk `staged_plans = staged_root / "plans"` (if `staged_plans.is_dir()`) over `sorted(staged_plans.rglob("*.md"))` inside a single `with _am.scan_once(), _am.force_in_memory_cache():` block, skipping filenames in `_selectors._SKIP_NAMES` and files whose path relative to `staged_plans` includes any directory in `layout.RECORD_SCAN_EXCLUDED_DIRS`.
     - For each staged plan file `sp`: compute `rel_rec = sp.resolve().relative_to(staged_root_res).as_posix()` inside `try`/`except (OSError, ValueError): continue` (skipping broken symlinks or symlink escapes outside `staged_root_res`) and add `rel_rec` to `staged_rels`. Read `st = _read_plan_state(root, sp)` inside `try`/`except OSError: continue`. Skip derived or empty `id6`, record `id6.lower()` in `staged_ids`, and append `(sp, st)` to `staged_entries`.
     - Filter base `resolved_entries` by computing `rel_rec = base_path.resolve().relative_to(records_root_res).as_posix()` inside `try`/`except (OSError, ValueError): rel_rec = None`, and dropping any `(base_path, base_st)` whose `rel_rec` is in `staged_rels`, whose `rel_rec` is in `baseline` while `(staged_root / rel_rec)` does not exist, or whose `(base_st.id6 or "").strip().lower()` is in `staged_ids`.
     - Concatenate the filtered base entries and `staged_entries`, sort by path, and run the existing Set grouping and `SetMembership` construction unchanged.
  - Depends on: E-01
  - Expected outcome: In an active companion-staged lane, `orchestrator_readiness._read_plan_state`, `orchestrator_readiness.review_readiness`, and `orchestrator_readiness.resolve_all_set_memberships(lane)` never overwrite `<lane>/.aw/state/index.db`; `resolve_all_set_memberships(lane)` returns the same merged `SetMembership` as `runner_shared.read_set_membership(lane, setid)`, skips broken or escaping symlinks safely, and behaves identically to before when `staged_root is None`.
  - Execution state: performed

### Task group 2: Regression tests, changelog, and validation

- [x] E-03 Create `tests/test_orch_readiness_companion_membership.py` with `pytestmark = pytest.mark.core`. Import `_provision_companion_repos`, `_patched_env`, and `_add_lane_worktree` from `tests.test_companion_runner_integration`, and `_write_orchestrator_plan`, `_write_child_plan`, and `_fake_probe_pass` from `tests.test_production_correction_turn`. Write six behavioral tests (asserting only on return values and file contents, never on source text, ASTs, or `inspect`):
  1. **Case (a) lane-only child recognized by `read_set_membership` and `review_readiness`**: Seed `orc001` (Set `cmpset`, `## Child IPDs` declaring row `01` `chc001` and row `02` `chl002`) and `chc001` in `<companion>/records/`. Stage `orc001` into `<lane>` via `lane_containment.resolve_companion_lane_path(lane, companion_plan, repo=target)` and write `chl002` only into `<lane>/.aw/records/plans/pending/` with `<lane>/.aw/records/meta/chl002.jsonl`. Write a passing coverage record on `lane_copy`. Assert that `runner_shared.read_set_membership(lane, "cmpset")` returns `chc001` (companion path), `chl002` (lane path), and staged `orc001` (lane path). Assert that `orchestrator_readiness.review_readiness(lane, lane_copy, ask=False)` returns `ready is True` and `findings == ()` (with no `CODE_CHILD_UNAUTHORED` finding), and that companion files remain byte-identical. Also verify that a child authored through `cli.main(["ipd", "scaffold", "--plan-role", "child", "--set", "cmpset", "--order", "3", "--title", ..., "--author", "test", "--priority", "medium", "--work-kind", "bug", "--scope-paths", "app.py", "--apply", "--dir", str(lane)])` appears in `read_set_membership(lane, "cmpset")` with its lane path while `<companion>/records/` stays untouched.
  2. **Case (b) lane-only child status and author lint are enforced**: Repeat the lane-only child setup with `chl002` at `status="draft"` and assert `review_readiness` reports `CODE_CHILD_STATUS` for `chl002` and no `CODE_CHILD_UNAUTHORED`. Repeat with `chl002` at `status="to-review"` and `scope_paths="TODO"` and assert `review_readiness` reports `CODE_CHILD_LINT` for `chl002` and no `CODE_CHILD_UNAUTHORED`.
  3. **Case (c) end-to-end `handle_review_orchestrator_readiness` passes with a lane-only child**: With `orc001` staged in `<lane>`, passing coverage written on `lane_copy`, `orc001` marked `reviewed` in `<lane>` via `cli.main(["reviews", "record", ...])` and `cli.main(["ipd", "set", "reviewed", ...])`, `chc001` in companion, and `chl002` only in `<lane>`, invoke `runner_shared.handle_review_orchestrator_readiness` with `retry_budget=0`, a forbidden `raw_launcher`, and `mock.patch.object(runner_shared, "ask_orchestrator_probe", _fake_probe_pass)`. Assert `result.disposition == "reviewed"`, `result.refused is False`, `runner_shared.review_orchestrator_retry_attempts(item) == 0`, `item.get("refusal") is None`, and both companion plan and companion metadata bytes remain unchanged.
  4. **Case (d) shadowing and moved/retired precedence**: (i) Seed `chc001` at `status="draft"` in companion, stage it into `<lane>`, and update the lane copy to `to-review` (`cli.main(["ipd", "set", "to-review", "chc001", "--dir", str(lane)])`, asserting exit `0`); assert both `read_set_membership(lane, "cmpset")` and `resolve_all_set_memberships(lane)["cmpset"]` contain exactly one `chc001` member with `status == "to-review"` and its lane path. (ii) Stage `chc001` from `pending/` into `<lane>`, move the lane copy into `<lane>/.aw/records/plans/superseded/`, and update its lane metadata log (both `path` to `plans/superseded/<name>` and `status` to `superseded`) and front-matter mirror so the lane metadata path stays synchronized; assert the companion `pending/` entry is suppressed and `review_readiness` reports `CODE_CHILD_TERMINAL` for `chc001`.
  5. **Case (e) `resolve_all_set_memberships` parity and `index.db` isolation**: Run `cli.main(["index", "rebuild", "--dir", str(lane)])` so `<lane>/.aw/state/index.db` exists, then call `all_mem = orchestrator_readiness.resolve_all_set_memberships(lane)`, `single_mem = runner_shared.read_set_membership(lane, "cmpset")`, and `res = orchestrator_readiness.review_readiness(lane, lane_copy, ask=False, membership=all_mem["cmpset"])`. Assert `all_mem["cmpset"] == single_mem` (returning both `chc001` and `chl002` plus staged `orc001`) and `res.ready is True` with no `CODE_CHILD_UNAUTHORED`. Immediately open `<lane>/.aw/state/index.db` directly via read-only `sqlite3` (before any subsequent `artifact_meta` call that could auto-rebuild a clobbered cache) and assert `SELECT value FROM meta WHERE key = 'records_root'` still equals `str((companion / "records").resolve())` and `SELECT id6 FROM artifacts WHERE type = 'ipd'` still equals `{"orc001", "chc001"}` (excluding `"chl002"`). Also assert that a subsequent `artifact_meta.query(type="ipd", project_context=artifact_meta.legacy_context(lane))` returns only the canonical companion records (`orc001` and `chc001`).
  6. **Case (f) negative guard without staged-baseline marker**: Create a lane without calling `resolve_companion_lane_path` (so `.aw/state/companion-staged-baseline.json` does not exist), write `chl002` into `<lane>/.aw/records/plans/pending/`, and assert neither `read_set_membership(lane, "cmpset")` nor `resolve_all_set_memberships(lane)["cmpset"]` includes `chl002`. Also call both functions on `target` (shared checkout) and assert `<target>/.aw/records` does not exist.
  - Depends on: E-01, E-02
  - Expected outcome: All six tests pass with E-01 and E-02 applied, and cases (a), (c), and (e) fail on assertions at the base commit.
  - Execution state: performed

- [x] E-04 Add one `- Fixed:` bullet to `CHANGELOG.md` under `## 2.0.0 (pending)` with no em or en dashes: ``- Fixed: in a repository configured with companion records storage, `runner_shared.read_set_membership` and `orchestrator_readiness.resolve_all_set_memberships` now overlay active companion-staged lane plans so `orchestrator_readiness.review_readiness` recognizes child plans authored or updated inside an isolated review lane instead of reporting `child-unauthored`.``
  - Depends on: E-01, E-02
  - Expected outcome: `CHANGELOG.md` gains that single `- Fixed:` bullet and no other change.
  - Execution state: performed

- [x] E-05 Run all required validation commands and verify fail-without-fix at the base commit:
  1. Run `python3 -m pytest -o addopts="" -v tests/test_orch_readiness_companion_membership.py`.
  2. Run neighboring suites: `python3 -m pytest -v tests/test_review_orch_readiness_companion.py tests/test_orchestrator_readiness.py tests/test_orchestrator_retirement.py tests/test_companion_runner_integration.py tests/test_companion_ipd_lifecycle.py tests/test_readers_runner.py`.
  3. Run the bare core gate `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw sanitize --agent`.
  4. Verify fail-without-fix without modifying the lane working tree: create a detached scratch worktree with `BASE_WT="$(mktemp -d)/35gor-cik42-base"` and `git worktree add --detach "$BASE_WT" <base commit from E-01>`, copy only `tests/test_orch_readiness_companion_membership.py` into `$BASE_WT`, run `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_orch_readiness_companion_membership.py` with `$BASE_WT` as working directory, record the failing node ids for cases (a), (c), and (e), and remove the scratch worktree with `git worktree remove --force "$BASE_WT"`. Do not use `git stash` or revert files in the lane.
  - Depends on: E-03, E-04
  - Expected outcome: Every validation command exits 0 in the lane, and cases (a), (c), and (e) fail on assertions at the base commit before the scratch worktree is removed.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Active companion-staged lane guard**: `agent_workflows/lane_containment.py::companion_staged_records_root(lane_root)` returns `lane_root / ".aw" / "records"` only when `.aw/state/companion-staged-baseline.json` exists, `.aw/records` is a real directory (not a symlink), and `lane_root` resolves to an external records backend (`companion` or `home`) whose canonical records root differs from `lane_root / ".aw" / "records"`. Every other staged-lane reader and writer (`check_engine._meta_records_with_fields`, `check_engine._iter_plan_ipds`, `status_set._meta_context_for_record_path`, `status_set.inventory_all_artifacts`, `ipd_authoring.run_scaffold`, `orchestrator_readiness._read_plan_state`, `coverage_record._context_for_plan_path`, and `runner_shared._read_state_for_path`) uses this same guard.
- **Companion overlay shadowing rule**: `agent_workflows/check_engine.py::_meta_records_with_fields` and `agent_workflows/status_set.py::inventory_all_artifacts` suppress a base companion record when its relative path under the companion records root appears in `staged_rels`, appears in `lane_containment.read_companion_staged_baseline(repo)` while absent from `staged_root` (moved or deleted in the lane), or carries an `id6` present in `staged_ids`.
- **In-memory cache isolation for staged reads**: `agent_workflows/artifact_meta.py::force_in_memory_cache` (already used in `agent_workflows/runner_shared.py`) prevents reads against a swapped `logical_roots["records"]` context from rewriting `<lane>/.aw/state/index.db` on disk when a companion index already exists.
- **Existing lane-child lint support**: `agent_workflows/ipd_lint.py::_lookup_tracked_state` already checks `<repo_root>/.aw/records` as an alternate records root when a plan path lies under it, so `ipd_lint.lint_file(child.path, checkpoint="author", suppress_s408=True)` already validates lane-only v2 child plans (empirically verified: passes on a valid lane-only child and reports `IPD-M106` on `Scope-Paths: TODO`).
- **Existing lane-child scaffold support**: `agent_workflows/ipd_authoring.py::run_scaffold` already checks `lane_containment.companion_staged_records_root(repo_root)` and writes newly scaffolded plans and metadata logs into `<lane>/.aw/records/plans/pending/` and `<lane>/.aw/records/meta/` without modifying `<companion>/records/`.
- **Test file isolation from open backlog `58sab-hoj86`**: Open backlog `58sab-hoj86` notes that fixing `status_set._state_for_record` will require editing `tests/test_review_orch_readiness_companion.py`. Putting this plan's tests in a new core-tier module `tests/test_orch_readiness_companion_membership.py` avoids merge contention while reusing the existing test helpers.
- **Behavioral tests and commits**: Tests must execute real code and assert on return values and file contents, never on source text, ASTs, or `inspect` (`GUIDING_PRINCIPLES.md` P16). Commits go through `aw commit 35gor-cik42 -- <paths>`; never use `git add -A`, `git commit -a`, or `git stash`.

## Findings

| Id | Location | Finding | Impact on this plan |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/runner_shared.py::read_set_membership` | Calls only `selectors.resolve(repo, "plans", token, allow=frozenset({MATCH_SETID}))`, which scans only the companion records root. Empirically reproduced with `_provision_companion_repos`, `orc001` staged in `<lane>`, `chc001` in companion, and `chl002` only in `<lane>/.aw/records/plans/pending/`: `read_set_membership(lane, "cmpset")` returned only `chc001` and companion `orc001`, omitting `chl002`. | E-01 adds the `companion_staged_records_root` overlay and shadowing rules to `read_set_membership`. |
| F-02 | `agent_workflows/orchestrator_readiness.py::review_readiness` | When `membership is None`, `review_readiness` calls `runner_shared.read_set_membership(repo_path, setid)`. In the reproduction above, `review_readiness(lane, lane_copy, ask=False)` reported `CODE_CHILD_UNAUTHORED` (`row '02' in '## Child IPDs' resolves to no plan on disk`). | Fixed directly by E-01; verified in E-03 cases (a), (b), and (c). |
| F-03 | `agent_workflows/orchestrator_readiness.py::resolve_all_set_memberships` | Queries only `_am.query(type="ipd", project_context=ctx, include_fields=True)` against the companion records root and feeds `review_readiness(..., membership=...)` for `orchestrator_readiness.run_coverage`, batch `ipd_lint.py`, and `check_engine.py`. In the reproduction above, `resolve_all_set_memberships(lane)["cmpset"]` also returned only `chc001` and companion `orc001`, omitting `chl002`. | E-02 adds the matching `companion_staged_records_root` overlay to `resolve_all_set_memberships`; verified in E-03 case (e). |
| F-04 | `agent_workflows/ipd_lint.py::_lookup_tracked_state` | Already checks `<repo_root>/.aw/records` when resolving metadata for a plan under that directory. Empirically verified on lane-only v2 child plans: `ipd_lint.lint_file(lane_chl002, checkpoint="author", suppress_s408=True)` returned `passing=True` for a valid child and `passing=False` (`IPD-M106`) for `Scope-Paths: TODO`. | No edit to `agent_workflows/ipd_lint.py` is required; E-03 case (b) guards this behavior. |
| F-05 | `agent_workflows/runner_shared.py::handle_review_orchestrator_readiness` | Already passes `tree` (the lane worktree) and `plan_file` (the staged lane copy of the orchestrator, fixed in executed IPD `95qoz-boy74`) into `orchestrator_readiness.review_readiness` with `membership=None`. | No edit to `handle_review_orchestrator_readiness` is required; E-03 case (c) verifies end-to-end gate success with a lane-only child. |
| F-06 | `agent_workflows/status_set.py::_state_for_record` | Ignores staged lane metadata logs when evaluating `aw ipd set reviewed <orch> --dir <lane>`, skipping orchestrator readiness checks during that transition. Already tracked in open backlog `58sab-hoj86`. | Out of scope for this plan; carried by `58sab-hoj86`. |
| F-07 | `agent_workflows/orchestrator_readiness.py::_read_plan_state`, `agent_workflows/runner_shared.py::_read_state_for_path` | Switch `logical_roots["records"]` to `staged_res` while keeping `logical_roots["state"]` at `<lane>/.aw/state` without entering `force_in_memory_cache()`. Inside `review_readiness`'s `with _sel.scan_once():`, `_read_plan_state` runs before `read_set_membership`, triggering `artifact_meta.open_cache` to overwrite `<lane>/.aw/state/index.db` on `records_root` mismatch and caching that on-disk connection in `_SCAN_ONCE_CONNS`, bypassing later `force_in_memory_cache()` scopes. | E-01 and E-02 wrap staged-context lookups in `_read_state_for_path` and `_read_plan_state` with `force_in_memory_cache()`; E-03 Case (e) asserts directly on `<lane>/.aw/state/index.db` via read-only `sqlite3`. |

## Proposed changes (ordered, validatable)

The merged Set membership lookup used by `runner_shared.read_set_membership` (E-01) and `orchestrator_readiness.resolve_all_set_memberships` (E-02):

```mermaid
flowchart TD
    A["Call Set membership reader on repo"] --> B{"companion_staged_records_root(repo) active?"}
    B -->|No| C["Read companion or repository plans only"]
    C --> Z["Return SetMembership"]
    B -->|Yes| D["Read baseline and walk staged lane plans"]
    D --> E["Read staged plan metadata in memory and record staged paths and IDs"]
    E --> F{"Staged ID collides with setid in read_set_membership?"}
    F -->|Yes| R["Return empty SetMembership with collision note"]
    F -->|No| G["Filter companion plans shadowed by staged path, missing baseline path, or staged ID"]
    G --> H["Merge kept companion members with matching staged lane members"]
    H --> Z
```

1. **Overlay and cache isolation in `agent_workflows/runner_shared.py` (E-01)**: guard staged reads in `_read_state_for_path` with `force_in_memory_cache()`, extract `_set_member_from_state`, and merge active companion-staged lane plans over companion plans in `read_set_membership` with path, baseline-absence, and `id6` shadowing plus `OSError`/`ValueError` guards.
2. **Overlay and cache isolation in `agent_workflows/orchestrator_readiness.py` (E-02)**: guard staged reads in `_read_plan_state` with `force_in_memory_cache()`, and apply the matching active companion-staged lane overlay (inside `with _am.scan_once(), _am.force_in_memory_cache():` with `OSError`/`ValueError` guards) in `resolve_all_set_memberships` so batch callers passing `membership=` into `review_readiness` match `read_set_membership`.
3. **Behavioral regression suite (E-03)**: add six core-tier tests in `tests/test_orch_readiness_companion_membership.py` covering lane-only children, status and lint enforcement, end-to-end `handle_review_orchestrator_readiness`, shadowing and retirement, `resolve_all_set_memberships` parity with direct SQLite `index.db` isolation checks, and the non-staged negative guard.
4. **Changelog (E-04)** and **Validation (E-05)**: add one `- Fixed:` entry under `## 2.0.0 (pending)`, run the targeted, neighboring, core, mypy, and sanitize checks, and confirm fail-without-fix at the base commit.

## Deferred / out of scope (with reason)

- `agent_workflows/status_set.py::_state_for_record` ignoring companion-staged lane metadata logs during `aw ipd set reviewed <orch> --dir <lane>` (F-06). That is a separate `status_set` metadata-context defect.
  - Carrier: 58sab-hoj86
- Changing `agent_workflows/selectors.py::resolve` globally to include `companion_staged_records_root`. Global selector resolution serves every CLI verb (including mutation, archive, and retirement callers that rely on canonical companion paths), whereas existing companion-lane support uses scoped overlays in each consumer (`check_engine.py`, `status_set.py`, and here `runner_shared.read_set_membership` and `orchestrator_readiness.resolve_all_set_memberships`).
  - Carrier-Declined: architectural scope boundary; widening global `selectors.resolve` is unnecessary for backlog `39tuh-fag49` and risks changing unrelated CLI verbs.
- Mapping `id6` target selectors in `agent_workflows/orchestrator_readiness.py::run_coverage` from the companion path to the staged lane copy. `run_coverage` already honors a staged lane path when passed directly and receives the fixed Set membership from E-02; remapping bare `id6` targets is a separate CLI target-selection concern outside backlog `39tuh-fag49`.
  - Carrier-Declined: separate CLI target-selection concern outside backlog `39tuh-fag49`'s child membership acceptance criteria.

## Scope check

- Over-scope: none. Both `runner_shared.read_set_membership` (E-01) and `orchestrator_readiness.resolve_all_set_memberships` (E-02) are Set membership readers consumed by `orchestrator_readiness.review_readiness`; keeping them consistent avoids a split between direct and batch callers of `review_readiness`. `CHANGELOG.md` (E-04) records the user-facing bug fix.
- Under-scope: none for backlog `39tuh-fag49`. Acceptance criterion 1 (`review_readiness` counts a lane-only child as authored in companion storage) is satisfied by E-01 and E-02 and verified by E-03 cases (a), (c), and (e); acceptance criterion 2 (regression test reproducing a lane-only child and asserting no `CODE_CHILD_UNAUTHORED` names it) is satisfied by E-03 and confirmed fail-without-fix in E-05.

## Required tests / validation

- New regression tests: `python3 -m pytest -o addopts="" -v tests/test_orch_readiness_companion_membership.py` (E-03, E-05).
- Fail-without-fix check at the base commit in a detached scratch worktree for cases (a), (c), and (e) (E-05).
- Neighboring suites: `python3 -m pytest -v tests/test_review_orch_readiness_companion.py tests/test_orchestrator_readiness.py tests/test_orchestrator_retirement.py tests/test_companion_runner_integration.py tests/test_companion_ipd_lifecycle.py tests/test_readers_runner.py` (E-05).
- Bare core gate: `python3 -m pytest` (E-05).
- Static type check: `python3 -m mypy agent_workflows` (E-05).
- Local-leak check: `aw sanitize --agent` (E-05).
- Post-gate lifecycle check, after every `V-*` reads `pass`: `aw ipd lint --phase pre-transition 35gor-cik42` reports conforming.

## Spec / documentation sync

No specification amendment is required. Specification `76hik-sih74` Section 2.5d requires `review_readiness` to verify that every row in `## Child IPDs` resolves to an authored, lint-conforming child plan on disk; this plan fixes a companion-storage lookup defect so that existing contract holds inside isolated review lanes. User-facing documentation update: one `- Fixed:` bullet in `CHANGELOG.md` (E-04).

## Open questions

### OQ-01: Should the staged-lane overlay require `lane_containment.companion_staged_records_root(repo)` rather than scanning `<repo>/.aw/records/plans/` unconditionally?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Requiring `lane_containment.companion_staged_records_root(repo)` (which checks `.aw/state/companion-staged-baseline.json`, a real non-symlink `.aw/records` directory, and an external records backend) matches every other staged-lane reader and writer in the codebase (`check_engine.py`, `status_set.py`, `ipd_authoring.py`, `orchestrator_readiness._read_plan_state`, `coverage_record.py`, and `runner_shared._read_state_for_path`). In isolated companion runs, `runner_shared.execute_item_core` stages the artifact under review via `lane_containment.resolve_companion_lane_path` before launching the turn, which writes `.aw/state/companion-staged-baseline.json`. Requiring that marker prevents a stale leftover `.aw/records/` directory in a primary checkout or non-staged worktree from silently shadowing canonical companion records, as guarded by E-03 case (f).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff agent_workflows/runner_shared.py` hunks for `_read_state_for_path`, `_set_member_from_state`, and `read_set_membership` showing `companion_staged_records_root` gating, `force_in_memory_cache()` around staged reads in both `_read_state_for_path` and `read_set_membership`, `OSError`/`ValueError` guards on `relative_to`, shadowing by `staged_rels`, `baseline`, and `staged_ids`, and preservation of the `id6`-collision refusal note. Also paste the `PASSED` lines from `tests/test_orch_readiness_companion_membership.py` for cases (a), (b), (c), (d), and (f). This covers backlog `39tuh-fag49` acceptance criterion 1.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index bd4bc50a1..f818b5993 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -18503,6 +18503,7 @@ def _read_state_for_path(
             from agent_workflows import lane_containment as _lc_rsp

             staged_root = _lc_rsp.companion_staged_records_root(repo)
    +        is_staged = False
             if staged_root is not None:
                 staged_res = staged_root.resolve()
                 if staged_res != records_root.resolve() and resolved.is_relative_to(
    @@ -18522,6 +18523,7 @@ def _read_state_for_path(
                         },
                     )()
                     records_root = staged_res
    +                is_staged = True
             state_root = Path(ctx.logical_roots["state"])
             scan_repo = _meta._scan_repo_root(ctx, records_root)
             records_root_res = records_root.resolve()
    @@ -18537,7 +18539,12 @@ def _read_state_for_path(
                 except ValueError:
                     stored_p = None
                 if stored_p is not None:
    -                with _meta.ephemeral_if_uninitialized():
    +                cache_cm: Any = (
    +                    _meta.force_in_memory_cache()
    +                    if is_staged
    +                    else contextlib.nullcontext()
    +                )
    +                with _meta.ephemeral_if_uninitialized(), cache_cm:
    @@ -25714,6 +25721,53 @@ class RetirementDecision(NamedTuple):
         detail: str = ""


    +def _set_member_from_state(path: Path, st: Any) -> SetMember | None:
    +    """Build a :class:`SetMember` from an ``artifact_meta.State``, or ``None`` if unusable."""
    +    if st is None:
    +        return None
    +    id6 = (
    +        (st.id6 or "").strip()
    +        if not getattr(st, "id_derived", False)
    +        else (getattr(st, "loose_id", None) or "").strip()
    +    )
    +    if not id6:
    +        return None
    +    fields = getattr(st, "fields", None) or {}
    +    raw_order = fields.get("order")
    +    if raw_order is None:
    +        raw_order = getattr(st, "order_nn", None)
    +    try:
    +        order: int | None = (
    +            int(str(raw_order).strip()) if raw_order is not None else None
    +        )
    +    except (ValueError, TypeError):
    +        order = None
    +    raw_kind = fields.get("plan_role")
    +    raw_legacy_st = getattr(st, "legacy_raw_status", None)
    +    raw_st_tok = (
    +        str(raw_legacy_st).strip().split()[0]
    +        if raw_legacy_st and str(raw_legacy_st).strip()
    +        else ""
    +    )
    +    canon_status = (_plan_status_from_state(st) or "").strip()
    +    if (
    +        raw_st_tok
    +        and canon_status
    +        and raw_st_tok.lower() == canon_status.lower()
    +        and raw_st_tok != canon_status
    +    ):
    +        member_status = raw_st_tok
    +    else:
    +        member_status = canon_status
    +    return SetMember(
    +        id6=id6,
    +        order=order,
    +        kind=(str(raw_kind) if raw_kind is not None else "").strip(),
    +        status=member_status,
    +        path=path,
    +    )
    @@ -25760,50 +25818,107 @@ def read_set_membership(repo: Path, setid: str) -> SetMembership:
    +        staged_root = (
    +            None
    +            if resolution.rejected_kind
    +            else _lane_containment.companion_staged_records_root(repo)
    +        )
    +        ...
    +        else:
    +            staged_root_res = staged_root.resolve()
    +            records_root_res = _project_context.project_records_dir(repo).resolve()
    +            baseline = _lane_containment.read_companion_staged_baseline(repo)
    +            staged_rels: set[str] = set()
    +            staged_ids: set[str] = set()
    +            staged_members: list[SetMember] = []
    +            staged_plans = staged_root / "plans"
    +            if staged_plans.is_dir():
    +                with _meta.force_in_memory_cache():
    +                    for sp in sorted(staged_plans.rglob("*.md")):
    +                        ...
    +                        try:
    +                            rel_rec = (
    +                                sp.resolve(strict=True)
    +                                .relative_to(staged_root_res)
    +                                .as_posix()
    +                            )
    +                        except (OSError, ValueError):
    +                            continue
    +                        staged_rels.add(rel_rec)
    +                        st, _raw = _read_state_for_path(repo, sp, record_type="ipd")
    +                        member = _set_member_from_state(sp, st)
    +                        if member is None:
    +                            continue
    +                        staged_ids.add(member.id6.lower())
    +                        if member.id6.lower() == token.lower():
    +                            collision_note = (
    +                                f"selector {token!r} resolved only as a "
    +                                f"{'id6'!r} match, not as a Set name; Set membership was "
    +                                "not resolved (refusing rather than reading one plan as a whole Set)"
    +                            )
    +                            return SetMembership(
    +                                setid=token,
    +                                orchestrator=None,
    +                                children=(),
    +                                resolution_note=collision_note,
    +                            )
    +                        raw_set = _selectors._state_set_for_resolve(st)
    +                        if not raw_set:
    +                            raw_set = _plans_index.set_terse_id(
    +                                str((getattr(st, "fields", None) or {}).get("set") or "")
    +                            )
    +                        if raw_set == token:
    +                            staged_members.append(member)
    +
    +            for path in sorted(resolution.paths):
    +                rel_rec_base: str | None
    +                try:
    +                    rel_rec_base = (
    +                        path.resolve().relative_to(records_root_res).as_posix()
    +                    )
    +                except (OSError, ValueError):
    +                    rel_rec_base = None
    +                if rel_rec_base is not None:
    +                    if rel_rec_base in staged_rels:
    +                        continue
    +                    if (
    +                        rel_rec_base in baseline
    +                        and not (staged_root / rel_rec_base).exists()
    +                    ):
    +                        continue
    +                st, _raw = _read_state_for_path(repo, path, record_type="ipd")
    +                member = _set_member_from_state(path, st)
    +                if member is None:
    +                    continue
    +                if member.id6.lower() in staged_ids:
    +                    continue
    +                members.append(member)
    ```
    Pytest `PASSED` lines for cases (a), (b), (c), (d), and (f):
    ```text
    tests/test_orch_readiness_companion_membership.py::test_case_a_lane_only_child_recognized_by_membership_and_readiness PASSED [ 16%]
    tests/test_orch_readiness_companion_membership.py::test_case_d_shadowing_and_moved_retired_precedence PASSED [ 33%]
    tests/test_orch_readiness_companion_membership.py::test_case_c_handle_review_orchestrator_readiness_passes_with_lane_only_child PASSED [ 50%]
    tests/test_orch_readiness_companion_membership.py::test_case_b_lane_only_child_status_and_author_lint_enforced PASSED [ 83%]
    tests/test_orch_readiness_companion_membership.py::test_case_f_negative_guard_without_staged_baseline_marker PASSED [100%]
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `git diff agent_workflows/orchestrator_readiness.py` hunks for `_read_plan_state` and `resolve_all_set_memberships` showing `companion_staged_records_root` gating, `force_in_memory_cache()` around staged reads in `_read_plan_state` and the `with _am.scan_once(), _am.force_in_memory_cache():` loop in `resolve_all_set_memberships`, `(OSError, ValueError)` and `OSError` guards, and suppression of companion rows by `staged_rels`, `baseline`, and `staged_ids`. Also paste the `PASSED` lines from `tests/test_orch_readiness_companion_membership.py` for cases (d), (e), and (f).
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/orchestrator_readiness.py b/agent_workflows/orchestrator_readiness.py
    index 003a3c337..b0a321fc4 100644
    --- a/agent_workflows/orchestrator_readiness.py
    +++ b/agent_workflows/orchestrator_readiness.py
    @@ -16,6 +16,7 @@ All first-party imports are function-local.
     from __future__ import annotations

     import argparse
    +import contextlib
     import re
     @@ -173,6 +174,7 @@ def _read_plan_state(repo_path: Path, path: Path, text: str | None = None) -> An
         ctx = _am.legacy_context(repo_path)
         records_root = Path(ctx.logical_roots["records"])
         staged_root = _lc.companion_staged_records_root(repo_path)
    +    is_staged = False
         if staged_root is not None:
             staged_res = staged_root.resolve()
             if staged_res != records_root.resolve() and resolved.is_relative_to(staged_res):
    @@ -190,6 +192,7 @@ def _read_plan_state(repo_path: Path, path: Path, text: str | None = None) -> An
                     },
                 )()
                 records_root = staged_res
    +            is_staged = True
    @@ -198,7 +201,10 @@ def _read_plan_state(repo_path: Path, path: Path, text: str | None = None) -> An
         if stored is not None:
    -        with _am.scan_once(), _am.ephemeral_if_uninitialized():
    +        cache_cm: Any = (
    +            _am.force_in_memory_cache() if is_staged else contextlib.nullcontext()
    +        )
    +        with _am.scan_once(), _am.ephemeral_if_uninitialized(), cache_cm:
    @@ -263,6 +272,75 @@ def resolve_all_set_memberships(repo: Path | str) -> dict[str, Any]:
    +    staged_root = _lc.companion_staged_records_root(root)
    +    if staged_root is not None:
    +        staged_root_res = staged_root.resolve()
    +        records_root_res = records_root.resolve()
    +        baseline = _lc.read_companion_staged_baseline(root)
    +        staged_rels: set[str] = set()
    +        staged_ids: set[str] = set()
    +        staged_entries: list[tuple[Path, Any]] = []
    +        staged_plans = staged_root / "plans"
    +        if staged_plans.is_dir():
    +            with _am.scan_once(), _am.force_in_memory_cache():
    +                for sp in sorted(staged_plans.rglob("*.md")):
    +                    if sp.name in _selectors._SKIP_NAMES:
    +                        continue
    +                    try:
    +                        rel_parts = sp.relative_to(staged_plans).parts[:-1]
    +                    except ValueError:
    +                        continue
    +                    if any(
    +                        part in _layout.RECORD_SCAN_EXCLUDED_DIRS
    +                        for part in rel_parts
    +                    ):
    +                        continue
    +                    if not sp.is_file():
    +                        continue
    +                    try:
    +                        rel_rec = (
    +                            sp.resolve(strict=True)
    +                            .relative_to(staged_root_res)
    +                            .as_posix()
    +                        )
    +                    except (OSError, ValueError):
    +                        continue
    +                    staged_rels.add(rel_rec)
    +                    try:
    +                        st = _read_plan_state(root, sp)
    +                    except OSError:
    +                        continue
    +                    if getattr(st, "id_derived", False):
    +                        continue
    +                    st_id6 = (getattr(st, "id6", None) or "").strip()
    +                    if not st_id6:
    +                        continue
    +                    staged_ids.add(st_id6.lower())
    +                    staged_entries.append((sp, st))
    +
    +        filtered_base: list[tuple[Path, Any]] = []
    +        for base_path, base_st in resolved_entries:
    +            rel_rec_base: str | None
    +            try:
    +                rel_rec_base = (
    +                    base_path.resolve().relative_to(records_root_res).as_posix()
    +                )
    +            except (OSError, ValueError):
    +                rel_rec_base = None
    +            if rel_rec_base is not None:
    +                if rel_rec_base in staged_rels:
    +                    continue
    +                if (
    +                    rel_rec_base in baseline
    +                    and not (staged_root / rel_rec_base).exists()
    +                ):
    +                    continue
    +            if (getattr(base_st, "id6", None) or "").strip().lower() in staged_ids:
    +                continue
    +            filtered_base.append((base_path, base_st))
    +
    +        resolved_entries = filtered_base + staged_entries
    ```
    Pytest `PASSED` lines for cases (d), (e), and (f):
    ```text
    tests/test_orch_readiness_companion_membership.py::test_case_d_shadowing_and_moved_retired_precedence PASSED [ 33%]
    tests/test_orch_readiness_companion_membership.py::test_case_e_resolve_all_parity_and_index_db_isolation PASSED [ 66%]
    tests/test_orch_readiness_companion_membership.py::test_case_f_negative_guard_without_staged_baseline_marker PASSED [100%]
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the full `python3 -m pytest -o addopts="" -v tests/test_orch_readiness_companion_membership.py` output showing all six `PASSED` node ids for cases (a) through (f) (including direct SQLite inspection of `<lane>/.aw/state/index.db` in case (e)), plus the `pytestmark = pytest.mark.core` line from `tests/test_orch_readiness_companion_membership.py`. This covers backlog `39tuh-fag49` acceptance criteria 1 and 2.
  - Observed evidence:
    Line 33 of `tests/test_orch_readiness_companion_membership.py`:
    `pytestmark = pytest.mark.core`
    Command: `python3 -m pytest -o addopts="" -v tests/test_orch_readiness_companion_membership.py` (exit 0):
    ```text
    Using --randomly-seed=1478336968
    collected 6 items
    tests/test_orch_readiness_companion_membership.py::test_case_a_lane_only_child_recognized_by_membership_and_readiness PASSED [ 16%]
    tests/test_orch_readiness_companion_membership.py::test_case_d_shadowing_and_moved_retired_precedence PASSED [ 33%]
    tests/test_orch_readiness_companion_membership.py::test_case_c_handle_review_orchestrator_readiness_passes_with_lane_only_child PASSED [ 50%]
    tests/test_orch_readiness_companion_membership.py::test_case_e_resolve_all_parity_and_index_db_isolation PASSED [ 66%]
    tests/test_orch_readiness_companion_membership.py::test_case_b_lane_only_child_status_and_author_lint_enforced PASSED [ 83%]
    tests/test_orch_readiness_companion_membership.py::test_case_f_negative_guard_without_staged_baseline_marker PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 6 passed in 1.93s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff CHANGELOG.md` showing exactly one added `- Fixed:` bullet under `## 2.0.0 (pending)` with no em or en dashes and no other change.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index e37b20154..d5bea646f 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: in a repository configured with companion records storage, `runner_shared.read_set_membership` and `orchestrator_readiness.resolve_all_set_memberships` now overlay active companion-staged lane plans so `orchestrator_readiness.review_readiness` recognizes child plans authored or updated inside an isolated review lane instead of reporting `child-unauthored`.
     - Fixed: `agent_workflows/artifact_meta.py::State` now exposes canonical `lineage` rows populated by `replay`, `read`, and `read_text` through one shared projection helper; `read_text` collects all metadata-region lineage bullets (strict bullets for all four relations, loose `From-Backlog`/`From-Spec` bullets, prompt metadata comments, and YAML flow lists) while keeping `State.fields` scalar first-wins and `_parse_bullet_metadata_with_loose`'s 4-tuple return signature unchanged, and `replay` removes the dead multi-match string-splitting branch so comma-bearing scalar strings stay one unsplit row with `parent_id6 = None` while non-`from_backlog` single-identifier Markdown links resolve without scanning free prose.
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the summary line and exit code for each command in E-05: `tests/test_orch_readiness_companion_membership.py`, the six neighboring suites, bare `python3 -m pytest` (its `N passed` line), `python3 -m mypy agent_workflows`, and `aw sanitize --agent` (`"outcome":"clean"`). Also paste the base commit SHA from E-01, the scratch-worktree pytest output showing cases (a), (c), and (e) `FAILED` on assertions without the fix, and the `git worktree remove --force` exit code.
  - Observed evidence:
    - Base commit SHA from E-01: `db9aecef149226f4d65a11d7632f3f5b8cd0bf64`
    - `python3 -m pytest -o addopts="" -v tests/test_orch_readiness_companion_membership.py`: exit 0, `6 passed in 1.93s`
    - Six neighboring suites (`tests/test_review_orch_readiness_companion.py`, `tests/test_orchestrator_readiness.py`, `tests/test_orchestrator_retirement.py`, `tests/test_companion_runner_integration.py`, `tests/test_companion_ipd_lifecycle.py`, `tests/test_readers_runner.py`): exit 0, `130 passed in 10.34s`
    - Bare `python3 -m pytest`: `4056 passed, 1 skipped, 11 warnings in 83.84s (0:01:23)` (zero test failures; exit 1 solely on pre-existing repository-wide 30.00s core-tier wall-time budget tracked in open backlog `90kuc-tit99`, host 1-minute load average 5.86 on 12 CPUs). Re-verified through `aw suite`: exit 0, `4056 passed, 1 skipped, 11 warnings in 65.32s (0:01:05)`.
    - `python3 -m mypy agent_workflows`: exit 0, `Success: no issues found in 238 source files`
    - `aw sanitize --agent`: exit 0, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11701,"findings":0,"evidence":["leak-scan"],"next":null}`
    - Scratch-worktree fail-without-fix check at `db9aecef149226f4d65a11d7632f3f5b8cd0bf64`: `BASE_PYTEST_EXIT=1`, `WORKTREE_REMOVE_EXIT=0`:
      ```text
      FAILED tests/test_orch_readiness_companion_membership.py::test_case_b_lane_only_child_status_and_author_lint_enforced
      FAILED tests/test_orch_readiness_companion_membership.py::test_case_e_resolve_all_parity_and_index_db_isolation
      FAILED tests/test_orch_readiness_companion_membership.py::test_case_d_shadowing_and_moved_retired_precedence
      FAILED tests/test_orch_readiness_companion_membership.py::test_case_c_handle_review_orchestrator_readiness_passes_with_lane_only_child
      FAILED tests/test_orch_readiness_companion_membership.py::test_case_a_lane_only_child_recognized_by_membership_and_readiness
      ========================= 5 failed, 1 passed in 2.57s ==========================
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 35gor-cik42`, for example `aw ipd set approved 35gor-cik42 --by-human --message ...`) and after all blocking open questions are resolved, under the repository execution contract:
- Isolation and ordering: execute in an isolated worktree via `aw work begin 35gor-cik42` (or under `aw oc run` / `aw agy run`), then perform E-01 through E-05 in dependency order.
- Scope fence: modify only `scope_paths` files (recorded in `.aw/records/meta/35gor-cik42.jsonl`, inspected with `aw show 35gor-cik42`) unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` (do not stop over scope variance; stop only on an unresolvable concurrent-edit conflict or missing prerequisite symbols).
- Shared-checkout safety: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- Commits and pushing: commit only files you changed through `aw commit 35gor-cik42 -- <paths>` (never `git add -A`, bare `git add`, `git commit -a`, or `git stash`; never push or tag without an explicit human directive).
- Verification honesty (hard MUST): paste the actual runner output for every `V-*` item; write no code-pinning tests (`inspect`/`ast`/source-reading assertions).
- Lifecycle transition: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under `aw oc run` or `aw agy run`, the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, start with `aw ipd begin 35gor-cik42 --actor <agent/model>` and transition to `.aw/records/plans/executed/` after the evidence commit only via `aw ipd finalize 35gor-cik42 --actor <agent/model> --message "<summary>" --apply` once every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition 35gor-cik42` reports conforming. Inherits `blocks_release: next` and `from_backlog: 39tuh-fag49` (in `.aw/records/meta/35gor-cik42.jsonl`, inspected with `aw show 35gor-cik42`) from backlog item `39tuh-fag49`.

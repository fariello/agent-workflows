---
subject: 59zes-cix36
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/59zes-cix36.jsonl; use `aw show 59zes-cix36`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 59zes-cix36

## Subject-Path

.aw/records/plans/pending/20261208-fixresolverbar-02-59zes-cix36-route-unpatched-metadata-readers-in-plans-partition-suite-ca.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, records, and Set `fixresolverbar` siblings (`agent_workflows/plans.py`, `agent_workflows/partition.py`, `agent_workflows/suite_cache.py`, `agent_workflows/check_engine.py`, `agent_workflows/record_producers.py`, `agent_workflows/doctor.py`, `tests/test_cutover_log_cli_creators_and_find.py`, executed plan `47zan-peh36`, backlog `34raq-qis62`, and Set `fixresolverbar` plans `91guv-nup95`, `76xes-jum50`, `20sah-nas68`) were verified directly from repository files. Five findings (`PR-001`..`PR-005`) were identified, all with `Low` overall Remediation Risk, and fixed in place across the plan. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-01`, `E-04` item 1, `## Findings` F-1, `## Proposed changes` diagram & item 1, `V-01` | Left `agent_workflows/plans.py::_resolve_area_dir` untouched while calling `resolve_record_path` -> `resolve_project_context` on unconfigured repos | Aligns `plans._resolve_area_dir` directly onto `project_records_dir(root) / area` (preserving `.agents/` fallback) so conflicting `AW_HOME` `plans/` dirs do not cause `_scan_db_first` to bail out and `plans.scan` to walk `AW_HOME`, and updates diagram and `V-01` | Check R4 Correctness & R1 References (`PR-001`) |
| `E-02`, `E-04` item 3, `V-02` | Allowed keeping `suite_cache._warm_metadata_index_cache`'s hardcoded `checkout_path / ".aw" / "records" / "meta"` early return | Removes the hardcoded in-tree early return and checks `not (rec_root / "meta").is_dir()` after `legacy_context` so both bare and configured `home`/`companion` checkouts warm their actual records tree | Check R4 Correctness (`PR-002`) |
| `E-03` | Left `_git_read_at_context` `_GitReadAtCtx` `state` hardcoded to `root / ".aw" / "state"` | Uses `_meta._meta_state_root(ctx)` for `_GitReadAtCtx` `state` so explicit `local.json` `state_root` overrides on bare repositories are preserved | Check R4 Correctness & Architecture (`PR-003`) |
| `## Approval and execution gate` | Unconditionally instructed the executor to run `aw ipd finalize 59zes-cix36 ... --apply`, and used legacy `Status: approved` / `Scope-Paths` labels | States conditional runner/executor finalize ownership (`aw oc run`/`aw agy run` owns `aw ipd finalize`; direct executor runs it only standalone, never hand `git mv`) and normalizes `status: approved` and `scope_paths` | Check R2 Executability & S7 Execution Contract (`PR-004`) |
| `## Goal` | Called graduated backlog `34raq-qis62` "open backlog item `34raq-qis62`" | Updates wording to "graduated backlog item `34raq-qis62`" | Check P & R1 References (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/59zes-cix36.jsonl` (`plan_role: child`, `order: 2`, `set: fixresolverbar`, `from_backlog: 34raq-qis62`, `blocks_release: next`, `item_dependencies: executed:76xes-jum50`, `work_kind: bug`, 5 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items, 1 resolved non-blocking `OQ-01`).

1. No - updates internal metadata-reader callers in `plans.py`, `partition.py`, `suite_cache.py`, and `check_engine.py` without changing specifications, CLI flags, output formats, or persisted file formats.
2. No - does not touch leak sanitization, commit helpers, commit locks, lane containment, egress policy, or sandbox profiles.
3. No - bounded 5-item plan across 4 targeted caller modules and 1 shared test module (5 declared `scope_paths`).
4. Yes - `scope_paths` in `.aw/records/meta/59zes-cix36.jsonl` declares all 5 modified files (`agent_workflows/plans.py`, `agent_workflows/partition.py`, `agent_workflows/suite_cache.py`, `agent_workflows/check_engine.py`, `tests/test_records_root_resolver_alignment.py`).
5. Yes - a mistake in `plans._resolve_area_dir`/`_scan_db_first`, `suite_cache._warm_metadata_index_cache`, or `check_engine._git_read_at_context` could silently scan or warm the wrong repository/AW_HOME tree or break companion, `home`, or legacy `.agents/` repositories.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/plans.py` (`_cached_states_by_path` L186-214, `_resolve_area_dir` L235-260, `_scan_db_first` L263-330), `agent_workflows/record_producers.py` (`resolve_record_path` L420-465), `agent_workflows/partition.py` (`_cluster_backlog_sets` L2242-2282), `agent_workflows/suite_cache.py` (`_warm_metadata_index_cache` L1425-1452), `agent_workflows/check_engine.py` (`check_names` L1525-1575, `_git_read_at_context` L4092-4200, `_meta_context_for_repo` L6571-6590, `_resolve_plan_state_from_text` L7112-7135), `agent_workflows/doctor.py` (`probe_installed_doc_references` L966), `tests/test_cutover_log_cli_creators_and_find.py` (`test_git_read_at_context_bare_repo_under_git_aw_home_and_agents_fallback` L389-433), executed plan `47zan-peh36`, backlog `34raq-qis62` (`graduated`), and Set `fixresolverbar` siblings (`91guv-nup95`, `76xes-jum50`, `20sah-nas68`). Verified all four target modules have zero additional unaddressed `resolve_project_context` metadata-reader call sites. Caught missed `_resolve_area_dir` divergence (`PR-001`) and backlog status wording (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (all 5 declared paths match planned changes, including `plans._resolve_area_dir` inside already-declared `agent_workflows/plans.py`), `item_dependencies` (`executed:76xes-jum50`, matching orchestrator `91guv-nup95` Order 02), `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), runtime-demonstration reachability (all `V-01`..`V-05` assertions map to concrete code paths created/fixed by `E-01`..`E-05`, after aligning `E-01`/`V-01` on `_resolve_area_dir` and `E-02`/`V-02` on `_warm_metadata_index_cache`), and execution contract in `## Approval and execution gate` (`PR-004`).

### Step R3

- Checked: Preservation of `ephemeral_if_uninitialized()` in `plans._cached_states_by_path`, `plans._scan_db_first`, `partition._cluster_backlog_sets`, `check_engine._resolve_plan_state_from_text`, and newly added in `check_engine.check_names` so read-only checks never create stray `.aw/state/index.db` files on uninitialized or clean-target checkouts; preservation of companion/home git-root probing in `_git_read_at_context`; and preservation of `_meta_state_root` alignment in `_warm_metadata_index_cache` and `_git_read_at_context` (`PR-003`). No secrets, credentials, network calls, or privilege boundaries are affected.

### Step R4

- Checked: Caught and fixed `plans._resolve_area_dir` calling `resolve_record_path` -> `resolve_project_context` on unconfigured repos (`PR-001`), which would have returned `<AW_HOME>/projects/<pid>/records/plans` when a conflicting `AW_HOME` area dir exists and caused `_scan_db_first` to return `None` (`base_res.is_relative_to(records_root_res)` False); caught and fixed `suite_cache._warm_metadata_index_cache`'s hardcoded in-tree `meta/` early return (`PR-002`) so configured `home`/`companion` controls actually warm their cache; aligned `_GitReadAtCtx` `state` with `_meta._meta_state_root(ctx)` (`PR-003`); verified P16 behavioral tests without source-text inspection (`E-04`), right-sizing (5 focused E-items, 5 `scope_paths`), and truthful `## Spec / documentation sync` (`CHANGELOG.md` owned by Set Order 03 `20sah-nas68`).

### Step S5

- Checked: Pre-existing resolved open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, confirmed by direct inspection of all five functions and `_meta_context_for_repo` callers) and all five findings (`PR-001`..`PR-005`, all `Low` overall Remediation Risk and fixed in place). Recorded two reversible review decisions (`D-1`, `D-2`) in `### Decisions`. Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R1 References | `agent_workflows/plans.py:235-260,293-298` (`_resolve_area_dir`, `_scan_db_first`), `agent_workflows/record_producers.py:448-455` (`resolve_record_path`), plan `E-01` (`L20-25`), `E-04` item 1 (`L51`) | On a bare repository (`has_stored_records_placement(root) == False`), `plans._resolve_area_dir` calls `resolve_record_path` -> `resolve_project_context`, returning `<AW_HOME>/projects/<project_id>/records/<area>`. When a conflicting `AW_HOME` area directory exists, `base.is_dir()` is `True`, so `_resolve_area_dir` returns the `AW_HOME` directory, causing `_scan_db_first`'s `base_res.is_relative_to(records_root_res)` check to fail and `plans.scan` to walk `AW_HOME` instead of `<repo>/.aw/records`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Extended `E-01`, `E-04` item 1, `## Findings` F-1, `## Proposed changes` diagram and item 1, and `V-01` to resolve `plans._resolve_area_dir` directly from `project_records_dir(root) / area` while preserving the legacy `.agents/` fallback (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness | `agent_workflows/suite_cache.py:1433-1449` (`_warm_metadata_index_cache`), plan `E-02` (`L31`), `E-04` item 3 (`L53`), `V-02` (`L142`) | `suite_cache._warm_metadata_index_cache` has an early return `if not (checkout_path / ".aw" / "records" / "meta").is_dir(): return` before resolving context; `E-02` allowed keeping that early guard, which skips cache warming on configured `home` and `companion` checkouts that have no in-tree `.aw/records/meta` directory. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-04` item 3, and `V-02` to require removing the hardcoded in-tree early return and checking `not (rec_root / "meta").is_dir()` after `legacy_context` resolves `rec_root` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness / Architecture | `agent_workflows/check_engine.py:4190-4198` (`_git_read_at_context`), plan `E-03` (`L42`) | `_git_read_at_context` constructs `_GitReadAtCtx` with hardcoded `"state": root / ".aw" / "state"`, which would drop an explicit `local.json` `state_root` override on a bare repository (inconsistent with Order 01 `76xes-jum50`'s `legacy_context` refinement). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` to compute `_GitReadAtCtx`'s `state` root via `_meta._meta_state_root(ctx)` so explicit `local.json` `state_root` overrides are preserved while normal bare repositories still resolve `<root>/.aw/state` (recommendation strength: strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability / S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36`, plan `## Approval and execution gate` (`L163`) | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd finalize 59zes-cix36 ... --apply` instead of stating conditional runner/executor finalize ownership, and used legacy `Status: approved` and `Scope-Paths` labels. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded `## Approval and execution gate` to state conditional runner/executor finalize ownership (`aw oc run`/`aw agy run` owns `aw ipd finalize`; direct executor runs it only standalone, never hand `git mv`) and normalized `status: approved` and `scope_paths` (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Check P / R1 References | `aw show 34raq-qis62`, plan `## Goal` (`L12`) | `## Goal` described backlog item `34raq-qis62` as "open", whereas `34raq-qis62` has status `graduated`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to say "graduated backlog item `34raq-qis62`" (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `plans._resolve_area_dir` resolve `plans` and `prompts` directories on bare repositories when a conflicting `AW_HOME` directory exists? | Resolve `base = project_records_dir(root) / area` directly and keep the `if not base.is_dir() and (root / ".agents" / area).is_dir()` fallback, removing the unconfigured `resolve_record_path` branch. | Leaving `_resolve_area_dir` calling `resolve_record_path` (which routes through `resolve_project_context` to `AW_HOME` and breaks `_scan_db_first` and `plans.scan` whenever `AW_HOME` holds a conflicting `plans/` directory). | `agent_workflows/plans.py:235-260,293-298`, `agent_workflows/record_producers.py:448-464`, `agent_workflows/project_context.py:1514-1522`. | yes |
| D-2 | Should `suite_cache._warm_metadata_index_cache` keep its early `checkout_path / ".aw" / "records" / "meta"` check before calling `legacy_context`? | Remove the hardcoded in-tree early return and check `not (rec_root / "meta").is_dir()` after obtaining `rec_root = Path(ctx.logical_roots["records"])` from `legacy_context(checkout_path)`. | Keeping the early in-tree check, which silently skips warming the cache on configured `home` and `companion` checkouts. | `agent_workflows/suite_cache.py:1433-1450`, `agent_workflows/artifact_meta.py:9242-9284`. | yes |

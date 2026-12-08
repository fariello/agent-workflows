---
subject: 76xes-jum50
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/76xes-jum50.jsonl; use `aw show 76xes-jum50`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 76xes-jum50

## Subject-Path

.aw/records/plans/pending/20261208-fixresolverbar-01-76xes-jum50-align-artifact-meta-records-root-resolution-with-project-rec.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, commits, records, and Set `fixresolverbar` siblings (`agent_workflows/artifact_meta.py`, `agent_workflows/project_context.py`, `agent_workflows/project_schema.py`, `agent_workflows/meta_cli.py`, `agent_workflows/migrations/chain.py`, `tests/test_records_root_accessor.py`, `tests/test_project_context.py`, `tests/test_checkup_legacy_state_routing.py`, commit `fc53965ef`, backlog `34raq-qis62`, and Set `fixresolverbar` plans `91guv-nup95`, `59zes-cix36`, `20sah-nas68`) were verified directly from repository files. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place across the plan. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-03` item 1 | Compared against `aw find -p` and omitted git commit setup for `read_at` | Uses `aw find all --paths` (`-p` is `--priority PRIORITY` per `aw find --help`) and specifies a bare git repository with committed `.aw/records/` for `read_at(..., "HEAD")` | Check R4 Correctness & R2 Executability (`PR-001`) |
| `## Approval and execution gate`, `E-02` | Unconditionally instructed executor to run `aw ipd finalize 76xes-jum50 ... --apply` and wrote legacy `Status: approved` / `- Scope-Paths:` / `Scope-Paths` | States conditional runner/executor finalize ownership (`aw oc run`/`aw agy run` owns `aw ipd finalize`; direct executor runs it only standalone, never hand `git mv`) and normalizes `status: approved` and `scope_paths` | Check R2 Executability & S7 Execution Contract (`PR-002`) |
| `E-01`, `## Proposed changes` flowchart | `_meta_records_root` fell through to `<target_repo>/.aw/records` on any unrecognized or `None` `rec_src`, and `_default_meta_context` did not wrap `_find_git_root`'s `str` return in `Path(...)` | Switches `_meta_records_root` to a fail-safe positive allowlist (`rec_src in ("builtin_defaults", "global_defaults", "named_global_profile")` and `delivery_mode != "clean-delta"`), updates flowchart to match (requirement 12(d)), and wraps `_find_git_root` result in `Path(...)` | Check R4 Correctness & R3 Safety (`PR-003`) |
| `## Goal`, `## Project conventions discovered`, `V-02` | Called graduated backlog `34raq-qis62` "open", cited nonexistent `test_direct_project_context_query_uses_aw_home_state_not_target`, and checked only `resolve_project_context()` grep in `V-02` | Updates `34raq-qis62` to "graduated", fixes symbol citation to `tests/test_records_root_accessor.py::test_home_records_direct_project_context_query_uses_aw_home_state`, and adds zero-direct-`Path(ctx.logical_roots["records"])` verification in `V-02` | Check P, Check R1 References & Check R2 Consistency (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/76xes-jum50.jsonl` (`plan_role: child`, `order: 1`, `set: fixresolverbar`, `from_backlog: 34raq-qis62`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 2 `scope_paths`), plan file (4 `E-*` items across 3 task groups, 4 `V-*` items, 1 resolved non-blocking `OQ-01`).

1. No - changes internal `artifact_meta` records-root resolution helpers without modifying `project_context.resolve_project_context`, specifications, CLI options, or persisted file formats.
2. No - does not touch leak sanitization, commit helpers, commit locks, lane containment, egress policy, or sandbox profiles (routes `check_staged_log_append` alongside all other `artifact_meta` entry points through `_resolve_ctx_and_roots`).
3. No - bounded 4-item bugfix across 1 production module (`agent_workflows/artifact_meta.py`) and 1 new test file (`tests/test_records_root_resolver_alignment.py`).
4. Yes - `scope_paths` in `.aw/records/meta/76xes-jum50.jsonl` declares both files (`agent_workflows/artifact_meta.py`, `tests/test_records_root_resolver_alignment.py`).
5. Yes - routing records-root incorrectly across all 24 `artifact_meta` entry points could silently read or write the wrong repository or `AW_HOME` records tree, break configured `home`/`companion`/`clean-delta` checkouts, or create untracked `.aw/state/` inside a clean target repository.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/artifact_meta.py` (all 24 `ctx = project_context or _proj_ctx.resolve_project_context()` and `Path(ctx.logical_roots["records"])` sites L6672-9909, `_scan_repo_root` L4516-4526, `_meta_state_root` L4528-4570, `open_cache` L3410-3475, `_require_schema` L5562-5591, `legacy_context` L9242-9284, `_git_target_root` L9405-9452), `agent_workflows/project_context.py` (`_find_git_root` L469-486, `find_project_root` L598-635, `_stored_physical_classes` L1377-1480, `project_records_dir` L1514-1522, `_resolve_project_context_uncached` L2167-2265), `agent_workflows/project_schema.py` (`PrecedenceLevel` L438-447), `agent_workflows/meta_cli.py` (`meta_context` L74-84), `agent_workflows/migrations/chain.py` (`require_current_schema` L350-377), `tests/test_records_root_accessor.py` (`test_bare_unconfigured_repo_parity` L430-494, `test_home_records_direct_project_context_query_uses_aw_home_state` L929-968, `test_legacy_and_meta_context_state_parity` L970-1080), `tests/test_project_context.py` (`test_all_six_precedence_levels` L135), `tests/test_checkup_legacy_state_routing.py` (`test_tracked_and_unconfigured_controls_keep_in_repo_state` L277), `aw find --help`, commit `fc53965ef`, backlog `34raq-qis62` (`graduated`), and Set `fixresolverbar` siblings (`91guv-nup95`, `59zes-cix36`, `20sah-nas68`). Fixed broken `aw find -p` flag (`PR-001`), nonexistent test function citation, and backlog status wording (`PR-004`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`), `scope_paths` (both declared paths match planned work), `item_dependencies` (`none`, matching orchestrator `91guv-nup95` Order 01 and carrier references to `59zes-cix36` Order 02 and `20sah-nas68` Order 03), `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), runtime-demonstration reachability (fixed `aw find -p` -> `aw find all --paths` and committed bare git fixture for `read_at(..., "HEAD")` under `PR-001`, tightened `V-02` grep check under `PR-004`), and execution contract in `## Approval and execution gate` (fixed unconditional `aw ipd finalize` wording to conditional runner/executor ownership under `PR-002`).

### Step R3

- Checked: Fail-safe `_meta_records_root` allowlist (`PR-003`) ensuring explicit flags, stored `project.json`/`local.json` placements, `clean-delta`, synthetic contexts, and unrecognized provenance values keep `logical_roots["records"]` unchanged; preservation of clean-target state isolation (`_meta_state_root` creates no `.aw/state/` inside clean `home`-backed repositories); alignment of `check_staged_log_append` (append-only pre-commit gate) onto the bare repository's actual `.aw/records/meta/` tree; and zero secrets, credentials, or external network paths touched.

### Step R4

- Checked: Exact 24/24 coverage of every `ctx = project_context or _proj_ctx.resolve_project_context()` entry point in `agent_workflows/artifact_meta.py`, parity between `_meta_records_root` and `project_context._stored_physical_classes` across all six `PrecedenceLevel` values, `legacy_context` `state_root` override preservation when `records_res.is_relative_to(root)` (automatically inherited by `meta_cli.meta_context`), `_default_meta_context` root discovery fallback chain (`find_project_root` -> `Path(_find_git_root)` -> `Path.cwd().resolve()`), `open_cache` `records_root` mismatch rebuild safety, P16 behavioral tests without source-text inspection, right-sizing (4 focused E-items, 2 `scope_paths`), and truthful `## Spec / documentation sync` (`legacy_context` docstring in E-01, `CHANGELOG.md` owned by Set Order 03 `20sah-nas68`).

### Step S5

- Checked: Pre-existing resolved open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in spec `22moq-row81` Section 7, `_meta_state_root`, `_stored_physical_classes`, and `test_bare_unconfigured_repo_parity`) and all four findings (`PR-001`..`PR-004`, all `Low` overall Remediation Risk and fixed in place). Recorded two reversible review decisions (`D-1`, `D-2`) in `### Decisions`. Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R2 Executability | `aw find --help` (`-p, --priority PRIORITY`, `--paths`), `CHANGELOG.md:42`, `agent_workflows/artifact_meta.py:8774-8778` (`read_at`), plan `E-03` item 1 (`L79`) | `E-03` item 1 instructed comparing `artifact_meta` results against `aw find -p`, which fails with an argument error because `-p` on `aw find` is `-p/--priority PRIORITY` (the bare-paths flag is `--paths`), and omitted stating that the bare repository fixture must be a git repository with committed `.aw/records/` for `read_at(..., "HEAD")` to return `kind="ok"`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` item 1 to specify a bare git repository with committed `.aw/records/`, `read_at` at `"HEAD"`, and `aw find all --paths` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability / S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36`, plan `E-02` (`L70`), `## Approval and execution gate` (`L191`) | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd finalize 76xes-jum50 ... --apply` instead of stating conditional runner/executor finalize ownership, and `E-02` and the gate used legacy `Status: approved` and `- Scope-Paths:` / `Scope-Paths` labels. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded `## Approval and execution gate` to state conditional runner/executor finalize ownership (`aw oc run`/`aw agy run` owns `aw ipd finalize`; direct executor runs it only standalone, never hand `git mv`) and normalized `status: approved` and `scope_paths` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness / R3 Safety | `agent_workflows/project_schema.py:438-447` (`PrecedenceLevel`), `agent_workflows/project_context.py:469-486,1462-1479` (`_find_git_root`, `_stored_physical_classes`), plan `E-01` (`L27-30`), `## Proposed changes` flowchart (`L122-124`) | `_meta_records_root` in `E-01` used a blocklist (`if rec_src in stored/explicit: keep; else: override to target_repo/.aw/records`), which would mistakenly override `logical_roots["records"]` if `rec_src` were `None` or an unrecognized provenance string, and `_default_meta_context` did not note wrapping `_find_git_root`'s `Optional[str]` in `Path(...)` for clean typing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Switched `_meta_records_root` in `E-01` (and the `## Proposed changes` flowchart per technical writing requirement 12(d)) to a fail-safe positive allowlist overriding only `rec_src in ("builtin_defaults", "global_defaults", "named_global_profile")` when `delivery_mode != "clean-delta"`, and noted wrapping `_find_git_root` in `Path(...)` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P / R1 References / R2 Consistency | `tests/test_records_root_accessor.py:929` (`test_home_records_direct_project_context_query_uses_aw_home_state`), `aw show 34raq-qis62`, plan `## Goal` (`L12`), `## Project conventions discovered` (`L97`), `V-02` (`L174`) | `## Project conventions discovered` cited nonexistent `tests/test_records_root_accessor.py::test_direct_project_context_query_uses_aw_home_state_not_target`, `## Goal` called graduated backlog `34raq-qis62` "open", and `V-02` verified only zero remaining `resolve_project_context()` calls without checking zero remaining direct `Path(ctx.logical_roots["records"])` reads outside the three root-resolution helpers. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed the test symbol citation to `test_home_records_direct_project_context_query_uses_aw_home_state`, updated `34raq-qis62` to "graduated", and added the `Path(ctx.logical_roots["records"])` grep check to `V-02` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `_meta_records_root` decide whether to override `logical_roots["records"]` using a blocklist of stored sources or an allowlist of unconfigured default/profile sources? | Use a fail-safe positive allowlist: override to `Path(target_repo) / ".aw" / "records"` only when `rec_src in ("builtin_defaults", "global_defaults", "named_global_profile")` and `delivery_mode != "clean-delta"`; otherwise return `records` unchanged. | Using a blocklist (`if rec_src in ("explicit_flags", "machine_local_binding", "project_durable_config"): keep; else: override`), which fails open on `None` or future provenance levels. | `agent_workflows/project_schema.py:438-447`, `agent_workflows/project_context.py:1462-1479`. | yes |
| D-2 | Which `aw find` invocation should `E-03` item 1 use to verify bare-repository parity with `artifact_meta`? | Use `aw find all --paths`. | Keeping `aw find -p` (fails with `argument -p/--priority: expected one argument`) or switching to an internal Python helper instead of the CLI verb named in backlog `34raq-qis62`. | `aw find --help`, `CHANGELOG.md:42`, backlog `34raq-qis62`. | yes |

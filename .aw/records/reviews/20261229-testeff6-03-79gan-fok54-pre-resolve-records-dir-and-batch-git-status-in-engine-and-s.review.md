---
subject: 79gan-fok54
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/79gan-fok54.jsonl; use aw show 79gan-fok54; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 79gan-fok54

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff6-03-79gan-fok54-pre-resolve-records-dir-and-batch-git-status-in-engine-and-s.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 55 checks. All four findings (`PR-001` through `PR-004`) were fixed in place with zero remaining open questions and no `scope_paths` or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` item 3, `E-02` item 1, `## Proposed changes` item 2 | Cached `VER.resolve_version` only when `Path(repo_root).resolve() == REPO_ROOT.resolve()` and `version_file is None`, using unimported `VER` | Imported `agent_workflows.versioning`, keyed cache by resolved `(repo_root, version_file)` over `{REPO_ROOT, REPO_ROOT / ".aw" / "system", SOURCE_WORKFLOWS}` with `None` or static `VERSION` paths so `engine.read_version(SOURCE_WORKFLOWS)` hits the cache | Technical writing Requirements 5, 6, and `PR-001` |
| `E-01` item 3, `## Proposed changes` diagram and item 1 | Named non-existent `_write_readme_if_missing` and omitted `create_setup_artifacts` sub-callers | Replaced `_write_readme_if_missing` with `_create_if_absent`, `migrate_local_lanes_to_untracked`, and `_lane_bases`, and resolved `records_dir` once after `migrate_legacy_layout` and `migrate_root_state_records` | Technical writing Requirements 4, 5, 12(d)-(e), and `PR-002` |
| `E-01` item 4, `## Proposed changes` diagram and item 1 | Folded `AW_GITIGNORE_PATH` into `_all_candidates` without widening the outer `files_to_commit or extra_normalized` guard or specifying non-zero `_probe.returncode` handling | Added `_check_aw_gi`, widened the outer guard to `if use_git and (files_to_commit or extra_normalized or _check_aw_gi):`, restricted adding `AW_GITIGNORE_PATH` to `_probe.returncode == 0`, and aligned the Mermaid diagram | Technical writing Requirements 5, 12(d)-(e), and `PR-003` |
| `E-01` item 1, `E-03`, `## Proposed changes` item 3, `## Required tests / validation`, `V-01`, `V-02` | Omitted `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, and `tests/test_agent_commit_identity.py`, omitted `--durations=0`, and committed before running `mypy` and `pytest` | Added the three commit regression suites, added `--durations=0` and `>= 0.5s` call-duration reporting, and reordered `E-03` to verify `mypy` and tests before `aw commit` and post-commit mutation probes | Technical writing Requirements 3, 6, and `PR-004` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: modifies shared installer engine functions (`agent_workflows/engine.py::_records_member_destination`, `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `create_setup_artifacts`, `_create_if_absent`, `migrate_local_lanes_to_untracked`, `_lane_bases`, `_install_into_repo_impl`, and `prompt_and_run_commit`) relied upon by `aw install`, `aw setup`, and library callers.
2. Yes: modifies `agent_workflows/engine.py::prompt_and_run_commit` (git status inspection and path-scoped commit path selection for `.aw/.gitignore` and framework sync commits).
3. Moderate: 3 E-items in 3 task groups touching 2 files (`agent_workflows/engine.py`, `tests/test_installer.py`), Order 03 of 7-child Set `testeff6` (`61juv-poc94`).
4. Yes: `scope_paths` explicitly declares both modified files (`agent_workflows/engine.py`, `tests/test_installer.py`) and is strictly disjoint from all parallel siblings in Set `testeff6`.
5. Yes: an un-widened outer guard in `prompt_and_run_commit` silently drops `.aw/.gitignore`-only backfill commits, and a wrong `records_dir_override` breaks companion/home record placement.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `79gan-fok54` (0 unresolved across 55 citations), `agent_workflows/engine.py::read_version`, `_records_member_destination`, `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `create_setup_artifacts`, `_create_if_absent`, `migrate_local_lanes_to_untracked`, `_lane_bases`, `_install_into_repo_impl`, `install_into_repo`, `prompt_and_run_commit`, and `_parse_porcelain_z_statuses`; `agent_workflows/project_context.py::project_records_dir`; `agent_workflows/versioning.py::resolve_version`; `tests/support.py::SOURCE_WORKFLOWS`; `tests/test_installer.py` (all 35 test classes, local `VER` imports, `VersionResolutionTests`); `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, and `tests/test_agent_commit_identity.py`; `tools/mutation_probe.py::probe`; backlog `24hat-yih93`, orchestrator `61juv-poc94`, and sibling `50kiw-pah77`.
- Verified `engine.read_version(source_root)` calls `_VERSIONING.resolve_version(source_root, version_file=_nested_bundle_version_path(source_root))` with `SOURCE_WORKFLOWS` and a concrete `VERSION` path (never `REPO_ROOT` with `version_file=None`); verified `_write_readme_if_missing` does not exist in `engine.py`; verified `prompt_and_run_commit` guards its batched `git status` probe with `if use_git and (files_to_commit or extra_normalized):`.

### Step R2

- Checked: `E-01`..`E-03` and `V-01`..`V-03` 1:1 bijection, `scope_paths`, `item_dependencies` (`none`), `## Approval and execution gate` (execution contract, non-stopping scope fence, conditional runner/executor `aw ipd finalize`), `## Deferred / out of scope` carrier (`50kiw-pah77`, live pending plan), mutation probe targets (`agent_workflows/engine.py::install_into_repo --op return-none` and `agent_workflows/engine.py::prompt_and_run_commit --op raise`), and runtime-demonstration reachability.
- Fixed the non-existent helper name (`PR-002`), widened the `prompt_and_run_commit` probe guard (`PR-003`), fixed the `resolve_version` cache predicate (`PR-001`), added dedicated commit test suites and `--durations=0`, and reordered `E-03` to verify before committing (`PR-004`).

### Step R3

- Checked: `agent_workflows/engine.py::prompt_and_run_commit` path-scoped commit integrity, untracked `.aw/.gitignore` staging via `_git_add_optional_batch`, fail-safe behavior on non-zero `git status` exit, and companion/home records placement containment under `_records_member_destination`.
- Confirmed `migrate_legacy_layout` and `migrate_root_state_records` run before `records_dir` pre-resolution and no subsequent README or setup helper mutates `.aw/config/project.json` or `.aw/config/local.json`; confirmed `prompt_and_run_commit` never widens commit paths beyond installer targets and fails safe on non-zero `git status` returncode.

### Step R4

- Checked: correctness, data integrity, architecture reuse (reusing `project_records_dir` and `_parse_porcelain_z_statuses`), anti-regression coverage (`tests/test_cli.py`, `tests/test_versioning.py`, `tests/test_record_placement.py`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_agent_commit_identity.py`, `tests/test_installer.py`), KISS, right-sizing (3 focused E-items across 2 files), and `## Spec / documentation sync` truthfulness (confirmed internal-only optimization with no CLI, output, spec, or user-doc changes).

### Step R5

- Checked: all eight reviewer personas against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas` (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder).
- Confirmed all 35 test classes in `tests/test_installer.py` remain intact with zero deleted tests, rows, or assertions, version-resolution classes stay completely uncached, and both post-commit mutation probes verify defect detection.

### Step R6

- Checked: conceptual density and decomposition across `E-01`..`E-03` and 2 `scope_paths`.
- Split-Recommended: no
- Rationale: `E-01` (`agent_workflows/engine.py`), `E-02` (`tests/test_installer.py`), and `E-03` (verify, commit, and mutation probes) isolate one production module, one test module, and one verification pass sharing a single baseline; splitting would fragment a cohesive 2-file plan without reducing risk.

### Step R7

- Checked: orchestrator `61juv-poc94` and sibling plans `68saj-yaw69`, `67cif-cos34`, `80zub-qub21`, `15ved-bug88`, `41nuc-cuk50`, and `50kiw-pah77` via `.aw/records/meta/*.jsonl`.
- Confirmed strictly disjoint `scope_paths` across parallel Orders 01 through 06, confirmed Order 07 (`50kiw-pah77`) depends on `executed:79gan-fok54` and owns `tests/slow_allowlist.txt` pruning (`Carrier: 50kiw-pah77`), and confirmed `blocks_release: next` and `from_backlog: 24hat-yih93` match Set `testeff6` conventions.

### Step S5

- Checked: open-question three-way sort under `.aw/system/workflows/askme/askme.md` and disguised prose preconditions (`IPD-Q502`).
- All four findings have Low overall remediation risk and deterministic codebase-grounded fixes; zero blocking or non-blocking human decisions remain.

### Pass 2

- Checked: re-read revised `.aw/records/plans/pending/20261229-testeff6-03-79gan-fok54-pre-resolve-records-dir-and-batch-git-status-in-engine-and-s.ipd.md` end-to-end after applying `PR-001` through `PR-004` fixes.
- Confirmed `## Goal`, `E-01`..`E-03`, `## Proposed changes` (including Mermaid diagram), `## Required tests / validation`, and `V-01`..`V-03` are mutually consistent, all checkboxes remain unchecked with `pending` states, `aw ipd lint --phase review-finalize --agent` passes cleanly, and `aw check citations` passes with 0 unresolved citations.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1/R4.A Version Cache Predicate & Import | `.aw/records/plans/pending/20261229-testeff6-03-79gan-fok54-pre-resolve-records-dir-and-batch-git-status-in-engine-and-s.ipd.md:39` (`E-02` step 1), `agent_workflows/engine.py::read_version`, `agent_workflows/versioning.py::resolve_version`, `tests/support.py::SOURCE_WORKFLOWS`, `tests/test_installer.py` | `E-02` step 1 cached `VER.resolve_version` only when `Path(repo_root).resolve() == REPO_ROOT.resolve()` and `version_file is None`, and assumed a module-level `VER` alias; however `engine.read_version` calls `_VERSIONING.resolve_version(source_root, version_file=_nested_bundle_version_path(source_root))` with `SOURCE_WORKFLOWS` and a concrete `VERSION` path, so the predicate matched zero `engine.read_version(SOURCE_WORKFLOWS)` calls and `VER` is not a module global in `tests/test_installer.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` item 3, `E-02` step 1, and `## Proposed changes` item 2 so the autouse pytest fixture imports `agent_workflows.versioning`, patches `versioning.resolve_version` via `monkeypatch`, and caches resolved `(repo_root, version_file)` pairs strictly within `{REPO_ROOT, REPO_ROOT / ".aw" / "system", SOURCE_WORKFLOWS}` and `{None, REPO_ROOT / ".aw" / "system" / "VERSION", REPO_ROOT / ".agents" / "workflows" / "VERSION"}`, bypassing the four version-testing classes via `request.cls`. Recommendation strength: strong. |
| PR-002 | HIGH | IN-SCOPE | R1/R2.G Non-Existent Symbol & Missing Callers | `.aw/records/plans/pending/20261229-testeff6-03-79gan-fok54-pre-resolve-records-dir-and-batch-git-status-in-engine-and-s.ipd.md:29` (`E-01` step 3), `agent_workflows/engine.py::_create_if_absent`, `agent_workflows/engine.py::create_setup_artifacts`, `agent_workflows/engine.py::migrate_local_lanes_to_untracked`, `agent_workflows/engine.py::_lane_bases` | `E-01` step 3 referenced a non-existent helper `_write_readme_if_missing` in `agent_workflows/engine.py` while omitting `_create_if_absent`, `migrate_local_lanes_to_untracked`, and `_lane_bases`, which invoke `_records_member_destination` inside `create_setup_artifacts`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `_write_readme_if_missing` in `E-01` step 3 and `## Proposed changes` with `_create_if_absent`, `migrate_local_lanes_to_untracked`, and `_lane_bases`, and specified resolving `records_dir` once after `migrate_legacy_layout` and `migrate_root_state_records`. Recommendation strength: strong. |
| PR-003 | HIGH | IN-SCOPE | R2.G/R4.A Batched `git status` Guard in `prompt_and_run_commit` | `.aw/records/plans/pending/20261229-testeff6-03-79gan-fok54-pre-resolve-records-dir-and-batch-git-status-in-engine-and-s.ipd.md:30` (`E-01` step 4), `agent_workflows/engine.py::prompt_and_run_commit` | Removing the standalone `.aw/.gitignore` status subprocess without widening the outer `if use_git and (files_to_commit or extra_normalized):` guard skips the batched `git status` probe whenever `.aw/.gitignore` is the only changed path on disk (breaking D85 backfill commits); `E-01` step 4 also omitted the non-zero `_probe.returncode` fail-safe rule. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` step 4 and the Mermaid diagram in `## Proposed changes` to compute `_check_aw_gi`, widen the outer guard to `if use_git and (files_to_commit or extra_normalized or _check_aw_gi):`, add `AW_GITIGNORE_PATH` only when `_probe.returncode == 0` and present in `_changed`, and preserve fail-safe no-add behavior on non-zero returncode. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2.G/R4.E Commit Regression Suites, Timing Metrics & Commit Order | `.aw/records/plans/pending/20261229-testeff6-03-79gan-fok54-pre-resolve-records-dir-and-batch-git-status-in-engine-and-s.ipd.md:27,48,125,130`, `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_agent_commit_identity.py`, `.aw/records/backlog/graduated/20261227-testeff5-01-24hat-yih93-wave6-thorough-suite-speedup.backlog.md` | `E-03` and `V-01` omitted the three dedicated `prompt_and_run_commit` test suites (`tests/test_install_commit.py`, `tests/test_install_report_truth.py`, `tests/test_agent_commit_identity.py`); `E-01` step 1, `E-03`, and `V-02` omitted `--durations=0` and `>= 0.5s` call-duration totals tracked by `24hat-yih93` and Order 07 (`50kiw-pah77`); and `E-03` committed edits before running `mypy` and `pytest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_install_commit.py`, `tests/test_install_report_truth.py`, and `tests/test_agent_commit_identity.py` to `E-03`, `## Required tests / validation`, and `V-01`; added `--durations=0` and `>= 0.5s` call-duration recording to `E-01` step 1, `E-03`, `## Proposed changes`, `## Required tests / validation`, and `V-02`; and reordered `E-03` to verify `mypy` and test suites before `aw commit` and post-commit mutation probes. Recommendation strength: strong. |

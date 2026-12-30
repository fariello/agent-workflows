---
subject: 16noj-qer52
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/16noj-qer52.jsonl; use aw show 16noj-qer52; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 16noj-qer52

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff7-01-16noj-qer52-memoize-manifest-hash-content-walk-optimize-engine-collect-t.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 66 checks. Five findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `MEDIUM`, `PR-004` `MEDIUM`, `PR-005` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` item 3, `E-03`, `## Findings` `F-03`, `## Proposed changes` item 3 & diagram | Told executor to migrate seven `InstallerEndToEndTests` methods to `_copy_installed_engine_repo` (six already use `self._installed_repo()`, and `test_diff_mode` asserts an uninstalled repo) and pass `copy_function=shutil.copy` to `shutil.copytree` (all 8 calls already do) | Replaced with making `InstallerEndToEndTests` repo setup lazy so the 8 methods that replace `self.repo` or use `sub_repo`s skip eager `init_repo(...)`, explicitly keeping `test_diff_mode` on an uninstalled repo, and added behavioral regression test (c) for coalesced optional `git add` staging | Fixed stale/breaking instructions and aligned `E-03` with `V-02` (`PR-001`, `PR-004`, `PR-005`) |
| `E-02` item 1 | Omitted `prune_stale(..., sys_dir_override=None)`, top-level `skills_dir` `filenames` check against `_is_framework_owned_skill_path`, `manifest_skill_dirs` extraction, and `os.path.isfile` broken-symlink parity | Made `prune_stale`'s optional `sys_dir_override`, exact `is_ignored_source_path` directory pruning, top-level `skills_dir` file/dir checks, and `os.path.isfile` parity explicit | Prevented prune regressions on manifest-tracked skills and symlinks (`PR-003`) |
| `E-02` item 2, `## Findings` `F-02`, `## Proposed changes` item 2 | Listed `migrate_local_lanes_to_untracked` (which does not call optional git add), omitted `ensure_quickstarts`, and omitted `ensure_inbox_readme`'s return-value branch and flush-before-`git_run` ordering | Replaced `migrate_local_lanes_to_untracked` with `ensure_quickstarts`, preserved `ensure_inbox_readme`'s `if not git_add_optional(...)` branch, and required deduplication plus flush before non-`add` `git_run` and `_flush_deferred_git_adds` | Fixed inaccurate helper list and prevented ignored-path regression (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: internal memoization of `agent_workflows/manifest.py::hash_content`, internal `os.walk` traversal with backward-compatible optional `sys_dir_override`, internal optional `git add` batching inside `_install_into_repo_impl`, and test-fixture optimization in `tests/test_installer.py` (no spec, CLI, output format, or file format changes).
2. No: touches none of the seven guarded security/isolation modules (`leak_sanitizer`, `local_leaks`, `git_commit_helper`, `commit_lock`, `lane_containment`, `egress_policy`, `host_sandbox_profile`), though it optimizes optional git-staging helpers in `agent_workflows/engine.py`.
3. No: 4 `E-*` items across 3 task groups touching 3 files (`manifest.py`, `engine.py`, `test_installer.py`).
4. Yes: `scope_paths` explicitly declares all 3 files in `.aw/records/meta/16noj-qer52.jsonl` (inspected via `aw show 16noj-qer52`).
5. Yes: an error in `collect_target_framework_files` directory pruning or optional `git add` coalescing could silently skip stale framework files, mishandle symlinks, or break gitignore-tolerant staging. Rated `standard` to run full R1, R2, R3, and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `16noj-qer52` (0 unresolved across 66 citations pre-edit), `.aw/records/meta/16noj-qer52.jsonl` (`from_backlog: 46fuz-mey44`, `item_dependencies: none`, 3 `scope_paths`), Set `testeff7` orchestrator `42tus-fij77`, `agent_workflows/manifest.py` (`normalize_for_hash`, `hash_content`), `agent_workflows/engine.py` (`is_ignored_source_path`, `_is_framework_owned_skill_path`, `collect_target_framework_files`, `prune_stale`, `_batch_git_adds`, `_flush_deferred_git_adds`, `git_run`, `git_add_optional`, `_git_add_optional_batch`, `ensure_workflow_artifacts_readme`, `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `ensure_inbox_readme`, `ensure_quickstarts`, `create_setup_artifacts`, `migrate_local_lanes_to_untracked`, `_install_into_repo_impl`), and `tests/test_installer.py` (`_copy_installed_engine_repo`, all 8 `shutil.copytree` calls, and all methods in `InstallerEndToEndTests`).
- Caught major factual errors in `E-03` (`PR-001`: 6 of 7 methods already call `self._installed_repo()`, `test_diff_mode` requires an uninstalled repo, and all 8 `shutil.copytree` calls already pass `copy_function=shutil.copy`) and `E-02` (`PR-002`: `migrate_local_lanes_to_untracked` does not call optional git add, `ensure_quickstarts` does, and `ensure_inbox_readme` branches on `git_add_optional`'s bool return).

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-04` <-> `V-01..V-04`), `scope_paths` (3 files), `item_dependencies: none`, execution contract in `## Approval and execution gate` (all 5 elements conformant including 2026-09-01 scope-fence wording and conditional `AW_EXECUTION_ROLE=worker` finalize rule), `IPD-Q502` (zero disguised human preconditions), and concrete non-vacuous `V-01`..`V-04` evidence demands including two post-commit `tools/mutation_probe.py` checks.
- Aligned `E-03` item 2 with `V-02` by adding a behavioral regression test for coalesced optional `git add` staging (`PR-004`).

### Step R3

- Checked: full security and privacy rubric (`R3`).
- Verified `manifest.hash_content` LRU cache (`maxsize=2048`) is bounded in memory and hashes only file content strings, `collect_target_framework_files` uses `os.walk(..., followlinks=False)` so symlink loops/escapes cannot be traversed, and optional `git add` coalescing preserves `git check-ignore` / ignored-path safety and never stages ignored files or uses `git add -A`.

### Step R4

- Checked: engineering rubric (A correctness/ordering, C architecture/reuse, D anti-regression/invariants, E testing/verification, F KISS/principles, right-sizing, and `## Spec / documentation sync`).
- Hardened `E-02` item 1 (`PR-003`) for exact `os.walk` parity with `rglob("*")` on top-level `skills_dir` manifest-tracked files, `manifest_skill_dirs`, `is_ignored_source_path`, and broken symlinks.
- Confirmed right-sizing (4 `E-*` items, 3 task groups, 3 `scope_paths`), zero code-pinning tests, and truthful `## Spec / documentation sync` (`N/A`: internal optimization only).

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all five findings (`PR-001`..`PR-005`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), the sole deferred row carries live pending carrier `57vex-wix23`, and all five findings are `FIXED` in place with zero autonomous judgement calls needing a `### Decisions` section.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1/References & R2/Executability | `tests/test_installer.py::InstallerEndToEndTests:1222-1605`, `tests/test_installer.py:325, 372, 415, 478, 1843, 2098, 3148, 3478` | `E-03` items 1 and 2 instructed migrating seven `InstallerEndToEndTests` methods to `_copy_installed_engine_repo` and adding `copy_function=shutil.copy` to remaining `shutil.copytree` calls, whereas six of the seven methods ALREADY call `self._installed_repo()`, the seventh (`test_diff_mode:1357-1361`) asserts an uninstalled repo and would fail if seeded from `_copy_installed_engine_repo`, and all 8 `shutil.copytree` calls already pass `copy_function=shutil.copy`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `E-03` items 1-2 (and aligned `## Goal`, `## Findings` `F-03`, and `## Proposed changes`) with making `InstallerEndToEndTests` fresh-repo setup lazy so the 8 methods replacing `self.repo` or building `sub_repo`s skip eager `init_repo(...)` in `setUp()`, explicitly keeping `test_diff_mode` on an uninstalled repo. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1/References & R4/Correctness | `agent_workflows/engine.py::ensure_inbox_readme:8998-9002`, `ensure_quickstarts:9034`, `migrate_local_lanes_to_untracked:9614-9675`, `_install_into_repo_impl:9986-10053` | `E-02` item 2 listed `migrate_local_lanes_to_untracked` (which does not call optional git add), omitted `ensure_quickstarts` (which calls `_git_add_optional_batch` at L9034), and did not protect `ensure_inbox_readme`'s return-value branch (`if not git_add_optional(...)`) or require flushing deferred optional adds before non-`add` `git_run` calls. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 2, `## Findings` `F-02`, and `## Proposed changes` item 2 to replace `migrate_local_lanes_to_untracked` with `ensure_quickstarts`, keep `ensure_inbox_readme`'s return-value check intact, deduplicate paths, and flush before non-`add` `git_run` calls and `_flush_deferred_git_adds`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1/References & R4/Correctness | `agent_workflows/engine.py::is_ignored_source_path:302-318`, `_is_framework_owned_skill_path:3084-3112`, `collect_target_framework_files:3116-3189`, `prune_stale:3192-3225` | `E-02` item 1 did not specify adding optional `sys_dir_override: Optional[Path] = None` to `prune_stale`, did not specify checking top-level `skills_dir` `filenames` for manifest-tracked direct files alongside `manifest_skill_dirs` top-level `dirnames` pruning, and did not specify `os.path.isfile(...)` parity for broken symlinks. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made `prune_stale(..., sys_dir_override=None)`, exact `is_ignored_source_path` directory pruning, top-level `skills_dir` `filenames` and `manifest_skill_dirs` handling, and `os.path.isfile(...)` broken-symlink parity explicit in `E-02` item 1. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2/Executability & R4/Testing | `.aw/records/plans/pending/20261229-testeff7-01-16noj-qer52-memoize-manifest-hash-content-walk-optimize-engine-collect-t.ipd.md` `E-03`, `V-02` | `V-02` required behavioral evidence covering "batched optional git adds", but `E-03` only specified new regression tests for `hash_content` and `collect_target_framework_files`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added sub-item (c) to `E-03` item 2 covering coalesced optional `git add` staging, ignored-path tolerance, and monkeypatched `engine.git_add_optional` fallback. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | P/Proofread | `.aw/records/plans/pending/20261229-testeff7-01-16noj-qer52-memoize-manifest-hash-content-walk-optimize-engine-collect-t.ipd.md` `## Goal`, `## Proposed changes` Mermaid diagram | `## Goal`, `## Findings`, and the Mermaid flowchart needed synchronization with the revised `E-02` and `E-03` items (Technical writing Requirement 12(d)-(e)). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `## Findings`, `## Proposed changes`, and the Mermaid diagram to match the revised checklist text. Recommendation strength: medium. |

---
subject: 63kez-min57
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/63kez-min57.jsonl; use `aw show 63kez-min57`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 63kez-min57

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` step 1, `E-02` steps 2-3, `## Proposed changes (ordered, validatable)` item 1 | Left unspecified how `_resolve_system_destination_context` distinguishes an unresolved `home_trees` argument from one already resolved to `None` by `plan_uninstall` or `uninstall_repo` | Specified an explicit `home_trees_resolved: bool = False` flag (or `_UNSET` sentinel) passed as `home_trees_resolved=True` by `plan_uninstall` (after confirming `manifest_path.is_file()`) and `uninstall_repo` (after clean-delta worktree teardown, right before `plan_uninstall`), preserving `home_trees={}` fallback to `project_system_dir` | Prevents a duplicate `_clean_delta_home_trees` call on every standard in-tree uninstall and aligns E-01/E-02 with E-02's at-most-once expected outcome (`PR-002`) |
| `E-01` step 3, `E-03` step 1, `## Proposed changes (ordered, validatable)` diagram and item 1 | Used `os.path.islink(cur)` and `os.path.islink(dest)` without naming the relative sub-segments walked (`tail` vs `relative_posix`), omitted the `relative_posix == AW_SYSTEM_DIR` branch and full path-hygiene criteria in the diagram, and cached all non-symlink `cur` paths | Switched to fail-closed `os.lstat` checks walking `sub_parts[:-1]` top-down from `base` (early return on `FileNotFoundError`/`NotADirectoryError` without caching missing dirs; fallback on `S_ISLNK` or any other `OSError`; cache only verified `S_ISDIR` entries) and aligned the Mermaid flowchart to match E-01 step 3 | Eliminates fail-open `OSError` swallowing in `os.path.islink`, prevents caching non-existent paths in `verified_dirs`, and satisfies `technical-writing.md` Requirement 12(d)-(e) (`PR-001`, `PR-005`) |
| `E-03` step 2, `E-04` step 1, `## Required tests / validation`, `V-04` | Described symlinked-leaf uninstall outcome vaguely ("without deleting unrelated files outside `repo_root`") and relied solely on wall-time comparisons against Step-0 baselines | Clarified exact symlinked-leaf vs `side="target"` vs clean-delta `home_trees` uninstall expectations in `E-03` step 2 and added `cProfile` runtime call-count verification alongside warm end-to-end timings in `E-04` and `V-04` | Keeps `E-03` aligned with `agent_workflows/engine.py::uninstall_repo` out-of-tree `dest.unlink()` behavior and makes `E-04`/`V-04` verification resilient to host CPU-load noise (`PR-004`) |
| `V-01`, `V-02`, `V-03` | Used a collected test count bar (`strictly increased collected test count relative to pre-change baseline`) in `V-03` and cited test class names without marking them as non-binding pointers | Replaced the collected test count bar in `V-03` with additive behavioral coverage plus zero-deleted-tests and zero-code-pinning checks in `git diff tests/test_installer.py`, and framed existing test class names in `V-01`/`V-02` as non-binding pointers beside the behaviors pinned | Conforms to the re-derivation convention in `.aw/system/workflows/plan-review/steps/r2-executability.md` (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 63kez-min57`, `.aw/records/meta/63kez-min57.jsonl`, and `.aw/records/plans/pending/20261226-uninstperf-01-63kez-min57-pre-resolve-system-destination-context-in-uninstall-and-enab.ipd.md` (4 `E-*` items across 4 task groups, 2 `scope_paths`: `agent_workflows/engine.py`, `tests/test_installer.py`; child plan in singleton Set `uninstperf`, `from_backlog: 42gaw-xak57`, `blocks_release: next`, `work_kind: bug`, `item_dependencies: none`, no `.spec.md` edits).

1. No: keeps all public and private caller signatures (`plan_uninstall`, `uninstall_repo`, `write_file`, `_system_member_destination`) backward-compatible via optional keyword-only parameters and changes no specification, CLI flag, output format, or configuration key.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four execution items across one production module (`agent_workflows/engine.py`) and one test module (`tests/test_installer.py`).
4. Yes: `scope_paths` explicitly declares `agent_workflows/engine.py` and `tests/test_installer.py`.
5. Yes: `_system_member_destination` enforces symlink-containment classification (`is_in_tree`) consumed by `write_file` (git staging) and `uninstall_repo` (in-tree `git rm` vs out-of-tree `dest.unlink()`); a mistake in the fast-path symlink or boundary logic could misclassify symlinked paths during install or uninstall.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261226-uninstperf-01-63kez-min57-pre-resolve-system-destination-context-in-uninstall-and-enab.ipd.md` (0 unresolved across 66 checked pre-edit, and re-verified post-edit), `.aw/records/backlog/graduated/20261224-uninstperf-01-42gaw-xak57-plan-uninstall-and-uninstall-repo-re-resolve-proje.backlog.md`, `agent_workflows/engine.py` (`AW_SYSTEM_DIR`, `_clean_delta_home_trees`, `_system_member_destination`, `write_file`, `install_all`, `prune_stale`, `_diff_member_destination`, `run_rollback`, `plan_uninstall`, `uninstall_repo`, `emit_layout_artifacts`, `install_into_repo`, `_install_into_repo_impl`), `agent_workflows/project_context.py` (`_canonical_path`, `_is_safe_subpath`, `project_system_dir`), `agent_workflows/cli.py` (`_uninstall_dry_run_report`, `_run_uninstall`), `agent_workflows/placement_switch.py::retire_footprint`, and `tests/test_installer.py` (`InstallPreservationTests`, `UntrackedGitignoreInstallTests`, `UninstallApplyTests`) plus existence of all cited test suites (`tests/test_uninstall_layout_artifacts.py`, `tests/test_placement_switch_retire.py`, `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_cli.py`).
- All 66 citations resolve cleanly and match actual repository symbols, call paths, and behavior.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings) and `aw ipd lint --phase review-finalize --agent` (re-verified post-edit), E/V bijection (`E-01`..`E-04` to `V-01`..`V-04`), declared `scope_paths` (`agent_workflows/engine.py`, `tests/test_installer.py`), `item_dependencies: none`, runtime-demonstration reachability in `V-04` (`agent_workflows/cli.py::_run_uninstall` -> `agent_workflows/engine.py::uninstall_repo` -> `agent_workflows/engine.py::plan_uninstall`, plus `agent_workflows/engine.py::install_into_repo`), execution contract in `## Approval and execution gate` (open questions, scope fence wording without stop directive, honesty rule, path-scoped commit and never-push, conditional runner vs standalone finalize ownership), and re-derivation convention (`steps/r2-executability.md`).
- Identified and fixed `PR-003` (removed collected test count as a `V-03` bar and framed test class names in `V-01`/`V-02` as non-binding pointers beside behaviors pinned) and `PR-004` (clarified `E-03` step 2 uninstall symlink-leaf expectations and added `cProfile` resolution call-count verification in `E-04`/`V-04`).

### Step R3

- Checked: full security and privacy rubric against `agent_workflows/engine.py::_system_member_destination`, `agent_workflows/engine.py::write_file`, `agent_workflows/engine.py::plan_uninstall`, `agent_workflows/engine.py::uninstall_repo`, and `agent_workflows/project_context.py::_is_safe_subpath` (symlink leaf escape, symlink intermediate directory escape for existing and non-existent targets, `".."` / `"."` / empty / backslash / absolute paths, `side="target"` override mismatch, ancestor-`sys_dir` boundary re-entry, `os.path.islink` `OSError` swallowing, and isolated temporary `AW_HOME`/`XDG_CONFIG_HOME` verification).
- Identified and fixed `PR-001`: replaced `os.path.islink` (which catches `(OSError, ValueError, AttributeError)` in stdlib `posixpath.islink` and returns `False`, failing open on `PermissionError`/`ELOOP`) with fail-closed `os.lstat` checks that only treat `FileNotFoundError`/`NotADirectoryError` as absent non-symlink and fall back to `_is_safe_subpath(_canonical_path(dest), canon_root)` on any symlink or unexpected `OSError`, caching only verified `S_ISDIR` entries in `verified_dirs`.

### Step R4

- Checked: engineering rubric sections A (correctness/data integrity), C (architecture/operability), D (anti-regression/domain invariants), E (testing/verification), F (KISS/principles/UX), right-sizing and conceptual density (4 cohesive E-items across 2 files; no split warranted), and `## Spec / documentation sync` truthfulness (N/A verified: internal optimization and containment hardening with no CLI, schema, output format, or doc changes).
- Identified and fixed `PR-002` (explicit `home_trees_resolved` distinction so standard in-tree `plan_uninstall`/`uninstall_repo` calls do not invoke `_clean_delta_home_trees` twice, while preserving `home_trees={}` fallback to `project_system_dir`) and `PR-005` (diagram-to-text parity per `technical-writing.md` Requirement 12(d)-(e)).

### Step S5

- Checked: `## Open questions` (none), `## Approval and execution gate` (no disguised prose preconditions under `IPD-Q502`), `## Deferred / out of scope (with reason)` (single entry carries valid `Carrier-Declined:` rationale for low-volume callers), and every finding `PR-001`..`PR-005` (all fixed in place; zero findings left `OPEN` or `DEFERRED`; zero human decisions needed).

### Step S6

- Checked: post-edit sweep across the full revised plan confirming zero `E-*`/`V-*` additions or removals, unchanged `scope_paths` and `item_dependencies`, consistent terminology across checklist items, Mermaid diagram, `## Proposed changes`, `## Required tests / validation`, and `V-01`..`V-04`, and zero remaining ambiguities.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R3 Security / R4 Correctness | `agent_workflows/engine.py::_system_member_destination:2412`; plan `E-01` step 3 | E-01 step 3 used `os.path.islink` (which swallows `OSError` such as `PermissionError` or `ELOOP` and returns `False`), omitted explicit relative sub-segment selection (`tail` vs `relative_posix`), and cached non-existent paths in `verified_dirs`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` step 3, `E-03` step 1, and `## Proposed changes` to walk `sub_parts[:-1]` top-down with fail-closed `os.lstat` (returning immediately on `FileNotFoundError`/`NotADirectoryError` without caching missing dirs, falling back on `S_ISLNK` or any other `OSError`, and caching only `S_ISDIR` entries). |
| PR-002 | MEDIUM | IN-SCOPE | R4 Correctness / Architecture | `agent_workflows/engine.py::plan_uninstall:6659-6663`; `agent_workflows/engine.py::uninstall_repo:6747-6750`; `agent_workflows/engine.py::_clean_delta_home_trees:569`; plan `E-01` step 1, `E-02` steps 2-3 | `_resolve_system_destination_context` had no specified mechanism to distinguish an unresolved `home_trees` argument from `home_trees=None` already returned by `_clean_delta_home_trees` for standard in-tree installs, risking a duplicate `_clean_delta_home_trees` call that contradicted `E-02`'s at-most-once outcome. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified `home_trees_resolved: bool = False` (or `_UNSET` sentinel) in `E-01` step 1 and passed `home_trees_resolved=True` from `plan_uninstall` (after `manifest_path.is_file()`) and `uninstall_repo` (right before `plan_uninstall`), while preserving `home_trees={}` fallback to `project_system_dir`. |
| PR-003 | HIGH | IN-SCOPE | R2 Executability (Re-derivation convention) | `.aw/system/workflows/plan-review/steps/r2-executability.md`; plan `V-01`, `V-02`, `V-03` | `V-03` used a collected test count (`strictly increased collected test count relative to pre-change baseline`) as a validation bar, and `V-01`/`V-02` cited existing test class names without framing them as non-binding pointers beside the behaviors pinned. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-03` to demand 0 failures in `tests/test_installer.py` plus `git diff tests/test_installer.py` confirming additive behavioral coverage of every E-03 case with zero deleted tests/rows/assertions and zero code-pinning checks; updated `V-01` and `V-02` to state the pinned behaviors and mark class names as non-binding pointers. |
| PR-004 | MEDIUM | UNDER-SCOPE | R2 Executability / R4 Testing | `agent_workflows/engine.py::uninstall_repo:6822-6864`; plan `E-03` step 2, `E-04` step 1, `V-04` | `E-04`/`V-04` relied solely on wall-time comparison against Step-0 baselines (sensitive to host CPU load) without confirming eliminated per-entry resolution call counts, and `E-03` step 2's out-of-tree deletion wording omitted the exact symlinked-leaf vs clean-delta `home_trees` distinction in `uninstall_repo`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `E-03` step 2's three behavioral cases (symlinked leaf unlinks only the symlink while leaving external target intact or preserves drifted target; `side="target"` removes only in-tree targets; clean-delta `home_trees` removes unmodified out-of-tree system files) and added `cProfile` call-count checks alongside warm timings in `E-04`, `## Required tests / validation`, and `V-04`. |
| PR-005 | LOW | IN-SCOPE | P Proofreading (Technical Writing Req 12) | `.aw/system/workflows/technical-writing/technical-writing.md`; plan `## Proposed changes (ordered, validatable)` | The Mermaid flowchart omitted the `relative_posix == AW_SYSTEM_DIR` branch and compressed the path-hygiene gate to `"relative path without '..'"`, and needed alignment with fail-closed `os.lstat` checks from `PR-001`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated the Mermaid flowchart to match `E-01` step 3 directly (clean relative path gate, `AW_SYSTEM_DIR` exact-match return, top-down `os.lstat` walk with missing-path early return, `S_ISDIR` caching, and fail-closed fallback). |

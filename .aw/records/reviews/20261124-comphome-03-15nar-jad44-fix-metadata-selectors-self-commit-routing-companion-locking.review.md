---
subject: 15nar-jad44
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/15nar-jad44.jsonl; use aw show 15nar-jad44; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 15nar-jad44

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261125T045958Z-2935212`). The target plan `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md` was committed and clean on entry, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit `0`, `0` findings). The review statically read `agent_workflows/status_set.py` (`match_selector`, `_prepare_status_change`, `apply_status_change`, `_delegate_plan_executed_to_finalize`, `_offer_self_commit`, `run_set_command`), `agent_workflows/git_commit_helper.py` (`_normalize`, `offer_commit`), `agent_workflows/commit_lock.py` (`_runtime_dir`, `lock_path`, `commit_isolated`, `writer_lock`), `agent_workflows/ipd_lifecycle.py` (`acquire_finalize_lock`, `_resolve_staged_companion_lane_plan`, `_run_record_committed_paths`, `retire_orchestrator`, `finalize`, `_finalize_transaction`), `agent_workflows/selectors.py` (`resolve`), `agent_workflows/artifact_meta.py` (`load_legacy_artifact`, `_git_target_root`, `write_legacy`), orchestrator `12fed-fuf45`, and sibling plans `88tus-jaw51`, `79yok-goh99`, `80cix-juv94`, `16kuf-fet40`, and `75yov-gej68`. It found five `HIGH` and two `MEDIUM` findings (`PR-001..PR-007`), all fixed in place in the plan. No product code or tests were modified.

### Proofreading

#### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-01..E-05` | Single dense clauses per item; informal `mod.func` citations | Numbered sub-steps with canonical `agent_workflows/<mod>.py::<symbol>` citations | Technical Writing Standard Reqs 2, 4, 5, 9 and Check P Section 11.1 |
| `E-02` | "thread target repo allowlist/config context with `records_root = coord.path / 'records'` into `apply_status_change`" | Explicitly specifies adding optional `project_context` keyword parameter on `status_set.py::apply_status_change` and sorted canonical lock ordering | `apply_status_change` had no `project_context` parameter; deadlock-free ordering must be explicit |
| `## Proposed changes (ordered, validatable)` | Text list only, no diagram | Added self-commit/lock/finalize-routing Mermaid `flowchart TD` | Technical Writing Standard Req 12(a) and 12(b) |
| `## Approval and execution gate` | Two-sentence gate omitting honesty, fence, and lifecycle clauses | Full execution contract with scope-fence declaration, honesty rule, path-scoped commit, and conditional finalize ownership | Check R2 Rubric G and Check S7 |

#### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | All material ambiguities were resolved from repository evidence and recorded in `### Decisions`. | - | - | - |

### Step T

1. Yes; the plan adds an optional `project_context` parameter on `status_set.py::apply_status_change`, extends `selectors.py::resolve` (`MATCH_PATH`) to records-relative paths, changes `git_commit_helper.py::offer_commit` / `commit_lock.py::commit_isolated` out-of-repo refusal behavior, and defines canonical multi-repo lock ordering consumed by Order 06 (`75yov-gej68`).
2. Yes; it directly modifies `agent_workflows/git_commit_helper.py` and `agent_workflows/commit_lock.py` (explicit Tier-question-2 commit/isolation modules) plus `ipd_lifecycle.py` coordinator worktree finalization.
3. Moderate; `5` E-items in `5` task groups across `6` production modules and `2` test files (`- Size assessment: standard`).
4. Yes; `- Scope-Paths:` lists all 6 production modules, 2 test files, and the plan file itself.
5. Yes; defects in multi-repo locking, isolated commits, coordinator-worktree finalization, or `artifact_meta` writers can deadlock, corrupt indexes, commit out-of-repo paths, or bypass companion lane isolation.

AW-TIER: complex

### Step R1

- Checked: every module and symbol cited in the plan against the workspace tree:
  - `agent_workflows/status_set.py`: `match_selector` (lines 597-600 check only `Path(tok)` and `repo_root / tok`), `_prepare_status_change` (lines 1640-1656 compute `rel` against `repo_root` with raw-path fallback; lines 1697-1720 ignore `repo_root` when `record_owner_root` is `None`), `apply_status_change` (lines 2121-2274 have no `project_context` parameter and pass raw external paths to `post_relocation_citation_rewrite` at lines 2248-2274), `_delegate_plan_executed_to_finalize` (line 2492 calls `finalize` directly without `_resolve_staged_companion_lane_plan`), `_offer_self_commit` (lines 2573-2592 inspect only `paths[0]` via `record_owner_root`), `run_set_command` (lines 4261-4289 run `git status --porcelain` with `cwd=repo_root` on `orch.path`).
  - `agent_workflows/git_commit_helper.py`: `_normalize` (line 1032 silently keeps out-of-repo absolute paths), `offer_commit` (line 1133 accepts them).
  - `agent_workflows/commit_lock.py`: `_runtime_dir`/`lock_path` (lines 69-78 derive from `finalize_lock_path(repo_root)`), `commit_isolated` (lines 369-373 compute `repo_root / r` and `wt / r`, triggering `shutil.SameFileError` on absolute out-of-repo paths), `writer_lock` (line 798).
  - `agent_workflows/ipd_lifecycle.py`: `acquire_finalize_lock` (line 719), `_resolve_staged_companion_lane_plan` (line 2556; called only in CLI wrapper at line 6892, not inside `finalize`), `_run_record_committed_paths` (line 2898 hardcodes `checkout_control_root(repo_root) / "records" / "runs"`), `retire_orchestrator` (line 5604 locks only `repo_root`), `finalize` (line 5914 locks only `repo_root`), `_finalize_transaction` (line 6249 passes `repo_root` to `agent_commit_identity`; lines 6299-6308 pass `coord.path` as `repo_root` to `read_artifact_record` and `apply_status_change`).
  - `agent_workflows/selectors.py`: `resolve` (`MATCH_PATH` lines 1013-1025 probe only `{Path(tok), repo_root / tok}`).
  - `agent_workflows/artifact_meta.py`: `load_legacy_artifact` (line 3588 passes `_proj_ctx.record_git_root(records_root) or records_root` instead of `scan_repo` to `_core.global_id6s`), `_git_target_root` (line 8494 ignores `repo_root`), `write_legacy` (line 8550 tries `record_git_root` before `_core.repo_root_of`).

### Step R2

- Checked: E/V bijection (`5/5`: `E-01..E-05` map 1:1 to `V-01..V-05`, `- Highest E allocated: 5`), internal dependency graph (`E-01 -> {E-02, E-03}`, `{E-02, E-03, E-04} -> E-05`), `- Item-Dependencies: executed:88tus-jaw51`, `- Scope-Paths:` completeness (`8` work paths + IPD), V-item evidence concreteness and reachability (every `V-*` demands pytest, mypy, or `aw sanitize` output, reachable by construction), and `## Approval and execution gate`.
- Found missing execution-contract clauses (`PR-005`) and missing existing regression test suites / exact `V-01` file names (`PR-006`), both fixed in place.

### Step R3

- Checked: out-of-repo path rejection in `git_commit_helper.py::offer_commit` and `commit_lock.py::commit_isolated` before staging or allocating a worktree (`PR-001`), path-traversal and symlink-escape containment in `selectors.py` records-relative `MATCH_PATH` resolution (`PR-004`), and preserving target-repo leak allowlist enforcement during companion coordinator-worktree finalization (`PR-002`).

### Step R4

- Checked: deadlock prevention via deterministic sorted canonical lock order across `repo_root` and `tx_git_root` with reverse-order `try/finally` release (`PR-002`), single source of truth (P8: shared records-relative path helper between `selectors.py::resolve` and `status_set.py::match_selector`; single `_resolve_staged_companion_lane_plan` chokepoint inside `ipd_lifecycle.py::finalize`), `coord.path` git-move routing via `_git_target_root` during coordinator-worktree finalization (`PR-002`, `PR-004`), unversioned `~/.aw/` graceful skip in self-commit, dirty-tree check, and same-status `HEAD` probe (`PR-001`, `PR-003`), P16 behavioral-only testing, and substantiated `## Spec / documentation sync` (`PR-006`).

### Step R5

- Checked through all eight personas:
  - **QA / QC:** caught missing `project_context` parameter on `apply_status_change` (`PR-002`), missing `git_root is None` guard on same-status `HEAD` probe (`PR-003`), and `shutil.SameFileError` root cause in `commit_isolated` (`PR-001`).
  - **Testing and regression:** added all 5 existing core regression suites (`test_commit_lock.py`, `test_git_commit_helper.py`, `test_selector_resolver_matrix.py`, `test_selector_type_containment.py`, `test_status_set.py`) to `## Required tests / validation` (`PR-006`).
  - **UI / UX:** ensured unversioned `~/.aw/` `aw set --commit` skips silently without confusing git errors or prompts, and dirty companion orchestrator `NextAction` uses the companion git root (`PR-001`, `PR-003`).
  - **Architect:** specified deterministic lexicographic lock ordering to prevent cross-repo deadlocks (`PR-002`) and unified records-relative path resolution across `selectors.py` and `status_set.py` (`PR-004`).
  - **Software engineer:** verified `artifact_meta.py::_git_target_root` interaction with `coord.path` coordinator worktrees so `git mv` stages inside the worktree while allowlist/log-format checks read `repo_root` (`PR-002`, `PR-004`).
  - **Power user:** ensured custom non-sibling `--dir` companions, mixed-repo batches, and `plans/pending/...` / `records/plans/pending/...` selectors all work reliably (`PR-001`, `PR-003`, `PR-004`).
  - **Novice:** ensured `aw set --commit` and `aw ipd set executed` work transparently without manual git workarounds or silent lane bypasses (`PR-001`, `PR-002`).
  - **Stakeholder:** verified all nine `/assess-bugs` metadata/selector/locking/finalize defects are cleanly closed for downstream Order 06 (`75yov-gej68`).

### Step R6

- Checked: `5` E-items in `5` task groups across `8` work `- Scope-Paths:` entries (`- Size assessment: standard`; `0` `IPD-Z603` advisories). Cleanly scoped to one architectural layer. No split warranted.

### Step R7

- Checked: orchestrator `12fed-fuf45` and sibling plans `88tus-jaw51` (Order 01, prerequisite), `79yok-goh99` (Order 02), `80cix-juv94` (Order 04), `16kuf-fet40` (Order 05), and `75yov-gej68` (Order 06, declares `executed:15nar-jad44`). Zero production file overlap with parallel Orders 02, 04, and 05; Order 06 (`75yov-gej68`) builds cleanly on `15nar-jad44`'s `ipd_lifecycle.py` changes. Updated `## Deferred / out of scope` to name all five sibling carriers consistently.

### Step S5

- Checked: `## Open questions` is `None`. All seven review findings (`PR-001..PR-007`) have `Overall:Low` remediation risk and were fixed in place. Three autonomous review decisions (`D-1..D-3`) are recorded below; all three are `Reversible: yes`. No human decision or blocking open question remains.

### Pass 2

- Re-read the complete revised plan end to end after applying all edits (`PR-001..PR-007`), transitioned `- Status:` to `reviewed` via `aw ipd set reviewed 15nar-jad44`, and ran `aw ipd lint --phase review-finalize --agent`.
- Verified `5/5` E/V bijection, unchanged E/V IDs and checkbox states, `- Status: reviewed`, `- Readiness: go-pending-approval`, `- Review-Depth: complex`, newest-first `## Workflow history` entries, matching Mermaid diagram terms, zero em or en dashes, and zero `error` or `warning` diagnostics.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / R3 / R4 A | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md:35`; `agent_workflows/status_set.py::_offer_self_commit:2573`; `agent_workflows/git_commit_helper.py::_normalize:1032`, `offer_commit:1133`; `agent_workflows/commit_lock.py::commit_isolated:369` | `E-01` did not specify refusing out-of-repo absolute and `..` paths BEFORE staging/worktree allocation in `offer_commit` and `commit_isolated` (returning typed error outcomes with zero mutation), nor per-bucket repo-relative path conversion and clean silent return when all touched paths are unversioned `~/.aw/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Detailed exact containment refusal and multi-root bucketing rules in `E-01` and `V-01`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 A / R4 C | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md:42`; `agent_workflows/ipd_lifecycle.py::retire_orchestrator:5604`, `finalize:5914`, `_finalize_transaction:6249,6299,6307`; `agent_workflows/status_set.py::apply_status_change:2121` | `E-02` did not define the deterministic canonical lock order (deadlock risk on reverse acquisition) or partial-acquisition cleanup, and `status_set.py::apply_status_change` currently has no `project_context` or `records_root` parameter to receive target `repo_root` allowlist/config context while staging `git mv` inside `coord.path`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified lexicographically sorted canonical lock acquisition with reverse `try/finally` release, `_resolve_staged_companion_lane_plan` placement inside `finalize`, and optional `project_context` parameter on `apply_status_change` in `E-02` and `V-02`. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R1 / R4 A | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md:49`; `agent_workflows/status_set.py::_prepare_status_change:1640,1697`, `apply_status_change:2248`, `run_set_command:4261` | `E-03` did not specify skipping the same-status git `HEAD` probe when `record_git_root(rec.path)` is `None` (unversioned `~/.aw/`), computing `orch_rel` relative to `orch_git_root` for the dirty-tree check and `NextAction`, or falling back from `record_owner_root(rec.path)` to `repo_root` for custom-companion staleness. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made all three exact guards explicit in `E-03` and `V-03`. Recommendation strength: strong. |
| PR-004 | HIGH | IN-SCOPE | R1 / R3 / R4 A | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md:56`; `agent_workflows/selectors.py::resolve:1013`; `agent_workflows/status_set.py::match_selector:597`; `agent_workflows/artifact_meta.py::load_legacy_artifact:3588`, `_git_target_root:8494`, `write_legacy:8550` | `E-04` did not specify sharing one records-relative path helper between `selectors.py::resolve` and `status_set.py::match_selector` with strict containment under `project_records_dir(repo_root).resolve()` (refusing `..` and symlink escapes), nor covering `home` local-git and coordinator-worktree `record_git_root` in `_git_target_root`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified the shared containment-checked helper in `selectors.py`, `_git_target_root` handling for companion/`home` local-git/coordinator worktrees, and `scan_repo` fallback in `load_legacy_artifact` across `E-04` and `V-04`. Recommendation strength: strong. |
| PR-005 | HIGH | UNDER-SCOPE | R2 / S7 | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md:147` | Execution gate omitted mandatory contract clauses: resolved open-question status, scope-fence declaration (`--scope-reason`/`--scope-ack`), hard-MUST honesty rule (paste actual output), ban on `git add -A`/`-a`/bare, and conditional runner/executor finalize ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the complete execution contract to `## Approval and execution gate`. Recommendation strength: very strong. |
| PR-006 | MEDIUM | UNDER-SCOPE | R2 / R4 E / R7 | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md:94,104,110,122` | `## Required tests / validation` omitted existing core regression suites (`test_commit_lock.py`, `test_git_commit_helper.py`, `test_selector_resolver_matrix.py`, `test_selector_type_containment.py`, `test_status_set.py`), `V-01` omitted test file names, `## Deferred / out of scope` omitted four sibling carriers, and `## Spec / documentation sync` gave bare `N/A`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all 5 existing regression suites to `## Required tests / validation` and `V-01..V-05`, listed all five sibling carriers in `## Deferred / out of scope`, and substantiated `## Spec / documentation sync`. Recommendation strength: strong. |
| PR-007 | MEDIUM | IN-SCOPE | Check P / Tech Writing Req 12 | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md:86` | Plan changes 6 related modules and specifies a branched self-commit/lock/finalize flow with no Mermaid diagram (Technical Writing Standard Req 12(a)/(b)), used single dense sentences per E-item, and mixed non-canonical code citations. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a Mermaid `flowchart TD` matching plan terms, converted `E-01..E-05` into numbered sub-steps, and standardized `path::Symbol` citations. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | What canonical lock order should `ipd_lifecycle.py` use when `tx_git_root != repo_root`? | Sort distinct resolved lock roots lexicographically (`sorted({repo_root.resolve(), tx_git_root.resolve()}, key=lambda p: p.as_posix())`), acquire in order, release in reverse order | Fixed `repo_root` then `tx_git_root` without canonical sorting (could invert if two paths cross-reference) | `agent_workflows/commit_lock.py:76-78`, `798`; `agent_workflows/ipd_lifecycle.py:5604`, `5914` | yes |
| D-2 | How should `_finalize_transaction` pass target-repo allowlist/config context into `apply_status_change` while mutating `coord.path`? | Add optional `project_context: Any = None` keyword parameter to `status_set.py::apply_status_change` and pass `repo_root=repo_root` with a context pointing `records` to `coord.path / "records"` (or `coord.path / ".aw" / "records"`) | Keep passing `coord.path` as `repo_root` (loses target allowlist and log-format metadata); add separate `allowlist_root` and `log_format_root` args (fragments context) | `agent_workflows/ipd_lifecycle.py:6299-6309`; `agent_workflows/status_set.py:2121-2240`; `agent_workflows/artifact_meta.py:8494-8505` | yes |
| D-3 | Should `selectors.py::resolve` and `status_set.py::match_selector` share one containment-checked records-relative path helper? | Yes; define in `selectors.py` and reuse from `status_set.py::match_selector` | Duplicate path checks in both modules (violates P8 and risks divergence on `..`/symlink escapes) | `agent_workflows/selectors.py:1013-1025`; `agent_workflows/status_set.py:597-600`; `GUIDING_PRINCIPLES.md` P8 | yes |


## Round 2

This re-review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261204T051842Z-4142160`) after `15nar-jad44` was demoted from `approved` to `to-review` (`stale-review` after hundreds of commits, including commit `5079765c0` `m0001` metadata-v2 cutover on 2026-12-03 and `metastore` refactors across `status_set.py`, `artifact_meta.py`, `selectors.py`, `ipd_lifecycle.py`, `commit_lock.py`, and `git_commit_helper.py`). The target plan `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md` was committed and clean on entry, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit `0`, `0` errors, `0` warnings, `1` info `IPD-Z603` advisory on line 169). The review checked git history since 2026-11-24 on all 6 production modules, statically inspected every live symbol in `agent_workflows/status_set.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/commit_lock.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/selectors.py`, `agent_workflows/artifact_meta.py`, and `agent_workflows/record_placement.py`, verified pytest markers across all 8 validation test suites, and checked cross-plan alignment with Set `comphome` orchestrator `12fed-fuf45` and siblings `88tus-jaw51`, `79yok-goh99`, `80cix-juv94`, `16kuf-fet40`, and `75yov-gej68`. It found three `HIGH` and one `MEDIUM` findings (`PR-201..PR-204`), all fixed in place in the plan. No product code or tests were modified.

### Proofreading

#### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern`, `E-04`, `E-05`, `## Findings`, `## Proposed changes`, `V-04` | Instructed editing and testing `artifact_meta.py::write_legacy` and `artifact_meta.py::load_legacy_artifact` | Removed obsolete `write_legacy` and `load_legacy_artifact` sub-steps (deleted in commit `5079765c0` `m0001` cutover) and retained live `artifact_meta.py::_git_target_root` fix | PR-201 (prevent stopping on absent symbols during execution) |
| `## Concern`, `E-03` sub-step 1, `E-05`, `## Findings`, `V-03` | Scoped orchestrator dirty-tree check only to `orch.path` | Included post-`m0001` `orch_log` (`meta/<orch_id6>.jsonl`) relative to `orch_git_root.resolve()` in both `git status --porcelain` and `touched_paths` for self-commit | PR-202 (post-`m0001` companion `orch_log` dropped from dirty check and self-commit) |
| `## Concern`, `E-02` sub-step 3, `## Proposed changes`, `V-02` | Added `project_context` only to `apply_status_change` and cited legacy "log-format detection" | Threaded optional `project_context: Any = None` through both `apply_status_change` and `_prepare_status_change` into `artifact_meta.history` and `artifact_meta.append` (pointing `records` to `coord.path`, `state` to target state root, and `repo_root` to target `repo_root` for `validate_new_events`) | PR-203 (post-`m0001` `_prepare_status_change` context isolation) |
| `E-05`, `## Required tests / validation`, `V-05`, `## Approval and execution gate` | Omitted `@pytest.mark.core` on new fast classes, bare `python3 -m pytest` merge gate, and unit names in `V-05`; used bare `aw sanitize` and pre-`metadata-v2` gate bullets | Added `@pytest.mark.core` class decoration guidance, bare `python3 -m pytest` core-tier merge gate, `aw sanitize --agent`, explicit suite/module enumeration in `V-05` (clearing `IPD-Z603`), and `metadata_schema: 2` gate terminology (`status: approved`, `scope_paths`) | PR-204 (core merge-gate coverage, `IPD-Z603`, and `metadata_schema: 2` terminology) |

#### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | All Round 2 findings were resolved from current repository code, git history, and records. | - | - | - |

### Step T

1. Yes; the plan adds an optional `project_context` parameter on `status_set.py::apply_status_change` and `_prepare_status_change`, extends `selectors.py::resolve` (`MATCH_PATH`) to records-relative paths, changes `git_commit_helper.py::offer_commit` / `commit_lock.py::commit_isolated` out-of-repo refusal behavior, and defines canonical multi-repo lock ordering consumed by Order 06 (`75yov-gej68`).
2. Yes; it directly modifies `agent_workflows/git_commit_helper.py` and `agent_workflows/commit_lock.py` (explicit Tier-question-2 commit/isolation modules) plus `ipd_lifecycle.py` coordinator-worktree finalization.
3. Moderate; `5` E-items in `5` task groups across `6` production modules and `2` test files (`- Size assessment: standard`).
4. Yes; `scope_paths` in `.aw/records/meta/15nar-jad44.jsonl` lists all 6 production modules, 2 test files, and the plan file itself.
5. Yes; defects in multi-repo locking, isolated commits, coordinator-worktree finalization, or `artifact_meta._git_target_root` can deadlock, corrupt indexes, commit out-of-repo paths, or bypass companion lane isolation.

AW-TIER: complex

### Step R1

- Checked: git log since 2026-11-24 (35+ commits including `5079765c0` `m0001` metadata-v2 migration) and every live symbol across all 6 production modules plus `record_placement.py::resolve_transition_path`:
  - Confirmed `agent_workflows/artifact_meta.py::write_legacy` and `load_legacy_artifact` were deleted in commit `5079765c0`, while `agent_workflows/artifact_meta.py::_git_target_root:6878-6888` remains live and still ignores `repo_root`, `home` local-git, and coordinator worktrees (`PR-201`).
  - Confirmed `agent_workflows/status_set.py::run_set_command:4585-4627,4674-4676` now checks and tracks `orch_log` (`meta/<orch_id6>.jsonl`), but computes `orch_log_rel` against `repo_root.resolve()`, silently dropping companion `orch_log` from both dirty-tree checks and `touched_paths` (`PR-202`).
  - Confirmed `agent_workflows/status_set.py::_prepare_status_change:2138` and `apply_status_change:2388` both call `_meta_context_for_record_path(repo_root, rec.path)`, `artifact_meta.py::append:6999-7007` reads leak allowlists from `ctx.repo_root`, and `record_placement.py::resolve_transition_path:165-178` keeps transitions inside `coord.path` (`PR-203`).
  - Verified live bugs remain in `status_set.py` (`match_selector:677-680`, `_prepare_status_change:1782-1840`, `apply_status_change:2404-2430`, `_delegate_plan_executed_to_finalize:2653`, `_offer_self_commit:2734-2753`), `git_commit_helper.py` (`_normalize:1031-1048`, `offer_commit:1144`), `commit_lock.py` (`commit_isolated:305-380`), `ipd_lifecycle.py` (`_run_record_committed_paths:3054`, `retire_orchestrator:5872`, `finalize:5954-6184`, `_finalize_transaction:6554-6614`), and `selectors.py` (`resolve:1052-1060`).
  - Verified none of the 8 validation test files carry `pytest.mark.slow` or `pytest.mark.livecorpus`.

### Step R2

- Checked: `5/5` E/V bijection (`E-01..E-05` to `V-01..V-05`), `scope_paths` (all 8 work files already declared in `.aw/records/meta/15nar-jad44.jsonl`), `item_dependencies: [executed:88tus-jaw51]`, V-item evidence feasibility and unit naming (`PR-204`), and `## Approval and execution gate` post-`metadata-v2` wording (`PR-204`).

### Step R3

- Checked: out-of-repo path rejection in `git_commit_helper.py::offer_commit` and `commit_lock.py::commit_isolated` before staging or worktree allocation, strict `records_dir` containment in `selectors.py` records-relative path matching, and target-repo leak allowlist validation in `artifact_meta.py::validate_new_events` during companion coordinator-worktree finalization (`PR-203`). No unresolved security or privacy gap.

### Step R4

- Checked: deadlock-free lexicographic lock ordering in `ipd_lifecycle.py`, full post-`m0001` context isolation between live companion and `coord.path` across `_prepare_status_change` and `apply_status_change` (`PR-203`), companion `orch_log` dirty-tree and self-commit parity (`PR-202`), removal of deleted legacy targets (`PR-201`), core-tier merge-gate coverage and `aw sanitize --agent` (`PR-204`), P16 behavioral testing, and substantiated `## Spec / documentation sync`.

### Step R5

- Checked through all eight personas:
  - **QA / QC:** caught the deleted `write_legacy`/`load_legacy_artifact` symbols (`PR-201`), dropped companion `orch_log` dirty check and self-commit (`PR-202`), and missing `project_context` forwarding in `_prepare_status_change` (`PR-203`).
  - **Testing and regression:** verified zero `slow`/`livecorpus` markers across all 8 suites, added `@pytest.mark.core` on new fast classes, added bare `python3 -m pytest` merge gate, and enumerated every suite and module in `V-05` (`PR-204`).
  - **UI / UX:** ensured unversioned `~/.aw/` skips self-commit silently and dirty companion orchestrator logs report accurate `git status` guidance (`PR-202`).
  - **Architect:** preserved single-source-of-truth `_meta_context_for_record_path` / `project_context` override through `_prepare_status_change` and `apply_status_change` without duplicating context builders (`PR-203`).
  - **Software engineer:** verified `record_placement.py::resolve_transition_path:165-178` keeps `coord.path` moves inside the coordinator worktree while `validate_new_events` reads target `repo_root` allowlists (`PR-203`).
  - **Power user:** ensured custom non-sibling `--dir` companions, mixed-repo batches, and `home` local-git moves work cleanly under `metadata_schema: 2`.
  - **Novice:** cleared `IPD-Z603` by naming all 8 suites and 6 modules explicitly in `V-05` (`PR-204`).
  - **Stakeholder:** kept all live Order 03 bugs cleanly aligned with post-`m0001` HEAD for downstream Order 06 (`75yov-gej68`).

### Step R6

- Checked: `5` E-items in `5` task groups across `8` work `scope_paths` (`- Size assessment: standard`; zero `IPD-Z603` advisories after `PR-204`). No split warranted.

### Step R7

- Checked: orchestrator `12fed-fuf45`, prerequisite `88tus-jaw51` (`reviewed`), siblings `79yok-goh99` (`reviewed`), `80cix-juv94` (`reviewed`), `16kuf-fet40` (`reviewed`), and successor `75yov-gej68` (`executed:15nar-jad44`). Zero production file overlap with Orders 02, 04, and 05.

### Step S5

- Checked: `## Open questions` is `None.`. All four Round 2 findings (`PR-201..PR-204`) have `Overall:Low` remediation risk and were fixed in place. No new autonomous policy decisions were needed (Round 1 `D-1..D-3` remain intact). No human decision or blocking open question remains.

### Pass 2

- Re-read the complete revised plan end to end after applying all Round 2 edits (`PR-201..PR-204`), recorded Round 2 via `aw reviews record 15nar-jad44 --round 2 --kind gate`, transitioned status to `reviewed` via `aw ipd set reviewed 15nar-jad44`, and ran `aw ipd lint --phase review-finalize --agent`.
- Verified `5/5` E/V bijection, unchanged E/V IDs and checkbox states, `status: reviewed`, `readiness: go-pending-approval`, `review_depth: complex`, zero `IPD-Z603` advisories, and zero `error` or `warning` diagnostics.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R1 / R2 | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md` `E-04` sub-steps 2 and 4, `V-04`; `agent_workflows/artifact_meta.py` (commit `5079765c0`) | Commit `5079765c0` (`m0001` metadata-v2 migration) deleted `artifact_meta.py::write_legacy` and `load_legacy_artifact`, while `artifact_meta.py::_git_target_root:6878-6888` remains live and broken. Leaving deleted symbols in `E-04`/`V-04` would halt execution on absent targets. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed the obsolete `write_legacy` and `load_legacy_artifact` sub-steps (documenting their retirement by `5079765c0`), retained the live `artifact_meta.py::_git_target_root` fix for custom companions, `home` local-git, and coordinator worktrees, and updated `E-05`/`V-04`. Recommendation strength: very strong. |
| PR-202 | HIGH | IN-SCOPE | R1 / R4 A | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md` `E-03` sub-step 1, `V-03`; `agent_workflows/status_set.py::run_set_command:4585-4627,4674-4676` | Post-`m0001` `status_set.py::run_set_command` computes `orch_log_rel` against `repo_root.resolve()`, which raises `ValueError` for companion `meta/<orch_id6>.jsonl` and drops `orch_log` from both the orchestrator dirty-tree check (line 4598) and `touched_paths` for self-commit (line 4674). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` sub-step 1, `E-05`, and `V-03` to resolve both `orch_rel` and `orch_log_rel` against `orch_git_root.resolve()` for `git status --porcelain` and append companion `orch_log` to `touched_paths` for self-commit. Recommendation strength: very strong. |
| PR-203 | HIGH | IN-SCOPE | R1 / R4 A | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md` `E-02` sub-step 3, `V-02`; `agent_workflows/status_set.py::_prepare_status_change:2138`, `apply_status_change:2308-2392`; `agent_workflows/ipd_lifecycle.py::_finalize_transaction:6554-6614`; `agent_workflows/artifact_meta.py::append:6931-7092` | Both `_prepare_status_change` (line 2138) and `apply_status_change` (line 2388) call `_meta_context_for_record_path(repo_root, rec.path)`. Adding `project_context` only to `apply_status_change` without forwarding it to `_prepare_status_change` and `_am.append` leaves `_prepare_status_change` reading the live companion log instead of `coord.path`, and `E-02` still referenced retired legacy "log-format detection". | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` sub-step 3 and `V-02` to thread optional `project_context: Any = None` through both `apply_status_change` and `_prepare_status_change` into `_am.history` and `_am.append`, setting `logical_roots["records"]` inside `coord.path`, `logical_roots["state"]` to target state root, and `repo_root` to target `repo_root`. Recommendation strength: very strong. |
| PR-204 | MEDIUM | IN-SCOPE | R2 / R4 E | `.aw/records/plans/pending/20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md` `E-05`, `## Required tests / validation`, `V-05`, `## Approval and execution gate`; `pyproject.toml:201-227`; `aw ipd lint` `IPD-Z603` (line 169) | `E-05` omitted `@pytest.mark.core` on new fast test classes; `## Required tests / validation`/`E-05`/`V-05` omitted the bare `python3 -m pytest` merge gate, used bare `aw sanitize` instead of `aw sanitize --agent`, and left `V-05` naming no individual suite/module units (`IPD-Z603` line 169); gate used pre-`metadata-v2` bullet names (`Status: approved`, `- Scope-Paths:`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `@pytest.mark.core` class-decorator guidance in `E-05`, added bare `python3 -m pytest` merge gate and `aw sanitize --agent`, explicitly enumerated all 8 suites and 6 modules in `V-05` (clearing `IPD-Z603`), and updated gate terminology to `status: approved` and `scope_paths`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|

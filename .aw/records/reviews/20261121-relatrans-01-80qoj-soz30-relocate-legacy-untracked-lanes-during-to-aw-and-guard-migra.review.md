---
subject: 80qoj-soz30
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80qoj-soz30.jsonl; use aw show 80qoj-soz30; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 80qoj-soz30

## Round 1

Reviewed at HEAD `e29e38eb1` in a runner review-sweep lane worktree (non-interactive). The plan was committed and unmodified (last plan commit `51731d591`), so no pre-review snapshot was taken. `aw ipd lint --phase author` was clean before revisions, and `aw ipd lint --phase review-finalize` is clean after them. Reviewed against backlog `98fah-kic97`, `agent_workflows/engine.py` (`resolve_target_layout`, `_records_member_destination`, `create_setup_artifacts`, `_merge_tree`, `_ensure_untracked_gitignore`, `_lane_bases`, `migrate_local_lanes_to_untracked`, `UNTRACKED_PATTERNS`, `ensure_untracked_gitignore`), `agent_workflows/layout_migration.py` (`_raw_move`, `_ensure_gitignore`, `commit_paths`, `_is_removable_leftover`, `_handle_leftovers`, `execute_migration`, `resume_migration`, `rollback_migration`, `apply_embedded_stage_one`, `rollback_embedded_stage_one`), `agent_workflows/layout_inventory.py` (`DEFAULT_ROOTS`, `classify_item`), `agent_workflows/cli.py` (`normalize-lanes`, the `--to-aw` install path), executed plan `17muc-qib67`, and spec `20260715-83cey-buv87-01-83cey-buv87-agent-comms-convention`.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Scope | Gate `_lane_bases` and `migrate_local_lanes_to_untracked` | Gate only the nested `.gitignore` call for `.agents/` bases; `_lane_bases` unchanged | PR-001 |
| E-02 | Three steps gating `_lane_bases` and using `elif not is_canonical_aw` | Leave `_lane_bases`; `.agents/`-scoped skip branch; docstring of one function | PR-001, PR-002 |
| Proposed changes item 2, mermaid nodes K and L | `_lane_bases skips .agents/...` | Rename still runs; only nested `.gitignore` is skipped | Consistency with revised E-02 |
| OQ-02 resolution | Gate in both functions | Gate in one function, with the review rationale | Consistency with revised E-02 |
| E-01 step 6 | Embedded path persistence unstated; crash window unstated | Saves `tx_data`; residual crash window accepted; resume limitation stated | PR-003, PR-006 |
| E-01 step 7 | Rollback pruning "without touching `.aw/state`" | Prune strictly below `<records_root>/<lane>/untracked/`; order after `move_journal` reversal | PR-004 |
| E-03 | No embedded-path test, no local-lane test, no canonical `local/` test, `-k` names unstated | Adds three tests and a naming rule | PR-005, PR-007 |
| E-03 collision test | No ignore rule for the pre-populated destination | Root `.gitignore` `**/*untracked*/` | PR-008 |
| V-01, V-02 | Old E-02 wording | Names new tests and the unchanged `_lane_bases` | Bijection with revised E-items |
| Spec / documentation sync | "existing specifications" | Cites spec `20260715-83cey-buv87-01-83cey-buv87-agent-comms-convention` "Gitignore:" paragraph | Verifiable citation |

#### Issues

None.

### Step T

1. Yes: `migrate_local_lanes_to_untracked` runs on every `aw install` and on `aw normalize-lanes`, and the relocation runs inside the shared `MigrationManager` used by `--to-aw`, `aw migrate-layout`, and the m0001 embedded stage.
2. No.
3. No: 4 E-items in 4 task groups, 5 Scope-Paths.
4. Yes: no `.spec.md` path in Scope-Paths.
5. Medium: the change moves user files that git cannot restore (gitignored lane content), so a wrong move or a wrong rollback is not recoverable from history.

Tier: standard.

### Step R1

- Checked: every symbol named in the plan exists with the claimed behavior. `resolve_target_layout` returns `aw` when the system dir exists or neither tree exists. `_lane_bases` unconditionally includes `.agents/{prompts,comms}`. `migrate_local_lanes_to_untracked` takes the `else:` branch for any base whose repo-relative path does not start with `.aw/records/`. `commit_paths` offers only journaled tracked moves, removed leftovers, id backfill, `.aw/.gitignore`, and portable config. `_is_removable_leftover` preserves any path containing `untracked` or `/local/`.
- `_lane_bases` gating conflicts with executed plan `17muc-qib67`, which made the `local/`-to-`untracked/` rename cover both layouts on purpose (PR-001).
- `else:` is also reached by external companion or home records roots, where `rel` is an absolute path (PR-002).
- `resume_migration` from `staged`, `verified`, `switched`, or `retained` never reaches `_handle_leftovers` (PR-006).

### Step R2

- Checked: E/V bijection 4/4; Scope-Paths cover every edited file; `Item-Dependencies: none` is correct for Order 1 of a one-child Set; each V-item demands pasted diff and runner output.
- The embedded stage-one wiring and rollback in E-01 had no test (PR-005).
- New tests had no naming rule, so the `-k` selector in E-04 and V-03 could miss them (PR-007).
- The collision fixture placed a destination file under `.aw/records/` with no ignore rule, so inventory would see it under the `partial-aw` root and the test would not exercise the helper's collision branch (PR-008).

### Step R3

- Checked: the change moves gitignored user content and never stages it. `_raw_move` is a filesystem move that preserves symlinks; the plan forbids `git mv` and `git add`, keeps `commit_paths` free of the new journal key, and walks with `followlinks=False`. No secrets, network, or trust-boundary code. Rollback restores only journaled moves and only when the source slot is empty, so it cannot overwrite a file the user created after migration.
- Crash between a move and the transaction save leaves an unjournaled file in the destination lane; it is not lost (PR-003).

### Step R4

- Checked: A data model: one new transaction key, `untracked_lane_relocations`, beside `move_journal`. C reuses `_raw_move`, `_records_root_for_backend`, and existing pruning. D invariants: non-clobber, no staging, `local/` untouched, legacy nested `.gitignore` preserved, each mapped to a test. E tests drive `execute_migration`, `rollback_migration`, the embedded pair, `migrate_local_lanes_to_untracked`, and `cli.main(["install", ...])` (P16 compliant). F smallest design: un-pruning the inventory walk is correctly declined (collision errors and grammar renames). Spec sync: spec `20260715-83cey-buv87-01-83cey-buv87-agent-comms-convention` already reserves nested `.gitignore` files for the legacy layout, so no amendment is needed.
- Rollback pruning scope was vague (PR-004).

### Step S5

- Checked: no question needs a human. OQ-01 and OQ-02 are resolved from repository evidence; the PR-001 narrowing is supported by executed plan `17muc-qib67` and by the gitignore coverage analysis.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | D invariant (regression) | `engine._lane_bases` docstring "Every comms/prompts base across BOTH layouts"; executed plan `17muc-qib67` Concern "It receives only the ACTIVE layout's `dirs` ... structurally cannot rename the legacy `.agents/{prompts,comms}/local`"; `engine.UNTRACKED_PATTERNS` `**/*untracked*/` | Gating `_lane_bases` on `legacy` stops renaming `.agents/{prompts,comms}/local/` on canonical repos. After `--to-aw` moves the tracked `.agents/prompts/.gitignore` away, a stranded `local/` lane is ignored by no rule and its private content shows as committable; the rename to `untracked/` is what puts it under the root untracked-safety pattern. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 now leaves `_lane_bases` unchanged and skips only `_ensure_untracked_gitignore` for `.agents/` bases on canonical repos; E-03 adds a canonical `local/` rename test. |
| PR-002 | MEDIUM | IN-SCOPE | C compatibility | `engine.migrate_local_lanes_to_untracked` `except ValueError: rel = str(base)...`; `engine._records_member_destination` returns `project_records_dir(...)` for companion/home | `elif not is_canonical_aw:` would also silently drop nested `.gitignore` creation for an external companion or home records root, whose absolute `rel` reaches the same `else:` branch. That behavior change was unstated and untested. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 step 2 scopes the skip to `rel == ".agents"` or `rel.startswith(".agents/")` and states that other bases keep current behavior. |
| PR-003 | MEDIUM | UNDER-SCOPE | A crash safety | `layout_migration.apply_embedded_stage_one` saves `self._save_transaction(tx_data)` with `ls` nested; E-01 step 6 | E-01 did not say how the embedded path persists the journal, and did not state the crash window between a move and the save. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 step 6 requires saving the caller's `tx_data` and records the residual window as accepted (file lands in its intended gitignored destination). |
| PR-004 | LOW | IN-SCOPE | G executability | E-01 step 7 "empty parent directories inside `.aw/` or the external records root, without touching `.aw/state`" | The rollback pruning boundary and its order relative to the `move_journal` reversal were vague. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 step 7 runs after the `move_journal` loop and prunes strictly below `<records_root>/<lane>/untracked/`. |
| PR-005 | MEDIUM | UNDER-SCOPE | E testing | E-01 step 6 and 7 wire `apply_embedded_stage_one` and `rollback_embedded_stage_one`; E-03 tested only `execute_migration`; `tests/test_m0001_layout_stage.py::test_stage1_embedded_apply_backfill_false_and_snapshot_rollback` is the existing harness | Half of the E-01 wiring had no test. The `local/` preservation claim in the expected outcome also had no positive test in the new fixture. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 adds an embedded apply-and-rollback parity test and a local-lane non-regression test; V-01 names both. |
| PR-006 | LOW | IN-SCOPE | R1 reachability | `layout_migration.resume_migration` branches for `staged`, `verified`, `switched`, `retained` complete without `_handle_leftovers` | Relocation is skipped on those resume paths; the plan did not say so. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 step 6 states the limitation as out of scope and notes that E-02 still prevents the nested `.gitignore` there. |
| PR-007 | LOW | IN-SCOPE | E testing | E-04 and V-03 `-k "untracked or migrate_local_lanes or LeftoverDisposition or InstallMigrationResidueSweep"` | New tests had no naming rule, so the targeted selector could silently skip them. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 requires `untracked` in new `test_layout_migration.py` names and `migrate_local_lanes` in new `test_engine_restored_behavior.py` names. |
| PR-008 | LOW | IN-SCOPE | E testing | `layout_inventory.DEFAULT_ROOTS` `("partial-aw", ".aw")`; `layout_inventory._walk` prunes only gitignored dirs | The collision fixture's pre-populated `.aw/records/prompts/untracked/same.md` was not gitignored, so inventory would classify it and the test would not reach the helper's collision branch as a real canonical tree would. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 collision test adds a root `.gitignore` `**/*untracked*/`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Where to gate legacy lanes on a canonical repo? | Only the nested `.gitignore` call in `migrate_local_lanes_to_untracked`, for `.agents/` bases | Gate `_lane_bases` too (rejected: undoes `17muc-qib67` both-layout rename and strands an unignored `local/` lane) | Executed plan `17muc-qib67`; `engine.UNTRACKED_PATTERNS`; `engine._lane_bases` docstring | yes |
| D-2 | Behavior for external companion or home records roots | Unchanged | Skip nested `.gitignore` for every non-`.aw/records/` base on canonical repos | `engine._records_member_destination`; backlog `98fah-kic97` scope names only `.agents/` | yes |
| D-3 | Review tier | standard | simple | Step T answers 1 yes, 5 medium | yes |


## Round 2

Re-reviewed at HEAD `1c718b23b` in a runner review-sweep lane worktree (non-interactive) after `aw migrate metadata` (`5079765c0`) and stale-review demotion (`approved -> to-review`). The plan was committed and unmodified before edits, so no pre-review snapshot was taken. `aw ipd lint --phase author` was clean before revisions, and `aw ipd lint --phase review-finalize` is clean after them. Re-verified against backlog `98fah-kic97`, `agent_workflows/layout_migration.py` (`MigrationManager._records_root_for_backend`, `_raw_move`, `commit_paths`, `_is_removable_leftover`, `_handle_leftovers`, `execute_migration`, `resume_migration`, `rollback_migration`, `apply_embedded_stage_one`, `rollback_embedded_stage_one`), `agent_workflows/layout_inventory.py` (`_ignored_dirs`, `_walk`, `DEFAULT_ROOTS`, `classify_item`), `agent_workflows/engine.py` (`resolve_target_layout`, `UNTRACKED_PATTERNS`, `_AW_GITIGNORE_TEMPLATE`, `create_setup_artifacts`, `_merge_tree`, `_ensure_untracked_gitignore`, `_lane_bases`, `migrate_local_lanes_to_untracked`, `install_into_repo`), `agent_workflows/cli.py` (`_handle_legacy_migration`, `normalize-lanes`), `tests/test_layout_migration.py` (`test_rollback_reverses_the_move`, `LeftoverDispositionTests`, `InstallMigrationResidueSweepTests`), `tests/test_engine_restored_behavior.py`, `tests/test_m0001_layout_stage.py`, `tests/slow_allowlist.txt`, `pyproject.toml`, `Makefile`, `conftest.py`, and `.aw/records/specs/implemented/20260715-agentcommsconv-01-83cey-buv87-agent-comms-convention.spec.md` "Gitignore:".

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Concern, E-04, Proposed changes #4, Scope check, V-04, Approval and execution gate | Legacy header bullet spellings (`Work-Kind`, `Priority`, `Blocks-Release`, `- Scope-Paths:`, `- Status: approved`, `- Item-Dependencies: none`, `- Blocks-Release: next`) | Metadata-v2 field names (`work_kind`, `priority`, `blocks_release`, `scope_paths`, `status: approved`, `item_dependencies: none`) inspected via `aw show 80qoj-soz30` | PR-203 (post-`aw migrate metadata` accuracy) |
| Scope | Single long sentence packing IN and OUT clauses | Short bulleted IN and OUT lists preserving every obligation | Technical writing standard requirement 2 and 9 |
| E-01 steps 3-5 | Walk `os.walk(..., followlinks=False)` without addressing directory symlinks or non-directory destination parent collisions | Explicitly collect symlink entries from `dirnames` alongside sorted `filenames`, treat non-directory destination ancestors as non-clobbering collisions, and `rmdir()` only real empty directories | PR-202 |
| E-01 step 7, Proposed changes #1, E-03 step 1 rollback test, V-01 | Prune strictly below `<records_root>/<lane>/untracked/` and leave `<records_root>/<lane>/untracked/` to existing pruning | Prune empty directories through `<records_root>/<lane>/untracked/` inclusive; continue through empty `<records_root>/<lane>` and in-repo `<records_root>` in `rollback_migration`, deferring `<records_root>/<lane>` and `<records_root>` to step 6's `prune_roots` in `rollback_embedded_stage_one`; assert no empty destination directories linger in E-03/V-01 | PR-201 |
| Project conventions, Spec / documentation sync | Unanchored `agent_workflows/cli.py` and prose citations for `_AW_GITIGNORE_TEMPLATE` and spec `83cey-buv87` | Spec Section 11.1 forms (`agent_workflows/cli.py` "normalize-lanes", `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE`, `.aw/records/specs/implemented/20260715-agentcommsconv-01-83cey-buv87-agent-comms-convention.spec.md` "Gitignore:") | PR-203 |
| Proposed changes Mermaid diagram (nodes D, I) | `dst exists`, `install_into_repo calls migrate_local_lanes_to_untracked` | `dst or non-dir ancestor exists`, `install_into_repo -> create_setup_artifacts calls migrate_local_lanes_to_untracked` | Technical writing standard requirement 12(d)-(e) alignment with text |

#### Issues

None.

### Step T

1. Yes: `migrate_local_lanes_to_untracked` runs on every `aw install` and on `aw normalize-lanes`, and untracked-lane relocation runs inside the shared `MigrationManager` used by `aw install --to-aw`, `aw migrate-layout`, and embedded m0001 stage one.
2. No: does not touch leak sanitizer, commit helper, worktree isolation, merge lock, or sandbox modules.
3. No: 4 E-items across 4 task groups, 5 `scope_paths` entries.
4. Yes: `scope_paths` (via `aw show 80qoj-soz30`) lists `agent_workflows/layout_migration.py`, `agent_workflows/engine.py`, `tests/test_layout_migration.py`, `tests/test_engine_restored_behavior.py`, `tests/slow_allowlist.txt`; no `.spec.md` path.
5. Yes: the migration relocates gitignored user content that Git history cannot recover, so a move or rollback defect risks data loss or stranded directories.

Tier: standard.

### Step R1

- Checked: every cited file, symbol, test, spec paragraph, and CLI command resolves in HEAD `1c718b23b` (`layout_inventory._ignored_dirs`, `layout_inventory._walk`, `MigrationManager._records_root_for_backend`, `_raw_move`, `commit_paths`, `_is_removable_leftover`, `_handle_leftovers`, `execute_migration`, `resume_migration`, `rollback_migration`, `apply_embedded_stage_one`, `rollback_embedded_stage_one`, `engine.resolve_target_layout`, `engine._lane_bases`, `engine.migrate_local_lanes_to_untracked`, `engine.create_setup_artifacts`, `engine._AW_GITIGNORE_TEMPLATE`, `engine.UNTRACKED_PATTERNS`, `cli._handle_legacy_migration`, `cli` `"normalize-lanes"`, `LeftoverDispositionTests.test_remove_preserves_untracked_ignored_local_lanes`, `InstallMigrationResidueSweepTests`, `test_stage1_embedded_apply_backfill_false_and_snapshot_rollback`, `test_install_legacy_repo_to_aw_flag`, `tests/slow_allowlist.txt`, executed plan `17muc-qib67`, backlog `90gip-yat40`, and spec `83cey-buv87` `"Gitignore:"`).
- Checked: no other tests in `tests/` rely on `migrate_local_lanes_to_untracked` creating `.agents/{prompts,comms}/.gitignore` on canonical `.aw/` repositories (`test_engine_restored_behavior.py` tests `.aw/records/comms/local` only).
- Found post-metadata-v2 wording drift (legacy `- Scope-Paths:` / `- Status:` / `- Item-Dependencies:` / `- Blocks-Release:` bullets) and three non-standard citation forms (PR-203).

### Step R2

- Checked: E/V bijection is 4/4 (`E-01`..`E-04` to `V-01`..`V-04`); `scope_paths` covers all 5 modified files; `item_dependencies` is `none`; every `V-*` demands concrete pasted diffs and runner output with no hardcoded mutable counts or test counts; execution contract in the gate satisfies the scope-fence ruling (2026-09-01), honesty rule, path-scoped `aw commit`, never-push, and conditional runner/executor `aw ipd finalize` ownership; `AGENTS.md` sanctions `-o addopts=""` for narrowed per-test runs and `make test-all` for thorough-tier verification.
- Checked: `tests/test_layout_migration.py` and `tests/test_engine_restored_behavior.py` currently have 0 matches for `inspect.`, `getsource`, or `\bast\.`, so `V-03`'s P16 check is clean.

### Step R3

- Checked: `_relocate_legacy_untracked_lanes` moves gitignored files via `_raw_move` only (never `git mv` or `git add`), keeps `untracked_lane_relocations` out of `commit_paths()`, walks with `followlinks=False` (never dereferencing symlinks), skips non-directory destination ancestors and existing destinations non-clobberingly, and on rollback only restores when destination exists and source slot is empty (never clobbering post-migration user files). No secrets, credentials, network, or trust-boundary bypasses.

### Step R4

- Checked: A correctness/data integrity — found `rollback_migration`'s existing pruning loop (`layout_migration.py:1732-1751`) visits only `tx["items"]` parents, so stopping rollback pruning strictly below `<records_root>/<lane>/untracked/` stranded empty `.aw/records/{prompts,comms}/untracked/` and blocked `.aw/records/` cleanup required by `test_rollback_reverses_the_move:487` (PR-201); also found `os.walk(..., followlinks=False)` directory-symlink omission and non-directory destination parent `FileExistsError` hazard in E-01 steps 3-5 (PR-202).
- Checked: C architecture — reuses `_raw_move`, `_records_root_for_backend`, `resolve_target_layout`, and existing transaction persistence.
- Checked: D anti-regression — preserves `.agents/{prompts,comms}/local/` in `MigrationManager`, preserves `17muc-qib67` both-layout `local/`-to-`untracked/` rename in `engine.py`, preserves legacy `.agents/` nested `.gitignore` maintenance, and preserves external companion/home records-root behavior.
- Checked: E testing — fast unit/migration tests, collision test, rollback test (now asserting destination directory cleanup), dry-run test, local-lane non-regression, embedded stage-one parity, end-to-end `@pytest.mark.slow` `aw install --to-aw --yes` test registered in `tests/slow_allowlist.txt`, and canonical/legacy `migrate_local_lanes_to_untracked` tests; all behavioral (P16 compliant).
- Checked: F KISS and right-sizing — 4 cohesive E-items across 5 `scope_paths`; no decomposition needed.
- Checked: Spec/documentation sync — verified `.aw/records/specs/implemented/20260715-agentcommsconv-01-83cey-buv87-agent-comms-convention.spec.md` "Gitignore:" already defines canonical `.aw/.gitignore` ownership and legacy `.agents/` nested `.gitignore` behavior.

### Step S5

- Checked: `OQ-01` and `OQ-02` remain resolved from repository evidence; no human decision is needed. Every Round 2 finding (`PR-201`, `PR-202`, `PR-203`) has Low Remediation Risk and was fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | A/D rollback invariant | `agent_workflows/layout_migration.py::MigrationManager.rollback_migration:1732-1751`; `tests/test_layout_migration.py::test_rollback_reverses_the_move:487`; `80qoj-soz30` E-01 step 7 | E-01 step 7 told both rollback methods to prune only strictly below `<records_root>/<lane>/untracked/` and leave `<records_root>/<lane>/untracked/` to existing pruning. Unlike `rollback_embedded_stage_one` (which sweeps `self.records_dir.rglob("*")`, lines 2454-2472), `rollback_migration`'s pruning loop visits only `tx["items"]` parents, which never contain `<records_root>/<lane>/untracked/`. Leaving that directory unpruned strands empty `.aw/records/{prompts,comms}/untracked/` directories and prevents `rollback_migration` from pruning `.aw/records/<lane>` and `.aw/records/`, violating `test_rollback_reverses_the_move:487` (`not (repo / ".aw/records").exists()`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-01 step 7 to prune empty real directories through `<records_root>/<lane>/untracked/` inclusive (stopping on non-empty dirs so pre-existing colliding files survive), continuing upward through empty `<records_root>/<lane>` and in-repo `<records_root>` in `rollback_migration` (never touching `.aw/state`, `self.aw_dir`, or an external `records_root` itself) while letting `rollback_embedded_stage_one` step 6 handle `<records_root>/<lane>` and `<records_root>`. Updated Proposed changes #1, E-03 step 1 rollback test, and V-01 accordingly (recommendation strength: very strong). |
| PR-202 | MEDIUM | IN-SCOPE | A edge-case safety | `80qoj-soz30` E-01 steps 3-5; Python `os.walk(..., followlinks=False)` yields directory symlinks in `dirnames`; `Path.mkdir(parents=True, exist_ok=True)` raises `FileExistsError` on non-directory ancestors | Under `os.walk(..., followlinks=False)`, symlinks pointing to directories appear in `dirnames` rather than `filenames`, so iterating only `filenames` would miss directory symlinks and leave `src_lane` unprunable. Additionally, if an ancestor between `<records_root>/<lane>/untracked` and `dst_item.parent` already exists as a regular file or symlink, `dst_item.exists() or dst_item.is_symlink()` is False and `dst_item.parent.mkdir(parents=True, exist_ok=True)` raises `FileExistsError` instead of skipping non-clobberingly. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified E-01 step 3 to collect symlink entries from `dirnames` (removing them from `dirnames`) alongside sorted `filenames`, clarified E-01 step 4 to treat a non-directory ancestor along the destination parent chain as a non-clobbering collision, clarified E-01 step 5 to `rmdir()` only real directories (`not d.is_symlink() and d.is_dir()`), and aligned diagram node D (recommendation strength: strong). |
| PR-203 | LOW | IN-SCOPE | R1 metadata-v2 & citations | Commit `5079765c0` (`aw migrate metadata`); `aw show 80qoj-soz30`; `80qoj-soz30` Concern, E-04, Project conventions, Proposed changes, Scope check, Spec / documentation sync, V-04, Approval and execution gate | Plan prose still cited retired legacy metadata bullets (`- Scope-Paths:`, `- Status: approved`, `- Item-Dependencies: none`, `- Blocks-Release: next`) that moved into `.aw/records/meta/80qoj-soz30.jsonl` during `aw migrate metadata`, and three citations (`cli.py` `"normalize-lanes"`, `engine.py::_AW_GITIGNORE_TEMPLATE`, spec `83cey-buv87` `"Gitignore:"`) lacked spec Section 11.1 format. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated metadata field references to metadata-v2 names inspected via `aw show 80qoj-soz30`, normalized the three citations to spec Section 11.1 forms, and tightened Scope and Mermaid node I wording (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How far upward should rollback prune empty directories after reversing `untracked_lane_relocations`? | Prune through `<records_root>/<lane>/untracked/` inclusive in both rollback methods; in `rollback_migration`, continue through empty `<records_root>/<lane>` and in-repo `<records_root>` (never touching `.aw/state`, `self.aw_dir`, or external `records_root`); in `rollback_embedded_stage_one`, defer `<records_root>/<lane>` and `<records_root>` to step 6's `prune_roots` sweep | Keep Round 1's "strictly below `<records_root>/<lane>/untracked/`" boundary (rejected: `rollback_migration`'s `tx["items"]` loop never visits `<records_root>/<lane>/untracked/`, stranding empty directories and breaking `test_rollback_reverses_the_move:487`) | `agent_workflows/layout_migration.py::MigrationManager.rollback_migration:1732-1751`; `agent_workflows/layout_migration.py::MigrationManager.rollback_embedded_stage_one:2433-2473`; `tests/test_layout_migration.py::test_rollback_reverses_the_move:487` | yes |
| D-2 | Review tier for Round 2 | standard | simple (rejected: touches shared migration/install contracts and relocates gitignored user data that git history cannot restore) | Step T answers (1 Yes, 2 No, 3 No, 4 Yes, 5 Yes) | yes |

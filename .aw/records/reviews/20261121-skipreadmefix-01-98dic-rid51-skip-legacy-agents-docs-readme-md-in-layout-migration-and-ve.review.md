---
subject: 98dic-rid51
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/98dic-rid51.jsonl; use aw show 98dic-rid51; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 98dic-rid51

## Round 1

This review ran non-interactively in an isolated review-sweep lane worktree (run `run-20261124T195117Z-1319864`, HEAD `4603a0bc1`). The target plan `.aw/records/plans/pending/20261121-skipreadmefix-01-98dic-rid51-skip-legacy-agents-docs-readme-md-in-layout-migration-and-ve.ipd.md` was committed and unmodified (last commit `9e5b60d4f`), so no pre-review snapshot commit was made. `aw ipd lint --phase author --agent` returned `clean` with zero findings before and after edits.

The review read backlog `90gip-yat40`, `agent_workflows/layout_inventory.py` (`classify_item`, `_AGENTS_RECORD_SUBDIRS`, `_RECORDS_SUBPATH_REWRITES`, `_flatten_records_subpath`, `build_migration_map`), `agent_workflows/layout_migration.py` (`execute_migration`, `_handle_leftovers`, `_is_removable_leftover`, `commit_paths`, `project_stage_one_to_scratch`, `_summarize_planned_groups`, `rollback_migration`), `agent_workflows/cli.py::_install_leftover_disposition`, and `agent_workflows/engine.py::collect_scaffold_members`. Scratch probes ran under `/tmp/opencode/98dic-rid51/`. They applied the plan's two `E-01` edits in memory only and wrote nothing into the repository. Measured:

- **The bug reproduces, and the fix removes it end to end.** The probe built the E-03 fixture (tracked `.agents/{workflows,docs}` plus `workflow-artifacts/assess-bugs/...`) and ran `cli.main(["install", repo, "--to-aw", "--yes"])`.
  - Unpatched: `.aw/records/docs` exists, `attention.scan` is `valid False` with one `attention.uninventoried-tree` at `.aw/records/docs`, and `attention --check` exits 1. `workflow-artifacts` already lands untracked and ignored under `.aw/workflow-artifacts/` (`.aw/.gitignore:78:/workflow-artifacts/`), because `54ges-fiq48` is executed.
  - Patched: `.aw/records/docs` is absent, `.agents/docs` is pruned, `valid True` with no violations, and `attention --check` exits 0. Wall time was 1.37 s.
- **Every leftover mode behaves as the plan says.** Patched `execute_migration`:
  - `remove` with a clean tracked README: removed and backed up.
  - `remove` with a locally modified or an untracked README: preserved in place.
  - `defer` and `keep`: preserved.
  - Every case ends `valid True` with no `.aw/records/docs`. Unpatched, every case is `valid False`.
  - `commit_paths()` includes `.agents/docs/README.md` after `remove`.
  - `project_stage_one_to_scratch` creates no `scratch/.aw/records/docs` (unpatched, it does).
- **The collision guard is necessary.** When `.agents/README.md`, `.agents/docs/README.md`, and `.agents/records/docs/README.md` coexist with distinct bytes, the classification change alone makes `build_migration_map` return `valid False` with `destination-collision`. Adding the `!= "regenerate"` guard makes it valid. The `agents:docs` and `agents:records/docs` DIRECTORY entries still map to `records/docs` as `migrate`, but those entries are never moved (PR-005).
- **The fix does not cover every file under `.agents/docs/`.** A tracked `.agents/docs/notes.md` beside the README still produces `.aw/records/docs/notes.md` and `valid False`, even with the fix applied (PR-004).
- **Dependency `54ges-fiq48` is already executed** (`.aw/records/plans/executed/`, code commit `f4792a7e4`), but the plan calls it approved and pending (PR-003).
- **The repository gates the plan requires are red at HEAD for unrelated reasons.**
  - `tests/test_runner_resume_clears_stop.py`: `3 failed, 10 passed`. This is backlog `19nim-guc50`, with pending plan `89sek-bur83`.
  - `aw check all --agent`: exit 1, 12 errors. None is at a Scope-Path. This plan appears only as an `info` finding (`check.lifecycle-transition-unvalidated`).
  - `tests/test_cli.py` is module-marked slow, so under the default `addopts` it is entirely deselected.
- **The four layout test modules collect 114 tests** under `-o addopts=""`.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Step T

1. No: no spec, CLI flag, output format, or config key changes. Migration output for one legacy file changes, toward the existing `20260817-35goj-giy58-01` layout.
2. No: `layout_inventory.py` is not a listed guard module, although its output decides which legacy files `remove` may delete.
3. No: 4 E-items in 3 task groups, one production module.
4. Yes: `- Scope-Paths:` names all four touched files.
5. Yes, partly: under `remove` the migration now deletes a tracked `.agents/docs/README.md`. The deletion is limited to unmodified HEAD content and is backed up first.

Tier: standard.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal | Did not mention the intermediate path; implied all of `.agents/docs/` is fixed | Names `.agents/records/docs/README.md` and says other files under `.agents/docs/` stay unfixed | PR-004 |
| E-02 item 1 | "zero file items map to `records/docs/...`" (ambiguous) | Pins `kind == "file"`, and explains why the directory entries still map there harmlessly | PR-005 |
| E-04 | Gated on `make test-all` and `aw check all` passing; targeted run lacked `-o addopts=""` | Records a check baseline before editing; slow tests included; no new Scope-Path diagnostics; `make test-all` explicitly not gated, with the `19nim-guc50` reason | PR-001, PR-002 |
| Project conventions | Called `54ges-fiq48` approved; said full installs "exceed" 2 s | `54ges-fiq48` executed (`f4792a7e4`); the install is near 2 s (1.37 s measured) | PR-003, PR-007 |
| F-03, Deferred row 1, OQ-01, Approval gate | Cited `54ges-fiq48` as approved and in `pending/` | Executed at review HEAD; the dependency is satisfied | PR-003 |
| Deferred row 2 | Silent on the user-file consequence | Records the measured residual defect and recommends a separate backlog item | PR-004 |
| Ordered changes 4, Required tests, V-04 | Listed `make test-all` and an `-o`-less targeted run | Matches the revised E-04, adds the lifecycle lint as a separate gate | PR-001, PR-002, PR-006 |
| POST-GATE LIFECYCLE | Finalize without `aw ipd begin` | Runner owns begin and finalize; a manual run does begin, then work and evidence commits, then finalize | PR-006 |

#### Issues

- None remaining. Lint is clean, and the plan contains no em or en dashes.

### Step R1

- Checked: every cited symbol exists at HEAD. These are `classify_item`, `_AGENTS_RECORD_SUBDIRS` (contains `"docs"`), `_RECORDS_SUBPATH_REWRITES` (five prefixes), `_flatten_records_subpath`, `build_migration_map` (the `if not preserve_in_place:` collision guard), `MigrationManager._handle_leftovers`, `_is_removable_leftover`, `commit_paths`, `project_stage_one_to_scratch`, `engine.collect_scaffold_members` (emits `docs/README.md` only for `layout != "aw"`), `engine.ARTIFACTS_DIR`, `engine.ensure_plans_readmes`, and the sibling test `tests/test_cli.py::Order15CliTests::test_install_legacy_repo_to_aw_flag`. Spec `20260817-35goj-giy58-01` exists (`implemented/`).
- Found: the `54ges-fiq48` status and path are stale (PR-003), and the slow-threshold claim was stated as fact without a measurement (PR-007).

### Step R2

- Checked: the E/V bijection is 4/4. `Highest E allocated: 04` is unchanged. The dependency graph E-01 -> E-02, E-03 -> E-04 is acyclic. `From-Backlog`, `Work-Kind: bug`, and `Blocks-Release: next` match backlog `90gip-yat40`. Each of the backlog's three acceptance criteria maps to E-03.
- Found:
  - E-04's expected outcome cannot be reached, because two of its gates fail at HEAD for unrelated reasons (PR-001).
  - Its targeted command silently ran zero `tests/test_cli.py` tests (PR-002).
  - E-02's zero-items assertion was ambiguous about directory entries (PR-005).
  - The lifecycle finalize lacked `aw ipd begin` (PR-006).

### Step R3

- Checked: the only new destructive effect is deleting `.agents/docs/README.md` under `remove`. Probes confirmed that only a tracked copy unmodified against HEAD is removed, that it is backed up to a tarball first, and that modified, untracked, `defer`, and `keep` copies stay in place. No new subprocess, network, or untrusted-input surface. Rollback is unaffected, because `regenerate` items never enter `move_journal`. No security finding.

### Step R4

- Checked (simplicity): the fix is one classification branch plus one guard condition, and it reuses the existing `.agents/README.md` `regenerate` pattern. OQ-02's rejection of the alternatives rests on code evidence.
- Checked (tests): E-02 and E-03 drive real functions and the CLI and assert on disk state, exit codes, and attention output. No source-reading assertions, so P16 holds. The new end-to-end test is slow-marked and allowlisted, keeping it out of the core-tier budget.
- Found: the Goal overstated coverage of `.agents/docs/`. Any user file there still breaks the attention view (PR-004). That residual is out of the backlog's stated scope, so it is documented rather than expanded into this plan.

### Step S5

- Checked: no question needs a human to unblock this plan. OQ-01 and OQ-02 stay resolved. Where user files under `.agents/docs/` should migrate is a human decision. It belongs to a new backlog item, not to this plan, and the plan now says so.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | V reachability | `tests/test_runner_resume_clears_stop.py`: `3 failed, 10 passed` (`19nim-guc50`, plan `89sek-bur83` pending); `aw check all --agent` exit 1 with 12 errors, none at a Scope-Path | E-04 required `make test-all` and `aw check all` to succeed. Both fail at HEAD for unrelated reasons, so the plan could never be completed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-04 records a pre-edit check baseline and requires no new error or warning at a Scope-Path; `make test-all` is explicitly not gated, with the reason given. |
| PR-002 | MEDIUM | IN-SCOPE | G executability | `tests/test_cli.py` sets `pytestmark = pytest.mark.slow`; default `addopts` deselects `slow` | The targeted run without `-o addopts=""` deselected all of `tests/test_cli.py`, including the sibling `--to-aw` install tests the plan relies on. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-04, Required tests, and V-04 use `-o addopts=""` and require `0 failed`. |
| PR-003 | LOW | IN-SCOPE | R1 references | `.aw/records/plans/executed/20261121-41siy-haq11-01-54ges-fiq48-...ipd.md` (`Status: executed`); `git log` names `f4792a7e4` | The plan cited `54ges-fiq48` as approved and in `pending/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Conventions, F-03, Deferred, OQ-01, and the gate state that the dependency is executed and satisfied. |
| PR-004 | MEDIUM | IN-SCOPE | Completeness of the stated goal | Patched probe with a tracked `.agents/docs/notes.md`: `.aw/records/docs` exists, `attention.uninventoried-tree` remains | A user file under `.agents/docs/` still breaks `aw attention` after this fix. The Goal implied otherwise. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Goal and Deferred row 2 state the measured residual and recommend a separate backlog item; scope is unchanged per backlog `90gip-yat40`. |
| PR-005 | LOW | IN-SCOPE | V precision | Patched `build_migration_map`: `agents:docs` and `agents:records/docs` directory entries map to `records/docs` (`migrate`) | "zero file items map to `records/docs/...`" could be read as zero items of any kind, an assertion that would fail. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 pins `kind == "file"` and explains the harmless directory entries. |
| PR-006 | LOW | IN-SCOPE | Lifecycle | `aw ipd finalize --help` validates a matching `aw ipd begin` receipt | The post-gate clause ran finalize without begin. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Runner-owned, or begin, then commits, then finalize by hand. |
| PR-007 | LOW | IN-SCOPE | Reference accuracy | Probe: E-03 fixture install plus attention took 1.37 s wall serially | The plan asserted full installs "exceed" 2 s. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded to "near" the threshold with the measurement; keeping the test slow-marked and allowlisted is still correct. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should E-04 treat repository gates that are red for unrelated reasons? | Baseline-and-compare for `aw check all`; do not gate on `make test-all` | Require both to pass (rejected: unreachable at HEAD); drop the checks (rejected: loses regression signal) | PR-001 measurements | yes |
| D-2 | Should this plan also fix user files under `.agents/docs/`? | No: document the residual and recommend a separate backlog item | Widen scope to route or skip all `.agents/docs/*` files (rejected: user-data placement is a human decision, and backlog `90gip-yat40` scopes only the README) | PR-004 probe; backlog `90gip-yat40` acceptance criteria | yes |
| D-3 | Review tier | standard | simple (rejected: Step T question 5 is partly yes, since `remove` now deletes a tracked file) | Step T answers | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: 98dic-rid51 (reviewed; APPROVE WITH REVISIONS APPLIED; PR-001..PR-007 FIXED)
- NOT REVIEWED: (none)


## Round 2

This re-review ran non-interactively in an isolated review-sweep lane worktree (run `run-20261204T173856Z-3292167`, HEAD `5951589ae`). The target plan `.aw/records/plans/pending/20261121-skipreadmefix-01-98dic-rid51-skip-legacy-agents-docs-readme-md-in-layout-migration-and-ve.ipd.md` was committed and unmodified on entry, so no pre-review snapshot commit was made. `aw ipd lint --phase author --agent` returned `clean` (`0` findings) before edits, and `aw ipd lint --phase review-finalize --agent` returned `clean` (`0` findings) after edits.

Re-verification against current HEAD `5951589ae` (post-`metadata-v2` cutover) checked `agent_workflows/layout_inventory.py`, `agent_workflows/layout_migration.py`, `agent_workflows/engine.py`, `tests/test_layout_inventory.py`, `tests/test_layout_migration.py`, `tests/test_awphysical_tools.py`, `tests/test_m0001_layout_stage.py`, `tests/test_cli.py`, and `tests/slow_allowlist.txt`, and ran an in-memory scratch probe of the `E-03` fixture:

- **The bug still reproduces and the fix still passes post-`metadata-v2`.** Running `cli.main(["install", str(repo), "--to-aw", "--yes"])` on the `E-03` fixture unpatched returned `install_rc=0`, `.aw/records/docs` present, `attention_valid=False`, and `attention --check` exit `1`. With `E-01`'s classification branch applied in memory, `install_rc=0`, `.aw/records/docs` absent, `.agents/docs` absent, `.aw/records/README.md` present, `git ls-files` empty for `.aw/workflow-artifacts` and `workflow-artifacts`, `git check-ignore -v` attributed to `.aw/.gitignore:59:/workflow-artifacts/`, `attention_valid=True` (`violations=[]`), and `attention --check` exit `0`.
- **Gate status shifted since Round 1.** `tests/test_runner_resume_clears_stop.py` now passes (`13 passed`, `0 unlisted slow tests`). `aw check all --agent` exits `1` with `11` errors (none at a `scope_paths` file or at `98dic-rid51`). `python3 -m mypy agent_workflows/layout_inventory.py` passes (`Success: no issues found in 1 source file`), and the repository now enforces mypy via pre-commit and the lane integration gate.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Step T

1. No: no spec, CLI flag, output format, or config key changes. Migration output for one legacy file aligns with the existing `20260817-35goj-giy58-01` layout.
2. No: `agent_workflows/layout_inventory.py` is not a listed guard module, though its output informs what `remove` deletes.
3. No: 4 E-items in 3 task groups, one production module.
4. Yes: `scope_paths` in `.aw/records/meta/98dic-rid51.jsonl` lists all four touched files.
5. Yes, partly: under `remove` the migration deletes an unmodified tracked `.agents/docs/README.md` after backing it up.

Tier: standard.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Concern | Called `54ges-fiq48` an "approved dependency" and used legacy `Work-Kind`/`Priority`/`Blocks-Release` labels | Cites `54ges-fiq48` as executed (`f4792a7e4`) and uses `metadata-v2` field names (`work_kind`, `priority`, `blocks_release`) | PR-010 |
| E-04 | Claimed `tests/test_runner_resume_clears_stop.py` has 3 failing tests (`19nim-guc50`/`89sek-bur83`) and `aw check all` has 12 errors; lacked `mypy`; left stray `E-NEW` scaffold line; cited `- Scope-Paths:` | Adds `python3 -m mypy agent_workflows/layout_inventory.py` as command 3; drops stale `19nim-guc50` failure and 12-error claims; removes stray `E-NEW` line; references `scope_paths` via `aw show 98dic-rid51` | PR-008, PR-009, PR-010 |
| Project conventions, F-03, Proposed changes 4, Deferred, Scope check, OQ-01, Approval and execution gate | Cited legacy `- Scope-Paths:`, `- Status:`, `- Item-Dependencies:`, `- Blocks-Release:`, `- From-Backlog:` bullets and `54ges-fiq48`'s old `pending/` path | References `metadata-v2` fields in `.aw/records/meta/98dic-rid51.jsonl` (`aw show 98dic-rid51`), updates `OQ-01` path to `.aw/records/plans/executed/...54ges-fiq48...ipd.md`, and adds `mypy` in Proposed changes 4 | PR-009, PR-010 |
| Required tests / validation, V-04 | Lacked `mypy`; repeated stale `19nim-guc50` `make test-all` failure claim | Adds `python3 -m mypy agent_workflows/layout_inventory.py` and its required evidence line; keeps `make test-all` out of scope as a release-gate run without the stale failure claim | PR-008, PR-009 |

#### Issues

- None remaining. `aw ipd lint --phase review-finalize --agent` returned `clean` (`0` findings), and the plan contains no em or en dashes.

### Step R1

- Checked: every cited symbol still exists at HEAD `5951589ae` (`layout_inventory.classify_item`, `_AGENTS_RECORD_SUBDIRS`, `_RECORDS_SUBPATH_REWRITES`, `_flatten_records_subpath`, `build_migration_map` line 955 `if not preserve_in_place:`, `MigrationManager.execute_migration`, `apply_embedded_stage_one`, `project_stage_one_to_scratch`, `_handle_leftovers`, `_is_removable_leftover`, `commit_paths`, `_summarize_planned_groups`, `_perform_move_untracked`, `engine.collect_scaffold_members`, `engine.ensure_plans_readmes`, `engine.ARTIFACTS_DIR`, `InstallMigrationResidueSweepTests.test_agents_readme_disposition_per_leftover_mode`, `test_every_legacy_agents`, `test_e03_infrastructure`, `Order15CliTests::test_install_legacy_repo_to_aw_flag`, spec `20260817-35goj-giy58-01`, and executed plan `54ges-fiq48`).
- Found: stale `tests/test_runner_resume_clears_stop.py` failure and `12 errors` count in `E-04` and `Required tests / validation` (PR-008); stale `54ges-fiq48` `pending/` path in `OQ-01`, stale `approved dependency` wording in `Concern`, legacy body-bullet metadata syntax after `metadata-v2` cutover, and a leftover `E-NEW` scaffold line after `E-04` (PR-010).

### Step R2

- Checked: E/V bijection remains 4/4 (`E-01`..`E-04` -> `V-01`..`V-04`), `highest_e_allocated: 04` unchanged, dependency graph `E-01 -> E-02, E-03 -> E-04` acyclic, `from_backlog: 90gip-yat40`, `blocks_release: next`, `item_dependencies: [executed:54ges-fiq48]`, and `scope_paths` unchanged and complete.
- Found: `E-04`, `Required tests / validation`, and `V-04` omitted `python3 -m mypy agent_workflows/layout_inventory.py`, which is now gated by pre-commit and lane integration (PR-009).

### Step R3

- Checked: `MigrationManager` leftover handling and rollback paths are unchanged at HEAD `5951589ae`; no new destructive, subprocess, network, or untrusted-input surface introduced. No security finding.

### Step R4

- Checked (simplicity and tests): the two-site `layout_inventory.py` change remains minimal and clean; `E-02` and `E-03` test observable outcomes with zero source-reading assertions; the live scratch probe confirmed `E-03` passes end-to-end post-`metadata-v2`.

### Step S5

- Checked: no human-owned open question blocks `98dic-rid51`. `OQ-01` and `OQ-02` remain resolved. Routing arbitrary non-`README.md` user files under `.agents/docs/` remains explicitly deferred per backlog `90gip-yat40`.

### Pass 2

- Re-read the revised plan after applying all Round 2 edits: zero em/en dashes, zero leftover `E-NEW` or stale `19nim-guc50`/`89sek-bur83`/`12 errors` text, zero stale `pending/` path for `54ges-fiq48`, zero legacy body-bullet metadata references outside `OQ-01`/`OQ-02`'s required `- Status: resolved` subfields, and `aw ipd lint --phase review-finalize --agent` returned `clean` (`0` findings).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-008 | MEDIUM | IN-SCOPE | R1/V accuracy | `python3 -m pytest tests/test_runner_resume_clears_stop.py` passed (`13 passed`); `aw check all --agent` at `5951589ae` reported `11` errors (none at a `scope_paths` file or `98dic-rid51`) | `E-04` and `Required tests / validation` cited stale Round-1 gate facts (`tests/test_runner_resume_clears_stop.py` 3 failures under `19nim-guc50`/`89sek-bur83`, and `12 errors` in `aw check all`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed the stale `19nim-guc50` failure and 12-error count claims; kept baseline-and-compare for `aw check all --agent` and release-gate rationale for excluding `make test-all`. |
| PR-009 | MEDIUM | IN-SCOPE | G executability | `CHANGELOG.md` documents the `mypy` pre-commit hook and lane integration gate; `python3 -m mypy agent_workflows/layout_inventory.py` passed (`0` issues) | `E-04`, `Required tests / validation`, and `V-04` did not run `mypy` on the modified production module before committing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `python3 -m mypy agent_workflows/layout_inventory.py` to `E-04`, `Proposed changes`, `Required tests / validation`, and `V-04`. |
| PR-010 | LOW | IN-SCOPE | R1 references / post-cutover drift | `54ges-fiq48` is in `.aw/records/plans/executed/`; `98dic-rid51` migrated to `metadata-v2` (`.aw/records/meta/98dic-rid51.jsonl`); line 72 had `Add further leaves as - [ ] E-NEW...` | `Concern` still called `54ges-fiq48` approved, `OQ-01` still cited `pending/...54ges-fiq48...`, multiple sections cited legacy `- Scope-Paths:` / `- Status:` body bullets, and a stray scaffold boilerplate line remained after `E-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Concern` and `OQ-01` to executed `54ges-fiq48`, aligned metadata references to `metadata-v2` (`aw show 98dic-rid51`), and removed the stray `E-NEW` boilerplate line. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-4 | Should `E-04` gate on `make test-all` now that `tests/test_runner_resume_clears_stop.py` passes? | No: keep `make test-all` out of scope as a release-gate run, and drop the stale `19nim-guc50` failure claim | Require `make test-all` in `E-04` (rejected: thorough-tier suite belongs to the release gate, not a single bug-fix plan, and `E-04` already runs the affected slow suites explicitly with `-o addopts=""`) | PR-008 measurement and Round 1 D-1 rationale | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: 98dic-rid51 (reviewed Round 2; APPROVE WITH REVISIONS APPLIED; PR-008..PR-010 FIXED)
- NOT REVIEWED: (none)

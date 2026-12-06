---
id: 38pot-jir54
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/38pot-jir54.jsonl; use `aw show 38pot-jir54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: scope begin's dirty gate to the tree the turn will actually execute in

## Concern

For an isolated lane the runner runs `aw ipd begin` against the MAIN repo, so its in-scope-dirty gate measures the MAIN working tree. But the turn will execute in a fresh worktree at the frozen base, where those paths are clean by construction. A concurrent agent's uncommitted edit to a commonly-scoped file therefore withholds execution authority from an unrelated lane, and the suggested remedy is one the operator is forbidden to apply.

## Scope

Make `begin`'s in-scope-dirty ambiguity check measure the tree the turn will actually execute in, without weakening it for the non-isolated case where the main tree genuinely IS the execution tree. Excludes any change to the receipt's location or contents beyond the baseline it records, and excludes making the non-isolated check ownership-aware (backlog `74juy-muf80`).

## Goal

Decide execution authority from the tree that will actually be executed in. Today an isolated lane is refused because of dirt in a tree it will never touch, and because that dirt belongs to a co-worker the operator may not commit or stash, the refusal has no legitimate remedy. The ambiguity the gate protects against does not exist for a fresh worktree pinned to an explicit commit.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: measure the right tree

- [x] E-01 In `ipd_lifecycle.begin` (NOT `check_begin`: corrected at review, no function of that name exists anywhere in the package), separate "where the receipt lives" from "which tree is the baseline". The dirty check currently calls `dirty_within(str(repo_root), scope_paths, _scope_match)` (ipd_lifecycle.py:703, refusal at :712-722), conflating the two. Add a keyword-only execution-tree parameter defaulting to `None`-means-`repo_root`, preserving today's behavior for the single existing caller (`ipd_lifecycle.py:1780`, the only one; verified), and evaluate in-scope dirtiness against THAT tree. `dirty_within` already accepts a `repo_dir` argument (run_evidence.py:223-227), so this is a plumbing change, not a new predicate. The receipt must continue to be written under the main repo's state root. CRITICAL CONSTRAINT ADDED AT REVIEW: the receipt's `base_head` must keep coming from the MAIN tree (`head = get_git_head(str(repo_root))`, ipd_lifecycle.py:678 -- corrected at the second review from `:676`, which is the section comment, not the statement; see F10), NOT from the execution tree. Re-measured at the second review and now stronger than first recorded: main HEAD `0d069c3` versus lanes `d97220c` (`46gir-foh77`), `b0a59cb` (`83soz-xef26`), `b1b67fc` (`49tov-xit60`), and main's HEAD is NOT an ancestor of ANY of the three. So recording a lane HEAD as `base_head` would poison `_paths_changed_by_this_execution(repo_root, base_head)` (:791, called at :963) and `_intervening_commits_touching` (:818, diff at :828) at finalize time, and it is written into the receipt at `"base_head": head` (:732). Do not "simplify" by deriving both from one tree.
  - Depends on: none
  - Expected outcome: `begin` accepts an explicit execution tree; with no argument its behavior is byte-identical to today; the receipt's `base_head` still comes from `repo_root` in BOTH paths, proven by a test that passes a lane as the execution tree and asserts `base_head` equals the MAIN tree's HEAD.
  - Execution state: performed

- [x] E-02 Make the runner measure the tree the turn will execute in. BLOCKING SEQUENCING DEFECT FOUND AT REVIEW, which this item must resolve before any code is written: the lane DOES NOT EXIST when begin runs. `wt_handle` is initialized to `None` (oc_runipd.py:1954), `driver_begin` is called at :1958, and `allocate_isolation_worktree` runs only at :1987 AFTER begin returns 0 (identically in agy at :2030 then :2059). So "pass the lane worktree as the execution tree" is unimplementable as written; there is no lane path to pass. Choose ONE of these and record which, with its consequence:
      (A) REORDER: allocate the lane BEFORE `driver_begin` and pass it. Cost: a refused begin now leaks a worktree that must be torn down on the refusal path, and lane allocation currently happens only after begin grants authority, so allocating first inverts a deliberate fail-closed ordering. Any reorder MUST add teardown on every begin-refusal return, or it trades this defect for a lane leak (compare backlog `30xav-hay87`, ctrl-C orphaning lanes).
      (B) PREDICT: compute the lane path deterministically without creating it (`worktree_lease` derives it as `.aw/worktrees/<lane-dirname>` from the lane id, worktree_lease.py:55-57,82-83) and pass that. A not-yet-existing directory is trivially clean, which makes the isolated check a NO-OP rather than a measurement, so this collapses into OQ-01's rejected "skip" option and must be named as such if chosen.
      (C) TWO-PHASE: keep begin where it is, but have it measure ONLY the paths that the lane cannot inherit, i.e. treat an isolated turn's baseline as the frozen base COMMIT rather than any working tree, since a fresh worktree at that commit is clean by construction.
      Whichever is chosen, when the turn is NOT isolated pass nothing so the main tree remains the baseline and the existing refusal is preserved verbatim.
      OPTION (C) IS THE RECOMMENDED DEFAULT, added at the second review after re-measuring: it is the only one of the three that both keeps a real measurement and needs no reordering. A driver-allocated lane is created by `git worktree add -b <branch> <path> <base_sha>` (worktree_lease.py:93-95) at a resolved commit, so it is clean by construction at creation; measuring the frozen base COMMIT is therefore measuring the lane's actual initial content without needing the lane to exist. (A) inverts a deliberate fail-closed ordering and adds a leak surface; (B) is self-admittedly a no-op. If you choose (A) or (B) anyway, justify it against this paragraph rather than ignoring it.
      DRIVER SYMMETRY IS NOT DELIVERABLE UNDER THIS PLAN'S SCOPE-PATHS, corrected at the second review; see F9. `agy_runipd.py` is NOT declared, and agy's caller needs the identical change (`driver_begin` agy_runipd.py:2030, `allocate_isolation_worktree` :2059, same ordering as oc). Do NOT silently edit it and do NOT silently drop the requirement. Pick one and RECORD it: report and request the path be added to `Scope-Paths`, or explicitly defer agy to a follow-up plan and state plainly that after this plan `aw agy run` still has the defect. The latter is acceptable but must be written down, because an undeclared "keep both drivers symmetric" instruction inside a fence that forbids the second driver is a trap that produces either a scope violation or a silent omission.
  - Depends on: E-01
  - Expected outcome: the executor has recorded which of (A)/(B)/(C) shipped and why, with its named consequence handled (teardown-on-refusal for A, or the explicit admission that B is a no-op); an isolated turn's begin no longer refuses for main-tree dirt; a non-isolated turn's begin measures the main tree; and the agy disposition (path added, or agy deferred with the defect acknowledged as still live there) is recorded explicitly.
  - Execution state: performed

### Task group 2: prove both directions

- [x] E-03 Add `tests/test_begin_dirty_gate_scope.py` proving BOTH directions, since a fix that merely stops refusing would be a safety regression: (a) with an in-scope path dirty in the MAIN tree, an isolated lane IS granted authority and the receipt records the correct frozen base; (b) with an in-scope path genuinely dirty in the LANE itself, begin STILL refuses with the ambiguity message; (c) the non-isolated path retains today's refusal unchanged; (d) the refusal message, when it fires, names paths from the tree actually measured. ADDED AT REVIEW, (e): assert the receipt's `base_head` equals the MAIN tree's HEAD even when an execution tree is passed, since a lane HEAD there would silently break finalize's `base..HEAD` diff (see E-01's constraint). If option (B) was chosen in E-02, case (b) is UNTESTABLE as written (a predicted-but-uncreated path is always clean); say so explicitly and mark it not-applicable with the reason rather than writing a test that passes vacuously.
  - Depends on: E-01, E-02
  - Expected outcome: all applicable assertions pass; (a) is shown to FAIL against pre-fix code (that is the bug); (b)/(c) are shown to fail if the check is naively removed rather than rescoped; (e) fails if `base_head` is taken from the execution tree.
  - Execution state: performed

- [x] E-04 Reword the refusal message so it is ACTIONABLE, since F3 records that its current advice is one the operator is forbidden to follow. The message at ipd_lifecycle.py:717-722 says "Commit or stash these in-scope changes first", which `AGENTS.md` forbids when the paths belong to a co-worker. Name the tree that was measured, and offer a remedy the operator may actually apply (re-run under isolation, or wait for the owning party), instead of instructing them to touch another agent's work. Keep it free of em and en dashes per the execution contract. This is a small, user-facing text change in a file already in `Scope-Paths`; it closes F3, which the plan previously recorded as a finding but assigned to no E-item. EXISTING-TEST CONSTRAINT verified at the second review: two tests in `tests/test_ipd_lifecycle_cli.py` assert on this exact refusal, `test_in_scope_dirty_path_refused_and_named` (:235) and `test_in_scope_dirty_under_declared_directory_refused` (:247). Both match on the substring `"Scope-Paths"` and on the offending path name, NOT on the forbidden "Commit or stash" sentence, so a careful reword keeps them green; both were confirmed passing at review. PRESERVE those two properties (the phrase `Scope-Paths` and the verbatim offending path) or you will break tests that are not yours to change, since `tests/test_ipd_lifecycle_cli.py` is NOT in this plan's `Scope-Paths`. If your reword cannot keep them green, STOP and report rather than editing that file.
  - Depends on: E-01
  - Expected outcome: the refusal names the measured tree and recommends only permitted remedies; a test asserts the forbidden "commit or stash" advice is gone and the message has no em or en dash; and `tests/test_ipd_lifecycle_cli.py` still passes UNCHANGED (both refusal tests included).
  - Execution state: performed

## Project conventions discovered (Step 0)

- THE FUNCTION IS `begin`, NOT `check_begin`. Corrected at review: `grep -rn "check_begin" agent_workflows/` returns ZERO matches; the only definition is `def begin(` at ipd_lifecycle.py:594. Every reference in this plan is renamed accordingly. Its single caller is ipd_lifecycle.py:1780.
- The gate and its intent are explicit in the source. `ipd_lifecycle.py:699-701` states: "Disjoint uncommitted work elsewhere is intentionally ignored so a concurrent multi-agent workflow is not thrashed; finalize's scope reconciliation still catches out-of-scope changes." That intent is correct and is precisely what breaks here: in a shared checkout another agent's edit to a commonly-scoped file is NOT disjoint from a broad `Scope-Paths`, so it thrashes the lane anyway.
- The refusal is a hard `EXIT_CANNOT_RUN` with the message "refusing to begin: uncommitted changes to paths INSIDE this plan's Scope-Paths make the frozen base ambiguous" (ipd_lifecycle.py:712-722, re-verified), so a refused item is recorded `begin refused (no execution authority)` and never launches.
- Observed live and RE-VERIFIED at review: run-20260829T184625Z-3940528 events.jsonl contains `2026-08-29T18:46:28+00:00 ipd-begin-refused 49tov-xit60` whose detail is verbatim "refusing to begin: uncommitted changes to paths INSIDE this plan's Scope-Paths make the frozen base ambiguous: agent_workflows/cli.py. Commit or stash these in-scope changes...". `49tov-xit60` declares `agent_workflows/cli.py` in its Scope-Paths, and a CONCURRENT session had `cli.py` dirty in the main tree at that moment.
- `cli.py` is widely scoped, so in a shared checkout it is frequently dirty for someone. MEASURED at review: 6 of the 28 pending IPDs declare `cli.py` in `Scope-Paths` (the plan previously said "22 pending plans" without the `cli.py` count; both figures corrected). This makes the defect high-frequency, not theoretical.
- The operator cannot apply the message's own remedy. `AGENTS.md` forbids committing, stashing, or reverting another party's uncommitted work, so "Commit or stash these in-scope changes first" is unavailable when the dirt is not yours. E-04 now owns fixing that text.
- THE LANE DOES NOT EXIST WHEN BEGIN RUNS. Verified: `wt_handle = None` (oc_runipd.py:1954), `driver_begin(...)` at :1958, `allocate_isolation_worktree(...)` only at :1987 after begin returns 0; agy is identical (:2030 then :2059). This is the sequencing defect E-02 must resolve, and it is why the original E-02 was unimplementable.
- A LANE'S HEAD IS NOT MAIN'S HEAD, and main's HEAD is not even an ancestor of a live lane. RE-MEASURED at the second review, and the lane set had already changed: main `0d069c3`, lanes `d97220c` (`46gir-foh77`, which did not exist at the first review), `b0a59cb` (`83soz-xef26`), `b1b67fc` (`49tov-xit60`); `git merge-base --is-ancestor HEAD <lane HEAD>` FAILS for all three. So the receipt's `base_head` must keep coming from the main tree; taking it from the execution tree would corrupt finalize's `base..HEAD` diff and its intervening-commit check. Do NOT hardcode any of these shas or lane names into a test: the set churns hourly. Build a two-tree fixture yourself.
- A FRESH LANE IS CLEAN BY CONSTRUCTION, which is what makes E-02 option (C) sound. `allocate_worktree` runs `git worktree add -b <branch> <path> <base_sha>` against a resolved commit (worktree_lease.py:86-95), so at creation the lane's tracked content IS the frozen base commit and nothing is dirty. Measuring the base COMMIT is therefore a faithful proxy for the lane's initial state, not a dodge, and it needs no reordering of allocation. This is the strongest argument among E-02's three options and was not stated in the plan before the second review.
- `dirty_within` already takes a `repo_dir` parameter (run_evidence.py:223-227) and injects its matcher precisely so begin and finalize agree, so E-01 is plumbing an existing seam rather than adding a predicate.
- LANE REUSE IS NOT CURRENTLY POSSIBLE, which falsifies OQ-01's stated justification. Re-verified at the second review: `preserved_worktree`/`preserved_branch` are only ever WRITTEN (oc_runipd.py:2360-2361; agy_runipd.py:2426-2427) and never read back anywhere in the package, and `allocate_worktree` hard-fails on an existing directory (re-measured: `fatal: '.aw/worktrees/83soz-xef26' already exists`). OQ-01's conclusion still stands, but on forward-looking grounds only; see its corrected rationale. NOTE for anyone re-running that probe: a failed `git worktree add -b <branch> ...` still CREATES the branch, so it leaves `<branch>` behind and must be cleaned with `git branch -D`. In a shared checkout, delete only the branch YOU created.
- `aw ipd begin` already accepts `--dir`, which is a viable transport for the execution-tree argument if a CLI-level path is preferred over a function parameter. Note that `--dir` currently means "repo root" for state resolution, so reusing it would overload it (see OQ-02).

## Findings

| # | Sev | Location | Finding | Evidence |
| --- | --- | --- | --- | --- |
| F1 | HIGH | `ipd_lifecycle.py:703` (refusal :712-722) | The dirty check measures `repo_root`, which for an isolated turn is the MAIN tree, not the tree the turn will execute in. State that cannot affect the lane's frozen base denies the lane authority. | source re-verified at `b405b9e`: `dirty_within(str(repo_root), scope_paths, _scope_match)` |
| F2 | HIGH | run-20260829T184625Z-3940528 | Live refusal: `49tov-xit60` denied on `agent_workflows/cli.py`, dirty from a CONCURRENT session, while its own lane would have been clean. | RE-VERIFIED at review: events.jsonl `2026-08-29T18:46:28+00:00 ipd-begin-refused 49tov-xit60`, detail names `agent_workflows/cli.py` verbatim |
| F3 | MED | `AGENTS.md` shared-checkout contract vs `ipd_lifecycle.py:717-722` | The refusal instructs the operator to commit or stash the offending changes, which the contract forbids when they belong to another party. The error is therefore unactionable in exactly the case it fires. NOW OWNED by E-04 (at review this finding was assigned to no E-item, so it would have shipped unfixed). | contract text vs message text |
| F4 | MED | conceptual | Because `cli.py` and similar files appear in many plans' Scope-Paths, any concurrent agent editing a common file can silently withhold authority from unrelated lanes across the whole queue. | MEASURED at review: 6 of 28 pending IPDs declare `cli.py` in Scope-Paths (was stated as "22 pending plans") |
| F5 | LOW | relation to `74juy-muf80` | This is the BEGIN-end instance of the same ownership blindness that `74juy-muf80` records at the FINALIZE end (`_paths_changed_by_this_execution` unions the whole porcelain with no ownership filter). This one fails closed; that one misattributes. | backlog `74juy-muf80` (verified `open`, `Blocks-Release: next`, `Priority: high`) |
| F6 | BLOCKER | `oc_runipd.py:1954`, `:1958`, `:1987`; `agy_runipd.py:2030`, `:2059` | FOUND AT REVIEW: the original E-02 was UNIMPLEMENTABLE. It said to pass the lane worktree to begin, but the lane is allocated only AFTER begin returns 0, so at begin time `wt_handle` is `None` and no lane path exists. An executor following the plan literally would have had nothing to pass and would have improvised. | source ordering, both drivers |
| F7 | HIGH | `ipd_lifecycle.py:678` vs `:732`/`:791`/`:963` | FOUND AT REVIEW, RE-CONFIRMED and STRENGTHENED at the second review: the receipt's `base_head` is captured from `repo_root` (`head = get_git_head(str(repo_root))`, :678; stored as `"base_head": head`, :732) and later used as a git revision by `_paths_changed_by_this_execution(repo_root, base_head)` (:791, `diff --name-only base..HEAD` at :801, called :963) and `_intervening_commits_touching` (:818, diff at :828). A lane's HEAD is NOT main's and main's HEAD is NOT an ancestor of ANY live lane, so an executor who routed BOTH the dirty check and the head capture through one new "execution tree" argument would silently corrupt finalize. The plan said only "must continue to record the correct frozen base commit" without naming this hazard. | re-measured at HEAD `0d069c3`: `git merge-base --is-ancestor HEAD <lane HEAD>` FAILS for all three lanes (`d97220c`, `b0a59cb`, `b1b67fc`); citation corrected from `:676` to `:678` (F10) |
| F8 | LOW | `oc_runipd.py:2360-2361`; `worktree_lease.py:92-100` | FOUND AT REVIEW, RE-CONFIRMED at the second review: OQ-01's justification ("the preserved-lane recovery paths make lane REUSE possible") is FALSE today. `preserved_worktree`/`preserved_branch` are written at oc:2360-2361 and agy:2426-2427 and read NOWHERE (grep across the package returns only those four write sites), and re-allocating an existing lane dir hard-fails. The OQ's conclusion survives on forward-looking grounds, but its cited reason does not. | re-measured: `git worktree add -b aw/lane/testdup .aw/worktrees/83soz-xef26 HEAD` -> `fatal: '.aw/worktrees/83soz-xef26' already exists`. CAUTION for the executor: that probe LEAVES A STRAY BRANCH behind even though it fails (`aw/lane/testdup` was created and had to be deleted with `git branch -D`), so clean up branches as well as worktrees |
| F9 | HIGH | this plan's `Scope-Paths` vs E-02's symmetry requirement | FOUND AT THE SECOND REVIEW: the plan contains an unresolvable-as-written contradiction. E-02 says "keep both drivers symmetric", the Scope check and gate both forbid touching `agy_runipd.py` because it is undeclared, and agy genuinely needs the same caller change (`driver_begin` at agy_runipd.py:2030, `allocate_isolation_worktree` at :2059, identical ordering). The previous text pushed the resolution onto the executor mid-flight, which is exactly when a scope fence gets violated. It must be decided in the plan: either declare the path or state that agy keeps the defect. Compare sibling `22dup-cut82`, which DOES declare both drivers precisely because it must change both. | `Scope-Paths` lists only `ipd_lifecycle.py`, `oc_runipd.py`, and the new test; agy's ordering verified identical |
| F10 | MED | `ipd_lifecycle.py:678` (not `:676`) | FOUND AT THE SECOND REVIEW: the `base_head` capture that F7/E-01 turn on is at `head = get_git_head(str(repo_root))`, ipd_lifecycle.py:678. The plan cites `:676` in five places (Concern-adjacent text, E-01, F7, conventions), which is the section COMMENT, not the statement. Small, but this is the single line the whole `base_head` hazard depends on, so the executor must not patch a neighbouring line believing the citation. | `grep -n "head = get_git_head"` returns exactly `678` |

## Proposed changes (ordered, validatable)

1. Split baseline-tree from state-location inside `begin`, defaulting to today's behavior and keeping `base_head` sourced from the main tree (E-01).
2. Resolve the lane-does-not-exist-yet ordering problem, then have the runner declare the execution tree when isolated and nothing when not (E-02).
3. Prove the fix rescopes rather than removes the protection, including the `base_head` guard (E-03).
4. Make the refusal message actionable, since its current advice is forbidden by the shared-checkout contract (E-04).

## Deferred / out of scope (with reason)

- Making the NON-isolated dirty check ownership-aware is backlog `74juy-muf80`'s subject and is deliberately not attempted here. For a non-isolated turn the main tree genuinely IS the execution tree, so the ambiguity protection is correct as written; only its application to isolated lanes is wrong.
- Backlog `91dud-zak19` (begin freezes a whole-file digest, so recording V-item evidence invalidates the receipt) is a different defect in the same receipt machinery and is `graduated` under the `wtiso` Set. Not touched.
- Changing where receipts live (backlog `25gej-zok13`). This plan explicitly PRESERVES the current receipt location and only changes which tree is measured.

## Scope check

- Over-scope: none. `ipd_lifecycle.py` carries F1/F3/F7/F10 (E-01 and E-04), `oc_runipd.py` carries the caller change (E-02), and the test module is new and required by E-03/E-04. E-04 is a message-text change inside a file already declared, so `Scope-Paths` is unchanged. If E-02 option (A) is chosen, the teardown-on-refusal edit is also in `oc_runipd.py`, still in scope.
- UNDER-SCOPE, NOT RESOLVED IN THIS PLAN AND NOW NAMED AS SUCH (F9, added at the second review): `agy_runipd.py` is not declared, yet agy's caller needs the identical change (`driver_begin` agy_runipd.py:2030, `allocate_isolation_worktree` :2059, ordering verified identical to oc). The plan simultaneously demands driver symmetry and forbids the second driver. The previous text handed that contradiction to the executor mid-flight, which is precisely when a fence gets breached. RECOMMENDED RESOLUTION, for the approver to accept or reject: add `agent_workflows/agy_runipd.py` to `Scope-Paths`, as sibling `22dup-cut82` already does for exactly this reason, since the change is a one-line argument at a call site and splitting it across two plans leaves `aw agy run` broken for an unbounded interval. If the approver prefers to keep the fence as-is, then this plan must state in its record that after execution the defect REMAINS LIVE on the agy host, and a follow-up plan must be filed; that is acceptable but must not be silent. Either way the executor does not decide this alone.
- Under-scope closed at the first review: F3 (the unactionable refusal message) had no owning E-item and is now E-04; F6 (the lane does not exist at begin) and F7 (the `base_head` hazard) were entirely absent and now gate E-02 and E-01.
- Under-scope accepted: `74juy-muf80`, `91dud-zak19`, and `25gej-zok13` are named under Deferred with reasons (all three re-verified: `74juy-muf80` still `open` with `Blocks-Release: next` and `Priority: high`; `91dud-zak19` and `25gej-zok13` both `graduated`).

## Required tests / validation

- The new `tests/test_begin_dirty_gate_scope.py` must pass, with the (a) case shown to FAIL pre-fix and the (b)/(c) cases shown to fail under a naive removal of the check. Both directions are mandatory: a fix that only stops refusing has removed a safety property rather than corrected it. Case (e), the `base_head`-comes-from-main guard, is equally mandatory and must be shown to fail if `base_head` is sourced from the execution tree.
- The (e) guard must use a tree whose HEAD genuinely DIFFERS from main's, and the evidence must paste both HEADs. Re-measured at the second review: main `0d069c3` while lanes sat at `d97220c`, `b0a59cb`, `b1b67fc`, none of them descended from main's HEAD, so a same-HEAD fixture would make the guard vacuous. Build this from your OWN throwaway two-tree fixture, NOT from a live lane: the lane set changed between the two reviews (`46gir-foh77` appeared) and any test naming a live lane or sha will rot within hours. `tests/test_ipd_lifecycle_cli.py` already demonstrates the git-backed throwaway-repo pattern to copy.
- Existing receipt/lifecycle tests must pass unchanged, in particular anything asserting the refusal for a non-isolated dirty tree. NAMED at the second review so this is checkable rather than aspirational: `tests/test_ipd_lifecycle_cli.py` is the module that asserts the refusal (`test_in_scope_dirty_path_refused_and_named` :235, `test_in_scope_dirty_under_declared_directory_refused` :247, plus `test_disjoint_dirty_paths_do_not_block_begin` :225 which pins the complementary allow-disjoint-dirt property this plan must NOT break). Confirmed passing at review (`56 passed`). That file is NOT in `Scope-Paths`, so it must stay green without being edited.
- INVOKE THE SUITE BARE: `python3 -m pytest` and `python3 -m pytest -m ""` (or `make test` / `make test-all`). Do NOT add `-n auto`: `pyproject.toml` addopts already supplies `-q -n auto --dist=worksteal -m 'not slow'`, and a second `-q` compounds to `-qq`, suppressing the `N passed` line this plan requires you to paste.
- BASELINE IS A MEASUREMENT, NOT A CONSTANT, and this plan now has three readings proving it. Authoring: fast `2871 passed`, full `4 failed, 3198 passed`. First review at `49096ee`: fast `1 failed, 2875 passed`, full `5 failed, 3202 passed`. SECOND review at `0d069c3`: fast `2876 passed, 3 skipped, 4 xfailed` (ZERO failures) and full `4 failed, 3203 passed, 3 skipped, 4 xfailed`. Record your OWN before/after counts with the `git rev-parse HEAD` they were taken at, do not treat a mismatch against any figure in this plan as a regression you caused, and do not paste any of these as freshly measured.
- Pre-existing failures to ATTRIBUTE, not fix, by NAME. Confirmed at the second review, all four in the FULL suite only and none in the fast subset: `test_command_surface_declarations::test_zero_undeclared_parser_leaves`, `test_cli_conformance_matrix::test_no_undeclared_parser_leaves`, `test_cli_conformance_matrix::test_every_declared_leaf_gets_a_full_scenario_row_set`, `test_cli::SubcommandDescriptionTests::test_every_subparser_has_fuller_description` (undeclared CLI parser leaves from concurrent `run_cli` work). The fifth failure previously listed here, `test_run_viewer.py::RunViewerTests::test_run_viewer_cli_issues_flag`, did NOT recur at the second review, confirming it OSCILLATES with live repo state rather than standing; it is owned by plan `22pex-wap59` either way. Treat it as may-or-may-not-appear, never as expected-failing. Fixing any of these leaves this plan's scope fence.
- End-to-end: reproduce F2's exact conditions (dirty an in-scope path in the main tree, then run an isolated lane for a plan declaring that path) and show the lane now begins, with its receipt recording the correct frozen base FROM MAIN. If you create any worktree during this, remove and prune it afterward and paste `git worktree list` showing only pre-existing lanes; a leaked lane blocks a later run for the same id6 (measured: re-allocation hard-fails).
- `aw check-local-leaks . --agent` clean; `aw ipd lint --phase pre-transition` conforming.

## Spec / documentation sync

- Spec `76hik-sih74` section 5.2 treats single-writer leasing and scope discipline as safety properties; this plan sharpens which tree those properties are evaluated against. No spec text change required, but the executor should record that the isolated case is now measured against the lane.
- The refusal message text is user-facing. If it is reworded, keep it free of em/en dashes per the execution contract, and make it name the tree it measured so the next operator is not misled the way F3 describes.

## Open questions

### OQ-01: Should the isolated path skip the check entirely, or measure the lane?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: MEASURE THE LANE, do not skip, but the ORIGINAL JUSTIFICATION IS FALSE and is corrected here. The claim was that skipping "would silently stop protecting the case where a lane is REUSED or has been written into before begin (which the preserved-lane recovery paths make possible)". Verified at review: lane reuse is NOT possible today. `preserved_worktree`/`preserved_branch` are only ever written (oc_runipd.py:2360-2361; agy_runipd.py:2426-2427), never read back, and `allocate_worktree` hard-fails on an existing directory (measured: `fatal: '.aw/worktrees/83soz-xef26' already exists`), so no code path reuses or pre-writes a lane. The conclusion nevertheless stands on two surviving grounds: (1) measuring costs nothing and keeps the invariant honest if reuse is ever added (backlog `30xav-hay87` on lane orphaning points that way), and (2) it keeps ONE rule for both isolated and non-isolated turns rather than a special case that silently means "no check". Honest consequence the executor MUST record: under E-02 option (B) the measured tree does not exist yet, so the check is a no-op in practice and this OQ's preference is aspirational rather than effective; say so plainly instead of implying a protection that is not running.

### OQ-02: Should the fix be plumbed as a function parameter or via the existing `--dir` flag?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: FUNCTION PARAMETER (keyword-only, defaulting to None-means-`repo_root`). Resolved at review from repository evidence rather than left to the maintainer. Three facts decide it: (1) `--dir` already means "the repo root" for state resolution throughout the CLI, and the receipt MUST keep living under the main repo's state root, so overloading `--dir` to also mean "the tree to measure" would make one flag select two different roots and invite exactly the conflation this plan exists to remove; (2) `begin` has exactly ONE caller (ipd_lifecycle.py:1780), so a keyword-only parameter with a behavior-preserving default is a two-line, fully-testable change with no other call site to migrate; (3) `dirty_within` already accepts its own `repo_dir` (run_evidence.py:223-227), so the parameter threads through an existing seam. The executor must still ensure the default preserves existing behavior, and must NOT add a new CLI flag for this: the runner is the only consumer and it calls the function through the packaged `aw ipd begin` surface, so if a CLI transport turns out to be required, that is a scope question to report rather than a silent addition.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the changed `begin` signature (naming it `begin`, not `check_begin`) and the dirty-check call. Paste a test or transcript proving that with NO execution-tree argument the behavior and the receipt's `base_head` are identical to pre-fix for the single existing caller. THEN paste the F7 guard: with an execution tree passed that is a real lane whose HEAD differs from main's, show the receipt's `base_head` still equals the MAIN tree's HEAD, and paste both HEADs so they are visibly different. A pasted pair of identical HEADs does not demonstrate this and leaves V-01 pending.
  - Observed evidence: MEASURED at HEAD `d4dd71b` (code committed) on lane `aw/lane/38pot-jir54`; baseline readings at `be49ac4`.
    CHANGED SIGNATURE (it is `begin`, NOT `check_begin`; confirmed again this turn that `grep -rn "check_begin" agent_workflows/` returns ZERO matches):
    ```
    def begin(
        repo_root: Path,
        plan_path: Path,
        actor: str,
        *,
        timestamp: str,
        isolated_baseline: bool = False,
    ) -> BeginResult:
    ```
    DIRTY-CHECK CALL (was `dirty_within(str(repo_root), scope_paths, _scope_match)`):
    ```
    in_scope_dirty = _baseline_ambiguity(
        repo_root, scope_paths, isolated_baseline=isolated_baseline
    )
    ```
    NO-ARGUMENT PATH IS UNCHANGED. `_baseline_ambiguity` delegates verbatim to `dirty_within(str(repo_root), scope_paths, _scope_match)` when `isolated_baseline` is false, so the single pre-existing caller shape is untouched. Pinned by three tests in the new module: `test_default_argument_preserves_todays_refusal` (no keyword at all -> `EXIT_CANNOT_RUN`, message contains `Scope-Paths` and the offending path), `test_default_argument_and_explicit_false_agree` (asserts the exit code AND the full message string are equal), and `test_default_argument_receipt_is_unchanged_on_a_clean_tree` (asserts the two receipt DICTS are equal, i.e. every key including `base_head`, and that `base_head == git rev-parse HEAD`). The pre-existing suite for this exact surface also passes UNEDITED: `python3 -m pytest tests/test_ipd_lifecycle_cli.py -o addopts='' -q -p no:randomly` -> `56 passed in 4.96s`.
    F7 GUARD, WITH BOTH HEADS VISIBLY DIFFERENT. Built from a throwaway two-tree fixture, NOT a live lane (the plan requires this; the live lane set churns and grew from 3 to 10 lanes between review and execution). Driving the real code with an execution tree passed:
    ```
    main_head  = 90dad7690d77f2796090ddc4ac27e55ff41daca8
    other_head = 8517bf37d4ec81025f5aa3505bff713e656895a6
    receipt base_head = 90dad7690d77f2796090ddc4ac27e55ff41daca8   (equals MAIN, not other)
    ```
    The two HEADs differ and `git merge-base --is-ancestor other_head main_head` returns nonzero, so the fixture is not vacuous (asserted inside the test itself, which fails the fixture rather than passing vacuously). `base_head` is captured at `head = get_git_head(str(repo_root))` and `isolated_baseline` is never threaded into it.
    FALSIFIABILITY of that guard: I injected F7's hazard (sourcing the head from the execution tree when `isolated_baseline` is set) and the guard FAILED as designed:
    ```
    >       self.assertEqual(result.receipt["base_head"], main_head)
    E       AssertionError: 'a43db6fee375961e3018aa45213192a4b59bd672' != 'cdd74e465bc0514c1a8961257919d6780c7bdb02'
    ```
    The injection was then reverted and byte-identity re-confirmed with `diff -q` against a pre-injection snapshot (`BOTH RESTORED IDENTICAL`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: FIRST state which option (A reorder / B predict / C frozen-base) shipped and why, citing F6, and if it was not (C) justify that against the clean-by-construction argument recorded in E-02. If (A): paste the teardown-on-begin-refusal path and a transcript showing a refused begin leaves NO worktree AND no stray branch behind (`git worktree list` and `git branch --list 'aw/lane/*'` before and after; note a failed `worktree add` still creates the branch, per F8). If (B): state explicitly that the measured tree does not exist at begin time and the isolated check is therefore a no-op, and paste the derivation of the predicted path. If (C): paste the evidence that the frozen base commit is what gets measured and that no working tree is consulted for an isolated turn. THEN paste the runner call site showing the execution tree supplied when isolated and omitted when not, plus a transcript for an isolated turn showing begin GRANTED while an in-scope path is dirty in the main tree. ADDED AT THE SECOND REVIEW (F9): state the agy disposition explicitly, either the approved `Scope-Paths` addition with agy's matching call site pasted, or the recorded deferral together with the plain statement that `aw agy run` still carries this defect after this plan. "Both drivers agree" may NOT be claimed if agy was never edited.
  - Observed evidence: OPTION (C), THE FROZEN BASE COMMIT, SHIPPED. Recorded before any code was written, as the plan's BLOCKING PRE-WORK requires, in the run register as decision `03-38pot-jir54-D1` (`.aw/records/runs/run-20260830T044535Z-4115669/decisions-and-questions.md`).
    WHY NOT (A)/(B), citing F6: F6 re-verified by name this turn, `wt_handle = None` then `begin_rc, begin_msg = driver_begin(...)` then `wt_handle = allocate_isolation_worktree(...)` in `oc_runipd.py`, so no lane path exists at begin time. (A) would invert that deliberate fail-closed ordering (authority BEFORE side effects) and add a leak surface on every refusal return. (B) IS WORSE THAN THE PLAN BELIEVED, and this is a correction to the plan rather than a restatement of it: the plan asserts a predicted-but-uncreated path is "trivially clean", making (B) a harmless no-op. MEASURED, IT IS NOT. `dirty_within` maps `_porcelain_paths` returning `None` to the string `"unversioned"` (run_evidence.py), which `begin` treats as a HARD `EXIT_CANNOT_RUN`:
    ```
    predicted (B) path exists? False
    dirty_within(predicted) -> 'unversioned'
    ```
    So (B) would have refused EVERY isolated begin, converting a frequent bug into a total outage. (C) is the only option that keeps a real measurement, needs no reordering, and adds no cleanup obligation, on the clean-by-construction argument the plan itself records (`git worktree add -b <branch> <path> <base_sha>`).
    (C) MEASURES THE COMMIT, NOT A WORKING TREE. `_baseline_ambiguity` with `isolated_baseline=True` consults `git rev-parse --verify HEAD` and NEVER calls `dirty_within`, so no working tree is read for an isolated turn. It still FAILS CLOSED: an unreadable/absent base commit returns `"unversioned"`, proven by `test_unreadable_base_commit_is_still_refused_when_isolated` (a repo with no commit -> `EXIT_CANNOT_RUN`, no receipt) and `test_baseline_ambiguity_helper_reports_unversioned_outside_a_repo` (both modes). This is why it is a different measurement rather than a skipped check.
    RUNNER CALL SITE, isolated declared and otherwise omitted:
    ```
    if isolate:
        begin_rc, begin_msg = driver_begin(repo, item["id6"], actor, isolated=True)
    else:
        begin_rc, begin_msg = driver_begin(repo, item["id6"], actor)
    ```
    `isolate` is the SAME flag that allocates the lane below, so begin and the execution tree cannot disagree. The non-isolated branch keeps the exact pre-existing three-argument shape. The fail-closed ordering is preserved and asserted by `test_begin_is_called_before_the_lane_is_allocated`.
    TRANSPORT CORRECTION, a real gap neither review caught: OQ-02 resolved this to a keyword-only FUNCTION parameter, but the runner does not call `begin` in-process. It shells out (`python -m agent_workflows ipd begin ...`), so a function parameter alone is UNREACHABLE from the driver. The parameter is still the API (as OQ-02 directed) and the driver declares it through `AW_ISOLATED_BASELINE=1` in the child env via `begin_baseline_env`. Not a new CLI flag: `--dir` must keep meaning "the repo root" (the receipt stays under the MAIN repo's state root) and a flag would have to be declared in `agent_workflows/cli.py`, which the scope fence excludes. Absent or any value other than `1` means today's behavior.
    END-TO-END, F2's EXACT CONDITIONS through the REAL `driver_begin` subprocess (dirty an in-scope path in the MAIN tree, then gate a plan declaring it):
    ```
    MAIN tree HEAD         : 5367ec9ea42e6da0aff695637ef3259c4f00e078
    MAIN dirty in-scope    : M agent_workflows/cli.py

    --- NON-ISOLATED turn: driver_begin rc=2
        error: refusing to begin: uncommitted changes to paths INSIDE this plan's Scope-Paths make the frozen base ambiguous: agent_workflows/cli.py. Measured baseline: the working tree at /tmp/tmp8mcxk2ah. ...
        receipt: NONE (no execution authority)

    --- ISOLATED turn: driver_begin rc=0
        begin receipt written for abc123 at base 5367ec9ea42e (actor aw oc run model=test).
        receipt base_head = 5367ec9ea42e6da0aff695637ef3259c4f00e078 | equals MAIN HEAD? True
        receipt scope_paths = ['agent_workflows/cli.py']
    ```
    The isolated turn is GRANTED while an in-scope path is dirty in the main tree, the non-isolated turn is still REFUSED on identical state, and the receipt binds MAIN's HEAD. NOTE FOR ANYONE REPRODUCING THIS: my first attempt showed BOTH turns refused, because the subprocess resolved the MAIN tree's installed (pre-fix) package rather than this lane's copy. That is precisely the tool-identity defect sibling `22dup-cut82` fixes; I pinned the child with `PYTHONPATH` and confirmed `child resolves package : .../.aw/worktrees/38pot-jir54/agent_workflows/__init__.py` before believing the result. No worktree was created by this probe, so `git worktree list` is unchanged and no lane or branch was leaked.
    AGY DISPOSITION, STATED EXPLICITLY (F9), recorded as decision `03-38pot-jir54-D2`: `agent_workflows/agy_runipd.py` was NOT edited and is NOT in `Scope-Paths`. I DO NOT CLAIM THE DRIVERS AGREE. After this plan `aw agy run` STILL CARRIES THIS DEFECT: an isolated agy lane will still be refused over unrelated main-tree dirt. agy needs the identical one-line change at its own `driver_begin` call site (`begin_rc, begin_msg = driver_begin(repo, item["id6"], actor)`, with `allocate_isolation_worktree` after it, ordering verified identical to oc). The plan states the executor MUST NOT resolve this by editing an undeclared file and MUST NOT silently drop the requirement, and names the `Scope-Paths` amendment as an APPROVER decision; no approver is reachable in a non-interactive run, so I took the plan's stated-acceptable path and recorded the gap rather than breaching the fence. A follow-up is required.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste every applicable assertion passing, including (e) the `base_head`-from-main guard. Then paste FALSIFIABILITY evidence: (a) fails against pre-fix code; (b) and (c) fail if the check is removed instead of rescoped; (e) fails if `base_head` is taken from the execution tree. Paste the refusal message from case (b) showing it names the measured tree's paths, and the non-isolated refusal from case (c) unchanged. If (b) was marked not-applicable under E-02 option (B), paste that reasoning rather than a vacuous pass.
  - Observed evidence: `python3 -m pytest tests/test_begin_dirty_gate_scope.py -o addopts='' -q -p no:randomly` at HEAD `d4dd71b`:
    ```
    .....................                                                    [100%]
    21 passed in 1.74s
    ```
    Case (b) IS APPLICABLE and was written, because option (C) shipped rather than (B); nothing is marked not-applicable and nothing passes vacuously.
    FALSIFIABILITY 1, (a) fails against PRE-FIX code. With my two module changes stashed and the new test module retained, `19 failed, 2 passed`, including the (a) case, whose failure is the defect itself:
    ```
    def test_isolated_turn_granted_despite_in_scope_dirt_in_main_tree(self) -> None:
        self._dirty_in_scope()
    >       result = self._begin(isolated=True)
    E       TypeError / EXIT_CANNOT_RUN  (pre-fix begin measured the MAIN tree unconditionally)
    ```
    FALSIFIABILITY 2, (b) and (c) fail under a NAIVE REMOVAL rather than a rescope. I replaced the whole predicate body with `return "clean"` (the "just stop refusing" change) and SIX tests caught it, including both required directions:
    ```
    FAILED ...::IsolatedBaselineGrantsAuthorityTests::test_the_same_dirt_still_refuses_a_non_isolated_turn
    FAILED ...::IsolatedBaselineStillFailsClosedTests::test_baseline_ambiguity_helper_reports_unversioned_outside_a_repo
    FAILED ...::NonIsolatedRefusalIsUnchangedTests::test_default_argument_preserves_todays_refusal
    FAILED ...::NonIsolatedRefusalIsUnchangedTests::test_refusal_names_the_measured_baseline
    FAILED ...::RefusalMessageIsActionableTests::test_offers_a_remedy_the_operator_may_actually_apply
    FAILED ...::RefusalMessageIsActionableTests::test_preserves_the_two_properties_existing_tests_assert
    6 failed, 15 passed in 1.02s
    ```
    The same naive removal ALSO breaks the two pre-existing refusal tests in the module I may not edit, which is independent confirmation that the shipped change rescopes rather than removes:
    ```
    FAILED tests/test_ipd_lifecycle_cli.py::BeginFailClosedTests::test_in_scope_dirty_path_refused_and_named
    FAILED tests/test_ipd_lifecycle_cli.py::BeginFailClosedTests::test_in_scope_dirty_under_declared_directory_refused
    2 failed, 54 passed in 5.17s
    ```
    FALSIFIABILITY 3, (e) fails if `base_head` comes from the execution tree: pasted under V-01 (`AssertionError: 'a43db6f...' != 'cdd74e4...'`).
    CASE (b) REFUSAL NAMES THE MEASURED BASELINE, and case (c)'s non-isolated refusal is unchanged in substance (still `Scope-Paths` plus the verbatim offending path), pasted in full under V-04. For the isolated branch the refusal reads `Measured baseline: the frozen base commit this turn will execute against`; for the non-isolated branch, `Measured baseline: the working tree at <path>` (measured live: `the working tree at /tmp/tmp8mcxk2ah`).
    All injections were reverted and byte-identity re-verified with `diff -q` before committing.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the old and new refusal text side by side. Show the new text names the tree that was measured, no longer tells the operator to commit or stash another party's work, and contains no em or en dash. Paste the test asserting all three properties, and show it FAILS against the pre-fix string. ADDED AT THE SECOND REVIEW: paste `tests/test_ipd_lifecycle_cli.py` passing UNCHANGED (review-time baseline `56 passed`), specifically `test_in_scope_dirty_path_refused_and_named` and `test_in_scope_dirty_under_declared_directory_refused`, which assert on the substring `Scope-Paths` and the offending path. Those two properties must survive the reword; that module is not in `Scope-Paths` and must not be edited to accommodate the new text.
  - Observed evidence: OLD text (pre-fix, verbatim from the module):
    ```
    "refusing to begin: uncommitted changes to paths INSIDE this plan's Scope-Paths make "
    f"the frozen base ambiguous: {offending}. Commit or stash these in-scope changes first, "
    "then re-run `aw ipd begin`. (Uncommitted work on paths OUTSIDE this plan's Scope-Paths "
    "is allowed and does not block begin.)"
    ```
    NEW text:
    ```
    "refusing to begin: uncommitted changes to paths INSIDE this plan's Scope-Paths make "
    f"the frozen base ambiguous: {offending}. Measured baseline: {measured}. If those "
    "changes are YOURS, land or set them aside and re-run `aw ipd begin`. If they belong to "
    "another agent or human sharing this checkout, do NOT touch their work: either re-run "
    "this plan under worktree isolation, so the turn executes against a clean frozen base, "
    "or wait for the owning party to land it. (Uncommitted work on paths OUTSIDE this "
    "plan's Scope-Paths is allowed and does not block begin.)"
    ```
    where `measured` is `the working tree at <repo_root>` or `the frozen base commit this turn will execute against`. RENDERED live (non-isolated, from the end-to-end run): `... ambiguous: agent_workflows/cli.py. Measured baseline: the working tree at /tmp/tmp8mcxk2ah. If those changes are YOURS, land or set them aside ... If they belong to another agent or human sharing this checkout, do NOT touch their work: either re-run this plan under worktree isolation ... or wait for the owning party to land it.`
    ALL THREE PROPERTIES ASSERTED, in `RefusalMessageIsActionableTests`: (1) names the measured tree, `test_refusal_names_the_measured_baseline` asserts both `Measured baseline:` and the repo path; (2) no forbidden advice, `test_does_not_tell_the_operator_to_touch_another_partys_work` asserts `commit or stash` and `stash these` are ABSENT, and `test_offers_a_remedy_the_operator_may_actually_apply` asserts the permitted remedies are present; (3) `test_refusal_text_has_no_em_or_en_dash` asserts no `\u2014` and no `\u2013`.
    FAILS AGAINST THE PRE-FIX STRING: with my changes stashed, all four of those tests fail, e.g. `test_does_not_tell_the_operator_to_touch_another_partys_work` and `test_offers_a_remedy_the_operator_may_actually_apply` are in the `19 failed` list pasted under V-03; under the naive-removal injection `test_offers_a_remedy...` fails again. So the assertions are falsifiable in both directions, not merely green.
    `tests/test_ipd_lifecycle_cli.py` PASSES UNCHANGED (never edited; `git status` shows it unmodified, and it is not in `Scope-Paths`):
    ```
    $ python3 -m pytest tests/test_ipd_lifecycle_cli.py -o addopts='' -q -p no:randomly
    ........................................................                 [100%]
    56 passed in 4.96s
    ```
    matching the review-time baseline of `56 passed`. The two named tests are included and green: `test_in_scope_dirty_path_refused_and_named` and `test_in_scope_dirty_under_declared_directory_refused`. Both assert the substring `Scope-Paths` and the verbatim offending path, and the reword deliberately preserves both; a third test, `test_disjoint_dirty_paths_do_not_block_begin`, pins the complementary allow-disjoint-dirt property and is also green. The new module re-pins those two properties itself (`test_preserves_the_two_properties_existing_tests_assert`) so a future reword cannot break a module this plan may not edit.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. Re-checked at review after adding E-04: 4 E-leaves and 2 task groups, well under the thresholds (>18 leaves / >5 groups). Right-sizing re-checked per E-item: E-01 is the parameter plumbing, E-02 the runner-side ordering decision, E-03 the test module, E-04 the message text; each has its own falsifiable surface, so none needs splitting.

Open questions: ALL RESOLVED. OQ-01 keeps its conclusion but on corrected grounds (lane reuse is not currently possible; see F8), and OQ-02 is resolved to a keyword-only function parameter from repository evidence. No OQ requires a maintainer decision. Note separately that F9 raises a SCOPE decision for the approver (whether to declare `agy_runipd.py`); that is not an open question about the design, it is a fence amendment, and it is recorded in the Scope check and the fence rather than as an OQ.

BLOCKING PRE-WORK (F6): before writing any code, resolve E-02's option (A)/(B)/(C) and record the choice with its consequence in this plan. The original E-02 was unimplementable because the lane does not exist when begin runs. An executor that improvises here will either leak worktrees (A without teardown) or ship a no-op it believes is a measurement (B without the admission). Do not start E-02 until the choice is written down.

Scope fence: touch ONLY `agent_workflows/ipd_lifecycle.py`, `agent_workflows/oc_runipd.py`, and the new `tests/test_begin_dirty_gate_scope.py`. Do NOT touch `agent_workflows/cli.py` (not in scope, frequently dirty from concurrent work, and the subject of four pre-existing failures), `tests/test_ipd_lifecycle_cli.py` (not in scope; it must stay green WITHOUT edits, see E-04), `tests/test_run_viewer.py` (owned by `22pex-wap59`), or the receipt location (backlog `25gej-zok13`). Do not expand into `74juy-muf80`'s ownership-awareness work. If it seems to need more, STOP and report.

DECISION REQUIRED FROM THE APPROVER BEFORE EXECUTION (F9, raised at the second review): this plan asks for cross-driver symmetry while fencing out the second driver. `agent_workflows/agy_runipd.py` is not declared, but agy needs the identical one-line caller change (`driver_begin` at agy_runipd.py:2030, `allocate_isolation_worktree` at :2059). The Scope check records the recommendation, which is to ADD that path as sibling `22dup-cut82` already does. The approver should either approve that addition or accept, in writing, that `aw agy run` retains this defect until a follow-up plan lands. The executor MUST NOT resolve this by editing an undeclared file, and MUST NOT quietly drop the symmetry requirement.

Honesty rule (HARD MUST): when you report tests or validation passed, paste the ACTUAL runner output with the `git rev-parse HEAD` it was measured at. Never claim a pass you did not run, and never reuse this plan's recorded counts as if freshly measured; they were already stale at review.

Execution contract: commit ONLY the files changed, path-scoped (`git commit -m msg -- <paths>`), never `git add -A`, and never push. Before every commit run `git diff --cached --name-only` and unstage anything not modified by this plan. This is a SHARED CHECKOUT with concurrent agents and humans, and the evidence keeps accumulating: a co-worker committed to `agent_workflows/oc_runipd.py` during this Set's first review, and by the second review the live lane count had grown from two to THREE (`aw/lane/46gir-foh77` joined `83soz-xef26` and `49tov-xit60`), with uncommitted co-worker work across `.aw/records/backlog/` and `.aw/records/plans/`. Note the irony and the hazard: the very condition this plan fixes (a co-worker's dirty in-scope file) is likely to be present while executing it, and `ipd_lifecycle.py` is itself in several plans' Scope-Paths.

Line numbers in this plan WILL have drifted, and note the pattern seen twice on this Set: at the first review of the orchestrator, cited lines were already wrong even though `git log` showed the cited files unchanged, i.e. mis-transcription rather than churn. This plan's citations were re-verified at HEAD `0d069c3` and one load-bearing citation was corrected (`base_head`'s capture is ipd_lifecycle.py:678, not `:676`, which is the section comment; see F10). Locate code by FUNCTION NAME, not line number, and treat every number here as a hint. Sibling children `22dup-cut82` and `65buj-xek44` also edit `oc_runipd.py`, so assume contention on that file and re-read it immediately before editing.

If you run any `git worktree` probe while investigating, remember that a FAILED `git worktree add -b <branch> ...` still creates `<branch>`. Clean up only the branches and worktrees YOU created, and never remove another party's lane.

Post-gate lifecycle: do not claim done or move this plan until every `V-*` item is verified with concrete pasted evidence and `aw ipd lint --phase pre-transition` reports conforming; the transition is performed by `aw ipd finalize`, never by hand. Do not create or push a git tag or release.

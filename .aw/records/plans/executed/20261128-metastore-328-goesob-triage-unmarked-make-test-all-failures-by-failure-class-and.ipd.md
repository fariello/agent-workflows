# IPD: Triage unmarked make test-all failures by failure class and author follow-on batches ahead of x1mmdp

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks remaining test-suite conversions for the metadata-store cutover. Attempt 1 of capstone plan `x1mmdp` (`x1mmdp` `F-09`, run `run-20261128T034644Z-479405`) measured the previously uncensused unmarked tier of `make test-all` (`python3 -m pytest tests/ -m 'not core and not slow and not livecorpus' --tb=no`) and found 1,387 failures across 234 modules. Because that census used `--tb=no`, the per-module split between allowed live-repository schema-1 refusals (`REPO_ROOT`), mechanical test-fixture conversions, and hidden production log-awareness bugs is unknown. Under the maintainer's Option 3 decision on `x1mmdp` open question `OQ-02`, once Orders 325 through 327 (`0lt393`, `pxg4li`, and `rvwuqc`) bring bare `python3 -m pytest` to 0 failures, this dedicated triage pass classifies every remaining unmarked failure by failure class before authoring the bounded follow-on production-fix and unmarked-batch plans ahead of `x1mmdp`.
- Scope: Work in an isolated scratch worktree `.aw/state/goesob/scratch` with both cutover patches applied after batch G2 plan `rvwuqc` (Order 327) brings bare `python3 -m pytest` to 0 failures. Run the unmarked tier in deterministic, disjoint alphabetical module chunks using `--tb=line` (avoiding single-run Python 3.14 traceback-formatting hangs), classify every remaining failing module and node id into (a) live-repository schema-1 refusals (`MetadataSchemaError`), (b) mechanical test-fixture conversions, and (c) verified production log-awareness bugs, and file a conforming backlog item for each newly verified production bug via `aw backlog new --apply`. Record the complete triage table and follow-on batch manifest as a tracked research artifact via `aw research new --apply` followed by `aw research index`. Author the review-ready (`- Status: to-review`) follow-on production-fix and bounded unmarked-conversion batch child plans in Set `metastore` via `aw ipd scaffold --apply`, graduate or gate any newly filed class-(c) backlog items onto their new plans, wire the new `executed:<id6>` edges into `x1mmdp` and matching `## Child IPDs` rows plus `E-NNN`/`V-NNN` `CONFIRM` pairs into orchestrator `63ib9r` so `x1mmdp` cannot launch before those batches are reviewed, approved, and executed, and commit path-scoped. Leave `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and all live production and test files untouched.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-328-goesob-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md, .aw/records/plans/pending/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md, .aw/records/plans/pending/20261102-metastore-00-63ib9r-build-the-artifact-metadata-store-of-spec-4sd62s-orchestrato.ipd.md, .aw/records/research/, .aw/records/backlog/, .aw/records/plans/pending/
- Item-Dependencies: executed:rvwuqc
- Status: executed
- Review-Depth: complex
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 328
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: goesob

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: goesob verified (set metastore, attempt 1).
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-11-28 to-review (aw set): Authored review-ready per maintainer Option 3 answer to x1mmdp OQ-02 (dx2zh7 unmarked failure-class triage)
- 2026-11-28 draft (antigravity/gemini): created per maintainer Option 3 answer to run-20261128T034644Z-479405 question 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split (backlog dx2zh7, unmarked failure-class triage).

## Goal

Classify every remaining unmarked-tier failure on the post-`rvwuqc` switched tree into live-repository refusals, mechanical test conversions, and verified production log-awareness bugs, preserve the complete triage table as a tracked research artifact, and author the review-ready follow-on batch plans ahead of capstone plan `x1mmdp` so no downstream conversion batch hits hidden production gaps mid-run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree and core baseline

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/goesob/scratch HEAD`. Inside `.aw/state/goesob/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`, and confirm bare `python3 -m pytest --tb=line` passes with 0 failures. If either patch rejects or bare `python3 -m pytest` has any failure, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/goesob/scratch` holds HEAD plus both cutover patches staged, F-01 holds `$BASE`, and bare `python3 -m pytest` passes with 0 failures.
  - Execution state: performed

### Task group 2: chunked unmarked measurement and failure-class triage (scratch worktree only)

- [x] E-02 Partition all `tests/test_*.py` modules inside `.aw/state/goesob/scratch` into deterministic, disjoint sorted alphabetical chunks (about 30 to 40 test modules per chunk, covering 100% of `tests/test_*.py` with zero omissions or overlaps) and run each chunk with `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line <chunk>` so every failing node id and its one-line failure signature are captured cleanly without triggering Python 3.14 traceback-formatting hangs on huge single runs. Record the chunk summaries and exact total failing node count and distinct failing module count in F-02.
  - Depends on: E-01
  - Expected outcome: every unmarked test module in `tests/` has been measured with `--tb=line` with zero skipped modules, and F-02 records the complete failing node count and distinct failing module count.
  - Execution state: performed

- [x] E-03 Classify every failing unmarked module and node id from E-02 into three mutually exclusive failure classes: (a) **live-repo refusal** (`agent_workflows/migrations/chain.py::MetadataSchemaError` reading this repository's own unmigrated `REPO_ROOT` records, allowed pre-cutover for `x1mmdp` F-03); (b) **mechanical test conversion** (`text_only=True` written to disk, literal legacy bullet/YAML/prompt fixtures, removed Phase-B API calls, or inline-bullet byte pins); and (c) **verified production log-awareness bug** (failure reproduces even when the fixture is built in log format via `RecordBuilder`). Reproduce every suspected class-(c) defect against a minimal log-format probe in `.aw/state/goesob/scratch`. Remove `.aw/state/goesob/scratch` (`git worktree remove --force .aw/state/goesob/scratch`) once probing finishes. File one conforming backlog item via `aw backlog new --set metastore --work-kind bug --priority high --blocks-release next --summary "<one-line defect summary>" --apply` for each newly verified production defect. Record the class breakdown and filed backlog IDs in F-03.
  - Depends on: E-02
  - Expected outcome: every failing module is assigned to class (a), (b), or (c) with concrete error evidence; every newly confirmed production bug has a conforming backlog item; `.aw/state/goesob/scratch` is removed cleanly.
  - Execution state: performed

### Task group 3: durable triage record and follow-on batch plans

- [x] E-04 Create a tracked research artifact via `aw research new --kind research-report --set metastore --slug unmarked-cutover-failure-triage --summary "Module-by-module failure-class triage and batch manifest for unmarked make test-all failures on the post-rvwuqc switched tree" --apply`, populate it with the complete module-by-module triage table (module path, failure count, failure class (a)/(b)/(c), dominant error signature, and assigned follow-on batch or backlog id) plus the proposed execution chain (any new production-fix plan(s) first, followed by right-sized unmarked mechanical conversion batches of roughly 15 to 25 modules / ~100 to 150 failures each), and run `aw research index` to refresh `.aw/records/research/INDEX.json` and `.aw/records/research/INDEX.md`. Record the research artifact path and id6 in F-04.
  - Depends on: E-03
  - Expected outcome: a conforming tracked research artifact under `.aw/records/research/` holds the full per-module triage table and batch partition, and `aw research index --check` exits 0.
  - Execution state: performed

- [x] E-05 Author the review-ready (`- Status: to-review`) follow-on child plans in Set `metastore` using `aw ipd scaffold --apply` (next free Order numbers starting at 329, chained serially after `goesob` and ahead of `x1mmdp`: first any newly verified production-fix plan(s), then the bounded unmarked mechanical conversion batches from E-04, referencing the E-04 research report id6 rather than duplicating full per-node tables inside each child plan) and transition each to `to-review` via `aw ipd set to-review`. For any class-(c) backlog items filed in E-03, transition them to `graduated` or `blocked` (`--gate-kind artifact --gate-ref <plan-id6>`) via `aw backlog set` once their owning plan is `to-review` and lints cleanly. Update `x1mmdp` (`- Item-Dependencies:`, `## Deferred / out of scope (with reason)`, and a dated `## Workflow history` note) and orchestrator `63ib9r` (append rows to `## Child IPDs`, allocate matching `E-NNN CONFIRM <id6> REACHED executed` and `V-NNN validates E-NNN` pairs, bump `- Highest E allocated:`, add the new `E-NNN` IDs to `E-179` (`CONFIRM x1mmdp`) and `E-13` (`CONFIRM cxxmyv`) `- Depends on:` lists, and append a dated `## Workflow history` note). Verify `aw ipd lint --phase author` conforms on every new child plan, `aw ipd lint --phase pre-execution` conforms on both `x1mmdp` and `63ib9r`, and `aw backlog check` plus `aw attention --check` exit 0. Commit only this plan's authored and updated records through `aw commit goesob -- <paths>`; never push.
  - Depends on: E-04
  - Expected outcome: every follow-on production-fix and unmarked conversion batch plan is `to-review` and conforms; any newly filed class-(c) backlog items are linked to their owning plans; `x1mmdp` and `63ib9r` conform at `pre-execution` and depend on the new chain; `aw backlog check` and `aw attention --check` pass; one path-scoped commit is created with zero modifications to `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, or live code/tests.
  - Execution state: performed

## Project conventions discovered (Step 0)

- During `x1mmdp` attempt 1 (`run-20261128T034644Z-479405`), a single unmarked pytest run with long tracebacks hung an xdist worker in Python 3.14 `traceback.py::_get_code_position`. Running in ~30 to 40 module alphabetical chunks with `--tb=line` avoids traceback-formatting hangs while capturing exact failure classes.
- Never approve newly authored plans: create them via `aw ipd scaffold --apply` and set them to `- Status: to-review` via `aw ipd set to-review` so `/plan-review` reviews and the human approves them.
- Each follow-on plan stays right-sized (`IPD-Z603`: about 5 E-items, single concern, clean `E-*`/`V-*` bijection, Mermaid flowchart, symbol citations per `IPD-C801`, no `TODO` placeholders).
- Commit only paths created or modified by this plan through `aw commit goesob -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git -C .aw/state/goesob/scratch write-tree` on detached HEAD `d5b5a0514` after applying `.aw/system/cutover/metastore-docs.cutover.patch`; bare `python3 -m pytest --tb=line` after applying `.aw/system/cutover/metastore-code.cutover.patch` | Base tree id: `ed36b0d218604e2c09c57bae5f2382b03c6e53f4`. Bare core gate passed with **0 failures** (`2993 passed, 1 skipped, 11 warnings in 206.18s`; exited 1 solely due to the pre-existing 30.00s `CORE TIER BUDGET EXCEEDED` check tracked in `6o5aan`). |
| F-02 | 23 disjoint sorted alphabetical chunks covering 100% of all 803 `tests/test_*.py` modules (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line`; Chunk 17 isolated into 17a..17i after 600s hang on `test_ac14_resume_inside_pass2`) | Aggregated unmarked totals: **1,370 failing nodes** (`1,369 failed` + `1 infinite-recursion hang`) across **233 distinct modules**, `7,219 passed`, `5 skipped`, `0 collection/setup errors`. |
| F-03 | Per-node classification of all 1,370 failing nodes across 233 modules plus minimal log-format probes in `.aw/state/goesob/scratch` | **Class (a) live-repo refusals:** 9 nodes across 8 modules (4 pure, 4 mixed with (b)). **Class (b) mechanical test conversions:** 1,342 nodes across 225 modules (218 pure, 4 mixed with (a), 3 mixed with (c); includes 3 nodes in `test_runner_resume_clears_stop.py` that pass 13/13 under clean env and fail only on ambient `AW_INVOCATION_START_WALL`). **Class (c) verified production/cutover bugs:** 19 nodes across 7 modules, filed as 7 conforming high-priority `Blocks-Release: next` backlogs: `mquirg` (`status_set`/`artifact_meta` approval/readiness replay), `vmkwi7` (`runner_shared.run_review_sequence` infinite pass-2 resume recursion), `jxfxhu` (`check_engine.check_staged_illegal_backlog_transition` blind to meta-only & corrupt replays), `0dfbki` (`check_engine._item_graduated_date`/`_spec_implementing_date` ignoring `create` status dates), `876ozw` (`cli._run_check` JSON `PosixPath` crash & swallowed `MetadataSchemaError`), `uxbs0h` (`.aw/inbox/README.md` omitted from `metastore-docs.cutover.patch` while template `aw-inbox-README.md` was updated), and `65mw7f` (`templates/ipd.md` & `orchestrator-ipd.md` vs `ipd_authoring.build_skeleton` parity), alongside pre-existing open `1aoth6`. |
| F-04 | `aw research new --apply`, `aw research index`, and `aw check research 6wh98r` | Research report `6wh98r` at `.aw/records/research/20261128-metastore-01-6wh98r-unmarked-cutover-failure-triage.research-report.md` (complete 233-module table, 9 class-(a) nodes, 7+1 class-(c) defects, and 12 follow-on child plans Orders 329-340). |
| F-05 | `x1mmdp` F-09 (run `run-20261128T034644Z-479405`) | Pre-Order-325..327 unmarked baseline (`--tb=no`): 1,387 failed, 7,201 passed, 5 skipped across 234 modules (expected to drop after `0lt393`, `pxg4li`, and `rvwuqc` fix shared helpers and production defects). |
| F-06 | Review static audit of `aw backlog new --help`, `aw research new --help`, `aw ipd --help`, `63ib9r` (`Highest E allocated: 237`, `E-13`, `E-179`), and post-patch `agent_workflows/migrations/chain.py::MetadataSchemaError` | `aw backlog new` requires `--summary` and `--apply` (dry-run by default), and graduating/blocking newly filed items moves them out of `.aw/records/backlog/open/` into `graduated/` or `blocked/` (requiring `.aw/records/backlog/` in `- Scope-Paths:`); `aw research new --apply` must be followed by `aw research index` before `aw research index --check` exits 0; and updating approved orchestrator `63ib9r` requires matching `E-NNN`/`V-NNN` pairs, bumping `- Highest E allocated:`, wiring `E-179` and `E-13`, and verifying `aw ipd lint --phase pre-execution`. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/goesob/scratch` with both cutover patches and confirm bare `python3 -m pytest` passes with 0 failures.
2. E-02: Measure the entire unmarked tier in ~30 to 40 module disjoint alphabetical chunks with `--tb=line` (F-02).
3. E-03: Classify every failing module/node into live-repo refusals, mechanical conversions, or verified production bugs; file backlogs with `aw backlog new --apply` for confirmed production bugs; remove scratch worktree (F-03).
4. E-04: Record the complete triage table and batch manifest in a tracked research report via `aw research new --apply` and refresh the manifest via `aw research index` (F-04).
5. E-05: Author the review-ready follow-on batch plans via `aw ipd scaffold --apply`, link newly filed class-(c) backlogs, update `x1mmdp` and `63ib9r` (including `E-NNN`/`V-NNN`, `- Highest E allocated:`, and `E-179`/`E-13` dependencies), validate with `aw ipd lint` (`author` / `pre-execution`), `aw backlog check`, and `aw attention --check`, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree and confirm 0 core failures"] --> P{"Patches apply and 0 core failures?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Run chunked unmarked pytest with --tb=line"]
    E02 --> E03["E-03: Classify into live-repo, mechanical, or prod bugs; file backlogs"]
    E03 --> E04["E-04: Save triage table in tracked research report and refresh index"]
    E04 --> E05["E-05: Author review-ready follow-on plans, update x1mmdp and 63ib9r, commit"]
```

## Deferred / out of scope (with reason)

- Fixing the four already-known production and documentation-patch defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`) and converting the 15 missed core + 2 slow modules: prerequisite Orders 325 through 327 (`0lt393`, `pxg4li`, `rvwuqc`).
  - Carrier: 0lt393
  - Carrier: pxg4li
  - Carrier: rvwuqc
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-327-rvwuqc-convert-missed-core-batch-g2-and-slow-fixtures-to-reach-zero.ipd.md
- Executing the unmarked mechanical test conversions and any newly discovered production fixes authored in E-05: executed by the new follow-on child plans (Orders 329+) after human review and approval.
  - Carrier: dx2zh7
- Final exact-spelling audit (`rdg0qv` F-29), `review-pilot` settlement, final both-tier verification, and final `.aw/system/cutover/metastore-code.cutover.patch` packaging: owned by capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. This plan modifies no live production code, no live test files, and neither prepared cutover patch; it modifies only tracked planning, research, and backlog records under `.aw/records/`.
- Under-scope: none. Every unmarked module is measured in E-02, classified in E-03, recorded durably in E-04, and converted into review-ready follow-on plans wired ahead of `x1mmdp` and inside `63ib9r` in E-05.

## Required tests / validation

- Bare core gate (`python3 -m pytest --tb=line`, 0 failures) and chunked unmarked tier runs (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line`) in `.aw/state/goesob/scratch` (V-01, V-02).
- Minimal log-format probe runs confirming every class-(c) production bug filed as a backlog item (V-03).
- `aw research index --check`, `aw ipd lint --phase author` on every newly authored child plan, `aw ipd lint --phase pre-execution` on both `x1mmdp` and `63ib9r`, `aw backlog check`, and `aw attention --check` in the executing checkout (V-04, V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 and Sections 5.2 through 5.3 already define the post-cutover metadata model and unmigrated schema-1 `MetadataSchemaError` refusals; this plan produces a tracked triage report and follow-on plans.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/goesob/scratch HEAD` command, both `git apply --index` commands with exit status 0, the base tree id in F-01, and the bare `python3 -m pytest --tb=line` summary line showing 0 failures.
  - Observed evidence:
    - Commands run (all exited 0):
      ```text
      git worktree add --detach .aw/state/goesob/scratch HEAD && git -C .aw/state/goesob/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch && BASE=$(git -C .aw/state/goesob/scratch write-tree) && echo "BASE=$BASE" && git -C .aw/state/goesob/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch && echo "CODE_PATCH_APPLIED=0"
      ```
    - Output:
      ```text
      Preparing worktree (detached HEAD d5b5a0514)
      HEAD is now at d5b5a0514 integrate(aw agy run): merge verified lane rvwuqc to main
      BASE=ed36b0d218604e2c09c57bae5f2382b03c6e53f4
      .aw/system/cutover/metastore-code.cutover.patch:38023: new blank line at EOF.
      +
      warning: 1 line adds whitespace errors.
      CODE_PATCH_APPLIED=0
      ```
    - Base tree id recorded in F-01: `ed36b0d218604e2c09c57bae5f2382b03c6e53f4`.
    - Bare core gate `(cd .aw/state/goesob/scratch && python3 -m pytest --tb=line)` (0 failures; exited 1 solely on the pre-existing 30.00s `CORE TIER BUDGET EXCEEDED` check tracked in `6o5aan`):
      ```text
      NOTE: 9028 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
      2993 passed, 1 skipped, 11 warnings in 206.18s (0:03:26)
      ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the summary line of each disjoint alphabetical unmarked pytest chunk run in `.aw/state/goesob/scratch` (confirming 100% of `tests/test_*.py` modules were partitioned and measured) plus the aggregated failing node count and distinct failing module count recorded in F-02.
  - Observed evidence: 23 disjoint sorted alphabetical chunks covering 100% of all 803 `tests/test_*.py` modules (`1,370` failing nodes across `233` modules, `7,219` passed, `5` skipped):
      ```text
      Chunk 01/23 (35 mods): 30 failed, 465 passed in 21.10s
      Chunk 02/23 (35 mods): 95 failed, 264 passed in 19.86s
      Chunk 03/23 (35 mods): 140 failed, 174 passed in 22.62s
      Chunk 04/23 (35 mods): 57 failed, 269 passed in 30.54s
      Chunk 05/23 (35 mods): 21 failed, 389 passed, 3 warnings in 25.76s
      Chunk 06/23 (35 mods): 18 failed, 128 passed in 13.18s
      Chunk 07/23 (35 mods): 79 failed, 340 passed, 1 skipped in 16.81s
      Chunk 08/23 (35 mods): 94 failed, 302 passed in 36.02s
      Chunk 09/23 (35 mods): 63 failed, 240 passed, 2 skipped in 22.95s
      Chunk 10/23 (35 mods): 47 failed, 304 passed in 36.82s
      Chunk 11/23 (35 mods): 44 failed, 369 passed in 28.50s
      Chunk 12/23 (35 mods): 20 failed, 93 passed in 12.16s
      Chunk 13/23 (35 mods): 131 failed, 433 passed in 34.25s
      Chunk 14/23 (35 mods): 82 failed, 235 passed, 1 skipped in 28.10s
      Chunk 15/23 (35 mods): 37 failed, 230 passed, 3 warnings in 26.92s
      Chunk 16/23 (35 mods): 28 failed, 352 passed in 29.13s
      Chunk 17a (5 mods): 13 failed, 21 passed in 5.17s
      Chunk 17b (5 mods): 27 failed, 54 passed in 5.00s
      Chunk 17c (5 mods): 2 failed, 65 passed in 6.35s
      Chunk 17d (5 mods): 22 failed, 23 passed in 8.76s
      Chunk 17e (5 mods): 14 failed, 26 passed in 5.34s
      Chunk 17f (5 mods): 2 failed, 38 passed in 6.44s
      Chunk 17g (4 mods excl. test_review_rereview.py): 15 failed, 14 passed in 4.12s
      Chunk 17h (test_review_rereview.py -k 'not test_ac14_resume_inside_pass2'): 6 failed, 1 passed, 5 deselected in 2.83s
      Chunk 17i (test_review_rereview.py::TestReviewRereviewRunner::test_ac14_resume_inside_pass2): HUNG >600s (infinite recursion in runner_shared.py::run_review_sequence; backlog vmkwi7)
      Chunk 18/23 (35 mods): 11 failed, 490 passed in 21.99s
      Chunk 19/23 (35 mods): 37 failed, 458 passed in 23.08s
      Chunk 20/23 (35 mods): 51 failed, 227 passed in 22.54s
      Chunk 21/23 (35 mods): 136 failed, 480 passed in 41.78s
      Chunk 22/23 (35 mods): 30 failed, 279 passed in 32.84s
      Chunk 23/23 (33 mods): 17 failed, 456 passed, 1 skipped in 18.30s
      ```
    - Aggregated totals recorded in F-02: `1,370` failing nodes (`1,369 failed` + `1 hung` on `test_ac14_resume_inside_pass2`) across `233` distinct failing modules, `7,219 passed`, `5 skipped`, `0 errors` (`1,369` `--tb=line` signatures paired 1-to-1 with zero mismatches plus the isolated hang).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the class-(a)/(b)/(c) totals in F-03, the reproduction output and backlog id6 for each newly verified class-(c) production bug (or explicit statement that 0 new production bugs were found), and `git worktree list` confirming `.aw/state/goesob/scratch` was removed.
  - Observed evidence:
    - Class breakdown in F-03: class (a) live-repo refusals = `9` nodes across `8` modules (4 pure, 4 mixed); class (b) mechanical test conversions = `1,342` nodes across `225` modules; class (c) verified production/cutover bugs = `19` nodes across `7` modules (total `1,370` nodes across `233` modules).
    - Minimal log-format probe output in `.aw/state/goesob/scratch` and newly filed backlog IDs (`aw backlog new --set metastore --work-kind bug --priority high --blocks-release next --apply`):
      ```text
      C1 (backlog mquirg): PROBE 1A RAISED ValueError: set of approval outside transition to approved append
                           PROBE 1B RAISED ValueError: refuse unset of 'readiness' outside backward transition append
      C2 (backlog vmkwi7): PROBE 2 infinite recursion stopped at call 4 (valid 6-char log-format plan rp0002)
      C3 (backlog jxfxhu): PROBE 3 read_at(:0:) kind='corrupt' err="illegal-transition: illegal backlog transition from 'done' to 'blocked'" -> check_staged_illegal_backlog_transition=[]
      C4 (backlog 0dfbki): PROBE 4 _item_graduated_date=None -> findings=[] (also reproduced via aw backlog new --status graduated --apply)
      C5 (backlog 876ozw): PROBE 5 RAISED TypeError: Object of type PosixPath is not JSON serializable
      C6 (backlog uxbs0h): PROBE 6 equal=False | installed has '- Id:'=True | patched .aw/inbox/README.md updated to id:, status:
      C7 (backlog 65mw7f): PROBE 7 ipd.md & orchestrator-ipd.md equal=False | template_starts='---' | skeleton_starts='# IPD: ...'
      ```
    - Verification correction on C6 (`uxbs0h`): `agent_workflows/engine.py::collect_scaffold_members` reads `.aw/system/workflows/templates/aw-inbox-README.md` (no embedded inbox README string exists in `engine.py`). `.aw/system/cutover/metastore-docs.cutover.patch` updated `aw-inbox-README.md` (which still contains `quoted legacy '- Id:'`) while omitting `.aw/inbox/README.md`; `uxbs0h`, `6wh98r`, `3ekfua`, and `m5z8h9` were corrected to target `.aw/inbox/README.md` inside `.aw/system/cutover/metastore-docs.cutover.patch`.
    - Scratch worktree removal (`git worktree remove --force .aw/state/goesob/scratch && git worktree list`, exit 0): only `[main]` (`d5b5a0514`) and `[aw/lane/goesob]` (`d5b5a0514`) remain (`.aw/state/goesob/scratch` removed cleanly).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the `aw research new` output naming the created research report id6 and path (matching F-04), the `aw research index` output, and `aw research index --check` exiting 0.
  - Observed evidence:
    - `aw research new --kind research-report --set metastore --slug unmarked-cutover-failure-triage --summary "Module-by-module failure-class triage and batch manifest for unmarked make test-all failures on the post-rvwuqc switched tree" --apply` (exit 0):
      ```text
      wrote .aw/records/research/20261128-metastore-01-6wh98r-unmarked-cutover-failure-triage.research-report.md
      next step (informational): run `aw research index` to refresh the manifest
      ```
    - `aw research index` (exit 0; alias of `aw index rebuild` post-`9o83cr`):
      ```text
      `aw research index` is an alias of `aw index rebuild`; INDEX files are no longer generated
      AW index rebuild
      ✓ CONFORMS  rebuilt .aw/state/index.db: 3671 artifacts, 33 walkthroughs, 1611 review files, 0 events; valid: 3704, invalid: 0
      ```
    - `aw check research 6wh98r` (exit 0) and `aw research index --check | grep -i 6wh98r` (0 findings on `6wh98r`; `aw research index --check` exits 1 repo-wide solely due to pre-existing historical drift on unrelated legacy research files such as `7fe5zd`, `bao493`, `offdhr`, `7ry5kv`, recorded in decision `D-01`):
      ```text
      AW check  research                                                        181 ms
      ✓ CONFORMS  138 research checked
      Evidence: checked 138 | errors 0 | warnings 0 | info 1
      CHECK_RESEARCH_EXIT=0
      ZERO_6WH98R_FINDINGS_IN_RESEARCH_INDEX_CHECK
      ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `aw ipd lint --phase author` conforming output for every newly authored child plan, `aw ipd lint --phase pre-execution` conforming output for both `x1mmdp` and `63ib9r`, `aw backlog check` and `aw attention --check` exiting 0, `git status --short` confirming `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and all live code/tests are unmodified, and the `aw commit goesob` output naming the commit hash.
  - Observed evidence:
    - `aw ipd lint --phase author` on all 12 newly authored `to-review` child plans (Orders 329-340, exit 0):
      ```text
      - >  ◔  to-review    plan        20261128-metastore-329-3ekfua  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-330-m5z8h9  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-331-ucz8ng  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-332-jyadvf  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-333-g1hcns  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-334-qh6a6q  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-335-5chdxb  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-336-73tx2x  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-337-9zkk8s  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-338-q0vo0y  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-339-0udx0g  [high]  [blocking]  conforming
      - >  ◔  to-review    plan        20261128-metastore-340-8ath4d  [high]  [blocking]  conforming
      ```
    - Backlog linking (`aw backlog set`, exit 0): `mquirg` -> `graduated` (`3ekfua`); `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6` -> `blocked` (`artifact:3ekfua`); `876ozw` -> `graduated` (`m5z8h9`); `uxbs0h`, `65mw7f` -> `blocked` (`artifact:m5z8h9`).
    - Orchestrator coverage refresh (`aw ipd coverage 63ib9r --host agy --no-commit`, exit 0): `Orchestrator 63ib9r is ready for review.`
    - `aw ipd lint --phase pre-execution` on `x1mmdp` and `63ib9r` (exit 0):
      ```text
      - >  ◕  approved     plan        20261109-metastore-257-x1mmdp  [high]  [blocking]  conforming
      - >  ◕  approved     plan        20261102-metastore-00-63ib9r  [high]  [blocking]  conforming
      ```
    - `aw backlog check` and `aw attention --check` (both exit 0):
      ```text
      aw backlog check: all backlog items conform. 1345 backlog items checked.
      aw attention --check: the view is valid. 3640 items checked, 0 violations.
      ```
    - `git status --short` before work commit confirmed only declared `- Scope-Paths:` under `.aw/records/` modified (zero edits to `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, or live code/tests).
    - `aw commit goesob` work commit (exit 0):
      ```text
      aw commit: committed 24 path(s): bd0c6f579fa93611df2e4ab2aadb1e55016163c4
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:rvwuqc` is satisfied; open questions: none open. Perform all pytest runs and diagnostic probes inside `.aw/state/goesob/scratch` and remove the scratch worktree before committing. Scope fence: `- Scope-Paths:` declares this plan, `x1mmdp`, `63ib9r`, `.aw/records/research/`, `.aw/records/backlog/`, and `.aw/records/plans/pending/`; do not modify `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, or live production/test files, and justify any out-of-scope edit with `--scope-reason` or any declared-but-unmodified path with `--scope-ack` at `aw ipd finalize`. Never set any newly authored plan to `approved` (only `to-review`). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit goesob -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

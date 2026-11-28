# IPD: Triage unmarked make test-all failures by failure class and author follow-on batches ahead of x1mmdp

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks remaining test-suite conversions for the metadata-store cutover. Attempt 1 of capstone plan `x1mmdp` (`x1mmdp` `F-09`, run `run-20261128T034644Z-479405`) measured the previously uncensused unmarked tier of `make test-all` (`python3 -m pytest tests/ -m 'not core and not slow and not livecorpus' --tb=no`) and found 1,387 failures across 234 modules. Because that census used `--tb=no`, the per-module split between allowed live-repository schema-1 refusals (`REPO_ROOT`), mechanical test-fixture conversions, and hidden production log-awareness bugs is unknown. Under the maintainer's Option 3 decision on `x1mmdp` open question `OQ-02`, once Orders 325 through 327 (`0lt393`, `pxg4li`, and `rvwuqc`) bring bare `python3 -m pytest` to 0 failures, this dedicated triage pass classifies every remaining unmarked failure by failure class before authoring the bounded follow-on production-fix and unmarked-batch plans ahead of `x1mmdp`.
- Scope: Work in an isolated scratch worktree `.aw/state/goesob/scratch` with both cutover patches applied after batch G2 plan `rvwuqc` (Order 327) brings bare `python3 -m pytest` to 0 failures. Run the unmarked tier in deterministic, disjoint alphabetical module chunks using `--tb=line` (avoiding single-run Python 3.14 traceback-formatting hangs), classify every remaining failing module and node id into (a) live-repository schema-1 refusals (`MetadataSchemaError`), (b) mechanical test-fixture conversions, and (c) verified production log-awareness bugs, and file a conforming backlog item for each newly verified production bug via `aw backlog new --apply`. Record the complete triage table and follow-on batch manifest as a tracked research artifact via `aw research new --apply` followed by `aw research index`. Author the review-ready (`- Status: to-review`) follow-on production-fix and bounded unmarked-conversion batch child plans in Set `metastore` via `aw ipd scaffold --apply`, graduate or gate any newly filed class-(c) backlog items onto their new plans, wire the new `executed:<id6>` edges into `x1mmdp` and matching `## Child IPDs` rows plus `E-NNN`/`V-NNN` `CONFIRM` pairs into orchestrator `63ib9r` so `x1mmdp` cannot launch before those batches are reviewed, approved, and executed, and commit path-scoped. Leave `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and all live production and test files untouched.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-328-goesob-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md, .aw/records/plans/pending/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md, .aw/records/plans/pending/20261102-metastore-00-63ib9r-build-the-artifact-metadata-store-of-spec-4sd62s-orchestrato.ipd.md, .aw/records/research/, .aw/records/backlog/, .aw/records/plans/pending/
- Item-Dependencies: executed:rvwuqc
- Status: approved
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
- Approval: 2026-11-28, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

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

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/goesob/scratch HEAD`. Inside `.aw/state/goesob/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`, and confirm bare `python3 -m pytest --tb=line` passes with 0 failures. If either patch rejects or bare `python3 -m pytest` has any failure, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/goesob/scratch` holds HEAD plus both cutover patches staged, F-01 holds `$BASE`, and bare `python3 -m pytest` passes with 0 failures.
  - Execution state: pending

### Task group 2: chunked unmarked measurement and failure-class triage (scratch worktree only)

- [ ] E-02 Partition all `tests/test_*.py` modules inside `.aw/state/goesob/scratch` into deterministic, disjoint sorted alphabetical chunks (about 30 to 40 test modules per chunk, covering 100% of `tests/test_*.py` with zero omissions or overlaps) and run each chunk with `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line <chunk>` so every failing node id and its one-line failure signature are captured cleanly without triggering Python 3.14 traceback-formatting hangs on huge single runs. Record the chunk summaries and exact total failing node count and distinct failing module count in F-02.
  - Depends on: E-01
  - Expected outcome: every unmarked test module in `tests/` has been measured with `--tb=line` with zero skipped modules, and F-02 records the complete failing node count and distinct failing module count.
  - Execution state: pending

- [ ] E-03 Classify every failing unmarked module and node id from E-02 into three mutually exclusive failure classes: (a) **live-repo refusal** (`agent_workflows/migrations/chain.py::MetadataSchemaError` reading this repository's own unmigrated `REPO_ROOT` records, allowed pre-cutover for `x1mmdp` F-03); (b) **mechanical test conversion** (`text_only=True` written to disk, literal legacy bullet/YAML/prompt fixtures, removed Phase-B API calls, or inline-bullet byte pins); and (c) **verified production log-awareness bug** (failure reproduces even when the fixture is built in log format via `RecordBuilder`). Reproduce every suspected class-(c) defect against a minimal log-format probe in `.aw/state/goesob/scratch`. Remove `.aw/state/goesob/scratch` (`git worktree remove --force .aw/state/goesob/scratch`) once probing finishes. File one conforming backlog item via `aw backlog new --set metastore --work-kind bug --priority high --blocks-release next --summary "<one-line defect summary>" --apply` for each newly verified production defect. Record the class breakdown and filed backlog IDs in F-03.
  - Depends on: E-02
  - Expected outcome: every failing module is assigned to class (a), (b), or (c) with concrete error evidence; every newly confirmed production bug has a conforming backlog item; `.aw/state/goesob/scratch` is removed cleanly.
  - Execution state: pending

### Task group 3: durable triage record and follow-on batch plans

- [ ] E-04 Create a tracked research artifact via `aw research new --kind research-report --set metastore --slug unmarked-cutover-failure-triage --summary "Module-by-module failure-class triage and batch manifest for unmarked make test-all failures on the post-rvwuqc switched tree" --apply`, populate it with the complete module-by-module triage table (module path, failure count, failure class (a)/(b)/(c), dominant error signature, and assigned follow-on batch or backlog id) plus the proposed execution chain (any new production-fix plan(s) first, followed by right-sized unmarked mechanical conversion batches of roughly 15 to 25 modules / ~100 to 150 failures each), and run `aw research index` to refresh `.aw/records/research/INDEX.json` and `.aw/records/research/INDEX.md`. Record the research artifact path and id6 in F-04.
  - Depends on: E-03
  - Expected outcome: a conforming tracked research artifact under `.aw/records/research/` holds the full per-module triage table and batch partition, and `aw research index --check` exits 0.
  - Execution state: pending

- [ ] E-05 Author the review-ready (`- Status: to-review`) follow-on child plans in Set `metastore` using `aw ipd scaffold --apply` (next free Order numbers starting at 329, chained serially after `goesob` and ahead of `x1mmdp`: first any newly verified production-fix plan(s), then the bounded unmarked mechanical conversion batches from E-04, referencing the E-04 research report id6 rather than duplicating full per-node tables inside each child plan) and transition each to `to-review` via `aw ipd set to-review`. For any class-(c) backlog items filed in E-03, transition them to `graduated` or `blocked` (`--gate-kind artifact --gate-ref <plan-id6>`) via `aw backlog set` once their owning plan is `to-review` and lints cleanly. Update `x1mmdp` (`- Item-Dependencies:`, `## Deferred / out of scope (with reason)`, and a dated `## Workflow history` note) and orchestrator `63ib9r` (append rows to `## Child IPDs`, allocate matching `E-NNN CONFIRM <id6> REACHED executed` and `V-NNN validates E-NNN` pairs, bump `- Highest E allocated:`, add the new `E-NNN` IDs to `E-179` (`CONFIRM x1mmdp`) and `E-13` (`CONFIRM cxxmyv`) `- Depends on:` lists, and append a dated `## Workflow history` note). Verify `aw ipd lint --phase author` conforms on every new child plan, `aw ipd lint --phase pre-execution` conforms on both `x1mmdp` and `63ib9r`, and `aw backlog check` plus `aw attention --check` exit 0. Commit only this plan's authored and updated records through `aw commit goesob -- <paths>`; never push.
  - Depends on: E-04
  - Expected outcome: every follow-on production-fix and unmarked conversion batch plan is `to-review` and conforms; any newly filed class-(c) backlog items are linked to their owning plans; `x1mmdp` and `63ib9r` conform at `pre-execution` and depend on the new chain; `aw backlog check` and `aw attention --check` pass; one path-scoped commit is created with zero modifications to `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, or live code/tests.
  - Execution state: pending

## Project conventions discovered (Step 0)

- During `x1mmdp` attempt 1 (`run-20261128T034644Z-479405`), a single unmarked pytest run with long tracebacks hung an xdist worker in Python 3.14 `traceback.py::_get_code_position`. Running in ~30 to 40 module alphabetical chunks with `--tb=line` avoids traceback-formatting hangs while capturing exact failure classes.
- Never approve newly authored plans: create them via `aw ipd scaffold --apply` and set them to `- Status: to-review` via `aw ipd set to-review` so `/plan-review` reviews and the human approves them.
- Each follow-on plan stays right-sized (`IPD-Z603`: about 5 E-items, single concern, clean `E-*`/`V-*` bijection, Mermaid flowchart, symbol citations per `IPD-C801`, no `TODO` placeholders).
- Commit only paths created or modified by this plan through `aw commit goesob -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/goesob/scratch`, plus bare `python3 -m pytest --tb=line` 0-failure baseline. |
| F-02 | (written by E-02) | Chunked unmarked `--tb=line` totals (total failing nodes, distinct failing modules, passed/skipped counts) on the post-`rvwuqc` switched tree. |
| F-03 | (written by E-03) | Failure-class breakdown across classes (a) live-repo refusals, (b) mechanical test conversions, and (c) newly verified production bugs with filed backlog IDs. |
| F-04 | (written by E-04) | Tracked research artifact id6 and path under `.aw/records/research/` holding the full per-module triage table and follow-on batch manifest. |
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

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/goesob/scratch HEAD` command, both `git apply --index` commands with exit status 0, the base tree id in F-01, and the bare `python3 -m pytest --tb=line` summary line showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the summary line of each disjoint alphabetical unmarked pytest chunk run in `.aw/state/goesob/scratch` (confirming 100% of `tests/test_*.py` modules were partitioned and measured) plus the aggregated failing node count and distinct failing module count recorded in F-02.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the class-(a)/(b)/(c) totals in F-03, the reproduction output and backlog id6 for each newly verified class-(c) production bug (or explicit statement that 0 new production bugs were found), and `git worktree list` confirming `.aw/state/goesob/scratch` was removed.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the `aw research new` output naming the created research report id6 and path (matching F-04), the `aw research index` output, and `aw research index --check` exiting 0.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `aw ipd lint --phase author` conforming output for every newly authored child plan, `aw ipd lint --phase pre-execution` conforming output for both `x1mmdp` and `63ib9r`, `aw backlog check` and `aw attention --check` exiting 0, `git status --short` confirming `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and all live code/tests are unmodified, and the `aw commit goesob` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:rvwuqc` is satisfied; open questions: none open. Perform all pytest runs and diagnostic probes inside `.aw/state/goesob/scratch` and remove the scratch worktree before committing. Scope fence: `- Scope-Paths:` declares this plan, `x1mmdp`, `63ib9r`, `.aw/records/research/`, `.aw/records/backlog/`, and `.aw/records/plans/pending/`; do not modify `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, or live production/test files, and justify any out-of-scope edit with `--scope-reason` or any declared-but-unmodified path with `--scope-ack` at `aw ipd finalize`. Never set any newly authored plan to `approved` (only `to-review`). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit goesob -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

---
id: 80dew-xag29
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/80dew-xag29.jsonl; use `aw show 80dew-xag29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update user documentation, records READMEs, and CHANGELOG for relocated review-event writer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Replace every stale `aw reviews record` and top-level `aw reviews` reference across user-facing documentation under `docs/` and the tracked records READMEs (`.aw/records/plans/README.md`, `.aw/records/specs/README.md`, `.aw/records/reviews/README.md`) with `aw meta log-review` (shipped by prerequisite child `66kos-fij26`, Order 01), and record the breaking pre-2.0.0 CLI relocation in `CHANGELOG.md`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User-facing documentation under `docs/`

- [x] E-01 Update `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, and `docs/run-analytics.md` to document `aw meta log-review` and the removal of top-level `aw reviews` with zero em or en dashes.
  1. Confirm the shipped subcommand name from `agent_workflows/command_surface.py::COMMAND_INVENTORY` (delivered by `66kos-fij26`; `aw meta log-review`).
  2. In `docs/artifact-lifecycles.md`, replace all five `aw reviews record` occurrences (protected attestations, plan review transition, spec `-> reviewed` gate table, review-log summary, and lifecycle summary table) with `aw meta log-review`.
  3. In `docs/cli-output-contract.md`:
     - In Section 15 (`## 15. Metadata Drift Check and Repair: \`aw check meta\` and \`aw meta repair\``), expand the heading, intro sentence ("These two commands..."), and bullet list to document `aw meta log-review` alongside `aw check meta` and `aw meta repair` (required flags `--round`, `--kind`, `--verdict`; optional `--readiness`, `--review-depth`, `--reviewer`, `--review-ref`, `--findings-summary`, `--dir`; immediate write with no preview flag; exit codes `0` recorded and `2` refused/cannot-run).
     - At the end of Section 17 (replacing the deferred note on line 783 stating `Top-level aw reviews remains solely for aw reviews record until follow-up backlog 28jiz-mif11 relocates it`), state that top-level `aw reviews` has been removed and the schema-2 review-event writer lives at `aw meta log-review` (leaving singular `aw review` as the sole top-level review command).
  4. In `docs/run-analytics.md`, replace the `aw reviews record` reference in the `review_depth` description with `aw meta log-review`.
  5. Verify zero em or en dashes were introduced in any edited `docs/` file.
  - Depends on: none
  - Expected outcome: All three `docs/` files accurately document `aw meta log-review` and the removal of top-level `aw reviews`, with zero stale `aw reviews record` references and zero em or en dashes.
  - Execution state: performed

### Task group 2: Tracked records tree READMEs and CHANGELOG

- [x] E-02 Update `.aw/records/plans/README.md`, `.aw/records/specs/README.md`, and `.aw/records/reviews/README.md` to reference `aw meta log-review` instead of `aw reviews record`.
  1. In `.aw/records/plans/README.md`, replace both `aw reviews record` occurrences with `aw meta log-review`.
  2. In `.aw/records/specs/README.md`, replace the `aw reviews record` occurrence in the `reviewed` attestation explanation with `aw meta log-review`.
  3. In `.aw/records/reviews/README.md`, replace all three `aw reviews record` occurrences (including the command example block) with `aw meta log-review`, preserving every flag and argument.
  - Depends on: E-01
  - Expected outcome: All three records READMEs document `aw meta log-review` with zero stale `aw reviews record` references and zero em or en dashes.
  - Execution state: performed

- [x] E-03 Add a pending 2.0.0 entry in `CHANGELOG.md` recording the relocation of `aw reviews record` to `aw meta log-review` and the removal of top-level `aw reviews` for 2.0.0 (`28jiz-mif11`, Set `renamerevie`).
  1. Add a concise `- Changed:` entry under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` in `CHANGELOG.md` documenting that `aw reviews record` was relocated to `aw meta log-review` and top-level `aw reviews` was removed (leaving singular `aw review` at top level), with zero em or en dashes. Do not add a separate `## [Unreleased]` heading and do not rewrite historical changelog bullets from prior releases or earlier plans.
  - Depends on: E-01
  - Expected outcome: `CHANGELOG.md` records the breaking pre-2.0.0 CLI relocation clearly under `## 2.0.0 (pending)` with zero em or en dashes.
  - Execution state: performed

### Task group 3: Validation and scoped commit

- [x] E-04 Verify zero stale `aw reviews` references remain across `docs/` and `.aw/records/*/README.md`, run repository checks and tests, and commit path-scoped with `aw commit 80dew-xag29 -- <paths>`.
  1. Run `git grep -n -E "aw reviews|reviews record|reviews-record" -- docs/ .aw/records/plans/README.md .aw/records/specs/README.md .aw/records/reviews/README.md` and confirm 0 matches.
  2. Run `git diff -- docs/ .aw/records/plans/README.md .aw/records/specs/README.md .aw/records/reviews/README.md CHANGELOG.md | python3 -c "import sys; bad=[l for l in sys.stdin if l.startswith('+') and not l.startswith('+++') and ('\u2014' in l or '\u2013' in l)]; assert not bad, bad; print('0 added em/en dashes')"` and confirm 0 added em (`U+2014`) or en (`U+2013`) dashes.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only the modified files in declared `scope_paths` (plus this plan) using `aw commit 80dew-xag29 -- <paths>`.
  - Depends on: E-02, E-03
  - Expected outcome: Zero stale references remain in `docs/` or records READMEs, zero em/en dashes were added, all checks pass, and a path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- User-facing documentation under `docs/`, `CHANGELOG.md`, and records READMEs must contain zero em or en dashes (`AGENTS.md` execution contract).
- `docs/cli-output-contract.md` Section 15 documents the `aw meta` command family (`aw check meta` and `aw meta repair`) and is the natural contract home for `aw meta log-review`.
- Historical entries in `CHANGELOG.md` (such as earlier Set `cliverbs` bullets noting that `aw reviews record` remained temporarily until `28jiz-mif11`) are historical records and are kept intact; new pre-2.0.0 work adds a bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `docs/artifact-lifecycles.md` (5 hits across 5 lines), `docs/cli-output-contract.md` (2 hits on line 783), `docs/run-analytics.md` (1 hit on line 202) | Eight stale matches across seven lines in user-facing `docs/` still point to `aw reviews record` or note top-level `aw reviews` as temporarily retained. |
| F-02 | `.aw/records/plans/README.md` (2 hits), `.aw/records/specs/README.md` (1 hit), `.aw/records/reviews/README.md` (3 hits) | Six references across the three active records tree READMEs still instruct operators and agents to run `aw reviews record`. |
| F-03 | `CHANGELOG.md` (`## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`) | Needs a breaking-change entry recording the pre-2.0.0 relocation of `aw reviews record` to `aw meta log-review` and removal of top-level `aw reviews`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Update `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, and `docs/run-analytics.md` for `aw meta log-review` and top-level `aw reviews` removal.
2. `E-02`: Update `.aw/records/plans/README.md`, `.aw/records/specs/README.md`, and `.aw/records/reviews/README.md`.
3. `E-03`: Record the breaking relocation in `CHANGELOG.md` under `## 2.0.0 (pending)`.
4. `E-04`: Run zero-hit grep, em/en dash check on added lines, bare pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart LR
    C1["Child 66kos-fij26 landed:<br/>aw meta log-review"] --> E1["E-01: docs/artifact-lifecycles.md,<br/>cli-output-contract.md, run-analytics.md"]
    E1 --> E2["E-02: plans, specs, and<br/>reviews README.md"]
    E1 --> E3["E-03: CHANGELOG.md 2.0.0 (pending) entry"]
    E2 --> E4["E-04: Zero-hit grep, dash check,<br/>pytest, attention, sanitize"]
    E3 --> E4
```

## Deferred / out of scope (with reason)

- Updating implemented specifications (`45xew-rij49`, `37fer-pey79`, `41tav-mey84`, `12com-duv52`) and remaining test fixture `actor.tool` strings: assigned to sibling child `62gaz-ver17` (Order 05) so spec edits remain isolated behind `--ack-spec-edits`.
  - Carrier: 62gaz-ver17
- Rewriting historical `CHANGELOG.md` entries from prior plans (`15vom-fum68`, `28fod-toq58`): historical changelog entries record what shipped in earlier commits and must stay intact.
  - Carrier-Declined: preserve historical changelog record.

## Scope check

- Over-scope: none. Only the three affected `docs/` files, the three affected records tree READMEs, and `CHANGELOG.md` are modified.
- Under-scope: none. Every file under `docs/` and `.aw/records/*/README.md` mentioning `aw reviews`, `reviews record`, or `reviews-record` is covered.

## Required tests / validation

- `git grep -n -E "aw reviews|reviews record|reviews-record" -- docs/ .aw/records/plans/README.md .aw/records/specs/README.md .aw/records/reviews/README.md` (0 matches) (`V-04`).
- Added-line em/en dash check across `docs/`, `.aw/records/*/README.md`, and `CHANGELOG.md` (0 added em/en dashes) (`V-04`).
- Bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Synchronizes `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/run-analytics.md`, `.aw/records/plans/README.md`, `.aw/records/specs/README.md`, `.aw/records/reviews/README.md`, and `CHANGELOG.md` with `aw meta log-review` shipped by `66kos-fij26`.
- Specification amendments are isolated in sibling child `62gaz-ver17`.

## Open questions

None open. (Prerequisite child `66kos-fij26` owns non-blocking `OQ-01` confirming `aw meta log-review`; this plan runs after `66kos-fij26` is `executed` and matches the exact subcommand shipped there.)

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff docs/artifact-lifecycles.md docs/cli-output-contract.md docs/run-analytics.md` confirming all eight stale matches across seven lines are updated to `aw meta log-review`, Section 15 of `docs/cli-output-contract.md` documents `aw meta log-review`, and zero em or en dashes were introduced.
  - Observed evidence: `git diff 77f2cb17c 37dffd496 -- docs/` shows the `docs/cli-output-contract.md` Section 15 heading now reads `## 15. Metadata Drift Check, Repair, and Review Events: \`aw check meta\`, \`aw meta repair\`, and \`aw meta log-review\``. The intro now reads `These three commands verify and repair artifact metadata mirrors ... and append review events to a reviewed artifact's metadata log.` A new `aw meta log-review <subject-id6> --round <n> --kind gate|refinement --verdict <verdict>` bullet documents required flags (`--round`, `--kind`, `--verdict`), optional flags (`--readiness`, `--review-depth`, `--reviewer`, `--review-ref`, `--findings-summary`, `--dir`), the immediate write with no preview flag, and exit codes `0` recorded and `2` (`cannot-run`), matching `aw meta log-review --help`. The other seven stale matches (five in `docs/artifact-lifecycles.md`, the Section 17 note in `docs/cli-output-contract.md`, one in `docs/run-analytics.md`) were already replaced by prerequisite `66kos-fij26` in commit `cd6ad1e0a`: `git show cd6ad1e0a -- docs/` shows `-...aw reviews record` and `+...aw meta log-review` on each line, and the Section 17 note reads `The former top-level plural review-record command has been removed (backlog \`28jiz-mif11\`). The review-event writer it hosted now lives at \`aw meta log-review\`, so singular \`aw review\` is the only top-level review command.` Re-check per backlog `97wom-fic25`: `docs_check.check_doc` printed `docs/cli-output-contract.md 0 []`, `docs/artifact-lifecycles.md 0 []`, `docs/run-analytics.md 0 []`, and `check_docs_dir(docs)` printed `docs dir total 0`; `tests/test_docs_check.py` reported `15 passed`. Dash scan printed `0 added em/en dashes`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff .aw/records/plans/README.md .aw/records/specs/README.md .aw/records/reviews/README.md` confirming all six occurrences are updated to `aw meta log-review` with zero em or en dashes introduced.
  - Observed evidence: `git diff 77f2cb17c 37dffd496 -- .aw/records/plans/README.md .aw/records/specs/README.md .aw/records/reviews/README.md` (changed lines only): `-\`aw reviews record\` (during \`/plan-review\` or ...` -> `+\`aw meta log-review\` (during \`/plan-review\` or ...`; `-- Never forge another role's attestation field; use \`aw reviews record\` for review verdicts,` -> `+- ... use \`aw meta log-review\` for review verdicts,`; `-metadata log via \`aw reviews record\`.` -> `+metadata log via \`aw meta log-review\`.`; `-... written by \`aw reviews record\` (delivered by Order 13 / \`45mih-hop53\`;` -> `+... written by \`aw meta log-review\` (delivered by ...`; `-aw reviews record <subject-id6> --round <n> --kind gate|refinement --verdict "<verdict>" \` -> `+aw meta log-review <subject-id6> --round <n> --kind gate|refinement --verdict "<verdict>" \`; `-(recorded by \`aw reviews record\` alongside a conforming review file ...` -> `+(recorded by \`aw meta log-review\` alongside ...`. Six occurrences replaced (plans 2, reviews 3, specs 1); every flag and argument in the example block is preserved. `docs_check.check_doc` reports 0 findings on each README. Dash scan printed `0 added em/en dashes`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff CHANGELOG.md` confirming a concise `- Changed:` entry under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` records the relocation to `aw meta log-review` and removal of top-level `aw reviews`, prior historical bullets remain untouched, no duplicate `## [Unreleased]` heading was added, and zero em or en dashes were introduced.
  - Observed evidence: `git diff CHANGELOG.md` shows exactly one added line (`CHANGELOG.md | 1 +`), placed directly after the historical `- Changed: retired \`aw reviews decisions\` ...` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`: `+- Changed: breaking CLI relocation. The schema-2 review-event writer moved from \`aw reviews record\` to \`aw meta log-review\` with the same arguments and flags, and top-level \`aw reviews\` was removed, so singular \`aw review\` is the only top-level review command (backlog \`28jiz-mif11\`, Set \`renamerevie\`). Scripts that call \`aw reviews record\` must call \`aw meta log-review\` instead.` No other line changed, so prior historical bullets are untouched, and no `## [Unreleased]` heading was added. Dash scan printed `0 added em/en dashes`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git grep -n -E "aw reviews|reviews record|reviews-record" -- docs/ .aw/records/plans/README.md .aw/records/specs/README.md .aw/records/reviews/README.md` (0 matches), the added-line em/en dash scan output (`0 added em/en dashes`), bare `python3 -m pytest` pass summary, `aw attention --check` (exit 0), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), and the `aw commit 80dew-xag29` commit hash.
  - Observed evidence: `git grep -n -E "aw reviews|reviews record|reviews-record" -- docs/ .aw/records/plans/README.md .aw/records/specs/README.md .aw/records/reviews/README.md` printed nothing and `grep exit=1` (0 matches). Added-line dash scan printed `0 added em/en dashes`. Bare `python3 -m pytest` printed `4827 passed, 1 skipped, 11 warnings in 138.37s (0:02:18)`. `aw sanitize --agent` printed `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12182,"findings":0,"evidence":["leak-scan"],"next":null}`. `aw attention --check 80dew-xag29` printed `aw attention --check: the view is valid. 1 items checked, 0 violations.` (exit 0). Repo-wide `aw attention --check` exited 1 with `aw attention --check: 3 finding(s) detected across 3996 items.`; all three are lane findings about OTHER plans' driver lanes (`aw/lane/31dov-jij72` `attention.lane-superseded` severity info; `aw/lane/85suh-gof99` and `aw/lane/85suh-gof99_attempt2` `attention.lane-stranded`), with zero tracked-tree violations. None is caused by this plan, and integrating another plan's lane is outside this plan's scope (decision 1-80dew-xag29-D1). Commit: `aw commit: committed 5 path(s): 37dffd496f56a35d53b619568bd271a7d6785727`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after prerequisite child `66kos-fij26` reaches `executed`; open questions: none open on this child. Work in an isolated git worktree, never directly on `main`. Scope fence (declared `scope_paths` in `.aw/records/meta/80dew-xag29.jsonl`, inspected with `aw show 80dew-xag29`): only the seven declared documentation files plus this plan file; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for every command named in `V-01` through `V-04`; never claim a check passed without running it. Commit only through `aw commit 80dew-xag29 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 80dew-xag29 --actor <agent/model> --message "<summary>" --apply` (never use a raw `git mv` to `executed/`).

---
id: 84hic-huh62
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/84hic-huh62.jsonl; use `aw show 84hic-huh62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set bugaudit2: fix 46 verified bugs from 20261231-183550 bugs assessment

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate execution of the 8 independent, disjoint-file child plans implementing 46 verified bugs from the whole-project `/assess-bugs` run `20261231-183550` (run record: `.aw/workflow-artifacts/assess-bugs/20261231-183550/`). One additional finding (`BUG-39`, `bwrap --tmpfs` descendant masking) is deferred with Remediation Risk `Medium-High` on `security`/`complexity`, and 8 grouped minor follow-ups (`NOTE-01` through `NOTE-08`) are recorded in `findings.csv`.

```mermaid
flowchart LR
    O1["01 60hix-pos26 (deps/CLI)"] --> Orch["00 84hic-huh62"]
    O2["02 99caw-gin82 (lifecycle/OQ/receipt/sync)"] --> Orch
    O3["03 27tay-qot73 (evidence/trace/escalation)"] --> Orch
    O4["04 21vay-mef19 (meta/lock/worktree)"] --> Orch
    O5["05 89jib-din39 (config/installer/rollback)"] --> Orch
    O6["06 19way-xag81 (runners/isolation/prompt)"] --> Orch
    O7["07 90for-xub20 (cleanup/sandbox/egress/leak)"] --> Orch
    O8["08 96foc-sed46 (notify/telegram)"] --> Orch
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child completion confirmation

- [ ] E-01 CONFIRM 60hix-pos26 REACHED executed
  - Depends on: none
  - Expected outcome: `BUG-01`, `BUG-03` through `BUG-08` fixed and verified.
  - Execution state: pending
- [ ] E-02 CONFIRM 99caw-gin82 REACHED executed
  - Depends on: none
  - Expected outcome: `BUG-02`, `BUG-09` through `BUG-12` fixed and verified.
  - Execution state: pending
- [ ] E-03 CONFIRM 27tay-qot73 REACHED executed
  - Depends on: none
  - Expected outcome: `BUG-13` through `BUG-16` fixed and verified.
  - Execution state: pending
- [ ] E-04 CONFIRM 21vay-mef19 REACHED executed
  - Depends on: none
  - Expected outcome: `BUG-17` through `BUG-21` and `write_lane_owner` (`BUG-22`) fixed and verified.
  - Execution state: pending
- [ ] E-05 CONFIRM 89jib-din39 REACHED executed
  - Depends on: none
  - Expected outcome: `BUG-23` through `BUG-29` fixed and verified.
  - Execution state: pending
- [ ] E-06 CONFIRM 19way-xag81 REACHED executed
  - Depends on: none
  - Expected outcome: `save_rosters` (`BUG-22`) and `BUG-30` through `BUG-36` fixed and verified.
  - Execution state: pending
- [ ] E-07 CONFIRM 90for-xub20 REACHED executed
  - Depends on: none
  - Expected outcome: `BUG-37`, `BUG-38`, `BUG-40`, `BUG-41`, `BUG-42` fixed and verified.
  - Execution state: pending
- [ ] E-08 CONFIRM 96foc-sed46 REACHED executed
  - Depends on: none
  - Expected outcome: `BUG-43` through `BUG-47` fixed and verified.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `60hix-pos26` | `20261231-bugaudit2-01-60hix-pos26-fix-item-dependencies-gates-dependency-commit-defaults-and-h.ipd.md` | Fixes `Item-Dependencies` gates, commit defaults, companion log lookup, and `aw <host> plan` alias (`BUG-01`, `BUG-03`..`BUG-08`). | none |
| 02 | `99caw-gin82` | `20261231-bugaudit2-02-99caw-gin82-fix-lifecycle-finalize-begin-oq-v2-bypass-receipt-regex-and.ipd.md` | Fixes `begin()`, grandfathered finalize, `IPD-Q503` bypass, receipt regex, and `run_sync` rollback (`BUG-02`, `BUG-09`..`BUG-12`). | none |
| 03 | `27tay-qot73` | `20261231-bugaudit2-03-27tay-qot73-fix-run-evidence-retry-deadlock-spec-trace-prose-capture-and.ipd.md` | Fixes `run_evidence` retry deadlock, `unresolved_blockers`, spec-trace prose capture, and escalation casing (`BUG-13`..`BUG-16`). | none |
| 04 | `21vay-mef19` | `20261231-bugaudit2-04-21vay-mef19-fix-artifact-meta-journal-repair-bugs-commit-lock-toctou-and.ipd.md` | Fixes `artifact_meta` journals/repair, `commit_lock` TOCTOU, and `worktree_lease` races (`BUG-17`..`BUG-21`, `BUG-22` part 1). | none |
| 05 | `89jib-din39` | `20261231-bugaudit2-05-89jib-din39-prevent-config-wipes-on-corrupt-project-json-and-fix-install.ipd.md` | Prevents `project.json` wipes and fixes `.aw/.gitignore`, `prune_stale`, `run_rollback`, and `upgrade_rehearsal` (`BUG-23`..`BUG-29`). | none |
| 06 | `19way-xag81` | `20261231-bugaudit2-06-19way-xag81-fix-runner-stdout-race-agy-write-rejection-check-isolation-g.ipd.md` | Fixes `research_run` stdout race and `save_rosters`, `agy` write rejection, isolation gates, prompt `--file` guard, and resume maps (`BUG-22` part 2, `BUG-30`..`BUG-36`). | none |
| 07 | `90for-xub20` | `20261231-bugaudit2-07-90for-xub20-fix-destructive-agy-cleanup-landlock-ancestor-overlap-relay.ipd.md` | Fixes destructive `agy` cleanup, Landlock ancestor overlap, egress relay timeout, session filter, and history UTF-8 crash (`BUG-37`, `BUG-38`, `BUG-40`..`BUG-42`). | none |
| 08 | `96foc-sed46` | `20261231-bugaudit2-08-96foc-sed46-fix-telegram-env-resolution-secret-warning-leak-offset-none.ipd.md` | Fixes Telegram env resolution, secret warning leak, `"None\n"` offset, lock release ordering, and `parameters: null` (`BUG-43`..`BUG-47`). | none |

## Completion criteria (the whole Set is done only when)

- Dependency gate, `Item-Dependencies` reader, commit default, and `aw <host> plan` fixes are verified and executed. Owner: `60hix-pos26`
- Lifecycle finalize/begin, `IPD-Q503` bypass, receipt regex, and `run_sync` rollback fixes are verified and executed. Owner: `99caw-gin82`
- Evidence completion retry deadlock, spec-trace prose capture, and escalation case fixes are verified and executed. Owner: `27tay-qot73`
- Metadata journal/repair, `commit_lock` TOCTOU, and `worktree_lease` race fixes are verified and executed. Owner: `21vay-mef19`
- Config-wipe, installer, `.aw/.gitignore`, rollback, and rehearsal CLI fixes are verified and executed. Owner: `89jib-din39`
- Runner stdout isolation, `agy` write-rejection, isolation-gate, prompt-guard, and resume-map fixes are verified and executed. Owner: `19way-xag81`
- Destructive `agy` cleanup, Landlock ancestor overlap, egress relay, session filter, and history UTF-8 fixes are verified and executed. Owner: `90for-xub20`
- Notify env resolution, secret redaction, offset, lock-release, and `parameters: null` fixes are verified and executed. Owner: `96foc-sed46`

## Cross-IPD validation

- All 8 children edit disjoint source files and independent test suites, allowing maximal parallel execution via `aw exec bugaudit2`. Each child runs its own targeted regression tests and `mypy` check: `60hix-pos26`, `99caw-gin82`, `27tay-qot73`, `21vay-mef19`, `89jib-din39`, `19way-xag81`, `90for-xub20`, and `96foc-sed46`.

## Deferred / out of scope (with reason)

- `BUG-39` (`bwrap --tmpfs` descendant masking in `host_sandbox_profile.py`): Remediation Risk `Medium-High` on `security`/`complexity`; safe fail-closed ancestor-overlap guard is delivered in `90for-xub20` (`BUG-38`).
- `NOTE-01` through `NOTE-08` (grouped minor observations): retained in `.aw/workflow-artifacts/assess-bugs/20261231-183550/findings.csv` for follow-up triage.
- `ipd_lifecycle._acquire_finalize_lock` delegation to `commit_lock.try_acquire`: left out of `21vay-mef19` to preserve disjoint file ownership with `99caw-gin82`.

## Scope check

- Over-scope: none.
- Under-scope: none; all 46 scheduled bugs map 1:1 to Orders 01-08.

## Required tests / validation

This orchestrator runs no tests of its own. Each child plan runs its targeted regression suite plus `mypy`, and the runner's merge-and-revalidate gate verifies combined `HEAD` on every lane integration (`60hix-pos26`, `99caw-gin82`, `27tay-qot73`, `21vay-mef19`, `89jib-din39`, `19way-xag81`, `90for-xub20`, `96foc-sed46`).

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: `60hix-pos26` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: `99caw-gin82` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: `27tay-qot73` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: `21vay-mef19` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: `89jib-din39` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: `19way-xag81` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-07 validates E-07
  - Required evidence: `90for-xub20` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-08 validates E-08
  - Required evidence: `96foc-sed46` is in `.aw/records/plans/executed/` with all V-items `pass`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. This workflow does not execute the plan; explicit human approval is required before executing any child plan or retiring this orchestrator.
2. All implementation work lives in the 8 child plans (`60hix-pos26`, `99caw-gin82`, `27tay-qot73`, `21vay-mef19`, `89jib-din39`, `19way-xag81`, `90for-xub20`, `96foc-sed46`).
3. Never push, tag, or release without explicit human authorization.

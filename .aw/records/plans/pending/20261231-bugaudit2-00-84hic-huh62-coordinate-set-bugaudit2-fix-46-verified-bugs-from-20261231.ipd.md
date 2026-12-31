---
id: 84hic-huh62
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/84hic-huh62.jsonl; use `aw show 84hic-huh62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set bugaudit2: fix 46 verified bugs from 20261231-183550 bugs assessment

**Do not execute this proposal.** The reviews of the eight child implementation plan documents (IPDs) rejected those plans and require smaller replacements. Each original dependency requires execution of a rejected plan. The original goal, diagram, assignments and completion assumptions below describe the rejected design. Keep them for comparison during replacement. The following corrections supersede the original claims in Goal, Completion criteria, Cross-IPD validation, Scope check and Required tests / validation.

| Original claim | Review correction |
|---|---|
| Independent files and tests | Orders 01 and 05 both change the command module. Orders 02 and 04 must coordinate the lifecycle module. The groups also share tests. Do not run the launch command in Cross-IPD validation. |
| One assignment per bug | The child findings list 46 distinct defects in 47 assignments. Count BUG-22 once. It requires both the lane owner file in Order 04 and the research roster in Order 06. |
| Execution of all eight original children | Preserve all 46 fixes through replacement. Only the implementing children can supply the results. Include the companion log lookup, corrected blocker list and both BUG-22 writers. Closing a coordinator cannot prove those results. |
| Local assessment as evidence | The tracked child findings establish the assignment list. The original assessment was unavailable for independent verification. The workflow stores run files locally. |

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

### Replacement requirements

Each child review describes a split in Step R6. Preserve all actions, validation cases, documentation changes and follow-ups. The current rows and `executed:` prerequisites identify the original children. They cannot identify replacements until those plans exist.

Follow `.aw/system/workflows/plan-review/rejected-plan-recovery.md#Replacement checklist`. Reconcile each original assignment with its replacement actions and evidence. Preserve the next-release gate and the links to the original plans. Use actual replacement identifiers in the dependencies, child table, diagram, completion criteria and matching action and validation rows. Keep the reusable start check with the lifecycle work and the two writers with their separate owners.

Map each original action to its replacement and verification in a coverage table. For a manual redesign, keep the originals pending until the replacements have passed review and received human approval. Retarget dependents and verify coverage before superseding originals. If an automatic split has already transferred a link, verify the result before making further changes.

### Checks across replacements

The original scope and parallelism assumptions do not apply to the replacements. Orders 01 and 05 both declare `agent_workflows/cli.py`. Order 01 owns the dependency commands and host planning shortcut. Order 05 owns installation. The installation plan requires checks of both command paths after integration.

Order 04 owns the shared writer protocol for BUG-19. Its replacement must include acquisition and release in `agent_workflows/ipd_lifecycle.py::acquire_finalize_lock` and `agent_workflows/ipd_lifecycle.py::release_finalize_lock`. Coordinate with Order 02, which owns the start and completion checks in that file. Verify one owner for competing commits, competing finalizations and a mixed pair. Keep both sets of lifecycle tests.

Orders 01 and 02 must handle dependency errors with empty severity consistently. Orders 02 and 03 must preserve structured question resolution when checking obsolete question formats and matching findings. The replacements must retain the combined checks for each group. The runner integrates isolated changes and revalidates them. Its result alone cannot establish coverage of every defect.

### How to trace each original result

Read each identifier in the validation checklist as the original assignment. Trace it through the replacement coverage table to the implementing plans. Require every contributing plan to pass. The lane owner and roster writers share BUG-22. Each needs separate evidence.

```mermaid
classDiagram
    Coordinator "1" --> "8" OriginalChild : tracks
    OriginalChild "1" --> "1..*" ReplacementPlan : supplies obligations
    ReplacementPlan --> ValidationResult : supplies
```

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

- BUG-39 concerns hiding protected paths inside a read-only Bubblewrap mount with `bwrap --tmpfs`. The security and complexity risk is Medium-High. Incorrect mount ordering can expose protected data. The sandbox replacement for Order 07 must preserve the separate follow-up. Require evidence on supported hosts that masking protects nested paths and that a failed mount prevents launch. Until then, BUG-38 requires refusal of conflicting grants on both backends.
  - Carrier: 90for-xub20
- NOTE-01 through NOTE-08 require triage against the assessment file `.aw/workflow-artifacts/assess-bugs/20261231-183550/findings.csv`. This file was unavailable during review. Order 08 records three checks in NOTE-02. Review the webhook address in health reports, startup after authentication failure and polling above the 40-second request timeout. Preserve the other seven groups by identifier until the source is available.
  - Carrier: 96foc-sed46

The two pending plans above carry the requirement to preserve their respective handoffs during replanning. Both currently refer back to this coordinator. These links cannot serve as independent long-term ownership. Before replacing these records, assign separate live follow-up records for masking and audit triage, transfer both references and verify them. Keep the audit coordinator responsible for the full notes list. Order 08 supplies only the notification evidence.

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
  - Required evidence: For `60hix-pos26`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `BUG-01`, `BUG-03` through `BUG-08`. Invalid dependencies leave records unchanged. Verify commit consent, log selection and planning arguments.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: For `99caw-gin82`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `BUG-02`, `BUG-09` through `BUG-12`. Verify start refusals, ownership of changes, question checks, safe receipt parsing and recovery after failed synchronization.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: For `27tay-qot73`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `BUG-13` through `BUG-16`. Verify retry and correction results, strict audit history, qualified references and case-insensitive finding matches.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: For `21vay-mef19`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `BUG-17` through `BUG-21` and `write_lane_owner` (`BUG-22`). Verify journal recovery, exclusive writers, independent worktrees and complete lane owner records under concurrent writes.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: For `89jib-din39`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `BUG-23` through `BUG-29`. Verify preserved policy, installation paths, ignore rules, safe rollback and consistent rehearsal results.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: For `19way-xag81`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `save_rosters` (`BUG-22`) and `BUG-30` through `BUG-36`. Verify complete concurrent roster saves, separate reports, write evidence, base and packet checks, prompt policy and resume bindings.
  - Observed evidence:
  - Result: pending
- [ ] V-07 validates E-07
  - Required evidence: For `90for-xub20`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `BUG-37`, `BUG-38`, `BUG-40`, `BUG-41`, `BUG-42`. Verify retained sessions on failure, workspace boundaries, refusal on both sandbox backends, prompt relay closure and invalid history bytes.
  - Observed evidence:
  - Result: pending
- [ ] V-08 validates E-08
  - Required evidence: For `96foc-sed46`, require implementing plans in `.aw/records/plans/executed/` with all validations marked `pass` and actual results for `BUG-43` through `BUG-47`. Verify Telegram settings, redacted warnings, offset persistence, exclusive polling and errors with missing retry information.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Each row tracks one original child. All implementation belongs in child plans.

1. No human question is open. This design requires replacement. A new review must clear the rejection. Obtain explicit human approval before executing any replacement or retiring this coordinator. Never count supersession as a fix.
2. The scope of this coordinator is its own plan under `.aw/records/plans/pending/20261231-bugaudit2-00-*.ipd.md`. Each child declares its own files. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Supply `--scope-reason` for each extra path and `--scope-ack` for each unchanged declared path.
3. Each executing child must run its targeted regressions, core tests and mypy type checks. Paste the actual runner output and exit codes. Explain skips. Never claim an unrun check passed.
4. Commit only your own changes with `aw commit <plan> -- <paths>`. Never stage the whole tree. Never push, tag or release without explicit human authorization and the applicable release procedure.
5. Finalization is mandatory for each successful child. In a managed lane the runner owns it. Otherwise the executor runs `aw ipd finalize <plan> --actor <agent/model> --message "<summary>" --apply` after validation. The runner retires the coordinator through `agent_workflows/ipd_lifecycle.py::retire_orchestrator`. Do not move it manually or claim its checklists were performed.
6. The runner can retire a coordinator when all local children are terminal, including `superseded` or `not-executed` children. An `executed:` prerequisite requires execution. Report the actual dispositions. Report the fixes complete only with passing evidence from the implementing children. A replacement coordinator's retirement alone cannot supply that evidence.

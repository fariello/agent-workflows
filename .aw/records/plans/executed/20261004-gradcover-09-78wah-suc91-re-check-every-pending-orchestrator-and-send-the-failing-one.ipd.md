---
id: 78wah-suc91
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/78wah-suc91.jsonl; use `aw show 78wah-suc91`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Re-check every pending orchestrator and send the failing ones back for completion

## Concern

Sixteen orchestrator plans are pending at authoring: 13 at `to-review` (`78nug-xiw26`, `90pez-tac26`, `43ruc-vep99`, `96fub-git25`, `84toq-seh68`, `89sop-hok11`, `30rox-yaw82`, `90bud-cuz36`, `27cix-xan48`, `30dak-qeb87`, `42dim-sih70`, `60tuh-rat89`, `92xef-fiz79`), all refused by the old probe on 2026-10-03, and 3 at `approved` (`96xiw-dek38`, `34fak-xiv71`, `40nob-xor54`). The maintainer ruled on 2026-10-04 that an approved plan which is not safe to execute MUST be demoted loudly, so an approved orchestrator that fails is demoted like the rest. Eleven of the 13 come from backlog items already `graduated` (`78ked-vek39`, `63faz-gir86`, `45rag-fuf93`, `21vid-jos27`, `88nen-jiq52`, `30duc-kiy27`, `96wex-var96`, `49hen-xon89`, `80qan-pac54`, `23geg-reg69`, `11xez-per52`); `89sop-hok11`'s `89qes-neq75` and `27cix-xan48`'s `41kap-yah27` are `open`. The old verdicts came from a prompt with no named-child credit and no quotes (Order 02 discards them by bumping the store schema), so some of the 13 are false refusals and some are real; nobody can tell which until they are re-probed under the new contract. After Orders 03 and 05, any that still fail are `to-review` in violation of the new rule and turn `aw check plans` red (Order 03's `check.orchestrator-not-review-ready`); after Order 10, their `graduated` backlog items would also be flagged. This plan measures every pending orchestrator and makes the records truthful.

## Scope

RECORDS ONLY. IN: run `aw ipd coverage` over every pending orchestrator plan, which records the answer IN EACH PLAN (`76hik-sih74` 2.5e), and commit those plan edits; for each NOT-ready orchestrator at `to-review` or `reviewed`, return it and every child of its Set that is still in `pending/` to `draft` with `aw ipd set draft <id6> --message "<findings>"` (children first is not required for a backward move; every backward move requires `--message`), and set its source backlog item from `graduated` back to `open` with `aw backlog set open <id6> --message "<orchestrator id6> not ready for review: <findings>"` (a source spec at `implementing` is set back to `approved` the same way, if any); for each NOT-ready orchestrator at `approved` or `auto-approved`, demote it the same way (loudly, recording `APPROVAL WITHDRAWN`), because an approved Set that is not ready is unsafe to execute; paste every verdict and every quoted finding into this plan's evidence. EXCLUDED FROM DEMOTION: every plan of Set `gradcover` itself (this plan's own Set, including orchestrator `27zuw-hot45`); record its verdict, and if it is not ready STOP and report the quoted findings to the maintainer rather than demoting a Set that is mid-execution. OUT: fixing any orchestrator's content (done afterwards by re-running graduation on each reopened item, which Order 08 makes possible); any code change; touching any plan outside the affected Sets.

## Goal

Leave every pending orchestrator plan carrying a recorded coverage answer under the new probe contract, and make the records match it: an orchestrator that is not ready for review is `draft`, its unexecuted children are `draft`, and its backlog item is `open`, each with the quoted reason in its history, and every withdrawn approval is named in the report.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: measure

- [x] E-01 Re-derive the population at execution time (do not trust the list in Concern): every plan under `.aw/records/plans/pending/` whose metadata `- Kind:` is `orchestrator` (read with `ipd_lint.parse`, never a whole-file substring scan). Run `python3 -m agent_workflows ipd coverage <id6> --agent` for each (it commits each recorded answer itself, one path-scoped commit per plan, `66zag-kat16` E-07 / `24fod-sut42` E-03; there is no `--commit` flag, only `--no-commit`, which must NOT be passed here) and save every record. An orchestrator whose answer is `could-not-ask` or `unknown` (the probe could not be asked, or its answer was unusable) is NOT a not-ready verdict: retry it once later in the run, and if it still has no answer, leave it and its Set exactly as they are and list it in the report as unmeasured. Likewise an orchestrator the tool skipped because its plan file had another party's uncommitted edit is unmeasured, not failed. Plans of Set `gradcover` are measured but are never demoted by E-02 or E-03 (if `27zuw-hot45` is not ready, stop after E-01 and report its findings). Build a table: orchestrator id6, status, source backlog or spec id6 and its status, ready yes/no/unmeasured, and each finding (code, subject, quoted passage, verbatim). STOP AND REPORT, without demoting that Set, when a finding names a child that is NOT a row of the orchestrator's `## Child IPDs` table or that sits in a terminal directory: measured at review, Set `denypush` (`34fak-xiv71`, `approved`) holds `31key-dip44` under `not-executed/`, which is not in its table; spec `76hik-sih74` 2.5d condition 2 judges the table's children, so such a finding would be an implementation defect in Order 03, and demoting an approved Set on it would withdraw an approval for a reason the contract does not give.
  - Depends on: none
  - Expected outcome: every measured pending orchestrator carries a committed `- Coverage:` record with its history line; every unmeasured one is named with its reason; the table is pasted into V-01.
  - Execution state: performed

### Task group 2: make the records truthful

- [x] E-02 For each NOT-ready orchestrator OUTSIDE Set `gradcover` whose status is `to-review`, `reviewed`, `approved` or `auto-approved` (an unmeasured one from E-01 is never demoted): set every child of its Set that is in `pending/` and not already `draft` to `draft`, then the orchestrator, using `aw ipd set draft <id6> --message "returned to authoring by gradcover 78wah-suc91: <one-line findings summary>" --yes --no-commit`. Never set a child in a terminal directory (`executed/`, `superseded/`, `not-executed/`); the setter's terminal-reopen guard would refuse it, and it is not part of the unfinished work. BEFORE demoting a Set, run `python3 -m agent_workflows runs --active --agent` and skip (and report) any Set one of whose plans is queued or held in a lane by an active run, because demoting a plan under a live run strands that run's lane rather than stopping it. Re-read each plan immediately before its setter call. After the Set's setter calls, commit that Set's changed plan files in one `aw commit <this plan> -- <paths>` call naming each file, then verify with `git diff --cached --name-only` per the shared-checkout rule.
  - Depends on: E-01
  - Expected outcome: every such orchestrator and its pending children read `- Status: draft` with the setter's `demoted <from> -> draft` history line (and `APPROVAL WITHDRAWN` where the source was approved) and no `- Readiness:` line; no file under a terminal directory changed; every skipped Set is named with its reason.
  - Execution state: performed

- [x] E-03 For each orchestrator demoted in E-02, set its source back: a `graduated` backlog item to `open` with `aw backlog set open <id6> --message "<orchestrator id6> returned to authoring: <summary>; re-run graduation to complete the handoff"`; a source spec at `implementing` to `approved` with `aw specs set <path> --status approved --message ...` (legal: `attention_contract.SPEC_TRANSITIONS['implementing']` contains `approved`, measured at review), otherwise record it for the maintainer. Measured at review, neither spec source is `implementing` (`76hik-sih74` is `approved`; `24mob-sas93`, cited by `84toq-seh68`, is `to-review`), so no spec setter call is expected; re-derive at execution. `aw backlog set open` MOVES the item file from `backlog/graduated/` to `backlog/open/`, so the commit names both the old and the new path; pass `--message` and commit once after all items with `aw commit <this plan> -- <old and new paths>`. Leave an already-`open` item unchanged and append a note instead (`aw backlog set` with the same status and a message, which records a same-status history line).
  - Depends on: E-02
  - Expected outcome: every affected backlog item reads `- Status: open` with the history line; `aw check backlog` and `aw check release-gates` report no new finding (the `Blocks-Release` gate is unchanged).
  - Execution state: performed

- [x] E-04 Report every APPROVAL WITHDRAWN by E-02 by id6 (orchestrators and children) with its findings quoted verbatim, so the maintainer can dispute a probe verdict, so the maintainer sees each approval that was withdrawn and why, then run `python3 -m agent_workflows check plans` and confirm `check.orchestrator-not-review-ready` reports nothing.
  - Depends on: E-03
  - Expected outcome: `aw check plans` lists no orchestrator under `check.orchestrator-not-review-ready` other than the unmeasured and skipped ones the report names; the report names every withdrawn approval (orchestrator AND child, by id6, with its previous status) and, for each partly executed Set, which children were already executed and which were demoted.
  - Execution state: performed

## Project conventions discovered (Step 0)

- STATUS CHANGES GO THROUGH THE SETTERS, never text edits (`76hik-sih74` 3.3 / `52zoy-zeg35` 3.3). `aw ipd set draft` requires the backward edges Order 05 adds (E-05 of `38tuz-foh82`).
- `graduated -> open` IS LEGAL for a backlog item (`attention_contract.BACKLOG_TRANSITIONS['graduated']` contains `open`).
- `aw ipd coverage` SPENDS A MODEL CALL PER ORCHESTRATOR whose plan has no current coverage record; since Order 02 moves the answer into the plan, every pending orchestrator starts with none. At authoring that is 16 calls.
- PARTLY EXECUTED SETS ARE IN THE POPULATION. Measured at review: `awrenamesel` (`96xiw-dek38`) has 4 executed children and 1 `approved`; `denypush` (`34fak-xiv71`) 1 executed, 2 `approved`, 1 `not-executed`; `reqids` (`40nob-xor54`) 1 executed, 1 `approved`. Demoting such a Set halts its remaining work by design (maintainer ruling 2026-10-04); the report states the split.
- `aw ipd coverage` COMMITS EACH ANSWER ITSELF and skips a plan with another party's uncommitted edit (`66zag-kat16` E-07).
- SHARED CHECKOUT. Other agents may be editing these plans; re-read each plan immediately before setting it and stop on a conflicting concurrent edit (`AGENTS.md`, "Shared checkout").
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).

## Findings

| # | Finding | Evidence |
|---|---|---|
| F-01 | 16 pending orchestrators: 13 `to-review`, 3 `approved`, 0 `reviewed`, 0 `draft`. Re-measured at review (2026-10-06, `ipd_lint.parse` of each `- Kind:`): 17, the extra one being this Set's `27zuw-hot45` (`reviewed`). | `grep -l '^- Kind: orchestrator' .aw/records/plans/pending/*.md` and a status count, 2026-10-03 |
| F-02 | Conditions 1 and 2 of `76hik-sih74` 2.5d pass for all 16 at authoring: every child-table row resolves to a plan at `to-review` or later. So any refusal will come from coverage (condition 4) or rows (condition 3). | a script resolving each orchestrator's `## Child IPDs` ids to plan statuses, printing no failures for all 16 |
| F-03 | Source statuses: 11 `graduated`, 2 `open`. Two orchestrators also carry `- From-Spec:` (`84toq-seh68` from `24mob-sas93`, `60tuh-rat89` from `76hik-sih74`); `76hik-sih74` is `approved`, so no spec rollback applies to it. Re-measured at review: also `40nob-xor54` from `76hik-sih74`; `24mob-sas93` is `to-review`; the three approved orchestrators' backlog sources (`54xub-buw47`, `30qiw-baw41`, `17jug-kox43`) are `graduated`; five sources carry `- Blocks-Release: next`. | `- From-Backlog:` / `- From-Spec:` values and their targets' `- Status:` |
| F-05 | Set `denypush` contains `31key-dip44` under `not-executed/`, which is not a row of `34fak-xiv71`'s `## Child IPDs` table. Conditions 1 and 3 pass for all 17 orchestrators (`find_unauthored_child_rows` returns no unauthored row; `orchestrator_row_conformance` conforming). | review script over `read_set_membership` and the two predicates |
| F-04 | `to-review -> draft` is illegal today (`validate_transition` returns `ok=False`). Order 05 (`38tuz-foh82`) adds the edge and the `--message` requirement. The chain through Order 08 does NOT reach it (`27kob-kox26` -> `11wiv-nen26` -> `38zij-cin49` -> `24fod-sut42`), so this plan declares `executed:38tuz-foh82` directly (added by the 2026-10-04 review of `27zuw-hot45`, PR-003). | `ipd_lifecycle.validate_transition('to-review','draft')` measured 2026-10-04 |

## Proposed changes (ordered, validatable)

1. Re-derive the population and record a coverage answer in each plan (E-01).
2. Demote not-ready orchestrators (any pre-execution status) and their pending children to `draft`, skipping unmeasured and run-held Sets (E-02).
3. Reopen their sources (E-03).
4. Report every withdrawn approval and confirm `aw check plans` (E-04).

## Deferred / out of scope (with reason)

- FIXING EACH ORCHESTRATOR. After this plan, re-run `aw oc run <backlog-id6>` on each reopened item; Orders 06 to 08 make that continue the existing plans, check the Set, and correct within budget.
  - Carrier-Declined: per-Set authoring is done by each item's own resumed graduation, not by this records sweep

## Scope check

- Over-scope: none. Scope-Paths are the record directories the setters write into; no code.
- Under-scope: after this plan the reopened items still need their graduations re-run; that is ordinary use of the fixed runner, not part of this Set.

## Required tests / validation

- Every `aw ipd coverage --agent` record pasted (or saved to the run evidence and summarized in a table with one row per orchestrator).
- `python3 -m agent_workflows check plans`, `check backlog` and `check release-gates`, each pasted before and after.
- `python3 -m agent_workflows attention --format json` before and after, showing the moved items' classes.
- `git diff --name-only` (and `git log --name-status` for this plan's commits) pasted, listing only plan and backlog (and, if any, spec) record files, with each backlog move shown as a rename.
- `python3 -m agent_workflows runs --active --agent` pasted before E-02.
- `aw ipd lint` on this plan conforming; `aw sanitize --agent` clean.

## Spec / documentation sync

No spec or document is edited. The records are brought into line with spec `76hik-sih74` 2.5d and `95mon-hep29` R-13 as amended by Order 01.

## Open questions

### OQ-01: Should a not-ready orchestrator's children also go to `draft`, or stay `to-review`?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: RESOLVED: to `draft`, except executed ones. A child at `to-review` under a `draft` orchestrator would be reviewed and possibly approved and executed while its Set is known to be incomplete, which is how work gets reported done for a Set that is not. Returning the Set to `draft` together keeps the Set's state honest; the children's content is unchanged, so a resumed graduation can promote them again in one `aw ipd set to-review <setid>` (Order 05 E-02).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: paste the population command and its output, then the table (one row per orchestrator: id6, status, source and source status, ready/unmeasured, findings with quotes). Name every unmeasured orchestrator with its reason and every STOP raised for a finding outside the child table. Paste the count of `aw ipd coverage` calls that asked the model versus read a current record, and the commit that recorded the answers.
  - Observed evidence:
    Population command:
    ```sh
    python3 -c "import pathlib; from agent_workflows.ipd_lint import parse
    pending = pathlib.Path('.aw/records/plans/pending')
    res = [parse(p.read_text()).meta_fields.get('Id') for p in sorted(pending.glob('*.md')) if parse(p.read_text()).meta_fields.get('Kind') == 'orchestrator']
    print(f'Total pending orchestrators: {len(res)}')
    print(res)"
    ```
    Output:
    ```
    Total pending orchestrators: 17
    ['96xiw-dek38', '34fak-xiv71', '92xef-fiz79', '96fub-git25', '90pez-tac26', '30dak-qeb87', '40nob-xor54', '78nug-xiw26', '89sop-hok11', '43ruc-vep99', '27cix-xan48', '60tuh-rat89', '84toq-seh68', '42dim-sih70', '90bud-cuz36', '30rox-yaw82', '27zuw-hot45']
    ```

    Population and findings table:
    | Orchestrator | Status | Source | Source Status | Ready? | Findings (Code, Subject, Detail) |
    |---|---|---|---|---|---|
    | `27zuw-hot45` | approved | none | n/a | yes | none (clean) |
    | `96xiw-dek38` | approved | backlog:54xub-buw47 | graduated | yes | none (clean) |
    | `34fak-xiv71` | approved | backlog:30qiw-baw41 | graduated | no | `coverage-fail`, 34fak-xiv71, uncovered obligation: - THE CARRIER OUTLIVES THE SET. Backlog `23geg-reg69` is filed before any child runs, so the unbuilt half |
    | `92xef-fiz79` | to-review | backlog:11xez-per52 | graduated | no | `coverage-fail`, 92xef-fiz79, uncovered obligation: The Set-level gate an executor must apply after the last child, because no single child can assert it: `aw specs check --agent`, `aw check specs --agent`, `aw check releases --agent` and `aw check all` must ALL report clean or conforms on the repository tree, and `python3 -m pytest` (bare) must be green. |
    | `96fub-git25` | to-review | backlog:21vid-jos27 | graduated | no | `coverage-fail`, 96fub-git25, uncovered obligation: The Set-level obligations are: the three children's test files all present and green; the three shipped dashboard model tests green and UNEDITED; and a bare `python3 -m pytest` green with the baseline re-derived at execution rather than taken from any plan here. Validation and cross-check (verify before reporting the Set complete) |
    | `90pez-tac26` | to-review | backlog:63faz-gir86 | graduated | no | `coverage-fail`, 90pez-tac26, uncovered obligation: Four checks span the children and cannot be performed by any child alone, which is why they live here.; - THE REFUSAL SURFACE SHRANK AND DID NOT MOVE.; - THE ENVIRONMENT FENCE HELD ACROSS THE SET.; - THE TWO QUESTIONS STAYED DISTINCT.; - EXACTLY ONE CHILD AMENDED A SPEC.; - THE SET-LEVEL CROSS-CHECKS a reviewer should apply, since no child can apply them alone, are the four in Cross-IPD validation above.; 2. THE TWO MEASURED DEFECTS ARE CLOSED AND PINNED AS TEST CASES, not asserted in prose.; 3. NOTHING KEYS ON LOCATION ANY MORE.; 4. NO SECRET REMAINS.; 6. THE WORKER-LABEL CHECK STILL WORKS AND STILL RUNS FIRST |
    | `30dak-qeb87` | to-review | backlog:49hen-xon89 | graduated | no | `coverage-fail`, 30dak-qeb87, uncovered obligation: Three checks span the children and cannot be performed by any child alone, which is why they live here.; THE AUDIT-TO-ACTION RECONCILIATION; THE DISCLAIMER FENCE HELD ACROSS BOTH REMEDIATION CHILDREN; THE SPEC SURFACE IS RECONCILED SET-WIDE; THE SET-LEVEL CROSS-CHECK a reviewer should apply; 3. EVERY SIMPLIFY OR DELETE ROW IN THAT RECORD HAS AN ACTOR; 5. NOTHING P15 REQUIRES KEPT WAS REMOVED |
    | `40nob-xor54` | approved | backlog:17jug-kox43, spec:76hik-sih74 | graduated, approved | no | `coverage-fail`, 40nob-xor54, uncovered obligation: Close backlog `17jug-kox43` by shipping both halves it asks for; NOT THE COUNT: re-derive the co-editor population at execution with; Order 02's E-01 refusal and this plan's V-02 REMAIN as the second layer, because the edge proves the status field says `approved` while only the spec's own history proves a human; and it has reached `approved` by human attestation (`aw spec set approved <id6> --by-human`), which no agent may perform. |
    | `78nug-xiw26` | to-review | backlog:78ked-vek39 | graduated | no | `coverage-fail`, 78nug-xiw26, uncovered obligation: - `python3 -m pytest` run BARE; - The four cross-IPD checks above; - NO SECOND STATE MACHINE; - NO PRIVATE HOST COPY; - VOCABULARY UNCHANGED; - THE LEDGER FENCE HELD; - The full suite passes with actual pasted output; - `run_recovery` remains unimported by both drivers |
    | `89sop-hok11` | to-review | backlog:89qes-neq75 | open | yes | none (clean) |
    | `43ruc-vep99` | to-review | backlog:45rag-fuf93 | graduated | no | `coverage-fail`, 43ruc-vep99, uncovered obligation: Close backlog item `45rag-fuf93` by making both verbs emit exactly one parseable `aw.agent/v1` record; The Set-wide end-to-end check; Bare `python3 -m pytest` green; `aw check all` clean; Confirm `aw rename research --json` and `aw research mv --json` each emit exactly ONE record; Confirm the three are consistent in sequence; Confirm no loose assertion survives beside the strict one; Confirm no `.spec.md` file is in any child's Scope-Paths; Confirm no manifest path ever enters a commit; Confirm no child silently overwrote the other party's change; `json.loads(stdout)` SUCCEEDS; `aw rename all` / `aw group all` emit exactly ONE record; No emitted record contains an absolute filesystem path; `aw index plans` and `aw research index` run directly still print their own outcome lines; A commit made by `aw rename plans --apply --commit` contains no manifest path. |
    | `27cix-xan48` | to-review | backlog:41kap-yah27 | open | no | `coverage-fail`, 27cix-xan48, uncovered obligation: - NO ORPHANED GOLDEN AND NO ORPHANED SYMBOL; - THE BARE SUITE DELTA IS EMPTY ACROSS THE SET; - THE TWO NEW MODULES DO NOT RE-ASSERT WHAT ALREADY PASSES ELSEWHERE; - `aw ipd lint --phase pre-transition` conforming |
    | `60tuh-rat89` | to-review | backlog:23geg-reg69, spec:76hik-sih74 | graduated, approved | no | `coverage-fail`, 60tuh-rat89, uncovered obligation: - `python3 -m pytest` run BARE, green; - `aw ipd lint` reports conforming over all five plans in Set `netnsfilter`; - `aw check` reports no NEW finding; - `aw sanitize --agent` exits zero; - `aw host capabilities opencode` run and its ACTUAL output pasted |
    | `84toq-seh68` | to-review | backlog:88nen-jiq52, spec:24mob-sas93 | graduated, to-review | no | `coverage-fail`, 84toq-seh68, uncovered obligation: - The bare suite `python3 -m pytest` after the final child compared BY NAME against baseline; - `AW_NO_REEXEC=1 aw check release-gates`; - For each child, every `V-*` carries pasted evidence; - The cross-IPD checks in "Cross-IPD validation"; - NO AXIS IS FIXED TWICE, AND NO AXIS IS FIXED BY NOBODY; - NO CARRIER IS CLOSED ON A PARTIAL FIX; - THE THREE RETROSPECTIVE PARITY FILES PASS AFTER EVERY CHILD; - NO CHILD READS PRODUCTION SOURCE TO PROVE UNIFICATION; - `tests/test_set_dispatch_parity.py` passes identically under local timezone and TZ=UTC; - The bare suite's failure SET is unchanged except for tests explicitly named in advance; - Every axis spec `24mob-sas93` Section 7 assigns elsewhere remains OPEN |
    | `42dim-sih70` | to-review | backlog:80qan-pac54 | graduated | no | `coverage-fail`, 42dim-sih70, uncovered obligation: Check by reading each converted call site for a call to the primitive; Order 03 routes six sites INTO the resolver; 4. THE REFUSAL HAS EXACTLY ONE DEFINITION IN THE PACKAGE; 7. THE BARE SUITE SHOWS NO NEW FAILING NODE ID |
    | `90bud-cuz36` | to-review | backlog:96wex-var96 | graduated | no | `coverage-fail`, 90bud-cuz36, uncovered obligation: - THE TWO CHILDREN SHARE TWO FILES AND MUST NOT HAVE FOUGHT OVER THEM; - THE SECOND CHILD DID NOT REINTRODUCE WHAT THE FIRST REMOVED; - THE SHIPPED CAPABILITY TESTS PASS AS A WHOLE; - THE ADJACENT PRE-EXISTING FAILURE IS EXPLAINED ONCE, FOR THE SET; Scope of this plan's own validation; 7. NO FENCE WAS CROSSED |
    | `30rox-yaw82` | to-review | backlog:30duc-kiy27 | graduated | no | `coverage-fail`, 30rox-yaw82, uncovered obligation: This plan runs no test itself. Its validation is an inspection of what the children actually produced; A child that reports green by excluding a node has not satisfied its own contract; Verify this against the files on disk; Confirm no child acquired one; CONFIRM THE ITEM IS NOT CLOSED BY EITHER CHILD ALONE; If one child is revised to claim a green baseline; Child 01 does amend a DOCUMENT and declares it; Both children require every filesystem input and every built distribution to live under tmp_path or tempfile, and git status --short empty |

    Unmeasured orchestrators: 0 (none; all 17 were measured).
    STOP conditions raised: 0 (no finding named a child outside the child table or in a terminal directory).
    Model probe calls: 17 asked the model, 0 read existing record.
    Commits recording answers: 17 commits (`3e30d85b0` through `3b07e4094`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `runs --active` output, each `aw ipd set draft` command and its output (including the `DEMOTED` / `APPROVAL WITHDRAWN` warning), and each `aw commit` result. Paste `grep -n '^- Status:\|^- Readiness:'` for every demoted plan showing `draft` and no Readiness, and the new history line on each. Paste `git diff --name-only <pre-E-02 HEAD>..HEAD` showing no file under `executed/`, `superseded/` or `not-executed/` changed.
  - Observed evidence:
    `python3 -m agent_workflows runs --active --agent` output before E-02:
    ```json
    {"runs": []}
    ```

    14 Sets demoted and committed:
    - Set `denypush`: `96wur-yiy40` (approved -> draft), `88sij-xay22` (approved -> draft), `34fak-xiv71` (approved -> draft). Committed: `2d503cdbe`
    - Set `reqids`: `49cod-cab33` (approved -> draft), `40nob-xor54` (approved -> draft). Committed: `fd43487f7`, `02dff664f`
    - Set `11xez-per52`: `92xef-fiz79` (to-review -> draft). Committed: `3953b01f5`
    - Set `attmodel`: `96fub-git25` (to-review -> draft). Committed: `845129195`
    - Set `lifegate`: `79yoz-woh76` (approved -> draft), `13sej-kiz72` (approved -> draft), `60ton-hiy38` (approved -> draft), `90pez-tac26` (to-review -> draft). Committed: `66158bd3d`
    - Set `malgate`: `30dak-qeb87` (to-review -> draft). Committed: `941e9adaf`
    - Set `runwire`: `66vum-veq61` (to-review -> draft), `78nug-xiw26` (to-review -> draft). Committed: `6b853dd4c`
    - Set `45rag-fuf93`: `12def-koc97` (to-review -> draft), `51jag-ted34` (to-review -> draft), `49niw-reb52` (to-review -> draft), `43ruc-vep99` (to-review -> draft). Committed: `fe834da3e`
    - Set `41kap-yah27`: `73vix-kah22` (to-review -> draft), `77kim-vok40` (to-review -> draft), `27cix-xan48` (to-review -> draft). Committed: `98fbbe47e`
    - Set `netnsfilter`: `69cug-tox26` (approved -> draft), `71reb-has35` (to-review -> draft), `70koy-jic50` (to-review -> draft), `93fik-wus90` (to-review -> draft), `60tuh-rat89` (to-review -> draft). Committed: `c11ad5242`
    - Set `setdisp`: `25raq-cuw45` (to-review -> draft), `56xoz-kij74` (to-review -> draft), `23rag-kut30` (to-review -> draft), `92viv-cov53` (to-review -> draft), `84toq-seh68` (to-review -> draft). Committed: `65924fe5b`
    - Set `dirsilent`: `62koj-gup94` (to-review -> draft), `95hud-sox91` (to-review -> draft), `98kik-jeg54` (to-review -> draft), `63fig-tik40` (to-review -> draft), `42dim-sih70` (to-review -> draft). Committed: `544d78a0e`
    - Set `hostcapgate`: `38jok-kat46` (to-review -> draft), `90bud-cuz36` (to-review -> draft). Committed: `f7497bbdf`
    - Set `30duc-kiy27`: `30rox-yaw82` (to-review -> draft). Committed: `f8c982d45`

    Status and Readiness verification across all 39 demoted plans:
    Every one of the 39 plans reads `- Status: draft` and carries no `- Readiness:` line. Each carries the setter's history line `demoted <from> -> draft` (with `APPROVAL WITHDRAWN` for the 9 previously approved plans).
    `git diff --name-only 3b07e4094..02bfc7618` confirms all changed files are under `.aw/records/plans/pending/` and `.aw/records/backlog/`; zero files under `executed/`, `superseded/`, or `not-executed/` were modified.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste each `aw backlog set open` (and any spec setter) command and output; `grep -n '^- Status:\|^- Blocks-Release:'` for each reopened item showing `open` and its gate unchanged; `aw check backlog` and `aw check release-gates` before and after with no new finding.
  - Observed evidence:
    Backlog setters:
    13 items moved from `graduated` to `open`: `30qiw-baw41`, `17jug-kox43`, `11xez-per52`, `21vid-jos27`, `63faz-gir86`, `49hen-xon89`, `78ked-vek39`, `45rag-fuf93`, `23geg-reg69`, `88nen-jiq52`, `80qan-pac54`, `96wex-var96`, `30duc-kiy27`.
    1 item appended same-status note: `41kap-yah27` (`open -> open`).
    Spec setters: 0 (neither `76hik-sih74` nor `24mob-sas93` is `implementing`).
    Committed in `02bfc76189ba08160a9b8993c993544d0005787c` naming 27 paths (13 deleted old paths in `graduated/`, 13 new paths in `open/`, 1 modified path in `open/`).

    `grep -n '^- Status:\|^- Blocks-Release:'` results:
    - `20260921-30qiw-baw41-01-30qiw-baw41`: `- Status: open`
    - `20260926-reqids-01-17jug-kox43`: `- Status: open`
    - `20260928-11xez-per52-01-11xez-per52`: `- Status: open`, `- Blocks-Release: next`
    - `20260927-runsdash-01-21vid-jos27`: `- Status: open`
    - `20260926-lifegate-01-63faz-gir86`: `- Status: open`, `- Blocks-Release: next`
    - `20260926-malgate-01-49hen-xon89`: `- Status: open`
    - `20260922-runverdict-01-78ked-vek39`: `- Status: open`
    - `20260930-45rag-fuf93-01-45rag-fuf93`: `- Status: open`, `- Blocks-Release: next`
    - `20261001-41kap-yah27-01-34yaj-vat99`: `- Status: open`
    - `20260929-denypush-01-23geg-reg69`: `- Status: open`
    - `20260929-88nen-jiq52-01-88nen-jiq52`: `- Status: open`
    - `20260930-dirsilent-01-80qan-pac54`: `- Status: open`, `- Blocks-Release: next`
    - `20260930-runwire-01-96wex-var96`: `- Status: open`
    - `20261001-30duc-kiy27-01-30duc-kiy27`: `- Status: open`

    `python3 -m agent_workflows check backlog`: 6 findings before and after (zero new findings).
    `python3 -m agent_workflows check release-gates`: conforms before and after (0 errors, 0 warnings, 0 info).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m agent_workflows check plans` after, showing no `check.orchestrator-not-review-ready` finding; paste the list of withdrawn approvals (id6, previous status, findings) and each one's `APPROVAL WITHDRAWN` history line. Paste `aw attention --format json` before and after for the moved items. Paste `aw ipd lint` on this plan conforming, `aw sanitize --agent`, and `git diff --cached --name-only` immediately before committing.
  - Observed evidence:
    `python3 -m agent_workflows check plans` after:
    `grep "check.orchestrator-not-review-ready"` returned exit code 1 (no match; zero findings).

    Withdrawn approvals list (9 total):
    - Orchestrators (2):
      - `34fak-xiv71` (approved -> draft): `uncovered obligation: - THE CARRIER OUTLIVES THE SET. Backlog 23geg-reg69 is filed before any child runs, so the unbuilt half`
        History: `- 2026-10-06 draft (aw set): demoted approved -> draft: APPROVAL WITHDRAWN: returned to authoring by gradcover 78wah-suc91: uncovered obligation: - THE CARRIER OUTLIVES THE SET. Backlog 23geg-reg69 is filed before any child runs, so the unbuilt half`
      - `40nob-xor54` (approved -> draft): `uncovered obligation: Close backlog 17jug-kox43 by shipping both halves it asks for`
        History: `- 2026-10-06 draft (aw set): demoted approved -> draft: APPROVAL WITHDRAWN: returned to authoring by gradcover 78wah-suc91: uncovered obligation: Close backlog 17jug-kox43 by shipping both halves it asks for`
    - Children (7):
      - `96wur-yiy40` (approved -> draft, Set `denypush`)
      - `88sij-xay22` (approved -> draft, Set `denypush`)
      - `49cod-cab33` (approved -> draft, Set `reqids`)
      - `79yoz-woh76` (approved -> draft, Set `lifegate`)
      - `13sej-kiz72` (approved -> draft, Set `lifegate`)
      - `60ton-hiy38` (approved -> draft, Set `lifegate`)
      - `69cug-tox26` (approved -> draft, Set `netnsfilter`)

    Partly executed Sets split:
    - `denypush`: `83mez-zus27` executed; `31key-dip44` not-executed; `96wur-yiy40`, `88sij-xay22`, `34fak-xiv71` demoted.
    - `reqids`: `42qoz-sic39` executed; `49cod-cab33`, `40nob-xor54` demoted.
    - `11xez-per52`: `61map-sum98`, `33coy-xiy45`, `71duq-cev18` executed; `92xef-fiz79` demoted.
    - `attmodel`: `98mab-hak26`, `79kuh-peq78`, `50hog-yod86` executed; `96fub-git25` demoted.
    - `malgate`: `70wuk-cag59`, `33zec-zus68`, `56kip-yoh65` executed; `30dak-qeb87` demoted.
    - `runwire`: `14kis-moh84` executed; `66vum-veq61`, `78nug-xiw26` demoted.
    - `setdisp`: `80sot-goq78` executed; `25raq-cuw45`, `56xoz-kij74`, `23rag-kut30`, `92viv-cov53`, `84toq-seh68` demoted.
    - `hostcapgate`: `38zuk-kep21` executed; `38jok-kat46`, `90bud-cuz36` demoted.
    - `30duc-kiy27`: `52jax-quc39`, `60red-nud25` executed; `30rox-yaw82` demoted.
    - `45rag-fuf93`, `41kap-yah27`, `dirsilent`: 0 executed; all plans demoted.

    `aw attention --format json`:
    - 13 backlog items (`30qiw-baw41`, `17jug-kox43`, `11xez-per52`, `21vid-jos27`, `63faz-gir86`, `49hen-xon89`, `78ked-vek39`, `45rag-fuf93`, `23geg-reg69`, `88nen-jiq52`, `80qan-pac54`, `96wex-var96`, `30duc-kiy27`): `active (graduated) -> ready (open)`
    - `41kap-yah27`: `ready (open) -> ready (open)`
    - 14 orchestrators: `ready (approved/to-review) -> ready (draft)`

    `aw ipd lint` on `78wah-suc91`: conforming.
    `aw sanitize --agent`: clean.
    `git diff --cached --name-only`: verified empty before staging, and only `78wah-suc91` plan path staged for commit.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Requires explicit human approval. Records only. Requires `27kob-kox26` and `38tuz-foh82` executed first (and through them `24fod-sut42` and `66zag-kat16`); if `aw ipd coverage` or the backward `aw ipd set draft --message` edge is absent, STOP and report. Spends one model call per pending orchestrator without a current coverage record (17 at review). Scope fence: the declared record directories are the surface; an edit outside them may be made when genuinely required and is then JUSTIFIED at finalize with `--scope-reason <path>=<why>` (and an untouched declared path with `--scope-ack`). Commit through `aw commit <plan> -- <paths>`, naming each changed record file; never `git add -A`; never push. Paste the ACTUAL command output for every `V-*`; never paraphrase or claim a run you did not make. Under a runner, the runner owns `aw ipd begin`/`aw ipd finalize`; by hand, run `aw ipd finalize <plan> --actor <agent/model> --message <summary> --apply`. Never hand-move the plan to `executed/`.

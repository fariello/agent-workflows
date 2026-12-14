---
id: 96vin-xab33
---
<!-- aw-managed: metadata lives in .aw/records/meta/96vin-xab33.jsonl; use `aw show 96vin-xab33`; agents read .aw/AGENT_QUICKSTART.md -->
# Walkthrough: aw drain walkthrough

Running log for the repository-wide drain pass.

## Run Metadata

- Agent tag: `oc-2680`.
- Repository: `agent-workflows`.
- `aw` version at baseline: `1.3.0rc2.dev16906+g09ce37400`.
- Start: 2026-12-13 UTC. Baseline: `09ce37400` on `main`.
- Status: in-progress. Slice: all work.
- Operational prompts: enabled. Research prompts: triage only; no roster supplied.
- Last selected unit: audit documentation plan 80dew-xag29 and its follow-up backlog item.
- Active peer runs at baseline: none. Unpushed baseline: eight commits.
- Scope restriction: do not modify the unidentified example application records.

## Queue Progress Snapshots

At baseline, `aw attention --order-by depth --format json` reported a valid view:

| Tree | Status counts |
| --- | --- |
| Specifications | 3 implementing, 4 approved, 3 reviewed, 1 deferred, 34 implemented, 1 parked, 8 superseded |
| Backlog | 3 open, 10 graduated, 5 blocked, 1,394 done, 18 parked |
| Plans | 36 approved, 16 to-review, 2,180 executed, 17 not-executed, 56 superseded |
| Prompts | 0 pending, 20 executed, 6 reusable, 5 superseded |

The three reviewed specifications await human approval. The pending prompt query found no operational or research prompts. The initial worktree inventory contained two unregistered worktrees and seven parked branches. One raw inbox drop awaits a human adoption decision. Further per-item triage is required; these counts do not establish that every remaining item is actionable.

At 2026-12-13 03:24 UTC, `aw ipd board` reported 46 pending plans: 30 approved and 16 to-review. Five driver runs were active: `77pim-zab17`, `42nik-xuq14`, `39zuj-qah75`, `88net-zih61`, and `73gon-zom99`. Three orphaned OpenCode workers also remained alive for the interrupted `27nik-res48`, `39dam-gud72`, and `85suh-gof99` attempts. The attention view was invalid because it reported one superseded lane and two stranded lanes. These counts do not establish a runnable queue.

At 03:29 UTC, the same five drivers and three orphaned workers remained live. The attention view still reported three lane violations. `aw lanes prune` previewed `31dov-jij72`, but its first attempt has an uncollected submission. Collection would overwrite the shared outcome from its verified second attempt, so the lane remains preserved. No research roster was configured.

At 03:31 UTC, the same five drivers and three orphaned workers remained live. The pending operational-prompt query returned no matches. The inbox directory contained no raw drops; the earlier drop is no longer present. The attention view remained invalid, so its reported 69 ready, 28 active, 6 blocked, 3,727 done, and 166 parked items are not a trusted queue.

## Unit Ledger Table

| Timestamp UTC | ID / Set | Type | Initial status | Relevance verdict | Actions taken | Final status | Auto-closeout OK? | Commits / run IDs | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-13 01:59 | `43rup-tad23` | Parked plan review | awaiting human in previous run | blocked on a product decision | Inspected the parked review, attempted the integrator, and tested its patch in isolation. Reversed only the patch applied by this drain after repository checks failed. | Preserved on parked branch | Not applicable | `a2e942759`, `run-20261211T205821Z-109546` | The review asks the maintainer to choose the default peer integration ref and whether fetching is offered. Applying its blocking question causes four repository check errors in the parent and dependents. No decision was guessed. |
| 2026-12-13 02:00 | `31dov-jij72` / `lifepol` | Approved plan | approved | relevant and actionable | Inspected the plan and its approval history; prepared the queue and launched the isolated OpenCode execution with independent validation. | Running | Pending | `run-20261213T020020Z-2676428` was prepare-only; `run-20261213T020152Z-2678284` is executing. | The plan implements the core lifecycle automation policy. No automatic approval was authorized. |
| 2026-12-13 | `10naf-vim64` / `reslife` | Approved specification | approved | Completion not yet verified | `aw graduation` reports no linked plans, but Set `reslife` has four executed plans that cite this specification. Checked the body-aware pipeline derivation and the triage classifier in current code. | approved | Not established | `56nej-dos78`, `50nec-bun25`, `14saq-zuf57`, `80tig-rad41` | Do not author duplicate plans solely because the provenance link is absent. Verify all acceptance criteria and the suite before closeout. |
| 2026-12-13 | `99rup-tof18` | Plan review | to-review | Needs spec-edit acknowledgement | The prepare-only review refused because the plan declares an amendment to implemented specification `73wub-pof77`. | to-review | Not applicable | none | The runner requires explicit acknowledgement before unattended handling of the declared specification edit. No acknowledgement or approval was inferred. |
| 2026-12-13 | `27nik-res48` | Backlog | open | relevant; not yet planned | Confirmed that the existing split validation can accept replacements that omit an original obligation. `aw graduation` found no linked plan. | open | Not applicable | `78vew-rik42` | A plan must define the coverage judgment and its failure policy; the existing policy plan `54rus-hug83` does not cover this comparison. |
| 2026-12-13 | `89xag-dey90` | Backlog | open | relevant; not yet planned | Inspected the recovery investigation and checked for linked plans. | open | Not applicable | `78vew-rik42` | Design general rejected-review recovery separately from the automatic-split defect. |
| 2026-12-13 | `39dam-gud72` | Backlog | open | relevant; investigation not yet planned | Checked the recorded Kiro session failure and searched for linked plans. The original comparison logs are not tracked. | open | Not applicable | none | The cause remains unknown. Reproduction and planning remain open; no external cause was assumed. |
| 2026-12-13 02:08 | `27nik-res48` | Backlog planning | open | relevant and actionable | The Antigravity runner rejected its configured model and produced no plan. Retried with OpenCode without authorizing approval. | Open; retry running | Pending | Failed `run-20261213T020825Z-2742909`; retry `run-20261213T021119Z-2751183` | Inspect the retry's plans and release-gate handoff before claiming graduation. |
| 2026-12-13 02:09 | `39dam-gud72` | Backlog planning | open | relevant and actionable | Reproduced a session failure with the offline fake Kiro host. The Antigravity runner rejected its configured model; retried planning with OpenCode. | Open; retry running | Pending | Failed `run-20261213T020902Z-2744229`; retry `run-20261213T021121Z-2751307` | The fake-host result does not establish the cause of the unavailable live comparison run. |
| 2026-12-13 02:12 | `85suh-gof99` / `corebudget` | Approved plan | approved | relevant and actionable | Launched an isolated OpenCode run to reduce the core suite's wall time without weakening tests. | Running | Pending | `run-20261213T021208Z-2752739` | Inspect validation and integration before claiming completion. |
| 2026-12-13 02:16 | `47rom-jep80` / `migresidual` | Approved plan | approved | relevant and actionable | Executed and independently verified the bare migration and dry-run journal changes; the runner integrated them to main. | executed | Backlog `23qut-kox42` closed done with the executed plan as evidence. | `run-20261213T021640Z-2823266`; implementation `14ad69ad6`, integration `1366eff45` | The verification record reports targeted tests and `aw suite` passed. It does not establish that the earlier bare core-suite time-budget failure is resolved. |
| 2026-12-13 02:17 | `89xag-dey90` / `revrecover` | Backlog | open | relevant; peer-occupied Set | Confirmed no linked plan exists and checked the backlog outcome. The active split-coverage planning run uses the same Set. | open | Not applicable | `run-20261213T021119Z-2751183` | Wait until the active Set run finishes before planning general rejected-review recovery. |
| 2026-12-13 02:17 | `76hik-sih74` | Approved specification | approved | Living contract | Checked its history and linked work. The maintainer's 2026-10-25 ruling keeps it approved and tracks unbuilt pieces separately. | approved | Not applicable | `aw show 76hik-sih74 --history`; `aw graduation 76hik-sih74` | Do not close or duplicate the entire specification on the strength of completed linked plans. |
| 2026-12-13 02:18 | `75buc-tex18` / `installgit` | Approved plan | approved | relevant and actionable | Inspected its backlog item and approval history, then launched an isolated OpenCode execution with independent validation. | Running | Pending | `run-20261213T021827Z-2832396` | The plan must report and commit installer deletions. Inspect validation, integration, and backlog closeout before claiming completion. |
| 2026-12-13 02:19 | `10naf-vim64` | Approved specification | approved | Completion and contract need reconciliation | Reviewed all six acceptance criteria, the executed `reslife` plans, the later AC-5 plan, and the metadata cutover contract. | approved | Not established | `47vik-tuy16`, `62yig-vex62`, `45xew-rij49` | AC-5 has executed behavioral coverage, but AC-3 still requires a research `INDEX.json`, which the later metadata specification forbids. The core suite also remains red on its time budget. Do not transition or duplicate implementation without resolving the contract and validation. |
| 2026-12-13 02:21 | `90bof-xow27` / `qpipe` | Approved plan | approved | relevant and actionable | Checked its implementing specification, reviewed scope and approval history, then launched isolated execution with independent validation. | Running | Pending | `run-20261213T022118Z-2862330` | This is Part 1 admission logic. The separate Part 2 plans still require decisions recorded in the parked reviews. |
| 2026-12-13 02:22 | `26yaj-mek30` / `revsteps2` | Plan review | to-review | blocked by prerequisite | Inspected the plan and prepared a review. The runner refused because its prerequisite `79rov-coh11` is not executed. | to-review | Not applicable | `aw oc run 26yaj-mek30 --action review --unattended --prepare-only` | Resolve the prerequisite's parked review and human question first. |
| 2026-12-13 02:23 | `18pup-fuc99` / `awfed` | Plan review | to-review | relevant and actionable | Prepared and launched an isolated review of the federation orchestrator. | Running | Pending | `run-20261213T022337Z-2941558` | The parked review of child `43rup-tad23` remains a separate unresolved product decision. |
| 2026-12-13 02:24 | `66kos-fij26` / `renamerevie` | Approved plan | approved | relevant and actionable | Checked the approved plan, command scope, history, and runner preparation; launched isolated execution with independent validation. | Running | Pending | `run-20261213T022437Z-2955617`; `run-20261213T022008Z-2843226` and `run-20261213T022419Z-2954715` were prepare-only. | The plan relocates the review-event writer; check its test evidence and integration before claiming completion. |
| 2026-12-13 02:24 | `70qiz-veg50` / `awfed` | Plan review | to-review | blocked by prerequisite | Prepared a review; the runner refused because `43rup-tad23` is not executed. | to-review | Not applicable | `aw oc run 70qiz-veg50 --action review --unattended --prepare-only` | Resolve the prerequisite's parked review and product decision first. |
| 2026-12-13 02:24 | `47rut-naz27` / `qpipe` | Plan review | to-review | blocked by prerequisite | Prepared a review; the runner refused because `21wid-qam78` is not executed. | to-review | Not applicable | `aw oc run 47rut-naz27 --action review --unattended --prepare-only` | Resolve the prerequisite's parked review and approval-scope decision first. |
| 2026-12-13 02:26 | `92naf-nop94` / `testeff2` | Approved plan | approved | relevant; timing-sensitive validation deferred | Inspected the plan and its linked backlog. It requires before-and-after wall-clock measurements and mutation probes. Nine other runs were active during this check, including test and installation work. | approved | Not applicable | `aw graduation 82tac-foz42` | Run its measurements when concurrent work no longer makes the comparison unreliable. |
| 2026-12-13 02:32 | `31dov-jij72` / `lifepol` | Approved plan | approved | interrupted; child process still live | The outer shell timed out after 1,800 seconds and killed the driver. `aw runs` projects `abandoned?`, and the lane has uncommitted changes to `agent_workflows/attention_contract.py` and `tests/test_attention_contract.py`. The OpenCode child process is still alive with parent PID 1. | approved; lane preserved | Not established | `run-20261213T020152Z-2678284` | Do not repair, resume, modify, or remove the lane while its orphaned child can still write. Once it exits, inspect the outcome and worktree before reconciling the run or resuming it. |
| 2026-12-13 02:44 | `76yeh-wib20` / `artifact-ids` | Approved specification | approved | Existing implementation; human closeout | `aw graduation` lists 14 executed plans and three superseded plans. The final child `79soz-mad25` records cross-Set and mixed-format verification. An earlier audit left the specification for human closeout. | approved | Not revalidated in this pass | `12cub-gaj65`, `79soz-mad25`; `aw show 76yeh-wib20 --history` | Do not author duplicate plans from status alone or set the specification to implemented. |
| 2026-12-13 02:44 | `72zaw-gop28` / `kirorunner` | Approved specification | approved | Existing implementation; human closeout | `aw graduation` lists five executed plans. An earlier audit left the specification for human closeout. | approved | Not revalidated in this pass | `12vif-had28`; `aw show 72zaw-gop28 --history` | The separate active investigation `39dam-gud72` concerns a review-session failure; it does not establish completion of every specification criterion. |
| 2026-12-13 02:45 | `77pim-zab17` / `awnamespace` | Approved plan | approved | relevant and actionable | Inspected the plan, approval history, source backlog, and maintainer's syntax ruling. Prepared and launched isolated execution with independent validation. | Running | Pending | `run-20261213T024601Z-3651864`; `run-20261213T024345Z-3573740` was prepare-only. | Verify the execution run's validation, integration, and closeout before claiming completion. The rest of the Set remains dependent on this child. |
| 2026-12-13 02:52 | `75buc-tex18` / `installgit` | Approved plan | approved | relevant and actionable | The driver verified the installer fix, integrated it to main, and closed its source backlog. An earlier intermediate status showed `fail-gate` while the driver was still running; its final status is `executed`. | executed | Backlog `86xok-kab66` closed done. | `run-20261213T021827Z-2832396`; integration `aade56742` | The verifier recorded the suite output below. This does not establish that bare pytest meets the core time budget. |
| 2026-12-13 02:52 | `66kos-fij26` / `renamerevie` | Approved plan | approved | relevant and actionable | The driver verified the review-event command relocation and integrated it to main. It recorded justified scope additions and a follow-up item for the original plan's missing callers. | executed | Backlog `28jiz-mif11` remains graduated; five sibling carriers are not yet terminal. | `run-20261213T022437Z-2955617`; integration `8616f7c69`; `97wom-fic25` | The next child updates workflow instructions to invoke the new command. |
| 2026-12-13 02:53 | `60feb-gig31` / `renamerevie` | Approved plan | approved | relevant and actionable | Confirmed the prerequisite `66kos-fij26` executed, prepared the queue, and launched the isolated runner with independent validation. | Running | Pending | `run-20261213T025239Z-3924882` was prepare-only; `run-20261213T025317Z-3928480` is executing. | The live run must finish validation and integration before this child can be called executed. |
| 2026-12-13 02:53 | `31dov-jij72` / `lifepol` | Interrupted plan | approved | interrupted; child process still live | The orphaned child committed `d603408b5` in its lane. The worktree was clean at the snapshot, but the child was still live. `aw attention` reported a stranded lane. | approved; lane preserved | Not established | `run-20261213T020152Z-2678284`; `d603408b5` | Do not integrate, repair, or remove the lane while the child can still write. The attention view's stranded-lane diagnostic remains unresolved. |
| 2026-12-13 02:57 | `31dov-jij72` / `lifepol` | Interrupted plan | approved | relevant; recovery in progress | The orphaned child exited, leaving two commits and a clean worktree. The pre-transition plan lint conforms. The integrator refused because the plan was not finalized on the lane. Reconciled the abandoned run as interrupted and launched recovery with independent validation. | Recovery launched | Pending | `run-20261213T020152Z-2678284`; lane tip `37c590af2` | Preserve the original lane. Do not claim execution, independent verification, or integration until the recovery run reports them. |
| 2026-12-13 03:01 | `42nik-xuq14` / `metastale` | New bug | open | relevant | Two synthetic repositories reported a false substantive-edit warning after a successful metadata migration. Created a release-blocking backlog item and research record. | open | Not applicable | `91kig-nuy66` | The cause is not isolated. The fix must preserve committed approval baselines and detect later edits. |
| 2026-12-13 03:03 | `90bof-xow27` / `qpipe` | Approved plan | approved | relevant and actionable | The runner independently verified and integrated the first quick-pipeline child. It cited that child as evidence in the five sibling plans that defer its work. | executed | The associated specification `96kuv-bif43` remains implementing; six linked plans are not terminal. | `run-20261213T022118Z-2862330`; integration `7c02966ac` | The final run status was executed, despite an intermediate `fail-gate` projection. The verifier's `aw suite` output appears below; a bare core-budget pass on combined main is not established. |
| 2026-12-13 03:04 | `42nik-xuq14` / `metastale` | Backlog planning | open | relevant and actionable | Confirmed no linked plan and launched isolated planning without approving the result. | Running | Pending | `run-20261213T030311Z-74010` | Inspect the resulting plan, release-gate inheritance, and conformance before claiming graduation. |
| 2026-12-13 03:05 | `39zuj-qah75` / `qpipe` | Approved plan | approved | relevant and actionable | Confirmed prerequisite `90bof-xow27` was executed and launched isolated execution with independent validation. | Running | Pending | `run-20261213T030520Z-131719` | Do not start dependent work until this run finishes. |
| 2026-12-13 03:07 | `32wub-tic83` / `hostprompt` | Plan review | to-review | blocked by prerequisite and specification-edit acknowledgement | Checked the declared dependency and plan scope. | to-review | Not applicable | `23qup-qot76` | The prerequisite has an unresolved parked review. This plan also declares an approved-specification edit, which requires explicit acknowledgement for an unattended run. |
| 2026-12-13 03:07 | `97wom-fic25` / `renamerevie` | Follow-up backlog | open | related work in flight | The executing agent for `66kos-fij26` filed the item after fixing additional callers. Its summary asks sibling `80dew-xag29` to re-verify documentation changes. | open | Not established | `66kos-fij26`, `80dew-xag29` | Do not close or create overlapping work while the related Set is active. Inspect the sibling's result and the fixed callers after the Set finishes. |
| 2026-12-13 03:13 | `18pup-fuc99` / `awfed` | Plan review | to-review | blocked on a product decision | The review returned an open question about which Git reference in a sibling repository determines whether a dependency is met. Its review commit remains on a parked branch. | awaiting human in run; main remains to-review | Not applicable | `run-20261213T022337Z-2941558`; `2178028dd` | The backlog specifies both local `main` without fetch and remote `origin/main` with optional fetch. The human must choose; do not integrate the review or infer the answer. |
| 2026-12-13 03:13 | `60feb-gig31` / `renamerevie` | Approved plan | approved | completed | The runner independently verified and integrated the review-command instruction update. The verifier fixed a missing installer template hash and reran the named tests and suite. | executed | Backlog `28jiz-mif11` remains graduated while four other linked plans are not terminal. | `run-20261213T025317Z-3928480`; integration `a05617481` | The earlier scope-drift observation for this plan was transient. |
| 2026-12-13 03:14 | `85suh-gof99` / `corebudget` | Approved plan | approved | interrupted; correction worker still live | The first attempt was rejected by the independent verifier. Its correction driver timed out, but its orphaned worker remains alive and can still change the attempt-two worktree. | approved; both lanes preserved | Not established | `run-20261213T021208Z-2752739`; first commit `296cd10df` | Do not integrate the rejected commit or restart, repair, or edit either lane while the worker is live. |
| 2026-12-13 03:14 | `27nik-res48`, `39dam-gud72` | Backlog planning | open | interrupted; workers still live | Both planning drivers timed out, but their orphaned workers remain alive. Each lane now has uncommitted plan files. | open; lanes preserved | Not established | `run-20261213T021119Z-2751183`, `run-20261213T021121Z-2751307` | Do not restart or change their lanes until the workers exit. |
| 2026-12-13 03:17 | `31dov-jij72` / `lifepol` | Recovery of approved plan | approved | completed | The runner independently verified the recovered work, resolved a merge conflict, and integrated the plan. | executed | The specification `96neb-muh63` has five linked plans still approved. | `run-20261213T020152Z-2678284`; integration `7a60b29df` | The original lane's code and tests match main except for additional quick-pipeline configuration in main. The lane cleanup refused because attempt 1 has an uncollected submission. |
| 2026-12-13 03:16 | `88net-zih61` / `renamerevie` | Approved plan | approved | relevant and actionable | Prepared the execution and launched the isolated runner with independent validation. | launching | Pending | `run-20261213T031620Z-548025` was prepare-only. | Do not claim execution or integration until the run finishes. |
| 2026-12-13 03:19 | `73gon-zom99` / `lifepol` | Approved plan | approved | relevant and actionable | Confirmed prerequisite `31dov-jij72` executed, prepared the execution, and launched the isolated runner with independent validation. | launching | Pending | `run-20261213T031859Z-633962` was prepare-only. | Do not claim execution or integration until the run finishes. |
| 2026-12-13 03:24 | `76yeh-wib20` / `artifact-ids` | Approved specification | approved | Existing implementation; completion not established | Ran identifier, mnemonic Set ID, and migration tests on the audit worktree at `1b0e63681`. | approved | Not established | `12cub-gaj65`, `79soz-mad25` | The targeted tests passed, but this does not independently verify every specification requirement or authorize an implemented transition. |
| 2026-12-13 03:24 | `27nik-res48`, `39dam-gud72`, `85suh-gof99` | Interrupted lanes | open or approved | Workers still live | Checked the orphaned worker processes and lane inventory. The first `85suh-gof99` attempt remains rejected by independent verification. | Preserved | Not established | `run-20261213T021119Z-2751183`, `run-20261213T021121Z-2751307`, `run-20261213T021208Z-2752739` | The drivers are no longer live, but their workers can still write. Do not reconcile, rerun, integrate, or prune these lanes while those workers remain live. |
| 2026-12-13 03:31 | `69xaf-fov13` / `qpipe` | Plan | to-review | Decision recorded; retirement is separate | Confirmed the maintainer declined mechanical `--by-human` enforcement in both this plan and specification `96kuv-bif43`. The plan says the maintainer retires it if declined. Its sibling `39zuj-qah75` is running. | to-review | Not applicable | `aw show 69xaf-fov13`; `aw show 96kuv-bif43` | Do not infer authorization for the separate retirement or modify the active Set. |
| 2026-12-13 03:31 | `88sug-qox37`, `15but-vix35` / `testeff2` | Approved plans | approved | Relevant; timing-sensitive validation deferred | Both plans require before-and-after wall-clock evidence. Five drivers and three orphaned workers were live during the assessment. | approved | Not applicable | `aw show 88sug-qox37`; `aw show 15but-vix35` | Run their measurements when concurrent work no longer makes the comparison unreliable. `57nig-ven20` depends on both and `92naf-nop94`. |
| 2026-12-13 03:35 | `88net-zih61` / `renamerevie` | Approved plan | approved | Completed | The runner independently verified the review-command updates and merged them to main. | executed | Source backlog `28jiz-mif11` remains graduated while two child plans and the orchestrator remain pending. | `run-20261213T031747Z-601900`; integration `77f2cb17c` | The verifier recorded a clean `aw suite` result below. Its record also reports three unrelated attention findings; do not treat that as a clean attention check. |
| 2026-12-13 03:35 | `80dew-xag29` / `renamerevie` | Approved plan | approved | Relevant and actionable | Confirmed the prerequisite `66kos-fij26` is executed and six old review-command references remain in records READMEs. Prepared and launched isolated execution with independent validation. | Running | Pending | `run-20261213T033531Z-1179233`; `run-20261213T033505Z-1161892` was prepare-only. | Recheck the documentation edits against backlog `97wom-fic25`. Do not claim execution or integration before the driver finishes. |

## Worktree, Stranded-Lane, and Missed Auto-Closeout Audit

| ID / Branch | Type | Expected state | Observed state | Resolution | aw defect / repro notes |
| --- | --- | --- | --- | --- | --- |
| `backlog/triage-three-defects` | Unregistered worktree | Preserve unowned work | Contains untracked backlog files and metadata. | Preserved. | None established. |
| `fix/question-box-style` | Unregistered worktree | Do not disturb a potentially active peer | Clean and its branch has no commits beyond `main`; ownership is not established. | Preserved pending ownership confirmation. | None established. |
| `aw/parked/run-20261211T205821Z-109546/43rup-tad23` | Parked review | Recover useful reviewed changes without losing the human question | Branch exists and carries `a2e942759`; applying it makes `aw check` fail with four errors because of the unresolved blocking question. | Preserved branch; no changes integrated. | `aw oc integrate 43rup-tad23 --run-id run-20261211T205821Z-109546` returned `lane-absent` and claimed no branch exists, although `git branch --list` shows it. Exit 1. |
| `2rijnq` | Historical parked review | Do not duplicate completed work | The parked review's three changed files match the corresponding files in main's review commit `8f67bf711`. The later ID migration names the executed plan `81qep-vug20`. | Preserved branch; the review changes were already landed before ID migration. | None established. |
| `47rom-jep80` / `23qut-kox42` | Completed runner closeout | Executed plan on main and its source backlog done | Plan is in `executed/`, backlog is in `done/`, and `aw graduation 23qut-kox42` lists the executed plan as its only linked carrier. | No manual closeout required. | Runner reported independent verification and integration; its worktree is no longer listed. |
| `i1gsan` | Historical parked review | Do not discard unrecovered work | The later review and executed plan landed on main, but the parked branch also created `agmp4c`, a legacy-format backlog item absent from main. Its concern was not found in the later review. | Preserved branch and its unmerged backlog item; do not apply the old branch over executed history. | The fallback is reachable by commands in a stamped but inconsistent fixture, as described below. Assess the supported historical-blob and missing-log cases against spec `45xew-rij49` before removing it or adopting the old item. |
| `drain/oc-2680-records` | Temporary records worktree | Clean up after this drain's records are integrated | Its walkthrough update landed in `6b7861a6f`; the worktree was clean and its branch was an ancestor of `main`. | Removed the worktree after verification. The merged branch remains. | None. |
| `75buc-tex18` / `86xok-kab66` | Completed runner closeout | Executed plan on main and its source backlog done | Both are terminal on main. An intermediate view showed `fail-gate` before the active driver completed integration. | No manual recovery required. | The transient status is not evidence of a final integration failure. |
| `66kos-fij26` / `28jiz-mif11` | Completed runner closeout | Executed child on main; source backlog remains active until its other carriers finish | Child is executed and five sibling carriers remain approved. | No manual closeout required. | The runner recorded the out-of-scope test and documentation edits needed to preserve the merge gate. |
| `31dov-jij72` | Superseded execution lane | Remove only when all lane content is accounted for | The verified retry landed. The original lane's implementation and tests match main, apart from later additions to `agent_workflows/config.py`. `aw lanes prune --apply` refused: attempt 1 has an uncollected submission and no attempt-keyed collection receipt. | Preserve the lane and submission. | `aw attention --check` labels the lane superseded but its suggested prune is refused by the submission gate. Do not bypass the gate or invent a receipt. |
| `90bof-xow27` / `96kuv-bif43` | Completed runner closeout | Executed child on main; retain the implementing specification until its remaining work is complete | The plan is executed and integrated. Six linked plans remain approved or awaiting review. | No manual closeout. | The final run result supersedes the transient `fail-gate` status. |
| `60feb-gig31` / `28jiz-mif11` | Completed runner closeout | Executed child on main; retain backlog until remaining carriers finish | Child is executed and four linked plans remain approved. | No manual closeout. | Independent verification fixed the installer template-hash omission; the run recorded a scope reason. |
| `85suh-gof99` | Interrupted correction | Preserve rejected and partial work until independent verification succeeds | The first lane contains one unmerged commit. The correction lane has uncommitted changes and its worker is alive even though the driver exited. | Preserve both lanes and leave the run unreconciled while its worker can write. | `aw attention --check` reports the first lane as stranded; the verifier explicitly rejected its first attempt. |
| `31dov-jij72` attempt 1 | Uncollected submission | Preserve both attempts' evidence | `collect_lane_submissions` copies an outcome to the same run-level path for every attempt. Attempt 2's verified outcome already occupies that path. | Do not collect attempt 1 over it or prune the lane. | A safe attempt-specific collection or other verified preservation is needed before cleanup. |

The `23qup-qot76` patch applied in isolation but `aw check` returned three errors, including a blocking open question and dependent-plan findings. It was reversed. The other three review patches did not apply cleanly. Their branches remain intact. The questions ask the maintainer to choose the transport-only exit contract (`23qup-qot76`), citation syntax for proposed targets (`79rov-coh11`), whether to require human attestation for plan approval (`69xaf-fov13`), and the scope of quick-pipeline auto-approval (`21wid-qam78`).

## Defects and Improvement Notes

| Entry | Scope | Observed behavior | Expected behavior | Severity | Disposition |
| --- | --- | --- | --- | --- | --- |
| False `lane-absent` | `aw oc integrate` | The command named an existing parked branch but reported it absent. | Discover the recorded existing branch or report the actual reason it cannot be integrated. | Unclassified | Preserve branch and record exact reproduction above; investigate before attempting a fix. |
| Core suite budget | Repository test gate | An earlier baseline run reported `4717 passed, 1 skipped, 11 warnings in 81.82s` and exited 1 for exceeding the configured budget. | The core gate must finish within its budget. | Existing tracked work | `90kuc-tit99` is graduated; do not claim the suite passed as a gate. |
| Research specification drift | Specification `10naf-vim64` | AC-3 still requires `research/INDEX.json`; implemented metadata specification `45xew-rij49` AC-9 requires all such generated indexes to be deleted. Executed plan `62yig-vex62` removed the research index writers. | The research contract should describe the post-cutover storage and its verifiable provenance query without contradicting the later metadata contract. | Contract mismatch | Preserve both records and do not assert literal AC-3 compliance. A reviewed specification amendment is needed. |
| Legacy metadata fallback | Metadata migration specification `45xew-rij49` | Section 5.2 places legacy readers only in the migration module, while `artifact_meta.history_records` and `read_text` remain reachable from the review-staleness index when a plan has no usable log. | Reconcile supported runtime behavior and the post-cutover contract without discarding historical approval evidence. | Contract mismatch; clean-migration reachability not established | Preserve the parked `agmp4c` evidence. A stamped but inconsistent fixture reaches the fallback through two commands; see the qualification below. |
| Post-migration review warning | Review-staleness advisory | Two successfully migrated synthetic plans reported a substantive edit immediately after migration, including a plan with no content change between review and approval. | Preserve the committed human approval baseline across migration and report later substantive edits. | Bug; release-blocking | Backlog `42nik-xuq14` and finding `91kig-nuy66`. The experiment does not isolate the cause or establish the result for all migrated plans. |
| Scope drift during execution | `aw check` | A check on `main` reported one `check.scope-drift` error for `60feb-gig31` while its execution and verification were still in flight. | The runner must reconcile declared scope or refuse finalization. | Resolved for this plan | The runner recorded the scope reason and integrated the verified plan. The later check no longer reports this plan. |
| Scope drift after driver timeout | `aw check` | The check reports `check.scope-drift` for `85suh-gof99`. Its driver exited during the correction attempt while the worker remained alive. | Reconcile scope and validation without losing the partial work. | Unresolved | Preserve the live worker and both lanes. Do not assume the reported drift is final. |

The false `lane-absent` report occurs because the recovery classifier accepts canonical `aw/lane/` branches and previously reconstructed a different branch when given an `aw/parked/` branch. A fail-closed diagnostic committed on the drain branch as `3b07b0722` reports the recorded branch's existence without integrating it. It does not implement parked-review integration or bypass ownership, review, or test gates. After adding a nested-branch case, `python3 -m pytest -o addopts='' tests/test_runner_shared.py::ReintegrationVerbTests` reported:

```text
collected 9 items
tests/test_runner_shared.py .........                                    [100%]
============================== 9 passed in 2.14s ===============================
```

The core run preceding the nested-branch case ended with exit 1 because it exceeded the budget, although its tests had no assertion failures:

```text
Core tier wall time: 112.20s exceeded budget of 30.00s.
4719 passed, 1 skipped, 11 warnings in 112.19s (0:01:52)
```

The bare core run on commit `3b07b0722`, including the nested-branch case, also exited 1 for exceeding the budget. It reported:

```text
Core tier wall time: 97.91s exceeded budget of 30.00s.
Host 1-minute load average: 10.99 on 12 CPUs
4720 passed, 1 skipped, 11 warnings in 97.91s (0:01:37)
```

The updated code still needs a successful bare core gate before integration. A broad Ruff invocation found 820 findings in the two existing files, and Black was unavailable. Those optional checks were not repository gate passes.

On the audit worktree at `1b0e63681`, the targeted identifier and migration test run reported:

```text
python3 -m pytest tests/test_artifact_id*.py tests/test_mnemonic_setids.py tests/test_migrate_cli.py tests/test_migrations_chain.py
WARNING: 2 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
    2.62s  tests/test_artifact_id_transition.py::test_end_to_end_mixed_format_rehearsal
    2.09s  tests/test_migrate_cli.py::test_bare_migrate_pre_switch_split_brain_and_remaining_records_still_run_layout
550 passed in 21.02s
```

This targeted result does not replace the bare core gate or prove every acceptance criterion of `76yeh-wib20`.

At 2026-12-13 03:24 UTC, `aw check meta` reported `0 metadata drift findings across 4033 record(s)`, and `aw sanitize --agent` reported `outcome: clean`, exit 0, and 0 findings. `aw check --agent` exited 1 with two scope-drift errors, for the live `88net-zih61` run and the interrupted `85suh-gof99` correction. `aw attention --check` exited 1 with the three preserved-lane findings described above. These are not final clean checks.

At 03:29 UTC, `aw check meta` again reported `0 metadata drift findings across 4033 record(s)` and `aw sanitize --agent` reported `outcome: clean`, exit 0, and 0 findings. `aw check --agent` exited 1 with one scope-drift error for the live `77pim-zab17` run. `aw attention --check` exited 1 with the same three lane findings. These checks do not establish a clean final state.

At 03:31 UTC, `aw check meta` reported `0 metadata drift findings across 4033 record(s)`, and `aw sanitize --agent` reported `outcome: clean`, exit 0, and 0 findings. `aw check --agent` exited 1 with one scope-drift error for the still-running `77pim-zab17`. `aw attention --check` exited 1 with the same three lane findings. No final combined test-suite pass is established.

The five research prompts below have no candidate reports in their respective research Sets and no roster was supplied. Replace `<roster>` with an authorized saved roster before running a command; none was launched by this drain:

```text
aw research run 63jom-haq87 --roster <roster> --commit
aw research run 99hob-wam11 --roster <roster> --commit
aw research run 89sos-kep88 --roster <roster> --commit
aw research run 98puk-xeq16 --roster <roster> --commit
aw research run 17rof-zuj41 --roster <roster> --commit
```

The independent verifier for `75buc-tex18` reported this suite result from its isolated lane, not a bare core-budget gate on the combined main tip:

```text
4726 passed, 1 skipped, 11 warnings in 202.43s (0:03:22)
EXIT=0
```

The independent verifier for `88net-zih61` recorded these results on its isolated lane:

```text
python3 -m pytest tests/test_agents_section_records.py tests/test_installer.py tests/test_cutover_log_defects_unmarked_h1.py: 17 passed in 4.11s, exit 0
python3 -m mypy agent_workflows/engine.py agent_workflows/ipd_schema.py agent_workflows/check_engine.py: Success: no issues found in 3 source files, exit 0
aw suite: 4827 passed, 1 skipped, 11 warnings in 159.73s (0:02:39), exit 0
```

The verifier's JSON lists `aw attention --check` as exit 0 while reporting three findings. The independent attention checks in this drain exited 1 with those findings. The suite result is not a bare core-budget pass on the combined main tip.

The independent verifier for `90bof-xow27` recorded these results on its isolated lane:

```text
python3 -m pytest -o addopts="" -q tests/test_quick_pipeline_admission.py tests/test_ipd_schema.py: 125 passed in 6.86s, exit 0
python3 -m mypy agent_workflows/ipd_schema.py agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/ipd_lint.py: Success: no issues found in 4 source files, exit 0
aw suite: 4808 passed, 1 skipped, 11 warnings in 158.50s, exit 0
```

These are the verifier's recorded outputs, not a bare core-budget result on the combined main tip. Its contemporaneous `aw attention --check` reported the separate stranded `31dov-jij72` lane.

At `bf01b65ad`, `aw check` exited 1 with one scope-drift error for the live `60feb-gig31` run and 51 informational findings. Earlier at the same tip, `aw attention --check` reported a valid view with 3,996 items and zero violations, and `aw check meta` reported zero metadata drift findings across 4,033 records. These checks do not establish a final clean combined state.

On the clean records worktree at `680c3e09f`, `aw check` exited 0 with 0 errors, 0 warnings, and 52 informational findings; `aw check meta` reported 0 drift findings across 4,030 records; `aw attention --check` reported a valid view with 3,993 items and 0 violations; and `aw sanitize --agent` returned `outcome: clean`, exit 0, and 0 findings. These checks do not validate the diagnostic commit or a later combined main tip.

The research lifecycle specification `10naf-vim64` requires the whole suite to be green. A targeted run of its research and attention tests returned `202 passed in 18.96s`, but the core gate above failed. Executed plans `50nec-bun25`, `14saq-zuf57`, and `80tig-rad41` cover the original research lifecycle implementation; `62pin-xan53` updates the pipeline derivation, and `47vik-tuy16` covers AC-5's triage classifier. The last plan's recorded bare suite result also exceeded the time budget, despite its V-04 being marked pass; an alternate `aw suite` result is recorded separately. More importantly, `10naf-vim64` AC-3 literally requires an `INDEX.json` that later specification `45xew-rij49` AC-9 prohibits. Its existing history note says all criteria were satisfied, but that note does not resolve this contradiction. The specification remains approved; no duplicate plan or completion claim was made.

For the parked legacy-reader concern, `review_staleness_index` reads plan text through `artifact_meta.read_text` when it cannot resolve a metadata log. Its legacy branch calls `history_records` to find a human approval in an older plan blob. The existing behavioral test creates a legacy plan, verifies that a human approval clears staleness, and verifies that a later edit becomes stale again. On the audit worktree at `8cc8ab794`:

```text
python3 -m pytest -o addopts='' tests/test_review_staleness_advisory.py -k legacy_bullet_format_approval_baseline_fallback
1 passed, 25 deselected in 0.31s
```

To test the command path, this drain repeated that fixture, added `metadata_schema: 2` to its project configuration, and instrumented the legacy-history helper during both command calls. Both commands reached that helper and returned a staleness advisory:

```text
command: ipd lint schema: 2 exit: 1 legacy history branch reached: True
staleness advisory: True stderr:
command: check plans schema: 2 exit: 1 legacy history branch reached: True
staleness advisory: True stderr:
```

This fixture was stamped as current but retained a legacy plan without a metadata log; it was not produced by a successful migration. Both commands returned exit 1, so this is evidence of a fallback on an inconsistent repository, not evidence that a clean migrated repository or a successful command reaches it. The old parked review's proposed backlog record predates the metadata migration and cannot be copied into the current records tree as-is.

The later metadata specification also requires historical revision reads to use the revision's event-log and mirror blobs (Section 4.4 and AC-33), and treats an artifact without a log as an error (Section 4.6). The existing `test_read_at_unlogged_v2_mirror_returns_absent` expects `read_at` to return `absent` for an unlogged mirror. Separately, the review-staleness code uses its legacy approval-history branch only when its current target has no usable log; a target with a usable current log instead searches log blobs. These observations do not prove that pre-cutover approval baselines remain correct after a successful migration. Preserve the historical branch until that case is verified and the conflict with the specification is dispositioned.

Finding `91kig-nuy66` records a subsequent successful-migration experiment. Both a plan approved without an intervening content change and a plan changed before approval were not stale before migration, but were reported stale immediately after migration. A later edit was also reported stale. The experiment establishes a false warning in these synthetic cases; it does not prove why the warning occurs or that the same behavior affects every migrated plan.

For Kiro backlog item `39dam-gud72`, an offline experiment used a qualified fake host and two review items in the same temporary Git worktree. The first turn created a session. The second attempted to resume it:

```text
first review exit: 0
second review exit: 1
second review classification: run_error
second review error: Unknown session kiro-ses-0001
session reused: True
```

`runner_shared` shares the review session across the sweep, but `kiro._lane_kiro_paths` selects a different isolated `KIRO_HOME` for each item. The fake host stores sessions in `KIRO_HOME`, so this explains the offline reproduction. The original live logs are unavailable and the location used by that live host has not been established. Finding `73pac-tuf15` records the evidence and its limits. The observed mismatch is evidence for planning, not proof of the original failure's cause.

Five unrun research prompts remain without a configured roster or explicit research authorization. Their ready-to-run commands, once a roster is chosen, are:

```text
aw research run 63jom-haq87 --roster <roster> --commit
aw research run 99hob-wam11 --roster <roster> --commit
aw research run 89sos-kep88 --roster <roster> --commit
aw research run 98puk-xeq16 --roster <roster> --commit
aw research run 17rof-zuj41 --roster <roster> --commit
```

## Push Checkpoints

| Timestamp UTC | Commit count and range | Pre-push checks | Result |
| --- | --- | --- | --- |
| 2026-12-13 01:57 | 8 commits, `origin/main..09ce37400` | No push checks requested. | not-authorized |
| 2026-12-13 02:17 | 12 commits, `origin/main..680c3e09f` | No push authorized. Final combined-code validation remains outstanding. | not-authorized |
| 2026-12-13 02:19 | 13 commits, `origin/main..6b7861a6f` | No push authorized. Six isolated runs remain active. | not-authorized |
| 2026-12-13 02:22 | 14 commits, `origin/main..8cc8ab794` | No push authorized. Seven isolated runs remain active. | not-authorized |
| 2026-12-13 02:26 | 16 commits, `origin/main..0fa0955de` | No push authorized. Nine isolated runs remain active. The core suite has not passed its wall-time gate. | not-authorized |
| 2026-12-13 02:41 | 23 commits, `origin/main..1366eff45` | No push authorized. Seven other runs remain active, and the interrupted lifecycle-policy child process is still alive. | not-authorized |
| 2026-12-13 02:57 | 38 commits, `origin/main..074ea2fea` | No push authorized. Seven runs are active; lifecycle-policy recovery has just been launched. | not-authorized |
| 2026-12-13 03:04 | 44 commits, `origin/main..d8ccfad68` | No push authorized. Eight runs are active. Final combined-code validation remains outstanding. | not-authorized |
| 2026-12-13 03:07 | 45 commits, `origin/main..bf01b65ad` | No push authorized. Nine runs are active. `aw check` reports the live scope-drift finding above; final combined-code validation remains outstanding. | not-authorized |
| 2026-12-13 03:14 | 52 commits, `origin/main..a05617481` | No push authorized. `aw attention --check` reports the preserved `85suh-gof99` lane; `aw check` reports its scope drift. Final combined-code validation remains outstanding. | not-authorized |
| 2026-12-13 03:18 | 57 commits, `origin/main..7a60b29df` | No push authorized. `aw attention --check` reports the preserved `85suh-gof99` stranded lane and `31dov-jij72` superseded lane. Final combined-code validation remains outstanding. | not-authorized |
| 2026-12-13 03:24 | 59 commits, `origin/main..1b0e63681` | No push authorized. Five drivers and three orphaned workers remain live. The repository and attention checks report findings. | not-authorized |
| 2026-12-13 03:29 | 60 commits, `origin/main..ced4f605e` | No push authorized. Five drivers and three orphaned workers remain live. Final validation remains outstanding. | not-authorized |
| 2026-12-13 03:35 | 65 commits, `origin/main..77f2cb17c` | No push authorized. Five drivers and three orphaned workers remain live. The attention check reports three lane findings; final validation remains outstanding. | not-authorized |
| 2026-12-13 03:40 | 69 commits, `origin/main..871eb02db` | No push authorized. The attention check reports three lane findings; final validation remains outstanding. | not-authorized |

## Quick-plan validation gap

Executed plan `39zuj-qah75` requires a successful bare `python3 -m pytest` and `aw attention --check` in its V-04 validation. Its recorded evidence instead shows `aw suite` runs and an attention check that exited 1 for three lane findings, while V-04 is marked pass. The independent verifier recorded a successful `aw suite` run, but not the two required results. Release-blocking backlog item `66ben-dap73` records the gap and calls for investigation without changing the executed plan. The cause is not yet established.

The diagnostic commit `3b07b0722` remains on the drain branch: its bare core gate exited 1 because the run exceeded the time budget. Do not integrate it until it passes validation on the combined revision. Planning workers for `27nik-res48` and `39dam-gud72`, and the correction worker for `85suh-gof99`, remain alive after their drivers exited; preserve their lanes. The `31dov-jij72` lane contains an uncollected submission, so do not prune it despite the dry-run recommendation.

## Later queue and retirement checks

At 2026-12-13 03:46 UTC, `77pim-zab17` had executed, passed independent verification, and landed on `main` in integration commit `ab3f83ecb`. Its source backlog `50gov-zib19` remains graduated because the other children have not finished. The run also filed release-blocking backlog `44tub-rit17`: the installer can prune user-authored skill files. Planning that fix was launched without approval authority. The next approved slash-command child, `99yeq-guw46`, was also launched with independent validation and an instruction to preserve user-owned skills. Neither new run was complete at this snapshot.

The planning driver for `66ben-dap73`, which tracks the missing quick-plan validation evidence, timed out after 120 seconds. Its OpenCode worker remained alive after the driver exited. Preserve `.aw/worktrees/66ben-dap73` and do not restart or reconcile that run until the worker exits and its work is inspected. The timeout was an outer shell limit, not evidence that planning completed.

The maintainer's recorded decision in specification `96kuv-bif43` declines the mandatory `--by-human` change. A proposed retirement of child `69xaf-fov13` is staged only in the isolated worktree `.aw/worktrees/oc-2680-records6`; it is not on `main`. On that proposed tree, `aw check` exits 1 with five errors: three sibling plans cite the retired child as a carrier, the orchestrator still lists it as an active child, and the specification's graduation check reports incomplete coverage. Keep the proposed retirement isolated until the declined work and remaining obligations are reconciled without bypassing those checks. Do not delete the orchestrator checklist or claim the retirement is complete.

At `ab3f83ecb`, `aw check --agent` exited 0 with zero errors and 51 informational findings. `aw attention --check --agent` exited 1 with the superseded `31dov-jij72` lane and two stranded `85suh-gof99` lanes. The `85suh-gof99` correction worker remained live, and `31dov-jij72` still held an uncollected submission. `aw lanes prune` also proposed removing the timed-out `66ben-dap73` lane even though its worker remained live. Preserve all four lanes; the prune preview is not sufficient proof of safe cleanup.

No push was authorized. At this snapshot `main` was 75 commits ahead of `origin/main`. The combined revision has not passed the required final checks or bare core test gate.

## Documentation plan closeout and validation gap

The runner merged documentation plan `80dew-xag29` in `c34035abb` after reporting independent verification. Backlog `97wom-fic25` described two broken readiness test files and asked the documentation plan to recheck three documentation files. Commit `cd6ad1e0a` updated the test files, and the executed documentation plan records the documentation checks. On `c34035abb`, an independent targeted run produced:

```text
python3 -m pytest -o addopts="" tests/test_docs_check.py tests/test_orch_readiness_companion_membership.py tests/test_review_orch_readiness_companion.py
============================== 29 passed in 4.47s ==============================
```

Backlog `97wom-fic25` is closed with that evidence. Its parent backlog `28jiz-mif11` remains graduated: the orchestrator `66bot-sod24` and specification-alignment child `62gaz-ver17` are not executed. The latter declares specification edits and must not run unattended without the required acknowledgement.

The documentation plan's V-04 requires repository-wide `aw attention --check` to exit 0. Its own evidence and the independent verification record both say that check exited 1 on three lane findings, but V-04 was marked pass and the plan was finalized. A fresh check on `c34035abb` also exited 1 on those lanes. Release-blocking backlog `41yat-gen18` records this separate occurrence and calls for investigation alongside `66ben-dap73`. The cause is unknown. Neither executed plan was altered.

At this snapshot, the workers for `27nik-res48`, `39dam-gud72`, `66ben-dap73`, and correction attempt `85suh-gof99` were still alive after their drivers exited. Preserve their lanes and their submissions. Four other drivers remained active: `42nik-xuq14`, `73gon-zom99`, `99yeq-guw46`, and `44tub-rit17`. `main` was 80 commits ahead of `origin/main`; no push was authorized.

## Interrupted Kiro planning handoff

The worker for backlog `39dam-gud72` exited after committing plan `68jot-noy13` in its lane. Its driver had already exited without completing the handoff. `aw oc integrate 39dam-gud72 --run-id run-20261213T021121Z-2751307` refused with `plan-not-finalized-on-lane`: the command expects a finalized execution lane, not a backlog-planning lane. `aw runs repair` recorded the abandoned step as `interrupted`; it did not merge or validate the plan.

The plan and its metadata were carried forward on a separate recovery branch, leaving the original lane unchanged. On the combined revision, `aw ipd lint` exited 0 with no errors or warnings and one informational size advisory. The plan is `to-review`, links to `39dam-gud72`, has no unresolved item dependencies, and inherits the next-release gate. The backlog was transitioned to `graduated`, not `done`. The plan declares a specification amendment and has not been reviewed or approved. Unattended review requires explicit specification-edit acknowledgement.

The recovery tree's `aw check meta` reported `0 metadata drift findings across 4039 record(s)`, and `aw sanitize --agent` returned `clean` with zero findings. `aw check --agent` exited 1 on scope-drift findings for `99yeq-guw46` and `85suh-gof99`; both have live workers. No attempt was made to change their work. The Kiro plan still needs review, and the original live incident's cause remains unproven.

## Next planning unit and retirement check

Backlog `35reg-roq41` describes a false contract-change result in the no-go clearing path after metadata migration. Plan `99dob-kab27` covers the related review-staleness advisory but explicitly excludes this path. `aw graduation 35reg-roq41` found no linked plan. An unattended OpenCode planning run was launched for the backlog item with instructions not to approve plans or bypass gates, and to account for any real dependency on `99dob-kab27`. The result and release-gate handoff remain to be verified.

The separate proposed retirement of `69xaf-fov13` remains uncommitted in `.aw/worktrees/oc-2680-records6`. Specification `96kuv-bif43` records the maintainer's decision not to impose the proposed approval flag, but the proposed retirement leaves three sibling carrier references, the orchestrator child table, and the spec graduation coverage unresolved. `aw check` in that worktree reported those five errors, plus a scope-drift error for the active `85suh-gof99` correction. Do not integrate the retirement until the five record relationships are resolved without claiming declined work was completed.

## Installer planning and command-renaming execution

Planning run `run-20261213T034603Z-1425123` initially reported a missing outcome. It continued through a correction and landed on `main` in `a8eb0f1ba`. Backlog `44tub-rit17` is now `graduated`, not fixed. Plan `71pew-xoq57` is `to-review`, links to that backlog item, carries its next-release gate, and has no item dependency. `aw ipd lint` reports it conforming. Review was launched with no approval or push authority; its outcome remains pending. The plan treats unrecorded files in generated or named retired skill packages as framework-owned. The review must examine that boundary against preservation of user-owned content and the clean-delta install path.

Execution run `run-20261213T034540Z-1422551` independently verified plan `99yeq-guw46` and integrated it in `d3048bf89`. The plan is now `executed`. Its source backlog `50gov-zib19` remains graduated because its other carriers are not complete. The verifier recorded the following results, not a new run by this drain agent:

```text
python3 -m pytest <21 plan test modules> tests/test_agents_section_records.py -m "" -p no:cacheprovider
817 passed in 66.94s, rc=0
aw suite
4872 passed, 1 skipped, 11 warnings in 93.10s, rc=0
python3 -m mypy agent_workflows
Success: no issues found in 243 source files, rc=0
```

The execution also filed two next-release bugs: `82tad-xar27` for two thorough-tier tests that invoke the removed `aw reviews record` command, and `53vav-jun20` for installer messages that still name `/setup-repo`. Neither has a linked plan yet. The verifier says the two test failures also occurred before `99yeq-guw46`. An independent run on the combined revision confirmed:

```text
python3 -m pytest -o addopts="" tests/test_ipd_scope_cli.py
FAILED tests/test_ipd_scope_cli.py::test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed
FAILED tests/test_ipd_scope_cli.py::test_scope_verbs_and_early_m106_gate_end_to_end
2 failed, 3 passed in 1.86s
```

Both failures report `invalid choice: 'reviews'`. The combined thorough suite has not been demonstrated passing. A planning run for `82tad-xar27` was launched with instructions to preserve the tests' behavior and the release gate, and not to edit approved plans or specifications without authorization. Its outcome remains pending.

## Subsequent queue snapshot

At 2026-12-13 04:29 UTC, the planning run for release-blocking installer-message bug `53vav-jun20` was active as `run-20261213T042757Z-2228464`. The review of installer-pruning plan `71pew-xoq57`, the planning run for `82tad-xar27`, and the execution of lifecycle policy plan `73gon-zom99` were also active. None of their results was established at this snapshot.

The preceding slash-command plan `99yeq-guw46` is executed, satisfying the recorded prerequisite for approved documentation and regeneration plan `33neb-cev11`. Its execution was launched with independent verification and instructions to preserve user-owned skill files, the unidentified example-application records, and all validation gates. Its result remains pending.

The workers for `27nik-res48`, `35reg-roq41`, and `66ben-dap73` remained alive after their drivers exited. `aw lanes prune` still proposed removing all three worktrees. The preview also proposed removing `31dov-jij72`, whose first attempt's outcome cannot be collected normally without overwriting the later attempt's outcome. Preserve those lanes. The interrupted `39dam-gud72` planning lane contains no lane submission under `.aw/state/lane-submissions`; its resulting plan and metadata were already carried into main. Its branch itself is not an ancestor of main, so retain it pending a safe cleanup disposition.

The older `oc-2680-drain` worktree contains an uncommitted walkthrough diff based on an earlier revision. The substantive updates in that diff are already present in this walkthrough on main, including the Kiro finding, diagnostic commit, and timing evidence. Do not apply the older file over this later log. The worktree also contains the unvalidated diagnostic commit and duplicate untracked research files; preserve them.

At the snapshot, `aw check meta` reported `0 metadata drift findings across 4042 record(s)`. `aw attention --check --agent` exited 1 with two stranded `85suh-gof99` lanes and an informational superseded `31dov-jij72` lane. `aw research find --position unrun` listed the five prompts above; `aw find prompts --status pending` found no matching operational prompts. No roster was supplied and no push was authorized.

## Documentation validation discrepancy

For executed documentation plan `80dew-xag29`, the executor recorded decision `1-80dew-xag29-D1`: the required repository-wide `aw attention --check` exited 1 on three lanes, but the executor accepted a plan-scoped check instead. The plan's V-04 nevertheless says `pass`. The independent verifier also recorded the repository-wide exit 1 and returned `VERIFIED`. The run event log records `ipd-finalized` and integration. These records explain what happened in this case; they do not establish how often it happens.

The deterministic pre-transition check in `agent_workflows/ipd_lint.py` checks that each validation result is `pass` and that observed evidence is nonempty. It does not determine whether that evidence satisfies the required evidence. This explains why the conflicting text alone did not make that checkpoint fail; the independent verification failure is a separate judgment. Backlog `41yat-gen18` remains open and release-blocking. The planning worker for the related validation gap `66ben-dap73` remains live, so no overlapping repair was started.

At the latest combined main revision, `aw attention --check --agent` returned exit 1:

```json
{"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"findings","exit":1,"verified":true,"complete":true,"findings":3,"findings_by_severity":{"error":2,"warning":0,"info":1},"evidence":["attention"],"diagnostics":[{"location":"aw/lane/31dov-jij72","rule":"attention.lane-superseded"},{"location":"aw/lane/85suh-gof99","rule":"attention.lane-stranded"},{"location":"aw/lane/85suh-gof99_attempt2","rule":"attention.lane-stranded"}],"next":null}
```

`aw check meta` returned `0 metadata drift findings across 4042 record(s)`. The three orphaned planning workers for `27nik-res48`, `35reg-roq41`, and `66ben-dap73` were still running at this snapshot, despite the lane preview calling their worktrees removable. Preserve those worktrees. The proposed retirement of `69xaf-fov13` remains isolated and uncommitted: its attempted transition adds three uncarried-obligation errors, an orchestrator-readiness error, and a specification-graduation error. Do not remove the obligations or record a fictitious replacement to clear those checks.

Correction attempt 2 for `85suh-gof99` has exited and left three unmerged commits. Its submission reports that two required timing bounds were missed. Running `aw ipd lint` on that lane at `pre-transition` returned `IPD-S404` for V-02 and V-03, both not `pass`. Preserve both `85suh-gof99` lanes; do not finalize or integrate the incomplete attempt as executed. Its proposed timing follow-up `39vof-dem47` remains only on that lane.

At this snapshot, `aw check --agent` exited 1 on scope drift for pending plan `85suh-gof99`; `aw check meta` reported `0 metadata drift findings across 4042 record(s)`. `aw attention --check --agent` exited 1 on the superseded `31dov-jij72` lane and the two stranded `85suh-gof99` lanes. The former holds an uncollected submission. The orphaned workers for `27nik-res48`, `35reg-roq41`, and `66ben-dap73` were still live even though `aw lanes list` called their lanes removable. Preserve those lanes until the workers exit. No push was authorized.

## Quick-plan validation investigation

For executed quick-pipeline plan `39zuj-qah75`, the executor's decision D-04 records that the required repository-wide attention check exited 1 on three other lanes. Its V-04 requires exit 0 but was marked pass. The executor recorded two `aw suite` runs rather than the required bare `python3 -m pytest`. The independent verifier reported `VERIFIED`, cited the attention failures as unrelated, and recorded `aw suite` rather than bare pytest. The driver then finalized and integrated the plan. These records establish the sequence for this plan; they do not establish a general failure rate or prove the cause of every validation discrepancy.

The fresh `aw attention --check --agent` result is the exit-1 result recorded above. The planning worker for corrective backlog `66ben-dap73` remains alive after its driver exited. Preserve its lane and do not start overlapping planning. The pending corrective backlog `41yat-gen18` addresses the separate documentation plan and must be coordinated with it. Neither executed plan was changed.

At `7a1c139a0`, the attention view reports `valid: false` with three lane findings. Its untrusted counts are 25 approved and 19 review-ready plans, 7 open and 11 graduated backlog items, 5 blocked backlog items, 4 approved specifications, 3 implementing specifications, 3 reviewed specifications, and 1 deferred specification. `aw check --agent` exited 1 with one scope-drift error and 52 informational findings. `aw check meta` reported `0 metadata drift findings across 4042 record(s)`. `aw sanitize --agent` returned `clean`, exit 0, with zero findings. One raw inbox file awaits separate human-confirmed adoption.

Five drivers were active: execution of `73gon-zom99` and `33neb-cev11`, review of `71pew-xoq57`, and planning of `82tad-xar27` and `53vav-jun20`. The orphaned workers for `27nik-res48`, `35reg-roq41`, and `66ben-dap73` also remained alive. Their work must not be duplicated or pruned. The `39dam-gud72` lane is clean, and its two plan commits have identical file contents on main, but the original branch is not an ancestor of main. Preserve the branch and lane until the interrupted run's retention is dispositioned.

No push was authorized. At `7a1c139a0`, main was 102 commits ahead of `origin/main`. Final combined-code validation, unresolved plan gates, and the failed attention and scope checks prevent marking this walkthrough complete.

## Scope-test planning handoff

Planning run `run-20261213T042652Z-2224177` landed on `main` in integration commit `00877edf5`. Backlog `82tad-xar27` is graduated, not fixed. Plan `83xaf-kiw37` is `to-review`, identifies the backlog as its source, inherits the next-release gate, and has no item dependencies. `aw ipd lint` exited 0 with two non-blocking prose advisories. The plan preserves the two tests and proposes a separate stale-command search instead of changing approved plan `62gaz-ver17`.

The planning run initially reported a missing outcome and performed a correction before it integrated. Its final status is completed. A review of `83xaf-kiw37` was launched as `run-20261213T043617Z-2278617`, without authority to approve a plan or change a specification. The review must check whether the proposed search covers the backlog's requested sweep and whether the evidence it demands is achievable. Its result was not available at this snapshot.

At `00877edf5`, `aw check --agent` exited 1 on scope drift for `85suh-gof99`, and `aw attention --check --agent` exited 1 on the two stranded `85suh-gof99` lanes and the superseded `31dov-jij72` lane. `aw check meta` reported `0 metadata drift findings across 4043 record(s)`. The three orphaned workers for `27nik-res48`, `35reg-roq41`, and `66ben-dap73` were still alive. The prune preview proposed removing two of those workers' lanes and the lane with an uncollected submission; none was removed.

The existing `artifact-ids` and `kirorunner` plans remain executed, but their approved specifications `76yeh-wib20` and `72zaw-gop28` have not been fully revalidated in this pass. The research specification `10naf-vim64` still conflicts with the later metadata specification over the generated research index. Do not claim any of the three specifications complete on the strength of status or linked-plan counts alone.

At this snapshot, `main` was 108 commits ahead of `origin/main`. No push was authorized. Final combined validation and the listed lane and contract issues remain unresolved; this walkthrough remains in progress.

## Recovered migration planning handoff

The planning driver for backlog `35reg-roq41` had exited, and its worker had also exited. Its clean lane held two unmerged commits that authored plan `70gun-juh43`. The plan addresses the unnecessary targeted re-review after metadata migration. It is `to-review`, inherits the next-release gate, and depends on execution of `99dob-kab27`. It declares an edit to spec `34var-nim29`; neither review nor execution is authorized without the required spec-edit acknowledgement.

`aw oc integrate 35reg-roq41 --run-id run-20261213T042041Z-2126161` refused with `plan-not-finalized-on-lane`: this was a planning lane, not an executed plan lane. Its two record-only commits were recovered in a separate worktree. `aw ipd lint` exited 0 with two non-blocking prose advisories. `aw check meta` reported `0 metadata drift findings across 4044 record(s)`. The backlog was transitioned to `graduated`, not `done`; the fix has not been implemented. The original lane is preserved pending safe collection of its submission.

The earlier `aw doctor` finished with exit 1 and reported 179 findings. It inspected an older snapshot at `f15acd932`, so its attention and branch counts are not current. It reported scope drift for `85suh-gof99`, research-record schema findings, and other artifact and reference findings; each needs independent triage rather than automatic repair. A fresh `aw attention --check --agent` exited 1 on the superseded `31dov-jij72` lane and stranded lanes `35reg-roq41`, `85suh-gof99`, and `85suh-gof99_attempt2`. The `27nik-res48` and `66ben-dap73` orphan workers were still running, so their lanes were not touched.

## Slash-command execution stopped at validation

Run `run-20261213T042904Z-2235592` ended `awaiting-human` for approved plan `33neb-cev11`. Its lane holds commit `09c394aae`, which is not on `main`. The executor recorded V-05 as failed because both `aw check all --agent` and `aw attention --check` exited 1, although the plan requires exit 0. The executor reported 558 targeted tests passed and a bare test run of 4872 passed and 1 skipped. Those are lane observations, not independent validation of the combined revision.

The planning lane for `35reg-roq41` has since been recovered; it no longer appears as stranded. On `main` at `c2155c244`, `aw check all --agent --verbose` still exited 1 on `check.scope-drift` for `85suh-gof99`. The two paths named by the check are the backlog record `39vof-dem47` and its metadata file from the preserved second attempt. `aw attention --check --agent` exited 1 on both preserved `85suh-gof99` attempts, plus informational findings for `31dov-jij72` and the now-awaiting-human `33neb-cev11` lane. The prior attempt missed required timing bounds; its work must not be integrated or discarded merely to make these checks pass.

The run asks whether to wait for the checks or accept the nonzero exits. This drain has no authority to waive the required evidence and will not do so. Preserve the lane and rerun the required checks after the underlying findings are resolved. The pending question remains unanswered. At this snapshot four other runs and the two orphan workers were live; no research roster or push authorization was supplied.

## Kiro validation and queue refresh

At main revision `0f6d4388f`, a fresh isolated worktree ran the Kiro capability, runner, integration, and third-host test files:

```text
python3 -m pytest tests/test_kiro_capability_probes.py tests/test_kiro_runipd.py tests/test_kiro_integration.py tests/test_hostdedup_third_host.py
bringing up nodes...
bringing up nodes...

........................................................................ [ 94%]
....                                                                     [100%]
============================== SLOW TESTS REPORT ===============================
0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
76 passed in 11.30s
```

This is partial validation, not proof that specification `72zaw-gop28` is complete. Executed plan `36gad-muc32` marks V-05 as passing even though its recorded thorough-suite run had six failures and was not rerun in full after four fixes. Its evidence also records `aw suite`, not the required bare `python3 -m pytest`. The offline review-session mismatch recorded in finding `73pac-tuf15` is still carried by backlog `39dam-gud72` and plan `68jot-noy13`; the live incident's cause remains unknown. Preserve the executed plan and do not close the specification on the basis of linked-plan status or this partial test run.

The current attention view was invalid, so its queue counts are not authoritative. `aw check --agent --verbose` exited 1 with the same `85suh-gof99` scope-drift error. `aw attention --check --agent --verbose` exited 1 on the two stranded `85suh-gof99` lanes, with informational findings for `31dov-jij72` and `33neb-cev11`. `aw check meta` reported `0 metadata drift findings across 4044 record(s)` and `aw sanitize --agent` returned clean with zero findings.

The `73gon-zom99` execution, `71pew-xoq57` review, and `53vav-jun20` planning run remain active. The drivers for `27nik-res48` and `66ben-dap73` have exited, but their orphaned workers remain live; their lanes remain occupied. The preview of `aw lanes prune` proposes removing `31dov-jij72`, `35reg-roq41`, and `39dam-gud72`, but their submissions or branch dispositions have not been safely resolved. None was removed.

The isolated retirement of `69xaf-fov13` remains uncommitted. Its check reports three sibling carrier errors, an orchestrator-readiness error, and a specification-graduation error in addition to the existing scope-drift error. Do not weaken the approved orchestrator, invent a carrier, or discard the preserved retirement to make the check pass. At this snapshot main is 117 commits ahead of `origin/main`; no push is authorized. This drain remains in progress.

## Queue and safety snapshot at 04:58 UTC

At `350646a11`, `aw runs --active --short` still reports execution of `73gon-zom99`, review of `71pew-xoq57`, and planning for `53vav-jun20`. The workers for `27nik-res48` and `66ben-dap73` still run after their drivers exited. Their worktrees remain occupied. Backlog `89xag-dey90` shares the first worker's Set, and backlog `41yat-gen18` concerns the second worker's validation investigation. Do not start overlapping planning until those workers finish and their output is inspected.

`aw ipd board` reports 46 pending plans: 25 approved, one reviewed, and 20 to review. `aw find backlog` reports five open and 13 graduated items. There are four approved, three implementing, and three reviewed specifications. These counts do not identify runnable work: `aw attention --order-by depth --format json` exited 1 and reports `valid: false`.

The current checks returned:

```text
aw check all --agent: exit 1; 1 error, 52 informational findings
  check.scope-drift: plan 85suh-gof99
aw attention --check --agent: exit 1; 2 errors, 2 informational findings
  stranded: 85suh-gof99 and 85suh-gof99_attempt2
  informational: 31dov-jij72 and 33neb-cev11
aw check meta: 0 metadata drift findings across 4044 record(s)
aw sanitize --agent: outcome clean, exit 0, 0 findings
```

The previous core test run on diagnostic commit `3b07b0722` exceeded the 30-second budget. No new combined-revision core run is claimed. Both `85suh-gof99` attempts remain unmerged because the second missed two required timing bounds. The slash-command plan `33neb-cev11` remains awaiting an answer with its failed checks recorded. Rerun those checks after the underlying findings are resolved; do not waive them.

The lane-prune preview still proposes removing `31dov-jij72`, `35reg-roq41`, and `39dam-gud72`. No lane was removed: the first has an uncollected submission, the second needs safe submission collection, and the third branch is not an ancestor of `main` even though its plan was recovered. Preserve the unowned worktrees and parked branches as well.

`aw find prompts --status pending` returned no matches. `aw research find --position unrun` still lists the five prompts and commands recorded above; no research roster or authorization was supplied. No raw inbox drop was present at this snapshot. Main was 118 commits ahead of `origin/main` at `350646a11`; no push was authorized. Final checks have not passed, so this walkthrough remains in progress.

## Planning handoffs at 05:15 UTC

The planning run for installer hints completed. It integrated plan `16nes-rov31` and graduated backlog `53vav-jun20`. The plan is `to-review`, carries the release gate, and has not been executed. Its lint check exited 0 with one size advisory. A review run was started without automatic approval.

The orphaned worker for backlog `66ben-dap73` exited and left a clean lane with plan `41cas-tex81`. `aw oc integrate 66ben-dap73 --run-id run-20261213T034259Z-1363729` refused with `plan-not-finalized-on-lane` because the lane was a planning lane. The plan and metadata were recovered in a separate worktree. The handoff preserved the original plan's scope, added durable carriers for deferred work, and distinguished the observed prompt limitation from the unknown cause of the incorrect validation result. The plan remains `to-review`; backlog `66ben-dap73` is `graduated`, not done. A review run was started without automatic approval and instructed to coordinate with backlog `41yat-gen18`.

The original executed plan records a failed Ctrl-C prompt-injection test, followed by passing isolation and suite reruns. Backlog `93xif-jut10` now tracks that intermittent failure with the next-release gate. The failure's cause is unknown. The original planning lane remains preserved because its branch history was not merged directly.

At `a050ea46b`, `aw check all --agent` exited 1 on the existing scope drift for `85suh-gof99`. `aw attention --check --agent` exited 1 on its two stranded attempts; the superseded `31dov-jij72` and `66ben-dap73` lanes and the awaiting-human `33neb-cev11` lane were informational. `aw check meta` reported `0 metadata drift findings across 4047 record(s)`, and `aw sanitize --agent` reported `"outcome":"clean"` with zero findings. No code or tests were changed in this handoff, and no new suite result is claimed. The worker for `27nik-res48` and the execution and review runs for `73gon-zom99` and `71pew-xoq57` remain active. The prune preview still includes lanes with uncollected submissions or unmerged branch history; none was removed. Main was 125 commits ahead of `origin/main` before this log update; no push was authorized.

## Artifact identifier validation gap

Executed plan `79soz-mad25` requires a clean `aw check` in V-04. Its recorded evidence instead lists baseline errors and scope drift, while marking V-04 as passed. The cause of that discrepancy is unknown. Backlog `98reg-neb32` tracks recording a current check and investigating the discrepancy without changing the executed plan. It coordinates with plan `41cas-tex81` and backlog `41yat-gen18`; it does not claim that their causes are the same. Specification `76yeh-wib20` remains approved, and its completion has not been established by this investigation.

## Queue and recovery snapshot at 05:23 UTC

At main revision `a0e475bf2`, four drivers remained live: review of `71pew-xoq57`, `41cas-tex81`, and `16nes-rov31`, and planning for `93xif-jut10`. The drivers for `27nik-res48` and `73gon-zom99` had exited, but their orphaned workers were still running and their worktrees contained uncommitted changes. Preserve both lanes. A prepare-only queue for backlog `98reg-neb32` was created as `run-20261213T052305Z-2483007`; it did not launch a worker. Its planning must coordinate with the active `41cas-tex81` review and `41yat-gen18` rather than assume the validation discrepancies have the same cause.

The attention view remained invalid. `aw check all --agent` exited 1 with one scope-drift error and 52 informational findings. The scope error names two files from the preserved second attempt of `85suh-gof99`: backlog `39vof-dem47` and its metadata. `aw attention --check --agent` exited 1 with two errors for the stranded `85suh-gof99` attempts and three informational lane findings. The second attempt did not meet its required timing bounds; neither attempt may be integrated as completed work on this evidence.

`aw check meta --agent` reported exit 0 and zero findings across 4,048 records. `aw sanitize --agent` reported exit 0 and zero findings across 12,210 checked locations. No test suite was run for this snapshot. The earlier combined core test run exceeded its wall-time budget, and the required checks for `33neb-cev11` remain failed. Do not waive them.

The lane-prune preview proposed `31dov-jij72`, `35reg-roq41`, and `39dam-gud72`. The first still contains an uncollected first-attempt submission whose normal collection would overwrite the second attempt's outcome. The other two have recovered work on main but their original branches are not ancestors of main and their submission retention remains unresolved. No lane was removed. The `66ben-dap73` planning lane also remains preserved after its plan was recovered; its review is active.

The board listed 48 pending plans: 25 approved, one reviewed, and 22 to review. The open backlog has five items: `27nik-res48`, `89xag-dey90`, `41yat-gen18`, `93xif-jut10`, and `98reg-neb32`. These counts are not a runnable-queue claim. No operational prompt was pending. The five research prompts listed earlier still require a roster or explicit authorization. Main was 127 commits ahead of `origin/main`; no push was authorized. This drain remains in progress because actionable work, peer runs, preserved lanes, and failed checks remain.

## Recovered split-coverage planning

The worker for backlog `27nik-res48` finished after its driver had exited. Its committed work contained four plans for Set `splitcov`, but the backlog remained open. The normal `aw oc integrate 27nik-res48 --run-id run-20261213T021119Z-2751183` refused with `plan-not-finalized-on-lane` because this was a planning lane, not an executed plan. The original lane was preserved. Its five commits were rebased onto main in a separate recovery worktree, preserving their authorship, and backlog `27nik-res48` was transitioned to `graduated` with `splitcov` as its handoff. Commit `47753bdc4` completed the transition. The plans remain `to-review`, not approved or executed. One child declares an edit to spec `34var-nim29`; the normal specification-edit acknowledgement remains required.

All four plans passed `aw ipd lint --phase author` with no errors or warnings. `aw ipd coverage 37juk-joh93 --no-commit --agent` returned `ready: true` using its recorded coverage result. `aw check meta --agent` exited 0 with zero findings across 4,052 records. `aw sanitize --agent` exited 0 with zero findings. `aw check all --agent` still exited 1 on the existing `85suh-gof99` scope drift; the recovery worktree also reported one informational missing-layout finding. No test suite was run for this records-only recovery.

Reviews of `71pew-xoq57`, `16nes-rov31`, and `41cas-tex81` were integrated to main. Each remains `reviewed`, not approved or executed. Planning for `98reg-neb32` started as run `run-20261213T055305Z-2663640`; it must coordinate with the reviewed `41cas-tex81` and open `41yat-gen18` without assuming a common cause. Planning for `93xif-jut10` remained active. A review of the first recovered split-coverage child, `60tay-niz17`, was launched independently; its outcome was not available at this snapshot. The `73gon-zom99` worker remained live after its driver exited, so its uncommitted lane remains untouched.

At main revision `47753bdc4`, `aw attention --check --agent` exited 1 with two stranded `85suh-gof99` errors and three informational lane findings. The recovered `27nik-res48` lane was no longer reported as stranded, but its original worktree and submission state were not pruned. Main was 140 commits ahead of `origin/main`; no push was authorized. This drain remains in progress.

## Ctrl-C investigation and remaining planning

The planning run for backlog `93xif-jut10` finished and moved the item to `graduated`. Its plan, `62qez-yen27`, remains `to-review` and inherits the release gate. The author did not reproduce the original intermittent Ctrl-C test failure; its cause remains unknown. Author-phase plan lint exited 0 with three informational findings. The plan proposes widening test timeouts if the failure cannot be reproduced. Its review must assess whether that is sufficient evidence for a fix, whether the plan accepts a failed core-budget gate, and whether its load tests are safe alongside other work. Review `run-20261213T062323Z-2927768` is in progress; do not execute the plan without approval.

Planning run `run-20261213T062338Z-2929246` is addressing backlog `89xag-dey90`, which covers rejected-review recovery beyond the separate automatic split work. The affected example application remains unavailable and must not be inferred or modified. Planning runs `run-20261213T055305Z-2663640` and `run-20261213T055659Z-2681263`, for `98reg-neb32` and `41yat-gen18`, and review run `run-20261213T055602Z-2677670`, for `60tay-niz17`, are still active. The worker for `73gon-zom99` is also alive despite its driver no longer appearing active; preserve its uncommitted work.

At main revision `632c6d36b`, `aw check meta --agent` exited 0 with zero findings across 4,053 records. `aw check all --agent` exited 1 on the existing `85suh-gof99` scope drift. The attention view remained invalid because both `85suh-gof99` attempts are stranded; neither attempt met its required timing bounds. `aw lanes prune` proposed four lanes, but the preview is not a proof that their submissions can safely be removed; all remain preserved pending reconciliation. No code or tests were changed in this update. Main was 145 commits ahead of `origin/main`, before this log commit. No push was authorized.

## Lifecycle-policy recovery and preserved submissions

The interrupted execution of approved plan `73gon-zom99` left two implementation commits, `d4a6702c5` and `a7236645c`, on its original lane. Its plan recorded V-05 as passed even though the required bare test command and attention check exited 1. The approved plan also requires effective policy overrides in `event_overrides`, while the lane records them only in actor and message prose. Structural plan lint does not establish that the implementation or validation is complete. The first resume command was terminated by its one-second shell timeout; a second resume of `run-20261213T031914Z-638259` started with a longer timeout. It was instructed to preserve the existing commits, correct the unfinalized evidence, satisfy the structured-override requirement, and retain all validation gates. At the 06:34 UTC snapshot, the resumed run was active; no completion or integration is claimed.

The original planning lane for backlog `35reg-roq41` is clean. Its plan `70gun-juh43` and metadata match the copies on main, although the original branch commits are not ancestors of main. The original lane for `66ben-dap73` is also clean, but the recovered plan `41cas-tex81` has since been reviewed on main and differs from the original. Neither planning lane has a lane-submissions directory. Preserve both branches until their run records and retention requirements are reconciled; do not overwrite the later review. The original `31dov-jij72` attempt still has an uncollected submission whose normal collection would overwrite the verified second attempt's outcome.

At main revision `beff1f7f5`, `aw check all --agent` exited 1 with one scope-drift error for `85suh-gof99` and 52 informational findings. `aw attention --check --agent` exited 1 with two stranded-lane errors for the two `85suh-gof99` attempts and three informational lane findings. The attention view was invalid. `aw check meta --agent` exited 0 with zero findings across 4,053 records, and `aw sanitize --agent` exited 0 with zero findings across 12,223 checked locations. No test suite was run for this records-only update. Main was 146 commits ahead of `origin/main` at the snapshot; no push was authorized. The drain remains in progress.

## Queue and checks at 06:37 UTC

At main revision `5359f8dc6`, six runs were active: execution of `73gon-zom99`, planning for `98reg-neb32`, `41yat-gen18`, and `89xag-dey90`, and reviews of `60tay-niz17` and `62qez-yen27`. None has a verified completion in this snapshot. Do not duplicate their work or touch their lanes. The active execution also has an unresolved scope-drift finding; its final scope reconciliation is not yet known.

The `aw attention --check --agent` command exited 1. It reported two errors for the stranded `85suh-gof99` attempts and three informational findings for the superseded `31dov-jij72` and `66ben-dap73` lanes and the awaiting-human `33neb-cev11` lane. Its queue view is invalid. The two `85suh-gof99` attempts remain unmerged: the first failed independent verification and the second did not meet both required timing bounds. Do not integrate either as completed work.

The `aw check all --agent` command exited 1 with scope-drift errors for `73gon-zom99` and `85suh-gof99`, plus 51 informational findings. `aw check meta --agent` exited 0 with zero findings across 4,053 records. `aw sanitize --agent` exited 0 with zero findings across 12,223 checked locations. No test suite was run for this snapshot; the last recorded bare core run exceeded its time budget. No validation gate was waived.

Prepare-only reviews for `80wip-kot49` and `71nib-dif59` refused because their execution prerequisites are not satisfied. The first depends on `60tay-niz17`, which is under review; the second depends on federation plans `46gay-suz87` and `92zed-meq66`, which remain to-review. `37juk-joh93` shares the `splitcov` Set with the live review, so its prepare-only queue did not proceed to a review. The attended live-host trials in approved plan `41jud-vog96` still require a human to participate. Timing-sensitive approved plans remain deferred while concurrent runs can affect their required measurements.

The interrupted planning runs for `35reg-roq41` and `66ben-dap73` now report `interrupted`; both backlogs are graduated on main, but their original branches and run records remain preserved. The original `31dov-jij72` attempt still has an uncollected submission. Normal collection would overwrite its later verified outcome, so do not collect or prune it without a safe reconciliation. The `aw lanes prune` preview alone does not establish that the other proposed lanes and their submissions are safe to remove.

There are no pending operational prompts and no raw inbox drops. Five unrun research prompts still require a roster or explicit research authorization; their commands are listed above. Main was 147 commits ahead of `origin/main` before this records update. No push was authorized. The drain remains in progress because the active runs, failed checks, preserved lanes, and approval and specification-edit gates remain unresolved.

## Split-coverage review completed

Review run `run-20261213T055602Z-2677670` finished and integrated plan `60tay-niz17` and its review record to main in `d28e25b4f`. The verdict was `APPROVE WITH REVISIONS APPLIED`; the plan is `reviewed` and awaits human approval. It is not approved or executed. The review records 11 fixed findings, including missing metadata-log questions in the original obligation inventory and handling of deferred rows without a named carrier. It also directs sibling `40bas-ted77` to account for those rows in the specification amendment.

On the combined revision, `aw ipd lint --phase review-finalize --agent` exited 0 with zero errors, zero warnings, and two informational `IPD-C802` findings. `aw check meta --agent` exited 0 with zero findings across 4,053 records. Sibling `80wip-kot49` requires `60tay-niz17` to be executed, so it is not ready for review yet. The review sweep worktree no longer appears in `git worktree list`. Five other runs remain active; do not duplicate them. At `d28e25b4f`, main was 150 commits ahead of `origin/main`; no push was authorized.

## Lifecycle-policy recovery blocked at verification

Run `run-20261213T031914Z-638259` finished with `fail-verify`; it did not integrate plan `73gon-zom99`. Attempt two preserved the original commits and added `c75d1c512`, which records effective policy overrides in `event_overrides` and corrects the unfinalized plan's V-05 evidence. The independent verifier found the implementation and targeted checks satisfactory, but returned `BLOCKED` because V-05 still requires two commands to exit 0. Its recorded results were:

```text
python3 -m pytest tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py tests/test_event_overrides.py tests/test_artifact_meta_registry.py tests/test_meta_log_append_gate.py: 461 passed in 10.00s; exit 0
python3 -m pytest: 4914 passed, 1 skipped, 0 failed; core tier budget 82.28s > 30.00s; exit 1
aw attention --check: 5 lane findings; exit 1
```

These are the verifier's lane results, not fresh tests on combined main. The verifier also identified an out-of-scope `agent_workflows/artifact_meta.py` edit that needs scope reconciliation at finalization. Preserve both `73gon-zom99` lanes and retry only after the required checks can pass; do not waive V-05 or integrate the unverified work. The lane-only backlog `69beq-wuc39` remains unmerged.

At main revision `ee18a14dc`, `aw check all --agent` exited 1 with scope-drift errors for `73gon-zom99` and `85suh-gof99`, plus 51 informational findings. `aw attention --check --agent` exited 1 with four stranded-lane errors, one for each of their two attempts, and three informational lane findings. The attention view is invalid. `aw check meta --agent` exited 0 with zero findings across 4,053 records; `aw sanitize --agent` exited 0 with zero findings across 12,224 checked locations. No tests were run for this records-only update.

Planning for `98reg-neb32`, `41yat-gen18`, and `89xag-dey90`, and review of `62qez-yen27`, remain active. The lane-prune preview includes branches with unreconciled history or submissions, so no lane was removed. No operational prompts are pending. Main was 151 commits ahead of `origin/main` at this snapshot; no push was authorized. The drain remains in progress.

## Documentation evidence planning completed

Planning run `run-20261213T055659Z-2681263` integrated plan `37goj-key25` and graduated backlog `41yat-gen18` in merge `17cfa41e4`. The plan retains the next-release gate and is `to-review`, not approved or executed. It requires execution of reviewed plan `41cas-tex81` before its own execution; that prerequisite still awaits human approval. The plan records the original documentation validation discrepancy separately from the related identifier-plan investigation, without changing executed evidence.

Author-phase `aw ipd lint` exited 0 with zero errors, zero warnings, and two informational findings. `aw check meta --agent` exited 0 with zero findings across 4,054 records. `aw check all --agent` still exited 1 on scope drift for `73gon-zom99` and `85suh-gof99`. A prepare-only review for `37goj-key25` did not dispatch a worker; the plan's recorded `executed:41cas-tex81` prerequisite remains unsatisfied. Planning for `98reg-neb32` and `89xag-dey90` and review of `62qez-yen27` remain active. No tests were run for this records-only update.

## Identifier evidence planning completed

Planning run `run-20261213T055305Z-2663640` integrated plan `70xoh-mug42` and graduated backlog `98reg-neb32` in merge `a02f737f6`. The plan retains the next-release gate and is `to-review`, not approved or executed. It measures the repository check separately for executed plan `79soz-mad25` and preserves that plan's evidence. It coordinates with the documentation validation plans without assuming a common cause for the discrepancies.

Author-phase `aw ipd lint` exited 0 with zero errors, zero warnings, and two informational findings. `aw check meta --agent` exited 0 with zero findings across 4,055 records. A review of `70xoh-mug42` was launched without automatic approval; its outcome is not yet known. Planning for `89xag-dey90` and review of `62qez-yen27` remain active. No tests were run for this records-only update. No push was authorized.

## Split-coverage coordination review

The first `splitcov` child, `60tay-niz17`, is reviewed but not approved. Its second child requires it to execute, and the third requires the second to execute. The third child also declares a specification edit that requires acknowledgement. The Set's coordination plan, `37juk-joh93`, has no item dependency and remains `to-review`. A review was launched without authority to approve plans, change the unidentified example-application records, or waive validation gates. The review must compare the coordination plan with the revised first child and the other children; its outcome is not yet known.

At `d18d6f3dc`, `aw check all --agent` exited 1 with two scope-drift errors for `73gon-zom99` and `85suh-gof99`. `aw attention --check --agent` exited 1 with four stranded-lane errors for their preserved attempts; its queue view is invalid. The review of `70xoh-mug42` and the existing review and planning runs for `62qez-yen27` and `89xag-dey90` remain active. The only open backlog item is `89xag-dey90`, which is already being planned. No pending operational prompts were found; the five unrun research prompts still require a roster or explicit authorization. No test suite was run for this records-only update. Main was 162 commits ahead of `origin/main` before this update; no push was authorized. The drain remains in progress.

## Split-coverage review and record repair

Review run `run-20261213T072433Z-3381011` integrated the `37juk-joh93` coordination plan and its review record in `f89f03e0e`. The plan is `reviewed`, not approved or executed. The review updated the coordination text after the first child's review and identified cross-plan work for the other children. Those children still require their own reviews after their recorded execution prerequisites are met.

On main, `aw check meta --agent` exited 1 with two `meta.review-rounds-drift` errors. The review event names the review file as `review_ref`, but the review file omitted the matching `ref` in its front matter. `aw meta repair 37juk-joh93 --agent --verbose` previewed no repair. This update adds the matching `ref` to the review record without changing the review event, verdict, or findings. In the isolated worktree, `aw check meta --agent` exited 0 with zero findings across 4,055 records; `aw index rebuild --agent` exited 0 with 4,055 valid records and zero invalid records; review-finalize plan lint exited 0 with two informational findings; and `aw sanitize --agent` exited 0 with zero findings. No test suite was run for this records-only repair.

The reviews of `62qez-yen27` and `70xoh-mug42` and planning for `89xag-dey90` remain active. The existing scope-drift and stranded-lane failures remain unresolved; their checks were not waived. At `f89f03e0e`, main was 165 commits ahead of `origin/main`; no push was authorized. The drain remains in progress.

## Ctrl-C review awaiting a decision

Review run `run-20261213T062323Z-2927768` ended `awaiting-human`. Its review commit `6133b9ba7` is on a parked branch, not main. Main still records plan `62qez-yen27` as `to-review`. The review asks what to do if the intermittent test failure cannot be reproduced: close the release-blocking bug after widening the waits, keep the existing gate open without a code change, or widen the waits and carry the gate on a new bug. The original failure's cause is unknown, and a longer wait is not proof of a fix. No answer or approval was recorded.

The latest logged coverage result for reviewed orchestrator `37juk-joh93` is `pass` at fingerprint `42c5ec5668f4`. Review-finalize lint and the metadata check passed on the integrated revision, as recorded above. The plan remains unapproved.

Another attempt to recover `73gon-zom99` through `aw oc integrate 73gon-zom99 --run-id run-20261213T031914Z-638259` refused with `plan-not-finalized-on-lane`. Its independent verifier recorded a failed bare core-suite budget and a failed attention check. Preserve both attempts and do not finalize them until the required checks pass and scope is reconciled. At `24373ec65`, `aw check all --agent --verbose` still exited 1 with two scope-drift errors for `73gon-zom99` and `85suh-gof99`. `aw attention --order-by depth --agent` exited 1 on four stranded attempts, so its view remains invalid. The second `85suh-gof99` attempt also missed two required timing bounds.

The review of `70xoh-mug42` and planning for `89xag-dey90` remain active. The prune preview includes `31dov-jij72`, whose uncollected submission would overwrite a later outcome if collected normally; no lanes were pruned. At `24373ec65`, main was 166 commits ahead of `origin/main`. No test suite was run for this records-only update, and no push was authorized. The drain remains in progress.

## Ctrl-C decision and interrupted planning

The user selected the mitigation that keeps the release blocked. The drain recorded that answer in the run and in plan `62qez-yen27`. If investigation cannot reproduce the original failure, the plan now requires the 60-second waits as a mitigation and a new open release-blocking bug before finalization. The original bug may close only after validation. The cause remains unknown. The parked review and the decision were integrated in `333884148` and `38deb865a`; the plan remains `reviewed` and unapproved. Its review still has a `no-go` verdict, and the changed plan requires a new review. A prepare-only re-review with `--yes` dispatched no worker.

Review run `run-20261213T072307Z-3375031` integrated plan `70xoh-mug42` as `reviewed`; it depends on execution of `41cas-tex81` and remains unapproved. Its review event named a review file, but the file lacked the matching `ref`. `aw meta repair 70xoh-mug42 --agent --verbose` proposed no repair. Commit `a80b25dd8` adds that reference without altering the verdict or findings. On main, `aw check meta --agent` then exited 0 with zero findings across 4,056 records. On the isolated worktree, `aw index rebuild --agent` exited 0 with 4,055 valid records, and `aw sanitize --agent` exited 0 with zero findings. The reason for the difference in record counts was not checked. No test suite was run for this records-only repair.

Planning run `run-20261213T062338Z-2929246` timed out without completing its handoff. Its clean, preserved lane contains unmerged plan `50zuw-hom86` and follow-up backlog `93cak-vah64`. The plan's author-phase lint exited 0, but this does not establish its correctness. The lane's `aw check all --agent --verbose` exited 1 on the existing `85suh-gof99` scope drift. `aw oc integrate 89xag-dey90 --run-id run-20261213T062338Z-2929246` refused `plan-not-finalized-on-lane`; it expects an execution plan, not a backlog-planning output. `aw runs repair` recorded the run as interrupted without changing the lane. Backlog `89xag-dey90` remains open on main. Do not duplicate, discard, or integrate the lane until its contents and handoff have been independently checked.

At main `a80b25dd8`, `aw check all --agent --verbose` exited 1 on scope-drift errors for `73gon-zom99` and `85suh-gof99`. `aw attention --check --agent --verbose` exited 1 with five stranded-lane errors: two attempts for each of those plans and the interrupted `89xag-dey90` lane. The attention view is invalid. `aw check meta --agent` exited 0 with no findings, and `aw sanitize --agent` exited 0 with no findings across 12,231 locations. No pending operational prompts were found and no runner was active. The five research prompts still require a roster or explicit authorization. Main was 176 commits ahead of `origin/main`; no push was authorized. The drain remains in progress.

## Recovery handoff remains blocked

The interrupted planning run's recovery branch `drain/oc-2680-revrecover` contains the graduated backlog `89xag-dey90`, review-ready plan `50zuw-hom86`, and follow-up backlog `93cak-vah64`. Against main `4507f0dcd`, the branch is clean and has seven commits. Author-phase plan lint, the backlog check, and the leak scan exited 0. `aw graduation 89xag-dey90` on the branch lists one linked `to-review` plan. This validates the handoff structure, not the plan's technical content. Repository-wide checks remain red, so the branch has not been integrated and its original lane remains preserved.

`aw check meta --agent --verbose` on main and the recovery branch exited 1 with two review-round binding errors for `62qez-yen27`. The first review event names the review file; the second has no reference. The file contains both rounds and names the first event's reference. `aw meta repair 62qez-yen27 --agent --verbose` previewed no repair. Metadata specification `45xew-rij49` section 4.1a requires immutable review events and one matching event for each file round. Do not append a duplicate review event or rewrite history to hide the mismatch. A conforming correction mechanism remains unresolved.

`aw check all --agent --verbose` on main still exited 1 for the two preserved execution lanes' scope drift. `aw attention --check --agent` exited 1 with five stranded-lane errors and three informational lane findings, so the attention view is invalid. The two `73gon-zom99` attempts and the two `85suh-gof99` attempts remain unmerged; their required checks were not waived. The `31dov-jij72` lane still contains an uncollected submission, and normal collection would overwrite the later attempt's outcome. No lanes were pruned.

No runner was active. `aw find prompts --status pending` found no pending operational prompts. Five pending research prompts under `research/` still require a roster or explicit authorization. The raw inbox contains only its README. No test suite was run for this records-only update. No plan or spec was approved, and no push was authorized. The drain remains in progress.

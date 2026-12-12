---
id: 78vew-rik42
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/78vew-rik42.jsonl; use `aw show 78vew-rik42`; agents read .aw/AGENT_QUICKSTART.md -->

# Recovery after a rejected plan review

## Scope and access

This investigation examined the current toolkit repository, not the affected application repository. The supplied plans `39yif-yiv88` and `72jej-cuz38` and their linked backlog items `55yet-heh55` and `76xex-tum59` were not available here. `aw show 39yif-yiv88` returned `FAIL no artifact matched selector '39yif-yiv88'`; filename searches under the available workspace found neither plan. Their actual reviews and attention output remain unverified. Do not infer that their requirements, links, or reviews match the local fixtures below.

## Current recovery paths

`agent_workflows/plan_readiness.py::recheck_conditions` checks unresolved blocking questions, unresolved gating review findings, and the newest review verdict. Missing, unrecognized, or negative verdicts hold the check. A successful `aw ipd recheck-readiness --apply` can change `no-go` only to `go-pending-approval`; it does not conduct a review. It refuses terminal plans. An answer that changes the reviewed contract requires targeted review under specification `34var-nim29` Section 9.4. Executed plan `72gor-hay50` covers that answer-driven path. The test run below exercises the existing branches, not the unavailable examples.

`agent_workflows/runner_shared.py::run_review_sequence` invokes the split hook after a steps-mode review returns `no-go`; `review_split.extract_r6_split_recommendation` must also find an R6 split recommendation. `review_split.check_split_eligibility` refuses plans approved before review and plans already created by a split. This is not a general recovery mechanism for every rejected review. A new review is still needed for replacement plans, and the runner does not add them to the current queue. Specification `34var-nim29` Section 10 and executed plan `34daj-tek48` define this path.

```mermaid
flowchart TD
    Review[Steps-mode review] --> Verdict{No-go and R6 split recommendation?}
    Verdict -->|No| Other[Use another recovery path]
    Verdict -->|Yes| Eligible{Eligible for automatic split?}
    Eligible -->|No| Refuse[Refuse the split]
    Eligible -->|Yes| Validate[Validate replacement Set and graph]
    Validate -->|Invalid| Rollback[Roll back split artifacts]
    Validate -->|Valid| Transfer[Transfer links and retire original]
    Transfer --> Queue[Replacements wait for a later queue]
```

`review_split.validate_split_set` checks author lint, Set shape, durable carriers, and the new orchestrator's coverage. `apply_split_graph_and_retire` transfers `from_backlog`, `from_spec`, and `blocks_release`, removes those fields from the original, rewrites non-terminal dependents, and retires the original with rollback on failure. `tests/test_review_split.py::ReviewSplitTransactionTests` exercises those operations and backlog closure. The prerequisite check accepts a matching target even if its edge condition differs, and checks that some child carries it; it does not prove that every child needing the prerequisite has it.

The original plan's obligations are not an input to `validate_split_set`. The coverage check concerns the new orchestrator and its children, not whether they preserve the original scope. A temporary repository was constructed using the existing behavioral test fixture. Its original plan required an export feature that neither replacement mentioned. `validate_split_set` accepted the replacements:

```text
Original requires export feature: True
Replacement mentions export feature: False
Replacement set accepted: True
Validation errors: ()
```

This reproduces a validation gap, not an observed loss in the inaccessible application repository. Affected release-gating work is tracked by backlog `27nik-res48`. The coverage mechanism and failure policy remain design decisions. Research and safe general recovery are tracked separately by `89xag-dey90`.

## Attention and manual replacement

`attention_contract._PLANS_MAP` maps both `to-review` and `reviewed` to `ready`. This is a cross-tree category, not approval or a review result. `attention._item_from_state` stores `readiness` separately. `attention.render_table` includes a Readiness column by default; the non-TTY board omits it. `--details` adds the description, not review reasons. `attention.render_json` schema version 8 includes readiness, question counts, and stale-review reasons, but not the verdict, gating finding details, or recovery actions. The normal `--agent --verbose` result observed below supplied counts rather than per-plan review context. `--format json`, not `--agent`, is the existing per-item machine-readable view.

For a local terminal example, `aw att 93xan-yaj20` displayed a parked, superseded plan. Adding `--details` displayed only its summary. `--format json` showed `readiness: no-go`, one open question, and two resolved questions. `aw ipd recheck-readiness 93xan-yaj20` separately reported an unresolved blocking question and review finding, and refused because the plan is superseded. This does not reproduce a live reviewed no-go row. At the time of inspection the valid local attention JSON contained no plans simultaneously `reviewed` and `no-go`.

For a reproducible reviewed example, the existing split-test fixture created a temporary `reviewed` plan with `no-go` readiness. The two displayed commands, the JSON command, and the verbose agent command all exited 0. The plan had no recorded review findings or questions, so this fixture demonstrates presentation, not a rejection's cause:

```text
$ aw att orig01 --cols type,id,status,readiness,oqs
Type     ID       Status   Readiness OQs
plan     orig01 ◑ reviewed no-go       -
1 artifact shown

$ aw att orig01 --details
## release-blockers for 1.0.0 (rel001) (1)
- [plans] .aw/records/plans/pending/20261208-origset-01-orig01-big-plan.ipd.md (reviewed)
      title: Plan orig01 (big-plan)
1 artifact shown
```

The JSON item contained `native_status: reviewed`, `attention_class: ready`, `readiness: no-go`, `oqs: 0`, `rqs: 0`, and `review_stale: []`, but no verdict or findings. `--agent --verbose` returned an `aw.agent/v1` result whose evidence contained only `{"items":1,"drift":0}` for attention, not the plan details.

`aw graduation` reports linked artifacts and explicitly warns that it cannot decide semantic coverage, duplication, or partial implementation. A manual replacement must inspect the actual scope, review findings, source specification, links, release gates, prerequisites, and dependents. `check_engine.evaluate_blocking_close` requires every from-backlog carrier to be executed or implemented for its handoff route. A superseded original that retains that link can therefore prevent closure. The automated split transfers the fields to avoid this; a hand-authored replacement is not automatically entitled to make the same graph changes. Its safe transaction and abandonment rules require design rather than an assumption that a status move suffices.

The drain workflow currently tells an agent to revise and re-review a no-go plan in `.aw/system/workflows/drain/drain.md` Step 4, but does not give a complete decision procedure for redesign, replacement, or abandonment. A backward status transition requires a message and clears readiness; it neither performs revision nor supplies a positive review. Plan `99rup-tof18` proposes a read-only attention improvement without changing lifecycle classes.

The gating-findings predicate has an important limit: `review_findings.subject_gating_blocks` returns an empty tuple when the gate is disabled, when no typed review exists, and on some lookup failures. An empty result alone cannot establish that a review exists or that all findings are resolved. The attention proposal must distinguish these cases rather than present all of them as cleared.

## Verification and limits

```text
$ python3 -m pytest tests/test_review_split.py tests/test_review_rereview.py tests/test_review_sequence_runner.py
bringing up nodes...
bringing up nodes...

.................................................                        [100%]
============================== SLOW TESTS REPORT ===============================
0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
49 passed in 5.30s
```

Those tests cover the existing fixtures and scripted hosts. They do not prove semantic completeness of replacement plans, validate every source specification, or verify the inaccessible examples. Searches of live backlog and pending plans found the related lifecycle-policy migration plan `54rus-hug83`, which routes split retirement through policy, but did not identify work that checks original-to-replacement coverage. Search and duplicate detection are advisory, not proof of uniqueness.

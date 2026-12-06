---
id: 70bar-nod75
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/70bar-nod75.jsonl; use `aw show 70bar-nod75`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-08 during `aw agy run 17yar-jow69` (run `run-20260908T212520Z-3675719`). The runner
retired Order-0 orchestrator `17yar-jow69` (Set `runprofile`) in 9s with no agent turn, committed
`6d433620 lifecycle(17yar-jow69): finalize 17yar-jow69 -> executed` containing EXACTLY ONE FILE (the plan), and
left `.aw/records/plans/INDEX.json` MODIFIED in the working tree. The run's own shutdown report listed
it under "dirty path(s) left exactly as found", which is the runner behaving correctly: R4 preserves
dirt rather than committing paths it does not own.

THE RUNNER IS NOT AT FAULT, AND NEITHER IS `_finalize_transaction`. Both did what they are written and
TESTED to do. The defect is a HALF-LANDED SET, and the honest framing matters because the obvious
"fix" is the wrong one.

WHAT IS ACTUALLY BROKEN: Set `idxuntrack` has two children, and only the first landed.

  * `84yew-xut70` (Order 01) REMOVED the manifests from every commit path-set. EXECUTED (`59f7f19b`),
    landing as `674f2c68 refactor(records): stop committing the generated index manifests`. Verified
    via `git log -L 2591,2592:agent_workflows/ipd_lifecycle.py`, which shows the exact edit:
    `owned_paths = [plan_rel, dest_rel, index_json_rel, index_md_rel]` -> `[plan_rel, dest_rel]`.
  * `65sib-toz42` (Order 02) was to `git rm --cached` the manifests and add the gitignore entries. STILL
    `pending` with `- Status: approved`, and its E-01/E-04/E-05/E-06 are recorded `blocked`
    (`d003dbf2` records that honestly). It correctly declares `- Item-Dependencies: executed:84yew-xut70`,
    so the ORDER was right; child 01 landing alone is precisely what opened the gap.

THE CONTRADICTION, MEASURED AT HEAD. `ipd_lifecycle.py:2583-2591` justifies the exclusion in its own
comment by asserting the manifests are gitignored: "naming them here would (a) put a gitignored path
in the `git add` set, which exits 1 and stages NOTHING, wedging the whole transaction". That premise is
FALSE in this repo today:

    git ls-files --error-unmatch .aw/records/plans/INDEX.json   -> rc=0  (TRACKED)
    git check-ignore -v .aw/records/plans/INDEX.json            -> rc=1  (NOT ignored)

`.aw/.gitignore` carries no INDEX entry. So a regenerated manifest is an ordinary MODIFICATION TO A
TRACKED FILE that no verb commits, which makes EVERY finalize a guaranteed dirty-tree producer.

REGENERATION IS INSIDE THE TRANSACTION, WHICH IS WHY THIS IS UNAVOIDABLE RATHER THAN INCIDENTAL.
`_refresh_plans_index_fail_loud` runs in the MUTATING phase at `ipd_lifecycle.py:2700`, BEFORE staging
at `:2710-2711` (`git add -- *stage`), and it is a FAIL-LOUD gate: it rebuilds, re-runs `--check`, and
raises if it did not converge. So the transaction is REQUIRED to rewrite the file and FORBIDDEN to
commit it.

NOT ORCHESTRATOR-SPECIFIC. `owned_paths` lives in `_finalize_transaction`, which serves BOTH
`retire_orchestrator` (`:2405`) and the ordinary `finalize` (`:2544`). Confirmed empirically: the ten
child finalizes on 2026-09-08 12:29-12:31 each committed one file, and `e148f82c` plus `69403678` are
the manual "regenerate the plans index" cleanup commits that followed. Every finalize on both hosts is
affected.

WHY `aw index plans --check` DOES NOT CATCH IT, which is the part that makes this silent. The check
byte-compares a rebuild against the file ON DISK, never against git (stated at `:2590`). So it reports
`clean` while HEAD's manifest is stale. Measured on `17yar-jow69`: `--check` said clean, yet HEAD still
listed the plan as `pending`/`approved` while it sat in `executed/`. A FRESH CLONE GETS THE WRONG
INDEX, and nothing in the repo says so.

DO NOT FIX THIS BY ADDING THE MANIFESTS BACK TO `owned_paths`. That is the tempting one-line change and
it is wrong: `tests/test_orchestrator_retirement.py:1789-1797` PINS the current behavior
(`assertNotIn(".aw/records/plans/INDEX.json", changed)`), with a comment naming `84yew-xut70` E-01 and
calling a committed manifest "the regression". `tests/test_selfcommit_adoption.py:274,372` do the same.
Re-adding it would break three tests that deliberately assert the opposite and would revert a
consistent nine-site refactor (`status_set.py:1134`, `plans_archive.py:165`, `research_archive.py:274`,
`plans_refs.py:150`, `artifact_refs.py:126`, and the finalize path).

THE FIX THE DESIGN ALREADY ANTICIPATES: land `65sib-toz42` (untrack the manifests, add the gitignore
entries), which makes the `:2583` comment true and the dirt disappear by construction. It is `approved`
and its dependency is satisfied, so it is runnable now. The alternative coherent fix is to REVERT
`84yew-xut70`, but that trades away the merge-conflict class `65sib-toz42` exists to kill (its own F-1/F-5 cite
the `69sir-fof11` conflicts), so it should not be chosen by default.

SECOND-ORDER RISK WORTH RECORDING: `_assert_rollup_touched_only_owned_paths` (`:2155`) refuses a rollup
when the orchestrator's own plan file is dirty, and the surrounding design assumes generated manifests
are ignorable. A permanently-dirty TRACKED manifest erodes that assumption, so this is not merely
cosmetic untidiness.

## Summary

Every aw ipd finalize leaves the tracked plans manifests dirty: idxuntrack child 84yew-xut70 removed INDEX.json from every commit path-set but child 65sib-toz42 never untracked it, so HEAD's index goes stale while aw index plans --check reads disk and reports clean

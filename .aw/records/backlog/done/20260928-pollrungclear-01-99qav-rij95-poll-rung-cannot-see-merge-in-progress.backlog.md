---
id: 99qav-rij95
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/99qav-rij95.jsonl; use `aw show 99qav-rij95`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-28 at HEAD 6a68f7fa while authoring plan 25yit-guw49 (backlog 60zav-dok70).

runner_shared.poll_for_integration_window is rung 2 of the integration deferral ladder. Its clearing
predicate is dirty_tree_overlap(repo, changed_files) alone. With a FOREIGN merge staged in main on a
path that does NOT overlap the incoming change, that returned [] while merge_in_progress(repo) was
True: the rung reports the base CLEAR while MERGE_HEAD is still set.

CONSEQUENCE. Plan 25yit-guw49 makes a mid-merge checkout refuse as the deferrable merge-retry kind instead
of destroying the foreign merge. That refusal is correct, but a deferred re-attempt will refuse again
at once and consume a budget slot without ever waiting, because the rung believes there is nothing to
wait for. Nothing spins forever (the ladder still ends terminal at merge-needs-human when the budget
is exhausted), so this is wasted budget rather than a hang.

WHY IT IS FILED SEPARATELY from 25yit-guw49 rather than folded into it. Teaching the rung about
merge_in_progress changes its clearing predicate, its POLL_BOUND_* reporting vocabulary and its detail
strings, all of which are pinned by tests outside that plan's declared Scope-Paths. It is also a
distinct concern: 25yit-guw49 is about not destroying unowned state, this is about waiting well.

WORK-KIND chore, NOT bug, under the repository's perceptibility test. Nothing a user sees is wrong and
nobody waits on it: the rung returns FASTER than it ideally would, and the outcome is a preserved lane
plus an accurate refusal either way. The cost is a spent re-attempt slot, which is invisible unless an
operator reads the ladder's poll counts.

SKETCH. Add merge_in_progress to the rung's _try_once predicate so a mid-merge base counts as NOT
clear, and give it its own POLL_BOUND_* detail so 'waiting for dirt to clear' and 'waiting for a merge
to conclude' are distinguishable facts (they need different operator responses: the first clears when
someone commits, the second needs whoever staged the merge to conclude or abort it). Cite plan 25yit-guw49
F-10 for the measurement.

## Summary

The integration deferral poll rung waits only on dirty paths, so it reports a mid-merge checkout as a clear base and a deferred re-attempt refuses again immediately

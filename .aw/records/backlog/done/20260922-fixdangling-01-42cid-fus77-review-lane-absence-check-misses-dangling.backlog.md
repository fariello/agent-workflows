---
id: 42cid-fus77
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/42cid-fus77.jsonl; use `aw show 42cid-fus77`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-23 while executing plan `26yav-rus35`.

THE CLAIM. That plan's review finding F-7 (PR-001, a BLOCKER) states `aw/lane/53xok-kof21` is 'ABSENT from all 125 lane branches', concludes the mandatory 13-file replay 'cannot be reconstructed from it', and re-points V-01 at a smaller 4-path substitute plus a labelled synthetic fallback.

THE HALF THAT IS RIGHT. The BRANCH REF really is gone. Re-measured at execution: 94 `aw/lane/*` refs and neither `aw/lane/53xok-kof21` nor `aw/lane/24xap-tar18` among them; `aw/lane/lc4unl_attempt2` exists but carries ZERO work (`git merge-base main aw/lane/lc4unl_attempt2` equals its own tip `223474b0`, diff 0 paths), so the sanctioned substitute was ALSO unusable.

THE HALF THAT IS WRONG. A deleted branch ref does not delete its commits. `git fsck --lost-found` lists 509 dangling commits here, four of which name `53xok-kof21`, including its finalize tip `0abc01d9` ('lifecycle(53xok-kof21): finalize 53xok-kof21 -> executed') whose history contains `b6b2afc0` ('records(53xok-kof21): backfill Priority and Work-Kind on 57 pending plans by inheritance'). `git merge-tree --write-tree main 0abc01d9` reproduces a REAL 34-path conflict set. So the replay the review called unsatisfiable was satisfiable, at LARGER scale than the 13 paths originally claimed, and the execution used it instead of the substitute.

WHY IT IS WORTH FILING RATHER THAN SHRUGGING AT. The finding's remedy WEAKENED a validation item (a 4-path substitute, with a synthetic fixture as fallback) on a false premise, and the plan's own rule says a synthetic fixture presented as the real replay FAILS V-01. A reviewer reaching for `git branch -a` and stopping there will keep making this trade. The generalizable fix is a convention or a helper: before declaring lane evidence unrecoverable, search dangling objects by subject, because `git branch -a` answers a question about REFS and the evidence lives in OBJECTS.

HONEST LIMITS. Dangling objects are LOCAL and expire: `git gc` prunes them (default 90 days for unreachable), they are not cloned, and another checkout of this repository may not have them. So a dangling commit is a legitimate replay source when it resolves and is NOT a durable archive, and any convention written here must say so rather than implying lane evidence is permanent.

Raised by an executor during a non-interactive `aw oc run` turn.

## Summary

Plan 26yav-rus35 F-7 declared a replay source unsatisfiable without checking dangling objects, so a review can retire recoverable evidence

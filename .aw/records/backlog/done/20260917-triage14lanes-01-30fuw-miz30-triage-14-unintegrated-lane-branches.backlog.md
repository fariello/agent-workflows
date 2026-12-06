---
id: 30fuw-miz30
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/30fuw-miz30.jsonl; use `aw show 30fuw-miz30`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-17 from the shared git object store (readable from any worktree), at main 1171f7b2:

    $ git for-each-ref --format='%(refname:short)' 'refs/heads/aw/lane/*' | wc -l   -> 38
    $ git for-each-ref --merged main --format='%(refname:short)' 'refs/heads/aw/lane/*' | wc -l -> 25
    unmerged, with 'git rev-list --count main..<branch>':
      aw/lane/79boq-raf31   2      aw/lane/86juy-git27  26      aw/lane/55fey-kov10  22
      aw/lane/46gir-foh77  16      aw/lane/37god-baq45   1      aw/lane/58vog-kom81   2
      aw/lane/34mub-hud84   3      aw/lane/43qeb-fip42   3      aw/lane/83soz-xef26   3
      aw/lane/47sav-zer94   1      aw/lane/49tov-xit60  10      aw/lane/10mey-yew84   -
      aw/lane/upgtest  3      aw/lane/56hip-xaj94   2

That is FOURTEEN lanes holding unintegrated commits, more than the eleven backlog 13woc-sub95 recorded, and two of them (86juy-git27 at 26 commits, 55fey-kov10 at 22) hold substantial work.

WHY THIS IS FILED RATHER THAN ACTED ON: plan 28har-haj56 (lanestrand-01) makes this VISIBLE (aw attention now reports each as STRANDED and --check fails closed on it), and its own contract is explicit that recovery is a human act and that it must not read, merge, prune or clean any real lane. So the alarm is built; the triage is not this plan's to perform.

WHAT THE WORK IS: for each branch, decide MERGE (the work is wanted) or DISCARD (superseded, or the plan was re-executed and this is the abandoned first attempt, e.g. the attempt-scoped clusters). Do not bulk-delete: some of these are the only copy of validated work. aw oc integrate does not exist yet (plan 44wux-qiz50 is still pending), so today the route is manual: git log main..<branch> to see the work, then merge.

NOTE some of these lanes ALSO have live worktrees under .aw/worktrees/, and other agents may be working in them concurrently; check before touching one.

## Summary

14 aw/lane/* branches hold commits that never reached main; the work needs triaging or deliberate discarding

---
id: 52bas-rim88
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/52bas-rim88.jsonl; use `aw show 52bas-rim88`; agents read .aw/AGENT_QUICKSTART.md -->
Found while authoring plan 10nok-fek70 (backlog 30miz-yez83), measured at HEAD 98e3ea9a.

WHAT IS WRONG. The `should_color` exemption note inside `tests/test_runner_shared.py`'s `SUPERSEDED_SINCE_MOVE` comment block justifies keeping a delegating `def` by naming "three shipped guards" that assert `runner_shared` DEFINES the symbol. TWO of the three do not exist:

* `tests/test_runner_refork_guard.py` (cited for its `Owned("should_color", "runner_shared", BOTH)` row) was DELETED in 19313eed;
* `tests/test_rununify_run_queue.py` (cited for its `RESOLVES_IN_RUNNER_SHARED` table) was DELETED in the same commit.

Only the third, `test_exactly_one_definition_package_wide`, might survive, and `rg -n test_exactly_one_definition_package_wide tests/` returns ONLY this comment: no test of that name exists either.

WHY IT MATTERS. The comment's whole job is to stop a future author replacing the delegating `def` with an import. Its stated reason is that three tests would fail; measured, zero would. So the protection is prose, and the next author who checks the citation finds nothing and may reasonably conclude the `def` is free to remove.

WHY IT IS FILED SEPARATELY. Plan 10nok-fek70 edits this same file and could correct the citation incidentally, but the comment's SUBJECT is `should_color`, a symbol that plan does not touch, and deciding what (if anything) now guards the single-definition property of `should_color` is a real question rather than a text fix.

FILED chore, NOT bug: no user-perceptible behavior is wrong. The cost is to a future maintainer, not to an operator.

## Summary

test_runner_shared.py's SUPERSEDED_SINCE_MOVE comment cites two deleted guard files as shipped guards

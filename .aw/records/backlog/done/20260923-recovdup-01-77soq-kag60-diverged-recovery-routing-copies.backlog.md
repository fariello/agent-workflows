---
id: 77soq-kag60
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/77soq-kag60.jsonl; use `aw show 77soq-kag60`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

runner_shared carries its own diverged copy of classify_recovery_disposition and build_verify_and_continue_notice, so recovery routing has two disagreeing implementations

## Measured harder while executing 14kiy-fip96: the shared copy is DEAD ON ARRIVAL, not merely diverged

`runner_shared.classify_recovery_disposition` cannot run at all against a live lane. It reads
`st.path` and `st.base_commit` off the `worktree_lease.LaneState` returned by `inspect_lane`, and
that NamedTuple has neither field:

    LaneState._fields == ('lane_id', 'state', 'branch', 'branch_exists', 'worktree_path',
                          'worktree_registered', 'head', 'base_sha', 'requested_base',
                          'commits_ahead', 'dirty', 'owner', 'owner_live', 'merged_into_target')

So every call reaching a lane that exists raises `AttributeError: 'LaneState' object has no
attribute 'path'`. The host copy in `oc_runipd` reads `st.worktree_path` and the caller's
`lane_base`, which are the real fields.

WHY NOBODY NOTICED: nothing called the shared copy. `oc_runipd` defined its own,
`agy_runipd` delegated to oc's, and `execute_item_core` rebinds `route_recovery_turn` off
`driver_module`, so the shared pair was unreachable in every shipped path. It is dead code that
LOOKS like a shared implementation, which is worse than an absent one because a later plan
consolidating onto it (as `14kiy-fip96` attempted for `route_recovery_turn`) silently adopts a body
that cannot work. Measured live 2026-09-23 by calling it through the consolidated
`route_recovery_turn`: four tests in `tests/test_resumedupe.py` failed with that AttributeError.

CONSEQUENCE FOR `14kiy-fip96`: `route_recovery_turn` is NOT consolidated after all. Its two copies are
AST-identical, so the consolidation looked safe, but the shared one resolves
`classify_recovery_disposition` in `runner_shared`'s namespace and therefore reaches the broken
sibling. The three recovery-routing names are all deferred together, which is the correct unit.

THE FIX IS A RECONCILIATION, not a move: decide which body is authoritative (the host's, on this
evidence), delete the other, and have both hosts bind the survivor. That is out of a pure-move
plan's scope, which is why this item exists.

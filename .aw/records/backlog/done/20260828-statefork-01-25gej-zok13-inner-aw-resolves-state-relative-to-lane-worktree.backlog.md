---
id: 25gej-zok13
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/25gej-zok13.jsonl; use `aw show 25gej-zok13`; agents read .aw/AGENT_QUICKSTART.md -->
ROOT CAUSE: aw resolves its machine-state roots (.aw/state, .aw/records/runs) relative to cwd. Under worktree isolation the driver-spawned agent runs with cwd inside .aw/worktrees/<id6>, so any inner aw (e.g. aw ipd begin/finalize) writes to .aw/worktrees/<id6>/.aw/state/... - a DIFFERENT file from the real one at the main repo root. The driver (from main) then cannot find the receipt/ledger the agent wrote; the fork is invisible to git status (gitignored) and the branch diff (never merged), and is destroyed on teardown_worktree.

RELATION: this is a THIRD facet of the same architecture problem as 91dud-zak19 (stale receipt at finalize) and 82zaf-nom32 (external_directory permission deadlock). All three are addressed by research 87xez-fut48 (20260828-wtiso-00): a driver-owned control plane + out-of-repo machine state keyed by git rev-parse --git-common-dir + a typed ExecutionContext/PathResolver so an inner aw ALWAYS resolves control state to one location regardless of cwd, and worker-role lifecycle verbs refuse.

FIX (per 87xez-fut48): typed resolver keyed by checkout-id (git common dir); do NOT copy receipts into lanes; do NOT derive a fresh checkout id from a linked worktree path; startup assertion that all linked worktrees resolve the same control identity; reject the cwd heuristic. See research 87xez-fut48 phases 3-4.

DISCOVERED: this session, diagnosing why finalizes/merge-backs fail under worktree isolation.

## Summary

Worktree-relative aw state fork: an inner aw invoked with cwd inside a lane worktree resolves .aw/state and .aw/records/runs relative to the worktree, writing a SECOND receipt/run tree that the driver (running from main) cannot see and that teardown destroys

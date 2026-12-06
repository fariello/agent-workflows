---
id: 68nic-pav80
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/68nic-pav80.jsonl; use `aw show 68nic-pav80`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-22 at plan 39xok-bew39's finalize.

WHAT IS NOW STALE. Spec `76hik-sih74` (`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`) says in its infrastructure paragraph, around `:59-62`: 'STILL NET-NEW and to be built: the hash-chained run ledger's `AW-Run:`/`AW-Item:` commit trailers (the ledger AND the writer are built - `git_commit_helper.run_item_trailers` formats them - but NOTHING PASSES THEM: zero of 3764 commits across all refs carry an `AW-Run` trailer; plan `39xok-bew39` from backlog `18hik-vey30` owns the wiring)'.

WHAT CHANGED. `39xok-bew39` has now EXECUTED. `oc_runipd.commit_backlog_close` passes `run_item_trailers(run_id, plan_id6)` at the one `offer_commit` site both hosts reach, proven by a git-parser read-back test. So 'NOTHING PASSES THEM' is now false as written.

BE PRECISE IN THE CORRECTION, because an overcorrection is worse than the staleness. What is true after `39xok-bew39`: the runner passes trailers at its DRIVER-SIDE backlog-close commit, whose population was 46 commits of 3971 at that measurement, every one touching only `.backlog.md` files. What remains TRUE AND UNCHANGED: no commit that finalize's attribution reads carries a trailer, because that range (`base_head..HEAD`) holds the AGENT's own code commits made via raw `git commit`, which pass through no `offer_commit` call (filed as backlog `43jez-fon62`). Also still true: NOTHING READS a trailer back, so section 4.2's `RUN-COMMIT-CONTENTS` / `RUN-COMMIT-GATEWAY` rows remain correctly unbound and MUST NOT be edited (that table is transcribed into `run_evidence.RUN_FINDING_CODES` under a byte-equality test, so a cell edit is a code change).

The 'zero of 3764 commits' figure will also stay true until a run closes a backlog item through the non-isolated path; `39xok-bew39` could not produce such a commit itself, since the writer is invoked by the driver and not by the executing agent.

WHY NOT FIXED IN 39xok-bew39. `Scope-Paths` did not include the spec, and the plan's own spec-sync section explicitly instructed the executor NOT to edit the 4.2 rows and did not authorize a preamble edit; the plan's gate additionally forbids editing an approved spec's declared regions without declaring it. Recording it is the conservative act.

RELATED: backlog `40jig-vit57` already tracks citation rot in this same spec paragraph, and `80yiv-num92` tracked an earlier restaling of it. Consider fixing all of them in one pass, since the paragraph is a point-in-time snapshot the spec's own preamble says nothing enforces.

## Summary

Spec 76hik-sih74 still says NOTHING PASSES the AW-Run/AW-Item trailers, which 39xok-bew39 made false for the driver-side commit

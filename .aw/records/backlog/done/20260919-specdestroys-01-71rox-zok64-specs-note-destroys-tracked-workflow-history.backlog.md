---
id: 71rox-zok64
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/71rox-zok64.jsonl; use `aw show 71rox-zok64`; agents read .aw/AGENT_QUICKSTART.md -->
FOUND BY plan 92viv-kuy19, 2026-09-19, while discharging the Section 12a re-review obligation of spec 40guz-bip54. The plan mandated aw specs note; running it destroyed five tracked history rounds of a release-gating spec, including its --by-human approval attestation. They were restored by hand in the same commit (DECISION 02-92viv-kuy19-D1), which is why no history was actually lost this time.

MEASURED 2026-09-19 on a COPY of the 40guz-bip54 spec (5 inline rounds), at HEAD 8fd2658a:

    $ aw specs note <copy> --message "PROBE: does note preserve prior rounds"
    aw specs note: appended a history record to <copy>
    $ grep -c "^- " <history section of copy>
    1            # was 5; four rounds gone, and the newest was replaced

    $ grep -c 40guz-bip54 .aw/records/history.jsonl
    1            # ONLY the probe record. The four dropped rounds are in NO sidecar.

WHY IT IS A DEFECT RATHER THAN THE DESIGN. The slimming ITSELF is sanctioned: spec 20260818-1525-02 R2 and its maintainer-RESOLVED OQ-2 (2026-08-18) say "KEEP THE LATEST ONE line inline ... full chronological log lives in .aw/records/history.jsonl", implemented by awhistory Order 02 (plan 21ved-tup95) in specs._append_history (agent_workflows/specs.py:342-365). The defect is that the PREMISE of that resolution no longer holds. Commit 0c82cbdb ("chore(gitignore): history.jsonl untrack") git rm --cached the sidecar and added records/history.jsonl to .aw/.gitignore two days later, on separate repo-hygiene grounds, and the retired plan for that change (.aw/records/plans/not-executed/20260820-awhistignore-01-40sof-ciq98-...) states in its own Scope that it "Does NOT touch ... the record_history writer/reader behavior". So nobody revisited the writer. The result is a slimmer that deletes durable, committed, human-attested history and relocates it to a file that is never committed. On a fresh clone the dropped rounds do not exist at all.

BLAST RADIUS: every spec and every backlog item in every managed repo, on every status write. Three writers share the behavior: specs.run_set, specs.run_note (both via specs._append_history), and backlog._reattach_history (hist_block = new_record, which drops old_hist). PLANS ARE EXEMPT and deliberately so (ipd_lint IPD-S405 requires the inline executed round), which is the precedent showing inline history is understood to be load-bearing where a gate reads it. Measured: 7 specs in this tree still carry multi-round inline history (max 11 rounds) and will be slimmed to 1 on their next tooled write.

IT ALSO CONTRADICTS A SHIPPED SPEC CONTRACT. .aw/records/specs/20260808-1945-01-attention-registry-and-cross-tree-status.spec.md states at F6 and again at A8 that "aw specs note appends one history record and changes nothing else". It does not: it also deletes every older round.

SUGGESTED FIX, one of three, maintainer to choose. (a) TRACK THE SIDECAR again (revert 0c82cbdb intent), which restores OQ-2 premise; weigh against the hygiene reason it was untracked (a dirty tree on every aw write, and local operational detail in a public repo). (b) STOP SLIMMING and keep full inline history for specs/backlog, as plans already do; costs file size, preserves everything, and makes F6/A8 true again. (c) SLIM ONLY WHAT IS ALREADY IN A TRACKED HOME, i.e. refuse to drop a round the sidecar cannot durably hold, which preserves both intents but needs the sidecar question answered anyway. RECOMMENDED: (b) for correctness of the tracked record, since a --by-human approval attestation is exactly the evidence AGENTS.md treats as unforgeable, and deleting it on an unrelated note write is a data-loss bug that no gate currently catches.

## Summary

aw specs note and aw specs set silently DELETE all but the newest tracked inline workflow-history round, and the sidecar they redirect it to is gitignored, so the dropped rounds (including --by-human approval attestations) have no tracked home anywhere

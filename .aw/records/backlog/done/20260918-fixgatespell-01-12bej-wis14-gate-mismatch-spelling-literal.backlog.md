---
id: 12bej-wis14
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/12bej-wis14.jsonl; use `aw show 12bej-wis14`; agents read .aw/AGENT_QUICKSTART.md -->
FOUND 2026-09-18 while executing nobugship 11cij-qiv81 E-05, as the explanation for a baseline this plan could not clear. PRE-EXISTING.

WHAT IS WRONG. check_engine.check_release_gate_consistency compares a carrier's - Blocks-Release: to its item's with a plain string comparison (carrier_br != item_br). 'next' and the id6 it resolves to are TWO SPELLINGS OF ONE GATE, so a carrier spelling the gate one way under an item spelling it the other is reported as a DROPPED HANDOFF when the gate is in fact intact and identical.

MEASURED at HEAD 8087387e. Two of the repository's findings are exactly this, and they are the entire live check.from-backlog-gate-mismatch baseline:

    .aw/records/plans/pending/20260912-doctorprobe-01-21fur-xuc18-....ipd.md   - Blocks-Release: 60zop-sep21
      its item 65qax-jej47   - Blocks-Release: next
    .aw/records/plans/pending/20260912-migleftover-01-26fit-coj80-....ipd.md   - Blocks-Release: 60zop-sep21
      its item 87rat-xez47   - Blocks-Release: next

and releases.resolve_release(repo, 'next') returns the 60zop-sep21 record, so both pairs name the SAME
release. Neither is a broken handoff, and both sit in an exit-blocking sweep as ERRORs.

WHY IT MATTERS. It is a FALSE POSITIVE in a fail-closed rule, which is the expensive direction: it
teaches a reader that these two plans dropped a gate they did not drop, and an agent trying to clear
the sweep is pushed toward editing another party's artifact to change a spelling that was never
wrong. The parent Set 27zav-diy29 already noted that every gated backlog item spells the gate as the
literal 'next', so the mixed-spelling case is rare today but is created by any tool or author that
writes the id6 form, which - Blocks-Release:'s own help text explicitly invites ('a release id6,
'next', or '-' to clear').

SUGGESTED FIX. Resolve BOTH sides through releases.resolve_release before comparing, and compare
release IDENTITY rather than spelling; fall back to the literal comparison when either side does not
resolve, so a genuinely dangling value stays visible to check.blocks-release-dangling.

NOT FIXED BY 11cij-qiv81 DELIBERATELY: the only shipped-rule change that plan was authorized to make is
the terminal-carrier narrowing the maintainer ruled on, and both affected plans are another party's
artifacts outside its population. Recorded as this plan's stated baseline of 2 instead.

## Summary

check.from-backlog-gate-mismatch compares gate spellings literally, so next versus its resolved release id6 reads as a broken handoff

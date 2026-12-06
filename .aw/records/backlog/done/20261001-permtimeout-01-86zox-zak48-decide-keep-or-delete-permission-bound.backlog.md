---
id: 86zox-zak48
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/86zox-zak48.jsonl; use `aw show 86zox-zak48`; agents read .aw/AGENT_QUICKSTART.md -->
THE SUBJECT: lane_containment.PERMISSION_TIMEOUT (ships 0.0), TurnBoundWatch.note_permission_request, BOUND_PERMISSION, and the _permission_pending_since half of TurnBoundWatch._expired.

THE CASE FOR KEEPING, which plan 46him-nuz28 implements: TurnBoundWatch already gets the resettable semantics right (progress disarms the permission bound, nothing resets MAX_TURN_TIMEOUT), the runtime cost at 0.0 is zero, that plan's E-05 makes it tested rather than merely present, and a host whose stdout stream DOES carry a permission event could arm it with no redesign.

THE CASE FOR DELETING: GUIDING_PRINCIPLES P6 refuses a mechanism kept for a hypothetical need. The trigger has never had a production caller since commit 8a491d4c1 introduced it (2026-09-05), and research 45siz-sav74 measured that the SAME commit landed the R4.1 deny posture that closed the deadlock class by denial, with driver-turn permission asks going 1,102 before it to 0 across the 640 driver turns since 2026-09-13. So the mechanism is a solution to a problem the product solved another way.

WHY DELETION IS THE LARGER CHANGE, which is why 46him-nuz28 did not simply pick it: spec 50wuq-buw14 A10b requires the constants EXIST and be named PERMISSION_TIMEOUT and MAX_TURN_TIMEOUT (not ..._DEADLINE), and R4.4(a) specifies the permission bound's own default, so deleting them needs a spec amendment of its own plus its own review. 46him-nuz28's amendment only narrows two requirements' PROSPECTS (recording that A10c option (i) is unsatisfiable on stdout); deleting the mechanism would change what the contract REQUIRES to exist.

IF THE ANSWER IS DELETE, the right shape is a follow-on plan amending A10b and R4.4(a) together with the code removal, and 46him-nuz28 makes that plan's job SMALLER rather than larger, since by then the state to be deleted is documented and pinned by tests. IF THE ANSWER IS KEEP, 46him-nuz28 already does everything needed and this item closes done with that plan as its evidence.

NOT A RELEASE BLOCKER: Work-Kind followup, nothing is broken either way, and the status quo is safe (a bound at 0.0 cannot fire).

## Summary

Decide whether to keep the unarmed permission-bound mechanism documented or delete it, given its trigger has never had a caller and the deadlock class was closed by denial instead

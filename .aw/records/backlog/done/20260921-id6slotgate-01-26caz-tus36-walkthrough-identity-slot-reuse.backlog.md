---
id: 26caz-tus36
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/26caz-tus36.jsonl; use `aw show 26caz-tus36`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-21 while executing IPD 87muw-vax54. This is the DATA half of the defect; the missing DETECTION is filed separately as `27jaf-mik88`.

THE VIOLATION. Three walkthroughs carry their source PLAN's id6 in their own `YYYYMMDD-<setid>-NN-<id6>-<slug>` filename identity slot while declaring no `- Id:` of their own:

  .aw/records/walkthroughs/20260906-lanectn-04-63tes-sec10-missing-input-report-and-refuse-walkthrough.md  (plan 63tes-sec10)
  .aw/records/walkthroughs/20260917-lanectn-07-21ren-wif52-whole-set-verification-of-spec-50wuq-buw14.walkthrough.md  (plan 21ren-wif52)
  .aw/records/walkthroughs/20260901-runstop-00-97gob-hif73-graceful-quit-whole-set-verification.walkthrough.md  (plan 97gob-hif73)

THE RULE THEY BREAK, quoted from `.aw/records/walkthroughs/README.md`: 'The `<id6>` in the filename identity slot is the walkthrough's OWN unique identity (DECISIONS.md D140): a walkthrough MUST mint its own id6 there and MUST NOT reuse the id6 of the plan it documents. To link a walkthrough to the plan it documents, use the typed frontmatter field `Target-Id: <plan-id6>` (the canonical directional reference), never the identity slot.' D140 is the 65seb-xud22 decision and names this exact shape.

THEY ARE NOT ALL EQUALLY BAD, WHICH MATTERS FOR THE REMEDY. `21ren-wif52` and `97gob-hif73` DO carry a typed `- Target-Id:` bullet, so the relationship is machine-readable and only the identity slot is wrong; they need a fresh id6 minted into the slot (and into a new `- Id:`), with `Target-Id` left as-is. `63tes-sec10` carries NO typed reference field at all (it names its plan only as a prose `- Plan:` path), so it needs both the fresh identity AND a `Target-Id:` bullet.

MEASURED POPULATION CONTEXT. Of 24 walkthroughs: 8 are conformant (own `- Id:` equals the slot), 6 hold a slot id6 with no declared `- Id:`, and the remaining 10 are legacy names with no identity slot. Of the 6, exactly these 3 hold an id6 that is ANOTHER file's declared identity; the other 3 are legacy-slug false matches excluded by the real-id6 discriminator.

WHY IT GATES A RELEASE. `Work-Kind: bug`, and AGENTS.md's standing rule is that a live bug carries `Blocks-Release`. The user-perceptible effect: `aw find 63tes-sec10` returns two artifacts for one identity, so an id6 no longer names exactly one file, which is the cross-tree handle every typed link depends on.

DO NOT RENAME THESE RECORDS WITHOUT A MAINTAINER DECISION. Renaming a record under `.aw/records/` rewrites tracked history that other artifacts cite by name; 87muw-vax54's execution contract explicitly forbade the executor from doing it and required reporting instead. `aw rename --to-id6` is ALSO a measured no-op on an already-clustered name, so no single existing verb performs this repair.

## Summary

Three walkthroughs reuse their source plan's id6 in their own filename identity slot, violating D140 and the walkthroughs README

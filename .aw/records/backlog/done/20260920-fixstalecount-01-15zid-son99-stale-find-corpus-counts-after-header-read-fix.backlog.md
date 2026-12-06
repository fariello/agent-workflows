---
id: 15zid-son99
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/15zid-son99.jsonl; use `aw show 15zid-son99`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

Stale aw find corpus counts in findtier records: ecdd348f changed wtiso from 3 to 8

## What is wrong

Several records state, as the authoritative answer for the `aw find` artifacts-not-references
contract, that `aw find plans wtiso` returns THREE plans (`24waj-qug12`, `66moy-pap31`, `83soz-xef26`). Measured at
HEAD `881607b6` it returns EIGHT, and eight is CORRECT. Nothing about the contract changed; the
resolver's READ WINDOW did.

THIS IS NOT A REGRESSION AND MUST NOT BE "FIXED" IN THE CODE. Commit `ecdd348f` (2026-09-19,
`fix(selectors): read to the end of the metadata block, not a 4096-byte cap`) replaced a hard
4096-byte cap with a structural bound. Under the old cap, a `- Set:` bullet past byte 4096 was
INVISIBLE, so five of the eight `wtiso` members were silently dropped from their own Set. Measured
offsets of the `- Set: wtiso` bullet, which show the correspondence exactly:

| Plan | `- Set:` byte offset | Visible under the old 4096 cap |
|---|---|---|
| `24waj-qug12` | 2507 | yes |
| `83soz-xef26` | 3894 | yes |
| `66moy-pap31` | 2954 | yes |
| `46gir-foh77` | 4177 | NO |
| `31zak-ked78` | 4241 | NO |
| `55fey-kov10` | 5153 | NO |
| `49tov-xit60` | 5581 | NO |
| `86juy-git27` | 7281 | NO |

The three the records name are EXACTLY the three that were visible under the cap, which is what
identifies the cause rather than merely correlating with it.

## Where

Records citing the stale count (each authored before `ecdd348f`):

- `.aw/records/plans/pending/20260908-findtier-01-59pij-juz99-...ipd.md` (Concern, F-6, `Required tests`)
- `.aw/records/reviews/20260910-findtier-01-59pij-juz99-...review.md`
- `.aw/records/backlog/open/20260912-findlayerdbl-01-91vav-nak67-find-display-layer-double-read.backlog.md`
- `.aw/records/backlog/graduated/20260901-findtwotier-01-58hev-def27-...backlog.md`

## Why it matters, and why it is low priority

A pin written against a moving corpus count fails for a reason unrelated to the contract it means to
protect. Plan 59pij-juz99 hit exactly this: its `Required tests` demanded `aw find plans wtiso` return
three records, and the honest execution had to record that the plan's number was stale rather than
assert a passing test against it. The plan's EXECUTION CONTRACT is explicit that a failed pin is a
discovery and not a license to edit `selectors.py`, so this was reported instead of "fixed".

It is low priority because the code is correct and the test suite no longer depends on the stale
number: `tests/test_cli_find.py` asserts tight counts on a SYNTHETIC fixture and only
corpus-independent PROPERTIES on the live tree (`RealRepoContractTests`). The remaining cost is that
a reader of those four records is misled about what `aw find` returns.

## Recommended fix

Correct the cited number in the four records above, noting `ecdd348f` as the cause so the change
does not read as a behavior regression. Do NOT change `selectors.py`.

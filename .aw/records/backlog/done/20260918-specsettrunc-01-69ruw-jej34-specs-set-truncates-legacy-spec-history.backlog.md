---
id: 69ruw-jej34
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/69ruw-jej34.jsonl; use `aw show 69ruw-jej34`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw specs set destroys a LEGACY spec's prior workflow-history records: it keeps only the latest inline record on the premise that the full log lives in the history.jsonl sidecar, but that sidecar write is a no-op for a spec with no Id bullet, so the truncation deletes the only tracked copy

## Detail

`specs._append_history` deliberately rebuilds the `## Workflow history` section as `["", record]`,
dropping every prior inline record. The stated premise (`awhistory` Order 02) is that the full
chronological log lives in the `.aw/records/history.jsonl` sidecar. That premise fails for LEGACY
specs on two counts at once:

1. The sidecar helper extracts the id6 with `_SPEC_ID_RE` and RETURNS EARLY when the spec carries no
   `- Id:` bullet. Legacy `YYYYMMDD-HHMM-NN-<slug>.spec.md` specs have none, so nothing is ever
   written to the sidecar for them. Its own docstring acknowledges this ("specs ... only join the
   sidecar once they gain an id6").
2. `.aw/.gitignore` line 11 ignores `records/history.jsonl`, so the sidecar is not a tracked record
   even for specs that do reach it.

So for a legacy spec the truncation deletes the only TRACKED copy of its history, with no warning.

Measured in IPD `54nir-rav74` (E-03): repointing the gates of
`20260725-outofrepoagent-01-60pok-jav90-external-delivery-and-skills.spec.md` and
`20260726-cleandeltaspec-01-71tox-zes60-clean-delta-and-tracking-modes.spec.md` with `aw specs set` silently dropped each
spec's `2026-08-08 migrated (aw specs)` record. Both were restored by hand in that plan, so no
history is currently lost; the DEFECT remains and affects every legacy spec any `aw specs set`
touches.

Candidate fixes (needs a decision): preserve prior inline records for a spec with no id6; or mint an
id6 and write the sidecar before truncating; or stop truncating for specs entirely. Note also that
the sidecar being gitignored makes "the full log lives in the sidecar" a weak premise even for
id6-bearing artifacts.

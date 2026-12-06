---
subject: 77rih-bep48
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/77rih-bep48.jsonl; use aw show 77rih-bep48; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 77rih-bep48

## Round 1

Reviewed in an isolated lane at HEAD `95763c6cf`. The pending plan matched the sealed lane input byte for byte and was committed (`78d44e6f1`), so no snapshot commit was needed. `- Kind: orchestrator`. `aw ipd lint --phase author --agent` and `--phase review-finalize --agent` reported `clean` (no `IPD-S407`). `aw ipd coverage 77rih-bep48` reported ready with no findings before and after revision (the revision changed coverage-relevant text, so the tool re-probed and re-recorded `Coverage: pass`, fingerprint `b2fb2458390b`).

Verified at review: all four children exist in `pending/` with `- Set: 27heh-mit31`, Orders 1-4 matching the child table; `13gin-wec89`, `34sud-fec81`, `85weg-kaj33` are `reviewed` with `Item-Dependencies: none` and disjoint Scope-Paths; `79zeq-zeq68` is `to-review` with `executed:13gin-wec89, executed:34sud-fec81, executed:85weg-kaj33`, matching the table. The Set measurement command (quoted in `13gin-wec89` Project conventions) over `git ls-files 'agent_workflows/*.py' 'tools/*'` gives `UNRETIRED 88` with per-file counts exactly matching Concern (41 / 19 / 27 across 17 modules / 1 in `tools/lost_guard_census.py`). Sibling carriers: `46dug-yiw77` and `75god-cih80` are `approved`, `30buv-civ86` (40cor-cor54) is `approved` and cites `test_runner_layering` 8 times, `90zoy-yay42` is executed. Every E-item is pure orchestration (confirm a child executed); no parent-only work.

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | LOW | IN-SCOPE | G (carrier accuracy) | Plan Deferred row 1 `- Carrier: 61him-fov52`; Concern names five sibling owners (`46dug-yiw77`, `75god-cih80`, `30buv-civ86` via `40cor-cor54`, executed `90zoy-yay42`) | The sibling-owned row named a single carrier, `61him-fov52`, a backlog item already `graduated`, whose plan `75god-cih80` owns only three of the excluded basenames. `test_runner_backlog_close.py`/`test_runner_layering.py` (owned by `30buv-civ86`) and the `46dug-yiw77` pin were not carried by the cited id. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split into rows carrying `75god-cih80`, `46dug-yiw77`, `30buv-civ86`, and `Carrier-Evidence` naming the executed `90zoy-yay42` plan. |
| PR-002 | LOW | IN-SCOPE | G (lifecycle accuracy) | Gate "Backlog `27heh-mit31` is set `graduated` by the runner when the Set is authored"; `.aw/records/backlog/open/...27heh-mit31...backlog.md` `- Status: open` | The gate stated as fact something that has not happened: the item is still `open`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate now states the current status and the graduation and close conditions. |
| PR-003 | LOW | UNDER-SCOPE | G (execution contract) | Gate text | The gate lacked the paste-actual-output honesty rule and an explicit statement about open questions. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added both. |
| PR-004 | LOW | IN-SCOPE | Plan-review 3.1 rule 5 | OQ-01 `- Owner: none` | A resolved question needs a real owner; this one was resolved by the author. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | `Owner: plan author`. Re-measurement evidence was added to Scope check. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Cite the run-flag-surface cluster as a carrier or as evidence? | `Carrier-Evidence` pointing at the executed `90zoy-yay42` plan. | `Carrier-Declined`. | Its seven sites already carry `deleted in 19313eed` prose (`runner_shared.py` lines quoting `tests/test_run_flag_surface.py`), so the work is done, not declined. | yes |

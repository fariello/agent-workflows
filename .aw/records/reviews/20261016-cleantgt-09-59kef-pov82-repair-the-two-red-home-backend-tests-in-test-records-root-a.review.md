---
subject: 59kef-pov82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/59kef-pov82.jsonl; use aw show 59kef-pov82; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 59kef-pov82

## Round 1

Reviewed in an isolated review lane at HEAD `38d107d18`. The plan was committed and byte-identical to the lane input, so no pre-review snapshot was taken. `aw ipd lint --phase author --agent` reported `clean`. The plan is a child, not an orchestrator.

Verified (all probes ran in this lane, then were deleted):
- Both failures reproduced: `python3 -m pytest -o addopts="" -q tests/test_records_root_accessor.py` -> `2 failed, 16 passed`; runner discovery `FileNotFoundError` on `.aw/records/plans/pending/20261015-cleantgt-01-45jic-huq42-...ipd.md`; 45jic-huq42 is in `executed/`.
- F-02 refusal on the unmodified `home_records_env`: `aw index prompts --dir <target> --agent` exit 2, stdout `{"kind":"error","outcome":"cannot-run",...,"diagnostics":[{"location":"records/prompts","rule":"records-dir-missing"}],"next":"aw install ."}`, empty stderr, no `target/.aw/records`, `AW_HOME` empty. Produced by `prompts_index.run_index` (`if not prompts_dir.is_dir():`, `agent_workflows/prompts_index.py:310`) -> `artifact_core.emit_index_missing_dir_refusal` (`agent_workflows/artifact_core.py:1129`). So E-05's assertions are satisfiable as written.
- E-04: pre-creating `project_context.project_records_dir(target, aw_home=aw_home) / "prompts"` makes `aw index prompts` exit 0 and write exactly one `aw_home/projects/<id>/records/prompts/INDEX.json`.
- F-01 author probe also reproduced: the `5acca6ce5` 45jic-huq42 text with ids renamed to `hrrun1`/`hrfix` passes `aw show` and `aw oc run start --prepare-only` (exit 0, `Run order (1 item(s)): 01 hrrun1`, row `hrfix 01 hrrun1`). Not needed after PR-001.
- Writing that frozen fixture under `tests/fixtures/` changes no `aw check all` output and `aw show hrrun1` from the repo finds nothing, so it would not leak into scanners. Not needed after PR-001.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | OVER-SCOPE | Rubric C (duplicate paths) / G (sequencing) | `.aw/records/plans/pending/20261016-fixhardcoded-01-30pah-tud29-decouple-test-home-records-runner-discovery-from-the-live-re.ipd.md:9` `- Status: approved`, E-01 rewrites `test_home_records_runner_discovery` with fixture `zq9fx1`; this plan's E-02/E-03 rewrote the same test with a different fixture (`hrrun1`) | An approved plan from a separate backlog item (75tov-get23) already owns the runner-discovery fix. Two plans rewrote the same test function with incompatible fixtures, so whichever ran second would fail its own E-01 premise or be overwritten. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed E-02/E-03/V-02/V-03 and the `tests/fixtures/` Scope-Path; carried the work with a `- Carrier: 30pah-tud29` deferred row; F-01 marked owned by 30pah-tud29. No ordering edge, so the plans stay independent. E-01/E-05/V-01/V-05 tolerate exactly the known runner-discovery failure while 30pah-tud29 is unexecuted. |
| PR-002 | MEDIUM | UNDER-SCOPE | Durable-carrier rule | `agent_workflows/check_engine.py:9814` `_deferred_section_obligations`; `aw ipd lint --phase pre-transition` reported `check.ipd-uncarried-obligation: 3 obligation(s) ... deferred row 1, deferred row 2, deferred row 3` | The deferred rows had no typed carrier field, so pre-transition lint would refuse the terminal transition. | all Low | FIXED | Added `Carrier-Declined` to the two rejected alternatives and `Carrier: 30pah-tud29` and `Carrier: 35mab-bop49, 40bin-xub92` to the handoff rows. Pre-transition lint no longer reports the carrier rule. |
| PR-003 | MEDIUM | IN-SCOPE | Gate / execution contract (2026-09-01 scope-fence ruling) | plan gate: "if one seems to need changing, stop and record why" | The scope fence told the executor to STOP over an out-of-scope edit, which the ruling forbids. It also left out the resolved-OQ statement. | all Low | FIXED | Rewrote it as a declaration: make an out-of-scope edit, then justify it at finalize with `--scope-reason`. Stated that all OQs are resolved. |
| PR-004 | LOW | IN-SCOPE | Rubric G (re-derivation convention) | E-05 expected outcome "`19 passed`" | Used a collected test count as the pass bar. | all Low | FIXED | Changed the bar to zero failures and zero errors, with the count re-derived at execution. |
| PR-005 | LOW | IN-SCOPE | Rubric G (reachability) | V-05 | V-05 did not name the code path that produces the refusal observation. | all Low | FIXED | V-05 names `prompts_index.run_index` -> `artifact_core.emit_index_missing_dir_refusal` and requires the refusal JSON line to be pasted. |

`aw ipd lint --phase review-finalize --agent` after revisions: `clean`.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Which plan should own the `test_home_records_runner_discovery` fix, 59kef-pov82 or 30pah-tud29? | 30pah-tud29, which is already approved and reviewed; 59kef-pov82 keeps the prompts index half. | Keep 59kef-pov82's frozen-fixture approach and supersede 30pah-tud29 (REJECTED: discards an approved, demonstrated plan, which is a human-approval decision). Keep both (REJECTED: conflicting edits to one test function). | `.aw/records/plans/pending/20261016-75tov-get23-01-30pah-tud29-...ipd.md` Status `approved`, OQ-01 demonstrated; backlog 75tov-get23 `Graduated-To: 75tov-get23`. | yes |
| D-2 | Should 59kef-pov82 declare `executed:30pah-tud29` as an Item-Dependency? | No. Leave them independent and tolerate the one known failure in the module-level bar. | Hard dependency (REJECTED: needless ordering coupling; the prompts index fix does not need runner discovery). | E-04/E-05 touch only the prompts index tests; the probe showed the prompts fix passes on its own. | yes |
| D-3 | Can backlog 62vuh-maf35 close once only 59kef-pov82 executes? | Yes for its gate. 62vuh-maf35's From-Backlog carrier is 59kef-pov82; runner discovery is gated separately through 75tov-get23 -> 30pah-tud29 (`Blocks-Release: next`). | Add `From-Backlog: 62vuh-maf35` to 30pah-tud29 (REJECTED: edits another approved plan; not needed because 75tov-get23 already gates it). | 30pah-tud29 front matter `- From-Backlog: 75tov-get23`, `- Blocks-Release: next`. | yes |

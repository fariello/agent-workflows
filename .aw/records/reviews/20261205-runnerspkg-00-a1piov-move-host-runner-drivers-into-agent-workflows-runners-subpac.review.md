---
subject: a1piov
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/a1piov.jsonl; use `aw show a1piov`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd a1piov

## Subject-Path

.aw/records/plans/pending/20261205-runnerspkg-00-a1piov-move-host-runner-drivers-into-agent-workflows-runners-subpac.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`..`E-02`, `## Completion criteria`, `## Cross-IPD validation`, `## Open questions`, `V-01`..`V-02` | unexplained acronyms (`IPD`, `CLI`), bare symbols (`DRIVER_GENERATIONS`, `_is_sandboxed_repo_write_rejection`), plural "prompt-audit templates", and `## Cross-IPD validation` contradicting `## Completion criteria` and child ownership (`4y1cs3` vs `468le0`) | expands acronyms on first use, qualifies symbols as `path::Symbol`, corrects to singular `agent_workflows/data/prompt-audit.md`, adds `agent_workflows/command_surface.py` and import-free `__init__.py` / out-of-checkout wheel alignment, and splits `## Cross-IPD validation` cleanly between `4y1cs3` and `468le0` without contradicting historical `driver.path` retention | Check P Section 11.1, technical-writing Requirements 1 and 4, and Check R7 cross-plan consistency |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step R1

- Checked: `.aw/records/meta/a1piov.jsonl` (`plan_role: orchestrator`, `order: 0`, `set: runnerspkg`, `from_backlog: h8nr6q`, `item_dependencies: none`, `scope_paths` = 1 path, prior `coverage: pass`); backlog item `h8nr6q` (Requirements 1..6); reviewed child plans `4y1cs3` (Order 01, `reviewed`, `go-pending-approval`) and `468le0` (Order 02, `reviewed`, `go-pending-approval`); downstream Set `kirorunner` (`wt8vnk`, `rgyb50`, `j3qvfz`, `gct15n`).
- Verified every child filename, order number, dependency (`468le0` depends on `executed:4y1cs3`), and downstream dependency (`rgyb50` depends on `executed:468le0, executed:4y1cs3, executed:ay3ya8`) exists on disk and matches.

### Step R2

- Checked: Check T skipped per spec `k3yx72` Section 5.1 (`plan_role: orchestrator`; `--review-depth orchestrator`). Verified `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings; `IPD-S407` conforming), `aw ipd lint --phase pre-execution --agent` (only `IPD-S404` for pre-approval status; zero `IPD-M106` or structural errors), `aw ipd coverage a1piov --agent` (re-verified after edits; `IPD-S408` clean), 1:1 `E-01`..`E-02` / `V-01`..`V-02` bijection, `## Child IPDs, sequence, and dependencies` table conformance, and execution gate contract (resolved `OQ-01`/`OQ-02`, scope fence, hard-MUST honesty rule, `aw commit a1piov -- <paths>`, never push, conditional managed-runner retirement vs outside-runner `aw ipd finalize`).

### Step R7

- Checked: full cross-plan consistency across Set `runnerspkg` (`a1piov`, `4y1cs3`, `468le0`), backlog `h8nr6q`, and downstream Set `kirorunner` (`wt8vnk`, `rgyb50`, `j3qvfz`, `gct15n`).
- `PR-001` (HIGH, FIXED): Reconciled `## Cross-IPD validation` line 52, which falsely assigned `oc_runipd.py`/`agy_runipd.py` residual checks to `468le0` and demanded "zero references" in contradiction to `## Completion criteria` line 46 (which requires keeping historical `driver.path` attribution keys and dual-era fixtures). Split validation ownership accurately between `4y1cs3` (live imports/patch/CLI targets for `oc_runipd`/`agy_runipd`) and `468le0` (live references to `agy_run`/`aw agy exec`/wrappers plus whole-Set gates).
- `PR-002` (MEDIUM, FIXED): Synchronized `E-01`, `E-02`, `## Completion criteria`, and `V-01`..`V-02` with hardened children `4y1cs3` and `468le0` (singular `agent_workflows/data/prompt-audit.md`, `agent_workflows/command_surface.py` cleanup keeping top-level `aw exec`, import-free `agent_workflows/runners/__init__.py`, and out-of-checkout wheel verification).

### Step S5

- Checked: `OQ-01` and `OQ-02` (both `Status: resolved`, `Blocking: no`, `Owner: maintainer` rulings of 2026-12-05), findings `PR-001`..`PR-003`, and `askme.md` three-way sort.
- No blocking open questions require human input; all three findings had Low Remediation Risk and were fixed in place with reversible editorial/alignment edits recorded in `### Decisions` (`D-1`).

### Pass 2

- Triggered per Check S6 because `E-01`, `E-02`, `## Completion criteria`, `## Cross-IPD validation`, and `V-01`..`V-02` were revised.
- Re-read revised `a1piov` in full and verified Check P Section 6.1 structural preservation (front matter, H2 headings/order, `E-01`..`E-02` and `V-01`..`V-02` IDs, checkbox states, `Execution state` values, field names, and `OQ-01`/`OQ-02` preserved), `aw ipd lint --phase author --agent` (clean, exit 0), `aw ipd lint --phase review-finalize --agent` (clean, exit 0), `aw ipd coverage a1piov --agent` (pass on refreshed fingerprint), `review_findings.parse_review_file` (zero diagnostics), and `aw check meta --agent` clean. No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Cross-Plan Consistency (Check R7) | `a1piov` `## Cross-IPD validation` (52), `## Completion criteria` (46); `4y1cs3` `V-02`/`V-03`; `468le0` `V-04` | `## Cross-IPD validation` assigned `oc_runipd.py`/`agy_runipd.py` residual checks to `468le0` (actually owned by `4y1cs3`) and demanded "zero references", contradicting `## Completion criteria` line 46 which requires retaining historical `driver.path` attribution keys and dual-era fixtures. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Cross-IPD validation` into distinct `4y1cs3` (zero live imports/patch/CLI targets for `oc_runipd`/`agy_runipd` while preserving historical `driver.path` keys and fixtures) and `468le0` (zero live `agy_run`/`aw agy exec`/wrapper references outside `STATUS_REMOVED` plus whole-Set gates) bullets (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Cross-Plan Consistency (Check R7) | `a1piov` `E-01` (22), `E-02` (26), `## Completion criteria` (45, 48), `V-01` (92), `V-02` (96); `4y1cs3` `E-01`/`E-04`; `468le0` `E-02`/`E-04` | `a1piov` referred to plural "prompt-audit templates" (468le0 packages one `agent_workflows/data/prompt-audit.md`) and omitted `agent_workflows/command_surface.py` cleanup, import-free `runners/__init__.py`, and out-of-checkout wheel verification added to children `4y1cs3` and `468le0`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Synchronized `E-01`, `E-02`, `## Child IPDs`, `## Completion criteria`, and `V-01`..`V-02` with hardened children `4y1cs3` and `468le0`, keeping every obligation assigned by child id6 (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | Technical Writing & Citations (Check P) | `a1piov` lines 12, 26, 57, 78, 85; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1 and 4; Check P Section 11.1 | Unexplained acronyms (`IPD`, `CLI`) and bare symbol references (`DRIVER_GENERATIONS`, `_is_sandboxed_repo_write_rejection`) lacked repo-relative `path::Symbol` anchors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms on first use and qualified symbols as repo-relative `path::Symbol` citations (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `a1piov` `## Cross-IPD validation` split residual-reference proof between `4y1cs3` (`oc_runipd`/`agy_runipd`) and `468le0` (`agy_run`/`aw agy exec`) rather than asking `468le0` to re-prove zero `oc_runipd.py` strings? | Yes: attribute live-import/patch zero checks for `oc_runipd`/`agy_runipd` to `4y1cs3` (explicitly preserving historical `driver.path` attribution keys and dual-era fixtures) and live `agy_run`/`aw agy exec` removal checks plus whole-Set validation to `468le0`. | Leave `468le0` owning a literal "zero references to `oc_runipd.py`" claim (contradicts `a1piov` line 46 and `4y1cs3`'s dual-era tests). | `a1piov` line 46; `4y1cs3` `V-02`/`V-03`; `468le0` `V-04`. | yes |

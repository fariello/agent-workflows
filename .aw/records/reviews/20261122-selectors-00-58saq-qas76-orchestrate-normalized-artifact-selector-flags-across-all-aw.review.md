---
subject: 58saq-qas76
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/58saq-qas76.jsonl; use aw show 58saq-qas76; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 58saq-qas76

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261127T062613Z-2263911`). The target Order-00 orchestrator plan `.aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings), and `aw ipd coverage 58saq-qas76` returned `Orchestrator 58saq-qas76 is ready for review.` (exit 0). Because `58saq-qas76` is an Order-00 orchestrator (`- Kind: orchestrator`), Check T was skipped per spec `34var-nim29` Section 5.1 (`- Review-Depth: orchestrator`), and the review ran Checks P, R1, R2 (`IPD-S407`, `IPD-S408`), R7 (cross-plan consistency across the full Set `selectors`), S5, S6, and S7. It examined `58saq-qas76`, all three approved Set `selectors` child plans (`97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`), backlog item `46pir-taf44`, spec `12com-duv52`, and dependent Set `cliverbs` orchestrator `17vin-nan46`. It found three `MEDIUM` and one `LOW` findings (`PR-001..PR-004`), all `Overall:Low` remediation risk and all fixed in place. No production code or test code was modified.

### Step T

- Checked: skipped per spec `34var-nim29` Section 5.1 (Order-00 orchestrator; `- Kind: orchestrator`, `- Review-Depth: orchestrator`).

### Step R1

- Checked: `.aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md`, Order 01 `97dup-pot89` (`Status: approved`, `Readiness: go-pending-approval`), Order 02 `13nor-yaz62` (`Status: approved`, `Readiness: go-pending-approval`), Order 03 `45qob-cuk24` (`Status: approved`, `Readiness: go-pending-approval`), backlog `46pir-taf44` (`Status: graduated`), spec `12com-duv52` (`Status: to-review`), and dependent Set `cliverbs` orchestrator `17vin-nan46`.
- Found: `58saq-qas76` cited `45qob-cuk24` (`E-04` / `V-04`) for whole-Set cross-command parity and validation, which moved to `45qob-cuk24` (`E-05` / `V-05`) during `45qob-cuk24`'s review (`PR-001`); child summaries and completion criteria omitted post-review scope refinements across `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24` (`PR-002`); `E-*`/`V-*` items lacked qualified `12com-duv52 R-*`/`AC-*` citations and the gate lacked the execution contract (`PR-003`).

### Step R2

- Checked: `IPD-S407` (`E-01..E-03` `CONFIRM <id6> REACHED executed` rows match all three declared children 1:1), `IPD-S408` (`aw ipd coverage 58saq-qas76` verified ready for review before and after edits with refreshed fingerprint), `3/3` E/V bijection (`- Highest E allocated: 03`), `- Item-Dependencies: executed:97dup-pot89, executed:13nor-yaz62, executed:45qob-cuk24`, `- Scope-Paths:` (orchestrator file only), durable carrier `- Carrier: 17vin-nan46` in `## Deferred / out of scope`, post-cutover qualified `12com-duv52` spec citations, and `## Approval and execution gate` execution contract.
- Found: missing qualified `12com-duv52` citations in `E-01..E-03`/`V-01..V-03` and an abbreviated one-line gate lacking scope-fence, honesty, commit, and conditional runner-retirement vs standalone `aw ipd finalize 58saq-qas76` clauses (`PR-003`). Fixed in place.

### Step R7

- Checked: cross-plan consistency across `58saq-qas76` and all three approved child plans (`97dup-pot89` -> `13nor-yaz62` -> `45qob-cuk24`), verifying dependency DAG acyclicity (`97dup-pot89`: none; `13nor-yaz62`: `executed:97dup-pot89`; `45qob-cuk24`: `executed:13nor-yaz62`; `58saq-qas76`: all three), requirement partition (`12com-duv52` R-01..R-04 in `97dup-pot89`, R-02/R-05/R-06 query+mutation + spec amendment in `13nor-yaz62`, R-05/R-06 runner/completion/docs + spec amendment + whole-Set parity in `45qob-cuk24`), deferred handoff (`17vin-nan46` depends on `executed:45qob-cuk24`), and child `IPD-Z603` size rationales.
- Found: `58saq-qas76` drifted from the post-review versions of `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24` (`E-04`/`V-04` vs `E-05`/`V-05`, `--new-date` on `group`/`rename`, `--history-date` on `specs set`/`set`, `search -p`, hidden `--arcive-state`, `partition`/`ipd board`/`index` carve-outs, `runner_shared.py` queue seam, runner `include_types=False` preserving `--type`, `aw agy exec --prompt`, `command_surface.py` `legacy_flags`, `CHANGELOG.md`, and `13nor-yaz62` `OQ-01` resolution) (`PR-001`, `PR-002`). All reconciled in place.

### Step S5

- Checked: `## Open questions`. All five open questions in backlog `46pir-taf44` were resolved by the maintainer on 2026-11-22, `13nor-yaz62` `OQ-01` (`--new-date`) was resolved by the maintainer on 2026-11-25, and all three children are already `Status: approved`. All four review findings (`PR-001..PR-004`) have `Overall:Low` remediation risk and are settled by the approved child plans. One reversible decision is recorded in `### Decisions` (`D-1`). No human question remains; lane outcome JSON records `{"questions": []}`.

### Pass 2

- Trigger: `Scope`, `E-01..E-03` expected outcomes, `## Child IPDs`, `## Completion criteria`, `## Cross-IPD validation`, `## Scope check`, `## Required tests / validation`, `## Open questions`, `V-01..V-03`, and `## Approval and execution gate` were updated during Round 1.
- Re-checked the complete revised `58saq-qas76` end to end: verified `IPD-S407` `CONFIRM <id6> REACHED executed` rows preserved verbatim, `3/3` E/V bijection, qualified `12com-duv52` citations, zero em/en dashes, refreshed `aw ipd coverage 58saq-qas76` passing, and clean `aw ipd lint --phase review-finalize --agent` (exit 0, 0 findings).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R7 / Stale `45qob-cuk24` item reference (`E-04`/`V-04` vs `E-05`/`V-05`) | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:80,94; .aw/records/plans/pending/20261122-selectors-03-45qob-cuk24-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md:105-113,209-212 | `58saq-qas76` attributed whole-Set cross-command parity and validation to `45qob-cuk24` (`E-04` / `V-04`), but during `45qob-cuk24`'s review `E-04`/`V-04` became completions and `legacy_flags`, while `E-05`/`V-05` owns the spec amendment, docs, `CHANGELOG.md`, parity tests, and whole-Set validation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Cross-IPD validation` and `## Required tests / validation` to cite `45qob-cuk24` (`E-05` / `V-05`) and aligned the parity command list and validation suite with `45qob-cuk24` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R7 / Child summaries, completion criteria, and open-question history drifted from approved children | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:6,51,56,61,68-76,90,98; approved child plans `97dup-pot89`, `13nor-yaz62`, `45qob-cuk24` | `58saq-qas76` predated the reviews of `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24` and omitted key shipped scope refinements: `13nor-yaz62`'s `dest_prefix`/`selector_records`, `--new-date` (`OQ-01` resolved 2026-11-25), `specs set --history-date`, `search -p`, hidden `--arcive-state`, `partition`/`ipd board`/`index` carve-outs, and `12com-duv52` E-10 amendment; `45qob-cuk24`'s `runner_shared.py` queue seam, runner `include_types=False` preserving `--type`, `aw agy exec --prompt`, `command_surface.py` `legacy_flags`, `CHANGELOG.md`, and `12com-duv52` E-05 amendment; `97dup-pot89`'s `attention_contract.py::ORDER_KEYS` comment sync; and the advisory `IPD-Z603` status of `13nor-yaz62` and `45qob-cuk24`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reconciled `Scope`, `E-01..E-03` expected outcomes, `## Child IPDs`, `## Completion criteria`, `## Scope check`, `## Open questions`, and `V-01..V-03` with all three approved children (`D-1`). Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 / Unqualified post-cutover spec citations and missing execution contract in gate | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:17,49-62,104-124 | `E-01..E-03` and `V-01..V-03` omitted qualified `12com-duv52 R-*`/`AC-*` citations (`SPEC-PLAN-TRACE`), and `## Approval and execution gate` contained only one sentence, omitting resolved-OQ, scope-fence (`--scope-reason`/`--scope-ack`), honesty, path-scoped commit/never-push, and conditional runner automatic retirement vs standalone `aw ipd finalize 58saq-qas76` clauses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `12com-duv52` citations across `E-01..E-03` and `V-01..V-03` and added the complete execution contract to `## Approval and execution gate`. Recommendation strength: very strong. |
| PR-004 | LOW | IN-SCOPE | P / Technical writing standard, code citation format, and Mermaid diagram sync | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:1-124; .aw/system/workflows/technical-writing/technical-writing.md | Informal bare symbol/file names (`selectors.SelectorSpec`, `attention.py`) lacked canonical `agent_workflows/<mod>.py::Symbol` anchors, and the Mermaid flowchart omitted `13nor-yaz62`'s `dest_prefix`/renames and `45qob-cuk24`'s `runner_shared` queue seam and `agy exec --prompt`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized `agent_workflows/<mod>.py::Symbol` citations, synchronized the Mermaid flowchart with the three approved children, and tightened prose with zero em or en dashes. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Scope`, `## Goal`, Mermaid flowchart | Pre-review summary of three children | Reconciled summary and Mermaid labels matching approved `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24` | PR-002, PR-004, technical writing standard requirement 12 |
| `E-01..E-03`, `## Child IPDs`, `## Completion criteria` | Informal symbol names, pre-review `13nor-yaz62`/`45qob-cuk24` descriptions, no qualified `12com-duv52` citations | Canonical `agent_workflows/<mod>.py::Symbol` citations, post-review child scope details, qualified `12com-duv52` R-01..R-06 and AC-01..AC-03 citations | PR-002, PR-003, PR-004 |
| `## Cross-IPD validation`, `## Required tests / validation` | Cited `45qob-cuk24` (`E-04` / `V-04`) and 4 bare commands | Cited `45qob-cuk24` (`E-05` / `V-05`) with exact parity commands and full validation suite (`pytest`, bare core `python3 -m pytest`, `mypy`, `aw specs check`, `aw attention --check`, `aw sanitize --agent`) | PR-001 |
| `## Scope check`, `## Open questions`, `V-01..V-03`, `## Approval and execution gate` | Omitted `13nor-yaz62` `OQ-01` resolution, `12com-duv52` `to-review` note, child `IPD-Z603` status, child V-item ranges, and execution contract | Recorded `13nor-yaz62` `OQ-01` resolution, `12com-duv52` amendment ownership, child `IPD-Z603` rationales, exact child V-item ranges (`V-01..V-04`, `V-01..V-10`, `V-01..V-05`), and full execution contract | PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `58saq-qas76` reconcile its pre-review text with the already-reviewed and approved children `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24`? | Update `58saq-qas76` in place to match all three approved children (`E-05`/`V-05` in `45qob-cuk24`, `--new-date`/`--history-date`/`search -p`/carve-outs in `13nor-yaz62`, `runner_shared` seam/`include_types=False`/`agy exec --prompt`/`legacy_flags` in `45qob-cuk24`) while preserving the three-child DAG and `IPD-S407` rows verbatim. | Leave `58saq-qas76` with pre-review summaries or reopen approved children (rejected: stale orchestrator text misleads future readers and `45qob-cuk24` `E-04`/`V-04` no longer owns whole-Set validation; all three children already passed review and human approval). | Approved child plans `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24`; `steps/r7-cross-plan.md`. | yes |

## Round 2

### Proofreading

Checked against `.aw/system/workflows/technical-writing/technical-writing.md` (all 12 requirements) on HEAD after `m0001` (`metadata_schema: 2`, spec `45xew-rij49`), commit `d2e6a99cb` (`_attach_delegated_subtrees`), and Round-2 re-reviews of all three Set `selectors` child plans (`97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`):

### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Scope`, `## Goal`, `## Scope check` | Hardcoded mutable `approved` status for `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24`; single 215-word run-on sentence in `## Scope` | Removed hardcoded `approved` claims (live status is `reviewed` awaiting human approval), split `## Scope` into a lead line plus per-child bullets, and added post-`m0001` child refinements (`record_git_root`, `metadata_schema: 2`-aware `selector_records`, schema-2 `--history-date` refusal, `aw specs note`, JSON-serializable `selector_filter`, `_is_status_position` + `_attach_delegated_subtrees`) | `PR-201`, `PR-202`, `PR-204`, Technical Writing Reqs 2 and 9 |
| `## Child IPDs`, `E-01..E-03`, Mermaid flowchart | Stated `45qob-cuk24` adds static runner completion flags in `completion.py`; omitted post-`m0001` child details and used legacy `Status: executed` | Reconciled `45qob-cuk24` to extending `_is_status_position` while relying on already-shipped `_attach_delegated_subtrees` (leaving `selectors.py` unmodified via `--scope-ack`), synchronized `97dup-pot89`/`13nor-yaz62`/`45qob-cuk24` details and Mermaid node, and updated to `status: executed` | `PR-201`, `PR-202`, `PR-203`, `PR-204` |
| `## Deferred / out of scope` | Attributed `aw validate` to `17vin-nan46` and said `17vin-nan46` itself depended on `executed:45qob-cuk24` | Noted `17vin-nan46`'s children `15vom-fum68` and `28fod-toq58` depend on `executed:45qob-cuk24`, aligned `cliverbs` verb spellings, and added open backlog carrier `51yuf-boh78` for deferred `aw validate` | `PR-202` |
| `V-01..V-03`, `## Approval and execution gate`, `## Scope check` | Used legacy pre-`m0001` `- Status: executed`, `- Status: approved`, and `- Scope-Paths:` bullets | Updated to metadata-v2 `status: executed` / `status: approved` (verified via `aw show <id6>` and front-matter mirror) and `scope_paths` (in `.aw/records/meta/58saq-qas76.jsonl`) | `PR-203` |

### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step T

- Checked: skipped per spec `34var-nim29` Section 5.1 (Order-00 orchestrator; `plan_role: orchestrator`, `--review-depth orchestrator`).

### Step R1

- Checked: `.aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md`, `.aw/records/meta/58saq-qas76.jsonl`, Round-2 `97dup-pot89` (`status: reviewed`, `readiness: go-pending-approval`, 6 `scope_paths`), Round-2 `13nor-yaz62` (`status: reviewed`, `readiness: go-pending-approval`, 22 `scope_paths`), Round-2 `45qob-cuk24` (`status: reviewed`, `readiness: go-pending-approval`, 19 `scope_paths`), spec `12com-duv52` (`status: to-review`), backlog `46pir-taf44` (`status: graduated`), sibling Set `cliverbs` orchestrator `17vin-nan46` (`status: to-review`) and its children `38xan-quv61`/`15vom-fum68`/`28fod-toq58`, open backlog `51yuf-boh78`, `agent_workflows/ipd_schema.py::ORCHESTRATOR_H2_ORDER:92-104`, and `aw ipd finalize --help`.
- Found: hardcoded stale `approved` status for children, contradicted `45qob-cuk24` static runner completion claim (`_attach_delegated_subtrees` already landed in `d2e6a99cb`), missing post-`m0001` child refinements, stale `17vin-nan46` dependency/deferred `aw validate` (`51yuf-boh78`) note, and legacy `- Status:` / `- Scope-Paths:` metadata wording -> `PR-201..PR-204`.

### Step R2

- Checked: `IPD-S407` (`E-01..E-03` `CONFIRM <id6> REACHED executed` rows preserved verbatim matching all three declared children 1:1), `IPD-S408` (`aw ipd coverage 58saq-qas76` passed both before and after edits, refreshing the coverage attestation in `.aw/records/meta/58saq-qas76.jsonl`), `3/3` E/V bijection, `item_dependencies` (`executed:97dup-pot89`, `executed:45qob-cuk24`, `executed:13nor-yaz62`), `scope_paths` (orchestrator file only), durable carriers `- Carrier: 17vin-nan46, 51yuf-boh78`, qualified `12com-duv52` spec citations, `aw ipd finalize` `--apply` flag verification, and metadata-v2 execution contract wording -> `PR-203`.

### Step R7

- Checked: cross-plan consistency across the entire Set `selectors` (`58saq-qas76` -> `97dup-pot89` -> `13nor-yaz62` -> `45qob-cuk24`), verifying acyclic DAG (`97dup-pot89`: none; `13nor-yaz62`: `executed:97dup-pot89`; `45qob-cuk24`: `executed:13nor-yaz62`; `58saq-qas76`: all three), requirement partition (`12com-duv52` R-01..R-04 in `97dup-pot89`, R-02/R-05/R-06 query+mutation + `aw specs note` amendment in `13nor-yaz62`, R-05/R-06 runner/completion/docs + `aw specs note` amendment + whole-Set parity in `45qob-cuk24`), shared interfaces (`include_types`, `dest_prefix`, `metadata_schema: 2`-aware `selector_records`, `SelectorSpec.is_empty`), and downstream Set `cliverbs` handoff (`15vom-fum68` and `28fod-toq58` depend on `executed:45qob-cuk24`; `aw validate` deferred to `51yuf-boh78`). Reconciled all Round-2 drift in place -> `PR-201`, `PR-202`.

### Step S5

- Checked: `## Open questions`. All five open questions in `46pir-taf44` (2026-11-22) and `13nor-yaz62` `OQ-01` (`--new-date`, 2026-11-25) remain resolved by the maintainer; all four Round-2 findings (`PR-201..PR-204`) have `Overall:Low` remediation risk and were fixed directly from verified repository records. One reversible decision is recorded (`D-1`). Zero human questions remain; lane outcome JSON records `{"questions": []}`.

### Pass 2

- Checked: re-read the complete revised `58saq-qas76` end to end (`Concern`, `Scope`, `Goal` + Mermaid flowchart, `E-01..E-03`, `## Child IPDs`, `## Completion criteria`, `## Cross-IPD validation`, `## Deferred / out of scope`, `## Scope check`, `## Required tests / validation`, `## Open questions`, `V-01..V-03`, `## Approval and execution gate`). Verified `IPD-S407` rows preserved verbatim, `3/3` E/V bijection, qualified `12com-duv52` citations, zero em/en dashes, refreshed `aw ipd coverage 58saq-qas76` passing (`Orchestrator 58saq-qas76 is ready for review.`), and clean `aw ipd lint --phase review-finalize --agent` (exit 0, 0 findings).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R1 / R7 / Stale child approval claims and contradicted `45qob-cuk24` completion mechanism | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:16,20,56,76; .aw/records/meta/97dup-pot89.jsonl; .aw/records/meta/13nor-yaz62.jsonl; .aw/records/meta/45qob-cuk24.jsonl; .aw/records/plans/pending/20261122-selectors-03-45qob-cuk24-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md:16,79-85,108,119 | `58saq-qas76` hardcoded mutable `approved` status for `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24` (all three are currently `status: reviewed` after the 2026-12-04 sweep), and `## Child IPDs` stated that `45qob-cuk24` adds static runner completion flags in `completion.py`, contradicting Round-2 `45qob-cuk24` `E-04` (which relies on already-shipped `_attach_delegated_subtrees` from `d2e6a99cb`, leaves `selectors.py` unmodified via `--scope-ack`, and extends `_is_status_position`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed hardcoded `approved` status claims from `## Scope`, `## Goal`, and `## Scope check`, and reconciled `## Scope`, `E-03`, and `## Child IPDs` with Round-2 `45qob-cuk24` `E-04` (`D-1`). Recommendation strength: very strong. |
| PR-202 | MEDIUM | IN-SCOPE | R7 / Post-m0001 child refinements and `cliverbs` carrier alignment | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:37,42,47,54-56,70; Round-2 child plans `97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`; .aw/records/plans/pending/20261122-cliverbs-00-17vin-nan46-orchestrate-verb-first-top-level-cli-commands-and-unified-aw.ipd.md:12,16; .aw/records/meta/15vom-fum68.jsonl; .aw/records/meta/28fod-toq58.jsonl; .aw/records/meta/51yuf-boh78.jsonl | `58saq-qas76` omitted Round-2 `metadata_schema: 2` refinements across `97dup-pot89` (`record_git_root`, `include_types`), `13nor-yaz62` (`metadata_schema: 2`-aware `selector_records`, schema-2 `--history-date` refusal, `aw specs note`, `test_cutover_log_cli_creators_and_find.py` + `test_record_builder_slow.py`), and `45qob-cuk24` (JSON-serializable `selector_filter`, `aw specs note`), and `## Deferred / out of scope` attributed `aw validate` to `17vin-nan46` instead of `51yuf-boh78` and implied `17vin-nan46` itself depended on `executed:45qob-cuk24` rather than its children `15vom-fum68` and `28fod-toq58`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Synchronized `## Scope`, `E-01..E-03`, `## Child IPDs`, `## Scope check`, and `## Deferred / out of scope` (`- Carrier: 17vin-nan46, 51yuf-boh78`) with Round-2 children and Set `cliverbs` (`D-1`). Recommendation strength: strong. |
| PR-203 | MEDIUM | IN-SCOPE | R2 / Legacy pre-m0001 metadata syntax in checklist, validation, and gate | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:37,42,47,76,91,96,101,110,112,114 | `E-01..E-03`, `V-01..V-03`, `## Scope check`, and `## Approval and execution gate` used legacy pre-`m0001` `- Status: executed`, `- Status: approved`, and `- Scope-Paths:` bullet syntax instead of post-`m0001` metadata-v2 (`status: executed`/`approved` verified via `aw show <id6>` and front-matter mirror; `scope_paths` in `.aw/records/meta/58saq-qas76.jsonl`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01..E-03`, `V-01..V-03`, `## Scope check`, and `## Approval and execution gate` to post-`m0001` metadata-v2 terminology. Recommendation strength: strong. |
| PR-204 | LOW | IN-SCOPE | P / Technical Writing Reqs 2 & 9 and Mermaid diagram sync | .aw/records/plans/pending/20261122-selectors-00-58saq-qas76-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:16,22-27; .aw/system/workflows/technical-writing/technical-writing.md | `## Scope` packed all three child summaries into a single 215-word run-on sentence (Technical Writing Reqs 2 and 9), and the Mermaid flowchart node for `45qob-cuk24` still referenced generic completions rather than `_is_status_position`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Restructured `## Scope` into a concise lead sentence plus three per-child bullets and synchronized the Mermaid flowchart labels with zero em or en dashes. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `58saq-qas76` reconcile its Round-1 summaries against Round-2 `97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`, and `17vin-nan46` after `m0001` and `d2e6a99cb`? | Update `58saq-qas76` in place to match all three Round-2 `reviewed` children, remove hardcoded `approved` status claims, cite `_is_status_position`/`_attach_delegated_subtrees` for `45qob-cuk24`, add carrier `51yuf-boh78` alongside `17vin-nan46`, and refresh `aw ipd coverage 58saq-qas76` while keeping the three `IPD-S407` rows verbatim. | Leave Round-1 prose unchanged (rejected: actively contradicts `45qob-cuk24` `E-04` and misstates live child approval status and `metadata_schema: 2` metadata syntax). | Round-2 child plans `97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`; sibling `17vin-nan46`; backlog `51yuf-boh78`; `steps/r7-cross-plan.md`; `steps/r2-executability.md`. | yes |

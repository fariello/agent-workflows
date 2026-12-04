---
subject: 3xwbvs
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/3xwbvs.jsonl; use aw show 3xwbvs; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 3xwbvs

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261127T062613Z-2263911`). The target Order-00 orchestrator plan `.aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings), and `aw ipd coverage 3xwbvs` returned `Orchestrator 3xwbvs is ready for review.` (exit 0). Because `3xwbvs` is an Order-00 orchestrator (`- Kind: orchestrator`), Check T was skipped per spec `k3yx72` Section 5.1 (`- Review-Depth: orchestrator`), and the review ran Checks P, R1, R2 (`IPD-S407`, `IPD-S408`), R7 (cross-plan consistency across the full Set `selectors`), S5, S6, and S7. It examined `3xwbvs`, all three approved Set `selectors` child plans (`bzsoai`, `mnlaoa`, `e36q6r`), backlog item `1iojci`, spec `ogd2nv`, and dependent Set `cliverbs` orchestrator `lmlji2`. It found three `MEDIUM` and one `LOW` findings (`PR-001..PR-004`), all `Overall:Low` remediation risk and all fixed in place. No production code or test code was modified.

### Step T

- Checked: skipped per spec `k3yx72` Section 5.1 (Order-00 orchestrator; `- Kind: orchestrator`, `- Review-Depth: orchestrator`).

### Step R1

- Checked: `.aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md`, Order 01 `bzsoai` (`Status: approved`, `Readiness: go-pending-approval`), Order 02 `mnlaoa` (`Status: approved`, `Readiness: go-pending-approval`), Order 03 `e36q6r` (`Status: approved`, `Readiness: go-pending-approval`), backlog `1iojci` (`Status: graduated`), spec `ogd2nv` (`Status: to-review`), and dependent Set `cliverbs` orchestrator `lmlji2`.
- Found: `3xwbvs` cited `e36q6r` (`E-04` / `V-04`) for whole-Set cross-command parity and validation, which moved to `e36q6r` (`E-05` / `V-05`) during `e36q6r`'s review (`PR-001`); child summaries and completion criteria omitted post-review scope refinements across `bzsoai`, `mnlaoa`, and `e36q6r` (`PR-002`); `E-*`/`V-*` items lacked qualified `ogd2nv R-*`/`AC-*` citations and the gate lacked the execution contract (`PR-003`).

### Step R2

- Checked: `IPD-S407` (`E-01..E-03` `CONFIRM <id6> REACHED executed` rows match all three declared children 1:1), `IPD-S408` (`aw ipd coverage 3xwbvs` verified ready for review before and after edits with refreshed fingerprint), `3/3` E/V bijection (`- Highest E allocated: 03`), `- Item-Dependencies: executed:bzsoai, executed:mnlaoa, executed:e36q6r`, `- Scope-Paths:` (orchestrator file only), durable carrier `- Carrier: lmlji2` in `## Deferred / out of scope`, post-cutover qualified `ogd2nv` spec citations, and `## Approval and execution gate` execution contract.
- Found: missing qualified `ogd2nv` citations in `E-01..E-03`/`V-01..V-03` and an abbreviated one-line gate lacking scope-fence, honesty, commit, and conditional runner-retirement vs standalone `aw ipd finalize 3xwbvs` clauses (`PR-003`). Fixed in place.

### Step R7

- Checked: cross-plan consistency across `3xwbvs` and all three approved child plans (`bzsoai` -> `mnlaoa` -> `e36q6r`), verifying dependency DAG acyclicity (`bzsoai`: none; `mnlaoa`: `executed:bzsoai`; `e36q6r`: `executed:mnlaoa`; `3xwbvs`: all three), requirement partition (`ogd2nv` R-01..R-04 in `bzsoai`, R-02/R-05/R-06 query+mutation + spec amendment in `mnlaoa`, R-05/R-06 runner/completion/docs + spec amendment + whole-Set parity in `e36q6r`), deferred handoff (`lmlji2` depends on `executed:e36q6r`), and child `IPD-Z603` size rationales.
- Found: `3xwbvs` drifted from the post-review versions of `bzsoai`, `mnlaoa`, and `e36q6r` (`E-04`/`V-04` vs `E-05`/`V-05`, `--new-date` on `group`/`rename`, `--history-date` on `specs set`/`set`, `search -p`, hidden `--arcive-state`, `partition`/`ipd board`/`index` carve-outs, `runner_shared.py` queue seam, runner `include_types=False` preserving `--type`, `aw agy exec --prompt`, `command_surface.py` `legacy_flags`, `CHANGELOG.md`, and `mnlaoa` `OQ-01` resolution) (`PR-001`, `PR-002`). All reconciled in place.

### Step S5

- Checked: `## Open questions`. All five open questions in backlog `1iojci` were resolved by the maintainer on 2026-11-22, `mnlaoa` `OQ-01` (`--new-date`) was resolved by the maintainer on 2026-11-25, and all three children are already `Status: approved`. All four review findings (`PR-001..PR-004`) have `Overall:Low` remediation risk and are settled by the approved child plans. One reversible decision is recorded in `### Decisions` (`D-1`). No human question remains; lane outcome JSON records `{"questions": []}`.

### Pass 2

- Trigger: `Scope`, `E-01..E-03` expected outcomes, `## Child IPDs`, `## Completion criteria`, `## Cross-IPD validation`, `## Scope check`, `## Required tests / validation`, `## Open questions`, `V-01..V-03`, and `## Approval and execution gate` were updated during Round 1.
- Re-checked the complete revised `3xwbvs` end to end: verified `IPD-S407` `CONFIRM <id6> REACHED executed` rows preserved verbatim, `3/3` E/V bijection, qualified `ogd2nv` citations, zero em/en dashes, refreshed `aw ipd coverage 3xwbvs` passing, and clean `aw ipd lint --phase review-finalize --agent` (exit 0, 0 findings).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R7 / Stale `e36q6r` item reference (`E-04`/`V-04` vs `E-05`/`V-05`) | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:80,94; .aw/records/plans/pending/20261122-selectors-03-e36q6r-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md:105-113,209-212 | `3xwbvs` attributed whole-Set cross-command parity and validation to `e36q6r` (`E-04` / `V-04`), but during `e36q6r`'s review `E-04`/`V-04` became completions and `legacy_flags`, while `E-05`/`V-05` owns the spec amendment, docs, `CHANGELOG.md`, parity tests, and whole-Set validation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Cross-IPD validation` and `## Required tests / validation` to cite `e36q6r` (`E-05` / `V-05`) and aligned the parity command list and validation suite with `e36q6r` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R7 / Child summaries, completion criteria, and open-question history drifted from approved children | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:6,51,56,61,68-76,90,98; approved child plans `bzsoai`, `mnlaoa`, `e36q6r` | `3xwbvs` predated the reviews of `bzsoai`, `mnlaoa`, and `e36q6r` and omitted key shipped scope refinements: `mnlaoa`'s `dest_prefix`/`selector_records`, `--new-date` (`OQ-01` resolved 2026-11-25), `specs set --history-date`, `search -p`, hidden `--arcive-state`, `partition`/`ipd board`/`index` carve-outs, and `ogd2nv` E-10 amendment; `e36q6r`'s `runner_shared.py` queue seam, runner `include_types=False` preserving `--type`, `aw agy exec --prompt`, `command_surface.py` `legacy_flags`, `CHANGELOG.md`, and `ogd2nv` E-05 amendment; `bzsoai`'s `attention_contract.py::ORDER_KEYS` comment sync; and the advisory `IPD-Z603` status of `mnlaoa` and `e36q6r`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reconciled `Scope`, `E-01..E-03` expected outcomes, `## Child IPDs`, `## Completion criteria`, `## Scope check`, `## Open questions`, and `V-01..V-03` with all three approved children (`D-1`). Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 / Unqualified post-cutover spec citations and missing execution contract in gate | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:17,49-62,104-124 | `E-01..E-03` and `V-01..V-03` omitted qualified `ogd2nv R-*`/`AC-*` citations (`SPEC-PLAN-TRACE`), and `## Approval and execution gate` contained only one sentence, omitting resolved-OQ, scope-fence (`--scope-reason`/`--scope-ack`), honesty, path-scoped commit/never-push, and conditional runner automatic retirement vs standalone `aw ipd finalize 3xwbvs` clauses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `ogd2nv` citations across `E-01..E-03` and `V-01..V-03` and added the complete execution contract to `## Approval and execution gate`. Recommendation strength: very strong. |
| PR-004 | LOW | IN-SCOPE | P / Technical writing standard, code citation format, and Mermaid diagram sync | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:1-124; .aw/system/workflows/technical-writing/technical-writing.md | Informal bare symbol/file names (`selectors.SelectorSpec`, `attention.py`) lacked canonical `agent_workflows/<mod>.py::Symbol` anchors, and the Mermaid flowchart omitted `mnlaoa`'s `dest_prefix`/renames and `e36q6r`'s `runner_shared` queue seam and `agy exec --prompt`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized `agent_workflows/<mod>.py::Symbol` citations, synchronized the Mermaid flowchart with the three approved children, and tightened prose with zero em or en dashes. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Scope`, `## Goal`, Mermaid flowchart | Pre-review summary of three children | Reconciled summary and Mermaid labels matching approved `bzsoai`, `mnlaoa`, and `e36q6r` | PR-002, PR-004, technical writing standard requirement 12 |
| `E-01..E-03`, `## Child IPDs`, `## Completion criteria` | Informal symbol names, pre-review `mnlaoa`/`e36q6r` descriptions, no qualified `ogd2nv` citations | Canonical `agent_workflows/<mod>.py::Symbol` citations, post-review child scope details, qualified `ogd2nv` R-01..R-06 and AC-01..AC-03 citations | PR-002, PR-003, PR-004 |
| `## Cross-IPD validation`, `## Required tests / validation` | Cited `e36q6r` (`E-04` / `V-04`) and 4 bare commands | Cited `e36q6r` (`E-05` / `V-05`) with exact parity commands and full validation suite (`pytest`, bare core `python3 -m pytest`, `mypy`, `aw specs check`, `aw attention --check`, `aw sanitize --agent`) | PR-001 |
| `## Scope check`, `## Open questions`, `V-01..V-03`, `## Approval and execution gate` | Omitted `mnlaoa` `OQ-01` resolution, `ogd2nv` `to-review` note, child `IPD-Z603` status, child V-item ranges, and execution contract | Recorded `mnlaoa` `OQ-01` resolution, `ogd2nv` amendment ownership, child `IPD-Z603` rationales, exact child V-item ranges (`V-01..V-04`, `V-01..V-10`, `V-01..V-05`), and full execution contract | PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `3xwbvs` reconcile its pre-review text with the already-reviewed and approved children `bzsoai`, `mnlaoa`, and `e36q6r`? | Update `3xwbvs` in place to match all three approved children (`E-05`/`V-05` in `e36q6r`, `--new-date`/`--history-date`/`search -p`/carve-outs in `mnlaoa`, `runner_shared` seam/`include_types=False`/`agy exec --prompt`/`legacy_flags` in `e36q6r`) while preserving the three-child DAG and `IPD-S407` rows verbatim. | Leave `3xwbvs` with pre-review summaries or reopen approved children (rejected: stale orchestrator text misleads future readers and `e36q6r` `E-04`/`V-04` no longer owns whole-Set validation; all three children already passed review and human approval). | Approved child plans `bzsoai`, `mnlaoa`, and `e36q6r`; `steps/r7-cross-plan.md`. | yes |

## Round 2

### Proofreading

Checked against `.aw/system/workflows/technical-writing/technical-writing.md` (all 12 requirements) on HEAD after `m0001` (`metadata_schema: 2`, spec `4sd62s`), commit `d2e6a99cb` (`_attach_delegated_subtrees`), and Round-2 re-reviews of all three Set `selectors` child plans (`bzsoai`, `mnlaoa`, `e36q6r`):

### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Scope`, `## Goal`, `## Scope check` | Hardcoded mutable `approved` status for `bzsoai`, `mnlaoa`, and `e36q6r`; single 215-word run-on sentence in `## Scope` | Removed hardcoded `approved` claims (live status is `reviewed` awaiting human approval), split `## Scope` into a lead line plus per-child bullets, and added post-`m0001` child refinements (`record_git_root`, `metadata_schema: 2`-aware `selector_records`, schema-2 `--history-date` refusal, `aw specs note`, JSON-serializable `selector_filter`, `_is_status_position` + `_attach_delegated_subtrees`) | `PR-201`, `PR-202`, `PR-204`, Technical Writing Reqs 2 and 9 |
| `## Child IPDs`, `E-01..E-03`, Mermaid flowchart | Stated `e36q6r` adds static runner completion flags in `completion.py`; omitted post-`m0001` child details and used legacy `Status: executed` | Reconciled `e36q6r` to extending `_is_status_position` while relying on already-shipped `_attach_delegated_subtrees` (leaving `selectors.py` unmodified via `--scope-ack`), synchronized `bzsoai`/`mnlaoa`/`e36q6r` details and Mermaid node, and updated to `status: executed` | `PR-201`, `PR-202`, `PR-203`, `PR-204` |
| `## Deferred / out of scope` | Attributed `aw validate` to `lmlji2` and said `lmlji2` itself depended on `executed:e36q6r` | Noted `lmlji2`'s children `p06t7i` and `xocj8i` depend on `executed:e36q6r`, aligned `cliverbs` verb spellings, and added open backlog carrier `2hssxe` for deferred `aw validate` | `PR-202` |
| `V-01..V-03`, `## Approval and execution gate`, `## Scope check` | Used legacy pre-`m0001` `- Status: executed`, `- Status: approved`, and `- Scope-Paths:` bullets | Updated to metadata-v2 `status: executed` / `status: approved` (verified via `aw show <id6>` and front-matter mirror) and `scope_paths` (in `.aw/records/meta/3xwbvs.jsonl`) | `PR-203` |

### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step T

- Checked: skipped per spec `k3yx72` Section 5.1 (Order-00 orchestrator; `plan_role: orchestrator`, `--review-depth orchestrator`).

### Step R1

- Checked: `.aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md`, `.aw/records/meta/3xwbvs.jsonl`, Round-2 `bzsoai` (`status: reviewed`, `readiness: go-pending-approval`, 6 `scope_paths`), Round-2 `mnlaoa` (`status: reviewed`, `readiness: go-pending-approval`, 22 `scope_paths`), Round-2 `e36q6r` (`status: reviewed`, `readiness: go-pending-approval`, 19 `scope_paths`), spec `ogd2nv` (`status: to-review`), backlog `1iojci` (`status: graduated`), sibling Set `cliverbs` orchestrator `lmlji2` (`status: to-review`) and its children `m7jcis`/`p06t7i`/`xocj8i`, open backlog `2hssxe`, `agent_workflows/ipd_schema.py::ORCHESTRATOR_H2_ORDER:92-104`, and `aw ipd finalize --help`.
- Found: hardcoded stale `approved` status for children, contradicted `e36q6r` static runner completion claim (`_attach_delegated_subtrees` already landed in `d2e6a99cb`), missing post-`m0001` child refinements, stale `lmlji2` dependency/deferred `aw validate` (`2hssxe`) note, and legacy `- Status:` / `- Scope-Paths:` metadata wording -> `PR-201..PR-204`.

### Step R2

- Checked: `IPD-S407` (`E-01..E-03` `CONFIRM <id6> REACHED executed` rows preserved verbatim matching all three declared children 1:1), `IPD-S408` (`aw ipd coverage 3xwbvs` passed both before and after edits, refreshing the coverage attestation in `.aw/records/meta/3xwbvs.jsonl`), `3/3` E/V bijection, `item_dependencies` (`executed:bzsoai`, `executed:e36q6r`, `executed:mnlaoa`), `scope_paths` (orchestrator file only), durable carriers `- Carrier: lmlji2, 2hssxe`, qualified `ogd2nv` spec citations, `aw ipd finalize` `--apply` flag verification, and metadata-v2 execution contract wording -> `PR-203`.

### Step R7

- Checked: cross-plan consistency across the entire Set `selectors` (`3xwbvs` -> `bzsoai` -> `mnlaoa` -> `e36q6r`), verifying acyclic DAG (`bzsoai`: none; `mnlaoa`: `executed:bzsoai`; `e36q6r`: `executed:mnlaoa`; `3xwbvs`: all three), requirement partition (`ogd2nv` R-01..R-04 in `bzsoai`, R-02/R-05/R-06 query+mutation + `aw specs note` amendment in `mnlaoa`, R-05/R-06 runner/completion/docs + `aw specs note` amendment + whole-Set parity in `e36q6r`), shared interfaces (`include_types`, `dest_prefix`, `metadata_schema: 2`-aware `selector_records`, `SelectorSpec.is_empty`), and downstream Set `cliverbs` handoff (`p06t7i` and `xocj8i` depend on `executed:e36q6r`; `aw validate` deferred to `2hssxe`). Reconciled all Round-2 drift in place -> `PR-201`, `PR-202`.

### Step S5

- Checked: `## Open questions`. All five open questions in `1iojci` (2026-11-22) and `mnlaoa` `OQ-01` (`--new-date`, 2026-11-25) remain resolved by the maintainer; all four Round-2 findings (`PR-201..PR-204`) have `Overall:Low` remediation risk and were fixed directly from verified repository records. One reversible decision is recorded (`D-1`). Zero human questions remain; lane outcome JSON records `{"questions": []}`.

### Pass 2

- Checked: re-read the complete revised `3xwbvs` end to end (`Concern`, `Scope`, `Goal` + Mermaid flowchart, `E-01..E-03`, `## Child IPDs`, `## Completion criteria`, `## Cross-IPD validation`, `## Deferred / out of scope`, `## Scope check`, `## Required tests / validation`, `## Open questions`, `V-01..V-03`, `## Approval and execution gate`). Verified `IPD-S407` rows preserved verbatim, `3/3` E/V bijection, qualified `ogd2nv` citations, zero em/en dashes, refreshed `aw ipd coverage 3xwbvs` passing (`Orchestrator 3xwbvs is ready for review.`), and clean `aw ipd lint --phase review-finalize --agent` (exit 0, 0 findings).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R1 / R7 / Stale child approval claims and contradicted `e36q6r` completion mechanism | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:16,20,56,76; .aw/records/meta/bzsoai.jsonl; .aw/records/meta/mnlaoa.jsonl; .aw/records/meta/e36q6r.jsonl; .aw/records/plans/pending/20261122-selectors-03-e36q6r-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md:16,79-85,108,119 | `3xwbvs` hardcoded mutable `approved` status for `bzsoai`, `mnlaoa`, and `e36q6r` (all three are currently `status: reviewed` after the 2026-12-04 sweep), and `## Child IPDs` stated that `e36q6r` adds static runner completion flags in `completion.py`, contradicting Round-2 `e36q6r` `E-04` (which relies on already-shipped `_attach_delegated_subtrees` from `d2e6a99cb`, leaves `selectors.py` unmodified via `--scope-ack`, and extends `_is_status_position`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed hardcoded `approved` status claims from `## Scope`, `## Goal`, and `## Scope check`, and reconciled `## Scope`, `E-03`, and `## Child IPDs` with Round-2 `e36q6r` `E-04` (`D-1`). Recommendation strength: very strong. |
| PR-202 | MEDIUM | IN-SCOPE | R7 / Post-m0001 child refinements and `cliverbs` carrier alignment | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:37,42,47,54-56,70; Round-2 child plans `bzsoai`, `mnlaoa`, `e36q6r`; .aw/records/plans/pending/20261122-cliverbs-00-lmlji2-orchestrate-verb-first-top-level-cli-commands-and-unified-aw.ipd.md:12,16; .aw/records/meta/p06t7i.jsonl; .aw/records/meta/xocj8i.jsonl; .aw/records/meta/2hssxe.jsonl | `3xwbvs` omitted Round-2 `metadata_schema: 2` refinements across `bzsoai` (`record_git_root`, `include_types`), `mnlaoa` (`metadata_schema: 2`-aware `selector_records`, schema-2 `--history-date` refusal, `aw specs note`, `test_cutover_log_cli_creators_and_find.py` + `test_record_builder_slow.py`), and `e36q6r` (JSON-serializable `selector_filter`, `aw specs note`), and `## Deferred / out of scope` attributed `aw validate` to `lmlji2` instead of `2hssxe` and implied `lmlji2` itself depended on `executed:e36q6r` rather than its children `p06t7i` and `xocj8i`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Synchronized `## Scope`, `E-01..E-03`, `## Child IPDs`, `## Scope check`, and `## Deferred / out of scope` (`- Carrier: lmlji2, 2hssxe`) with Round-2 children and Set `cliverbs` (`D-1`). Recommendation strength: strong. |
| PR-203 | MEDIUM | IN-SCOPE | R2 / Legacy pre-m0001 metadata syntax in checklist, validation, and gate | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:37,42,47,76,91,96,101,110,112,114 | `E-01..E-03`, `V-01..V-03`, `## Scope check`, and `## Approval and execution gate` used legacy pre-`m0001` `- Status: executed`, `- Status: approved`, and `- Scope-Paths:` bullet syntax instead of post-`m0001` metadata-v2 (`status: executed`/`approved` verified via `aw show <id6>` and front-matter mirror; `scope_paths` in `.aw/records/meta/3xwbvs.jsonl`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01..E-03`, `V-01..V-03`, `## Scope check`, and `## Approval and execution gate` to post-`m0001` metadata-v2 terminology. Recommendation strength: strong. |
| PR-204 | LOW | IN-SCOPE | P / Technical Writing Reqs 2 & 9 and Mermaid diagram sync | .aw/records/plans/pending/20261122-selectors-00-3xwbvs-orchestrate-normalized-artifact-selector-flags-across-all-aw.ipd.md:16,22-27; .aw/system/workflows/technical-writing/technical-writing.md | `## Scope` packed all three child summaries into a single 215-word run-on sentence (Technical Writing Reqs 2 and 9), and the Mermaid flowchart node for `e36q6r` still referenced generic completions rather than `_is_status_position`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Restructured `## Scope` into a concise lead sentence plus three per-child bullets and synchronized the Mermaid flowchart labels with zero em or en dashes. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `3xwbvs` reconcile its Round-1 summaries against Round-2 `bzsoai`, `mnlaoa`, `e36q6r`, and `lmlji2` after `m0001` and `d2e6a99cb`? | Update `3xwbvs` in place to match all three Round-2 `reviewed` children, remove hardcoded `approved` status claims, cite `_is_status_position`/`_attach_delegated_subtrees` for `e36q6r`, add carrier `2hssxe` alongside `lmlji2`, and refresh `aw ipd coverage 3xwbvs` while keeping the three `IPD-S407` rows verbatim. | Leave Round-1 prose unchanged (rejected: actively contradicts `e36q6r` `E-04` and misstates live child approval status and `metadata_schema: 2` metadata syntax). | Round-2 child plans `bzsoai`, `mnlaoa`, `e36q6r`; sibling `lmlji2`; backlog `2hssxe`; `steps/r7-cross-plan.md`; `steps/r2-executability.md`. | yes |

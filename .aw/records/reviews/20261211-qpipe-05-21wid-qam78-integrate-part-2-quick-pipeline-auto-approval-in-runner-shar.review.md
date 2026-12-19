---
subject: 21wid-qam78
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/21wid-qam78.jsonl; use `aw show 21wid-qam78`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 21wid-qam78

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Referred to `OQ-05` as awaiting confirmation and omitted `agent_workflows/config.py` | Cites the 2026-12-12 `OQ-05` Option (a) resolution (`e3ebb605d`), names `agent_workflows/config.py`, and notes unchanged `--full-auto` behavior | Removes stale precondition and syncs scope (`PR-002`, `PR-004`) |
| `E-01` | Read `state` implicitly and called `evaluate_plan_admission` with no `open_questions`; cited `aw reviews record` only | Adds `config.quickpipe_auto_approve_without_full_auto` (`QUICKPIPE_AUTO_APPROVE_KEY`); loads post-cutover metadata via `artifact_meta.read` and unified open questions via `open_questions.unified_open_questions(..., artifact_id=id6)`; cites `aw meta log-review` / `aw reviews record` | Prevents missing `format: v2` blocking open questions (`PR-001`), centralizes config parsing (`PR-002`), and fixes post-cutover state lookup (`PR-004`, `PR-005`) |
| `E-02` | Called `set_plan_approved` with `--full-auto` actor/message, named `initialize_run_core`, left `OQ-01` open-ended, and set `NEEDS_INPUT_KEY` on every non-`--full-auto` review | Adds `QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE` and optional `actor` on `set_plan_approved` (preserving `--full-auto` constants and `AUTOMATED_TRANSITION_INVENTORY`); targets `_initialize_run_core_once` and `execute_item_core` (`disposition == "reviewed"`, `not item.get("rereview")`); restricts `NEEDS_INPUT_KEY` + `ipd-auto-approve-refused` to `lifecycle_policy` refusals matching `39jox-yih87` | Honest provenance, anti-regression on non-quick reviews, and `39jox-yih87` parity (`PR-003`) |
| `E-04`, `## Findings`, `## Proposed changes`, Mermaid diagram, `## Scope check`, `## Required tests / validation`, `V-01`, `V-02`, `V-04` | Omitted `config.py`, `format: v2` open-question test, `--full-auto` unchanged test, and `--full-auto` diagram branch | Adds `config.py`, `F-04`, `--full-auto` diagram branch, and tests for config fail-closed behavior, `v2` questions, unchanged `--full-auto`, `ipd-auto-approve-refused`, and `AC-05` non-approval | Complete E/V parity and diagram-text consistency (`PR-001`, `PR-002`, `PR-005`) |
| `## Approval and execution gate` | Described `OQ-01` as "unconfirmed" and unconditionally instructed `aw ipd begin` / `aw ipd finalize` | States `OQ-01` resolved 2026-12-12 (Option (a)), updates `scope_paths` to include `agent_workflows/config.py`, and adds conditional managed-runner (`C-8`) versus standalone finalize ownership | S7 gate contract and resolved `OQ-01` accuracy (`PR-002`, `PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | very strong |

### Step T

1. Yes. It adds a new `.aw/config/project.json` key (`quickpipe.auto_approve_without_full_auto`, default `False`), a new public predicate (`quick_pipeline.qualifies_for_quick_auto_approval`), a new runner auto-approval branch without `--full-auto`, and updates `docs/artifact-lifecycles.md`.
2. No. It touches none of the seven guarded private-data, commit, worktree-isolation, merge-to-main, or sandbox modules.
3. No. Four E-items in one task group spanning three Python modules (`config.py`, `quick_pipeline.py`, `runner_shared.py`), one documentation file, and one new test file.
4. Yes. `scope_paths` (updated via `aw ipd set to-review 21wid-qam78` to add `agent_workflows/config.py`) declares all five files modified.
5. Yes. A bug in qualification or opt-in parsing could auto-approve a plan that failed Section 3.2 admission, carried an unresolved `format: v2` blocking question, was rated `standard`, or belonged to a repository that did not opt in.
- Selected tier: `standard` (matches the plan's own size assessment).

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261211-qpipe-05-21wid-qam78-integrate-part-2-quick-pipeline-auto-approval-in-runner-shar.ipd.md`, `.aw/records/meta/21wid-qam78.jsonl`, commit `e3ebb605d` (2026-12-12 maintainer `OQ-05` Option (a) resolution), `.aw/records/specs/implementing/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md` (Section 5.2, `OQ-05`, `R-03`..`R-10`, `AC-04`..`AC-07`), `agent_workflows/quick_pipeline.py::evaluate_plan_admission` (falls back to legacy-only `plan_readiness.has_unresolved_blocking_question` when `open_questions=None`), `agent_workflows/config.py::QUICKPIPE_CONFIG_KEY`, `QUICKPIPE_EXCLUDED_PATHS_KEY`, `quickpipe_excluded_paths`, `agent_workflows/plan_readiness.py::is_plan_review_approved`, `agent_workflows/artifact_meta.py` (`current_fields["review_depth"] = rdepth`), `agent_workflows/runner_shared.py::FULL_AUTO_APPROVAL_MESSAGE`, `set_plan_approved`, `_initialize_run_core_once` (queue-build `full_auto` site), `execute_item_core` (post-review `full_auto` site and `NEEDS_INPUT_KEY` spec-only branch), `agent_workflows/lifecycle_policy.py::AUTOMATED_TRANSITION_INVENTORY` (`full_auto.set_plan_approved`), `agent_workflows/attention_contract.py::actor_refusal` (verified `"aw oc run quick-pipeline"` and `"aw agy run quick-pipeline"` return `None`), `docs/artifact-lifecycles.md`, executed plans `53kuj-pem47`, `90bof-xow27`, `39zuj-qah75`, and pending approved plans `39jox-yih87` and `54rus-hug83` (Set `lifepol`).
- Every cited symbol and record resolved; missing `config.py` scope, `v2` open-question wiring, and `39jox-yih87` / provenance alignment gaps were fixed in `PR-001` through `PR-005`.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` to `V-01`..`V-04`, 1:1), `item_dependencies` (`executed:39zuj-qah75, executed:53kuj-pem47, executed:54rus-hug83, executed:90bof-xow27` — three already `executed`, `54rus-hug83` `approved` in Set `lifepol`), `scope_paths` (updated via `aw ipd set` to add `agent_workflows/config.py`), concrete runtime-demonstration code paths in `V-01` and `V-02`, and `## Approval and execution gate` (`C-8` ownership added, stale `OQ-01` unconfirmed text removed).
- Lint: `aw ipd lint --phase author --agent` before edits and `--phase review-finalize --agent` after edits both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Default-deny opt-in: `config.quickpipe_auto_approve_without_full_auto` returns `False` when absent, malformed, or non-boolean (`isinstance(val, bool) and val`), preventing truthy strings (`"true"`, `1`) from accidentally enabling auto-approval (`PR-002`).
  - Blocking-question boundary: `qualifies_for_quick_auto_approval` loads unified open questions via `open_questions.unified_open_questions(..., artifact_id=id6)`, preventing a `format: v2` metadata-log blocking question from bypassing Section 3.2 rule 2 (`PR-001`).
  - Human-approval boundary: automated clearance sets only `auto-approved` via `lifecycle_policy.perform_policy_transition` with an honest automated actor (`aw <host> run quick-pipeline`), never `approved` and never falsely claiming `--full-auto` (`PR-003`).
  - No secrets or credentials are collected or logged.

### Step R4

- Checked: correctness against resolved `96kuv-bif43` `OQ-05` Option (a) (opt-in off by default, `lifecycle_policy` governed, existing `--full-auto` unchanged), anti-regression (`FULL_AUTO_APPROVAL_MESSAGE` byte-identical, legacy 2-arg `set_plan_approved_fn` fakes preserved, `NEEDS_INPUT_KEY` not set on ordinary non-qualifying reviews, `AUTOMATED_TRANSITION_INVENTORY` kept intact for `54rus-hug83`), KISS (reuses `config.py`'s `quickpipe` config pattern, `quick_pipeline.evaluate_plan_admission`, `runner_shared.set_plan_approved`, and shipped post-review re-queue), right-sizing (4 focused E-items across 5 scope paths), and doc sync (`docs/artifact-lifecycles.md` with zero em/en dashes).

### Step S5

- Checked: `OQ-01` (resolved 2026-12-12 by the user via `/askme` selecting Option (a), `Blocking: no`, owner `maintainer`) and questions raised by `PR-001`..`PR-005`.
- All three design decisions (`D-1`..`D-3`) resolved from repository evidence are reversible (`Reversible: yes`). Zero human decisions remain; outcome JSON records `"questions": []`.
- Every finding is `FIXED`; no escalation is needed.

### Pass 2

- Trigger: `scope_paths` changed in Pass 1 (added `agent_workflows/config.py` via `aw ipd set to-review 21wid-qam78`).
- Re-checked: `R1`, `R2`, `R3`, `R4`, `S5`, and `S6` over `E-01`, `E-02`, `E-04`, `## Goal`, `## Findings`, `## Proposed changes`, Mermaid diagram, `## Scope check`, `## Required tests / validation`, `V-01`, `V-02`, `V-04`, `## Approval and execution gate`, and `.aw/records/meta/21wid-qam78.jsonl`.
- Caught and fixed one diagram omission during Pass 2: added the `--full-auto + readiness approved` branch to the Mermaid flowchart so it agrees with the text's unchanged `--full-auto` requirement (technical writing standard requirement 12(d)). Verified `scope_paths` in `.aw/records/meta/21wid-qam78.jsonl` matches the gate and `## Scope check` verbatim, and verified zero stale references remain (`initialize_run_core` vs `_initialize_run_core_once`, `while OQ-01 is unconfirmed`, missing `config.py`).

### Step S6

- Checked after Pass 2: no `E-*` or `V-*` items added or removed, `scope_paths` and `item_dependencies` stable since Pass 1, and Pass 2 confirmed zero remaining inconsistencies.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Obligation / `v2` open questions | Plan `E-01.2`; `agent_workflows/quick_pipeline.py:364` (`evaluate_plan_admission`); `agent_workflows/open_questions.py:936` (`unified_open_questions`) | `qualifies_for_quick_auto_approval` called `evaluate_plan_admission` without `open_questions=...` (falling back to legacy-only Markdown parsing) and did not specify loading post-cutover metadata via `artifact_meta.read`, allowing a `format: v2` metadata-log blocking question to bypass Section 3.2 rule 2. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | `E-01.2`/`E-01.3` load `state` via `artifact_meta.read` and unified open questions via `unified_open_questions(..., artifact_id=id6)`, passing them to `evaluate_plan_admission`; `F-04`, `E-04.1`, and `V-01` add a `format: v2` blocking-question test. |
| PR-002 | HIGH | UNDER-SCOPE | Config reader & `scope_paths` | Plan `E-02.1`; `agent_workflows/config.py:2318,2349` (`QUICKPIPE_CONFIG_KEY`, `quickpipe_excluded_paths`); `.aw/records/meta/21wid-qam78.jsonl` | `E-02.1` introduced `.aw/config/project.json` key `quickpipe.auto_approve_without_full_auto` without a canonical reader in `agent_workflows/config.py` (strict boolean fail-closed) and without listing `agent_workflows/config.py` in `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `config.quickpipe_auto_approve_without_full_auto` in `E-01.1`, added `agent_workflows/config.py` to `scope_paths` via `aw ipd set`, and updated `E-04`, `## Scope check`, `V-01`, `V-04`, and the gate. |
| PR-003 | HIGH | IN-SCOPE | Provenance, `39jox-yih87` parity & anti-regression | Plan `E-02`; `agent_workflows/runner_shared.py:51504` (`_initialize_run_core_once`), `52849` (`FULL_AUTO_APPROVAL_MESSAGE`), `67938,67972` (`execute_item_core`); plan `39jox-yih87` `E-02` | Calling `set_plan_approved` with default `--full-auto` actor/message would misattribute quick-pipeline clearances to `--full-auto`; `E-02` named `initialize_run_core` instead of `_initialize_run_core_once`, did not restrict post-review quick clearance to `disposition == "reviewed"` and `not item.get("rereview")`, and set `NEEDS_INPUT_KEY = True` on all non-`--full-auto` IPD reviews rather than only policy refusals (`ipd-auto-approve-refused`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` with `QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE`, optional `actor` (`aw <host> run quick-pipeline`) on `set_plan_approved`, `_initialize_run_core_once` + `disposition == "reviewed"` + `not item.get("rereview")`, legacy 2-arg test-double compatibility, and `39jox-yih87`-aligned `ipd-auto-approve-refused` / `NEEDS_INPUT_KEY` handling. |
| PR-004 | MEDIUM | IN-SCOPE | Stale `OQ-01` prose & `C-8` gate ownership | Plan `## Goal`, `E-01.2`, `E-02.1`, `## Approval and execution gate`; commit `e3ebb605d`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:34` | Prose treated `OQ-05` / `OQ-01` as unconfirmed despite the 2026-12-12 Option (a) resolution (`e3ebb605d`), cited only `aw reviews record` instead of gate review events (`aw meta log-review` / `aw reviews record`), and unconditionally instructed `aw ipd begin`/`aw ipd finalize` without `C-8` worker versus standalone ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `E-01.2`, `E-02.1`, `## Project conventions discovered`, and `## Approval and execution gate` to reflect the 2026-12-12 resolution and `C-8` lifecycle ownership. |
| PR-005 | LOW | IN-SCOPE | Validation parity & diagram consistency | Plan `E-04`, `## Proposed changes` diagram, `V-01`, `V-02`, `V-04` | Tests and validation omitted `config.py` fail-closed cases, unchanged `--full-auto` behavior when opt-in is off, `tests/test_quick_pipeline_admission.py`, `agent_workflows/config.py` in mypy, and the `--full-auto` branch in the Mermaid flowchart. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all missing test and mypy demands to `E-04`, `## Required tests / validation`, `V-01`, `V-02`, `V-04`, and added the `--full-auto` branch to the Mermaid flowchart in Pass 2. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Where should `quickpipe.auto_approve_without_full_auto` be read? | A dedicated strict-boolean `config.quickpipe_auto_approve_without_full_auto` helper in `agent_workflows/config.py` (added to `scope_paths`). | Inline JSON reading in `runner_shared.py` (duplicates `config.py` `QUICKPIPE_CONFIG_KEY` error handling). | `agent_workflows/config.py::quickpipe_excluded_paths`; Check R4 KISS/canonical mechanism. | yes |
| D-2 | Should quick-pipeline auto-approval without `--full-auto` reuse `full_auto.set_plan_approved` or register a new `site_id`? | Reuse `runner_shared.set_plan_approved` (`site_id="full_auto.set_plan_approved"`) with optional `actor` (`aw <host> run quick-pipeline`) and `message` (`QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE`), keeping `--full-auto` defaults byte-identical. | Register a second `site_id` in `lifecycle_policy.py` (requires modifying `lifecycle_policy.py` and `54rus-hug83` inventory policing for the exact same `ipd:reviewed->auto-approved` transition). | `agent_workflows/lifecycle_policy.py::AUTOMATED_TRANSITION_INVENTORY`; `39jox-yih87` `E-02`; `54rus-hug83` `E-04`; `attention_contract.actor_refusal`. | yes |
| D-3 | When should `execute_item_core` set `item[NEEDS_INPUT_KEY] = True` for non-`--full-auto` IPDs? | Only when `lifecycle_policy` refuses an otherwise-qualifying auto-approval (matching `39jox-yih87` `E-02.3`), leaving ordinary non-qualifying IPD reviews unchanged at `reviewed`. | Set `NEEDS_INPUT_KEY = True` on every non-`--full-auto` IPD review (alters shipped behavior for standard plans). | `agent_workflows/runner_shared.py:67972` and `39jox-yih87` `E-02.3`. | yes |

---
subject: 99xak-miq88
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99xak-miq88.jsonl; use `aw show 99xak-miq88`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99xak-miq88

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `E-04`, `E-05`, `## Proposed changes`, `## Findings` (`F-05`), `## Required tests / validation`, `V-01`, `V-05`, `## Approval and execution gate` | Omitted `agent_workflows/ipd_lint.py` (`resolution_rules` whitelist) despite requiring `aw ipd lint` to emit `check.ipd-dependency-retired-target`; used `is_retired(p)` (reads working tree, ignoring `overlay_states`); cited unqualified `ITEM_DEP_TYPE_TO_RECORD_TYPE` | Adds `agent_workflows/ipd_lint.py::lint_file` (`resolution_rules` at blocking checkpoints) to `E-01`, `scope_paths`, `mypy`, and gate; checks owning-plan liveness via `_RETIRED_PATH_SEGMENTS` and `st_t.status not in _RETIRED_STATUSES`; cites `_S.ITEM_DEP_TYPE_TO_RECORD_TYPE` | Fixes silent drop in `aw ipd lint` (`PR-001`) and overlay-awareness in pre-commit hook (`PR-004`) |
| `E-02`, `## Proposed changes`, `V-02` | Relied on `ValueError` inside `_prepare_status_change` for atomic exit 2 (uncaught in `run_set_command`'s write loop); referenced `_effective("blocks_release")` without ordering relative to `_effective` definition; omitted `(path, text)` extraction in `known_plan_ids` and `artifact_meta.read` safety in `inherited_superseded_release_gate` | Moves atomic exit-2 pre-flight validation (unsupported record types, self-supersession, unresolvable targets) into `run_set_command` before the write loop while keeping `ValueError` in `_prepare_status_change` as defense-in-depth, places gate inheritance after `_effective` is defined, and clarifies `known_plan_ids` and `artifact_meta.read` | Fixes uncaught exception / non-atomic batch mutation (`PR-002`) and implementation precision (`PR-005`) |
| `E-03` | Left `_plan_retirement_date` context (`_meta_context_for_repo`, `ephemeral_if_uninitialized`) and `create`-as-`superseded` date handling implicit | Specifies `_meta_context_for_repo`, `ephemeral_if_uninitialized`, `observed_day`/`at[:10]` normalization, and `create`-as-`superseded` handling matching `_spec_implementing_date` | Implementation precision (`PR-005`) |
| `E-05`, `## Required tests / validation`, `V-01`, `V-05` | Cited nonexistent test file `tests/test_ipd_dependency_hook.py` | Replaced with the real test file `tests/test_ipd_dependency_statement_gate.py` | Fixes guaranteed pytest collection error (`PR-003`) |
| `## Findings`, `## Proposed changes` Mermaid diagram, `## Scope check` | Mermaid labels used HTML `<br/>` and angle brackets `<target>`; `## Findings` cited `4a2c2bdcc` without relationship to reviewed `HEAD`; `## Scope check` claimed "within 8 work `Scope-Paths`" | Removed HTML `<br/>` and angle brackets from Mermaid labels; noted `4a2c2bdcc` is an ancestor of `d94de2a8a` (unchanged on all scope files); updated `## Scope check` after adding `agent_workflows/ipd_lint.py` | Mermaid/writing compliance and factual accuracy (`PR-001`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. Adding `agent_workflows/ipd_lint.py` raises `scope_paths` from 8 to 9 work files, emitting one info-only `IPD-Z603` followability advisory (0 errors, 0 warnings); keeping this focused 5-item child unified is assessed in Step R6. | None | None | strong |

### Step T

1. Yes. Adds a new CLI option (`--supersedes` on `aw ipd set` and `aw set`), two new `error`-severity `aw check` rules (`check.ipd-dependency-retired-target` and `check.superseded-plan-release-gate-dropped`), and a new `KNOWN_FEATURE_CUTOVERS` key (`retired_plan_gate`).
2. Yes. Modifies the pre-commit dependency gate (`agent_workflows/hooks/ipd_dependency_statement_gate.py`) and shared setter/check-engine invariants (`status_set.py`, `check_engine.py`, `ipd_lint.py`).
3. Yes. Five execution items across four task groups spanning seven production modules and two test files, inside a three-plan Set (`retorphan`).
4. Yes. `scope_paths` is declared in `.aw/records/meta/99xak-miq88.jsonl` (initially 8 paths; updated to 9 paths with `agent_workflows/ipd_lint.py` in Round 1).
5. Yes. A bug in `status_set.py`, `check_engine.py`, `ipd_lint.py`, or the pre-commit hook could cause uncaught setter crashes, false-positive commit refusals, or false-positive release-gate failures across the repository.
- Selected tier: `complex` (all five questions are yes; full `R1` through `R7` checks applied).

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/ipd_schema.py` (`RULE_IPD_DEP_MISSING`..`RULE_IPD_DEP_CYCLE`, `ITEM_DEP_TYPE_TO_RECORD_TYPE`, lines 1430-1443), `agent_workflows/check_engine.py` (`RULE_REGISTRY` lines 606-635, 1116; `is_retired`, `_RETIRED_PATH_SEGMENTS`, `_RETIRED_STATUSES` lines 1325-1360; `check_all` calling `check_release_gates` line 6571; `_iter_plan_ipds` line 7572; `_same_release` line 8263; `_item_close_date` line 8875; `_spec_implementing_date` line 9277; `RELEASE_GATE_RULES` and `check_release_gates` lines 9952-10025; `build_dependency_index`, `_resolve_edge`, `evaluate_ipd_dependencies`, `_evaluate_ipd_dependencies_impl` lines 10282-10710; `known_spec_ids` line 11623), `agent_workflows/ipd_lint.py` (`_DEP_BLOCKING_CHECKPOINTS` line 2938; `lint_file` `resolution_rules` whitelist lines 3914-3929; `IPD-Z603` advisory lines 1860-1878), `agent_workflows/hooks/ipd_dependency_statement_gate.py` (`_staged_ipd_overlay` line 89; `check` and `hard_rules` lines 248-320), `agent_workflows/status_set.py` (`inherited_backlog_release_gate` line 1845; `_record_state` line 1903; `_prepare_status_change` lines 2107-2850 including `_effective` at line 2583 and `fields_changed` at line 2806; `_RETRY_FLAG_ALLOWLIST` line 3129; `run_set_command` lines 4110-4965 and write loop lines 5867-6295 with no `except ValueError:`), `agent_workflows/cli.py` (`p_ipd_set` line 3108; `p_set` line 7074), `agent_workflows/config.py` (`KNOWN_FEATURE_CUTOVERS` line 1383), `agent_workflows/artifact_meta.py` (`REGISTRY` `supersedes` and `split_from` on `ipd`/`spec` lines 320-356; `_LINEAGE_RELATIONS` line 1763), `agent_workflows/runner_shared.py` (`preflight_dependency_findings` line 72346; `edge_satisfied` line 72419), `tests/test_check_engine_release_gate.py::test_whole_family_rules_constant` (line 670), `tests/test_ipd_dependency_statement_gate.py` (confirming `tests/test_ipd_dependency_hook.py` does not exist), `tests/test_severity_tier_contract.py`, `tests/test_check_engine_spec_criteria.py`, backlog `93cak-vah64`, overlap plan metadata (`60tay-niz17`, `80wip-kot49`, `40bas-ted77`, `54rus-hug83`, `50zuw-hom86`), and git history (`4a2c2bdcc..d94de2a8a` has zero diff on scope files).
- Found missing `agent_workflows/ipd_lint.py` whitelist update (`PR-001`), uncaught/non-atomic `ValueError` and `_effective` ordering in `status_set.py` (`PR-002`), nonexistent `tests/test_ipd_dependency_hook.py` (`PR-003`), disk-reading `is_retired(p)` ignoring `overlay_states` (`PR-004`), and minor diagram/helper precision issues (`PR-005`). All resolved in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (updated via `aw ipd set` to include `agent_workflows/ipd_lint.py`), `item_dependencies: none`, every `V-*` evidence demand, runtime-demonstration reachability, `## Deferred / out of scope` carrier subfields (`- Carrier: 12sid-qiw71` and `- Carrier-Declined:`), `## Approval and execution gate` execution contract, `## Open questions`, and deterministic lint checkpoints.
- Bijection holds 1:1. All `V-*` demands name their implementing `E-*` and code paths and are reachable. No hardcoded test counts or live-artifact counts in `V-*` bars. No disguised human preconditions (`IPD-Q502`). Execution contract is complete (approval gate, resolved OQs, worktree isolation, scope fence with `--scope-reason`/`--scope-ack`, honesty rule, `aw commit`, never push, conditional runner vs. hand-run `aw ipd finalize`).
- Lint: `aw ipd lint --phase author --agent` before edits returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after edits returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 1 `IPD-Z603` info advisory.

### Step R3

- Checked (full form):
  - Identity and authorization: `--supersedes` validates artifact ID syntax (`_core.is_valid_artifact_id`), refuses control characters/newlines/oversized input via `_refuse_unsafe_descriptive(..., bound_length=True)`, refuses self-supersession, refuses unsupported record types, and resolves against `known_plan_ids`/`known_spec_ids` before writing.
  - Secrets and trust-boundary inputs: no secrets, network calls, or external trust boundaries; all inputs are local repository metadata and CLI flags validated before mutation.
  - Commands and hooks: pre-commit hook `hooks/ipd_dependency_statement_gate.py` remains commit-scoped (flags only staged files) and uses `overlay_states` without reading stale working-tree text after `PR-004`; whole-tree release-gate rule stays out of `check_commit_invariants` so unrelated artifacts cannot block commits.
  - Logging, exposure, and bypasses: explicit `--blocks-release -` remains available for deliberate de-gating (recorded in append-only metadata history); `check.superseded-plan-release-gate-dropped` closes a silent gate-dropping bypass without introducing new attack surface.
- No security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: fixed `ipd_lint.py` `resolution_rules` omission (`PR-001`), fixed non-atomic/uncaught `ValueError` and `_effective` ordering in `status_set.py` (`PR-002`), fixed `overlay_states` liveness check in `_evaluate_ipd_dependencies_impl` (`PR-004`), and clarified `_plan_retirement_date` and `known_plan_ids` (`PR-005`). Verified BFS cycle safety (`visited` set), multi-hop chains (`orig <- repl1 <- repl2`), `split_from` compatibility, `from_backlog` exclusion, and `cutovers.retired_plan_gate` fail-open grandfathering.
  - Architecture and operability: reuses canonical `artifact_meta.REGISTRY` `"supersedes"`/`"split_from"`, single shared evaluator `check_engine.evaluate_ipd_dependencies`, single `check_release_gates` aggregator (called once by `check_all` at line 6571), and standard `KNOWN_FEATURE_CUTOVERS`.
  - Anti-regression and domain invariants: `RELEASE_GATE_RULES` pin updated in `tests/test_check_engine_release_gate.py::test_whole_family_rules_constant`; both rule IDs satisfy `test_rule_id_contains_neither_graduation_nor_duplicate` and `test_severity_tier_contract.py`; cutover stays unstamped until sibling `12sid-qiw71` so `50zuw-hom86`'s pending test does not break regardless of execution order.
  - Testing and verification: six behavioral scenario groups in `tests/test_retired_plan_orphan_checks.py` (`@pytest.mark.core`, zero source inspection per P16), plus targeted suites (fixing `tests/test_ipd_dependency_statement_gate.py`, `PR-003`), `mypy` (including `agent_workflows/ipd_lint.py`), bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  - KISS, right-sizing, and spec/doc sync: five focused E-items; user-facing docs and cutover activation cleanly partitioned to `12sid-qiw71`.

### Step R5

- Checked: evaluated through all eight personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  1. **QA / QC**: surfaced silent `aw ipd lint` drop (`PR-001`), uncaught setter `ValueError` crash (`PR-002`), broken test filename (`PR-003`), and hook overlay stale-disk read (`PR-004`).
  2. **Testing & regression**: verified behavioral coverage across all six scenario groups, P16 compliance, `RELEASE_GATE_RULES` pin update, `test_ipd_dependency_statement_gate.py`, `test_severity_tier_contract.py`, and `test_check_engine_spec_criteria.py`.
  3. **UI / UX**: verified actionable recovery commands in both new rule diagnostics (`aw ipd dependencies set`, `aw ipd set ... --supersedes`, and `--blocks-release -`) and clean exit-2 error formatting via `_emit_exit2`.
  4. **Architect**: verified reuse of existing `supersedes`/`split_from` registry fields, single shared dependency evaluator, single release-gate aggregator, and zero overlap with Set `splitcov`, `54rus-hug83`, and `50zuw-hom86`.
  5. **Software engineer**: verified `_effective` ordering relative to `--from-backlog` inheritance, `fields_changed` same-status persistence in `_prepare_status_change`, BFS cycle termination, and `mypy` coverage across all 7 edited production modules.
  6. **Power user**: verified `--supersedes -` clearing, `--blocks-release -` override precedence, multi-hop chains, and `aw set` support for both plans and specs (`D-1`).
  7. **Novice**: verified clear error messages naming offending edge/plan/status and exact recovery CLI commands, plus no-jargon diagram labels after `PR-005`.
  8. **Stakeholder**: verified full delivery of backlog `93cak-vah64` Acceptance items 1 and 2 with zero false positives on historical superseded plans or active concurrent Sets.

### Step R6

- Checked: evaluated size, conceptual density, and file count (5 E-items, 4 task groups, 9 work `scope_paths` after adding the 1-line `agent_workflows/ipd_lint.py` fix). `99xak-miq88` is already Order 01 of a two-child Set (`retorphan`), with documentation, cutover activation, and whole-Set validation already split into Order 02 (`12sid-qiw71`). `E-01`, `E-02`, and `E-03` all modify `agent_workflows/check_engine.py` and are validated jointly by `tests/test_retired_plan_orphan_checks.py` (`E-04`); splitting `99xak-miq88` further would serialize edits on `check_engine.py` and add coordination overhead for a cohesive implementation.
- Split-Recommended: no

### Step R7

- Checked: Set `retorphan` orchestrator `69guc-reg90` (Order 00) and sibling child `12sid-qiw71` (Order 02), plus their metadata logs (`.aw/records/meta/69guc-reg90.jsonl`, `.aw/records/meta/12sid-qiw71.jsonl`).
- Interface contracts align across the Set: `cutovers.retired_plan_gate` (`"2026-12-19"`, registered by `99xak-miq88` and stamped by `12sid-qiw71`), rule IDs (`check.superseded-plan-release-gate-dropped` and `check.ipd-dependency-retired-target`), CLI syntax (`aw ipd set <status> <repl> --supersedes <orig>` and `--blocks-release -`), dependencies (`99xak-miq88: none`, `12sid-qiw71: executed:50zuw-hom86, executed:99xak-miq88`), and zero scope overlap (even after adding `agent_workflows/ipd_lint.py` to `99xak-miq88`).
- Cross-plan note for sibling reviews (outside this review's scope ledger; not edited here): both `69guc-reg90` (`## Required tests / validation`) and `12sid-qiw71` (`E-05`, `## Required tests / validation`) also cite the nonexistent `tests/test_ipd_dependency_hook.py` (should be `tests/test_ipd_dependency_statement_gate.py`), and `69guc-reg90` `E-01` Expected outcome can optionally mention `agent_workflows/ipd_lint.py` alongside `ipd_schema.py`, `check_engine.py`, and `hooks/ipd_dependency_statement_gate.py`.

### Step S5

- Checked: `OQ-01` through `OQ-03` (all `Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in backlog `93cak-vah64` and repository measurements), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`.
- One reversible CLI-surface decision (`D-1`: keep `--supersedes` on `p_ipd_set` and `p_set`, omitting `p_specs_set` for now) was resolved from backlog `93cak-vah64` and recorded in `### Decisions`. No human question is required, and the outcome JSON records `"questions": []`.

### Step S6

- Checked: Pass 1 added `agent_workflows/ipd_lint.py` to `scope_paths` (`PR-001`), triggering Pass 2 per `steps/s6-rereview.md` rule 1.

### Pass 2

- Checked: re-ran R1, R2, R4, R6, and R7 on the revised plan and updated `.aw/records/meta/99xak-miq88.jsonl`. Confirmed all 9 `scope_paths` match across metadata, `E-01`, `E-05`, `## Proposed changes`, `V-01`, `V-05`, and `## Approval and execution gate`; confirmed zero overlap between `agent_workflows/ipd_lint.py` and active plans (`60tay-niz17`, `80wip-kot49`, `40bas-ted77`, `54rus-hug83`, `50zuw-hom86`, `12sid-qiw71`); confirmed zero stale tokens (`test_ipd_dependency_hook`, `<br/`, `is_retired(p)`, `within 8 work`) remain; confirmed `aw ipd lint --phase review-finalize --agent` returns `outcome: clean`, exit 0, 0 errors, 0 warnings (1 `IPD-Z603` info advisory). No new findings, questions, or edits arose in Pass 2.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | Missing `ipd_lint.py` whitelist wiring and `scope_paths` (R1/R2/R4) | `.aw/records/plans/pending/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md` `E-01`, `E-04`, `V-01`; `agent_workflows/ipd_lint.py:3914-3929` (`lint_file` `resolution_rules`); `.aw/records/meta/99xak-miq88.jsonl:1` | Plan required `aw ipd lint` to emit `check.ipd-dependency-retired-target`, but `agent_workflows/ipd_lint.py::lint_file` filters `check_engine.evaluate_ipd_dependencies` through a hardcoded `resolution_rules` whitelist (at `_DEP_BLOCKING_CHECKPOINTS`) and `ipd_lint.py` was absent from `E-01` and `scope_paths`, so `aw ipd lint` would silently drop the finding. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `agent_workflows/ipd_lint.py` (`S.RULE_IPD_DEP_RETIRED_TARGET` in `resolution_rules`) to `E-01`, `E-04` (`--phase pre-execution`), `E-05` (`mypy`), `## Proposed changes`, `F-05`, `## Scope check`, `V-01`, `V-05`, `## Approval and execution gate`, and updated `scope_paths` in `.aw/records/meta/99xak-miq88.jsonl` via `aw ipd set`. |
| PR-002 | BLOCKER | IN-SCOPE | Setter error handling and `_effective` ordering (R2/R4) | `.aw/records/plans/pending/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md` `E-02`, `V-02`; `agent_workflows/status_set.py:2583` (`_effective`), `4867-4920` (pre-flight checks), `5867-6295` (`run_set_command` write loop) | `E-02` relied on raising `ValueError` inside `_prepare_status_change` to exit 2 atomically before any write, but `run_set_command`'s write loop (`line 5869`) has no `except ValueError:` handler, so `ValueError` would crash with an unhandled exception and leave earlier batch records mutated. Additionally, `_effective` in `_prepare_status_change` is defined at line 2583 after `--from-spec`/`--from-backlog`, so referencing `_effective("blocks_release")` earlier would raise `NameError`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `V-02` so `run_set_command` validates `--supersedes` atomically across all `matched_records` before the write loop via `_emit_exit2(...)` (unsupported record types, self-supersession, unresolvable targets), keeps `ValueError` in `_prepare_status_change` as defense-in-depth, and places `inherited_superseded_release_gate` after `_effective` is defined. |
| PR-003 | HIGH | IN-SCOPE | Nonexistent test path in validation commands (R1/R2) | `.aw/records/plans/pending/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md` `E-05`, `## Required tests / validation`, `V-01`; `tests/test_ipd_dependency_statement_gate.py` | Plan instructed running `tests/test_ipd_dependency_hook.py`, which does not exist; the actual hook test suite is `tests/test_ipd_dependency_statement_gate.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `tests/test_ipd_dependency_hook.py` with `tests/test_ipd_dependency_statement_gate.py` in `E-05`, `## Required tests / validation`, `V-01`, and `V-05`, and noted the same stale path on siblings `69guc-reg90` and `12sid-qiw71` in Step R7. |
| PR-004 | MEDIUM | IN-SCOPE | Hook overlay liveness check in `_evaluate_ipd_dependencies_impl` (R1/R4) | `.aw/records/plans/pending/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md` `E-01`; `agent_workflows/check_engine.py:1341-1360` (`is_retired`), `10555-10585` (`_evaluate_ipd_dependencies_impl`) | `E-01` checked `not is_retired(p)`, which reads working-tree text from disk and ignores `overlay_states` / `overlay` passed by `hooks/ipd_dependency_statement_gate.py`, and cited `ITEM_DEP_TYPE_TO_RECORD_TYPE` without `_S.` prefix. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 3 to check owning-plan liveness via `_RETIRED_PATH_SEGMENTS` on `p.parts` and `(getattr(st_t, "status", None) or "").strip().lower() not in _RETIRED_STATUSES` (respecting `overlay_states`/`overlay`), and qualified `_S.ITEM_DEP_TYPE_TO_RECORD_TYPE`. |
| PR-005 | MEDIUM | IN-SCOPE | Diagram syntax, helper details, and authoring-base anchor (P/R1) | `.aw/records/plans/pending/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md` `E-02`, `E-03`, `## Findings`, `## Proposed changes`; `agent_workflows/check_engine.py:7572` (`_iter_plan_ipds`), `9277` (`_spec_implementing_date`) | Mermaid diagram contained HTML `<br/>` tags and `<target>` angle brackets; `## Findings` omitted the relationship of `4a2c2bdcc` to reviewed `HEAD`; `E-02` `known_plan_ids` and `inherited_superseded_release_gate` and `E-03` `_plan_retirement_date` left helper extraction/context details implicit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed HTML tags and angle brackets from Mermaid labels, linked `4a2c2bdcc` to `d94de2a8a`, clarified `(path, text)` extraction in `known_plan_ids`, `ephemeral_if_uninitialized` + `_single_field_token` in `inherited_superseded_release_gate`, and `_meta_context_for_repo` + `create`-as-`superseded` handling in `_plan_retirement_date`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-02` also add `--supersedes` to `p_specs_set` (`aw specs set`) in `agent_workflows/cli.py`, since `status_set.py` validates `supersedes` for both `plans` and `specs`? | Keep `--supersedes` on `p_ipd_set` (`aw ipd set`) and `p_set` (`aw set`), omitting `p_specs_set` from this plan. | Also add `--supersedes` to `p_specs_set` and add spec CLI tests in `tests/test_retired_plan_orphan_checks.py`. | Backlog `93cak-vah64` scopes the deliverable to retiring plans by hand; `aw set <status> <spec-id6> --supersedes <orig-spec>` already exposes spec supersession through `p_set`, and adding a parser flag to `p_specs_set` later is a trivial additive change. | yes |

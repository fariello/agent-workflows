---
subject: 49qed-zoz47
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/49qed-zoz47.jsonl; use aw show 49qed-zoz47; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 49qed-zoz47

## Round 1

Reviewed `.aw/records/plans/pending/20261229-findcodes-02-49qed-zoz47-implement-spec-review-complete-spec-implementing-transition.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 29 checks. All six findings (`PR-001` through `PR-006`) were fixed in place with zero remaining open questions and no `scope_paths` or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `## Proposed changes` item 1, Mermaid flowchart | `check_spec_completeness` delegated to `validate_spec` while `validate_spec` invoked `check_spec_completeness` on `draft`/`to-review`/`reviewed` specs without excluding `TODO.md` | Broke recursion via `_skip_completeness` / `validate_structure` / `require_body_section` flags, scoped `validate_spec` placeholder check to post-cutover `to-review`/`reviewed` specs (excluding `draft` and `TODO.md`), and aligned Mermaid flowchart | Technical writing Requirements 5, 12(d)-(e), and `PR-001` |
| `E-03`, `## Proposed changes` items 2-3, Mermaid flowchart | E-03 wired only `SPEC-IMPLEMENTED-TRANSITION` in `close_spec_autoclose` while Proposed changes #2 implied calling all four | Aligned E-03, Proposed changes #2-3, and Mermaid flowchart so `close_spec_autoclose` references all four `production_checks` verifiers without circular top-level imports or recursion | Technical writing Requirement 4 and `PR-002` |
| `## Required tests / validation`, `V-03`, `## Approval and execution gate` item 5 | Cited nonexistent `tests/test_autoclose.py` and gave unconditional `aw ipd finalize` command | Replaced with existing `tests/test_autoclose_engine.py`, `tests/test_autoclose_lifecycle_hooks.py`, and `tests/test_autoclose_runner.py`, and stated conditional standalone vs runner finalize ownership | Technical writing Requirement 6, `PR-003`, and `PR-005` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: adds `specs.check_spec_completeness`, adds optional `finding_code` to `autoclose.SpecCloseDecision`, exports five new `production_checks.spec_*` verifiers relied upon by sibling plan `77zav-vaf49` for `SPEC_76HIK_FINDING_CODES`, and wires post-transition verification into `runner_shared.py`.
2. Yes: modifies `runner_shared.py` post-commit spec transition verification and `autoclose.py` deterministic lifecycle transition enforcement.
3. Moderate: 4 E-items in 2 task groups touching 4 production modules (`specs.py`, `production_checks.py`, `autoclose.py`, `runner_shared.py`) plus 1 new test module (`tests/test_spec_finding_codes.py`), Order 02 of 3-child Set `findcodes`.
4. Yes: `scope_paths` explicitly lists all 5 modified files.
5. Yes: recursive `validate_spec` <-> `check_spec_completeness` calls or failing minimal `draft`/`to-review` spec bodies breaks `aw specs check`, `aw specs set`, and existing tests; circular imports or unreachable predicates break Order 03 (`77zav-vaf49`).

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `49qed-zoz47` (0 unresolved across 29 citations), `agent_workflows/specs.py` (`_validate_spec_with_state`, `validate_spec`, `run_check`, `_evidence_resolvable`, `_deferred_ids_refusal`, emitted Drift rule IDs), `agent_workflows/autoclose.py` (`SpecCloseDecision`, `evaluate_spec_autoclose`, `close_spec_autoclose`, top-level imports), `agent_workflows/production_checks.py` (`spec_requires_requirement_ids`, `_find_spec_state_and_path`, `spec_plan_count`, `_compute_spec_trace_coverage`, `backlog_graduate_legitimacy`), `agent_workflows/runner_shared.py` (`commit_spec_transition_output` call site lines 67397-67535), `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 4.8 (lines 1045-1077), live specs under `.aw/records/specs/{draft,to-review,reviewed,approved,implementing}/` (0 placeholder hits), and test modules `tests/test_cutover_log_checkers.py`, `tests/test_specs_releases_descriptive_safety.py`, `tests/test_specs_metadata_duplicate_bullet.py`, `tests/test_specs_verbs.py`, and `tests/test_autoclose_*.py`.
- Verified `tests/test_autoclose.py` does not exist (`PR-003`).
- Verified `prove_predicate_reachability` returns `reachable` for `specs.validate_spec`, `autoclose.evaluate_spec_autoclose`, `autoclose.close_spec_autoclose`, and `runner_shared.commit_spec_transition_output`.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (5 files), `item_dependencies: none`, `from_spec: 76hik-sih74` (pre-cutover spec date `20260826 < 20261001`), execution contract in `## Approval and execution gate`, and runtime-demonstration reachability.
- Replaced nonexistent `tests/test_autoclose.py` (`PR-003`), fixed unconditional `aw ipd finalize` in gate item 5 (`PR-005`), and linked `from_spec: 76hik-sih74` (`PR-006`).

### Step R3

- Checked: trust boundaries on spec completeness scanning (fenced code and inline backtick stripping, no execution of untrusted text), staged companion-lane isolation in `spec_implementing_transition`, worker-role invariant `C-8` preservation in `autoclose.close_spec_autoclose`, and fail-closed `fail-gate` refusal handling in `runner_shared.py`.
- No unaddressed security or privacy gaps remain after fixing `PR-004`.

### Step R4

- Checked: recursion and circular-import safety across `specs.py`, `autoclose.py`, and `production_checks.py`; non-regression against minimal `# Spec: Title\n` test fixtures and `TODO.md` filenames; static reachability of all six predicates for `prove_predicate_reachability`; right-sizing (4 focused E-items in 2 task groups, 5 `scope_paths`); behavioral-only testing; and `## Spec / documentation sync` (`N/A` truthful because `77zav-vaf49` owns the spec 4.8 and 6.2 prose updates).
- Fixed `PR-001` (`D-1`), `PR-002`, and `PR-004`.

### Step R5

- Checked: all eight reviewer personas (`QA / QC`, `Testing and regression`, `UI / UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- QA/QC and Testing/regression caught the `validate_spec` <-> `check_spec_completeness` recursion, minimal `# Spec: Title\n` fixture breakage, `TODO.md` false positive (`PR-001`), and nonexistent `tests/test_autoclose.py` (`PR-003`).
- Architect and Software engineer caught the reachability gap and circular import risk between `autoclose.py` and `production_checks.py` (`PR-002`) and staged companion-lane / refusal wiring in `spec_implementing_transition` (`PR-004`).

### Step R6

- Checked: decomposition and splitting criteria across `E-01`..`E-04` and the 5 `scope_paths`.
- Four compact, focused E-items implementing one cohesive family (`SPEC-*` Section 4.8 verifiers) in 5 files; no split needed.
- Split-Recommended: no

### Step R7

- Checked: cross-plan consistency across Set `findcodes` orchestrator `93gan-dur25` and sibling children `29huc-saj30` (Order 01) and `77zav-vaf49` (Order 03).
- Verified `49qed-zoz47`'s 5 `scope_paths` are strictly disjoint from parallel sibling `29huc-saj30`, and verified every exported symbol name (`specs.check_spec_completeness`, `production_checks.spec_implementing_transition`, `spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, `spec_implemented_transition`) matches `77zav-vaf49`'s expected `BOUND` predicates and will prove `REACHABLE`.

### Step S5

- Checked: `## Open questions` (`No open questions`), `## Deferred / out of scope (with reason)` (both entries carry live `Carrier:` IDs `77zav-vaf49` and `24qim-bev60`), `## Approval and execution gate` (no disguised prose human preconditions per `IPD-Q502`), and all 6 findings (`PR-001` through `PR-006`).
- All 6 findings were fixed in place; zero unfixed gating findings remain; one reversible design decision (`D-1`) is recorded in `### Decisions`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R4 (Correctness & anti-regression) | `agent_workflows/specs.py:421-525` (`_validate_spec_with_state`, `validate_spec`); `tests/test_cutover_log_checkers.py:290-305`; `tests/test_specs_releases_descriptive_safety.py:396,644`; `tests/test_specs_metadata_duplicate_bullet.py:172-181`; `tests/test_specs_verbs.py:553` (`gate_ref="TODO.md"`) | Three defects in E-01's `check_spec_completeness` / `validate_spec` design: (a) `check_spec_completeness` delegated to `validate_spec` while `validate_spec` invoked `check_spec_completeness`, causing infinite recursion (`RecursionError`); (b) requiring a non-empty `## ` body section inside `validate_spec` on `draft`/`to-review`/`reviewed` post-cutover specs breaks existing minimal `# Spec: Title\n` test fixtures and `draft` stubs; (c) naive `\bTODO\b` matching false-positives on `TODO.md`. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | Added `_skip_completeness` / `validate_structure` / `require_body_section` separation (`D-1`), scoped `validate_spec` placeholder checking to post-cutover `to-review` and `reviewed` specs (excluding `draft`), excluded `TODO.md` filenames via negative lookahead, and updated `E-01`, `E-04`, `## Project conventions`, `## Proposed changes` item 1, Mermaid flowchart, and `V-01` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R4 (Correctness & reachability) / R7 (Cross-plan consistency) | `agent_workflows/autoclose.py:123-135,1199-1470,2045-2170` (`SpecCloseDecision`, `evaluate_spec_autoclose`, `close_spec_autoclose`); `agent_workflows/run_evidence.py:1825-2025` (`prove_predicate_reachability`); `.aw/records/plans/pending/20261229-findcodes-02-49qed-zoz47-implement-spec-review-complete-spec-implementing-transition.ipd.md` (`E-03`) | E-03 wired only `SPEC-IMPLEMENTED-TRANSITION` in `close_spec_autoclose`, leaving `spec_linked_plans`, `spec_child_outcomes`, and `spec_implemented_evidence` `UNREACHABLE` in `prove_predicate_reachability` (breaking sibling `77zav-vaf49`), and `autoclose.py` already imports `production_checks` at module top level, risking circular imports if `production_checks.spec_*` imports `autoclose` eagerly. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Project conventions`, `## Proposed changes` items 2-3, Mermaid flowchart, and `V-03` so `production_checks.spec_*` imports `autoclose` lazily, `evaluate_spec_autoclose` only tags `finding_code`, and `close_spec_autoclose` references and invokes all four `production_checks` verifiers without recursion (recommendation strength: very strong). |
| PR-003 | HIGH | IN-SCOPE | R1 (References) / R2 (Executability) | `.aw/records/plans/pending/20261229-findcodes-02-49qed-zoz47-implement-spec-review-complete-spec-implementing-transition.ipd.md` (`## Required tests / validation` item 1, `V-03`) | Cited nonexistent `tests/test_autoclose.py`, which would fail pytest with exit code 4 (`file or directory not found`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `tests/test_autoclose.py` with existing `tests/test_autoclose_engine.py`, `tests/test_autoclose_lifecycle_hooks.py`, and `tests/test_autoclose_runner.py` in `## Required tests / validation` and `V-03` (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R1 (References) / R4 (Correctness) | `agent_workflows/production_checks.py:1798-1935` (`backlog_graduate_legitimacy`); `agent_workflows/runner_shared.py:67397-67535` (`commit_spec_transition_output`) | E-02 and Proposed changes #3-#4 omitted staged companion-lane handling (`lane_containment.companion_staged_records_root`) in `spec_implementing_transition` and left `runner_shared.py`'s refusal path (`disposition = "fail-gate"` and `record_refusal`) and arguments unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified staged companion-lane handling mirroring `backlog_graduate_legitimacy` and exact `runner_shared.py` arguments and `fail-gate` / `record_refusal` handling in `E-02` and `## Proposed changes` items 3-4 (recommendation strength: very strong). |
| PR-005 | MEDIUM | IN-SCOPE | R2 (Execution contract) / S7 (Lifecycle transition) | `.aw/records/plans/pending/20261229-findcodes-02-49qed-zoz47-implement-spec-review-complete-spec-implementing-transition.ipd.md#Approval and execution gate` (item 5) | Gate item 5 unconditionally instructed the executor to run `aw ipd finalize`, violating the conditional standalone vs managed runner lane ownership rule. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote gate item 5 to state standalone `aw ipd finalize` vs managed runner lane coordinator finalization (recommendation strength: very strong). |
| PR-006 | LOW | IN-SCOPE | R2 (Spec linkage) | `.aw/records/meta/49qed-zoz47.jsonl` (missing `from_spec`) | `49qed-zoz47` implements specification `76hik-sih74` Section 4.8 without declaring `from_spec: 76hik-sih74` in metadata. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Linked `--from-spec 76hik-sih74` via `aw ipd set` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `specs.validate_spec` enforce the non-empty `## ` body section check on `draft`/`to-review`/`reviewed` specs, or only the placeholder check on post-cutover `to-review`/`reviewed` specs while `check_spec_completeness` enforces the full check when called directly? | Call `check_spec_completeness(..., require_body_section=False, validate_structure=False)` from `validate_spec` on post-cutover `to-review`/`reviewed` specs (never `draft`), and default `require_body_section=True, validate_structure=True` for direct `check_spec_completeness` calls. | Enforce non-empty `## ` body sections inside `validate_spec` on all `draft`/`to-review`/`reviewed` specs (breaking `tests/test_cutover_log_checkers.py:290`, `tests/test_specs_releases_descriptive_safety.py:396,644`, and `tests/test_specs_metadata_duplicate_bullet.py:172-181`). | `tests/test_cutover_log_checkers.py:290-305`, `tests/test_specs_releases_descriptive_safety.py:396,644`, and `tests/test_specs_metadata_duplicate_bullet.py:172-181` pass minimal `# Spec: Title\n` bodies into `specs.validate_spec`; `draft` specs are stubs by definition. | yes |

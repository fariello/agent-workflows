---
subject: 79rov-coh11
subject_type: ipd
ref: .aw/records/reviews/20261208-revsteps2-01-79rov-coh11-implement-citation-resolver-review-and-begin-integration-and.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/79rov-coh11.jsonl; use `aw show 79rov-coh11`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 79rov-coh11

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `## Proposed changes`, diagram, `V-01` | Referenced unresolved `OQ-01` without stating syntax; omitted repo-root containment, single-pass MD-18 unescaping, `SyntaxError`/binary guards, argv-only git `--`, and `ephemeral_if_uninitialized()` | Embedded resolved `OQ-01` trailing `(proposed)` syntax (`status="ok"`, `match_kind="proposed"`), added repo-root path containment, single-pass `\"`/`\\` unescaping, `SyntaxError`/binary guards, argv-only git `--`, and `ephemeral_if_uninitialized()` | Security containment, correctness, and resolved `OQ-01` sync (`PR-003`, `PR-004`, `PR-006`) |
| `E-02`, `## Proposed changes`, `V-02` | Allowed `info`/`warning` diagnostics for `check.citation-unresolved` and left CLI positional binding unspecified | Restricted `check.citation-unresolved` strictly to `"info"` severity in `RULE_REGISTRY`, specified `raw_type == "citations"` with `args.selector` in `cli.py::_run_check` matching `check.source-offset-stale`, and added `rule_spec` check to `V-02` | Prevents exit-1 blocking under `drift_exit_code` (`34var-nim29` MD-10 / `AC-13`) (`PR-002`) |
| `E-03`, `## Proposed changes`, diagram, `V-03` | Wired R1 citation check into fatal postcondition failure without exempting persistent citation findings from `_fail_incomplete` and without covering orchestrator Prompt 1 | Added dedicated `check_R1_citations` invoked after any R1 group (Prompt 1 and main loop), triggering at most one re-ask and continuing non-blockingly if findings persist (`34var-nim29` MD-10) | Prevents blocking reviews on advisory citation findings (`PR-001`) |
| `E-04`, `## Proposed changes`, `V-04` | Called `citation_resolver.resolve_file(repo_root, plan_path)` in `build_prompt` (which has no `repo_root` arg) without lane containment or `BeginResult` default field | Appended default `citation_advisories: Tuple[str, ...] = ()` to `BeginResult`, resolved against `lane_root` when isolated (else `state["repo"]`) with lane-relative paths only, and guarded resolver errors | Preserves `BeginResult` compatibility and `lanectn` R1.1 lane containment (`PR-003`) |
| `E-05`, `## Spec / documentation sync`, `## Scope check`, `V-05` | Amended spec `41tav-mey84` Section 10.2 without `aw specs note`, `.aw/records/meta/41tav-mey84.jsonl` in `scope_paths`, or `aw specs check` in `V-05`; cited legacy `- Scope-Paths:` | Added `.aw/records/meta/41tav-mey84.jsonl` to `scope_paths`, added `aw specs note` command to `E-05`, added `aw specs check` and `aw show 41tav-mey84 --history` to `V-05`, and updated `## Scope check` to `scope_paths` | Complete spec-amendment audit trail and scope fence (`PR-005`, `PR-006`) |
| `## Approval and execution gate` | Treated `OQ-01` as unresolved; omitted prerequisites, scope fence (`--scope-reason`/`--scope-ack`), honesty rule, and conditional runner/executor finalize wording; rated size `standard` | Updated `Size assessment: complex` with cohesion rationale, marked `OQ-01` resolved, and added complete R2/S7 execution contract | Mandatory R2/S7 execution contract and accurate tier alignment (`PR-004`) |

#### Issues

(none)

### Step T

1. Yes. The plan adds a new CLI sub-target `aw check citations [PATH...]`, registers rule `check.citation-unresolved`, extends `BeginResult`, changes steps-mode review pre-pass and R1 postcondition handling, changes execution prompt construction, and amends spec `41tav-mey84` Section 10.2.
2. Yes. The plan modifies `agent_workflows/ipd_lifecycle.py::begin` (execution-start receipt gate), `agent_workflows/runner_shared.py::build_prompt` (isolated-lane prompt containment boundary), and `agent_workflows/runner_shared.py::run_review_sequence` (review runner postcondition loop).
3. Yes. Six E-items across 13 `scope_paths` spanning a new resolver module, CLI/check engine, review sequence runner, execution lifecycle/prompts, spec amendment, and three test modules (`IPD-Z603` flagged 6 E-items and 11+ work paths).
4. Yes. `scope_paths` lists all 13 paths in `.aw/records/meta/79rov-coh11.jsonl` (including `.aw/records/meta/41tav-mey84.jsonl` added during review).
5. Yes. Miswiring the R1 citation check into `_fail_incomplete` or registering `check.citation-unresolved` as `"warning"` breaks non-blocking review/check guarantees (`34var-nim29` MD-10), and leaking main-checkout paths in `build_prompt` breaks lane containment.
- Selected tier: `complex`.

AW-TIER: complex

### Step R1

- Checked: `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` (Sections 4.1, 6, 11.1, 11.2, 11.3, 12, 15 Order 03, 17.2, `AC-13`, `MD-5`, `MD-10`, `MD-18`), `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Section 10.2, L557-579) and `.aw/records/meta/41tav-mey84.jsonl`, `agent_workflows/review_sequence.py` (all 896 lines), `agent_workflows/runner_shared.py` (`run_review_sequence:41226-42260`, `build_prompt:50493-50680`), `agent_workflows/ipd_lifecycle.py` (`BeginResult:1161`, `begin:2406-2690`, `_run_begin_impl:7933-8055`), `agent_workflows/cli.py` (`check` parser L6800-7070, `_run_check:24817-25180`), `agent_workflows/check_engine.py` (`check.source-offset-stale:342`), `agent_workflows/command_surface.py:614`, `agent_workflows/ipd_lint.py::check_citation_anchors:2164`, `.aw/system/workflows/plan-review/steps/r1-references.md`, sibling plans `86pac-diy28`, `26yaj-mek30`, and executed Stage 2 siblings `72gor-hay50`, `34daj-tek48`, `63gij-nek86`.
- Verified all prerequisite plans (`17wuj-buc76`, `53kuj-pem47`, `87poz-yew40`) are in `.aw/records/plans/executed/`. Verified `agent_workflows/citation_resolver.py` does not yet exist. Verified all existing symbols resolve; normalized short module names to Section 11.1 `path::Symbol` form (`PR-006`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-06` mapped 1:1 to `V-01`..`V-06`), qualified post-cutover spec citations (`34var-nim29 G5`, `34var-nim29 R1`, `34var-nim29 AC-13`), `scope_paths` coverage, `item_dependencies`, concrete non-tautological evidence and runtime-demonstration reachability in `V-01`..`V-06`, `OQ-01` resolution status, and complete R2/S7 execution contract in `## Approval and execution gate`.
- Found and fixed `PR-004` (stale unresolved `OQ-01` gate wording and incomplete execution contract) and `PR-005` (missing `.aw/records/meta/41tav-mey84.jsonl` in `scope_paths` and missing `aw specs note` / `aw specs check`).
- Structural preflight (`aw ipd lint --phase author --agent`) returned exit 0 (`outcome: clean`, 2 info `IPD-Z603` advisories).

### Step R3

- Checked (full form): path-traversal containment, binary/syntax-error input handling, git subprocess option-injection safety, lane containment in `runner_shared.py::build_prompt`, and read-only safety in uninitialized repos.
- Found and fixed `PR-003`: required repo-root containment in `citation_resolver.py` (rejecting absolute paths and `..` escapes as `file-missing`), binary/SyntaxError guards, argv-only `git log --follow --diff-filter=R --name-status --format= -- <rel_path>`, `artifact_meta.ephemeral_if_uninitialized()` for record queries, and lane-relative path rendering against `lane_root` inside `build_prompt`.

### Step R4

- Checked: correctness and data integrity (A), architecture and operability (C), anti-regression and domain invariants (D), testing and verification (E), KISS/principles/UX (F), right-sizing and conceptual density, and spec/documentation sync.
- Found and fixed `PR-001` (R1 citation check must not call `_fail_incomplete` after the single re-ask and must run on orchestrator Prompt 1 as well as main-loop R1 groups), `PR-002` (`check.citation-unresolved` must be strictly `"info"` severity and bind onto `cli.py::_run_check` `raw_type == "citations"` with `args.selector`), `PR-003` (`BeginResult` backward-compatible default field, single-pass MD-18 unescaping, and `build_prompt` `lane_root` resolution), and `PR-005` (`aw specs note` audit trail on `41tav-mey84`).
- Spec/documentation sync: verified `41tav-mey84` Section 10.2 and `.aw/records/meta/41tav-mey84.jsonl` cover the required spec amendment; `r1-references.md` has no manifest hash coupling; `AGENTS.md`/README pointers are owned by downstream Order 05 sibling `26yaj-mek30` (and executed `revsteps2` siblings `72gor-hay50`, `34daj-tek48`, `63gij-nek86` did not edit `CHANGELOG.md`).

### Step R5

- Checked (eight reviewer personas against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA/QC: caught fatal `_fail_incomplete` risk on R1 re-ask (`PR-001`) and `warning` exit-1 risk (`PR-002`).
  2. Testing/regression: added tests for persistent post-re-ask non-blocking continuation, `rule_spec` `"info"` severity, path-traversal/binary safety, and lane-relative `build_prompt` output (`PR-001`..`PR-003`).
  3. UI/UX: aligned `aw check citations` human/`--json`/`--agent` output and `--help` epilog with existing `check.source-offset-stale` and `check meta` conventions (`PR-002`).
  4. Architect: preserved `BeginResult` 4/5-arg compatibility, `lanectn` R1.1 lane containment, and `ephemeral_if_uninitialized()` read-only invariant (`PR-003`).
  5. Software engineer: eliminated ambiguity on `(proposed)` syntax (`OQ-01`), single-pass MD-18 unescaping, and `cli.py` positional arg routing (`PR-002`..`PR-004`).
  6. Power user: ensured `aw check citations [PATH...]` accepts explicit paths or defaults to pending plans without mutating `.aw/state/` (`PR-002`, `PR-003`).
  7. Novice: clarified record-id resolution rules (`E-*`/`V-*` same-plan, `<id6>` via `artifact_meta`, `D<N>` via `DECISIONS.md`) and updated `## Approval and execution gate` (`PR-004`, `PR-006`).
  8. Stakeholder: confirmed full coverage of `34var-nim29` Section 11, Section 15 Order 03, Section 17.2, `AC-13`, `MD-5`, `MD-10`, and `MD-18`.

### Step R6

- Checked: `IPD-Z603` advisories (6 E-items vs guidance 5; 12 work `scope_paths` vs guidance 8), cohesion across `E-01`..`E-06`, comparison with already-executed `revsteps2` siblings (`72gor-hay50`: 5 E / 9 paths; `34daj-tek48`: 6 E / 8 paths; `63gij-nek86`: 5 E / 24 paths), and Set membership under already-approved orchestrator `86pac-diy28`.
- Assessment: `79rov-coh11` implements one cohesive feature (spec `34var-nim29` Order 03, `AC-13`): one new resolver module (`citation_resolver.py`) plus three thin callers (`aw check citations`, review R1, `aw ipd begin` / `build_prompt`), one spec paragraph amendment, and tests. Splitting an Order 01 child of an already-approved orchestrator Set (`86pac-diy28`) would add unnecessary nested Set churn for three small call sites that all depend on `E-01`.
- Split-Recommended: no

### Step R7

- Checked: Set `revsteps2` orchestrator `86pac-diy28` (`approved`), executed siblings `72gor-hay50` (Order 02), `34daj-tek48` (Order 03), `63gij-nek86` (Order 04), and pending downstream sibling `26yaj-mek30` (Order 05).
- Verified `79rov-coh11` matches `86pac-diy28` E-01 and Completion criteria (`34var-nim29` Order 03, `AC-13`), satisfies `26yaj-mek30`'s `executed:79rov-coh11` prerequisite (`aw check citations` CLI and durable anchor contract), and shares no conflicting scope paths with `26yaj-mek30`. Verified all three `item_dependencies` (`17wuj-buc76`, `53kuj-pem47`, `87poz-yew40`) are `executed`.

### Step S5

- Checked: `OQ-01` is `Status: resolved` (answered 2026-12-12 by the user via `/askme`: trailing `(proposed)` suffix); zero open questions remain; zero disguised prose preconditions (`IPD-Q502`); zero findings left `OPEN` or `DEFERRED` (all `PR-001`..`PR-006` are `FIXED` with Low Remediation Risk); all self-resolved clarifications are `Reversible: yes` and recorded in `### Decisions`.

### Pass 2

- Re-checked R2 (`scope_paths` and execution contract), R4 (`E-01`..`E-06` and `V-01`..`V-06`), and R7 (Set `revsteps2` alignment) after adding `.aw/records/meta/41tav-mey84.jsonl` to `scope_paths` via `aw ipd scope add`.
- Confirmed all 13 `scope_paths` match `E-01`..`E-06` and `## Scope check`, zero stale references to `"warning"`, unresolved `OQ-01`, or `- Scope-Paths:` remain, and no new findings or ambiguities were introduced.

### Step S6

- Checked: Pass 1 added `.aw/records/meta/41tav-mey84.jsonl` to `scope_paths`, triggering Pass 2 above. Pass 2 verified complete internal and cross-plan consistency with no further `E-*`/`V-*`, `scope_paths`, or `item_dependencies` changes. Ready for Step S7.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / Spec MD-10 | Plan `E-03`; `agent_workflows/runner_shared.py::run_review_sequence:41709,41856,42240` | Wiring the R1 citation check into `review_sequence.check_steps` would trigger `_fail_incomplete` (`fail-gate`) when citation problems persist after the single re-ask, violating `34var-nim29` MD-10 ("never blocks a plan") and `AC-13`, and would miss orchestrator Prompt 1 (`p1_checks = ("P", "R1", "R2")`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Proposed changes`, diagram, `E-06`, and `V-03` to use a dedicated `check_R1_citations` helper on every R1 group (including Prompt 1), triggering at most one re-ask and continuing non-blockingly if citation problems remain afterward. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness / CLI Contract | Plan `E-02`, `## Proposed changes` item 2; `agent_workflows/check_engine.py:342`, `agent_workflows/cli.py:6800-6814,24874,25127-25175` | `## Proposed changes` item 2 allowed `"warning"` diagnostics for `check.citation-unresolved`, which causes `drift_exit_code` and `cli.py::_run_check:25145` to exit `1` (blocking); also omitted binding `aw check citations [PATH...]` onto `cli.py`'s existing positional `type` + `selector` (`nargs="*"`) parser. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Restricted `check.citation-unresolved` strictly to `"info"` severity in `RULE_REGISTRY`, specified `raw_type == "citations"` with `args.selector` following `check.source-offset-stale` (`status="clean"|"conforms"`, `exit_code=0`), and added the `rule_spec` severity assertion to `V-02`. Recommendation strength: very strong. |
| PR-003 | HIGH | UNDER-SCOPE | R3 Security / R4 Correctness | Plan `E-01`, `E-04`, `## Proposed changes` items 1 & 4; `agent_workflows/ipd_lifecycle.py::BeginResult:1161`, `agent_workflows/runner_shared.py::build_prompt:50493` | Missing repo-root path containment (`..`/absolute paths), binary/`SyntaxError` guards, argv-only git `--` guard, single-pass MD-18 unescaping, and `ephemeral_if_uninitialized()` in `E-01`; `build_prompt` has no `repo_root` parameter and must resolve against `lane_root` when isolated without emitting absolute out-of-lane paths (`lanectn` R1.1); `BeginResult` needed a default-valued field for backward compatibility. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added path containment, binary/`SyntaxError` guards, argv-only git `--`, single-pass unescaping, and `ephemeral_if_uninitialized()` to `E-01`; specified default `citation_advisories` on `BeginResult` and lane-relative `lane_root` resolution in `E-04`; added matching assertions in `E-06`/`V-01`/`V-04`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 / S5 Execution contract & `OQ-01` | Plan `E-01`, `## Open questions` (`OQ-01`), `## Approval and execution gate` | `OQ-01` was resolved on 2026-12-12 (`(proposed)` trailing suffix), but `E-01`, `## Proposed changes`, and `## Approval and execution gate` still treated it as open/unspecified; the gate also omitted prerequisites, scope fence (`--scope-reason`/`--scope-ack`), honesty rule, conditional runner/executor `aw ipd finalize`, and `complex` tier rating. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Embedded the resolved `(proposed)` syntax in `E-01`, `## Proposed changes`, and `V-01`, updated `Size assessment: complex` with cohesion rationale, and replaced the gate with the complete R2/S7 execution contract. Recommendation strength: strong. |
| PR-005 | MEDIUM | UNDER-SCOPE | R2 Scope fence & Spec sync | Plan `E-05`, `V-05`; `.aw/records/meta/41tav-mey84.jsonl:19-20` | Amending spec `41tav-mey84` Section 10.2 omitted `aw specs note` into `.aw/records/meta/41tav-mey84.jsonl`, omitted `.aw/records/meta/41tav-mey84.jsonl` from `scope_paths`, and omitted `aw specs check` / `aw show 41tav-mey84 --history` from `V-05`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `.aw/records/meta/41tav-mey84.jsonl` to `scope_paths` via `aw ipd scope add`, added `aw specs note` to `E-05`, and added `aw specs check` and `aw show 41tav-mey84 --history` to `V-05`. Recommendation strength: strong. |
| PR-006 | LOW | IN-SCOPE | Check P / R1 / R2 Polish | Plan `E-01`, `## Project conventions discovered`, `## Proposed changes`, `## Scope check` | Short module references instead of Section 11.1 `path::Symbol` anchors, legacy `- Scope-Paths:` wording in `## Scope check`, and unspecified `(proposed)` result shape and same-plan vs cross-record resolution rules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized citations to `path::Symbol`, updated `## Scope check` to `scope_paths`, and clarified `(proposed)` (`status="ok"`, `match_kind="proposed"`) and record-id resolution rules. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `79rov-coh11` be split under R6 into a new Set because `IPD-Z603` flagged 6 E-items and 11+ work paths? | Keep as one `complex` child plan (`- Split-Recommended: no`). | Split into a nested Set with an Order-00 orchestrator and 2-3 child plans. | `79rov-coh11` is already Order 01 under approved orchestrator `86pac-diy28`, matches the scope of already-executed `revsteps2` siblings (`72gor-hay50`, `34daj-tek48`, `63gij-nek86`), and builds one resolver module plus three thin integration call sites for `34var-nim29 AC-13`. | yes |
| D-2 | What should `run_review_sequence` do if citation findings still remain unaddressed after the single R1 re-ask? | Record the remaining advisory items and continue the review sequence without calling `_fail_incomplete`. | Fail the review with `_fail_incomplete` (`fail-gate`) like structural `check_steps` failures. | Spec `34var-nim29` MD-10 ("Citation problems are reported and never block a plan. The runner hands the report back to the agent at least once to fix") and `AC-13` ("never changes an exit code to blocking"). | yes |
| D-3 | What severity should `check.citation-unresolved` use in `check_engine.RULE_REGISTRY`? | Strictly `"info"`, matching `check.source-offset-stale` (`status="clean"|"conforms"`, `exit_code=0`). | `"warning"` or mixed `"info"`/`"warning"`. | `agent_workflows/check_engine.py:342`, `agent_workflows/cli.py:25145`, and `artifact_core.drift_exit_code` exempt only `"info"` from exit code `1`. | yes |

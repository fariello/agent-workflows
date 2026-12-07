---
subject: 63jod-top59
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/63jod-top59.jsonl; use `aw show 63jod-top59`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 63jod-top59

## Subject-Path

.aw/records/plans/pending/20261207-rolefinish-02-63jod-top59-implement-opencode-r-6b-model-unavailable-at-launch-warning.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-07 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). Every cited production module (`agent_workflows/runners/oc.py`, `agent_workflows/render_stream.py`, `agent_workflows/ipd_lifecycle.py`), test harness (`conftest.py`, `CONTRIBUTING.md`, `tests/test_oc_runipd.py`), sibling plans in Set `rolefinish` (`92tiq-rig61`, `77daj-nez85`, `96yih-ruc33`), backlog `98kes-mej24`, and spec `43hub-hab25` (R-6 case B, A-8) were verified directly from repository files and narrow read-only inspections. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place across the plan. Post-revision `aw ipd lint --phase review-finalize --agent` passed (exit 0, `outcome: clean`, 0 findings). Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-01` | Used `CLI` without expansion | Expands `Command-Line Interface (CLI)` on first use | Check P (`PR-004`) |
| `E-02`, `## Proposed changes` item 1, `E-04` | Left `_launch_opencode_once` override vague across `review_effort`, `export_agent_child_env`, `open_or_reuse_statusline`, and `turn_bound_expiry` | Explicitly overrides `(effective_model, effective_variant, effective_agent)` across `argv` (bypassing `review_effort`), `export_agent_child_env` (no fallback to `options.get("model")`), telemetry `extra_context["model"]`, and statusline `model`/`variant`, and skips retry when `item.get("turn_bound_expiry")` fired | Check R4 Correctness (`PR-001`) |
| `## Project conventions discovered`, `E-04`, `## Required tests / validation`, `V-04` | Cited nonexistent `render_stream.extract_host_error` and described bare `python3 -m pytest` as the full repository suite | Corrects symbol to `render_stream.host_error_of_event`, requires `0 deselected` on the targeted run, and describes bare `python3 -m pytest` accurately as the core behavioral regression tier | Check R1 / R2 / R4 (`PR-003`) |
| `## Approval and execution gate` | Unconditionally instructed `aw ipd begin` before editing code and omitted resolved-open-questions and no-hand-`git mv` rules | Makes both `aw ipd begin` and `aw ipd finalize` conditional on standalone vs worker-lane (`AW_EXECUTION_ROLE=worker`) execution, and adds resolved-open-questions (`OQ-01`, `OQ-02`), no-hand-`git mv`, and `--scope-reason`/`--scope-ack` clauses | Check R2 / S7 (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/63jod-top59.jsonl` (`plan_role: child`, `order: 2`, `set: rolefinish`, `from_backlog: 98kes-mej24`, `from_spec: 43hub-hab25`, `item_dependencies: none`, 3 `scope_paths` including the plan file and 2 code/test files), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items).

1. Yes - implements spec `43hub-hab25` R-6 case B / A-8 runtime launch-time fallback in `agent_workflows/runners/oc.py::run_opencode`, adding a durable `model-unavailable-fallback` event in `events.jsonl` and `model_fallbacks` records in `state.json`.
2. No - modifies no privacy, commit, worktree isolation, merge, or sandbox guard code.
3. No - focused 4-item feature plan touching 2 code/test files (`agent_workflows/runners/oc.py` and `tests/test_model_unavailable_fallback.py`) cleanly scoped within Set `rolefinish`.
4. Yes - `scope_paths` lists all modified files (`agent_workflows/runners/oc.py`, `tests/test_model_unavailable_fallback.py`, plus the plan file).
5. Bounded risk - a misclassified mid-turn error or unbounded retry could mask real failures or duplicate work; mitigated by gating on zero completed tool/step work in the failed log, gating on no `turn_bound_expiry`, capping fallback at one retry, and leaving frozen `state["options"]` untouched.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/meta/63jod-top59.jsonl`, `.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md` (R-6 case B, A-8), `agent_workflows/render_stream.py` (`host_error_of_event`, `scan_last_host_error`), `agent_workflows/runners/oc.py` (`run_opencode`, lines `2680-3620`: `verify_launch`, `model_key`/`variant_key`/`agent_key`, `review_effort`, `export_agent_child_env`, `extra_context["model"]`, `open_or_reuse_statusline`, `turn_bounds`, `StopNowForce`, `StopAtCheckpoint`, `StallTimeout`, `should_color`, `append_jsonl`, `save_state`, `utc_now`), `agent_workflows/ipd_lifecycle.py`, `conftest.py:131-162`, `CONTRIBUTING.md:146`, and `tests/test_oc_runipd.py`. Caught nonexistent `render_stream.extract_host_error` (`PR-003`) and three `launch_override` leakage sites (`PR-001`).

### Step R2

- Checked: `E-01`..`E-04` and `V-01`..`V-04` 1:1 bijection, `scope_paths` fence, `item_dependencies: none`, `aw ipd lint --phase author --agent` (clean) and `--phase review-finalize --agent` (clean), spec `43hub-hab25` filename date `20260912` (pre-cutover `< 20261001`), execution contract rules (conditional `aw ipd begin` and `aw ipd finalize`, `never push`, resolved open questions, no hand-`git mv`), and pytest tier descriptions. Fixed `PR-001`, `PR-002`, `PR-003`.

### Step R3

- Checked: full security and privacy rubric. Reactive detection avoids probing external/local catalogs on every healthy turn; fallback never mutates frozen `state["options"]`, never fabricates model provenance in `AW_AGENT_MODEL`/telemetry/statusline (`PR-001`), preserves the initial failed log for diagnostics, and tests run against temporary fake OpenCode scripts with zero network calls; `aw sanitize --agent` runs in `V-04`.

### Step R4

- Checked: engineering rubric (A correctness/bounded single retry/no mid-turn or max-turn retry/atomic log preservation and state save, C reuse of `render_stream.scan_last_host_error`, `append_jsonl`, `save_state`, and `run_opencode` single launch seam, D anti-regression preserving frozen `state["options"]` and `tests/test_oc_runipd.py`, E behavioral tests with fake OpenCode scripts covering all four fallback/negative-control cases, F KISS and P16 compliance, right-sizing with 4 focused E-items, and truthful `## Spec / documentation sync` pointing at dependent sibling `96yih-ruc33`). Fixed `PR-001`, `PR-003`, `PR-004`.

### Step S5

- Checked: `OQ-01` and `OQ-02` (both `Blocking: no`, `Status: resolved`), all `PR-001`..`PR-004` findings (all `FIXED`, `Low` overall Remediation Risk), and all `Deferred / out of scope` entries (two carried by siblings `77daj-nez85` and `96yih-ruc33`, two with `- Carrier-Declined:`). No new open questions or self-resolved reviewer decisions arose.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R2 Executability | `agent_workflows/runners/oc.py:2862-2872,3057-3062,3210,3336-3342,3382-3387` (`run_opencode`), plan `E-02` (`L27`), `## Proposed changes` item 1 (`L88-92`) | Three concrete `launch_override` leakage bugs in `oc.py` plus one guard gap: (1) `effective_variant` falls back to `options.get("review_effort")` on review turns (`oc.py:2864-2870`), so host-default fallback would still pass `--variant <review_effort>`; (2) `export_agent_child_env(..., model=options.get(model_key) or options.get("model"))` (`oc.py:3061`) would fall through to the unavailable `options["model"]` on host-default fallback; (3) `open_or_reuse_statusline` reads `runner_shared.launch_model_for_role(options, ...)` and `options.get(variant_key)` (`oc.py:3382-3387`); (4) retry was not explicitly guarded against `item.get("turn_bound_expiry")`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified in `E-02`, `E-04`, and `## Proposed changes` item 1 that `launch_override` sets `(effective_model, effective_variant, effective_agent)` directly across `argv` (bypassing `review_effort`), `export_agent_child_env`, `extra_context["model"]`, and statusline `model`/`variant`, and skips retry when `item.get("turn_bound_expiry")` fired (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R2 Executability / S7 Execution Contract | `agent_workflows/ipd_lifecycle.py:347-384,2347-2356` (`_emit_worker_role_refusal`, `begin_plan`), `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46`, plan `## Approval and execution gate` (`L171-177`) | Execution contract bullet 1 unconditionally instructed `aw ipd begin 63jod-top59 --actor <actor>` before editing code (which refuses with exit `2` / `AW-LIFECYCLE-ROLE-001` inside a runner-managed worker lane), and omitted resolved-open-questions confirmation, no-hand-`git mv` rule, and `--scope-reason`/`--scope-ack` discipline. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made both `aw ipd begin` and `aw ipd finalize` explicitly conditional on standalone vs worker-lane (`AW_EXECUTION_ROLE=worker`) execution, and added resolved-open-questions (`OQ-01`, `OQ-02`), no-hand-`git mv`, and `--scope-reason`/`--scope-ack` clauses (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 References / R2 Executability / R4 Testing | `agent_workflows/render_stream.py` (`host_error_of_event`, `scan_last_host_error`), `conftest.py:131-162` (`pytest_collection_modifyitems`), `CONTRIBUTING.md:146`, plan `## Project conventions discovered` (`L49`), `E-04` (`L41-43`), `## Required tests / validation` (`L114-117`), `V-04` (`L160`) | `## Project conventions discovered` cited nonexistent `render_stream.extract_host_error` instead of `render_stream.host_error_of_event`; and `E-04`, `## Required tests / validation`, and `V-04` described bare `python3 -m pytest` as the full repository suite rather than the `@pytest.mark.core` behavioral regression tier (runner merge gate) without requiring `0 deselected` on the targeted run. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `extract_host_error` to `host_error_of_event`, required `0 deselected` and `0 failed` on the targeted run, and aligned bare `python3 -m pytest` wording to the core behavioral regression tier (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | Check P / Technical Writing | `.aw/system/workflows/technical-writing/technical-writing.md` Requirement 1, plan `E-01` (`L20`) | `E-01` used `CLI` without expanding `Command-Line Interface (CLI)` on first use. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `Command-Line Interface (CLI)` on first use in `E-01` (recommendation strength: strong). |

### Decisions

No self-resolved reviewer decisions were needed for this round (all design questions were already resolved in `OQ-01` and `OQ-02`).

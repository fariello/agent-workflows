---
subject: 24mob-cif57
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/24mob-cif57.jsonl; use `aw show 24mob-cif57`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 24mob-cif57

## Subject-Path

.aw/records/plans/pending/20261209-statussetign-01-24mob-cif57-read-companion-staged-lane-metadata-logs-in-status-set-state.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code symbols, tests, and records (`agent_workflows/status_set.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/host_sandbox_profile.py`, `tests/test_review_orch_readiness_companion.py`, `tests/test_production_correction_turn.py`, `tests/test_status_set.py`, `tests/test_status_set_partial_batch.py`, `CHANGELOG.md`, backlog `58sab-hoj86`, executed IPD `95qoz-boy74`, and spec `76hik-sih74` Section 2.5d) were verified directly from repository files. Four findings (`PR-001` HIGH, `PR-002` LOW, `PR-003` MEDIUM, `PR-004` MEDIUM) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, `outcome: clean`, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` (`L14`) | Stated "This plan graduates backlog item `58sab-hoj86`" | States "This plan implements graduated backlog item `58sab-hoj86`" | Factual accuracy against `aw show 58sab-hoj86` (`status: graduated`, `PR-002`) |
| `E-01` (`L30`), `## Proposed changes` item 1 (`L107-L108`) | Cited `artifact_meta.force_in_memory_cache()` and `_meta.read` / `_meta.ephemeral_if_uninitialized` without full module paths | Uses canonical `agent_workflows/artifact_meta.py::force_in_memory_cache`, `agent_workflows/artifact_meta.py::read`, and `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized` with local `_meta` alias noted | Check P Section 11.1 canonical code citations (`PR-002`) |
| `E-04` (`L47`), `## Proposed changes` item 4 (`L120`) | Expected `--agent` refusal output to carry parsed diagnostic rule `status.orchestrator_not_ready` | Specifies the real single-orchestrator `--agent` `aw.agent/v1` `kind: "result"` payload (`outcome: "findings"`, `data.ready: false`, `data.id6: "orc001"`, `data.target_status: "reviewed"`, `orchestrator_readiness.CODE_CHILD_UNAUTHORED` (`"child-unauthored"`) in `data.finding_codes`) while noting `status.orchestrator_not_ready` as the internal step `(f)` rule | Alignment with `agent_workflows/status_set.py` (`L3384-L3433`) (`PR-001`) |
| `E-05` (`L52`, `L54`), `## Proposed changes` item 5 (`L126`), `## Spec / documentation sync` (`L154`), `V-05` (`L186`) | Shortened `CHANGELOG.md` heading to `## 2.0.0 (pending)` | Uses exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | Check P Section 11.1 exact Markdown heading citation (`PR-002`) |
| `## Required tests / validation` item 2 (`L147`), `V-04` (`L181`) | Required a detached scratch worktree unconditionally for base-commit falsification | Permits either a temporary detached scratch worktree (when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01`/`E-02` (when a hardened sandbox makes the shared git common dir read-only) | Sandbox reachability (`PR-004`) |
| `V-01` (`L166`), `V-02` (`L171`), `V-03` (`L176`) | Made test function names the validation bar without explicitly naming the pinned behavior | Names the pinned behavior and mechanism as the bar and cites each test function name as a non-binding example pointer | Check R2 re-derivation convention (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/24mob-cif57.jsonl` (`plan_role: child`, `order: 1`, `set: statussetign`, `from_backlog: 58sab-hoj86`, `blocks_release: next`, `item_dependencies: none`, `priority: medium`, `work_kind: bug`, `highest_e_allocated: "05"`, 3 `scope_paths`), plan file (5 `E-*` items across 2 task groups, 5 `V-*` items, 0 open questions).

1. No - restores compliance with the existing orchestrator review-readiness gate (`76hik-sih74` Section 2.5d) and `metadata_schema: 2` `plan_role` lookup; changes no spec, public CLI option, output schema, file format, or configuration key.
2. Yes - touches companion-lane metadata isolation in `agent_workflows/status_set.py` (`_state_for_record` and `_cached_state_for_path` rerouted context isolation via `agent_workflows/artifact_meta.py::force_in_memory_cache`) so read-only lane checks never overwrite `<companion>/state/index.db`.
3. No - focused 5-item bug fix across 2 task groups touching 3 declared files.
4. Yes - `scope_paths` in `.aw/records/meta/24mob-cif57.jsonl` declares `agent_workflows/status_set.py`, `tests/test_review_orch_readiness_companion.py`, and `CHANGELOG.md`.
5. Yes - `_state_for_record` and `run_set_command` sit on the central status-transition path for all record types; a defect could break transitions across the repository or corrupt `<companion>/state/index.db`.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/status_set.py` (`_meta_context_for_repo` `L235`, `_meta_context_for_record_path` `L242`, `_cached_states_by_path` `L292`, `_cached_state_for_path` `L356` and `alt_ctx` branch `L383-L390`, `_log_path_for_record` `L835`, `_is_log_format_record` `L844`, `_state_for_record` `L866`, `validate_transition_allowed` `L1438` and `L1464`, `_record_state` `L1686`, `_precompute_plan_staleness` `L1839`, `_prepare_status_change` `L2381`, `apply_status_change` `L2744`, single-orchestrator `--agent` refusal rendering `L3384-L3433`, `run_set_command` step `(f)` `L4810-L4902` and `_staleness_candidates` predicate `L4826-L4835`, post-apply orchestrator loop `L5647`); `agent_workflows/artifact_meta.py` (`REGISTRY["ipd"]["plan_role"]` `L270`, `open_cache` `L3527` and `records_root` check `L3565-L3575`, `_scan_repo_root` `L4669`, `ephemeral_if_uninitialized` `L6408`, `force_in_memory_cache` `L6418`, `_open_for_read` `L6554-L6571`, `read_text` `L6788-L6796`, `read` `L7045`); `agent_workflows/orchestrator_readiness.py` (`CODE_CHILD_UNAUTHORED = "child-unauthored"` `L27`/`L495`, `_read_plan_state` `L167`/`L205`, `review_readiness` `L487-L625`); `agent_workflows/runner_shared.py` (`_read_state_for_path` `L18482`/`L18543`); `agent_workflows/ipd_lint.py` (`_STATE_FIELD_TO_META` `L534`); `agent_workflows/plan_readiness.py` (`review_staleness_index` `L2468`); `agent_workflows/host_sandbox_profile.py` (`L222`); `tests/test_review_orch_readiness_companion.py` (`L1-L272`); `tests/test_production_correction_turn.py` (`_write_child_plan` `L43`, `_write_orchestrator_plan` `L140`); `tests/test_status_set.py` (`test_aw_ipd_set_approved_unready_orchestrator` `L5186-L5306`); `tests/test_status_set_partial_batch.py`; `CHANGELOG.md:7`; backlog `58sab-hoj86` (`status: graduated`); executed IPD `95qoz-boy74`; spec `76hik-sih74` Section 2.5d. Confirmed `PR-001` (`--agent` refusal payload shape mismatch) and `PR-002` (backlog status wording and exact `CHANGELOG.md` heading).

### Step R2

- Checked: `E-01..E-05` to `V-01..V-05` 1:1 bijection; `scope_paths` alignment (`agent_workflows/status_set.py`, `tests/test_review_orch_readiness_companion.py`, `CHANGELOG.md`); `item_dependencies: none` (standalone Set `statussetign`); Mermaid control-flow diagram consistency with prose (Technical Writing Standard Requirement 12); `## Approval and execution gate` execution contract (human approval gate, isolation/ordering, scope fence with `--scope-reason`/`--scope-ack` and no forbidden STOP-on-scope clause, shared-checkout safety, `aw commit` + never-push, verification honesty + no code-pinning tests, conditional runner vs standalone finalization); absence of disguised human preconditions (`IPD-Q502`); Check R2 re-derivation convention (`PR-003`); and runtime reachability of base-commit falsification under hardened sandboxed lanes (`PR-004`). Post-revision `aw ipd lint --phase review-finalize --agent` passed with 0 findings.

### Step R3

- Checked: all five full-form Security and Privacy rubric items. (1) Identity/authorization: preserves human approval (`--by-human`) and review attestation gates while closing an unintended bypass of `status.orchestrator_not_ready` on companion-staged lanes. (2) Trust-boundary inputs/secrets: no secrets; `_meta_context_for_record_path` enforces `is_relative_to` containment against resolved companion-staged and repository record roots (`agent_workflows/status_set.py:258,273`). (3) File/database safety: isolating rerouted reads with `artifact_meta.force_in_memory_cache()` prevents read-only pre-flight checks from mutating `<companion>/state/index.db` on disk, preserving lane containment. (4) Sensitive data/error minimization: no new sensitive output; `aw sanitize --agent` is required in `V-04`. (5) Privileged bypasses/abuse controls: removes a gate bypass and introduces no override flags. Zero new security defects.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/doc sync. (A) Correctness/data integrity: `_SCAN_ONCE_CONNS` keys by `(records_root, state_root)` (`agent_workflows/artifact_meta.py:6559-6569`), so rerouted in-memory reads under `force_in_memory_cache()` never collide with the base companion connection or rewrite `<companion>/state/index.db`; single-call walrus predicate in `E-02` eliminates duplicate state lookups and works for both v2 logs and v1 legacy `- Kind:` plans (`artifact_meta.py:6788-6796`). (C) Architecture: reuses canonical `_meta_context_for_record_path` and `force_in_memory_cache()` matching `orchestrator_readiness._read_plan_state` and `runner_shared._read_state_for_path`. (D) Anti-regression: preserves non-companion repos and explicit `project_context` callers; `E-03` preserves post-review demotion coverage in `test_companion_demotion_targets_lane_copy`. (E) Testing: behavioral tests cover unready refusal (corrected via `PR-001`), ready transition, direct `_state_for_record` index isolation, staleness precomputation, and base-commit falsification (made sandbox-reachable via `PR-004`). (F) KISS/UX: minimal surgical changes preventing silent gate bypass. Right-sizing: 5 small, single-concern `E-*` items across 2 task groups; each executable in one focused pass. Spec/doc sync: `CHANGELOG.md` bullet in `E-05` (exact heading fixed via `PR-002`); no spec edit needed because the change restores existing `76hik-sih74` Section 2.5d conformance.

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); all four findings (`PR-001`..`PR-004`) had `Overall: Low` Remediation Risk and were resolved and fixed directly from authoritative repository evidence. Recorded the two reversible reviewer decisions (`D-1`, `D-2`) below. Zero unresolved blocking or non-blocking open questions remain, and zero human decisions are needed.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-04` verify the `--agent` refusal output for a single unready orchestrator? | Assert the `aw.agent/v1` `kind == "result"` payload (`outcome == "findings"`, `data["ready"] is False`, `data["id6"] == "orc001"`, `data["target_status"] == "reviewed"`, `orchestrator_readiness.CODE_CHILD_UNAUTHORED` (`"child-unauthored"`) in `data["finding_codes"]`). | Keep the plan's original `parsed diagnostic rule status.orchestrator_not_ready` assertion (which fails against single-orchestrator `--agent` output), or alter `status_set.py` refusal serialization (out of scope). | `agent_workflows/status_set.py` (`L3384-L3433`), `agent_workflows/orchestrator_readiness.py:27`, `tests/test_status_set.py:5298-5305`. | yes |
| D-2 | How should `V-04` require pre-fix base-commit falsification when executing inside a hardened OS sandbox? | Permit either a temporary detached scratch worktree (removed with exit 0 when `.git` is writable) or running the new regression tests against the unmodified pre-fix `agent_workflows/status_set.py` inside the lane before applying `E-01`/`E-02`. | Mandate `git worktree add` unconditionally (fails when hardened sandboxes mount the git common dir read-only), or drop base-commit falsification (weakens regression proof). | `agent_workflows/host_sandbox_profile.py:222`. | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Check R1 References / Check R2 Executability / Check R4-E Testing | `agent_workflows/status_set.py:3384-3433`, `agent_workflows/orchestrator_readiness.py:27`, `tests/test_status_set.py:5298-5305`, plan `E-04` (`L47`) and `## Proposed changes` item 4 (`L120`) | `E-04` and `## Proposed changes` item 4 instructed the executor to assert `parsed diagnostic rule status.orchestrator_not_ready` on `aw ipd set reviewed orc001 --message APPROVE --dir <lane> --agent`. In `status_set.py:3385-3433`, an orchestrator-only refusal emits a single `kind: "result"` JSONL record (`outcome: "findings"`, `data.ready: false`, `data.finding_codes: ["child-unauthored"]`) with no `diagnostic` record and no `rule` field; the literal assertion would fail on fixed code. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` and `## Proposed changes` item 4 to assert the real `aw.agent/v1` `kind: "result"` payload (`outcome: "findings"`, `data["ready"] is False`, `data["id6"] == "orc001"`, `data["target_status"] == "reviewed"`, `orchestrator_readiness.CODE_CHILD_UNAUTHORED` (`"child-unauthored"`) in `data["finding_codes"]`) while noting `status.orchestrator_not_ready` as the internal step `(f)` refusal rule (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check P Proofreading / Check R1 References | `.aw/records/backlog/graduated/20261204-statussetign-01-58sab-hoj86-status-set-state-for-record-ignores-companion-stag.backlog.md:3`, `CHANGELOG.md:7`, plan `## Goal` (`L14`), `E-01` (`L30`), `E-05` (`L52-L54`), `## Proposed changes` (`L107-L108`, `L126`), `## Spec / documentation sync` (`L154`), `V-05` (`L186`) | `## Goal` said "graduates backlog item `58sab-hoj86`" even though `58sab-hoj86` is already `status: graduated`; `E-05`, `## Proposed changes`, `## Spec / documentation sync`, and `V-05` shortened `CHANGELOG.md`'s heading to `## 2.0.0 (pending)` instead of the exact heading text; and `E-01` / `## Proposed changes` item 1 used unanchored local `_meta` aliases. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "implements graduated backlog item `58sab-hoj86`", updated `CHANGELOG.md` references to the exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, and qualified `agent_workflows/artifact_meta.py` symbol citations in `E-01` and `## Proposed changes` item 1 (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R2 Re-derivation Convention | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`, plan `V-01` (`L166`), `V-02` (`L171`), `V-03` (`L176`) | `V-01` and `V-02` made proposed new test function names the validation bar without stating the pinned behavior and mechanism, and `V-03` cited only the test name without stating the pinned behavior, contrary to the Check R2 rule that test function names serve only as non-binding pointers alongside the required behavior. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-01`, `V-02`, and `V-03` to state the exact pinned behavior and verification mechanism as the bar while keeping each test function name as an explicit non-binding example pointer (recommendation strength: strong). |
| PR-004 | MEDIUM | IN-SCOPE | Check R2 Reachability / Sandbox Compatibility | `agent_workflows/host_sandbox_profile.py:222`, plan `## Required tests / validation` item 2 (`L147`) and `V-04` (`L181`) | `## Required tests / validation` item 2 and `V-04` part (c) unconditionally demanded a detached scratch worktree (`git worktree add`) for base-commit falsification, which fails inside hardened OS-sandboxed lanes where the shared git common dir is mounted read-only. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Required tests / validation` item 2 and `V-04` part (c) to accept either a temporary detached scratch worktree (removed with exit 0 when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01`/`E-02` when sandboxed (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 24mob-cif57 --by-human`)

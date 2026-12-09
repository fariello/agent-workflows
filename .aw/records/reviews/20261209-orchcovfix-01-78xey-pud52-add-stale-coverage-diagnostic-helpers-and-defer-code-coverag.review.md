---
subject: 78xey-pud52
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/78xey-pud52.jsonl; use `aw show 78xey-pud52`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 78xey-pud52

## Subject-Path

.aw/records/plans/pending/20261209-orchcovfix-01-78xey-pud52-add-stale-coverage-diagnostic-helpers-and-defer-code-coverag.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). Every cited module, symbol, spec section, sibling plan, backlog item, and test case (`agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/coverage_record.py`, `agent_workflows/run_selection_policy.py`, `agent_workflows/selectors.py`, `agent_workflows/status_set.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/run_preflight.py`, all four host drivers under `agent_workflows/runners/`, `tests/test_orchestrator_readiness.py`, `tests/test_freeze_time_refusal.py`, backlog `72keg-cuc75`, specs `76hik-sih74` and `52zoy-zeg35`, and Set `orchcovfix` siblings `44cot-rib46` and `56cuq-wur40`) was verified directly from repository files. Five actionable findings (`PR-001` through `PR-005`: 2 `MEDIUM`, 3 `LOW`, all `Overall: Low` Remediation Risk) were fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, `outcome: clean`, 0 findings). Zero blocking or non-blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Single run-on sentence with unexpanded `IPD` and `lint-passing executable children` | Four short active-voice sentences expanding `Implementation Plan Document (IPD)` and requiring at least one dispatchable, lint-passing executable child | Check P Requirements 1-2 (`PR-005`) and `PR-001` |
| `E-01`, `## Proposed changes` section 1 | Omitted `Iterable` import note and `OSError` guard on `orch.path.read_text` | Added `Iterable` import alongside `Mapping` and `try ... except OSError: continue` guard matching `run_coverage` | Check R2/R4 correctness (`PR-003`) |
| `E-02`, `## Proposed changes` section 2, Mermaid flowchart, `OQ-01` | Checked only `action == "execute"` and `c.id6 not in failing_ipd_ids`; used eager `retirement_cache.setdefault(...)`; listed 7 non-stale codes without "including" | Tightened child check to require dispatchable status (excluding frozen `reviewed`/`needs_input` children) and direct structure failures (`direct_failing_ipd_ids`); replaced eager `setdefault` with lazy `if setid not in retirement_cache:`; qualified non-stale code examples with "including" | Check R4 correctness (`PR-001`, `PR-002`) and Check P precision (`PR-005`) |
| `E-04`, `## Proposed changes` section 4, `V-04` | Did not test frozen `reviewed` child refusal; cited two existing test names directly | Added behavioral test case for frozen `reviewed` child (`status="reviewed"`, `needs_input=True`); framed existing test names as non-binding pointers to existing invariants; split long run-on sentence | Check R4 testing (`PR-001`), Check R2 re-derivation (`PR-004`), Check P (`PR-005`) |
| `## Spec / documentation sync` | Checked `76hik-sih74` only; used unexpanded `CLI` | Added explicit rationale for `52zoy-zeg35` Sections 1.3 and 5.2 and expanded `command-line interface (CLI)` | Check R4 spec sync (`PR-004`) and Check P Requirement 1 (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/78xey-pud52.jsonl` (`plan_role: child`, `order: 1`, `set: orchcovfix`, `from_backlog: 72keg-cuc75`, `item_dependencies: none`, `work_kind: bug`, `priority: high`, 4 `scope_paths`), plan file (4 `E-*` items across 3 task groups, 4 `V-*` items, 1 resolved non-blocking open question `OQ-01`).

1. Yes - adds three public helper functions in `agent_workflows/orchestrator_readiness.py` (`diagnostic_finding_code`, `is_coverage_stale_diagnostic`, `find_stale_orchestrators_in_sets`) consumed by sibling plan `56cuq-wur40`, and modifies the shared freeze-time preflight refusal contract in `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` across all four host runners.
2. No - touches orchestrator coverage diagnostics and startup preflight deferral only; does not modify private-data sanitizers, commit helpers, commit locks, worktree isolation, merge-to-main gates, or OS sandbox profiles.
3. No - bounded 4-item plan across 3 task groups touching 2 source modules and 2 test files.
4. Yes - `scope_paths` in `.aw/records/meta/78xey-pud52.jsonl` lists `agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `tests/test_orchestrator_readiness.py`, and `tests/test_freeze_time_refusal.py`.
5. Yes - an over-broad deferral predicate in `enforce_freeze_time_refusal` could weaken orchestrator coverage gating on direct runs, ready-to-retire Sets, or non-stale `IPD-S408` findings across all four runner hosts.

Tier: `standard`.

### Step R1

- Checked: all 13 `CODE_*` constants, `CONDITION_4_CODES`, `ReviewReadiness`, `resolve_all_set_memberships`, `_read_plan_state`, `review_readiness`, and `run_coverage` in `agent_workflows/orchestrator_readiness.py`; `initialize_run_core`, `enforce_freeze_time_refusal`, `enforce_orchestrator_shape_gate`, `enforce_orchestrator_probe_gate`, `dispatch_orchestrator_item`, `evaluate_set_retirement`, `probe_orchestrator`, `probe_cache_digest`, `_S408_CHILD_LINT_RE`, `initial_queue_status`, `item_needs_approval`, and `ORCH_REASON_FINALIZE_REFUSED` in `agent_workflows/runner_shared.py`; `_merge_orchestrator_readiness` and `C_ORCH_NOT_READY` in `agent_workflows/ipd_lint.py`; `read`, `is_current`, `COVERAGE_PASS`, and `COVERAGE_FAIL` in `agent_workflows/coverage_record.py`; `is_in_terminal_directory` in `agent_workflows/run_selection_policy.py`; `scan_once` in `agent_workflows/selectors.py`; `retire_orchestrator` in `agent_workflows/ipd_lifecycle.py`; `review_readiness` call in `agent_workflows/status_set.py`; `evaluate_queue_preflight` in `agent_workflows/run_preflight.py`; `initialize_run_core` delegation in `agent_workflows/runners/{oc,agy,codex,kiro}.py`; existing test functions in `tests/test_freeze_time_refusal.py` and `tests/test_orchestrator_readiness.py`; backlog `72keg-cuc75`; specs `76hik-sih74` Sections 2.5b, 2.5d, 2.5e and `52zoy-zeg35` Sections 1.3, 5.2; and Set `orchcovfix` siblings `44cot-rib46` and `56cuq-wur40`. Confirmed all four proposed symbols do not yet exist and all existing citations resolve accurately.

### Step R2

- Checked: 1:1 `E-01`..`E-04` to `V-01`..`V-04` bijection with concrete pasted diffs and command outputs; `scope_paths` matches all four edited files; `item_dependencies: none` is accurate (Order 01 of Set `orchcovfix`, consumed by Order 02 `56cuq-wur40`); no hardcoded mutable-tree counts; runtime-demonstration reachability satisfied (all `V-*` demands are diffs, static checks, and pytest runs); no disguised human preconditions (`IPD-Q502`); execution contract in `## Approval and execution gate` covers resolved open questions, scope fence with `--scope-reason`/`--scope-ack`, honesty rule, `aw commit` in isolated worktree without push, and conditional runner vs standalone lifecycle transition without manual `git mv`. `PR-003` and `PR-004` fixed minor import/error-handling and test-pointer clarity gaps.

### Step R3

- Checked: full security and privacy rubric. Deferral in `enforce_freeze_time_refusal` is fail-closed by allowlist (strictly `CODE_COVERAGE_STALE` on `action == "orchestrate"` entries with a dispatchable, lint-passing executable child and `evaluate_set_retirement(...).eligible is False`). Direct orchestrator targeting, ready-to-retire Sets, Sets with only frozen `reviewed` children (`PR-001`), status advancement (`status_set.py`), `aw ipd lint`, `aw check plans`, and all non-stale `IPD-S408` findings continue to hard-refuse. Downstream `enforce_orchestrator_probe_gate` (before any agent turn) and `dispatch_orchestrator_item` (`review_readiness(..., ask=True)` before `retire_orchestrator`) continue to guard coverage. `_ANSI_RE` is linear-time with no backtracking risk; stderr notice emits only `id6`, `setid`, and `aw ipd coverage <id6>` with no secrets or absolute paths.

### Step R4

- Checked: (A) Correctness: identified and fixed two concrete defects in `enforce_freeze_time_refusal` (`PR-001`: frozen `reviewed` child with `action == "execute"` / `needs_input == True` and direct structure failures bypassing `failing_ipd_ids`; `PR-002`: eager `dict.setdefault` defeating `retirement_cache`) and `OSError` / `Iterable` import handling in `find_stale_orchestrators_in_sets` (`PR-003`). (C) Architecture: reuses `resolve_all_set_memberships`, `_read_plan_state`, `coverage_record.read`/`is_current`, `review_readiness`, and `evaluate_set_retirement`; keeps all first-party imports function-local in `orchestrator_readiness.py` and lazy in `enforce_freeze_time_refusal`; matches sibling `56cuq-wur40`'s expected return tuple `(id6, setid, path, res)`. (D) Anti-regression: preserves existing `tests/test_freeze_time_refusal.py` standalone stale-coverage invariants and all hard `IPD-S408` gates. (E) Testing: behavioral-only unit and preflight tests cover happy path, ANSI/plain parsing, stale/current/absent/terminal filtering, and all five preserved refusal paths. (F) KISS/UX: small, focused 4-item plan with clear stderr recovery notice; right-sized (4 E-items across 3 task groups, 4 `scope_paths`). Spec/doc sync verified for both `76hik-sih74` and `52zoy-zeg35` (`PR-004`).

### Step S5

- Checked: pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`) aligns with backlog `72keg-cuc75` AC 2 and sibling Order 03 (`42zug-gey60`). Zero disguised prose preconditions (`IPD-Q502`), zero uncarried obligations, zero irreversible autonomous decisions, and all five findings (`PR-001`..`PR-005`) had `Overall: Low` Remediation Risk and were fixed in place. Recorded the two reversible reviewer design refinements (`D-1`, `D-2`) below. Zero human decisions remain.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `enforce_freeze_time_refusal` distinguish a dispatchable approved child from a frozen `reviewed` child (`needs_input=True`) or direct structure-preflight failure when deciding `CODE_COVERAGE_STALE` deferral? | Require `action == "execute"`, `status` in `("queued", "approved", "auto-approved")`, falsy `NEEDS_INPUT_KEY`/`needs_input`, and exclusion from both `ipd_diags` failures and direct IPD `findings` (`RUN-NOT-FOUND`, `IPD-ERROR`, `IPD-NON-CONFORMING`, `IPD-READ-ERROR`). | Keep only `action == "execute"` and `c.id6 not in failing_ipd_ids` (would falsely defer when all children are frozen `reviewed` awaiting approval, or omit stale finding when the only child is quarantined/missing). | `agent_workflows/runner_shared.py::initial_queue_status:30789`, `agent_workflows/runner_shared.py::enforce_freeze_time_refusal:27855-27947,28084-28090`, and `tests/test_freeze_time_refusal.py:554-556,799,911`. | yes |
| D-2 | Does deferring `CODE_COVERAGE_STALE` for unfinished Sets require amending spec `52zoy-zeg35` Sections 1.3 or 5.2? | No amendment required; document the rationale explicitly in `## Spec / documentation sync`. | Amend `52zoy-zeg35` (unnecessary: `52zoy-zeg35` line 343 specifies that gate 1.3 proves structure only, and every structural defect and non-stale `IPD-S408` finding still refuses at freeze time while `CODE_COVERAGE_STALE` is guarded by the run-start probe and retirement re-check). | `.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md:74-77,276-279,343`. | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | Check R4-A Correctness / Check R4-D Anti-regression | `agent_workflows/runner_shared.py::initial_queue_status:30789`, `agent_workflows/runner_shared.py::enforce_freeze_time_refusal:28084`, `tests/test_freeze_time_refusal.py:554-556` | `E-02` and `## Proposed changes` section 2 checked only `action == "execute"` and `c.id6 not in failing_ipd_ids`. A child in status `reviewed` (without `--full-auto`) also has `action == "execute"` and passes author lint, yet is frozen (`status == "reviewed"`, `needs_input == True`) and will not execute; likewise, IPDs failing via direct `findings` (`RUN-NOT-FOUND`, `IPD-ERROR`, `IPD-NON-CONFORMING`, `IPD-READ-ERROR`) are absent from `ipd_diags`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-02`, `## Proposed changes` section 2, the Mermaid flowchart, `OQ-01`, and `E-04`/`V-04` to require a dispatchable approved child (`status` in `("queued", "approved", "auto-approved")`, not `needs_input`) and to track direct IPD structure failures in `direct_failing_ipd_ids`, plus added a behavioral test case for frozen `reviewed` children (recommendation strength: strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R4-A Correctness / Check R4-C Architecture | `20261209-orchcovfix-01-78xey-pud52-add-stale-coverage-diagnostic-helpers-and-defer-code-coverag.ipd.md#Proposed changes (ordered, validatable)` (`retirement_cache.setdefault(...)`) | `## Proposed changes` section 2 used `retirement_cache.setdefault(setid, evaluate_set_retirement(repo, setid).eligible)`, which eagerly invokes `evaluate_set_retirement` before the cache lookup on every iteration instead of caching lazily. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the eager `setdefault` call with a lazy lookup (`if setid not in retirement_cache: retirement_cache[setid] = evaluate_set_retirement(repo, setid).eligible`) (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check R2-G Executability / Check R4-A Correctness | `agent_workflows/orchestrator_readiness.py:21` (`from collections.abc import Mapping`), `agent_workflows/orchestrator_readiness.py::run_coverage:1104` | `## Proposed changes` section 1 used `Iterable[str]` without noting the `Iterable` import addition to `collections.abc`, and read `orch.path.read_text(...)` without the `except OSError: continue` guard used by `run_coverage` in the same module. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Noted the `Iterable` import addition alongside `Mapping` and added `try ... except OSError: continue` around `orch.path.read_text(...)` in `E-01` and `## Proposed changes` section 1 (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check R2-G Executability / Check R4 Spec Sync | `agent_workflows/runner_shared.py::enforce_freeze_time_refusal:27749`, `.aw/records/specs/implemented/20260916-univartsel-01-52zoy-zeg35-universal-artifact-dispatch.spec.md:74-77,343` | `## Spec / documentation sync` addressed `76hik-sih74` only and omitted `enforce_freeze_time_refusal`'s governing spec `52zoy-zeg35` Sections 1.3 and 5.2; `E-04` cited two existing test function names without framing them as non-binding pointers to the underlying invariants. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `52zoy-zeg35` Sections 1.3/5.2 justification in `## Spec / documentation sync` and framed the existing test names in `E-04` and `## Proposed changes` section 4 as non-binding pointers to standalone stale-coverage invariants (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | Check P Proofreading (Technical Writing Standard) | `20261209-orchcovfix-01-78xey-pud52-add-stale-coverage-diagnostic-helpers-and-defer-code-coverag.ipd.md#Goal`, `#Detailed Implementation Checklist (TODO)`, `#Open questions` | Long multi-clause sentences in `## Goal`, `E-01`..`E-04`, and `OQ-01`, unexpanded first-use acronyms (`IPD`, `CLI`), and an unqualified 7-code parenthetical list in `E-02` for "all non-stale `IPD-S408` codes" (out of 12 non-stale codes). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split long sentences into short active-voice sentences, expanded `Implementation Plan Document (IPD)` and `command-line interface (CLI)` on first use, qualified the non-stale code list with "including", and synchronized the Mermaid flowchart with the tightened predicate (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`

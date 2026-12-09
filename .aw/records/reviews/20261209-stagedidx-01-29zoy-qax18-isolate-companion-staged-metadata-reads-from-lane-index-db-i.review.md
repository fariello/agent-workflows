---
subject: 29zoy-qax18
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/29zoy-qax18.jsonl; use `aw show 29zoy-qax18`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 29zoy-qax18

## Subject-Path

.aw/records/plans/pending/20261209-stagedidx-01-29zoy-qax18-isolate-companion-staged-metadata-reads-from-lane-index-db-i.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code symbols, tests, and records (`agent_workflows/coverage_record.py`, `agent_workflows/check_engine.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/lane_containment.py`, `agent_workflows/project_context.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/production_checks.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `tests/test_orch_readiness_companion_membership.py`, `tests/test_coverage_record.py`, `tests/test_check_engine_warnings_perf.py`, `CHANGELOG.md`, backlog `52kaj-beg23`, and executed IPD `35gor-cik42`) were verified directly from repository files. Three findings (`PR-001` LOW, `PR-002` MEDIUM, `PR-003` MEDIUM) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, `outcome: clean`, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` (`L12`) | Stated "graduates backlog item `52kaj-beg23`" and used unqualified `artifact_meta.force_in_memory_cache()` | States "implements graduated backlog item `52kaj-beg23`" and cites `agent_workflows/artifact_meta.py::force_in_memory_cache` | Factual accuracy against `aw show 52kaj-beg23` (`status: graduated`) and Check P Section 11.1 (`PR-001`) |
| `E-04` (`L45`, `L47`), `## Proposed changes` item 4 (`L112`), `## Spec / documentation sync` (`L140`), `V-04` (`L167`) | Shortened `CHANGELOG.md` heading to `## 2.0.0 (pending)` | Uses exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | Check P Section 11.1 exact Markdown heading citation (`PR-001`) |
| `## Proposed changes` items 1-2 (`L92`, `L96-L98`) | Cited local `_meta.*` aliases without module anchors | Anchors `_meta` calls to `agent_workflows/artifact_meta.py` symbols while noting the local alias | Check P Section 11.1 canonical code citations (`PR-001`) |
| `V-01` (`L152`), `V-02` (`L157`), `V-03` (`L162`) | Made proposed new test function names the validation bar without stating the pinned behavior | Names the pinned index-isolation behaviors and direct read-only `sqlite3` verification mechanism as the bar, citing test names as non-binding example pointers | Check R2 re-derivation convention (`PR-002`) |
| `## Required tests / validation` item 2 (`L133`), `V-03` (`L162`) | Unconditionally demanded a temporary detached scratch worktree for base-commit falsification | Permits either a temporary detached scratch worktree (removed with exit 0 when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01`/`E-02` when a hardened sandbox makes the git common dir read-only | Sandbox reachability (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/29zoy-qax18.jsonl` (`plan_role: child`, `order: 1`, `set: stagedidx`, `from_backlog: 52kaj-beg23`, `blocks_release: next`, `item_dependencies: none`, `priority: medium`, `work_kind: bug`, `highest_e_allocated: "04"`, 4 `scope_paths`), plan file (4 `E-*` items across 2 task groups, 4 `V-*` items, 0 open questions).

1. No - restores companion-records cache isolation without changing any spec, public CLI option, output schema, file format, or configuration key.
2. Yes - touches companion-staged lane metadata cache isolation in `agent_workflows/coverage_record.py` and `agent_workflows/check_engine.py` so staged lane reads never overwrite `<lane>/.aw/state/index.db`.
3. No - focused 4-item bug fix across 2 task groups touching 4 declared files.
4. Yes - `scope_paths` in `.aw/records/meta/29zoy-qax18.jsonl` declares `agent_workflows/check_engine.py`, `agent_workflows/coverage_record.py`, `tests/test_companion_staged_index_isolation.py`, and `CHANGELOG.md`.
5. Yes - `check_engine.py` and `coverage_record.py` sit on core `aw check` and orchestrator coverage gate paths; a defect in context routing or caching could break metadata reads across `aw check` or corrupt `<lane>/.aw/state/index.db`.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/coverage_record.py` (imports `L16-L24` confirming no `contextlib`, `_context_for_plan_path` `L51-L79`, `_resolve_log_state_and_history` `L82-L145` lacking `force_in_memory_cache()`, `read` `L169`, `is_current` `L250`, `write` `L322` calling `_context_for_plan_path` at `L409`); `agent_workflows/check_engine.py` (imports `L20-L44` confirming no `contextlib`, all `companion_staged_records_root` and `_Staged*` sites at `L1312`, `L6759-L6889`, `L6892-L6965`, `L6968-L7073`, `L7321`, `L7383`, confirming `_meta_records_with_fields`, `_meta_state_for_path`, and `_meta_state_map` are the sole `artifact_meta` staged-context readers and all three omit `force_in_memory_cache()`); `agent_workflows/artifact_meta.py` (`open_cache` `L3527`, `ephemeral_if_uninitialized` `L6408`, `force_in_memory_cache` `L6418`, `_open_for_read` `L6554-L6571`); `agent_workflows/lane_containment.py` (`companion_staged_records_root` `L697-L726`); `agent_workflows/project_context.py` (`record_owner_root` `L1542`); `agent_workflows/orchestrator_readiness.py` (`_read_plan_state` `L205`, `resolve_all_set_memberships` `L285`); `agent_workflows/runner_shared.py` (`_read_state_for_path` `L18543`, `_StagedExternalMetaCtx` `L10786`, `_StagedPromoteMetaCtx` `L51484`); `agent_workflows/production_checks.py` (`_StagedProdMetaCtx` `L182`); `agent_workflows/ipd_authoring.py` (`_StagedScaffoldCtx` `L683`); `agent_workflows/hooks/ipd_dependency_statement_gate.py` (`_StagedReadAtCtx` `L164`); `agent_workflows/host_sandbox_profile.py` (`L222`); `tests/test_orch_readiness_companion_membership.py` (`L1-L160`, `L480-L564`); existence of `tests/test_coverage_record.py` and `tests/test_check_engine_warnings_perf.py`; absence of `tests/test_companion_staged_index_isolation.py`; `CHANGELOG.md:7`; backlog `52kaj-beg23` (`status: graduated`); executed IPD `35gor-cik42`. Confirmed `PR-001` (backlog status wording, exact `CHANGELOG.md` heading, and qualified `artifact_meta` symbol citations).

### Step R2

- Checked: `E-01..E-04` to `V-01..V-04` 1:1 bijection; `scope_paths` alignment (`agent_workflows/check_engine.py`, `agent_workflows/coverage_record.py`, `tests/test_companion_staged_index_isolation.py`, `CHANGELOG.md`); `item_dependencies: none` (standalone Set `stagedidx`); Mermaid control-flow diagram consistency with text (Technical Writing Standard Requirement 12); complete `## Approval and execution gate` execution contract (human approval gate, isolation/ordering, scope fence with `--scope-reason`/`--scope-ack` and no forbidden STOP-on-scope clause, shared-checkout safety, `aw commit` + never-push, verification honesty + no code-pinning tests, conditional runner vs standalone finalization); absence of disguised human preconditions (`IPD-Q502`); Check R2 re-derivation convention (`PR-002`); and runtime reachability of base-commit falsification inside hardened OS-sandboxed lanes (`PR-003`). Post-revision `aw ipd lint --phase review-finalize --agent` passed with 0 findings.

### Step R3

- Checked: all five full-form Security and Privacy rubric items. (1) Identity/authorization: read-only cache isolation does not alter approval or attestation gates. (2) Trust-boundary inputs/secrets: no secrets; staged record redirection remains gated by `lane_containment.companion_staged_records_root` (requiring `.aw/state/companion-staged-baseline.json`, a non-symlink `.aw/records` directory, and an external records backend with a distinct records root). (3) File/database safety: entering `artifact_meta.force_in_memory_cache()` prevents read-only staged lane lookups from overwriting `<lane>/.aw/state/index.db` on disk, upholding lane cache isolation. (4) Sensitive data/error minimization: no new logging; `aw sanitize --agent` required in `V-03`. (5) Privileged bypasses/abuse controls: none introduced; negative unmarked-lane control test verifies unactivated `.aw/records` directories stay ignored. Zero new security defects.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/doc sync. (A) Correctness/data integrity: `_SCAN_ONCE_CONNS` keys by `(records_root, state_root)` (`agent_workflows/artifact_meta.py:6559-6569`), so canonical companion and staged lane queries coexist cleanly inside a shared `scan_once()` scope without overwriting `<lane>/.aw/state/index.db`; hoisting `_staged_ctx` and `scan_once()` outside the staged file loop in `_meta_records_with_fields` also avoids redundant per-file cache rebuilds. (C) Architecture: reuses canonical `artifact_meta.force_in_memory_cache()` matching `orchestrator_readiness` and `runner_shared`, and preserves `_context_for_plan_path` for `coverage_record.write`. (D) Anti-regression: preserves non-staged, unmarked-lane, and non-companion behavior; covers nested `scan_once()` and `repo=None` owner resolution. (E) Testing: direct read-only `sqlite3` inspection before any subsequent `artifact_meta` call prevents self-healing reads from masking cache corruption (re-derivation wording fixed via `PR-002`, sandbox reachability fixed via `PR-003`). (F) KISS/UX: minimal surgical edits with no unnecessary cache-architecture changes. Right-sizing: 4 focused single-concern `E-*` items across 2 task groups; each executable in one pass. Spec/doc sync: `CHANGELOG.md` bullet in `E-04` (exact heading fixed via `PR-001`); no spec changes needed.

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); all three findings (`PR-001`..`PR-003`) had `Overall: Low` Remediation Risk and were fixed directly from authoritative repository evidence. Recorded the one reversible reviewer decision (`D-1`) below. Zero unresolved blocking or non-blocking open questions remain, and zero human decisions are needed.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `V-03` require pre-fix base-commit falsification when executing inside a hardened OS sandbox? | Permit either a temporary detached scratch worktree (removed with exit 0 when `.git` is writable) or running `tests/test_companion_staged_index_isolation.py` against the unmodified pre-fix `agent_workflows/coverage_record.py` and `agent_workflows/check_engine.py` inside the lane before applying `E-01`/`E-02`. | Mandate `git worktree add` unconditionally (fails when hardened sandboxes mount the git common dir read-only), or drop base-commit falsification (weakens regression proof). | `agent_workflows/host_sandbox_profile.py:222`. | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P Proofreading / Check R1 References | `.aw/records/backlog/graduated/20261208-companion-01-52kaj-beg23-companion-staged-reads-in-check-engine-meta-record.backlog.md:3`, `CHANGELOG.md:7`, plan `## Goal` (`L12`), `E-04` (`L45-L47`), `## Proposed changes` (`L92`, `L96-L98`, `L112`), `## Spec / documentation sync` (`L140`), `V-04` (`L167`) | `## Goal` stated "graduates backlog item `52kaj-beg23`" even though `52kaj-beg23` is already `status: graduated`; `E-04`, `## Proposed changes` item 4, `## Spec / documentation sync`, and `V-04` shortened `CHANGELOG.md`'s heading to `## 2.0.0 (pending)` instead of the exact heading text; and `## Proposed changes` items 1-2 used unanchored `_meta.*` aliases. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "implements graduated backlog item `52kaj-beg23`", updated all `CHANGELOG.md` references to the exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, and anchored `agent_workflows/artifact_meta.py` symbol citations (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R2 Re-derivation Convention | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`, plan `V-01` (`L152`), `V-02` (`L157`), `V-03` (`L162`) | `V-01`, `V-02`, and `V-03` part (c) used proposed new test function names as the validation bar without stating the pinned index-isolation behaviors and direct read-only `sqlite3` verification mechanism, contrary to the Check R2 rule that test function names serve only as non-binding pointers. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-01`, `V-02`, and `V-03` part (c) to demand the pinned behaviors and direct read-only `sqlite3` verification mechanism while citing each test function name as a non-binding example pointer (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R2 Reachability / Sandbox Compatibility | `agent_workflows/host_sandbox_profile.py:222`, plan `## Required tests / validation` item 2 (`L133`) and `V-03` (`L162`) | `## Required tests / validation` item 2 and `V-03` part (c) unconditionally required creating a detached scratch worktree (`git worktree add`) for base-commit falsification, which fails inside hardened OS-sandboxed lanes where the shared git common dir is mounted read-only. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Required tests / validation` item 2 and `V-03` part (c) to accept either a temporary detached scratch worktree (removed with exit 0 when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01`/`E-02` when sandboxed (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 29zoy-qax18 --by-human`)

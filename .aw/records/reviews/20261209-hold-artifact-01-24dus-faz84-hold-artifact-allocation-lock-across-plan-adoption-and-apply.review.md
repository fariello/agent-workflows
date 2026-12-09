---
subject: 24dus-faz84
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/24dus-faz84.jsonl; use `aw show 24dus-faz84`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 24dus-faz84

## Subject-Path

.aw/records/plans/pending/20261209-hold-artifact-01-24dus-faz84-hold-artifact-allocation-lock-across-plan-adoption-and-apply.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code symbols, tests, and records (`agent_workflows/artifact_adopt.py`, `agent_workflows/artifact_core.py`, `agent_workflows/research_cmd.py`, `agent_workflows/prompts.py`, `agent_workflows/command_surface.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/host_sandbox_profile.py`, `tests/test_artifact_adopt.py`, `tests/test_artifact_id_allocator.py`, `tests/test_artifact_id_remaining_minters.py`, `tests/test_cutover_log_readiness_status_refs_adopt.py`, `CHANGELOG.md`, backlog `50jap-nep71`, and specification `76yeh-wib20` `R3.3`-`R3.5` and `AC-5`) were verified directly from repository files. Three findings (`PR-001` LOW, `PR-002` MEDIUM, `PR-003` MEDIUM) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, `outcome: clean`, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` (`L12`) | Stated "graduates open backlog item `50jap-nep71`" | States "implements graduated backlog item `50jap-nep71`" | Factual accuracy against `aw show 50jap-nep71` (`status: graduated`, `PR-001`) |
| `E-03` (`L41`, `L43`), `## Proposed changes` item 3 (`L108`), `## Spec / documentation sync` (`L137`), `V-03` (`L159`) | Shortened `CHANGELOG.md` heading to `## 2.0.0 (pending)` | Uses exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | Check P Section 11.1 exact Markdown heading citation (`PR-001`) |
| `V-01` (`L149`), `V-02` (`L154`) | Cited `AllocationLockTests`, `"all six AllocationLockTests methods"`, and proposed test function names as the validation bar without stating the pinned behaviors | Explicitly demands the pinned lock-ownership, timeout-refusal, lock-free preview, pre-lock refusal, error-release, and concurrent linked-worktree behaviors while citing test class/method names as non-binding example pointers | Check R2 re-derivation convention (`PR-002`) |
| `## Required tests / validation` item 2 (`L128`), `V-02` (`L154`) | Unconditionally required a temporary detached scratch worktree for base-commit falsification | Permits either a temporary detached scratch worktree (removed with exit `0` when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01` when a hardened sandbox makes the shared git common dir read-only | Sandbox reachability (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/24dus-faz84.jsonl` (`plan_role: child`, `order: 1`, `set: hold-artifact`, `from_backlog: 50jap-nep71`, `blocks_release: next`, `item_dependencies: none`, `priority: medium`, `work_kind: bug`, `highest_e_allocated: "03"`, 3 `scope_paths`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 0 open questions).

1. No - completes conformance with already-approved specification `76yeh-wib20` (`R3.3`, `R3.4`, `R3.5`, `AC-5`) without modifying any spec, CLI flag, schema, or exit-code contract (`command_surface.py:715` already declares `exit_contract=(0, 2)` for `adopt`).
2. Yes - modifies cross-worktree lock coordination (`artifact_core.artifact_allocation_lock` / `artifact_id_alloc.lock`) in `agent_workflows/artifact_adopt.py::run_adopt`.
3. No - focused 3-item bug fix across 3 task groups touching 3 declared files.
4. Yes - `scope_paths` in `.aw/records/meta/24dus-faz84.jsonl` declares `agent_workflows/artifact_adopt.py`, `tests/test_artifact_adopt.py`, and `CHANGELOG.md`.
5. Yes - a locking error (re-entrant deadlock, unreleased lock on failure, or lock-file creation during preview) could wedge `aw adopt --apply`, dirty preview runs, or permit duplicate IDs across linked Git worktrees.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/artifact_adopt.py` (`plan_adoption` `L1604`, `apply_adoption` `L2029-L2124`, `run_adopt` `L2399-L2730` confirming zero `artifact_allocation_lock` calls anywhere in `artifact_adopt.py` or `artifact_meta.py`, pre-lock checks at `L2431-L2469`, `_emit("cannot-run", 2, ...)` at `L2415-L2429`, preview branch at `L2549-L2616`, and `apply_adoption` call at `L2618-L2626`); `agent_workflows/artifact_core.py` (`_draw_id10_candidate` `L157`, `artifact_allocation_lock` `L359-L411` confirming non-re-entrant `platform_lock.acquire`, `ArtifactIdAllocationError` on timeout, release in `finally`, and `<control_root>/state/runtime/locks/artifact_id_alloc.lock` path); `agent_workflows/research_cmd.py` (`_mint_research_id6` `L58-L69` passing `hold_lock=False`, `run_new` `L1246-L1254` and `run_new_comparison` `L1310` holding `artifact_allocation_lock` on `--apply`); `agent_workflows/prompts.py` (`plan_new` `L267`, `hold_lock=False` `L410`); `agent_workflows/command_surface.py:715` (`command="adopt"`); `agent_workflows/host_sandbox_profile.py:222`; `tests/test_artifact_adopt.py` (`_AdoptRepo` `L57-L107` using `redirect_stdout`/`redirect_stderr`); existence of `tests/test_artifact_id_allocator.py`, `tests/test_artifact_id_remaining_minters.py`, and `tests/test_cutover_log_readiness_status_refs_adopt.py`; `CHANGELOG.md:7`; backlog `50jap-nep71` (`status: graduated`); and specification `76yeh-wib20` (`status: approved`, `AC-5`, `## Honest limits`). Confirmed `PR-001` (backlog status wording and exact `CHANGELOG.md` heading).

### Step R2

- Checked: `E-01..E-03` to `V-01..V-03` 1:1 bijection; `scope_paths` alignment (`agent_workflows/artifact_adopt.py`, `tests/test_artifact_adopt.py`, `CHANGELOG.md`); `item_dependencies: none` (standalone Set `hold-artifact`); Mermaid control-flow diagram consistency with prose (Technical Writing Standard Requirement 12); complete `## Approval and execution gate` execution contract (human approval gate, isolation/ordering, scope fence with `--scope-reason`/`--scope-ack` and no forbidden STOP-on-scope clause, shared-checkout safety, `aw commit` + never-push, verification honesty + no code-pinning tests, conditional runner vs standalone finalization); absence of disguised human preconditions (`IPD-Q502`); Check R2 re-derivation convention (`PR-002`); and sandbox reachability of pre-fix base-commit falsification (`PR-003`). Post-revision `aw ipd lint --phase review-finalize --agent` passed with 0 findings.

### Step R3

- Checked: all five full-form Security and Privacy rubric items. (1) Identity/authorization: preserves `--allow-leaks` interactive TTY / `--yes` pre-lock gate (`artifact_adopt.py:2457-2469`) and bulk-adoption refusal (`L2441-L2455`) before any lock acquisition. (2) Trust-boundary inputs/secrets: lock path is derived from `checkout_control_root` / `home_state_project_root` inside `artifact_core.artifact_allocation_lock`, never from untrusted drop content; preview remains read-only and creates zero lock files. (3) File/lock safety: non-re-entrant lock ordering is strictly outer `artifact_id_alloc.lock` -> inner per-record `meta-<id>.lock` (verified zero nested `artifact_allocation_lock` calls inside `plan_adoption`, `apply_adoption`, or `artifact_meta`), and context-manager `finally` guarantees release on refusal or exception. (4) Sensitive data/error minimization: lock timeout surfaces structured exit-`2` `cannot-run` without stack trace or leaked drop text; `aw sanitize --agent` required in `V-02`. (5) Privileged bypasses/abuse controls: closes cross-worktree TOCTOU duplicate-ID window; adds no bypass flag. Zero new security defects.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/doc sync. (A) Correctness/data integrity: holding `artifact_allocation_lock(repo_root)` across both `plan_adoption` and `apply_adoption` closes the TOCTOU window cleanly while preserving `apply_adoption`'s write-then-remove safety ordering and rollback; catching `ArtifactIdAllocationError` handles both lock-wait timeouts and retry-budget exhaustion cleanly with exit `2`. (C) Architecture: matches the canonical `research_cmd.run_new` / `run_new_comparison` locking pattern (`research_cmd.py:1246-1255`) and keeps `plan_adoption` lock-free for previews. (D) Anti-regression: preserves preview lock-freedom, `--retype`, `--json`/`--agent` output, and partial-removal warning semantics. (E) Testing: covers continuous lock ownership across both phases, timeout refusal without writes, lock-free preview without lock file creation, pre-lock refusal ordering, lock release on plan/apply errors, and concurrent linked-worktree adoption with stale `index.db` (re-derivation wording fixed via `PR-002`; sandbox reachability fixed via `PR-003`). (F) KISS/UX: minimal surgical change inside `run_adopt`. Right-sizing: 3 focused, single-concern `E-*` items across 3 task groups; each executable in one pass. Spec/doc sync: `CHANGELOG.md` bullet in `E-03` (exact heading fixed via `PR-001`); no spec edit needed because this completes compliance with already-approved `76yeh-wib20`.

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); all three findings (`PR-001`..`PR-003`) had `Overall: Low` Remediation Risk and were fixed directly from authoritative repository evidence. Recorded the one reversible reviewer decision (`D-1`) below. Zero unresolved blocking or non-blocking open questions remain, and zero human decisions are needed.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `V-02` require pre-fix base-commit falsification when executing inside a hardened OS sandbox? | Permit either a temporary detached scratch worktree (removed with exit `0` when `.git` is writable) or running the new lock-ownership, timeout-refusal, and concurrent linked-worktree tests against unmodified pre-fix `agent_workflows/artifact_adopt.py` inside the lane before applying `E-01`. | Mandate `git worktree add` unconditionally (fails when hardened sandboxes mount the shared git common dir read-only), or drop base-commit falsification (weakens regression proof). | `agent_workflows/host_sandbox_profile.py:222`. | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P Proofreading / Check R1 References | `.aw/records/backlog/graduated/20261205-hold-artifact-01-50jap-nep71-hold-artifact-allocation-lock-across-plan-adoption.backlog.md:3`, `CHANGELOG.md:7`, plan `## Goal` (`L12`), `E-03` (`L41-L43`), `## Proposed changes` item 3 (`L108`), `## Spec / documentation sync` (`L137`), `V-03` (`L159`) | `## Goal` described backlog item `50jap-nep71` as "open" ("graduates open backlog item `50jap-nep71`") even though it is already `status: graduated`, and `E-03`, `## Proposed changes` item 3, `## Spec / documentation sync`, and `V-03` shortened `CHANGELOG.md`'s heading to `## 2.0.0 (pending)` instead of the exact heading text. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "implements graduated backlog item `50jap-nep71`" and updated all `CHANGELOG.md` references to the exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R2 Re-derivation Convention | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`, plan `V-01` (`L149`), `V-02` (`L154`) | `V-01` and `V-02` used a test class name, a collected test count (`"all six AllocationLockTests methods"`), and proposed test function names as the validation bar without stating the pinned behaviors, contrary to Check R2's rule that collected counts and test names serve only as non-binding pointers. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-01` and `V-02` to demand the pinned lock-ownership, timeout-refusal, lock-free preview, pre-lock refusal, error-release, and concurrent linked-worktree behaviors while citing test class and method names as non-binding example pointers (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R2 Reachability / Sandbox Compatibility | `agent_workflows/host_sandbox_profile.py:222`, plan `## Required tests / validation` item 2 (`L128`) and `V-02` (`L154`) | `## Required tests / validation` item 2 and `V-02` part (b) unconditionally required creating a detached scratch worktree (`git worktree add`) for base-commit falsification, which fails inside hardened OS-sandboxed lanes where the shared git common dir is mounted read-only. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Required tests / validation` item 2 and `V-02` part (b) to accept either a temporary detached scratch worktree (removed with exit `0` when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01` when sandboxed (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 24dus-faz84 --by-human`)

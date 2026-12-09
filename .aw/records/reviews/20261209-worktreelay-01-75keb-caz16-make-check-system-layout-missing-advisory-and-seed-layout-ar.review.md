---
subject: 75keb-caz16
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/75keb-caz16.jsonl; use `aw show 75keb-caz16`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 75keb-caz16

## Subject-Path

.aw/records/plans/pending/20261209-worktreelay-01-75keb-caz16-make-check-system-layout-missing-advisory-and-seed-layout-ar.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `complex` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited files, symbols, tests, and records (`agent_workflows/check_engine.py`, `agent_workflows/worktree_lease.py`, `agent_workflows/doctor.py`, `agent_workflows/host_sandbox_profile.py`, `.aw/.gitignore`, `.aw/system/VERSION`, specification `69pev-qin86` Sections 2.3/6.1/6.2, `tests/test_cli_layout.py`, `tests/test_worktree_lease.py`, `tests/test_worktree_lease_stdlib_only.py`, `tests/test_doctor.py`, `tests/test_check_finding_path_relativity.py`, `tests/test_renderer_boundary.py`, `tests/test_system_root_accessor.py`, `tests/test_run_preflight.py`, `CHANGELOG.md`, backlog `19kat-quh92`, completed backlog `10jag-qey94`, and live `aw check all --agent` reproduction confirming `errors: 0, warning: 1, info: 50`, exit `1`) were verified directly. Four findings (`PR-001` MEDIUM, `PR-002` LOW, `PR-003` MEDIUM, `PR-004` MEDIUM) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, `outcome: clean`, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` (`L12`) | Stated "graduates backlog item `19kat-quh92`" | States "implements graduated backlog item `19kat-quh92`" | Factual accuracy against `aw show 19kat-quh92` (`status: graduated`, `PR-002`) |
| `E-05` (`L49`, `L51`), `## Proposed changes` item 5 (`L145`), `## Spec / documentation sync` (`L175`), `V-05` (`L206`) | Shortened `CHANGELOG.md` heading to `## 2.0.0 (pending)` | Uses exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | Check P Section 11.1 exact Markdown heading citation (`PR-002`) |
| `## Proposed changes` item 4 (`L135-L137`) | Told executor to assert `aw check all --dir ... --agent` emits `check.system-layout-missing` / `check.system-layout-drift` "at `info`/`warning` severity" without distinguishing `--agent`'s `diagnostics` shape from `findings_by_severity` | Specifies exact `--agent` assertions (`rule` in `diagnostics`, counts in `findings_by_severity`) alongside per-finding `.severity` on `check_system_layout(...)` and `doctor.inspect_repo(...).diagnostics` | Alignment with real `aw check all --agent` JSONL schema (`PR-001`) |
| `V-01` (`L186`), `V-02` (`L191`) | Cited test class names as the validation bar without stating the pinned behaviors | Explicitly names the pinned behaviors (contrastive severity/exit-code pair, workspace states, and create/adopt/skip worktree seeding) with test class names as non-binding example pointers | Check R2 re-derivation convention (`PR-003`) |
| `## Required tests / validation` item 2 (`L166`), `V-04` (`L201`) | Unconditionally required a temporary detached scratch worktree for base-commit falsification | Permits either a temporary detached scratch worktree (removed with exit `0` when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01` when a hardened sandbox makes the shared git common dir read-only | Sandbox reachability (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/75keb-caz16.jsonl` (`plan_role: child`, `order: 1`, `set: worktreelay`, `from_backlog: 19kat-quh92`, `blocks_release: next`, `item_dependencies: none`, `priority: medium`, `work_kind: bug`, `highest_e_allocated: "05"`, 7 `scope_paths`), plan file (5 `E-*` items across 2 task groups, 5 `V-*` items, 0 open questions).

1. Yes - amends specification `69pev-qin86` Sections 2.3 and 6.2 and changes the `aw check all` / `aw doctor` exit-code contract for `check.system-layout-missing` (`warning` -> `info`).
2. Yes - modifies `agent_workflows/worktree_lease.py::allocate_worktree` (worktree isolation/allocation) to seed gitignored layout artifacts.
3. No - focused 5-item bug fix across 2 task groups touching 2 production modules, 1 specification + metadata log, 2 test files, and `CHANGELOG.md`.
4. Yes - `scope_paths` in `.aw/records/meta/75keb-caz16.jsonl` declares all 7 modified paths (using a status-agnostic `**` spec glob).
5. Yes - changes check-engine exit-code semantics affecting `aw check all` and `aw doctor`, amends an implemented specification, and writes files during worktree allocation.

Tier: `complex`.

### Step R1

- Checked: `agent_workflows/check_engine.py` (`RULE_REGISTRY` `L766-L786` confirming `check.system-layout-missing` and `check.system-layout-drift` both currently `warning`, `check_system_layout` `L5930-L6068`); `agent_workflows/worktree_lease.py` (stdlib-only top-level imports `L26-L39`, `_seed_worktree_index_db` `L1068-L1119`, `allocate_worktree` adoption branch `L1182` and creation branch `L1242`); `agent_workflows/doctor.py` (`inspect_repo` `L2346-L2400` confirming `exit_code = core.drift_exit_code(report.all_drift)` and `status = "clean" if exit_code == 0 else "findings"`, plus per-diagnostic `.severity`); `agent_workflows/host_sandbox_profile.py` (`L222`); `.aw/.gitignore` (`system/layout.json`, `system/layout.schema.json`, `check.stale-index-missing` precedent); `git ls-files .aw/system/VERSION` (tracked); specification `69pev-qin86` Sections 2.3 (`L44-L68`), 6.1 (`L393-L405`), and 6.2 (`L407-L412`); `aw specs note --help`; `tests/test_cli_layout.py` (`L1-L45`, `L419-L603`); `tests/test_worktree_lease_stdlib_only.py`; `tests/test_doctor.py` (`L31-L65`); `tests/test_check_finding_path_relativity.py` (`L190-L221`); `tests/test_renderer_boundary.py` (`L115-L145`); `tests/test_system_root_accessor.py` (`L191-L249`); `tests/test_run_preflight.py` (`L1286-L1345`); `CHANGELOG.md:7`; backlog `19kat-quh92` (`status: graduated`); completed backlog `10jag-qey94`; and live `aw check all --agent` output (`exit: 1`, `findings_by_severity: {error: 0, warning: 1, info: 50}`, sole warning `check.system-layout-missing` on `.aw/system/layout.json`, with `diagnostics[]` items carrying `{"location", "rule"}` only). Confirmed `PR-001` (`--agent` diagnostics schema clarification) and `PR-002` (backlog status wording and exact `CHANGELOG.md` heading).

### Step R2

- Checked: `E-01..E-05` to `V-01..V-05` 1:1 bijection; `scope_paths` alignment across all 7 paths (including status-agnostic `**` spec glob verified clean via `aw check plans --agent 75keb-caz16`); `item_dependencies: none` (standalone Set `worktreelay`); canonical no-error-added proof shape (contrastive registry + `drift_exit_code` pair for `info` exit 0 vs `warning` exit 1 plus live `aw check all --agent`); Mermaid flowchart consistency with prose (Technical Writing Standard Requirement 12); complete `## Approval and execution gate` execution contract (human approval gate, isolation/ordering, scope fence with `--scope-reason`/`--scope-ack` and no forbidden STOP-on-scope clause, shared-checkout safety, `aw commit` + never-push, verification honesty + no code-pinning tests, conditional runner vs standalone finalization); absence of disguised human preconditions (`IPD-Q502`); Check R2 re-derivation convention (`PR-003`); and sandbox reachability of pre-fix base-commit falsification (`PR-004`). Post-revision `aw ipd lint --phase review-finalize --agent` passed with 0 findings.

### Step R3

- Checked: all five full-form Security and Privacy rubric items. (1) Identity/authorization: downgrading `check.system-layout-missing` to `info` weakens no security, secret-scanning, or authorization gate; `check.system-layout-drift` remains `warning` (exit 1) so tampered, malformed, or stale emitted layout files still fail closed. (2) Trust-boundary inputs/secrets: `_seed_worktree_layout_artifacts` validates JSON parsing, dict type, and exact `framework_version == wt_version` match before copying, writes bytes atomically via temp file + `os.chmod(..., 0o644)` + `os.replace` (never creating symlinks), and checks `git check-ignore -q` inside `wt_path` so unignored repositories never gain untracked files. (3) File/command safety: invokes only `_git(wt_path, ["check-ignore", "-q", rel_path])` with fixed relative paths and no shell interpolation; cleans up temporary files on `OSError`. (4) Sensitive data/error minimization: no sensitive data logged; `test_check_finding_path_relativity.py` and `aw sanitize --agent` remain verified in `V-04`. (5) Privileged bypasses/abuse controls: preserves `engine.install_into_repo` as sole emission site and preserves read-only check semantics. Zero new security defects.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/doc sync. (A) Correctness/data integrity: atomic temp-file + `os.replace` seeding with version-match check prevents seeding stale primary-checkout layout files into lanes cut from older `base_commit`s; non-raising wrapper ensures worktree allocation cannot break on filesystem anomalies. (C) Architecture: mirrors `_seed_worktree_index_db` in `worktree_lease.py`, preserves stdlib-only module imports (verified by `tests/test_worktree_lease_stdlib_only.py`), and follows the `.aw/.gitignore` `check.stale-index-missing` advisory precedent. (D) Anti-regression: preserves `check.system-layout-drift` at `warning`, preserves silence when `.aw/system/VERSION` is absent, preserves `test_check_finding_path_relativity.py`, `test_run_preflight.py`, `test_doctor.py`, `test_renderer_boundary.py`, and `test_system_root_accessor.py`. (E) Testing: real `git clone`, manual `git worktree add`, `allocate_worktree` create/adopt/mismatch-skip/unignored-skip, stale-drift backstop, and `aw doctor` parity (`PR-001` aligned `--agent` assertions; `PR-003` aligned re-derivation; `PR-004` ensured sandbox reachability). (F) KISS/UX: minimal surgical change eliminating false exit-1 failures in fresh clones and worktrees while retaining recovery hints. Right-sizing: 5 focused, single-concern `E-*` items across 2 task groups. Spec/doc sync: `69pev-qin86` Sections 2.3 and 6.2 amended with `aw specs note` (`E-03`) and `CHANGELOG.md` updated (`E-05`, exact heading fixed via `PR-002`).

### Step R5

- Checked: evaluated through all eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`. (1) QA/QC: both fresh clones and linked worktrees are verified end-to-end across `aw check all` and `aw doctor`, and version-mismatched primary layout files are explicitly rejected during seeding. (2) Testing/regression: pre-fix falsification, contrastive severity/exit-code proof, and stdlib-only subprocess guard prevent silent regressions; `PR-001`/`PR-003`/`PR-004` closed the three test-specification gaps. (3) UI/UX: recovery hint (`run 'aw install' to regenerate the emitted layout document`) remains surfaced at `info` without failing fresh checkouts. (4) Architect: preserves `engine.install_into_repo` as sole emission site, keeps `aw check` read-only, keeps `worktree_lease.py` stdlib-only, and keeps `69pev-qin86` synchronized. (5) Software engineer: atomic temp-file copy with `0o644` and `git check-ignore -q` matches existing `_seed_worktree_index_db` idioms cleanly. (6) Power user: runner worktrees cut from an installed primary checkout get seeded layout files automatically so `aw layout` reads the emitted file immediately with zero `info` noise. (7) Novice: fresh clones no longer fail `aw check all` or `aw doctor` out of the box before running `aw install`. (8) Stakeholder: resolves backlog `19kat-quh92` cleanly with zero breaking contract changes for downstream tools.

### Step R6

- Checked: scope, file coupling, task-group count (2 task groups, 5 focused `E-*` items), and dependency graph (`E-01` and `E-02` are small independent fixes for the same defect class; `E-03` syncs the governing spec; `E-04` pins both with tests; `E-05` logs the fix). Splitting into a multi-plan Set would add orchestration overhead without reducing execution risk.
- Split-Recommended: no

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); all four findings (`PR-001`..`PR-004`) had `Overall: Low` Remediation Risk and were fixed directly from authoritative repository evidence. Recorded the two reversible reviewer decisions (`D-1`, `D-2`) below. Zero unresolved blocking or non-blocking open questions remain, and zero human decisions are needed.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-04` assert `check.system-layout-missing` and `check.system-layout-drift` severities across `--agent` and Python API surfaces? | Assert `rule` in `diagnostics` and severity totals in `findings_by_severity` on `aw check all --agent`, and assert per-finding `.severity` on `check_system_layout(...)` and `doctor.inspect_repo(...).diagnostics`. | Leave ambiguous wording that could lead the executor to index `d["severity"]` on `--agent`'s `diagnostics[]` items (which only contain `location` and `rule`), or change `aw check --agent` schema (out of scope). | Live `aw check all --agent` output and `agent_workflows/doctor.py:2375-2400`. | yes |
| D-2 | How should `V-04` require pre-fix base-commit falsification when executing inside a hardened OS sandbox? | Permit either a temporary detached scratch worktree (removed with exit `0` when `.git` is writable) or running the new fresh-clone and `git worktree add` tests against the unmodified pre-fix `agent_workflows/check_engine.py` inside the lane before applying `E-01`. | Mandate `git worktree add` unconditionally (fails when hardened sandboxes mount the shared git common dir read-only), or drop base-commit falsification (weakens regression proof). | `agent_workflows/host_sandbox_profile.py:222`. | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | Check R1 References / Check R4-E Testing | Live `aw check all --agent` output (`diagnostics` items contain only `location` and `rule`; severity counts live in `findings_by_severity`), `agent_workflows/doctor.py:2375-2400`, plan `## Proposed changes` item 4 (`L135-L137`) | `## Proposed changes` item 4 instructed asserting that `aw check all --dir ... --agent` emits `check.system-layout-missing` / `check.system-layout-drift` at `info` / `warning` severity without distinguishing `--agent`'s `diagnostics` schema (`{"location", "rule"}` + `findings_by_severity`) from per-finding `.severity` on `check_system_layout` and `doctor.inspect_repo`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `## Proposed changes` item 4 (`L135-L137`) to assert `rule` presence in `diagnostics` and severity counts in `findings_by_severity` on `--agent` output, and per-finding `.severity` on `check_system_layout(...)` and `doctor.inspect_repo(...).diagnostics` (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check P Proofreading / Check R1 References | `.aw/records/backlog/graduated/20261208-worktreelay-01-19kat-quh92-check-all-worktree-layout-missing.backlog.md:3`, `CHANGELOG.md:7`, plan `## Goal` (`L12`), `E-05` (`L49-L51`), `## Proposed changes` item 5 (`L145`), `## Spec / documentation sync` (`L175`), `V-05` (`L206`) | `## Goal` stated "graduates backlog item `19kat-quh92`" even though `19kat-quh92` is already `status: graduated`, and `E-05`, `## Proposed changes` item 5, `## Spec / documentation sync`, and `V-05` shortened `CHANGELOG.md`'s heading to `## 2.0.0 (pending)` instead of the exact heading text. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "implements graduated backlog item `19kat-quh92`" and updated all `CHANGELOG.md` references to the exact heading `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R2 Re-derivation Convention | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`, plan `V-01` (`L186`), `V-02` (`L191`) | `V-01` and `V-02` made test class names (`SystemLayoutRuleRegistrationTests`, `SystemLayoutRuleStateTests`, `WorktreeLeaseLayoutSeedingTests`) the validation bar without explicitly stating the pinned behaviors, contrary to Check R2's rule that test names serve only as non-binding pointers. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-01` and `V-02` to demand the pinned contrastive severity/exit-code, workspace-state, and worktree-seeding behaviors while keeping test class names as explicit non-binding example pointers (recommendation strength: strong). |
| PR-004 | MEDIUM | IN-SCOPE | Check R2 Reachability / Sandbox Compatibility | `agent_workflows/host_sandbox_profile.py:222`, plan `## Required tests / validation` item 2 (`L166`) and `V-04` (`L201`) | `## Required tests / validation` item 2 and `V-04` part (c) unconditionally required creating a detached scratch worktree (`git worktree add`) for pre-fix base-commit falsification, which fails inside hardened OS-sandboxed lanes where the shared git common dir is mounted read-only. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Required tests / validation` item 2 and `V-04` part (c) to accept either a temporary detached scratch worktree (removed with exit `0` when `.git` is writable) or an in-lane pre-fix falsification run before applying `E-01` when sandboxed (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `complex`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 75keb-caz16 --by-human`)

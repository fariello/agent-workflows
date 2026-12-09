---
subject: 24pec-jum74
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/24pec-jum74.jsonl; use `aw show 24pec-jum74`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 24pec-jum74

## Subject-Path

.aw/records/plans/pending/20261209-hostcli-01-24pec-jum74-use-argv-tokens-1-for-single-token-cli-host-resolution.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit `0`, `outcome: clean`, `0` findings). All cited files, symbols, `argv_tokens` sites, host capability preflight logic, per-state profile resolution, existing tests, and backlog `82kik-nej39` were verified directly from the repository (`agent_workflows/runner_shared.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/runner_profiles.py`, `agent_workflows/run_dashboard.py`, `agent_workflows/runners_monitor.py`, `tests/test_host_capability_wiring.py`, `tests/test_host_capability_extension.py`, `tests/test_host_sandbox_profile.py`, `tests/test_codex_observability.py`, `tests/repo_template.py`, `tests/record_builder.py`, and `.aw/records/backlog/graduated/20261206-hostcli-01-82kik-nej39-single-token-cli-host-fallback.backlog.md`). Five findings (one `MEDIUM`, four `LOW`: `PR-001` through `PR-005`) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` and `aw check meta --agent` passed cleanly with zero findings. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Called graduated backlog item `82kik-nej39` "open backlog item `82kik-nej39`" inside a 61-word sentence | References "graduated backlog item `82kik-nej39`" and splits the long second sentence into two complete sentences | Check P factual accuracy and Technical Writing Standard Requirement 2 (`PR-001`) |
| `## Proposed changes` Section 2 item 3 | Instructed constructing one `ProfileConfig` mapping both a Kiro and a Codex `LaunchProfile` under `states={"execute": ...}` | Instructs constructing one real `ProfileConfig` per host (one binding `"execute"` to `"kiro-exec"` for Kiro and one binding `"execute"` to `"codex-exec"` for Codex) | Check R1 / R4 test accuracy against `ProfileConfig.states` single-mapping schema (`PR-002`) |
| `## Proposed changes` Section 2 items 4-5 | Combined single-token and multi-token `execute_item_core` preflight tests into a 4th item while `E-02`/`V-02` named 5 scenarios, and omitted defining modules for `forced_runner_safety_verdicts` and `synthetic_gated_action` | Splits into numbered items 4 (single-token hosts) and 5 (multi-token hosts) matching `E-02` and `V-02` 1-to-1, and cites `agent_workflows/host_sandbox_profile.py::forced_runner_safety_verdicts`, `tests/test_host_capability_extension.py::synthetic_gated_action`, and `tests/test_host_capability_wiring.py::bound_contract_action` | Check P / R2 consistency and importable helper references (`PR-003`) |
| `## Deferred / out of scope (with reason)` | Listed `- None.` despite `## Scope check` and `OQ-01` explicitly excluding `host_sandbox_profile.py` driver-id normalization removal | Lists the excluded `host_sandbox_profile.py` normalization item with its rationale and a typed `- Carrier-Declined:` subfield | Check P / R2 consistency and `check.ipd-uncarried-obligation` compliance (`PR-004`) |
| `## Project conventions discovered (Step 0)`, `## Proposed changes`, `## Scope check`, `## Spec / documentation sync`, `OQ-01` | Used double-`::` method citations (`::Class::method`) and shorthand/dotted module references | Uses canonical repo-relative `path::Symbol` and `path::Class.method` citations per Check P Section 11.1 | Check P Section 11.1 code citation compliance (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/24pec-jum74.jsonl` (`plan_role: child`, `order: 1`, `set: hostcli`, `from_backlog: 82kik-nej39`, `item_dependencies: none`, `work_kind: bug`, `blocks_release: next`, 2 `scope_paths`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 1 resolved non-blocking open question).

1. Yes - changes the CLI host noun returned by `agent_workflows/runner_shared.py::resolve_cli_host` (a shared cross-runner contract consumed by capability detection, per-state profile lookup, `state["host_capabilities"]["host"]`, and `RUN-HOST-CAPABILITY` recovery messages).
2. Yes - touches the host-capability preflight block in `agent_workflows/runner_shared.py::execute_item_core` that invokes `ensure_frozen_host_capabilities` and `host_sandbox_profile.preflight_host_capabilities` to enforce host sandbox capabilities.
3. No - focused 3-item plan across 3 task groups in 2 files (`agent_workflows/runner_shared.py` and `tests/test_single_token_cli_host.py`).
4. Yes - `scope_paths` in `.aw/records/meta/24pec-jum74.jsonl` lists `agent_workflows/runner_shared.py` and `tests/test_single_token_cli_host.py`.
5. Yes - a mistake in `cli_host` resolution could misidentify host sandbox capabilities or silently misroute per-state launch profiles across all four shipped runners (`oc`, `agy`, `kiro`, `codex`).

Tier: `standard`.

### Step R1

- Checked: Full repo scan of every `argv_tokens` reference across `agent_workflows/` confirming only `agent_workflows/runner_shared.py::resolve_cli_host` (L46405-46419) and `agent_workflows/runner_shared.py::execute_item_core` (L53960-53966) use `len(argv_tokens) > 1` / `argv_tokens[1]`, while `agent_workflows/run_dashboard.py::_run_host` (L975-981), `agent_workflows/runners_monitor.py` (L166-167), and all other `runner_shared.py` sites intentionally read `argv_tokens[0]` or membership; verified `HostLabels(NamedTuple)` (L43520, supporting `._replace(...)`), `OC_HOST_LABELS`, `AGY_HOST_LABELS`, `KIRO_HOST_LABELS`, `CODEX_HOST_LABELS` (L43649-43708), `_initialize_run_core_once` (L47745-47915 showing `cli_host` passed to `detect_host_capabilities`, `state_profile_for_action`, `canonical_runner`, and Kiro/Codex `model` + `effort` persistence), `execute_item_core` refusal handling (`events.jsonl` `"detail": preflight.message` at L54010 and `render_stream.record_refusal` at L53991), `agent_workflows/host_sandbox_profile.py::_canonical_capability_host` (L1285-1292), `format_host_capability_finding` / `RUN_HOST_CAPABILITY_MESSAGE` (L2540-2566), and `preflight_host_capabilities` (`display_host` special-casing `kiro_runipd` at L2637); verified `agent_workflows/runner_profiles.py::ProfileConfig` (L615-638), `LaunchProfile` (L570-594), and `state_profile_for_action` (L2021-2047); verified `tests/test_codex_observability.py::TestCodexHostLabelsAndStateProfile` (L224-233 confirming it mocked `state_profile_for_action` and `canonical_runner`), `tests/test_host_capability_wiring.py` (L16, L20, L37-151), `tests/test_host_sandbox_profile.py`, existence of all targeted test files, and backlog `82kik-nej39` (`status: graduated` in `.aw/records/backlog/graduated/` and `.aw/records/meta/82kik-nej39.jsonl`). Caught `PR-001`, `PR-002`, `PR-003`, and `PR-005`.

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection; `scope_paths` (`agent_workflows/runner_shared.py`, `tests/test_single_token_cli_host.py`) and `item_dependencies` (`none`) in `.aw/records/meta/24pec-jum74.jsonl`; concrete pasted evidence demanded by `V-01`, `V-02`, and `V-03` without hardcoded live-artifact counts, test counts, or binding test-function names; runtime-demonstration reachability (all `V-*` items demand diffs, pytest outputs, and static/integrity checks reachable by construction); complete `## Approval and execution gate` execution contract (resolved OQ, declarative scope fence with two-way reconciliation and no stop-on-scope clause, pasted-output honesty rule, path-scoped `aw commit` with never-push, and conditional runner vs. standalone lifecycle transition without manual `git mv`); absence of disguised prose preconditions (`IPD-Q502`). Caught `PR-003` (4 items in Section 2 vs. 5 scenarios in `E-02`/`V-02` and missing defining modules for helper seams) and `PR-004` (`## Deferred / out of scope (with reason)` inconsistency and durable carrier).

### Step R3

- Checked: Security and privacy rubric (full form). Fixing `resolve_cli_host` and `execute_item_core` to pass the canonical CLI host noun (`'kiro'`, `'codex'`, `'opencode'`, `'antigravity'`, or custom single-token noun) strengthens fail-closed host sandbox capability enforcement and ensures `RUN-HOST-CAPABILITY` refusal messages emit real, runnable CLI host nouns without leaking or relying on internal driver-id workarounds. No secrets, no trust-boundary bypass, no unsafe shell/file/network calls, and no sensitive data exposure. Leaving `host_sandbox_profile.py::_canonical_capability_host` intact preserves fail-closed capability probing for any direct caller passing `'kiro_runipd'` or `'codex_runipd'`.

### Step R4

- Checked: Engineering rubric A (correctness/data integrity: `str(effective_labels.argv_tokens[-1]).strip()` cleanly handles multi-token `('oc', 'opencode')`/`('agy', 'antigravity')`, single-token `('kiro',)`/`('codex',)`/`('custom',)`, and falls back to `effective_labels.id` on empty/blank tokens and `str(host or 'opencode')` when `effective_labels` is `None`), C (architecture/operability: eliminates duplicate `len(argv_tokens) > 1` logic in `execute_item_core` by delegating to the single canonical `resolve_cli_host` helper per `GUIDING_PRINCIPLES.md` P6/P8), D (anti-regression/invariants: preserves multi-token `'opencode'`/`'antigravity'` resolution, preserves `host_sandbox_profile.py` direct-caller normalization, and restores unmocked Kiro/Codex state-profile lookup in `_initialize_run_core_once`), E (testing/verification: behavioral-only assertions complying with `GUIDING_PRINCIPLES.md` P16, zero source inspection, exact `ruff`/`mypy`/pytest/bare-pytest/`aw check`/`aw sanitize` commands), F (KISS, principles, UX: minimal single-source fix), right-sizing and conceptual density (3 focused E-items, 1 concern per E-item, executable in one pass), and `## Spec / documentation sync` (verified via grep across `.aw/records/specs/` and `docs/` that no spec or doc prescribes the `len > 1` fallback; `N/A` claim is truthful). Caught `PR-002` (`ProfileConfig.states` single-mapping constraint for Kiro vs. Codex unmocked test).

### Step S5

- Checked: Pre-existing open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`) is a reversible scope decision grounded in verified code (`agent_workflows/host_sandbox_profile.py` L1285-1292, L2637), existing tests (`tests/test_host_sandbox_profile.py`), and backlog `82kik-nej39`. No disguised prose preconditions (`IPD-Q502`), no uncarried obligations, no unfixed findings, and no irreversible autonomous decisions. Zero human decisions are required to complete review.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P / R1 Factual Accuracy | `.aw/records/backlog/graduated/20261206-hostcli-01-82kik-nej39-single-token-cli-host-fallback.backlog.md:3`, `.aw/records/meta/82kik-nej39.jsonl:2`, plan `## Goal` (`L12`) | `## Goal` described backlog item `82kik-nej39` as "open backlog item `82kik-nej39`" inside a 61-word sentence, whereas `82kik-nej39` is already `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to reference "graduated backlog item `82kik-nej39`" and split the long second sentence into two complete sentences (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R1 / R4 Test Specification Accuracy | `agent_workflows/runner_profiles.py:635`, `agent_workflows/runner_profiles.py:2040-2047`, plan `## Proposed changes` Section 2 item 3 (`L150-152`) | Section 2 item 3 instructed constructing a single `ProfileConfig` mapping both a Kiro `LaunchProfile` and a Codex `LaunchProfile` under `states={"execute": ...}`, which is impossible because `ProfileConfig.states` maps `"execute"` to a single profile name at a time and `state_profile_for_action` matches `prof.runner == target_runner`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated Section 2 item 3 to specify one real `ProfileConfig` per host (one binding `"execute"` to `"kiro-exec"` for Kiro and one binding `"execute"` to `"codex-exec"` for Codex) while keeping `state_profile_for_action`, `canonical_runner`, and `resolve` unmocked (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P / R2 Scenario Alignment & Helper Citations | `tests/test_host_capability_wiring.py:16`, `tests/test_host_capability_wiring.py:20`, `tests/test_host_capability_wiring.py:91`, plan `E-02` (`L27`), `## Proposed changes` Section 2 (`L140-156`), `V-02` (`L202`) | `E-02` and `V-02` enumerated five scenarios while `## Proposed changes` Section 2 had four numbered items (merging single-token and multi-token preflight tests in item 4), and item 4 listed `forced_runner_safety_verdicts` and `synthetic_gated_action` under `tests/test_host_capability_wiring.py` without naming their defining modules (`agent_workflows/host_sandbox_profile.py` and `tests/test_host_capability_extension.py`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split Section 2 item 4 into numbered items 4 (single-token hosts) and 5 (multi-token hosts) to match `E-02`/`V-02` 1-to-1, and cited the exact defining modules for all three preflight test helpers (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P / R2 Consistency & Durable Carrier | Plan `## Deferred / out of scope (with reason)` (`L164`), `## Scope check` (`L168`), `OQ-01` (`L190`) | `## Deferred / out of scope (with reason)` stated `- None.`, contradicting `## Scope check` and `OQ-01`, which explicitly exclude removing defensive `'kiro_runipd'` and `'codex_runipd'` normalization in `agent_workflows/host_sandbox_profile.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `- None.` in `## Deferred / out of scope (with reason)` with the excluded `host_sandbox_profile.py` normalization item, its rationale, and a typed `- Carrier-Declined:` subfield so the section matches `## Scope check` and `OQ-01` and satisfies `check.ipd-uncarried-obligation` (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | Check P Code Citations | Plan `## Project conventions discovered (Step 0)` (`L46-49`), `## Proposed changes` (`L146-154`), `## Scope check` (`L169`), `## Spec / documentation sync` (`L181`), `OQ-01` (`L190`) | Used double-`::` method citations (`::KiroDriverProbeTests::test_...`, `::CodexDriverProbeTests::test_...`) and shorthand/dotted module paths instead of Check P Section 11.1 repo-relative `path::Symbol` / `path::Class.method` syntax. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized all method and symbol citations across the plan to repo-relative `path::Symbol` and `path::Class.method` form (recommendation strength: very strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (1 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 24pec-jum74 --by-human`)

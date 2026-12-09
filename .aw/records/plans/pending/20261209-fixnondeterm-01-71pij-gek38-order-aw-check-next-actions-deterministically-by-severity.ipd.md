---
id: 71pij-gek38
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/71pij-gek38.jsonl; use `aw show 71pij-gek38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Order aw check next_actions deterministically by severity

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/cli.py::_run_check` so `aw check` builds `next_actions` in deterministic severity-first and encounter order (`error`, then `warning`, then `info`) instead of iterating an unordered Python `set` (`seen_fixes`). This Implementation Plan Document (IPD) implements graduated backlog item `68tax-veh22`, ensuring that `aw check --json`, `aw check --agent` (whose top-level `next` field is `next_actions[0].command`), and human `Next` output are invariant across `PYTHONHASHSEED` values and prioritize `error` fixes before `warning` and `info` fixes.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Replace unordered `seen_fixes` set in `agent_workflows/cli.py::_run_check`

- [ ] E-01 In `agent_workflows/cli.py::_run_check`, replace `seen_fixes = set()` with `fixes_by_severity: dict[int, list[str]] = {0: [], 1: [], 2: []}`. Inside the `for d in drift:` loop, assign `sev_rank = 1` when `sev == "warning"`, `sev_rank = 2` when `sev == "info"`, and `sev_rank = 0` otherwise (keeping conservative `error`-tier handling for `"error"`, empty, and unknown severities, matching `err_cnt` and `artifact_core.drift_exit_code`), and append every truthy `fix` to `fixes_by_severity[sev_rank]`. Update the inline comment near `_doctor._categorize_drift` that references `seen_fixes` so it names `fixes_by_severity` while preserving the `93dey-gan24` direction-of-travel note. In the `exit_code != 0` branch of `# Next actions`, build `ordered_fixes = dict.fromkeys(f for rank in (0, 1, 2) for f in fixes_by_severity[rank])` and append `NextAction(command=f)` for each entry, preserving the `exit_code == 0` static-action branch and the empty-fix `aw check {norm}` fallback unchanged.
  - Depends on: none
  - Expected outcome: `agent_workflows/cli.py::_run_check` builds `next_actions` without iterating any Python `set`. When `exit_code != 0`, `next_actions` emits all unique truthy `error` fixes first, then `warning` fixes, then `info` fixes, preserving encounter order within each tier and promoting a duplicate fix string to its highest severity tier without repeating it. Clean and info-only runs (`exit_code == 0`) and empty-fix failure runs preserve their existing `next_actions`. Both `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py` exit `0`.
  - Execution state: pending

### Task group 2: Add behavioral regression tests in `tests/test_check_next_actions_order.py`

- [ ] E-02 Create `tests/test_check_next_actions_order.py` with behavioral `unittest.TestCase` tests (zero source-inspection or code-pinning assertions). Cover six scenarios: (a) end-to-end subprocess determinism across multiple `PYTHONHASHSEED` values (`1`, `2`, `3`, `7`, `42`) running `aw check all --strict-setid-length` in `--agent`, `--json`, and human (`--no-color`) modes on a temporary metadata-schema-2 repository containing three separate artifacts so `doctor._categorize_drift` emits three distinct fix strings - an `info` finding (`check.ipd-lint-diagnostic`) on one pending plan, an `error` finding (`check.scope-path-target-stale`) on a second lint-clean pending plan, and a `warning` finding (`check.setid-length-warn`) on a spec - asserting byte-identical `next_actions` in `--json`, byte-identical `next` in `--agent` equal to the `error` fix (never an `info` or `warning` fix), and identical `Next` line order in human output; (b) severity-first ordering when `info`, `warning`, and `error` findings arrive in reverse-severity order via `cli._run_check`; (c) encounter-order preservation across multiple distinct fixes inside each severity tier (`error`, `warning`, `info`); (d) cross-severity deduplication where a fix string seen on an `info` finding and later on an `error` finding appears once in the `error` tier at its error-tier encounter position and is not repeated in the `info` tier; (e) conservative `error`-tier ranking for a finding with empty or unknown severity (`""` or `"critical"`) ahead of `warning` and `info`; and (f) preserved fallbacks when `exit_code != 0` with no non-empty fixes (`aw check <norm>`) and when `exit_code == 0` on an info-only repository (`aw ipd board` for `plans`/`all`).
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_check_next_actions_order.py` passes via `python3 -m pytest tests/test_check_next_actions_order.py` without source inspection, and `python3 -m ruff check --select F tests/test_check_next_actions_order.py` exits `0`.
  - Execution state: pending

### Task group 3: Run static checks, test suites, and repository integrity gates

- [ ] E-03 Run the static checks (`ruff` and `mypy`), the targeted check and Command-Line Interface (CLI) pytest suites, the full bare `python3 -m pytest` suite (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and the repository integrity gates (`aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`) specified in `## Required tests / validation`.
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py::_run_check` computes each finding's enriched severity via `enriched = ce.enrich_drift(d)` and `sev = enriched.severity or "error"`, then tallies `warning` into `warn_cnt`, `info` into `info_cnt`, and every other value into `err_cnt` (conservative fallback matching `agent_workflows/check_engine.py::_DEFAULT_RULESPEC` and `agent_workflows/artifact_core.py::drift_exit_code`).
- `agent_workflows/result_types.py::CommandResult.to_agent_record` sets the compact `--agent` top-level `next` field to `_schema.redact_home_paths(self.next_actions[0].command)` when `self.next_actions` is non-empty, `CommandResult.to_dict` serializes `self.next_actions` in order for `--json`, and `agent_workflows/renderers.py::HumanRenderer.render` prints `Next` lines in `result.next_actions` order.
- `agent_workflows/doctor.py::resolve_next_actions` already uses a membership-only `set` paired with an ordered `list` for `aw doctor`, so the unordered `set` iteration bug is specific to `agent_workflows/cli.py::_run_check`.
- `agent_workflows/cli.py::_run_check` intentionally builds `next_actions` from `Remediation.detailed_fix` (the fifth element returned by `agent_workflows/doctor.py::_categorize_drift`) rather than `Drift.recovery` (invariant established in executed IPD `69nuh-yoz59` and backlog item `93dey-gan24`, verified by `tests/test_check_recovery_fidelity.py`). This plan preserves that separation and changes only the ordering and deduplication of collected `fix` strings.
- Retired duplicate backlog item `11nab-voq68` recorded the same `PYTHONHASHSEED`-dependent top-level `next` instability on `aw check all --agent` and was closed as a duplicate of `68tax-veh22`.
- Bare `python3 -m pytest` is the required full test invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`) without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `_run_check` collects remediation strings into an unordered `set` (`seen_fixes`) and iterates it directly to build `next_actions`. | `agent_workflows/cli.py::_run_check` | Reproduced directly at HEAD on a temporary schema-2 repository with mixed `info` (`check.ipd-draft-ready-to-review`, `check.ipd-lint-diagnostic`), `warning` (`check.setid-length-warn`), and `error` (`check.name-nonconformant`) findings: across `PYTHONHASHSEED` values `1` through `9`, `diagnostics` order is identical (1 distinct order), while `aw check all --strict-setid-length --json` produces 8 distinct `next_actions` orders and `aw check all --strict-setid-length --agent` produces 4 distinct top-level `next` values (switching across error, warning, and info fixes). | `aw check --agent` (`next`), `aw check --json` (`next_actions`), and human `Next` output vary nondeterministically across runs on an unchanged repository and can surface an `info` fix ahead of an `error` fix. |
| `check_engine.check_types` emits `plans` `info` findings before `backlog` `error` and `specs` `warning` findings in `drift`. | `agent_workflows/cli.py::_run_check`, `agent_workflows/check_engine.py::check_types` | In the same HEAD reproduction, `diagnostics` consistently listed `check.ipd-draft-ready-to-review` (`info`) and `check.ipd-lint-diagnostic` (`info`) before `check.name-nonconformant` (`error`) and `check.setid-length-warn` (`warning`). | Replacing `set` with pure encounter order without severity prioritization would still place an `info` fix first in `next_actions` and `--agent` `next`; severity-first bucketing (`error`, `warning`, `info`) with encounter order within each tier is required. |
| No other `seen_*` variable in `agent_workflows/cli.py` feeds `next_actions` via raw `set` iteration. | `agent_workflows/cli.py` | Repository grep across all `seen_*` variables in `agent_workflows/cli.py` and all `next_actions` construction sites in `agent_workflows/` confirmed every other `set` is either membership-only or passed through `sorted(...)`; `doctor.resolve_next_actions` already appends to an ordered `list`. | The production code fix is bounded cleanly to `agent_workflows/cli.py::_run_check`. |

## Proposed changes (ordered, validatable)

### 1. Order `next_actions` deterministically by severity tier and encounter order in `agent_workflows/cli.py::_run_check` (`E-01`)

Update `agent_workflows/cli.py::_run_check` so fix collection and emission follow a strict severity-first, encounter-order pipeline with zero `set` iteration:

1. Initialize severity-bucketed ordered lists before the `for d in drift:` loop:
   ```python
   fixes_by_severity: dict[int, list[str]] = {0: [], 1: [], 2: []}
   ```
   Tier `0` holds `error` findings (and conservative fallback for empty or unknown severities), tier `1` holds `warning` findings, and tier `2` holds `info` findings.
2. Inside `for d in drift:`, assign `sev_rank` in the existing severity branch so tallying and priority bucketing share one source of truth:
   ```python
   if sev == "warning":
       warn_cnt += 1
       sev_rank = 1
   elif sev == "info":
       info_cnt += 1
       sev_rank = 2
   else:
       err_cnt += 1
       sev_rank = 0
   ```
3. Replace `if fix and fix not in seen_fixes: seen_fixes.add(fix)` with:
   ```python
   if fix:
       fixes_by_severity[sev_rank].append(fix)
   ```
   Update the adjacent comment referencing `seen_fixes` to name `fixes_by_severity` while keeping the `93dey-gan24` direction-of-travel explanation intact.
4. In the `# Next actions` block's `else:` branch (`exit_code != 0`), flatten tiers `(0, 1, 2)` through insertion-ordered `dict.fromkeys`:
   ```python
   ordered_fixes = dict.fromkeys(
       f
       for rank in (0, 1, 2)
       for f in fixes_by_severity[rank]
   )
   for f in ordered_fixes:
       next_actions.append(NextAction(command=f))
   if not next_actions:
       next_actions.append(NextAction(command=f"aw check {norm}"))
   ```
   Because Python `dict` preserves insertion order and ignores duplicate keys, flattening `(0, 1, 2)` with `dict.fromkeys` places every `error` fix before every `warning` fix and every `warning` fix before every `info` fix, keeps exact encounter order within each tier, and promotes a fix string shared across severities to its highest severity tier without duplicating it. Leave the `exit_code == 0` branch unchanged.

```mermaid
flowchart TD
    A["Initialize fixes_by_severity tiers 0, 1, 2"] --> I{"More findings in drift?"}
    I -->|Yes| B["Enrich finding d and compute sev and fix"]
    B --> C{"Classify sev"}
    C -->|"sev == warning"| D["Increment warn_cnt; sev_rank = 1"]
    C -->|"sev == info"| E["Increment info_cnt; sev_rank = 2"]
    C -->|"error or other"| F["Increment err_cnt; sev_rank = 0"]
    D --> G{"Is fix non-empty?"}
    E --> G
    F --> G
    G -->|Yes| H["Append fix to fixes_by_severity[sev_rank]"]
    G -->|No| I
    H --> I
    I -->|No| J{"Is exit_code == 0?"}
    J -->|Yes| K["Append static per-target NextAction"]
    J -->|No| L["Flatten fixes_by_severity tiers 0, 1, 2 with dict.fromkeys"]
    L --> M{"Any ordered_fixes?"}
    M -->|Yes| N["Append NextAction for each ordered fix"]
    M -->|No| O["Append fallback NextAction aw check {norm}"]
    K --> P["Emit CommandResult for --json, --agent next, and human Next"]
    N --> P
    O --> P
```

### 2. Add behavioral regression tests in `tests/test_check_next_actions_order.py` (`E-02`)

Create `tests/test_check_next_actions_order.py` using `unittest.TestCase`, `tests.support.init_repo`, `agent_workflows.migrations.chain.write_metadata_schema`, `tests.record_builder.RecordBuilder`, `subprocess.run`, and direct `agent_workflows.cli._run_check` calls (zero source-inspection assertions) covering:

1. **Real end-to-end `PYTHONHASHSEED` determinism across `--agent`, `--json`, and human output**:
   - Provision a schema-2 temporary repository containing three distinct-severity findings on three separate record files (ensuring `doctor._categorize_drift`'s location-keyed fallback produces three distinct fix strings):
     - an `info` `check.ipd-lint-diagnostic` finding on a first pending plan;
     - an `error` `check.scope-path-target-stale` finding on a second, lint-clean pending plan whose declared `scope_paths` targets a moved-terminal plan path; and
     - a `warning` `check.setid-length-warn` finding on a spec with a 15-character setid checked with `--strict-setid-length`.
   - Execute `sys.executable -m agent_workflows check all --strict-setid-length` under `PYTHONHASHSEED` values `1`, `2`, `3`, `7`, and `42` in `--agent`, `--json`, and `--no-color` modes.
   - Assert every `--json` run produces the exact same ordered `next_actions` list with the `error` fix before the `warning` fix and the `warning` fix before the `info` fixes, every `--agent` run emits the exact same `next` string equal to `next_actions[0]["command"]` (the `error` fix), and every human `--no-color` run prints the `Next` lines in the exact same order.
2. **Severity-first priority from reverse-severity `drift` order**:
   - Drive `cli._run_check` with `info`, `warning`, and `error` findings supplied in `info -> warning -> error` order and assert `--json` `next_actions` orders them `error -> warning -> info` and `--agent` `next` equals the `error` fix.
3. **Within-tier encounter order**:
   - Supply two distinct fixes per tier (`err-1`, `err-2`; `warn-1`, `warn-2`; `info-1`, `info-2`) interleaved in `drift` and assert `next_actions` yields `[err-1, err-2, warn-1, warn-2, info-1, info-2]`.
4. **Cross-severity deduplication with upward promotion**:
   - Supply `shared-fix` first on an `info` finding, then `err-1` on an `error` finding, then `shared-fix` again on an `error` finding, then `warn-1` on a `warning` finding, and assert `next_actions` yields `[err-1, shared-fix, warn-1]` with `shared-fix` appearing once in the `error` tier.
5. **Conservative `error`-tier ranking for empty or unknown severities**:
   - Supply a `Drift` with empty (`""`) or unrecognized (`"critical"`) severity alongside a `warning` and an `info` finding, and assert the unknown/empty severity fix ranks ahead of `warning` and `info` and becomes `--agent` `next`.
6. **Preserved fallbacks (`exit_code != 0` empty fixes and `exit_code == 0` info-only)**:
   - When `exit_code != 0` and `_categorize_drift` produces empty fixes for every finding, assert `next_actions` falls back to `["aw check plans"]` (matching `norm`).
   - When `exit_code == 0` on an info-only repository, assert `next_actions` keeps the static per-target command (`aw ipd board` for `plans` and `all`).

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if host-load wall-time budget triggers), `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Both declared paths in `Scope-Paths` (`agent_workflows/cli.py`, `tests/test_check_next_actions_order.py`) are directly required to fix `_run_check`'s unordered `seen_fixes` iteration and verify deterministic severity-first and encounter-order behavior across all output modes and `PYTHONHASHSEED` values.
- Under-scope: none. A repository-wide inspection confirmed `agent_workflows/cli.py::_run_check` is the only check path building `next_actions` from an unordered `set`, `CommandResult.to_dict`, `CommandResult.to_agent_record`, and `HumanRenderer.render` all consume `result.next_actions` in order without re-sorting, and `docs/cli-output-contract.md` states no conflicting rule.

## Required tests / validation

- Lint check on modified Python files: `python3 -m ruff check --select F agent_workflows/cli.py tests/test_check_next_actions_order.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/cli.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_check_next_actions_order.py tests/test_check_severity_tally.py tests/test_check_recovery_fidelity.py tests/test_check_findings_grouping.py tests/test_check_finding_path_relativity.py tests/test_json_surface_leak_posture.py tests/test_scope_path_stale_companion.py tests/test_scope_path_target_stale.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, plans, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check plans` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. `docs/cli-output-contract.md` describes `next_actions` and `next` without specifying an unordered representation, and no specification under `.aw/records/specs/` requires amendment to fix a `set`-iteration nondeterminism defect in `agent_workflows/cli.py::_run_check`.

## Open questions

### OQ-01: When the same `fix` string appears on findings of different severities (for example an `info` finding before an `error` finding), should that fix be promoted to the highest severity tier and emitted once?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Bucket each truthy `fix` by its finding's severity tier (`error`, `warning`, `info`) and deduplicate with `dict.fromkeys` when flattening tiers `(0, 1, 2)`. That prevents an earlier `info` finding from trapping a shared `error` fix at the end of `next_actions`, keeps every fix unique, and preserves encounter order within each severity tier. Recommendation strength: very strong.

### OQ-02: Should unknown or empty finding severities map to the `error` tier in `next_actions` ordering?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. `agent_workflows/cli.py::_run_check` already sets `sev = enriched.severity or "error"` and counts any severity other than `"warning"` or `"info"` in `err_cnt` (matching `agent_workflows/check_engine.py::_DEFAULT_RULESPEC` and `agent_workflows/artifact_core.py::drift_exit_code`). Using the same conservative three-way branch for `sev_rank` keeps severity tallying, exit code, and `next_actions` priority consistent. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/cli.py` showing `seen_fixes = set()` replaced by `fixes_by_severity`, three-tier `sev_rank` assignment (`error`/fallback -> `0`, `warning` -> `1`, `info` -> `2`), `dict.fromkeys` tier flattening in the `exit_code != 0` branch, updated comment, and unchanged `exit_code == 0` and empty-fix fallback branches, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_check_next_actions_order.py`, list the test methods covering scenarios (a) through (f) (including real subprocess `PYTHONHASHSEED` checks over `--agent`, `--json`, and human `--no-color`), and paste passing outputs (exit `0`) of `python3 -m pytest tests/test_check_next_actions_order.py` and `python3 -m ruff check --select F tests/test_check_next_actions_order.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of every verification command from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/cli.py tests/test_check_next_actions_order.py`; (2) `python3 -m mypy agent_workflows/cli.py`; (3) the targeted pytest run across all eight test files; (4) bare `python3 -m pytest` (plus `aw suite` if core-tier wall-time budget triggers under host load); and (5) `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` and `OQ-02` are resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/cli.py`, `tests/test_check_next_actions_order.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 71pij-gek38 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 71pij-gek38 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 71pij-gek38 --actor <agent/model> --message "<summary>" --apply` on completion.

---
subject: 20sah-nas68
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/20sah-nas68.jsonl; use `aw show 20sah-nas68`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 20sah-nas68

## Subject-Path

.aw/records/plans/pending/20261208-fixresolverbar-03-20sah-nas68-consolidate-ad-hoc-bare-repo-metadata-fallbacks-in-cli-ipd-l.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, records, and Set `fixresolverbar` siblings (`agent_workflows/cli.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/selectors.py`, `agent_workflows/status_set.py`, `agent_workflows/review_split.py`, `agent_workflows/runner_shared.py`, `CHANGELOG.md`, executed plans `47zan-peh36` and `92ged-kut40`, backlog `34raq-qis62`, and Set `fixresolverbar` plans `91guv-nup95`, `76xes-jum50`, `59zes-cix36`) were verified directly from repository files. Three findings (`PR-001`..`PR-003`) were identified, all with `Low` overall Remediation Risk, and fixed in place across the plan. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-02`, `E-03`, `## Project conventions discovered`, `## Proposed changes` diagram, `OQ-01` | Cited nonexistent `agent_workflows/review_split.py::_meta_context_for_repo` | Corrects symbol name to `agent_workflows/review_split.py::_meta_context` (which delegates to `status_set._meta_context_for_repo`) so `E-03` tests do not fail with `AttributeError` | Check R1 References & R4 Correctness (`PR-001`) |
| `## Approval and execution gate` | Unconditionally instructed executor to run `aw ipd finalize 20sah-nas68 ... --apply` and wrote legacy `Status: approved` / `Scope-Paths` labels | States conditional runner/executor finalize ownership (`aw oc run`/`aw agy run` owns `aw ipd finalize`; direct executor runs it only standalone, never hand `git mv`) and normalizes `status: approved` and `scope_paths` | Check R2 Executability & S7 Execution Contract (`PR-002`) |
| `## Goal`, `E-02`, `E-04`, `## Spec / documentation sync`, `OQ-01` | Named `_dry_run_disposition` instead of `run_set_command` as the fourth `status_set` `resolve_project_context` caller, stated six instead of seven `runner_shared._meta_context_for_repo` call sites, called `34raq-qis62` "open", and truncated `CHANGELOG.md` heading | Corrects to `run_set_command`, seven call sites, "graduated" backlog `34raq-qis62`, and exact `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` heading | Check P & R1 References (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/20sah-nas68.jsonl` (`plan_role: child`, `order: 3`, `set: fixresolverbar`, `from_backlog: 34raq-qis62`, `blocks_release: next`, `item_dependencies: executed:59zes-cix36, executed:76xes-jum50`, `work_kind: bug`, 7 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items, 1 resolved non-blocking `OQ-01`).

1. No - consolidates five internal bare-repository metadata fallback helpers onto `artifact_meta.legacy_context` and adds a `CHANGELOG.md` bullet without changing specifications, CLI options, output formats, or persisted file formats.
2. No - does not modify leak sanitization, commit helpers, commit locks, lane containment, egress policy, or sandbox profiles (`runner_shared._meta_context_for_repo` is a read-only metadata context helper).
3. No - bounded 5-item consolidation across 5 existing fallback helpers, 1 shared test file, and `CHANGELOG.md` (7 declared `scope_paths`).
4. Yes - `scope_paths` in `.aw/records/meta/20sah-nas68.jsonl` declares all 7 modified files (`agent_workflows/cli.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/selectors.py`, `agent_workflows/status_set.py`, `agent_workflows/runner_shared.py`, `tests/test_records_root_resolver_alignment.py`, `CHANGELOG.md`).
5. Yes - a mistake in consolidating `cli._run_search`, `ipd_lint._meta_context_and_state_map`, `selectors._resolve_selector_meta_context`, `status_set._meta_context_for_repo`, or `runner_shared._meta_context_for_repo` could break `aw search`, `aw ipd lint`, selector resolution on stored `home` repositories, or runner plan-state loading.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/cli.py` (`_run_search` L22950-23140, `_run_show_stale_reviews` L17715-17750, and all 11 `resolve_project_context` lines), `agent_workflows/ipd_lint.py` (`_meta_context_and_state_map` L781-821, `_prewarm_review_staleness` L3433-3458, `_review_stale_advisory` L3480-3498), `agent_workflows/selectors.py` (`_resolve_selector_meta_context` L1076-1103, `_cached_states_by_path` L1105-1122), `agent_workflows/status_set.py` (`_meta_context_for_repo` L235-254, `_staleness_root_for_record` L1819, `_prepare_status_change` L1963, `_offer_self_commit` L3127, `_dry_run_disposition` L5097, `run_set_command` L5505), `agent_workflows/review_split.py` (`_meta_context` L340-342), `agent_workflows/runner_shared.py` (`_meta_context_for_repo` L17866-17878 and all 7 internal call sites L9569, L17900, L18287, L18353, L18479, L18591, L64448), `CHANGELOG.md` (L7), executed plans `47zan-peh36` and `92ged-kut40`, backlog `34raq-qis62` (`graduated`), and Set `fixresolverbar` siblings (`91guv-nup95`, `76xes-jum50`, `59zes-cix36`). Fixed nonexistent `review_split._meta_context_for_repo` citation (`PR-001`) and minor symbol/count/heading inaccuracies (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (all 7 declared paths match planned changes), `item_dependencies` (`executed:59zes-cix36, executed:76xes-jum50`, matching orchestrator `91guv-nup95` Order 03), `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), runtime-demonstration reachability (fixed `review_split._meta_context` target in `E-03` under `PR-001`; all `V-01`..`V-05` checks map to concrete commands and code paths), and execution contract in `## Approval and execution gate` (`PR-002`).

### Step R3

- Checked: Preservation of `resolve_project_context` for all callers inspecting `ctx.records_backend` (companion staleness and commit/self-commit hooks in `ipd_lint` and `status_set`), `selectors._resolve_selector_meta_context` state-root alignment onto `<AW_HOME>/projects/<project_id>/state` on stored `home` repositories (preventing stray `.aw/state/` probes inside clean target checkouts), and `aw sanitize --agent` verification in `E-05`/`V-05`. No secrets, credentials, network calls, or privilege boundaries are affected.

### Step R4

- Checked: Confirmed all five ad-hoc bare-repo fallback helpers reduce cleanly to `artifact_meta.legacy_context` without breaking any caller signatures (`status_set._meta_context_for_repo` called by `review_split._meta_context`; `runner_shared._meta_context_for_repo` 3-arg signature called from 7 sites), verified `selectors._cached_states_by_path` gains aligned `state_root` on stored `home` repos via `legacy_context`, verified P16 behavioral tests without source-text inspection (`E-03`), right-sizing (5 focused E-items, 7 `scope_paths`), and truthful `## Spec / documentation sync` (`CHANGELOG.md` bullet with zero em/en dashes).

### Step S5

- Checked: Pre-existing resolved open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, verified against `review_split._meta_context` and all 7 `runner_shared._meta_context_for_repo` call sites) and all three findings (`PR-001`..`PR-003`, all `Low` overall Remediation Risk and fixed in place). Recorded one reversible review decision (`D-1`) in `### Decisions`. Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 References / R4 Correctness | `agent_workflows/review_split.py:340-342` (`_meta_context`), plan `E-02` (`L34`), `E-03` (`L40,L44`), `## Project conventions discovered` (`L70`), `## Proposed changes` (`L90`), `OQ-01` (`L130`) | The plan cited nonexistent `agent_workflows/review_split.py::_meta_context_for_repo` and instructed `E-03` to write tests calling it; the actual helper is `agent_workflows/review_split.py::_meta_context` (which calls `_status_set._meta_context_for_repo(repo_root)`), so following `E-03` literally would fail with `AttributeError`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated all references across `E-02`, `E-03`, `## Project conventions discovered`, `## Proposed changes` diagram, and `OQ-01` to `agent_workflows/review_split.py::_meta_context` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability / S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36`, plan `## Approval and execution gate` (`L162`) | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd finalize 20sah-nas68 ... --apply` instead of stating conditional runner/executor finalize ownership, and used legacy `Status: approved` and `Scope-Paths` labels. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded `## Approval and execution gate` to state conditional runner/executor finalize ownership (`aw oc run`/`aw agy run` owns `aw ipd finalize`; direct executor runs it only standalone, never hand `git mv`) and normalized `status: approved` and `scope_paths` (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P / R1 References | `agent_workflows/status_set.py:5097,5505` (`_dry_run_disposition`, `run_set_command`), `agent_workflows/runner_shared.py:9569,17900,18287,18353,18479,18591,64448`, `CHANGELOG.md:7`, `aw show 34raq-qis62`, plan `L12,L34,L49,L52,L121,L130` | Four minor factual/citation inaccuracies: `E-02` cited `_dry_run_disposition` instead of `run_set_command` as the fourth `status_set` `resolve_project_context` caller; `OQ-01` counted six instead of seven `runner_shared._meta_context_for_repo` call sites; `## Goal` called graduated backlog `34raq-qis62` "open"; and `E-04` / `## Spec / documentation sync` truncated the `CHANGELOG.md` heading. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `run_set_command`, seven call sites, "graduated" backlog status, and exact `CHANGELOG.md` heading citation (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which symbol in `agent_workflows/review_split.py` should `E-03` test to verify delegation through `status_set._meta_context_for_repo`? | Test `agent_workflows/review_split.py::_meta_context(repo_root)`. | Adding a new alias `_meta_context_for_repo` in `review_split.py` (unneeded scope expansion outside `scope_paths`) or dropping `review_split` test coverage. | `agent_workflows/review_split.py:340-342`, `agent_workflows/status_set.py:235-254`. | yes |

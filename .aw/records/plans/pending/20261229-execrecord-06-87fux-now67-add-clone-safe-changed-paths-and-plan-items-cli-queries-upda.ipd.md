---
id: 87fux-now67
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/87fux-now67.jsonl; use `aw show 87fux-now67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add clone-safe changed_paths and plan_items CLI queries, update docs, and verify Set execrecord

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete specification `34yef-mak44` requirement `R-11` and acceptance criteria `AC-03(a)`, `AC-03(c)`, `AC-08` (`aw runs analyze` non-regression), and `AC-10` on combined `HEAD` after children `78han-nah62`, `34piy-cog36`, and `40nex-vig96` execute: expose clone-safe `changed_paths` and `plan_items` queries on `aw find` (`--changed-path`, `--item-decision`, `--verifier-verdict`), refine `aw show <id6> --with-runs` tracked-execution rendering, update CLI `--help` and repository documentation, add shallow-clone end-to-end tests (`git clone --depth 1`), and run whole-Set verification.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Clone-safe CLI queries, documentation sync, and whole-Set verification

- [ ] E-01 Add clone-safe `--changed-path`, `--item-decision`, and `--verifier-verdict` query flags to `aw find` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`.
  - Depends on: none
  - Expected outcome: `aw find` (registered in `cli.py` and declared in `command_surface.py` under `command="find"`) accepts `--changed-path <repo-relative-path>`, `--item-decision <verified|refused|accepted-with-override>`, and `--verifier-verdict <agrees|disagrees|not-checked|unrecognized>`. When any execution-record filter is active, `aw find` queries SQLite directly via `artifact_meta.query_changed_paths` and `artifact_meta.query_plan_items` (requiring zero local `.aw/records/runs/` files, so it works on `git clone --depth 1`), filters matching plans, and includes matched `changed_paths` rows (`path`, `change`, `from_path`, `in_scope`, `scope_reason`, `finalize_seq`) and matched `plan_items` rows (`item_id`, `item_kind`, `result`, `verifier_verdict`, `decided_by`, `decision`, `evidence_present`, `source`, `finalize_seq`) in human, `--json`, and `--agent` outputs. Human output displays both the plan ID/path and the matched item IDs (answering "which V-items were refused") or changed-path details (answering "which plans changed file X"). `aw find --help` documents all three flags clearly.
  - Execution state: pending

- [ ] E-02 Enhance `agent_workflows/meta_cli.py::render_artifact_runs_human` to display tracked `changed_paths` and `plan_items` details cleanly in `aw show <id6> --with-runs`.
  - Depends on: E-01
  - Expected outcome: `meta_cli.render_artifact_runs_human` renders `runs.tracked_execution["changed_paths"]` and `runs.tracked_execution["plan_items"]` rows returned by `run_index.query_artifact_runs` cleanly with `[source: tracked]` attribution (preserving `record_source` and preserving existing `run_index` CLI tests and `aw runs analyze` behavior untouched).
  - Execution state: pending

- [ ] E-03 Update documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md`) per `R-11` and `AC-10`.
  - Depends on: E-02
  - Expected outcome: All four documents accurately describe `op: finalize` (including `changed_paths`, `items`, `turns`, and orchestrator rollup exception), the `changed_paths` and `plan_items` SQLite cache tables, `executed_transition_gate` enforcement, `aw check meta`'s `evidence-changed-after-finalize` check (Section 15 of `docs/cli-output-contract.md`), and the clone-safe `aw find --changed-path` / `--item-decision` / `--verifier-verdict` flags and `aw ipd finalize` verification flags. User-facing prose contains zero em dashes or en dashes (per `AGENTS.md`).
  - Execution state: pending

- [ ] E-04 Add `tests/test_exec_record_queries_and_e2e.py` proving `AC-03(a)`, `AC-03(c)`, `AC-08` (`aw runs analyze` non-regression), and `AC-10` (`--help` verification).
  - Depends on: E-03
  - Expected outcome: New end-to-end test module `tests/test_exec_record_queries_and_e2e.py` passes assertions covering: (a) creating a repository with finalized plans (including a renamed file and a plan carrying a `refused` V-item decision), performing a real `git clone --depth 1` into a fresh directory with zero local `.aw/records/runs/`, and verifying `aw find plans --changed-path <file>` answers "which plans changed file X" and `aw find plans --item-decision refused` answers "which V-items were refused" in human, `--json`, and `--agent` modes, plus `aw show <id6> --with-runs` shows tracked `changed_paths` and `plan_items`; (b) end-to-end reopen (`--allow-terminal-reopen`) and re-finalize preserves both `finalize_seq` sets in `changed_paths` while updating `plan_items` and `scope_result` to the latest finalize, and post-finalize evidence tampering triggers `aw check meta` `evidence-changed-after-finalize`; (c) `aw runs analyze` output on a fixture run matches expected output without regression; and (d) `aw find --help` and `aw ipd finalize --help` document the new query and verification flags.
  - Execution state: pending

- [ ] E-05 Run whole-Set verification on combined `HEAD` across all Set `execrecord` deliverables.
  - Depends on: E-04
  - Expected outcome: Bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent` all pass cleanly on combined `HEAD`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py` defines `aw find` flags under `if _verb == "find":` (including `--with-runs`) and handles `aw find` dispatch in the `find` handler using `artifact_meta._open_for_read`; `agent_workflows/command_surface.py` registers `CommandDeclaration(command="find", ...)` with `legacy_flags`.
- `agent_workflows/run_index.py::query_artifact_runs` already queries `changed_paths` and `plan_items` from SQLite when those tables exist (`_TRACKED_EXECUTION_QUERIES`), copying `plan_items.source` into `record_source` and setting `source = "tracked"`.
- `agent_workflows/meta_cli.py::render_artifact_runs_human` already iterates `runs_dict.get("tracked_execution")` and prints table row counts with `[source: tracked]`.
- `AGENTS.md` forbids em dashes and en dashes in user-facing documentation (`docs/*.md`, `.aw/records/plans/README.md`).
- Specification `34yef-mak44` Section 8 delegated choice (2) assigns exact CLI query flag selection to this Set; `--changed-path`, `--item-decision`, and `--verifier-verdict` on `aw find` directly complement `aw find --with-runs` and `aw show --with-runs` without adding a new top-level leaf verb.

## Findings

- Existing `aw find` supports `--json`, `--agent`, and human output modes, and already reads `.aw/state/index.db` directly via `artifact_meta`, making it clone-safe by construction on `git clone --depth 1`.
- Adding execution-record filter flags on `aw find` requires returning matched `item_id` details when `--item-decision` or `--verifier-verdict` is passed so operators and agents receive the exact refused V-item IDs rather than only plan IDs.

## Proposed changes (ordered, validatable)

### Clone-safe query flow

```mermaid
flowchart LR
    Clone["git clone --depth 1 (zero local runs/)"] --> Cache["artifact_meta opens/rebuilds .aw/state/index.db from .aw/records/meta/*.jsonl"]
    Cache --> Q1["aw find plans --changed-path X -> query_changed_paths (idx_changed_paths_path)"]
    Cache --> Q2["aw find plans --item-decision refused -> query_plan_items (plan_items)"]
    Cache --> Q3["aw show <id6> --with-runs -> run_index.query_artifact_runs (tracked_execution)"]
    Q1 --> Out["Human / --json / --agent output with matched path & item details"]
    Q2 --> Out
    Q3 --> Out
```

### Ordered changes

1. **CLI query surface (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`):**
   - Add `--changed-path` (`metavar="PATH"`, default `None`), `--item-decision` (`choices=("verified", "refused", "accepted-with-override")`, default `None`), and `--verifier-verdict` (`choices=("agrees", "disagrees", "not-checked", "unrecognized")`, default `None`) to `aw find` in `cli.py` and register them in `command_surface.py`'s `command="find"` declaration.
   - In `aw find` execution: when any of these flags is provided, query `artifact_meta.query_changed_paths` and/or `artifact_meta.query_plan_items`, intersect matching plan `id6`s with the existing `aw find` results (defaulting `types` to `["plans"]` when `type` is omitted and an execution-record filter is set), attach `matched_changed_paths` and/or `matched_plan_items` onto each structured item and into `data` (`changed_paths_matches`, `plan_items_matches`), and format concise human output lines displaying the matched plan and the specific changed-path status or matched `item_id` + `decision` + `verifier_verdict`.
2. **Tracked execution rendering (`agent_workflows/meta_cli.py`):**
   - Keep `render_artifact_runs_human` backward-compatible with existing `run_index` tests while cleanly listing `changed_paths` and `plan_items` summary details under `Tracked execution [source: tracked]:`.
3. **Documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, `.aw/records/plans/README.md`):**
   - Document `op: finalize`, `changed_paths`, `plan_items`, `executed_transition_gate`, `evidence-changed-after-finalize`, and the new `aw find` / `aw ipd finalize` flags with plain ASCII hyphens (no em or en dashes).
4. **Shallow-clone E2E and whole-Set verification (`tests/test_exec_record_queries_and_e2e.py`):**
   - Exercise real `git clone --depth 1` queries, reopen + re-finalize, `aw check meta`, `aw runs analyze` non-regression, and `--help` output, followed by full suite, type-check, repository checks, citation checks, and leak-sanitizer verification.

## Deferred / out of scope (with reason)

- Tracked `op: turn` events, `AW-ITEM` attribution, exact decimal currencies, and `turns`/`turn_items` queries: split into approved standalone specification `11dih-koc76` (`.aw/records/specs/approved/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md`) on 2026-12-28 (`OQ-31`, non-goal `N2`).
  - Carrier-Declined: explicitly non-goal N2 of approved specification 34yef-mak44 per maintainer OQ-31 split on 2026-12-28; owned independently by approved specification 11dih-koc76.
- Promoting `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in specification `76hik-sih74` finding-code registry (`SPEC_76HIK_FINDING_CODES`) to consume `op: finalize` records: separate follow-on work outside specification `34yef-mak44`'s scope (`R-01` through `R-12`).
  - Carrier-Declined: outside specification 34yef-mak44 requirements R-01 through R-12; specification 76hik-sih74 finding-code binding is tracked independently under Set findcodes.

## Scope check

- Over-scope: none. Touches only `cli.py`, `command_surface.py`, `meta_cli.py`, the 4 documentation files, and 1 new E2E test file (8 total `scope_paths`).
- Under-scope: none. Completes `R-11`, `AC-03(a)`, `AC-03(c)`, `AC-08` (`aw runs analyze`), `AC-10`, and whole-Set verification on combined `HEAD`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_cli_find.py tests/test_find_filters.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py`
- Whole-Set gate on combined `HEAD`:
  - `python3 -m pytest`
  - `python3 -m mypy agent_workflows`
  - `aw check --agent`
  - `aw check meta --agent`
  - `aw check citations`
  - `aw attention --check`
  - `aw sanitize --agent`

## Spec / documentation sync

- Updates `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md` (`R-11` / `AC-10`).
- Specification `34yef-mak44` requires no amendment; once all six children of Set `execrecord` reach `executed`, the runner/autoclose workflow marks `34yef-mak44` and backlog `20pic-dex34` appropriately per repository lifecycle rules.

## Open questions

No open questions. Specification `34yef-mak44` Section 8 delegated choice (2) assigns CLI query flags to this Set, resolved here as `--changed-path`, `--item-decision`, and `--verifier-verdict` on `aw find`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_cli_find.py tests/test_find_filters.py` output and `aw find --help` excerpt confirming `--changed-path`, `--item-decision`, and `--verifier-verdict` work in human, `--json`, and `--agent` modes.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py` output confirming `aw show <id6> --with-runs` renders tracked `changed_paths` and `plan_items` cleanly and `aw runs analyze` does not regress.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `git diff --stat` covering `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md`, plus `aw check citations` output confirming valid citations and zero em/en dashes in updated user-facing prose.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py` output confirming real `git clone --depth 1` queries (`--changed-path` and `--item-decision refused`), end-to-end reopen + re-finalize retention, `aw check meta` tamper detection, `aw runs analyze` non-regression, and `--help` assertions all pass.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted outputs on combined `HEAD` covering every Set `execrecord` deliverable unit (`tests/test_artifact_meta_finalize.py`, `tests/test_ipd_finalize_record.py`, `tests/test_runner_finalize_verdicts.py`, `tests/test_cutover_log_gates.py`, `tests/test_check_meta.py`, and `tests/test_exec_record_queries_and_e2e.py`), plus bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`, all passing with zero errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `tests/test_exec_record_queries_and_e2e.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`). Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 87fux-now67 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: after every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence, complete the lifecycle transition via `aw ipd finalize 87fux-now67 --actor <agent/model> --message "<summary>" --apply` (or report completion in a managed runner lane so the coordinator finalizes).

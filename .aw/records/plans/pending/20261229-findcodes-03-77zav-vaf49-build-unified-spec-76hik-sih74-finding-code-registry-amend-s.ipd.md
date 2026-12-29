---
id: 77zav-vaf49
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/77zav-vaf49.jsonl; use `aw show 77zav-vaf49`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Build unified spec 76hik-sih74 finding-code registry, amend spec citations, and resolve Section 6.2 open items

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete Set `findcodes` on combined `HEAD` after Implementation Plan Documents (IPDs) `29huc-saj30` and `49qed-zoz47` reach `executed` by:

1. Filing a post-2.0.0 backlog carrier for the unbuilt `IPD-REUSE-*` family (specification `76hik-sih74` Section 4.7).
2. Expanding `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` to all 11 Section 4.6 rows and adding a unified, machine-validated `agent_workflows/run_evidence.py::SPEC_76HIK_FINDING_CODES` (proposed) registry covering all 69 surviving finding codes across specification `76hik-sih74` Sections 4.2 through 4.11 (58 `BOUND` and reachable, 11 `UNBOUND-BY-DEPENDENCY` citing live durable owners, 0 `UNBOUND-UNBUILT`, reflecting the 2026-12-29 maintainer retirement of `RUN-COMMIT-GATEWAY` in `29huc-saj30` `OQ-01`).
3. Amending specification `76hik-sih74` preamble, Sections 4.3 through 4.12, and all eight bullets of Section 6.2 so every finding code cites its shipped enforcer or durable carrier and zero unowned open items remain in Section 6.2.
4. Updating `tests/test_ipd_exec_finding_codes.py`, adding behavioral spec-pinning and reachability tests in `tests/test_all_finding_codes_registry.py`, and running whole-Set verification.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: File reusable-IPD carrier and build unified finding-code registry

- [x] E-01 File a post-2.0.0 backlog carrier for `IPD-REUSE-*` via `aw backlog new`
  - Depends on: none
  - Expected outcome: Running `aw backlog new --set rk25gap --priority low --work-kind feature --blocks-release - --summary "Build reusable IPD instance execution record and source-stability verification (76hik-sih74 4.7)" --body "..." --apply` creates one live open backlog item under `.aw/records/backlog/open/` (and its companion `.aw/records/meta/<id>.jsonl`) owning `IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, and `IPD-REUSE-NO-TERMINAL-MOVE`. Record the minted `<reuse-carrier-id>` for use in `E-02` and `E-03`.
  - Execution state: performed

- [x] E-02 Expand `IPD_EXEC_FINDING_CODES` to 11 rows and add `SPEC_76HIK_FINDING_CODES` plus `validate_all_finding_tables` in `agent_workflows/run_evidence.py`
  - Depends on: E-01
  - Expected outcome: `agent_workflows/run_evidence.py` expands `IPD_EXEC_FINDING_CODES` from 3 to all 11 Section 4.6 rows (9 `BOUND` to shipped reachable predicates in `ipd_lifecycle`, `ipd_lint`, `ipd_schema`, `runner_shared`, and `check_engine`; `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` kept honestly `UNBOUND_BY_DEPENDENCY` citing graduated backlog `20pic-dex34` / specification `34yef-mak44` so the gibberish-evidence pin remains intact), updates `ipd_exec_finding_codes` docstring, and updates `validate_ipd_exec_finding_table` to 11 rows. It adds family tables for Sections 4.3 (`IPD_DEP_FINDING_CODES`, 5/5 `BOUND`, prefix `IPD-DEP-`), 4.4 (`IPD_REVIEW_FINDING_CODES`, 7/7 `BOUND`, prefix `IPD-REVIEW-`, with `IPD-REVIEW-HISTORY` `inspects` matching the Section 4.4 update in `E-03`: `.aw/records/meta/<id6>.jsonl review events, status-set receipt, run ID, actor, timestamp, summary`), 4.5 (`IPD_APPROVAL_FINDING_CODES`, 2/2 `BOUND`, prefixes `("IPD-HUMAN-", "IPD-AUTO-")`), 4.7 (`IPD_REUSE_FINDING_CODES`, 3/3 `UNBOUND_BY_DEPENDENCY` citing `<reuse-carrier-id>`, prefix `IPD-REUSE-`), 4.8 (`SPEC_FINDING_CODES`, 14/14 `BOUND`, prefix `SPEC-`), 4.9 (`BACKLOG_FINDING_CODES`, 6/6 `BOUND`, prefix `BACKLOG-`), 4.10 (`PROMPT_FINDING_CODES`, 1 `BOUND` `PROMPT-UNVERIFIABLE` and 6 `UNBOUND_BY_DEPENDENCY` citing blocked sibling `24qim-bev60`, prefix `PROMPT-`), and 4.11 (`NONRUN_FINDING_CODES`, 3/3 `BOUND`, prefix `NONRUN-`), plus the unified `SPEC_76HIK_FINDING_CODES` tuple (69 codes total), `SPEC_76HIK_FINDING_CODES_BY_CODE` mapping, `predicate_verdicts_for` lookup fallback into `SPEC_76HIK_FINDING_CODES_BY_CODE`, and `validate_all_finding_tables()` verifying uniqueness, per-family prefix rules, binding honesty, reachability of every `BOUND` predicate via `prove_predicate_reachability`, zero `UNBOUND_UNBUILT` entries, abort derivation, and message/recovery checks (supporting `BACKLOG-GRADUATE-COUNT`'s multi-branch cell containing `[BACKLOG-GRADUATE-COUNT]` and `PROMPT-UNVERIFIABLE`'s `"with aw <host> run <selector>"` recovery phrase without weakening `validate_finding_table()` or `validate_ipd_exec_finding_table()`).
  - Execution state: performed

### Task group 2: Amend specification 76hik-sih74 Sections 4 and 6.2 and run whole-Set verification

- [x] E-03 Amend specification `76hik-sih74` preamble, Sections 4.3 through 4.12, and Section 6.2
  - Depends on: E-01, E-02
  - Expected outcome: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` updates: (a) the stale Section 4 preamble measurement paragraph to reflect the measured 69 surviving codes across Sections 4.2-4.11 (58 `BOUND` and reachable, 11 `UNBOUND-BY-DEPENDENCY` with live owners, 1 retired `RUN-COMMIT-GATEWAY` per 2026-12-29 maintainer ruling in `29huc-saj30` `OQ-01` alongside `RUN-NO-PUSH`, 0 `UNBOUND-UNBUILT`); (b) Sections 4.3-4.12 notes placed AFTER each section's Markdown table (never between a `### 4.x` heading and its table, preserving `_parse_spec_4_6_rows` in `tests/test_ipd_exec_finding_codes.py`) citing each family's shipped enforcer symbols and native diagnostic codes, updating Section 4.4 `IPD-REVIEW-HISTORY` `What is inspected` from `` `Workflow history`, status-set receipt, run ID, actor, timestamp, summary `` to `.aw/records/meta/<id6>.jsonl review events, status-set receipt, run ID, actor, timestamp, summary` (spec `45xew-rij49`, matching `IPD_REVIEW_FINDING_CODES` in `E-02`), aligning Section 4.5 with specs `51guk-gox88` and `96neb-muh63`, documenting `autoclose.evaluate_spec_autoclose` as the zero-agent enforcer for Section 4.8 `implementing -> implemented` while keeping `runner_action("spec", "implementing", uncited_trace_ids=False) == "undetermined"`, citing `<reuse-carrier-id>` in Section 4.7, citing `24qim-bev60` in Section 4.10, and citing `runner_shared.refuse_unrunnable_selected_types` in Section 4.11; and (c) all eight bullets of Section 6.2 with explicit resolved decisions or durable owner IDs (`52buf-teg82`/`58viz-tuv85`/`20pic-dex34`, `51guk-gox88`/`96neb-muh63`, `24qim-bev60`, 2026-10-11 `23geg-reg69` ruling in 5.2, `host_capability_registry.py`/`76nub-zeg59`, `.aw/config/project.json` `dependency_schema` + `.github/workflows/tests.yml`, `specs.check_spec_completeness` + `24qim-bev60`, and `72wad-nit19`).
  - Execution state: performed

- [x] E-04 Update `tests/test_ipd_exec_finding_codes.py`, add `tests/test_all_finding_codes_registry.py`, and run whole-Set verification
  - Depends on: E-02, E-03
  - Expected outcome: `tests/test_ipd_exec_finding_codes.py` updates `test_spec_pinning_e04` and `test_accessors_and_validator_e03` for all 11 Section 4.6 rows (including 11-element replacement tuples in the negative validator tests so `RC-BINDING` is isolated from `RC-COUNT`) while preserving the `test_binding_honesty_e05` gibberish-evidence pin for `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE`. New `tests/test_all_finding_codes_registry.py` parses every finding-code table in specification `76hik-sih74` Sections 4.2 through 4.11, asserts exact code-set and cell transcription equality against `SPEC_76HIK_FINDING_CODES`, asserts `validate_all_finding_tables().ok` is `True`, asserts `predicate_verdicts_for` resolves codes from all 10 families, asserts zero `UNBOUND_UNBUILT` codes, asserts every `UNBOUND_BY_DEPENDENCY` row names a live non-terminal backlog or spec ID on disk, and asserts every Section 6.2 bullet records a resolution or owner. Whole-Set verification (`python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, `aw sanitize --agent`) passes on combined `HEAD`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` (added by executed plan `96ruh-tor56`) established the anti-fail-open convention: a `RunFindingCode` row is `BOUND` only when shipped, reachable predicates genuinely decide every clause of its pass criterion; otherwise it stays `UNBOUND_BY_DEPENDENCY` naming the missing machinery and carrier.
- `agent_workflows/run_evidence.py::_validate_finding_row` enforces strict `row.message.startswith("[" + row.code + "]")` and `": aw " in row.message` checks for `RUN-*` and `IPD-EXEC-*`. Two verbatim spec cells outside those tables differ slightly in surface phrasing (`BACKLOG-GRADUATE-COUNT` opens with `"Zero IPDs authored: \`[BACKLOG-GRADUATE-COUNT]..."` and `PROMPT-UNVERIFIABLE` uses `"with aw <host> run <selector>"` without a colon before `aw `), and `IPD_APPROVAL_FINDING_CODES` uses two prefixes (`IPD-HUMAN-` and `IPD-AUTO-`); `validate_all_finding_tables()` must accommodate those verified spec shapes cleanly without weakening `validate_finding_table()` or `validate_ipd_exec_finding_table()`.
- `agent_workflows/run_evidence.py::predicate_verdicts_for` currently looks up string codes only in `RUN_FINDING_CODES_BY_CODE` and `IPD_EXEC_FINDING_CODES_BY_CODE`; adding a fallback to `SPEC_76HIK_FINDING_CODES_BY_CODE` makes string-based reachability queries work across all 69 codes.
- `tests/test_ipd_exec_finding_codes.py::IpdExecFindingCodesTests.test_binding_honesty_e05` intentionally pins the gibberish-evidence hole in `ipd_lint` for `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE`; those two rows must stay `UNBOUND_BY_DEPENDENCY` citing `20pic-dex34` / specification `34yef-mak44` until structured execution records ship. Also note `_parse_spec_4_6_rows` matches `### 4.6 One-off IPD execution verification\s*\n\n(.*?)\n\n[^\n|]`, so Section 4.6 notes must follow the table, not precede it.
- Every shipped enforcer symbol slated for `BOUND` rows was verified `reachable` via `agent_workflows/run_evidence.py::prove_predicate_reachability`:
  - Section 4.3 `IPD-DEP-*`: `ipd_schema.parse_item_dependencies`, `check_engine.evaluate_ipd_dependencies`, `ipd_lint.check_item_dependencies`, `check_engine.build_dependency_index`, `check_engine.build_federated_dependency_index`, `ipd_schema.item_dependency_cycles`, `runner_shared.analyze_freeze_dependencies`, `runner_shared.enforce_dependency_preflight`, `runner_shared.dependency_status_detailed`, `runner_shared.cascade_dependency_blocked`, `runner_shared.dependency_reasons`.
  - Section 4.4 `IPD-REVIEW-*`: `ipd_lint.lint_file`, `lifecycle_policy.evaluate_transition`, `ipd_lifecycle.validate_transition`, `review_sequence.check_S7`, `review_sequence.structural_diff`, `review_sequence.count_verdict_bearing_entries`, `reviews.record_review`, `plan_readiness.is_plan_review_approved`, `runner_shared.check_review_lane_artifacts`, `runner_shared._filter_lifecycle_record_paths`, `orchestrator_readiness.review_readiness`, `check_engine.check_types`.
  - Section 4.5 IPD approval: `lifecycle_policy.evaluate_transition`, `plan_readiness.approval_refusals`, `plan_readiness.review_staleness_index`, `plan_readiness.is_plan_review_approved`.
  - Section 4.6 `IPD-EXEC-*`: `ipd_lifecycle.begin`, `ipd_lifecycle.finalize_precheck`, `ipd_lifecycle.finalize`, `ipd_lifecycle.finalize_journal_path`, `ipd_lifecycle._reconcile_scope`, `ipd_schema.bijection_errors`, `ipd_lint.lint_file`, `runner_shared.dependency_status_detailed`, `check_engine.check_refs`, `check_engine.check_release_gate_consistency`, `check_engine.check_ipd_dependencies`.
  - Section 4.8 `SPEC-*`: `specs.validate_spec`, `specs.validate_spec_state`, `specs.run_check`, `specs.run_set`, `specs.check_spec_completeness` (from `49qed-zoz47`), `check_engine.check_spec_review_attestation`, `lifecycle_policy.evaluate_transition`, `production_checks.spec_plan_count`, `production_checks.spec_plan_conformance`, `production_checks.spec_plan_set`, `production_checks.spec_plan_trace`, `production_checks.spec_plan_gate_carry`, `production_checks.spec_implementing_transition` (from `49qed-zoz47`), `production_checks.spec_linked_plans`, `production_checks.spec_child_outcomes`, `production_checks.spec_implemented_evidence`, `production_checks.spec_implemented_transition`, `autoclose.evaluate_spec_autoclose`, `autoclose.close_spec_autoclose`.
  - Section 4.9 `BACKLOG-*`: `production_checks.backlog_graduate_count`, `production_checks.backlog_graduate_ipd`, `production_checks.backlog_graduate_set`, `production_checks.backlog_gate_handoff`, `production_checks.backlog_graduate_legitimacy`, `production_checks.backlog_cross_tree`.
  - Section 4.10 `PROMPT-UNVERIFIABLE`: `run_evidence.aggregate_run_exit` (wired to `--unverifiable-ok` and `--allow-unverifiable` via `runner_shared.run_exit_code` in executed plan `59reh-rip26`).
  - Section 4.11 `NONRUN-*`: `check_engine.check_type`, `run_selection_policy.action_for_status`, `runner_shared.refuse_unrunnable_selected_types`, `runner_shared.refuse_type_scoping_outside_the_review_sweep`.
- Note on symbol naming: use `check_engine.check_types` and `check_engine.check_type` (both verified `reachable`); do not cite nonexistent `check_engine.check_plans`, `check_engine.check_specs`, or `check_engine.check_meta`.

### Unified finding-code registry structure

```mermaid
erDiagram
    SPEC_76HIK_SECTIONS_4_2_TO_4_11 ||--|{ SPEC_76HIK_FINDING_CODES : "transcribed byte-for-byte"
    SPEC_76HIK_FINDING_CODES ||--o{ BOUND_PREDICATE : "58 BOUND codes (reachability proven)"
    SPEC_76HIK_FINDING_CODES ||--o{ LIVE_CARRIER : "11 UNBOUND-BY-DEPENDENCY codes"
    LIVE_CARRIER {
        string id6 "20pic-dex34 | 24qim-bev60 | reuse-carrier"
    }
    SECTION_6_2_ITEM ||--|| DECISION_OR_OWNER : "8/8 resolved or transferred"
```

## Findings

- Backlog `57yam-tuq41` (2026-10-25 at `5db4791c1`) counted 58 codes; re-measured at current `HEAD`, specification `76hik-sih74` Sections 4.2 through 4.11 define 70 codes (12 `RUN-*` plus 58 non-`RUN-*` codes). Following the maintainer's 2026-12-29 resolution of `29huc-saj30` `OQ-01` to retire `RUN-COMMIT-GATEWAY`, 69 codes remain.
- All eight bullets in specification `76hik-sih74` Section 6.2 are either already implemented/decided in the repository (`52buf-teg82`/`58viz-tuv85`, `51guk-gox88`/`96neb-muh63`, 2026-10-11 `23geg-reg69` ruling, `host_capability_registry.py`/`76nub-zeg59`, `.aw/config/project.json` `dependency_schema` + `.github/workflows/tests.yml`, `72wad-nit19`), resolved by Order 02 (`specs.check_spec_completeness`), or owned by existing live backlog items (`24qim-bev60` for check-recipe registry and prompt placeholders; graduated `20pic-dex34` for structured execution-record payloads).

## Proposed changes (ordered, validatable)

1. **New open backlog item (`.aw/records/backlog/open/...backlog.md` + `.aw/records/meta/<id>.jsonl`)**:
   - Create via `aw backlog new --set rk25gap --priority low --work-kind feature --blocks-release - --apply` to own `IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, and `IPD-REUSE-NO-TERMINAL-MOVE` (post-2.0.0; zero reusable plans exist today).
2. **`agent_workflows/run_evidence.py`**:
   - Expand `IPD_EXEC_FINDING_CODES` to all 11 Section 4.6 rows (9 `BOUND`, 2 `UNBOUND_BY_DEPENDENCY` naming graduated `20pic-dex34` / `34yef-mak44`), update `ipd_exec_finding_codes()` docstring, and update `validate_ipd_exec_finding_table()` to expect 11 rows.
   - Add `IPD_DEP_FINDING_CODES` (5), `IPD_REVIEW_FINDING_CODES` (7), `IPD_APPROVAL_FINDING_CODES` (2), `IPD_REUSE_FINDING_CODES` (3), `SPEC_FINDING_CODES` (14), `BACKLOG_FINDING_CODES` (6), `PROMPT_FINDING_CODES` (7), and `NONRUN_FINDING_CODES` (3).
   - Define `SPEC_76HIK_FINDING_CODES: Tuple[RunFindingCode, ...]` concatenating all 10 tables in spec order (69 codes total), `SPEC_76HIK_FINDING_CODES_BY_CODE`, extend `predicate_verdicts_for` to fall back to `SPEC_76HIK_FINDING_CODES_BY_CODE`, and add `validate_all_finding_tables() -> EvidenceValidationResult` validating every row (per-family prefix rules including `("IPD-HUMAN-", "IPD-AUTO-")` for Section 4.5, binding state, reachability of `BOUND` predicates, non-empty `waiting_on` naming an owner for `UNBOUND_BY_DEPENDENCY`, zero `UNBOUND_UNBUILT`, abort derivation, message prefix, and recovery command).
   - Extend `_validate_finding_row` with opt-in flags (defaulting strict `False` so `validate_finding_table()` and `validate_ipd_exec_finding_table()` stay unchanged) used by `validate_all_finding_tables()` for the two verified non-`RUN`/`IPD-EXEC` spec cells: `BACKLOG-GRADUATE-COUNT` (multi-branch cell containing `[BACKLOG-GRADUATE-COUNT]` and `: aw `) and `PROMPT-UNVERIFIABLE` (verbatim cell containing `"with aw <host> run <selector>"` without a colon before `aw `), preserving exact byte-for-byte spec-table cell transcription.
3. **`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`**:
   - Update the dated Section 4 preamble measurement paragraph to report the current binding state (58 `BOUND` and reachable, 11 `UNBOUND-BY-DEPENDENCY` with live owners, 1 retired `RUN-COMMIT-GATEWAY` per 2026-12-29 maintainer ruling in `29huc-saj30` `OQ-01` alongside `RUN-NO-PUSH`, 0 `UNBOUND-UNBUILT`).
   - Update Section 4.4 `IPD-REVIEW-HISTORY` `What is inspected` from `` `Workflow history`, status-set receipt, run ID, actor, timestamp, summary `` to `.aw/records/meta/<id6>.jsonl review events, status-set receipt, run ID, actor, timestamp, summary` (spec `45xew-rij49`, matching `IPD_REVIEW_FINDING_CODES` byte-for-byte), and add brief enforcer-citation notes AFTER each table in Sections 4.3 through 4.11 (never between a `### 4.x` heading and its table, preserving `_parse_spec_4_6_rows`; including `autoclose.py` in 4.8, `<reuse-carrier-id>` in 4.7, `24qim-bev60` in 4.10, and `refuse_unrunnable_selected_types` in 4.11).
   - Resolve or assign durable owners to all eight bullets in Section 6.2:
     1. Run ledgers (`52buf-teg82` / `58viz-tuv85`) and large captured outputs: stored under `<runs root>/<run-id>/` (`runner_shared.state_root`, gitignored), with inline capture bounded by `run_evidence.capture_command`'s `max_output_bytes` and structured turn/item payload records owned by graduated backlog `20pic-dex34` (`34yef-mak44`).
     2. Authenticated approval receipts: resolved by implemented specs `51guk-gox88` (`--by-human` honest speed bump; cryptographic signatures/TTY proof rejected) and `96neb-muh63` (`lifecycle_policy.py` contract-closed approval transitions).
     3. Check-recipe registry format: moved to blocked sibling backlog `24qim-bev60` (`Gate-Ref: 60zop-sep21`, post-2.0.0).
     4. Host sandbox push/network capabilities: resolved by the 2026-10-11 maintainer ruling in Section 5.2 (`supports_deny_tcp_port` `96wur-yiy40`, `supports_egress_filtering` `69cug-tox26`; push confinement decided against via `23geg-reg69`).
     5. Evidence Time To Live (TTL) and probe recipes: resolved by `agent_workflows/host_capability_registry.py` (`76nub-zeg59`: `DEFAULT_EVIDENCE_TTL_DAYS = 90`, isolated positive probe harness, 9 negative probe classes; `host_sandbox_profile.probe_runner_safety_capabilities` documented as a process-lifetime runtime memo).
     6. Dependency-schema cutover and Continuous Integration (CI) grandfather severity: resolved by `.aw/config/project.json` `cutovers.dependency_schema` (`"2026-09-01"`, read by `config.dependency_cutover_date`) and `.github/workflows/tests.yml` `aw check plans` (`error` fail-closed post-cutover; `info` advisory exit 0 pre-cutover).
     7. Bounded placeholder vocabulary and completeness rules: spec half resolved by `specs.check_spec_completeness` (`49qed-zoz47`); prompt-contract half moved to blocked sibling backlog `24qim-bev60`.
     8. Spec requirement IDs for `SPEC-PLAN-TRACE`: resolved by implemented spec `72wad-nit19` and `production_checks.spec_requires_requirement_ids` (cutover `20261001`).
4. **`tests/test_ipd_exec_finding_codes.py` and `tests/test_all_finding_codes_registry.py`**:
   - Update `tests/test_ipd_exec_finding_codes.py` (`test_spec_pinning_e04` and `test_accessors_and_validator_e03`, including 11-element negative-validator tuples) for 11 rows while keeping the gibberish-evidence pin intact.
   - Add `tests/test_all_finding_codes_registry.py` testing full spec-table parsing across Sections 4.2-4.11, `validate_all_finding_tables().ok`, `predicate_verdicts_for` across all 10 families, zero `UNBOUND_UNBUILT`, live non-terminal owner resolution for every `UNBOUND_BY_DEPENDENCY` row, and zero unowned bullets in Section 6.2.

## Deferred / out of scope (with reason)

- Tracked `.prompt.md` dispatch, Run-contract parser, check-recipe registry, and prompt placeholder vocabulary: owned by blocked sibling backlog `24qim-bev60` (post-2.0.0).
  - Carrier: 24qim-bev60
- Structured execution-record action receipts and evidence IDs (`IPD-EXEC-E-COMPLETE`, `IPD-EXEC-V-EVIDENCE` unbuilt sub-clauses): owned by graduated backlog item `20pic-dex34` (graduated to Set `execrecord` implementing approved specification `34yef-mak44`, `Blocks-Release: next`).
  - Carrier: 20pic-dex34
- Reusable IPD frozen instance records and byte-stability verification (`IPD-REUSE-*`): `E-01` of this plan creates its dedicated post-2.0.0 open backlog carrier via `aw backlog new --apply`.
  - Carrier-Declined: E-01 of this plan creates the dedicated open backlog carrier via aw backlog new --apply during execution; no pre-existing carrier ID exists before E-01 runs.

## Scope check

- Over-scope: none. Touches only `run_evidence.py`, specification `76hik-sih74`, the single new `IPD-REUSE-*` backlog item and companion metadata log, and the two finding-code test modules (6 declared `scope_paths`).
- Under-scope: none. Covers all 69 surviving finding codes across Sections 4.2-4.11, all eight Section 6.2 items, and whole-Set verification on combined `HEAD`.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_ipd_exec_finding_codes.py tests/test_all_finding_codes_registry.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py tests/test_run_finding_reachability.py tests/test_run_evidence_completion.py tests/test_host_capability_extension.py tests/test_run_commit_contents.py tests/test_spec_finding_codes.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`
5. `aw check citations`
6. `aw attention --check`
7. `aw sanitize --agent`

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (preamble, Sections 4.3-4.12, Section 6.2), declared in `Scope-Paths`.

## Open questions

No open questions. Every `BOUND` predicate is verified reachable, `RUN-COMMIT-GATEWAY` retirement was authorized by the maintainer on 2026-12-29 (`29huc-saj30` `OQ-01`), every `UNBOUND_BY_DEPENDENCY` row names a live durable owner, and every Section 6.2 bullet maps to a shipped implementation, recorded maintainer decision, or live backlog item.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `aw show <reuse-carrier-id>` output confirming the newly created post-2.0.0 backlog item is `open`, ungated (`blocks_release: null`), and tracked under `.aw/records/backlog/open/`.
  - Observed evidence: Minted carrier `75kef-gas64` via `python3 -m agent_workflows backlog new --set rk25gap --priority low --work-kind feature --blocks-release - ... --apply`. `aw show 75kef-gas64 --history` exited 0: `== backlog/open/20261229-rk25gap-01-75kef-gas64-build-reusable-ipd-instance-execution-record-and-s.backlog.md (75kef-gas64, status open)` with seq 1 `create` fields `id=75kef-gas64, priority=low, set=rk25gap, status=open, type=backlog, work_kind=feature` (no `blocks_release`, ungated `blocks_release: null`). `aw show 75kef-gas64` exited 0 showing `id: 75kef-gas64`, `status: open`, and companion log `.aw/records/meta/75kef-gas64.jsonl`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -c "from agent_workflows import run_evidence; res = run_evidence.validate_all_finding_tables(); print(res.ok, len(run_evidence.SPEC_76HIK_FINDING_CODES), res.findings)"` confirming `True 69 ()`, 58 `BOUND` and reachable, 11 `UNBOUND_BY_DEPENDENCY`, and 0 `UNBOUND_UNBUILT`, plus `run_evidence.validate_ipd_exec_finding_table().ok == True`.
  - Observed evidence: Command exited 0 with output: `True 69 ()` and `BOUND=58 UNBOUND_BY_DEPENDENCY=11 UNBOUND_UNBUILT=0 ipd_exec_ok=True`; `validate_finding_table()` also returned `True ()`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py tests/test_ipd_exec_finding_codes.py` and `aw check citations` confirming byte-for-byte alignment between specification `76hik-sih74` Sections 4.2-4.11 and `SPEC_76HIK_FINDING_CODES`, zero unowned Section 6.2 bullets, and valid citations.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py tests/test_ipd_exec_finding_codes.py` exited 0 (`11 passed in 9.17s`, `0 unlisted slow tests`). `aw check citations` exited 0 (`4 unresolved citation(s) across 9 file(s) (888 checked; advisory only)` — all 4 on unrelated pre-existing pending plan `41jud-vog96`, zero on our edits); targeted `aw check citations` on `76hik-sih74` and `75kef-gas64` exited 0 (`5 unresolved citation(s) across 2 file(s) (287 checked; advisory only)` — only the 5 pre-existing fictional worked-example IDs `draft2`/`revw03`/`ready4` in Section 7, zero on any amended or new citation).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_ipd_exec_finding_codes.py tests/test_all_finding_codes_registry.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py tests/test_run_finding_reachability.py tests/test_run_evidence_completion.py tests/test_host_capability_extension.py tests/test_run_commit_contents.py tests/test_spec_finding_codes.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`, all exiting 0 with 0 failures.
  - Observed evidence: (1) Targeted pytest exited 0: `182 passed in 15.34s` (`0 unlisted slow tests`). (2) Bare `python3 -m pytest` exited 0: `3956 passed, 1 skipped, 7 warnings in 26.80s` (within the 30.00s core tier budget; `0 unlisted slow tests`). (3) `python3 -m mypy agent_workflows` exited 0: `Success: no issues found in 268 source files`. (4) `aw check --agent` exited 0: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},...}`. (5) `aw check citations` exited 0 (`888 checked; advisory only`, zero new findings). (6) `aw attention --check` exited 0: `aw attention --check: the view is valid. 4221 items checked, 0 violations.` (7) `aw sanitize --agent` exited 0: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12922,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 77zav-vaf49 --by-human --message ...`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `Scope-Paths` covers `agent_workflows/run_evidence.py`, `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, `.aw/records/backlog/**/*.backlog.md`, `.aw/records/meta/*.jsonl`, `tests/test_ipd_exec_finding_codes.py`, and `tests/test_all_finding_codes_registry.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 77zav-vaf49 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 77zav-vaf49 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

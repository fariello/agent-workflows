---
id: 42buh-dik66
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/42buh-dik66.jsonl; use `aw show 42buh-dik66`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register op: finalize schema, validation, replay, and SQLite cache tables in artifact_meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Register the `op: finalize` metadata log operation in `agent_workflows/artifact_meta.py` to implement specification `34yef-mak44` requirements `R-01` (registration and replay validation), `R-02` (event payload schema and shared item/evidence digest helpers), `R-07` (`changed_paths` and `plan_items` SQLite cache tables, `idx_changed_paths_path` index, `scope_exceptions` projection, and `LOADER_VERSION` bump from `"log_v10"` to `"log_v11"`), `R-10` (historical replay compatibility for pre-cutover checkpoints and `45xew-rij49`-era finalize `op: set` appends), and `R-12` (writer and replay security, path-safety, leak-sanitizer, and no-prose validation). Keep existing `op: set` scope-field writes accepted by the writer until child `40tan-yut50` switches `aw ipd finalize` to emit `op: finalize` and child `34piy-cog36` enables the writer refusal.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Schema, validation, replay, and SQLite cache in artifact_meta

- [ ] E-01 Register `op: finalize` constants, schema, and shared item/digest helpers in `agent_workflows/artifact_meta.py`.
  - Depends on: none
  - Expected outcome: `"finalize"` moves from `artifact_meta.RESERVED_OPS` to `artifact_meta.COVERED_OPS` while `"turn"` remains in `RESERVED_OPS`. `artifact_meta.OP_PAYLOAD_SCHEMAS["finalize"]` registers `changed_paths` (`list`, required), `scope_result` (`str`, required), `out_of_scope_paths` (`list`, required), `widened_paths` (`list`, required), `items` (`list`, required), and `turns` (`list`, required). Canonical enum constants (`FINALIZE_CHANGE_KINDS`, `FINALIZE_VERIFIER_VERDICTS`, `FINALIZE_DECIDED_BY`, `FINALIZE_DECISIONS`), the orchestrator predicate (`is_orchestrator_fields`), and pure helpers (`normalize_observed_evidence`, `observed_evidence_digest`, `extract_plan_items_from_text`) are exported for reuse by `ipd_lifecycle.py` and `meta_cli.py`.
  - Execution state: pending

- [ ] E-02 Implement `op: finalize` structural, lifecycle, and `R-12` security/privacy validation in both writer and replay paths of `agent_workflows/artifact_meta.py`.
  - Depends on: E-01
  - Expected outcome: Both `validate_event` / `validate_new_events` and `replay()` enforce all `R-01`, `R-02`, and `R-12` rules for `op: finalize`: IPD-only (`artifact_type == "ipd"`), paired with a `transition` to `executed` in the same `append` group, at most one `op: finalize` per append, terminal-reopen enforcement, valid change kinds (`added`, `modified`, `deleted`, `renamed` with `from_path`), valid `scope_result` (`within`, `widened`, `exceeded`), valid `items[]` states (`ipd_schema.EXEC_STATES` / `VALIDATION_RESULTS`) and V-item `verification` fields (`evidence_present`, 64-hex lowercase `evidence_digest` or `null`, `verifier_verdict`, `decided_by`, `decision`), sorted integer `turns`, no evidence prose fields, repository-relative path safety (no leading `/`, no `..`, no drive letters, no control characters), and leak-sanitizer / control-character checks on paths and `reason` strings. In `replay()`, non-orchestrator `transition` to `executed` appends lacking both `op: finalize` and historical `45xew-rij49`-era `op: set` scope fields are refused, while pre-cutover checkpoints, historical `45xew-rij49`-era `op: set` scope appends, and orchestrator rollup retirements (`is_orchestrator_fields` with `path`) continue to replay cleanly.
  - Execution state: pending

- [ ] E-03 Add `changed_paths` and `plan_items` SQLite tables, bump `LOADER_VERSION` to `"log_v11"`, and project finalize and body rows in `agent_workflows/artifact_meta.py`.
  - Depends on: E-02
  - Expected outcome: `CACHE_TABLES_4_5A` includes `"changed_paths"` and `"plan_items"` (42 tables total), `LOADER_VERSION` advances from `"log_v10"` to `"log_v11"`, `generate_schema` creates both tables (matching specification `34yef-mak44` Section 5.2 columns and primary keys) plus `CREATE INDEX IF NOT EXISTS idx_changed_paths_path ON changed_paths(path);`, `_delete_id6` clears both tables safely, `_project_artifact_body` populates `plan_items` with `source = 'body'` and `finalize_seq = NULL` when no `source = 'finalize'` rows exist for that plan, and `replay()` / `_load_sources` project `changed_paths`, `plan_items` (`source = 'finalize'`, `finalize_seq = <latest finalize seq>`), `ipd.scope_result`, and `scope_exceptions` from `op: finalize` (retaining multiple `finalize_seq` sets in `changed_paths` on reopen and re-finalize while updating `plan_items` and `scope_result` to the latest finalize). Read helpers `query_changed_paths` and `query_plan_items` query `.aw/state/index.db` directly.
  - Execution state: pending

- [ ] E-04 Update `tests/test_artifact_meta_registry.py` and `tests/test_artifact_meta_cache.py` for `op: finalize`, 42 cache tables, and `LOADER_VERSION = "log_v11"`.
  - Depends on: E-03
  - Expected outcome: `tests/test_artifact_meta_registry.py::test_op_schema_finalize_reserved` is replaced or updated to verify `finalize` is in `COVERED_OPS` and `OP_PAYLOAD_SCHEMAS` while `turn` remains in `RESERVED_OPS`. `tests/test_artifact_meta_cache.py` reflects the 42-table cache schema (`changed_paths`, `plan_items`, `idx_changed_paths_path`) and `"log_v11"`.
  - Execution state: pending

- [ ] E-05 Add `tests/test_artifact_meta_finalize.py` covering `op: finalize` schema, placement refusals, `R-12` security/privacy validation, cache projections, reopen/re-finalize retention, `log_v10` rebuild, and `R-10` historical replay compatibility.
  - Depends on: E-03
  - Expected outcome: New behavioral test module `tests/test_artifact_meta_finalize.py` passes all assertions for `op: finalize` valid/invalid payloads, non-IPD and standalone refusals, non-orchestrator bare `transition -> executed` replay refusal, orchestrator rollup replay acceptance (both `plan_role: orchestrator` and absent `plan_role` with `order: 0`), `R-12` path traversal / absolute path / drive-letter / control-char / leak-sanitizer / evidence-prose refusals on both writer and replay, `changed_paths` (`in_scope`, `scope_reason`, index) and `plan_items` (`source='body'` vs `source='finalize'`), reopen + re-finalize retention, `log_v10` to `log_v11` automatic cache rebuild, `query_changed_paths` / `query_plan_items`, and historical `checkpoint` and `45xew-rij49`-era `op: set` log replay compatibility.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::RESERVED_OPS` currently holds `("finalize", "turn")`; specification `34yef-mak44` `R-01` moves only `"finalize"` to `COVERED_OPS` and keeps `"turn"` in `RESERVED_OPS` for sibling specification `11dih-koc76`.
- `agent_workflows/artifact_meta.py::LOADER_VERSION` is currently `"log_v10"` and `CACHE_TABLES_4_5A` currently lists 40 tables.
- `agent_workflows/artifact_meta.py::_project_artifact_body` and `_load_sources` already establish the log-beats-body precedence pattern for `open_questions` (`format='v2'` deletes `format='legacy'` for matching keys, and body indexing skips keys already owned by `v2`); `plan_items` follows the same precedence pattern (`source='finalize'` beats `source='body'`).
- `agent_workflows/ipd_lint.py::parse` extracts `doc.exec_leaves` and `doc.valid_leaves` with `lf.ident`, `lf.kind`, `lf.target`, and `lf.fields` (`Execution state`, `Result`, `Observed evidence`); `agent_workflows/ipd_schema.py::EXEC_STATES` and `VALIDATION_RESULTS` define the closed item state vocabularies.
- `agent_workflows/run_index.py::query_artifact_runs` already queries `SELECT * FROM changed_paths WHERE id6 = ?` and `SELECT * FROM plan_items WHERE id6 = ?` when those tables exist, preserving `plan_items.source` as `record_source` while tagging rows `source: tracked`.
- `agent_workflows/artifact_meta.py::_validate_path_value`, `_check_string_safety`, and `_check_leak_sanitizer` provide the shared path-safety, control-character, and leak-sanitizer validators.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Existing committed metadata logs in `.aw/records/meta/` (audited on 2026-12-29) contain 369 post-cutover `45xew-rij49`-era finalize appends (`transition -> executed` paired with `op: set` of `scope_result`/`out_of_scope_paths`/`widened_paths`), 47 orchestrator rollup-retirement appends (`transition -> executed` carrying `path` with `plan_role == "orchestrator"` or absent `plan_role` and `order == 0`), and 0 non-orchestrator bare `transition -> executed` appends. `replay()` can therefore refuse non-orchestrator bare `transition -> executed` appends immediately with zero regressions on committed history.
- Writer refusal of NEW `op: set` / `op: unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` (`R-10`) must wait until child `40tan-yut50` switches `ipd_lifecycle.py` to emit `op: finalize` and child `34piy-cog36` updates the writer refusal and existing scope-field tests together so the suite stays green after every child plan.

## Proposed changes (ordered, validatable)

### Entities and cache projection model

```mermaid
erDiagram
    ARTIFACTS ||--o{ CHANGED_PATHS : "records files changed in"
    ARTIFACTS ||--o{ PLAN_ITEMS : "records E/V checklist items"
    ARTIFACTS ||--o{ SCOPE_EXCEPTIONS : "records out-of-scope and widened paths"
    CHANGED_PATHS {
        text id6 PK
        int finalize_seq PK
        text path PK
        text change
        text from_path
        int in_scope
        text scope_reason
    }
    PLAN_ITEMS {
        text id6 PK
        text item_id PK
        text item_kind
        int ordinal
        text validates
        text execution_state
        text result
        int evidence_present
        text evidence_digest
        text verifier_verdict
        text decided_by
        text decision
        text source
        int finalize_seq
    }
```

### Ordered changes

1. **Op registration and shared helpers (`agent_workflows/artifact_meta.py`):**
   - Update `RESERVED_OPS = ("turn",)` and add `"finalize"` to `COVERED_OPS`.
   - Add `"finalize"` entry to `OP_PAYLOAD_SCHEMAS` with required keys `changed_paths` (`list`), `scope_result` (`str`), `out_of_scope_paths` (`list`), `widened_paths` (`list`), `items` (`list`), and `turns` (`list`).
   - Export `FINALIZE_CHANGE_KINDS = frozenset(("added", "modified", "deleted", "renamed"))`, `FINALIZE_VERIFIER_VERDICTS = frozenset(("agrees", "disagrees", "not-checked", "unrecognized"))`, `FINALIZE_DECIDED_BY = frozenset(("driver", "verifier", "human"))`, `FINALIZE_DECISIONS = frozenset(("verified", "refused", "accepted-with-override"))`, and `is_orchestrator_fields(fields: Mapping[str, Any]) -> bool` (true when `plan_role == "orchestrator"`, or `plan_role` is absent/empty and `order` is `0` / `"0"` / `"00"`).
   - Export `normalize_observed_evidence(text: str) -> str` (normalize `\r\n` and `\r` to `\n`, strip trailing horizontal whitespace from every line), `observed_evidence_digest(text: str) -> Optional[str]` (return `None` when `text.strip() == ""` per `ipd_lint` pre-transition predicate, else 64-char lowercase hex SHA-256 of normalized text encoded as UTF-8), and `extract_plan_items_from_text(plan_text: str, *, state: Any = None, path: Optional[Path] = None) -> List[Dict[str, Any]]` (parse via `ipd_lint.parse`, return body-ordered dicts for `E-*` and `V-*` items carrying `item_id`, `item_kind`, `ordinal`, `validates`, `execution_state`/`result`, `evidence_present`, `evidence_digest`).
2. **Validation and replay (`agent_workflows/artifact_meta.py`):**
   - Add `_validate_finalize_event(ev, *, artifact_type, repo_root, ruleset, migration_import, skip_leak_check)` called from both `validate_event` / `validate_new_events` and `replay()`:
     - Refuse non-`ipd` `artifact_type`.
     - Validate every `changed_paths` entry (`{path, change}` plus required `from_path` iff `change == "renamed"`), rejecting unknown keys, invalid `change`, unsorted paths if needed or non-string paths, absolute paths, `..` segments, Windows drive letters, control characters, and leak-sanitizer findings.
     - Validate `scope_result` in `("within", "widened", "exceeded")` and every `out_of_scope_paths` / `widened_paths` entry (`{path, reason}`) with `_validate_path_value`, `_check_string_safety`, and `_check_leak_sanitizer`.
     - Validate `items` entries: `item_kind == "execution"` requires `execution_state` in `ipd_schema.EXEC_STATES` and rejects `verification`/`result`/`observed_evidence`; `item_kind == "validation"` requires `validates` (list of strings), `result` in `ipd_schema.VALIDATION_RESULTS`, and `verification` dict with exact keys `{evidence_present, evidence_digest, verifier_verdict, decided_by, decision}` (`evidence_present` bool; when `False`, `evidence_digest` must be `None`; when `True`, `evidence_digest` must match `^[0-9a-f]{64}$`; enums checked against constants; reject any extra keys such as `observed_evidence` or `evidence_text`).
     - Validate `turns`: list of strictly sorted non-negative integers (`isinstance(x, int) and not isinstance(x, bool)`).
   - In `replay()` per append group:
     - Refuse `op: finalize` unless the same append contains `transition` to `executed`, and refuse more than one `op: finalize` in one append.
     - For `artifact_type == "ipd"` on any `transition` to `executed`: accept when (a) paired with `op: finalize`, (b) paired with historical `45xew-rij49`-era `op: set` of `scope_result`/`out_of_scope_paths`/`widened_paths` (without `op: finalize`), or (c) `is_orchestrator_fields(current_fields)` is true and `trans.get("path")` is present. Refuse otherwise.
     - On `op: finalize`, update `current_fields["scope_result"]`, `current_fields["out_of_scope_paths"]`, and `current_fields["widened_paths"]`; append rows to `changed_paths_rows` keyed by `(id6, seq, path)` with `in_scope = 0 if path in oos_map else 1` and `scope_reason = oos_map.get(path) or widened_map.get(path)`; replace `plan_items_rows` with this `op: finalize`'s items (`source = "finalize"`, `finalize_seq = seq`); and project `scope_exceptions` with `source = "finalize"`.
     - Note: in `replay()`, resolve `repo_root` safely from `records_root` when not explicitly passed so `R-12` path-safety, control-character, and leak-sanitizer checks execute during replay as well as during writer `validate_new_events`.
3. **Cache schema, `LOADER_VERSION`, and query helpers (`agent_workflows/artifact_meta.py`):**
   - Add `"changed_paths"` and `"plan_items"` to `CACHE_TABLES_4_5A` (sorted alphabetically) and bump `LOADER_VERSION = "log_v11"` with a version comment referencing `34yef-mak44`.
   - Add DDL for `changed_paths`, `plan_items`, and `CREATE INDEX IF NOT EXISTS idx_changed_paths_path ON changed_paths(path);` in `generate_schema`.
   - Update `_delete_id6` to delete `changed_paths` and `plan_items` rows for `id6` (preserving `source = 'body'` rows when reloading a log that has no `op: finalize`, matching the `open_questions` `v2`/`legacy` pattern).
   - Update `_project_artifact_body` to project `plan_items` with `source = 'body'` and `finalize_seq = NULL` for `plans/` Markdown files whenever no `source = 'finalize'` row exists for `file_id6`, and delete stale `source = 'body'` rows when a plan file is removed.
   - Add `query_changed_paths(path: str, *, project_context: Any = None, id6: Optional[str] = None) -> List[Dict[str, Any]]` and `query_plan_items(*, decision: Optional[str] = None, verifier_verdict: Optional[str] = None, item_kind: Optional[str] = None, id6: Optional[str] = None, source: Optional[str] = None, project_context: Any = None) -> List[Dict[str, Any]]`.
4. **Tests (`tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_finalize.py`):**
   - Update registry and cache table tests and add dedicated finalize schema/validation/replay/cache/security/compat test suite.

## Deferred / out of scope (with reason)

- Emitting `op: finalize` from `aw ipd finalize` and runner drivers: owned by child `40tan-yut50` and child `78han-nah62`.
  - Carrier: 40tan-yut50
- Enforcing `R-10` writer refusal of new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths` and hardening `executed_transition_gate.py`: owned by child `34piy-cog36` so existing `ipd_lifecycle` tests stay green until `ipd_lifecycle.py` emits `op: finalize`.
  - Carrier: 34piy-cog36
- Post-finalize `evidence-changed-after-finalize` check in `aw check meta`: owned by child `40nex-vig96`.
  - Carrier: 40nex-vig96
- Clone-safe CLI query flags and documentation updates: owned by child `87fux-now67`.
  - Carrier: 87fux-now67
- Tracked `op: turn` events, `AW-ITEM` attribution, exact decimal currencies, and `turns`/`turn_items` tables: split into approved standalone specification `11dih-koc76` (`.aw/records/specs/approved/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md`) on 2026-12-28 (`OQ-31`, non-goal `N2`).
  - Carrier-Declined: explicitly non-goal N2 of approved specification 34yef-mak44 per maintainer OQ-31 split on 2026-12-28; owned independently by approved specification 11dih-koc76.

## Scope check

- Over-scope: none. This plan modifies only `agent_workflows/artifact_meta.py` and its three test modules.
- Under-scope: none. Every `artifact_meta.py` requirement from specification `34yef-mak44` (`R-01` registration and replay, `R-02` payload schema and shared item/digest helpers, `R-07` cache tables and `LOADER_VERSION`, `R-10` historical replay compatibility, and `R-12` writer and replay security validation) is covered here; `R-10` writer refusal is explicitly carried by child `34piy-cog36`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_finalize.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/artifact_meta.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `34yef-mak44` is `approved` and governs this plan; no spec amendment is needed.
- User-facing and CLI documentation sync (`R-11` / `AC-10`) is owned by child `87fux-now67` after all code changes land.

## Open questions

No open questions. Specification `34yef-mak44` resolved `OQ-18`, `OQ-29`, and `OQ-31` and specifies the exact table schemas, columns, enum values, and digest normalization rules implemented here.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_finalize.py` output confirming `"finalize"` is in `COVERED_OPS` and `OP_PAYLOAD_SCHEMAS`, `"turn"` remains in `RESERVED_OPS`, and `normalize_observed_evidence` / `observed_evidence_digest` / `extract_plan_items_from_text` produce deterministic LF-normalized SHA-256 digests and body-ordered item records.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py` output proving writer and replay refuse non-`ipd` `op: finalize`, standalone `op: finalize`, duplicate `op: finalize`, non-orchestrator bare `transition -> executed`, absolute paths, `..` traversal, drive letters, control characters, leak-sanitizer hits, and evidence prose keys, while replaying historical `checkpoint`, `45xew-rij49`-era `op: set`, and orchestrator rollup logs cleanly.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_finalize.py` output confirming 42 cache tables, `LOADER_VERSION == "log_v11"`, `idx_changed_paths_path` index existence, `changed_paths` / `plan_items` / `scope_exceptions` projection, reopen + re-finalize retention, `log_v10` rebuild, and `query_changed_paths` / `query_plan_items` results.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_cache.py` output showing 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest` (bare core suite), `python3 -m mypy agent_workflows/artifact_meta.py`, `aw check --agent`, and `aw check meta --agent` outputs all passing with zero errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, and `tests/test_artifact_meta_finalize.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`). Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 42buh-dik66 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: after every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence, complete the lifecycle transition via `aw ipd finalize 42buh-dik66 --actor <agent/model> --message "<summary>" --apply` (or report completion in a managed runner lane so the coordinator finalizes).

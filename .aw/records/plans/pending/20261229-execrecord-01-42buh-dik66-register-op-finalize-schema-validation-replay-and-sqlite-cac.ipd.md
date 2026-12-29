---
id: 42buh-dik66
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/42buh-dik66.jsonl; use `aw show 42buh-dik66`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register op: finalize schema, validation, replay, and SQLite cache tables in artifact_meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Register the `op: finalize` metadata log operation in `agent_workflows/artifact_meta.py` to implement specification `34yef-mak44` requirements `34yef-mak44 R-01` (registration and `op: finalize` placement validation), `34yef-mak44 R-02` (event payload schema and shared item and evidence-digest helpers), `34yef-mak44 R-07` (`changed_paths` and `plan_items` SQLite cache tables, `idx_changed_paths_path` index, `scope_exceptions` projection, and `LOADER_VERSION` bump from `"log_v10"` to `"log_v11"`), `34yef-mak44 R-10` (historical replay compatibility for pre-cutover checkpoints and `45xew-rij49`-era finalize `op: set` appends), and `34yef-mak44 R-12` (writer and replay security, path-safety, leak-sanitizer, and no-prose validation). Keep existing `op: set` scope-field writes and existing bare non-orchestrator `transition -> executed` test fixtures accepted until child `40tan-yut50` switches `aw ipd finalize` to emit `op: finalize` and child `34piy-cog36` enables the strict writer and replay refusals alongside the affected test fixture migrations.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Schema, validation, replay, and SQLite cache in artifact_meta

- [x] E-01 Register `op: finalize` constants, schema, and shared item/digest helpers in `agent_workflows/artifact_meta.py` (`34yef-mak44 R-01`, `34yef-mak44 R-02`).
  - Depends on: none
  - Expected outcome: `"finalize"` moves from `artifact_meta.RESERVED_OPS` to `artifact_meta.COVERED_OPS` while `"turn"` remains in `RESERVED_OPS`. `artifact_meta.OP_PAYLOAD_SCHEMAS["finalize"]` registers `changed_paths` (`list`, required), `scope_result` (`str`, required), `out_of_scope_paths` (`list`, required), `widened_paths` (`list`, required), `items` (`list`, required), and `turns` (`list`, required). Canonical enum constants (`FINALIZE_CHANGE_KINDS`, `FINALIZE_VERIFIER_VERDICTS`, `FINALIZE_DECIDED_BY`, `FINALIZE_DECISIONS`), the orchestrator predicate (`is_orchestrator_fields`), and pure helpers (`normalize_observed_evidence`, `observed_evidence_digest`, `extract_plan_items_from_text`) are exported for reuse by `agent_workflows/ipd_lifecycle.py` and `agent_workflows/meta_cli.py`. `extract_plan_items_from_text` uses `agent_workflows/ipd_lint.py::parse` for fence-aware `E-*`/`V-*` leaf identification and `evidence_present` parity, parses all `E-[0-9]{2,}` targets from each `V-*` row's validates clause into a `List[str]`, and slices the raw multiline `Observed evidence` block from `plan_text` before passing it to `normalize_observed_evidence` and `observed_evidence_digest` so line boundaries and fenced blocks are preserved in the SHA-256 digest.
  - Execution state: performed

- [x] E-02 Implement `op: finalize` structural, lifecycle, and `34yef-mak44 R-12` security/privacy validation in both writer and replay paths of `agent_workflows/artifact_meta.py` (`34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 R-10`, `34yef-mak44 R-12`).
  - Depends on: E-01
  - Expected outcome: `validate_event`, `validate_new_events`, and `replay()` enforce all `34yef-mak44 R-01`, `34yef-mak44 R-02`, and `34yef-mak44 R-12` rules for `op: finalize`: required keys and types checked explicitly; IPD-only (`artifact_type == "ipd"`); paired with a `transition` to `executed` from a non-terminal `from` status in the same `append` group (refusing `op: finalize` on an already-terminal plan that was not first reopened via `allow-terminal-reopen`, including `executed -> executed` self-transitions); at most one `op: finalize` per append; strictly sorted unique `changed_paths` with valid change kinds (`added`, `modified`, `deleted`, `renamed` with `from_path` required iff `change == "renamed"` and forbidden otherwise); valid `scope_result` (`within`, `widened`, `exceeded`) and `{path, reason}` entries in `out_of_scope_paths` and `widened_paths`; strict closed-key `items[]` with unique `item_id` values (`{item_id, item_kind, execution_state}` for execution items using `ipd_schema.EXEC_STATES`; `{item_id, item_kind, validates, result, verification}` for validation items using `ipd_schema.VALIDATION_RESULTS`, `verification` exact keys `{evidence_present, evidence_digest, verifier_verdict, decided_by, decision}`, bool `evidence_present`, 64-hex lowercase `evidence_digest` when `True` or `None` when `False`, and zero prose keys); strictly sorted unique integer `turns` (`seq >= 1`, excluding `bool`); repository-relative path safety (no leading `/` or `\`, no `..`, no Windows drive letters, no control characters, plus root containment when `repo_root` is available); and string-safety, no-absolute-path, and leak-sanitizer checks on paths and `reason` strings (full writer ruleset with `include_warn=True` in `validate_new_events`; portable structural `fail`-rule leak-sanitizer in `replay()` that works when `records_root=None` and across clones without machine-local username/hostname false positives). `replay()` preserves `34yef-mak44 R-10` compatibility for pre-cutover checkpoints, historical `45xew-rij49`-era `op: set` scope appends, orchestrator rollup retirements, and existing pre-cutover test fixtures until child `34piy-cog36` enables strict writer and replay refusals together with test fixture migrations.
  - Execution state: performed

- [x] E-03 Add `changed_paths` and `plan_items` SQLite tables, bump `LOADER_VERSION` to `"log_v11"`, and project finalize and body rows in `agent_workflows/artifact_meta.py` (`34yef-mak44 R-07`, `34yef-mak44 R-10`).
  - Depends on: E-02
  - Expected outcome: `CACHE_TABLES_4_5A` includes `"changed_paths"` and `"plan_items"` in alphabetical order (42 tables total), `LOADER_VERSION` advances from `"log_v10"` to `"log_v11"`, `generate_schema` creates both tables matching specification `34yef-mak44` Section 5.2 columns and primary keys plus `CREATE INDEX IF NOT EXISTS idx_changed_paths_path ON changed_paths(path);`, `_delete_artifact_projection` deletes `changed_paths WHERE id6 = ?` and `plan_items WHERE id6 = ? AND source = 'finalize'` (preserving `source = 'body'` rows when reloading a log without `op: finalize`), `_project_artifact_body` populates `plan_items` with `source = 'body'` and `finalize_seq = NULL` for `plans/` Markdown files only when no `source = 'finalize'` rows exist for `file_id6`, `_load_sources` cleans up stale `plan_items` rows on `role == "removed"` only when no other `file_role = 'artifact'` row remains for `id6` (preserving `git mv` destination rows), and `replay()` / `_load_sources` project `changed_paths`, `plan_items` (`source = 'finalize'`, `finalize_seq = <latest finalize seq>`), `ipd.scope_result`, `field_changes`, and `scope_exceptions` from `op: finalize` (retaining multiple `finalize_seq` sets in `changed_paths` on reopen and re-finalize while updating `plan_items`, `ipd.scope_result`, and `scope_exceptions` to the latest finalize). Read helpers `query_changed_paths` and `query_plan_items` query `.aw/state/index.db` directly with optional filters and decoded `validates` / boolean fields.
  - Execution state: performed

- [x] E-04 Update existing registry and cache-table-count test modules (`tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_run_index_performance.py`) for `op: finalize`, 42 cache tables, and `LOADER_VERSION = "log_v11"` (`34yef-mak44 R-01`, `34yef-mak44 R-07`).
  - Depends on: E-03
  - Expected outcome: `tests/test_artifact_meta_registry.py::test_op_schema_finalize_reserved` is replaced or updated to verify `finalize` is in `COVERED_OPS` and `OP_PAYLOAD_SCHEMAS` while `turn` remains in `RESERVED_OPS`. All five test modules asserting `len(meta.CACHE_TABLES_4_5A) == 40` (`tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_run_index_performance.py`) are updated for the 42-table cache schema (`changed_paths`, `plan_items`, `idx_changed_paths_path`) and `"log_v11"`.
  - Execution state: performed

- [x] E-05 Add `tests/test_artifact_meta_finalize.py` covering `op: finalize` schema, placement refusals, `34yef-mak44 R-12` security/privacy validation, cache projections, reopen/re-finalize retention, `log_v10` rebuild, and `34yef-mak44 R-10` historical replay compatibility (`34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 R-07`, `34yef-mak44 R-10`, `34yef-mak44 R-12`).
  - Depends on: E-03
  - Expected outcome: New behavioral test module `tests/test_artifact_meta_finalize.py` passes all assertions for `op: finalize` valid/invalid payloads (including missing required keys, duplicate/unsorted `changed_paths`, `from_path` present on non-rename or absent on rename, duplicate `item_id`, multi-target `validates`, multiline `Observed evidence` LF/CRLF and trailing-whitespace digest normalization, and `turns` ordering/uniqueness), `is_orchestrator_fields` (both `plan_role: orchestrator` and absent `plan_role` with `order: 0`/`"0"`/`"00"`), non-IPD / standalone / duplicate / terminal-without-reopen `op: finalize` refusals on writer and replay, `34yef-mak44 R-12` path traversal / absolute path / drive-letter / control-character / leak-sanitizer / evidence-prose refusals on both writer (`validate_new_events`) and replay (`replay()` with and without `records_root`), `changed_paths` (`in_scope`, `scope_reason`, `idx_changed_paths_path`) and `plan_items` (`source='body'` vs `source='finalize'`, `git mv` preservation), reopen + re-finalize retention, `log_v10` to `log_v11` automatic cache rebuild, `query_changed_paths` / `query_plan_items`, and historical `checkpoint` and `45xew-rij49`-era `op: set` log replay compatibility.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::RESERVED_OPS` currently holds `("finalize", "turn")`; specification `34yef-mak44` `R-01` moves only `"finalize"` to `COVERED_OPS` and keeps `"turn"` in `RESERVED_OPS` for sibling specification `11dih-koc76`.
- `agent_workflows/artifact_meta.py::LOADER_VERSION` is currently `"log_v10"` and `CACHE_TABLES_4_5A` currently lists 40 tables; five test modules (`tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_run_index_performance.py`) assert `len(meta.CACHE_TABLES_4_5A) == 40`.
- `agent_workflows/artifact_meta.py::_delete_artifact_projection`, `_project_artifact_body`, and `_load_sources` establish the log-beats-body precedence pattern for `open_questions` (`format='v2'` deletes `format='legacy'` for matching keys, and body indexing skips keys already owned by `v2`); `plan_items` follows the same precedence pattern (`source='finalize'` beats `source='body'`), with `role == "removed"` guarded against clobbering `git mv` destination rows because `plan_items` has no `source_path` column.
- `agent_workflows/ipd_lint.py::parse` extracts `doc.exec_leaves` and `doc.valid_leaves` with `lf.ident`, `lf.kind`, `lf.line`, `lf.text`, `lf.target`, and `lf.fields`; note that `ipd_lint.parse` collapses `_CONTINUATION_SUBFIELDS` (`Observed evidence`) into a single space-joined string without code fences, and `agent_workflows/ipd_schema.py::V_ROW_RE` matches only the first `E-NN` target. `extract_plan_items_from_text` therefore uses `ipd_lint.parse` for fence-aware leaf structure and `evidence_present`, extracts all `E-[0-9]{2,}` targets from the validates clause, and slices raw `Observed evidence` lines directly from `plan_text` before LF normalization. `agent_workflows/ipd_schema.py::EXEC_STATES` and `VALIDATION_RESULTS` define the closed item state vocabularies.
- `agent_workflows/run_index.py::query_artifact_runs` already queries `SELECT * FROM changed_paths WHERE id6 = ?` and `SELECT * FROM plan_items WHERE id6 = ?` when those tables exist, preserving `plan_items.source` as `record_source` while tagging rows `source: tracked`.
- `agent_workflows/artifact_meta.py::_validate_path_value`, `_check_path_safety`, `_check_string_safety`, `_check_no_absolute_paths_in_text`, and `_check_leak_sanitizer` provide the shared path-safety, control-character, absolute-path, and leak-sanitizer validators; `agent_workflows/leak_sanitizer.py::build_ruleset` supports `include_warn=False` for portable structural `fail`-rule checks in `replay()`.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Existing committed metadata logs in `.aw/records/meta/` (audited on 2026-12-29) contain 369 post-cutover `45xew-rij49`-era finalize appends (`transition -> executed` paired with `op: set` of `scope_result`/`out_of_scope_paths`/`widened_paths`), 47 orchestrator rollup-retirement appends (`transition -> executed` carrying `path` with `plan_role == "orchestrator"` or absent `plan_role` and `order == 0`), and 0 non-orchestrator bare `transition -> executed` appends. However, 33 existing test modules in `tests/` (24 in the `core` tier, including `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_replay.py`, and `tests/test_artifact_meta_read.py`) synthesize bare non-orchestrator `transition -> executed` logs without `op: finalize` or `op: set` scope fields. Both writer refusal of NEW `op: set` / `op: unset` of scope fields (`34yef-mak44 R-10`) and writer + replay refusal of non-orchestrator bare `transition -> executed` (`34yef-mak44 R-01`) therefore wait until child `40tan-yut50` switches `ipd_lifecycle.py` to emit `op: finalize` and child `34piy-cog36` enables the strict refusals and migrates the affected test fixtures so the suite stays green after every child plan.
- Five existing test modules hardcode `assert len(meta.CACHE_TABLES_4_5A) == 40`: `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_run_index_performance.py`. All five must be updated to 42 in E-04 so `python3 -m pytest` passes cleanly.
- `agent_workflows/ipd_lint.py::parse` joins continuation lines of `Observed evidence` with `" "` and strips fenced code delimiters, so `extract_plan_items_from_text` must slice raw `Observed evidence` lines from `plan_text` for `normalize_observed_evidence` / `observed_evidence_digest` while keeping `ipd_lint.parse`'s non-empty check as the authoritative `evidence_present` predicate.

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

### Validation and `plan_items` projection flow

```mermaid
flowchart TD
    Ev["op: finalize event"] --> Val["validate_event + _validate_finalize_event"]
    Val -->|"writer (validate_new_events)"| WLeak["Full _writer_ruleset (include_warn=True) + repo_root containment"]
    Val -->|"replay()"| RLeak["Syntactic path safety + portable fail-only leak ruleset (works with records_root=None)"]
    WLeak --> Pair{"Same append has transition to executed from non-terminal status, and <= 1 finalize?"}
    RLeak --> Pair
    Pair -->|"no"| Refuse["Raise ValueError"]
    Pair -->|"yes"| Proj["Project changed_paths (append by finalize_seq), plan_items (source='finalize'), ipd.scope_result, scope_exceptions"]
    Body["Plan Markdown in _project_artifact_body"] --> HasFin{"plan_items already has source='finalize' for id6?"}
    HasFin -->|"yes"| Keep["Keep source='finalize' rows untouched"]
    HasFin -->|"no"| WriteBody["Replace source='body' rows (finalize_seq=NULL)"]
```

### Ordered changes

1. **Op registration and shared helpers (`agent_workflows/artifact_meta.py`):**
   - Update `RESERVED_OPS = ("turn",)` and add `"finalize"` to `COVERED_OPS`.
   - Add `"finalize"` entry to `OP_PAYLOAD_SCHEMAS` with required keys `changed_paths` (`list`), `scope_result` (`str`), `out_of_scope_paths` (`list`), `widened_paths` (`list`), `items` (`list`), and `turns` (`list`).
   - Export `FINALIZE_CHANGE_KINDS = frozenset(("added", "modified", "deleted", "renamed"))`, `FINALIZE_VERIFIER_VERDICTS = frozenset(("agrees", "disagrees", "not-checked", "unrecognized"))`, `FINALIZE_DECIDED_BY = frozenset(("driver", "verifier", "human"))`, `FINALIZE_DECISIONS = frozenset(("verified", "refused", "accepted-with-override"))`, and `is_orchestrator_fields(fields: Mapping[str, Any]) -> bool` (true when `plan_role == "orchestrator"`, or `plan_role` is absent/empty and `order` is `0` / `"0"` / `"00"`).
   - Export `normalize_observed_evidence(text: str) -> str` (normalize `\r\n` and `\r` to `\n`, strip trailing horizontal whitespace `[ \t]+` from every line).
   - Export `observed_evidence_digest(text: str) -> Optional[str]` (return `None` when `text.strip() == ""`, else 64-char lowercase hex SHA-256 of `normalize_observed_evidence(text).encode("utf-8")`).
   - Export `extract_plan_items_from_text(plan_text: str, *, state: Any = None, path: Optional[Path] = None) -> List[Dict[str, Any]]`:
     - Parse via `ipd_lint.parse(plan_text, state=state, path=path)`, filter leaves to `lf.kind in ("E", "V")` with non-empty `lf.ident`, and sort `(exec_leaves + valid_leaves)` by `lf.line` to preserve body order.
     - Assign 1-based `ordinal` across the sorted list.
     - For `E` leaves (`item_kind = "execution"`): return `{"item_id": lf.ident, "item_kind": "execution", "ordinal": ordinal, "validates": None, "execution_state": lf.fields.get("Execution state", "").strip() or None, "result": None, "evidence_present": None, "evidence_digest": None}`.
     - For `V` leaves (`item_kind = "validation"`): extract all `E-[0-9]{2,}` IDs from the `validates ...` clause of `lf.text` (falling back to `[lf.target]` if present) as `validates: List[str]`; compute `evidence_present = bool(lf.fields.get("Observed evidence", "").strip())` (matching `ipd_lint --phase pre-transition`); when `evidence_present` is `True`, slice the raw multiline `Observed evidence` block directly from `plan_text` starting at the `- Observed evidence:` subfield line under `lf.line` up to the next sibling subfield, leaf, or heading (respecting CommonMark fences) and compute `evidence_digest = observed_evidence_digest(raw_evidence_block)` (or `None` when `evidence_present` is `False`); return `{"item_id": lf.ident, "item_kind": "validation", "ordinal": ordinal, "validates": validates_list, "execution_state": None, "result": lf.fields.get("Result", "").strip() or None, "evidence_present": evidence_present, "evidence_digest": evidence_digest}`.
2. **Validation and replay (`agent_workflows/artifact_meta.py`):**
   - Add `_validate_finalize_event(ev, *, artifact_type, repo_root=None, ruleset=None, include_warn=True, migration_import=False, skip_leak_check=False)` called from `validate_event` (structural and syntactic path/string checks, since `validate_event` does not auto-enforce required keys/types from `OP_PAYLOAD_SCHEMAS`), `validate_new_events` (full writer `R-12` checks with `_writer_ruleset(repo_root)` and `include_warn=True`), and `replay()` (structural, syntactic path-safety, string-safety, no-absolute-paths, and portable `fail`-rule leak-sanitizer checks):
     - Refuse non-`ipd` `artifact_type` (when `artifact_type is not None`).
     - Require all 6 keys from `OP_PAYLOAD_SCHEMAS["finalize"]` with exact types (`list` or `str`).
     - Validate `changed_paths`: list of dicts, strictly sorted by `path` with no duplicate `path`; each dict has `path` (non-empty repo-relative path), `change` in `FINALIZE_CHANGE_KINDS`, `from_path` required iff `change == "renamed"` (and forbidden when `change != "renamed"`, validated as a repo-relative path with `from_path != path`), and no unknown keys.
     - Validate `scope_result` in `("within", "widened", "exceeded")` and `out_of_scope_paths` / `widened_paths`: lists of dicts with exact keys `{"path", "reason"}`, checking `path` for repo-relative path safety and leak-sanitizer, and checking `reason` (`str`) with `_check_string_safety(..., prose=True)`, `_check_no_absolute_paths_in_text`, and `_check_leak_sanitizer`.
     - Validate `items`: list of dicts with unique non-empty `item_id` values (`_check_string_safety(..., prose=False)`):
       - `item_kind == "execution"`: exact closed keys `{"item_id", "item_kind", "execution_state"}`, `execution_state` in `ipd_schema.EXEC_STATES`.
       - `item_kind == "validation"`: exact closed keys `{"item_id", "item_kind", "validates", "result", "verification"}`, `validates` a list of non-empty strings, `result` in `ipd_schema.VALIDATION_RESULTS`, and `verification` a dict with exact closed keys `{"evidence_present", "evidence_digest", "verifier_verdict", "decided_by", "decision"}` (`isinstance(evidence_present, bool)`; `evidence_digest is None` when `evidence_present is False`, else matches `^[0-9a-f]{64}$`; enums in `FINALIZE_VERIFIER_VERDICTS`, `FINALIZE_DECIDED_BY`, `FINALIZE_DECISIONS`). Reject any extra keys (including `ordinal`, `observed_evidence`, or `evidence_text`).
     - Validate `turns`: list of strictly increasing positive integers (`isinstance(x, int) and not isinstance(x, bool) and x >= 1`, no duplicates).
     - For `R-12` path-safety and leak-sanitizer inside `replay()`: always enforce syntactic path checks (non-empty, not `.`, no leading `/` or `\`, no Windows drive letters, no `..` parts, no control chars) plus root containment when `records_root` is provided (`_resolve_repo_root(records_root)`), and scan paths and `reason` strings with a cached portable `fail`-only ruleset (`_leak.build_ruleset(resolved_repo_root, include_warn=False)` when `records_root` is available, or `_leak.Ruleset(fail=dict(_leak._FAIL_PATTERNS), allow_line_substrings=_leak._ALLOWED_LINE_SUBSTRINGS)` when `records_root is None`) so replay validates `34yef-mak44 R-12` even when `records_root=None` without rejecting valid committed logs on another developer's machine due to local username or hostname warn tokens.
   - In `replay()` per append group:
     - Refuse `op: finalize` on any non-`ipd` artifact, when the same append does not contain `transition` to `executed`, when the same append contains more than one `op: finalize`, or when the paired `transition`'s `from` status is already in `_plans.TERMINAL` (preventing `executed -> executed` self-transitions without first reopening to a non-terminal status via `allow-terminal-reopen`).
     - On `op: finalize`, update `current_fields["scope_result"]`, `current_fields["out_of_scope_paths"]`, and `current_fields["widened_paths"]` and append matching `field_changes` entries; build per-finalize `oos_map` and `widened_map` from this event's own `out_of_scope_paths` and `widened_paths`; append rows to `changed_paths_rows` keyed by `(id6, seq, path)` with `in_scope = 0 if path in oos_map else 1` and `scope_reason = oos_map.get(path) or widened_map.get(path)`; replace `plan_items_rows` with this `op: finalize`'s items (`ordinal` 1-based from list index, `validates` serialized as JSON for validation items and `None` for execution items, `source = "finalize"`, `finalize_seq = seq`); and let the end-of-replay `scope_exceptions` projection emit `source = "finalize"` rows from the latest `current_fields`.
     - Preserve `34yef-mak44 R-10` replay compatibility for pre-cutover checkpoints, historical `45xew-rij49`-era `op: set` scope appends, orchestrator rollup retirements, and pre-cutover test fixtures until child `34piy-cog36` enables the strict non-orchestrator refusal across writer and replay together with test fixture migrations.
3. **Cache schema, `LOADER_VERSION`, and query helpers (`agent_workflows/artifact_meta.py`):**
   - Add `"changed_paths"` and `"plan_items"` to `CACHE_TABLES_4_5A` (sorted alphabetically, 42 tables total) and bump `LOADER_VERSION = "log_v11"` with a version comment referencing `34yef-mak44`.
   - Add DDL for `changed_paths`, `plan_items`, and `CREATE INDEX IF NOT EXISTS idx_changed_paths_path ON changed_paths(path);` in `generate_schema`.
   - Update `_delete_artifact_projection` to delete `changed_paths WHERE id6 = ?` and `plan_items WHERE id6 = ? AND source = 'finalize'` (preserving `source = 'body'` rows when reloading a log that has no `op: finalize`, matching the `open_questions` `v2`/`legacy` pattern).
   - Update `_load_sources` to: (a) insert `proj["changed_paths"]` and, when `proj["plan_items"]` is non-empty, delete all prior `plan_items WHERE id6 = ?` (including `source = 'body'`) and insert the `source = 'finalize'` rows; (b) on `role == "removed"` for a deleted log, delete `changed_paths WHERE id6 = ?` and `plan_items WHERE id6 = ? AND source = 'finalize'` (and all `plan_items WHERE id6 = ?` if no `.md` remains); (c) on `role == "removed"` for a deleted plan `.md`, delete `plan_items WHERE id6 = ? AND source = 'body'` only when no other `file_role = 'artifact'` row remains in `files` for `id6` (so `git mv` never deletes the newly loaded destination file's rows).
   - Update `_project_artifact_body` to project `plan_items` with `source = 'body'` and `finalize_seq = NULL` (deduplicating repeated `item_id` defensively on malformed bodies) for `plans/` Markdown files whenever `file_id6` is present and no `source = 'finalize'` row exists for `file_id6`.
   - Add `query_changed_paths(path: Optional[str] = None, *, id6: Optional[str] = None, project_context: Any = None) -> List[Dict[str, Any]]` (returning dicts with `id6`, `finalize_seq`, `path`, `change`, `from_path`, `in_scope` as `bool`, `scope_reason`, ordered by `id6, finalize_seq, path`) and `query_plan_items(*, decision: Optional[str] = None, verifier_verdict: Optional[str] = None, item_kind: Optional[str] = None, id6: Optional[str] = None, source: Optional[str] = None, project_context: Any = None) -> List[Dict[str, Any]]` (returning dicts with all 14 `plan_items` columns, `validates` decoded to `Optional[List[str]]`, and `evidence_present` decoded to `Optional[bool]`, ordered by `id6, ordinal`).
4. **Tests (`tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, `tests/test_run_index_performance.py`, `tests/test_artifact_meta_finalize.py`):**
   - Update the registry test and all five 40-table-count assertions to 42 tables and `"log_v11"`, and add the dedicated finalize schema/validation/replay/cache/security/compat test suite.

## Deferred / out of scope (with reason)

- Emitting `op: finalize` from `aw ipd finalize` and runner drivers: owned by child `40tan-yut50` and child `78han-nah62`.
  - Carrier: 40tan-yut50
- Enforcing `34yef-mak44 R-10` writer refusal of new `op: set`/`unset` of `scope_result`, `out_of_scope_paths`, and `widened_paths`, enforcing `34yef-mak44 R-01` writer and replay refusal of non-orchestrator bare `transition -> executed` appends (and migrating the 33 existing bare `transition -> executed` test fixtures), and hardening `executed_transition_gate.py`: owned by child `34piy-cog36` so existing `ipd_lifecycle` and core tests stay green until `ipd_lifecycle.py` emits `op: finalize`.
  - Carrier: 43qug-wox10
- Post-finalize `evidence-changed-after-finalize` check in `aw check meta`: owned by child `40nex-vig96`.
  - Carrier: 40nex-vig96
- Clone-safe CLI query flags and documentation updates: owned by child `87fux-now67`.
  - Carrier: 87fux-now67
- Tracked `op: turn` events, `AW-ITEM` attribution, exact decimal currencies, and `turns`/`turn_items` tables: split into approved standalone specification `11dih-koc76` (`.aw/records/specs/approved/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md`) on 2026-12-28 (`OQ-31`, non-goal `N2`).
  - Carrier-Declined: explicitly non-goal N2 of approved specification 34yef-mak44 per maintainer OQ-31 split on 2026-12-28; owned independently by approved specification 11dih-koc76.

## Scope check

- Over-scope: none. This plan modifies only `agent_workflows/artifact_meta.py` and the seven directly affected test modules (8 total `scope_paths`).
- Under-scope: none. Every Order-01 `artifact_meta.py` requirement from specification `34yef-mak44` (`34yef-mak44 R-01` registration and `op: finalize` placement validation, `34yef-mak44 R-02` payload schema and shared item/digest helpers, `34yef-mak44 R-07` cache tables and `LOADER_VERSION`, `34yef-mak44 R-10` historical replay compatibility, and `34yef-mak44 R-12` writer and replay security validation) is covered here; `34yef-mak44 R-10` writer refusal and `34yef-mak44 R-01` strict non-orchestrator bare `transition -> executed` writer and replay refusal are explicitly carried by child `34piy-cog36`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_run_index_performance.py tests/test_artifact_meta_replay.py tests/test_artifact_meta_finalize.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/artifact_meta.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `34yef-mak44` is `approved` and governs this plan; no spec amendment is needed.
- User-facing and CLI documentation sync (`34yef-mak44 R-11` / `34yef-mak44 AC-10`) is owned by child `87fux-now67` after all code changes land.

## Open questions

No open questions. Specification `34yef-mak44` resolved `OQ-18`, `OQ-29`, and `OQ-31` and specifies the exact table schemas, columns, enum values, and digest normalization rules implemented here.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_finalize.py` output confirming (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`) that `"finalize"` is in `COVERED_OPS` and `OP_PAYLOAD_SCHEMAS`, `"turn"` remains in `RESERVED_OPS`, `is_orchestrator_fields` handles both `plan_role: orchestrator` and absent `plan_role` with `order: 0`/`"0"`/`"00"`, and `normalize_observed_evidence` / `observed_evidence_digest` / `extract_plan_items_from_text` produce deterministic LF-normalized multiline SHA-256 digests (sensitive to line breaks and code fences, insensitive to CRLF and trailing horizontal whitespace) and body-ordered item records with multi-target `validates` lists.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_finalize.py
    Using --randomly-seed=4237936481
    collected 99 items
    tests/test_artifact_meta_registry.py .................................... [ 36%]
    tests/test_artifact_meta_finalize.py ............................................................... [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    99 passed in 1.23s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py` output proving (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-08`, `34yef-mak44 AC-09`) that writer (`validate_new_events`) and replay (`replay()` with and without `records_root`) refuse non-`ipd` `op: finalize`, standalone `op: finalize`, duplicate `op: finalize`, terminal-without-reopen `op: finalize` (including `executed -> executed`), missing required keys, duplicate/unsorted `changed_paths`, invalid `from_path`, duplicate `item_id`, invalid `turns`, absolute paths, `..` traversal, drive letters, control characters, leak-sanitizer hits, and evidence prose keys, while replaying historical `checkpoint`, `45xew-rij49`-era `op: set`, and orchestrator rollup logs cleanly.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py
    Using --randomly-seed=94597240
    collected 63 items
    tests/test_artifact_meta_finalize.py ............................................................... [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    63 passed in 0.75s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_finalize.py` output confirming (`34yef-mak44 AC-03`, `34yef-mak44 AC-08`) 42 cache tables, `LOADER_VERSION == "log_v11"`, `idx_changed_paths_path` index existence, `changed_paths` / `plan_items` / `scope_exceptions` projection, `source='finalize'` beating `source='body'` and `git mv` preservation, reopen + re-finalize retention of multiple `finalize_seq` rows in `changed_paths`, `log_v10` rebuild, and `query_changed_paths` / `query_plan_items` results.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_finalize.py
    Using --randomly-seed=1459802126
    collected 90 items
    tests/test_artifact_meta_finalize.py ............................................................... [ 70%]
    tests/test_artifact_meta_cache.py ...........................            [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    90 passed in 1.84s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_run_index_performance.py` output confirming (`34yef-mak44 AC-08`) 0 failures across all six updated test modules.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_run_index_performance.py
    Using --randomly-seed=1948250257
    collected 112 items
    tests/test_artifact_meta_body_cache.py ...........                       [  9%]
    tests/test_artifact_meta_read.py ............................            [ 34%]
    tests/test_artifact_meta_registry.py .................................... [ 66%]
    tests/test_open_questions_index.py ........                              [ 74%]
    tests/test_artifact_meta_cache.py ...........................            [ 98%]
    tests/test_run_index_performance.py ..                                   [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    112 passed in 4.38s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest` (bare core suite), `python3 -m mypy agent_workflows/artifact_meta.py`, `aw check --agent`, and `aw check meta --agent` outputs confirming (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-03`, `34yef-mak44 AC-08`, `34yef-mak44 AC-09`) all pass with zero errors.
  - Observed evidence:
    ```text
    $ python3 -m pytest
    NOTE: 12361 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3956 passed, 1 skipped, 7 warnings in 26.75s
    (exit 0)

    $ python3 -m mypy agent_workflows/artifact_meta.py
    Success: no issues found in 1 source file
    (exit 0)

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],"next":"aw ipd board"}
    (exit 0)

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4259,"counts_by_rule":{},"not_applicable":[]}
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, `tests/test_run_index_performance.py`, and `tests/test_artifact_meta_finalize.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`). Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 42buh-dik66 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: after every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence, complete the lifecycle transition via `aw ipd finalize 42buh-dik66 --actor <agent/model> --message "<summary>" --apply` (or report completion in a managed runner lane so the coordinator finalizes).

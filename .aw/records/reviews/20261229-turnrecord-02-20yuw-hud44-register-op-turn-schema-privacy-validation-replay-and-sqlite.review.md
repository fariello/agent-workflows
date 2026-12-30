---
subject: 20yuw-hud44
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/20yuw-hud44.jsonl; use aw show 20yuw-hud44; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 20yuw-hud44

## Round 1

Reviewed `.aw/records/plans/pending/20261229-turnrecord-02-20yuw-hud44-register-op-turn-schema-privacy-validation-replay-and-sqlite.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0, with one advisory `IPD-Z603` info notice already answered by the plan's cohesion rationale), and `aw check citations` reported 0 unresolved citations across 68 checks. Five findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `HIGH`, `PR-004` `MEDIUM`, `PR-005` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `complex`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Spec / documentation sync`, `E-05` | Single 130-word sentence in `## Goal`; described `11dih-koc76` as `approved` instead of `implementing`; omitted `(proposed)` on `tests/test_artifact_meta_turn.py` | Split `## Goal` into short complete sentences, updated `11dih-koc76` status to `implementing` (graduated from `approved`), and added `(proposed)` on `tests/test_artifact_meta_turn.py` | Technical Writing Standard Requirement 2 and factual spec-status sync (`PR-005`) |
| `E-01`, `## Proposed changes` item 1 | Registered `wall_seconds` as `(int, float)` without widening `OP_PAYLOAD_SCHEMAS`'s `Tuple[type, bool]` annotation or exporting `TURN_TOKEN_KEYS` | Specified widening `OP_PAYLOAD_SCHEMAS` annotation to `Tuple[Union[type, Tuple[type, ...]], bool]` with safe tuple type-name formatting and exporting `TURN_TOKEN_KEYS` | Prevented `mypy` failure and `AttributeError` on tuple type specs (`PR-001`) |
| `E-02`, `## Proposed changes` item 2, `E-05`, `V-02` | Omitted `math.isfinite` on `wall_seconds`, IEEE-754 float sum tolerance, parsed UTC `datetime.fromisoformat` ordering, closed 6-key `tokens`/`items[]` key and `item_id` rules, empty optional string refusal, explicit `replay(..., skip_leak_check=True)`, and `validate_new_events` vs `append` duplicate-identity boundary | Added all numeric/UTC/schema/privacy/duplicate invariants explicitly and clarified `validate_new_events` (intra-batch) plus `append` -> `replay()` (full-log) duplicate enforcement | Closed validation edge cases and aligned with `artifact_meta.py` signatures (`PR-003`, `PR-004`) |
| `E-03`, `## Proposed changes` item 3, `E-05`, `V-03` | Did not forbid `INSERT OR REPLACE` on `turns` (which silently evicts conflicting rows instead of raising `IntegrityError`), omitted per-log `SAVEPOINT` rollback of partial rows on conflict, omitted `role == "removed"` log cleanup, and omitted `JOIN turns` + `_open_for_read` clone-safe wiring on `query_turns`/`query_turn_items` | Required plain `INSERT INTO turns` inside a per-log `SAVEPOINT` (rolling back partial rows on conflict while preserving the earlier valid artifact's rows and naming both IDs in the defect), `turns`/`turn_items` deletion in both `_delete_artifact_projection` and `role == "removed"`, and `_open_for_read` + `JOIN turns` for `query_turns`/`query_turn_items` | Prevented silent collision eviction, zombie projection rows, and Order 05 query mismatch (`PR-002`, `PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: registers tracked `op: turn` in `agent_workflows/artifact_meta.py::COVERED_OPS` and `OP_PAYLOAD_SCHEMAS`, adds `turns` and `turn_items` SQLite tables with `LOADER_VERSION` bump from `"log_v11"` to `"log_v12"`, and defines the schema and query contracts consumed by Set `turnrecord` Orders 03 through 06.
2. Yes: enforces `11dih-koc76 R-08` writer leak-sanitizer and deterministic replay security/privacy validation on tracked metadata logs in `agent_workflows/artifact_meta.py`.
3. Yes: 5 `E-*` items touching `agent_workflows/artifact_meta.py`, one new test module, and seven existing test modules (9 `scope_paths`) in Order 02 of a 6-child Set implementing post-cutover specification `11dih-koc76`.
4. Yes: `scope_paths` explicitly declares all 9 files in `.aw/records/meta/20yuw-hud44.jsonl` (inspected via `aw show 20yuw-hud44`).
5. Yes: defects in `OP_PAYLOAD_SCHEMAS`, `replay()`, `LOADER_VERSION`, `idx_turns_identity` conflict handling, or `_delete_artifact_projection` could corrupt `.aw/state/index.db`, silently drop conflicting turn telemetry, or break every metadata consumer across the repository.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `20yuw-hud44` (0 unresolved across 68 checked pre-edit), `.aw/records/meta/20yuw-hud44.jsonl` (`from_spec: 11dih-koc76`, `item_dependencies: executed:89mij-zex34`, 9 `scope_paths`), governing spec `11dih-koc76` (`.aw/records/specs/implementing/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md` Sections 4, 5.1, 5.2, 6, 7, 8, 9), Set `turnrecord` orchestrator `44tuz-sef46`, reviewed sibling Order 01 `89mij-zex34` (and its review record), downstream siblings `49puh-cin85` (Order 03) and `66cut-mow28` (Order 05), `agent_workflows/artifact_meta.py` (`RESERVED_OPS`, `COVERED_OPS`, `OP_PAYLOAD_SCHEMAS`, `validate_envelope`, `validate_event`, `_check_string_safety`, `find_absolute_path_in_text`, `_check_no_absolute_paths_in_text`, `_check_leak_sanitizer`, `_writer_ruleset`, `_replay_ruleset`, `_validate_finalize_event`, `validate_new_events`, `replay`, `LOADER_VERSION`, `CACHE_TABLES_4_5A`, `generate_schema`, `_delete_artifact_projection`, `_load_sources`, `query_changed_paths`, `query_plan_items`, `append`), `agent_workflows/run_index.py::_TRACKED_EXECUTION_QUERIES`, `agent_workflows/ipd_lifecycle.py::_collect_prior_turn_seqs`, and grep across all of `tests/` confirming exactly the seven declared test files pin `RESERVED_OPS`, `CACHE_TABLES_4_5A == 42`, or `LOADER_VERSION == "log_v11"`.
- Found and fixed concrete mismatches against `artifact_meta.py` (`PR-001`..`PR-005`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` alignment (all 9 files), `item_dependencies: executed:89mij-zex34`, post-cutover qualified `11dih-koc76` trace citations (`11dih-koc76 G1`, `G2`, `R-01`, `R-03`, `R-04`, `R-05`, `R-08`, `AC-01`, `AC-03`, `AC-04`, `AC-05`, `AC-06`), concrete non-tautological test evidence in every `V-*`, live-artifact/test-count rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carriers (`49puh-cin85`, `41ziz-tup75`, `66cut-mow28`, all live pending), `## Approval and execution gate` (all 5 execution contract elements, non-stopping scope-fence wording, cohesion rationale for 9 `scope_paths`, conditional finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).

### Step R3

- Checked: full security and privacy rubric against `11dih-koc76 R-08` and `agent_workflows/artifact_meta.py` (`_writer_ruleset`, `_check_string_safety`, `_check_no_absolute_paths_in_text`, `_check_leak_sanitizer`, `find_absolute_path_in_text`, `_qschema.has_disallowed_control_chars`, `_BIDI_OVERRIDE_RE`).
- Confirmed writer validation (`validate_new_events`, `skip_leak_check=False`) runs full `_writer_ruleset` leak checks across all `op: turn` metadata strings, while `replay()` passes `ruleset=None, skip_leak_check=True` (`PR-004`) so deterministic cross-machine replay enforces strict nested key allowlists, control/bidi character checks, and absolute-path checks without running machine-local leak rulesets.
- Closed numeric/injection edge cases (`PR-003`: `NaN`/`Infinity` `wall_seconds`, empty optional strings, closed `tokens` and `items[].item_id` grammar).

### Step R4

- Checked: correctness/data integrity (`SAVEPOINT` atomicity and plain `INSERT INTO turns` in `_load_sources`, `PR-002`; `mypy`-clean `OP_PAYLOAD_SCHEMAS` annotation, `PR-001`; numeric/timestamp invariants, `PR-003`), architecture/operability (reusing `turn_telemetry.py`, `_open_for_read` + `_maybe_check_freshness`, `scan_once()` / `ephemeral_if_uninitialized()`), anti-regression (all 7 existing test files updated atomically in `E-04`), testing/verification, KISS, right-sizing (5 focused E-items in 1 task group; cohesion rationale justifies 9 `scope_paths`), and `## Spec / documentation sync` (`PR-005`).

### Step R5

- Checked: all eight reviewer personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- QA/QC and testing/regression caught `INSERT OR REPLACE` silent collision eviction and partial-row leaks (`PR-002`), `NaN`/`Infinity` and IEEE-754 float sum precision (`PR-003`), and mixed `Z`/`+00:00` timestamp ordering (`PR-003`); architect and software engineer caught `OP_PAYLOAD_SCHEMAS` `mypy` tuple-type mismatch (`PR-001`), `validate_new_events` vs `append` signature boundary (`PR-003`), `replay()` `skip_leak_check=True` vs `finalize`'s `_replay_ruleset` (`PR-004`), and `query_turn_items` `JOIN turns` + `_open_for_read` clone-safe wiring (`PR-004`).

### Step R6

- Checked: plan size (5 `E-*` items, 1 task group, 9 `scope_paths`) and Set `turnrecord` decomposition (6 children, Order 02 of 6).
- Confirmed all 7 existing test modules must update in the same plan as `agent_workflows/artifact_meta.py` to keep the merge gate green (validating the plan's cohesion rationale for the `IPD-Z603` advisory).
- Split-Recommended: no

### Step R7

- Checked: cross-plan consistency across Set `turnrecord` (`44tuz-sef46` Order 00, reviewed `89mij-zex34` Order 01, `20yuw-hud44` Order 02, `49puh-cin85` Order 03, `66cut-mow28` Order 05).
- Verified `20yuw-hud44` imports `TURN_ROLES`, `CANONICAL_DECIMAL_RE`, and `ISO_4217_RE` exported by `89mij-zex34`, matches `89mij-zex34`'s non-negative `build_turn_items_split` invariants, supports `49puh-cin85`'s `artifact_meta.append` single-copy routing, and supplies clone-safe `query_turns` and `query_turn_items` (including `turn_role` join and `ephemeral_if_uninitialized()`) consumed by `66cut-mow28` (`PR-004`).

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all five findings (`PR-001`..`PR-005`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), all three deferred rows carry live pending sibling carriers (`49puh-cin85`, `41ziz-tup75`, `66cut-mow28`), and all five findings are `FIXED` in place with zero autonomous judgement calls needing a `### Decisions` section.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1/References & R4/Correctness | `agent_workflows/artifact_meta.py:251` (`OP_PAYLOAD_SCHEMAS`), `1948` (`_validate_finalize_event`); `20yuw-hud44` `E-01`, `V-05` | `OP_PAYLOAD_SCHEMAS` is annotated `Dict[str, Dict[str, Tuple[type, bool]]]`, so registering `"wall_seconds": ((int, float), False)` fails `python3 -m mypy agent_workflows/artifact_meta.py` (required by `V-05`) and breaks any `. __name__` formatter expecting a single `type`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` and `## Proposed changes` item 1 to widen `OP_PAYLOAD_SCHEMAS` to `Dict[str, Dict[str, Tuple[Union[type, Tuple[type, ...]], bool]]]` with safe tuple type-name formatting, and exported `TURN_TOKEN_KEYS`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2/Executability & R4/Correctness | `agent_workflows/artifact_meta.py:6422-6458` (`_delete_artifact_projection`), `6755,6840-6875,6916-7245` (`_load_sources`) | Using `INSERT OR REPLACE INTO turns` (matching other tables in `_load_sources`) would silently evict an earlier artifact's conflicting row on `idx_turns_identity` instead of raising `sqlite3.IntegrityError`, while plain `INSERT` failing mid-load without a per-log `SAVEPOINT` leaves partial `artifacts`/`events`/`turns`/`turn_items` rows for the colliding artifact; additionally, `role == "removed"` log cleanup in `_load_sources` must delete `turns` and `turn_items`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Proposed changes` item 3, `E-05`, and `V-03` to require plain `INSERT INTO turns` inside a per-log `SAVEPOINT` (rolling back partial rows on `IntegrityError`, preserving the earlier valid artifact's rows, and naming both IDs in the metadata defect) plus `turns`/`turn_items` deletion in both `_delete_artifact_projection` and the `role == "removed"` branch of `_load_sources`. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R4/Correctness & R3/Security | `agent_workflows/artifact_meta.py:896` (`_RFC3339_RE`), `2276` (`validate_new_events`), `11922-11975` (`append`); spec `11dih-koc76` Section 5.2, `R-01`, `R-03`, `R-04` | `E-02` left five validation traps open: (1) `NaN`/`Infinity` pass `wall_seconds < 0`; (2) exact float equality on `items[].wall_seconds` rejects valid splits like `0.1 + 0.2 = 0.3`; (3) raw string comparison of `started_at`/`ended_at` breaks across `Z` vs `+00:00` or fractional seconds; (4) closed 6-key `tokens` (non-empty, exact `items[].tokens` key match), `items[].item_id` grammar (`E-*`/`V-*`/`unattributed`), and refusal of empty `""` optional strings were unstated; and (5) `validate_new_events` takes only new events (not existing log lines), whereas `append()` enforces cross-log duplicates via `replay()`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `## Proposed changes` item 2, `E-05`, and `V-02` with `math.isfinite`, float-safe `wall_seconds` reconciliation (`math.isclose(..., abs_tol=1e-6)` / exact `Decimal(repr(...))`), parsed UTC `datetime.fromisoformat` ordering, closed `TURN_TOKEN_KEYS` / `items[]` / non-empty string rules, and accurate `validate_new_events` (intra-batch) + `append` -> `replay()` (full-log) duplicate checking. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R7/Cross-Plan & R1/References | `agent_workflows/artifact_meta.py:3360-3370` (`replay`), `9989-10110` (`query_changed_paths`, `query_plan_items`); `66cut-mow28` `E-01`; spec `11dih-koc76 R-08` | `E-03` omitted `JOIN turns` when `query_turn_items` filters by `turn_role` (not a column on `turn_items`), deterministic ordering, and `_open_for_read` + `_maybe_check_freshness` clone-safe wiring required by Order 05 (`66cut-mow28`); and `E-02` did not explicitly contrast `op: turn`'s `replay(..., ruleset=None, skip_leak_check=True)` against `op: finalize`'s `_replay_ruleset` call. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `## Proposed changes`, `E-05`, and `V-03` to specify `replay(..., ruleset=None, skip_leak_check=True)` and clone-safe `query_turns` / `query_turn_items` (`_open_for_read`, `_maybe_check_freshness`, `JOIN turns` for `turn_role`, deterministic ordering). Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | P/Proofread & R1/References | `20yuw-hud44` `## Goal`, `## Spec / documentation sync`, `E-05`; `.aw/records/specs/implementing/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md:3` | `## Goal` packed all requirements into one 130-word sentence, `## Spec / documentation sync` called `11dih-koc76` `approved` instead of `implementing`, and `E-05` omitted `(proposed)` on `tests/test_artifact_meta_turn.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into short complete sentences, updated `11dih-koc76` status to `implementing` (graduated from `approved`), and added `(proposed)` to `tests/test_artifact_meta_turn.py` in `E-05` and `## Proposed changes`. Recommendation strength: medium. |

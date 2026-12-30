---
subject: 89mij-zex34
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/89mij-zex34.jsonl; use aw show 89mij-zex34; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 89mij-zex34

## Round 1

Reviewed `.aw/records/plans/pending/20261229-turnrecord-01-89mij-zex34-extract-shared-turn-telemetry-primitives-and-align-run-index.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 70 checked. Five findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `HIGH`, `PR-004` `MEDIUM`, `PR-005` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `complex`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Claimed `turn_telemetry.py` is "standard-library-only" (while calling `run_analytics_pricing.py`) and packed all requirements into one 110-word sentence | Clarified stdlib-only at module import time with lazy imports inside optional pricing/config helpers and split into short complete sentences | Technical Writing Standard Requirements 2 and 5; resolved internal import tension (`PR-005`) |
| `E-01`, `E-04`, `## Proposed changes` items 1 & 4, `V-01`, `V-04` | Left `is_turn_correction_retry=True` vs explicit non-primary suffix precedence unspecified and omitted how `_extract_turn_steps` receives `events.jsonl` while keeping its existing signature | Specified that explicit non-primary suffixes (`verify`, `defect-reask`, etc.) take precedence over `is_turn_correction_retry=True` (which applies only to primary turns), and gave `_extract_turn_steps` an optional `events=None` keyword parameter reading `run_dir / "events.jsonl"` when absent | Prevented misclassifying retry-attempt verify/follow-up turns and breaking `_extract_turn_steps` callers (`PR-003`) |
| `E-02`, `E-04`, `## Proposed changes` items 2 & 4, `V-02`, `V-04` | Naive negative residual subtraction into `"unattributed"` could produce negative values refused by Order 02 (`20yuw-hud44`), and `run_index._parse_session_steps` did not expose marker-level `attribution_errors` for Order 03 (`49puh-cin85`) | Specified non-negative residual reconciliation (falling back to charging the metric's turn total to `"unattributed"` when attributed items alone exceed the turn total), added optional `attribution_errors` to `build_turn_items_split`, and added `_parse_session_steps_with_attribution` alongside `_parse_session_steps` | Preserved Order 02 non-negativity invariants and Order 03 marker-level `attribution_errors` contract (`PR-002`) |
| `E-03`, `## Proposed changes` item 3, `E-05`, `V-03` | Omitted same-currency identity (`converted: False`), `project_context.project_config_dir` config resolution, fail-closed malformed-rate checks, and `format_canonical_decimal(None) is None` parity | Added same-currency `converted: False` identity, lazy `project_context.project_config_dir` resolution, fail-closed validation (exact positive decimal string rate, valid calendar `YYYY-MM-DD` date), and `format_canonical_decimal(None) is None` parity | Closed currency conversion edge cases and preserved `tests/test_run_index_tables.py` parity (`PR-004`) |
| `## Required tests / validation`, `V-04`, `## Spec / documentation sync` | Named nonexistent `tests/test_run_index_turn_steps_and_schema.py`, omitted `tests/test_run_index_tables.py` and `tests/test_run_index_core.py`, and described `11dih-koc76` as `approved` instead of `implementing` | Named the real `tests/test_run_index_tables.py` and `tests/test_run_index_core.py` modules and updated `11dih-koc76` status to `implementing` (graduated from `approved`) | Fixed broken test filename and tightened regression coverage (`PR-001`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: introduces the `.aw/config/project.json` `currency_exchange_rates` configuration key, expands `TURN_ROLES` from 15 to 16 roles, changes `agent_workflows/run_index.py::_extract_turn_steps` `turn_index` numbering contract across 0-step turns and `turn_correction_packet` retries, and defines the canonical `agent_workflows/turn_telemetry.py` contract relied on by Set `turnrecord` Orders 02 through 05.
2. No: none of the seven guarded security/isolation modules are in `scope_paths`.
3. Yes: 5 `E-*` items in Order 01 of a 6-child Set implementing specification `11dih-koc76`, rewiring `run_index.py` and defining shared contracts for four downstream child plans (`20yuw-hud44`, `49puh-cin85`, `41ziz-tup75`, `66cut-mow28`).
4. Yes: `scope_paths` explicitly declares all four files in `.aw/records/meta/89mij-zex34.jsonl`.
5. Yes: defects in `TURN_ROLES`, `AW-ITEM` reconciliation, `format_canonical_decimal`, offline exchange-rate validation, or `run_index._extract_turn_steps` numbering would break existing `run_index` queries and cascade across Orders 02 through 06. Rated `complex` to run full R1 through R7 checks including cross-plan consistency across Set `turnrecord`.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `89mij-zex34` (0 unresolved across 70 checked pre-edit), `.aw/records/meta/89mij-zex34.jsonl` (`from_spec: 11dih-koc76`, `item_dependencies: none`, 4 `scope_paths`), governing spec `11dih-koc76` (`.aw/records/specs/implementing/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md`), Set `turnrecord` orchestrator `44tuz-sef46`, sibling children `20yuw-hud44`, `49puh-cin85`, `41ziz-tup75`, and `66cut-mow28`, `agent_workflows/run_index.py` (`TURN_ROLES`, `format_canonical_decimal`, `_map_turn_role`, `_AwItemTracker`, `_parse_session_steps`, `_extract_turn_steps`, `_TRACKED_EXECUTION_QUERIES`), `agent_workflows/run_dashboard.py::_SESSION_NAME_RE`, `agent_workflows/runner_shared.py` (`log_suffix` sites and `turn_correction_packet`), `agent_workflows/project_schema.py::parse_portable_policy`, `agent_workflows/run_analytics_config.py`, `agent_workflows/run_analytics_pricing.py`, and all `tests/test_run_index*.py` modules.
- Found that `tests/test_run_index_turn_steps_and_schema.py` does not exist (`PR-001`); the real modules testing `run_index.format_canonical_decimal`, `run_index.TURN_ROLES`, and `turn_steps` are `tests/test_run_index_tables.py` and `tests/test_run_index_core.py`.
- Verified `parse_portable_policy` preserves unknown top-level keys in `unknown_fields` cleanly, `run_analytics_pricing.py` is stdlib-only, and every runner `log_suffix` across `runner_shared.py` and `runners/{oc,agy,kiro,codex}.py` (including `review-step-NN-split`, `review-step-NN-<label>-reask`, `nogo-answer-reask`, `fresh-session`, and `inject-<N>`) is covered by `REGISTERED_LOG_SUFFIX_PATTERNS`.

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` alignment, `item_dependencies: none`, post-cutover qualified `11dih-koc76` requirement and acceptance-criterion citations (`11dih-koc76 G2`, `G3`, `R-01`, `R-03`, `R-04`, `AC-01`, `AC-03`, `AC-04`), concrete non-tautological evidence in every `V-*`, live-artifact/test-count rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carriers (`20yuw-hud44`, `49puh-cin85`, `41ziz-tup75`, `66cut-mow28`, all live pending), `## Approval and execution gate` (all 5 execution contract clauses, non-stopping scope-fence wording, conditional finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).
- Fixed `PR-001` in `## Required tests / validation` and `V-04` so all named test modules exist on disk.

### Step R3

- Checked: full security and privacy rubric (identity/authorization, trust boundaries, subprocess/file safety, sensitive data minimization, privileged bypasses).
- Confirmed offline exchange-rate loading (`load_currency_exchange_rates`) makes zero network calls (`11dih-koc76 N3`, `45xew-rij49 C8`), fails closed on malformed config entries (`PR-004`), and `AwItemTracker` / `build_turn_items_split` never copy assistant prose, tool I/O, or session IDs into output structures.

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (5 `E-*` items across 1 task group, 4 `scope_paths`, cleanly bounded around `turn_telemetry.py` and `run_index.py`), and `## Spec / documentation sync`.
- Caught and fixed `PR-002` (negative residual reconciliation preventing `artifact_meta` validation failures; `_parse_session_steps_with_attribution` preserving marker-level `attribution_errors` for Order 03), `PR-003` (`is_turn_correction_retry` precedence vs explicit non-primary suffixes; `_extract_turn_steps` optional `events=None` parameter), `PR-004` (same-currency `converted: False`, `project_config_dir` clean-delta support, fail-closed rate validation, `format_canonical_decimal(None) is None` parity), and `PR-005` (lazy import boundary and spec status accuracy).

### Step R5

- Checked: all eight reviewer personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- QA/QC and testing/regression caught `PR-001` (missing `tests/test_run_index_tables.py` coverage and nonexistent filename) and `PR-002` (negative residual and marker-vs-step error counting); architect and software engineer caught `PR-003` (retry suffix precedence and `_extract_turn_steps` signature preservation) and `PR-004` (same-currency identity and clean-delta config resolution); stakeholder/novice confirmed `11dih-koc76` delegated choices (2) and (3) are explicitly settled with zero open questions.

### Step R6

- Checked: plan size (5 `E-*` items, 4 `scope_paths`), cohesion (one new shared primitives module plus rewiring its existing duplicate in `run_index.py`), and Set `turnrecord` decomposition (6 children, Order 01 of 6).
- Split-Recommended: no

### Step R7

- Checked: alignment with Set `turnrecord` orchestrator `44tuz-sef46` and downstream children `20yuw-hud44` (Order 02), `49puh-cin85` (Order 03), `41ziz-tup75` (Order 04), and `66cut-mow28` (Order 05) across exports (`TURN_ROLES`, `CANONICAL_DECIMAL_RE`, `ISO_4217_RE`, `map_turn_role`, `resolve_dispatch_turn_indices`, `AwItemTracker`, `build_turn_items_split`, `format_canonical_decimal`, `load_currency_exchange_rates`, `convert_money_amount`), `item_dependencies` (`none` on Order 01; Order 02 depends on `executed:89mij-zex34`), and disjoint `scope_paths`.
- Fixed two cross-plan interface gaps (`PR-002`): guaranteed non-negative `build_turn_items_split` outputs satisfying Order 02 (`20yuw-hud44` `E-02`) invariants, and added `_parse_session_steps_with_attribution` in `agent_workflows/run_index.py` so Order 03 (`49puh-cin85` `E-01`) receives exact marker-level `attribution_errors`.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all five findings (`PR-001` through `PR-005`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), all four deferred rows carry live pending sibling carriers (`20yuw-hud44`, `49puh-cin85`, `41ziz-tup75`, `66cut-mow28`), and all five findings are `FIXED` in place at `Low` Remediation Risk with no autonomous design trade-offs requiring a `### Decisions` row.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1/References & R2/Executability | `89mij-zex34` `## Required tests / validation`, `V-04`; `tests/test_run_index_tables.py:793-799,1146` | `## Required tests / validation` cited nonexistent `tests/test_run_index_turn_steps_and_schema.py`, and `V-04` omitted `tests/test_run_index_tables.py` (which directly tests `run_index.format_canonical_decimal`, `run_index.TURN_ROLES`, and `turn_steps`) and `tests/test_run_index_core.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced nonexistent `tests/test_run_index_turn_steps_and_schema.py` with `tests/test_run_index_tables.py` and `tests/test_run_index_core.py` in both `## Required tests / validation` and `V-04`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4/Correctness & R7/Cross-Plan | `89mij-zex34` `E-02`, `E-04`; `agent_workflows/run_index.py:2788-2855` (`_AwItemTracker`, `_parse_session_steps`); `20yuw-hud44` `E-02`; `49puh-cin85` `E-01` | Two `AW-ITEM` / `build_turn_items_split` cross-plan bugs: (1) absorbing a negative discrepancy into `"unattributed"` when attributed step sums exceed a host turn total produces negative `"unattributed"` values refused by Order 02 (`20yuw-hud44`); (2) `run_index._parse_session_steps` neither accepts `known_item_ids` nor returns marker-level `attribution_errors`, so Order 03 (`49puh-cin85`) would lose syntactically invalid markers or miscount repeated steps as multiple errors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-04`, `## Proposed changes`, `E-05`, `V-02`, and `V-04` to specify non-negative residual reconciliation (falling back to charging the metric's turn total to `"unattributed"` with `0` on attributed items when attributed items alone exceed the turn total), add optional `attribution_errors: int | None = None` to `build_turn_items_split` (counting transitions only when omitted), and add `_parse_session_steps_with_attribution` alongside `_parse_session_steps` in `agent_workflows/run_index.py`. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R4/Correctness & R7/Cross-Plan | `89mij-zex34` `E-01`, `E-04`; `agent_workflows/run_index.py:2712-2774` (`_map_turn_role`), `3432-3530` (`_extract_turn_steps`), `3911-3918`; `agent_workflows/runner_shared.py:60027` | `E-01` left precedence between `is_turn_correction_retry=True` and explicit non-primary suffixes (`verify`, `defect-reask`, etc.) unspecified, risking misclassifying retry-attempt verify/follow-up turns as `"correction"`; `E-04` required `_extract_turn_steps` to read `events.jsonl` without specifying how its existing signature receives `events`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-04`, `## Proposed changes`, `E-05`, `V-01`, and `V-04` to specify that explicit non-primary suffixes take precedence over `is_turn_correction_retry=True` (which overrides only primary turns: `None`/`""`, `fresh-session`, `inject-<N>`) and that `_extract_turn_steps` preserves its positional signature with an optional `events=None` keyword parameter reading `run_dir / "events.jsonl"` when absent. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R4/Correctness & R3/Security | `89mij-zex34` `E-03`; `agent_workflows/run_index.py:1010-1047` (`format_canonical_decimal`); `agent_workflows/run_analytics_config.py:173-220`; `tests/test_run_index_tables.py:799` | `E-03` omitted same-currency identity (`converted: False`, no rate lookup required) in `convert_money_amount`, omitted `project_context.project_config_dir` clean-delta resolution and fail-closed validation on malformed/zero/negative/float rates or invalid calendar dates in `load_currency_exchange_rates`, and omitted `format_canonical_decimal(None) is None` parity. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Proposed changes`, `E-05`, and `V-03` to specify same-currency `converted: False` identity, lazy `project_context.project_config_dir` resolution with fail-closed rate/date validation, and `format_canonical_decimal(None) is None` / blank-string parity. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | P/Proofread & R1/References | `89mij-zex34` `## Goal`, `## Spec / documentation sync`; `.aw/records/specs/implementing/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md:3` | `## Goal` claimed `turn_telemetry.py` is "standard-library-only" while `E-02` calls `run_analytics_pricing.py` and contained a 110-word run-on sentence (Requirement 2); `## Spec / documentation sync` called `11dih-koc76` `approved` instead of `implementing`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified stdlib-only at module import time with lazy imports inside optional pricing/config helpers, split `## Goal` into short complete sentences, and updated `## Spec / documentation sync` to state `11dih-koc76` is `implementing` (graduated from `approved`). Recommendation strength: medium. |

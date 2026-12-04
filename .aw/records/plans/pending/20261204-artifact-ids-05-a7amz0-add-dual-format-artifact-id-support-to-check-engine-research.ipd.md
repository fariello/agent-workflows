---
id: a7amz0
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/a7amz0.jsonl; use `aw show a7amz0`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to check engine, research contract, and IPD schema/lint

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Checking, research contract validation/citation extraction, and IPD schema/lint parsing still enforce six-character base36 (`[0-9a-z]{6}`) ID regexes that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1).

## Scope

Update `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, and `agent_workflows/ipd_lint.py` to consume the shared dual-format helpers from Order 01 (`k4c3jb`), with behavioral core tests in `tests/test_artifact_id_checks_and_lint.py` (5 work files). Replaces the first half of superseded `cjq541`. EXCLUDES core grammar/readers (`k4c3jb`), runner/commit/completion updates (`mj97x8`), remaining consumer modules (`ijwsb7`..`2rijnq`), allocator/mnemonic set ID enforcement (`ffuujj`, `rk33e8`, `s2hrcv`), and opt-in migration/docs sync (`lgh4yc`).

## Goal

Ensure `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` validate and parse both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs through `artifact_core` helpers while rejecting malformed, uppercase, non-ASCII, and trailing-newline tokens (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format checks, research contract, and IPD schema/lint

- [ ] E-01 Update `agent_workflows/check_engine.py` and `agent_workflows/research_contract.py` to validate and parse both `MNCuVCu-CuVCuMN` and legacy six-character artifact IDs via `artifact_core` helpers (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/check_engine.py`: replace local `_ID6_RE` (`\A[0-9a-z]{6}\Z`) and direct `_core.ID6_RE` checks across `_declared_id6`, `check_collisions`, `check_names` / slot identity checks, `check_id6_outside_metadata_region`, `check_identity_absent_from_filename`, `_staged_meta_logs`, `_resolve_staged_item_id`, `_meta_declared_id6`, graduation `child_id6` extraction, `check_review_dangling`, and `resolve_gate_ref` with `artifact_core.is_valid_artifact_id` / `ARTIFACT_ID_PATTERN` (strict `re.ASCII` `\A...\Z`); update `_CITED_SPEC_TOKEN_RE` in `parse_cited_spec_ids` (`check.plan-spec-link-missing`) to use `artifact_core.iter_artifact_ids_in_text` so cited `43bim-tox82` specs match while unbroken 10-character hex strings (`43badcab82`) are ignored; preserve `_is_real_id6` digit discrimination and compatibility field names.
  - `agent_workflows/research_contract.py`: update `_CITE_RSCH_RE` to import `artifact_core.ARTIFACT_ID_PATTERN` with non-consuming `(?<!\w)` / `(?!\w)` boundaries and `re.ASCII` so `RSCH-43bim-tox82` citations match without false-matching `RSCH-43bim-tox820`; update `validate_frontmatter` `id` validation from `is_valid_id6` to `artifact_core.is_valid_artifact_id` and update its error message (`_CORE_RE` already aliases `artifact_naming._CORE_RE` updated by `k4c3jb`).
  - Depends on: none
  - Expected outcome: `check_engine` checks and `research_contract` filename, front-matter, and `RSCH-<id>` citation checks accept valid `43bim-tox82` and legacy six-character records while rejecting malformed IDs (`03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII digits/hyphens, and trailing newlines).
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/ipd_schema.py` and `agent_workflows/ipd_lint.py` so plan headers, source links, dependencies, carriers, `## Child IPDs` tables, and `CONFIRM <id> REACHED executed` clauses recognize both canonical ID forms via `artifact_core` helpers (spec `2aqq1c` R1, R5.1-R5.3, AC-1):
  - `agent_workflows/ipd_schema.py`: switch `classify_source_link` (`From-Backlog` and `From-Spec`), `check_metadata_fields` (`Id`), `_parse_item_dependency_edge` (`executed:<id>`, `exists:<type>:<id>`, `state:<type>:<status>:<id>`), and `CARRIER_ID6_RE` / `parse_carrier_ids` (`- Carrier:`) to `artifact_core.is_valid_artifact_id` / `ARTIFACT_ID_PATTERN` (`re.ASCII` `\A...\Z`), preserving existing compatibility field names and invalid-token errors.
  - `agent_workflows/ipd_lint.py`: update `ORCH_ROW_GRAMMAR` (`<child-id6>` fragment) to embed `S._core.ARTIFACT_ID_PATTERN` and compile `_ORCH_ROW_RE` with `re.ASCII` so `CONFIRM 43bim-tox82 REACHED executed` matches while invalid or non-ASCII tokens fail; switch `_merge_meta_from_state` (`Id` validation) and `_child_table_ids` (`## Child IPDs` table cell validation) to `artifact_core.is_valid_artifact_id`.
  - Depends on: E-01
  - Expected outcome: `ipd_schema` and `ipd_lint` report conforming on child and orchestrator plans carrying `43bim-tox82` IDs, `Carrier: 43bim-tox82`, `CONFIRM 43bim-tox82 REACHED executed`, and cross-format dependencies (`executed:43bim-tox82` alongside `executed:99mu2h`), while rejecting malformed IDs.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_checks_and_lint.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks per `GUIDING_PRINCIPLES.md` P16) covering spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, and AC-2 across `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` (including `parse_cited_spec_ids` skipping unbroken `43badcab82`, `RSCH-43bim-tox82` citations, `validate_frontmatter`, `parse_item_dependencies`, `parse_carrier_ids`, orchestrator `CONFIRM 43bim-tox82 REACHED executed`, `## Child IPDs` rows, and rejection of `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII tokens, and trailing newlines).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_checks_and_lint.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 5 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted module tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/research_contract.py` already aliases `_CORE_RE = _naming._CORE_RE` (updated by Order 01 `k4c3jb`); its own six-character checks are `_CITE_RSCH_RE` (`RSCH-<id>`) and `validate_frontmatter` (`is_valid_id6`).
- `agent_workflows/ipd_schema.py` owns `- Carrier:` ID parsing (`CARRIER_ID6_RE`, `parse_carrier_ids`), `From-Backlog`/`From-Spec` (`classify_source_link`), `Id` (`check_metadata_fields`), and string-form `Item-Dependencies` (`_parse_item_dependency_edge`).
- `agent_workflows/ipd_lint.py` owns `ORCH_ROW_GRAMMAR` / `_ORCH_ROW_RE` (`CONFIRM <id> REACHED <status>`), `_merge_meta_from_state`, and `_child_table_ids` (`## Child IPDs`).
- `agent_workflows/check_engine.py` defines local `_ID6_RE`, calls `_core.ID6_RE` directly in staged-meta and gate-ref helpers, and defines `_CITED_SPEC_TOKEN_RE` in `parse_cited_spec_ids`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Six-character regexes and checks recur across `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` | `check_engine._ID6_RE`/`_CITED_SPEC_TOKEN_RE`, `research_contract._CITE_RSCH_RE`/`validate_frontmatter`, `ipd_schema.CARRIER_ID6_RE`/`_parse_item_dependency_edge`, `ipd_lint.ORCH_ROW_GRAMMAR` | Replace every artifact-ID site with `artifact_core` dual-format helpers (`re.ASCII` `\A...\Z`) |
| `research_contract._CORE_RE` already aliases `artifact_naming._CORE_RE` | `agent_workflows/research_contract.py::_CORE_RE` | Filename core grammar comes from `k4c3jb`; this plan updates `_CITE_RSCH_RE` and `validate_frontmatter` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["check_engine & research_contract: dual-format checks, cited specs, RSCH handles, frontmatter"] --> B["ipd_schema & ipd_lint: dual-format headers, deps, carriers, child tables, CONFIRM rows"]
    B --> C["tests/test_artifact_id_checks_and_lint.py: spec 2aqq1c AC-1 and AC-2 behavioral tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Update artifact-ID six-character regexes and checks in `check_engine.py` and `research_contract.py` to use `artifact_core` dual-format helpers.
2. Update `ipd_schema.py` (headers, source links, dependencies, `CARRIER_ID6_RE` / `parse_carrier_ids`) and `ipd_lint.py` (`ORCH_ROW_GRAMMAR`, `_ORCH_ROW_RE`, `_merge_meta_from_state`, `_child_table_ids`).
3. Add `tests/test_artifact_id_checks_and_lint.py` and verify across static checks, targeted suites, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Core grammar, normalizer, filename parsing, and metadata/selector readers: owned by Order 01 (`k4c3jb`).
  - Carrier: k4c3jb
- Runner core, commit identity trailers, and completion verification: owned by Order 06 (`mj97x8`).
  - Carrier: mj97x8
- Direct callees (`review_findings`, `reviews`, `releases`, `attention`, `plans`, `spec_citations`) and remaining consumer modules: owned by Orders 07-12 (`ijwsb7`, `lqmca6`, `99gqto`, `cwo5ru`, `rgh871`, `2rijnq`).
  - Carrier: ijwsb7
- Allocator, mnemonic set ID rules, `check.setid-mnemonic` check, and opt-in enablement/docs sync: owned by Orders 13-16 (`ffuujj`, `rk33e8`, `s2hrcv`, `lgh4yc`).
  - Carrier: ffuujj

## Scope check

- Over-scope: none. No writer switches to issuing `MNCuVCu-CuVCuMN` IDs in this plan, and work is bounded to 5 files (4 production modules + 1 test file).
- Under-scope: none. Every check-engine, research-contract, IPD-schema, and IPD-lint artifact-ID site is covered; direct callees and runner modules are explicitly assigned to sibling children under `021qqd`.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_checks_and_lint.py tests/test_check_engine.py tests/test_ipd_schema.py tests/test_ipd_lint.py`
- `ruff check` and `ruff format --check` on `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, and `tests/test_artifact_id_checks_and_lint.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_check_engine.py` plus test nodes in `tests/test_artifact_id_checks_and_lint.py` proving `check_engine` (declared/staged/review/gate-ref/cited-spec checks, skipping unbroken `43badcab82`) and `research_contract` (`_CITE_RSCH_RE` `RSCH-43bim-tox82`, `parse_name`, and `validate_frontmatter`) accept valid `43bim-tox82` and legacy `id6` records while rejecting `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII tokens, and trailing newlines (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_ipd_schema.py tests/test_ipd_lint.py` plus mixed-format test nodes in `tests/test_artifact_id_checks_and_lint.py` proving `ipd_schema` (`classify_source_link`, `check_metadata_fields`, `parse_item_dependencies` for `executed:`/`exists:`/`state:`, `parse_carrier_ids`) and `ipd_lint` (child and orchestrator plans with `43bim-tox82` IDs, `## Child IPDs` rows, `CONFIRM 43bim-tox82 REACHED executed`, and `executed:43bim-tox82`) lint cleanly and reject malformed IDs (spec `2aqq1c` R1, R5.1-R5.3, AC-1).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_checks_and_lint.py` showing every test node for `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_checks_and_lint.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, and `tests/test_artifact_id_checks_and_lint.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass over `tests/test_artifact_id_checks_and_lint.py`, `tests/test_check_engine.py`, `tests/test_ipd_schema.py`, and `tests/test_ipd_lint.py`, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:k4c3jb` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/a7amz0.jsonl`, inspected with `aw show a7amz0`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit a7amz0 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize a7amz0 --apply` (never raw `git mv`).

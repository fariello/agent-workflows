---
id: 25gob-ceh80
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/25gob-ceh80.jsonl; use `aw show 25gob-ceh80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to checks, lint, runners, and CLI

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Checking, linting, research naming/citations, runner orchestration, commit identity trailers, and shell completion currently contain six-character base36 (`[0-9a-z]{6}`) ID regexes, hyphen-splitting fallbacks, and length assumptions that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is `1-9`, `N` is `0-9`, `Cu` is a lowercase ASCII consonant excluding `l`, and `V` is a lowercase ASCII vowel `aeiou`, for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Audit and update `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, and `agent_workflows/git_commit_helper.py` to consume the shared dual-format ID helpers from Order 01 (`93day-tot39`), and verify `agent_workflows/completion.py` (which contains zero local six-character regexes and inherits dual-format plan/spec/backlog/research completion from `artifact_naming`, `artifact_meta`, and `selectors`), with behavioral core tests in `tests/test_artifact_id_checks_and_runners.py`. EXCLUDES core grammar/readers (`93day-tot39`), new-format ID allocation and mnemonic set ID enforcement (`57wuc-fon53`), and migration/docs sync (`62tim-vaj20`). See `OQ-01` for the unresolved Set-wide scope decision covering direct callees (`review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, and read sites in `specs.py`, `backlog.py`, and `ipd_authoring.py`) and ~20 additional unowned consumer modules across `agent_workflows/`.

## Goal

Ensure the check engine, research contract validator/citation extractor, IPD schema and linter, runner queue/manifest/lane/selector helpers, commit environment trailer validator, and shell completion provider accept both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs via `artifact_core` helpers (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format checks, lint, runners, commit helper, and completion

- [ ] E-01 Update `agent_workflows/check_engine.py` and `agent_workflows/research_contract.py` to validate and parse both `MNCuVCu-CuVCuMN` and legacy six-character artifact IDs via `artifact_core` helpers (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/check_engine.py`: replace local `_ID6_RE` (`\A[0-9a-z]{6}\Z`) and direct `_core.ID6_RE` checks across `_declared_id6`, `check_collisions`, `check_names` / slot identity checks, `check_id6_outside_metadata_region`, `check_identity_absent_from_filename`, `_staged_meta_logs`, `_resolve_staged_item_id`, `_meta_declared_id6`, graduation `child_id6` extraction, `check_review_dangling`, and `resolve_gate_ref` with `artifact_core.is_valid_artifact_id` / `ARTIFACT_ID_PATTERN` (strict `re.ASCII` `\A...\Z`); update `_CITED_SPEC_TOKEN_RE` in `parse_cited_spec_ids` (`check.plan-spec-link-missing`) to use `artifact_core.iter_artifact_ids_in_text` so cited `43bim-tox82` specs match while unbroken 10-character hex strings are ignored; preserve `_is_real_id6` digit discrimination and compatibility field names. (`- Carrier:` parsing lives in `ipd_schema.py` under `E-02`.)
  - `agent_workflows/research_contract.py`: update `_CITE_RSCH_RE` to import `artifact_core.ARTIFACT_ID_PATTERN` with non-consuming `(?<!\w)` / `(?!\w)` boundaries and `re.ASCII` so `RSCH-43bim-tox82` citations match without false-matching `RSCH-43bim-tox820`; update `validate_frontmatter` `id` validation from `is_valid_id6` to `artifact_core.is_valid_artifact_id` and update its error message (`_CORE_RE` already aliases `artifact_naming._CORE_RE` updated by `93day-tot39`).
  - Depends on: none
  - Expected outcome: `check_engine` checks and `research_contract` filename, front-matter, and `RSCH-<id>` citation checks accept valid `43bim-tox82` and legacy six-character records while rejecting malformed IDs (`03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII digits/hyphens, and trailing newlines). (Full end-to-end `aw check` across reviews, releases, specs, backlog, and attention also depends on the direct-callee decision in `OQ-01`.)
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/ipd_schema.py` and `agent_workflows/ipd_lint.py` so plan headers, source links, dependencies, carriers, `## Child IPDs` tables, and `CONFIRM <id> REACHED executed` clauses recognize both canonical ID forms via `artifact_core` helpers (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1):
  - `agent_workflows/ipd_schema.py`: switch `classify_source_link` (`From-Backlog` and `From-Spec`), `check_metadata_fields` (`Id`), `_parse_item_dependency_edge` (`executed:<id>`, `exists:<type>:<id>`, `state:<type>:<status>:<id>`), and `CARRIER_ID6_RE` / `parse_carrier_ids` (`- Carrier:`) to `artifact_core.is_valid_artifact_id` / `ARTIFACT_ID_PATTERN` (`re.ASCII` `\A...\Z`), preserving existing compatibility field names and error behavior on invalid tokens.
  - `agent_workflows/ipd_lint.py`: update `ORCH_ROW_GRAMMAR` (`<child-id6>` fragment) to embed `S._core.ARTIFACT_ID_PATTERN` and compile `_ORCH_ROW_RE` with `re.ASCII` so `CONFIRM 43bim-tox82 REACHED executed` matches while invalid or non-ASCII tokens fail; switch `_merge_meta_from_state` (`Id` validation) and `_child_table_ids` (`## Child IPDs` table cell validation) to `artifact_core.is_valid_artifact_id`.
  - Depends on: E-01
  - Expected outcome: `ipd_schema` and `ipd_lint` report conforming on child and orchestrator plans carrying `43bim-tox82` IDs, `Carrier: 43bim-tox82`, `CONFIRM 43bim-tox82 REACHED executed`, and cross-format dependencies (`executed:43bim-tox82` alongside `executed:99mu2h`), while rejecting malformed IDs.
  - Execution state: pending

- [ ] E-03 Update `agent_workflows/runner_shared.py` and `agent_workflows/git_commit_helper.py`, and verify `agent_workflows/completion.py`, so manifest/queue handling, selector dispatch, lane/receipt/log lookups, commit `AW_ITEM_ID6` trailers, and shell tab completion accept and emit both canonical ID forms without breaking six-character compatibility keys such as `target_id6` (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/runner_shared.py`: update `ID6_RE` (re-exported by `oc_runipd` and `agy_runipd`) from `^[a-z0-9]{6}$` to `re.compile(rf"\A{_core.ARTIFACT_ID_PATTERN}\Z", re.ASCII)` (closing the trailing-newline `$` gap); switch `_core.is_valid_id6` call sites (`9440`, `31825`, `58213`) to `_core.is_valid_artifact_id`; replace `resolved.name.split("-")` filename fallbacks in metadata/plan loading (which split `43bim-tox82` across its internal hyphen) with `artifact_core.iter_artifact_ids_in_text` / `artifact_naming.parse_clustered_prefix`; replace hardcoded `len(sel_str) == 6 and sel_str.isalnum()` spec/backlog selector guards with `artifact_core.normalize_artifact_id_lookup(sel_str)` (also normalizing explicit literal selectors in `match_spec_selector` and `announce_run_order`); update `_BOARD_ID6_CTX_RE` (`ARTIFACT_ID_PATTERN` + `(?!\w)` + `re.ASCII`), `_BACKLOG_ID6_FROM_NAME_RE` (`\d{2,3}` + case-sensitive ID validation via `is_valid_artifact_id`), and `_extract_carrier_ids` (`ARTIFACT_ID_PATTERN`); leave non-artifact `YYYYMM` 6-digit archive shard checks (`\d{6}`) untouched.
  - `agent_workflows/git_commit_helper.py`: replace `_ENV_ITEM_ID6_RE` (`^[a-z0-9]{6}$`) in `agent_commit_identity` with `artifact_core.is_valid_artifact_id` so `AW_ITEM_ID6=43bim-tox82` emits `AW-Item: 43bim-tox82` while invalid, uppercase, non-ASCII, and newline-bearing env values are rejected (preserving `git_commit_helper`'s documented boundary of validating env/trailer format without resolving plan paths).
  - `agent_workflows/completion.py`: confirm zero local six-character regexes exist and verify `plan_id6_candidates`, `entity_id6_candidates`, and `complete_query` return and prefix-match `43bim-tox82` and legacy `id6` handles identically (acknowledge unmodified `completion.py` with `--scope-ack` at finalize if no code edit is needed; release ID completion depends on `releases.py`, tracked in `OQ-01`).
  - Depends on: E-02
  - Expected outcome: Runner manifest/queue/selector/log/carrier helpers, `AW_ITEM_ID6` commit trailers, and tab completion handle `43bim-tox82` and legacy six-character IDs cleanly while rejecting malformed or newline-bearing tokens.
  - Execution state: pending

- [ ] E-04 Add behavioral core tests in `tests/test_artifact_id_checks_and_runners.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks per `GUIDING_PRINCIPLES.md` P16) covering spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, and AC-1, AC-2, AC-3:
  - `check_engine` and `research_contract` checks on valid `43bim-tox82` + legacy `id6` records (including `parse_cited_spec_ids` skipping unbroken `43badcab82`, `RSCH-43bim-tox82` citations, research filename parsing, and `validate_frontmatter`) while rejecting `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII digits/hyphens, and trailing newlines.
  - `ipd_schema` (`classify_source_link`, `check_metadata_fields`, `parse_item_dependencies` for `executed:`/`exists:`/`state:`, and `parse_carrier_ids`) and `ipd_lint` on mixed-format child and orchestrator plans (including `CONFIRM 43bim-tox82 REACHED executed`, `## Child IPDs` table rows, and `executed:43bim-tox82` alongside `executed:99mu2h`).
  - `runner_shared` (`ID6_RE`, `validate_manifest`, hyphenated-filename fallback, spec/backlog selector dispatch with canonical and compact `43BIMTOX82`, `_BOARD_ID6_CTX_RE`, `_BACKLOG_ID6_FROM_NAME_RE`, `_extract_carrier_ids`, and `announce_run_order`), `git_commit_helper.agent_commit_identity` (`AW_ITEM_ID6` accept/reject including trailing newline), and `completion.complete_query` for `43bim-tox82` and legacy `id6` targets.
  - Depends on: E-03
  - Expected outcome: All tests in `tests/test_artifact_id_checks_and_runners.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-05 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the modified/new files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest command in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Depends on: E-04
  - Expected outcome: Static checks, leak checks, targeted module tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/research_contract.py` already aliases `_CORE_RE = _naming._CORE_RE` (updated by Order 01 `93day-tot39`); its own six-character checks are `_CITE_RSCH_RE` (`RSCH-<id>`) and `validate_frontmatter` (`is_valid_id6`).
- `agent_workflows/ipd_schema.py` owns `- Carrier:` ID parsing (`CARRIER_ID6_RE`, `parse_carrier_ids`), `From-Backlog`/`From-Spec` (`classify_source_link`), `Id` (`check_metadata_fields`), and string-form `Item-Dependencies` (`_parse_item_dependency_edge`).
- `agent_workflows/ipd_lint.py` owns `ORCH_ROW_GRAMMAR` / `_ORCH_ROW_RE` (`CONFIRM <id> REACHED <status>`), `_merge_meta_from_state`, and `_child_table_ids` (`## Child IPDs`).
- `agent_workflows/check_engine.py` defines local `_ID6_RE`, calls `_core.ID6_RE` directly in staged-meta and gate-ref helpers, and defines `_CITED_SPEC_TOKEN_RE` in `parse_cited_spec_ids`.
- `agent_workflows/runner_shared.py` defines `ID6_RE` (re-exported by `oc_runipd.py` and `agy_runipd.py`), hyphen-splitting fallbacks (`resolved.name.split("-")`), `len(sel_str) == 6` guards, `_BOARD_ID6_CTX_RE`, `_BACKLOG_ID6_FROM_NAME_RE`, and `_extract_carrier_ids`, while `re.fullmatch(r"\d{6}", ...)` guards `YYYYMM` archive shards (not artifact IDs).
- `agent_workflows/git_commit_helper.py` validates `AW_ITEM_ID6` env values via `_ENV_ITEM_ID6_RE` and formats `AW-Item` trailers; it intentionally does not resolve plan IDs.
- `agent_workflows/completion.py` contains zero local six-character regexes and delegates to `artifact_naming`, `artifact_meta`, `selectors`, and `releases`.
- Compatibility wire/state keys (such as `target_id6` in runner records) remain named as-is for backwards compatibility and carry either canonical ID form once dual-format readers ship (spec `76yeh-wib20` R1).

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Six-character assumptions and `$` anchors recur across `check_engine`, `research_contract`, `ipd_schema`, `ipd_lint`, `runner_shared`, and `git_commit_helper` | `check_engine._ID6_RE`/`_CITED_SPEC_TOKEN_RE`, `research_contract._CITE_RSCH_RE`/`validate_frontmatter`, `ipd_schema.CARRIER_ID6_RE`/`_parse_item_dependency_edge`, `ipd_lint.ORCH_ROW_GRAMMAR`, `runner_shared.ID6_RE`/`split("-")`/`len == 6`, and `git_commit_helper._ENV_ITEM_ID6_RE` | Replace every artifact-ID site with `artifact_core` dual-format helpers (`re.ASCII` `\A...\Z`) while leaving non-artifact `YYYYMM` `\d{6}` shard checks untouched |
| `research_contract._CORE_RE` already aliases `artifact_naming._CORE_RE` | `agent_workflows/research_contract.py::_CORE_RE` | Filename core grammar comes from `93day-tot39`; `25gob-ceh80` updates `_CITE_RSCH_RE` and `validate_frontmatter` in `research_contract.py` |
| `completion.py` has zero local six-character regexes | `agent_workflows/completion.py::_id6_of_path`, `plan_id6_candidates`, `entity_id6_candidates` | Verify `completion.py` behaviorally in `E-04` (acknowledge with `--scope-ack` at finalize if unmodified); release ID completion depends on `releases.py` (`OQ-01`) |
| Direct callees and ~20 other modules across `agent_workflows/` still reject `id10` | `review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, read sites in `specs.py`/`backlog.py`/`ipd_authoring.py`, plus ~20 lifecycle/CLI/hook/runner-companion modules | Escalated as blocking `OQ-01` (`F-06`) for human Set-partitioning and right-sizing decision before `25gob-ceh80` approval/execution |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["check_engine & research_contract: dual-format checks, cited specs, RSCH handles, frontmatter"] --> B["ipd_schema & ipd_lint: dual-format headers, deps, carriers, child tables, CONFIRM rows"]
    B --> C["runner_shared, git_commit_helper & completion: dual-format manifest/selectors/fallbacks, AW_ITEM_ID6, completion verification"]
    C --> D["tests/test_artifact_id_checks_and_runners.py: spec 76yeh-wib20 AC-1, AC-2, AC-3 behavioral verification"]
```

1. Replace artifact-ID six-character regexes and checks in `check_engine.py` and `research_contract.py` with `artifact_core` dual-format helpers (`is_valid_artifact_id`, `ARTIFACT_ID_PATTERN`, `iter_artifact_ids_in_text`).
2. Update `ipd_schema.py` (headers, source links, dependencies, `CARRIER_ID6_RE` / `parse_carrier_ids`) and `ipd_lint.py` (`ORCH_ROW_GRAMMAR`, `_ORCH_ROW_RE`, `_merge_meta_from_state`, `_child_table_ids`).
3. Update `runner_shared.py` (`ID6_RE`, hyphen-safe filename fallbacks, `len == 6` selector guards, board/backlog/carrier regexes) and `git_commit_helper.py` (`_ENV_ITEM_ID6_RE`), and verify `completion.py` behaviorally.
4. Add `tests/test_artifact_id_checks_and_runners.py` and validate across static checks, targeted suites, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Core grammar, normalizer, filename parsing, and metadata/selector readers: owned by Order 01 (`93day-tot39`).
  - Carrier: 93day-tot39
- `MNCuVCu-CuVCuMN` allocator, per-repo issuance gate, and mnemonic `<setid>` rules: owned by Order 03 (`57wuc-fon53`).
  - Carrier: 57wuc-fon53
- Opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync: owned by Order 04 (`62tim-vaj20`).
  - Carrier: 62tim-vaj20

## Scope check

- Over-scope: none. No writer switches to issuing `MNCuVCu-CuVCuMN` IDs in this plan.
- Under-scope: REPLAN (`OQ-01` resolved 2026-12-04 as Option 2; finding `F-06` `REPLAN`). Direct callees of `check_engine.py`, `ipd_lint.py`, and `completion.py` (`review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, and read sites in `specs.py`, `backlog.py`, and `ipd_authoring.py`) plus ~19 additional lifecycle, CLI, hook, and runner-companion modules across `agent_workflows/` still enforce six-character `id6` only and are not assigned to any child in Set `artifact-ids`. Per the maintainer's Option 2 decision, `25gob-ceh80` is rejected for replanning: split `25gob-ceh80` into two smaller child plans (checks/research/schema/lint vs. runner_shared/git_commit_helper/completion) and add sibling child plans before `57wuc-fon53` for the ~28 unowned modules (see review record Round 2 breakdown), then supersede `25gob-ceh80`.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_checks_and_runners.py tests/test_check_engine.py tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_runner_shared.py tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py`
- `ruff check` and `ruff format --check` on `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, and `tests/test_artifact_id_checks_and_runners.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 04 (`62tim-vaj20`).

## Open questions

### OQ-01: How should Set `artifact-ids` cover ~28 unowned modules (including direct callees of `check_engine`, `ipd_lint`, and `completion`) and right-size `25gob-ceh80`?

- Blocking: yes
- Status: resolved
- Finding: F-06
- Owner: maintainer
- Resolution or deferral rationale: Static code audit during Round 1 review found that direct runtime callees of `25gob-ceh80`'s modules (`review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, plus read sites in `specs.py`, `backlog.py`, and `ipd_authoring.py`) and ~20 additional consumer modules (`ipd_lifecycle.py`, `plans_index.py`, `plans_archive.py`, `plans_refs.py`, `prompts.py`, `prompts_index.py`, `research_cmd.py`, `research_index.py`, `set_records.py`, `status_set.py`, `meta_cli.py`, `artifact_rename.py`, `cli.py`, `hooks/*`, `doctor.py`, `production_checks.py`, `spec_citations.py`, `work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, `run_dashboard.py`, `run_viewer.py`, `run_analytics_telemetry.py`, `aw_profile.py`, `partition.py`) still call `ID6_RE` / `is_valid_id6` or hardcoded `[0-9a-z]{6}` regexes and are not owned by any child in Set `artifact-ids`. In addition, `25gob-ceh80` currently bundles 63k-line `runner_shared.py` and 13k-line `check_engine.py` with four other modules in three E-items. Recommended answer (strength: medium): keep `25gob-ceh80` scoped to its declared modules (or split it into checks/lint vs. runners/commit), narrow `25gob-ceh80`'s tests to owned paths, and add sibling child plans before `57wuc-fon53` for direct callees and remaining consumer modules (or alternatively decide to widen `artifact_core.is_valid_id6` in `93day-tot39`/spec `76yeh-wib20` and update only the ~10 custom hardcoded regexes). RESOLVED 2026-12-04 by the user via /askme: Option 2 (split 25gob-ceh80 into two smaller plans: checks/lint vs. runners/commit, and add sibling child plans before 57wuc-fon53 for the ~28 unowned consumer modules). No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_check_engine.py` plus test nodes in `tests/test_artifact_id_checks_and_runners.py` proving `check_engine` (declared/staged/review/gate-ref/cited-spec checks, skipping unbroken `43badcab82`) and `research_contract` (`_CITE_RSCH_RE` `RSCH-43bim-tox82`, `parse_name`, and `validate_frontmatter`) accept valid `43bim-tox82` and legacy `id6` records while rejecting `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII tokens, and trailing newlines (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_ipd_schema.py tests/test_ipd_lint.py` plus mixed-format test nodes in `tests/test_artifact_id_checks_and_runners.py` proving `ipd_schema` (`classify_source_link`, `check_metadata_fields`, `parse_item_dependencies` for `executed:`/`exists:`/`state:`, `parse_carrier_ids`) and `ipd_lint` (child and orchestrator plans with `43bim-tox82` IDs, `## Child IPDs` rows, `CONFIRM 43bim-tox82 REACHED executed`, and `executed:43bim-tox82`) lint cleanly and reject malformed IDs (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_runner_shared.py tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py` plus test nodes in `tests/test_artifact_id_checks_and_runners.py` proving `runner_shared` (`ID6_RE`, `validate_manifest`, hyphenated-filename fallback, canonical/compact `43BIMTOX82` selector dispatch, `_BOARD_ID6_CTX_RE`, `_BACKLOG_ID6_FROM_NAME_RE`, `_extract_carrier_ids`, `announce_run_order`), `git_commit_helper.agent_commit_identity` (`AW_ITEM_ID6` accept/reject including trailing newline), and `completion.complete_query` work for both `43bim-tox82` and legacy `id6` targets (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_checks_and_runners.py` showing every test node for `check_engine`, `research_contract`, `ipd_schema`, `ipd_lint`, `runner_shared`, `git_commit_helper`, and `completion` PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2, AC-3), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_checks_and_runners.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, and `tests/test_artifact_id_checks_and_runners.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass over `tests/test_artifact_id_checks_and_runners.py`, `tests/test_check_engine.py`, `tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_runner_shared.py`, `tests/test_git_commit_helper.py`, `tests/test_agent_commit_identity.py`, and `tests/test_completion.py`, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate (REPLAN / NO-GO):** Per the maintainer's 2026-12-04 Option 2 decision on `OQ-01` (finding `F-06` `REPLAN`), do NOT approve or execute `25gob-ceh80` directly as a single 7-module plan. Replace it with the two split child plans (checks/research/schema/lint and runner_shared/git_commit_helper/completion) plus sibling child plans for the ~28 unowned consumer modules before `57wuc-fon53`, update orchestrator `12cub-gaj65`, and supersede `25gob-ceh80`. Any replacement child executes only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:93day-tot39`.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/25gob-ceh80.jsonl`, inspected with `aw show 25gob-ceh80`). Any necessary extra path or omitted declared path (such as `agent_workflows/completion.py` if no code change is required) must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 25gob-ceh80 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 25gob-ceh80 --apply` (never raw `git mv`).

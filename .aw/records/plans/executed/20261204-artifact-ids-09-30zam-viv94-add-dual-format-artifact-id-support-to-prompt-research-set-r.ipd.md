---
id: 30zam-viv94
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/30zam-viv94.jsonl; use `aw show 30zam-viv94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to prompt, research, set-record, status, and meta CLI readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Read, indexing, selector-matching, ID-flag lookup, status-transition, and metadata-repair paths across `agent_workflows/prompts.py`, `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, `agent_workflows/set_records.py`, `agent_workflows/status_set.py`, and `agent_workflows/meta_cli.py` still reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1) via six-character `ID6_RE` / `is_valid_id6` guards, or pass user-supplied ID flags without compact-lookup normalization and newline confinement.

## Scope

Update read, validation, selector, and ID-flag lookup sites in `agent_workflows/prompts.py` (`_existing_id6s` only), `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py` (`_resolved_research_id6` and `_outcome_update_fields` / `run_set_outcome` `--consumed-by` normalization only), `agent_workflows/research_index.py`, `agent_workflows/set_records.py` (`new_walkthrough` target lookup only), `agent_workflows/status_set.py`, and `agent_workflows/meta_cli.py` to use `agent_workflows/artifact_core.py` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_tree_readers.py` (8 work files). EXCLUDES minting in `prompts.py`, `research_cmd.py`, and `set_records.py` (owned by Order 15 `70xom-bav38`), and rename/CLI/hook/diagnostic readers (`46guc-fag89`).

## Goal

Ensure prompt, research, walkthrough/roadmap, `aw set`, and `aw check meta` / `aw meta repair` read, selector, and ID-flag paths handle both `MNCuVCu-CuVCuMN` (`43bim-tox82`, including compact `43BIMTOX82` explicit lookups serialized canonically) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly while preserving strict file-read validation and newline/path confinement (spec `76yeh-wib20` R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, AC-8).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format prompt, research, set-record, status, and meta CLI readers

- [x] E-01 Update read, index, and ID-flag lookup sites in `agent_workflows/prompts.py`, `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, and `agent_workflows/set_records.py` (spec `76yeh-wib20` R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, AC-8):
  - File-read sites (use strict whole-string `is_valid_artifact_id`, NEVER `normalize_artifact_id_lookup`, so non-canonical in-file IDs such as `43BIM-TOX82`, `43bimtox82`, and `43bim-tox82\n` are rejected):
    - `agent_workflows/prompts.py::_existing_id6s`: switch `core.ID6_RE.fullmatch(declared)` to `core.is_valid_artifact_id(declared)` (leave `run_new` minting for `70xom-bav38`).
    - `agent_workflows/prompts_index.py::_scan_prompts_with_states`: switch `_core.is_valid_id6(st.id6)` in the `st is None` fallback branch to `_core.is_valid_artifact_id(st.id6)`.
    - `agent_workflows/research_cmd.py::_resolved_research_id6`: switch `R.is_valid_id6(requested_id)` to `_core.is_valid_artifact_id(requested_id)` (leave `_mint_research_id6`/`_mk` minting for `70xom-bav38`).
    - `agent_workflows/research_index.py::_state_to_frontmatter`: switch `R.is_valid_id6(raw_id)` to `_core.is_valid_artifact_id(raw_id)`.
  - Explicit ID-flag lookup and canonicalization sites (spec `76yeh-wib20` R4.1, R4.2, AC-8):
    - `agent_workflows/research_index.py::query`, `_query_research_db_first`, and `run_find`: normalize an explicit `id6` / `--id` filter via `_core.normalize_artifact_id_lookup(id6)` (falling back to the raw string when normalization returns `None` so malformed tokens such as `"43bim-tox82\n"` still match nothing) before querying SQLite and comparing `e.id6 == id6`, so `aw research find --id 43BIMTOX82` and `research_index.query(entries, id6="43BIMTOX82")` resolve `43bim-tox82`.
    - `agent_workflows/research_cmd.py::_outcome_update_fields` (used by both `plan_set_outcome` preview and `run_set_outcome` `--apply`, plus the `run_set_outcome` dry-run summary line): normalize each token in `consumed_by` via `_core.normalize_artifact_id_lookup(c) or c` so compact/uppercase `--consumed-by 43BIMTOX82` previews and serializes canonically as `43bim-tox82`.
    - `agent_workflows/set_records.py::new_walkthrough`: replace `target = (target_id6 or "").strip()` + `_core.ID6_RE.fullmatch(target)` with `norm = _core.normalize_artifact_id_lookup(target_id6 or "")` (never bare `.strip()`, so trailing newlines like `"43bim-tox82\n"` are refused), reject `norm is None` with rule `walkthrough-new.invalid-target` and a message naming both accepted canonical artifact ID forms (replacing `"expected 6 lowercase base36 characters"`), and bind `target = norm` before checking `meta/{target}.jsonl` and passing `target_id6=target` to `write_walkthrough` so `target_id` is serialized canonically (leave `write_walkthrough`/`promote_question_to_backlog` minting for `70xom-bav38`).
  - Depends on: none
  - Expected outcome: Prompt scanning, research indexing/resolution/`--id` find, research `--consumed-by` canonicalization, and walkthrough `--target` lookup accept canonical `43bim-tox82` (plus compact `43BIMTOX82` at explicit ID-flag boundaries) and legacy `id6` records while rejecting malformed, non-canonical in-file, path-traversal, and newline-bearing IDs.
  - Execution state: performed

- [x] E-02 Update selector, ID-flag, and metadata-repair ID matching in `agent_workflows/status_set.py` and `agent_workflows/meta_cli.py` (spec `76yeh-wib20` R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, AC-8):
  - `agent_workflows/status_set.py::match_selector`: trim only ASCII horizontal whitespace (`tok = selector.strip(" \t")`) and return `[]` if `"\n" in tok or "\r" in tok` (preventing newline-bearing inputs like `"43bim-tox82\n"` from matching either the fast path or `_sel.resolve`); on the fast path, compute `norm_id = _core.normalize_artifact_id_lookup(selector)` and, when `norm_id is not None`, match `[r for r in cands if r.id6 == norm_id]` while preserving BOTH independent `scoped_type` type-narrowing guards (`cands` fast-path filter and `record_types` resolver filter) and passing the unmutated `tok` unchanged to `set_matches` and `_sel.resolve` when `norm_id is None` or `id6_matches` is empty.
  - `agent_workflows/status_set.py::_prepare_status_change`: switch `_core.ID6_RE.fullmatch(rec.id6)` to strict `_core.is_valid_artifact_id(rec.id6)` (never `normalize_artifact_id_lookup`, since `rec.id6` comes from a loaded record).
  - `agent_workflows/status_set.py::run_set_command` and status-change event construction: normalize explicit non-sentinel ID flags (`--from-backlog` when not `"-"`, `--from-spec` when not `"-"`, and `--blocks-release` when not in `("-", "next")`) via `_core.normalize_artifact_id_lookup(val) or val` before pre-write resolution (`backlog.existing_backlog_ids`, `check_engine.known_spec_ids`) and event serialization so compact/uppercase `43BIMTOX82` resolves and serializes canonically as `43bim-tox82` while malformed values still fail existing refusals.
  - `agent_workflows/meta_cli.py::resolve_selector`: preserve `raw_ref = str(ref)`, trim only ASCII horizontal whitespace (`tok = raw_ref.strip(" \t")`), and return `[]` if `not tok or "\n" in tok or "\r" in tok`; compute `norm = _core.normalize_artifact_id_lookup(raw_ref)` and, when `norm is not None` and `_meta.resolve(norm, project_context=ctx)` resolves, return `[norm]` (canonical lowercase hyphenated form); otherwise fall through with unmutated `tok` to path, `by_set`, `by_status`, and filename substring resolution so uppercase 6-letter status/set tokens (such as `"PARKED"`) and non-ID tokens still resolve while unknown tokens (such as `"zzzzzz"`) still return `[]`.
  - `agent_workflows/meta_cli.py::meta_repair`: pass `raw = str(id6 or "")` directly to `norm = _core.normalize_artifact_id_lookup(raw)` (never bare `.strip()`, so `"43bim-tox82\n"` is refused); when `norm is None`, return exit 2 with rule `invalid-id6` and summary prefix `"invalid id6 ..."` reworded to name both accepted artifact ID forms (replacing `"expected 6 lowercase base36 characters"`) before touching the filesystem; when `norm` is valid, rebind `tok = norm` before constructing `meta/{tok}.jsonl`, journal paths, `_meta.resolve(tok, ...)`, `_meta.repair(tok, ...)`, and `data["id6"]`.
  - Depends on: E-01
  - Expected outcome: `aw set` (selectors and `--from-backlog`/`--from-spec`/`--blocks-release`), `aw show` (`resolve_selector`), and `aw check meta` / `aw meta repair` accept canonical `43bim-tox82`, compact `43BIMTOX82`, horizontal-space-padded ` 43bim-tox82\t`, and legacy `id6` selectors while rejecting newline-bearing, misplaced-hyphen, and path-traversal inputs and preserving type-narrowing and non-ID fallthrough.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_tree_readers.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) exercising `43bim-tox82`, compact `43BIMTOX82`, legacy `id6`, and malformed-ID rejections across the seven updated modules (spec `76yeh-wib20` R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, AC-8). Build fixtures in `tmp_path` record trees (and a `tmp_path` git repository where needed); cover at minimum:
  - `prompts._existing_id6s`: collects `43bim-tox82` from both clustered filename and leading `<!-- aw-prompt: ... Id: 43bim-tox82 ... -->` comment, and ignores non-canonical `43BIM-TOX82`, `43bimtox82`, and `03bim-tox82` in a prompt comment.
  - `prompts_index._scan_prompts_with_states` and `scan_prompts`: returns `id6 == "43bim-tox82"` on both normal indexed prompts and the `st is None` text-fallback branch (reached via an unindexed prompt or empty cached-state map), and yields `id6 is None` for non-canonical `43BIM-TOX82` in the fallback branch.
  - `research_cmd._resolved_research_id6`, `plan_set_outcome`, and `run_set_outcome`: returns `"43bim-tox82"` from both a parsed research filename and the fallback `requested_id` argument, returns `None` for fallback `43BIM-TOX82` / `43bimtox82` / `"43bim-tox82\n"`, and canonicalizes compact `--consumed-by 43BIMTOX82` to `["43bim-tox82"]` on both preview and `--apply`.
  - `research_index._state_to_frontmatter`, `query`, and `run_find`: preserves valid `43bim-tox82` in `_state_to_frontmatter` (and passes invalid `43BIM-TOX82` through as raw invalid id for downstream rejection); `research_index.query(..., id6="43BIMTOX82")` and `aw research find --id 43BIMTOX82` return the `43bim-tox82` doc while `--id "43bim-tox82\n"` matches nothing.
  - `set_records.new_walkthrough`: succeeds for `--target 43bim-tox82` and compact `--target 43BIMTOX82` (writing canonical `target_id == "43bim-tox82"` in the log and `CommandResult.data`), and refuses `"43bim-tox82\n"`, `"03bim-tox82"`, `"43lim-tox82"`, `"43bi-mtox82"`, and `"../43bim-tox82"` with exit 2 and rule `walkthrough-new.invalid-target` before touching disk.
  - `status_set.match_selector`, `_prepare_status_change`, and `run_set_command`: resolves `43bim-tox82`, `43BIMTOX82`, and `" 43bim-tox82\t"` while preserving both fast-path and resolver `scoped_type` type guards (a plans-scoped lookup for a backlog `43bim-tox82` returns `[]`), rejects `"43bim-tox82\n"` (returns `[]`), passes unmutated non-ID token `"43bim-tox8"` through to `setid`/resolver, loads HEAD state in `_prepare_status_change` for a `43bim-tox82` plan (and skips HEAD id lookup for non-canonical `43BIM-TOX82`), and canonicalizes compact `43BIMTOX82` supplied to `--from-backlog`, `--from-spec`, and `--blocks-release` to `43bim-tox82`.
  - `meta_cli.resolve_selector`, `check_meta`, and `meta_repair`: `resolve_selector` returns `["43bim-tox82"]` for `43bim-tox82`, `43BIMTOX82`, and `" 43bim-tox82\t"`, returns `[]` for `"43bim-tox82\n"` and unknown `"zzzzzz"`, and still resolves uppercase status/set tokens (e.g. `"PARKED"`) and non-ID tokens via fallthrough; `check_meta` passes on a clean `43bim-tox82` record; `meta_repair` previews/repairs `meta/43bim-tox82.jsonl` when invoked with `43bim-tox82` or compact `43BIMTOX82` (returning canonical `data["id6"] == "43bim-tox82"`), and refuses `"43bim-tox82\n"`, `"43bi-mtox82"`, `"43bim--tox82"`, and `"../43bim-tox82"` with exit 2 and rule `invalid-id6`.
  - Each module also keeps one passing legacy-`id6` case, proving the change is additive (spec `76yeh-wib20` R5.2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_tree_readers.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-8).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted prompt/research/walkthrough/status/meta tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `prompts.py`, `research_cmd.py`, and `set_records.py` separate read/index paths (updated here) from minting paths (updated in Order 15 `70xom-bav38`).
- `prompts.py` imports `artifact_core as core`; `prompts_index.py`, `research_cmd.py`, `research_index.py`, `set_records.py`, `status_set.py`, and `meta_cli.py` all import `artifact_core as _core`.
- File-read and loaded-record sites (`prompts._existing_id6s`, `prompts_index._scan_prompts_with_states`, `research_cmd._resolved_research_id6`, `research_index._state_to_frontmatter`, `status_set._prepare_status_change`) must use strict whole-string `is_valid_artifact_id` so non-canonical stored values are never silently folded.
- Explicit user lookup and ID-flag boundaries (`status_set.match_selector`, `status_set` `--from-backlog`/`--from-spec`/`--blocks-release`, `meta_cli.resolve_selector`/`meta_repair`, `set_records.new_walkthrough --target`, `research_index.query`/`run_find --id`, `research_cmd._outcome_update_fields` / `run_set_outcome --consumed-by`) must normalize compact/uppercase spellings (`43BIMTOX82` -> `43bim-tox82`) via `normalize_artifact_id_lookup` without stripping `\n`/`\r`, and serialize canonical lowercase hyphenated IDs (spec `76yeh-wib20` R4.1, R4.2, AC-8).
- `status_set.match_selector` enforces type safety through two independent, non-redundant narrowing sites (the fast-path `cands` filter and the resolver `record_types` filter, IPD `81kin-puf33`); both must remain intact.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Seven prompt/research/set-record/status/meta modules reject current-format (`MNCuVCu-CuVCuMN`) IDs on read, selector, and ID-flag lookup | `agent_workflows/prompts.py::_existing_id6s`, `agent_workflows/prompts_index.py::_scan_prompts_with_states`, `agent_workflows/research_cmd.py::_resolved_research_id6`, `agent_workflows/research_index.py::_state_to_frontmatter`, `agent_workflows/set_records.py::new_walkthrough`, `agent_workflows/status_set.py::match_selector`, `agent_workflows/meta_cli.py::resolve_selector`, `agent_workflows/meta_cli.py::meta_repair` | Switch file-read sites to strict `is_valid_artifact_id` and explicit selector/ID-flag boundaries to newline-safe `normalize_artifact_id_lookup` with canonical serialization while preserving minting for `70xom-bav38` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["prompts, prompts_index, research_cmd, research_index, set_records: strict file reads and ID-flag normalization"] --> B["status_set & meta_cli: newline-safe selector/flag normalization and repair"]
    B --> C["tests/test_artifact_id_tree_readers.py: mixed-format behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Switch six-character file-read guards in `prompts.py`, `prompts_index.py`, `research_cmd.py`, and `research_index.py` to strict `is_valid_artifact_id`, and add compact/uppercase ID-flag normalization and canonical serialization to `research_index` (`--id`), `research_cmd._outcome_update_fields` / `run_set_outcome` (`--consumed-by`), and `set_records.new_walkthrough` (`--target`).
2. Update `status_set.py` (`match_selector`, `_prepare_status_change`, and `--from-backlog`/`--from-spec`/`--blocks-release`) and `meta_cli.py` (`resolve_selector` and `meta_repair`) for newline-safe dual-format lookup, canonical serialization, and updated refusal text.
3. Add `tests/test_artifact_id_tree_readers.py` and run static, leak, targeted regression, and core-suite validation.

## Deferred / out of scope (with reason)

- Rename/CLI read sites, pre-commit hooks, and doctor/production checks: owned by Order 10 (`46guc-fag89`).
  - Carrier: 46guc-fag89
- Prompt, research, and set-record minting: owned by Order 15 (`70xom-bav38`).
  - Carrier: 70xom-bav38

## Scope check

- Over-scope: none. Bounded to 8 work files (7 production modules + 1 test file); issuance remains legacy `id6`.
- Under-scope: none. Every `ID6_RE` / `is_valid_id6` read site and explicit ID selector/flag lookup site across these seven modules is covered (re-derive at execution with `rg -n "is_valid_id6|ID6_RE|\[0-9a-z\]\{6\}"` across the 7 modules, which must then report no read/lookup match).

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_tree_readers.py tests/test_prompts_new.py tests/test_prompts_index.py tests/test_research_cmd_create.py tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_reviews_record_walkthrough_new.py tests/test_walkthrough_id6.py tests/test_status_set.py tests/test_cli_show.py tests/test_check_meta.py tests/test_meta_repair_cli.py`
- `ruff check` and `ruff format --check` on `agent_workflows/prompts.py`, `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, `agent_workflows/set_records.py`, `agent_workflows/status_set.py`, `agent_workflows/meta_cli.py`, and `tests/test_artifact_id_tree_readers.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_prompts_new.py tests/test_prompts_index.py tests/test_research_cmd_create.py tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_reviews_record_walkthrough_new.py tests/test_walkthrough_id6.py` plus test nodes in `tests/test_artifact_id_tree_readers.py` proving `prompts._existing_id6s`, `prompts_index._scan_prompts_with_states` (including the `st is None` fallback branch), `research_cmd._resolved_research_id6` / `_outcome_update_fields` / `run_set_outcome`, `research_index._state_to_frontmatter` / `query` / `run_find --id`, and `set_records.new_walkthrough --target` accept `43bim-tox82` (and compact `43BIMTOX82` at explicit ID-flag boundaries, serialized canonically) and legacy `id6` while rejecting malformed, non-canonical in-file, path-traversal, and newline-bearing IDs (spec `76yeh-wib20` R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, AC-8).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_prompts_new.py tests/test_prompts_index.py tests/test_research_cmd_create.py tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_reviews_record_walkthrough_new.py tests/test_walkthrough_id6.py:
    128 passed in 7.66s (0 unlisted slow tests)

    python3 -m pytest -vv tests/test_artifact_id_tree_readers.py (E-01 nodes):
    PASSED tests/test_artifact_id_tree_readers.py::test_prompts_existing_id6s_accepts_canonical_id10_and_legacy_id6_rejects_malformed
    PASSED tests/test_artifact_id_tree_readers.py::test_prompts_index_scan_normal_and_fallback_branches
    PASSED tests/test_artifact_id_tree_readers.py::test_research_cmd_resolved_id6_dual_format_and_strict_fallback
    PASSED tests/test_artifact_id_tree_readers.py::test_research_cmd_set_outcome_canonicalizes_consumed_by_preview_and_apply
    PASSED tests/test_artifact_id_tree_readers.py::test_research_index_state_to_frontmatter_strict_validation
    PASSED tests/test_artifact_id_tree_readers.py::test_research_index_query_and_run_find_compact_lookup_and_newline_rejection
    PASSED tests/test_artifact_id_tree_readers.py::test_set_records_new_walkthrough_dual_format_and_refusals
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_status_set.py tests/test_cli_show.py tests/test_check_meta.py tests/test_meta_repair_cli.py` plus test nodes in `tests/test_artifact_id_tree_readers.py` proving `status_set` (`match_selector` with both `scoped_type` guards intact, `_prepare_status_change`, and `--from-backlog`/`--from-spec`/`--blocks-release` canonicalization) and `meta_cli` (`resolve_selector` with uppercase status/set fallthrough, `check_meta`, and `meta_repair` rebinding canonical `tok`) accept canonical `43bim-tox82`, compact `43BIMTOX82`, horizontal-space-padded ` 43bim-tox82\t`, and legacy `id6` while rejecting `"43bim-tox82\n"`, misplaced/extra hyphens, and path-traversal selectors (spec `76yeh-wib20` R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, AC-8).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_status_set.py tests/test_cli_show.py tests/test_check_meta.py tests/test_meta_repair_cli.py:
    150 passed in 6.33s (0 unlisted slow tests)

    python3 -m pytest -vv tests/test_artifact_id_tree_readers.py (E-02 nodes):
    PASSED tests/test_artifact_id_tree_readers.py::test_status_set_match_selector_dual_format_type_guards_and_fallthrough
    PASSED tests/test_artifact_id_tree_readers.py::test_status_set_prepare_status_change_loads_head_state_for_canonical_only
    PASSED tests/test_artifact_id_tree_readers.py::test_status_set_run_set_command_canonicalizes_id_flags
    PASSED tests/test_artifact_id_tree_readers.py::test_meta_cli_resolve_selector_check_meta_and_meta_repair
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_tree_readers.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2, AC-8), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_tree_readers.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_tree_readers.py:
    [gw3] [  9%] PASSED tests/test_artifact_id_tree_readers.py::test_research_cmd_resolved_id6_dual_format_and_strict_fallback
    [gw3] [ 18%] PASSED tests/test_artifact_id_tree_readers.py::test_research_index_state_to_frontmatter_strict_validation
    [gw4] [ 27%] PASSED tests/test_artifact_id_tree_readers.py::test_prompts_index_scan_normal_and_fallback_branches
    [gw0] [ 36%] PASSED tests/test_artifact_id_tree_readers.py::test_research_index_query_and_run_find_compact_lookup_and_newline_rejection
    [gw5] [ 45%] PASSED tests/test_artifact_id_tree_readers.py::test_status_set_match_selector_dual_format_type_guards_and_fallthrough
    [gw2] [ 54%] PASSED tests/test_artifact_id_tree_readers.py::test_status_set_prepare_status_change_loads_head_state_for_canonical_only
    [gw1] [ 63%] PASSED tests/test_artifact_id_tree_readers.py::test_meta_cli_resolve_selector_check_meta_and_meta_repair
    [gw1] [ 72%] PASSED tests/test_artifact_id_tree_readers.py::test_prompts_existing_id6s_accepts_canonical_id10_and_legacy_id6_rejects_malformed
    [gw4] [ 81%] PASSED tests/test_artifact_id_tree_readers.py::test_status_set_run_set_command_canonicalizes_id_flags
    [gw5] [ 90%] PASSED tests/test_artifact_id_tree_readers.py::test_set_records_new_walkthrough_dual_format_and_refusals
    [gw2] [100%] PASSED tests/test_artifact_id_tree_readers.py::test_research_cmd_set_outcome_canonicalizes_consumed_by_preview_and_apply
    11 passed in 1.78s (0 failed, 0 unlisted slow tests; pytestmark = pytest.mark.core)

    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_tree_readers.py -> exit=1 (0 matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-8).
  - Observed evidence:
    ```text
    rg -n "is_valid_id6|ID6_RE|\[0-9a-z\]\{6\}" agent_workflows/prompts.py agent_workflows/prompts_index.py agent_workflows/research_cmd.py agent_workflows/research_index.py agent_workflows/set_records.py agent_workflows/status_set.py agent_workflows/meta_cli.py -> 0 matches
    pre-commit run ruff --files <8 work files> -> ruff: Passed
    pre-commit run ruff-format --files <8 work files> -> ruff-format: Passed
    ruff check --isolated --select E4,E7,E9,F <8 work files> -> All checks passed!
    ruff check tests/test_artifact_id_tree_readers.py -> All checks passed!
    ruff format --check tests/test_artifact_id_tree_readers.py -> 1 file already formatted
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11335 files checked.
    python3 -m pytest -v tests/test_artifact_id_tree_readers.py tests/test_prompts_new.py tests/test_prompts_index.py tests/test_research_cmd_create.py tests/test_research_index.py tests/test_research_index_name_fm_mismatch.py tests/test_reviews_record_walkthrough_new.py tests/test_walkthrough_id6.py tests/test_status_set.py tests/test_cli_show.py tests/test_check_meta.py tests/test_meta_repair_cli.py -> 289 passed in 12.45s
    aw suite (core tier, bare pytest equivalent) -> 3771 passed, 1 skipped, 11 warnings in 73.97s (0:01:13)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:66bit-yoh27` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/30zam-viv94.jsonl`, inspected with `aw show 30zam-viv94`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 30zam-viv94 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 30zam-viv94 --apply` (never raw `git mv`).

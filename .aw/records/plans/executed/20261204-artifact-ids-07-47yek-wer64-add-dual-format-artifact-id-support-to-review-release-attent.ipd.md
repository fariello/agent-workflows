---
id: 47yek-wer64
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/47yek-wer64.jsonl; use `aw show 47yek-wer64`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to review, release, attention, plan, and citation callees

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Seven modules (`review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, and `spec_citations.py`), which `check_engine`, `ipd_lint`, `attention`, and `completion` call directly or which back `aw attention` itself, still enforce six-character `ID6_RE` / `is_valid_id6` or hardcoded `[0-9a-z]{6}` checks that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Update read and validation sites in `agent_workflows/review_findings.py`, `agent_workflows/reviews.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/releases.py` (read sites only; minting at `_create_release_preview` is owned by Order 15 `70xom-bav38`), `agent_workflows/attention.py`, `agent_workflows/plans.py`, and `agent_workflows/spec_citations.py` to use `artifact_core` dual-format helpers from `93day-tot39`, with behavioral core tests in `tests/test_artifact_id_callees.py` (8 work files). EXCLUDES spec/backlog/lifecycle readers (`66bit-yoh27`), remaining tree/hook/diagnostic readers (`30zam-viv94`, `46guc-fag89`), and release minting (`70xom-bav38`).

## Goal

Ensure review lookup/recording, plan-set dependency parsing, release reading/outcome resolution, `aw attention` scanning, plan companion lookup, and code-to-spec citation checks accept both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs without regressions (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format direct callees

- [x] E-01 Update `agent_workflows/review_findings.py`, `agent_workflows/reviews.py`, `agent_workflows/ipd_set_plan.py`, and `agent_workflows/plans.py` to accept both canonical artifact ID forms via `artifact_core.is_valid_artifact_id`, normalizing explicit lookup inputs with `artifact_core.normalize_artifact_id_lookup` (spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/review_findings.py`: replace `_core.ID6_RE.fullmatch` in `_cached_subject_review_files` (lines 948, 963) and `_cached_gate_review_in_reviews_table` (line 1181) with `_core.is_valid_artifact_id`.
  - `agent_workflows/reviews.py`: in `_resolve_selector_paths` (line 230), normalize the selector token with `artifact_core.normalize_artifact_id_lookup` and, when it returns a canonical ID, pass that canonical ID to `review_findings._cached_subject_review_files` (so compact `43BIMTOX82` resolves); pass the unmodified token to the `selectors.resolve_selectors` fallback. In `record_review` (line 655), the `subject` argument of `aw reviews record` is an explicit ID argument (spec `76yeh-wib20` R4.1): normalize it with `normalize_artifact_id_lookup`, refuse when the result is `None`, and use only the canonical result for `meta/<id>.jsonl` and the recorded event. Keep the refusal rule id `reviews-record.invalid-id6` unchanged, and change its message text from "expected 6 lowercase base36 characters" to name both accepted forms (for example `43bim-tox82` or a legacy six-character id6).
  - `agent_workflows/ipd_set_plan.py`: replace `_core.is_valid_id6` in `_dep_tokens` (line 315) with `_core.is_valid_artifact_id`. The Order-range branch above it (`if "-" in tok`) already falls through for `43bim-tox82` because neither half is all digits; keep that behavior so a bare sibling `43bim-tox82` maps to its Order and is never read as a range.
  - `agent_workflows/plans.py`: replace `_core.is_valid_id6` in `_resolve_companion_state` (line 145) with `_core.is_valid_artifact_id`.
  - Depends on: none
  - Expected outcome: Review queries, `aw reviews record`, plan-set dependency graphs, and plan companion lookups resolve `43bim-tox82` and legacy six-character IDs identically while rejecting malformed IDs.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/releases.py` (read sites only), `agent_workflows/attention.py`, and `agent_workflows/spec_citations.py` to accept both canonical artifact ID forms (spec `76yeh-wib20` R1, R4.1, R4.2, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/releases.py`: switch `_read_release_fields` (line 72), `_release_fields_from_state` (line 163), `_read_release_state` (line 224), `_read_artifact_state_for_path` (line 312), `resolve_release_outcome` (line 592, replacing `ID6_RE.match` with `is_valid_artifact_id` and NOT normalizing: its input is a stored `Blocks-Release` typed reference, which spec `76yeh-wib20` R4.2 requires in canonical form, so a non-canonical stored value such as `43BIMTOX82` must stay unresolved and remain reportable by `aw check`), and `_declared_blocks_release` (line 919) to `artifact_core.is_valid_artifact_id` (leaving `_create_release_preview` minting for `70xom-bav38`).
  - `agent_workflows/attention.py`: in `_scan_db_first` (line 1302), the token is an explicit `aw attention` selector (spec `76yeh-wib20` R4.1), so replace `core.ID6_RE.fullmatch(tok_low)` with `core.normalize_artifact_id_lookup(tok)` and add the canonical result (not `tok_low`) to `matched_ids` when it is not `None`. Switch `_extract_dependency_id6s` (its nested `_add` at line 4470 and its gate-ref check at line 4480), and `_run_with_scan_once` (lines 7520, 7574) from `core.ID6_RE.fullmatch` / `core.is_valid_id6` to `core.is_valid_artifact_id`; replace the `_ID6_IN_NAME_RE = re.compile(r"-([0-9a-z]{6})-")` (line 4402) search on a gate ref by first reading the ID from the ref's basename with `artifact_naming.identity_parts` (the one filename-grammar reader, which `93day-tot39` makes dual-format; `attention._extract_identity_parts` already uses it per the "no private grammar" ruling), and fall back to `re.compile(rf"-({core.ARTIFACT_ID_PATTERN})-", re.ASCII)` only when the basename is not a clustered name, so `43bim-tox82` is never truncated at its internal hyphen.
  - `agent_workflows/spec_citations.py`: in `stale_spec_anchors`, replace `core.is_valid_id6(raw_id)` (line 220) with `artifact_core.is_valid_artifact_id`, and replace every `_ID6_RE.findall(...)` call (lines 267, 307, 319, 338, 343, 350) with `artifact_core.iter_artifact_ids_in_text(...)`; then remove the local `_ID6_RE = re.compile(r"\b([a-z0-9]{6})\b")` (line 67). In `_find_anchors_on_line`, wrap each interpolated spec ID in `re.escape` so the regex is built from the ID as literal text whatever its form. Result: code, docstring, and comment references to `43bim-tox82` specs are tracked, and unbroken 10-character hex strings are not matched as current-format IDs.
  - Depends on: E-01
  - Expected outcome: `aw attention`, release resolution, and spec-citation staleness checks handle mixed-format `43bim-tox82` and `id6` repositories cleanly.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_callees.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering mixed-format `43bim-tox82` and legacy `id6` records across `review_findings`, `reviews`, `ipd_set_plan`, `releases` (reads and `resolve_release_outcome`), `attention` (DB-first scan, dependency extraction, filename ID extraction), `plans`, and `spec_citations.stale_spec_anchors`. Cover these distinct cases:
  - `attention._scan_db_first` adds the canonical `43bim-tox82` to its matched IDs for a `43BIMTOX82` selector token.
  - Validation sites that read stored IDs (`review_findings`, `ipd_set_plan._dep_tokens`, `releases` reads and `resolve_release_outcome`, `attention._extract_dependency_id6s` and `_run_with_scan_once`, `plans._resolve_companion_state`, `spec_citations`) reject `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, `43bimtox82`, and `43bim-tox82\n`.
  - Explicit lookup sites (`reviews._resolve_selector_paths` and `reviews.record_review`) accept `43BIMTOX82` and `43BIM-TOX82` after normalization to `43bim-tox82`, write or read only `meta/43bim-tox82.jsonl`, and refuse `03bim-tox82`, `43lim-tox82`, and `43bim-tox82\n` with rule `reviews-record.invalid-id6` and the updated message.
  - `ipd_set_plan._dep_tokens` maps a bare sibling `43bim-tox82` to its Order and does not treat it as an Order range.
  - `attention` extracts the whole `43bim-tox82` from a hyphenated clustered filename in a gate ref.
  - `spec_citations.stale_spec_anchors` reports a stale anchor citing a `43bim-tox82` spec and ignores the unbroken hex string `43badcab82`.
  - (spec `76yeh-wib20` R1, R4.1, R4.2, R4.3, R5.1-R5.3, AC-1, AC-2)
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_callees.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted callee tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/attention.py::_ID6_IN_NAME_RE` matches `-([0-9a-z]{6})-`, which splits hyphenated `MNCuVCu-CuVCuMN` IDs; reading the basename with `artifact_naming.identity_parts`, with an `ARTIFACT_ID_PATTERN` (`re.ASCII`) fallback, preserves the full `43bim-tox82` token.
- Explicit lookup inputs (spec `76yeh-wib20` R4.1) are normalized with `normalize_artifact_id_lookup`: the `aw reviews record` subject, review selectors, and `aw attention` selector tokens. Stored values (mirror IDs, `Blocks-Release`, `Item-Dependencies`, gate refs, cited spec IDs) are validated with `is_valid_artifact_id` and never normalized, because spec `76yeh-wib20` R4.2 requires them in canonical form.
- `agent_workflows/releases.py` owns both read paths (updated here) and `_create_release_preview` minting (deferred to Order 15 `70xom-bav38` once the allocator lands in Order 13 `77wuy-hek50`).
- `agent_workflows/spec_citations.py` extracts spec IDs from Python docstrings and comments via `_ID6_RE`; switching to `artifact_core.iter_artifact_ids_in_text` avoids matching 10-character hex hashes.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Seven direct check/attention/review/release callees enforce six-character `id6` only | `review_findings._cached_subject_review_files`, `reviews._resolve_selector_paths`, `ipd_set_plan._dep_tokens`, `releases._read_release_fields`, `attention._ID6_IN_NAME_RE`, `plans._resolve_companion_state`, `spec_citations.stale_spec_anchors` | Update all seven modules to consume `artifact_core` dual-format helpers from `93day-tot39` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["review_findings, reviews, ipd_set_plan, plans: switch ID6 checks to is_valid_artifact_id"] --> B["releases reads, attention, spec_citations: dual-format readers and extractors"]
    B --> C["tests/test_artifact_id_callees.py: mixed-format behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Switch six-character guards in `review_findings.py`, `reviews.py`, `ipd_set_plan.py`, and `plans.py` to `artifact_core` dual-format helpers.
2. Update `releases.py` read sites, `attention.py` scan/filename/dependency checks, and `spec_citations.py` anchor extraction.
3. Add `tests/test_artifact_id_callees.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Spec, backlog, authoring, lifecycle, and plan-index read sites: owned by Order 08 (`66bit-yoh27`).
  - Carrier: 66bit-yoh27
- Release ID minting (`releases.py::_create_release_preview`): owned by Order 15 (`70xom-bav38`).
  - Carrier: 70xom-bav38

## Scope check

- Over-scope: none. Bounded to 8 work files (7 production modules + 1 test file); no minting behavior changes.
- Under-scope: none. All seven direct callee modules are covered in full on their read/validation paths.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_callees.py tests/test_attention.py tests/test_releases.py tests/test_readers_review_modules.py tests/test_ipd_set_plan.py tests/test_spec_citation_anchors.py tests/test_reviews_record_walkthrough_new.py tests/test_review_findings_gate.py` (the last four are existing regression suites for `ipd_set_plan`, `spec_citations`, `reviews.record_review`, and `review_findings`; `tests/test_ipd_set_plan.py` and `tests/test_spec_citation_anchors.py` carry no `core` marker, so bare `python3 -m pytest` does not run them)
- `ruff check` and `ruff format --check` on `agent_workflows/review_findings.py`, `agent_workflows/reviews.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/releases.py`, `agent_workflows/attention.py`, `agent_workflows/plans.py`, `agent_workflows/spec_citations.py`, and `tests/test_artifact_id_callees.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- No spec edit in this plan. Spec `76yeh-wib20` already states the behavior implemented here (R1, R4.1-R4.3, R5.1-R5.3). Standing-spec and `aw migrate artifact-ids` help updates are owned by Order 16 (`79soz-mad25`).
- The one user-visible text change is the `reviews-record.invalid-id6` refusal message in `agent_workflows/reviews.py::record_review`, updated in E-01. The `aw reviews record` argument help in `agent_workflows/cli.py` ("The id6 of the reviewed plan or spec") stays unchanged: `id6` remains the compatibility name for the identifier field (spec `76yeh-wib20` R1), and `cli.py` is outside this plan's `scope_paths`.

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing test nodes from `tests/test_artifact_id_callees.py` proving `review_findings`, `reviews` (compact `43BIMTOX82` selector lookup, and `record_review` writing only `meta/43bim-tox82.jsonl` for a compact subject and refusing a malformed one with the updated message), `ipd_set_plan._dep_tokens` (bare sibling `43bim-tox82` mapped to its Order), and `plans._resolve_companion_state` accept `43bim-tox82` and legacy `id6` while rejecting malformed stored IDs; plus the passing summary lines of `tests/test_readers_review_modules.py`, `tests/test_ipd_set_plan.py`, `tests/test_reviews_record_walkthrough_new.py`, and `tests/test_review_findings_gate.py` (spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_callees.py (E-01 nodes):
    PASSED tests/test_artifact_id_callees.py::test_review_findings_cached_subject_files_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_review_findings_cached_gate_review_table_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_reviews_resolve_selector_paths_normalizes_lookup_and_preserves_fallback
    PASSED tests/test_artifact_id_callees.py::test_reviews_record_review_normalizes_subject_writes_canonical_log_and_refuses_bad_ids
    PASSED tests/test_artifact_id_callees.py::test_ipd_set_plan_dep_tokens_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_plans_resolve_companion_state_dual_format_and_rejects_malformed

    python3 -m pytest -v tests/test_readers_review_modules.py tests/test_ipd_set_plan.py tests/test_reviews_record_walkthrough_new.py tests/test_review_findings_gate.py:
    97 passed in 3.51s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_attention.py tests/test_releases.py tests/test_spec_citation_anchors.py` plus test nodes in `tests/test_artifact_id_callees.py` proving `releases` reads and `resolve_release_outcome` (resolves stored `43bim-tox82`, leaves stored `43BIMTOX82` unresolved), `attention` (`_scan_db_first` with a compact `43BIMTOX82` selector, the replaced `_ID6_IN_NAME_RE` filename extraction, `_extract_dependency_id6s`), and `spec_citations.stale_spec_anchors` (stale `43bim-tox82` anchor reported, `43badcab82` ignored) handle `43bim-tox82` and legacy `id6` (spec `76yeh-wib20` R1, R4.2, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_attention.py tests/test_releases.py tests/test_spec_citation_anchors.py:
    126 passed in 5.41s

    python3 -m pytest -vv tests/test_artifact_id_callees.py (E-02 nodes):
    PASSED tests/test_artifact_id_callees.py::test_releases_readers_and_resolve_release_outcome_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_attention_scan_db_first_normalizes_compact_selector_to_canonical_id
    PASSED tests/test_artifact_id_callees.py::test_attention_extract_dependency_id6s_dual_format_and_clustered_gate_ref
    PASSED tests/test_artifact_id_callees.py::test_attention_run_with_scan_once_passes_dual_format_ids_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_spec_citations_stale_spec_anchors_dual_format_and_ignores_hex
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_callees.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_callees.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_callees.py:
    PASSED tests/test_artifact_id_callees.py::test_plans_resolve_companion_state_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_attention_scan_db_first_normalizes_compact_selector_to_canonical_id
    PASSED tests/test_artifact_id_callees.py::test_review_findings_cached_subject_files_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_reviews_record_review_normalizes_subject_writes_canonical_log_and_refuses_bad_ids
    PASSED tests/test_artifact_id_callees.py::test_ipd_set_plan_dep_tokens_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_spec_citations_stale_spec_anchors_dual_format_and_ignores_hex
    PASSED tests/test_artifact_id_callees.py::test_reviews_resolve_selector_paths_normalizes_lookup_and_preserves_fallback
    PASSED tests/test_artifact_id_callees.py::test_attention_run_with_scan_once_passes_dual_format_ids_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_review_findings_cached_gate_review_table_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_releases_readers_and_resolve_release_outcome_dual_format_and_rejects_malformed
    PASSED tests/test_artifact_id_callees.py::test_attention_extract_dependency_id6s_dual_format_and_clustered_gate_ref
    11 passed in 1.90s (0 unlisted slow tests; pytestmark = pytest.mark.core)

    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_callees.py -> rg_exit=1 (no matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Observed evidence:
    ```text
    pre-commit run ruff --files <8 work files> -> ruff: Passed
    pre-commit run ruff-format --files <8 work files> -> ruff-format: Passed
    ruff check --select E4,E7,E9,F <8 work files> -> All checks passed!
    ruff format --check <8 work files> -> 8 files already formatted
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11330 files checked.
    python3 -m pytest -v tests/test_artifact_id_callees.py tests/test_attention.py tests/test_releases.py tests/test_readers_review_modules.py tests/test_ipd_set_plan.py tests/test_spec_citation_anchors.py tests/test_reviews_record_walkthrough_new.py tests/test_review_findings_gate.py -> 234 passed in 6.06s
    bare python3 -m pytest -> 3539 passed, 1 skipped, 11 warnings in 72.97s (0:01:12) (0 test failures; host core wall-time budget warning under load average 6.35 on 12 CPUs)
    aw suite (exit 0) -> 3539 passed, 1 skipped, 11 warnings in 56.45s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:64hiw-mat56` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/47yek-wer64.jsonl`, inspected with `aw show 47yek-wer64`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 47yek-wer64 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 47yek-wer64 --apply` (never raw `git mv`).

---
id: 91xuc-mud68
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/91xuc-mud68.jsonl; use `aw show 91xuc-mud68`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize spec_citations stale_spec_anchors, open_questions double parse, test_runfresh_end_to_end, and test_ipd_lint

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate two measured production hot-path bottlenecks that dominate `tests/test_runfresh_end_to_end.py` (59.55s) and `tests/test_ipd_lint.py` (23.73s) as well as real `aw oc run start`, `aw agy run start`, `aw checkup`, and `aw ipd lint --all` runs: (1) per-line regular-expression scanning of files with no colon-digit anchors in `agent_workflows/spec_citations.py::stale_spec_anchors`, and (2) duplicate full-plan parsing in `agent_workflows/open_questions.py::_legacy_entries_from_text` when called from `agent_workflows/ipd_lint.py::_lint_file_impl`. Also trim redundant `--prepare-only` fixture rebuilds in `tests/test_runfresh_end_to_end.py` and add behavioral regression coverage in `tests/test_ipd_lint.py`, backed by post-commit `tools/mutation_probe.py` proof. This Implementation Plan Document (IPD) is Order 01 of plan Set `testeff4` (orchestrated by `98dur-rev21`), graduating backlog item `93tuh-kah85`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize `agent_workflows/spec_citations.py::stale_spec_anchors` and `tests/test_runfresh_end_to_end.py`

- [x] E-01 Add exact, behavior-preserving fast-path filtering and precompiled regular expressions in `agent_workflows/spec_citations.py::stale_spec_anchors`, `agent_workflows/spec_citations.py::_find_anchors_on_line`, and `agent_workflows/spec_citations.py::_find_unattributed_anchors_on_line`:
  1. Precompile module-level regular expressions for triple-quote detection (`"""` or `'''`), unattributed-anchor detection (`\bspec\b`, `` `:\s*(\d+)` ``, `\bspec(?:\s+[0-9]+(?:\.[0-9]+)*)?\s+:(\d+)\b`), section extraction, and a candidate guard `_ANY_COLON_DIGIT_RE` (proposed: `` r":(?:`|[^\S\r\n]*)\d" ``, matching `:` followed by optional `` ` `` or same-line horizontal whitespace and a digit, which every pattern in `_find_anchors_on_line` and `_find_unattributed_anchors_on_line` requires on the same line).
  2. In `agent_workflows/spec_citations.py::stale_spec_anchors`, read each candidate Python file once as `raw_text`: if `_ANY_COLON_DIGIT_RE.search(raw_text)` is `None`, skip the file immediately (zero anchors can match on any line). When `spec_cache` is empty, also skip any file where `"spec"` does not appear in `raw_text.lower()` (both unattributed patterns require `\bspec\b`), and inside the line loop skip all `agent_workflows/artifact_core.py::iter_artifact_ids_in_text` and `_find_anchors_on_line` calls because `token in spec_cache` is always false.
  3. Inside the line loop when `spec_cache` is non-empty, guard `_find_anchors_on_line` and `_find_unattributed_anchors_on_line` with `":" in line and _ANY_COLON_DIGIT_RE.search(line)` (and skip `iter_artifact_ids_in_text` on non-docstring, non-comment code lines and on single-line docstrings where `q in rest` whenever that guard is false, because neither propagates `comment_id6` or `docstring_id6` to later lines). Keep multi-line docstring and comment-block context propagation (`docstring_id6`, `comment_id6`, `block_text`) 100% identical so multi-line block citations and table-row first-cell checks produce byte-for-byte identical `StaleSpecAnchor` lists.
  - Depends on: none
  - Expected outcome: `agent_workflows/spec_citations.py::stale_spec_anchors` returns identical findings across `tests/test_spec_citation_anchors.py`, `tests/test_checkup.py`, `tests/test_merge_gate_spec_anchors.py`, and the live repository, while dropping runtime on the real repository (8.15s baseline) and 0-spec fixtures (1.99s to 4.09s baseline) to under 0.5s.
  - Execution state: performed

- [x] E-02 Optimize `tests/test_runfresh_end_to_end.py` while preserving 100% real-subprocess `os.execv` restart, `AW_NO_DRIVER_RESTART=1` control, and nested-call pinning coverage:
  1. Register `_RUNFRESH_BASE_TEMPLATE`'s temporary directory via `tests/support.py::register_process_tempdir` (with a cache reset callback) instead of bare `atexit.register`.
  2. Cache `tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests._get_prepare_only_options` per worker keyed by `host` (`"oc"` or `"agy"`): run `--prepare-only` once per host in a clean fixture and return a `copy.deepcopy` of the cached options dict with only the host binary path (`opencode` or `agy_executable`) updated to `str(fake_host)`, eliminating redundant full-repo staging and cold `--prepare-only` subprocess startup if called more than once while still executing a real `--prepare-only` subprocess per host without mutating shared cache state.
  3. Confirm that `test_e01_pre_run_linter_drift`, `test_e02_oc_restart_enabled`, `test_e02_oc_restart_disabled`, `test_e02_agy_restart_enabled`, `test_e02_agy_restart_disabled`, and `test_e05_nested_call_pin_reestablished_after_exec` remain real subprocess tests without enabling `tests/support.py::inproc_pinned_cli`.
  - Depends on: E-01
  - Expected outcome: All 6 tests in `tests/test_runfresh_end_to_end.py` pass with 0 failures, zero removed tests, 100% real-subprocess restart and pinning coverage preserved, and substantial wall-clock reduction from the 57.13s to 59.55s baseline (primarily driven by `E-01` cutting ~4s per `initialize_run` call inside `agent_workflows/checkup.py::_run_spec_anchor_stale`).
  - Execution state: performed

### Task group 2: Eliminate duplicate `ipd_lint.parse` in `open_questions.py` and `ipd_lint.py`

- [x] E-03 Eliminate the duplicate full-plan parse on every `agent_workflows/ipd_lint.py::lint_file` call and reduce repeated path resolution in `agent_workflows/ipd_lint.py::_meta_context_and_state_map`:
  1. Add an optional keyword parameter `parsed_open_questions: Optional[Sequence[Mapping[str, Any]]] = None` to `agent_workflows/open_questions.py::unified_open_questions` and `agent_workflows/open_questions.py::_legacy_entries_from_text`. When `parsed_open_questions` is provided (not `None`), `_legacy_entries_from_text` uses it directly instead of calling `agent_workflows/ipd_lint.py::parse(text)` a second time, lazily splitting `text.splitlines()` only when `raw_oqs` is non-empty, preserving the exact fallback to `parse_legacy_open_questions(text)` when `raw_oqs` is empty, and formatting `heading` and `format="legacy"` identically.
  2. In `agent_workflows/ipd_lint.py::_lint_file_impl`, pass `parsed_open_questions=doc.open_questions` into `open_questions.unified_open_questions(...)` so the single `doc = parse(text, state=tracked_state, path=path)` call is reused rather than repeated.
  3. In `agent_workflows/ipd_lint.py::_meta_context_and_state_map`, when `repo_root.is_absolute()`, check `scan_cache` using raw `("ipd_lint._meta_context_and_state_map_raw", os.fspath(repo_root))` before calling `repo_root.resolve()`, populating both the raw-path and resolved-path keys (including backfilling `raw_key` on a resolved-key hit) inside `selectors.scan_once()` so bulk sweeps over 2,400+ plans do not invoke `realpath`/`lstat` 4,800+ times while relative paths stay safe across `os.chdir()`.
  4. In `tests/test_ipd_lint.py`, add behavioral unit tests proving `unified_open_questions` produces identical results with and without `parsed_open_questions=doc.open_questions` across legacy, empty, and v2 open-question plans, while keeping all live-corpus tests (`AllRootRegressionTests.test_all_bare_in_this_repo_retains_baseline_exit_code`, `ReadinessRequiredTests.test_every_nonterminal_plan_at_gated_status_carries_readiness`, and `ContinuationSubfieldOutcomeTests` shards 0 through 3) completely intact.
  - Depends on: none
  - Expected outcome: `aw ipd lint --all` and `tests/test_ipd_lint.py` cut `ipd_lint.parse` calls in half (from ~4,848 to ~2,424 on the live corpus), all tests in `tests/test_ipd_lint.py` and `tests/test_open_questions.py` pass with 0 failures and identical diagnostics, and `tests/test_ipd_lint.py` achieves measurable wall-clock reduction from its 23.73s to 25.25s baseline.
  - Execution state: performed

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [x] E-04 Commit the `E-01` through `E-03` edits across the five declared paths via `aw commit 91xuc-mud68 -- agent_workflows/spec_citations.py agent_workflows/open_questions.py agent_workflows/ipd_lint.py tests/test_runfresh_end_to_end.py tests/test_ipd_lint.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), and targeted before-and-after `python3 -m pytest -m ""` timings, and run the three post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-04`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and all targeted test suites pass with 0 failures and recorded before-and-after timing deltas, and all three post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Profiling `tests/test_runfresh_end_to_end.py` showed `initialize_run` spent 4.09s (out of 5.42s) inside `agent_workflows/checkup.py::_run_spec_anchor_stale` -> `agent_workflows/spec_citations.py::stale_spec_anchors` scanning all ~262 copied `agent_workflows/` Python files even though the fixture contains zero specs. Standalone timing measured `stale_spec_anchors` at 8.15s on the live repository and 1.99s on a 0-spec copy of `agent_workflows/`.
- Profiling `tests/test_ipd_lint.py::AllRootRegressionTests.test_all_bare_in_this_repo_retains_baseline_exit_code` (9.25s) and `ReadinessRequiredTests.test_every_nonterminal_plan_at_gated_status_carries_readiness` (6.49s) showed `agent_workflows/ipd_lint.py::parse` ran 4,848 times for 2,421 files (7.54s cumulative) because `agent_workflows/ipd_lint.py::_lint_file_impl` calls `parse(text)` once and then calls `agent_workflows/open_questions.py::unified_open_questions`, whose `_legacy_entries_from_text` calls `ipd_lint.parse(text)` a second time (3.88s wasted per sweep).
- `agent_workflows/ipd_lint.py::_meta_context_and_state_map` already caches inside `selectors.scan_once()`, but calls `repo_root.resolve()` on every lookup (4,835 calls, 0.58s cumulative across `ipd lint --all`).
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, regex, or line-count code-pinning assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/spec_citations.py::stale_spec_anchors` runs uncompiled per-line regexes and `artifact_core.iter_artifact_ids_in_text` on every line of every Python file even when no `:digits` anchor exists or `spec_cache` is empty, costing 8.15s on the real repository and ~4s per `initialize_run` call in `tests/test_runfresh_end_to_end.py` (59.55s total). |
| F-02 | High | Low | Performance | `agent_workflows/open_questions.py::_legacy_entries_from_text` re-runs `agent_workflows/ipd_lint.py::parse(text)` from scratch even when called by `agent_workflows/ipd_lint.py::_lint_file_impl` right after `parse(text)` already ran, doubling parse work (4,848 calls for 2,421 plans, ~3.9s wasted per sweep) in both `aw ipd lint --all` and `tests/test_ipd_lint.py` (23.73s). |
| F-03 | Low | Low | Performance | `agent_workflows/ipd_lint.py::_meta_context_and_state_map` calls `repo_root.resolve()` before checking `selectors.current_scan_cache()`, and `tests/test_runfresh_end_to_end.py` uses bare `atexit.register` rather than `tests/support.py::register_process_tempdir`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Precompile regexes and add fast-path filtering in spec_citations.py"] --> E2["E-02: Cache prepare-only options and register temp dir in test_runfresh_end_to_end.py"]
    E2 --> E4["E-04: Commit changes, run mypy and timings, and run 3 mutation probes"]
    E3["E-03: Reuse parsed open questions in open_questions.py and ipd_lint.py, plus unit tests"] --> E4
```

1. **`agent_workflows/spec_citations.py` (Remediation Risk: Low):** Precompile regex patterns, skip files with no colon-digit candidate, short-circuit `spec_cache == {}` lookups, and guard per-line anchor calls with `":" in line` while keeping multi-line docstring/comment context propagation identical.
2. **`tests/test_runfresh_end_to_end.py` (Remediation Risk: Low):** Register `_RUNFRESH_BASE_TEMPLATE` with `tests/support.py::register_process_tempdir` and cache per-host `--prepare-only` options while keeping all 6 tests running as real subprocesses.
3. **`agent_workflows/open_questions.py`, `agent_workflows/ipd_lint.py`, and `tests/test_ipd_lint.py` (Remediation Risk: Low):** Accept optional `parsed_open_questions` in `unified_open_questions` and `_legacy_entries_from_text`, pass `doc.open_questions` from `_lint_file_impl`, add raw-path cache check inside `_meta_context_and_state_map`, and add behavioral parity tests in `tests/test_ipd_lint.py`.
4. **Commit, verify timings, and mutation proof (Remediation Risk: Low):** Commit via `aw commit`, verify `mypy` and before/after `pytest -m ""` timings, and run three post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff4` Order 06 (`22gij-qiv38`).
  - Carrier: 22gij-qiv38

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 3 production modules (`agent_workflows/spec_citations.py`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_lint.py`) and 2 target test suites (`tests/test_runfresh_end_to_end.py`, `tests/test_ipd_lint.py`).
- Under-scope: none. Covers backlog `93tuh-kah85` target files #3 and #7 plus their shared production bottlenecks and post-commit mutation probes.

## Required tests / validation

- Before and after `python3 -m pytest -m ""` pass counts and wall-clock timings for `tests/test_runfresh_end_to_end.py` and `tests/test_ipd_lint.py`.
- Regression verification across `tests/test_spec_citation_anchors.py`, `tests/test_checkup.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_open_questions.py`.
- Direct timing measurement of `spec_citations.stale_spec_anchors` on the live repository confirming identical findings and substantial speedup from 8.15s.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Three post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, and `"verdict": "killed"`.

## Spec / documentation sync

N/A: optimizes internal anchor-scanning and open-question parsing paths and test setup without changing any command-line interface (CLI) flags, diagnostic codes, specifications, or user documentation.

## Open questions

No open questions. Backlog `93tuh-kah85` and executed Set `testeff3` (`78vih-vim66`, `88kaq-zur69`) establish all non-weakening, boundary-preservation, and mutation-probe rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) `python3 -m pytest -m "" tests/test_spec_citation_anchors.py tests/test_checkup.py tests/test_merge_gate_spec_anchors.py` passing with 0 failures, and (2) before and after wall-clock timing and identical finding count for `agent_workflows/spec_citations.py::stale_spec_anchors` on the live repository and a 0-spec copy of `agent_workflows/`.
  - Observed evidence:
    - Post-commit `python3 -m pytest -m "" tests/test_spec_citation_anchors.py tests/test_checkup.py tests/test_merge_gate_spec_anchors.py` on commit `7b072495e6a6ddf5136590e2d8af70125b29e2d6`: `40 passed in 7.04s` (`0 unlisted slow tests`, 0 failures).
    - Direct `stale_spec_anchors` timings and finding digests (live repo and 0-spec copy of `agent_workflows/`):
      ```text
      BEFORE live stale_spec_anchors: 8.212s, count=0, sha256=4f53cda18c2baa0c
      BEFORE 0-spec stale_spec_anchors: 1.927s, count=0, sha256=4f53cda18c2baa0c
      AFTER live stale_spec_anchors: 0.593s, count=0, sha256=4f53cda18c2baa0c  (0.518s warm; 13.8x-15.9x speedup)
      AFTER 0-spec stale_spec_anchors: 0.124s, count=0, sha256=4f53cda18c2baa0c  (15.5x speedup)
      ```
    - Differential parity check comparing HEAD `stale_spec_anchors` against optimized `stale_spec_anchors` on a multi-spec synthetic fixture covering single-line and multi-line docstrings, comment blocks, table rows, code lines, reverse id6, bare backtick, and unattributed anchors: `PARITY EXACT: 11 findings matched byte-for-byte!`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_runfresh_end_to_end.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (re-derived at execution time: collected/passed count after >= before; 6 at authoring as context), preserved real-subprocess `os.execv` restart, `AW_NO_DRIVER_RESTART=1` control, and nested-call pinning checks, and measurable wall-clock reduction.
  - Observed evidence:
    - BEFORE (`python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py`):
      ```text
      18.86s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_enabled
      18.39s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_enabled
      10.87s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_disabled
      10.79s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_disabled
      7.18s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e01_pre_run_linter_drift
      4.98s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e05_nested_call_pin_reestablished_after_exec
      6 passed in 20.67s  (call-duration sum: 71.07s)
      ```
    - AFTER on commit `7b072495e6a6ddf5136590e2d8af70125b29e2d6` (`python3 -m pytest -m "" --durations=10 tests/test_runfresh_end_to_end.py`):
      ```text
      14.66s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_enabled
      14.57s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_enabled
      9.36s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_oc_restart_disabled
      8.83s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e02_agy_restart_disabled
      7.24s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e01_pre_run_linter_drift
      5.35s call     tests/test_runfresh_end_to_end.py::RunfreshEndToEndTests::test_e05_nested_call_pin_reestablished_after_exec
      6 passed in 16.56s  (call-duration sum: 60.01s; -4.11s wall, -11.06s call duration)
      ```
    - All 6 tests remain real subprocess tests without `inproc_pinned_cli`, `_RUNFRESH_BASE_TEMPLATE` uses `register_process_tempdir(..., reset=_reset_runfresh_caches)`, and `_get_prepare_only_options` caches deep-copied per-host options.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual before and after `python3 -m pytest -m "" tests/test_ipd_lint.py` and `python3 -m pytest -m "" tests/test_open_questions.py` pass counts and wall-clock timings confirming 0 failures, zero removed tests (collected count after >= before, including the new `parsed_open_questions` parity tests and all live-corpus tests), and measurable wall-clock reduction across `test_all_bare_in_this_repo_retains_baseline_exit_code` and `test_every_nonterminal_plan_at_gated_status_carries_readiness`.
  - Observed evidence:
    - BEFORE (`python3 -m pytest -m "" --durations=10 tests/test_ipd_lint.py`):
      ```text
      9.30s call     tests/test_ipd_lint.py::AllRootRegressionTests::test_all_bare_in_this_repo_retains_baseline_exit_code
      5.90s call     tests/test_ipd_lint.py::ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness
      2.06s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_3
      1.99s call     tests/test_ipd_lint.py::ReadinessAttestationTests::test_every_readiness_carrying_plan_in_the_tree_is_attested
      1.88s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_1
      1.86s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_0
      1.85s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_2
      1.05s call     tests/test_ipd_lint.py::CitationAnchorAdvisoryTests::test_the_detector_discriminates_on_the_real_corpus_with_the_gate_disabled
      97 passed in 13.35s  (>=0.5s call-duration sum: 25.89s)
      ```
    - AFTER on commit `7b072495e6a6ddf5136590e2d8af70125b29e2d6` (`python3 -m pytest -m "" --durations=10 tests/test_ipd_lint.py`):
      ```text
      3.82s call     tests/test_ipd_lint.py::AllRootRegressionTests::test_all_bare_in_this_repo_retains_baseline_exit_code
      3.03s call     tests/test_ipd_lint.py::ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness
      1.97s call     tests/test_ipd_lint.py::ReadinessAttestationTests::test_every_readiness_carrying_plan_in_the_tree_is_attested
      1.91s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_3
      1.81s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_1
      1.80s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_0
      1.73s call     tests/test_ipd_lint.py::ContinuationSubfieldOutcomeTests::test_corpus_verdict_neutrality_delta_shard_2
      1.16s call     tests/test_ipd_lint.py::CitationAnchorAdvisoryTests::test_the_detector_discriminates_on_the_real_corpus_with_the_gate_disabled
      100 passed in 8.99s  (>=0.5s call-duration sum: 17.23s; -4.36s wall, -8.66s call duration; 100 >= 97 including 3 new UnifiedOpenQuestionsParityTests)
      ```
    - Open-questions suites (`tests/test_open_questions.py` does not exist in this repository; ran all four `tests/test_open_questions_*.py` modules: `test_open_questions_events.py`, `test_open_questions_gates.py`, `test_open_questions_index.py`, `test_open_questions_runner_hosts.py`):
      ```text
      BEFORE: 33 passed in 4.19s
      AFTER:  33 passed in 3.53s
      ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-03` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from all three post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" <test_file>` runs: (1) `agent_workflows/spec_citations.py::stale_spec_anchors` (`--op return-none`) against `tests/test_spec_citation_anchors.py`, (2) `agent_workflows/runner_shared.py::restart_decision` (`--op raise`) against `tests/test_runfresh_end_to_end.py`, and (3) `agent_workflows/open_questions.py::unified_open_questions` (`--op return-none`) against `tests/test_ipd_lint.py`, each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    - Post-`E-03` commit (`git rev-parse HEAD`): `7b072495e6a6ddf5136590e2d8af70125b29e2d6`
    - `python3 -m mypy agent_workflows`: `Success: no issues found in 268 source files`
    - Bare `python3 -m pytest` (exit 0, under 30.00s budget): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `3891 passed, 1 skipped, 7 warnings in 27.17s`
    - Mutation probe 1 (`agent_workflows/spec_citations.py::stale_spec_anchors --op return-none`):
      ```json
      {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7b072495e6a6ddf5136590e2d8af70125b29e2d6", "mutant_failing": 14, "newly_failing": ["tests.test_spec_citation_anchors::test_a_table_row_anchor_key_cell_in_block_produces_no_finding", "tests.test_spec_citation_anchors::test_b_table_row_anchor_key_cell_absent_produces_one_finding", "tests.test_spec_citation_anchors::test_bare_backtick_spelling_detected_in_same_comment_block", "tests.test_spec_citation_anchors::test_c_unattributed_spec_anchor_in_block_naming_no_id6_produces_finding", "tests.test_spec_citation_anchors::test_citation_landing_under_different_heading_produces_one_finding", "tests.test_spec_citation_anchors::test_citation_landing_under_named_heading_produces_no_finding", "tests.test_spec_citation_anchors::test_cli_check_specs_source_anchors_exits_zero_with_finding", "tests.test_spec_citation_anchors::test_cli_non_specs_positional_type_runs_anchor_report", "tests.test_spec_citation_anchors::test_d_bare_backtick_offset_without_spec_word_produces_no_finding", "tests.test_spec_citation_anchors::test_e_cli_check_specs_source_anchors_agent_stale_anchor_conforms_exit_zero", "tests.test_spec_citation_anchors::test_f_cli_check_specs_source_anchors_agent_clean_reports_clean_exit_zero", "tests.test_spec_citation_anchors::test_g_cli_bare_check_source_anchors_agent_verbose_findings_conforms_exit_zero", "tests.test_spec_citation_anchors::test_h_cli_check_source_anchors_agent_non_info_severity_reports_findings_exit_one", "tests.test_spec_citation_anchors::test_past_eof_and_in_fence_offsets_reported_as_invalid"], "newly_failing_total": 14, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_spec_citation_anchors.py"], "target": "agent_workflows/spec_citations.py::stale_spec_anchors", "verdict": "killed", "wall_s": 37.55}
      ```
    - Mutation probe 2 (`agent_workflows/runner_shared.py::restart_decision --op raise`):
      ```json
      {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7b072495e6a6ddf5136590e2d8af70125b29e2d6", "mutant_failing": 4, "newly_failing": ["tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_agy_restart_enabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_disabled", "tests.test_runfresh_end_to_end.RunfreshEndToEndTests::test_e02_oc_restart_enabled"], "newly_failing_total": 4, "operator": "raise", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_runfresh_end_to_end.py"], "target": "agent_workflows/runner_shared.py::restart_decision", "verdict": "killed", "wall_s": 102.52}
      ```
    - Mutation probe 3 (`agent_workflows/open_questions.py::unified_open_questions --op return-none`):
      ```json
      {"baseline_failing": 0, "checkout_status_changed": [], "extra_tests_overwrote": [], "flaky": [], "head": "7b072495e6a6ddf5136590e2d8af70125b29e2d6", "mutant_failing": 22, "newly_failing": ["tests.test_ipd_lint.AgentOutputTests::test_agent_output_is_agent_v1_jsonl_no_prose", "tests.test_ipd_lint.AllRootRegressionTests::test_all_bare_in_this_repo_retains_baseline_exit_code", "tests.test_ipd_lint.AllRootRegressionTests::test_all_root_with_broken_plan_exits_1", "tests.test_ipd_lint.AllRootRegressionTests::test_all_root_with_conforming_plan_exits_0", "tests.test_ipd_lint.CitationAnchorAdvisoryTests::test_the_new_advisory_is_visible_in_default_human_output", "tests.test_ipd_lint.CitationAnchorsOnDemandTests::test_citation_anchors_flag_preserves_conformance_disposition_and_exit_code", "tests.test_ipd_lint.DensityAdvisoryLintTests::test_cli_agent_output_emits_advisory_record_with_clean_outcome", "tests.test_ipd_lint.DensityAdvisoryLintTests::test_cli_human_output_emits_advisory_line", "tests.test_ipd_lint.ExitCodeTests::test_all_exits_0_when_no_errors", "tests.test_ipd_lint.ExitCodeTests::test_all_exits_1_when_errors_present", "tests.test_ipd_lint.ExitCodeTests::test_every_invocation_exits_with_its_documented_code", "tests.test_ipd_lint.PostTransitionExecutedHistoryTests::test_real_executed_plan_at_post_transition", "tests.test_ipd_lint.ReadinessRequiredTests::test_every_nonterminal_plan_at_gated_status_carries_readiness", "tests.test_ipd_lint.SetidLengthLintTests::test_setid_length_cutover_repository_and_purity_rules", "tests.test_ipd_lint.SetidLengthLintTests::test_setid_length_error_and_advisory_thresholds", "tests.test_ipd_lint.SharedLifecycleRenderingTests::test_the_artifact_type_word_carries_no_escape", "tests.test_ipd_lint.SharedLifecycleRenderingTests::test_the_generic_dispositions_are_not_routed_through_the_lifecycle_resolver", "tests.test_ipd_lint.SharedLifecycleRenderingTests::test_the_status_column_renders_the_shared_marker_and_color", "tests.test_ipd_lint.StructuralRuleTests::test_the_conforming_orchestrator_fixture_conforms", "tests.test_ipd_lint.UnifiedOpenQuestionsParityTests::test_empty_and_numbered_fallback_parity_with_and_without_parsed_open_questions"], "newly_failing_total": 22, "operator": "return-none", "reason": null, "selection": ["-n", "auto", "-m", "", "tests/test_ipd_lint.py"], "target": "agent_workflows/open_questions.py::unified_open_questions", "verdict": "killed", "wall_s": 111.95}
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 91xuc-mud68 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/spec_citations.py`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_lint.py`, `tests/test_runfresh_end_to_end.py`, and `tests/test_ipd_lint.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 91xuc-mud68 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 91xuc-mud68 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

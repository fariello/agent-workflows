---
id: 12ced-top60
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12ced-top60.jsonl; use `aw show 12ced-top60`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement eligible instruction-byte calculator for Codex and supported hosts

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement a pure, read-only instruction-discovery and UTF-8 byte-budget calculator (`agent_workflows/instruction_budget.py`) that models verified Codex project-instruction loading rules (git-root to working-directory walk, `AGENTS.override.md` precedence over `AGENTS.md`, `project_doc_fallback_filenames`, and `project_doc_max_bytes` configuration) and classifies unknown-cap hosts honestly without inventing limits or modifying any file (backlog `40web-nos22` R4 and A5).

```mermaid
flowchart TD
    A["Inspect host, repo_root, and cwd"] --> B{"Host has verified loading spec?"}
    B -->|No| C["Measure present instruction bytes and classify limit_state = unknown"]
    B -->|Yes (Codex)| D["Resolve config and classify limit_state (verified, estimated, or disabled)"]
    D --> E{"limit_state == disabled?"}
    E -->|Yes| F["Report disabled limit_state with measured bytes and no truncation risk"]
    E -->|No| G["Walk git root to cwd selecting at most one non-empty eligible file per directory"]
    G --> H["Accumulate raw UTF-8 bytes and AW aw:block contribution"]
    H --> I{"Total > effective limit?"}
    I -->|Yes| J["Identify first_affected_file, excess_bytes, omitted_later_files, and primary_cause"]
    I -->|No| K["Report remaining_bytes and primary_cause = none"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement Codex and multi-host instruction-byte calculator

- [x] E-01 Create `agent_workflows/instruction_budget.py` implementing verified Codex discovery rules, read-only configuration parsing, and structured budget reporting.
  1. Record the verified Codex documentation and loader reference version in module constants (`CODEX_SPEC_VERSION`, `CODEX_DEFAULT_MAX_BYTES = 32768`, `AW_TARGET_BLOCK_BYTES = 8192`, `CODEX_PRIMARY_FILENAMES = ("AGENTS.override.md", "AGENTS.md")`). Implement directory discovery walking from the Git root (detecting both `.git` directories and `.git` worktree files without spawning `git`, falling back to `[cwd]` if no Git root ancestor exists) down to `cwd`. In each directory, select the first non-empty (size > 0 bytes) eligible file matching `AGENTS.override.md`, then `AGENTS.md`, then validated `project_doc_fallback_filenames`, never combining mutually exclusive alternatives in the same directory. Reject any fallback entry containing path separators (`/`, `\`), parent traversal (`..`), or an absolute path prefix so untrusted repo config cannot trigger reads outside the directory chain.
  2. Implement read-only Codex configuration resolution with injectable `home_dir: Optional[Path] = None` and `env: Optional[Mapping[str, str]] = None` parameters so tests stay isolated from live user config. Read user config (`$CODEX_HOME/config.toml` if `CODEX_HOME` is set, otherwise `<home_dir>/.codex/config.toml`) and repo-local `.codex/config.toml` files along the Git-root-to-`cwd` chain (nearer directory overrides user config). Use Python 3.11+ `tomllib` when available and a dedicated Python 3.9/3.10 stdlib-only fallback parser (callable directly for testing) that reads top-level `project_doc_max_bytes` and `project_doc_fallback_filenames` while stopping before any `[table]` header, stripping inline `#` comments, supporting integer underscores (such as `65_536`), and parsing single- or multi-line string arrays without adding third-party dependencies (`DECISIONS.md` D138). Classify `limit_state` strictly into four states: `verified` (explicit positive `project_doc_max_bytes` parsed), `estimated` (documented 32,768-byte default used when no override is configured or when config is unreadable or malformed, recording a non-fatal `limit_source_note`), `disabled` (`project_doc_max_bytes <= 0`), and `unknown` (hosts without verified documented byte caps, reporting measurable bytes without inventing a threshold or claiming loading succeeded).
  3. Measure raw on-disk UTF-8 bytes (preserving platform LF/CRLF line endings and multibyte UTF-8 characters). Attribute `aw_block_bytes` by matching standalone `<!-- aw:block -->` and `<!-- /aw:block -->` lines with `agent_workflows/engine.py::parse_aw_block` (`AwCommentStyle.match_body`) semantics over raw byte line spans (including outer comment markers and excluding the line break after the closing marker, preserving CRLF byte offsets so `aw_block_bytes + project_owned_bytes == total_bytes` on both LF and CRLF files). Expose structured fields consumed by Order 06 (`25ceq-cav71`): `host`, `repo_root`, `cwd`, `codex_spec_version`, `eligible_files`, `unreadable_files`, `total_bytes`, `aw_block_bytes`, `project_owned_bytes`, `effective_limit_bytes`, `limit_state`, `limit_source_note`, `excess_bytes`, `remaining_bytes`, `first_affected_file` (the first file whose byte range crosses `effective_limit_bytes`, including a later file starting at exact exhaustion `offset == effective_limit_bytes`), `omitted_later_files` (every eligible file starting at or after `effective_limit_bytes`), and `primary_cause` (`"none"` when `disabled`, `unknown`, or `excess_bytes == 0`; otherwise using `aw_overage = max(0, aw_block_bytes - AW_TARGET_BLOCK_BYTES)`: `"aw_excess"` when `aw_overage >= excess_bytes` or (`aw_block_bytes > 0` and `project_owned_bytes == 0`), `"project_owned"` when `aw_overage == 0`, and `"combined"` otherwise). Record unreadable eligible files in `unreadable_files` without crashing, sanitize any home-directory path prefix to `$HOME` (or repo-relative paths inside `repo_root`), and never return private instruction or config file contents in any result field.
  - Depends on: none
  - Expected outcome: `agent_workflows/instruction_budget.py` deterministically evaluates eligible instruction bytes across all four limit states, handles CRLF, multibyte UTF-8, worktrees, traversal rejection, and unreadable files cleanly, and never mutates the filesystem or leaks private prose or local home paths.
  - Execution state: performed

### Task group 2: Cover all boundary, precedence, encoding, and host-config cases

- [x] E-02 Create `tests/test_instruction_budget.py` testing every R4 boundary, precedence, encoding, config, security, and host case.
  1. Test exact boundary conditions against 32,768 bytes: one byte below (32,767: clean, 1 byte remaining, `primary_cause == "none"`), exact limit (32,768: clean, 0 bytes remaining), one byte above (32,769: truncation risk, 1 excess byte, `first_affected_file` is that file), and a second eligible nested file after exact 32,768-byte exhaustion (`first_affected_file` is the second file and `omitted_later_files` contains the second file).
  2. Test encoding, discovery, and filesystem edge cases: multibyte UTF-8 characters (3-byte/4-byte characters where byte count exceeds character count), LF versus CRLF line endings verifying `aw_block_bytes + project_owned_bytes == total_bytes`, missing instruction files, unreadable eligible files (tested unconditionally via a simulated `PermissionError` / reader seam so coverage never skips on root or Windows, plus an optional non-root POSIX `chmod 0o000` test in its own method), 0-byte `AGENTS.override.md` falling through to `AGENTS.md`, non-empty `AGENTS.override.md` overriding `AGENTS.md` without double-counting, Git worktree `.git`-file root detection, configured `project_doc_fallback_filenames`, rejection of traversal/absolute fallback filenames (`../outside.md`, `/abs/path.md`), and all four `primary_cause` outcomes (`aw_excess`, `project_owned`, `combined`, `none`).
  3. Test configuration, parser, privacy, and host states using injected `home_dir` and `env`: raised limit in `config.toml` (`verified`, clean), repo-local `.codex/config.toml` overriding user `$CODEX_HOME/config.toml`, disabled setting (`project_doc_max_bytes = 0`, `limit_state == "disabled"`), absent or malformed/unreadable config (`limit_state == "estimated"` with non-empty `limit_source_note`), direct tests of the Python 3.9/3.10 fallback TOML parser (`[section]` headers ignored, inline `#` comments, `65_536` underscores, multi-line arrays, malformed syntax), unknown-cap host (`limit_state == "unknown"`, reports measurable bytes without inventing a threshold), privacy and redaction invariants (result dict/JSON never contains sentinel user prose or raw injected `home_dir` path), and read-only invariant (checkout files and `git status` remain byte-identical). Mark fast tests `@pytest.mark.core` and keep every test case under 2.0 seconds so zero unlisted slow tests are reported.
  - Depends on: E-01
  - Expected outcome: `tests/test_instruction_budget.py` passes every R4 boundary, security, parser, and configuration test with zero unlisted slow tests, `python3 -m mypy agent_workflows` passes, and bare `python3 -m pytest` passes.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Target Python floor is `>=3.9` (`pyproject.toml`), with mypy targeting `python_version = "3.10"`; do not require `tomllib` unconditionally at import time without a 3.9/3.10 stdlib fallback.
- Runtime dependencies are restricted to `filelock>=3` (`pyproject.toml`, `DECISIONS.md` D138); do not add `tomli` or other third-party packages.
- Reuse `agent_workflows/engine.py::parse_aw_block` (`AwCommentStyle.match_body`) marker semantics rather than writing a conflicting regex.
- Tests must assert on observable behavior, outputs, exit codes, and side effects; never inspect production source code with `ast`, `inspect`, regex, or line counts (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`).
- Run tests bare with `python3 -m pytest`; commit through `aw commit 12ced-top60 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `agent_workflows/oc_models.py::_probe_codex` already inspects `~/.codex/config.toml` using stdlib line parsing without third-party TOML libraries. | `agent_workflows/oc_models.py::_probe_codex` | Using `tomllib` when available (Python 3.11+) with a stdlib fallback parser keeps full Python 3.9/3.10 compatibility and follows repo conventions. |
| F-02 | `agent_workflows/engine.py::parse_aw_block` handles well-formed, malformed, and missing `<!-- aw:block -->` markers on standalone lines (`AwCommentStyle.match_body`), while its `splitlines()` helper normalizes CRLF to LF. | `agent_workflows/engine.py::parse_aw_block` | Matching standalone markers with `AwCommentStyle.match_body` over raw byte line spans preserves `parse_aw_block` semantics without undercounting `\r` bytes on CRLF files. |

## Proposed changes (ordered, validatable)

1. Implement `agent_workflows/instruction_budget.py` with Codex discovery precedence, traversal-safe fallback validation, isolated read-only config parsing (`tomllib` + 3.9/3.10 fallback), four-state limit classification, raw-byte LF/CRLF UTF-8 attribution, `primary_cause` rules, and privacy-safe result dataclasses (E-01).
2. Add comprehensive boundary, precedence, encoding, fallback-parser, security, config, and host tests in `tests/test_instruction_budget.py` (E-02).

## Deferred / out of scope (with reason)

- Wiring `instruction_budget.py` into `aw doctor` and registering `check_engine.py` diagnostic rules is owned by Set `instrdiscovery` Order 06 (`25ceq-cav71`).
  - Carrier: 25ceq-cav71
- Adding operator troubleshooting and remedy documentation for truncation warnings is owned by Set `instrdiscovery` Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. This plan adds only the standalone read-only budget calculator and its unit tests.
- Under-scope: none for R4 byte measurement and host configuration parsing.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instruction_budget.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: operator documentation is updated in Order 14 (`98zin-fuy39`) after `aw doctor` surfaces the warning in Order 06 (`25ceq-cav71`).

## Open questions

None open. Codex discovery precedence, default 32,768-byte cap, disabled setting, and unknown-host handling are specified in backlog `40web-nos22` R4.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m mypy agent_workflows/instruction_budget.py` output (exit 0) and a Python invocation evaluating the current repo root under Codex default rules with an isolated temporary `home_dir` and empty `env`, printing `codex_spec_version`, `total_bytes`, `aw_block_bytes`, `project_owned_bytes`, `excess_bytes` / `remaining_bytes`, `limit_state`, `primary_cause`, and confirming zero private instruction text or raw home path appears in the serialized result.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/instruction_budget.py
    Success: no issues found in 1 source file
    (exit code 0)

    $ python3 -c '... evaluate_instruction_budget(Path("."), home_dir=iso_home, env={}) ...'
    codex_spec_version: codex-cli 0.180.0 (developers.openai.com/codex/guides/agents-md; codex-rs/core/src/agents_md.rs)
    total_bytes: 56756
    aw_block_bytes: 37865
    project_owned_bytes: 18891
    effective_limit_bytes: 32768
    excess_bytes: 23988
    remaining_bytes: 0
    limit_state: estimated
    primary_cause: aw_excess
    first_affected_file: AGENTS.md
    omitted_later_files: ()
    raw_home_in_serialized: False
    prose_in_serialized: False
    (exit code 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instruction_budget.py -v` covering all boundary, override, empty-file fallthrough, fallback-filename, traversal-rejection, worktree, multibyte, CRLF, missing/unreadable, 3.9/3.10 TOML fallback parser, raised/disabled/estimated/unknown, privacy, and read-only tests with 0 unlisted slow tests, plus `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_instruction_budget.py -v --durations=0
    collected 17 items

    tests/test_instruction_budget.py::test_lf_and_crlf_aw_block_attribution_and_inline_marker_safety PASSED [  5%]
    tests/test_instruction_budget.py::test_python_39_310_fallback_toml_parser_directly PASSED [ 11%]
    tests/test_instruction_budget.py::test_unreadable_eligible_file_simulated_permission_error PASSED [ 17%]
    tests/test_instruction_budget.py::test_git_worktree_dot_git_file_root_and_no_git_fallback PASSED [ 23%]
    tests/test_instruction_budget.py::test_codex_config_precedence_raised_disabled_and_malformed PASSED [ 29%]
    tests/test_instruction_budget.py::test_privacy_redaction_and_read_only_invariants PASSED [ 35%]
    tests/test_instruction_budget.py::test_primary_cause_all_four_outcomes PASSED [ 41%]
    tests/test_instruction_budget.py::test_codex_exact_32768_byte_boundaries PASSED [ 47%]
    tests/test_instruction_budget.py::test_unreadable_eligible_file_posix_chmod_000 PASSED [ 52%]
    tests/test_instruction_budget.py::test_current_checkout_read_only_and_git_status_unchanged PASSED [ 58%]
    tests/test_instruction_budget.py::test_multibyte_utf8_counts_bytes_not_characters PASSED [ 64%]
    tests/test_instruction_budget.py::test_unknown_cap_host_reports_bytes_without_inventing_threshold PASSED [ 70%]
    tests/test_instruction_budget.py::test_second_nested_file_after_exact_32768_exhaustion PASSED [ 76%]
    tests/test_instruction_budget.py::test_missing_instruction_files_reported_cleanly PASSED [ 82%]
    tests/test_instruction_budget.py::test_fallback_filenames_and_traversal_rejection PASSED [ 88%]
    tests/test_instruction_budget.py::test_multi_file_partial_truncation_and_multiple_omitted_files PASSED [ 94%]
    tests/test_instruction_budget.py::test_override_precedence_and_zero_byte_fallthrough PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 17 passed in 0.50s ==============================

    $ python3 -m mypy agent_workflows
    Success: no issues found in 264 source files
    (exit code 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4015 passed, 1 skipped, 7 warnings in 29.65s
    (exit code 0)

    $ aw check
    AW check  all                                                           17801 ms
    ✓ CONFORMS  4439 all checked
    errors  0   warnings  0   info  49
    (exit code 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 12ced-top60 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/instruction_budget.py` and `tests/test_instruction_budget.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 12ced-top60 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 12ced-top60 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

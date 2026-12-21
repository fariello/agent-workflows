---
id: 12ced-top60
status: to-review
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
    B -->|Yes (Codex)| D["Resolve project_doc_max_bytes and fallback filenames from config"]
    D --> E{"Limit <= 0?"}
    E -->|Yes| F["Classify limit_state = disabled"]
    E -->|No| G["Walk git root to cwd selecting at most one eligible file per directory"]
    G --> H["Accumulate UTF-8 bytes and AW aw:block contribution"]
    H --> I{"Total > effective limit?"}
    I -->|Yes| J["Identify first affected file, excess bytes, omitted later files, and attribution"]
    I -->|No| K["Report remaining bytes and clean budget status"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement Codex and multi-host instruction-byte calculator

- [ ] E-01 Create `agent_workflows/instruction_budget.py` implementing verified Codex discovery rules, read-only configuration parsing, and structured budget reporting.
  1. Record the verified Codex documentation and loader reference version in module constants (`CODEX_DEFAULT_MAX_BYTES = 32768`, `CODEX_PRIMARY_FILENAMES = ("AGENTS.override.md", "AGENTS.md")`), citing the documented Codex project-instruction discovery behavior (root-to-cwd directory chain from Git root or fallback cwd; in each directory pick the first non-empty file matching `AGENTS.override.md`, then `AGENTS.md`, then configured `project_doc_fallback_filenames`, never combining mutually exclusive alternatives in the same directory).
  2. Implement read-only configuration resolution for Codex (`~/.codex/config.toml` and repo-local `.codex/config.toml` when present, honoring `CODEX_HOME` if set) using Python 3.11+ `tomllib` with a Python 3.9/3.10 stdlib-only fallback parser for top-level `project_doc_max_bytes` and `project_doc_fallback_filenames` (zero new runtime dependencies, preserving DECISIONS D138). Classify `limit_state` strictly into four states: `verified` (explicit config value parsed), `estimated` (documented 32,768-byte default used because local overrides were absent or unreadable, with clear note), `disabled` (`project_doc_max_bytes <= 0`), and `unknown` (hosts without verified documented byte caps, reporting measurable file sizes without inventing a threshold or claiming loading succeeded).
  3. Measure raw UTF-8 bytes on disk (preserving platform line endings and multibyte UTF-8 characters), attribute `aw_block_bytes` (including outer `<!-- aw:block -->` and `<!-- /aw:block -->` markers, excluding trailing newline after closer, using `engine.parse_aw_block` semantics) separately from `project_owned_bytes`, identify the `first_affected_file`, `excess_bytes` or `remaining_bytes`, exact list of `omitted_later_files` (including a later eligible file when earlier files exhaust the limit exactly), unreadable/missing file diagnostics, and `primary_cause` (`aw_excess`, `project_owned`, `combined`, or `none`). Never return private instruction file contents in any structured result field.
  - Depends on: none
  - Expected outcome: `agent_workflows/instruction_budget.py` deterministically evaluates eligible instruction bytes across all four limit states, handles missing/unreadable files gracefully, and never mutates the filesystem or returns private prose.
  - Execution state: pending

### Task group 2: Cover all boundary, precedence, encoding, and host-config cases

- [ ] E-02 Create `tests/test_instruction_budget.py` testing every R4 boundary, precedence, encoding, config, and host case.
  1. Test exact boundary conditions against `32,768` bytes: one byte below (32,767: clean, 1 byte remaining), exact limit (32,768: clean, 0 bytes remaining), one byte above (32,769: truncation risk, 1 excess byte), and a second eligible nested file after exact 32,768-byte exhaustion (second file reported as omitted).
  2. Test encoding and filesystem edge cases: multibyte UTF-8 characters (e.g., 3-byte/4-byte characters where byte count exceeds character count), LF versus CRLF line endings, missing instruction files, unreadable file permissions (e.g., `chmod 0o000` skipped when running as root), `AGENTS.override.md` overriding `AGENTS.md` in the same directory without double-counting, configured `project_doc_fallback_filenames`, and attribution distinguishing excess AW block (> 8,192 bytes) from a long project-owned file with a compact AW block.
  3. Test configuration and host states: raised limit in `config.toml` (`verified`, clean), disabled setting (`project_doc_max_bytes = 0`, `limit_state == "disabled"`), absent/unreadable config (`limit_state == "estimated"`), unknown-cap host (`limit_state == "unknown"`, reports measurable bytes without inventing a threshold or failing), privacy invariant (result dict/JSON never contains sentinel text from the user's prose), and read-only invariant (checkout files and `git status` remain byte-identical). Mark fast tests `@pytest.mark.core`.
  - Depends on: E-01
  - Expected outcome: `tests/test_instruction_budget.py` passes every R4 boundary and configuration test, `python3 -m mypy agent_workflows` passes, and bare `python3 -m pytest` passes.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Target Python floor is `>=3.9` (`pyproject.toml`), with mypy targeting `python_version = "3.10"`; do not require `tomllib` unconditionally at import time without a 3.9/3.10 stdlib fallback.
- Runtime dependencies are restricted to `filelock>=3` (`pyproject.toml`, DECISIONS D138); do not add `tomli` or other third-party packages.
- Reuse `agent_workflows/engine.py::parse_aw_block` for AW-managed marker parsing rather than writing a conflicting regex.
- Run tests bare with `python3 -m pytest`; commit through `aw commit 12ced-top60 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `agent_workflows/oc_models.py::_probe_codex` already inspects `~/.codex/config.toml` using stdlib line parsing without third-party TOML libraries. | `agent_workflows/oc_models.py` | Using `tomllib` when available (Python 3.11+) with a stdlib fallback parser keeps full Python 3.9/3.10 compatibility and follows repo conventions. |
| F-02 | `agent_workflows/engine.py::parse_aw_block` handles well-formed, malformed, and missing `<!-- aw:block -->` markers consistently across the codebase. | `agent_workflows/engine.py::parse_aw_block` | Reusing `parse_aw_block` prevents divergence between installer byte counts and doctor diagnostics. |

## Proposed changes (ordered, validatable)

1. Implement `agent_workflows/instruction_budget.py` with Codex discovery precedence, read-only config parsing, four-state limit classification, UTF-8 byte attribution, and privacy-safe result dataclasses (E-01).
2. Add comprehensive boundary, precedence, encoding, config, and host tests in `tests/test_instruction_budget.py` (E-02).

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

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m mypy agent_workflows/instruction_budget.py` output (exit 0) and a Python invocation evaluating the current repo root under Codex default rules showing total bytes, AW bytes, remaining/excess bytes, `limit_state`, and zero private text leaked.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instruction_budget.py -v` covering all boundary, override, fallback, multibyte, CRLF, missing/unreadable, raised/disabled/unknown, and read-only tests, plus `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 12ced-top60 -- <paths>` and finalize via `aw ipd finalize 12ced-top60`.

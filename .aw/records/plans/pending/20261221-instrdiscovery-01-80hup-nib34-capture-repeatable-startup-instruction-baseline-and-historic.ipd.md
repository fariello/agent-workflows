---
id: 80hup-nib34
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/80hup-nib34.jsonl; use `aw show 80hup-nib34`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Capture repeatable startup instruction baseline and historical truncation fixture

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Establish a repeatable startup-instruction baseline before any generator edit (backlog `40web-nos22` R1 and A1). Record the current checkout state, Agent Workflows (AW) version, installed host versions, install options, root and nested instruction paths, and UTF-8 byte measurements for `AGENTS.md` and its `aw:block` sections. Freeze a self-contained synthetic control snapshot reproducing the 32,768-byte default Codex cutoff across four repository shapes without depending on an old Git checkout or private external repositories.

```mermaid
erDiagram
    BASELINE_MODULE ||--|| CONTROL_SNAPSHOT : generates
    BASELINE_REPORT ||--|| CONTROL_SNAPSHOT : summarizes
    CONTROL_SNAPSHOT ||--o{ SYNTHETIC_REPO : defines
    BASELINE_TESTS ||--|| BASELINE_MODULE : verifies
    BASELINE_TESTS ||--|| CONTROL_SNAPSHOT : validates
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement baseline measurement and synthetic cutoff helpers

- [x] E-01 Create `agent_workflows/walktest_baseline.py` to measure startup instruction bytes, trace AW instruction-loading surfaces, and materialize four synthetic repository fixtures.
  1. Implement pure, stdlib-only measurement functions that read raw UTF-8 bytes of an instruction file. Locate the opening `<!-- aw:block -->` and matching closing `<!-- /aw:block -->` markers on standalone lines using `agent_workflows/engine.py::parse_aw_block` (`AwCommentStyle.match_body`) semantics over raw line spans so LF and CRLF byte offsets stay exact and inline prose mentions of `<!-- /aw:block -->` never terminate the block early. Include both outer comment markers and exclude the line break after the closing marker. Compute UTF-8 byte lengths for the whole file, `aw:block`, `aw:pointer`, `aw:reporting`, marker/separator overhead, and each `###` subsection inside `aw:pointer`, plus SHA-256 digests of `aw:pointer` and `aw:reporting`. Slice the first `limit_bytes` (default 32,768) safely on valid UTF-8 codepoint boundaries (never raising `UnicodeDecodeError` when `limit_bytes` splits a multi-byte character) to identify the last visible instruction line and the first omitted heading or requirement under both LF and CRLF line endings. Handle missing, unclosed, or ambiguous markers cleanly with explicit structured status fields.
  2. Implement `capture_baseline_snapshot(repo_root: Path, *, probe_hosts: bool = True, env: Optional[Mapping[str, str]] = None, home_dir: Optional[Path] = None) -> dict[str, Any]` (proposed). Record the current Git commit, AW package version (`agent_workflows/versioning.py::resolve_version`), default install options (`agent_workflows/engine.py::install_into_repo`), root and nested instruction paths, relevant host configuration paths (sanitized with `$HOME` or repo-relative notation; never reading secret or private config contents), and exact `AGENTS.md` and `aw:block` byte counts. When `probe_hosts` is `True`, probe installed host CLI versions on the supplied `PATH` using fixed argv lists, `shell=False`, and short timeouts without failing on absent binaries, non-zero exits, or timeouts, and sanitize any local paths in captured output. Render and store the verbatim baseline `aw:block` string (excluding the trailing line break per R1), section bodies, section SHA-256 digests, and `###` subsection breakdowns from `agent_workflows/engine.py::agents_managed_block` for `target_layout="aw"` (both default and `records_backend="companion"`) and `target_layout="legacy"`. Never mutate `repo_root` and never read private or sibling repositories outside `repo_root`.
  3. Implement synthetic fixture builders that materialize the four R1 control shapes into a caller-supplied destination directory: (a) a normal small repository, (b) a project with project-specific build and test rules placed after `aw:block` (matching the historical VeraClavis ordering and ~2,213-byte user-prose profile without accessing VeraClavis), (c) a project with project-specific rules placed before `aw:block`, and (d) a nested subproject repository with a root `AGENTS.md` and a subproject `AGENTS.md`.
  - Depends on: none
  - Expected outcome: `agent_workflows/walktest_baseline.py` computes deterministic UTF-8 byte measurements with standalone-line marker matching and UTF-8 boundary-safe slicing, reproduces the 32,768-byte cutoff on both LF and CRLF inputs, captures sanitized snapshots without modifying `repo_root`, and builds all four synthetic control repositories.
  - Execution state: performed

### Task group 2: Freeze the reproducible baseline control and report

- [x] E-02 Generate and commit `tests/fixtures/instrdiscovery/baseline_control.json` and `tests/fixtures/instrdiscovery/baseline_report.md`.
  1. Run `agent_workflows/walktest_baseline.py` against the current checkout before any pointer reduction and write the frozen control snapshot to `tests/fixtures/instrdiscovery/baseline_control.json`. Include top-level keys for `schema_version`, `git_commit`, `aw_version`, `host_versions`, `install_options`, `instruction_paths`, `host_config_paths`, `agents_md_measurements`, `installed_fresh_measurements` (actual installed LF and CRLF bytes from a temporary `engine.install_into_repo`), `managed_blocks` (`aw`, `aw_companion`, and `legacy` full blocks, `pointer` and `reporting` bodies, section SHA-256 hashes, and `###` subsection lists/byte counts consumed by Orders 02, 03, 04, and 11), `synthetic_profiles` (including the VeraClavis-equivalent byte profile), and `cutoff_measurements` (LF and CRLF last visible line and first omitted heading).
  2. Write `tests/fixtures/instrdiscovery/baseline_report.md` per `.aw/system/workflows/technical-writing/technical-writing.md`. Document four required R1 areas: (a) the current commit, AW version, observed host versions, default install options, instruction paths, and a recheck of the linked historical assumptions in backlog `40web-nos22` (comparing current checkout bytes against the `b8fad49b` measurements and citing existing working tests where later code already covers part of a requirement); (b) the trace from `agent_workflows/engine.py::agents_pointer_prose` through `agents_managed_sections`, `agents_managed_block`, `merge_aw_block`, `update_agents_pointer`, `install_into_repo`, `tools/regen_agents_block.py::reconcile`, and `uninstall_repo`, separating AW-owned from user-owned bytes; (c) the complete inventory of direct sessions, native commands (`.opencode/commands/`, `.claude/commands/`, `.agents/skills/`), runner prompts (`agent_workflows/runner_shared.py`, `agent_workflows/runners/`), native host files (where present, such as `CLAUDE.md` and `GEMINI.md`), fallback files, and configuration showing what loads automatically, what the agent must request, and what AW enforces in software; and (d) the reproduced 32,768-byte cutoff measurements (last visible instruction and first missed requirement) for both the checked-out `AGENTS.md` and actual fresh-installed bytes under LF and CRLF, noting explicitly that the prefix exercise models a single eligible root file while override and nested-file selection are evaluated separately in Order 05 (`12ced-top60`).
  3. Run `aw sanitize --agent` and confirm zero local-path, username, or machine-identifier leaks in both new fixture files (replace any machine-local home path with `$HOME` or repo-relative notation).
  - Depends on: E-01
  - Expected outcome: `tests/fixtures/instrdiscovery/baseline_control.json` and `tests/fixtures/instrdiscovery/baseline_report.md` exist, match the live pre-reduction checkout, pass `aw sanitize --agent`, and allow all downstream children to compare against the pre-change baseline without reading an old Git revision.
  - Execution state: performed

### Task group 3: Add behavioral tests pinning the baseline and historical cutoff

- [x] E-03 Add behavioral tests in `tests/test_instrdiscovery_baseline.py` verifying the baseline helper, the frozen control snapshot, and the four synthetic fixtures.
  1. Test `agent_workflows/walktest_baseline.py` directly on `tests/fixtures/instrdiscovery/baseline_control.json`. Verify that the frozen baseline `aw:block` (`aw` and `legacy` layouts) exceeds 32,768 UTF-8 bytes, that slicing the first 32,768 bytes truncates inside the managed block before `<!-- aw:reporting -->` and before project-specific rules placed after `aw:block`, and that CRLF line endings shift the cutoff earlier by the exact newline byte delta. Also test multi-byte UTF-8 boundary slicing (when byte 32,768 lands inside a multi-byte character) and missing, unclosed, inline-prose, and ambiguous `aw:block` marker cases.
  2. Test all four synthetic repository fixtures (normal small repository, rules-after-block, rules-before-block, nested subproject). Verify that rules placed before the block survive the 32,768-byte prefix while rules placed after the frozen long block are omitted, that the normal small repository contains minimal user text, and that the nested subproject fixture materializes distinct root and subproject `AGENTS.md` files.
  3. Test that `capture_baseline_snapshot` does not modify any file in the inspected checkout, never reads sibling repositories outside `repo_root`, sanitizes injected `home_dir` paths to `$HOME`, and succeeds when optional host CLIs are absent from an injected empty `PATH` or when `probe_hosts=False`. Mark fast tests `@pytest.mark.core` and keep every test case under 2.0 seconds so zero unlisted slow tests are reported.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_instrdiscovery_baseline.py` passes with zero unlisted slow tests, `python3 -m mypy agent_workflows` passes, bare `python3 -m pytest` passes, and `aw sanitize --agent` exits 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). Use `-o addopts=""` only for narrowed single-file runs.
- Tests must assert on observable behavior, outputs, exit codes, and side effects; never inspect production source code with `ast`, `inspect`, regex, or line counts (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`).
- Commit through `aw commit 80hup-nib34 -- <paths>`; never use raw `git commit` and never push.
- Runtime modules under `agent_workflows/` must use the Python standard library (Python 3.9+ compatible) and existing declared dependencies only (`pyproject.toml`, `DECISIONS.md` D138).
- Run `aw sanitize --agent` on any committed fixture or report to confirm no machine-local paths or usernames leak.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | At review time (`2026-12-23`), `AGENTS.md` is 56,756 UTF-8 bytes and its `<!-- aw:block -->` region (including outer comment markers, excluding trailing newline) is 37,865 UTF-8 bytes (`aw:pointer` 35,304 bytes in `aw` layout, 33,771 in `legacy`, 35,940 in `aw` companion; `aw:reporting` 2,482 bytes via `reporting_contract.contract_text()`, 2,481 bytes parsed body; marker/separator overhead 79 bytes against `contract_text()` or 80 bytes against parsed bodies). | `AGENTS.md`, `agent_workflows/engine.py::agents_managed_block`, `agent_workflows/reporting_contract.py::contract_text` | The managed block alone exceeds the 32,768-byte default Codex allowance by 5,097 bytes before any project-specific heading begins. Execution re-derives exact live bytes from the checkout at run time. |
| F-02 | `AGENTS.md` contains literal `<!-- /aw:block -->` strings inside explanatory prose after the managed block (lines 276 and 307), while `engine.parse_aw_block` matches markers only on standalone lines via `AwCommentStyle.match_body`. | `AGENTS.md`, `agent_workflows/engine.py::parse_aw_block` | Baseline slicing must match `<!-- aw:block -->` and `<!-- /aw:block -->` on standalone lines over raw LF/CRLF byte spans rather than substring searching or searching from EOF. |
| F-03 | `agent_workflows/engine.py::agents_pointer_prose` is the single generator source for `aw:pointer` (`target_layout="aw"` or `"legacy"`, optional `records_backend="companion"`), `agent_workflows/reporting_contract.py::contract_text` is the single source for `aw:reporting`, and `agents_managed_block` appends a trailing newline. | `agent_workflows/engine.py::agents_managed_sections`, `agent_workflows/engine.py::agents_managed_block`, `agent_workflows/reporting_contract.py::contract_text` | Freezing the exact rendered baseline output (stripped of its trailing newline per R1) plus section bodies, SHA-256 hashes, and subsection breakdowns in `baseline_control.json` serves all downstream Set `instrdiscovery` consumers independent of later generator edits or external repos. |

## Proposed changes (ordered, validatable)

1. Add `agent_workflows/walktest_baseline.py` implementing standalone-line UTF-8 byte breakdown, boundary-safe LF/CRLF 32,768-byte cutoff reproduction, sanitized baseline snapshot capture, and the four synthetic R1 fixture builders (E-01).
2. Capture and commit `tests/fixtures/instrdiscovery/baseline_control.json` and `tests/fixtures/instrdiscovery/baseline_report.md` with live checkout measurements, historical assumption recheck, full generator trace, and instruction-surface inventory (E-02).
3. Add `tests/test_instrdiscovery_baseline.py` validating cutoff reproduction, UTF-8/marker edge cases, synthetic fixtures, and read-only sanitized snapshot capture (E-03).

## Deferred / out of scope (with reason)

- Mapping each individual obligation to its relocation destination and budget is owned by Set `instrdiscovery` Order 02 (`57wej-riz80`).
  - Carrier: 57wej-riz80
- Implementing the W1-W10 walk-test fixtures and offline scorer is owned by Set `instrdiscovery` Order 03 (`86qob-rep95`).
  - Carrier: 86qob-rep95
- Running live fresh-agent control trials against the frozen baseline snapshot is owned by Set `instrdiscovery` Order 04 (`99qoz-soc17`).
  - Carrier: 99qoz-soc17
- Editing `agent_workflows/engine.py::agents_pointer_prose` or `AGENTS.md` is owned by Orders 07 through 10 (`28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`).
  - Carrier: 28nah-roh83

## Scope check

- Over-scope: none. This plan creates only the baseline helper module, the frozen baseline control artifacts, and their unit tests; it does not edit `engine.py`, `AGENTS.md`, or `doctor.py`.
- Under-scope: none for R1 baseline capture and synthetic cutoff reproduction.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py -v`
- Leak check: `aw sanitize --agent`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: this plan records the pre-change baseline and synthetic control fixtures; operator documentation is updated in Order 14 (`98zin-fuy39`) after all features ship.

## Open questions

None open. All baseline measurement rules, synthetic fixture shapes, and marker-counting boundaries are specified in backlog `40web-nos22` R1.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m mypy agent_workflows/walktest_baseline.py` output (exit 0) and a Python snippet invoking `agent_workflows/walktest_baseline.py::capture_baseline_snapshot` (proposed) and all four synthetic fixture builders into a temp directory, printing exact re-derived UTF-8 byte counts for `AGENTS.md`, `aw:block`, `aw:pointer`, `aw:reporting`, `aw`/`aw_companion`/`legacy` layouts, the LF and CRLF 32,768-byte cutoff lines, and the materialized synthetic repo files.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/walktest_baseline.py
    Success: no issues found in 1 source file

    === V-01 verification ===
    AGENTS.md: total=56756 aw:block=37865 aw:pointer=35304 aw:reporting=2481 overhead=80 (vs_contract=79)
    layout=aw: block=37865 crlf=38007 pointer=35304 reporting=2481 subs=17
    layout=aw_companion: block=38501 crlf=38646 pointer=35940 reporting=2481 subs=18
    layout=legacy: block=36332 crlf=36471 pointer=33771 reporting=2481 subs=16
    cutoff[lf]: line=105 last_heading='### Authoring and executing IPDs' tail='ed on the parent is therefore marked complete having never b' first_omitted_marker='<!-- aw:reporting -->' first_omitted_project='## Agent plans'
    cutoff[crlf]: line=105 last_heading='### Authoring and executing IPDs' tail='pre-transition E/V checkpoint, on the premise that the paren' first_omitted_marker='<!-- aw:reporting -->' first_omitted_project='## Agent plans'
    synthetic[normal_small]: files=['AGENTS.md', 'README.md'] total=37941 user_outside=76 first_omitted_proj='## Project commands'
    synthetic[rules_after_block]: files=['AGENTS.md', 'README.md'] total=40078 user_outside=2213 first_omitted_proj='## Repository test suites'
    synthetic[rules_before_block]: files=['AGENTS.md', 'README.md'] total=40078 user_outside=2213 first_omitted_proj=None
    synthetic[nested_subproject]: files=['AGENTS.md', 'README.md', 'subprojects/service_a/AGENTS.md'] total=37984 user_outside=119 first_omitted_proj='## Root repository build and test rules'
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste key summary fields from `tests/fixtures/instrdiscovery/baseline_control.json` (confirming `managed_blocks` for `aw`, `aw_companion`, and `legacy` match `engine.agents_managed_block` excluding trailing newline, plus section SHA-256 hashes and `###` subsection counts), the heading outline of `tests/fixtures/instrdiscovery/baseline_report.md` confirming all R1 recheck, trace, inventory, and fresh-installed LF/CRLF cutoff items are present, and `aw sanitize --agent` output confirming exit 0 with zero leaks.
  - Observed evidence:
    ```text
    === V-02 verification ===
    frozen[aw]: matches_engine=True block_bytes=37865 subs=17 pointer_sha256=7e59a5e6c99d7b42... reporting_sha256=a0cc4d683c28e58c...
    frozen[aw_companion]: matches_engine=True block_bytes=38501 subs=18 pointer_sha256=2cb7c57109fd7937... reporting_sha256=a0cc4d683c28e58c...
    frozen[legacy]: matches_engine=True block_bytes=36332 subs=16 pointer_sha256=ae8aedaaa2471494... reporting_sha256=a0cc4d683c28e58c...
    baseline_report.md headings:
      # Startup Instruction Baseline Report (Set `instrdiscovery`, Order 01)
      ## 1. Environment, Checkout State, and Historical Recheck
      ### 1.1 Checkout, package version, and default install options
      ### 1.2 Observed host CLI versions
      ### 1.3 Root, nested, and host configuration paths
      ### 1.4 Historical assumption recheck against `b8fad49b`
      ### 1.5 Existing working tests covering related requirements
      ## 2. Generator-to-Uninstall Trace and Ownership Boundary
      ### 2.1 Step-by-step trace
      ### 2.2 Separation of AW-owned and user-owned bytes (current checkout)
      ## 3. Complete Inventory of Instruction Surfaces and Enforcement
      ## 4. Reproduced 32,768-Byte Default Codex Cutoff (LF and CRLF)
      ### 4.1 Checked-out `AGENTS.md` vs. actual fresh-installed `AGENTS.md`
      ### 4.2 Synthetic control repository profiles (R1 four shapes)
      ## 5. Frozen `aw:pointer` Subsection Byte Breakdown (`aw` Layout)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12663,"findings":0,"evidence":["leak-scan"],"next":null}
    (Direct leak_sanitizer.scan_text with include_warn=True on agent_workflows/walktest_baseline.py, tests/fixtures/instrdiscovery/baseline_control.json, and tests/fixtures/instrdiscovery/baseline_report.md: 0 findings each.)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py -v` (confirming multi-byte UTF-8 boundary, marker edge cases, all four synthetic fixtures, and sanitized read-only snapshot capture pass with 0 unlisted slow tests), `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py -v
    collected 9 items
    tests/test_instrdiscovery_baseline.py::test_marker_edge_cases_missing_unclosed_inline_and_ambiguous PASSED [ 11%]
    tests/test_instrdiscovery_baseline.py::test_frozen_baseline_cutoff_lf_and_crlf_shift PASSED [ 22%]
    tests/test_instrdiscovery_baseline.py::test_capture_baseline_snapshot_read_only_sanitized_and_isolated PASSED [ 33%]
    tests/test_instrdiscovery_baseline.py::test_capture_baseline_snapshot_probe_hosts_false PASSED [ 44%]
    tests/test_instrdiscovery_baseline.py::test_multibyte_utf8_boundary_slicing PASSED [ 55%]
    tests/test_instrdiscovery_baseline.py::test_frozen_baseline_control_schema_and_overweight_blocks PASSED [ 66%]
    tests/test_instrdiscovery_baseline.py::test_capture_baseline_snapshot_empty_path PASSED [ 77%]
    tests/test_instrdiscovery_baseline.py::test_baseline_report_exists_and_matches_frozen_control_metrics PASSED [ 88%]
    tests/test_instrdiscovery_baseline.py::test_four_synthetic_control_fixtures PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 9 passed in 1.93s ===============================

    $ python3 -m mypy agent_workflows
    Success: no issues found in 263 source files

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3998 passed, 1 skipped, 7 warnings in 29.90s
    (exit code 0)

    $ aw check
    AW check  all                                                           23729 ms
    ✓ CONFORMS  4441 all checked
    errors  0   warnings  0   info  49
    (exit code 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 80hup-nib34 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/walktest_baseline.py`, `tests/fixtures/instrdiscovery/baseline_control.json`, `tests/fixtures/instrdiscovery/baseline_report.md`, and `tests/test_instrdiscovery_baseline.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 80hup-nib34 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 80hup-nib34 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

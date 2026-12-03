# IPD: Exempt literal legacy-timestamp test fixtures from m0001 citation rewriting

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), migration `m0001` step-3 citation rewriting (`agent_workflows/migrations/m0001_renames.py::plan_citation_rewrites`) rewrote literal legacy-timestamp test fixtures inside two Python test files (backlog `4t4kjv`): (1) `tests/test_m0001_renames.py` (`_DEFAULT_GITIGNORE`, `test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts`, and `test_apply_step3_protected_bytes_moves_idempotency_and_resume`), where stem literals `20260817-2124-01` and `20260808-0004-01` collided with real migrated repository files and caused 2 bare-core-gate failures on the migrated clone; and (2) `tests/test_installed_text_current.py::PRE_PLAN_RESEARCH_README_TEXT`, where rewriting `20260730-2152-01-agents-artifact-organization.spec.md` broke the frozen historical README's SHA-256 match in `test_upgrade_replaces_known_stale_readmes` (1 full-suite failure). `agent_workflows/migrations/m0001_discover.py::discover_citation_exemptions` currently misses `#`-prefixed Python string lines, synthetic slugs sharing a real legacy stem prefix, and frozen historical fixture strings outside `tests/*rename*.py`.
- Scope: Keep `m0001` generic and free of hardcoded repository paths (spec `4sd62s` C12): (1) extend `agent_workflows/migrations/m0001_discover.py::discover_citation_exemptions` and `agent_workflows/migrations/m0001_renames.py::_find_protected_spans` to honor a generic `# m0001: keep-legacy-fixture` comment directive (both single-line and triple-quoted block-constant forms) and to protect quoted string literals in `tests/*rename*.py` without truncating on `#` inside quoted strings; (2) mark `PRE_PLAN_RESEARCH_README_TEXT` in `tests/test_installed_text_current.py` with `# m0001: keep-legacy-fixture` and protect or decouple the colliding literal stems in `tests/test_m0001_renames.py` so `m0001` step 3 leaves both fixtures byte-identical; and (3) add behavioral regression tests in `tests/test_m0001_renames.py` verifying that `# m0001: keep-legacy-fixture` spans and `tests/*rename*.py` string fixtures remain byte-identical under `plan_citation_rewrites` and `apply_step3`.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-349-7qoo4v-exempt-literal-legacy-timestamp-test-fixtures-from-m0001-cit.ipd.md, agent_workflows/migrations/m0001_discover.py, agent_workflows/migrations/m0001_renames.py, tests/test_m0001_renames.py, tests/test_installed_text_current.py
- Item-Dependencies: executed:4xjdl3
- Status: to-review
- Review-Depth: standard
- Short-Description: Exempt literal legacy-timestamp test fixtures in test_m0001_renames.py and test_installed_text_current.py from m0001 step-3 citation rewriting
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: 4t4kjv
- Blocks-Release: next
- Set: metastore
- Order: 349
- Highest E allocated: 04
- Author: antigravity/gemini
- Id: 7qoo4v

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Ensure `m0001` step-3 citation rewriting leaves literal legacy-timestamp test fixtures in `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py` byte-identical on a migrated repository without hardcoding repository-specific paths in `m0001` (preserving spec `4sd62s` C12).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: generic fixture-protection support in `m0001_discover` and `m0001_renames`

- [ ] E-01 Extend `agent_workflows/migrations/m0001_discover.py` and `agent_workflows/migrations/m0001_renames.py` with a generic, repository-agnostic protection rule for literal test fixtures (no hardcoded repo filenames or legacy stems per spec `4sd62s` C12):
  1. Add a helper (for example `find_keep_legacy_fixture_spans(text: str) -> List[Tuple[int, int]]`) that detects `# m0001: keep-legacy-fixture` directives in Python files: when placed on a line, it protects that line; when placed on a line opening a triple-quoted string (`"""` or `'''`) or immediately preceding an assignment whose value opens a triple-quoted string, it protects the entire triple-quoted block through its closing delimiter.
  2. Wire those spans into `agent_workflows/migrations/m0001_renames.py::_find_protected_spans` (tagged with reason `"keep_legacy_fixture"`) so `plan_citation_rewrites` and `apply_step3` mask those byte ranges identically to `## Workflow history` and fenced code blocks, guaranteeing byte-identical preservation.
  3. Keep `agent_workflows/migrations/m0001_discover.py::discover_citation_exemptions` intact for existing misparse-trap and `tests/*rename*.py` behavior, and avoid touching lines that shift `.aw/system/cutover/metastore-code.cutover.patch` hunks in `m0001_renames.py` (or confirm `tests/test_metastore_cutover_code_patch.py` passes cleanly).
  - Depends on: none
  - Expected outcome: Any Python file line or triple-quoted block marked with `# m0001: keep-legacy-fixture` is masked during `plan_citation_rewrites` and asserted byte-identical by `apply_step3`.
  - Execution state: pending

### Task group 2: protect the colliding fixtures in both test modules

- [ ] E-02 Protect the two colliding test fixtures on `main`:
  1. In `tests/test_installed_text_current.py`, mark `PRE_PLAN_RESEARCH_README_TEXT` with `# m0001: keep-legacy-fixture` (preserving the exact string bytes and SHA-256 hash expected by `test_upgrade_replaces_known_stale_readmes`).
  2. In `tests/test_m0001_renames.py`, mark `_DEFAULT_GITIGNORE` and any literal fixture lines/blocks containing `20260817-2124-01` or `20260808-0004-01` with `# m0001: keep-legacy-fixture` (or switch the synthetic fixture stems in `test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts` and `test_apply_step3_protected_bytes_moves_idempotency_and_resume` to non-colliding synthetic timestamps while keeping the existing rename/exemption assertions intact).
  - Depends on: E-01
  - Expected outcome: Running `m0001_renames.plan_citation_rewrites` with a rename map containing this repository's real `20260817-2124-01-*`, `20260808-0004-01-*`, and `20260730-2152-01-agents-artifact-organization.spec.md` entries plans 0 substitutions inside `PRE_PLAN_RESEARCH_README_TEXT` and 0 substitutions inside `tests/test_m0001_renames.py`'s synthetic fixtures.
  - Execution state: pending

### Task group 3: behavioral tests and full validation

- [ ] E-03 Add behavioral tests in `tests/test_m0001_renames.py` proving that:
  1. `plan_citation_rewrites` and `apply_step3` leave both a single-line `# m0001: keep-legacy-fixture` Python fixture and a triple-quoted `# m0001: keep-legacy-fixture` constant block byte-identical even when they contain an exact old filename or legacy stem prefix from `rename_map`, while still rewriting an unmarked legacy citation in the same file.
  2. Running `plan_citation_rewrites` on a scratch copy of `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py` with a rename map containing the colliding stems (`20260817-2124-01-...`, `20260808-0004-01-...`, and `20260730-2152-01-agents-artifact-organization.spec.md`) produces 0 edits in both files (or leaves their fixture spans byte-identical).
  - Depends on: E-02
  - Expected outcome: New tests pass and directly prove the `5qyba0` E-04 failure mode cannot recur.
  - Execution state: pending

- [ ] E-04 Run `ruff 0.4.4` check/format verification on the 4 modified Python files, run `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and `python3 -m pytest -m "" tests/test_installed_text_current.py`, and run the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: All targeted tests (including unmarked `test_installed_text_current.py`), both cutover patch guard suites, `ruff 0.4.4` checks, and bare core pytest exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Spec `4sd62s` C12 forbids hardcoding repository-specific paths or filenames in `m0001` modules; any fixture protection mechanism in `m0001_discover.py` or `m0001_renames.py` must be a generic convention usable by any repository.
- `agent_workflows/migrations/m0001_discover.py`, `tests/test_m0001_renames.py`, and `tests/test_installed_text_current.py` are NOT patched by `.aw/system/cutover/metastore-code.cutover.patch`. `agent_workflows/migrations/m0001_renames.py` has 3 small hunks in `.aw/system/cutover/metastore-code.cutover.patch` (around `_GENERATED_MANIFEST_NAMES` and `plan_citation_rewrites`), so keep edits in `m0001_renames.py` well clear of those hunks and verify `tests/test_metastore_cutover_code_patch.py` passes cleanly.
- `tests/test_installed_text_current.py` is unmarked (not `pytest.mark.core`), so verifying it requires `-m ""`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `4t4kjv`) | `m0001` step-3 citation rewriting mutated `20260817-2124-01` and `20260808-0004-01` fixtures in `tests/test_m0001_renames.py` (2 core failures) and `20260730-2152-01-agents-artifact-organization.spec.md` in `tests/test_installed_text_current.py::PRE_PLAN_RESEARCH_README_TEXT` (1 full-suite SHA-256 failure). |

## Proposed changes (ordered, validatable)

1. E-01: Add generic `# m0001: keep-legacy-fixture` span detection in `agent_workflows/migrations/m0001_discover.py` and wire it into `agent_workflows/migrations/m0001_renames.py::_find_protected_spans`.
2. E-02: Mark `PRE_PLAN_RESEARCH_README_TEXT` in `tests/test_installed_text_current.py` and protect the colliding fixtures in `tests/test_m0001_renames.py`.
3. E-03: Add behavioral tests in `tests/test_m0001_renames.py` proving `# m0001: keep-legacy-fixture` preserves single-line and triple-quoted fixtures while rewriting unmarked citations.
4. E-04: Verify `ruff 0.4.4`, targeted tests, both cutover patch guards, and bare core pytest.

```mermaid
flowchart TD
    A["plan_citation_rewrites scans .py file"] --> B{"Line or triple-quoted block has # m0001: keep-legacy-fixture?"}
    B -->|Yes| C["Record ProtectedSpan (reason=keep_legacy_fixture)"]
    B -->|No| D["Apply normal citation rewrite rules"]
    C --> E["apply_step3 masks span and asserts byte-identical preservation"]
```

## Deferred / out of scope (with reason)

- Preserving legacy `Status` bullet remainders as `## Status-Note` (Order 350, `4kxuec`, backlog `nkg7am`).
  - Carrier: 4kxuec
- Full clone cutover rehearsal verifying 0 post-migration failures (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Covers only generic `# m0001: keep-legacy-fixture` protection, the two affected test files, and regression tests.
- Under-scope: none. Eliminates both core failures in `tests/test_m0001_renames.py` and the full-suite failure in `tests/test_installed_text_current.py`.

## Required tests / validation

- `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest -m "" tests/test_installed_text_current.py`
- `ruff 0.4.4` `check` and `format --check` on all 4 modified Python files
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- N/A: Extends existing step-3 protected-span machinery in a C12-compliant generic way without altering spec `4sd62s` contracts.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_discover.py agent_workflows/migrations/m0001_renames.py` showing `# m0001: keep-legacy-fixture` span detection wired into `_find_protected_spans` with zero hardcoded repo paths.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- tests/test_installed_text_current.py tests/test_m0001_renames.py` showing `PRE_PLAN_RESEARCH_README_TEXT` and the colliding `test_m0001_renames.py` fixtures protected without changing `PRE_PLAN_RESEARCH_README_TEXT`'s string bytes.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_m0001_renames.py -v` output (0 failed) quoting the new passing behavioral test(s) proving single-line and triple-quoted `# m0001: keep-legacy-fixture` preservation and unmarked citation rewriting.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `ruff --version` (`0.4.4`) check/format outputs (exit 0), `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (0 failed), `python3 -m pytest -m "" tests/test_installed_text_current.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:4xjdl3` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/migrations/m0001_discover.py`, `agent_workflows/migrations/m0001_renames.py`, `tests/test_m0001_renames.py`, and `tests/test_installed_text_current.py`. Never hardcode repository filenames in `m0001` modules (spec `4sd62s` C12) and never weaken an existing test assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 7qoo4v -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

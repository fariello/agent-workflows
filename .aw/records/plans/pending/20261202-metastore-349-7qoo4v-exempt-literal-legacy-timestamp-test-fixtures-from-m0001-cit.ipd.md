# IPD: Exempt literal legacy-timestamp test fixtures from m0001 citation rewriting

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), migration `m0001` step-3 citation rewriting (`agent_workflows/migrations/m0001_renames.py::plan_citation_rewrites`) mutated literal legacy-timestamp test fixtures inside two Python test files (backlog `4t4kjv`). In `tests/test_m0001_renames.py`, bare stem literals `20260817-2124-01` (in `_DEFAULT_GITIGNORE`) and `20260808-0004-01` (in `test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts` and `test_apply_step3_protected_bytes_moves_idempotency_and_resume`) collided with real migrated repository specs and caused 2 bare-core-gate failures on the migrated clone. In `tests/test_installed_text_current.py::PRE_PLAN_RESEARCH_README_TEXT`, rewriting `20260730-2152-01-agents-artifact-organization.spec.md` broke the frozen historical README's SHA-256 match in `tests/test_installed_text_current.py::InstalledTextCurrentTests.test_upgrade_replaces_known_stale_readmes` (1 full-suite failure). `agent_workflows/migrations/m0001_discover.py::discover_citation_exemptions` only exempts exact legacy filenames matching `old_name in text` in misparse-trap contexts or `tests/*rename*.py`, so it misses colliding bare legacy stems and frozen historical fixtures outside `tests/*rename*.py`.
- Scope: Keep `m0001` generic and free of hardcoded repository paths (spec `4sd62s` C12). First, add a stdlib `tokenize`-based helper in `agent_workflows/migrations/m0001_discover.py` to detect `# m0001: keep-legacy-fixture` comment directives in Python files (both inline single-line comments and standalone comment lines immediately preceding a logical statement such as a triple-quoted constant or parenthesized multiline assignment), and wire those spans into `agent_workflows/migrations/m0001_renames.py::_find_protected_spans` with reason `"keep-legacy-fixture"` before `history-section`, `verdict-line`, and `exemption` while keeping `discover_citation_exemptions` intact. Second, mark `PRE_PLAN_RESEARCH_README_TEXT` in `tests/test_installed_text_current.py` and the three colliding bare-stem fixture lines in `tests/test_m0001_renames.py` with `# m0001: keep-legacy-fixture` so `m0001` step 3 leaves both fixtures byte-identical. Third, add behavioral regression tests in `tests/test_m0001_renames.py` and verify linting, typing, cutover patch guards on the committed tree, and pytest suites.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-349-7qoo4v-exempt-literal-legacy-timestamp-test-fixtures-from-m0001-cit.ipd.md, agent_workflows/migrations/m0001_discover.py, agent_workflows/migrations/m0001_renames.py, tests/test_m0001_renames.py, tests/test_installed_text_current.py
- Item-Dependencies: executed:4xjdl3
- Status: approved
- Review-Depth: standard
- Readiness: go-pending-approval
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
- Approval: 2026-12-03, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 approved (aw set): status set to approved
- 2026-12-03 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-03 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003 FIXED
- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Ensure `m0001` step-3 citation rewriting leaves literal legacy-timestamp test fixtures in `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py` byte-identical on a migrated repository without hardcoding repository-specific paths in `m0001` (preserving spec `4sd62s` C12).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: generic fixture-protection support in `m0001_discover` and `m0001_renames`

- [ ] E-01 Extend `agent_workflows/migrations/m0001_discover.py` and `agent_workflows/migrations/m0001_renames.py` with a generic, repository-agnostic protection rule for literal Python test fixtures (zero hardcoded repository filenames or legacy stems per spec `4sd62s` C12):
  1. In `agent_workflows/migrations/m0001_discover.py`, add `find_keep_legacy_fixture_spans(text: str) -> List[Tuple[int, int, int]]` (returning sorted, non-overlapping `(start_offset, end_offset, start_line_no)` tuples) using Python's stdlib `tokenize.generate_tokens` (returning any spans collected before a `tokenize.TokenError` or `IndentationError` without raising on malformed files):
     - Match only real `tokenize.COMMENT` tokens matching `# m0001: keep-legacy-fixture` (for example `re.compile(r"^#\s*m0001:\s*keep-legacy-fixture\b")`), never text inside `tokenize.STRING` literals.
     - When the directive is an inline comment (code tokens precede it on the same physical line), protect that entire physical line (`(line_start, line_end, line_no)`).
     - When the directive is a standalone comment line (only whitespace precedes it on that line), protect from that directive line through the end of the immediately following logical statement (`tokenize.NEWLINE`, or end-of-file (EOF) if no trailing newline; do not protect if a blank line or EOF follows before any code token). Because `tokenize.NEWLINE` terminates only at bracket depth 0 outside multiline strings, this covers triple-quoted constants (`NAME = """\..."""`), parenthesized multiline string assignments (`NAME = (\n...\n)`), and single-line assignments without requiring an illegal comment after `"""\`.
     - Merge or skip overlapping spans so returned intervals are strictly non-overlapping and sorted by `start_offset`.
  2. In `agent_workflows/migrations/m0001_renames.py::_find_protected_spans`, wire `find_keep_legacy_fixture_spans` for `.py` files (`rel_posix.endswith(".py")`) as priority 0 (before step 1 `history-section`, step 2 `verdict-line`, and step 3 `exemption`), tagging each span with reason `"keep-legacy-fixture"` (matching existing kebab-case reasons) and adding its `(start, end)` to `covered`. Update step 1 (`history-section`) to skip any line overlapping `covered` so a protected Python fixture containing a `## Workflow history` line cannot create overlapping spans or corrupt `_mask_protected_spans`.
  3. Keep `agent_workflows/migrations/m0001_discover.py::discover_citation_exemptions` intact for existing misparse-trap and `tests/*rename*.py` behavior. Keep edits in `agent_workflows/migrations/m0001_renames.py` inside `_find_protected_spans` (well clear of the three `.aw/system/cutover/metastore-code.cutover.patch` context windows around lines 57-62, 1106-1114, and 1155-1166).
  - Depends on: none
  - Expected outcome: Any Python line or logical statement marked with `# m0001: keep-legacy-fixture` is masked as a non-overlapping `"keep-legacy-fixture"` `ProtectedSpan` during `plan_citation_rewrites` and verified byte-identical by `apply_step3`, while unmarked citations and existing exemptions work unchanged.
  - Execution state: pending

### Task group 2: protect the colliding fixtures in both test modules

- [ ] E-02 Protect the colliding literal test fixtures on `main` using `# m0001: keep-legacy-fixture`:
  1. In `tests/test_installed_text_current.py`, add a standalone `# m0001: keep-legacy-fixture` comment line immediately before `PRE_PLAN_RESEARCH_README_TEXT = """\` (preserving the exact string bytes and historical SHA-256 hash expected by `InstalledTextCurrentTests.test_upgrade_replaces_known_stale_readmes`).
  2. In `tests/test_m0001_renames.py`, protect all three colliding bare-stem fixture locations without altering any string bytes or test assertions: place `# m0001: keep-legacy-fixture` immediately before `_DEFAULT_GITIGNORE = (` (or inline on its `# spec 20260817-2124-01 reference\n` line), inline on the ``f"Body cites {old_spec} and `20260808-0004-01`.\n\n"`` line in `test_plan_citation_rewrites_protects_spans_exemptions_fences_and_sums_counts`, and inline on the `f"- 2026-11-01 executed (bob): cites {old_spec} and 20260808-0004-01\n"` line (or standalone before `hist_block = (`) in `test_apply_step3_protected_bytes_moves_idempotency_and_resume`.
  - Depends on: E-01
  - Expected outcome: Running `m0001_renames.plan_citation_rewrites` and `apply_step3` with a rename map containing this repository's `20260817-2124-01-*`, `20260808-0004-01-*`, and `20260730-2152-01-agents-artifact-organization.spec.md` entries computes `0` masked substitutions (`substituted_by_file.get(rel, 0) == 0`) and leaves `PRE_PLAN_RESEARCH_README_TEXT` and all `tests/test_m0001_renames.py` fixtures byte-identical.
  - Execution state: pending

### Task group 3: behavioral tests and full validation

- [ ] E-03 Add behavioral regression tests in `tests/test_m0001_renames.py` (keeping any colliding bare stems in the new test literals protected with `# m0001: keep-legacy-fixture` so the file stays clean under self-scan) proving that:
  1. `plan_citation_rewrites` and `apply_step3` preserve byte-identically: (a) an inline single-line `# m0001: keep-legacy-fixture` Python fixture, (b) a standalone `# m0001: keep-legacy-fixture` triple-quoted constant block (including one that embeds Markdown code fences and a `## Workflow history` line, proving no span-overlap corruption), and (c) a standalone `# m0001: keep-legacy-fixture` parenthesized multiline string assignment, while still rewriting an unmarked legacy citation in the same Python file and recording `"keep-legacy-fixture"` in `unchanged_counts_by_reason`.
  2. A Python string literal whose text contains `"# m0001: keep-legacy-fixture"` does NOT falsely protect an unmarked legacy citation on that line or the next statement, and a `.py` file with malformed Python syntax does not crash `find_keep_legacy_fixture_spans` or `plan_citation_rewrites`.
  3. Copying live `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py` into a `tmp_path` scratch repository with a rename map containing colliding real legacy specs (`20260817-2124-01-records-taxonomy-cleanup.spec.md`, `20260808-0004-01-artifact-organization-plans-adopter.spec.md`, and `20260730-2152-01-agents-artifact-organization.spec.md`) yields `substituted_by_file.get(rel, 0) == 0` for both files under `plan_citation_rewrites` and leaves both files byte-identical after `apply_step3` (note: assert `substituted_by_file` and post-`apply_step3` bytes, NOT `CitationPlan.edits`, because `CitationPlan.edits` holds unmasked raw `RefEdit`s from `artifact_refs`).
  - Depends on: E-02
  - Expected outcome: New behavioral tests pass and directly prove the `5qyba0` F-01 failure mode and directive edge cases cannot recur.
  - Execution state: pending

- [ ] E-04 Run pre-commit-cache `ruff 0.4.4` (matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3` on `PATH`) `check`, `check --select F811 --target-version py312`, and `format --check` on the 4 modified Python files plus `python3 -m mypy agent_workflows`. Commit the 4 modified Python files via `aw commit 7qoo4v -- agent_workflows/migrations/m0001_discover.py agent_workflows/migrations/m0001_renames.py tests/test_m0001_renames.py tests/test_installed_text_current.py` so `HEAD` holds the modified `m0001_renames.py` (required because `tests/test_metastore_cutover_code_patch.py::_apply_on_temp_index` runs `git read-tree HEAD`), then run `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, `python3 -m pytest -m "" tests/test_installed_text_current.py`, and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: Pre-commit-cache `ruff 0.4.4`, `mypy`, the 4-file commit, both cutover patch guards against the new `HEAD`, targeted suites (including unmarked `tests/test_installed_text_current.py`), and bare core `pytest` all exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Spec `4sd62s` C12 forbids hardcoding repository-specific paths or filenames in `m0001` modules; any fixture protection mechanism in `m0001_discover.py` or `m0001_renames.py` must be a generic convention usable by any repository.
- `agent_workflows/migrations/m0001_discover.py`, `tests/test_m0001_renames.py`, and `tests/test_installed_text_current.py` are NOT patched by `.aw/system/cutover/metastore-code.cutover.patch`. `agent_workflows/migrations/m0001_renames.py` has 3 hunks in `.aw/system/cutover/metastore-code.cutover.patch` (around lines 57-62 `_GENERATED_MANIFEST_NAMES`, lines 1106-1114 `plan_citation_rewrites` manifest filter, and lines 1155-1166 `plan_citation_rewrites` scan loop). Editing `_find_protected_spans` (lines 773-883) leaves all 3 context windows untouched, and `tests/test_metastore_cutover_code_patch.py` checks `HEAD` via `git read-tree HEAD`, so committing the 4 Python files before running the cutover patch guard proves the patch still applies cleanly to the new `HEAD`.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached in the local pre-commit cache, distinct from `ruff 0.16.3` on `PATH`) and runs `static-type-gate-commit` (`mypy`) on staged `agent_workflows/*.py`.
- `tests/test_installed_text_current.py` has no `pytestmark` (it is not `pytest.mark.core`), so bare `python3 -m pytest` deselects it per `conftest.py::pytest_collection_modifyitems`; verifying it requires naming the file explicitly (for example `python3 -m pytest -m "" tests/test_installed_text_current.py`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `4t4kjv`) | `m0001` step-3 citation rewriting mutated `20260817-2124-01` and `20260808-0004-01` fixtures in `tests/test_m0001_renames.py` (2 core failures) and `20260730-2152-01-agents-artifact-organization.spec.md` in `tests/test_installed_text_current.py::PRE_PLAN_RESEARCH_README_TEXT` (1 full-suite SHA-256 failure in `InstalledTextCurrentTests.test_upgrade_replaces_known_stale_readmes`). |

## Proposed changes (ordered, validatable)

1. E-01: Add stdlib `tokenize`-based `# m0001: keep-legacy-fixture` span detection (`find_keep_legacy_fixture_spans`) in `agent_workflows/migrations/m0001_discover.py` and wire it first in `agent_workflows/migrations/m0001_renames.py::_find_protected_spans` with reason `"keep-legacy-fixture"` and overlap protection in `history-section`.
2. E-02: Mark `PRE_PLAN_RESEARCH_README_TEXT` in `tests/test_installed_text_current.py` and the three colliding bare-stem fixture lines/blocks in `tests/test_m0001_renames.py` with `# m0001: keep-legacy-fixture`.
3. E-03: Add behavioral tests in `tests/test_m0001_renames.py` proving inline, triple-quoted (including embedded Markdown fences and `## Workflow history`), and parenthesized `# m0001: keep-legacy-fixture` fixtures stay byte-identical while unmarked citations rewrite, string-literal directive mentions do not false-trigger, malformed Python syntax does not crash, and scratch copies of both real test files produce `0` masked substitutions and remain byte-identical under `apply_step3`.
4. E-04: Verify pre-commit-cache `ruff 0.4.4` and `mypy`, commit the 4 Python files to `HEAD`, and run targeted tests, both cutover patch guards against `HEAD`, and bare core `pytest`.

```mermaid
flowchart TD
    A["plan_citation_rewrites scans .py file"] --> B{"tokenize finds # m0001: keep-legacy-fixture comment?"}
    B -->|Inline comment| C["Record ProtectedSpan for physical line (reason=keep-legacy-fixture)"]
    B -->|Standalone comment before statement| D["Record ProtectedSpan through tokenize.NEWLINE (reason=keep-legacy-fixture)"]
    B -->|No| E["Apply history-section, verdict-line, exemption, and normal citation rewrite rules"]
    C --> F["Skip covered spans in later detectors; apply_step3 masks span and asserts byte-identical preservation"]
    D --> F
```

## Deferred / out of scope (with reason)

- Preserving legacy `Status` bullet remainders as `## Status-Note` (Order 350, `4kxuec`, backlog `nkg7am`).
  - Carrier: 4kxuec
- Full clone cutover rehearsal verifying 0 post-migration failures (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Covers only generic `# m0001: keep-legacy-fixture` protection, the two affected test files, and regression tests.
- Under-scope: none. Eliminates both core failures in `tests/test_m0001_renames.py` and the full-suite failure in `tests/test_installed_text_current.py`, including non-overlapping span safety and committed-`HEAD` cutover patch verification.

## Required tests / validation

- Pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) on all 4 modified Python files and `python3 -m mypy agent_workflows`
- After committing the 4 Python files to `HEAD`: `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest -m "" tests/test_installed_text_current.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- N/A: Extends existing step-3 protected-span machinery in a C12-compliant generic way without altering spec `4sd62s` contracts.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_discover.py agent_workflows/migrations/m0001_renames.py` (or `git show HEAD -- ...` after the E-04 code commit) showing `tokenize`-based `find_keep_legacy_fixture_spans` wired first into `_find_protected_spans` with reason `"keep-legacy-fixture"`, overlap protection in `history-section`, `discover_citation_exemptions` preserved intact, and zero hardcoded repo paths.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- tests/test_installed_text_current.py tests/test_m0001_renames.py` (or `git show HEAD -- ...` after the E-04 code commit) showing `PRE_PLAN_RESEARCH_README_TEXT` and the three colliding `tests/test_m0001_renames.py` fixture sites protected with `# m0001: keep-legacy-fixture` without changing fixture string bytes.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_m0001_renames.py -v` output (all collected tests passing, 0 failed) quoting the new passing behavioral tests proving inline, triple-quoted (with embedded fences/`## Workflow history`), and parenthesized `# m0001: keep-legacy-fixture` preservation, unmarked citation rewriting, non-triggering string-literal directive text, malformed-Python safety, and `0` masked substitutions plus byte-identical `apply_step3` preservation on scratch copies of `tests/test_m0001_renames.py` and `tests/test_installed_text_current.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, and `ruff format --check` outputs (all exit 0), `python3 -m mypy agent_workflows` output (exit 0), the 4-file `aw commit 7qoo4v` output and `git log -1 --stat`, `python3 -m pytest tests/test_m0001_renames.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output against the new `HEAD` (0 failed), `python3 -m pytest -m "" tests/test_installed_text_current.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:4xjdl3` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/migrations/m0001_discover.py`, `agent_workflows/migrations/m0001_renames.py`, `tests/test_m0001_renames.py`, and `tests/test_installed_text_current.py`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Never hardcode repository filenames in `m0001` modules (spec `4sd62s` C12) and never weaken an existing test assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 7qoo4v -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.

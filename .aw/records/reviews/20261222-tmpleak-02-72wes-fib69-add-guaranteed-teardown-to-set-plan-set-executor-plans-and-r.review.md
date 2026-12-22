---
subject: 72wes-fib69
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/72wes-fib69.jsonl; use `aw show 72wes-fib69`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 72wes-fib69

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Stacked a long noun phrase naming the eight suites and omitted defining `TMPDIR` on first use | Split into two concise sentences naming the 39 uncleaned `mkdtemp()` allocations, the eight suites, and defining `TMPDIR` on first use | Satisfies technical writing requirements 1, 2, and 4 (`PR-004`) |
| `E-03`, `## Proposed changes (ordered, validatable)` | Instructed wrapping `alias` in `SetOutcomeTests.test_run_set_outcome_tolerates_two_spellings_of_one_dir` with `TemporaryDirectory` or `addCleanup` | Clarified that `alias` is a symlink inside `Path(tempfile.mkdtemp())` and required wrapping its parent temporary directory (`with tempfile.TemporaryDirectory() as td: alias = Path(td) / "alias"`, or `addCleanup` on the parent before `os.symlink`) | Prevents calling `shutil.rmtree` on the symlink itself and leaking the parent `mkdtemp()` directory on pass or `skipTest` (`PR-001`) |
| `E-01`..`E-04`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` | Did not require registering `addCleanup` immediately after `mkdtemp()` before later setup steps, did not note missing `shutil` imports in six files, and miscounted `tests/test_research_archive.py` as 3 of 12 classes | Required immediate `addCleanup` registration before later setup steps, noted `import shutil` where needed, restricted cleanup to newly allocated temp dirs, and corrected Step 0 to 3 of 12 `mkdtemp()` sites across 11 classes | Guarantees teardown on partial `setUp` failure and aligns prose with codebase counts (`PR-002`, `PR-004`) |
| `## Proposed changes (ordered, validatable)` Mermaid flowchart | Placed `aw commit` inside node `V` before the `TMPDIR == 0` decision diamond | Split the isolated-`TMPDIR` check before the decision diamond and routed bare `python3 -m pytest` + `aw commit 72wes-fib69` onto the `Yes` branch | Aligns the flowchart with normative `E-05` execution order per technical writing requirement 12(d) (`PR-003`) |
| `E-05`, `## Required tests / validation`, `V-01`..`V-05` | Described isolated-`TMPDIR` pytest checks in prose without an exact command or `ls -A` listing and omitted bare-pytest flag guardrails | Added exact `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <modules>` and `ls -A <fresh-dir>` commands plus bare `python3 -m pytest` flag guardrails | Makes validation commands reproducible and checks dotfiles (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This plan modifies only temporary-directory teardown inside eight existing test files under `tests/`. No specification, CLI option, output format, file format, or configuration key changes.
2. No. None of the eight declared `scope_paths` touch modules guarding private data, commits, worktree isolation, merges to main, or the sandbox (`quickpipe.excluded_paths`).
3. Yes (moderate). Five execution items in one task group span eight distinct test modules (the `IPD-Z603` work-path guideline) with 39 uncleaned `tempfile.mkdtemp()` allocations as Order 02 of four-child Set `tmpleak`.
4. Yes. All eight modified test files are explicitly declared in `.aw/records/meta/72wes-fib69.jsonl` (`scope_paths`, unchanged during review).
5. No. Edits are reversible test-only teardown changes; any broken teardown or test failure is caught immediately by the isolated-`TMPDIR` pytest check and bare `python3 -m pytest`.
- Selected tier: `standard` (cross-module test teardown across eight suites and 39 allocation sites; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 27 citations before edit; re-verified after edit), backlog `.aw/records/backlog/graduated/20261222-tmpleak-01-40puz-wod72-tests-leak-tmp-inodes-mkdtemp.backlog.md`, orchestrator `.aw/records/plans/pending/20261222-tmpleak-00-10fet-voq47-coordinate-set-tmpleak-to-eliminate-pytest-tmp-inode-leaks.ipd.md`, sibling plans `66jop-cek67`, `70ris-cok76`, and `86cub-hap72` metadata logs (confirming strictly disjoint `scope_paths` and live carrier status), and all eight declared test files (`tests/test_ipd_set_plan.py`, `tests/test_ipd_set_executor.py`, `tests/test_exec_set_workflow.py`, `tests/test_plans_archive.py`, `tests/test_plans_index.py`, `tests/test_research_archive.py`, `tests/test_research_cmd_create.py`, `tests/test_research_index.py`) via full AST `mkdtemp` and temp-allocation audit.
- Verified that `tests/test_ipd_set_executor.py::_approved_manifest` (lines 83-141) resolves and compiles the manifest purely into memory before returning, so wrapping it in `with tempfile.TemporaryDirectory()` is safe without changing callers. Verified all 39 uncleaned `mkdtemp()` sites (`4 + 3 + 4 + 2 + 3 + 9 + 5 + 9`), zero `@pytest.mark.slow` or `@pytest.mark.livecorpus` markers on any of the eight files, and caught `PR-001` (`alias` symlink inside `mkdtemp()` parent in `tests/test_research_cmd_create.py:529`) and `PR-004` (11 classes / 12 `mkdtemp()` sites in `tests/test_research_archive.py`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (8 files) and `item_dependencies` (`none`) in `.aw/records/meta/72wes-fib69.jsonl`, `aw ipd lint --phase author --agent` (exit 0, 0 findings), `IPD-Q502` (no disguised prose preconditions), live-artifact re-derivation convention (zero hardcoded test counts), execution contract in `## Approval and execution gate` (all five required elements present and conformant), and isolated-`TMPDIR` zero-entry satisfiability (confirmed clean pytest exit removes `conftest.py::_AW_TEST_SANDBOX` via `atexit`).
- Fixed `PR-001` (symlink parent teardown trap in `E-03`), `PR-003` (Mermaid flowchart ordering defect), and `PR-004` (exact `TMPDIR` + `--basetemp` + `ls -A` command pattern and bare-pytest flag guardrails).

### Step R3

- Checked: full security and privacy rubric (authentication/authorization, secrets/trust boundaries, file-operation safety, sensitive-data exposure, privileged bypasses).
- No production code, credentials, network calls, or privilege boundaries are modified. Verified that every planned `shutil.rmtree(..., ignore_errors=True)` or `TemporaryDirectory` cleanup targets strictly freshly created temporary directories (explicitly fixing `PR-001` so cleanup targets the `mkdtemp()` parent directory rather than the `alias` symlink pointing at `self.root`) and reinforced temp-only cleanup in Step 0 conventions.

### Step R4

- Checked: correctness and partial-failure handling (caught `PR-001` symlink-parent leak and `PR-002` `setUp` partial-failure ordering across 25 `setUp` methods plus missing `shutil` imports in six files), architecture and KISS (reuses stdlib `unittest.TestCase.addCleanup` and `tempfile.TemporaryDirectory` with zero new abstractions or dependencies), anti-regression and invariants (preserves all assertions and existing `tearDown`-managed classes), right-sizing and conceptual density (5 single-concern mechanical E-items across 8 test files within `IPD-Z603` guidance; uniform pattern requires no further split), and `## Spec / documentation sync` truthfulness (`N/A` verified: test-fixture teardown only).

### Step S5

- Checked: `## Open questions` (`No open questions`), `## Deferred / out of scope (with reason)` carriers (`66jop-cek67`, `70ris-cok76`, `86cub-hap72` all verified live in `plans/pending/`), and all four Round 1 findings (`PR-001`..`PR-004`).
- All four findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero human decisions are required (`questions: []` in the outcome JSON), and one reversible scope-alignment decision (`D-1`) is recorded below.

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every revised section (`Goal`, `E-01`..`E-05`, `Step 0`, `Proposed changes`, `Required tests / validation`, `V-01`..`V-05`) for consistency, and introduced no new ambiguities or findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Symlink-parent temp-directory leak trap in `E-03` (R4/R3/R2) | `tests/test_research_cmd_create.py::SetOutcomeTests.test_run_set_outcome_tolerates_two_spellings_of_one_dir:529` | Line 529 allocates `alias = Path(tempfile.mkdtemp()) / "alias"` and symlinks `alias -> self.root` (or calls `self.skipTest`). `E-03` instructed wrapping `alias` with `TemporaryDirectory` or `addCleanup`; passing `alias` directly to `shutil.rmtree` fails on a symlink or deletes only the child while leaking the parent `mkdtemp()` directory on both passing and `skipTest` exits. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `E-03` and `Proposed changes` to require wrapping the parent temporary directory (`with tempfile.TemporaryDirectory() as td: alias = Path(td) / "alias"`, or registering `addCleanup(shutil.rmtree, alias_parent, True)` on the parent before `os.symlink`) rather than passing `alias` to `shutil.rmtree` (recommendation strength: `very strong`). |
| PR-002 | MEDIUM | IN-SCOPE | Partial-setup failure cleanup ordering and missing `shutil` imports (R4/R2) | `tests/test_ipd_set_executor.py::WorktreeLeaseV02.setUp:568`, `tests/test_ipd_set_plan.py:132`, `tests/test_plans_archive.py:73`, `tests/test_plans_index.py:68`, `tests/test_research_archive.py:68`, `tests/test_research_cmd_create.py:25`, `tests/test_research_index.py:101` | `E-01`..`E-04` relied on `addCleanup` running even when `setUp` raises partway through, but did not specify registering `addCleanup` immediately after `mkdtemp()` before `git init` or file creation in 25 `setUp` methods, and did not note that six of the eight files lack `import shutil`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`..`E-04`, Step 0, and `Proposed changes` to require registering `addCleanup` immediately after allocation before later setup steps, noting `import shutil` where `shutil.rmtree` is used, and restricting cleanup strictly to newly allocated temp dirs (recommendation strength: `strong`). |
| PR-003 | MEDIUM | IN-SCOPE | Mermaid flowchart disagrees with normative execution order (P/R2, technical writing req 12(d)) | `.aw/records/plans/pending/20261222-tmpleak-02-72wes-fib69-add-guaranteed-teardown-to-set-plan-set-executor-plans-and-r.ipd.md#Proposed changes (ordered, validatable)` | The flowchart bundled `aw commit` into node `V` before the `TMPDIR == 0` decision diamond, depicting a commit before leak verification and a retry loop back through `aw commit`, contradicting `E-05`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split the flowchart so the isolated-`TMPDIR` zero-leak check precedes the decision diamond and only the `Yes` branch proceeds to bare `python3 -m pytest` and `aw commit 72wes-fib69` (recommendation strength: `strong`). |
| PR-004 | LOW | IN-SCOPE | Technical writing clarity, class/site count accuracy, and exact validation commands (P/R1/R4) | `.aw/records/plans/pending/20261222-tmpleak-02-72wes-fib69-add-guaranteed-teardown-to-set-plan-set-executor-plans-and-r.ipd.md#Goal`, `#Project conventions discovered (Step 0)`, `#Required tests / validation`, `#Validation and cross-check (verify before reporting done)`; `tests/test_research_archive.py` | `## Goal` stacked a long noun phrase and omitted defining `TMPDIR`; Step 0 stated `test_research_archive.py` cleans 3 of 12 classes instead of 3 of 12 `mkdtemp()` sites across 11 classes; and `E-05`, `Required tests / validation`, and `V-01`..`V-05` omitted the exact `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir>` + `ls -A` pattern and bare-pytest flag guardrails. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `## Goal` into two clear sentences defining `TMPDIR`, corrected Step 0's count, added exact `TMPDIR` + `--basetemp` + `ls -A` commands across `E-05`, `Required tests / validation`, and `V-01`..`V-05`, and added bare-pytest flag guardrails (recommendation strength: `medium`). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-03` and `E-04` also convert the seven existing `tearDown`-managed `mkdtemp()` classes in `tests/test_research_archive.py` (3 classes) and `tests/test_research_index.py` (4 classes) to `addCleanup`? | Keep those seven `tearDown`-managed classes intact and restrict `E-03` and `E-04` to the uncleaned `mkdtemp()` sites. | Expand `E-03` and `E-04` to rewrite all seven existing `tearDown` classes to `addCleanup`. | `.aw/records/plans/pending/20261222-tmpleak-00-10fet-voq47-coordinate-set-tmpleak-to-eliminate-pytest-tmp-inode-leaks.ipd.md#Deferred / out of scope (with reason)` explicitly defers rewriting audited `setUp`/`tearDown` pairs across the repo, and Order 04 (`86cub-hap72`) contains abnormal exits via `suite_cache.py` scoped `TMPDIR`. | yes |

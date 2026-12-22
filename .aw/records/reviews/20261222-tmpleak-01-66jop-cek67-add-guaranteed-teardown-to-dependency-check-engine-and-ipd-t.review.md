---
subject: 66jop-cek67
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/66jop-cek67.jsonl; use `aw show 66jop-cek67`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 66jop-cek67

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Stacked a 16-word noun phrase naming the seven suites and did not define `TMPDIR` on first use | Split into two concise sentences naming the seven suites clearly and defining `TMPDIR` on first use | Satisfies technical writing requirements 1, 2, and 4 (`PR-004`) |
| `E-01`, `E-03`, `E-04`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` | Registered `addCleanup` in `HookRefusalTests.setUp` / `InstallWriterTests.setUp` / `ScaffoldTests.setUp` / `SyncTests.setUp` without requiring immediate registration before later setup steps or partial-setup cleanup inside `_mkrepo` / `_repo` | Required partial-setup exception cleanup inside `_mkrepo` (and `_tree` / `_repo`), immediate `addCleanup` registration before `_init_git` / `_init_project` / `run_scaffold`, and noting `shutil` / `contextlib` imports where needed | Guarantees teardown when `setUp` or helper setup raises partway through (`PR-001`, `PR-004`) |
| `E-02`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` | Listed `CollisionTests._identity_slot_normalization_tree` as leaking while omitting four actual leaking caller classes of `tests/test_check_engine.py::_tree` | Enumerated all 13 uncleaned direct `_tree` call sites across six classes, noted `_identity_slot_normalization_tree` already registers `addCleanup` (requiring only signature compatibility if `_tree` changes), and noted `SetidLengthTests._tree` already uses `TemporaryDirectory` | Corrects inaccurate caller census and prevents missed call sites or edits to the wrong `_tree` method (`PR-002`) |
| `## Proposed changes (ordered, validatable)` Mermaid flowchart | Placed `aw commit` inside node `V` before the `TMPDIR == 0` decision diamond | Split the isolated-`TMPDIR` check before the decision diamond and routed bare `python3 -m pytest` + `aw commit 66jop-cek67` onto the `Yes` branch | Aligns the flowchart with normative `E-05` execution order per technical writing requirement 12(d) (`PR-003`) |
| `E-05`, `## Required tests / validation`, `V-01`..`V-05` | Described isolated-`TMPDIR` pytest checks in prose without an exact command or `ls -A` listing | Added exact `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <modules>` and `ls -A <fresh-dir>` verification commands | Makes validation commands reproducible and verifies hidden dotfiles (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This plan modifies only temporary-directory teardown inside seven existing test files under `tests/`. No specification, CLI option, output format, file format, or configuration key changes.
2. No. None of the seven declared `scope_paths` touch modules guarding private data, commits, worktree isolation, merges to main, or the sandbox (`quickpipe.excluded_paths`).
3. Yes (moderate). Five execution items in one task group span seven distinct test modules (including 3,597-line `tests/test_check_engine.py` and 30+ allocation or helper call sites across table-driven loops) as Order 01 of four-child Set `tmpleak`.
4. Yes. All seven modified test files are explicitly declared in `.aw/records/meta/66jop-cek67.jsonl` (`scope_paths`, unchanged during review).
5. No. Edits are reversible test-only teardown changes; any broken teardown or assertion failure is caught immediately by the isolated-`TMPDIR` pytest check and bare `python3 -m pytest`.
- Selected tier: `standard` (cross-module test teardown spanning seven suites and three shared helpers; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 33 citations before edit; re-verified after edit), backlog `.aw/records/backlog/graduated/20261222-tmpleak-01-40puz-wod72-tests-leak-tmp-inodes-mkdtemp.backlog.md`, orchestrator `.aw/records/plans/pending/20261222-tmpleak-00-10fet-voq47-coordinate-set-tmpleak-to-eliminate-pytest-tmp-inode-leaks.ipd.md`, sibling plans `72wes-fib69`, `70ris-cok76`, and `86cub-hap72` metadata logs (confirming strictly disjoint `scope_paths` and live carrier status), `conftest.py`, `pyproject.toml`, and all seven declared test files (`tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_dependency_check.py`, `tests/test_check_engine.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lint.py`, `tests/test_plan_priority_required.py`, `tests/test_backlog.py`) via AST call-site audit.
- Found `PR-002`: `tests/test_check_engine.py::CollisionTests._identity_slot_normalization_tree` already registers `self.addCleanup(shutil.rmtree, root, True)` at line 1013, whereas 13 other direct calls to module-level `tests/test_check_engine.py::_tree` across six test classes leak without cleanup. All other cited symbols, prefixes (`aw_depgate_*`, `aw_depgate_inst_*`, `aw_depchk_*`), and call counts (6 `_mkrepo` call sites in `test_ipd_dependency_check.py`, 7 `mkdtemp` sites across `test_ipd_authoring.py` and `test_ipd_lint.py`, 15 `_repo` call sites in `test_plan_priority_required.py`, and 2 manual `TemporaryDirectory` calls in `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity`) matched the codebase exactly.

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (7 files) and `item_dependencies` (`none`) in `.aw/records/meta/66jop-cek67.jsonl`, `aw ipd lint --phase author --agent` (exit 0, 0 findings), `IPD-Q502` (no disguised prose preconditions), live-artifact re-derivation convention (zero hardcoded test counts), execution contract in `## Approval and execution gate` (all five required elements present and conformant, including non-halting scope-fence justification wording and conditional runner/standalone finalize ownership), and evidence feasibility for isolated-`TMPDIR` zero-leak verification.
- Verified empirically with a narrow targeted pytest run (`tests/test_backlog.py::BacklogMappingTests` under default `-n auto` with a fresh `TMPDIR` and external `--basetemp`) that pytest exits 0 with `TMPDIR_ENTRIES: []` (`conftest.py::_AW_TEST_SANDBOX` is removed by `atexit` on clean exit), confirming `V-01`..`V-05` zero-entry demands are satisfiable before Order 04 (`86cub-hap72`) runs. Verified no leaking tests in the seven modules carry `@pytest.mark.slow` or `@pytest.mark.livecorpus` markers that default `addopts` would deselect.
- Fixed `PR-003` (Mermaid flowchart ordering defect) and `PR-004` (exact `TMPDIR` + `--basetemp` + `ls -A` command pattern).

### Step R3

- Checked: full security and privacy rubric (authentication/authorization, secrets/trust boundaries, file-operation safety, sensitive-data exposure, privileged bypasses).
- No production code, credentials, network calls, or privilege boundaries are modified. The sole safety concern is destructive recursive deletion (`shutil.rmtree(..., ignore_errors=True)`); verified that every planned cleanup targets strictly freshly created `tempfile.mkdtemp()` or `tempfile.TemporaryDirectory()` roots and never repository or caller-supplied paths, and reinforced that invariant explicitly in Step 0 conventions.

### Step R4

- Checked: correctness and partial-failure handling (caught `PR-001` setup-failure cleanup gap in `_mkrepo` / `setUp` / `_tree` / `_repo`), architecture and KISS (reuses stdlib `unittest.TestCase.addCleanup`, `tempfile.TemporaryDirectory`, and `contextlib.contextmanager` with zero new dependencies or abstractions), anti-regression and invariants (preserves all test assertions and table rows; validates both all seven modified modules and bare `python3 -m pytest`), right-sizing and conceptual density (5 single-concern mechanical E-items across 7 tightly related test files within `IPD-Z603` guidance; splitting further would add Set overhead without reducing execution risk), and `## Spec / documentation sync` truthfulness (`N/A` verified: test-fixture teardown only).

### Step S5

- Checked: `## Open questions` (`No open questions`), `## Deferred / out of scope (with reason)` carriers (`72wes-fib69`, `70ris-cok76`, `86cub-hap72` all verified live in `plans/pending/`), and all four Round 1 findings (`PR-001`..`PR-004`).
- All four findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero human decisions are required (`questions: []` in the outcome JSON), and one reversible scope-alignment decision (`D-1`) is recorded below.

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every revised section (`Goal`, `E-01`..`E-05`, `Step 0`, `Proposed changes`, `Required tests / validation`, `V-01`..`V-05`) for internal consistency, and introduced no new ambiguities or findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Partial-setup failure cleanup gap (R4/R2) | `tests/test_ipd_dependency_statement_gate.py::_mkrepo:44`, `tests/test_ipd_dependency_statement_gate.py::HookRefusalTests.setUp:80`, `tests/test_ipd_dependency_statement_gate.py::InstallWriterTests.setUp:382`, `tests/test_ipd_authoring.py::ScaffoldTests.setUp:67`, `tests/test_ipd_authoring.py::SyncTests.setUp:386` | `E-01` claimed `addCleanup` in `HookRefusalTests.setUp` guarantees teardown even when `setUp` raises, but `_mkrepo` executes `_init_git` and file writes before returning the temp path, and `InstallWriterTests.setUp`, `ScaffoldTests.setUp`, and `SyncTests.setUp` execute setup work after `mkdtemp()`. A mid-setup exception would leak the directory before `addCleanup` is registered. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `E-03`, `E-04`, Step 0, and `Proposed changes` to require exception-safe cleanup inside `_mkrepo`/`_tree`/`_repo` and immediate `addCleanup` registration right after allocation before subsequent setup steps (recommendation strength: `strong`). |
| PR-002 | MEDIUM | IN-SCOPE | Inaccurate and incomplete `_tree` caller enumeration (R1/R2) | `tests/test_check_engine.py::_tree:216`, `tests/test_check_engine.py::CollisionTests._identity_slot_normalization_tree:988`, `tests/test_check_engine.py::LifecyclePlacementTests:1436`, `tests/test_check_engine.py::Id6OutsideMetadataRegionTests._drift:1676`, `tests/test_check_engine.py::EntryPointTests:2053`, `tests/test_check_engine.py::RetiredAndIgnoredScopeTests:2245`, `tests/test_check_engine.py::SetidLengthTests._tree:1730` | `E-02` and Step 0 listed `CollisionTests._identity_slot_normalization_tree` alongside leaking callers even though line 1013 already registers `self.addCleanup(shutil.rmtree, root, True)`, while omitting four leaking caller classes (`LifecyclePlacementTests`, `Id6OutsideMetadataRegionTests._drift`, `EntryPointTests`, `RetiredAndIgnoredScopeTests`) and not distinguishing `SetidLengthTests._tree`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, Step 0, and `Proposed changes` to name all 13 uncleaned direct `_tree` call sites across the six leaking classes, note `_identity_slot_normalization_tree` only needs signature compatibility if `_tree` changes, and leave `SetidLengthTests._tree` intact (recommendation strength: `strong`). |
| PR-003 | MEDIUM | IN-SCOPE | Mermaid flowchart disagrees with normative execution order (P/R2, technical writing req 12(d)) | `.aw/records/plans/pending/20261222-tmpleak-01-66jop-cek67-add-guaranteed-teardown-to-dependency-check-engine-and-ipd-t.ipd.md#Proposed changes (ordered, validatable)` | The flowchart bundled `aw commit` into node `V` before the `TMPDIR == 0` decision diamond, depicting a commit before leak verification and a retry loop back through `aw commit`, contradicting `E-05`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split the flowchart so the isolated-`TMPDIR` zero-leak check precedes the decision diamond and only the `Yes` branch proceeds to bare `python3 -m pytest` and `aw commit 66jop-cek67` (recommendation strength: `strong`). |
| PR-004 | LOW | IN-SCOPE | Technical writing clarity and exact validation command shape (P/R4) | `.aw/records/plans/pending/20261222-tmpleak-01-66jop-cek67-add-guaranteed-teardown-to-dependency-check-engine-and-ipd-t.ipd.md#Goal`, `#Required tests / validation`, `#Validation and cross-check (verify before reporting done)` | `## Goal` stacked a 16-word noun phrase and did not define `TMPDIR` on first use; `V-01`..`V-05` lacked an exact reproducible isolated-`TMPDIR` + `--basetemp` + `ls -A` command pattern; and `E-01`/`E-03` did not note missing `shutil`/`contextlib` imports in target files. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `## Goal` with plain-language sentences defining `TMPDIR`, added exact `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <modules>` and `ls -A <fresh-dir>` commands to `## Required tests / validation` and `V-01`..`V-05`, and noted required stdlib imports in `E-01` and `E-03` (recommendation strength: `medium`). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-04` also rewrite the four `setUp`/`tearDown` `self.tmp = tempfile.TemporaryDirectory()` pairs in `tests/test_backlog.py` (`BacklogVerbTests`, `BacklogAttentionTests`, `BacklogNoteVerbTests`, `BacklogDryRunTests`) to use `addCleanup`? | Keep `E-04` scoped to `tests/test_backlog.py::BacklogVerbTests.test_one_call_vs_two_call_parity` and leave the four existing `setUp`/`tearDown` pairs unchanged. | Expand `E-04` to convert all four `setUp`/`tearDown` pairs in `tests/test_backlog.py` to `addCleanup`. | `.aw/records/plans/pending/20261222-tmpleak-00-10fet-voq47-coordinate-set-tmpleak-to-eliminate-pytest-tmp-inode-leaks.ipd.md#Deferred / out of scope (with reason)` explicitly defers rewriting working `setUp`/`tearDown` pairs across the repo, and `TemporaryDirectory` already removes its directory on normal `tearDown` and GC finalization. | yes |

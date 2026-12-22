---
subject: 18zoj-dum33
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/18zoj-dum33.jsonl; use `aw show 18zoj-dum33`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 18zoj-dum33

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-04`, `## Required tests / validation`, `V-02` (b), `V-04` (a) | Invoked `pytest` on `tests/test_installer.py` and `tests/test_agents_block_target_neutral.py` without `-m ""` | Added `-m ""` to override `pyproject.toml` `addopts` (`-m 'not slow and not livecorpus'`) | Prevents `V-02` (b) from exiting 5 (0 tests collected) and `V-04` (a) from skipping all 167 tests in the two `slow`-marked suites (`PR-001`) |
| `E-04`, `## Required tests / validation`, `V-04` (c) | Required `0` `pinscan` candidates across the entire `tests/test_installer.py` file | Required `0` candidates in `tests/test_doctor.py`, `0` candidates in `RecordsRootReadmeResolvableReferenceTests`, and zero new candidates added in `tests/test_installer.py` relative to the pre-edit baseline | `tests/test_installer.py` has 14 pre-existing `md_doc_prose` candidates in unrelated test classes outside this plan's scope (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This bug fix aligns two existing doc-reference extractors (`doctor._extract_dangling_references` and `test_installer.RecordsRootReadmeResolvableReferenceTests._extract_and_resolve_references`) with CommonMark 0.31.2 inline code spans; no CLI flags, output formats, configuration keys, or specs change.
2. No. Declared `scope_paths` (`agent_workflows/doctor.py`, `tests/test_doctor.py`, `tests/test_installer.py`) do not touch `quickpipe.excluded_paths` modules.
3. No. Four execution items in one task group touching three closely related files.
4. Yes. `.aw/records/meta/18zoj-dum33.jsonl` declares all three `scope_paths` and `item_dependencies: "none"`.
5. Yes. A parser bug in `doctor.extract_inline_code_spans` (for example mishandling fenced blocks, backslash escapes, or unmatched backticks) could silently drop dangling-reference diagnostics in `aw doctor` or trigger false positives across installed documentation.
- Selected tier: `standard` (question 5 is "yes" because `extract_inline_code_spans` replaces inline-code scanning for `aw doctor` and installer README checks; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations --agent` (clean, 0 findings), backlog `.aw/records/backlog/graduated/20261221-docrefparse-01-20tez-wod47-double-backtick-inline-code.backlog.md`, `agent_workflows/doctor.py` (imports lines 1-40 confirming `re`, `List`, `Optional`, `Set`, `Tuple` already present; `_extract_dangling_references` line 913), `agent_workflows/citation_resolver.py::_fence_step` (line 97), `tests/test_installer.py` (`pytestmark = pytest.mark.slow` line 73, `RecordsRootReadmeResolvableReferenceTests` lines 5730-5842), `tests/test_agents_block_target_neutral.py` (`pytestmark = pytest.mark.slow` line 23), `pyproject.toml` (`addopts = "-q -n auto --dist=worksteal -m 'not slow and not livecorpus'"` line 237), and `python3 -m tests.tools.pinscan --json`.
- Empirically verified that `V-02` (b) without `-m ""` exits code 5 (162 deselected), `V-04` (a) without `-m ""` deselects 167 tests (all 162 in `tests/test_installer.py` and 5 in `tests/test_agents_block_target_neutral.py`), adding `-m ""` collects all tests cleanly (`PR-001`), and `tests/test_installer.py` carries 14 pre-existing `md_doc_prose` `pinscan` hits in unrelated classes while `tests/test_doctor.py` and `RecordsRootReadmeResolvableReferenceTests` have 0 (`PR-002`).

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` (3 files), `blocks_release: next` (matching bug backlog `20tez-wod47`), `item_dependencies: none` in `.aw/records/meta/18zoj-dum33.jsonl`, `aw ipd lint --phase author --agent` (clean, exit 0), `IPD-Q502` (no disguised prose preconditions), live-artifact re-derivation convention, runtime-demonstration reachability, and execution contract in `## Approval and execution gate` (all five required elements present and conformant).
- Caught and fixed two HIGH unsatisfiable-validation defects (`PR-001` missing `-m ""` on `slow`-marked test modules; `PR-002` unsatisfiable 0-candidate `pinscan` bar on `tests/test_installer.py`).

### Step R3

- Checked: full security and privacy rubric (input safety, algorithmic complexity / ReDoS avoidance, file containment).
- `extract_inline_code_spans` runs purely in memory on local documentation strings with linear-time worst-case behavior guaranteed by per-paragraph `unmatched_lengths` caching (preventing quadratic backtracking on pathological repeated backtick runs). `_extract_dangling_references` retains `_is_path_candidate`, `_DANGLING_REF_ALLOWLIST`, and `_resolve_records_token` containment checks unchanged.

### Step R4

- Checked: CommonMark 0.31.2 specification conformance (Section 4.5 fenced code blocks with info-string backtick rejection, Section 2.4 `\\` and `` \` `` escapes outside spans, Section 6.1 exact-length backtick matching with no backslash escaping inside spans, line-ending-to-space conversion before single leading/trailing ASCII space stripping on non-all-space spans of length >= 2, blank-line paragraph isolation), architecture and KISS (one shared helper `doctor.extract_inline_code_spans` reused by `tests/test_installer.py` with zero heavy imports), anti-regression (preserves `_extract_dangling_references` allowlist, deduplication, and legacy mapping; fixes space-padded double-backtick token dropping in `_extract_and_resolve_references`), right-sizing (4 cohesive E-items across 3 files), Mermaid `flowchart TD` alignment with normative steps (`technical-writing.md` requirement 12), and `## Spec / documentation sync` truthfulness (`N/A` verified: internal CommonMark span-parsing bug fix).

### Step S5

- Checked: `## Open questions` (`- None.`), `## Deferred / out of scope (with reason)` (both items carry explicit `Carrier-Declined` rationales aligned with backlog `20tez-wod47`), `IPD-Q502`, and Round 1 findings (`PR-001`, `PR-002`).
- Both findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added by this review round (so `### Decisions` is omitted), and zero human decisions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every touched section (`E-04`, `## Required tests / validation`, `V-02`, `V-04`) for consistency, and introduced no new ambiguities or findings. No Pass 2 is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Missing `-m ""` on `pytest` commands targeting `slow`-marked suites in `V-02`, `V-04`, `E-04` (R2/R4) | `tests/test_installer.py:73` (`pytestmark = pytest.mark.slow`), `tests/test_agents_block_target_neutral.py:23` (`pytestmark = pytest.mark.slow`), `pyproject.toml:237` (`addopts`), `.aw/records/plans/pending/20261222-docrefparse-01-18zoj-dum33-parse-commonmark-multi-backtick-inline-code-spans-in-doc-ref.ipd.md#Validation and cross-check (verify before reporting done)` (`V-02`, `V-04`) | `V-02` (b) invoked `pytest` on `tests/test_installer.py` without `-m ""`, exiting code 5 with 0 tests collected (162 deselected by `pyproject.toml` `addopts`), and `V-04` (a) silently skipped all 167 tests across `tests/test_installer.py` and `tests/test_agents_block_target_neutral.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `-m ""` to the pytest commands in `V-02` (b), `V-04` (a), `E-04`, and `## Required tests / validation` (verified empirically via `pytest -m "" --collect-only`; recommendation strength: `very strong`). |
| PR-002 | HIGH | IN-SCOPE | Unsatisfiable `pinscan` 0-candidate bar on `tests/test_installer.py` in `E-04` and `V-04` (c) (R2/R4) | `python3 -m tests.tools.pinscan --json` (14 pre-existing `md_doc_prose` candidates in unrelated classes of `tests/test_installer.py`, 0 in `RecordsRootReadmeResolvableReferenceTests`, 0 in `tests/test_doctor.py`), `.aw/records/plans/pending/20261222-docrefparse-01-18zoj-dum33-parse-commonmark-multi-backtick-inline-code-spans-in-doc-ref.ipd.md#Validation and cross-check (verify before reporting done)` (`V-04` (c)) | `E-04`, `## Required tests / validation`, and `V-04` (c) required `0` `pinscan` candidates across all of `tests/test_installer.py`, which is unsatisfiable without editing 14 unrelated pre-existing test methods outside this plan's scope. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, `## Required tests / validation`, and `V-04` (c) to require `0` candidates in `tests/test_doctor.py`, `0` candidates in `RecordsRootReadmeResolvableReferenceTests`, and zero new candidates added in `tests/test_installer.py` relative to the pre-edit baseline (recommendation strength: `very strong`). |

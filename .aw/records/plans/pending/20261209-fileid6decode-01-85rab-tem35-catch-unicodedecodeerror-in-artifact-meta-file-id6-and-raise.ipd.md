---
id: 85rab-tem35
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/85rab-tem35.jsonl; use `aw show 85rab-tem35`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Catch UnicodeDecodeError in artifact_meta.file_id6 and raise ValueError with path detail

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/artifact_meta.py::file_id6` so it catches `UnicodeDecodeError` alongside `OSError` when reading a candidate record file as UTF-8. On invalid UTF-8 bytes, `file_id6` must raise an exact `ValueError` naming the unreadable file path and the decode failure detail instead of letting an unhandled `UnicodeDecodeError` escape without the path. This Implementation Plan Document (IPD) implements graduated backlog item `49kax-jah92` by updating `agent_workflows/artifact_meta.py::file_id6` and adding behavioral regression tests in `tests/test_artifact_meta_read.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Catch UnicodeDecodeError in agent_workflows/artifact_meta.py::file_id6

- [ ] E-01 In `agent_workflows/artifact_meta.py::file_id6`, replace `except OSError as exc:` with `except (OSError, UnicodeDecodeError) as exc:` so both filesystem read failures and UTF-8 decode failures raise `ValueError(f"cannot read record {path}: {exc}") from exc`. Update the `file_id6` docstring to state that it raises `ValueError` naming `path` and the failure detail when `path` cannot be read or decoded as UTF-8, as well as when neither `declared` nor the in-file mirror supplies a valid artifact ID.
  - Depends on: none
  - Expected outcome: Calling `artifact_meta.file_id6(path)` on a file containing invalid UTF-8 bytes raises an exact `ValueError` (`type(exc) is ValueError`, not `UnicodeDecodeError`) whose message starts with `cannot read record <path>:` and includes the UTF-8 decode failure detail, chained from the original `UnicodeDecodeError` via `__cause__`. Existing behavior for valid `declared` IDs, missing or unreadable files (`OSError`), valid UTF-8 records, and UTF-8 files without an in-file mirror ID remains unchanged. `python3 -m ruff check --select F agent_workflows/artifact_meta.py` and `python3 -m mypy agent_workflows/artifact_meta.py` both exit `0`.
  - Execution state: pending

### Task group 2: Add behavioral regression tests in tests/test_artifact_meta_read.py

- [ ] E-02 In `tests/test_artifact_meta_read.py`, add behavioral unit tests for `artifact_meta.file_id6` covering four cases: (a) a file containing invalid UTF-8 bytes (such as `b"\xff\xfe\xfd invalid utf-8"`), asserting `type(exc_info.value) is ValueError` and `not isinstance(exc_info.value, UnicodeDecodeError)`, that `str(exc_info.value)` contains `str(path)` and the UTF-8 decode failure detail, and that `isinstance(exc_info.value.__cause__, UnicodeDecodeError)`; (b) a missing file path (`OSError`), asserting `type(exc_info.value) is ValueError`, that `str(exc_info.value)` contains `str(missing_path)`, and that `isinstance(exc_info.value.__cause__, OSError)`; (c) a non-UTF-8 file paired with a valid `declared` artifact ID, asserting `file_id6` returns the declared ID without reading the file; and (d) a valid UTF-8 file with no in-file mirror ID, asserting `type(exc_info.value) is ValueError` naming the file path and missing mirror ID. Assert only on observable return values and raised exceptions without inspecting source code.
  - Depends on: E-01
  - Expected outcome: Every new and existing test in `tests/test_artifact_meta_read.py` passes via `python3 -m pytest tests/test_artifact_meta_read.py` with zero source-inspection or code-pinning assertions, and `python3 -m ruff check --select F tests/test_artifact_meta_read.py` exits `0`.
  - Execution state: pending

### Task group 3: Run static checks, test suites, and repository integrity gates

- [ ] E-03 Run static checks (`python3 -m ruff check --select F agent_workflows/artifact_meta.py tests/test_artifact_meta_read.py` and `python3 -m mypy agent_workflows/artifact_meta.py`), targeted pytest suites (`python3 -m pytest tests/test_artifact_meta_read.py tests/test_artifact_id_readers.py`), bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::file_id6` resolves the artifact ID for a record file: it returns `str(declared)` when `declared` passes `agent_workflows/artifact_core.py::is_valid_artifact_id`, otherwise reads `Path(path).read_text(encoding="utf-8")` and extracts the in-file mirror ID with `agent_workflows/artifact_meta.py::read_mirror_id6`.
- Callers of `agent_workflows/artifact_meta.py::file_id6` across `agent_workflows/` (including `agent_workflows/artifact_refs.py`, `agent_workflows/cli.py`, `agent_workflows/coverage_record.py`, `agent_workflows/status_set.py`, `agent_workflows/specs.py`, and `agent_workflows/backlog.py`) either catch `ValueError` (or `Exception`) or allow `ValueError` to propagate with the failing file path. No caller depends on catching `UnicodeDecodeError` distinctly from `ValueError`.
- `tests/test_artifact_meta_read.py` carries `pytestmark = pytest.mark.core` and houses unit tests for `agent_workflows/artifact_meta.py` read helpers using `tmp_path`.
- Bare `python3 -m pytest` is the required full test invocation (do not pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must verify observable behavior and outcomes and must not inspect source code with `inspect`, `ast`, regex, or line counts.
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `file_id6` catches only `OSError`, so invalid UTF-8 bytes raise an unhandled `UnicodeDecodeError` that omits the unreadable file path. | `agent_workflows/artifact_meta.py::file_id6` | Reproduced at HEAD with a temporary file containing `b"\xff\xfe\xfd invalid utf-8"`: `artifact_meta.file_id6(p)` raised `UnicodeDecodeError` (`type(exc) is ValueError` was `False`) with message `'utf-8' codec can't decode byte 0xff in position 0: invalid start byte`, omitting the path `p`. By contrast, calling `file_id6` on a missing path raised exact `ValueError` with message `cannot read record <path>: [Errno 2] No such file or directory: '<path>'`. | Callers and operators receive a raw codec error with no indication of which candidate record file failed to decode. |
| `UnicodeDecodeError` subclasses `ValueError` in Python, so a plain `pytest.raises(ValueError)` check does not distinguish the bug from the fix. | Python built-in exception hierarchy (`UnicodeDecodeError` -> `UnicodeError` -> `ValueError`), `tests/test_artifact_meta_read.py` | Verified at HEAD during reproduction: `isinstance(exc, ValueError)` returned `True` even while `type(exc).__name__` was `UnicodeDecodeError` and `type(exc) is ValueError` was `False`. | The regression test must explicitly assert `type(exc_info.value) is ValueError` (and `not isinstance(exc_info.value, UnicodeDecodeError)`), in addition to verifying the unreadable path, decode failure detail, and `__cause__`. |
| `file_id6` is the only helper in `agent_workflows/artifact_meta.py` that wraps `Path.read_text(encoding="utf-8")` in an `except OSError` block converting read failures into `ValueError`. | `agent_workflows/artifact_meta.py` | Inspected every `read_text(` call in `agent_workflows/artifact_meta.py`. Other file reads occur in distinct contracts (for example `append` mirror updates, gitdir parsing, and recovery journal replay), while `_read_git_blob` and staged-log validation already handle `UnicodeDecodeError` explicitly. | The fix is bounded strictly to `agent_workflows/artifact_meta.py::file_id6` with no hidden sibling defects in the module. |

## Proposed changes (ordered, validatable)

### 1. Catch `(OSError, UnicodeDecodeError)` in `agent_workflows/artifact_meta.py::file_id6` (`E-01`)

1. In `agent_workflows/artifact_meta.py::file_id6`, update the `except` clause around `Path(path).read_text(encoding="utf-8")` from `except OSError as exc:` to `except (OSError, UnicodeDecodeError) as exc:`.
2. Keep the existing conversion statement `raise ValueError(f"cannot read record {path}: {exc}") from exc` unchanged so both filesystem errors and UTF-8 decode errors produce an exact `ValueError` containing the unreadable `path`, the underlying failure detail, and a chained `__cause__`.
3. Update the `file_id6` docstring to state that it raises `ValueError` (naming `path` and the failure detail) if `path` cannot be read or decoded as UTF-8, as well as when neither `declared` nor the in-file mirror declares a valid artifact ID.
4. Preserve the fast path: when `declared` is provided and passes `_core.is_valid_artifact_id(str(declared))`, return `str(declared)` without reading `path`.

```mermaid
flowchart TD
    A["Call file_id6(path, declared)"] --> B{"declared passes is_valid_artifact_id?"}
    B -->|Yes| C["Return str(declared) without reading path"]
    B -->|No| D["Read Path(path) as UTF-8 text"]
    D --> E{"Read or UTF-8 decode failed?"}
    E -->|OSError or UnicodeDecodeError| F["Raise ValueError('cannot read record <path>: <exc>') from exc"]
    E -->|Success| G["Extract in-file mirror ID via read_mirror_id6(text)"]
    G --> H{"In-file mirror ID found?"}
    H -->|Yes| I["Return in-file mirror ID"]
    H -->|No| J["Raise ValueError('<path>: the record declares no id in its in-file mirror...')"]
```

### 2. Add behavioral regression tests in `tests/test_artifact_meta_read.py` (`E-02`)

Add focused unit test functions in `tests/test_artifact_meta_read.py` (which uses `pytestmark = pytest.mark.core` and `tmp_path`) exercising `artifact_meta.file_id6`:

1. **Invalid UTF-8 file (`UnicodeDecodeError` wrapped in `ValueError`)**:
   - Write non-UTF-8 bytes (such as `b"\xff\xfe\xfd invalid utf-8"`) to `bad_file = tmp_path / "non_utf8.md"`.
   - Call `meta.file_id6(bad_file)` inside `with pytest.raises(ValueError) as exc_info:`.
   - Assert `type(exc_info.value) is ValueError` and `not isinstance(exc_info.value, UnicodeDecodeError)`.
   - Assert `str(bad_file)` appears in `str(exc_info.value)`, `"cannot read record"` appears in `str(exc_info.value)`, the decode failure detail (for example `"utf-8"` or `"codec"`) appears in `str(exc_info.value)`, and `isinstance(exc_info.value.__cause__, UnicodeDecodeError)`.
2. **Missing file (`OSError` wrapped in `ValueError`)**:
   - Define `missing = tmp_path / "missing.md"` without creating the file.
   - Call `meta.file_id6(missing)` inside `with pytest.raises(ValueError) as exc_info:`.
   - Assert `type(exc_info.value) is ValueError`, `str(missing)` appears in `str(exc_info.value)`, and `isinstance(exc_info.value.__cause__, OSError)`.
3. **Valid `declared` ID bypasses disk read**:
   - Pass the non-UTF-8 file with `declared="43bim-tox82"` to `meta.file_id6(bad_file, declared="43bim-tox82")`.
   - Assert it returns `"43bim-tox82"` without raising.
4. **Valid UTF-8 file without in-file mirror ID**:
   - Write `"# Plain markdown without front matter\n"` to `no_mirror = tmp_path / "no_mirror.md"`.
   - Call `meta.file_id6(no_mirror)` inside `with pytest.raises(ValueError) as exc_info:`.
   - Assert `type(exc_info.value) is ValueError`, `str(no_mirror)` appears in `str(exc_info.value)`, and `"declares no id"` appears in `str(exc_info.value)`.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if the core-tier wall-time budget triggers under host load), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py` and `tests/test_artifact_meta_read.py` are declared in `Scope-Paths`. Other `read_text(encoding="utf-8")` call sites in `agent_workflows/artifact_meta.py` (such as `append` mirror updates and recovery journal replay) belong to distinct write or recovery contracts and are intentionally left unchanged.
- Under-scope: none. Every caller of `artifact_meta.file_id6` across `agent_workflows/` already catches `ValueError` (or `Exception`) or propagates `ValueError`; none depends on catching `UnicodeDecodeError` distinctly from `ValueError`. No other helper in `agent_workflows/artifact_meta.py` wraps `Path.read_text(encoding="utf-8")` in an `except OSError` block converting read failures into `ValueError`.

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/artifact_meta.py tests/test_artifact_meta_read.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/artifact_meta.py` (expect exit `0`, `Success: no issues found in 1 source file`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_artifact_meta_read.py tests/test_artifact_id_readers.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Implemented specification `45xew-rij49` (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`) defines the artifact metadata store and section 4.6 cutover semantics without prescribing `file_id6`'s internal exception tuple, and no file under `.aw/records/specs/` or `docs/` references `file_id6`. Updating the `file_id6` docstring inside `agent_workflows/artifact_meta.py` keeps in-code documentation synchronized with the fix.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `except (OSError, UnicodeDecodeError) as exc:` and the updated `file_id6` docstring, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/artifact_meta.py` and `python3 -m mypy agent_workflows/artifact_meta.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_artifact_meta_read.py` and the passing outputs (exit `0`) of `python3 -m pytest tests/test_artifact_meta_read.py` and `python3 -m ruff check --select F tests/test_artifact_meta_read.py`, naming the new test functions covering non-UTF-8 `UnicodeDecodeError` wrapped in exact `ValueError` (with unreadable path, decode failure detail, and `__cause__`), missing file `OSError` wrapped in `ValueError`, valid `declared` ID bypass on a non-UTF-8 file, and UTF-8 file with no in-file mirror ID.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/artifact_meta.py tests/test_artifact_meta_read.py`; (2) `python3 -m mypy agent_workflows/artifact_meta.py`; (3) `python3 -m pytest tests/test_artifact_meta_read.py tests/test_artifact_id_readers.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta` and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: none.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_read.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, document it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 85rab-tem35 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 85rab-tem35 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 85rab-tem35 --actor <agent/model> --message "<summary>" --apply` on completion.

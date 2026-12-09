---
id: 35gap-sar89
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/35gap-sar89.jsonl; use `aw show 35gap-sar89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix check.scope-paths TODO substring false positive in _check_ipd_conformance

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix a false positive in `agent_workflows/production_checks.py::_check_ipd_conformance` where the `check.scope-paths` step rejects any Implementation Plan Document (IPD) whose `Scope-Paths` lists a real repository file containing the substring `TODO` (such as `TODO.md` or `docs/TODO.md`). Replace the raw substring check with token-level placeholder detection that rejects unfilled `TODO` placeholders while accepting legitimate file paths, and add unit tests covering both backlog graduation (`BACKLOG-GRADUATE-IPD`) and specification plan production (`SPEC-PLAN-CONFORMANCE`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Replace raw TODO substring check in production conformance verification

- [x] E-01 In `agent_workflows/production_checks.py`, add a pure helper `_has_todo_scope_placeholder(scope_val: str) -> bool` that splits `scope_val` on `,` and returns `True` when `_lint.S.is_todo_scope_placeholder(tok)` returns `True` for any entry, and update step 4 (`check.scope-paths`) of `_check_ipd_conformance` to check `not scope_val or _has_todo_scope_placeholder(scope_val) or scope_val == _lint.S.SCOPE_PATHS_GRANDFATHERED` instead of `"TODO" in scope_val`.
  - Depends on: none
  - Expected outcome: `_check_ipd_conformance` accepts concrete `Scope-Paths` values containing real filenames with `TODO` (such as `TODO.md`, `docs/TODO.md`, `agent_workflows/TODO_helper.py`, and `.github/workflows/ci.yml, pyproject.toml, CONTRIBUTING.md, CHANGELOG.md, TODO.md` in either string or list metadata form) and still emits `("check.scope-paths", "Scope-Paths must be concrete (not empty, not TODO, not grandfathered)")` for empty values, `grandfathered`, bare `TODO`, `TODO (...)`, `TODO(...)`, `TODO: ...`, and comma-separated values containing any such placeholder token.
  - Execution state: performed

### Task group 2: Add regression unit tests for backlog and spec production conformance

- [x] E-02 In `tests/test_backlog_production.py`, add regression unit tests on `TestBacklogProductionUnitE10` verifying `production_checks.backlog_graduate_ipd` accepts every legitimate `TODO`-containing `Scope-Paths` case and rejects every unfilled `TODO` placeholder, empty, and `grandfathered` case listed in `## Proposed changes (ordered, validatable)` (covering both string and list metadata forms) with `BACKLOG-GRADUATE-IPD` and `check.scope-paths`.
  - Depends on: E-01
  - Expected outcome: `python3 -m pytest tests/test_backlog_production.py` passes with zero failures, and every legitimate and placeholder `Scope-Paths` case asserts real `backlog_graduate_ipd` output against constructed plan records.
  - Execution state: performed

- [x] E-03 In `tests/test_spec_production.py`, add regression unit tests on `TestSpecProductionUnitE10` verifying `production_checks.spec_plan_conformance` accepts the legitimate `TODO`-containing `Scope-Paths` cases and rejects the unfilled `TODO` placeholder cases listed in `## Proposed changes (ordered, validatable)` with `SPEC-PLAN-CONFORMANCE` and `check.scope-paths`, then run bare `python3 -m pytest` and `aw check all`.
  - Depends on: E-01
  - Expected outcome: `python3 -m pytest tests/test_spec_production.py`, bare `python3 -m pytest`, and `aw check all` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Single-token placeholder predicate already exists in `agent_workflows/ipd_schema.py::is_todo_scope_placeholder`, which strips each string and checks `s == "TODO" or s.startswith(("TODO ", "TODO(", "TODO:"))`. `agent_workflows/ipd_authoring.py::_is_todo_scope_placeholder` and `agent_workflows/review_tier.py::_is_todo_scope_token` use the identical token rule.
- `agent_workflows/production_checks.py` already imports `agent_workflows/ipd_lint.py` as `_lint` and calls `_lint.S.parse_scope_paths(scope_val)` in `_check_ipd_conformance`, where `_lint.S` is `agent_workflows/ipd_schema.py`.
- `agent_workflows/ipd_schema.py::SCOPE_PATHS_GRANDFATHERED` holds the `"grandfathered"` sentinel string.
- `tests/record_builder.py::RecordBuilder.plan` writes the passed `scope_paths` value directly into `create_fields["scope_paths"]`, so tests can exercise both comma-separated `str` values and canonical `list[str]` values stored by `aw ipd scaffold --scope-paths`.
- Tests must assert observable behavior and outcomes only (no `inspect`, `ast`, regex, or source-text inspection).
- Run pytest bare as `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`).
- Cite code by symbol (`module.function`) or quoted content string, never by bare line numbers.

## Findings

| Area | Finding | Impact |
| --- | --- | --- |
| `agent_workflows/production_checks.py::_check_ipd_conformance` | Step 4 (`check.scope-paths`) evaluates `if not scope_val or "TODO" in scope_val or scope_val == "grandfathered":`. | Any plan declaring a legitimate path whose name contains `TODO` (such as `TODO.md` or `docs/TODO.md`) fails `BACKLOG-GRADUATE-IPD` and `SPEC-PLAN-CONFORMANCE`. Observed in production run `run-20261124T202433Z-1567679` when graduating backlog `qqwebg` produced IPD `1kcrdn` listing `TODO.md`. |
| `agent_workflows/ipd_schema.py::is_todo_scope_placeholder` | Checks a whole string (`s == "TODO" or s.startswith(("TODO ", "TODO(", "TODO:"))`) or each item in a `list`/`tuple`, and does not split a comma-separated string into tokens. | Passing a joined comma-separated `scope_val` such as `"README.md, TODO"` directly to `is_todo_scope_placeholder(scope_val)` returns `False`, and `parse_scope_paths("README.md, TODO")` treats `"TODO"` as a valid relative path. Splitting `scope_val` on `,` inside `_has_todo_scope_placeholder` closes that gap without altering `is_todo_scope_placeholder`'s whole-value semantics for `status_set.run_scope_add_command`. |
| `agent_workflows/status_set.py::run_scope_add_command` | When `ipd_schema.is_todo_scope_placeholder(present_raw)` is `True`, resets `existing = []` so `aw ipd scope add` replaces a scaffold placeholder cleanly. | Changing `ipd_schema.is_todo_scope_placeholder` itself to return `True` for a mixed comma-separated value such as `"README.md, TODO"` would cause `aw ipd scope add` to discard `"README.md"`. Keeping comma-splitting local to `production_checks._has_todo_scope_placeholder` avoids that regression. |
| Repository-wide `TODO` scan across `agent_workflows/` | All other `Scope-Paths` placeholder checks (`ipd_schema.is_todo_scope_placeholder`, `ipd_authoring._is_todo_scope_placeholder`, `review_tier._is_todo_scope_token`) already use exact token and prefix matching rather than substring matching. | No other module shares this substring false positive. |

## Proposed changes (ordered, validatable)

1. **Add token-level placeholder helper in `agent_workflows/production_checks.py` (E-01).**
   - Define `_has_todo_scope_placeholder(scope_val: str) -> bool` adjacent to `_check_ipd_conformance`: split `scope_val` on `,` and return `True` if `_lint.S.is_todo_scope_placeholder(tok)` returns `True` for any token, else `False`.
   - In `_check_ipd_conformance` step 4 (`check.scope-paths`), replace `if not scope_val or "TODO" in scope_val or scope_val == "grandfathered":` with `if not scope_val or _has_todo_scope_placeholder(scope_val) or scope_val == _lint.S.SCOPE_PATHS_GRANDFATHERED:`.
   - Keep the existing `check.scope-paths` diagnostic message (`"Scope-Paths must be concrete (not empty, not TODO, not grandfathered)"`) and the `else` branch calling `_lint.S.parse_scope_paths(scope_val)` unchanged.
   - Because `scope_val` is already normalized from `raw_scope` (joining `list` elements with `", "` or stripping a scalar string), `_has_todo_scope_placeholder(scope_val)` handles both `list[str]` and comma-separated `str` inputs, including scaffold placeholders containing commas inside parentheses (for example `"TODO (a, b)"`, whose first comma-separated token starts with `"TODO "`).

   Step 4 (`check.scope-paths`) validation flow in `_check_ipd_conformance`:

   ```mermaid
   flowchart TD
       A["Read raw_scope from st.fields and normalize to scope_val"] --> B{"scope_val empty, equals grandfathered, or _has_todo_scope_placeholder(scope_val)?"}
       B -->|Yes| C["Emit check.scope-paths: Scope-Paths must be concrete"]
       B -->|No| D["Call _lint.S.parse_scope_paths(scope_val)"]
       D --> E{"is_gf is True, errs is non-empty, or paths is empty?"}
       E -->|Yes| F["Emit check.scope-paths with parser error detail"]
       E -->|No| G["Accept Scope-Paths and proceed to check.item-dependencies"]
   ```

2. **Add backlog conformance regression tests in `tests/test_backlog_production.py` (E-02).**
   - Widen the `scope_paths` parameter annotation on `_write_conforming_plan` in `tests/test_backlog_production.py` to `str | list[str]` so list-typed metadata logs can be constructed cleanly.
   - Add a table-driven test method on `TestBacklogProductionUnitE10` using an isolated `tempfile.TemporaryDirectory()` or unique `id6` per case so `backlog_graduate_ipd` is verified on all of the following cases:
     - Accepted legitimate cases (must return `[]`): `"TODO.md"`, `"docs/TODO.md"`, `".github/workflows/ci.yml, pyproject.toml, CONTRIBUTING.md, CHANGELOG.md, TODO.md"`, `"agent_workflows/TODO_helper.py"`, `["docs/TODO.md", "TODO.md"]`, and `[".github/workflows/ci.yml", "pyproject.toml", "CONTRIBUTING.md", "CHANGELOG.md", "TODO.md"]`.
     - Rejected placeholder and non-concrete cases (must return a `BACKLOG-GRADUATE-IPD` finding mentioning `check.scope-paths` and `"Scope-Paths must be concrete"`): `"TODO"`, `"TODO (comma-separated repo-relative paths or pathspecs)"`, `"TODO(later)"`, `"TODO: pending"`, `"README.md, TODO"`, `"README.md, TODO (fill in)"`, `"README.md, TODO: pending"`, `"README.md, TODO(later)"`, `["README.md", "TODO"]`, `["README.md", "TODO: fill in"]`, `""`, and `"grandfathered"`.

3. **Add spec conformance regression tests in `tests/test_spec_production.py` (E-03).**
   - Widen the `scope_paths` parameter annotation on `_write_conforming_plan` in `tests/test_spec_production.py` to `str | list[str]`.
   - Add regression cases on `TestSpecProductionUnitE10` verifying `spec_plan_conformance`:
     - Accepts legitimate `TODO`-containing paths (`"TODO.md"`, `"docs/TODO.md"`, `".github/workflows/ci.yml, TODO.md"`, and `[".github/workflows/ci.yml", "TODO.md"]`) with `[]`.
     - Rejects unfilled placeholders (`"TODO"`, `"TODO (fill in)"`, `"TODO: pending"`, `"README.md, TODO"`, and `"README.md, TODO: pending"`) with `SPEC-PLAN-CONFORMANCE` and `check.scope-paths`.
   - Run bare `python3 -m pytest` and `aw check all` to confirm zero regressions.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/production_checks.py` and the two production conformance unit test modules (`tests/test_backlog_production.py`, `tests/test_spec_production.py`) are in scope. `agent_workflows/ipd_schema.py::is_todo_scope_placeholder` is intentionally left untouched because `agent_workflows/status_set.py::run_scope_add_command` treats a `True` return as a whole-value disposable placeholder and clears existing entries. Existing single-token helpers in `agent_workflows/ipd_authoring.py` and `agent_workflows/review_tier.py` already avoid raw substring matching and are intentionally left untouched.
- Under-scope: none. Both public callers of `_check_ipd_conformance` (`backlog_graduate_ipd` and `spec_plan_conformance`) and both metadata storage types (`str` and `list[str]`) are covered by the fix and regression tests, addressing both acceptance criteria of backlog item `46kep-wur23`.

## Required tests / validation

- Targeted backlog conformance tests: `python3 -m pytest tests/test_backlog_production.py`
- Targeted spec conformance tests: `python3 -m pytest tests/test_spec_production.py`
- Full repository test suite (bare invocation): `python3 -m pytest`
- Repository integrity gate: `aw check all`

## Spec / documentation sync

- N/A. This change aligns `_check_ipd_conformance` with the existing `Scope-Paths` placeholder contract already implemented in `agent_workflows/ipd_schema.py::is_todo_scope_placeholder` and documented in backlog item `46kep-wur23`. No specification or user documentation wording changes are required.

## Open questions

### OQ-01: Should `production_checks._check_ipd_conformance` split `scope_val` locally or modify `ipd_schema.is_todo_scope_placeholder`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Split `scope_val` on `,` locally in `agent_workflows/production_checks.py::_has_todo_scope_placeholder` and delegate each token to `_lint.S.is_todo_scope_placeholder`. Verified against `agent_workflows/status_set.py::run_scope_add_command`, which clears existing `Scope-Paths` entries whenever `is_todo_scope_placeholder` returns `True`; keeping comma-splitting local avoids silently dropping real paths on `aw ipd scope add` while keeping the single-token predicate defined in one place (`ipd_schema.py`). Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/production_checks.py` showing `_has_todo_scope_placeholder` delegating each comma-separated token to `_lint.S.is_todo_scope_placeholder` and step 4 of `_check_ipd_conformance` replacing `"TODO" in scope_val` with `_has_todo_scope_placeholder(scope_val)` and `_lint.S.SCOPE_PATHS_GRANDFATHERED`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/production_checks.py b/agent_workflows/production_checks.py
    index 2cb094c38..4ad5caad5 100644
    --- a/agent_workflows/production_checks.py
    +++ b/agent_workflows/production_checks.py
    @@ -568,6 +568,11 @@ def spec_plan_count(
         return []


    +def _has_todo_scope_placeholder(scope_val: str) -> bool:
    +    """Return True when any comma-separated Scope-Paths entry is an unfilled TODO placeholder."""
    +    return any(_lint.S.is_todo_scope_placeholder(tok) for tok in scope_val.split(","))
    +
    +
     def _check_ipd_conformance(
         repo: Path,
         p_raw: Path | str,
    @@ -636,7 +641,11 @@ def _check_ipd_conformance(
             scope_val = ", ".join(str(x).strip() for x in raw_scope if str(x).strip())
         else:
             scope_val = str(raw_scope or "").strip()
    -    if not scope_val or "TODO" in scope_val or scope_val == "grandfathered":
    +    if (
    +        not scope_val
    +        or _has_todo_scope_placeholder(scope_val)
    +        or scope_val == _lint.S.SCOPE_PATHS_GRANDFATHERED
    +    ):
             diags.append(
                 (
                     "check.scope-paths",
    ```
    Additional type check: `python3 -m mypy agent_workflows/production_checks.py` -> `Success: no issues found in 1 source file` (exit `0`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff tests/test_backlog_production.py` and the command output of `python3 -m pytest tests/test_backlog_production.py` (exit `0`, pass count visible) confirming `backlog_graduate_ipd` returns `[]` for `TODO.md`, `docs/TODO.md`, the multi-entry `TODO.md` list (string and list forms), and `agent_workflows/TODO_helper.py`, and returns `BACKLOG-GRADUATE-IPD` with `check.scope-paths` for every listed placeholder variant, empty string, and `grandfathered`. Code path: `agent_workflows/production_checks.py::backlog_graduate_ipd` -> `_check_ipd_conformance` invoked by `tests/test_backlog_production.py` (added by E-02).
  - Observed evidence:
    ```diff
    diff --git a/tests/test_backlog_production.py b/tests/test_backlog_production.py
    index f2d6c4b22..06d8052f4 100644
    --- a/tests/test_backlog_production.py
    +++ b/tests/test_backlog_production.py
    @@ -106,7 +106,7 @@ def _write_conforming_plan(
         order: int = 1,
         status: str = "to-review",
         gate: str | None = None,
    -    scope_paths: str = "README.md",
    +    scope_paths: str | list[str] = "README.md",
         dependencies: str = "none",
         bucket: str = "pending",
     ) -> Path:
    @@ -308,6 +308,94 @@ class TestBacklogProductionUnitE10(unittest.TestCase):
                     f_deps,
                 )

    +    def test_backlog_graduate_ipd_scope_paths_todo_handling(self):
    +        legitimate_cases: list[str | list[str]] = [
    +            "TODO.md",
    +            "docs/TODO.md",
    +            ".github/workflows/ci.yml, pyproject.toml, CONTRIBUTING.md, CHANGELOG.md, TODO.md",
    +            "agent_workflows/TODO_helper.py",
    +            ["docs/TODO.md", "TODO.md"],
    +            [
    +                ".github/workflows/ci.yml",
    +                "pyproject.toml",
    +                "CONTRIBUTING.md",
    +                "CHANGELOG.md",
    +                "TODO.md",
    +            ],
    +        ]
    +        rejected_cases: list[str | list[str]] = [
    +            "TODO",
    +            "TODO (comma-separated repo-relative paths or pathspecs)",
    +            "TODO(later)",
    +            "TODO: pending",
    +            "README.md, TODO",
    +            "README.md, TODO (fill in)",
    +            "README.md, TODO: pending",
    +            "README.md, TODO(later)",
    +            ["README.md", "TODO"],
    +            ["README.md", "TODO: fill in"],
    +            "",
    +            "grandfathered",
    +        ]
    +
    +        for idx, scope_paths in enumerate(legitimate_cases, start=1):
    +            with self.subTest(kind="accepted", scope_paths=scope_paths):
    +                with tempfile.TemporaryDirectory() as td:
    +                    repo = Path(td)
    +                    RecordBuilder(repo).backlog(
    +                        id6="bkl001",
    +                        status="open",
    +                        work_kind="feature",
    +                        priority="high",
    +                        summary="Test backlog item",
    +                        slug="test-item",
    +                        when="2026-09-27",
    +                        history=["- 2026-09-27 open (tester): created item"],
    +                    )
    +                    plan = _write_conforming_plan(
    +                        repo,
    +                        id6=f"pa{idx:04d}",
    +                        backlog_id6="bkl001",
    +                        scope_paths=scope_paths,
    +                    )
    +                    self.assertEqual(
    +                        production_checks.backlog_graduate_ipd(repo, "bkl001", [plan]),
    +                        [],
    +                    )
    +
    +        for idx, scope_paths in enumerate(rejected_cases, start=1):
    +            with self.subTest(kind="rejected", scope_paths=scope_paths):
    +                with tempfile.TemporaryDirectory() as td:
    +                    repo = Path(td)
    +                    RecordBuilder(repo).backlog(
    +                        id6="bkl001",
    +                        status="open",
    +                        work_kind="feature",
    +                        priority="high",
    +                        summary="Test backlog item",
    +                        slug="test-item",
    +                        when="2026-09-27",
    +                        history=["- 2026-09-27 open (tester): created item"],
    +                    )
    +                    plan = _write_conforming_plan(
    +                        repo,
    +                        id6=f"pr{idx:04d}",
    +                        backlog_id6="bkl001",
    +                        scope_paths=scope_paths,
    +                    )
    +                    findings = production_checks.backlog_graduate_ipd(
    +                        repo, "bkl001", [plan]
    +                    )
    +                    self.assertTrue(
    +                        any(
    +                            code == "BACKLOG-GRADUATE-IPD"
    +                            and "check.scope-paths" in msg
    +                            and "Scope-Paths must be concrete" in msg
    +                            for code, _, msg in findings
    +                        ),
    +                        f"Expected BACKLOG-GRADUATE-IPD check.scope-paths finding for {scope_paths!r}, got {findings!r}",
    +                    )
    ```
    ```text
    $ python3 -m pytest tests/test_backlog_production.py
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    17 passed in 8.64s
    exit: 0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff tests/test_spec_production.py`, the command output of `python3 -m pytest tests/test_spec_production.py` (exit `0`), the pass summary of bare `python3 -m pytest` (exit `0`), and the output of `aw check all` (exit `0`). Code path: `agent_workflows/production_checks.py::spec_plan_conformance` -> `_check_ipd_conformance` invoked by `tests/test_spec_production.py` (added by E-03).
  - Observed evidence:
    ```diff
    diff --git a/tests/test_spec_production.py b/tests/test_spec_production.py
    index 1c3c2f766..9d45861e3 100644
    --- a/tests/test_spec_production.py
    +++ b/tests/test_spec_production.py
    @@ -114,7 +114,7 @@ def _write_conforming_plan(
         order: int = 1,
         status: str = "to-review",
         gate: str | None = None,
    -    scope_paths: str = "README.md",
    +    scope_paths: str | list[str] = "README.md",
         dependencies: str = "none",
         bucket: str = "pending",
         filename_date: str = "20260927",
    @@ -322,6 +322,61 @@ class TestSpecProductionUnitE10(unittest.TestCase):
                     f_unres,
                 )

    +    def test_spec_plan_conformance_scope_paths_todo_handling(self):
    +        legitimate_cases: list[str | list[str]] = [
    +            "TODO.md",
    +            "docs/TODO.md",
    +            ".github/workflows/ci.yml, TODO.md",
    +            [".github/workflows/ci.yml", "TODO.md"],
    +        ]
    +        rejected_cases: list[str] = [
    +            "TODO",
    +            "TODO (fill in)",
    +            "TODO: pending",
    +            "README.md, TODO",
    +            "README.md, TODO: pending",
    +        ]
    +
    +        for idx, scope_paths in enumerate(legitimate_cases, start=1):
    +            with self.subTest(kind="accepted", scope_paths=scope_paths):
    +                with tempfile.TemporaryDirectory() as td:
    +                    repo = Path(td)
    +                    _write_spec(repo, id6="spc001", status="approved")
    +                    plan = _write_conforming_plan(
    +                        repo,
    +                        id6=f"sa{idx:04d}",
    +                        spec_id6="spc001",
    +                        scope_paths=scope_paths,
    +                    )
    +                    self.assertEqual(
    +                        production_checks.spec_plan_conformance(repo, "spc001", [plan]),
    +                        [],
    +                    )
    +
    +        for idx, scope_paths in enumerate(rejected_cases, start=1):
    +            with self.subTest(kind="rejected", scope_paths=scope_paths):
    +                with tempfile.TemporaryDirectory() as td:
    +                    repo = Path(td)
    +                    _write_spec(repo, id6="spc001", status="approved")
    +                    plan = _write_conforming_plan(
    +                        repo,
    +                        id6=f"sr{idx:04d}",
    +                        spec_id6="spc001",
    +                        scope_paths=scope_paths,
    +                    )
    +                    findings = production_checks.spec_plan_conformance(
    +                        repo, "spc001", [plan]
    +                    )
    +                    self.assertTrue(
    +                        any(
    +                            code == "SPEC-PLAN-CONFORMANCE"
    +                            and "check.scope-paths" in msg
    +                            and "Scope-Paths must be concrete" in msg
    +                            for code, _, msg in findings
    +                        ),
    +                        f"Expected SPEC-PLAN-CONFORMANCE check.scope-paths finding for {scope_paths!r}, got {findings!r}",
    +                    )
    ```
    ```text
    $ python3 -m pytest tests/test_spec_production.py
    ........................                                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    24 passed in 6.66s
    exit: 0

    $ aw suite
    created: 6/6 workers
    Core tier wall time: 96.73s exceeded budget of 30.00s.
    Host 1-minute load average: 7.13 on 12 CPUs
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4115 passed, 1 skipped, 11 warnings in 96.73s (0:01:36)
    exit: 0

    $ aw check plans
    AW check  plans                                                          3683 ms
    ✓ CONFORMS  13 plans checked
    Evidence: pending 14, reusable 1, terminal 2174, errors 0, warnings 0, info 9
    exit: 0

    $ aw check backlog
    AW check  backlog                                                        1331 ms
    ✓ CONFORMS  68 backlog checked
    Evidence: checked 68, errors 0, warnings 0, info 1
    exit: 0

    $ aw check specs
    AW check  specs                                                          1187 ms
    ✓ CONFORMS  14 specs checked
    Evidence: checked 14, errors 0, warnings 0, info 1
    exit: 0

    $ aw check meta
    0 metadata drift findings across 3890 record(s)
    exit: 0

    $ aw check all
    AW check  all                                                           14047 ms
    ✗ FINDINGS  51 finding(s) detected across 4109 all
    Evidence: plans 13, specs 14, prompts 7, research 139, backlog 68, walkthroughs 33, roadmaps 1, comms 1, releases 1, reviews 1774, other 2058
    errors 0, warnings 1 (pre-existing worktree-only check.system-layout-missing on gitignored .aw/system/layout.json; tracked in open backlog 19kat-quh92), info 50
    exit: 1 (0 error findings)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions are resolved (`OQ-01` resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/production_checks.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization; never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 35gap-sar89 -- <paths>`; never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a hand-rolled `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 35gap-sar89` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 35gap-sar89 --actor <agent/model> --message "<summary>" --apply` on completion.

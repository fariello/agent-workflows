---
id: 14jen-nip63
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/14jen-nip63.jsonl; use `aw show 14jen-nip63`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Check filenames via artifact_naming directly in check_names and ipd_lint

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Stop `agent_workflows/check_engine.py::check_names` and `agent_workflows/ipd_lint.py::_name_conformant` from silently dropping filename-conformance diagnostics (`check.name-nonconformant` and `IPD-N001`) when `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py` cannot be located. This Implementation Plan Document (IPD) implements graduated backlog item `46dow-nur16` by moving legacy plan-name parsing into `agent_workflows/artifact_naming.py`, delegating `normalize_plan_names.py::parse_name` to it, and calling `agent_workflows/artifact_naming.py` directly from `check_engine.py::check_names` and `ipd_lint.py::_name_conformant`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Move legacy plan-name parsing into artifact_naming and delegate from normalize_plan_names

- [x] E-01 In `agent_workflows/artifact_naming.py`, add the `LegacyPlanName` `NamedTuple` (`date`, `time`, `nn`, `slug`, `conformant`) and `parse_legacy_plan_name(filename: str) -> Optional[LegacyPlanName]` using `ARTIFACT_TYPE_FACETS`, `_LEGACY_TIMESTAMP_CONFORMANT_RE`, and `LEGACY_RENAMABLE_RES`. In `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`, delegate `parse_name(filename: str) -> Optional[Parsed]` to `_naming.parse_legacy_plan_name(filename)` while keeping `Parsed` and all existing module constants intact.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_naming.py::parse_legacy_plan_name` and `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py::parse_name` return identical field tuples for canonical legacy timestamp names, pre-standard renamable legacy shapes, closed-enum faceted legacy names, and unrecognized filenames; `python3 -m ruff check --select F agent_workflows/artifact_naming.py .aw/system/workflows/setup-repo/tools/normalize_plan_names.py` and `python3 -m mypy agent_workflows/artifact_naming.py` both exit `0`.
  - Execution state: performed

### Task group 2: Call artifact_naming directly in check_engine.check_names

- [x] E-02 In `agent_workflows/check_engine.py::check_names`, remove the `_load_normalizer()` call and its `if npn is None: return []` short-circuit, replace `npn.is_conformant(...)` with `_naming.is_plan_name_conformant(...)`, replace `npn.parse_name(...)` with `_naming.parse_legacy_plan_name(...)`, and remove the redundant local `from agent_workflows import artifact_naming as _naming` import inside the loop (already imported at module top). Keep `agent_workflows/check_engine.py::_load_normalizer` defined for standalone-script callers and update the docstrings of `check_names` and `_load_normalizer`.
  - Depends on: E-01
  - Expected outcome: `check_engine.py::check_names` validates filenames using `agent_workflows/artifact_naming.py` directly, continues emitting `check.name-nonconformant` when `engine.resolve_source_root` raises `SystemExit` or `_load_normalizer()` returns `None`, and preserves all existing behavior (`_TYPE_FACET` skip for research, `require_id6` cutovers for specs/prompts/walkthroughs, D177 attribution facets, and `legacy=True` handling); `python3 -m ruff check --select F agent_workflows/check_engine.py` and `python3 -m mypy agent_workflows/check_engine.py` both exit `0`.
  - Execution state: performed

### Task group 3: Call artifact_naming directly in ipd_lint._name_conformant

- [x] E-03 In `agent_workflows/ipd_lint.py::_name_conformant`, replace the function-local `check_engine` import and `_ce._load_normalizer()` call (along with its silent `if npn is None: return True` and broad `except Exception: return True` fallbacks) with a function-local `from agent_workflows import artifact_naming as _naming` import calling `_naming.is_plan_name_conformant(path.name, expected_type="ipd")` and `_naming.parse_legacy_plan_name(path.name) is not None`. Update `_name_conformant`'s docstring and the import-precedent comment in `agent_workflows/ipd_lint.py` that names `_name_conformant`'s function-local import.
  - Depends on: E-01
  - Expected outcome: `ipd_lint.py::_name_conformant` validates plan filenames using `agent_workflows/artifact_naming.py` directly, continues emitting `IPD-N001` with `DISPOSITION_ERROR` when `engine.resolve_source_root` raises `SystemExit` or `check_engine._load_normalizer` returns `None`, and preserves `--legacy`, non-`plans/` exemptions, and terminal-directory short-circuits; `python3 -m ruff check --select F agent_workflows/ipd_lint.py` and `python3 -m mypy agent_workflows/ipd_lint.py` both exit `0`.
  - Execution state: performed

### Task group 4: Add behavioral regression and parity tests

- [x] E-04 Add behavioral regression and parity tests across three test files: (a) in `tests/test_check_engine.py`, verify that `check_names` emits `check.name-nonconformant` (default mode, `legacy=True` mode on unrecognized names, and post-cutover `require_id6` mode) and accepts conformant and legacy-recognized names even when `engine.resolve_source_root` raises `SystemExit` or `check_engine._load_normalizer` returns `None`, and verify that `aw check plans names --dir <root>` still flags a nonconformant plan filename when `engine.resolve_source_root` raises `SystemExit`; (b) in `tests/test_ipd_lint.py::NameConformityTests`, verify that `_with_name_check` still emits `IPD-N001` with `DISPOSITION_ERROR` (and accepts conformant and legacy-recognized names) when `engine.resolve_source_root` raises `SystemExit` or `check_engine._load_normalizer` returns `None`; and (c) in `tests/test_one_filename_parser.py`, verify that `normalize_plan_names.parse_name` agrees field-for-field with `artifact_naming.parse_legacy_plan_name` across `ALL_NAMES` and every recognized legacy shape.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every new and existing test in `tests/test_check_engine.py`, `tests/test_ipd_lint.py`, and `tests/test_one_filename_parser.py` passes via `python3 -m pytest`, asserting only on observable outputs, return values, and exit codes (zero source-inspection or code-pinning assertions).
  - Execution state: performed

### Task group 5: Run static checks, targeted suites, full test suite, and integrity gates

- [x] E-05 Run static checks (`ruff` and `mypy` on all modified Python files), targeted behavioral pytest suites (`tests/test_check_engine.py`, `tests/test_ipd_lint.py`, `tests/test_one_filename_parser.py`, `tests/test_spec_id6_filenames.py`, `tests/test_walkthrough_id6.py`, `tests/test_artifact_naming_round_trip.py`, `tests/test_check_d177_names.py`, `tests/test_releases.py`), bare `python3 -m pytest` (corroborating with `aw suite` if host load trips the core-tier wall-time budget per open backlog `90kuc-tit99`), `aw check plans`, `aw check all --agent`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check plans`, and `aw sanitize --agent` exit `0` with zero failures, and `aw check all --agent` reports zero errors and zero `check.name-nonconformant` findings (an isolated worktree without gitignored `.aw/system/layout.json` may report only the pre-existing `check.system-layout-missing` warning).
  - Execution state: performed

## Project conventions discovered (Step 0)

- Commit `5ef0f2859` (maintainer ruling 2026-11-09: one file-name parser for the whole toolkit) established `agent_workflows/artifact_naming.py` as the single filename-grammar authority for every record type. `agent_workflows/artifact_naming.py::is_plan_name_conformant` documents itself as the filename-conformance rule applied by both `aw ipd lint` (`IPD-N001`) and `aw check`.
- `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py` already requires and imports `agent_workflows.artifact_naming as _naming`. Its `is_conformant` function delegates directly to `_naming.is_plan_name_conformant`, and its `parse_name` function reads only `_naming.ARTIFACT_TYPE_FACETS`, `_naming._LEGACY_TIMESTAMP_CONFORMANT_RE`, and `_naming.LEGACY_RENAMABLE_RES`.
- `agent_workflows/check_engine.py` already imports `agent_workflows.artifact_naming as _naming` at module top and already calls `_naming.parse_attributed(p.name)` directly inside `check_names`.
- `agent_workflows/ipd_lint.py` keeps function-local imports for modules outside its top-level import list to avoid closing import cycles (documented above `ORCH_ROW_NOT_TYPED`). Calling `from agent_workflows import artifact_naming as _naming` inside `_name_conformant` follows this convention and imports a pure, stdlib-only leaf module (`artifact_naming` imports only `artifact_core`).
- `agent_workflows/check_engine.py::_load_normalizer` is called by three existing test files (`tests/test_one_filename_parser.py`, `tests/test_spec_id6_filenames.py`, and `tests/test_walkthrough_id6.py`) to load `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py` directly. Keeping `_load_normalizer` defined preserves those callers.
- `docs/cli-output-contract.md` ("Protocol Invariants and Anti-Greenwashing Rules") forbids reporting a clean outcome when validation was skipped or could not run.
- Bare `python3 -m pytest` is the required full-suite invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `check_names` returns `[]` silently when `_load_normalizer()` returns `None`. | `agent_workflows/check_engine.py::_load_normalizer` and `agent_workflows/check_engine.py::check_names` | Read-only probe against a temporary tree containing `.aw/records/plans/pending/not-a-grammar.md`: normal `check_names(root, "plans")` returns `[('check.name-nonconformant', 'filename does not match the plans grammar')]`, while patching `engine.resolve_source_root` to raise `SystemExit("missing")` causes `check_names(root, "plans")` to return `[]`. Observed in production during executed plan `65fan-nod14` (`E-17`) when running archived `agent_workflows` without `.aw/system/`. | Every `check.name-nonconformant` diagnostic vanishes silently with exit `0`, violating the anti-greenwashing contract in `docs/cli-output-contract.md`. |
| `ipd_lint._name_conformant` shares the exact twin silent-drop defect. | `agent_workflows/ipd_lint.py::_name_conformant` and `agent_workflows/ipd_lint.py::_with_name_check` | Read-only probe on `.aw/records/plans/pending/not-a-grammar.md`: normal `_with_name_check(res, bad, legacy=False)` returns `(['IPD-N001'], 'error')`, while patching `engine.resolve_source_root` to raise `SystemExit("missing")` causes `_with_name_check` to return `([], 'conforming')` because `_name_conformant` returns `True` when `_ce._load_normalizer()` returns `None`. | `aw ipd lint` silently reports a misnamed plan as `conforming` whenever `normalize_plan_names.py` cannot be located. |
| The dynamic disk load of `normalize_plan_names.py` is an obsolete circular indirection. | `agent_workflows/check_engine.py::check_names`, `agent_workflows/ipd_lint.py::_name_conformant`, `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py::is_conformant`, `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py::parse_name`, and `agent_workflows/artifact_naming.py` | `check_engine.py` imports `artifact_naming` at module top, yet `check_names` invokes `_load_normalizer()` via `importlib.util.spec_from_file_location` on `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`, which imports `agent_workflows.artifact_naming` right back. `is_conformant` is a one-line wrapper around `artifact_naming.is_plan_name_conformant`, and `parse_name` uses only `ARTIFACT_TYPE_FACETS`, `_LEGACY_TIMESTAMP_CONFORMANT_RE`, and `LEGACY_RENAMABLE_RES`, all already owned by `artifact_naming`. | Removing the runtime script load from `check_names` and `_name_conformant` eliminates the failure mode completely without inventing a new rule id or severity policy, and removes repeated per-call disk execution of `normalize_plan_names.py`. |
| Backlog item `46dow-nur16` cites `.aw/system/setup-repo/tools/normalize_plan_names.py`, whereas the tracked script path is `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`. | `.aw/records/backlog/graduated/20261124-checknamess-01-46dow-nur16-check-names-silently-returns-no-diagnostics-when-t.backlog.md` and `agent_workflows/engine.py::resolve_source_root` | `find . -name "normalize_plan_names.py"` locates only `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`; `engine.resolve_source_root(None)` descends into `.aw/system/workflows/` before `_load_normalizer` appends `setup-repo/tools/normalize_plan_names.py`. | Scope paths and delegation edits must target `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`. |

## Proposed changes (ordered, validatable)

### Component delegation and evaluation flow

```mermaid
classDiagram
    class artifact_naming {
        +is_plan_name_conformant(name, expected_type, require_id6)
        +parse_legacy_plan_name(filename)
        +parse_attributed(name)
    }
    class check_engine {
        +check_names(repo_root, record_type, legacy, include_untracked, include_retired)
        +_load_normalizer()
    }
    class ipd_lint {
        +_name_conformant(path, legacy)
    }
    class normalize_plan_names {
        +is_conformant(filename, expected_type, require_id6)
        +parse_name(filename)
    }
    check_engine --> artifact_naming : calls directly
    ipd_lint --> artifact_naming : calls directly
    normalize_plan_names --> artifact_naming : delegates grammar
```

```mermaid
flowchart TD
    A["check_engine.check_names(repo_root, record_type, legacy)"] --> B{"_TYPE_FACET.get(record_type) is None?"}
    B -->|Yes| Z["Return [] (research or non-faceted type)"]
    B -->|No| C["Iterate record files via _iter_type_files"]
    C --> D{"artifact_naming.is_plan_name_conformant(name, facet, require_id6)?"}
    D -->|Yes| N["Next file"]
    D -->|No| E{"Matching D177 attributed name and metadata?"}
    E -->|Yes| N
    E -->|No| F{"legacy and not require_id6 and artifact_naming.parse_legacy_plan_name(name)?"}
    F -->|Yes| N
    F -->|No| G["Append Drift(check.name-nonconformant)"]
    G --> N
```

### 1. Add `LegacyPlanName` and `parse_legacy_plan_name` to `agent_workflows/artifact_naming.py` and delegate from `normalize_plan_names.py` (`E-01`)

1. In `agent_workflows/artifact_naming.py`, define:
   ```python
   class LegacyPlanName(NamedTuple):
       date: Optional[str]
       time: Optional[str]
       nn: Optional[str]
       slug: str
       conformant: bool
   ```
   and `parse_legacy_plan_name(filename: str) -> Optional[LegacyPlanName]` with the exact logic currently in `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py::parse_name`:
   - Strip at most one closed-enum facet suffix `f".{facet}.md"` for `facet` in `ARTIFACT_TYPE_FACETS`, replacing it with `".md"`.
   - Match `_LEGACY_TIMESTAMP_CONFORMANT_RE`; when matched, return `LegacyPlanName(m.group("date"), m.group("hhmm"), m.group("nn"), m.group("slug"), True)`.
   - Otherwise iterate `LEGACY_RENAMABLE_RES`; on the first match, normalize compact `date` from `gd["date"]` or `f"{gd['y']}{gd['mo']}{gd['d']}"` and return `LegacyPlanName(date, gd.get("time"), gd.get("nn"), gd["slug"], False)`.
   - Return `None` if no pattern matches.
2. In `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py::parse_name`, delegate directly to `_naming.parse_legacy_plan_name(filename)`:
   ```python
   def parse_name(filename: str) -> Optional[Parsed]:
       parsed = _naming.parse_legacy_plan_name(filename)
       return Parsed(*parsed) if parsed is not None else None
   ```
   Preserve `Parsed` and the existing module-level `_ARTIFACT_TYPE_FACETS`, `_FACET_ALT`, `_CLUSTERED_RE`, `_NEW_RE`, and `_LEGACY_RES` bindings for backward compatibility.

### 2. Call `artifact_naming` directly in `agent_workflows/check_engine.py::check_names` (`E-02`)

1. In `agent_workflows/check_engine.py::check_names`:
   - Remove `npn = _load_normalizer()` and `if npn is None: return []`.
   - Replace `npn.is_conformant(p.name, expected_type=facet, require_id6=require_id6)` with `_naming.is_plan_name_conformant(p.name, expected_type=facet, require_id6=require_id6)`.
   - Replace `npn.parse_name(p.name) is not None` with `_naming.parse_legacy_plan_name(p.name) is not None`.
   - Remove the redundant local `from agent_workflows import artifact_naming as _naming` inside the file loop (module-level `from agent_workflows import artifact_naming as _naming` already binds `_naming`).
   - Update `check_names`'s docstring to state that it validates filenames directly through `agent_workflows.artifact_naming` rather than loading `normalize_plan_names.py` from disk.
2. Keep `agent_workflows/check_engine.py::_load_normalizer` defined and update its docstring to note that it loads the standalone `normalize_plan_names.py` script for parity checks and script callers, while `check_names` and `ipd_lint` validate through `agent_workflows.artifact_naming` directly.

### 3. Call `artifact_naming` directly in `agent_workflows/ipd_lint.py::_name_conformant` (`E-03`)

1. In `agent_workflows/ipd_lint.py::_name_conformant`:
   - Replace the function-local `check_engine` import, `_ce._load_normalizer()` call, `if npn is None: return True`, and broad `except Exception: return True` with:
     ```python
     from agent_workflows import artifact_naming as _naming

     if _naming.is_plan_name_conformant(path.name, expected_type="ipd"):
         return True
     if legacy and _naming.parse_legacy_plan_name(path.name) is not None:
         return True
     return False
     ```
   - Update `_name_conformant`'s docstring to state that it validates filenames directly against `agent_workflows.artifact_naming`.
   - Update the function-local import precedent comment in `agent_workflows/ipd_lint.py` (above `ORCH_ROW_NOT_TYPED`) so it accurately says `_name_conformant` imports `artifact_naming` in its body.

### 4. Add behavioral regression and parity tests (`E-04`)

1. In `tests/test_check_engine.py`:
   - Add a test verifying that `check_engine.check_names` still emits `check.name-nonconformant` on a misnamed plan, accepts a conformant plan, accepts a recognized legacy name (`2026-01-01-old-hyphenated.md`) when `legacy=True`, rejects an unrecognized name even when `legacy=True`, and enforces post-cutover `require_id6` on specs while patching `agent_workflows.engine.resolve_source_root` to raise `SystemExit("missing")` and while patching `agent_workflows.check_engine._load_normalizer` to return `None`.
   - Add a command-line interface (CLI) regression test invoking `agent_workflows.cli.main(["check", "plans", "names", "--agent", "--dir", str(root)])` with `engine.resolve_source_root` patched to raise `SystemExit("missing")` against a fixture tree containing a misnamed plan, asserting exit code `1` and `check.name-nonconformant` in the parsed JSONL `diagnostics` list.
2. In `tests/test_ipd_lint.py::NameConformityTests`:
   - Add a test driving `ipd_lint._with_name_check` across conformant, nonconformant, legacy-recognized (`legacy=True` and `legacy=False`), and unrecognized-with-legacy cases while patching `agent_workflows.engine.resolve_source_root` to raise `SystemExit("missing")` and while patching `agent_workflows.check_engine._load_normalizer` to return `None`, asserting `IPD-N001` and `DISPOSITION_ERROR` on every nonconformant case and `DISPOSITION_CONFORMING` on every accepted case.
3. In `tests/test_one_filename_parser.py`:
   - Add a parity test comparing `npn.parse_name(name)` against `N.parse_legacy_plan_name(name)` across `ALL_NAMES` plus representative legacy renamable shapes (`20260101-1200-slug.md`, `20260101-01-slug.md`, `2026-01-01-01-slug.md`, `2026-01-01-slug.md`, `20260101-slug.md`, `2026-01-01-slug.ipd.md`, `20260101-1200-01-slug.spec.md`, and `not-a-grammar.md`), asserting identical tuple values (`tuple(got) == tuple(want)` when non-`None`, and both `None` otherwise) and verifying `isinstance(got, npn.Parsed)`.

### 5. Run verification pass (`E-05`)

Run `ruff`, `mypy`, the targeted pytest modules, bare `python3 -m pytest` (with `aw suite` corroboration if host load trips the core-tier wall-time budget per open backlog `90kuc-tit99`), `aw check plans`, `aw check all --agent`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only the four production modules implementing or delegating filename conformance (`agent_workflows/artifact_naming.py`, `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`) and the three corresponding test modules (`tests/test_check_engine.py`, `tests/test_ipd_lint.py`, `tests/test_one_filename_parser.py`) are modified. This plan deliberately does not delete `check_engine._load_normalizer`, does not change `normalize_plan_names.py`'s CLI interface or `Parsed` return type, and does not add a new `check.*` rule id.
- Under-scope: none. Repository-wide search for `_load_normalizer` confirmed that `agent_workflows/check_engine.py::check_names` and `agent_workflows/ipd_lint.py::_name_conformant` are the only two production callers of `_load_normalizer`; the remaining three references are test helpers (`tests/test_one_filename_parser.py`, `tests/test_spec_id6_filenames.py`, `tests/test_walkthrough_id6.py`).

## Required tests / validation

- Lint check on all modified Python files: `python3 -m ruff check --select F agent_workflows/artifact_naming.py .aw/system/workflows/setup-repo/tools/normalize_plan_names.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified package modules: `python3 -m mypy agent_workflows/artifact_naming.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py` (expect exit `0`, `Success: no issues found in 3 source files`).
- Targeted behavioral and parity test suites: `python3 -m pytest tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py tests/test_spec_id6_filenames.py tests/test_walkthrough_id6.py tests/test_artifact_naming_round_trip.py tests/test_check_d177_names.py tests/test_releases.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load per open backlog `90kuc-tit99`, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository check and leak-sanitization gates: `aw check plans` (expect exit `0`, zero errors and zero warnings), `aw check all --agent` (expect `findings == 0` or `findings_by_severity.error == 0`, and zero `check.name-nonconformant` findings; an isolated worktree without gitignored `.aw/system/layout.json` may emit only `check.system-layout-missing` at `warning` severity), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Commit `5ef0f2859` (maintainer ruling 2026-11-09) and `agent_workflows/artifact_naming.py::is_plan_name_conformant` already establish `agent_workflows/artifact_naming.py` as the single filename-grammar authority for `aw check` and `aw ipd lint`, and `docs/cli-output-contract.md` ("Protocol Invariants and Anti-Greenwashing Rules") already prohibits silent clean results when validation is skipped. No specification or user-facing documentation changes are required.

## Open questions

### OQ-01: Should `check_names` call `agent_workflows.artifact_naming` directly instead of keeping `_load_normalizer()` and emitting a new warning rule when `normalize_plan_names.py` is missing?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Repository evidence resolves this directly: (1) commit `5ef0f2859` (maintainer ruling 2026-11-09) made `agent_workflows/artifact_naming.py` the single filename-grammar authority for the entire toolkit; (2) `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py` already imports `agent_workflows.artifact_naming` and delegates `is_conformant` directly to `artifact_naming.is_plan_name_conformant`, while `parse_name` uses only `ARTIFACT_TYPE_FACETS`, `_LEGACY_TIMESTAMP_CONFORMANT_RE`, and `LEGACY_RENAMABLE_RES` from `artifact_naming`; (3) `agent_workflows/check_engine.py` already imports `artifact_naming` at module top. Calling `artifact_naming` directly eliminates the silent-drop failure mode completely so `check.name-nonconformant` never vanishes, avoids inventing a new public rule id and severity tier, and removes unnecessary per-call disk execution of `normalize_plan_names.py`. Recommendation strength: very strong.

### OQ-02: Should `agent_workflows/ipd_lint.py::_name_conformant` also switch to `agent_workflows.artifact_naming` directly, and should `check_engine._load_normalizer` remain defined?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes to both. Live read-only probing confirmed that `ipd_lint.py::_name_conformant` is the only other production caller of `check_engine._load_normalizer` and suffers the exact same silent drop (`IPD-N001` disappears and returns `conforming` when `engine.resolve_source_root` raises `SystemExit`). Keeping `check_engine._load_normalizer` defined preserves backward compatibility for the three existing test modules (`tests/test_one_filename_parser.py`, `tests/test_spec_id6_filenames.py`, and `tests/test_walkthrough_id6.py`) that load `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py` directly. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_naming.py .aw/system/workflows/setup-repo/tools/normalize_plan_names.py` showing `LegacyPlanName`, `parse_legacy_plan_name`, and `normalize_plan_names.parse_name` delegating to `_naming.parse_legacy_plan_name`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/artifact_naming.py .aw/system/workflows/setup-repo/tools/normalize_plan_names.py` and `python3 -m mypy agent_workflows/artifact_naming.py`.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/setup-repo/tools/normalize_plan_names.py b/.aw/system/workflows/setup-repo/tools/normalize_plan_names.py
    index 0eac78160..5925858e0 100644
    --- a/.aw/system/workflows/setup-repo/tools/normalize_plan_names.py
    +++ b/.aw/system/workflows/setup-repo/tools/normalize_plan_names.py
    @@ -172,31 +172,8 @@ def parse_name(filename: str) -> Optional[Parsed]:
         a date), or None if the name matches no known shape (e.g. non-numeric).
         """

    -    # Strip a known uniform-grammar facet (`<...>.<type>.md` -> `<...>.md`) so a faceted name parses
    -    # identically to its bare form (spec 20260817-39zak-xis24-01). Only a CLOSED-enum facet is stripped.
    -    for _facet in _ARTIFACT_TYPE_FACETS:
    -        _suffix = f".{_facet}.md"
    -        if filename.endswith(_suffix):
    -            filename = filename[: -len(_suffix)] + ".md"
    -            break
    -
    -    m = _NEW_RE.match(filename)
    -    if m:
    -        return Parsed(
    -            m.group("date"), m.group("hhmm"), m.group("nn"), m.group("slug"), True
    -        )
    -    for rx in _LEGACY_RES:
    -        m = rx.match(filename)
    -        if not m:
    -            continue
    -        gd = m.groupdict()
    -        if "date" in gd and gd.get("date"):
    -            date = gd["date"]
    -        else:
    -            # Hyphenated YYYY-MM-DD -> compact YYYYMMDD (N-1: no hyphens survive into date).
    -            date = f"{gd['y']}{gd['mo']}{gd['d']}"
    -        return Parsed(date, gd.get("time"), gd.get("nn"), gd["slug"], False)
    -    return None
    +    parsed = _naming.parse_legacy_plan_name(filename)
    +    return Parsed(*parsed) if parsed is not None else None


     def is_conformant(
    diff --git a/agent_workflows/artifact_naming.py b/agent_workflows/artifact_naming.py
    index d742365e0..faddc613b 100644
    --- a/agent_workflows/artifact_naming.py
    +++ b/agent_workflows/artifact_naming.py
    @@ -288,6 +288,50 @@ LEGACY_RENAMABLE_RES = (
     )


    +class LegacyPlanName(NamedTuple):
    +    date: Optional[str]  # compact YYYYMMDD, or None if the name has no leading date
    +    time: Optional[str]  # HHMM if present in the name, else None
    +    nn: Optional[str]  # NN if present in the name, else None
    +    slug: str
    +    conformant: bool
    +
    +
    +def parse_legacy_plan_name(filename: str) -> Optional[LegacyPlanName]:
    +    """Parse a filename matching the canonical legacy timestamp or a renamable legacy shape.
    +
    +    Strips at most one closed-enum type facet from ``ARTIFACT_TYPE_FACETS`` before matching
    +    ``_LEGACY_TIMESTAMP_CONFORMANT_RE`` or ``LEGACY_RENAMABLE_RES``. Returns a
    +    ``LegacyPlanName`` with a compact ``YYYYMMDD`` ``date`` (normalizing hyphenated
    +    ``YYYY-MM-DD`` dates), or ``None`` when ``filename`` matches no recognized legacy shape.
    +    """
    +
    +    for facet in ARTIFACT_TYPE_FACETS:
    +        suffix = f".{facet}.md"
    +        if filename.endswith(suffix):
    +            filename = filename[: -len(suffix)] + ".md"
    +            break
    +
    +    m = _LEGACY_TIMESTAMP_CONFORMANT_RE.match(filename)
    +    if m:
    +        return LegacyPlanName(
    +            m.group("date"), m.group("hhmm"), m.group("nn"), m.group("slug"), True
    +        )
    +    for rx in LEGACY_RENAMABLE_RES:
    +        m = rx.match(filename)
    +        if not m:
    +            continue
    +        gd = m.groupdict()
    +        if "date" in gd and gd.get("date"):
    +            date = gd["date"]
    +        else:
    +            # Hyphenated YYYY-MM-DD -> compact YYYYMMDD (no hyphens survive into date).
    +            date = f"{gd['y']}{gd['mo']}{gd['d']}"
    +        return LegacyPlanName(
    +            date, gd.get("time"), gd.get("nn"), gd["slug"], False
    +        )
    +    return None
    +
    +
     def parse_legacy_timestamp(name: str):
    ```
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/artifact_naming.py .aw/system/workflows/setup-repo/tools/normalize_plan_names.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/artifact_naming.py` -> exit `0`: `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/check_engine.py` showing `check_names` calling `_naming.is_plan_name_conformant` and `_naming.parse_legacy_plan_name` directly with no `_load_normalizer()` call or silent `return []`, while `_load_normalizer` remains defined with an updated docstring, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/check_engine.py` and `python3 -m mypy agent_workflows/check_engine.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index c053051cb..52c0a2f7d 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -1474,8 +1474,13 @@ def _iter_type_files(


     def _load_normalizer():
    -    """Single loader for the shipped plan-name normalizer layout-agnostically (source checkout
    -    AND installed wheel). Returns the module or None if it cannot be located."""
    +    """Load the standalone ``normalize_plan_names.py`` script layout-agnostically (source checkout
    +    and installed wheel) for parity checks and script callers.
    +
    +    Returns the loaded module, or ``None`` if the script cannot be located. ``check_names`` and
    +    ``ipd_lint`` do not call this loader; they validate filenames directly through
    +    ``agent_workflows.artifact_naming``.
    +    """
         try:
             root = _engine.resolve_source_root(None)
         except SystemExit:
    @@ -1499,14 +1504,14 @@ def check_names(
         include_untracked: bool = False,
         include_retired: bool = False,
     ) -> List[_core.Drift]:
    -    """Filename-grammar conformity for a type's files. Research is skipped (own grammar). If the
    -    normalizer cannot be located, returns [] (names simply not checked)."""
    +    """Validate filename-grammar conformity for a record type directly through
    +    ``agent_workflows.artifact_naming`` rather than loading ``normalize_plan_names.py`` from disk.
    +
    +    Research and any other type without a clustered facet entry in ``_TYPE_FACET`` are skipped.
    +    """
         facet = _TYPE_FACET.get(record_type)
         if facet is None:
             return []  # research + any type without a clustered facet
    -    npn = _load_normalizer()
    -    if npn is None:
    -        return []
         drift: List[_core.Drift] = []
         for p in _iter_type_files(
             repo_root,
    @@ -1526,7 +1531,9 @@ def check_names(
                 require_id6 = _walkthrough_requires_id6(p.name, repo_root=repo_root)
             else:
                 require_id6 = False
    -        if npn.is_conformant(p.name, expected_type=facet, require_id6=require_id6):
    +        if _naming.is_plan_name_conformant(
    +            p.name, expected_type=facet, require_id6=require_id6
    +        ):
                 continue
             # D177 attribution facets (`YYYYMMDD-<set>-<NN>-<id6>-<slug>[.<ace>][.<model>].<type>.md`):
             # `meta_cli.py` explicitly enforces that filename `ace`/`model` facets match the metadata
    @@ -1534,7 +1541,6 @@ def check_names(
             # parses it with the expected type facet AND the artifact's metadata log declares matching
             # `ace`/`model` fields, while continuing to reject stray unattributed dots in slugs.
             from agent_workflows import artifact_meta as _meta
    -        from agent_workflows import artifact_naming as _naming

             _attr = _naming.parse_attributed(p.name)
             if (
    @@ -1561,11 +1567,16 @@ def check_names(
                         _attr.model or None
                     ) == _exp_model:
                         continue
    -        # legacy=True allows a name that FAILS is_conformant but is a RECOGNIZED legacy shape
    -        # (parse_name non-None) - e.g. hyphenated-date YYYY-MM-DD-<slug>.md. The classic
    -        # YYYYMMDD-HHMM-NN form is already is_conformant, so it never reaches here. This grandfather
    -        # path does NOT apply once require_id6 is in force (a post-cutover legacy spec must convert).
    -        if legacy and not require_id6 and npn.parse_name(p.name) is not None:
    +        # legacy=True allows a name that fails is_plan_name_conformant but matches a recognized
    +        # legacy shape (parse_legacy_plan_name non-None) - e.g. hyphenated-date YYYY-MM-DD-<slug>.md.
    +        # The classic YYYYMMDD-HHMM-NN form is already conformant, so it never reaches here. This
    +        # grandfather path does NOT apply once require_id6 is in force (a post-cutover legacy spec
    +        # must convert).
    +        if (
    +            legacy
    +            and not require_id6
    +            and _naming.parse_legacy_plan_name(p.name) is not None
    +        ):
                 continue
             detail = f"filename does not match the {record_type} grammar"
             if require_id6:
    ```
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/check_engine.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/check_engine.py` -> exit `0`: `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/ipd_lint.py` showing `_name_conformant` importing `agent_workflows.artifact_naming as _naming` locally and calling `_naming.is_plan_name_conformant` and `_naming.parse_legacy_plan_name` directly (with no `_ce._load_normalizer()` call or silent `return True`), together with the updated docstring and precedent comment, and the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/ipd_lint.py` and `python3 -m mypy agent_workflows/ipd_lint.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/ipd_lint.py b/agent_workflows/ipd_lint.py
    index 57da99c8a..18a1367df 100644
    --- a/agent_workflows/ipd_lint.py
    +++ b/agent_workflows/ipd_lint.py
    @@ -137,25 +137,19 @@ C_PROSE_DASH = "IPD-C802"


     def _name_conformant(path: Path, legacy: bool) -> bool:
    -    """True if the plan's FILENAME conforms to the clustered `.ipd.md` grammar. Loads the shipped
    -    normalizer the portable way (engine.resolve_source_root, like check_engine). When it cannot be
    -    located, returns True (do not flag on an unavailable normalizer). With legacy=True, a name that
    -    fails is_conformant but is a recognized legacy shape (parse_name non-None) is accepted."""
    -    try:
    -        # Reuse the portable normalizer loader in check_engine (the `agent_workflows` package is
    -        # whitelisted for this stdlib-only module; check_engine owns the layout-agnostic path logic).
    -        from agent_workflows import check_engine as _ce
    +    """Return True if the plan filename conforms to the clustered ``.ipd.md`` grammar.

    -        npn = _ce._load_normalizer()
    -        if npn is None:
    -            return True
    -        if npn.is_conformant(path.name, expected_type="ipd"):
    -            return True
    -        if legacy and npn.parse_name(path.name) is not None:
    -            return True
    -        return False
    -    except Exception:
    -        return True  # never let a name-check failure produce a false structural error
    +    Validates filenames directly against ``agent_workflows.artifact_naming``. When ``legacy=True``,
    +    a filename that fails ``is_plan_name_conformant`` but matches a recognized legacy shape
    +    (``parse_legacy_plan_name`` non-None) is accepted.
    +    """
    +    from agent_workflows import artifact_naming as _naming
    +
    +    if _naming.is_plan_name_conformant(path.name, expected_type="ipd"):
    +        return True
    +    if legacy and _naming.parse_legacy_plan_name(path.name) is not None:
    +        return True
    +    return False


     def _with_name_check(res, path: Path, legacy: bool):
    @@ -3045,7 +3039,7 @@ def check_item_dependencies(
     # EVERY FIRST-PARTY IMPORT THIS SECTION NEEDS IS FUNCTION-LOCAL, AND THAT IS REQUIRED RATHER THAN
     # STYLISTIC: `ipd_set_plan` imports `ipd_lint` AT MODULE LEVEL, so a module-level import of it here
     # would close an import cycle. The established precedent in this file is `_name_conformant`, which
    -# imports `check_engine` in its body for the same reason.
    +# imports `artifact_naming` in its body.
    ```
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/ipd_lint.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/ipd_lint.py` -> exit `0`: `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the names of the new regression and parity test functions or methods added in `tests/test_check_engine.py`, `tests/test_ipd_lint.py`, and `tests/test_one_filename_parser.py` (exercising the direct `artifact_naming` paths implemented in `E-01`, `E-02`, and `E-03` with `engine.resolve_source_root` raising `SystemExit` and `check_engine._load_normalizer` returning `None`), together with the passing output (exit `0`, including pass counts) of `python3 -m pytest tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py`.
  - Observed evidence:
    Added tests:
    - `tests/test_check_engine.py::NameGrammarTests::test_check_names_does_not_drop_diagnostics_when_normalizer_is_unavailable`
    - `tests/test_check_engine.py::NameGrammarTests::test_cli_check_plans_names_flags_bad_name_when_source_root_unavailable`
    - `tests/test_ipd_lint.py::NameConformityTests::test_name_check_does_not_drop_diagnostics_when_normalizer_is_unavailable`
    - `tests/test_one_filename_parser.py::test_parse_name_matches_artifact_naming_parse_legacy_plan_name`
    Command: `python3 -m pytest tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py` -> exit `0`:
    ```text
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    146 passed in 4.82s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/artifact_naming.py .aw/system/workflows/setup-repo/tools/normalize_plan_names.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py`; (2) `python3 -m mypy agent_workflows/artifact_naming.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py`; (3) `python3 -m pytest tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py tests/test_spec_id6_filenames.py tests/test_walkthrough_id6.py tests/test_artifact_naming_round_trip.py tests/test_check_d177_names.py tests/test_releases.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check plans` and `aw check all --agent`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/artifact_naming.py .aw/system/workflows/setup-repo/tools/normalize_plan_names.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py` -> exit `0`: `All checks passed!`
    2. `python3 -m mypy agent_workflows/artifact_naming.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py` -> exit `0`: `Success: no issues found in 3 source files`
    3. `python3 -m pytest tests/test_check_engine.py tests/test_ipd_lint.py tests/test_one_filename_parser.py tests/test_spec_id6_filenames.py tests/test_walkthrough_id6.py tests/test_artifact_naming_round_trip.py tests/test_check_d177_names.py tests/test_releases.py` -> exit `0`: `200 passed in 5.52s` (`0 unlisted slow tests`)
    4. Bare `python3 -m pytest` -> exit `1` solely due to core-tier wall-time budget under host load (`Core tier wall time: 139.57s exceeded budget of 30.00s. Host 1-minute load average: 3.51 on 12 CPUs`, per open backlog `90kuc-tit99`): `4308 passed, 1 skipped, 11 warnings in 139.57s (0:02:19)`. Corroborated with `aw suite` -> exit `0`: `4308 passed, 1 skipped, 11 warnings in 123.32s (0:02:03)`.
    5. `aw check plans` -> exit `0`: `CONFORMS 9 plans checked` (`errors 0 warnings 0 info 9`). `aw check all --agent` -> exit `1`, `findings_by_severity: {"error": 0, "warning": 1, "info": 50}`, zero `check.name-nonconformant` findings; sole warning is pre-existing `.aw/system/layout.json` `check.system-layout-missing` in the isolated worktree.
    6. `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11782,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/artifact_naming.py`, `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `tests/test_check_engine.py`, `tests/test_ipd_lint.py`, `tests/test_one_filename_parser.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test, static check, or CLI run passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 14jen-nip63 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 14jen-nip63 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 14jen-nip63 --actor <agent/model> --message "<summary>" --apply` on completion.

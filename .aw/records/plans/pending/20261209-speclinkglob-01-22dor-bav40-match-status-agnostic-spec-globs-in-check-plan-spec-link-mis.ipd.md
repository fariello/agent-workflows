---
id: 22dor-bav40
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/22dor-bav40.jsonl; use `aw show 22dor-bav40`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Match status-agnostic spec globs in check_plan_spec_link_missing

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/check_engine.py::check_plan_spec_link_missing` so its `Scope-Paths` spec-edit exemption matches concrete specification file paths against spec-targeted status-agnostic globs using `agent_workflows/ipd_lifecycle.py::_scope_match`, while continuing to reject broad directory and catch-all wildcard entries. This Implementation Plan Document (IPD) implements graduated backlog item `67cek-doj88`. It prevents false-positive `check.plan-spec-link-missing` advisory findings on pending plans that declare a specification edit with a status-agnostic glob (such as `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`), and adds behavioral regression tests in `tests/test_check_engine_from_spec_missing.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Match spec-targeted Scope-Paths globs in agent_workflows/check_engine.py

- [x] E-01 In `agent_workflows/check_engine.py`, add a pure helper `_scope_entry_targets_spec_file(pattern: str, spec_file: str, spec_id: str) -> bool` directly above `check_plan_spec_link_missing`, and replace the literal membership check (`spec_file in scope_set`) inside `check_plan_spec_link_missing` with `_scope_entry_targets_spec_file(pat, spec_file, tok)` across each `spec_file` in `spec_files_by_id6.get(tok, ())` and each `pat` in `parsed_paths`. Implement `_scope_entry_targets_spec_file` to: (1) strip whitespace and convert backslashes to forward slashes on both `pattern` and `spec_file`, returning `False` if either is empty; (2) return `False` for directory-bounded entries ending in `/` or `/**`; (3) return `pat_norm == spec_norm` when `pat_norm` contains none of `*`, `?`, or `[` (rejecting bare directory prefixes such as `.aw/records/specs/approved`); (4) import `agent_workflows.ipd_lifecycle as _life` inside the function body and return `False` unless `_life._scope_match(spec_norm, pat_norm)` is `True`; and (5) compare the basename segments (`pat_base`, `spec_base`), returning `True` when `pat_base` has no glob characters and equals `spec_base`, or when `spec_id` is in `set(_core.iter_artifact_ids_in_text(pat_base))`, and `False` otherwise. Update the inline exemption comment in `check_plan_spec_link_missing` to reflect literal and spec-targeted glob matching. Leave `parse_cited_spec_ids`, `PLAN_SPEC_LINK_NO_SOURCE_SENTINELS`, `ipd_lifecycle._scope_match`, and the finding's `required` and `recovery` text unchanged.
  - Depends on: none
  - Expected outcome: `check_plan_spec_link_missing` exempts cited specifications whose concrete file path is targeted by an exact literal entry or a spec-targeted status-agnostic glob in `Scope-Paths`, while continuing to flag plans whose `Scope-Paths` contains only directory-bounded entries, bare directory prefixes, catch-all filename globs, or unrelated paths. Both `python3 -m ruff check --select F agent_workflows/check_engine.py` and `python3 -m mypy agent_workflows/check_engine.py` exit `0`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests in tests/test_check_engine_from_spec_missing.py

- [x] E-02 In `tests/test_check_engine_from_spec_missing.py::TestCheckPlanSpecLinkMissing`, add behavioral regression tests calling `check_engine.check_plan_spec_link_missing` on isolated temporary repositories (asserting only on returned `Drift` lists and fields, with zero source-inspection or code-pinning assertions) covering nine scenarios: (a) status-agnostic double-star glob with exact basename matching a specification in a status directory (`.aw/records/specs/**/<spec-filename>`) when cited in `## Concern` yields zero findings; (b) the same status-agnostic double-star glob when the specification ID is cited only in `Scope-Paths` (not in `## Concern` or `## Scope`) yields zero findings; (c) status-agnostic double-star glob matching a specification located directly under `.aw/records/specs/<spec-filename>` (flat zero-segment `**` match) yields zero findings; (d) single-segment status wildcard (`.aw/records/specs/*/<spec-filename>`) yields zero findings; (e) ID-targeted filename glob (`.aw/records/specs/**/*<spec-id6>*.spec.md`) yields zero findings; (f) partial exemption where a plan cites two specifications and declares a status-agnostic glob for only one reports only the unedited specification; (g) a status-agnostic glob targeting a different specification file than the cited specification still reports the cited specification; (h) broad directory globs and bare directory prefixes (`.aw/records/specs/**`, `.aw/records/specs/approved/**`, and `.aw/records/specs/approved`) still report the cited specification alongside existing `test_plan_with_directory_scope_paths_fires`; and (i) broad catch-all filename globs (`.aw/records/specs/**/*.spec.md` and `.aw/records/specs/*/*.spec.md`) still report the cited specification. Keep all existing tests in `tests/test_check_engine_from_spec_missing.py` passing without weakening any assertion.
  - Depends on: E-01
  - Expected outcome: Every existing and added test in `tests/test_check_engine_from_spec_missing.py` passes via `python3 -m pytest tests/test_check_engine_from_spec_missing.py -v`, verifies observable `check_plan_spec_link_missing` outputs only, and `python3 -m ruff check --select F tests/test_check_engine_from_spec_missing.py` exits `0`.
  - Execution state: performed

### Task group 3: Run static checks, test suites, and repository integrity gates

- [x] E-03 Run static checks (`python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine_from_spec_missing.py` and `python3 -m mypy agent_workflows/check_engine.py`), targeted pytest suites (`python3 -m pytest tests/test_check_engine_from_spec_missing.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_checkers.py tests/test_readers_check_engine.py`), bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and repository integrity checks (`aw check plans`, `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`).
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check plans`, `aw check meta`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lifecycle.py::_scope_match` is the shared `Scope-Paths` matcher used by `agent_workflows/check_engine.py::check_scope_drift`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/work_cmd.py`, and `agent_workflows/runner_shared.py`. Its segment helper `_glob_segments_match` matches `**` against zero or more whole path segments and matches `*`, `?`, and `[...]` within a single segment.
- `agent_workflows/ipd_lifecycle.py::_scope_match` also matches directory-bounded entries (`dir/`, `dir/**`) and bare directory prefixes (`p.startswith(pat + "/")`). Calling `_scope_match` directly without filtering would allow a broad directory entry to match every specification file beneath that directory.
- Executed IPD `42tuz-wuf50` (`E-02` and `F-06`) established that broad directory entries must not exempt cited specifications from `check.plan-spec-link-missing`, and `tests/test_check_engine_from_spec_missing.py::TestCheckPlanSpecLinkMissing.test_plan_with_directory_scope_paths_fires` pins that `.aw/records/specs/approved/` continues to emit a finding.
- `agent_workflows/check_engine.py` imports `ipd_lifecycle` inside function bodies (as in `check_scope_drift` and `check_plan_lifecycle_history`) rather than at module top level to avoid circular imports.
- `agent_workflows/check_engine.py::parse_cited_spec_ids` extracts known specification IDs from `## Concern`, `## Scope`, legacy `Concern`/`Scope`/`Scope-Paths` bullets, and metadata-log `scope_paths` (both `list` and `str` forms) using `agent_workflows/artifact_core.py::iter_artifact_ids_in_text`.
- Bare `python3 -m pytest` runs the repository test suite with parallel workers (`pytest-xdist`) and randomized test order (`pytest-randomly`). Do not pass `-n0`, an extra `-q`, or `-p no:randomly`. Tests must assert observable behavior and outcomes and must not inspect source code with `inspect`, `ast`, regex, or line counts.
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `check_plan_spec_link_missing` checks literal set membership (`spec_file in scope_set`), so a status-agnostic glob in `Scope-Paths` fails to exempt the specification it targets. | `agent_workflows/check_engine.py::check_plan_spec_link_missing` | Reproduced directly at HEAD: a pending plan with `scope_paths` containing `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` matches the concrete file `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` under `ipd_lifecycle._scope_match` (`True`), yet `check_plan_spec_link_missing` emits 1 advisory `info` finding (`check.plan-spec-link-missing`). | Every pending plan that uses the supported status-agnostic glob spelling to declare a specification edit receives a false-positive `check.plan-spec-link-missing` advisory finding. |
| Raw `ipd_lifecycle._scope_match` returns `True` for broad directory and catch-all wildcard entries that must not exempt cited specifications. | `agent_workflows/ipd_lifecycle.py::_scope_match` | Reproduced directly at HEAD against `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`: `_scope_match` returns `True` for `.aw/records/specs/approved/`, `.aw/records/specs/**`, `.aw/records/specs/approved`, and `.aw/records/specs/**/*.spec.md`. | Replacing `spec_file in scope_set` with unfiltered `_scope_match` would break `test_plan_with_directory_scope_paths_fires` and allow broad directory or catch-all entries to silence unrelated cited specifications. |
| `artifact_core.iter_artifact_ids_in_text` extracts canonical 10-character (`id10`) and legacy 6-character (`id6`) artifact identifiers from wildcarded specification basenames while returning no specification IDs for catch-all wildcards. | `agent_workflows/artifact_core.py::iter_artifact_ids_in_text` | Verified directly at HEAD: `*76hik-sih74*.spec.md` yields `['76hik-sih74']`, `*sp2001*.spec.md` yields `['sp2001']`, and `*.spec.md` yields `[]`. | `_scope_entry_targets_spec_file` can safely accept both exact-basename globs and ID-targeted filename globs while rejecting catch-all filename globs such as `*.spec.md`. |

## Proposed changes (ordered, validatable)

### 1. Add `_scope_entry_targets_spec_file` and update `check_plan_spec_link_missing` in `agent_workflows/check_engine.py` (`E-01`)

1. Directly above `check_plan_spec_link_missing` in `agent_workflows/check_engine.py`, add the pure helper:
   ```python
   def _scope_entry_targets_spec_file(
       pattern: str, spec_file: str, spec_id: str
   ) -> bool:
       """Return True when a Scope-Paths entry specifically targets ``spec_file``.

       Uses ``ipd_lifecycle._scope_match`` for glob evaluation while rejecting broad
       directory-bounded entries (``dir/``, ``dir/**``, bare directory prefixes) and
       catch-all filename wildcards (such as ``.aw/records/specs/**/*.spec.md``) that do
       not target the cited specification.
       """
       from agent_workflows import ipd_lifecycle as _life

       pat_norm = pattern.strip().replace("\\", "/")
       spec_norm = spec_file.strip().replace("\\", "/")
       if not pat_norm or not spec_norm:
           return False
       if pat_norm.endswith("/") or pat_norm.endswith("/**"):
           return False
       if not any(ch in pat_norm for ch in "*?["):
           return pat_norm == spec_norm
       if not _life._scope_match(spec_norm, pat_norm):
           return False
       pat_base = pat_norm.rsplit("/", 1)[-1]
       spec_base = spec_norm.rsplit("/", 1)[-1]
       if not any(ch in pat_base for ch in "*?["):
           return pat_base == spec_base
       return spec_id in set(_core.iter_artifact_ids_in_text(pat_base))
   ```
2. Inside `agent_workflows/check_engine.py::check_plan_spec_link_missing`, replace the literal exemption block:
   ```python
   if parsed_paths:
       scope_set = set(parsed_paths)
       cited = [
           tok
           for tok in cited
           if not any(
               spec_file in scope_set
               for spec_file in spec_files_by_id6.get(tok, ())
           )
       ]
   ```
   with:
   ```python
   if parsed_paths:
       cited = [
           tok
           for tok in cited
           if not any(
               _scope_entry_targets_spec_file(pat, spec_file, tok)
               for spec_file in spec_files_by_id6.get(tok, ())
               for pat in parsed_paths
           )
       ]
   ```
3. Update the inline comment above the `Scope-Paths` exemption block to state that each cited specification ID is dropped when a `Scope-Paths` entry targets its concrete specification file via exact path or a spec-targeted glob. Leave `parse_cited_spec_ids`, `PLAN_SPEC_LINK_NO_SOURCE_SENTINELS`, `ipd_lifecycle._scope_match`, and the finding's `required` and `recovery` strings unchanged.

```mermaid
flowchart TD
    A["Evaluate Scope-Paths pattern against spec_file and spec_id"] --> B["Normalize whitespace and slash separators"]
    B --> C{"Either normalized string empty or pattern ends with / or /**?"}
    C -->|Yes| R["Not exempt (return False)"]
    C -->|No| D{"Pattern contains *, ?, or [?"}
    D -->|No| E{"pat_norm == spec_norm?"}
    E -->|Yes| X["Exempt (return True)"]
    E -->|No| R
    D -->|Yes| F{"ipd_lifecycle._scope_match(spec_norm, pat_norm)?"}
    F -->|No| R
    F -->|Yes| G{"pat_base contains *, ?, or [?"}
    G -->|No| H{"pat_base == spec_base?"}
    H -->|Yes| X
    H -->|No| R
    G -->|Yes| I{"spec_id in iter_artifact_ids_in_text(pat_base)?"}
    I -->|Yes| X
    I -->|No| R
```

### 2. Add behavioral regression tests in `tests/test_check_engine_from_spec_missing.py` (`E-02`)

Extend `tests/test_check_engine_from_spec_missing.py::TestCheckPlanSpecLinkMissing` with behavioral tests using `_create_minimal_repo`, `_create_spec`, `_create_plan`, `tests/record_builder.py::RecordBuilder`, and `agent_workflows/artifact_meta.py::create` (asserting only on `agent_workflows/check_engine.py::check_plan_spec_link_missing` outputs):

1. **Status-agnostic double-star glob (cited in `## Concern`)**: a plan citing `62zek-fof27` in `## Concern` with `scope_paths=".aw/records/specs/**/20260901-62zek-fof27-01-62zek-fof27-test.spec.md"` returns zero findings.
2. **Status-agnostic double-star glob (cited only via `Scope-Paths`)**: a plan whose `## Concern` and `## Scope` do not mention any specification ID, and whose `scope_paths` contains `f"agent_workflows/check_engine.py, .aw/records/specs/**/{spec_path.name}"`, returns zero findings.
3. **Flat zero-segment `**` match**: create a specification directly at `.aw/records/specs/<spec-filename>` (no status subdirectory) using `agent_workflows/artifact_meta.py::create` with `destination=repo / ".aw" / "records" / "specs" / <spec-filename>` and `project_context=artifact_meta.legacy_context(repo)` (because `RecordBuilder.spec` enforces a status-subdirectory disposition), and verify that `scope_paths=".aw/records/specs/**/<spec-filename>"` returns zero findings.
4. **Single-segment status wildcard**: `scope_paths=f".aw/records/specs/*/{spec_path.name}"` matching `.aw/records/specs/approved/<spec-filename>` returns zero findings.
5. **ID-targeted filename glob**: `scope_paths=".aw/records/specs/**/*62zek-fof27*.spec.md"` returns zero findings.
6. **Partial exemption with status-agnostic glob**: a plan citing both `62zek-fof27` and `90noc-joc23` whose `Scope-Paths` declares `.aw/records/specs/**/<spec1-filename>` returns 1 finding naming `90noc-joc23` only (and not `62zek-fof27`).
7. **Status-agnostic glob for a different specification**: a plan citing `62zek-fof27` whose `Scope-Paths` declares `.aw/records/specs/**/<other-spec-filename>` returns 1 finding naming `62zek-fof27` (and not the other specification).
8. **Broad directory globs and bare directory prefix still fire**: plans citing `62zek-fof27` with `scope_paths=".aw/records/specs/**"`, `scope_paths=".aw/records/specs/approved/**"`, or `scope_paths=".aw/records/specs/approved"` each return 1 finding naming `62zek-fof27` (alongside the unchanged existing `test_plan_with_directory_scope_paths_fires`).
9. **Catch-all filename globs still fire**: plans citing `62zek-fof27` with `scope_paths=".aw/records/specs/**/*.spec.md"` or `scope_paths=".aw/records/specs/*/*.spec.md"` each return 1 finding naming `62zek-fof27`.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if the core-tier wall-time budget triggers under host load), `aw check plans`, `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/check_engine.py` and `tests/test_check_engine_from_spec_missing.py` are declared in `Scope-Paths`.
- Under-scope: none for backlog item `67cek-doj88`. Searching `agent_workflows/` for `scope_set`, `spec_files_by_id6`, and `parse_scope_paths` confirmed that `agent_workflows/check_engine.py::check_plan_spec_link_missing` is the only site comparing concrete specification paths against `Scope-Paths` via literal set membership. `agent_workflows/ipd_lifecycle.py::_scope_match` already implements zero-or-more-segment `**` glob matching and needs no edits.

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine_from_spec_missing.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/check_engine.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_check_engine_from_spec_missing.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_checkers.py tests/test_readers_check_engine.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Plan, metadata, release-gate, and leak checks: `aw check plans` (expect exit `0`), `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. No specification under `.aw/records/specs/` governs `check.plan-spec-link-missing`. `AGENTS.md` mentions `check.plan-spec-link-missing` only as an advisory nudge when a pending plan cites a specification without carrying the link, which remains accurate after this fix.

## Open questions

### OQ-01: Should `check_plan_spec_link_missing` call `ipd_lifecycle._scope_match` directly without filtering out directory-bounded entries or catch-all filename globs?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Executed IPD `42tuz-wuf50` (`E-02` and `F-06`) and the existing regression test `tests/test_check_engine_from_spec_missing.py::TestCheckPlanSpecLinkMissing.test_plan_with_directory_scope_paths_fires` establish that broad directory entries such as `.aw/records/specs/approved/` must not exempt cited specifications because a broad entry would silence every specification beneath it. The same false-negative risk applies to `.aw/records/specs/**`, bare directory prefixes such as `.aw/records/specs/approved`, and catch-all filename globs such as `.aw/records/specs/**/*.spec.md`. Routing matching through `_scope_entry_targets_spec_file` uses the shared `agent_workflows/ipd_lifecycle.py::_scope_match` matcher for glob evaluation while requiring each exempting entry to target the specific specification file (exact literal path, exact literal basename after a glob directory segment, or a wildcard basename naming the cited specification ID). Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/check_engine.py` showing `_scope_entry_targets_spec_file` and its use in `check_plan_spec_link_missing`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/check_engine.py` and `python3 -m mypy agent_workflows/check_engine.py`.
  - Observed evidence:
    `git diff agent_workflows/check_engine.py`:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index 52c0a2f7d..c7a429c2f 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -11548,6 +11548,35 @@ def parse_cited_spec_ids(
         return cited


    +def _scope_entry_targets_spec_file(
    +    pattern: str, spec_file: str, spec_id: str
    +) -> bool:
    +    """Return True when a Scope-Paths entry specifically targets ``spec_file``.
    +
    +    Uses ``ipd_lifecycle._scope_match`` for glob evaluation while rejecting broad
    +    directory-bounded entries (``dir/``, ``dir/**``, bare directory prefixes) and
    +    catch-all filename wildcards (such as ``.aw/records/specs/**/*.spec.md``) that do
    +    not target the cited specification.
    +    """
    +    from agent_workflows import ipd_lifecycle as _life
    +
    +    pat_norm = pattern.strip().replace("\\", "/")
    +    spec_norm = spec_file.strip().replace("\\", "/")
    +    if not pat_norm or not spec_norm:
    +        return False
    +    if pat_norm.endswith("/") or pat_norm.endswith("/**"):
    +        return False
    +    if not any(ch in pat_norm for ch in "*?["):
    +        return pat_norm == spec_norm
    +    if not _life._scope_match(spec_norm, pat_norm):
    +        return False
    +    pat_base = pat_norm.rsplit("/", 1)[-1]
    +    spec_base = spec_norm.rsplit("/", 1)[-1]
    +    if not any(ch in pat_base for ch in "*?["):
    +        return pat_base == spec_base
    +    return spec_id in set(_core.iter_artifact_ids_in_text(pat_base))
    +
    +
     @_with_scan_once
     def check_plan_spec_link_missing(
         repo_root: Path, include_untracked: bool = False
    @@ -11613,7 +11642,8 @@ def check_plan_spec_link_missing(
             if not cited:
                 continue

    -        # E-02: drop each cited id6 whose spec file path appears literally in Scope-Paths
    +        # Drop each cited specification ID whose concrete file is targeted by a Scope-Paths
    +        # entry (exact path or spec-targeted glob).
             sp_raw = (st_obj.fields or {}).get("scope_paths")
             if sp_raw is None:
                 sp_raw = _declared_bullet_fields(text).get("scope_paths")
    @@ -11630,13 +11660,13 @@ def check_plan_spec_link_missing(
                 else:
                     parsed_paths = []
                 if parsed_paths:
    -                scope_set = set(parsed_paths)
                     cited = [
                         tok
                         for tok in cited
                         if not any(
    -                        spec_file in scope_set
    +                        _scope_entry_targets_spec_file(pat, spec_file, tok)
                             for spec_file in spec_files_by_id6.get(tok, ())
    +                        for pat in parsed_paths
                         )
                     ]
                     if not cited:
    ```
    `python3 -m ruff check --select F agent_workflows/check_engine.py` (exit `0`): `All checks passed!`
    `python3 -m mypy agent_workflows/check_engine.py` (exit `0`): `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_check_engine_from_spec_missing.py` and the passing outputs (exit `0`) of `python3 -m pytest tests/test_check_engine_from_spec_missing.py -v` and `python3 -m ruff check --select F tests/test_check_engine_from_spec_missing.py`, naming the test methods covering all nine glob-exemption and broad-pattern non-exemption scenarios alongside the existing `test_plan_with_directory_scope_paths_fires`.
  - Observed evidence:
    `git diff --stat tests/test_check_engine_from_spec_missing.py`:
    `tests/test_check_engine_from_spec_missing.py | 178 +++++++++++++++++++++++++++` (`1 file changed, 178 insertions(+)`)
    `python3 -m pytest tests/test_check_engine_from_spec_missing.py -v` (exit `0`): `6 workers [44 items]`, `44 passed in 5.84s`.
    `python3 -m ruff check --select F tests/test_check_engine_from_spec_missing.py` (exit `0`): `All checks passed!`.
    Added behavioral test methods in `TestCheckPlanSpecLinkMissing` (alongside unchanged `test_plan_with_directory_scope_paths_fires`):
    (a) `test_plan_editing_cited_spec_with_status_agnostic_glob_exempt`;
    (b) `test_plan_citing_spec_only_via_status_agnostic_glob_in_scope_paths_exempt`;
    (c) `test_plan_editing_flat_spec_with_status_agnostic_glob_exempt`;
    (d) `test_plan_editing_cited_spec_with_single_segment_wildcard_exempt`;
    (e) `test_plan_editing_cited_spec_with_id_targeted_filename_glob_exempt`;
    (f) `test_plan_partial_spec_edit_with_status_agnostic_glob`;
    (g) `test_plan_with_status_agnostic_glob_for_different_spec_fires`;
    (h) `test_plan_with_broad_directory_globs_or_bare_prefix_fires`;
    (i) `test_plan_with_catch_all_filename_globs_fires`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine_from_spec_missing.py`; (2) `python3 -m mypy agent_workflows/check_engine.py`; (3) `python3 -m pytest tests/test_check_engine_from_spec_missing.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_checkers.py tests/test_readers_check_engine.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check plans`, `aw check meta`, and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    (1) `python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine_from_spec_missing.py` -> exit `0`: `All checks passed!`.
    (2) `python3 -m mypy agent_workflows/check_engine.py` -> exit `0`: `Success: no issues found in 1 source file`.
    (3) `python3 -m pytest tests/test_check_engine_from_spec_missing.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_checkers.py tests/test_readers_check_engine.py` -> exit `0`: `0 unlisted slow tests`, `106 passed in 7.66s`.
    (4) Bare `python3 -m pytest` -> exit `1` solely due to core-tier wall-time budget under host load (`Core tier wall time: 94.40s exceeded budget of 30.00s. Host 1-minute load average: 7.44 on 12 CPUs`; `4381 passed, 1 skipped, 11 warnings in 94.40s (0:01:34)`). Corroborated with `aw suite` -> exit `0`: `0 unlisted slow tests`, `4381 passed, 1 skipped, 11 warnings in 67.89s (0:01:07)`.
    (5) `aw check plans` -> exit `0` (`CONFORMS 9 plans checked; errors 0, warnings 0, info 9`); `aw check meta` -> exit `0` (`0 metadata drift findings across 3913 record(s)`); `aw check release-gates` -> exit `0` (`CONFORMS 72 release-gates checked; errors 0, warnings 0, info 0`).
    (6) `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11824,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/check_engine.py`, `tests/test_check_engine_from_spec_missing.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 22dor-bav40 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 22dor-bav40 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 22dor-bav40 --actor <agent/model> --message "<summary>" --apply` on completion.

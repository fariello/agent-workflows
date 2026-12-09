---
id: 40jox-wok93
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/40jox-wok93.jsonl; use `aw show 40jox-wok93`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Normalize paths via _finding_rel_path in check_engine._check_identity_slots

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Stop `agent_workflows/check_engine.py::_check_identity_slots` from interpolating raw machine-local absolute paths into `Drift.detail` for `check.id6-identity-slot` findings. This Implementation Plan Document (IPD) implements graduated backlog item `80vih-xeh17` by passing `repo_root` into `_check_identity_slots`, formatting every interpolated `owner` and `other_slot_holders[0]` path through `agent_workflows/check_engine.py::_finding_rel_path`, and pinning the normalized output across unit tests and command-line interface (CLI) surfaces (`--json` and `--agent --verbose`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Normalize interpolated paths in check_engine._check_identity_slots

- [x] E-01 In `agent_workflows/check_engine.py`, widen `_finding_rel_path`'s `repo_root` type annotation from `Path` to `Optional[Path]`, add `repo_root: Optional[Path] = None` to `_check_identity_slots`, pass `repo_root` from the call site in `check_collisions` (`_check_identity_slots(records, repo_root)`), and wrap all three `Drift.detail` path interpolations in `_check_identity_slots` with `_finding_rel_path(repo_root, ...)` (rule (a) `owner`, rule (b) declared `owner`, and rule (b) `other_slot_holders[0]`).
  - Depends on: none
  - Expected outcome: Every `check.id6-identity-slot` finding emitted by `_check_identity_slots` renders `owner` and `other_slot_holders[0]` via `_finding_rel_path(repo_root, ...)` as repo-relative POSIX paths (or leak-free fallbacks when `repo_root` is `None` or a path is outside the repository root); self-comparisons (`owner != path_str` and `h != path_str`) remain on raw `path_str` values; `Drift.location` remains `path_str`; `python3 -m ruff check --select F agent_workflows/check_engine.py` and `python3 -m mypy agent_workflows/check_engine.py` both exit `0`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests for path normalization in identity-slot findings

- [x] E-02 In `tests/test_check_engine.py::CollisionTests`, add behavioral regression tests verifying that: (a) all three `_check_identity_slots` branches invoked through `check_collisions(root)` (rule (a) mismatched declared `Id` with another file owning the slot `id6`, rule (b) undeclared file reusing a declared owner's `id6`, and rule (b) two undeclared files sharing a real slot `id6`) emit repo-relative POSIX paths in `Drift.detail` and never emit `str(root)`; (b) calling `_check_identity_slots(records)` directly without `repo_root` succeeds and normalizes absolute paths without leaking machine-local prefixes; and (c) running `aw check all --json --dir <root>` and `aw check all --agent --verbose --dir <root>` emits repo-relative POSIX paths with zero `str(root)` occurrences in `diagnostics[*].detail` (both surfaces) and `data.policy_findings[*].detail` (`--json`).
  - Depends on: E-01
  - Expected outcome: Every new and existing test in `tests/test_check_engine.py` passes via `python3 -m pytest tests/test_check_engine.py`, asserting only on observable outputs, exit codes, and returned `Drift` values (zero source-inspection or code-pinning assertions).
  - Execution state: performed

### Task group 3: Verify across static checks, targeted suites, full test suite, and integrity gates

- [x] E-03 Run static checks (`python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine.py` and `python3 -m mypy agent_workflows/check_engine.py`), run targeted pytest suites (`python3 -m pytest tests/test_check_engine.py tests/test_collision_population_parity.py tests/test_repo_relative_posix.py tests/test_readers_check_engine.py tests/test_walkthrough_id6.py tests/test_doctor.py`), run bare `python3 -m pytest` (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load per open backlog `90kuc-tit99`), and run `aw check all` and `aw sanitize --agent`.
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check all`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `docs/cli-output-contract.md` ("Path Sanitization and Leak Posture") requires every path-valued and free-text field on `--agent` and `--json` surfaces (including `detail`) to be repo-relative POSIX text, normalized without leading `./`, or home-path-redacted. Producer-composed fields that interpolate paths into prose are not reached by `agent_schema.normalize_repo_path`, so relativizing every path component during composition is the producer's responsibility.
- `agent_workflows/check_engine.py::_finding_rel_path` delegates to `agent_workflows/artifact_core.py::repo_relative_posix(path, repo_root)` (IPD `44sub-qek13`), which accepts `repo_root: Optional[Path | str] = None` and guarantees a leak-free fallback (in-root relative POSIX path, `.aw/records/` or `.agents/` segment truncation, or bare filename for external absolute paths).
- Both sibling collision rules in `agent_workflows/check_engine.py::check_collisions` already normalize interpolated paths in `Drift.detail` via `_finding_rel_path(repo_root, ...)` (`check.id6-collision` uses `_finding_rel_path(repo_root, seen_ids[id6])` and `check.setid-collision` uses `_finding_rel_path(repo_root, prev_path)`), while leaving `Drift.location` as raw `str(p)` for downstream relativization by `finding_dict`, `doctor._normalize_rel_path`, and `agent_schema.normalize_repo_path`.
- `agent_workflows/check_engine.py::_check_identity_slots` has exactly one call site in the repository: `agent_workflows/check_engine.py::check_collisions`.
- `agent_workflows/doctor.py::build_remediation` handles `"id6-identity-slot" in rule` using `d.location` only and does not parse paths out of `d.detail`.
- Existing tests in `tests/test_check_engine.py::CollisionTests`, `tests/test_collision_population_parity.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_readers_check_engine.py`, and `tests/test_walkthrough_id6.py` assert only on rule ids, basenames, or substrings that remain valid after normalizing `owner` and `other_slot_holders[0]` to repo-relative POSIX paths.
- Bare `python3 -m pytest` is the required full-suite invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `_check_identity_slots` takes no `repo_root` and interpolates raw absolute path strings into `Drift.detail` across all three branches. | `agent_workflows/check_engine.py::_check_identity_slots` and `agent_workflows/check_engine.py::check_collisions` | `check_collisions` appends `str(p)` (absolute path from `_iter_type_files`) into `records` and calls `_check_identity_slots(records)` without `repo_root`. Read-only probe against a temporary tree reproduces `str(root)` inside `Drift.detail` on all three branches: rule (a) `owner_str` (`is owned by <REPO_ROOT>/...`), rule (b) declared-owner (`declared by <REPO_ROOT>/...`), and rule (b) shared-slot (`in the identity slot of <REPO_ROOT>/...`). | Machine-local absolute paths leak into `Drift.detail`, violating `docs/cli-output-contract.md` ("Path Sanitization and Leak Posture"). |
| Leaked absolute paths reach both machine-readable CLI surfaces (`--json` and `--agent --verbose`). | `agent_workflows/cli.py` (`check` command) and `agent_workflows/check_engine.py::finding_dict` | Read-only subprocess probe on a fixture tree with two colliding records confirms: `aw check all --json` emits `<REPO_ROOT>/...` in both `diagnostics[*].detail` and `data.policy_findings[*].detail`; `aw check all --agent --verbose` emits `<REPO_ROOT>/...` in `diagnostics[*].detail`. Plain `--agent` (non-verbose) omits `detail`, so CLI regression tests for `--agent` must pass `--verbose` alongside `--json`. | Downstream JSON and verbose agent consumers receive unredacted local filesystem paths even though `location` is already normalized. |
| `_finding_rel_path` currently annotates `repo_root: Path` even though `artifact_core.repo_relative_posix` already accepts `Optional[Path \| str] = None`. | `agent_workflows/check_engine.py::_finding_rel_path` and `agent_workflows/artifact_core.py::repo_relative_posix` | `_finding_rel_path` immediately returns `_core.repo_relative_posix(path, repo_root)`, whose signature is `(path: Path \| str, repo_root: Optional[Path \| str] = None) -> str`. | Widening `_finding_rel_path`'s `repo_root` annotation to `Optional[Path]` lets `_check_identity_slots` default `repo_root: Optional[Path] = None` cleanly under `mypy` without branching or duplicating fallback logic. |

## Proposed changes (ordered, validatable)

### 1. Normalize interpolated paths in `agent_workflows/check_engine.py` (`E-01`)

1. In `agent_workflows/check_engine.py::_finding_rel_path`, widen the parameter annotation from `repo_root: Path` to `repo_root: Optional[Path]`. The body remains `return _core.repo_relative_posix(path, repo_root)`.
2. In `agent_workflows/check_engine.py::_check_identity_slots`, change the signature to:
   ```python
   def _check_identity_slots(
       records: List[tuple], repo_root: Optional[Path] = None
   ) -> List[_core.Drift]:
   ```
   Keep `owner != path_str` and `h != path_str` comparing raw `path_str` entries, keep `Drift.location` as `path_str`, and wrap all three `Drift.detail` path interpolations with `_finding_rel_path(repo_root, ...)`:
   - Rule (a) (`slot_id6 != declared_id` when `owner and owner != path_str`):
     ```python
     f"; id6 {slot_id6} is owned by {_finding_rel_path(repo_root, owner)}"
     ```
   - Rule (b), declared-owner branch (`owner is not None and owner != path_str`):
     ```python
     f"filename identity-slot id6 {slot_id6} is another file's identity (declared by {_finding_rel_path(repo_root, owner)}); this file declares no Id"
     ```
   - Rule (b), shared-slot branch (`elif other_slot_holders:`):
     ```python
     f"filename identity-slot id6 {slot_id6} is also in the identity slot of {_finding_rel_path(repo_root, other_slot_holders[0])}; this file declares no Id"
     ```
3. In `agent_workflows/check_engine.py::check_collisions`, change `drift.extend(_check_identity_slots(records))` to `drift.extend(_check_identity_slots(records, repo_root))`.

```mermaid
flowchart TD
    A["For each (path_str, declared_id, slot_id6) in records"] --> B{"slot_id6 is None?"}
    B -->|Yes| Z["Skip record"]
    B -->|No| C{"declared_id is not None?"}
    C -->|Yes| D{"slot_id6 != declared_id?"}
    D -->|No| Z
    D -->|Yes| E{"declared_owner has slot_id6 != path_str?"}
    E -->|Yes| F["Format owner via _finding_rel_path(repo_root, owner) in Drift.detail"]
    E -->|No| G["Emit Drift.detail with empty owner_str"]
    C -->|No| H{"_is_real_id6(slot_id6, declared_ids)?"}
    H -->|No| Z
    H -->|Yes| I{"declared_owner has slot_id6 != path_str?"}
    I -->|Yes| J["Format owner via _finding_rel_path(repo_root, owner) in Drift.detail"]
    I -->|No| K{"other_slot_holders non-empty?"}
    K -->|Yes| L["Format other_slot_holders[0] via _finding_rel_path(repo_root, other_slot_holders[0]) in Drift.detail"]
    K -->|No| Z
```

### 2. Add behavioral regression tests in `tests/test_check_engine.py` (`E-02`)

Add focused test methods to `tests/test_check_engine.py::CollisionTests`:

1. **All three `check_collisions` branches normalized**: Build a fixture tree with `_tree(...)` that triggers:
   - Rule (a): a plan declaring `abc123` (`20260101-demo-01-abc123-owner.ipd.md`) and a second plan with slot `abc123` declaring `def456` (`20260101-demo-02-abc123-mismatch.ipd.md`). Assert the finding's `detail` contains `.aw/records/plans/pending/20260101-demo-01-abc123-owner.ipd.md` and does not contain `str(root)`.
   - Rule (b), declared-owner branch: an undeclared walkthrough with slot `abc123` (`20260101-demo-01-abc123-w1.walkthrough.md`). Assert the finding's `detail` contains `(declared by .aw/records/plans/pending/20260101-demo-01-abc123-owner.ipd.md)` and does not contain `str(root)`.
   - Rule (b), shared-slot branch: two undeclared walkthroughs sharing real slot `xyz789` (`20260101-demo-01-xyz789-w2.walkthrough.md` and `20260101-demo-02-xyz789-w3.walkthrough.md`). Assert each finding's `detail` contains `.aw/records/walkthroughs/` for the counterpart and does not contain `str(root)`.
2. **Direct `_check_identity_slots(records)` fallback without `repo_root`**: Call `ce._check_identity_slots(records)` with 1 argument using synthetic absolute paths (one pair under `/tmp/fake-repo/.aw/records/...` and one pair outside any records segment such as `/tmp/external/20260101-demo-01-abc123-owner.ipd.md`). Assert that no finding's `detail` contains `/tmp/fake-repo` or `/tmp/external`, and that the path under `/tmp/fake-repo/.aw/records/...` truncates to `.aw/records/...` (from the `.aw/records/` segment onward) while the external path falls back to its bare filename.
3. **CLI machine-surface parity (`--json` and `--agent --verbose`)**: Run `python3 -m agent_workflows.cli check all --json --dir <root>` and `python3 -m agent_workflows.cli check all --agent --verbose --dir <root>` against the fixture tree from (1). Assert that `check.id6-identity-slot` appears in `diagnostics` (both surfaces) and `data.policy_findings` (`--json`), that every `check.id6-identity-slot` `detail` contains the expected repo-relative POSIX path, and that `str(root)` does not appear in any `check.id6-identity-slot` `detail` on either surface.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, the targeted pytest modules, bare `python3 -m pytest` (with `aw suite` corroboration if host load triggers the core-tier wall-time budget per open backlog `90kuc-tit99`), `aw check all`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `agent_workflows/check_engine.py` and `tests/test_check_engine.py` are required to normalize the three interpolated paths in `_check_identity_slots`, pass `repo_root` from `check_collisions`, widen `_finding_rel_path`'s `repo_root` annotation for `mypy`, and add unit plus CLI regression tests.
- Under-scope: none. Package-wide search confirmed that `agent_workflows/check_engine.py::check_collisions` is the only caller of `_check_identity_slots`, that both sibling collision rules in `check_collisions` (`check.id6-collision` and `check.setid-collision`) already call `_finding_rel_path(repo_root, ...)`, and that `agent_workflows/doctor.py::build_remediation` does not parse `d.detail` for `check.id6-identity-slot`.

## Required tests / validation

- Lint check on modified files: `python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine.py` (expect exit `0`, `All checks passed!`).
- Static type check on the edited module: `python3 -m mypy agent_workflows/check_engine.py` (expect exit `0`, `Success: no issues found in 1 source file`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_check_engine.py tests/test_collision_population_parity.py tests/test_repo_relative_posix.py tests/test_readers_check_engine.py tests/test_walkthrough_id6.py tests/test_doctor.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load per open backlog `90kuc-tit99`, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository check and leak-sanitization gates: `aw check all` (expect exit `0`) and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. `docs/cli-output-contract.md` ("Path Sanitization and Leak Posture") already requires producer-composed finding fields such as `detail` to normalize every interpolated path to repo-relative POSIX text. This plan brings `agent_workflows/check_engine.py::_check_identity_slots` into conformance with that contract; no specification or user-facing documentation changes are required.

## Open questions

### OQ-01: Should `_check_identity_slots` accept `repo_root: Optional[Path] = None` while `check_collisions` passes `repo_root`, and widen `_finding_rel_path`'s `repo_root` type to `Optional[Path]`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. `check_collisions` is the sole repository call site and passes `repo_root: Path` for full lexical and symlink-aware repo-relative normalization. Defaulting `repo_root: Optional[Path] = None` keeps any direct 1-argument `_check_identity_slots(records)` caller backward-compatible while still preventing absolute path leaks because `agent_workflows/artifact_core.py::repo_relative_posix(path, None)` truncates `.aw/records/` and `.agents/` segments and falls back to the bare filename for other absolute paths. Widening `_finding_rel_path`'s `repo_root` annotation to `Optional[Path]` aligns it with `repo_relative_posix` and keeps `mypy` clean. Recommendation strength: very strong.

### OQ-02: Should `Drift.location` in `_check_identity_slots` remain raw `path_str` rather than calling `_finding_rel_path` on `location`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Both sibling collision checks in `agent_workflows/check_engine.py::check_collisions` (`check.id6-collision` and `check.setid-collision`) pass `str(p)` to `Drift.location` and call `_finding_rel_path(repo_root, ...)` only for paths interpolated into `Drift.detail`. As documented on `_finding_rel_path` and verified by live `--json` and `--agent --verbose` probes, `finding_dict`, `doctor._normalize_rel_path`, and `agent_schema.normalize_repo_path` already relativize single-path `Drift.location` values. Keeping `Drift.location` as `path_str` preserves parity across all three collision rules. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/check_engine.py` showing `_finding_rel_path`'s `repo_root: Optional[Path]` annotation, `_check_identity_slots(records: List[tuple], repo_root: Optional[Path] = None)`, all three `_finding_rel_path(repo_root, ...)` interpolations in `Drift.detail`, and `_check_identity_slots(records, repo_root)` in `check_collisions`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/check_engine.py` and `python3 -m mypy agent_workflows/check_engine.py`.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/check_engine.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/check_engine.py` -> exit `0`: `Success: no issues found in 1 source file`
    - `git diff agent_workflows/check_engine.py`:
      ```diff
      diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
      index 637d7a710..c053051cb 100644
      --- a/agent_workflows/check_engine.py
      +++ b/agent_workflows/check_engine.py
      @@ -1200,7 +1200,7 @@ def finding_dict(
           }


      -def _finding_rel_path(repo_root: Path, path: Path | str) -> str:
      +def _finding_rel_path(repo_root: Optional[Path], path: Path | str) -> str:
           """Render ONE path as repo-relative POSIX text for interpolation into finding prose.

           Delegates to :func:`agent_workflows.artifact_core.repo_relative_posix` (IPD 44sub-qek13).
      @@ -2484,7 +2484,7 @@ def check_collisions(
                           else:
                               seen_sets[set_key] = (desc, str(p))

      -    drift.extend(_check_identity_slots(records))
      +    drift.extend(_check_identity_slots(records, repo_root))
           return drift


      @@ -3435,7 +3435,9 @@ def check_id_outside_metadata_region(
           return drift


      -def _check_identity_slots(records: List[tuple]) -> List[_core.Drift]:
      +def _check_identity_slots(
      +    records: List[tuple], repo_root: Optional[Path] = None
      +) -> List[_core.Drift]:
           """Validate the filename identity-slot id6 invariant (D140) over pre-gathered file records.

           ``records`` is a list of ``(path_str, declared_id_or_None, slot_id6_or_None)``. Returns
      @@ -3501,7 +3503,7 @@ def _check_identity_slots(records: List[tuple]) -> List[_core.Drift]:
                   if slot_id6 != declared_id:
                       owner = declared_owner.get(slot_id6)
                       owner_str = (
      -                    f"; id6 {slot_id6} is owned by {owner}"
      +                    f"; id6 {slot_id6} is owned by {_finding_rel_path(repo_root, owner)}"
                           if owner and owner != path_str
                           else ""
                       )
      @@ -3528,7 +3530,7 @@ def _check_identity_slots(records: List[tuple]) -> List[_core.Drift]:
                           _core.Drift(
                               path_str,
                               "check.id6-identity-slot",
      -                        f"filename identity-slot id6 {slot_id6} is another file's identity (declared by {owner}); this file declares no Id",
      +                        f"filename identity-slot id6 {slot_id6} is another file's identity (declared by {_finding_rel_path(repo_root, owner)}); this file declares no Id",
                           )
                       )
                   elif other_slot_holders:
      @@ -3536,7 +3538,7 @@ def _check_identity_slots(records: List[tuple]) -> List[_core.Drift]:
                           _core.Drift(
                               path_str,
                               "check.id6-identity-slot",
      -                        f"filename identity-slot id6 {slot_id6} is also in the identity slot of {other_slot_holders[0]}; this file declares no Id",
      +                        f"filename identity-slot id6 {slot_id6} is also in the identity slot of {_finding_rel_path(repo_root, other_slot_holders[0])}; this file declares no Id",
                           )
                       )
           return drift
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the names of the new test methods added to `tests/test_check_engine.py::CollisionTests` covering all three `check_collisions` branches, direct `_check_identity_slots(records)` calls with `repo_root=None`, and subprocess `aw check all --json` plus `aw check all --agent --verbose` assertions (exercising the normalized `check_collisions` / `_check_identity_slots` path updated in `E-01`), together with the passing output (exit `0`, including pass count) of `python3 -m pytest tests/test_check_engine.py`.
  - Observed evidence:
    - Added test methods in `tests/test_check_engine.py::CollisionTests`:
      - `test_identity_slot_details_normalize_paths_across_all_three_branches`
      - `test_check_identity_slots_direct_without_repo_root_normalizes_paths`
      - `test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths`
    - `python3 -m pytest tests/test_check_engine.py` -> exit `0`:
      `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      `60 passed in 4.23s`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine.py`; (2) `python3 -m mypy agent_workflows/check_engine.py`; (3) `python3 -m pytest tests/test_check_engine.py tests/test_collision_population_parity.py tests/test_repo_relative_posix.py tests/test_readers_check_engine.py tests/test_walkthrough_id6.py tests/test_doctor.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check all`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/check_engine.py tests/test_check_engine.py` -> exit `0`: `All checks passed!`
    2. `python3 -m mypy agent_workflows/check_engine.py` -> exit `0`: `Success: no issues found in 1 source file`
    3. `python3 -m pytest tests/test_check_engine.py tests/test_collision_population_parity.py tests/test_repo_relative_posix.py tests/test_readers_check_engine.py tests/test_walkthrough_id6.py tests/test_doctor.py` -> exit `0`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `178 passed in 6.55s`
    4. Bare `python3 -m pytest` -> exit `1` solely from `CORE TIER BUDGET EXCEEDED` (`Core tier wall time: 88.20s exceeded budget of 30.00s. Host 1-minute load average: 6.27 on 12 CPUs`, open backlog `90kuc-tit99`), with zero test failures (`0 unlisted slow tests`; `4303 passed, 1 skipped, 11 warnings in 88.19s (0:01:28)`). Corroborated with `aw suite` -> exit `0`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `4303 passed, 1 skipped, 11 warnings in 68.61s (0:01:08)` (`WARNING: Core tier wall time: 68.61s exceeded budget of 30.00s. Host 1-minute load average: 6.54 on 12 CPUs`).
    5. `aw check all` -> initial run in fresh isolated worktree exited `1` with `errors 0, warnings 1, info 50` solely on `check.system-layout-missing` (`.aw/system/layout.json`, gitignored, tracked by open backlog `19kat-quh92`). After emitting the gitignored layout artifacts via `engine.emit_layout_artifacts(Path("."))`, `aw check all` -> exit `0`: `✓ CONFORMS 4109 all checked` (`errors 0, warnings 0, info 50`).
    6. `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11782,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions (`OQ-01`, `OQ-02`) are resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/check_engine.py`, `tests/test_check_engine.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test, static check, or CLI run passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 40jox-wok93 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 40jox-wok93 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 40jox-wok93 --actor <agent/model> --message "<summary>" --apply` on completion.

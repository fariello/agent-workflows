---
id: 2rijnq
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/2rijnq.jsonl; use `aw show 2rijnq`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to run dashboard, viewer, telemetry, and profiler readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Run observability readers (`run_dashboard.py`, `run_viewer.py`, `run_analytics_telemetry.py`, and `aw_profile.py`) still hardcode `[a-z0-9]{6}` regexes on attempt filenames, retry keys, short stems, and `ipd_id6` telemetry schemas that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1).

## Scope

Update the six-character artifact-ID regexes in `agent_workflows/run_dashboard.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_analytics_telemetry.py`, and `agent_workflows/aw_profile.py` to embed `artifact_core.ARTIFACT_ID_PATTERN` with strict `\A...\Z` and `re.ASCII`, with behavioral core tests in `tests/test_artifact_id_observability_readers.py` (5 work files). EXCLUDES runner core (`mj97x8`), runner companions (`rgh871`), and allocator/issuance rollout (`ffuujj`..`lgh4yc`).

## Goal

Ensure run dashboards, `aw runs` short-stem parsing, telemetry schema validation (`ipd_id6`), and `aw profile` attempt-log matching parse and validate both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly while preserving existing compatibility field names and rejecting malformed or newline-bearing inputs (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format observability readers

- [ ] E-01 Update artifact-ID filename and retry-key regexes in `agent_workflows/run_dashboard.py` and `agent_workflows/run_viewer.py` (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1):
  - `agent_workflows/run_dashboard.py`: update the attempt-filename regex (line 732) and `_RETRY_KEY_RE` (line 1109) to embed `artifact_core.ARTIFACT_ID_PATTERN` anchored with `\A...\Z` and `re.ASCII` so `01-43bim-tox82-attempt-1` and `43bim-tox82:attempt-2` parse identically to `01-99mu2h-attempt-1` and `99mu2h:attempt-2`.
  - `agent_workflows/run_viewer.py`: update `_SHORT_STEM_RE` (line 2033) to embed `artifact_core.ARTIFACT_ID_PATTERN` (`rf"\A([a-z0-9-]+?)-({_core.ARTIFACT_ID_PATTERN})\Z"`, `re.ASCII`) so `<set>-43bim-tox82` and `<set>-99mu2h` both extract their exact `(set, id)` pair without splitting `43bim-tox82` across its internal hyphen.
  - Depends on: none
  - Expected outcome: `run_dashboard` and `run_viewer` parse `43bim-tox82` and legacy `id6` attempt artifacts, retry keys, and short stems cleanly.
  - Execution state: pending

- [ ] E-02 Update telemetry validation and profiler log matching in `agent_workflows/run_analytics_telemetry.py` and `agent_workflows/aw_profile.py` (spec `2aqq1c` R1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/run_analytics_telemetry.py`: update `"ipd_id6"` schema regex (line 280) from `re.compile(r"^[a-z0-9]{6}$")` to `re.compile(rf"\A{_core.ARTIFACT_ID_PATTERN}\Z", re.ASCII)`, closing the trailing-newline `$` gap while keeping the compatibility field name `ipd_id6`.
  - `agent_workflows/aw_profile.py`: update the attempt-log filename regex (line 162) to embed `artifact_core.ARTIFACT_ID_PATTERN` anchored with `\A...\Z` (preserving case-insensitive filename matching only if existing tests require it, or validating extracted lowercase canonical artifact IDs strictly via `artifact_core.is_valid_artifact_id` so uppercase `43BIM-TOX82` is rejected where required).
  - Depends on: E-01
  - Expected outcome: Telemetry validation accepts `ipd_id6 = "43bim-tox82"` and legacy `id6` while rejecting invalid/newline-bearing IDs, and `aw_profile` parses `01-43bim-tox82-attempt-1.jsonl` cleanly.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_observability_readers.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `43bim-tox82` and legacy `id6` across `run_dashboard` attempt/retry parsing, `run_viewer._SHORT_STEM_RE` on hyphenated set+id stems, `run_analytics_telemetry` `ipd_id6` schema validation (including trailing-newline and invalid-ID rejection), and `aw_profile` attempt-log parsing (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_observability_readers.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 5 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted observability tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `run_analytics_telemetry.py` keeps the wire/schema key name `ipd_id6` for backwards compatibility while validating canonical artifact ID values.
- `run_viewer.py::_SHORT_STEM_RE` uses a lazy prefix `([a-z0-9-]+?)-` before the ID; embedding `ARTIFACT_ID_PATTERN` (`43bim-tox82`) parses the full hyphenated ID cleanly because the trailing group is anchored to `\Z`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Four run observability modules hardcode `[a-z0-9]{6}` and `^...$` | `run_dashboard._RETRY_KEY_RE`, `run_viewer._SHORT_STEM_RE`, `run_analytics_telemetry` (`ipd_id6`), `aw_profile` attempt-log filename regex | Embed `artifact_core.ARTIFACT_ID_PATTERN` with `\A...\Z` and `re.ASCII` across all four modules |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["run_dashboard & run_viewer: dual-format attempt, retry-key, and short-stem regexes"] --> B["run_analytics_telemetry & aw_profile: dual-format ipd_id6 schema and profile log regex"]
    B --> C["tests/test_artifact_id_observability_readers.py: behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Update attempt, retry-key, and short-stem regexes in `run_dashboard.py` and `run_viewer.py`.
2. Update `ipd_id6` telemetry validation in `run_analytics_telemetry.py` and attempt-log matching in `aw_profile.py`.
3. Add `tests/test_artifact_id_observability_readers.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Per-repo issuance config, cross-worktree allocator, mnemonic set IDs, and remaining minters: owned by Orders 13-15 (`ffuujj`, `rk33e8`, `s2hrcv`).
  - Carrier: ffuujj

## Scope check

- Over-scope: none. Bounded to 5 work files (4 production modules + 1 test file).
- Under-scope: none. All four run observability modules are covered in full.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_observability_readers.py tests/test_run_dashboard.py tests/test_run_viewer.py tests/test_run_analytics_telemetry.py tests/test_aw_profile.py`
- `ruff check` and `ruff format --check` on `agent_workflows/run_dashboard.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_analytics_telemetry.py`, `agent_workflows/aw_profile.py`, and `tests/test_artifact_id_observability_readers.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_run_dashboard.py tests/test_run_viewer.py` plus test nodes in `tests/test_artifact_id_observability_readers.py` proving `run_dashboard` attempt/retry parsing and `run_viewer._SHORT_STEM_RE` accept `43bim-tox82` and legacy `id6` (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_run_analytics_telemetry.py tests/test_aw_profile.py` plus test nodes in `tests/test_artifact_id_observability_readers.py` proving `run_analytics_telemetry` (`ipd_id6`) and `aw_profile` accept `43bim-tox82` and legacy `id6` while rejecting malformed/newline-bearing tokens (spec `2aqq1c` R1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_observability_readers.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_observability_readers.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 5 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:rgh871` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/2rijnq.jsonl`, inspected with `aw show 2rijnq`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 2rijnq -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 2rijnq --apply` (never raw `git mv`).

---
id: rgh871
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/rgh871.jsonl; use `aw show rgh871`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to runner companions, question inbox, and partition

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Runner companion modules (`work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, and `partition.py`) still enforce six-character `is_valid_id6`, `len(value) == 6`, `-([a-z0-9]{6})-`, and `QID_PATTERN` patterns that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1).

## Scope

Update `agent_workflows/work_cmd.py`, `agent_workflows/agy_run.py`, `agent_workflows/review_sequence.py`, `agent_workflows/question_inbox.py`, and `agent_workflows/partition.py` to consume `artifact_core` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_runner_companions.py` (6 work files). EXCLUDES runner core (`mj97x8`) and run dashboard/viewer/telemetry/profiler readers (`2rijnq`).

## Goal

Ensure `aw work`, `agy_run` selector checks, step-mode `review_sequence` S5 question ID matching, `question_inbox` `QID_PATTERN`, and `aw partition` plan state reading accept both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs without breaking question-ID boundaries or security validation (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format runner companions, question inbox, and partition

- [ ] E-01 Update `agent_workflows/work_cmd.py`, `agent_workflows/agy_run.py`, and `agent_workflows/partition.py` to use `artifact_core` dual-format helpers (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1):
  - `agent_workflows/work_cmd.py`: switch `_core.is_valid_id6` / `_core.ID6_RE.match` in `_plan_id6_from_state` (lines 219, 223), `_read_plan_state` (line 262), `_trailers_from_args` (line 896, using strict `_core.is_valid_artifact_id` instead of prefix `match`), and `_default_commit_message` (lines 953, 961) to `_core.is_valid_artifact_id`.
  - `agent_workflows/agy_run.py`: replace `len(value) == 6 and value.isalnum() and value.lower() == value` in `_is_id6` (line 374) with `artifact_core.is_valid_artifact_id(value)` (or normalize explicit lookups if callers pass compact `43BIMTOX82`).
  - `agent_workflows/partition.py`: switch `_core.is_valid_id6` in `_read_plan_state` (lines 131, 141) to `_core.is_valid_artifact_id`.
  - Depends on: none
  - Expected outcome: `aw work`, `agy_run`, and `aw partition` resolve `43bim-tox82` and legacy `id6` plans cleanly while rejecting malformed or newline-bearing IDs.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/review_sequence.py` and `agent_workflows/question_inbox.py` to support both canonical artifact ID forms in question IDs and plan-filename extraction (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/review_sequence.py`: in `check_S5` (line 539), replace `re.search(r"-([a-z0-9]{6})-", plan_path.name)` with `artifact_naming.parse_clustered_prefix(plan_path.name)` (falling back to `re.search(rf"-({_core.ARTIFACT_ID_PATTERN})-", plan_path.name, re.ASCII)`) so `43bim-tox82` is extracted whole instead of truncated at its internal hyphen.
  - `agent_workflows/question_inbox.py`: update `QID_PATTERN` (line 26) from `r"^[0-9]{2,}-[a-z0-9]{6}-a[0-9]+-[A-Za-z0-9._-]{1,40}$"` to anchor with `\A...\Z` (`re.ASCII`) embedding `artifact_core.ARTIFACT_ID_PATTERN` (`rf"\A[0-9]{2,}-(?:{artifact_core.ARTIFACT_ID_PATTERN})-a[0-9]+-[A-Za-z0-9._-]{1,40}\Z"`), closing the `$` trailing-newline gap while accepting both `01-99mu2h-a1-slug` and `01-43bim-tox82-a1-slug` and rejecting malformed IDs (`01-03bim-tox82-a1-slug`, `01-43lim-tox82-a1-slug`).
  - Depends on: E-01
  - Expected outcome: Question-ID validation in `question_inbox` and S5 checking in `review_sequence` handle both `01-43bim-tox82-a1-...` and `01-99mu2h-a1-...` cleanly while rejecting malformed or newline-bearing QIDs.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_runner_companions.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `43bim-tox82` and legacy `id6` across `work_cmd` (`_plan_id6_from_state`, `_trailers_from_args`, `_default_commit_message`), `agy_run._is_id6`, `partition._read_plan_state`, `review_sequence.check_S5` on a `43bim-tox82` plan filename, and `question_inbox` QID validation (valid `01-43bim-tox82-a1-topic` and `01-99mu2h-a1-topic`; rejected invalid IDs and trailing newlines) (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_runner_companions.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 6 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted companion/inbox/partition tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `question_inbox.QID_PATTERN` is a trust-boundary validator for question IDs written into runner state and inbox answers; anchoring with `\A...\Z` and `re.ASCII` closes trailing-newline bypasses.
- `review_sequence.py::check_S5` extracts the plan ID from `plan_path.name` via `-([a-z0-9]{6})-`, which fails on hyphenated `43bim-tox82`.
- `agy_run.py::_is_id6` uses `len(value) == 6` directly rather than delegating to `artifact_core`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Five runner-companion modules reject `id10` | `work_cmd._plan_id6_from_state`, `agy_run._is_id6`, `review_sequence.check_S5`, `question_inbox.QID_PATTERN`, `partition._read_plan_state` | Update all five to consume `artifact_core` / `artifact_naming` dual-format helpers with `\A...\Z` and `re.ASCII` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["work_cmd, agy_run, partition: switch ID6 checks to is_valid_artifact_id"] --> B["review_sequence & question_inbox: hyphen-safe S5 extraction and dual-format QID_PATTERN"]
    B --> C["tests/test_artifact_id_runner_companions.py: behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Switch six-character checks in `work_cmd.py`, `agy_run.py`, and `partition.py` to `artifact_core.is_valid_artifact_id`.
2. Update `review_sequence.py` S5 plan-ID extraction and `question_inbox.py` `QID_PATTERN` (`\A...\Z`, `re.ASCII`).
3. Add `tests/test_artifact_id_runner_companions.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Run dashboard, viewer, telemetry, and profiler readers: owned by Order 12 (`2rijnq`).
  - Carrier: 2rijnq

## Scope check

- Over-scope: none. Bounded to 6 work files (5 production modules + 1 test file).
- Under-scope: none. All five runner-companion modules are covered in full.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_runner_companions.py tests/test_question_inbox.py tests/test_partition.py`
- `ruff check` and `ruff format --check` on `agent_workflows/work_cmd.py`, `agent_workflows/agy_run.py`, `agent_workflows/review_sequence.py`, `agent_workflows/question_inbox.py`, `agent_workflows/partition.py`, and `tests/test_artifact_id_runner_companions.py`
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
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_partition.py` plus test nodes in `tests/test_artifact_id_runner_companions.py` proving `work_cmd`, `agy_run._is_id6`, and `partition._read_plan_state` accept `43bim-tox82` and legacy `id6` while rejecting malformed/newline-bearing tokens (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_question_inbox.py` plus test nodes in `tests/test_artifact_id_runner_companions.py` proving `review_sequence.check_S5` and `question_inbox.QID_PATTERN` accept `43bim-tox82` and legacy `id6` QIDs while rejecting malformed IDs and trailing newlines (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_runner_companions.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_runner_companions.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 6 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:mj97x8` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/rgh871.jsonl`, inspected with `aw show rgh871`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit rgh871 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize rgh871 --apply` (never raw `git mv`).

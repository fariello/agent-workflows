---
id: 53vox-xax13
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/53vox-xax13.jsonl; use `aw show 53vox-xax13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to runner companions, question inbox, and partition

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Runner companion modules (`work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, and `partition.py`) still enforce six-character `is_valid_id6`, `len(value) == 6`, `-([a-z0-9]{6})-`, and `QID_PATTERN` patterns that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Update `agent_workflows/work_cmd.py`, `agent_workflows/agy_run.py`, `agent_workflows/review_sequence.py`, `agent_workflows/question_inbox.py`, and `agent_workflows/partition.py` to consume `artifact_core` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_runner_companions.py` (6 work files). EXCLUDES runner core (`45fij-nif38`) and run dashboard/viewer/telemetry/profiler readers (`81qep-vug20`).

## Goal

Ensure `aw work`, `agy_run` IPD and spec selectors, step-mode `review_sequence` S5 plan-ID extraction, `question_inbox` `QID_PATTERN`, and `aw partition` plan state reading accept both `MNCuVCu-CuVCuMN` (`43bim-tox82`, including compact `43BIMTOX82` lookups in `agy_run`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs without breaking question-ID boundaries or security validation (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format runner companions, question inbox, and partition

- [x] E-01 Update `agent_workflows/work_cmd.py`, `agent_workflows/agy_run.py`, and `agent_workflows/partition.py` to use `artifact_core` dual-format helpers (spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/work_cmd.py`: switch `_core.is_valid_id6` / `_core.ID6_RE.match` in `work_cmd.py::_plan_id6_from_state:219,223`, `work_cmd.py::_read_plan_state:262`, `work_cmd.py::_trailers_from_args:896` (keep exact unstripped `AW_ITEM_ID6` validation with no lookup normalization so canonical `43bim-tox82` and `99mu2h` emit `AW-Item` trailers while uppercase, compact, non-ASCII, and newline-bearing values warn on stderr and omit the trailer), and `work_cmd.py::_default_commit_message:953,961` to `_core.is_valid_artifact_id`.
  - `agent_workflows/agy_run.py` (keeping function-local `from agent_workflows import artifact_core as _core` imports per the module convention at lines 340, 422, 443):
    - Replace `len(value) == 6 and value.isalnum() and value.lower() == value` in `agy_run.py::_is_id6:374` with `_core.is_valid_artifact_id(value)`.
    - In `agy_run.py::resolve_ipd:411-415`, replace the `elif _is_id6(value):` branch with explicit lookup normalization via `norm_id = _core.normalize_artifact_id_lookup(value)` so when `norm_id is not None` it matches `[p for p in candidates if f"-{norm_id}-" in p.name]`, falling through to exact `p.name == value` matching on the unmutated `value` otherwise.
    - In `agy_run.py::resolve_spec:458`, compute `norm_id = _core.normalize_artifact_id_lookup(value)` and match `p.name == supplied.name or f"-{norm_id}-" in p.name or value in p.name` when `norm_id is not None` (preserving `p.name == supplied.name or value in p.name` for non-ID substrings and filenames).
    - In `agy_run.py::stable_id_from_filename:483`, update `"Cannot determine six-character plan ID from {path.name}."` to `"Cannot determine artifact ID from {path.name}."`.
  - `agent_workflows/partition.py`: switch `_core.is_valid_id6` in `partition.py::_read_plan_state:132,142` to `_core.is_valid_artifact_id`.
  - Depends on: none
  - Expected outcome: `aw work` (including `AW_ITEM_ID6` trailers and default commit messages), `agy_run` (`_is_id6`, `resolve_ipd`, `resolve_spec`, `stable_id_from_filename`), and `aw partition` (`_read_plan_state`) resolve `43bim-tox82` (plus compact/uppercase `43BIMTOX82` and ASCII-space-padded lookups in `agy_run.resolve_ipd` and `resolve_spec`) and legacy `id6` plans cleanly while rejecting malformed or newline-bearing IDs.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/review_sequence.py` and `agent_workflows/question_inbox.py` to support both canonical artifact ID forms in plan-filename extraction and question IDs (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/review_sequence.py`: import `artifact_core` and `artifact_naming` in the `from agent_workflows import (...)` block (lines 24-32); in `review_sequence.py::check_S5:538-541`, replace `re.search(r"-([a-z0-9]{6})-", plan_path.name)` by trying `artifact_naming.identity_parts(plan_path.name)` first (using `parts[3]`) and falling back for non-clustered filenames to `re.search(rf"-({artifact_core.ID10_PATTERN})-", plan_path.name, re.ASCII) or re.search(rf"-({artifact_core.ID6_PATTERN})-", plan_path.name, re.ASCII)` so `43bim-tox82` is extracted whole instead of truncated at its internal hyphen or shadowed by an earlier 6-letter segment.
  - `agent_workflows/question_inbox.py`: import `artifact_core` at module level beside `set_records` (line 22); update `question_inbox.py::QID_PATTERN:26` from `r"^[0-9]{2,}-[a-z0-9]{6}-a[0-9]+-[A-Za-z0-9._-]{1,40}$"` to `rf"\A[0-9]{{2,}}-(?:{artifact_core.ARTIFACT_ID_PATTERN})-a[0-9]+-[A-Za-z0-9._-]{{1,40}}\Z"` (with doubled braces `{{2,}}` and `{{1,40}}` so Python formats literal regex quantifiers) and compile `question_inbox.py::QID_RE:27` as `re.compile(QID_PATTERN, re.ASCII)`, closing the `$` trailing-newline gap and enforcing ASCII matching while accepting both `01-99mu2h-a1-slug` and `01-43bim-tox82-a1-slug` and rejecting malformed IDs (`01-03bim-tox82-a1-slug`, `01-43lim-tox82-a1-slug`, `01-43BIM-TOX82-a1-slug`, `01-43bimtox82-a1-slug`, trailing newlines, and non-ASCII digits).
  - Depends on: none
  - Expected outcome: Plan-ID extraction in `review_sequence.check_S5` and question-ID validation in `question_inbox` (`QID_PATTERN`, `QID_RE`, `is_valid_qid`, `write_question`, `write_answer`) handle both `43bim-tox82` and `99mu2h` cleanly while rejecting malformed, non-ASCII, or newline-bearing QIDs.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_runner_companions.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `43bim-tox82` and legacy `id6` across `work_cmd` (`_plan_id6_from_state`, `_read_plan_state`, `_trailers_from_args` accepting canonical forms and rejecting uppercase/compact/newline-bearing `AW_ITEM_ID6`, and `_default_commit_message`), `agy_run` (`_is_id6` canonical accept/reject, `resolve_ipd` and `resolve_spec` canonical and compact/uppercase `43BIMTOX82` / ` 43bim-tox82\t` lookups plus malformed/newline rejection and preserved non-ID substring matching, and `stable_id_from_filename` on `43bim-tox82`), `partition._read_plan_state`, `review_sequence.check_S5` on both a clustered `43bim-tox82` plan filename and a non-clustered filename with a preceding 6-letter segment (`draft-custom-43bim-tox82-notes.ipd.md`), and `question_inbox` (`is_valid_qid`, `resolve_question_path`, `write_question`, and `write_answer` for valid `01-43bim-tox82-a1-topic` and `01-99mu2h-a1-topic`; rejected `01-03bim-tox82-a1-topic`, `01-43lim-tox82-a1-topic`, `01-43BIM-TOX82-a1-topic`, `01-43bimtox82-a1-topic`, trailing newlines, path traversal, and non-ASCII digits) (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Depends on: E-01, E-02
  - Expected outcome: All tests in `tests/test_artifact_id_runner_companions.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 6 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted companion/inbox/partition tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The `artifact_core` helpers this plan consumes (`ID10_PATTERN`, `ID6_PATTERN`, `ARTIFACT_ID_PATTERN`, `is_valid_artifact_id`, `normalize_artifact_id_lookup`) and dual-format `artifact_naming` parsers (`identity_parts`, `parse_clustered_prefix`, `parse_clustered`) do not exist yet; Order 01 (`93day-tot39`) introduces them, reached transitively through `executed:45fij-nif38` -> `executed:64hiw-mat56` -> `executed:93day-tot39`.
- `agent_workflows/work_cmd.py::_trailers_from_args:896` validates `AW_ITEM_ID6` without stripping whitespace beforehand (unlike `git_commit_helper.agent_commit_identity`, which strips first); switching `_core.ID6_RE.match` to `_core.is_valid_artifact_id` preserves strict unstripped canonical validation with no lookup normalization.
- `agent_workflows/agy_run.py` keeps first-party package imports function-local (lines 340, 422, 443) to avoid top-level package imports; `agy_run.py::resolve_ipd:411-412` and `agy_run.py::resolve_spec:458` are explicit CLI/API lookup paths governed by spec `76yeh-wib20` R4.1 and AC-2, while `agy_run.py::stable_id_from_filename:481` already delegates to `artifact_naming.identity_parts` but raises a hardcoded `"six-character plan ID"` message.
- `agent_workflows/review_sequence.py::check_S5:539` extracts the plan artifact ID from `plan_path.name` via `-([a-z0-9]{6})-` to index review findings for `check_engine.evaluate_review_finding_escalation`; it fails on hyphenated `43bim-tox82`, and `review_sequence.py` does not yet import `artifact_core` or `artifact_naming`.
- `agent_workflows/question_inbox.py::QID_PATTERN:26` is a trust-boundary validator for question IDs used to build `questions/<qid>.json` and `answers/<qid>.json` paths; anchoring with `\A...\Z` and compiling `QID_RE` with `re.ASCII` closes trailing-newline and non-ASCII-digit bypasses. `question_inbox.py` does not yet import `artifact_core`.
- `agent_workflows/partition.py::_read_plan_state:132,142` validates `item_id` and `cand_id` with `_core.is_valid_id6` before building `meta/<id>.jsonl`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `work_cmd.py` rejects `id10` in state reading, `AW_ITEM_ID6` trailer validation, and default commit messages | `agent_workflows/work_cmd.py::_plan_id6_from_state:219,223`, `::_read_plan_state:262`, `::_trailers_from_args:896`, `::_default_commit_message:953,961` | Switch all six checks to `_core.is_valid_artifact_id` (`E-01`) |
| `agy_run.py` hardcodes 6-char ID checks, lacks compact/uppercase lookup normalization in `resolve_ipd` and `resolve_spec`, and hardcodes `"six-character plan ID"` in `stable_id_from_filename` | `agent_workflows/agy_run.py::_is_id6:374`, `::resolve_ipd:411-412`, `::resolve_spec:458`, `::stable_id_from_filename:483` | Delegate `_is_id6` to `_core.is_valid_artifact_id`, normalize explicit lookups in `resolve_ipd` and `resolve_spec` via `_core.normalize_artifact_id_lookup`, and generalize the `stable_id_from_filename` error text (`E-01`) |
| `partition.py` rejects `id10` when reading companion plan metadata state | `agent_workflows/partition.py::_read_plan_state:132,142` | Switch both `_core.is_valid_id6` calls to `_core.is_valid_artifact_id` (`E-01`) |
| `review_sequence.py` extracts plan IDs with `-([a-z0-9]{6})-`, truncating `43bim-tox82` | `agent_workflows/review_sequence.py::check_S5:539` | Import `artifact_core` and `artifact_naming`, use `identity_parts` first, and fall back to `ID10_PATTERN` before `ID6_PATTERN` with `re.ASCII` (`E-02`) |
| `question_inbox.py` hardcodes `[a-z0-9]{6}` with `^...$` and no `re.ASCII` on a path-confinement regex | `agent_workflows/question_inbox.py::QID_PATTERN:26`, `::QID_RE:27` | Import `artifact_core`, embed `ARTIFACT_ID_PATTERN` with `\A...\Z` and doubled f-string braces (`{{2,}}`, `{{1,40}}`), and compile `QID_RE` with `re.ASCII` (`E-02`) |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01 work_cmd, agy_run, partition: dual-format validators and agy_run lookup normalization"] --> E3["E-03 tests/test_artifact_id_runner_companions.py: behavioral core tests"]
    E2["E-02 review_sequence and question_inbox: hyphen-safe S5 extraction and dual-format QID_PATTERN"] --> E3
    E3 --> E4["E-04 Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Switch six-character checks in `work_cmd.py` and `partition.py` to `artifact_core.is_valid_artifact_id`, and update `agy_run.py` (`_is_id6`, `resolve_ipd`, `resolve_spec`, `stable_id_from_filename`) for dual-format validation and explicit lookup normalization (`E-01`).
2. Update `review_sequence.py::check_S5` plan-ID extraction and `question_inbox.py::QID_PATTERN` / `QID_RE` (`\A...\Z`, `re.ASCII`) (`E-02`).
3. Add `tests/test_artifact_id_runner_companions.py` (`E-03`) and run static, leak, targeted, and core-suite validation (`E-04`).

## Deferred / out of scope (with reason)

- Runner core, `git_commit_helper`, and shell completion: owned by Order 06 (`45fij-nif38`).
  - Carrier: 45fij-nif38
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-06-45fij-nif38-add-dual-format-artifact-id-support-to-runner-core-commit-id.ipd.md
- Run dashboard, viewer, telemetry, and profiler readers: owned by Order 12 (`81qep-vug20`).
  - Carrier: 81qep-vug20
- Per-repository issuance config, cross-worktree allocator, mnemonic set IDs, and remaining minters: owned by Orders 13-15 (`77wuy-hek50`, `51sup-roz29`, `70xom-bav38`).
  - Carrier: 77wuy-hek50
  - Carrier: 51sup-roz29
  - Carrier: 70xom-bav38
- Specification and CLI help text synchronization (including `agy_run.py` `--ipd` help wording): owned by Order 16 (`79soz-mad25`).
  - Carrier: 79soz-mad25

## Scope check

- Over-scope: none. Bounded to 6 work files (5 production modules + 1 test file).
- Under-scope: none. All five runner-companion modules are covered in full; prerequisite `artifact_core` and `artifact_naming` helpers are owned by Order 01 (`93day-tot39`), reached transitively via `executed:45fij-nif38`.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_runner_companions.py tests/test_question_inbox.py tests/test_partition.py tests/test_commit_default_message.py tests/test_commit_run_trailers_env.py tests/test_agy_run.py tests/test_agy_run_resolve_ipd_recursive.py tests/test_agy_run_resolve_spec_recursive.py tests/test_review_sequence.py`
- `ruff check` and `ruff format --check` on `agent_workflows/work_cmd.py`, `agent_workflows/agy_run.py`, `agent_workflows/review_sequence.py`, `agent_workflows/question_inbox.py`, `agent_workflows/partition.py`, and `tests/test_artifact_id_runner_companions.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates (including `agy_run.py` `--ipd` help wording) are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_partition.py tests/test_commit_default_message.py tests/test_commit_run_trailers_env.py tests/test_agy_run.py tests/test_agy_run_resolve_ipd_recursive.py tests/test_agy_run_resolve_spec_recursive.py` plus the `E-01` test nodes in `tests/test_artifact_id_runner_companions.py`, proving `work_cmd` (`_plan_id6_from_state`, `_read_plan_state`, `_trailers_from_args` emitting `AW-Item: 43bim-tox82` and `AW-Item: 99mu2h` while warning and omitting on `43BIM-TOX82`, `43bimtox82`, and `43bim-tox82\n`, and `_default_commit_message` emitting `work(43bim-tox82): ...`), `agy_run` (`_is_id6` canonical accept/reject, `resolve_ipd` and `resolve_spec` resolving `43bim-tox82`, `43BIMTOX82`, ` 43bim-tox82\t`, and `99mu2h` while rejecting `03bim-tox82`, `43lim-tox82`, and `43bim-tox82\n` and preserving non-ID substring lookups, and `stable_id_from_filename` returning `43bim-tox82`), and `partition._read_plan_state` accept `43bim-tox82` and legacy `id6` while rejecting malformed or newline-bearing tokens (spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_partition.py tests/test_commit_default_message.py tests/test_commit_run_trailers_env.py tests/test_agy_run.py tests/test_agy_run_resolve_ipd_recursive.py tests/test_agy_run_resolve_spec_recursive.py tests/test_artifact_id_runner_companions.py -k "not TestE02"
    6 workers [154 items] -> 154 passed in 4.76s (0 unlisted slow tests)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_question_inbox.py tests/test_review_sequence.py` plus the `E-02` test nodes in `tests/test_artifact_id_runner_companions.py`, proving `review_sequence.check_S5` extracts `43bim-tox82` from both `20261204-artifact-ids-11-43bim-tox82-sample.ipd.md` and `draft-custom-43bim-tox82-notes.ipd.md` (and legacy `99mu2h`) without truncation or shadowing, and `question_inbox` (`is_valid_qid`, `resolve_question_path`, `write_question`, `write_answer`) accepts `01-43bim-tox82-a1-topic` and `01-99mu2h-a1-topic` while rejecting `01-03bim-tox82-a1-topic`, `01-43lim-tox82-a1-topic`, `01-43BIM-TOX82-a1-topic`, `01-43bimtox82-a1-topic`, `01-43bim-tox82-a1-topic\n`, path traversal, and non-ASCII digits (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_question_inbox.py tests/test_review_sequence.py tests/test_artifact_id_runner_companions.py -k "not TestE01"
    6 workers [40 items] -> 40 passed in 2.91s (0 unlisted slow tests)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_runner_companions.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_runner_companions.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_runner_companions.py
    6 workers [56 items] -> 56 passed in 1.82s (all 56 nodes PASSED under pytestmark = pytest.mark.core; 0 failed)
    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_runner_companions.py -> rg_exit=1 (no matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 6 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Observed evidence:
    ```text
    pre-commit run ruff --files agent_workflows/work_cmd.py agent_workflows/agy_run.py agent_workflows/review_sequence.py agent_workflows/question_inbox.py agent_workflows/partition.py tests/test_artifact_id_runner_companions.py -> ruff: Passed
    pre-commit run ruff-format --files agent_workflows/work_cmd.py agent_workflows/agy_run.py agent_workflows/review_sequence.py agent_workflows/question_inbox.py agent_workflows/partition.py tests/test_artifact_id_runner_companions.py -> ruff-format: Passed
    ruff check --isolated --select E4,E7,E9,F agent_workflows/work_cmd.py agent_workflows/agy_run.py agent_workflows/review_sequence.py agent_workflows/question_inbox.py agent_workflows/partition.py tests/test_artifact_id_runner_companions.py -> All checks passed!
    ruff format --check agent_workflows/work_cmd.py agent_workflows/agy_run.py agent_workflows/review_sequence.py agent_workflows/question_inbox.py agent_workflows/partition.py tests/test_artifact_id_runner_companions.py -> 6 files already formatted
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11333 files checked.
    python3 -m pytest -v tests/test_artifact_id_runner_companions.py tests/test_question_inbox.py tests/test_partition.py tests/test_commit_default_message.py tests/test_commit_run_trailers_env.py tests/test_agy_run.py tests/test_agy_run_resolve_ipd_recursive.py tests/test_agy_run_resolve_spec_recursive.py tests/test_review_sequence.py -> 194 passed in 5.23s
    aw suite (bare core pytest) -> 3695 passed, 1 skipped, 11 warnings in 74.77s (0:01:14)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:45fij-nif38` reached `executed` on disk (which transitively requires Order 01 `93day-tot39`, the source of the `artifact_core` and `artifact_naming` helpers, to be `executed`). If any helper named in `## Project conventions discovered` is absent from `agent_workflows/artifact_core.py` or `agent_workflows/artifact_naming.py` at execution time, stop and report the missing prerequisite rather than redefining it locally.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/53vox-xax13.jsonl`, inspected with `aw show 53vox-xax13`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 53vox-xax13 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 53vox-xax13 --apply` (never raw `git mv`).

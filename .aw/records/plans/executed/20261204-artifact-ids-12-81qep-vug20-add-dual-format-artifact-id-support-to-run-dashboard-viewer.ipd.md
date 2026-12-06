---
id: 81qep-vug20
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/81qep-vug20.jsonl; use `aw show 81qep-vug20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to run dashboard, viewer, telemetry, and profiler readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Run observability readers (`run_dashboard.py`, `run_viewer.py`, `run_analytics_telemetry.py`, and `aw_profile.py`) still hardcode `[a-z0-9]{6}` regexes on attempt filenames, retry keys, short stems, and the `ipd_id6` telemetry field, and the telemetry `set_id` field refuses any hyphenated Set id. Together these reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Update the six-character artifact-ID regexes in `agent_workflows/run_dashboard.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_analytics_telemetry.py`, and `agent_workflows/aw_profile.py` to embed `artifact_core.ARTIFACT_ID_PATTERN` with strict `\A...\Z` and `re.ASCII`, widen the telemetry `set_id` shape to allow single internal hyphens, and add behavioral core tests in `tests/test_artifact_id_observability_readers.py` (5 work files). EXCLUDES runner core (`45fij-nif38`), runner companions (`53vox-xax13`), and allocator/issuance rollout (`77wuy-hek50`..`79soz-mad25`).

## Goal

Ensure run dashboards, `aw runs` short-stem parsing, telemetry schema validation (`ipd_id6`), and `aw profile` attempt-log matching parse and validate both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly while preserving existing compatibility field names and rejecting malformed or newline-bearing inputs (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format observability readers

- [x] E-01 Update artifact-ID filename and retry-key regexes in `agent_workflows/run_dashboard.py` and `agent_workflows/run_viewer.py` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1):
  - None of the four production modules imports `artifact_core` directly today (`run_analytics_telemetry.py` does not load it at all), so add `from agent_workflows import artifact_core as _core` to each module touched in E-01 and E-02 before using `_core.ARTIFACT_ID_PATTERN`. Spec `76yeh-wib20` R1 requires importing the one definition rather than copying the pattern literal. Keep every existing named capture group (`id6`, `pos`, `vpre`, `att`, `role`, `n`), because callers read them by name and spec `76yeh-wib20` R1 keeps `id6` as the compatibility name.
  - `agent_workflows/run_dashboard.py`: update `_SESSION_NAME_RE` (the session attempt-filename regex, pattern on line 732, read by `collect_rows`) and `_RETRY_KEY_RE` (line 1109, read by `_attach_redo_counts`) to embed `_core.ARTIFACT_ID_PATTERN` anchored with `\A...\Z` and `re.ASCII` so `01-43bim-tox82-attempt-1.jsonl` and `43bim-tox82:attempt-2` parse identically to `01-99mu2h-attempt-1.jsonl` and `99mu2h:attempt-2`. Keys of other shapes, such as `99mu2h:verify-attempt-2` (minted by `runner_shared.verification_retry_idempotency_key`), must stay unmatched, as they are today.
  - `agent_workflows/run_viewer.py`: update `_SHORT_STEM_RE` (line 2033) to embed `artifact_core.ARTIFACT_ID_PATTERN` (`rf"\A([a-z0-9-]+?)-({_core.ARTIFACT_ID_PATTERN})\Z"`, `re.ASCII`) so `<set>-43bim-tox82` and `<set>-99mu2h` both extract their exact `(set, id)` pair without splitting `43bim-tox82` across its internal hyphen.
  - Depends on: none
  - Expected outcome: `run_dashboard` and `run_viewer` parse `43bim-tox82` and legacy `id6` attempt artifacts, retry keys, and short stems cleanly.
  - Execution state: performed

- [x] E-02 Update telemetry validation and profiler log matching in `agent_workflows/run_analytics_telemetry.py` and `agent_workflows/aw_profile.py` (spec `76yeh-wib20` R1, R2.1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/run_analytics_telemetry.py`: in `_SHAPED_ID_KEYS`, update the `"ipd_id6"` shape (line 280) from `re.compile(r"^[a-z0-9]{6}$")` to `re.compile(rf"\A{_core.ARTIFACT_ID_PATTERN}\Z", re.ASCII)`, closing the trailing-newline `$` gap while keeping the compatibility field name `ipd_id6`, and update its `#:` comment ("stable 6-character artifact handle") to name both forms. This matters at runtime: `runner_shared.telemetry_safe_context` drops any field the schema refuses, so without this change every `43bim-tox82` item would silently lose its `ipd_id6` correlation once such IDs are issued.
  - `agent_workflows/run_analytics_telemetry.py`: in the same table, update the `"set_id"` shape (line 282) from `re.compile(r"^[a-z0-9]{2,32}$")` to `re.compile(r"\A[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){1,31}\Z", re.ASCII)`, and update its `#:` comment to say single internal hyphens are allowed. Reason: the current shape refuses every hyphenated Set id, including this Set's own `artifact-ids` and every mnemonic Set id that spec `76yeh-wib20` R2.1 makes the norm, so `telemetry_safe_context` drops `set_id` for those runs. The new shape still refuses a dot (hostname, IPv4 address), slash (path), colon (network address), underscore (`ses_` session id), whitespace, uppercase, and a trailing newline, which keeps the privacy property the table's own comment states.
  - `agent_workflows/aw_profile.py`: update `_ATTEMPT_FILE_RE` (pattern on line 162, read by `_infer_role_from_filename`) to `re.compile(rf"\A(?:\d+-)?({_core.ARTIFACT_ID_PATTERN})-attempt-(\d+)(?:-(.+))?\.jsonl\Z", re.I | re.ASCII)`. Keep `re.I` and the existing `.lower()` on the captured ID, so the profiler keeps its current tolerant reading of attempt filenames and always yields a lowercase canonical ID; adding `re.ASCII` stops `re.I` from matching non-ASCII lookalikes such as the Kelvin sign `U+212A` for `k`.
  - Depends on: E-01
  - Expected outcome: Telemetry validation accepts `ipd_id6 = "43bim-tox82"` and legacy `id6` while rejecting invalid/newline-bearing IDs, accepts `set_id = "artifact-ids"` while still refusing path, address, hostname, and session-id shapes, and `aw_profile` parses `01-43bim-tox82-attempt-1.jsonl` cleanly.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_observability_readers.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `43bim-tox82` and legacy `id6` (spec `76yeh-wib20` R1, R2.1, R4.3, R5.1-R5.3, AC-1, AC-2). Drive each module through the function that reads the regex, not the regex object alone, so the test proves the observable result:
  - `run_dashboard`: `collect_rows` (or the smallest public reader over a temporary run directory) yields `id6 == "43bim-tox82"` for session file `01-43bim-tox82-attempt-1.jsonl` and `99mu2h` for `01-99mu2h-attempt-1.jsonl`; `_attach_redo_counts` counts a `43bim-tox82:attempt-2` retry key and ignores `43bim-tox82:verify-attempt-2`.
  - `run_viewer.extract_identity_parts`: the short stems `artifact-ids-43bim-tox82` and `artifact-ids-99mu2h` yield set `artifact-ids` with IDs `43bim-tox82` and `99mu2h`; `artifact-ids-43bimtox82` is not read as an ID.
  - `run_analytics_telemetry.validate_event`: accepts `ipd_id6` values `43bim-tox82` and `99mu2h`; refuses `43BIM-TOX82`, `03bim-tox82`, `43lim-tox82`, `43bimtox82`, and `99mu2h\n`; accepts `set_id` values `artifact-ids` and `runanalytics`; refuses `set_id` values `a--b`, `-ab`, `10.0.0.5`, `ses_9f3a`, `a/b`, `a:b`, `Artifact`, and `artifact-ids\n`.
  - `aw_profile._infer_role_from_filename`: `01-43bim-tox82-attempt-1.jsonl` yields `("43bim-tox82", 1, "main")`, `01-43BIM-TOX82-attempt-2-verify.jsonl` yields `("43bim-tox82", 2, "verify")`, and a name carrying a trailing newline or the Kelvin sign `U+212A` yields `(None, None, "other")`.
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_observability_readers.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 5 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted observability tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `run_analytics_telemetry.py` keeps the wire/schema key name `ipd_id6` for backwards compatibility while validating canonical artifact ID values.
- `run_analytics_telemetry.py::_SHAPED_ID_KEYS` is a privacy boundary: its comment requires each shape to be narrow enough that a path, network address, session id, or hostname fails it. Any widening here (the `set_id` hyphen) ships with tests proving those shapes are still refused.
- `runner_shared.telemetry_safe_context` silently drops a correlation field the schema refuses, so a too-narrow shape shows up as missing data, not as an error.
- `run_viewer.py::_SHORT_STEM_RE` uses a lazy prefix `([a-z0-9-]+?)-` before the ID; embedding `ARTIFACT_ID_PATTERN` (`43bim-tox82`) parses the full hyphenated ID cleanly because the trailing group is anchored to `\Z`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Four run observability modules hardcode `[a-z0-9]{6}` and `^...$` | `run_dashboard._SESSION_NAME_RE`, `run_dashboard._RETRY_KEY_RE`, `run_viewer._SHORT_STEM_RE`, `run_analytics_telemetry._SHAPED_ID_KEYS["ipd_id6"]`, `aw_profile._ATTEMPT_FILE_RE` | Embed `artifact_core.ARTIFACT_ID_PATTERN` with `\A...\Z` and `re.ASCII` across all four modules |
| Telemetry `set_id` refuses hyphenated Set ids | `run_analytics_telemetry._SHAPED_ID_KEYS["set_id"]` is `^[a-z0-9]{2,32}$`; `validate_event` with `set_id="artifact-ids"` raises `SchemaRefusal` (checked at review) | Widen to single internal hyphens; keep refusing path, address, hostname, and session-id shapes |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["run_dashboard & run_viewer: dual-format attempt, retry-key, and short-stem regexes"] --> B["run_analytics_telemetry & aw_profile: dual-format ipd_id6, hyphenated set_id, profile log regex"]
    B --> C["tests/test_artifact_id_observability_readers.py: behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Update attempt, retry-key, and short-stem regexes in `run_dashboard.py` and `run_viewer.py`.
2. Update `ipd_id6` and `set_id` telemetry validation in `run_analytics_telemetry.py` and attempt-log matching in `aw_profile.py`.
3. Add `tests/test_artifact_id_observability_readers.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Per-repo issuance config, cross-worktree allocator, mnemonic set IDs, and remaining minters: owned by Orders 13-15 (`77wuy-hek50`, `51sup-roz29`, `70xom-bav38`).
  - Carrier: 77wuy-hek50

## Scope check

- Over-scope: none. Bounded to 5 work files (4 production modules + 1 test file).
- Under-scope: none. All four run observability modules are covered in full.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_observability_readers.py tests/test_run_dashboard.py tests/test_run_viewer.py tests/test_run_analytics_telemetry.py tests/test_aw_profile.py tests/test_one_filename_parser.py tests/test_run_id_collision.py` (`tests/test_run_viewer.py` and `tests/test_aw_profile.py` carry no `core` marker, so bare `python3 -m pytest` does not run them; `tests/test_one_filename_parser.py` covers `run_viewer.extract_identity_parts` and `tests/test_run_id_collision.py` covers `runner_shared.telemetry_safe_context`)
- `ruff check` and `ruff format --check` on `agent_workflows/run_dashboard.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_analytics_telemetry.py`, `agent_workflows/aw_profile.py`, and `tests/test_artifact_id_observability_readers.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- No spec edit in this plan. Spec `76yeh-wib20` already states the behavior (R1 dual-format readers under existing compatibility names; R2.1 hyphenated mnemonic Set ids). Standing-spec and help updates are owned by Order 16 (`79soz-mad25`).
- No user-visible text changes. The telemetry `set_id` shape change alters which values are persisted in run telemetry, not the field set, so the privacy boundary in `ALLOWED_FIELDS` is unchanged.

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_run_dashboard.py tests/test_run_viewer.py` plus test nodes in `tests/test_artifact_id_observability_readers.py` proving `run_dashboard` session-file and retry-key parsing (including `verify-attempt` keys staying unmatched) and `run_viewer.extract_identity_parts` short stems accept `43bim-tox82` and legacy `id6`, plus the passing summary line of `python3 -m pytest -v tests/test_one_filename_parser.py` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_run_dashboard.py tests/test_run_viewer.py -> 88 passed in 3.19s
    python3 -m pytest -v tests/test_one_filename_parser.py -> 9 passed in 2.68s
    tests/test_artifact_id_observability_readers.py::TestRunDashboardDualFormat::test_collect_rows_parses_id10_and_legacy_id6_session_filenames PASSED
    tests/test_artifact_id_observability_readers.py::TestRunDashboardDualFormat::test_collect_rows_rejects_malformed_session_filenames (4 cases) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunDashboardDualFormat::test_session_name_regex_rejects_trailing_newline PASSED
    tests/test_artifact_id_observability_readers.py::TestRunDashboardDualFormat::test_attach_redo_counts_routes_attempt_retry_key_for_both_id_formats (43bim-tox82, 99mu2h) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunDashboardDualFormat::test_attach_redo_counts_leaves_verify_and_malformed_retry_keys_unmatched (4 cases including verify-attempt-2) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunViewerShortStems::test_extract_identity_parts_parses_dual_format_short_stems (4 cases including artifact-ids-43bim-tox82, artifact-ids-99mu2h) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunViewerShortStems::test_extract_identity_parts_does_not_parse_malformed_short_stems_as_ids (7 cases including artifact-ids-43bimtox82) PASSED
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_run_analytics_telemetry.py tests/test_aw_profile.py` plus test nodes in `tests/test_artifact_id_observability_readers.py` proving `run_analytics_telemetry.validate_event` (`ipd_id6` dual-format; `set_id` accepting `artifact-ids` and refusing path, address, hostname, session-id, uppercase, and newline shapes) and `aw_profile._infer_role_from_filename` (lowercase canonical ID from an uppercase filename, Kelvin sign and newline refused) behave as stated in E-03, plus the passing summary line of `python3 -m pytest -v tests/test_run_id_collision.py` (spec `76yeh-wib20` R1, R2.1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_run_analytics_telemetry.py tests/test_aw_profile.py -> 76 passed in 2.31s
    python3 -m pytest -v tests/test_run_id_collision.py -> 7 passed in 1.96s
    tests/test_artifact_id_observability_readers.py::TestRunAnalyticsTelemetryValidation::test_validate_event_accepts_dual_format_ipd_id6 (3 cases) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunAnalyticsTelemetryValidation::test_validate_event_refuses_invalid_ipd_id6 (8 cases) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunAnalyticsTelemetryValidation::test_validate_event_accepts_alphanumeric_and_hyphenated_set_id (6 cases including artifact-ids, runanalytics) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunAnalyticsTelemetryValidation::test_validate_event_refuses_unsafe_or_malformed_set_id (12 cases including a--b, -ab, 10.0.0.5, ses_9f3a, a/b, a:b, Artifact, artifact-ids\n) PASSED
    tests/test_artifact_id_observability_readers.py::TestRunAnalyticsTelemetryValidation::test_telemetry_safe_context_preserves_id10_and_hyphenated_set_id PASSED
    tests/test_artifact_id_observability_readers.py::TestAwProfileAttemptFilenameMatching::test_infer_role_from_filename_accepts_dual_format_ids (5 cases including 01-43bim-tox82-attempt-1.jsonl, 01-43BIM-TOX82-attempt-2-verify.jsonl) PASSED
    tests/test_artifact_id_observability_readers.py::TestAwProfileAttemptFilenameMatching::test_infer_role_from_filename_rejects_newline_kelvin_and_invalid_ids (7 cases including trailing newline and Kelvin sign U+212A) PASSED
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_observability_readers.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_observability_readers.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_observability_readers.py -> 6 workers [65 items] -> 65 passed in 1.68s (all 65 nodes PASSED under pytestmark = pytest.mark.core; 0 failed; 0 unlisted slow tests)
    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_observability_readers.py -> rg_exit=1 (no matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 5 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Observed evidence:
    ```text
    pre-commit run ruff --files agent_workflows/run_dashboard.py agent_workflows/run_viewer.py agent_workflows/run_analytics_telemetry.py agent_workflows/aw_profile.py tests/test_artifact_id_observability_readers.py -> ruff: Passed
    pre-commit run ruff-format --files agent_workflows/run_dashboard.py agent_workflows/run_viewer.py agent_workflows/run_analytics_telemetry.py agent_workflows/aw_profile.py tests/test_artifact_id_observability_readers.py -> ruff-format: Passed
    ruff check --isolated --select E4,E7,E9,F agent_workflows/run_dashboard.py agent_workflows/run_viewer.py agent_workflows/run_analytics_telemetry.py agent_workflows/aw_profile.py tests/test_artifact_id_observability_readers.py -> All checks passed!
    ruff check tests/test_artifact_id_observability_readers.py -> All checks passed!
    ruff format --check tests/test_artifact_id_observability_readers.py -> 1 file already formatted
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11334 files checked.
    python3 -m pytest -v tests/test_artifact_id_observability_readers.py tests/test_run_dashboard.py tests/test_run_viewer.py tests/test_run_analytics_telemetry.py tests/test_aw_profile.py tests/test_one_filename_parser.py tests/test_run_id_collision.py -> 245 passed in 4.60s
    aw suite (bare core pytest) -> 3760 passed, 1 skipped, 11 warnings in 73.61s (0:01:13)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:53vox-xax13` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/81qep-vug20.jsonl`, inspected with `aw show 81qep-vug20`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 81qep-vug20 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 81qep-vug20 --apply` (never raw `git mv`).

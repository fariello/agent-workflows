---
subject: 81qep-vug20
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/81qep-vug20.jsonl; use `aw show 81qep-vug20`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 81qep-vug20

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-12-81qep-vug20-add-dual-format-artifact-id-support-to-run-dashboard-viewer.ipd.md

## Round 1

### Proofreading

#### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| E-01, E-02, `## Findings` | Named "the attempt-filename regex" and "the attempt-log filename regex" by line only | Names `run_dashboard._SESSION_NAME_RE` and `aw_profile._ATTEMPT_FILE_RE` and the function that reads each | Requirement 5: cite by symbol, not by line alone |
| `## Concern`, `## Scope` | Described only the six-character ID regexes | Also names the telemetry `set_id` shape that refuses hyphenated Set ids | Keep Concern and Scope consistent with the added E-02 step |
| `## Spec / documentation sync` | One line deferring all spec and help work to `79soz-mad25` | States no spec edit is needed and why, and that no user-visible text changes | Rubric R4 spec-sync truthfulness |

#### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. No spec change and no CLI option or output format change. It widens which values two telemetry schema fields (`ipd_id6`, `set_id`) accept, which is a persisted-data contract that `runner_shared.telemetry_safe_context` relies on.
2. Yes, partly: `run_analytics_telemetry._SHAPED_ID_KEYS` is a privacy boundary (its comment requires each shape to refuse paths, network addresses, session ids, and hostnames). No commit, worktree, merge, or sandbox code is touched.
3. No: four E-items in one task group, four production modules in one area (run observability readers).
4. Yes. `scope_paths` lists the 4 production modules, `tests/test_artifact_id_observability_readers.py`, and the plan file (`aw show 81qep-vug20`).
5. Low risk: all edits are regex constants and are easy to revert. A wrong widening of a telemetry shape could persist an identifying value, so the review requires refusal tests for those shapes.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/run_dashboard.py` (`_SESSION_NAME_RE` pattern at line 732, read in `collect_rows` at line 1585; `_RETRY_KEY_RE` at line 1109, read in `_attach_redo_counts` at line 1189), `agent_workflows/run_viewer.py` (`_SHORT_STEM_RE` at line 2033, read in `extract_identity_parts` at lines 2057 and 2060), `agent_workflows/run_analytics_telemetry.py` (`_SHAPED_ID_KEYS` lines 278-290, `_validate_scalar` line 364, `validate_event` line 558), `agent_workflows/aw_profile.py` (`_ATTEMPT_FILE_RE` pattern at line 162, read in `_infer_role_from_filename` at line 708), `agent_workflows/runner_shared.py` (`TelemetryIdentity.context` at line 30529, `telemetry_safe_context` at line 30588, `turn_retry_idempotency_key` at line 12044, `verification_retry_idempotency_key` at line 33332), spec `76yeh-wib20` R1, R2.1, R4, R5, and prerequisite `93day-tot39` E-01 (`ARTIFACT_ID_PATTERN`).
- Every cited line resolves. A grep of the four modules for `{6}`, `ID6_RE`, and `is_valid_id6` (excluding `\d{6}` timestamp patterns) finds exactly the five regexes the plan names; nothing is omitted.
- None of the four modules imports `artifact_core` directly; `run_analytics_telemetry` does not load it at all (`python3 -X importtime`). E-01 now says to add the import (PR-004).
- Test files cited exist: `tests/test_run_dashboard.py`, `tests/test_run_viewer.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_aw_profile.py`. `tests/test_artifact_id_observability_readers.py` is new (E-03).

### Step R2

- Checked: E/V bijection (E-01..E-04 to V-01..V-04), `scope_paths` and `item_dependencies` (`executed:53vox-xax13`) in `.aw/records/meta/81qep-vug20.jsonl`, the dependency chain (`53vox-xax13` depends on `executed:45fij-nif38`), downstream `77wuy-hek50` (depends on `executed:81qep-vug20, executed:46guc-fag89`), and the core-marker status of existing suites.
- Bijection holds. `aw ipd lint --phase author` and `--phase review-finalize` both return `clean`, exit 0.
- No sibling in Set `artifact-ids` declares any of the four production modules; `45fij-nif38` explicitly defers them to this plan.
- `tests/test_run_viewer.py` and `tests/test_aw_profile.py` carry no `core` marker, so bare `python3 -m pytest` in E-04 does not run them; they were already in the targeted list. Added `tests/test_one_filename_parser.py` (covers `run_viewer.extract_identity_parts`) and `tests/test_run_id_collision.py` (covers `telemetry_safe_context`) (PR-003).
- Execution contract has all five elements with conditional finalize ownership.

### Step R3

- Checked: the telemetry privacy boundary (`_SHAPED_ID_KEYS` comment: "Each pattern is deliberately narrow enough that a path, a network address, a session id, or a hostname fails it") and `re.I` in `aw_profile._ATTEMPT_FILE_RE`.
- The new `set_id` shape `\A[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){1,31}\Z` (ASCII) was checked at review: it accepts `runanalytics`, `artifact-ids`, `unknown`; refuses `a--b`, `-ab`, `a-`, `10.0.0.5`, `ses_9f3a`, `a/b`, `a:b`, `Artifact`, and `artifact-ids\n`. A bare hostname of letters, digits, and hyphens (for example `host-name-01`) is accepted, but the old shape already accepted a hyphen-free hostname, so the residual exposure is unchanged in kind; the module docstring already disclaims hostname protection from this check and relies on `node_pseudonym`. E-03 must test the refusals.
- `aw_profile`: `re.I` without `re.ASCII` matches the Kelvin sign `U+212A` as `k` (checked at review). E-02 adds `re.ASCII` (PR-002).

### Step R4

- PR-001: measured at review, `validate_event` with `set_id="artifact-ids"` raises `SchemaRefusal` because the shape is `^[a-z0-9]{2,32}$`. `runner_shared.telemetry_safe_context` drops each refused field, so every run of a hyphenated Set (this Set included, and every mnemonic Set id spec `76yeh-wib20` R2.1 makes the norm) silently loses `set_id` correlation. The plan widened `ipd_id6` but left `set_id`, in the same table and the same file. Fixed by adding an E-02 step and tests.
- PR-002: E-02 left the `aw_profile` choice to the executor ("preserving case-insensitive filename matching only if existing tests require it, or validating ... strictly"). The reader already lowercases the captured ID (`id6 = m.group(1).lower()`), so keeping `re.I` is safe and preserves current behavior; the only defect is non-ASCII case folding. Pinned to `re.I | re.ASCII` with the exact pattern.
- PR-003: E-03 tested regex objects (`run_viewer._SHORT_STEM_RE`) rather than the functions that read them. Rewritten to drive `collect_rows`, `_attach_redo_counts`, `extract_identity_parts`, `validate_event`, and `_infer_role_from_filename` with named inputs and expected outputs (GUIDING_PRINCIPLES P16).
- PR-005: `_RETRY_KEY_RE` must keep refusing `<id>:verify-attempt-<n>` keys (a different counter); E-01 now states it and E-03 tests it.
- KISS: no new helpers; each change is a constant swap plus one import.

### Step S5

- Checked: `## Open questions` (none) and every question raised by PR-001..PR-006.
- All resolved from code and spec evidence; none needs a human. Recorded as D-1..D-3, all reversible.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | UNDER-SCOPE | correctness / telemetry data loss | `agent_workflows/run_analytics_telemetry.py:282` `"set_id": re.compile(r"^[a-z0-9]{2,32}$")`; `runner_shared.py::telemetry_safe_context` drops refused fields; `validate_event(..., set_id="artifact-ids")` raised `SchemaRefusal` at review | Hyphenated Set ids, including every mnemonic Set id under spec `76yeh-wib20` R2.1, are dropped from run telemetry | C:Low; U:Low; S:Medium; F:Low; Overall:Low | FIXED | E-02 widens the shape to single internal hyphens with the exact regex; E-03/V-02 test acceptance and the privacy refusals |
| PR-002 | MEDIUM | IN-SCOPE | correctness / delegated choice | `agent_workflows/aw_profile.py:162` `_ATTEMPT_FILE_RE` with `re.I`; `_infer_role_from_filename` `id6 = m.group(1).lower()` | E-02 left the case-handling choice to the executor; `re.I` without `re.ASCII` also folds non-ASCII lookalikes | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 pins the exact pattern with `re.I \| re.ASCII` and keeps `.lower()` |
| PR-003 | MEDIUM | IN-SCOPE | testing | E-03 named `run_viewer._SHORT_STEM_RE` as the test target; `tests/test_run_viewer.py`, `tests/test_aw_profile.py` have zero `pytest.mark.core` | Tests would pin regex objects instead of observable reader output; two existing regression suites for the touched readers were missing | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 lists per-function inputs and expected outputs; `tests/test_one_filename_parser.py` and `tests/test_run_id_collision.py` added to Required tests, V-01, V-02 |
| PR-004 | LOW | IN-SCOPE | references / imports | No direct `artifact_core` import in the four modules (`python3 -X importtime`); attempt regexes cited by line only | Executor had to discover the import and the regex names | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 adds the import instruction and keeps named groups; regexes cited by symbol |
| PR-005 | LOW | IN-SCOPE | correctness / regression | `runner_shared.py::verification_retry_idempotency_key` mints `<id>:verify-attempt-<n>` | Widening `_RETRY_KEY_RE` must not start counting verification retries as turn retries | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 states it; E-03 tests it |
| PR-006 | LOW | IN-SCOPE | spec / documentation sync | `## Spec / documentation sync` single deferral line | Section did not say whether a spec edit or user-visible text change is needed | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Section states no spec edit and no user-visible text change, with reasons |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Fix the telemetry `set_id` shape in this plan, or file it separately? | Fix here, in E-02 | File a separate backlog bug | Same table and file as the `ipd_id6` change already in scope; spec `76yeh-wib20` R2.1 makes hyphenated Set ids the norm, so this Set's rollout causes the loss | yes |
| D-2 | Exact `set_id` shape | `\A[a-z0-9](?:[a-z0-9]\|-(?=[a-z0-9])){1,31}\Z`, `re.ASCII` (2-32 chars, single internal hyphens) | Reuse the mnemonic authoring regex (letter-first; would refuse legacy digit-leading Set ids still in use) | spec `76yeh-wib20` R2.6 keeps legacy Set ids valid on read; privacy refusals verified at review | yes |
| D-3 | `aw_profile` case handling | Keep `re.I`, add `re.ASCII`, keep `.lower()` | Strict case-sensitive match (would stop profiling any existing mixed-case filename) | Current reader behavior; profiler is a tolerant reader, not a validator | yes |

### Pass 2

- Re-read the revised plan end to end. Concern, Scope, Findings table, diagram, numbered steps, E-02 expected outcome, E-03 cases, V-01, V-02, Required tests, and Project conventions all reflect the `set_id` change and the symbol names. E-02 header cites R2.1.
- E/V ids, checkbox states, execution states, H2 order, and front matter unchanged; no E or V item added or removed; `scope_paths` and `item_dependencies` unchanged. No em or en dashes. `aw ipd lint --phase review-finalize` returns `clean`, exit 0. No new findings.

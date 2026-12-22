---
subject: 83boh-yaw73
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/83boh-yaw73.jsonl; use `aw show 83boh-yaw73`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 83boh-yaw73

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Referred to `open backlog item 80rex-qom25`, used "front-load those long-pole tests", and attached "in `tests/slow_allowlist.txt`" after "exceed the 2.0s slow-test threshold" | Referenced `backlog item 80rex-qom25` (now `graduated`), removed jargon ("long-pole"), and split into clear active sentences naming `conftest.py::pytest_collection_modifyitems` | Factual accuracy (`80rex-qom25` is already graduated) and clarity per `.aw/system/workflows/technical-writing/technical-writing.md` requirements 1, 2, 3, and 5 (`PR-002`) |
| `E-01` steps 2-3, `## Proposed changes (ordered, validatable)`, `## Scope check`, `V-01` | Checked allowlist parsing before step 3 could add extra entries, limited step 3 fallback additions and `V-01` `--collect-only` to only 3 of the 16 `tests/test_synth_*.py` files, and left `@pytest.mark.core` over-threshold handling unstated | Reordered so running the suites and inserting any additional slow thorough-tier test in `tests/test_synth_*.py` precedes the final `conftest._load_slow_allowlist` + `pytest --collect-only` check across `tests/test_synth_*.py`, and explicitly forbade silently allowlisting `@pytest.mark.core` tests | Eliminates postcondition/verification mismatch and ensures all final edits are validated (`PR-001`) |
| `## Project conventions discovered (Step 0)` | Named `_get_template_repo` in only two of the three files and named only two of the four `@pytest.mark.core` tests across the three files | Included `tests/test_synth_engine_spec.py::_get_template_repo` and both `@pytest.mark.core` tests in `tests/test_synth_engine_spec.py` | Complete factual alignment with repository source (`PR-002`) |
| `## Deferred / out of scope (with reason)` | Cited `554 existing entries` in `tests/slow_allowlist.txt` | Corrected to `552 existing entries` | Verified exact non-comment entry count in `tests/slow_allowlist.txt` (556 lines minus 3 comments and 1 blank line; `PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This plan only inserts test node IDs into `tests/slow_allowlist.txt` using the existing `<node_id><TAB><reason>` format; it changes no spec, CLI option, output format, file format, or configuration key.
2. No. Declared `scope_paths` contains only `tests/slow_allowlist.txt`, which does not guard private data, commits, worktree isolation, merges to main, or the sandbox.
3. No. Two execution items (`E-01`, `E-02`) across two task groups touching one file (`tests/slow_allowlist.txt`).
4. Yes. `.aw/records/meta/83boh-yaw73.jsonl` explicitly declares `scope_paths: ["tests/slow_allowlist.txt"]` and `item_dependencies: "none"`.
5. No. `tests/slow_allowlist.txt` is read only by `conftest.py::_load_slow_allowlist` for slow-test reporting and `pytest-xdist` scheduling; any mistake is immediately caught by `V-01`/`V-02` and trivially reversible.
- Selected tier: `simple` (every risk question is "no", single non-production allowlist file, 2 execution items; Check P, Check T, Check Q, Check S5, Check S6, and Check S7 applied).

AW-TIER: simple

### Step Q

- Checked: `conftest.py::_load_slow_allowlist`, `conftest.py::pytest_collection_modifyitems`, `conftest.py::pytest_terminal_summary`, `tests/test_slow_report.py`, `tests/slow_allowlist.txt` (556 lines, 552 entries, 0 duplicates, 0 existing `test_synth` entries, exact alphabetical boundary at lines 478-479 between `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots` and `tests/test_system_root_accessor.py::test_read_side_clean_delta_home_bundle`), `.aw/records/backlog/graduated/20261222-synthslow-01-80rex-qom25-synth-thorough-tests-slow-allowlist.backlog.md`, `tests/test_synth_e2e.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_finalize.py`, `python3 -m pytest -o addopts="" --collect-only -q tests/test_synth_*.py` (204 collected tests; all 19 planned node IDs exist verbatim, are sorted, are unique, and are non-`@pytest.mark.core`), `aw ipd lint --phase author --agent` (clean, exit 0), `aw check citations --agent` (clean, exit 0), `aw check --agent` (0 errors, 0 warnings, exit 0), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`, exit 0).
- Risk analysis: `tests/slow_allowlist.txt` affects only `conftest.py::pytest_terminal_summary` warning omission and `conftest.py::pytest_collection_modifyitems` `long_pole_listed` ordering under `pytest-xdist`. No test asserts exact line counts or penalizes allowlisted thorough-tier tests that finish under 2.0s. Caught two Low-risk plan issues (`PR-001` ordering and 3-file vs. 16-file mismatch in `E-01`/`V-01`; `PR-002` inaccurate `554` entry count, stale `open backlog` reference, and minor wording polish), both fixed in place.

### Step S5

- Checked: `## Open questions` (`OQ-01` is `Blocking: no`, `Status: resolved`, `Owner: plan author`, backed by backlog `80rex-qom25` and verified `_get_template_repo` / `@pytest.mark.core` / 4-way sharding state in the three test modules), `## Deferred / out of scope (with reason)` (carries an explicit `Carrier-Declined` rationale), `IPD-Q502` (no disguised prose preconditions), and Round 1 findings (`PR-001`, `PR-002`).
- Both findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added by this review round (so `### Decisions` is omitted), and zero human decisions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every touched section (`## Goal`, `E-01`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)`, `## Deferred / out of scope (with reason)`, `## Scope check`, `V-01`) for consistency, and introduced no new questions or ambiguities. No Pass 2 is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Step ordering and fallback scope mismatch in `E-01` and `V-01` (Step Q) | `.aw/records/plans/pending/20261222-synthslow-01-83boh-yaw73-add-thorough-tier-synth-finalize-and-e2e-slow-tests-to-tests.ipd.md#Detailed Implementation Checklist (TODO)` (`E-01` steps 2-3), `#Validation and cross-check (verify before reporting done)` (`V-01`) | `E-01` ran its Python parse/duplicate/collection check in step 2 before step 3 could add extra slow tests, restricted step 3 fallback additions and `V-01` `--collect-only` to 3 files while requiring `0 unlisted slow tests` across all 16 `tests/test_synth_*.py` files, and left `@pytest.mark.core` over-threshold handling unstated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reordered `E-01` steps 2-3 so running the suites and adding any additional slow thorough-tier test in `tests/test_synth_*.py` precedes the final `conftest._load_slow_allowlist` and `pytest --collect-only` check across `tests/test_synth_*.py`, forbade silently allowlisting `@pytest.mark.core` tests, and aligned `## Proposed changes (ordered, validatable)`, `## Scope check`, and `V-01` (recommendation strength: `strong`). |
| PR-002 | LOW | IN-SCOPE | Factual count and proofreading polish (Check P / Step Q) | `tests/slow_allowlist.txt` (552 non-comment entries across 556 lines), `.aw/records/backlog/graduated/20261222-synthslow-01-80rex-qom25-synth-thorough-tests-slow-allowlist.backlog.md`, `.aw/records/plans/pending/20261222-synthslow-01-83boh-yaw73-add-thorough-tier-synth-finalize-and-e2e-slow-tests-to-tests.ipd.md#Goal`, `#Project conventions discovered (Step 0)`, `#Deferred / out of scope (with reason)` | `## Deferred / out of scope (with reason)` stated `554 existing entries` instead of `552`; `## Goal` called graduated backlog `80rex-qom25` `open` and used jargon (`long-pole`) with an ambiguous modifier; `## Project conventions discovered (Step 0)` omitted `tests/test_synth_engine_spec.py::_get_template_repo` and its two `@pytest.mark.core` tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected the entry count to `552`, clarified `## Goal` per `.aw/system/workflows/technical-writing/technical-writing.md`, and completed the `tests/test_synth_engine_spec.py` details in `## Project conventions discovered (Step 0)` (recommendation strength: `strong`). |

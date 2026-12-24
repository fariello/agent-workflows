---
subject: 22gij-qiv38
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/22gij-qiv38.jsonl; use `aw show 22gij-qiv38`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 22gij-qiv38

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-03(4)`, `Step 0`, `Findings`, `Proposed changes`, `Required tests / validation`, `V-03(4)` | Demanded `data.fails == 0` from compact `aw sanitize --agent`, which omits the `data` object (emitting `findings: 0` instead) unless `--verbose` is passed | Changed the command to `aw sanitize --agent --verbose` (producing `outcome: "clean"`, `findings == 0`, and `data.fails == 0`) and noted compact vs `--verbose` behavior in `Step 0` | Aligns required evidence with `agent_workflows/leak_sanitizer.py::main` output schema (`PR-001`) |
| `E-02(1)`, `Step 0`, `Proposed changes`, `Required tests / validation`, `V-02`, `V-03(5)` | Measured thorough-tier improvement only by overall wall time against `523.42s`/`536.59s` and used `>= 15,975` collected count as the bar for zero deleted tests | Added the Wave 4 10-file `>= 0.5s` call-duration baseline (`413.78s` in `93tuh-kah85`) alongside overall wall time (noting concurrent test additions) and reframed `15,975` as historical context while verifying zero deleted test functions across Wave 4's 10 target files | Prevents false failure when unrelated concurrent Sets add tests and follows `steps/r2-executability.md` test-count re-derivation rules (`PR-002`) |
| `E-02(2)`, `Step 0`, `Proposed changes`, `Required tests / validation`, `V-02(3)` | Unset only `AW_CORE_BUDGET_ENFORCE` and claimed `load_avg > cpu_count` causes a load-induced exceedance | Unset both `AW_CORE_BUDGET_ENFORCE` and `AW_TEST_TIER`, and accurately distinguished `load_avg > cpu_count` (warning, exit 0) from residual load (`load_avg <= cpu_count`) causing an enforced exceedance (exit 1) | Matches `conftest.py::pytest_collection_modifyitems` and `conftest.py::pytest_sessionfinish` (`PR-003`) |
| `Goal`, `E-01(1,3)`, `E-03(5)`, `Step 0`, `Proposed changes` | 74-word opening `Goal` sentence; omitted `--body` and duplicate-item guard on `aw backlog new`; omitted zero-diff `--scope-ack` path in `E-01(3)`; conflated `17fej-puq13`'s 569 entries with `93tuh-kah85`'s Attempt-1 547 count | Split `Goal` into crisp sentences, added `--body` and existing-item reuse guard to `E-03(5)`, added zero-diff `--scope-ack` guidance to `E-01(3)`, and clarified `569` (on disk / `17fej-puq13`) vs `547` (`93tuh-kah85` Attempt 1) in `Step 0` | Prevents `--summary` validation refusal or duplicate Wave 5 backlog items on retry and improves factual precision (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 22gij-qiv38 --format json`, `.aw/records/meta/22gij-qiv38.jsonl`, `.aw/records/plans/pending/20261224-testeff4-06-22gij-qiv38-prune-slow-allowlist-and-run-whole-set-wave-4-verification-f.ipd.md`, backlog `93tuh-kah85`, executed predecessor `17fej-puq13`, orchestrator `98dur-rev21`, and sibling Set `testeff4` plans/reviews (`91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, `20zid-kur31`) (3 `E-*` items, 2 task groups, 1 `scope_paths` file `tests/slow_allowlist.txt`; `from_backlog: 93tuh-kah85`, `item_dependencies: executed:11dav-sew67, executed:20zid-kur31, executed:29dob-xef15, executed:91xuc-mud68, executed:95wuy-qup78`, no `.spec.md` edits).

1. No: changes no specification, CLI flag, output schema, or production module; updates only `tests/slow_allowlist.txt` and runs whole-Set verification (plus conditional tracked Wave 5 backlog filing via `aw backlog new --apply`).
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: three concise execution items across two task groups and one declared scope file, serving as the final verification child of Set `testeff4`.
4. Yes: `tests/slow_allowlist.txt` is explicitly declared in `scope_paths`, and conditional Wave 5 backlog creation is explicitly documented for `--scope-reason` reconciliation.
5. Yes (bounded): over-pruning `tests/slow_allowlist.txt` could cause unlisted slow-test warnings or xdist scheduling regressions, and weak or misaligned whole-Set verification criteria could fail to detect regressions across Orders 01 through 05.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-testeff4-06-22gij-qiv38-prune-slow-allowlist-and-run-whole-set-wave-4-verification-f.ipd.md` (0 unresolved pre-edit and post-edit), backlog `93tuh-kah85`, executed predecessor `17fej-puq13`, orchestrator `98dur-rev21`, sibling Set `testeff4` plans and reviews (`91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, `20zid-kur31`), `Makefile`, `pyproject.toml`, `conftest.py` (`pytest_collection_modifyitems`, `pytest_sessionfinish`, `_load_slow_allowlist`, `pytest_terminal_summary`), `tests/slow_allowlist.txt` (571 lines, 569 non-comment tab-separated entries), `agent_workflows/leak_sanitizer.py` (`main`), and `agent_workflows/backlog.py` (`run_new`).
- Verified all citations resolve cleanly; surfaced `PR-001` through `PR-004` from direct code and record verification.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), post-edit `aw ipd lint --phase review-finalize --agent`, 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-03`/`V-03`), `scope_paths` (`tests/slow_allowlist.txt`), `item_dependencies` (all five Order 01-05 siblings), `## Deferred / out of scope (with reason)` (`Carrier-Declined` for conditional Wave 5), `## Approval and execution gate` (verified scope-fence `--scope-reason`/`--scope-ack` wording and conditional `AW_EXECUTION_ROLE=worker` finalize ownership already conform), and runtime-demonstration reachability (all `V-*` items demand pasted command outputs, reachable by construction).
- Fixed `PR-001` (matching `aw sanitize --agent --verbose` to `data.fails == 0`) and `PR-002` (re-derivation rule for collected test counts and 10-file `413.78s` baseline).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- Plan modifies only `tests/slow_allowlist.txt` (and conditionally creates a tracked backlog item via `aw backlog new --apply`), runs `aw sanitize --agent --verbose` (`data.fails == 0`) on combined HEAD, commits path-scoped via `aw commit 22gij-qiv38 -- <paths>`, and never pushes or bypasses safety gates. Zero security or privacy findings.

### Step R4

- Checked: Output-schema alignment (`PR-001`), measurement resilience under concurrent suite growth (`PR-002`), `conftest.py` core-budget enforcement semantics (`PR-003`), `aw backlog new` `--summary`/`--body` validation and retry idempotency (`PR-004`), right-sizing (3 focused E-items, 1 declared scope path), cross-plan alignment across Set `testeff4` (Orders 01 through 05 all defer allowlist pruning and whole-Set verification to `22gij-qiv38`, and `98dur-rev21` `V-06` expects `V-01` through `V-03`), and `## Spec / documentation sync` (`N/A` verified accurate).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all four findings (`PR-001` through `PR-004`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / Verification Evidence (`aw sanitize --agent` vs `data.fails`) | `agent_workflows/leak_sanitizer.py::main` (`agent_workflows/leak_sanitizer.py:1387-1410`); `.aw/records/plans/executed/20261221-testeff3-06-17fej-puq13-prune-slow-allowlist-and-run-whole-set-wave-3-verification-f.ipd.md` (`V-03(4)`); `.aw/records/plans/pending/20261224-testeff4-06-22gij-qiv38-prune-slow-allowlist-and-run-whole-set-wave-4-verification-f.ipd.md#Detailed Implementation Checklist (TODO)` (`E-03(4)`, `V-03(4)`) | `E-03(4)`, `Required tests / validation`, and `V-03(4)` demanded `data.fails == 0` from compact `aw sanitize --agent`, whose `aw.agent/v1` compact output omits the `data` dictionary (printing `findings: 0` instead) unless `--verbose` is passed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03(4)`, `Step 0`, `Findings`, `Proposed changes`, `Required tests / validation`, and `V-03(4)` to run `aw sanitize --agent --verbose` (confirming exit 0, `outcome: "clean"`, `findings == 0`, and `data.fails == 0`) (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 / R4 / Measurement Resilience and Test-Count Re-Derivation | `.aw/records/backlog/graduated/20261223-testeff3-01-93tuh-kah85-wave4-thorough-suite-speedup.backlog.md` (10 target files summing to `413.78s`); `.aw/records/plans/executed/20261221-testeff3-06-17fej-puq13-prune-slow-allowlist-and-run-whole-set-wave-3-verification-f.ipd.md` (`V-02`); `.aw/system/workflows/plan-review/steps/r2-executability.md` | `E-02(1)` and `V-02` gated improvement solely on overall `make test-all` wall time against `523.42s`/`536.59s` (without the `413.78s` 10-file baseline, which becomes fragile if concurrent Sets add new tests before Order 06 executes, as happened in `17fej-puq13`) and treated `>= 15,975` collected tests as the bar rather than historical context alongside zero deleted test functions across Wave 4's 10 target files. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02(1)`, `Step 0`, `Proposed changes`, `Required tests / validation`, `V-02`, and `V-03(5)` to measure the Wave 4 10-file `>= 0.5s` sum against `413.78s` alongside overall wall time (noting concurrent test additions) and reframe `15,975` as historical context with explicit zero-deleted-test verification across Wave 4's 10 files (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4-A / Correctness (`conftest.py` Core-Tier Budget and Tier Selection) | `conftest.py::pytest_collection_modifyitems` (`conftest.py:165`); `conftest.py::pytest_sessionfinish` (`conftest.py:249-280`); `.aw/records/plans/pending/20261224-testeff4-06-22gij-qiv38-prune-slow-allowlist-and-run-whole-set-wave-4-verification-f.ipd.md#Detailed Implementation Checklist (TODO)` (`E-02(2)`) | `E-02(2)` unset `AW_CORE_BUDGET_ENFORCE` without unsetting `AW_TEST_TIER` (which bypasses core-tier selection when set to `thorough`), and inaccurately claimed `load_avg > cpu_count` causes an enforced exceedance (in `conftest.py::pytest_sessionfinish`, `load_avg > cpu_count` downgrades to a warning and exits 0, while residual load with `load_avg <= cpu_count` causes an enforced exit-1 exceedance). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02(2)`, `Step 0`, `Proposed changes`, `Required tests / validation`, and `V-02(3)` to unset both `AW_CORE_BUDGET_ENFORCE` and `AW_TEST_TIER` and accurately state both oversubscribed-host warnings and residual-load exceedances (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | R4-A / P / Backlog Filing, Zero-Diff Path, Baseline Precision, and Prose | `agent_workflows/backlog.py::run_new` (`agent_workflows/backlog.py:1134-1215`); `tests/slow_allowlist.txt` (`569` entries / `571` lines); `.aw/records/backlog/graduated/20261223-testeff3-01-93tuh-kah85-wave4-thorough-suite-speedup.backlog.md` (`547` Attempt-1 count); `.aw/records/plans/pending/20261224-testeff4-06-22gij-qiv38-prune-slow-allowlist-and-run-whole-set-wave-4-verification-f.ipd.md#Goal` | `E-03(5)` omitted `--body` (putting multi-line details into single-line `--summary` fails `_refuse_unsafe_descriptive`) and had no retry guard against filing a duplicate Wave 5 backlog item; `E-01(3)` omitted the zero-diff `--scope-ack` path; `Step 0` conflated `17fej-puq13`'s `569` entries with `93tuh-kah85`'s Attempt-1 `547` count; and `Goal` opened with a 74-word sentence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `--body` and an existing-item check to `E-03(5)`, added zero-diff `--scope-ack` guidance to `E-01(3)`, clarified `569` vs `547` in `Step 0`, and split `Goal` into concise sentences (recommendation strength: strong). |

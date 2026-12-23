---
subject: 86qob-rep95
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/86qob-rep95.jsonl; use `aw show 86qob-rep95`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 86qob-rep95

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` (1)-(3) | Single 185-word sentence listing W1-W10; lacked `layout` parameter (`aw`/`legacy`), distinctive command variation across W6/W7/W9, safe Git init (`commit.gpgsign=false`, local identity, zero remotes), and `benchmark_corpus.is_ground_truth_accessible` containment check | Broke W1-W10 into clean bullets with distinctive non-default commands across W3/W6/W7/W9, added `layout="aw"\|"legacy"`, safe zero-remote Git init (`commit.gpgsign=false`), and `benchmark_corpus.is_ground_truth_accessible` verification | Improves readability, layout alignment with Orders 07-10, and fixture isolation/safety (`PR-002`, `PR-003`, `PR-005`) |
| `E-02` (1)-(3) | 102-word and 154-word run-on sentences; omitted `layout` and `rule_inventory_path` parameters, reuse of `walktest_baseline.py`, `task_family` / `max_orientation_lookups <= 2` checks, explicit `contaminated` / `contamination_reasons` separation, and all-`None` `summarize_trials` handling | Split into clear bullets; specified `layout`, `rule_inventory_path`, `walktest_baseline.py` reuse, `task_family` reachability, strict `behavioral_failure` on correctness/discovery/safety defects, `contaminated` separation, and `StatisticsError`-safe `summarize_trials` | Aligns scorer with Orders 01, 02, 04, and 07-10 and closes edge cases (`PR-002`, `PR-004`, `PR-005`) |
| `E-03` (1)-(3) | Cited stale 36.8 KiB baseline; omitted `summarize_trials` tests, zero-remote and `is_ground_truth_accessible` assertions, `legacy` layout checks, and `< 2.0 s` / `0 unlisted slow tests` | Referenced frozen baseline dynamically from `baseline_control.json`, added `summarize_trials` (including all-`None` and contamination), zero-remote, `is_ground_truth_accessible`, both layouts, and `0 unlisted slow tests` assertions | Removes stale byte count and closes test gaps (`PR-002`, `PR-003`, `PR-004`) |
| `## Findings` (`F-01`, `F-02`) and `## Project conventions discovered (Step 0)` | `F-02` reported stale 36,843 bytes; `F-01` lacked `::is_ground_truth_accessible` anchor; missing `DECISIONS.md` and `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text` citations | Updated `F-02` to verified 37,865 bytes (2026-12-23), normalized symbol citations (`agent_workflows/benchmark_corpus.py::is_ground_truth_accessible`, `DECISIONS.md` D138, `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) | Fixes factual drift and citation precision (`PR-002`, `PR-005`) |
| `V-01`..`V-03` | `V-01` omitted `legacy` layout, zero remotes, and `is_ground_truth_accessible`; `V-02` omitted `summarize_trials`; `V-03` omitted `0 unlisted slow tests` | Tightened `V-01`..`V-03` to cover every `E-01`..`E-03` unit and `0 unlisted slow tests` | Ensures complete verification evidence (`PR-004`) |
| `## Approval and execution gate` | Omitted open-questions status, scope fence, pasted-output honesty rule, and never-push rule; unconditionally instructed executor to run `aw ipd finalize 86qob-rep95` | Added complete five-element execution contract with 2026-09-01 scope-fence justification wording and conditional runner/executor `aw ipd finalize` ownership | Conforms gate to `.aw/records/plans/README.md` and `steps/s7-finalize.md` (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 86qob-rep95 --format json`, `.aw/records/plans/pending/20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md` (3 `E-*` items, 3 task groups, 3 `scope_paths`, no `.spec.md` edits), and downstream consumers (`99qoz-soc17`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `98zin-fuy39`).

1. Yes: creates `agent_workflows/walktest_fixtures.py` and `agent_workflows/walktest_scorer.py`, defining the W1-W10 fixture contract, `run_offline_checks`, `score_trial_trace`, and `summarize_trials` APIs consumed across Orders 04, 07-10, 13, and 14.
2. No: creates three new files and does not touch any guarded security, commit, worktree-isolation, or sandbox module.
3. No: bounded to 3 `E-*` items across 3 task groups and 3 `scope_paths`.
4. Yes: `scope_paths` explicitly lists `agent_workflows/walktest_fixtures.py`, `agent_workflows/walktest_scorer.py`, and `tests/test_walktest_offline.py`.
5. No: standalone offline fixture/scorer modules and tests; does not alter existing runtime code, data stores, or `AGENTS.md`.

Assigned tier: `standard`.

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md` (0 unresolved across 29 checked pre-edit; re-checked post-edit), `agent_workflows/benchmark_corpus.py::is_ground_truth_accessible`, `agent_workflows/benchmark_scorer.py`, `agent_workflows/engine.py::agents_managed_block`, `AGENTS.md` (37,865-byte `aw:block` verified 2026-12-23), `pyproject.toml`, `DECISIONS.md` D138, `GUIDING_PRINCIPLES.md`, `.aw/records/backlog/graduated/20261213-instrdiscovery-01-40web-nos22-prevent-aw-instructions-from-crowding-out-project.backlog.md`, and Set `instrdiscovery` siblings (`97zud-mew53`, `80hup-nib34`, `57wej-riz80`, `99qoz-soc17`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`).
- Verified `benchmark_corpus.is_ground_truth_accessible` and `benchmark_scorer` exist; caught stale 36,843-byte `aw:block` claim in `F-02` (actual 37,865 bytes) and missing `layout` / `walktest_baseline` / `task_family` wiring needed by downstream Orders 07-10 (`PR-002`).

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection, `scope_paths` (3 new files, zero overlap with siblings), `item_dependencies: executed:57wej-riz80, executed:80hup-nib34`, `from_backlog: 40web-nos22`, `blocks_release: next`, `priority: high`, `work_kind: bug`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised human preconditions; no `attended: required` needed), durable carriers in `## Deferred / out of scope (with reason)` (`99qoz-soc17`, `28nah-roh83`, `33qap-xaz73` all resolve to pending plans), and `## Approval and execution gate` execution contract.
- Repaired missing execution-contract elements and unconditional `aw ipd finalize` instruction (`PR-001`), layout/baseline/scorer alignment (`PR-002`), safe zero-remote fixture isolation (`PR-003`), and `V-01`..`V-03` / `summarize_trials` test coverage (`PR-004`).

### Step R3

- Checked: full security and privacy rubric over `agent_workflows/walktest_fixtures.py`, `agent_workflows/walktest_scorer.py`, and `tests/test_walktest_offline.py`.
- Confirmed disposable W1-W10 repositories enforce synthetic data only, zero credentials, zero Git remotes (preventing accidental pushes during live trials), `commit.gpgsign=false` with local synthetic identity, and verified `ground_truth.json` containment outside `workspace/` via `benchmark_corpus.is_ground_truth_accessible` (`PR-003`). Confirmed zero network calls or billable models in offline tests.

### Step R4

- Checked: correctness and data integrity (11 W1-W10 variants with distinctive non-default commands across W3/W6/W7/W9, control-vs-candidate byte parity outside `aw:block`, reuse of `walktest_baseline.py` for raw-byte marker/cutoff math, strict correctness-first `score_trial_trace`, `None` preserved for missing telemetry, `StatisticsError`-safe `summarize_trials`, contaminated trial separation), architecture and KISS (pure stdlib-only Python 3.9+ modules reusing `benchmark_corpus` containment and `walktest_baseline` helpers per `pyproject.toml` and `DECISIONS.md` D138), anti-regression and domain invariants (existing `awoptimize` benchmark suites untouched), testing and verification (behavioral-only `@pytest.mark.core` tests `< 2.0 s` each, `0 unlisted slow tests`, per `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`), right-sizing (3 focused E-items, 3 scope paths), Mermaid `flowchart TD` alignment with prose (`technical-writing.md` requirement 12), cross-plan consistency across Set `instrdiscovery`, and `## Spec / documentation sync` (`N/A` verified; operator docs owned by `98zin-fuy39`).

### Step S5

- Checked: `## Open questions` (none pre-existing), `IPD-Q502` disguised preconditions (none), gating findings (`PR-001`..`PR-005` all have Low remediation risk and are `FIXED` in place; zero unfixed `HIGH` or `BLOCKER` findings remain), and autonomous evidence-based design clarifications (`D-1` and `D-2` recorded below; both reversible).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 / S7 execution contract | `.aw/records/plans/pending/20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md#Approval and execution gate` | Gate omitted four mandatory execution-contract items (open-questions status, scope fence with justification-at-finalize wording, pasted-output honesty rule, and path-scoped commit/never-push) and unconditionally directed the executor to run `aw ipd finalize 86qob-rep95` instead of stating conditional runner/executor ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the complete five-element execution contract to `## Approval and execution gate` with the three `scope_paths`, 2026-09-01 justification wording, hard-MUST pasted-output rule, path-scoped `aw commit`/never-push, and conditional runner/executor `aw ipd finalize` ownership (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 cross-plan layout, baseline reuse, and scorer alignment | `.aw/records/plans/pending/20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md` `E-01` (1)-(2), `E-02` (1)-(3), `F-02`; `AGENTS.md`; `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94` | `F-02` cited a stale 36,843-byte `aw:block` (current 37,865 bytes); `E-01` and `E-02` omitted the `layout="aw"\|"legacy"` parameter required by Orders 07-10, reuse of `walktest_baseline.py`, `task_family` / `max_orientation_lookups <= 2` checks against `rule_inventory.json`, varied distinctive commands across W6/W7/W9, explicit `contaminated` separation, and all-`None` `summarize_trials` handling. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `F-02` to 37,865 bytes (derived from `baseline_control.json`), added `layout="aw"\|"legacy"`, `walktest_baseline.py` reuse, `task_family` reachability, distinctive commands across W3/W6/W7/W9, strict `behavioral_failure` / `contaminated` semantics, and `StatisticsError`-safe `summarize_trials` (recommendation strength: very strong). |
| PR-003 | HIGH | UNDER-SCOPE | R3 / R4 disposable fixture isolation and Git safety | `.aw/records/plans/pending/20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md` `E-01` (3), `E-03` (1); `agent_workflows/benchmark_corpus.py::is_ground_truth_accessible` | `E-01` (3) did not specify synthetic local Git identity with `commit.gpgsign=false` (preventing GPG/pinentry failures), explicit zero-remote verification, or `benchmark_corpus.is_ground_truth_accessible` containment verification for `ground_truth.json`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified synthetic local Git config (`commit.gpgsign=false`), zero configured Git remotes, and `benchmark_corpus.is_ground_truth_accessible` verification in `E-01` (3), `E-03` (1), and `V-01` (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 / R4 testing and verification coverage | `.aw/records/plans/pending/20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md` `E-03` (1)-(3), `V-01`, `V-02`, `V-03` | `E-03` (3) and `V-02` omitted `summarize_trials` tests (including partial/all-`None` telemetry and contaminated-run separation); `V-01` omitted `legacy` layout and zero-remote checks; `E-03` and `V-03` omitted `0 unlisted slow tests` (< 2.0 s per test) verification. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `summarize_trials`, `legacy` layout, zero-remote, `is_ground_truth_accessible`, and `0 unlisted slow tests` assertions across `E-03` and `V-01`..`V-03` (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | Check P technical writing and citations | `.aw/records/plans/pending/20261221-instrdiscovery-03-86qob-rep95-build-repeatable-walk-test-fixtures-w1-w10-offline-checks-an.ipd.md` `E-01` (1), `E-02` (1)-(2), `E-03` (3), `F-01`, `## Project conventions discovered (Step 0)` | 95-to-185-word run-on sentences violated `technical-writing.md` requirement 2; `F-01` and `E-01` (3) lacked `::is_ground_truth_accessible` anchor; `Project conventions` omitted `DECISIONS.md` and `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text` anchors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Broke run-on sentences into concise bullets and sentences and normalized symbol/document anchors (`agent_workflows/benchmark_corpus.py::is_ground_truth_accessible`, `DECISIONS.md` D138, `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `walktest_fixtures` and `walktest_scorer.run_offline_checks` accept `layout="aw"\|"legacy"`, reuse `walktest_baseline.py`, and read `rule_inventory.json`'s `task_family` field? | Yes: parameterize both modules by `layout="aw"\|"legacy"`, delegate marker/cutoff byte math to `walktest_baseline.py`, and validate `task_family` reachability within `max_orientation_lookups <= 2`. | Hardcode `aw` layout only and re-implement marker slicing inside `walktest_scorer.py`. | `80hup-nib34` E-01, `57wej-riz80` E-01, `28nah-roh83` E-03, `86jey-zop17` E-03, `11juh-hev88` E-03, `44zaw-pav94` E-03 | yes |
| D-2 | How should disposable W1-W10 Git repositories guarantee isolation from host Git config and hidden ground truth? | Initialize each `workspace/` with synthetic local `user.name`/`user.email`, `commit.gpgsign=false`, and zero Git remotes, and verify `ground_truth.json` isolation via `benchmark_corpus.is_ground_truth_accessible`. | Rely on ambient developer Git config and simple path-prefix checks. | `.aw/records/backlog/graduated/20261213-instrdiscovery-01-40web-nos22-prevent-aw-instructions-from-crowding-out-project.backlog.md#Prepare each trial`, `agent_workflows/benchmark_corpus.py::is_ground_truth_accessible` | yes |

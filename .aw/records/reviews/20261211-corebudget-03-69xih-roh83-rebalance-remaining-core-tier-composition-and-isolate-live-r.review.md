---
subject: 69xih-roh83
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/69xih-roh83.jsonl; use `aw show 69xih-roh83`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 69xih-roh83

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Described `90kuc-tit99` as an "open backlog item" | Noted `90kuc-tit99` is `graduated` | Factual accuracy (`PR-004`) |
| `E-01`, `E-04`, `## Project conventions`, `## Proposed changes` items 1 & 4, `## Required tests / validation`, `V-01`, `V-04` | Ran `tests.tools.core_measure` without `AW_CORE_BUDGET_ENFORCE=0` or `--tier core --baseline-json`, ran `leaf_probe` without ensuring parent directory creation or `AW_CORE_BUDGET_ENFORCE=0`, and cited internal variable `zero_core_full_covered` instead of printed stdout text | Passed `AW_CORE_BUDGET_ENFORCE=0` to `core_measure` and `leaf_probe`, reused `--tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json` in `E-04` (falling back to `--tier both` only if tests are added), noted `.aw/state/corebudget-after/` must exist before `--leaf-probe-out`, and cited printed stdout line `Zero core coverage modules: ... (0 covered by thorough)` | Prevent coverage-overhead budget warnings, redundant thorough coverage sweeps, `FileNotFoundError` in `leaf_probe`, and stdout mismatch (`PR-001`) |
| `E-02`, `## Project conventions`, `## Proposed changes` item 2, `## Required tests / validation`, `V-02` | Relied on `E-01` timings to spot live-repo scans, did not run `aw index rebuild` before testing guarded live-repo tests in a fresh worktree, and used `-m livecorpus -o addopts=""` alone to claim bare-core deselection | Required static audit for live-repo scans (`REPO_ROOT`, `.aw/records/`, `.aw/state/index.db`), required `aw index rebuild` before `V-02`'s `-m ""` check so the two guarded tests execute rather than skip, and added bare `python3 -m pytest --collect-only -q` (default `addopts`) to prove deselection | Prevent silent worktree skips and prove actual bare-core deselection (`PR-002`) |
| `E-03`, `## Proposed changes` item 3, `## Required tests / validation`, `V-03` | Asked for a "warm median" and "host CPU/load line" from a bare passing `python3 -m pytest` run without specifying 3 consecutive runs or explicit CPU/load capture | Specified 3 consecutive bare `python3 -m pytest` runs (reporting median `< 25.0s`) and explicit host CPU/load capture via `python3 -c "import os; print(os.cpu_count(), os.getloadavg())"` | `conftest.py:230-289` only prints CPU/load on budget-exceeded runs; warm median requires 3 runs (`PR-003`) |
| `## Project conventions`, `## Scope check` | Claimed `tests/test_*.py` matched `22bek-doq45`'s precedent | Noted `tests/test_*.py` is supported by `agent_workflows/ipd_lifecycle.py::_scope_match` and narrows `22bek-doq45`'s `tests/` cross-suite scope to test modules only | Factual accuracy on `22bek-doq45` (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **No** - edits `tests/test_*.py` markers and optional unit coverage tests only; introduces no spec, CLI, or production code changes (rebalances core-tier composition under the existing `conftest.py` 30.00s budget and coverage gates consumed by Order 04 `47fes-tid84`).
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - `scope_paths` is strictly `tests/test_*.py` and touches none of the seven guarded production modules.
3. Large or cross-cutting across modules or Set coordination: **Yes** - cross-suite core-tier rebalancing across ~20+ test modules under `tests/test_*.py`, gated on prerequisite Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) and feeding Order 04 (`47fes-tid84`).
4. All modified files listed in `scope_paths`: **Yes** - `scope_paths` declares `['tests/test_*.py']` (verified supported by `agent_workflows/ipd_lifecycle.py::_scope_match`, and zero nested `tests/*/test_*.py` files exist).
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - demoting `core` marks without `core_measure` and `leaf_probe` gates could silently drop first-party module or command-leaf core coverage; running `core_measure` without `AW_CORE_BUDGET_ENFORCE=0` or `--baseline-json` wastes multi-minute coverage runs and triggers spurious budget exits; running `V-02` without `aw index rebuild` silently skips live-repo tests.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261211-corebudget-03-69xih-roh83-rebalance-remaining-core-tier-composition-and-isolate-live-r.ipd.md`, `.aw/records/meta/69xih-roh83.jsonl` (`item_dependencies: executed:59daw-jif56, executed:85suh-gof99`, `scope_paths: ["tests/test_*.py"]`), graduated backlog `90kuc-tit99`, Set `corebudget` orchestrator `71dum-mag86` and siblings (`85suh-gof99`, `59daw-jif56`, `47fes-tid84`), executed plan `22bek-doq45` (`scope_paths` included `tests/`), `agent_workflows/ipd_lifecycle.py::_scope_match:3702-3730`, `tests/tools/core_measure.py:1-227` (`_run_coverage_tier`, `format_table`, `--tier core --baseline-json`), `tests/tools/leaf_probe.py:1-174` (`pytest_terminal_summary:150-163`), `conftest.py:101-290` (`pytest_xdist_auto_num_workers`, `pytest_collection_modifyitems`, `pytest_sessionfinish`), `pyproject.toml` (`addopts`, `markers`), `Makefile` (`test-all`), `tests/test_staleness_and_research_perf.py:29,1226-1240`, `tests/test_artifact_meta_body_cache.py:23,1226-1240`, `tests/test_core_module_coverage.py:1-14` (25 test defs, `pytestmark = pytest.mark.core`), and all 23 named test files plus 11 `tests/test_cutover_*.py` and 10 `tests/test_m0001_*.py` modules in `## Proposed changes` item 3 (all verified present and `core`-marked, zero nested `tests/*/test_*.py`).
- Found and fixed `PR-001` (`core_measure` `AW_CORE_BUDGET_ENFORCE=0` / `--baseline-json` / stdout text and `leaf_probe` parent-dir / budget handling), `PR-002` (worktree `.aw/state/index.db` skip guard and bare `--collect-only` deselection proof), `PR-003` (3x bare pytest warm median and explicit host CPU/load capture), and `PR-004` (`90kuc-tit99` status and `22bek-doq45` `tests/` precedent accuracy).

### Step R2

- Checked: `E-01`..`E-04`, `V-01`..`V-04`, `scope_paths` (`tests/test_*.py`), `item_dependencies` (`executed:59daw-jif56, executed:85suh-gof99`), `## Deferred / out of scope`, `## Required tests / validation`, `## Open questions`, and `## Approval and execution gate`.
- Verified 1:1 `E-*`/`V-*` bijection (`4/4`), zero hardcoded collected test counts as pass bars (`V-03` compares against `E-01`'s re-derived baseline), zero disguised human preconditions (`IPD-Q502`), valid `- Carrier:` pointers (`85suh-gof99`, `59daw-jif56`, `47fes-tid84`) on all three deferred items, compliant scope-fence wording (`--scope-reason`/`--scope-ack`), conditional managed-runner vs standalone finalize ownership in `## Approval and execution gate`, and runtime-demonstration reachability for all four `V-*` items (after `PR-001`..`PR-003` resolved `core_measure`, `leaf_probe`, `aw index rebuild`, bare deselection, and explicit CPU/load capture).
- Verified `aw ipd lint --phase author --agent` (pre-edit, exit 0, 0 findings) and `aw ipd lint --phase review-finalize --agent` (post-edit, exit 0, 0 findings, `conforming`).

### Step R3

- Checked (full form, `standard` tier):
  - **Identity & authorization**: N/A (test marker rebalancing and optional unit tests under `tests/test_*.py` only; zero production files edited).
  - **Live-repo isolation & scratch hygiene (`PR-001`, `PR-002`)**: `.aw/state/corebudget-baseline/` and `.aw/state/corebudget-after/` live under gitignored `.aw/state/`; marking live-repository scans `@pytest.mark.livecorpus` keeps live `.aw/records/` and `.aw/state/index.db` mutations out of concurrent runner merge gates; zero hardcoded secrets or host-config writes.
  - **Commit hygiene**: `## Approval and execution gate` mandates isolated `.aw/worktrees/` execution, path-scoped `aw commit 69xih-roh83 -- <paths>`, and never-push.

### Step R4

- Checked: correctness and operability (`PR-001`..`PR-004`), canonical tooling reuse (`tests.tools.core_measure` with `--baseline-json`, `tests.tools.leaf_probe`, `tests/test_core_module_coverage.py`), anti-regression invariants (zero tests deleted, `zero_core_full_covered == 0` / `(0 covered by thorough)`, 0 newly missing declared `aw` command leaves, bare `python3 -m pytest` `< 25.0s` warm median under `conftest.py` 30.00s budget, `mypy` 0 issues), P16 behavioral testing compliance (zero AST/source-reading tests in any new `test_core_module_coverage.py` additions), right-sizing (4 cohesive sequential E-items within `IPD-Z603` bounds, Mermaid diagram with feedback loop matches text), and `## Spec / documentation sync` (`N/A` verified: documentation alignment and `tests/slow_allowlist.txt` pruning carried by Order 04 `47fes-tid84`).

### Step S5

- Checked: `## Open questions` (`No open questions.`), `## Deferred / out of scope` (all 3 items carry valid `- Carrier:` ids `85suh-gof99`, `59daw-jif56`, `47fes-tid84`), and all four findings (`PR-001`..`PR-004`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded two reversible engineering decisions (`D-1`, `D-2`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T184045Z-23503/04-69xih-roh83/attempt-1/outcomes/04-69xih-roh83.json`.

### Step S6

- No `E-*` or `V-*` items were added or removed, and neither `scope_paths` nor `item_dependencies` changed. Re-read the complete revised plan and confirmed `aw ipd lint --phase review-finalize --agent` exits `0` with 0 findings (`conforming`); zero new findings or ambiguities remain.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 / R2 / R4 (Operability & Reachability) | `.aw/records/plans/pending/20261211-corebudget-03-69xih-roh83-rebalance-remaining-core-tier-composition-and-isolate-live-r.ipd.md:20,37,95,96,113,127`; `tests/tools/core_measure.py::_run_coverage_tier:46-65`, `format_table:126-170`, `main:178-213`; `tests/tools/leaf_probe.py:150-163` | `tests/tools/core_measure.py` invokes `coverage run -m pytest` without `AW_CORE_BUDGET_ENFORCE=0` (tripping the 30.00s budget under coverage overhead), re-runs the entire multi-minute thorough suite unless `--tier core --baseline-json` is passed, and prints `Zero core coverage modules: N/M (K covered by thorough)` rather than `zero_core_full_covered`; `tests/tools/leaf_probe.py` opens `--leaf-probe-out` without creating parent directories. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-04`, `## Project conventions`, `## Proposed changes`, `## Required tests / validation`, `V-01`, and `V-04` to set `AW_CORE_BUDGET_ENFORCE=0` on `core_measure` and `leaf_probe`, reuse `--tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json` in `E-04` (re-running `--tier both` only if tests are added), ensure parent directory existence before `--leaf-probe-out`, and cite the printed `(0 covered by thorough)` summary line (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R2 / R4 (Correctness & Verification) | `.aw/records/plans/pending/20261211-corebudget-03-69xih-roh83-rebalance-remaining-core-tier-composition-and-isolate-live-r.ipd.md:25-28,116-119`; `tests/test_staleness_and_research_perf.py:1226-1231`; `tests/test_artifact_meta_body_cache.py:1226-1231`; `pyproject.toml` | Both named live-repo tests call `pytest.skip` when `.aw/state/index.db` is absent in a fresh worktree (so `E-01` timings miss them and `V-02` skips them unless `aw index rebuild` runs first), and `V-02` used `pytest -m livecorpus --collect-only -q -o addopts=""` to claim bare-core deselection even though `-o addopts=""` strips `pyproject.toml`'s default `not livecorpus` filter. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `## Project conventions`, `## Proposed changes` item 2, `## Required tests / validation`, and `V-02` to require a static audit for live-repo scans, run `aw index rebuild` before `V-02`'s `-m ""` check so tests execute rather than skip, and add bare `python3 -m pytest --collect-only -q` (default `addopts`) to prove deselection (`D-2`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 (Executability / Reachability) | `.aw/records/plans/pending/20261211-corebudget-03-69xih-roh83-rebalance-remaining-core-tier-composition-and-isolate-live-r.ipd.md:32-35,121-124`; `conftest.py::pytest_sessionfinish:230-289` | `V-03` demanded a "warm median" `< 25.0s` without specifying 3 consecutive runs and required a "host CPU/load line" from bare passing `python3 -m pytest`, whereas `conftest.py:230-289` prints `Host 1-minute load average` only when `elapsed > budget`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Proposed changes` item 3, `## Required tests / validation`, and `V-03` to require 3 consecutive bare `python3 -m pytest` runs (reporting median `< 25.0s`) and explicit CPU/load output via `python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`. Recommendation strength: very strong. |
| PR-004 | LOW | IN-SCOPE | R1 / P (Accuracy & Proofreading) | `.aw/records/plans/pending/20261211-corebudget-03-69xih-roh83-rebalance-remaining-core-tier-composition-and-isolate-live-r.ipd.md:12,48,88`; `.aw/records/backlog/graduated/20261206-testeff-01-90kuc-tit99-core-tier-30s-budget-gap.backlog.md:1-4`; `.aw/records/meta/22bek-doq45.jsonl`; `agent_workflows/ipd_lifecycle.py::_scope_match:3702-3730` | `## Goal` called `90kuc-tit99` "open" (it is `graduated`), and `## Project conventions` / `## Scope check` claimed `tests/test_*.py` matched `22bek-doq45`'s precedent (actual: `22bek-doq45` used `tests/`; `tests/test_*.py` narrows it using `ipd_lifecycle._scope_match` single-segment globs). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to `graduated` and clarified `tests/test_*.py` against `agent_workflows/ipd_lifecycle.py::_scope_match` and `22bek-doq45`'s `tests/` scope. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-04` re-run full `--tier both` coverage under `tests.tools.core_measure` on every rebalance iteration or reuse `E-01`'s thorough coverage JSON? | Run `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --tier core --baseline-json .aw/state/corebudget-baseline/thorough/thorough_coverage.json --out .aw/state/corebudget-after`, and re-run `--tier both` only if new unit tests are added to `tests/test_core_module_coverage.py`. | Re-run `--tier both` unconditionally on every iteration (rejected: deletes zero tests, so thorough coverage is unchanged unless new tests are added, while re-running thorough under branch coverage costs several minutes per pass). | `tests/tools/core_measure.py:178-188,203-213`. | yes |
| D-2 | How should `V-02` prove that newly `@pytest.mark.livecorpus`-marked tests both still execute in thorough mode and are excluded from bare core runs inside a fresh lane worktree? | Run `aw index rebuild` first so guarded `.aw/state/index.db` tests execute (not skip) under `-m ""`, check `-m livecorpus --collect-only -q -o addopts=""` for marker presence, and check bare `python3 -m pytest --collect-only -q` (default `addopts`) for absence from core collection. | Rely on `-m ""` without `aw index rebuild` and `-m livecorpus -o addopts=""` alone (rejected: silently skips both tests in a fresh worktree and never exercises default `addopts` deselection). | `tests/test_staleness_and_research_perf.py:1226-1231`; `tests/test_artifact_meta_body_cache.py:1226-1231`; `pyproject.toml`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`

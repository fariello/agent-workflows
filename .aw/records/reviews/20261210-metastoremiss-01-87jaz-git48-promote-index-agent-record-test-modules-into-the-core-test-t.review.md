---
subject: 87jaz-git48
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/87jaz-git48.jsonl; use `aw show 87jaz-git48`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 87jaz-git48

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`..`E-03`, Mermaid diagram, `## Proposed changes`, `V-01`..`V-03` | Hardcoded collected test counts (`16`, `13`, `29`) as pass bars | Replaced hardcoded test counts with execution-time re-derivation against each module's own `--collect-only -q` count, retaining `16`/`13`/`29` at authoring HEAD `a907a1db0` as context | R2 re-derivation convention (`steps/r2-executability.md:67`, `PR-001`) |
| `E-03` item 2 & item 4, `V-03` item 2 & item 4 | Required parallel pytest without `--durations=0` to show per-test durations under `2.0s` and unconditionally required a top-10 slowest list from `aw suite` | Clarified that serial `--durations=0` proves individual durations under `2.0s`, parallel proves `0 unlisted slow tests` via `conftest.py::pytest_terminal_summary`, and `aw suite` top-10 check applies when emitted on a `> 30s` advisory warning | Match real `conftest.py` output behavior (`PR-002`) |
| `E-03` item 5, `V-03` item 5 | Required `git show --stat` to list strictly the two test files with no mention of the plan file's checklist/evidence updates | Allowed the plan file itself when checklist and evidence updates land in the same `aw commit 87jaz-git48` | Prevent false `V-03` failure on plan-evidence commits (`PR-003`) |
| `E-03` | Single 153-word semicolon-chained sentence | Split into a short intro sentence and five concise numbered sub-steps | Technical writing standard Requirement 2 (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **No** - edits only two test modules (`tests/test_index_write_agent_records.py` and `tests/test_index_check_agent_records.py`), changing no CLI interface, spec, output format, or file format.
2. Code guarding private data, commits, worktree isolation, merges to main, or the sandbox: **No** - no production guard code is modified (promoting tests into `pytest.mark.core` widens coverage in the core merge gate without altering gate logic).
3. Large or cross-cutting (many execution items, several task groups, or unrelated modules): **No** - 3 `E-*` items across 2 task groups and 2 declared `scope_paths`.
4. Lists all modified files in `scope_paths`: **Yes** - both files (`tests/test_index_write_agent_records.py` and `tests/test_index_check_agent_records.py`) are declared in `.aw/records/meta/87jaz-git48.jsonl`.
5. Could a mistake lose data, break existing behavior, or be hard to undo: **Yes (moderate merge-gate risk)** - adding tests (including an `aw install .` test) to `pytest.mark.core` runs on every runner merge gate across concurrent lanes, and replacing 12 `git init` calls with `clone_template_git_repo` must preserve empty-repo assertions and xdist isolation.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261210-metastoremiss-01-87jaz-git48-promote-index-agent-record-test-modules-into-the-core-test-t.ipd.md`, `.aw/records/meta/87jaz-git48.jsonl`, `.aw/records/backlog/graduated/20261123-metastoremiss-01-42wer-vim37-tests-test-index-write-agent-records-py-and-tests.backlog.md`, `.aw/records/backlog/open/20261206-testeff-01-90kuc-tit99-core-tier-30s-budget-gap.backlog.md`, `tests/test_index_write_agent_records.py` (all 591 lines), `tests/test_index_check_agent_records.py` (all 526 lines), `tests/support.py` (`REPO_ROOT`, `clone_template_git_repo`, `_get_template_git_repo`, `clean_git_env`, `run_cli_inproc`), `tests/conformance_matrix.py`, `tests/test_core_tier_selection.py`, `tests/slow_allowlist.txt`, `conftest.py` (`pytest_collection_modifyitems`, `pytest_runtest_logreport`, `pytest_sessionfinish`, `pytest_terminal_summary`), `agent_workflows/suite_cache.py` (`SUITE_CHECK_ARGV`, `AW_CORE_BUDGET_ENFORCE_ENV`), `pyproject.toml`, `CONTRIBUTING.md`, sibling core index test modules (`test_index_aliases.py`, `test_index_rebuild.py`, `test_plans_index.py`, `test_research_index.py`, `test_open_questions_index.py`, `test_companion_staged_index_isolation.py`), executed plans `29vik-tan23`, `49sem-geh94`, `37koj-qic33`, `80jiy-yox90` (`OQ-02`), and live `python3 -m pytest --collect-only -q | grep -E "test_index_"`.
- Confirmed all code symbols, helper signatures (`clone_template_git_repo(dest, *, with_commit=True, branch="main")` leaves only `.git/` when `with_commit=False`), exact 12 `subprocess.run(["git", "init"], ...)` calls in `tests/test_index_write_agent_records.py`, zero `subprocess` calls in `tests/test_index_check_agent_records.py`, zero `tests/slow_allowlist.txt` entries for either module, and live `--collect-only -q` output (`tests/test_index_aliases.py: 9`, `tests/test_index_rebuild.py: 7`; 0 from either target module).

### Step R2

- Checked: `E-01` through `E-03`, `V-01` through `V-03`, `## Required tests / validation`, `## Approval and execution gate`, `scope_paths`, and `item_dependencies` (`executed:29vik-tan23`, `executed:49sem-geh94`, both verified in `executed/`).
- Verified `E-*`/`V-*` 1:1 bijection (`3/3`), runtime reachability of all `V-*` items by construction, absence of disguised human preconditions (`IPD-Q502`), and clean `aw ipd lint --phase author --agent` and `--phase review-finalize --agent` (`exit: 0`, `findings: 0`).
- Found `PR-001` (`HIGH`): `E-01`..`E-03` Expected outcomes, Mermaid diagram, and `V-01`..`V-03` Required evidence hardcoded collected test counts (`16`, `13`, `29`) as pass bars, violating `steps/r2-executability.md:67` (collected test counts are artifacts of test organization and must be re-derived at execution time). Fixed in place across all affected items (`D-1`).
- Found `PR-002` (`MEDIUM`): `V-03` item 2 required parallel pytest without `--durations=0` to show per-test durations under `2.0s` (only serial `--durations=0` prints per-test durations; parallel proves it via `conftest.py::pytest_terminal_summary`'s `0 unlisted slow tests`), and `V-03` item 4 assumed `aw suite` unconditionally emits a `Top 10 slowest core tests:` list (only emitted when wall time exceeds `30.0s` on a cache miss per `conftest.py:230-289`). Fixed in place.
- Found `PR-003` (`LOW`): `E-03` item 5 and `V-03` item 5 required `git show --stat` to list strictly the two test files without accounting for the plan file's own checklist/evidence updates when committed via `aw commit 87jaz-git48`. Fixed in place (`D-2`).
- Verified `## Approval and execution gate` includes human approval, declared `scope_paths` fence with `--scope-reason`/`--scope-ack`, honesty rule, path-scoped `aw commit 87jaz-git48` with never-push, and conditional runner vs standalone `aw ipd finalize 87jaz-git48` ownership.

### Step R3

- Checked (full form, `standard` tier):
  - Test isolation and ambient-git safety: replacing 12 raw `subprocess.run(["git", "init"], ...)` calls in `tests/test_index_write_agent_records.py` with `tests/support.py::clone_template_git_repo(..., with_commit=False)` strengthens isolation via `clean_git_env()` and `rev-parse --absolute-git-dir` verification, preventing ambient `GIT_DIR`/`GIT_WORK_TREE` leakage onto the real repo.
  - Fixture and leak hygiene: both test modules operate solely inside `tempfile.TemporaryDirectory()` fixtures (never touching live `.aw/records/`) and preserve zero home-path, fixture-root-path, and ANSI-escape assertions.
  - Commit containment: path-scoped `aw commit 87jaz-git48` with never-push.

### Step R4

- Checked: `tests/support.py::clone_template_git_repo` empty-tree invariant (`with_commit=False` creates only `.git/`, preserving `[p for p in repo.iterdir() if p.name != ".git"] == []`), `GUIDING_PRINCIPLES.md` P16 behavioral testing (zero source/AST checks), `IPD-Z603` sizing (`3` `E-*` items, `2` `scope_paths`, `standard`), `## Spec / documentation sync` truthfulness (`pyproject.toml` and `CONTRIBUTING.md` describe `pytest.mark.core` generically without listing test modules), and technical writing standard compliance including Mermaid diagram alignment.
- Found `PR-004` (`LOW`): `E-03` bundled five numbered steps into a single 153-word semicolon-chained sentence, violating Technical Writing Standard Requirement 2. Split into concise numbered sub-steps in place.

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in `42wer-vim37`, `37koj-qic33`, `80jiy-yox90` `OQ-02`, and `90kuc-tit99`), `## Deferred / out of scope` (carries `- Carrier: 90kuc-tit99`), and all four findings (`PR-001`..`PR-004`).
- All findings had `Overall:Low` remediation risk and were fixed in place. Zero open questions remain for the human. Recorded `D-1` and `D-2` (`Reversible: yes`) below and wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261210T120631Z-719907/02-87jaz-git48/attempt-1/outcomes/02-87jaz-git48.json`.

### Pass 2

- Re-read `.aw/records/plans/pending/20261210-metastoremiss-01-87jaz-git48-promote-index-agent-record-test-modules-into-the-core-test-t.ipd.md` in full after all revisions.
- Confirmed `PR-001` through `PR-004` are cleanly applied, zero hardcoded test-count bars remain in `Expected outcome`, Mermaid diagram, or `V-01`..`V-03`, zero em/en dashes exist in the plan, no `E-*`/`V-*` IDs, `scope_paths`, or `item_dependencies` changed, and `aw ipd lint --phase review-finalize --agent` passes clean (`exit: 0`, `findings: 0`).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 / Hardcoded collected test counts as V-item bars | `.aw/records/plans/pending/20261210-metastoremiss-01-87jaz-git48-promote-index-agent-record-test-modules-into-the-core-test-t.ipd.md:22,27,32,34,65,118,122,126`; `.aw/system/workflows/plan-review/steps/r2-executability.md:67` | `E-01`..`E-03` Expected outcomes, Mermaid diagram, and `V-01`..`V-03` Required evidence hardcoded collected test counts (`16`, `13`, `29`) as pass bars instead of demanding re-derivation at execution time, violating `steps/r2-executability.md:67`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-01`..`E-03`, Mermaid diagram, `## Proposed changes`, and `V-01`..`V-03` to require re-derivation against each module's own `--collect-only -q` count at execution time while preserving `16`/`13`/`29` at authoring HEAD `a907a1db0` as context (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R2 / `V-03` duration and top-10 observability | `.aw/records/plans/pending/20261210-metastoremiss-01-87jaz-git48-promote-index-agent-record-test-modules-into-the-core-test-t.ipd.md:32,126`; `conftest.py:230-289,309-344`; `pyproject.toml:32` | `V-03` item 2 required parallel pytest without `--durations=0` to show every individual test under `2.0s` (it proves this only via `0 unlisted slow tests`), and `V-03` item 4 required `aw suite` to show neither module in a top-10 slowest list even though `conftest.py:230-289` emits that list only on a `> 30s` advisory warning. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `E-03` and `V-03` so serial `--durations=0` proves per-test durations under `2.0s`, parallel proves `0 unlisted slow tests` via `conftest.py::pytest_terminal_summary`, and the `aw suite` top-10 check applies when emitted on a `> 30s` advisory warning. Recommendation strength: very strong. |
| PR-003 | LOW | IN-SCOPE | R2 / Commit stat wording for plan updates | `.aw/records/plans/pending/20261210-metastoremiss-01-87jaz-git48-promote-index-agent-record-test-modules-into-the-core-test-t.ipd.md:32,34,126` | `E-03` item 5 and `V-03` item 5 required `git show --stat` to list strictly the two test files, without accounting for the plan file itself when checklist checkmarks and `Observed evidence:` updates are committed via `aw commit 87jaz-git48`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `E-03` item 5 and `V-03` item 5 to list the two declared `scope_paths` plus the plan file if updated in the same commit (`D-2`). Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P / Technical writing standard Req 2 | `.aw/records/plans/pending/20261210-metastoremiss-01-87jaz-git48-promote-index-agent-record-test-modules-into-the-core-test-t.ipd.md:32` | `E-03` packed five verification and commit steps into one 153-word semicolon-chained sentence, violating Technical Writing Standard Requirement 2. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `E-03` into a short lead sentence and five concise numbered sub-steps while preserving all requirements and structure. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `V-01`..`V-03` verify complete module collection into `core` without violating `steps/r2-executability.md:67`'s ban on hardcoded collected test counts? | Compare each module's own `python3 -m pytest --collect-only -q <module>` count against bare `python3 -m pytest --collect-only -q` at execution time, keeping `16`/`13`/`29` at authoring HEAD `a907a1db0` as prose context. | Keep hardcoded `16`, `13`, `29` bars (rejected: directly violates `steps/r2-executability.md:67` and breaks falsely if any concurrent plan adds a test to either module). | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`; `87jaz-git48` `E-01`..`E-03` and `V-01`..`V-03`. | yes |
| D-2 | Should `V-03` item 5 allow this plan file in `git show --stat` alongside the two declared `scope_paths`? | Allow the two declared `scope_paths` plus this plan file if checklist/evidence updates are included in the same `aw commit 87jaz-git48`. | Demand strictly the two test files in `git show --stat` (rejected: creates an unnecessary failure if an executor commits plan checklist updates together with code via `aw commit 87jaz-git48`). | `87jaz-git48` `E-03` item 5 and `V-03` item 5. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`

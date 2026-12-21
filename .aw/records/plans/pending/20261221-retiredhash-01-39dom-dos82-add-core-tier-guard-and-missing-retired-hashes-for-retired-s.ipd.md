---
id: 39dom-dos82
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/39dom-dos82.jsonl; use `aw show 39dom-dos82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add core-tier guard and missing retired hashes for RETIRED_SCAFFOLD_README_HASHES

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the two omitted `5079765c0` template hashes (`walkthroughs` and `prompts`) to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`, and add a fast core-tier regression test module at `tests/test_retired_scaffold_readme_hashes.py` that verifies every key in `RETIRED_SCAFFOLD_README_HASHES` classifies its prior committed template revisions as `known-stale` and repairs them through `ensure_plans_readmes`, `ensure_docs_readmes`, and `ensure_prompts_readmes` while preserving user-owned README files (backlog `32xud-wab29`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Backfill the two omitted `RETIRED_SCAFFOLD_README_HASHES` entries

- [x] E-01 Add the two omitted `5079765c0` normalized template hashes to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` in sorted lexicographical order.
  1. In `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["walkthroughs"]`, add `"a63b15f46169c81fdbf25c2d9cdfa77d610a6930bfadc9bea0907ebeff7b422d"` (the `agent_workflows/manifest.py::hash_content` digest of commit `5079765c0:.aw/system/workflows/templates/agents-docs-walkthroughs-README.md`, which is the immediate previous committed revision superseded by commit `ee74541e2`).
  2. In `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["prompts"]`, add `"d6b0623ad483e581d6b56c684bdcc654530afbf7d02949f90cc2d18854a7aef2"` (the `agent_workflows/manifest.py::hash_content` digest of commit `5079765c0:.aw/system/workflows/templates/prompts-README.md`, which commit `ee74541e2` superseded without recording its retired hash).
  3. Keep both `frozenset` literals sorted lexicographically and leave all other constants and functions in `agent_workflows/engine.py` unchanged.
  - Depends on: none
  - Expected outcome: Every distinct prior committed revision across all 13 keys in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` classifies as `known-stale` under `agent_workflows/engine.py::classify_records_root_readme`.
  - Execution state: performed

### Task group 2: Author the fast core-tier retired scaffold README hash guard

- [x] E-02 Create `tests/test_retired_scaffold_readme_hashes.py` marked with module-level `pytestmark = pytest.mark.core` to enforce retired-hash coverage and in-process repair behavior for every key in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`.
  1. Define a module-level mapping table `SCAFFOLD_README_SPECS` covering all 13 keys in `RETIRED_SCAFFOLD_README_HASHES`, where each row carries `(key, template_name, aw_rel_path, why)`:
     - `("plans", "plans-README.md", ".aw/records/plans/README.md", ...)`
     - `("plans_pending", "plans-pending-README.md", ".aw/records/plans/pending/README.md", ...)`
     - `("plans_not_executed", "plans-not-executed-README.md", ".aw/records/plans/not-executed/README.md", ...)`
     - `("plans_reusable", "plans-reusable-README.md", ".aw/records/plans/reusable/README.md", ...)`
     - `("plans_superseded", "plans-superseded-README.md", ".aw/records/plans/superseded/README.md", ...)`
     - `("prompt_library", "agents-docs-prompts-README.md", ".aw/records/prompt-library/README.md", ...)`
     - `("walkthroughs", "agents-docs-walkthroughs-README.md", ".aw/records/walkthroughs/README.md", ...)`
     - `("prompts", "prompts-README.md", ".aw/records/prompts/README.md", ...)`
     - `("prompts_pending", "prompts-pending-README.md", ".aw/records/prompts/pending/README.md", ...)`
     - `("prompts_executed", "prompts-executed-README.md", ".aw/records/prompts/executed/README.md", ...)`
     - `("prompts_reusable", "prompts-reusable-README.md", ".aw/records/prompts/reusable/README.md", ...)`
     - `("prompts_not_executed", "prompts-not-executed-README.md", ".aw/records/prompts/not-executed/README.md", ...)`
     - `("prompts_superseded", "prompts-superseded-README.md", ".aw/records/prompts/superseded/README.md", ...)`
  2. Implement a fast history loader helper `_collect_prior_template_revisions(repo_root, specs, current_bytes_by_key)` that replaces per-template `git log --follow` loops with one `git rev-parse` preflight call and two batched git history calls (measured under 0.25 seconds total):
     - Run one `git -C <repo_root> rev-parse --is-inside-work-tree --is-shallow-repository` call (supporting both standard `.git` directories and linked worktree `.git` files) to confirm git availability and shallow-clone status.
     - Run one `git -C <repo_root> -c core.quotepath=false log --format=COMMIT %H --raw --no-renames --no-abbrev -- <paths>` over both `.aw/system/workflows/templates/<template_name>` and `.agents/workflows/templates/<template_name>` for all 13 templates to collect distinct non-zero blob Secure Hash Algorithm 1 (SHA-1) object identifiers per key in reverse-chronological order.
     - When the collected unique blob list is empty, return empty per-key lists without spawning `git cat-file`; otherwise fetch all unique blobs in one `git -C <repo_root> cat-file --batch` call and return, per key, all committed `(commit_sha, text)` pairs whose `agent_workflows/manifest.py::hash_content(text)` differs from the current shipped template hash.
  3. Obtain current shipped bytes via `engine.collect_scaffold_members(REPO_ROOT, SOURCE_WORKFLOWS, target_layout="aw")` (testing the real bytes delivered by `aw install` and avoiding any source-inspection or markdown `read_text` structure-pin patterns).
  4. Implement a shared audit helper `_find_unretired_template_revisions(repo_root, specs, current_bytes_by_key, retired_hashes_by_key)` that evaluates `engine.classify_records_root_readme(prior_text, current_text, retired_hashes_by_key[key])` for every prior distinct revision and accumulates every non-`known-stale` result into a structured failure list naming the key, template filename, commit SHA, missing normalized hash (`manifest.hash_content`), and the exact `RETIRED_SCAFFOLD_README_HASHES[key]` remediation action.
  5. Add four focused behavioral test methods in `unittest.TestCase`:
     - `test_key_and_scaffold_member_parity`: assert exact key equality between `SCAFFOLD_README_SPECS` and `engine.RETIRED_SCAFFOLD_README_HASHES`, assert every key's retired `frozenset` is non-empty, and assert `engine.collect_scaffold_members(REPO_ROOT, SOURCE_WORKFLOWS, target_layout="aw")` produces non-empty bytes at every row's `aw_rel_path` (using the accumulate pattern with `this row exists because: <why>`).
     - `test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale`: skip with an explicit reason only when git history is unavailable or the repository is a shallow clone missing prior template blobs; on a full clone, assert every one of the 13 keys has at least one distinct prior committed revision (preventing a vacuous pass) and assert `_find_unretired_template_revisions(...)` returns zero findings across all 13 keys (which detects both uncommitted working-tree template edits against `HEAD` and committed template updates against all earlier revisions). Do not forbid the current hash from appearing in `RETIRED_SCAFFOLD_README_HASHES[key]` so reverting a template remains valid.
     - `test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key`: skip with an explicit reason only if git history is unavailable or a shallow clone lacks prior template blobs; on a full clone, assert every one of the 13 keys has a prior revision. In a throwaway `tempfile.TemporaryDirectory`, plant each key's immediate previous committed template bytes at its `aw_rel_path`, construct `engine.InstallPlan(source_root=SOURCE_WORKFLOWS, repo_root=tmp, dry_run=False, backup=False, prune=False, no_color=True, yes=True)`, and call `engine.ensure_plans_readmes(plan, False, installed, skipped)`, `engine.ensure_docs_readmes(plan, False, installed, skipped)`, and `engine.ensure_prompts_readmes(plan, False, installed, skipped)`; assert via the accumulate pattern that all 13 paths record `f"{aw_rel_path} [overwrite]"` in `installed` and now match current shipped bytes. Repeat in a second temp directory with custom user text at all 13 paths and assert all 13 paths record `f"{aw_rel_path} [preserved]"` in `skipped` and retain the custom user bytes verbatim.
     - `test_guard_detects_missing_retired_hash_on_uncommitted_and_committed_template_edits`: initialize a throwaway git repository with `tests/support.init_repo`, commit a v1 template under `.aw/system/workflows/templates/plans-README.md`, mutate it in the working tree to v2 without recording v1's hash, load current bytes via `engine.collect_scaffold_members(tmp_repo, tmp_repo / ".aw" / "system" / "workflows", target_layout="aw")`, and assert `_find_unretired_template_revisions` reports the exact missing key, commit SHA, and normalized v1 hash; commit v2 and assert the guard still reports the same missing v1 hash; then supply v1's hash in `retired_hashes_by_key` and assert zero findings.
  - Depends on: E-01
  - Expected outcome: `tests/test_retired_scaffold_readme_hashes.py` runs in the bare core tier in under 1.0 second, proves key parity, full-history classification, in-process repair and no-clobber preservation across all 13 keys, and mutation sensitivity on both uncommitted and committed template edits.
  - Execution state: performed

### Task group 3: Validate core-tier selection, budget, P16 compliance, and commit

- [x] E-03 Run targeted pytest, core-tier collection verification, bare `python3 -m pytest`, `tests.tools.pinscan`, `aw check --agent`, and `aw sanitize --agent`, then commit both files path-scoped via `aw commit 39dom-dos82`.
  1. Run `python3 -m pytest -v tests/test_retired_scaffold_readme_hashes.py` and confirm every collected test passes with call durations well below the 2.0-second slow-test report threshold.
  2. Run `python3 -m pytest --collect-only -q` and confirm every test in `tests/test_retired_scaffold_readme_hashes.py` is collected by bare core-tier invocation.
  3. Run bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`) and confirm zero failures and compliance with the 30.00-second core-tier budget on qualifying hosts.
  4. Run `python3 -m tests.tools.pinscan --json` and confirm zero findings on `tests/test_retired_scaffold_readme_hashes.py`.
  5. Run `aw check --agent` and `aw sanitize --agent` and confirm both exit 0.
  6. Inspect `git diff --cached --name-only` and commit only `agent_workflows/engine.py` and `tests/test_retired_scaffold_readme_hashes.py` through `aw commit 39dom-dos82 -- agent_workflows/engine.py tests/test_retired_scaffold_readme_hashes.py`.
  - Depends on: E-01, E-02
  - Expected outcome: Targeted tests, bare core-tier pytest, `pinscan`, `aw check --agent`, and `aw sanitize --agent` all exit 0, and both scope-path files land in a path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_installer.py` carries module-level `pytestmark = pytest.mark.slow`. Because `pyproject.toml` sets `addopts = "-q -n auto --dist=worksteal -m 'not slow and not livecorpus'"`, adding `@pytest.mark.core` to a test inside `tests/test_installer.py` would still be deselected by `not slow`. A core-tier installer guard must therefore live in a separate fast module carrying `pytestmark = pytest.mark.core` (matching `CONTRIBUTING.md`, "Core-tier marker authoring").
- `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` contains 13 keys (`plans`, `plans_pending`, `plans_not_executed`, `plans_reusable`, `plans_superseded`, `prompt_library`, `walkthroughs`, `prompts`, `prompts_pending`, `prompts_executed`, `prompts_reusable`, `prompts_not_executed`, `prompts_superseded`). Each key maps to one template under `.aw/system/workflows/templates/` (historically `.agents/workflows/templates/` before commit `f296f6f40`) and one destination in `agent_workflows/engine.py::collect_scaffold_members` (`target_layout="aw"`), repaired by `ensure_plans_readmes`, `ensure_docs_readmes`, and `ensure_prompts_readmes` via `_repair_or_skip_existing_readme` and `classify_records_root_readme`.
- `agent_workflows/engine.py::classify_records_root_readme` hashes text via `agent_workflows/manifest.py::hash_content`, returning `current` when `actual_hash == expected_hash`, `known-stale` when `actual_hash in retired_hashes`, and `user-owned` otherwise. Because `current` is checked first, reverting a template to an earlier shipped version remains safe even when that hash stays in `retired_hashes`.
- `.github/workflows/tests.yml` checks out the repository with `fetch-depth: 0` across all test jobs, so full template git history is available in Continuous Integration (CI) and local developer checkouts.
- `conftest.py::pytest_terminal_summary` warns on any test exceeding `2.0s` that is not in `tests/slow_allowlist.txt`, and `conftest.py::pytest_sessionfinish` enforces a `30.00s` core-tier wall-time budget on unloaded hosts with 12 or more CPUs. Running 13 separate `git log --follow` calls was measured at `1.40s`, whereas one batched `git log --format=COMMIT %H --raw --no-renames --no-abbrev` plus one `git cat-file --batch` call across all 13 templates was measured at `0.23s`.
- Behavioral testing and P16 conventions (`GUIDING_PRINCIPLES.md` P16, `tests/tools/pinscan.py`): tests must exercise production behavior without inspecting production source files (`inspect`, `ast`, or `read_text` on `agent_workflows/`), must avoid matching `pinscan.py`'s `md_doc_prose` rule (combining a `.md` literal and `read_text` on the same line), must use the accumulate pattern with a trailing `why` column for table-driven assertions, and must never pass vacuously when a git precondition is missing.
- `tests/support.py` exports `REPO_ROOT`, `SOURCE_WORKFLOWS`, and `init_repo`. Linked git worktrees (such as runner lanes under `.aw/worktrees/`) have a `.git` file rather than a `.git` directory, so git detection must use `git rev-parse --is-inside-work-tree`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `tests/test_installer.py` (`pytestmark = pytest.mark.slow` and `AwGitignoreSystemUnignoreTests.test_retired_plans_readme_repaired_while_user_readme_preserved`) and `pyproject.toml` (`addopts`) | The only existing retired-hash repair test lives in `tests/test_installer.py` (deselected in bare core-tier runs because of `pytest.mark.slow`), checks only `plans-README.md`, and skips silently when `retired_bytes is None`. |
| F-02 | Empirical probe of `git log --follow` across all 13 keys in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` at HEAD `65f27a527` | Two historical hashes from commit `5079765c0` (superseded by commit `ee74541e2`) are missing from `RETIRED_SCAFFOLD_README_HASHES` on `main`: `walkthroughs` is missing its immediate previous committed revision hash `a63b15f46169c81fdbf25c2d9cdfa77d610a6930bfadc9bea0907ebeff7b422d`, and `prompts` is missing its `5079765c0` revision hash `d6b0623ad483e581d6b56c684bdcc654530afbf7d02949f90cc2d18854a7aef2`. All other 11 keys have 100% of historical commits accounted for. |
| F-03 | Benchmark of batched `git log --format=COMMIT %H --raw --no-renames --no-abbrev` + `git cat-file --batch` vs 13 per-file `git log --follow` subprocesses | Batched history loading across both `.aw/system/workflows/templates/` and `.agents/workflows/templates/` runs in `0.23s` (versus `1.40s` for 13 `git log --follow` calls) and recovers every historical path for all 13 templates with zero omissions. |
| F-04 | Empirical probe of sibling top-level constants in `agent_workflows/engine.py` | `RETIRED_RECORDS_ROOT_README_HASHES` and `RETIRED_SPECS_README_HASHES` account for all historical commits; `RETIRED_RESEARCH_README_HASHES` (outside `RETIRED_SCAFFOLD_README_HASHES`) is missing two hashes (`f3dc0c407c8852af4e0abc6f4f936c66d82b802e762e80131d9cffa13cb8c377` from `5079765c0` and `8fe74769b9d4e48aafc8736039111fd64619c7c9eb5ac3d6167da30288e0a0cb` from `1ddfb7f91`). |

## Proposed changes (ordered, validatable)

1. `E-01`: Add the two omitted `5079765c0` hashes (`walkthroughs` and `prompts`) to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`.
2. `E-02`: Add `tests/test_retired_scaffold_readme_hashes.py` (`pytestmark = pytest.mark.core`) verifying key parity, `collect_scaffold_members` delivery, full-history `known-stale` classification for all 13 keys via batched git history loading, in-process repair and user-preservation through `ensure_plans_readmes`/`ensure_docs_readmes`/`ensure_prompts_readmes`, and mutation sensitivity on a throwaway git repository.
3. `E-03`: Run targeted pytest, core-tier collection verification, bare `python3 -m pytest`, `tests.tools.pinscan`, `aw check --agent`, and `aw sanitize --agent`, then commit both files path-scoped via `aw commit 39dom-dos82`.

### Core-tier guard and README repair classification flow

```mermaid
flowchart TD
    A["Load current bytes via engine.collect_scaffold_members (target_layout=aw)"] --> B["Verify exact key parity with RETIRED_SCAFFOLD_README_HASHES"]
    B --> C{"Git work tree available? (rev-parse)"}
    C -->|No| D["Skip with explicit git-unavailable reason"]
    C -->|Yes| E["Run batched git log --raw and git cat-file --batch"]
    E --> F["Filter out blobs whose manifest.hash_content matches current"]
    F --> G{"At least one prior distinct blob for key?"}
    G -->|No and shallow clone| H["Skip with explicit shallow-clone reason"]
    G -->|No and full clone| I["Fail test (prevent vacuous pass)"]
    G -->|Yes| J["Call engine.classify_records_root_readme(prior_text, current_text, retired_hashes)"]
    J --> K{"Classification verdict?"}
    K -->|known-stale| L["Pass key and verify in-process ensure_*_readmes repair + custom preservation"]
    K -->|user-owned| M["Accumulate failure naming key, template, commit SHA, and missing hash"]
```

## Deferred / out of scope (with reason)

- Guarding or backfilling the sibling top-level constants `RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, and `RETIRED_COMMS_README_HASHES` (including the two missing historical hashes observed in `RETIRED_RESEARCH_README_HASHES`, F-04): backlog `32xud-wab29` specifically scopes this work to `RETIRED_SCAFFOLD_README_HASHES`. Those sibling constants are handed off to open backlog item `69vah-qum94` rather than expanding scope here.
  - Carrier: 69vah-qum94
- Refactoring `tests/test_installer.py::AwGitignoreSystemUnignoreTests::test_retired_plans_readme_repaired_while_user_readme_preserved`: that thorough-tier test exercises full installer subprocess execution and remains valuable in `make test-all`.
  - Carrier-Declined: Deliberate non-goal; the existing thorough-tier subprocess test in `tests/test_installer.py` remains valuable under `make test-all` and requires no refactor or follow-up work.

## Scope check

- Over-scope: none. Only `agent_workflows/engine.py` (two omitted `5079765c0` hashes inside `RETIRED_SCAFFOLD_README_HASHES` required for the guard to pass on `main`) and the new core-tier test file `tests/test_retired_scaffold_readme_hashes.py` are modified.
- Under-scope: none. Every key in `RETIRED_SCAFFOLD_README_HASHES` is checked for key parity, shipped scaffold delivery, full committed history (which strictly covers both uncommitted working-tree edits against `HEAD` and committed updates against previous revisions), in-process repair via all three `ensure_*_readmes` functions, user-owned preservation, and mutation sensitivity.

## Required tests / validation

- Targeted test suite: `python3 -m pytest -v tests/test_retired_scaffold_readme_hashes.py` (`V-01`, `V-02`, `V-03`).
- Core-tier collection check: `python3 -m pytest --collect-only -q` (`V-03`).
- Full core-tier test suite and budget gate: bare `python3 -m pytest` (`V-03`).
- Structure-pin scan: `python3 -m tests.tools.pinscan --json` (`V-03`).
- Repository checks: `aw check --agent` and `aw sanitize --agent` (`V-03`).

## Spec / documentation sync

- N/A: this plan backfills two omitted retired hashes in `RETIRED_SCAFFOLD_README_HASHES` and adds a core-tier regression test module; it introduces no Command-Line Interface (CLI), schema, configuration, or user-facing documentation change.

## Open questions

### OQ-01: Should this plan backfill the two missing `5079765c0` hashes inside `RETIRED_SCAFFOLD_README_HASHES` (`walkthroughs` and `prompts`), and should sibling top-level `RETIRED_*_README_HASHES` constants stay out of scope?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence (F-02, F-04). First, `RETIRED_SCAFFOLD_README_HASHES["walkthroughs"]` is missing the immediate previous committed revision of `.aw/system/workflows/templates/agents-docs-walkthroughs-README.md` (`5079765c0`), so the guard requested by `32xud-wab29` cannot pass on `main` without backfilling it; `RETIRED_SCAFFOLD_README_HASHES["prompts"]` is missing only one additional historical revision (`5079765c0`), and adding both completes the closed census for all 13 keys in `RETIRED_SCAFFOLD_README_HASHES`. Second, sibling top-level constants (`RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, `RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_COMMS_README_HASHES`) are outside `RETIRED_SCAFFOLD_README_HASHES` and backlog `32xud-wab29`, so they are documented in `Deferred / out of scope` rather than folded into this plan.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/engine.py` showing `"a63b15f46169c81fdbf25c2d9cdfa77d610a6930bfadc9bea0907ebeff7b422d"` added in lexicographical order under `RETIRED_SCAFFOLD_README_HASHES["walkthroughs"]` and `"d6b0623ad483e581d6b56c684bdcc654530afbf7d02949f90cc2d18854a7aef2"` added in lexicographical order under `RETIRED_SCAFFOLD_README_HASHES["prompts"]`, with no unrelated edits to `agent_workflows/engine.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/engine.py b/agent_workflows/engine.py
    index 35a4adaa9..1b6e9b363 100755
    --- a/agent_workflows/engine.py
    +++ b/agent_workflows/engine.py
    @@ -4923,6 +4923,7 @@ RETIRED_SCAFFOLD_README_HASHES: dict[str, frozenset[str]] = {
                 "0083bd3037d4e67933f823cd5d050df5d556e73c5a14c784eb7386c448f21337",
                 "6d8974735c40caddd740d07aae198f7e87bb48968009e785f4d8af6c0cfe066c",
                 "89f46473b8d10ac2c61ab918e5c37393ca9df59dbb18e18fb0cec74c0985c591",
    +            "a63b15f46169c81fdbf25c2d9cdfa77d610a6930bfadc9bea0907ebeff7b422d",
                 "a8c3965ba2807acf9f2e2ceccc476fbd73931e76a2c6c3f0f7c93b9289e74d49",
                 "bdb3dab0bf77113ce4bfa7870bd2f3fd7a235c4fca5b002d85cc21ce12ab04f6",
             }
    @@ -4937,6 +4938,7 @@ RETIRED_SCAFFOLD_README_HASHES: dict[str, frozenset[str]] = {
                 "8179dcf16ff92e9e35b7e7a11257d791c783e4e794af8160138ec73c2f036236",
                 "84eff6046c4a1e5947ac57de0479bc9e8e56a7b26f6ed6e84494c8e081d11bf2",
                 "888125ad359ec437b6344070ecd87a8f6328e353520e870acdacfeb54c76b3bb",
    +            "d6b0623ad483e581d6b56c684bdcc654530afbf7d02949f90cc2d18854a7aef2",
                 "f138648f1973fa216da0385d12238bbc3700cfa148544aa3a00a3559ed4b32b5",
             }
         ),
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste (a) verbose pytest output from `python3 -m pytest -v --durations=0 tests/test_retired_scaffold_readme_hashes.py` confirming every test collected at execution time passes with zero skips and duration well under 2.0 seconds, pinning key and scaffold-member parity, full-history `known-stale` classification for all 13 keys, in-process `ensure_*_readmes` repair plus custom-text preservation, and mutation sensitivity on uncommitted and committed template edits (non-binding method pointers: `test_key_and_scaffold_member_parity`, `test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale`, `test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key`, and `test_guard_detects_missing_retired_hash_on_uncommitted_and_committed_template_edits`), and (b) `git diff --stat -- tests/test_retired_scaffold_readme_hashes.py`.
  - Observed evidence:
    - (a) `python3 -m pytest -v --durations=0 tests/test_retired_scaffold_readme_hashes.py` (exit 0):
      ```text
      6 workers [4 items]
      ....                                                                     [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== slowest durations ===============================
      0.14s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key
      0.13s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale
      0.05s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_guard_detects_missing_retired_hash_on_uncommitted_and_committed_template_edits
      0.03s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale
      0.02s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_key_and_scaffold_member_parity
      0.02s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key
      0.02s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_guard_detects_missing_retired_hash_on_uncommitted_and_committed_template_edits

      (5 durations < 0.005s hidden.  Use -vv to show these durations.)
      ============================== 4 passed in 1.75s ===============================
      ```
    - (b) `git diff cf908b071..5aa3c2523 --stat -- tests/test_retired_scaffold_readme_hashes.py`:
      ```text
       tests/test_retired_scaffold_readme_hashes.py | 703 +++++++++++++++++++++++++++
       1 file changed, 703 insertions(+)
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste (a) matching lines from `python3 -m pytest --collect-only -q` confirming every test collected in `tests/test_retired_scaffold_readme_hashes.py` at execution time is included under bare core-tier invocation, (b) summary line and slow-tests report section from bare `python3 -m pytest` confirming 0 failures, 0 unlisted slow tests, and budget compliance, (c) output of `python3 -m tests.tools.pinscan --json` filtered to `tests/test_retired_scaffold_readme_hashes.py` showing zero candidates, (d) exit-0 output of `aw check --agent` and `aw sanitize --agent`, and (e) `git diff --cached --name-only` recorded immediately before `aw commit 39dom-dos82`.
  - Observed evidence:
    - (a) `python3 -m pytest --collect-only -q | grep "test_retired_scaffold_readme_hashes"` (exit 0): `tests/test_retired_scaffold_readme_hashes.py: 4`
    - (b) Bare `python3 -m pytest` (exit 0):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3747 passed, 1 skipped, 7 warnings in 23.58s
      ```
    - (c) `python3 -m tests.tools.pinscan --json` filtered to `tests/test_retired_scaffold_readme_hashes.py` (exit 0):
      ```json
      {
        "file": "tests/test_retired_scaffold_readme_hashes.py",
        "candidate_count": 0,
        "candidates": []
      }
      ```
    - (d) `aw check --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":55,"findings_by_severity":{"error":0,"warning":0,"info":55},"evidence":["inventory","rules"],...,"next":"aw ipd board"}` (0 errors, 0 warnings; zero findings reference `39dom-dos82`, `agent_workflows/engine.py`, or `tests/test_retired_scaffold_readme_hashes.py`). `aw sanitize --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12464,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - (e) `git diff --cached --name-only` recorded immediately before `aw commit 39dom-dos82`: empty (0 pre-staged paths). `aw commit 39dom-dos82` committed exact 2 scope paths (`agent_workflows/engine.py`, `tests/test_retired_scaffold_readme_hashes.py`) as commit `5aa3c252353d162030d6d2f0bfcaf38c0b7710e8`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 39dom-dos82`): `agent_workflows/engine.py` and `tests/test_retired_scaffold_readme_hashes.py`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking (`OQ-01` is resolved from repository evidence).
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test or check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 39dom-dos82 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-03`, record all `V-01` through `V-03` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 39dom-dos82 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

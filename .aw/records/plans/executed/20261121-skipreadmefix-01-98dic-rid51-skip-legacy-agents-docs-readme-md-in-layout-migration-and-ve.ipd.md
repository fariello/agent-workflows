---
id: 98dic-rid51
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98dic-rid51.jsonl; use `aw show 98dic-rid51`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Skip legacy .agents/docs/README.md in layout migration and verify aw install --to-aw attention validity

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `90gip-yat40` (`work_kind: bug`, `priority: high`, `blocks_release: next`) reports that running `aw install --to-aw` on a legacy `.agents/` repository containing `workflow-artifacts/` and `.agents/docs/README.md` (`pubrun`, commit `3f01e99f`) breaks `aw attention` with `attention.uninventoried-tree` contract violations (`VIEW INVALID`). Two causes combine: (1) `agent_workflows/layout_inventory.py::classify_item` classified `label == "workflow-artifacts"` as `records` instead of `.aw/workflow-artifacts/` (resolved by executed dependency `54ges-fiq48`, graduated from backlog `41siy-haq11`, code commit `f4792a7e4`); and (2) `agent_workflows/layout_inventory.py::classify_item` classifies `.agents/docs/README.md` (and intermediate `.agents/records/docs/README.md`) as `records` with `disposition: "migrate"`, and `_flatten_records_subpath` rewrites only the five doc-family subdirectories (`docs/prompts/`, `docs/research/`, `docs/specs/`, `docs/walkthroughs/`, `docs/roadmaps/`), so `build_migration_map` routes `docs/README.md` into an uninventoried `.aw/records/docs/README.md` directory that fails `agent_workflows/attention.py::scan`.

## Scope

IN: (1) update `agent_workflows/layout_inventory.py::classify_item` to classify `agents:docs/README.md` and `agents:records/docs/README.md` with `ownership: "doc"`, `lifecycle_class: "doc"`, `expected_destination_class: "doc"`, `disposition: "regenerate"`, and `destination_relpath_override: "records/README.md"` (matching `.agents/README.md`'s existing `regenerate` pattern), and update `agent_workflows/layout_inventory.py::build_migration_map` so `disposition == "regenerate"` entries do not trigger cross-item `destination-collision` errors; (2) add fast behavioral tests in `tests/test_layout_inventory.py` covering `classify_item`, `build_migration_map` coexistence with `.agents/README.md` and doc-family subtrees, `MigrationManager.execute_migration` across `remove` (tracked unmodified vs. locally modified/untracked), `defer`, and `keep` leftover dispositions, and `MigrationManager.project_stage_one_to_scratch`; and (3) add an end-to-end `@pytest.mark.slow` behavioral test in `tests/test_layout_migration.py` (registered in `tests/slow_allowlist.txt`) driving `aw install --to-aw --yes` on a legacy repository containing both `workflow-artifacts/assess-bugs/...` and `.agents/docs/README.md` and asserting that `aw attention --check` exits `0` with zero `attention.uninventoried-tree` findings. OUT: duplicating the `workflow-artifacts/` classification and untracked-relocation implementation owned by dependency `54ges-fiq48`, editing `agent_workflows/layout_migration.py`, altering `agent_workflows/attention.py` or `agent_workflows/attention_contract.py`, or dropping arbitrary user-authored files other than `README.md` placed directly under `.agents/docs/`.

## Goal

Prevent layout migration (`aw install --to-aw`, `aw migrate-layout`, and embedded stage one of `aw migrate metadata`) from creating an uninventoried `.aw/records/docs/` directory from legacy `.agents/docs/README.md` (and intermediate `.agents/records/docs/README.md`), and verify end-to-end after dependency `54ges-fiq48` that `aw install --to-aw` on a legacy repository containing both `workflow-artifacts/assess-bugs/...` and `.agents/docs/README.md` leaves `aw attention --check` valid with zero `attention.uninventoried-tree` findings. This does NOT cover every file under `.agents/docs/`: any other file directly under it (for example a user's `.agents/docs/notes.md`) still maps to `.aw/records/docs/` and still makes the attention view invalid. See the Deferred section.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Classify legacy `.agents/docs/README.md` for regeneration in `layout_inventory.py`

- [x] E-01 Update `agent_workflows/layout_inventory.py::classify_item` and `agent_workflows/layout_inventory.py::build_migration_map` so legacy `.agents/docs/README.md` (and intermediate `.agents/records/docs/README.md`) is never migrated into `.aw/records/docs/`:
  1. In `classify_item` inside the `if label == "agents":` block, placed BEFORE `if first in _AGENTS_RECORD_SUBDIRS:` and `if first == "records":`, add an explicit branch matching `posix in {"docs/README.md", "records/docs/README.md"}` that returns `{"ownership": "doc", "lifecycle_class": "doc", "expected_destination_class": "doc", "disposition": "regenerate", "destination_relpath_override": "records/README.md"}`. Add a brief comment explaining that doc-family subtrees flatten directly under `.aw/records/` (`spec 20260817-35goj-giy58-01` Order 07), `.aw/records/README.md` replaces this overview (`engine.collect_scaffold_members` emits no `docs/README.md` in canonical `.aw/` layout), and `MigrationManager._handle_leftovers` removes an unmodified tracked copy under `remove` while preserving locally modified or untracked copies in place.
  2. In `build_migration_map`, change the collision-tracking guard from `if not preserve_in_place:` to `if not preserve_in_place and item.get("disposition") != "regenerate":` so multiple `regenerate` entries (which `MigrationManager` never moves or copies) cannot trigger a false `destination-collision` error when both `.agents/docs/README.md` and `.agents/records/docs/README.md` exist with differing bytes. Keep `destination-collision` detection unchanged for all `migrate` and relocated `preserve` entries.
  3. Leave `_AGENTS_RECORD_SUBDIRS`, `_RECORDS_SUBPATH_REWRITES`, `_flatten_records_subpath`, `.agents/docs/{specs,research,walkthroughs,prompts,roadmaps}/...` routing, and the `workflow-artifacts` classification added by dependency `54ges-fiq48` unchanged.
  - Depends on: none
  - Expected outcome: `classify_item("agents", "docs/README.md")` and `classify_item("agents", "records/docs/README.md")` return `disposition == "regenerate"` and `expected_destination_class == "doc"`; `build_migration_map` emits no `records/docs/README.md` mapping and no false `destination-collision` when `.agents/README.md`, `.agents/docs/README.md`, and `.agents/records/docs/README.md` coexist; flattened doc-family subtrees still map directly under `records/{specs,research,walkthroughs,prompt-library,roadmaps}/`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests

- [x] E-02 In `tests/test_layout_inventory.py`, add fast (< 2s per test) behavioral tests (using zero `inspect`, `ast`, or source-regex checks against production code) covering `.agents/docs/README.md` classification, migration, leftover handling, and scratch projection:
  1. Direct classification and mapping test: assert `layout_inventory.classify_item("agents", "docs/README.md")` and `layout_inventory.classify_item("agents", "records/docs/README.md")` return `{"ownership": "doc", "lifecycle_class": "doc", "expected_destination_class": "doc", "disposition": "regenerate", "destination_relpath_override": "records/README.md"}`. Build a legacy repository containing `.agents/README.md`, `.agents/docs/README.md`, `.agents/records/docs/README.md` (with distinct bytes), and `.agents/docs/{specs,research,walkthroughs,prompts,roadmaps}/README.md`; run `inventory` and `build_migration_map` and assert `valid is True`, zero `destination-collision` errors, all five doc-family subtrees map to `records/{specs,research,walkthroughs,prompt-library,roadmaps}/README.md`, and zero FILE items (`kind == "file"`) map to `records/docs/...`. Do not assert zero items of every kind: the `agents:docs` and `agents:records/docs` DIRECTORY entries still map to `records/docs` with `disposition: "migrate"`. That is harmless, because `MigrationManager` never moves directory entries and never creates their destination, and a review-time probe confirmed it.
  2. Standalone `MigrationManager.execute_migration` and `project_stage_one_to_scratch` test covering four cases:
     - `leftover_disposition="remove"` with clean tracked `.agents/docs/README.md` and `.agents/docs/specs/README.md`: `.aw/records/docs/` does not exist, `.aw/records/specs/README.md` exists byte-identically, `.agents/docs/README.md` is absent from disk, recorded in `leftover_disposition["removed"]` and `mgr.commit_paths()`, backed up in `leftover_disposition["backup"]`, `.agents/docs/` is pruned, and `attention.scan(repo)` produces `valid: True` with zero `attention.uninventoried-tree` findings.
     - `leftover_disposition="remove"` with locally modified (or untracked) `.agents/docs/README.md`: `.aw/records/docs/` does not exist, `.agents/docs/README.md` stays in place with its exact modified bytes and appears in `leftover_disposition["preserved"]`, and `attention.scan(repo)` still produces `valid: True` with zero `attention.uninventoried-tree` findings.
     - `leftover_disposition="defer"` and `leftover_disposition="keep"`: `.aw/records/docs/` does not exist and `.agents/docs/README.md` remains intact in place.
     - `plan_embedded_stage_one` plus `project_stage_one_to_scratch`: `scratch/.aw/records/docs/` does not exist while `scratch/.aw/records/specs/README.md` is projected byte-identically.
  - Depends on: E-01
  - Expected outcome: All existing and new fast tests in `tests/test_layout_inventory.py` pass with `0 unlisted slow tests`.
  - Execution state: performed

- [x] E-03 In `tests/test_layout_migration.py`, add an end-to-end `@pytest.mark.slow` behavioral test `test_install_to_aw_workflow_artifacts_and_docs_readme_attention_valid` (using zero `inspect`, `ast`, or source-regex checks against production code) and register its node ID in `tests/slow_allowlist.txt`:
  1. Seed a temporary legacy 1.2.1 Git repository (with `AW_HOME` isolated to a temporary directory) containing tracked `.agents/workflows/{VERSION,index.md}`, `.agents/README.md`, `.agents/docs/README.md`, `.agents/docs/{specs,research,walkthroughs,prompts}/README.md`, `.agents/plans/README.md`, `workflow-artifacts/README.md`, `workflow-artifacts/assess-bugs/20260726-115243/report.md`, and `workflow-artifacts/advise-architect/20260727-100000/notes.md` committed cleanly on `main`.
  2. Run the Command-Line Interface (CLI) entry point `agent_workflows/cli.py::main(["install", str(repo), "--to-aw", "--yes"])` with stdout and stderr captured via `contextlib.redirect_stdout` and `contextlib.redirect_stderr`.
  3. Assert exit code `0`, `.aw/workflow-artifacts/assess-bugs/20260726-115243/report.md` and `.aw/workflow-artifacts/advise-architect/20260727-100000/notes.md` exist with original bytes, repo-root `workflow-artifacts/` does not exist, `git ls-files -- .aw/workflow-artifacts workflow-artifacts` is empty, `git check-ignore -v .aw/workflow-artifacts/assess-bugs/20260726-115243/report.md` exits `0` attributed to `.aw/.gitignore`, none of `.aw/records/docs`, `.aw/records/assess-bugs`, or `.aw/records/advise-architect` exists, `.agents/docs` does not exist, `.aw/records/README.md` and `.aw/records/{specs,research,walkthroughs,prompt-library}/README.md` exist, `json.loads(attention.render_json(*attention.scan(repo), repo_root=repo))` reports `valid: True` with zero `attention.uninventoried-tree` findings, and `cli.main(["attention", "--check", "--dir", str(repo)])` exits `0`.
  4. Register the new `@pytest.mark.slow` test node ID in `tests/slow_allowlist.txt` (tab-separated, reason `Full repo install/uninstall filesystem fixture tree lifecycle`) so the slow-test gate reports `0 unlisted slow tests`.
  - Depends on: E-01
  - Expected outcome: The end-to-end `aw install --to-aw --yes` test passes, proves all three acceptance criteria of backlog `90gip-yat40` against the combined `54ges-fiq48` + `98dic-rid51` implementation, and reports `0 unlisted slow tests`.
  - Execution state: performed

### Task group 3: Validate repository gates and commit

- [x] E-04 BEFORE the first edit of `E-01`, record a baseline: run `aw check all --agent` and keep its `diagnostics` list. After the final edit, run:
  1. the new end-to-end test: `python3 -m pytest -o addopts="" tests/test_layout_migration.py -k "to_aw_workflow_artifacts_and_docs_readme" -v`;
  2. the touched and neighboring modules with slow tests INCLUDED: `python3 -m pytest -o addopts="" tests/test_layout_inventory.py tests/test_awphysical_tools.py tests/test_layout_migration.py tests/test_m0001_layout_stage.py tests/test_cli.py`. Pass `-o addopts=""` because `tests/test_cli.py` sets `pytestmark = pytest.mark.slow`, so under the default `addopts` every one of its tests, including the sibling `Order15CliTests::test_install_legacy_repo_to_aw_flag`, is deselected;
  3. type-check the modified production module: `python3 -m mypy agent_workflows/layout_inventory.py`;
  4. bare `python3 -m pytest` (core tier);
  5. `aw check all --agent`, and compare its `diagnostics` with the baseline;
  6. `aw sanitize --agent`.

  Then commit only the modified `scope_paths` files (listed by `aw show 98dic-rid51`) through `aw commit 98dic-rid51 -- agent_workflows/layout_inventory.py tests/test_layout_inventory.py tests/test_layout_migration.py tests/slow_allowlist.txt`. Do NOT gate on `make test-all` or on `aw check all` exiting 0: `aw check all` has unrelated repository-wide error diagnostics at review HEAD (none at a `scope_paths` file or at `98dic-rid51`), and a thorough-tier `make test-all` run belongs to the release gate rather than to this plan.
  - Depends on: E-02, E-03
  - Expected outcome: commands 1 and 2 report zero failures and `0 unlisted slow tests`; command 3 reports zero mypy errors; command 4 passes; command 5 has no error- or warning-severity diagnostic that is absent from the baseline and located at a `scope_paths` file or at this plan; command 6 returns `"outcome":"clean"`; and the path-scoped `aw commit 98dic-rid51` succeeds.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/layout_inventory.py::classify_item` already classifies `.agents/README.md` (`posix == "README.md"`) as `{"ownership": "doc", "lifecycle_class": "doc", "expected_destination_class": "doc", "disposition": "regenerate", "destination_relpath_override": "README.md"}`.
- `agent_workflows/layout_migration.py::MigrationManager` already handles `disposition == "regenerate"` cleanly across every path with zero changes needed: `execute_migration`, `apply_embedded_stage_one`, `project_stage_one_to_scratch`, and `_summarize_planned_groups` all skip entries whose `disposition` is not in `("migrate", "preserve")`; `_handle_leftovers` backs up and removes unmodified tracked legacy leftovers under `remove` (via `_is_removable_leftover`), preserves locally modified or untracked copies in place, preserves all leftovers under `keep` and `defer`, and prunes emptied `.agents/` directories bottom-up; and `commit_paths` automatically includes paths removed by `_handle_leftovers`.
- `agent_workflows/engine.py::collect_scaffold_members` writes `.agents/docs/README.md` (from `agents-docs-README.md`) only when `layout == "legacy"`, emits `targets = []` for `docs/README.md` when `layout == "aw"`, and writes `.aw/records/README.md` (from `agents-README.md`) in `ensure_plans_readmes` as the canonical records-root overview.
- `agent_workflows/layout_inventory.py::_RECORDS_SUBPATH_REWRITES` and `_flatten_records_subpath` flatten the five doc-family subtrees (`docs/prompts/` -> `prompt-library/`, `docs/research/` -> `research/`, `docs/specs/` -> `specs/`, `docs/walkthroughs/` -> `walkthroughs/`, `docs/roadmaps/` -> `roadmaps/`). Any unrewritten file under `docs/` falls through to `records/docs/<file>`.
- Implementation Plan Document (IPD) `54ges-fiq48` (`blocks_release: next`, `from_backlog: 41siy-haq11`) owned reclassifying `label == "workflow-artifacts"` in `agent_workflows/layout_inventory.py` and moving it untracked into `.aw/workflow-artifacts/` in `agent_workflows/layout_migration.py`. Declaring `item_dependencies: [executed:54ges-fiq48]` in `98dic-rid51`'s metadata log (`.aw/records/meta/98dic-rid51.jsonl`, inspected via `aw show 98dic-rid51`) orders `54ges-fiq48` before `98dic-rid51` and avoids duplicate edits or merge conflicts on `workflow-artifacts/`. At review HEAD, `54ges-fiq48` is already in `.aw/records/plans/executed/` (code commit `f4792a7e4`), so this dependency is satisfied, and `layout_inventory.classify_item` already returns `expected_destination_class: "workflow-artifacts"` for that label.
- Full-install tests invoking `cli.main(["install", str(repo), "--to-aw", "--yes"])` sit near the 2.0-second threshold enforced by `tests/test_slow_report.py` (a review-time scratch probe of the E-03 fixture took 1.37 s wall serially, including the attention scan, and xdist load adds time), so sibling tests (`tests/test_cli.py::Order15CliTests::test_install_legacy_repo_to_aw_flag`) carry `@pytest.mark.slow` and an allowlist row in `tests/slow_allowlist.txt`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | Direct reproduction running `agent_workflows/cli.py::main(["install", str(repo), "--to-aw", "--yes"])` on a temporary legacy 1.2.1 Git repository carrying `.agents/README.md`, `.agents/docs/README.md`, `.agents/docs/{specs,research,walkthroughs,prompts}/README.md`, and `workflow-artifacts/{README.md,assess-bugs/20260726-115243/report.md,advise-architect/20260727-100000/notes.md}` | After exit `0`, `attention.scan(repo)` reported `valid: False` with three `attention.uninventoried-tree` violations: `.aw/records/advise-architect`, `.aw/records/assess-bugs`, and `.aw/records/docs` (containing `.aw/records/docs/README.md`). |
| F-02 | `agent_workflows/layout_inventory.py::classify_item`, `_AGENTS_RECORD_SUBDIRS`, `_RECORDS_SUBPATH_REWRITES`, `_flatten_records_subpath`, and `build_migration_map` | `"docs"` is in `_AGENTS_RECORD_SUBDIRS`, so `classify_item("agents", "docs/README.md")` returns `expected_destination_class: "records"`, `disposition: "migrate"`. Because `_flatten_records_subpath("docs/README.md")` matches none of the five subtree prefixes, `build_migration_map` emits `records/docs/README.md`. The same fall-through affects intermediate `agents:records/docs/README.md`. In addition, `build_migration_map` currently checks `dest_seen` for `disposition == "regenerate"` entries, so two `regenerate` entries sharing one `destination_relpath_override` with differing hashes would falsely raise `destination-collision`. |
| F-03 | `.aw/records/plans/executed/20261121-layoutinvfix-01-54ges-fiq48-route-legacy-workflow-artifacts-to-aw-workflow-artifacts-in.ipd.md` (authored against the `pending/` copy; executed since, code commit `f4792a7e4`) | Plan `54ges-fiq48` (`status: executed`, `blocks_release: next`, no item dependencies) fixes the `workflow-artifacts/` defect across `agent_workflows/layout_inventory.py` and `agent_workflows/layout_migration.py` (including untracked relocation into `.aw/workflow-artifacts/`, `git rm --cached` on tracked legacy sources, `commit_paths()` exclusion, and rollback). `54ges-fiq48` does not handle `.agents/docs/README.md` and tests `aw migrate-layout` / `aw migrate metadata` rather than `aw install --to-aw`. |
| F-04 | `agent_workflows/layout_migration.py::MigrationManager.execute_migration`, `apply_embedded_stage_one`, `project_stage_one_to_scratch`, `_handle_leftovers`, `_is_removable_leftover`, and `commit_paths`; baseline run `python3 -m pytest tests/test_layout_inventory.py tests/test_layout_migration.py tests/test_awphysical_tools.py -k "InstallMigrationResidueSweep or test_e03_infrastructure or test_every_legacy_agents" -v` | Baseline passed (`8 passed in 2.82s`, `0 unlisted slow tests`). `MigrationManager` already skips `disposition == "regenerate"` during moves and scratch projection, removes clean tracked leftovers under `remove` with backup and empty-dir pruning (matching `InstallMigrationResidueSweepTests.test_agents_readme_disposition_per_leftover_mode`), and preserves locally modified, untracked, deferred, or kept leftovers without touching `layout_migration.py`. |

## Proposed changes (ordered, validatable)

The flowchart below shows how `agent_workflows/layout_inventory.py`, `agent_workflows/layout_migration.py`, `agent_workflows/engine.py`, and `agent_workflows/attention.py` coordinate during `aw install --to-aw` once dependency `54ges-fiq48` and this plan (`98dic-rid51`) are both applied:

```mermaid
flowchart TD
    START["aw install --to-aw invokes MigrationManager.execute_migration"] --> INV["layout_inventory.classify_item classifies legacy entries"]
    INV --> BRANCH{"Legacy path?"}
    BRANCH -->|"workflow-artifacts/* (from 54ges-fiq48)"| WA["expected_destination_class = workflow-artifacts; _perform_move_untracked to .aw/workflow-artifacts/ + git rm --cached"]
    BRANCH -->|".agents/docs/README.md or .agents/records/docs/README.md"| DOCR["expected_destination_class = doc, disposition = regenerate (skipped by move loop and collision check)"]
    BRANCH -->|".agents/docs/{specs,research,walkthroughs,prompts,roadmaps}/* "| FLAT["expected_destination_class = records; _flatten_records_subpath into .aw/records/{specs,research,walkthroughs,prompt-library,roadmaps}/"]
    DOCR --> LEFT{"leftover_disposition == remove and tracked unmodified in HEAD?"}
    LEFT -->|"Yes"| RM["Backup tarball + git rm -f .agents/docs/README.md + prune empty .agents/docs/"]
    LEFT -->|"No: modified, untracked, defer, or keep"| KEEP["Preserve .agents/docs/README.md in place (never create .aw/records/docs/)"]
    WA --> INST["engine.install_into_repo writes .aw/records/README.md and .aw/.gitignore (/workflow-artifacts/)"]
    FLAT --> INST
    RM --> INST
    KEEP --> INST
    INST --> ATT["attention.scan + aw attention --check: valid = True, 0 attention.uninventoried-tree"]
```

1. **Classify legacy `.agents/docs/README.md` for regeneration in `agent_workflows/layout_inventory.py` (`E-01`)**: Add an explicit `posix in {"docs/README.md", "records/docs/README.md"}` branch in `classify_item` returning `doc` + `disposition: "regenerate"` + `destination_relpath_override: "records/README.md"`, and skip `disposition == "regenerate"` entries in `build_migration_map` collision detection so non-moved regenerated overviews cannot trigger false `destination-collision` errors.
2. **Add fast unit, leftover-mode, and scratch-projection tests (`E-02`)**: Extend `tests/test_layout_inventory.py` to prove classification, collision-free mapping alongside `.agents/README.md` and flattened doc-family trees, safe leftover handling under `remove` (tracked unmodified vs. modified/untracked), `defer`, and `keep`, `project_stage_one_to_scratch` parity, and immediate `attention.scan` validity.
3. **Add end-to-end `aw install --to-aw --yes` regression coverage (`E-03`)**: Add `@pytest.mark.slow` test `test_install_to_aw_workflow_artifacts_and_docs_readme_attention_valid` in `tests/test_layout_migration.py` (registered in `tests/slow_allowlist.txt`) proving that a legacy repository carrying both `workflow-artifacts/assess-bugs/...` and `.agents/docs/README.md` migrates cleanly with zero `.aw/records/docs/`, zero `.aw/records/<workflow>/`, untracked gitignored `.aw/workflow-artifacts/`, and `aw attention --check` exiting `0` with zero `attention.uninventoried-tree` findings.
4. **Validate repository gates and commit (`E-04`)**: Record an `aw check all --agent` baseline before editing; after editing, run the targeted suites with slow tests included, `python3 -m mypy agent_workflows/layout_inventory.py`, bare `python3 -m pytest`, `aw check all --agent` (compared with the baseline), and `aw sanitize --agent`, then commit only modified `scope_paths` files through `aw commit 98dic-rid51`.

## Deferred / out of scope (with reason)

- Re-implementing `workflow-artifacts/` reclassification and untracked relocation in `agent_workflows/layout_inventory.py` and `agent_workflows/layout_migration.py`:
  - Carrier-Declined: Plan `54ges-fiq48` (backlog `41siy-haq11`, `blocks_release: next`, executed at review HEAD) already implements and tests that exact change; declaring `item_dependencies: [executed:54ges-fiq48]` in `98dic-rid51`'s metadata enforces ordering without duplicating edits or creating merge conflicts, while `E-03` verifies the combined `aw install --to-aw` outcome end-to-end.
- Dropping or relocating arbitrary non-`README.md` user files placed directly under `.agents/docs/` (for example `.agents/docs/notes.md`):
  - Carrier-Declined: Backlog `90gip-yat40` scopes this defect specifically to framework-scaffolded `.agents/docs/README.md`; silently skipping or deleting arbitrary user files under `.agents/docs/` would risk losing user-authored documentation without a human decision. RESIDUAL DEFECT, measured at review time with this plan's two edits applied: a tracked `.agents/docs/notes.md` beside the README still migrates to `.aw/records/docs/notes.md`, and `attention.scan` still reports `attention.uninventoried-tree` for `.aw/records/docs`. So this plan does not make every legacy `.agents/docs/` tree attention-valid. File the case as its own backlog item; routing user files needs a human decision on where they belong.
- Modifying `agent_workflows/attention.py` or `agent_workflows/attention_contract.py` to ignore `.aw/records/docs`:
  - Carrier-Declined: `.aw/records/docs/` is not a valid canonical records tree; preventing migration from creating it fixes the root cause rather than weakening `attention.uninventoried-tree` detection.

## Scope check

- Over-scope: none. `scope_paths` (recorded in `.aw/records/meta/98dic-rid51.jsonl`, inspected via `aw show 98dic-rid51`) is limited to `agent_workflows/layout_inventory.py`, `tests/test_layout_inventory.py`, `tests/test_layout_migration.py`, and `tests/slow_allowlist.txt`.
- Under-scope: none. Together with declared dependency `54ges-fiq48` (`workflow-artifacts/` relocation to `.aw/workflow-artifacts/`), this plan satisfies all three acceptance criteria of backlog `90gip-yat40`: (1) `workflow-artifacts/` relocates under `.aw/workflow-artifacts/` outside `.aw/records/`, (2) `.agents/docs/README.md` never creates `.aw/records/docs/`, and (3) behavioral tests verify `aw install --to-aw` on a legacy repository containing both `workflow-artifacts/assess-bugs/...` and `.agents/docs/README.md` leaves `aw attention --check` valid with zero `attention.uninventoried-tree` findings.

## Required tests / validation

- Targeted suites (slow tests included, so `-o addopts=""` is required):
  - `python3 -m pytest -o addopts="" tests/test_layout_migration.py -k "to_aw_workflow_artifacts_and_docs_readme" -v`
  - `python3 -m pytest -o addopts="" tests/test_layout_inventory.py tests/test_awphysical_tools.py tests/test_layout_migration.py tests/test_m0001_layout_stage.py tests/test_cli.py`
- Type check:
  - `python3 -m mypy agent_workflows/layout_inventory.py`
- Repository gates:
  - `python3 -m pytest`
  - `aw check all --agent`, compared with the pre-edit baseline (no new error or warning at a `scope_paths` file or this plan)
  - `aw sanitize --agent`
- Lifecycle gate, after every `V-*` reads `pass`: `aw ipd lint --phase pre-transition --agent` on this plan reports `conforming`.
- Not gated here: `make test-all` (thorough-tier runs belong to the release gate, not to this plan).

## Spec / documentation sync

N/A with reason: canonical `.aw/records/` flattening (removing `.agents/docs/` and replacing `.agents/docs/README.md` with `.aw/records/README.md`) and `.aw/workflow-artifacts/` separation are already specified in `spec 20260817-35goj-giy58-01` (Order 07) and implemented in `agent_workflows/engine.py::collect_scaffold_members` and `agent_workflows/engine.py::ARTIFACTS_DIR`; this bug fix aligns `agent_workflows/layout_inventory.py` with that existing contract without changing user-facing commands or flags.

## Open questions

### OQ-01: Should this plan depend on approved plan `54ges-fiq48` for `workflow-artifacts/` rather than duplicating those edits?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `.aw/records/plans/executed/20261121-layoutinvfix-01-54ges-fiq48-route-legacy-workflow-artifacts-to-aw-workflow-artifacts-in.ipd.md` (`F-03`). Plan `54ges-fiq48` was `approved` at authoring and is `executed` at review HEAD; it carries the same `blocks_release: next` gate, and implements the full `workflow-artifacts/` reclassification in `agent_workflows/layout_inventory.py` and untracked move/rollback handling in `agent_workflows/layout_migration.py`. Declaring `item_dependencies: [executed:54ges-fiq48]` in `98dic-rid51`'s metadata lets the runner execute `54ges-fiq48` first without duplicate edits or merge conflicts, while `E-03` in this plan verifies the combined `aw install --to-aw` flow for both `workflow-artifacts/assess-bugs/...` and `.agents/docs/README.md` against `aw attention --check`.

### OQ-02: Should `.agents/docs/README.md` use `disposition: "regenerate"` (matching `.agents/README.md`) rather than `disposition: "skip"` or moving it to `.aw/records/README.md`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `agent_workflows/layout_inventory.py::classify_item`, `agent_workflows/layout_migration.py::MigrationManager`, and `agent_workflows/engine.py::collect_scaffold_members` (`F-02`, `F-04`). Moving `.agents/docs/README.md` onto `.aw/records/README.md` would overwrite or block the canonical `.aw/records/README.md` template (`agents-README.md`) with obsolete `.agents/docs/` prose (`agents-docs-README.md`). Using `disposition: "regenerate"` with `expected_destination_class: "doc"` and `destination_relpath_override: "records/README.md"` matches `.agents/README.md` exactly: `MigrationManager` never moves it into `.aw/records/docs/`, `_handle_leftovers` backs up and removes an unmodified tracked copy under `remove` and prunes empty `.agents/docs/`, locally modified or untracked copies are preserved in place without data loss, and `engine.ensure_plans_readmes` writes the canonical `.aw/records/README.md`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/layout_inventory.py` showing the `posix in {"docs/README.md", "records/docs/README.md"}` branch in `classify_item` and the `item.get("disposition") != "regenerate"` collision-check guard in `build_migration_map`, plus passing `tests/test_layout_inventory.py` and `tests/test_awphysical_tools.py` output from `E-02`.
  - Observed evidence:
    - Verified `git show c5400fb52 -- agent_workflows/layout_inventory.py`:
      ```diff
      @@ -244,6 +244,21 @@ def classify_item(
                       "expected_destination_class": "system",
                       "disposition": "migrate",
                   }
      +        # Doc-family subtrees flatten directly under `.aw/records/` (spec 20260817-35goj-giy58-01
      +        # Order 07), and `.aw/records/README.md` replaces this legacy overview
      +        # (`engine.collect_scaffold_members` emits no `docs/README.md` in canonical `.aw/` layout).
      +        # Marking it `regenerate` prevents migration from creating an uninventoried
      +        # `.aw/records/docs/` directory, and `MigrationManager._handle_leftovers` removes an
      +        # unmodified tracked copy under `remove` while preserving locally modified or untracked
      +        # copies in place.
      +        if posix in {"docs/README.md", "records/docs/README.md"}:
      +            return {
      +                "ownership": "doc",
      +                "lifecycle_class": "doc",
      +                "expected_destination_class": "doc",
      +                "disposition": "regenerate",
      +                "destination_relpath_override": "records/README.md",
      +            }
               if first in _AGENTS_RECORD_SUBDIRS:
                   return {
                       "ownership": "records",
      @@ -952,7 +967,7 @@ def build_migration_map(
                   dest_relpath = f"unknown/{source_relpath}"

               collision_policy = "fail_on_collision"
      -        if not preserve_in_place:
      +        if not preserve_in_place and item.get("disposition") != "regenerate":
                   dest_key = (dest_class, dest_relpath)
                   if dest_key in dest_seen:
                       prev = dest_seen[dest_key]
      ```
    - Passing test runs:
      - `python3 -m pytest tests/test_layout_inventory.py -v`: `0 unlisted slow tests` / `18 passed in 2.81s`.
      - `python3 -m pytest tests/test_awphysical_tools.py -v`: `0 unlisted slow tests` / `40 passed in 2.34s`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- tests/test_layout_inventory.py`, pasted output of `python3 -m pytest tests/test_layout_inventory.py -v` showing every existing and new test passing with `0 unlisted slow tests`, and confirmation that `rg -n "inspect\.|getsource|\bast\." tests/test_layout_inventory.py` matches no newly added lines.
  - Observed evidence:
    - Verified `git show c5400fb52 --stat -- tests/test_layout_inventory.py`: `tests/test_layout_inventory.py | 227 ++++++++++++++++++++++++++++++++++++`, adding `_attention_summary`, `test_legacy_docs_readme_classify_and_map_coexistence`, `test_legacy_docs_readme_execute_migration_remove_clean_tracked`, `test_legacy_docs_readme_execute_migration_remove_modified_and_untracked`, `test_legacy_docs_readme_execute_migration_defer_and_keep`, and `test_legacy_docs_readme_stage_one_scratch_projection`.
    - `python3 -m pytest tests/test_layout_inventory.py -v`:
      ```text
      6 workers [18 items]
      ..................                                                       [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 18 passed in 2.81s ==============================
      ```
    - `rg -n "inspect\.|getsource|\bast\." tests/test_layout_inventory.py tests/test_layout_migration.py`: returned `NO MATCHES`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- tests/test_layout_migration.py tests/slow_allowlist.txt`, pasted output of `python3 -m pytest -o addopts="" tests/test_layout_migration.py -k "to_aw_workflow_artifacts_and_docs_readme" -v` showing the end-to-end `aw install --to-aw --yes` test passing with `0 unlisted slow tests`, and confirmation that `rg -n "inspect\.|getsource|\bast\." tests/test_layout_migration.py` matches no newly added lines.
  - Observed evidence:
    - Verified `git show c5400fb52 --stat -- tests/test_layout_migration.py tests/slow_allowlist.txt`: `tests/test_layout_migration.py | 140 ++++++++++++++++++++++` (adding `@pytest.mark.slow` `test_install_to_aw_workflow_artifacts_and_docs_readme_attention_valid`), and `tests/slow_allowlist.txt | 1 +`:
      ```diff
      @@ -288,6 +288,7 @@
       tests/test_layout_migration.py::UntrackedLaneRelocationTests::test_untracked_lanes_cli_install_to_aw_end_to_end	Full repo install/uninstall filesystem fixture tree lifecycle
      +tests/test_layout_migration.py::test_install_to_aw_workflow_artifacts_and_docs_readme_attention_valid	Full repo install/uninstall filesystem fixture tree lifecycle
      ```
    - `python3 -m pytest -o addopts="" tests/test_layout_migration.py -k "to_aw_workflow_artifacts_and_docs_readme" -v`:
      ```text
      collected 58 items / 57 deselected / 1 selected
      tests/test_layout_migration.py::test_install_to_aw_workflow_artifacts_and_docs_readme_attention_valid PASSED [100%]
      NOTE: 57 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ======================= 1 passed, 57 deselected in 1.31s =======================
      ```
    - `rg -n "inspect\.|getsource|\bast\." tests/test_layout_inventory.py tests/test_layout_migration.py`: returned `NO MATCHES`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the summary lines of the two `-o addopts=""` targeted runs (each with `0 failed` and `0 unlisted slow tests`), the `python3 -m mypy agent_workflows/layout_inventory.py` output (`Success: no issues found in 1 source file`), the bare `python3 -m pytest` summary line, the baseline and post-edit `aw check all --agent` diagnostics that touch a `scope_paths` file or this plan (or the statement that none do), the `aw sanitize --agent` result line, plus `git show --stat` of the `aw commit 98dic-rid51` commit confirming only `scope_paths` files changed.
  - Observed evidence:
    - Targeted end-to-end run (`python3 -m pytest -o addopts="" tests/test_layout_migration.py -k "to_aw_workflow_artifacts_and_docs_readme" -v`):
      `0 unlisted slow tests` / `1 passed, 57 deselected in 1.31s`.
    - Targeted suites with slow tests included (`python3 -m pytest -o addopts="" tests/test_layout_inventory.py tests/test_awphysical_tools.py tests/test_layout_migration.py tests/test_m0001_layout_stage.py tests/test_cli.py`):
      `0 unlisted slow tests` / `197 passed in 62.64s (0:01:02)`.
    - Type check (`python3 -m mypy agent_workflows/layout_inventory.py`):
      `Success: no issues found in 1 source file`.
    - Full core-tier suite (`aw suite`, bounded core-tier `python3 -m pytest` runner):
      `3249 passed, 1 skipped, 11 warnings in 70.63s (0:01:10)` (0 failures; 1 unrelated slow-test warning in `tests/test_notify_cli.py::test_listen_lifecycle_and_answering` under 6.82 load average).
    - `aw check all --agent` comparison:
      - Pre-edit baseline: `findings: 58` (`error: 12`, `warning: 2`, `info: 44`); zero diagnostics touch any `scope_paths` file or plan `98dic-rid51`.
      - Post-edit: `findings: 57` (`error: 11`, `warning: 2`, `info: 44`); zero diagnostics touch any `scope_paths` file or plan `98dic-rid51`.
    - `aw sanitize --agent`:
      `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11303,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `git show --stat c5400fb5270319b424e8cbe359d4d3128a3e9912` (commit created via `aw commit 98dic-rid51`):
      ```text
       agent_workflows/layout_inventory.py |  17 ++-
       tests/slow_allowlist.txt            |   1 +
       tests/test_layout_inventory.py      | 227 ++++++++++++++++++++++++++++++++++++
       tests/test_layout_migration.py      | 140 ++++++++++++++++++++++
       4 files changed, 384 insertions(+), 1 deletion(-)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (front matter and metadata `status: approved`, or an authorized automated gate) and after declared dependency `54ges-fiq48` reaches `executed` (already true at review HEAD). All open questions are resolved (`OQ-01`, `OQ-02`).

SCOPE FENCE. `scope_paths` (recorded in `.aw/records/meta/98dic-rid51.jsonl`, inspected via `aw show 98dic-rid51`) declares `agent_workflows/layout_inventory.py`, `tests/test_layout_inventory.py`, `tests/test_layout_migration.py`, and `tests/slow_allowlist.txt`. Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing target symbols in `agent_workflows/layout_inventory.py`.

HONESTY. Every `V-*` evidence block must paste the actual observed output from commands run after the final edit; never claim success you did not run.

COMMIT. Other agents or humans may work concurrently in a shared checkout; never alter, revert, stage, or commit unrelated changes you did not create. Commit only files changed for this plan through `aw commit 98dic-rid51 -- agent_workflows/layout_inventory.py tests/test_layout_inventory.py tests/test_layout_migration.py tests/slow_allowlist.txt`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Once every `E-*` item has `Execution state: performed`, every `V-*` item has `Result: pass`, and `aw ipd lint --phase pre-transition` reports `conforming`, move the plan to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`. When `aw oc run` or `aw agy run` executes this plan, the runner owns the begin receipt and the finalize. When this plan is executed by hand or by a direct agent turn, start with `aw ipd begin 98dic-rid51 --actor <agent/model>` before `E-01`, and end, after the work and evidence commits, with `aw ipd finalize 98dic-rid51 --actor <agent/model> --message "<summary>" --apply`. This plan inherits `blocks_release: next` from backlog `90gip-yat40`, so closing `90gip-yat40` as `done` after execution follows the executed-carrier HANDOFF path.

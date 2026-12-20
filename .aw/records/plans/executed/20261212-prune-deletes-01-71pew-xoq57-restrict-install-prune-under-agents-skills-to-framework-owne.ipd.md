---
id: 71pew-xoq57
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/71pew-xoq57.jsonl; use `aw show 71pew-xoq57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Restrict install prune under .agents/skills/ to framework-owned skill files

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Stop `aw install` (and every other caller of `engine.install_into_repo`) from deleting skill files that the user or another tool wrote under `.agents/skills/`. After this plan, the install prune step removes a file under `.agents/skills/` only when the framework owns it, and it still removes stale framework-owned skill files. This graduates backlog item `44tub-rit17`, a release-blocking bug.

Ownership means one of three things, in this order:

1. The ownership manifest (`.aw/system/managed-sections.json`, read through `agent_workflows/manifest.py`) records the path, because an earlier install wrote it.
2. The file is inside a skill package directory that the current install generates (for example `.agents/skills/verify/`).
3. The file is inside a skill package directory that an earlier framework version generated and later retired (`aw`, retired by `DECISIONS.md` D178, and `plan-review-long`, retired by commit `7dfdc4ff8`).

A file that matches none of these is user material, and prune leaves it in place.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Ownership-aware skill prune in the installer

- [x] E-01 In `agent_workflows/engine.py`, make `collect_target_framework_files` return only framework-owned files from the skills directory:
  1. Add a module constant `RETIRED_SKILL_PACKAGES: frozenset[str] = frozenset({"aw", "plan-review-long"})` next to `SKILLS_DIR`, with a comment that names `DECISIONS.md` D178 (`aw`) and commit `7dfdc4ff8` (`plan-review-long`) as the retirement sources.
  2. Add a helper `_is_framework_owned_skill_path(rel: str, manifest: Optional[manifest_mod.Manifest], generated_skill_packages: frozenset[str]) -> bool`. It returns `True` when `manifest` is not `None` and `manifest.recorded_hash(rel) is not None`, or when the first path segment below the skills directory (`SKILLS_DIR`, which `resolve_skills_dir(target_layout)` returns for both layouts) is in `generated_skill_packages`, or when that segment is in `RETIRED_SKILL_PACKAGES`. It returns `False` otherwise, including for a file placed directly in `SKILLS_DIR` with no package segment.
  3. Add keyword-only parameters `manifest: Optional[manifest_mod.Manifest] = None` and `generated_skill_packages: frozenset[str] = frozenset()` to `collect_target_framework_files`. In its skills-directory loop, add a path to `present` only when `_is_framework_owned_skill_path` returns `True`. Keep the recursive, shape-agnostic scan inside owned package directories, so a no-longer-generated member of a generated package (for example a legacy `<name>/scripts/verify_digest.py`, dropped by IPD `64pew-gep81`) is still a prune candidate. Do not change the workflow-bundle, `VERSION`, or command-shim branches.
  4. Update the `collect_target_framework_files` docstring to state the ownership rule for the skills directory.
  - Depends on: none
  - Expected outcome: For a repository holding `.agents/skills/my-own/SKILL.md` (unrecorded), `.agents/skills/verify/SKILL.md` (generated package), `.agents/skills/aw/SKILL.md` (retired package), and `.agents/skills/old-demo/SKILL.md` (recorded in the manifest), the members of `collect_target_framework_files(repo, manifest=mf, generated_skill_packages=frozenset({"verify"}))` that start with `.agents/skills/` are exactly the last three paths, so `.agents/skills/my-own/SKILL.md` is omitted. Workflow-bundle, `VERSION`, and command-shim members of the returned set are unchanged.
  - Execution state: performed

- [x] E-02 In `agent_workflows/engine.py::prune_stale`, pass ownership inputs to the scan and protect user-modified stale framework skills:
  1. Derive `generated_skill_packages` from the keys of `shim_members` (the generated-member map that `_install_into_repo_impl` passes in) that start with the skills prefix: take the first path segment after the prefix. Pass it and `plan.manifest` to `collect_target_framework_files`.
  2. Add a branch for an orphan under the skills prefix that the manifest records: read its current content (`destination.read_bytes().decode("utf-8", errors="replace")`). When `plan.manifest.matches_recorded(rel, current_text)` is `False`, treat the file as user-modified. Print `Warning: <rel> has manual modifications and is no longer needed (stale).`, then use the same keep-or-delete decision as the existing command-shim branch: ask with `prompt_choice` only when `is_interactive_session(plan)` is `True`, and skip the file (`continue`) unless `plan.yes` is `True` or the answer is `yes`. On `OSError` while reading, skip the file rather than delete it.
  3. Leave unchanged: the backup copy before removal, `git rm` for tracked files, the dry-run report, manifest entry removal, and `_remove_empty_skill_parents`.
  - Depends on: E-01
  - Expected outcome: Running the backlog reproduction (`engine.install_into_repo(repo, SOURCE_WORKFLOWS, yes=False)` after writing `.agents/skills/my-own/SKILL.md` in an installed git repository) returns `result["pruned"] == []` and leaves the file in place. A recorded stale skill whose content still matches its recorded hash is pruned silently. A recorded stale skill that the user edited stays in place under `yes=False` and prints the warning. Under a clean-delta install, where the generated map is empty, an unrecorded user skill also survives.
  - Execution state: performed

### Task group 2: Behavioral tests and changelog

- [x] E-03 Create `tests/test_skill_prune_ownership.py` with behavioral tests that drive `engine.install_into_repo` against `tests.support.SOURCE_WORKFLOWS` in temporary repositories (`tests.support.init_repo` for git repositories, a plain directory for the non-git case) and assert on files on disk, the returned `pruned` list, printed output, and the loaded manifest. The tests must not read production source. Set `pytestmark = pytest.mark.core` at module level, as `tests/test_clean_delta.py` and `tests/test_manifest.py` do, so the core tier that gates runner merges runs this regression test (one install into a fresh repository measured 0.21 to 0.29 seconds during review). Cover these cases:
  1. User skill survives: after a first install, write `.agents/skills/my-own/SKILL.md` and `.agents/skills/my-own/reference/notes.md`. Run a second install with `yes=False`, then a third with `yes=True`. Both files remain byte-identical, no `pruned` entry names `.agents/skills/my-own/`, and the manifest records neither path. Run this case in a git repository and in a non-git directory.
  2. User skill survives a dry run: `install_into_repo(..., dry_run=True)` reports no `pruned` entry for `.agents/skills/my-own/`.
  3. Recorded stale framework skill is pruned: write `.agents/skills/old-demo/SKILL.md` and record the same content in the manifest (`manifest.record(rel, content, kind="file")`, then `manifest.save`). Run an install with `yes=False`. The file is gone, a `pruned` entry starts with `.agents/skills/old-demo/SKILL.md [`, the empty `.agents/skills/old-demo/` directory is gone, the manifest no longer records the path, and the output contains no `has manual modifications` warning.
  4. User-modified recorded stale skill is preserved: record content A for `.agents/skills/old-edited/SKILL.md` but write content B to disk. Run an install with `yes=False`. The file still holds content B, no `pruned` entry names it, and the output contains `Warning: .agents/skills/old-edited/SKILL.md has manual modifications`.
  5. Unrecorded leftover in a generated package is pruned: write `.agents/skills/verify/scripts/verify_digest.py` with no manifest record. Run an install with `yes=False`. The file is gone, it appears in `pruned`, and `.agents/skills/verify/SKILL.md` still exists.
  6. Idempotence: after cases 1 and 3 in one repository, a further install with `yes=False` returns `pruned == []` and the user skill still exists.
  7. User skill survives a clean-delta install: set `AW_HOME`, `HOME`, and `XDG_CONFIG_HOME` to temporary directories (restore them in teardown), create the repository with `tests.repo_template.copy_template_repo`, and persist a clean-delta policy with `agent_workflows.install_wizard.resolve_policy_noninteractive(str(repo), explicit_preset="completely-clean-target", explicit_aw_home=<AW_HOME>)` followed by `persist_project_policy(str(repo), policy)`, the same setup `tests/test_clean_target_config_home.py::TestCleanTargetConfigHome::test_is_clean_delta_install` uses. Run one install and assert `result["clean_delta"]` is `True`. Then write `.agents/skills/my-own/SKILL.md`, run a second install with `yes=False`, and assert the file remains byte-identical and no `pruned` entry names it.
  - Depends on: E-02
  - Expected outcome: `python3 -m pytest tests/test_skill_prune_ownership.py -m ""` passes. Cases 1, 2, 6, and 7 fail on the pre-fix code (commit `ab3f83ecb`, the commit F-03 reproduced against), because that code prunes `.agents/skills/my-own/SKILL.md`. Case 4 also fails there, because that code deletes the edited recorded skill with no check.
  - Execution state: performed

- [x] E-04 Add a `- Fixed:` entry to the `## 2.0.0 (pending)` section of `CHANGELOG.md`, in the same form as the neighboring `- Fixed:` entries. It must state that `aw install` no longer deletes user-authored skill files under `.agents/skills/`, that prune now removes only files the ownership manifest records, files inside a skill package the installer generates, and files inside the retired `aw` and `plan-review-long` packages, that a stale framework skill the user edited is kept with a warning, and that the entry resolves backlog `44tub-rit17`. Use no em or en dashes (user-facing prose rule in `AGENTS.md`).
  - Depends on: E-02
  - Expected outcome: `CHANGELOG.md` holds one new `- Fixed:` entry naming `44tub-rit17` and `.agents/skills/`, with no em or en dash characters in that entry.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `engine.prune_stale` is the only caller of `engine.collect_target_framework_files` (verified with `grep -rn collect_target_framework_files agent_workflows tests tools`), so adding keyword-only parameters with defaults changes no other caller.
- `engine._install_into_repo_impl` passes `generated_members = {} if clean else {**shim_members, **skill_members}` to `prune_stale` as its `shim_members` argument, so the generated skill paths are available inside `prune_stale` without a new parameter. Under a clean-delta install the map is empty.
- `engine._record_written` records every file the installer writes, including skill files, in the ownership manifest with `kind="file"` (only command shims get `kind="shim"`). A fresh install records 128 skill files (measured in a scratch repository during authoring).
- The command-shim branch of `engine.prune_stale` is the established pattern for a stale file the user may have edited: warn, prompt only in an interactive session, and keep the file unless `plan.yes` or the answer is `yes`. Reuse that pattern for skills rather than invent a new one.
- `DECISIONS.md` D15 requires pruning to stay "strictly scoped to the framework namespace". Spec `22moq-row81` (physical `.aw/` hierarchy, implemented) requires each file at a host-mandated path such as `.agents/skills/` to be "generated, manifest-owned, drift-detected, removable conservatively". This plan implements those two rules for the skills directory; it does not change them.
- Tests must exercise behavior and assert on outcomes (`AGENTS.md` execution contract, `GUIDING_PRINCIPLES.md` P16). Existing installer behavior tests in `tests/test_agy_skill_install.py` and `tests/test_installer.py::LegacyAwNamespaceUpgradePruneTests` are the model for the new tests.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `engine.collect_target_framework_files` adds every file under `resolve_skills_dir(...)` (`.agents/skills/`) to the prune candidate set, whatever wrote it. | `agent_workflows/engine.py::collect_target_framework_files`, comment "Generated skill packages (SKILL.md + resources) under the resolved skills dir" |
| F-02 | `engine.prune_stale` applies a user-modification check only to command shims (`is_shim` branch), so an orphan skill file is deleted with no check. | `agent_workflows/engine.py::prune_stale` |
| F-03 | Reproduced during authoring in a scratch git repository at commit `ab3f83ecb`: after one install, writing `.agents/skills/my-own/SKILL.md` and calling `engine.install_into_repo(repo, SOURCE_WORKFLOWS, yes=False)` printed `pruned ['.agents/skills/my-own/SKILL.md [rm]'] exists False`. | Authoring reproduction; backlog `44tub-rit17` |
| F-04 | `engine.in_framework_namespace` admits the whole `SKILLS_DIR` prefix, so its defense-in-depth check in `prune_stale` does not protect user skills. | `agent_workflows/engine.py::in_framework_namespace` |
| F-05 | Two existing tests require an unrecorded retired `aw` router package to be pruned: `tests/test_agy_skill_install.py::LegacyRouterSkillPruneTests::test_non_git_repo_upgrade_prunes_router_package_without_manifest_record` writes `.agents/skills/aw/` files with no manifest record and expects them pruned. A manifest-only ownership rule would break that test, so retired package names must also count as framework-owned. | `tests/test_agy_skill_install.py::LegacyRouterSkillPruneTests`, `DECISIONS.md` D178 decision 2 |
| F-06 | A clean-delta install passes an empty generated map to `prune_stale`, so today it treats every skill file in the repository as an orphan. Reproduced during review at `d3048bf89`: in a `completely-clean-target` repository, an install wrote no `.agents/skills/` files (the manifest lives under `AW_HOME`), and a second install with `yes=False` printed `pruned ['.agents/skills/my-own/SKILL.md [rm]'] exists False`. After this plan, a clean-delta install treats only recorded and retired-package skill files as orphans, so a user skill survives (E-03 case 7). A skill path recorded in the manifest is still an orphan there, as it is today, because the generated map stays empty; this plan does not change that clean-delta rule. | `agent_workflows/engine.py::_install_into_repo_impl` (`generated_members = {} if clean else ...`) |

## Proposed changes (ordered, validatable)

1. Add `RETIRED_SKILL_PACKAGES` and `_is_framework_owned_skill_path`, and filter the skills-directory scan in `collect_target_framework_files` by ownership (E-01).
2. Pass the manifest and the generated package names from `prune_stale`, and keep a recorded stale skill that the user edited unless the user confirms deletion (E-02).
3. Add behavioral tests for user-skill survival (git, non-git, and clean-delta), recorded stale-skill removal, user-modified stale-skill preservation, generated-package leftover removal, dry run, and idempotence (E-03).
4. Record the fix in `CHANGELOG.md` (E-04).

### Prune decision for a file under `.agents/skills/`

```mermaid
flowchart TD
    F[File under .agents/skills/ not in the generated set] --> R{Manifest records the path?}
    R -->|Yes| H{Content matches the recorded hash?}
    H -->|Yes| P[Prune: back up, then rm or git rm]
    H -->|No| W[Warn: manual modifications]
    W --> C{plan.yes, or interactive answer yes?}
    C -->|Yes| P
    C -->|No| K[Keep the file]
    R -->|No| G{Package directory generated by this install?}
    G -->|Yes| P
    G -->|No| T{Package name in RETIRED_SKILL_PACKAGES?}
    T -->|Yes| P
    T -->|No| U[User material: not a prune candidate]
```

### Ownership sources

```mermaid
erDiagram
    OWNERSHIP_MANIFEST ||--o{ SKILL_FILE : "records paths the installer wrote"
    GENERATED_SKILL_PACKAGE ||--o{ SKILL_FILE : "contains members of a package this install generates"
    RETIRED_SKILL_PACKAGE ||--o{ SKILL_FILE : "contains members of a package an earlier version generated"
    PRUNE_STALE ||--o{ SKILL_FILE : "removes only framework-owned orphans"
```

### Behavior this plan deliberately leaves unchanged

These are not deferred work. Each describes existing behavior that stays as it is, with the reason.

1. A user skill package whose name later collides with a new framework workflow name. `engine.write_file` would overwrite that `SKILL.md` (with a backup). That is the write path, not the prune path that backlog `44tub-rit17` reports, and no such collision exists today.
2. An unrecorded user file placed inside a package directory the framework generates (for example `.agents/skills/verify/my-notes.md`) is still pruned, with a backup. Backlog `44tub-rit17` names "files inside a package directory the framework generates" as framework-owned, and this plan does not change the backlog item's requirements.
3. The uninstall path (`engine.uninstall_repo`). It is manifest-driven, and its pre-manifest fallback does not sweep `.agents/skills/`, so it does not have this defect.

## Deferred / out of scope (with reason)

- This repository's own `.agents/skills/` tree and `.aw/system/managed-sections.json`. Plan `99yeq-guw46` (Set `awnamespace`, Order 02) synced them in its E-04 and is now `executed` (merged in `d3048bf89`, which also removed this repository's `.agents/skills/aw/`). The fix changes only which files prune removes, and this repository's 64 skill packages match the 64 the installer generates (checked during review), so no sync of these paths is needed. This plan does not edit them and does not run `aw install .` in this repository.
  - Carrier-Declined: the paths were synced by executed plan `99yeq-guw46`, and this fix generates no new skill content, so no further work on them is needed.

## Scope check

- Over-scope: none. `agent_workflows/engine.py` holds both defective functions, `tests/test_skill_prune_ownership.py` is the new behavioral test module, and `CHANGELOG.md` records the user-visible fix.
- Under-scope: none. The only caller of `collect_target_framework_files` is `prune_stale` in the same file. Existing tests that exercise the changed behavior (`tests/test_agy_skill_install.py`, `tests/test_installer.py`) must keep passing unmodified, so they are run but not edited.

## Required tests / validation

- New behavioral tests: `python3 -m pytest tests/test_skill_prune_ownership.py -m ""` (V-03).
- Regression for retired-package pruning, shim pruning, and installer behavior: `python3 -m pytest tests/test_agy_skill_install.py tests/test_installer.py tests/test_clean_delta.py tests/test_manifest.py tests/test_engine_restored_behavior.py -m ""` (V-02).
- Backlog reproduction script run against the changed tree (V-02).
- Routine core suite: bare `python3 -m pytest` (V-02).
- Type check: `python3 -m mypy agent_workflows/engine.py` (V-01).

## Spec / documentation sync

- No spec text changes. Spec `22moq-row81` already requires host-path files such as `.agents/skills/` to be "manifest-owned" and "removable conservatively"; this plan makes the installer meet that rule.
- `CHANGELOG.md` gains a `- Fixed:` entry (E-04).

## Open questions

### OQ-01: What should prune do with a stale skill file that the manifest records but the user edited?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Use the same behavior as a stale command shim the user edited: warn, ask only in an interactive session, and keep the file unless `--yes` is set or the user answers yes. Evidence: the command-shim branch of `engine.prune_stale` already implements this rule, and the operator instruction for this graduation requires preservation of customized user material. A recorded hash that no longer matches is direct evidence of a user edit (`manifest.Manifest.matches_recorded`). The maintainer may change this during review; only E-02 step 2 and E-03 case 4 depend on it.

### OQ-02: How does prune recognize a retired framework skill package that no manifest records?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Use an explicit list of retired package names, `RETIRED_SKILL_PACKAGES = {"aw", "plan-review-long"}`. Evidence: `DECISIONS.md` D178 decision 2 requires pruning `.agents/skills/aw/` on upgrade, commit `7dfdc4ff8` retired the `plan-review-long` skill package, and `tests/test_agy_skill_install.py::LegacyRouterSkillPruneTests` requires an unrecorded `aw` package to be pruned (F-05). A content-shape heuristic was rejected because it can misclassify user files. A future retirement adds its package name to the list.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted output of a Python snippet that builds a temporary repository holding `.agents/skills/my-own/SKILL.md`, `.agents/skills/verify/SKILL.md`, `.agents/skills/aw/SKILL.md`, and `.agents/skills/old-demo/SKILL.md`, records only `.agents/skills/old-demo/SKILL.md` in a `manifest.Manifest`, and prints the skills-directory paths that `engine.collect_target_framework_files(repo, manifest=mf, generated_skill_packages=frozenset({"verify"}))` returns. The printed set must be exactly the `verify`, `aw`, and `old-demo` paths, so it must not contain `.agents/skills/my-own/SKILL.md`. Also paste `python3 -m mypy agent_workflows/engine.py` output showing no errors.
  - Observed evidence:
    ```text
    skills_returned: ['.agents/skills/aw/SKILL.md', '.agents/skills/old-demo/SKILL.md', '.agents/skills/verify/SKILL.md']
    Success: no issues found in 1 source file
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted output of the backlog reproduction run against the changed tree (code path: `engine.install_into_repo` -> `engine._install_into_repo_impl` -> `engine.prune_stale`): install into a fresh git repository, write `.agents/skills/my-own/SKILL.md`, run `engine.install_into_repo(repo, SOURCE_WORKFLOWS, yes=False)`, and print `result["pruned"]` and whether the file exists. The output must show an empty `pruned` list and `True`. Also paste the pytest summary line of `python3 -m pytest tests/test_agy_skill_install.py tests/test_installer.py tests/test_clean_delta.py tests/test_manifest.py tests/test_engine_restored_behavior.py -m ""` with zero failures, and the summary line of bare `python3 -m pytest` with zero failures.
  - Observed evidence:
    Backlog reproduction:
    ```text
    pruned [] exists True
    ```
    Targeted regression suite (`python3 -m pytest tests/test_agy_skill_install.py tests/test_installer.py tests/test_clean_delta.py tests/test_manifest.py tests/test_engine_restored_behavior.py -m ""`):
    ```text
    234 passed in 19.32s
    ```
    Bare `python3 -m pytest` (core tier):
    ```text
    3615 passed, 1 skipped, 7 warnings in 24.33s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest tests/test_skill_prune_ownership.py -m "" -o addopts="" -v` listing a passing test for each of cases 1 to 7 (case 1 in both the git and non-git variants), and the output of `python3 -m pytest tests/test_skill_prune_ownership.py -m core -o addopts="" -q` showing the same tests selected under the `core` marker. Also paste the output of the same command run against the pre-fix code, showing that cases 1, 2, 4, 6, and 7 fail there. Produce the pre-fix run without stashing or resetting: create a temporary detached worktree at pre-fix commit `ab3f83ecb` (`git worktree add --detach /tmp/opencode/prefix-71pew ab3f83ecb`; `engine.py`, `manifest.py`, `install_wizard.py`, `project_context.py`, `tests/support.py`, and `tests/repo_template.py` are unchanged between that commit and `d3048bf89`), copy `tests/test_skill_prune_ownership.py` into it, run the command there with `PYTHONPATH=/tmp/opencode/prefix-71pew AW_NO_REEXEC=1` so it imports that worktree's package, then remove it with `git worktree remove --force /tmp/opencode/prefix-71pew`.
  - Observed evidence:
    Changed tree (`python3 -m pytest tests/test_skill_prune_ownership.py -m "" -o addopts="" -v`):
    ```text
    collected 8 items

    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case2_user_skill_survives_dry_run PASSED [ 12%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case3_recorded_stale_framework_skill_is_pruned PASSED [ 25%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case1_user_skill_survives_non_git_dir PASSED [ 37%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case7_user_skill_survives_clean_delta_install PASSED [ 50%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case6_idempotence_after_user_skill_and_stale_prune PASSED [ 62%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case4_user_modified_recorded_stale_skill_is_preserved PASSED [ 75%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case1_user_skill_survives_git_repo PASSED [ 87%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case5_unrecorded_leftover_in_generated_package_is_pruned PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 8 passed in 6.49s ===============================
    ```
    Core marker check (`python3 -m pytest tests/test_skill_prune_ownership.py -m core -o addopts="" -q`):
    ```text
    ........                                                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    8 passed in 5.38s
    ```
    Pre-fix detached worktree at `ab3f83ecb` (`PYTHONPATH=/tmp/opencode/prefix-71pew AW_NO_REEXEC=1 python3 -m pytest tests/test_skill_prune_ownership.py -m "" -o addopts="" -v`, removed afterward with `git worktree remove --force /tmp/opencode/prefix-71pew`):
    ```text
    collected 8 items

    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case4_user_modified_recorded_stale_skill_is_preserved FAILED [ 12%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case5_unrecorded_leftover_in_generated_package_is_pruned PASSED [ 25%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case6_idempotence_after_user_skill_and_stale_prune FAILED [ 37%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case7_user_skill_survives_clean_delta_install FAILED [ 50%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case3_recorded_stale_framework_skill_is_pruned PASSED [ 62%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case1_user_skill_survives_non_git_dir FAILED [ 75%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case1_user_skill_survives_git_repo FAILED [ 87%]
    tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case2_user_skill_survives_dry_run FAILED [100%]
    =========================== short test summary info ============================
    FAILED tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case4_user_modified_recorded_stale_skill_is_preserved
    FAILED tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case6_idempotence_after_user_skill_and_stale_prune
    FAILED tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case7_user_skill_survives_clean_delta_install
    FAILED tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case1_user_skill_survives_non_git_dir
    FAILED tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case1_user_skill_survives_git_repo
    FAILED tests/test_skill_prune_ownership.py::SkillPruneOwnershipTests::test_case2_user_skill_survives_dry_run
    ========================= 6 failed, 2 passed in 5.30s ==========================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `git diff -- CHANGELOG.md` showing one added `- Fixed:` line under `## 2.0.0 (pending)` that names `44tub-rit17` and `.agents/skills/`, plus pasted output of `git diff -U0 -- CHANGELOG.md | grep -c $'\u2014\|\u2013'` (or an equivalent check) showing `0` em or en dash characters in the added text.
  - Observed evidence:
    `git diff -- CHANGELOG.md`:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 504cd1b56..6b52a72f7 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,8 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw install` (`engine.collect_target_framework_files` and `engine.prune_stale`) no longer deletes user-authored skill files under `.agents/skills/` (resolving backlog `44tub-rit17`). The install prune step now removes a file under `.agents/skills/` only when the ownership manifest (`.aw/system/managed-sections.json`) records the path, when the file is inside a skill package directory that the installer generates, or when the file is inside the retired `aw` or `plan-review-long` packages. When the user has edited a stale framework skill recorded in the manifest, prune keeps the file and prints a warning unless `--yes` is passed or the user confirms deletion interactively.
    +
     - Fixed: the `aw install` summary (`engine.print_summary`), the installer's setup-artifacts line (`engine.run`), and the `.aw/setup-repo-needed.md` reminder (`engine.write_setup_marker`) now tell users to run `/aw-setup-repo` instead of the retired `/setup-repo` command, and the summary's workflow list now shows the installed `/aw-<verb>` commands via `engine.shim_command_name` (showing assess concerns as `/aw-assess <concern>` and advise personas as `/aw-advise <persona>`, resolving backlog `53vav-jun20`).
    ```
    `git diff -U0 -- CHANGELOG.md | grep -c $'\u2014\|\u2013'`:
    ```text
    0
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:

1. Open questions: OQ-01 and OQ-02 are resolved from repository evidence. Neither blocks execution.
2. Scope fence: edit only the declared `scope_paths` (`agent_workflows/engine.py`, `tests/test_skill_prune_ownership.py`, `CHANGELOG.md`). Do not edit `.agents/skills/**` or `.aw/system/managed-sections.json`, and do not run `aw install .` in this repository, because this fix needs no change to the installed copy (see "Deferred / out of scope"). If the work genuinely needs a file outside the fence, make the edit and justify it with `--scope-reason` at finalize.
3. Honesty rule: paste actual command output in `V-01` to `V-04`. Never claim that an unrun check passed.
4. Commit only this plan's changed files through `aw commit 71pew-xoq57 -- <paths>`. Never push without an explicit human instruction.
5. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, run `aw ipd finalize 71pew-xoq57 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

---
id: 83wec-zaf58
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/83wec-zaf58.jsonl; use `aw show 83wec-zaf58`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix aw install pre-write plan Companion Delta to print companion records/ path

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`agent_workflows/install_wizard.py::render_pre_write_plan` prints the obsolete decoy path `<companion>/.aw/records` in `Companion Delta:` even though `50fag-vax19` eliminated that decoy and stores companion records directly under `<companion>/records/`.

## Scope

In `agent_workflows/install_wizard.py::render_pre_write_plan`, print the companion records directory in `Companion Delta:` from the same resolved `records` path the `Resolved Physical Classes` section prints, and drop the unsupported "and config" claim. Add a core-tier behavioral regression test module (`tests/test_install_wizard_companion_preview.py`) and one `CHANGELOG.md` bullet. EXCLUDES what `aw install` writes into the companion, and the `config_project` preview owned by backlog `78jay-rew16` (already fixed on `main` in commit `2c0a0fe21`; plan `57kiy-mew14` retired `not-executed`).

## Goal

Ensure the `Companion Delta:` line rendered by `agent_workflows/install_wizard.py::render_pre_write_plan` displays the real companion records directory (`<companion>/records/`) instead of the obsolete `<companion>/.aw/records` decoy path, and that it always names the same directory as the `records` row printed above it.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align the Companion Delta preview with the companion layout

- [x] E-01 First record the base commit with `git rev-parse HEAD`; E-02 needs it. Then, in `agent_workflows/install_wizard.py::render_pre_write_plan`, change only the companion branch under `if policy.records_backend == RecordsBackend.COMPANION.value:`. Keep `comp_path = _format_path(policy.companion_dir or f"{repo_path}.aw")`. Set `records_path = resolved_roots.get("records") or f"{comp_path.rstrip('/')}/records/"`; `resolved_roots` already holds the formatted, slash-terminated path that the `records` row prints, and it is empty only when the resolver failed. Replace the appended line with `f"  Companion Delta:  {records_path} created/updated."`. Leave the `Companion Delta:  None.` branch and every other line unchanged.
  - Depends on: none
  - Expected outcome: For a companion-backend policy, the `Companion Delta:` line names `<companion>/records/`, matches the path in the `records` row, and contains no `/.aw/records`. Non-companion output is unchanged.
  - Execution state: performed

- [x] E-02 Create `tests/test_install_wizard_companion_preview.py` with `pytestmark = pytest.mark.core`. Build each policy from `install_wizard.get_preset_defaults(preset)`, which returns `(placements, git_policies, delivery_mode, records_backend, durability_state)`, and pass those values to `ProjectPolicy(preset=..., placements=..., git_policies=..., delivery_mode=..., records_backend=..., durability_state=...)`. A bare `ProjectPolicy(preset=...)` keeps `records_backend="repository"` and never reaches the companion branch (measured). Use a `tempfile.TemporaryDirectory()` holding a `git init` target repository, and call `render_pre_write_plan(policy, str(repo), Term(color=False))`. Read the `records` row path as the fourth whitespace-separated token of the line whose stripped text starts with `- records`, as `tests/test_install_consent_truth.py` does. Cases:
  (a) **explicit companion directory**: preset `public-target-private-companion` with `companion_dir=str(<tmp>/priv)`. Assert the `Companion Delta:` line ends with `/records/ created/updated.`, contains the `records` row path, and does not contain `/.aw/records`.
  (b) **default companion directory**: the same preset with no `companion_dir`. Assert the line contains the `records` row path, that path ends with `f"{repo.name}.aw/records/"` (the default companion is the sibling directory `<repo>.aw`), and the line does not contain `.aw/.aw/records`.
  (c) **non-companion preset**: preset `private-target`. Assert the output contains `  Companion Delta:  None.`.
  Assert on rendered text only, never on source text.
  Then prove (a) and (b) fail without the fix, without modifying the lane's git state or shared `.git/worktrees`: either run `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_install_wizard_companion_preview.py` against unmodified `agent_workflows/install_wizard.py` before applying E-01, or if E-01 is already applied, extract a read-only `git archive <base commit from E-01>` snapshot into a temporary directory (`BASE_SNAP="$(mktemp -d)"`), copy only `tests/test_install_wizard_companion_preview.py` into it, run `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_install_wizard_companion_preview.py` with `$BASE_SNAP` as the working directory, and remove `$BASE_SNAP`. Do not use `git worktree add` (writes to the shared `.git/worktrees` directory and fails in hardened lane sandboxes) and do not use `git stash`.
  - Depends on: E-01
  - Expected outcome: All three cases pass in the lane. Against unmodified `agent_workflows/install_wizard.py` at the base commit, (a) and (b) fail on their `/.aw/records` assertions and (c) passes.
  - Execution state: performed

- [x] E-03 Add one bullet to `CHANGELOG.md` under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (`## 2.0.0 (pending)`), next to the existing `- Fixed:` bullets, with no em or en dashes: `- Fixed: \`aw install\` with companion records storage now names the companion \`records/\` directory in its pre-write plan, instead of a \`.aw/records\` directory inside the companion that is never created.`
  - Depends on: E-01
  - Expected outcome: `CHANGELOG.md` gains exactly that bullet and no other change.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed plan `50fag-vax19` (`companion-bugs` Order 01) established `<companion>/records/` as the companion records directory and removed creation of the empty `<companion>/.aw/records` decoy.
- `render_pre_write_plan` already renders the companion `records` row from `resolve_project_context(...).physical_classes`, formatted and slash-terminated in its local `resolved_roots` dictionary. Only the `Expected Deltas` line hardcodes `{comp_path}/.aw/records and config created/updated.`
- `render_pre_write_plan` has two callers: the `aw install --dry-run` preview in `agent_workflows/cli.py` and the interactive wizard in `install_wizard.py`. Both get the fix through the one function.
- What `aw install --preset public-target-private-companion --no-interactive -y` writes into the companion, measured at review in a throwaway repository: with `--companion-dir <dir>`, it writes `records/`, `.gitignore`, `.aw/companion_identity.json` and runs `git init` (`storage.attach_companion` and the attach block in `cli.py`). With no `--companion-dir`, `<repo>.aw/` receives only `records/`. Neither case writes a companion config file, so the old "and config" wording is dropped rather than kept.
- The plan's original test glob `tests/test_install_wizard*.py` matches no file. The existing callers of `render_pre_write_plan` in tests are `tests/test_install_consent_truth.py` and `tests/test_records_untracked_backend.py`. Sibling plan `71poz-kov41` adds `tests/test_install_no_interactive_tty.py`, which exists once that plan executes.
- Depends on `71poz-kov41` (Order 01) because both plans may edit `agent_workflows/install_wizard.py`.
- Rendering one preview takes about 0.1s, so the new module fits the core tier.

## Findings

| ID | Severity | Area | Finding |
|---|---|---|---|
| DF-04 | Medium | `agent_workflows/install_wizard.py::render_pre_write_plan` | Observed during `aw install --no-interactive --dry-run` on `polyopen`: `Resolved Physical Classes` printed `<companion>/records/`, while `Expected Deltas` printed `Companion Delta: <companion>/.aw/records and config created/updated.` Reproduced at review (`<TD>` is the temporary directory) with `--companion-dir`: the line read `<TD>/priv/.aw/records and config created/updated.` while the `records` row read `<TD>/priv/records/`. With the default companion it read `<TD>/t.aw/.aw/records ...`. |
| DF-04a | Low | Same line | The "and config" part names nothing the installer writes into the companion (see conventions). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A{"records_backend is companion?"} -->|No| N["Companion Delta: None. (unchanged)"]
    A -->|Yes| B{"resolver produced a records path?"}
    B -->|Yes| C["records_path = resolved_roots['records'] (same as records row)"]
    B -->|No| D["records_path = comp_path + '/records/'"]
    C --> L["Companion Delta: records_path created/updated."]
    D --> L
```

1. `agent_workflows/install_wizard.py::render_pre_write_plan` (`E-01`): derive the delta path from the resolved `records` path and drop "and config".
2. `tests/test_install_wizard_companion_preview.py` (`E-02`): three behavioral cases, two of which fail at the base commit.
3. `CHANGELOG.md` (`E-03`): one `- Fixed:` bullet.

## Deferred / out of scope (with reason)

- Aligning `.aw/config/project.json` preview parity and target staging when `git_policies.config_project == "companion-git"` was owned by backlog `78jay-rew16` (fixed on `main` in commit `2c0a0fe21`; plan `57kiy-mew14` retired `not-executed`).
  - Carrier: 78jay-rew16
  - Carrier-Evidence: .aw/records/backlog/done/20261117-awinstprojstg-01-78jay-rew16-install-project-json-preview-and-staging.backlog.md
- With no `--companion-dir`, the default companion `<repo>.aw/` receives `records/` but no `git init`, identity file, or `.gitignore`, while the preview labels `records` as `companion-git`. This was observed at review and is a different code path (the attach block in `cli.py`) from this preview text, and it is not yet triaged.
  - Carrier-Declined: observation recorded for human triage in the review record; this plan changes preview text only and must not change what the installer writes.

## Scope check

- Over-scope: none. One line in `render_pre_write_plan`, its tests, and a CHANGELOG bullet.
- Under-scope: corrected at review. The original plan had no CHANGELOG entry, named a test glob that matches no file, and did not prove the test fails without the fix.

## Required tests / validation

- `python3 -m pytest -o addopts="" -v tests/test_install_wizard_companion_preview.py`, plus the base-commit run in E-02.
- `python3 -m pytest -v tests/test_install_consent_truth.py tests/test_records_untracked_backend.py tests/test_companion_containment_and_storage.py`, and `tests/test_install_no_interactive_tty.py` when it exists.
- Bare core gate `python3 -m pytest`.
- `make typecheck` and `aw sanitize --agent`.

## Spec / documentation sync

No spec amendment: the preview text is not specified line by line, and the companion layout contract was settled by executed plan `50fag-vax19`. User-facing documentation: one `- Fixed:` CHANGELOG bullet (E-03).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/install_wizard.py` showing that only the companion `Companion Delta:` line changed, now built from `resolved_roots.get("records")` with the `comp_path` fallback, with no `/.aw/records` and no "and config". Also paste the `Companion Delta:` line and the `records` row from `aw install . --preset public-target-private-companion --companion-dir <tmp>/priv --no-interactive --dry-run -y` run in a throwaway repository (path from the `render_pre_write_plan` call in `cli.py`'s dry-run branch), showing they name the same directory.
  - Observed evidence:
    `git diff -- agent_workflows/install_wizard.py`:
    ```diff
    diff --git a/agent_workflows/install_wizard.py b/agent_workflows/install_wizard.py
    index 09092825f..dfe746a74 100644
    --- a/agent_workflows/install_wizard.py
    +++ b/agent_workflows/install_wizard.py
    @@ -545,9 +545,8 @@ def render_pre_write_plan(

         if policy.records_backend == RecordsBackend.COMPANION.value:
             comp_path = _format_path(policy.companion_dir or f"{repo_path}.aw")
    -        lines.append(
    -            f"  Companion Delta:  {comp_path}/.aw/records and config created/updated."
    -        )
    +        records_path = resolved_roots.get("records") or f"{comp_path.rstrip('/')}/records/"
    +        lines.append(f"  Companion Delta:  {records_path} created/updated.")
         else:
             lines.append("  Companion Delta:  None.")
    ```
    Relevant lines from `python3 -m agent_workflows.cli install . --preset public-target-private-companion --companion-dir "$TD/priv" --no-interactive --dry-run -y` (exit code 0, throwaway git repository in `$TD/repo` with isolated `HOME`/`AW_HOME` and worktree package on `PYTHONPATH`):
    ```text
      - records        : /tmp/tmp.5gbXjNvEfo/priv/records/             [companion] (companion-git)
      Companion Delta:  /tmp/tmp.5gbXjNvEfo/priv/records/ created/updated.
    ```
    Both lines name the same directory (`/tmp/tmp.5gbXjNvEfo/priv/records/`), with no `/.aw/records` and no `"and config"`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `python3 -m pytest -o addopts="" -v tests/test_install_wizard_companion_preview.py` output with three PASSED node ids for (a), (b), and (c), and the `pytestmark = pytest.mark.core` line. Paste the base commit sha and the unmodified-base run (pre-edit or `git archive <base-sha>` snapshot) showing (a) and (b) FAILED on assertions and (c) PASSED. Paste the summary line and exit code of the neighbouring-suite run, the bare `python3 -m pytest` run (its `N passed` line), `make typecheck`, and `aw sanitize --agent`.
  - Observed evidence:
    Marker line in `tests/test_install_wizard_companion_preview.py`:
    ```python
    pytestmark = pytest.mark.core
    ```
    Base commit SHA recorded before edit (`git rev-parse HEAD`): `aac0a33767bb6003a902ea8604db7c945b706959`

    Pre-edit run against unmodified `agent_workflows/install_wizard.py` at `aac0a33767bb6003a902ea8604db7c945b706959` (`AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_install_wizard_companion_preview.py`, exit code 1):
    ```text
    collected 3 items

    tests/test_install_wizard_companion_preview.py::test_companion_delta_non_companion_preset PASSED [ 33%]
    tests/test_install_wizard_companion_preview.py::test_companion_delta_default_companion_dir FAILED [ 66%]
    tests/test_install_wizard_companion_preview.py::test_companion_delta_explicit_companion_dir FAILED [100%]

    =================================== FAILURES ===================================
    __________________ test_companion_delta_default_companion_dir __________________
    >           assert "/.aw/records" not in delta_line
    E           AssertionError: assert '/.aw/records' not in '  Companion...ted/updated.'
    E             '/.aw/records' is contained here:
    E                 Companion Delta:  /tmp/tmp6cag27ch/target.aw/.aw/records and config created/updated.
    _________________ test_companion_delta_explicit_companion_dir __________________
    >           assert "/.aw/records" not in delta_line
    E           AssertionError: assert '/.aw/records' not in '  Companion...ted/updated.'
    E             '/.aw/records' is contained here:
    E                 Companion Delta:  /tmp/tmpw61_8zc2/priv/.aw/records and config created/updated.
    =========================== short test summary info ============================
    FAILED tests/test_install_wizard_companion_preview.py::test_companion_delta_default_companion_dir
    FAILED tests/test_install_wizard_companion_preview.py::test_companion_delta_explicit_companion_dir
    ========================= 2 failed, 1 passed in 0.23s ==========================
    ```

    Post-edit run (`python3 -m pytest -o addopts="" -v tests/test_install_wizard_companion_preview.py`, exit code 0):
    ```text
    collected 3 items

    tests/test_install_wizard_companion_preview.py::test_companion_delta_default_companion_dir PASSED [ 33%]
    tests/test_install_wizard_companion_preview.py::test_companion_delta_explicit_companion_dir PASSED [ 66%]
    tests/test_install_wizard_companion_preview.py::test_companion_delta_non_companion_preset PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 3 passed in 0.23s ===============================
    ```

    Neighbouring-suite run (`python3 -m pytest -v tests/test_install_consent_truth.py tests/test_records_untracked_backend.py tests/test_companion_containment_and_storage.py tests/test_install_no_interactive_tty.py`, exit code 0):
    ```text
    ============================== 28 passed in 7.12s ==============================
    ```

    Bare core gate (`python3 -m pytest`, exit code 0):
    ```text
    3212 passed, 1 skipped, 11 warnings in 115.47s (0:01:55)
    ```

    Static type check (`make typecheck`, exit code 0):
    ```text
    python3 -m mypy agent_workflows
    agent_workflows/cli.py:1146: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 236 source files
    ```

    Local leak scan (`aw sanitize --agent`, exit code 0):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11299,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff CHANGELOG.md` showing exactly one added `- Fixed:` line under `## 2.0.0 (pending)` and no other change.
  - Observed evidence:
    `git diff CHANGELOG.md`:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 4f7e2f936..fdd84c736 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw install` with companion records storage now names the companion `records/` directory in its pre-write plan, instead of a `.aw/records` directory inside the companion that is never created.
     - Fixed: in a repository whose records live in a companion repository, `aw check` no longer reports valid `.aw/records/` Scope-Paths entries as moved, and it never suggests an absolute path on this machine as the replacement.
     - Fixed: `aw install --no-interactive` (with or without `--dry-run`) no longer waits at the `Keep current policy and proceed?` prompt when run in a terminal.
     - Fixed: `aw oc run` and `aw agy run` now refuse a status selector (`reviews`, `review`, `to-review`, `all`) combined with another selector, and print the command to use instead, such as `aw oc review <set>`. Before, the run failed with a misleading "not found" or "ambiguous" message, or silently queued a plan whose filename contained the word.
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Approval and open questions: this plan must reach `approved` with all blocking open questions resolved before execution.
- Scope fence: `scope_paths` (inspected via `aw show 83wec-zaf58`) declares `agent_workflows/install_wizard.py`, `tests/test_install_wizard_companion_preview.py`, `CHANGELOG.md`, and this plan file. Any out-of-scope edit must be justified with `--scope-reason` and any unmodified declared path acknowledged with `--scope-ack` at finalize; stop only for genuinely unsafe conditions (such as an unresolvable concurrent-edit conflict or missing prerequisite symbols), not for a scope-boundary question.
- Honesty and evidence: paste actual command output into each `V-*` Observed evidence block; never claim a test or check passed without running it.
- Commits and push: execute inside an isolated worktree, commit only paths you modified via `aw commit 83wec-zaf58 -- <paths>`, and never push without an explicit human request.
- Lifecycle transition: when run by a runner (`aw oc run` or `aw agy run`), leave finalization to the runner; when executed standalone outside a runner, run `aw ipd finalize 83wec-zaf58` after all `E-*` items are `performed` and all `V-*` items are `pass`. Never hand-roll `git mv` to `.aw/records/plans/executed/`.

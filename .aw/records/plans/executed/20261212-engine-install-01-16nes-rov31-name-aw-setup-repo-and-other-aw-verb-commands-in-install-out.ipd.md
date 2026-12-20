---
id: 16nes-rov31
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/16nes-rov31.jsonl; use `aw show 16nes-rov31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Name /aw-setup-repo and other /aw-<verb> commands in install output and the setup reminder

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make every slash command that the installer prints or writes into a target repository name a command that the installed OpenCode and Claude Code shims actually provide. `DECISIONS.md` D178 renamed every generated command shim to `aw-<verb>.md`, so `/setup-repo` no longer resolves in those hosts, yet `agent_workflows/engine.py` still tells users to type it. This plan graduates backlog item `53vav-jun20`, a release-blocking bug (`Blocks-Release: next`).

The plan changes three user-facing surfaces and one comment sweep, all in `agent_workflows/engine.py`:

1. The post-install summary printed by `engine.print_summary` (the `NEXT STEP` block and the `Workflows available:` list). Both `aw install` (through `agent_workflows/cli.py::_install_one_impl`) and the legacy entry point `engine.run` reach this function.
2. The `Setup artifacts created (staged; run /setup-repo ...)` line printed by `engine.run`.
3. The `.aw/setup-repo-needed.md` reminder body (`engine._SETUP_MARKER_TEMPLATE`) that `engine.write_setup_marker` writes into target repositories.
4. Comments and docstrings in `agent_workflows/engine.py` that describe current behavior with a retired bare command name.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Installer output and the setup reminder

- [x] E-01 In `agent_workflows/engine.py::print_summary`, print installed command names:
  1. Add a module-level helper `install_summary_command(workflow: Workflow) -> str` next to `engine.is_concern_catalog_row`. For a catalog row (`is_concern_catalog_row(workflow)` is `True`), it returns `"/" + shim_command_name(<family>) + " " + <name>`, where `<family>` is the matching entry of `CATALOG_ROW_PREFIXES` without its trailing hyphen and `<name>` is the rest of the command (for example `assess-security` becomes `/aw-assess security`, and `advise-skeptic` becomes `/aw-advise skeptic`). For every other row it returns `"/" + shim_command_name(workflow.command)` (for example `setup-repo` becomes `/aw-setup-repo`, and `assess-all` stays a standalone command, `/aw-assess-all`).
  2. In the `Workflows available:` loop, replace `f"  - /{workflow.command}  ->  {workflow.body}"` with `f"  - {install_summary_command(workflow)}  ->  {workflow.body}"`.
  3. In the `NEXT STEP` block, replace the literal `"  - OpenCode or Claude Code: run  /setup-repo"` with a line built from `"/" + shim_command_name(setup.command)`, so it prints `  - OpenCode or Claude Code: run  /aw-setup-repo`. Leave the other `NEXT STEP` lines unchanged, including the workflow name in `re-run setup-repo to re-check` and the `Read and execute <body>` fallback.
  - Depends on: none
  - Expected outcome: Captured `print_summary` output contains `run  /aw-setup-repo`, `  - /aw-setup-repo  ->  .aw/system/workflows/setup-repo/setup-repo.md`, `  - /aw-assess security  ->  `, `  - /aw-advise skeptic  ->  `, and `  - /aw-assess-all  ->  `. It contains no line matching `run  /setup-repo` and no `  - /<name>  ->` entry whose `<name>` lacks the `aw-` prefix.
  - Execution state: performed

- [x] E-02 In `agent_workflows/engine.py`, define one module constant `_SETUP_REPO_COMMAND = "/" + shim_command_name("setup-repo")` directly after `shim_command_name`. In `engine.run`, change the setup-artifacts heading `"Setup artifacts created (staged; run /setup-repo for stack-tailored setup):"` so the command comes from `_SETUP_REPO_COMMAND`. The printed line becomes `Setup artifacts created (staged; run /aw-setup-repo for stack-tailored setup):`.
  - Depends on: none
  - Expected outcome: A first install through `engine.run(engine.parse_args(["--repo", <repo>, "--yes", "--no-color"]))` prints `Setup artifacts created (staged; run /aw-setup-repo for stack-tailored setup):` and no `run /setup-repo`.
  - Execution state: performed

- [x] E-03 In `agent_workflows/engine.py`, make `_SETUP_MARKER_TEMPLATE` name `/aw-setup-repo`:
  1. Interpolate the `_SETUP_REPO_COMMAND` constant from E-02 into the template (do not define a second constant), so the `## What to do` bullet reads ``Run the `/aw-setup-repo` workflow in this repo (in an agent that supports slash commands, `/aw-setup-repo`; ...``.
  2. Keep every other sentence of the template unchanged, including the `read and execute` fallback path, the `NOT aw setup` paragraph, and the gitignore paragraph.
  3. Update the comment block above `SETUP_MARKER_PATH` (the lines naming "the `/setup-repo` WORKFLOW" and "is `/setup-repo`") to `/aw-setup-repo`.
  - Depends on: E-02
  - Expected outcome: The file that `engine.write_setup_marker(<repo>)` writes contains `` `/aw-setup-repo` `` twice and contains no `` `/setup-repo` ``. Because every install rewrites the marker (`write_setup_marker` calls `marker.write_text` unconditionally), an existing target repository receives the corrected text on its next install.
  - Execution state: performed

- [x] E-04 Review the remaining comments and docstrings in `agent_workflows/engine.py` that name a bare slash command, and update each one that describes current behavior to the `/aw-<verb>` form:
  1. Update these live-behavior mentions: `/list-workflows` in the docstring that explains the `index.md` version stamps (the sentence "`/list-workflows` read a version that misdescribed the install"), `/list-workflows` in the comment above `CATALOG_ROW_PREFIXES` and in the `is_concern_catalog_row` docstring, `/plan-review` in the docstring that says `records/reviews/` holds typed `.review.md` artifacts written by `/plan-review`, and `/setup-repo` in the "Deterministic setup artifacts" comment banner, in the docstring that says the backstop writer is gated "which ``/setup-repo`` gates", and in the `create_setup_artifacts` docstring ("stay with the LLM /setup-repo workflow").
  2. Do not change the string `"If NO verb was given, consult the manifest or run `/list-workflows`"` inside `is_stale_shim_customized`. It is a historical prefix that recognizes an unmodified pre-2.0.0 `aw.md` dispatcher shim for upgrade pruning, and changing it would make such a shim look user-customized.
  3. Do not change workflow body paths such as `{workflows_dir}/assess/lenses/<concern>.md` or `{workflows_dir}/advise/personas/<persona>.md`; they are file paths, not commands.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: The sweep command in V-04 lists only the preserved historical prefix in `is_stale_shim_customized` (and no other bare slash command) in `agent_workflows/engine.py`.
  - Execution state: performed

### Task group 2: Behavioral tests and changelog

- [x] E-05 Create `tests/test_install_command_hints.py` with behavioral tests that call the installer and assert on its printed output and written files. The tests must not read production source (`AGENTS.md` execution contract, `GUIDING_PRINCIPLES.md` P16). Cover these cases:
  1. `print_summary` hints resolve (mark `pytest.mark.core`): build `engine.InstallPlan(source_root=SOURCE_WORKFLOWS, repo_root=<tmp>, dry_run=False, backup=False, prune=False, no_color=True)`, call `engine.print_summary(...)` with `workflows=engine.parse_manifest(SOURCE_WORKFLOWS)` and empty lists under `contextlib.redirect_stdout`, once with `installed=[]` and once with `installed=["x [install]"]` (the "framework changed" branch). Assert the output contains `run  /aw-setup-repo` and not `run  /setup-repo`.
  2. Every listed command exists (mark `pytest.mark.core`): from the same captured output, collect each `  - /<command>  ->` entry, and assert that the number of collected entries equals `len(workflows)`, so a parse that matches nothing cannot pass. For each entry, take the first word after `/`. Assert that `.opencode/commands/<word>.md` and `.claude/commands/<word>.md` are keys of `engine.generate_shim_members(workflows, SOURCE_WORKFLOWS, target_layout="aw")`. For each entry that has a second word (a catalog row), assert that the argument resolves: `SOURCE_WORKFLOWS / "assess" / "lenses" / f"{arg}.md"` exists for `/aw-assess <arg>`, and `SOURCE_WORKFLOWS / "advise" / "personas" / f"{arg}.md"` exists for `/aw-advise <arg>`. Also assert that the output lists `/aw-assess security` and `/aw-advise skeptic`.
  3. Setup reminder text (mark `pytest.mark.core`): call `engine.write_setup_marker(<tmp repo>)` and read the returned path. Assert the text contains `` `/aw-setup-repo` `` and the fallback path `setup-repo/setup-repo.md`, and does not contain `` `/setup-repo` ``.
  4. End-to-end legacy entry point (mark `pytest.mark.slow`): create a git repository with `tests.support.init_repo`, set `HOME` and `AW_HOME` to temporary directories with `unittest.mock.patch.dict(os.environ, ...)`, run `engine.run(engine.parse_args(["--repo", str(repo), "--yes", "--no-color"]))` under `contextlib.redirect_stdout`, and assert the return code is `0`, the output contains `Setup artifacts created (staged; run /aw-setup-repo for stack-tailored setup):` and `run  /aw-setup-repo`, and the output has no match for the regular expression `(?<![\w./-])/setup-repo(?![\w-])`. That expression matches a bare `/setup-repo` command and does not match `/aw-setup-repo` or a path segment such as `workflows/setup-repo/`, `skills/setup-repo/`, or `.aw/setup-repo-needed.md`.
  5. End-to-end `aw install` (mark `pytest.mark.slow`): run `sys.executable -m agent_workflows install . --preset private-target -y --no-interactive` in a fresh `tests.support.init_repo` repository with `HOME` and `AW_HOME` set to temporary directories and `AW_NO_REEXEC=1`, `PYTHONPATH` set to `tests.support.REPO_ROOT`, using the subprocess pattern in `tests/test_install_report_truth.py::_make_temp_target_repo`. Assert exit code `0`, that stdout contains `run  /aw-setup-repo`, and that `<repo>/.aw/setup-repo-needed.md` contains `` `/aw-setup-repo` ``.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `python3 -m pytest tests/test_install_command_hints.py -m ""` passes. Cases 1 to 5 fail against the pre-fix code at the plan's base commit, because that code prints `run  /setup-repo`, lists bare commands, and writes `` `/setup-repo` `` into the reminder.
  - Execution state: performed

- [x] E-06 Add a `- Fixed:` entry to the `## 2.0.0 (pending)` section of `CHANGELOG.md`, in the same form as the neighboring `- Fixed:` entries. It must state that the `aw install` summary, the installer's setup-artifacts line, and the `.aw/setup-repo-needed.md` reminder now tell users to run `/aw-setup-repo`, that the summary's workflow list now shows the installed `/aw-<verb>` commands (with assess concerns and advise personas shown as `/aw-assess <concern>` and `/aw-advise <persona>`), and that the entry resolves backlog `53vav-jun20`. Use no em or en dashes (user-facing prose rule in `AGENTS.md`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `CHANGELOG.md` holds one new `- Fixed:` entry naming `53vav-jun20` and `/aw-setup-repo`, with no em or en dash characters in that entry.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `engine.shim_command_name` and `engine.SHIM_COMMAND_PREFIX` (`"aw-"`, `DECISIONS.md` D178) are the single source of the public command name. `engine.generate_shim_members` names each shim `"{shim_dir}/{shim_command_name(workflow.command)}.md"` and skips catalog rows (`engine.is_concern_catalog_row`). Build every command string in this plan from `shim_command_name` rather than a new `"/aw-"` literal, as the backlog item requires.
- Catalog rows (`assess-<concern>`, `advise-<persona>`, listed in `engine.CATALOG_ROW_PREFIXES`, with `assess-all` exempted by `engine.CATALOG_PREFIX_EXCEPTIONS`) produce no shim of their own. Their parameterized parents `/aw-assess` and `/aw-advise` take the concern or persona as the first argument (`engine.shim_body`, the `lens_note` text).
- `agent_workflows/doctor.py` already uses `/aw-setup-repo` in its "Initial repository setup pending" remediation, and `agent_workflows/attention.py::setup_needed` and `agent_workflows/cli.py` comments already say `/aw-setup-repo`. This plan makes the installer agree with them.
- `aw install` reaches `engine.print_summary` through `agent_workflows/cli.py::_install_one_impl`, and it writes the reminder through `engine.write_setup_marker`. The `Setup artifacts created` line exists only in `engine.run`, which serves `install-workflows.py` and `python3 -m agent_workflows.engine`.
- Tests must exercise behavior and assert on outcomes (`AGENTS.md` execution contract, `GUIDING_PRINCIPLES.md` P16). `tests/test_installer.py::InstallCorrectnessTests` (drives `engine.run` with `parse_args`) and `tests/test_install_report_truth.py` (drives `python -m agent_workflows install` in a subprocess) are the models for E-05.
- Bare `python3 -m pytest` runs only `core`-marked tests (root `conftest.py`, `CONTRIBUTING.md`), so the fast cases in E-05 carry `pytest.mark.core` and the install-driving cases carry `pytest.mark.slow`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | `engine.print_summary` prints `  - OpenCode or Claude Code: run  /setup-repo`. No installed shim is named `setup-repo.md`; the installed shim is `aw-setup-repo.md`. | Authoring run on 2026-12-12 at commit `e808dc601`: `python3 -m agent_workflows install . --preset private-target -y --no-interactive` in a fresh git repository printed `  - OpenCode or Claude Code: run  /setup-repo` and `[added    ] .opencode/commands/aw-setup-repo.md`. |
| F-02 | `engine.print_summary` lists all 64 manifest rows as `  - /<command>  ->  <body>`, for example `/setup-repo`, `/plan-review`, and `/assess-security`. None of these resolves: 26 rows have shims only under the `aw-` prefix, and the 38 catalog rows have no shim at all. | Same authoring run: output lines `  - /setup-repo  ->  .aw/system/workflows/setup-repo/setup-repo.md` and `  - /assess-security  ->  .aw/system/workflows/assess/assess.md`. `engine.parse_manifest(SOURCE_WORKFLOWS)` returned 64 rows, 26 non-catalog and 38 catalog. |
| F-03 | `engine.run` prints `Setup artifacts created (staged; run /setup-repo for stack-tailored setup):` when `create_setup_artifacts` created files. | Authoring run of `python3 -m agent_workflows.engine --repo . -y` in a fresh git repository printed that line. `aw install` does not print it (it has no such line in `cli._install_one_impl`). |
| F-04 | `engine._SETUP_MARKER_TEMPLATE` tells the user to run `` `/setup-repo` `` twice, and `engine.write_setup_marker` writes it into each target repository on every install. | Authoring run: the written `.aw/setup-repo-needed.md` contained ``Run the `/setup-repo` workflow`` and ``commands, `/setup-repo`;``. |
| F-05 | No existing test asserts any of the strings in F-01 to F-04, so no existing test needs updating; a search of `tests/` for `run  /setup-repo`, `Setup artifacts created`, `NEXT STEP`, and `Workflows available` found no match. New behavioral coverage is therefore required (E-05). | `grep -rn` over `tests/` during authoring. |
| F-06 | Comments and docstrings in `agent_workflows/engine.py` name `/list-workflows`, `/plan-review`, and `/setup-repo` as current commands. One more occurrence, inside `is_stale_shim_customized`, is a historical prefix that must stay unchanged to recognize legacy `aw.md` shims. | `grep` over `agent_workflows/engine.py` during authoring; `is_stale_shim_customized` comment "Historical (pre-2.0.0) `/aw` dispatcher `aw.md` prefixes, kept for upgrade pruning". |

## Proposed changes (ordered, validatable)

1. Print installed command names in the post-install summary, through a new `install_summary_command` helper built on `shim_command_name` (E-01).
2. Print `/aw-setup-repo` in the `engine.run` setup-artifacts line (E-02).
3. Write `/aw-setup-repo` into the `.aw/setup-repo-needed.md` reminder (E-03).
4. Update live-behavior comments and docstrings in `agent_workflows/engine.py`, and keep the historical recognition prefix (E-04).
5. Add behavioral tests for the summary, the reminder, and both install entry points (E-05).
6. Record the fix in `CHANGELOG.md` (E-06).

### Where each corrected string reaches the user

```mermaid
flowchart TD
    A[aw install] --> B[cli._install_one_impl]
    B --> C[engine.print_summary]
    B --> D[engine.write_setup_marker]
    E[install-workflows.py or python -m agent_workflows.engine] --> F[engine.run]
    F --> C
    F --> G[Setup artifacts created line]
    C --> H[NEXT STEP: run /aw-setup-repo]
    C --> I[Workflows available: /aw-verb and /aw-assess concern]
    D --> J[.aw/setup-repo-needed.md names /aw-setup-repo]
    G --> K[run /aw-setup-repo for stack-tailored setup]
```

## Deferred / out of scope (with reason)

- Repository documentation that still names bare commands, for example the `README.md` table row "type `/setup-repo`". Approved plan `33neb-cev11` (Set `awnamespace`, Order 03) owns `README.md`, `docs/`, and the workflow bodies under `.aw/system/workflows/`. This plan does not edit them.
  - Carrier: 33neb-cev11
- Bare slash-command mentions in other `agent_workflows/` modules (for example `agent_workflows/plan_readiness.py` and `agent_workflows/lane_containment.py`). Most of them are review-history classifier tokens and comments that must keep matching legacy labels, and plan `99yeq-guw46` (executed) already updated the live producers there. Backlog `53vav-jun20` limits this work to `agent_workflows/engine.py`.
  - Carrier-Declined: The backlog item scopes the defect to `agent_workflows/engine.py`; the remaining mentions in other modules are intentional legacy-recognition tokens or were handled by executed plan `99yeq-guw46`.

## Scope check

- Over-scope: none. `agent_workflows/engine.py` holds every defective string, `tests/test_install_command_hints.py` is the new behavioral test module, and `CHANGELOG.md` records the user-visible fix.
- Under-scope: none. `aw install` reaches the changed code through `agent_workflows/cli.py::_install_one_impl` without any change to `agent_workflows/cli.py`. Existing installer tests (`tests/test_installer.py`, `tests/test_install_report_truth.py`, `tests/test_cli.py`, `tests/test_askme_command_delivery.py`, `tests/test_awphysical_tools.py`, `tests/test_layout_inventory.py`) must keep passing unmodified, so they are run but not edited.
- Coordination: pending plan `71pew-xoq57` also edits `agent_workflows/engine.py` (`collect_target_framework_files` and `prune_stale`) and `CHANGELOG.md`. The two plans touch different functions and different `CHANGELOG.md` lines, and each runs in its own lane whose changes return through the merge-and-revalidate gate, so neither plan depends on the other. Approved plan `33neb-cev11` also edits `CHANGELOG.md`, with the same reasoning. This plan does not edit either plan, its lane, or any approved plan or specification.

## Required tests / validation

- New behavioral tests: `python3 -m pytest tests/test_install_command_hints.py -m "" -o addopts="" -v` (V-05).
- Pre-fix failure check of the new tests in a temporary detached worktree at the base commit (V-05).
- Regression: `python3 -m pytest tests/test_installer.py tests/test_install_report_truth.py tests/test_cli.py tests/test_askme_command_delivery.py tests/test_awphysical_tools.py tests/test_layout_inventory.py -m ""` (V-01).
- Live reproduction of `aw install` output and the written reminder against the changed tree (V-01, V-03).
- Comment sweep over `agent_workflows/engine.py` (V-04).
- Routine core suite: bare `python3 -m pytest` (V-02).
- Type check: `python3 -m mypy agent_workflows/engine.py` (V-01).

## Spec / documentation sync

- No spec text changes. No specification governs the installer's summary wording or the reminder body. Implemented spec `22moq-row81` mentions "`/setup-repo`'s `rm -f .aw/setup-repo-needed.md`" as a recorded residual; this plan does not change that behavior, and it does not edit an implemented specification.
- `CHANGELOG.md` gains a `- Fixed:` entry (E-06). Other documentation is carried by `33neb-cev11` (see Deferred).

## Open questions

### OQ-01: How should the summary list the assess concerns and advise personas, which have no shim of their own?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The plan author decided this from repository evidence; no maintainer has answered it. Show each catalog row as its parameterized parent plus the argument, for example `/aw-assess security` and `/aw-advise skeptic`. Evidence: `engine.generate_shim_members` generates no shim for a catalog row, and `engine.shim_body` tells the `/aw-assess` and `/aw-advise` shims to take the concern or persona as the first argument. Dropping the rows would hide 38 available workflows from the summary. The maintainer may change this during review; only E-01 step 1 and E-05 case 2 depend on it.

### OQ-02: Should this plan also fix the `Workflows available:` list, which the backlog item does not name?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The plan author decided this from repository evidence; no maintainer has answered it. Yes. The list is printed by the same function as the `NEXT STEP` line that the backlog item names (`engine.print_summary`), it has the same defect (it names 64 commands that do not resolve, F-02), and the backlog item's fix rule ("via engine.shim_command_name") applies to it directly. Leaving it would keep the bug the item reports visible in the same output. The maintainer may narrow this during review; only E-01 steps 1 and 2 and E-05 case 2 depend on it.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted output of a live `aw install` run against the changed tree (code path: `python3 -m agent_workflows install` -> `cli._install_one_impl` -> `engine.print_summary`): in a fresh git repository under `/tmp/opencode/` with `HOME` and `AW_HOME` set to temporary directories, `AW_NO_REEXEC=1`, and `PYTHONPATH` set to the root of the checkout that holds this plan's changes, run `python3 -m agent_workflows install . --preset private-target -y --no-interactive` and paste the `Workflows available:` block and the `NEXT STEP` block. The block must show `run  /aw-setup-repo`, `/aw-setup-repo  ->`, `/aw-assess-all  ->`, `/aw-assess security  ->`, and `/aw-advise skeptic  ->`, and no entry without the `aw-` prefix. Before the install, paste the output of `python3 -c "import agent_workflows; print(agent_workflows.__file__)"` run in the same directory with the same environment, showing a path inside the changed checkout. Without `PYTHONPATH`, a run from `/tmp/opencode/` imports whichever `agent_workflows` package is installed in the Python environment, which can be a different checkout, and the pasted output would then not show the changed code. Also paste the pytest summary line of `python3 -m pytest tests/test_installer.py tests/test_install_report_truth.py tests/test_cli.py tests/test_askme_command_delivery.py tests/test_awphysical_tools.py tests/test_layout_inventory.py -m ""` with zero failures, and `python3 -m mypy agent_workflows/engine.py` output with no errors.
  - Observed evidence:
    `python3 -c "import agent_workflows; print(agent_workflows.__file__)"` in the fresh `/tmp/opencode/` repository with `AW_NO_REEXEC=1` and `PYTHONPATH` set to the `16nes-rov31` lane worktree root resolved inside the changed checkout (`<lane-worktree>/agent_workflows/__init__.py`, ending in `.aw/worktrees/16nes-rov31/agent_workflows/__init__.py`).

    Live `python3 -m agent_workflows install . --preset private-target -y --no-interactive` output (`Workflows available:` and `NEXT STEP` blocks):
    ```text
    Workflows available:
      - /aw-release-review  ->  .aw/system/workflows/release-review/README.md
      - /aw-release-review-plan  ->  .aw/system/workflows/release-review/README.md
      - /aw-plan-review  ->  .aw/system/workflows/plan-review/plan-review.md
      - /aw-spec-review  ->  .aw/system/workflows/spec-review/spec-review.md
      - /aw-verify-execution  ->  .aw/system/workflows/verify-execution/verify-execution.md
      - /aw-ipd-lifecycle  ->  .aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md
      - /aw-exec-set  ->  .aw/system/workflows/exec-set/exec-set.md
      - /aw-drain  ->  .aw/system/workflows/drain/drain.md
      - /aw-getting-started  ->  .aw/system/workflows/getting-started/getting-started.md
      - /aw-list-workflows  ->  .aw/system/workflows/list-workflows/list-workflows.md
      - /aw-whatnext  ->  .aw/system/workflows/whatnext/whatnext.md
      - /aw-handoff  ->  .aw/system/workflows/handoff/handoff.md
      - /aw-askme  ->  .aw/system/workflows/askme/askme.md
      - /aw-plain  ->  .aw/system/workflows/plain/plain.md
      - /aw-research  ->  .aw/system/workflows/research-prompt/research-prompt.md
      - /aw-verify  ->  .aw/system/workflows/verify/verify.md
      - /aw-spec  ->  .aw/system/workflows/spec/spec.md
      - /aw-incident  ->  .aw/system/workflows/incident/incident.md
      - /aw-release-notes  ->  .aw/system/workflows/release-notes/release-notes.md
      - /aw-migrate  ->  .aw/system/workflows/migrate/migrate.md
      - /aw-benchmark  ->  .aw/system/workflows/benchmark/benchmark.md
      - /aw-setup-repo  ->  .aw/system/workflows/setup-repo/setup-repo.md
      - /aw-scaffold  ->  .aw/system/workflows/scaffold/scaffold.md
      - /aw-assess  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess-all  ->  .aw/system/workflows/assess-all/assess-all.md
      - /aw-assess performance  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess security  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess privacy  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess accessibility  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess ui-ux  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess self-documentation  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess documentation  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess functionality  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess use-cases  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess edge-cases  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess bugs  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess reliability  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess testing  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess architecture  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess api-design  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess data-modeling  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess compatibility  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess supply-chain  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess guiding-principles  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess compliance  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess memory-resources  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess data-exfiltration  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess intrusion-detection  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess ransomware-resilience  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess threat-model  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess logging-audit  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess compliance-readiness  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess generalization  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess secrets  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess local-leaks  ->  .aw/system/workflows/assess/assess.md
      - /aw-assess prose  ->  .aw/system/workflows/assess/assess.md
      - /aw-advise  ->  .aw/system/workflows/advise/advise.md
      - /aw-advise skeptic  ->  .aw/system/workflows/advise/advise.md
      - /aw-advise spec-editor  ->  .aw/system/workflows/advise/advise.md
      - /aw-advise architect  ->  .aw/system/workflows/advise/advise.md
      - /aw-advise red-teamer  ->  .aw/system/workflows/advise/advise.md
      - /aw-advise staff-engineer  ->  .aw/system/workflows/advise/advise.md
      - /aw-advise domain-expert  ->  .aw/system/workflows/advise/advise.md
      - /aw-advise naive-user  ->  .aw/system/workflows/advise/advise.md

    NEXT STEP - the framework changed; re-run setup-repo to re-check
    best-practice CONFORMANCE (it detects drift and only proposes gaps):
      - OpenCode or Claude Code: run  /aw-setup-repo
      - Cursor / Codex / Antigravity / VS Code agents / any other agent:
        tell the agent:  Read and execute .aw/system/workflows/setup-repo/setup-repo.md
      (Guided + idempotent: it asks before each change, is safe to re-run as a
       conformance check, and stages changes without committing.)
    ```

    Regression suite (`python3 -m pytest tests/test_installer.py tests/test_install_report_truth.py tests/test_cli.py tests/test_askme_command_delivery.py tests/test_awphysical_tools.py tests/test_layout_inventory.py -m ""`):
    ```text
    298 passed, 1 xpassed in 28.51s
    ```

    Type check (`python3 -m mypy agent_workflows/engine.py`):
    ```text
    Success: no issues found in 1 source file
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted output of a first install through the legacy entry point against the changed tree (code path: `engine.run`): in a fresh git repository under `/tmp/opencode/`, run `python3 -m agent_workflows.engine --repo . -y --no-color` with `HOME` and `AW_HOME` set to temporary directories, `AW_NO_REEXEC=1`, and `PYTHONPATH` set to the root of the changed checkout (the same environment as V-01, including the pasted `agent_workflows.__file__` proof), and paste the `Setup artifacts created` heading line, which must read `Setup artifacts created (staged; run /aw-setup-repo for stack-tailored setup):`. Also paste the summary line of bare `python3 -m pytest` with zero failures.
  - Observed evidence:
    `python3 -c "import agent_workflows; print(agent_workflows.__file__)"` in the fresh `/tmp/opencode/` repository with `AW_NO_REEXEC=1` and `PYTHONPATH` set to the `16nes-rov31` lane worktree root resolved inside the changed checkout (`<lane-worktree>/agent_workflows/__init__.py`, ending in `.aw/worktrees/16nes-rov31/agent_workflows/__init__.py`).

    Live `python3 -m agent_workflows.engine --repo . -y --no-color` setup-artifacts heading line:
    ```text
    487:Setup artifacts created (staged; run /aw-setup-repo for stack-tailored setup):
    ```

    Bare `python3 -m pytest` (exit 0):
    ```text
    3607 passed, 1 skipped, 7 warnings in 20.27s
    ```

    `aw suite` (exit 0):
    ```text
    3607 passed, 1 skipped, 7 warnings in 20.59s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `grep -n "setup-repo" <repo>/.aw/setup-repo-needed.md` output from the V-01 repository (code path: `cli._install_one_impl` -> `engine.write_setup_marker`), showing the two `` `/aw-setup-repo` `` mentions and the `setup-repo/setup-repo.md` fallback path, and no `` `/setup-repo` ``. Also paste `git diff -- agent_workflows/engine.py` hunks for `_SETUP_MARKER_TEMPLATE` and the comment above `SETUP_MARKER_PATH`, showing every other template sentence unchanged.
  - Observed evidence:
    `grep -n "setup-repo" <repo>/.aw/setup-repo-needed.md` from the V-01 repository:
    ```text
    9:- Run the `/aw-setup-repo` workflow in this repo (in an agent that supports slash
    10:  commands, `/aw-setup-repo`; in any other agent, "read and execute
    11:  `.aw/system/workflows/setup-repo/setup-repo.md`"). It is a guided, idempotent
    ```

    `git diff -- agent_workflows/engine.py` hunk for `SETUP_MARKER_PATH` comment and `_SETUP_MARKER_TEMPLATE`:
    ```diff
    @@ -7331,14 +7354,14 @@ system/layout.schema.json

     # setupmarker Order 01: the per-repo, per-machine, gitignored "run setup here" reminder that replaces
     # the old operational-action ledger. `aw install` writes it (on EVERY install/update, so a framework
    -# update re-raises the conformance reminder); the `/setup-repo` WORKFLOW clears it on a successful
    +# update re-raises the conformance reminder); the `/aw-setup-repo` WORKFLOW clears it on a successful
     # terminal pass (setup-repo.md "Clear the setup reminder"), or the user deletes it to dismiss;
     # `attention.setup_needed` DERIVES the pending state from its presence (read-only).
     # NOTE: `aw setup` does NOT clear this marker and is NOT the command to run here. `aw setup` is the
     # MACHINE-WIDE first-run wizard (it discovers every repo under the configured search roots and offers
    -# to install into all of them); the per-repo conformance pass this marker asks for is `/setup-repo`.
    +# to install into all of them); the per-repo conformance pass this marker asks for is `/aw-setup-repo`.
     SETUP_MARKER_PATH = ".aw/setup-repo-needed.md"
    -_SETUP_MARKER_TEMPLATE = """\
    +_SETUP_MARKER_TEMPLATE = f"""\
     # agent-workflows: setup not yet run in this repo

     This file is a REMINDER, not configuration. agent-workflows (`aw`) was installed
    @@ -7347,8 +7370,8 @@ in this repo since.

     ## What to do

    -- Run the `/setup-repo` workflow in this repo (in an agent that supports slash
    -  commands, `/setup-repo`; in any other agent, "read and execute
    +- Run the `{_SETUP_REPO_COMMAND}` workflow in this repo (in an agent that supports slash
    +  commands, `{_SETUP_REPO_COMMAND}`; in any other agent, "read and execute
       `.aw/system/workflows/setup-repo/setup-repo.md`"). It is a guided, idempotent
       conformance pass: it asks before each change, and on a re-run it reports what is
       already conformant and only offers the gaps. It removes this file when it
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `grep -nE "(^|[^A-Za-z0-9_./-])/(setup-repo|list-workflows|plan-review|spec-review|release-review|release-review-plan|release-notes|verify-execution|verify|ipd-lifecycle|exec-set|drain|getting-started|whatnext|handoff|askme|plain|research|spec|incident|migrate|benchmark|scaffold|assess|assess-all|advise)([^A-Za-z0-9_/-]|$)" agent_workflows/engine.py` (the alternation lists every non-catalog manifest command) showing only the preserved `If NO verb was given, consult the manifest or run `/list-workflows`` prefix inside `is_stale_shim_customized` (plus any `/aw-` mentions, which the pattern does not match). Also paste the pytest summary line of `python3 -m pytest tests/test_askme_command_delivery.py -m ""` with zero failures, which exercises `is_stale_shim_customized` on generated shims.
  - Observed evidence:
    Sweep output on `agent_workflows/engine.py` (line 4990 is the preserved historical prefix inside `is_stale_shim_customized`; line 7425 is the f-string directory path `f"{base}/research"` in `_record_scaffold_dirs`, not a slash command):
    ```text
    4990:        "If NO verb was given, consult the manifest or run `/list-workflows`",
    7425:            "research": f"{base}/research",
    ```

    `python3 -m pytest tests/test_askme_command_delivery.py -m ""`:
    ```text
    9 passed in 3.21s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted output of `python3 -m pytest tests/test_install_command_hints.py -m "" -o addopts="" -v` listing a passing test for each of cases 1 to 5. Also paste the output of the same command run against the pre-fix code, showing that cases 1 to 5 each fail on an assertion (not on a collection or import error). `<base-commit>` is the parent of the first commit that changes `agent_workflows/engine.py` for this plan, or `HEAD` while those changes are still uncommitted. Produce the pre-fix run without stashing or resetting: create a temporary detached worktree at that commit (`git worktree add --detach /tmp/opencode/prefix-16nes <base-commit>`), copy `tests/test_install_command_hints.py` into it, run the command from inside that worktree with `AW_NO_REEXEC=1` so the tests import the pre-fix package, then remove it with `git worktree remove --force /tmp/opencode/prefix-16nes`.
  - Observed evidence:
    Post-fix run (`python3 -m pytest tests/test_install_command_hints.py -m "" -o addopts="" -v`):
    ```text
    collected 5 items

    tests/test_install_command_hints.py::TestInstallCommandHints::test_aw_install_command_hints PASSED [ 20%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_legacy_entry_point_command_hints PASSED [ 40%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_print_summary_hints_resolve PASSED [ 60%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_setup_reminder_text PASSED [ 80%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_every_listed_command_exists PASSED [100%]
    ============================== 5 passed in 1.86s ===============================
    ```

    Pre-fix run in detached worktree `/tmp/opencode/prefix-16nes` at base commit `61d44e538` (with `AW_NO_REEXEC=1` and `PYTHONPATH=/tmp/opencode/prefix-16nes`; worktree removed afterwards with `git worktree remove --force`):
    ```text
    collected 5 items

    tests/test_install_command_hints.py::TestInstallCommandHints::test_legacy_entry_point_command_hints FAILED [ 20%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_aw_install_command_hints FAILED [ 40%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_print_summary_hints_resolve FAILED [ 60%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_setup_reminder_text FAILED [ 80%]
    tests/test_install_command_hints.py::TestInstallCommandHints::test_every_listed_command_exists FAILED [100%]
    ...
    tests/test_install_command_hints.py:152: AssertionError  (test_legacy_entry_point_command_hints)
    tests/test_install_command_hints.py:205: AssertionError  (test_aw_install_command_hints)
    tests/test_install_command_hints.py:74: AssertionError   (test_print_summary_hints_resolve)
    tests/test_install_command_hints.py:124: AssertionError  (test_setup_reminder_text)
    tests/test_install_command_hints.py:89: AssertionError   (test_every_listed_command_exists)
    ============================== 5 failed in 5.79s ===============================
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: Pasted `git diff -- CHANGELOG.md` showing one added `- Fixed:` line under `## 2.0.0 (pending)` that names `53vav-jun20` and `/aw-setup-repo`, plus pasted output of `git diff -U0 -- CHANGELOG.md | grep -c $'\u2014\|\u2013'` (or an equivalent check) showing `0` em or en dash characters in the added text.
  - Observed evidence:
    `git diff -- CHANGELOG.md`:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 057893a3d..504cd1b56 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,8 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: the `aw install` summary (`engine.print_summary`), the installer's setup-artifacts line (`engine.run`), and the `.aw/setup-repo-needed.md` reminder (`engine.write_setup_marker`) now tell users to run `/aw-setup-repo` instead of the retired `/setup-repo` command, and the summary's workflow list now shows the installed `/aw-<verb>` commands via `engine.shim_command_name` (showing assess concerns as `/aw-assess <concern>` and advise personas as `/aw-advise <persona>`, resolving backlog `53vav-jun20`).
    +
     - Added: configurable per-`(artifact-type, transition)` lifecycle automation policy across specification `96neb-muh63` and Set `lifepol` (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, `70suw-bas52`). Introduces the single stdlib-cheap shared predicate (`agent_workflows/lifecycle_policy.py::evaluate_transition`) and shared driver-agnostic transition performer (`perform_policy_transition`) extending `attention_contract.TRANSITION_AUTHORITY` and reusing `ipd_schema.READY_TO_EXECUTE` (`auto-approved`), backed by `.aw/config/project.json` `lifecycle_automation_policy` (`"transitions"` and `"conditions"`, permissive default with fail-closed `config-error` validation and `check.lifecycle-policy-config-invalid` diagnostics), three un-overridable contract-closed wildcard transitions (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`), directional repeatable CLI overrides (`--policy-allow` recorded in metadata history only when effective, `--policy-deny` tightening-wins and never recorded, preserved on retries) across all seven lifecycle transition parsers (`aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, `aw prompts set`, `aw ipd finalize`), full migration of `--full-auto` and all remaining automated lifecycle advances across all runner hosts (`oc`, `agy`, `kiro`, `codex`), and behavioral automated-transition inventory policing (`AUTOMATED_TRANSITION_INVENTORY`).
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
2. Scope fence: edit only the declared `scope_paths` (`agent_workflows/engine.py`, `tests/test_install_command_hints.py`, `CHANGELOG.md`). Do not edit `README.md`, `docs/`, `.aw/system/workflows/**`, `.agents/skills/**`, `.opencode/commands/**`, `.claude/commands/**`, or `.aw/system/managed-sections.json`, and do not run `aw install .` in this repository, because approved plan `33neb-cev11` owns those paths. Do not edit plan `71pew-xoq57` or its lane. If the work genuinely needs a file outside the fence, make the edit and justify it with `--scope-reason` at finalize.
3. Honesty rule: paste actual command output in `V-01` to `V-06`. Never claim that an unrun check passed.
4. Commit only this plan's changed files through `aw commit 16nes-rov31 -- <paths>`. Never push without an explicit human instruction.
5. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, run `aw ipd finalize 16nes-rov31 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

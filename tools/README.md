# Repository Tools

This directory contains standalone utility scripts for repository maintenance, workflow execution, and migration.

## `aw oc prompt` and `aw agy prompt` (ad-hoc prompt turns with optional Turn-2 audit)

Both host drivers provide an ad-hoc prompt command (`aw oc prompt` and `aw agy prompt`) for inline prompts, prompt files (`-f`/`--file`), and stdin prompts with live streaming output, launch-profile resolution, optional session continuation (`--session` or `-c`/`--continue`), optional isolated worktree execution (`--isolate-worktree`), and lightweight `aw runs` logging.

### Additional Directories (`--add-dir`)

Both queue runs (`aw oc run`, `aw agy run`) and ad-hoc prompt turns (`aw oc prompt`, `aw agy prompt`) accept repeatable `--add-dir <DIR>` to authorize external directories outside the repository root. Paths are resolved, deduplicated, and validated before launch (non-existent or non-directory paths fail closed). On Antigravity, each resolved directory is forwarded to `agy --add-dir`. On isolated OpenCode turns, each resolved directory is added as an explicit allowlist entry under `permission.external_directory` while keeping wildcard denial for all other external paths (hardened OS sandboxes refuse `--add-dir` fail-closed).

### Same-Session Turn-2 Skeptical Audit (`--audit`, `--verify-only`)

Ad-hoc prompt turns run a single turn by default. To add a host-neutral Turn-2 skeptical verification audit (loaded from the packaged `agent_workflows/data/prompt-audit.md` template) in the exact session returned by Turn 1:

```bash
# Run Turn 1, then run the Turn-2 skeptical audit in the same session:
aw agy prompt --audit "refactor installer error handling in engine.py"
aw oc prompt --verify -f .aw/records/prompts/untracked/brief.md

# Run only the Turn-2 skeptical audit against an existing session:
aw agy prompt --verify-only --session <session_id>
aw oc prompt --audit-only --continue
```

## `aw agy sessions` (was `agy_sessions.py`)

Inspects and lists Antigravity sessions for a project workspace or across all projects. It displays the session ID, start timestamp, last active timestamp, duration, whether the session is currently in use (ACTIVE vs IDLE via file locks), and initial prompt snippet.

The logic is packaged as `agent_workflows.agy_sessions` and the canonical surface is `aw agy sessions`. `tools/agy_sessions.py` is a thin compat shim that forwards to the packaged core, so existing invocations keep working.

### Usage

```bash
# List sessions for current directory:
aw agy sessions            # or: python3 tools/agy_sessions.py

# List sessions for a specific directory:
aw agy sessions /path/to/project

# List all sessions across all projects:
aw agy sessions --all

# Output machine-readable JSON:
aw agy sessions --json
```

## `aw agy view` (was `view-antigravity-jsonl.py`)

Formats Antigravity JSONL event logs as readable, pipe-friendly terminal text.

The logic is packaged as `agent_workflows.agy_view` and the canonical surface is `aw agy view` (with a `view-antigravity-jsonl` subcommand alias). `tools/view-antigravity-jsonl.py` is a thin compat shim that forwards to the packaged core.

### Usage

```bash
# Format a JSONL log (or - for stdin):
aw agy view path/to/log.jsonl      # or: python3 tools/view-antigravity-jsonl.py path/to/log.jsonl

# Only emit records containing some text, and also dump the raw objects:
aw agy view --match tool --raw path/to/log.jsonl
```

## `untrack-workflow-artifacts.py`

`tools/untrack-workflow-artifacts.py` is a backwards-compatible delegating shim that safely migrates a repository's run records from the retired repo-root `workflow-artifacts/` directory to the canonical `.aw/workflow-artifacts/` directory without deleting local files.

The tool delegates to `engine.migrate_root_workflow_artifacts`, which preserves git history using `git mv` (so `git log --follow` reaches past the migration commit), commits the relocation in dedicated path-scoped commits, and untracks the destination files so the framework-owned `.aw/.gitignore` rule (`/workflow-artifacts/`) governs them going forward. Standard repository setup with `aw install` (or `agent-workflows install`) automatically runs this same migration.

### Usage

1. **Dry run (default)**:
   ```bash
   python3 tools/untrack-workflow-artifacts.py
   ```
   Inspects the repository state and prints what would be relocated and untracked. Makes no changes to the repository or working tree.

2. **Apply migration**:
   ```bash
   python3 tools/untrack-workflow-artifacts.py --apply
   ```
   Relocates run records from `workflow-artifacts/` to `.aw/workflow-artifacts/` with history preserved in Git, untracks the records at the new path, and removes the retired directory once empty. Does not create or modify any root `.gitignore`.

3. **Compatibility flag `--commit`**:
   ```bash
   python3 tools/untrack-workflow-artifacts.py --apply --commit
   ```
   Accepted for backwards compatibility. Because the underlying migration already makes its own path-scoped commits for the relocation, `--commit` is a no-op that prints an explanatory note.

### Remediation Guidance for Already-Committed Artifacts

If a repository has previously committed run records from the retired `workflow-artifacts/` path to Git history:

1. **Size the Exposure First**:
   Run the local-leaks sanitizer to assess whether committed records contain sensitive local paths, usernames, or session IDs:
   ```bash
   aw sanitize . --agent
   ```

2. **Remediation Option A: Relocate and Untrack (Recommended)**:
   Run `aw install` or `python3 tools/untrack-workflow-artifacts.py --apply` to migrate run records to `.aw/workflow-artifacts/` and stop tracking future changes. This preserves local files and commit history without rewriting Git history.

3. **Remediation Option B: Git History Rewrite (Optional for Sensitive Exposure)**:
   If committed history contains sensitive credentials or private home paths that must be purged from Git history entirely, use `git-filter-repo` (or BFG Repo-Cleaner) to strip the directory from all commits:
   ```bash
   git filter-repo --path workflow-artifacts/ --invert-paths
   ```
   **WARNING (destructive; run ONLY with explicit human approval):** this REWRITES history, changes every subsequent commit SHA, and requires a coordinated force-push that invalidates all existing clones and open branches/PRs. It is NOT reversible by a normal pull. Do NOT run it automatically or as part of routine remediation; propose it, explain the blast radius, and wait for an explicit human decision before executing (consistent with the toolkit's never-rewrite-history-without-approval posture).

## `aw_upgrade_test.py` (upgrade rehearsal harness)

`tools/aw_upgrade_test.py` rehearses an install, update, or layout migration against a
DISPOSABLE copy of a real repository, so the upgrade path can be exercised on realistic
input before it is run on anything that matters.

It exists because every install test in `tests/` starts from a fresh `git init` or a
hand-seeded legacy tree, so nothing had ever installed OVER a previous version's real
on-disk state. That is the only path a real user takes: nobody gets a fresh install, they
get an upgrade over a tree an older version wrote, plus whatever drift accumulated since
(hand-edited managed blocks, half-finished migrations, stale backups, untracked working
material).

This is a maintainer rehearsal rig, not part of the shipped `aw` surface. It makes no
assertions about what a correct upgrade looks like; it produces evidence a human then
judges. Its observations are labeled as evidence, not verdicts, for that reason.

### Usage

```bash
tools/aw_upgrade_test.py list                    # candidate source repos + versions
tools/aw_upgrade_test.py list --installed-only --size
tools/aw_upgrade_test.py new pysyslib            # copy, upgrade, report
tools/aw_upgrade_test.py new pysyslib --rerun    # run twice to check idempotency
tools/aw_upgrade_test.py new pysyslib --no-run   # copy only; upgrade by hand later
tools/aw_upgrade_test.py new pysyslib -- --to-aw # pass flags through to `aw install`
tools/aw_upgrade_test.py new big-repo --strategy clone
tools/aw_upgrade_test.py sandboxes               # what sandboxes exist
tools/aw_upgrade_test.py probe <sandbox>         # re-probe state (read-only)
tools/aw_upgrade_test.py env <sandbox>           # exports to explore it safely
tools/aw_upgrade_test.py clean --all             # preview; add -y to remove
```

Anything after a bare `--` is passed to `aw install` verbatim, so any flag combination can
be rehearsed without this tool needing to know about it.

Sandboxes are named `<repo>.aw-upgrade-test.YYYYMMDD-HHMMSS/` and are created under a
dedicated sandbox root (see `--dest`, whose default is shown in `--help`) that sits outside
the configured discovery search roots. Use `--sibling` to place one beside its source
instead.

### Copy strategies

- `--strategy full` (default) uses `cp -a`: a faithful copy including `.git`, untracked, and
  gitignored material. Fidelity matters because the installer reads paths a clone would not
  reproduce, such as `.aw/state`, backups, and the install manifest.
- `--strategy clone` uses `git clone --local` plus a real copy of the framework trees, for
  repositories large enough that a full copy is impractical.

Hardlink copying is deliberately not offered. It would be cheap, but any in-place truncation
inside the sandbox would corrupt the source repository.

### The four safety invariants

This tool copies real repositories and runs a mutating installer on them, so each way it
could damage real work is closed by construction and covered by a test in
`tests/test_aw_upgrade_test.py`:

1. **Never mutate the source.** The source is only ever read, and copies never share inodes
   with it. A test writes through a sandbox file and asserts the source is unchanged.
2. **Never push.** A `cp -a` copy inherits `.git` verbatim, including remotes pointing at
   real upstreams. Every sandbox has its remotes removed immediately after the copy and
   before any install runs; removal is verified, a blackhole push URL is configured so a
   re-added remote still cannot reach a network, and sandbox commits get a throwaway
   identity rather than the operator's. A test performs an actual `git push` and asserts it
   fails.
3. **Never pollute the real inventory.** Sandboxes live outside the configured discovery
   search roots, and every `aw` invocation runs with `XDG_CONFIG_HOME` and `AW_HOME`
   redirected into the sandbox, so the user's real config is never written and a sandbox
   never becomes a managed repo. Use `env` to get the same isolation in your own shell.
4. **Never delete anything but a sandbox.** `clean` refuses any directory lacking the
   `.aw-upgrade-test.json` marker, so a mistyped path is refused rather than deleted. No
   flag bypasses that gate.

Sources that are git worktrees are skipped, since a worktree shares its parent repository's
object store and is neither a realistic user scenario nor a safe target.

## `aw pwatch` (was `pwatch.py`)

A generic process-tree watcher and recorder. It monitors and visualizes process trees matching user-defined strings or regular expressions, collapsing redundant sibling processes and same-name threads with box line art and 256-color styling.

The logic is packaged as `agent_workflows.pwatch` and the canonical surface is the top-level `aw pwatch`. `tools/pwatch.py` is a thin compat shim that forwards to the packaged core.

### Usage

```bash
# Watch processes matching a case-insensitive string or bare argument:
aw pwatch python3           # or: python3 tools/pwatch.py python3
aw pwatch -m opencode

# Match with case-sensitive strings (-M) or regular expressions (-R, -r):
aw pwatch -M Python -R '^pytest.*'

# Exclude processes matching strings or regexes (-eM, -em, -eR, -er):
aw pwatch python3 -em pyright

# Record matching processes in the watched tree to JSONL (-rM, -rm, -rR, -rr):
aw pwatch python3 -rm pytest --record-file /tmp/pytest-runs.jsonl
```

### Backwards Compatibility

`tools/watch-agy.py` acts as a convenience wrapper around `pwatch.py` (now the compat shim), defaulting to `-m agy` when invoked without process filter arguments. `tools/watch-runners.py` is the compatibility shim forwarding to `agent_workflows.runners_monitor` (`aw runners`).

### Exit Status

`aw pwatch` (including `--runners --table`) and `aw runners` return:
- `0`: clean exit after `--once` or interrupt via Ctrl-C (SIGINT).
- `143`: terminated by SIGTERM.
- `1`: runtime error (e.g. fatal failure reading `/proc`).
- `2`: command-line argument validation or usage error.

In all cases, the alternate screen is exited and the terminal state is restored cleanly.

## `aw oc runipd` (the OpenCode IPD runner)

The OpenCode IPD runner is a restartable, non-interactive driver for reviewing and executing queues of IPDs, Sets, and plan files. It automatically routes `to-review` plans to OpenCode `/plan-review` (sharing session context across turns) and `approved` plans to full execution. It persists durable run state, session IDs, event streams, decisions, and outcomes under `.aw/records/runs/<run-id>/`.

The runner is packaged in the toolkit as `agent_workflows.runners.oc` (with the companion Antigravity runner packaged as `agent_workflows.runners.agy` under `aw agy runipd` / `tools/ipdrunner/runagy.py`) and is invoked as `aw oc runipd` (alias `aw opencode runipd`), so it works in any environment where `aw` is installed. The old path `python3 tools/ipdrunner/runipd.py ...` still works: it is now a thin compatibility shim that delegates to the packaged runner.

### Usage

Primary (packaged command):

```bash
# Review a to-review plan:
aw oc runipd 20260824-ipdrunner-01-20kok-nis49-harden.ipd.md

# Review all to-review plans in a set using an existing session:
aw oc runipd ipdrunner --session <session_id>

# Execute an approved plan:
aw oc runipd 76fow-gej87

# Execute multiple sets and plans in sequence:
aw oc runipd 84qof-noy34 unifyfileio ipdgates execset

# Inspect run status:
aw oc runipd status --repo /path/to/repo <run-id>

# Resume a run:
aw oc runipd resume --repo /path/to/repo <run-id>
```

`aw opencode runipd ...` is an accepted alias. The legacy source-checkout path continues to work unchanged as a compatibility shim:

```bash
python3 tools/ipdrunner/runipd.py status --repo /path/to/repo <run-id>
```

## `lost_guard_census.py`

`tools/lost_guard_census.py` is a reproducible scanner that audits test suite trims (defaulting to commits `80db6750c` and `19313eed`) to identify properties that lost test coverage and dangling test references in live code comments and documentation.

The tool provides an audit that distinguishes between deliberate code-pin test retirements (tests pinning AST or internal implementation details, which must never be restored per GUIDING_PRINCIPLES P16) and genuine behavioral coverage gaps. It measures test removals across both deleted and modified files using multiset difference, computes reach bounds, and cross-references live backlog items to deduplicate known issues.

### Exclusions and Acknowledged Non-Citations

Axis A scans repository files for test path citations and flags dangling references. To prevent false positives while keeping the audit strict, the scanner defines two non-defect categories:

1. **Placeholders:** Generic illustrative paths used in docstrings, schema examples, and comments. The recognized placeholder set comprises `tests/test_x.py`, `tests/test_extra.py`, `tests/test_foo.py`, `tests/test_secret.py`, and `tests/test_demo.py`.
2. **Acknowledged non-citations (keyed exemptions):** Explicit, reviewed table entries in `ACKNOWLEDGED_NON_CITATIONS` keyed by `(carrying_file, cited_path)` mapping to an explanatory rationale.

What qualifies for an acknowledgement:
- Synthetic fixture literals inside test data or mock objects that construct non-existent test paths to test harness behavior.
- Illustrative placeholders in tool or library documentation.
- Deliberate past-tense historical mentions where surrounding prose already explains that the suite was retired or deleted (and which are already exempted by `tests/test_docs_test_citations.py`).

What does NOT qualify:
- Any present-tense pointer a reader or maintainer is invited to follow or run.

Rule for new exemptions:
A new acknowledgement must always be an explicit, reviewed table entry with a specific carrying file, target path, and reason. Blanket file-level exclusions or regex pattern exemptions are strictly prohibited to ensure every exemption remains auditable and visible.

### Usage

```bash
# Print summary table with counting rules and reach bounds:
python3 tools/lost_guard_census.py --summary

# Run Axis A (dangling test file path citations) and show attribution:
python3 tools/lost_guard_census.py --axis a

# Run Axis B (dangling ::Symbol test citations):
python3 tools/lost_guard_census.py --axis b

# Run code-pin classifier report:
python3 tools/lost_guard_census.py --classifier

# Run backlog deduplication and candidate triage:
python3 tools/lost_guard_census.py --dedupe

# Run all sections:
python3 tools/lost_guard_census.py --all

# Print inventory of uncited deleted files with per-file facts:
python3 tools/lost_guard_census.py --uncited

# Output uncited inventory as JSON for --from-json consumers:
python3 tools/lost_guard_census.py --uncited --format json
```

## `mutation_probe.py`

`tools/mutation_probe.py` tests whether a test selection fails when a named production function is mutated.

### Purpose and Isolation

In-memory mutation via pytest plugins cannot reach behavior exercised through subprocess invocations, such as CLI runs that spawn a fresh Python interpreter. Conversely, mutating tracked files in a shared checkout risks polluting concurrent work. To satisfy both constraints, `mutation_probe.py` creates a disposable detached git worktree in a temporary directory outside the repository. The mutant is applied directly to the worktree disk copy, making it visible to both in-process and subprocess tests, while leaving the invoking checkout untouched. The probe always removes and prunes the worktree when finished.

The probe tests committed `HEAD` only. Uncommitted edits in the invoking checkout are not seen.

### Operators

The tool supports five explicit mutation operators:
- `return-none`: replaces the function body with `return None`.
- `return-true`: replaces the function body with `return True`.
- `return-false`: replaces the function body with `return False`.
- `negate-return`: wraps every `return <expr>` of the function in `not (...)`, leaving nested functions untouched.
- `raise`: replaces the function body with `raise RuntimeError("mutant")`.

### Verdict Classes and Baseline Subtraction

Because test suites may have pre-existing failures, raw failure is not a kill signal. The probe runs the test selection on the unmutated tree to record baseline failures, applies the mutant, and then subtracts baseline failing nodes (`newly_failing = mut_fail - base_fail`). To prevent flaky tests from being counted as kills, newly failing nodes are re-tested against the restored unmutated tree; any node that fails again unmutated is moved to `flaky` and dropped from `newly_failing`.

The tool emits one of six verdicts:
- `killed`: newly failing nodes contain at least one non-collection test.
- `killed-by-import`: all newly failing nodes are collection errors, indicating an import-time call broke.
- `survived`: newly failing set is empty.
- `invalid`: the target qualname is absent, or the operator cannot apply.
- `timeout`: a test run exceeded the configured timeout.
- `error`: baseline XML was missing, or the isolation preflight check failed.

### Positive Controls via `--extra-test`

The `--extra-test COMMIT:PATH` option extracts a test blob from `<COMMIT>^:<PATH>` and writes it into the worktree before running baseline tests. This allows deleted or historical tests to be replayed as positive controls to demonstrate that the test selection is capable of killing the mutant. Overwriting a path at `HEAD` is tracked and reported.

### Measured Cost

A default-selection test run on the full suite takes approximately 200 seconds here. Because a probe runs at least two full passes (baseline and mutant, plus an optional rerun for flaky confirmation), running against the full suite requires roughly 7 minutes. Narrowing the test selection with `-- <pytest args>` is recommended for fast feedback.

### Usage

```bash
# Run a positive control with an extra test:
python3 tools/mutation_probe.py agent_workflows/run_freeze.py::freeze_requirements \
    --op raise \
    --extra-test 19313eed:tests/test_run_freeze.py \
    --format json \
    -- tests/test_run_freeze.py

# Run a probe with targeted test selection:
python3 tools/mutation_probe.py agent_workflows/m.py::is_even \
    --op negate-return \
    -- tests/test_m.py
```

## `deleted_test_replay.py`

`tools/deleted_test_replay.py` is a test replay harness that executes historical or trim-deleted test files against the current tree and reports machine-readable verdicts and per-test outcomes.

### Purpose and Isolation

The harness provides a deterministic, side-effect-free way to execute deleted test files against current code to verify whether historical assertions still hold.

To prevent collisions with concurrent work and ensure tests see repository root imports and root `conftest.py` sandboxing, the tool creates a throwaway detached git worktree of committed `HEAD` in a temporary directory outside the checkout. The replayed test blob is extracted from git (`<commit>^:<path>`) and written at its original repository-relative path inside that worktree. Uncommitted edits in the invoking checkout are not seen. When execution completes, the harness always removes and prunes the temporary worktree and deletes the temporary directory.

### Verdict Classes

Each replayed file receives one of seven closed verdict classes:
- `pass`: all collected tests passed (exit 0).
- `fail`: one or more assertions failed against current code (exit 1).
- `error-import`: test collection failed due to a missing module (exit 2 with `ModuleNotFoundError` or `ImportError`).
- `error-collect`: test collection failed due to another collection error such as a syntax error (exit 2).
- `no-tests`: the test file defines no runnable tests (exit 5).
- `timeout`: test execution exceeded the configured timeout (the child process group is terminated with SIGKILL).
- `error`: pytest internal error, usage error, unexpected termination, or missing test result XML.

### Handoff from `lost_guard_census.py`

The harness integrates directly with `tools/lost_guard_census.py`. Passing `--from-json <inventory.json>` accepts the JSON output generated by `tools/lost_guard_census.py --uncited --format json` and replays every listed path in sequence after any positional paths.

### Usage

```bash
# Replay a single deleted test file:
python3 tools/deleted_test_replay.py 19313eed tests/test_run_freeze.py

# Output machine-readable JSON:
python3 tools/deleted_test_replay.py 19313eed tests/test_run_freeze.py --format json

# Replay an inventory list from lost_guard_census.py:
python3 tools/deleted_test_replay.py 19313eed --from-json uncited_inventory.json --format json

# Run with a custom per-file timeout:
python3 tools/deleted_test_replay.py 19313eed tests/test_run_freeze.py --timeout 60
```

## `replay_coverage_diff.py`

`tools/replay_coverage_diff.py` computes production line coverage differentials between surviving tests and replayed deleted tests to mechanically identify functions and lines whose test guards were lost.

### Purpose and Architecture

When evaluating uncited deleted tests, the tool provides a mechanical way to determine what production behavior a deleted test exercised that surviving tests do not. It runs in two phases:
1. `baseline`: runs surviving tests under `coverage run` with dynamic test contexts and subprocess tracing, producing a `baseline.json` mapping each production function to its covered body lines and reaching test contexts.
2. `diff`: replays deleted test files in detached worktrees via `deleted_test_replay.py` under the same coverage instrumentation, comparing replayed line reach against the baseline to categorize covered lines into `exclusive_lines` and `shared_lines`.

### In-Process vs Subprocess Narrowing

Coverage dynamic contexts record the specific test function names that execute each line of code. For in-process test calls, narrowing mutation probe execution to only the reaching tests is sound: a test that never executes a function body cannot have its outcome altered by mutating that body.

In contrast, reach through an external subprocess (such as CLI command invocations) executes in a separate process where pytest dynamic context tracking is unavailable, recording only the empty context. Functions covered only through child processes are flagged with `subprocess_only: true` in `baseline.json`. These functions cannot be narrowed safely and must be probed against the full selection.

### Audit-Time Dependency and Temp-Dir Rule

The script is an audit-time tool. The `coverage` package is not declared as a runtime or shipped test dependency. If `coverage` is not installed, the tool refuses execution with exit code 2 and prints an installation message.

All coverage databases, process start files, and combined data are kept strictly in temporary directories outside the repository tree and cleaned up after execution. No `.coverage*` files are ever left in the repository.

### Baseline Validation and Performance

A baseline is valid only for the exact git `HEAD` commit it records. Because line numbers are only comparable on the same tree, `diff` refuses with exit code 2 if `baseline.json`'s `head` differs from current `HEAD`.

In validation (V-01), computing the baseline over the surviving test selection with pytest-xdist completed in 1043.18 seconds (approximately 17.4 minutes), measuring 4136 production functions of which 115 were marked `subprocess_only`.

### Usage

```bash
# Generate baseline coverage for the current tree:
python3 tools/replay_coverage_diff.py baseline --out /tmp/base

# Run baseline serially or pass targeted pytest arguments:
python3 tools/replay_coverage_diff.py baseline --out /tmp/base -- -p no:xdist tests/test_m.py

# Diff a deleted test file against the baseline:
python3 tools/replay_coverage_diff.py diff 19313eed tests/test_run_freeze.py --baseline /tmp/base

# Output machine-readable diff JSON:
python3 tools/replay_coverage_diff.py diff 19313eed tests/test_run_freeze.py --baseline /tmp/base --format json

# Diff an entire inventory list from lost_guard_census.py:
python3 tools/replay_coverage_diff.py diff 19313eed --from-json uncited_inventory.json --baseline /tmp/base --format json
```

## `regen_agents_block.py`

`tools/regen_agents_block.py` regenerates the managed `<!-- aw:block -->` region of this repository's `AGENTS.md` from the generator (`engine.agents_managed_sections("aw")`) and re-records the section hashes in `.aw/system/managed-sections.json`.

### Purpose

In this repository, changes to pointer or reporting prose land as joint generator-plus-`AGENTS.md` commits where the full installer (`aw install .`) is not run. This repo-local tool provides a safe, focused path that rewrites only the managed block region between `<!-- aw:block -->` and `<!-- /aw:block -->`, keeping foreign header and footer text intact, and records updated section hashes in the manifest through `engine.merge_aw_block`. It never touches `GEMINI.md` or unrelated manifest entries.

### Exit Codes

- `0`: Success. The managed block and section hashes are up to date (or were cleanly reconciled).
- `1`: Staleness detected under `--check`. Text or section hash records are out of step.
- `2`: Refused. The file contains ambiguous block markers, legacy markers, drift (missing closer with trailing text), unknown section slugs, or declined tombstones.

### Usage

Direct script invocation places the script's checkout root at `sys.path[0]` before importing `agent_workflows`. When you run the script directly inside a linked git worktree, it imports that worktree's `agent_workflows` package instead of the main checkout's editable install or a competing `PYTHONPATH` entry.

```bash
# Check if AGENTS.md or manifest records are stale (exit 1 if stale, 0 if current):
python3 tools/regen_agents_block.py --check
python3 -m tools.regen_agents_block --check

# Reconcile AGENTS.md managed block and manifest records in place:
python3 tools/regen_agents_block.py
python3 -m tools.regen_agents_block

# Run against a specific repository root directory:
python3 tools/regen_agents_block.py --dir /path/to/repo --check
python3 -m tools.regen_agents_block --dir /path/to/repo --check
```

## `fixture_codemod.py`

`tools/fixture_codemod.py` is a standalone maintenance tool that converts inline legacy metadata fixtures in Python test modules into calls to the shared record builder (`tests/record_builder.py::RecordBuilder(..., text_only=True)`).

### Purpose

During Phase B of the metadata-store migration (spec `45xew-rij49`, section 6), test fixtures must be produced by one shared record builder so that switching the on-disk record format later requires changing only the builder. Manually editing hundreds of test modules is slow and error-prone. `tools/fixture_codemod.py` parses Python test modules with `ast`, locates string-literal sites matching the F-01 legacy metadata pattern (bullet fields such as `- Id:` and `- Status:`, `## Workflow history`, `aw-prompt` comments, and YAML research headers), classifies every site as either a planned rewrite or a refusal with a disposition (`hand` or `legacy-kept`), and rewrites planned sites in place without altering surrounding source bytes.

Deliberately invalid metadata values (for example `- Status: EXECUTED` or `- Priority: bogus`) are not refused. The tool routes them through `RecordBuilder`'s `raw_fields=` argument and classifies those rewrites as `invalid-input`.

### Modes

The tool requires one of three mutually exclusive mode flags:

1. **Dry run (`--dry-run [--format table|json] <paths...>`)**:
   Parses each target module or directory of `.py` files, plans rewrites and refusals, and prints either a human-readable table (default) or a JSON report. Writes nothing to disk.
2. **Apply (`--apply [--format table|json] <paths...>`)**:
   Rewrites each planned site in place using exact AST byte offsets, inserts `from tests.record_builder import RecordBuilder` once if absent, proves per-module behavioral equivalence, and emits the report with before and after outcome-list hashes per module. Running `--apply` a second time over already-rewritten modules makes zero changes (idempotent).
3. **Census Markdown (`--census-markdown <paths...>`)**:
   Runs static dry-run analysis over the target modules and prints a Markdown summary table with one row per module and a totals row, counting sites, rewrites, `invalid-input` rewrites, each refusal reason code, `hand` totals, and `legacy-kept` totals.

```bash
# Inspect planned rewrites and refusals without modifying files:
python3 tools/fixture_codemod.py --dry-run --format table tests/test_backlog_handoff_close.py

# Emit machine-readable JSON dry-run output:
python3 tools/fixture_codemod.py --dry-run --format json tests/test_backlog_handoff_close.py

# Apply rewrites with mandatory per-module equivalence proof:
python3 tools/fixture_codemod.py --apply --format json tests/test_backlog_handoff_close.py

# Generate a Markdown census table across multiple test modules:
python3 tools/fixture_codemod.py --census-markdown tests/test_backlog_handoff_close.py tests/test_check_engine.py
```

### Refusal Reason Codes

Every site the tool leaves untouched receives one of seven reason codes and one disposition (`hand` for manual conversion in a batch item, or `legacy-kept` for sites that stay in legacy form on purpose):

| Reason code | Disposition | Meaning |
|---|---|---|
| `dynamic-construction` | `hand` | The text is built by concatenation, a conditional expression, formatting, `.join(...)`, or an f-string placeholder that holds a whole line (for example `f"{br_line}"`), so no field-by-field mapping is statically known. |
| `unsupported-shape` | `hand` | The record type cannot be inferred from the heading or written path, a field is unknown to the registry, or the builder call requires a repository root not bound by a simple name in scope. |
| `not-equivalent` | `hand` | Apply mode rewrote the site and the module's pytest outcome list changed, so the tool reverted the site during equivalence bisection. |
| `legacy-format subject` | `legacy-kept` | The module or test function exercises legacy grammar directly (the F-03 excluded list, `*legacy*`, `*m0001*`, `*migrat*`, `test_front_matter_loose*`, `test_selector_two_dialect*`, or `test_history_block_bounding*`). |
| `displayed-output assertion` | `legacy-kept` | The site is the expected text in an assertion over command output (such as `stdout`, `stderr`, or captured CLI output). |
| `setter-byte assertion` | `legacy-kept` | The site is the expected text in an assertion over a record file's on-disk bytes. |
| `body prose` | `legacy-kept` | The matching bullets appear in body prose rather than record metadata (for example open-question `- Status: open` rows). |

### Mandatory Equivalence Proof in `--apply` Mode

The equivalence proof in `--apply` mode is always enabled and cannot be turned off. For each module with at least one planned rewrite, `--apply` enforces the following rule:

1. Before editing the file, run pytest deterministically with the batch-rule flags (`python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 -rA <module>`), extract and sort every per-test outcome line (`PASSED`, `FAILED`, `ERROR`, `SKIPPED`, `XFAIL`, `XPASS`, stripping trailing failure summaries), and compute its SHA-256 hash.
2. Apply all planned rewrites to the module and run the same pytest command again.
3. If the sorted outcome list matches the baseline, keep the rewrites and record identical `before_hash` and `after_hash` values.
4. If the sorted outcome list differs, restore the original file bytes and bisect the planned rewrites by halving. Keep only subsets that preserve the exact baseline outcome list, isolate each breaking site, revert it, and classify it as `not-equivalent` (`hand`).
5. Fail closed: if an unexpected error or interruption occurs, or if a final verification pass does not match the baseline, restore the original file bytes so no unproved edit remains on disk.

## `aw-model-compare` (side-by-side model comparison harness)

`aw-model-compare` (`agent_workflows/model_compare.py`) runs one host-neutral `agent-workflows` runner command across multiple models against an identical point-in-time snapshot of a repository, saves each model's run directories and compact git diffs, and removes all temporary clones and git worktrees when done.

### Usage

```bash
# Compare saved aw profiles and inline host:model[@level] specs on a review command:
aw-model-compare run -m opus gem agy:gemini-helium-high@high -- review 23qup-qot76 32wub-tic83

# Run models from a JSON or line-based models file in parallel (-j 3), including uncommitted tracked edits:
aw-model-compare run --models-file models.json -j 3 --with-uncommitted -- run 12bab-cac34

# Include non-ignored untracked files in the point-in-time snapshot:
aw-model-compare run -m opus agy:gemini-helium-high@high --with-untracked -- review 23qup-qot76

# Preview the snapshot plan and per-model commands without launching any model:
aw-model-compare run -m opus gem --dry-run -- review 23qup-qot76

# List saved comparisons and disk sizes:
aw-model-compare list

# Preview and run marker-gated cleanup (requires --apply or -y to delete):
aw-model-compare clean --work-only --apply
aw-model-compare clean --strip-sessions --apply
aw-model-compare clean --all --older-than 14 --apply
```

### Saved Layout and Safety Boundaries

- Comparisons are saved under `.aw/workflow-artifacts/model-comparisons/<compare-id>/` by default (overridable via `--out` or `AW_MODEL_COMPARE_ROOT`). `.aw/.gitignore` already ignores `/workflow-artifacts/`.
- Each comparison directory contains `.aw-model-compare.json` (safety marker and manifest), `summary.md`, and `models/<slug>/` with `result.json`, `console.log`, `runs/run-*/` (directly inspectable via `aw runs <path>`), `changes.diff`, `changes.bundle`, optional `dirty.diff`, optional `dirty-untracked.json` and `dirty-untracked/` (untracked non-ignored files created before a crash or failure, copied with path containment and without dereferencing symlinks that escape the clone), and optional `parked/` patches (with collision-free names).
- The source repository, its index, and its git object store are never modified. Working-tree snapshots (`--with-uncommitted`, `--with-untracked`) build a synthetic commit inside the temporary bare snapshot only and exclude the active comparison output directory. If snapshot creation fails or is interrupted before model execution begins, `.work/` and the unstarted comparison directory are removed automatically.
- During main-thread execution, `SIGTERM` stops active child process groups, harvests partial model artifacts, and removes temporary clones and worktrees cleanly before exiting with status 130.
- Every disposable clone has all git remotes removed and `url.*.pushInsteadOf` poisoned before execution. Repositories with non-`repository` `records_backend` (such as `companion` or `home`) or invalid project configuration are refused fail-closed.
- `aw-model-compare clean` refuses to delete any directory that does not contain a valid `.aw-model-compare.json` marker file. When `--older-than <days>` is supplied, the age cutoff applies to both explicit targets and discovered bundles; negative, non-finite, or out-of-range values exit with status 2.
- Host CLIs (`opencode`, `agy`, `kiro-cli`, `codex`) also write session history into their own user-home stores outside the repository; `aw-model-compare` never modifies those global stores.

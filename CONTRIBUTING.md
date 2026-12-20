# Contributing

This repo's value is disciplined, honest documentation, so the one rule that matters
most is: keep the docs in sync with what the framework actually does.

## Adding a workflow: the guided way

The fastest path is the `/aw-scaffold` wizard (`.aw/system/workflows/scaffold/scaffold.md`):
it asks what to create (an `assess-*` lens, a standalone workflow, or a command),
generates it from the existing pattern, wires the manifest, and regenerates the shims.
The manual checklist below is what `/aw-scaffold` automates: follow it if you prefer to do
it by hand.

## Doc-sync checklist: when you add or rename a workflow

The authoritative rules for how workflows are structured live in `ARCHITECTURE.md`
(see its "Capability layout" section) and `.aw/system/workflows/index.md` (the manifest
format). Do not restate those here; follow them, and use this as the step list:

1. Add or rename the workflow subdirectory under `.aw/system/workflows/<capability>/`.
2. Update the manifest row(s) in `.aw/system/workflows/index.md` (keep the
   `command | body | lens | description` columns stable).
3. For an `assess-<concern>` concern, add the lens file under
   `.aw/system/workflows/assess/lenses/`; for an `advise-<persona>` persona, add the charter
   under `.aw/system/workflows/advise/personas/`. Add the catalog row and reference the file
   in the manifest `lens` column. These catalog rows collapse into the single `/aw-assess`
   and `/aw-advise` commands (they do not each get their own shim).
4. Regenerate the per-tool slash-command shims by running the installer
   (`install-workflows.py`, at the repo root); do not hand-edit the generated shims in
   `.opencode/commands/` or `.claude/commands/`.
5. Confirm `README.md` and `ARCHITECTURE.md` still describe the current set accurately.
6. If a decision changed the design, add a dated entry to `DECISIONS.md`. Never rewrite
   existing dated entries to match a later layout; the log is history (see
   `GUIDING_PRINCIPLES.md` P4).

## File Classification and Ownership

To keep the repository clean and avoid accidental commits or drift, every file belongs to a defined category and owner tool:

| Category | Locations | Git Policy | Managing Tool |
|---|---|---|---|
| **Source** | `agent_workflows/`, `tools/`, `.aw/system/workflows/`, `tests/` | Tracked | Developers / git |
| **Generated** | `.opencode/commands/`, `.claude/commands/`, `.aw/system/VERSION`, `AGENTS.md` (managed region) | Tracked | `aw install`, `make version-file`, `python3 -m tools.regen_agents_block` |
| **Records** | `.aw/records/` (`plans/`, `specs/`, `research/`, `backlog/`, `comms/`, `prompts/`) | Tracked (or companion-routed) | `aw ipd`, `aw backlog`, `aw research`, `aw specs` |
| **Config** | `.aw/config/config.json`, `.aw/config/local-leaks-allowlist.toml` | Tracked | `aw config`, `aw sanitize --configure` |
| **Local Config** | `.aw/config/local.json`, `~/.config/agent-workflows/` | Gitignored | `aw config`, user edits |
| **Runtime / State** | `.aw/state/` (`scratch/`, `durable/`, migration journals) | Strictly gitignored | `aw migrate-layout`, `aw install` |

### Regenerating Derivative Artifacts

Never hand-edit generated files. Use the owning CLI verb:

- **Managed AGENTS.md block (`<!-- aw:block -->` region) and its section hashes**: `python3 -m tools.regen_agents_block` after any change to the generator (`engine.agents_pointer_prose`, `reporting_contract`); never edit the region by hand or script it directly.
- **Command Shims (`.opencode/commands/`, `.claude/commands/`)**: `aw install .` or `python3 install-workflows.py`.
- **Plans and Research Manifests**: no longer generated. `aw index` writes no `INDEX.json` or
  `INDEX.md` file. `aw index rebuild` rebuilds the local cache (`.aw/state/index.db`, gitignored,
  never committed); `aw index <type>` (for example `aw index plans`) and `aw research index` are
  aliases of it.
- **IPD Checklists and Verification IDs (`E-*`, `V-*`)**: `aw ipd sync <plan.md>`.
- **Version Metadata (`.aw/system/VERSION`)**: `make version-file VERSION=<X.Y.Z>`.

## Git hooks (install THREE hook types)

The local hooks are managed by `pre-commit`. Install them with:

```bash
pre-commit install
```

That installs all THREE hook types this repo declares in `.pre-commit-config.yaml`
(`default_install_hook_types: [pre-commit, pre-merge-commit, pre-push]`), writing
`.git/hooks/pre-commit`, `.git/hooks/pre-merge-commit`, and `.git/hooks/pre-push`.

**If you cloned or set up this repo before the `pre-push` type was added, re-run
`pre-commit install`.** `pre-commit` writes one hook script per installed type at install time, so
adding a hook type to the config changes only what a FRESH install produces; it cannot retrofit an
existing clone. Until you re-run it, your clone has only the previously installed hook scripts. Verify
with `ls .git/hooks/` (or `ls "$(git rev-parse --git-common-dir)/hooks"`) and expect to see all three scripts.

Why the stages matter:
1. `pre-commit`: runs formatters, linters, leak checks, and plan status change gates on every staged commit.
2. `pre-merge-commit`: runs for an automated `git merge` that creates the merge commit itself. The `ipd-executed-transition-gate` hook (which refuses a raw, non-`aw ipd finalize` plan-to-`executed` transition) is registered for both stages, so without this hook script an automated merge carrying a plan into `.aw/records/plans/executed/` is not gated at all.
3. `pre-push`: runs the thorough test suite (`python3 -m agent_workflows suite --thorough`) before git push. This is local feedback to catch regressions before they reach CI or remote branches. It is skippable with `--no-verify` and is not an authority boundary (CI and branch protections are the authority). Because `aw suite` caches results, an unchanged tree runs instantly from cache.

Two honest limits: `pre-merge-commit` does not run for a fast-forward merge (no commit is created), and on a conflicted-then-resolved merge git runs `prepare-commit-msg` and `commit-msg` instead, though the final `git commit` there is covered by `pre-commit`. As always these are LOCAL, best-effort hooks; `aw check` and `aw doctor` are the deterministic backstop.

Merging a lane on which `aw ipd finalize` genuinely ran is ACCEPTED by that gate: it looks for the
`lifecycle(<id6>): finalize` commit on the incoming side of the merge. You should not need
`--no-verify` to integrate a finalized lane. If the gate refuses one, treat it as a finding to report
rather than a hook to skip.

## Secret scanning

Committed secrets and PII/PHI must never enter this repo, including its git history.

- **CI enforces it:** `.github/workflows/secret-scan.yml` runs `gitleaks` (full history)
  on every push and pull request.
- **Scan locally before pushing:** run `gitleaks detect --source . --no-banner`, or the
  built-in `python3 .aw/system/workflows/assess/tools/scan_secrets.py --repo .` (a
  dependency-free safety net that also auto-uses gitleaks/detect-secrets if installed).
- **False positives:** add the finding's fingerprint (printed by gitleaks) to the
  `.gitleaksignore` baseline at the repo root. Do not suppress a real secret: rotate
  it at the provider first, then purge it from history (`git filter-repo`/BFG).
- For a deeper pass, run `/aw-assess secrets`.

## No local leaks in tracked files (DECISIONS D92, D93)

This is a public package and repo. No tracked file may embed the maintainer's local
filesystem layout, other local accounts, private repo names, hostnames, session ids, or
personal handles: use a portable placeholder, a repo-relative path, or `$HOME`/a config
value instead. The only tolerated personal identifiers are the public author email and the
public repo origin URL. This class of leak is NOT caught by secret scanners (gitleaks etc.).

- **Check it yourself:** `aw check-local-leaks .` (working tree),
  `aw check-local-leaks . --history` (git history, bounded with `--max-commits N`),
  `aw check-local-leaks . --wheel dist/<built>.whl` (the shipped surface). Without the CLI:
  `python3 -m agent_workflows check-local-leaks .`. For an interactive pass that enumerates
  emails/usernames and asks which are intended-public, run `/aw-assess local-leaks`.
- **Fix helper:** `aw sanitize . --fix --dry-run` previews rewriting all three home directory
  classes (POSIX `/home/<user>`, macOS `/Users/<user>`, and Windows `<drive>:\Users\<user>`
  or `<drive>:/Users/<user>`, preserving the drive prefix) to `~` (drop `--dry-run` to apply;
  interactive per file unless `--yes`). Identity/private-repo/
  session tokens have no safe generic rewrite and are reported for manual editing, never auto-changed.
- **Enforced:** a pre-commit hook and `tests/test_local_leaks.py` run the same unified
  `agent_workflows.leak_sanitizer` engine (`local_leaks` re-exports it, DECISIONS D96); the
  `local-leaks` CI workflow is the push-time backstop.
- **Allowlist:** add genuinely-public values to `.aw/config/local-leaks-allowlist.toml` (committed,
  travels, CI-deterministic). Your own machine-specific tokens go in the never-committed
  `~/.config/agent-workflows/local-leaks-hints.json`. Never weaken the patterns to hide a real leak.
- **Configure interactively:** `aw sanitize --configure` walks you through both files (allowlist,
  the IP and hostname toggles, and your personal hints), explains each control, shows a diff, and
  writes only on confirmation. Re-runnable and safe; needs an interactive terminal.

## Self-tests (run before pushing tool changes)

The framework's Python code has automated tests written as stdlib `unittest.TestCase`
(consistent with the tools themselves). If you change any of the mechanical parts, the
`agent_workflows/` package (installer/CLI engine, config, discovery, versioning, term, comms, plans,
layout migration, pypi_links) or the workflow tools (`scan_secrets.py`, `run_checks.py`, `bench_env.py`, `setup_tools.py`,
`normalize_plan_names.py`), run the routine suite. The canonical command is:

```bash
make test
```

`make test` (or bare `python3 -m pytest`) runs the core test tier (budgeted under 30s wall time on 6 workers) that covers every first-party module and declared leaf command. The core tier is the runner merge gate. The budget is not enforced when the 1-minute load average exceeds the CPU count, and the budget banner prints the measured load. Running an explicit path (e.g. `python3 -m pytest tests/test_core_tier_selection.py` or `python3 -m pytest tests/`) runs everything non-slow in that path without marker deselection. Run `make test-all` or `aw suite --thorough` for the thorough tier (used before git push, in CI, and before release). Install the test dependencies with `pip install '.[test]'`.


If you need the guaranteed no-dependency serial runner (for a minimal environment, or to
debug a test-ordering/isolation issue), use:

```bash
make test-serial   # i.e. python3 -m unittest discover -s tests -t .
```

Because `unittest` does not load `conftest.py`, it loses that runner's role scrub and `PYTHONPATH` pin, which is why the serial runner is for the isolation-debugging purpose already stated here and tests spawn the CLI only through `tests/support.run_cli`.

### Core-tier marker authoring

Assign module-level `pytestmark = pytest.mark.core` only to fast, in-process pure-unit test modules. For heavy suites that spawn subprocesses, allocate a pseudo-terminal (PTY), exercise multi-host runners, or create git worktrees, apply per-test `@pytest.mark.core` only to 1 to 3 fast behavioral invariants (matching `tests/test_attributable_typecheck.py`) so the remaining heavy tests stay in the thorough tier. Do not place blanket module-level `pytestmark = pytest.mark.core` on heavy integration files. When you add or adjust `core` markers, verify with `python3 -m tests.tools.core_measure` and `python3 -m pytest -p tests.tools.leaf_probe` that every thorough-covered `agent_workflows/` module keeps non-zero core coverage, every declared `aw` command leaf stays driven, and bare `python3 -m pytest` finishes under the 30.00s wall-time budget.

### Wall-time budget enforcement (`aw suite` vs. bare `python3 -m pytest`)

`aw suite` and runner merge gates default `AW_CORE_BUDGET_ENFORCE=0` in `agent_workflows/suite_cache.py::build_suite_child_env` so host load never rejects a correct tree. Under `aw suite`, a core-tier overrun prints a warning and exits 0 when all tests pass, unless the caller explicitly sets `AW_CORE_BUDGET_ENFORCE=1`.

Bare `python3 -m pytest` and `make test` enforce `conftest.py`'s 30.00s core-tier wall-time budget on unloaded hosts with 12 or more CPUs, exiting 1 if wall time exceeds 30.00s. Enforcement demotes to a warning when the host has fewer than 12 CPUs, when the 1-minute load average exceeds the CPU count (printed in the budget banner), or when `AW_CORE_BUDGET_ENFORCE=0` is set. In plan validation (`V-*`) items, specify bare `python3 -m pytest` when you require correctness plus 30.00s budget enforcement, or specify `aw suite` when you require a load-immune cached correctness gate.

### Test tier measurement tooling

To audit test tier coverage across `agent_workflows/` modules:

```bash
python3 -m tests.tools.core_measure --out .aw/state/coverage
```

This runs core (bare) and thorough (`tests/ -m ''`) under `coverage run` with branch coverage and reports statement and branch coverage per module.

To measure which declared `aw` command leaves are driven by tests:

```bash
python3 -m pytest -p tests.tools.leaf_probe
```

This plugin instruments in-process and subprocess command dispatches and reports total driven leaves against `command_surface.get_declared_leaves()`.

### Per-test coverage and classification tooling

To measure per-test dynamic line and branch coverage across the test suite with subprocess context propagation:

```bash
python3 -m tests.tools.percov_run --out .aw/state/percov/<label>
```

Subprocess attribution relies on `patch = subprocess` in coverage configuration and `tests.tools.covctx_plugin`. Output directories under `.aw/state/` are scratch and not committed. Runtime is about 1.3 to 2x an uninstrumented full run.

To analyze per-test unique lines, unique arcs, and subset relationships:

```bash
python3 -m tests.tools.percov_analyze .aw/state/percov/<label>
```

To compare current coverage against a baseline directory and detect lost lines or branches:

```bash
python3 -m tests.tools.percov_analyze .aw/state/percov/<label> --compare .aw/state/percov/baseline
```

To scan test modules for structure-pin candidate patterns:

```bash
python3 -m tests.tools.pinscan
```

To classify tests and modules into keep, consolidate, speed-up, or delete candidates:

```bash
python3 -m tests.tools.classify .aw/state/percov/<label>
```

The suite covers the installer/CLI (fresh install, idempotent re-run, prune of
stale/legacy shims, legacy-layout migration, dry-run, the catalog-row collapse and the
`assess-all` prefix exception, `install`/`setup`/`uninstall`/`list`/`status`, `--version`),
the config and repo discovery, git-tag versioning, the accessible terminal helper, the
wheel packaging (ship-vs-dev), the secret scanner (planted secret in tree AND history,
redaction, clean-repo zero), the check runner (classification, the safety denylist under
`--yes`, honest pass/fail), the env tool, `setup_tools`, the layout migration engine,
and the plan-filename normalizer. The framework's own
`verify` workflow discovers and runs them. Test only the mechanical parts, not the
instruction prose (prose is reviewed by `/aw-assess prose`, not unit-tested).

## Static type checking

To run static type checking across the `agent_workflows/` package:

```bash
make typecheck
```

This runs `python3 -m mypy agent_workflows` using the configuration in `pyproject.toml`. Static type checking is enforced in CI on pull requests and pushes to `main` via the fail-closed `typecheck` job.

The baseline is triaged rather than clean-by-nature: existing findings are suppressed using per-line `# type: ignore[<code>]` comments with inline reasons explaining each checker limitation, platform or version condition, or benign re-annotation, so future maintainers understand and can revisit those judgements.

The gate has five honest limits:
1. Ten error codes are disabled (`arg-type`, `attr-defined`, `assignment`, `misc`, `union-attr`, and related completeness codes) to focus signal on callable and return defects; whole families of annotation issues are not caught.
2. The checker targets Python 3.10, so Python 3.9-only incompatibilities are invisible even though 3.9 is the project's declared floor.
3. The check runs in CI only; local commits and merges are not blocked by a git hook.
4. Only `agent_workflows/` is checked; `tests/` and helper tools are unchecked.
5. The clean baseline is defined relative to the pinned environment (`mypy>=1.18,<3` and `filelock>=4` in the test and dev dependency sets); environments resolving different dependency versions (such as `filelock` 3.x) may report different findings.

## Authoring conventions

- Match what the software does today; do not document aspirations
  (`GUIDING_PRINCIPLES.md` P2).
- Keep each policy or rule in exactly one canonical place and link to it, rather than
  duplicating it (P8).
- Do not use em or en dashes in USER-FACING prose you author (READMEs, CHANGELOG, and
  docs meant for end users); use hyphens or parenthetical dashes. The point is to keep
  user-facing text from reading as machine-written. This does NOT apply to internal or
  AI-facing artifacts (IPDs/plans, research findings, prompts, specs, walkthroughs, commit
  messages, code comments); spend no effort avoiding dashes there.
- The standing agent execution contract (commit only your own files path-scoped, never
  `git add -A`/bare/`-a`, never push without an explicit human request or directive to do so; paste the actual runner output when you claim tests
  passed; review-means-read-only; never change what a plan in `executed/` records, though a
  dated history line pointing at later work may be appended) lives
  in the managed `AGENT-WORKFLOWS` block in `AGENTS.md`. That block is the canonical home;
  this file and the `.aw/records/plans` README point at it (D69).
- Output conventions (`GUIDING_PRINCIPLES.md` P14): human TTY output is concise, aligned,
  and scannable via the `Term` helper (bold-colored words, bracketed fixed-width severity
  labels `[ERROR]`, `[WARN ]`, `[INFO ]`); non-TTY machine output routes through universal
  machine flags (`--agent` / `--json`) for parseable stream output.
- Tests depending on the live checkout or environment: follow the canonical decision
  rule in `GUIDING_PRINCIPLES.md` P16 ("When tests depend on the live checkout or
  environment").
- Tests assert behavior, never code structure: follow `GUIDING_PRINCIPLES.md` P16
  ("Test outcomes and behavior, never code structure or text").
- Tests reading markdown sections: a test that locates a section by a marker must establish where the section ends; use `tests/support.py` (`section`, `final_section`, `section_lines`) rather than reading to end of input.
- Tabulated and table-driven tests: follow the conventions in `GUIDING_PRINCIPLES.md`
  P16 ("Tabulated and table-driven tests (accumulate versus subTest)") for the row
  shape, the mandatory `why` column, when to tabulate, and runner-dependent row
  verdicts.
- Comparing run-queue item status: when checking an item's status against a terminal status token, include the canonical spelling or canonicalize through `runner_shared.canonical_terminal_status`. CI refuses new bare comparisons against the eight retired legacy tokens (`substantially-complete`, `failed-safely`, `dependency-blocked`, `integration-blocked`, `merge-conflict`, `merge-needs-human`, `merge-refused`, `not-attempted`). The two ambiguous tokens `blocked` and `partial` are deliberately not policed by this rule because they collide across multiple unrelated vocabularies. Run `python3 tools/dead_status_token_scan.py` before committing to verify that your changes introduce no dead legacy status token comparisons.

## Adding a CLI command: the output-contract checklist

Every leaf command MUST honor the dual-audience output contract. Before you land a new leaf,
walk this list (the declaration guard in `tests/test_command_surface_declarations.py` enforces it,
and an undeclared leaf fails CI):

1. Route through the boundary. Resolve the audience with `select_output(args)` and render the
   typed `CommandResult` through `get_renderer(context)`. Do not `print` results directly.
2. Populate a `CommandResult`. Set `status`, `exit_code` (0 clean / 1 findings / 2 cannot-run),
   `summary`, and the fact lists (`diagnostics`, `changes`, `evidence`, `next_actions`). Never
   claim a positive outcome with `verified=False` or an incomplete non-preview state.
3. Declare the leaf. Add a `CommandDeclaration` to `COMMAND_INVENTORY` in
   `agent_workflows/command_surface.py` (command class, human recipe, agent record kind,
   mutation gate, legacy flags, exit contract). The harness asserts zero undeclared leaves.
4. Support the flags. Read verbs support `--agent` and, where a machine consumer benefits,
   `--json`; all verbs honor `--no-color`. Conflicting explicit format flags exit 2.
5. Streams. Write results to stdout; write progress and cannot-start diagnostics to stderr;
   catch `BrokenPipeError` and exit cleanly.
6. If the leaf is safe to run read-only in the repo, add it to `LIVE_SAFE_LEAVES` in
   `tests/conformance_matrix.py` so the harness exercises it. Currently, membership exercises
   exit-code parity via `tests/test_exit_contract_conformance.py::test_live_safe_leaves_exit_contract_membership_cheap`
   (default-collected) and `test_live_safe_leaves_exit_contract_membership_heavy`
   (marked `slow`, which runs in CI under `continue-on-error: true`). Per-leaf `--help`, usage-error,
   `--no-color`, and non-vacuous fact parity are enforced by `tests/test_live_conformance_sweep.py`.
   Renderer-level ANSI-free agent streams and fact-parity are enforced by `tests/test_cli_quality_gates.py`,
   with live agent output also verified across read/check leaves by `tests/test_agent_surface_conformance.py`.
   Tree-wide `--help` and usage-error floors are asserted in-process by
   `tests/test_exit_contract_conformance.py`.
7. Docs. If the leaf introduces a new output shape, note it in the
   [Human TTY guide](docs/cli-human-guide.md) and the
   [Agent protocol reference](docs/cli-agent-protocol.md); the contract itself is in
   [docs/cli-output-contract.md](docs/cli-output-contract.md).
8. Empty, Loading, and Error States. Query, search, and list verbs MUST use
    on zero matches to echo active
   filters and suggest a next step; mutation verbs MUST report applied changes or dry-run
   previews clearly with non-silent errors (see
   [docs/cli-output-contract.md#11-empty-loading-and-error-state-ux-convention](docs/cli-output-contract.md#11-empty-loading-and-error-state-ux-convention)).

## Versioning

The framework uses git-tag-driven semantic versioning (baseline `v1.0.0`; DECISIONS
D44/D46). `.aw/system/VERSION` is a DERIVED artifact generated from the git tag by
`agent_workflows/versioning.py`. Do NOT hand-edit it. To cut a new release, use the BAKE-THEN-TAG order
(DECISIONS D75): on a clean tree run `make version-file VERSION=<X.Y.Z>` to write the
resolved semver into `VERSION` (e.g. `1.2.1`) and stamp the `.aw/system/workflows/index.md`
version header from it, COMMIT that, and THEN create the annotated tag
(`git tag -a vX.Y.Z -m ...`) so the tagged tree already carries a `VERSION` matching its
tag. Do NOT tag first and regenerate afterward. See `RELEASING.md` for the
full release policy.

## Packaging and the CLI (DECISIONS D46)

The distributable is a wheel built with `hatchling` (a dev/build-time dependency; the
only runtime dependency is `filelock`, permitted per DECISIONS D138 where minimization
is a principle rather than an absolute prohibition). The importable package is
`agent_workflows/`; the shipped workflow tree (`.aw/system/`) is included as package
data via `force-include`, mapped into the wheel under `agent_workflows/_data/`.
The console scripts `agent-workflows` / `aw` / `agentwf` all point at
`agent_workflows.cli:main`.

- **Dev install:** `pip install -e .` exposes the `aw` CLI against your working tree.
- **Build a wheel:** `python -m build --wheel` (needs `pip install build`). The
  ship-vs-dev boundary is enforced by `tests/test_packaging.py`, which asserts the wheel
  contains only the package + `_data` tree and NONE of `tests/`, `.aw/workflow-artifacts/`,
  the source `.aw/records/` tree (docs, plans, prompts), or the meta docs, and that the
  unconditional runtime dependency set is pinned to exactly the one allowlisted entry (`filelock`).
- **CLI vs the LLM `/aw-setup-repo`:** the CLI does the deterministic, multi-repo, host-level
  work (install/update, config, discovery, fixed setup artifacts); the LLM
  `/aw-setup-repo` workflow does the stack-tailored, judgment layer. They complement each
  other, and `aw` points the user at `/aw-setup-repo`.
- **Publishing to PyPI is a separate, credentialed, user-gated step** (`twine upload`); it
  is intentionally NOT part of the normal build/test flow.

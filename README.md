# agent-workflows

Reusable, installable **agent workflows** for AI coding assistants (OpenCode, Claude
Code, Codex, Cursor, Antigravity, and others). Drop them into any repo and your AI
agent can run a deep pre-release review, review a plan before you build it, set the repo
up with security best practices, or assess one specific concern (security, performance,
accessibility, tests, secrets, etc.) and propose a plan.

The workflows are plain instruction files plus a few small dependency-free Python tools and an installer/CLI, so the
substance works in **any** agent; tools that support native slash commands (OpenCode,
Claude Code) also get `/aw-release-review`, `/aw-assess security`, etc. for free.

> **Direction (2.x, in progress).** A major rewrite, update, and upgrade is under way.
> The goals: broader first-class support across the hosts we use daily (OpenCode, Hermes,
> Codex CLI, Antigravity CLI, and Claude Code); lower token cost to invoke and run
> workflows and tools; higher compliance and rigor (deterministic gates and honest
> validation, so "done" and "tests passed" mean what they say); more consistency and
> formality across commands, documents, and workflows; and more dependable tools for both
> agents and users. Some of this has shipped and some is still landing; see `CHANGELOG.md`
> for what is actually released versus in progress.

---

## Quick start

**1. Install the CLI, then install into your repo.** Requires Python 3.9+ (CI-verified
floor; older 3.x likely works but is untested) and a git repo. Works on Linux, macOS, and
Windows.

```bash
pipx install agent-workflows      # or: pip install agent-workflows
```

This gives you the `aw` command (aliases: `agent-workflows`, `agentwf`). If `aw` is
already used by another tool on your system, use `agentwf` or `agent-workflows`.

Then, from your target repo's root:

```bash
aw install .            # install or update the framework in this repo (idempotent)
```

Or set up many repos at once with the guided wizard, which remembers your repos in a
config file (under `~/.config/agent-workflows/`, never in your home directory root):

```bash
aw setup                # asks where your repos are, discovers them, installs, teaches
aw install all          # later: install or update every configured repo
aw list-repos           # see each repo's installed version and currency
aw next                 # on-demand board of what to work on next across records
aw next -o depth        # order it so a prerequisite comes before what depends on it
aw ipd board            # board of your plan/IPD readiness Status, grouped by lifecycle
aw ipd set approved <id> # transition plan status and offer commit (or aw set approved <id>)
aw check plans names    # check plan/IPD filenames match convention
```

Status setters write changes and offer a commit when interactive; see `.aw/records/plans/README.md` for the shared confirmation and commit contract.

Re-run `aw install <dir>` any time to UPDATE an installed repo to the current version; it is
idempotent and no-clobber (your own edits are never overwritten), so it doubles as the updater.
There is no separate "update" command.

### Shell Tab Completion

`aw` ships native tab-completion for Bash, Zsh, and Fish with no external dependencies. It
completes commands and flags, plus live repository artifacts (plan/spec/backlog `id6` handles,
Set ids, run ids, and the status words valid for each artifact type).

One command installs it:

```bash
aw completion install                         # detects your shell from $SHELL
aw completion install --shell zsh --dry-run   # preview the exact paths first
aw completion install --enable-loader         # opt into appending the fenced loader stanza
aw completion status                          # check if installed script is current or stale
aw completion uninstall                       # remove it again
```

This writes a single drop-in file into the directory your shell auto-discovers, so by default it
**never silently edits `~/.bashrc`, `~/.zshrc`, or `config.fish`**. An RC file is edited only if
you pass `--enable-loader` explicitly or answer yes to the interactive prompt during
`aw completion install`, and `aw` never creates an absent RC file:

| Shell | Drop-in file |
|---|---|
| Bash | `${XDG_DATA_HOME:-~/.local/share}/bash-completion/completions/aw` |
| Zsh | `${XDG_DATA_HOME:-~/.local/share}/zsh/site-functions/_aw` |
| Fish | `${XDG_CONFIG_HOME:-~/.config}/fish/completions/aw.fish` |

Start a new shell afterwards to pick it up. All three console aliases (`aw`, `agentwf`,
`agent-workflows`) are completed. Installing is idempotent, and it refuses to overwrite an `aw`
completion file it did not write; uninstall removes only its own files.

**Stale completions after upgrade:** Upgrading `aw` does not automatically update an already installed completion script. When commands or flags change, the installed script becomes stale. If your completion is outdated, interactive `aw` commands report a warning on stderr once per release version. Run `aw completion status` to inspect whether your script is current, stale, or absent, and run `aw completion install` to refresh it. `aw` never rewrites your completion files automatically without your invocation. The notice throttle stamp is saved at `${XDG_CONFIG_HOME:-~/.config}/agent-workflows/completion-notice.json`.

**Shell loader verification and `--enable-loader`:** Drop-in completion files only work when your
shell's completion loader is active for interactive shells. `aw completion install` verifies the
loader for Bash, Zsh, and Fish instead of reporting plain success when the drop-in would stay inert:

- **Bash:** Checks whether the system `bash-completion` entry script is installed and loaded in an
  interactive non-login shell (`BASH_COMPLETION_VERSINFO`). On many systems `bash-completion` is
  sourced only for login shells, so a new terminal tab or tmux pane completes nothing until
  `~/.bashrc` sources it.
- **Zsh:** Checks whether the completion directory is on `$fpath` and `compinit` is loaded
  (`${+_comps}`) in an interactive Zsh shell. Honors `$ZDOTDIR` when locating `.zshrc`.
- **Fish:** Checks whether the completion directory is on `$fish_complete_path` in an interactive
  Fish shell. Honors `$XDG_CONFIG_HOME` when locating `fish/config.fish`.

When a loader is missing or inactive, `aw completion install` prints a warning, the guarded RC
snippet for that shell, and a direct fallback command for immediate use in the current shell.
Without `--enable-loader`, it prompts `[y/N]` only on an interactive terminal and skips RC edits
under `--yes` or in non-interactive runs. Pass `--enable-loader` to explicitly opt into appending
the fenced stanza without a prompt (suitable for dotfiles scripts); it remains idempotent, skips
edits if the loader is already active or the OS `bash-completion` package is missing, and refuses
to create an RC file that does not already exist. Every appended block is wrapped in
`# >>> agent-workflows (aw completion install) >>>` markers so `aw completion uninstall` can offer
to remove it cleanly.

To verify your shell loader by hand:

```bash
bash -ic 'complete -p aw'     # Bash
zsh -ic 'whence -v _aw'       # Zsh
fish -ic 'complete -C "aw "'  # Fish
```

**Health check in `aw doctor`:** `aw doctor` checks every shell with an installed `aw` completion
drop-in (skipping uninstalled shells with zero shell probes) and reports a `warning` finding
(`doctor.completion-loader-inactive`) with a runnable fix command if an installed drop-in cannot
load.

You can also enable completion during install or setup, or activate it directly for the current
shell without modifying any RC file:

```bash
aw install . --completion auto                                                      # or --completion bash|zsh|fish; default is none
source ~/.local/share/bash-completion/completions/aw                                # Bash direct fallback (or: source <(aw completion bash))
fpath=(~/.local/share/zsh/site-functions $fpath) && autoload -Uz compinit && compinit  # Zsh direct fallback
aw completion fish | source                                                         # Fish direct fallback
```

`aw setup` also offers completion with a single confirmation when run interactively. Batch and
`--yes` runs write nothing to your completion directories unless you pass `--completion`.

### Optional Companion Tools (`aw install more`)

`agent-workflows` packages optional companion CLI tools that are not installed onto your `PATH` by default. Run `aw install more` to review the catalog and opt in:

```bash
aw install more --dry-run                # preview available tools and target paths
aw install more                          # prompt [y/N] for each companion tool
aw install more --yes                    # install without interactive prompts
aw install more --bin-dir ~/bin --yes    # install launchers into a custom directory
```

Currently included companion tools:

| Tool | Purpose |
|---|---|
| `gemini-quota` | Gemini and third-party quota/credit status and burn-rate forecast CLI for Antigravity (AGY). |
| `agy-quota` | Alias for `gemini-quota` wrapping the same packaged module (`agent_workflows.gemini_quota`). |

By default, launchers are written to `$XDG_BIN_HOME` when set, or `~/.local/bin` otherwise (overridable with `--bin-dir`). Key safety rules:

- **Opt-in confirmation:** Interactive runs prompt `[y/N]` (default No) before installing each tool. Non-interactive runs refuse to write unless you pass `--yes`.
- **No silent overwrites:** Managed launchers carry a `# managed-by: agent-workflows (aw install more)` marker. If an unmanaged file already exists at a target path, interactive runs ask before backing it up to `.bak`, and non-interactive runs leave it untouched and exit `1`.
- **No dotfile edits:** If the target directory is not on your `PATH`, `aw install more` prints a manual `export PATH=...` snippet (or Windows `%PATH%` note) and never edits `~/.bashrc`, `~/.zshrc`, or other shell startup files.

When optional tools remain uninstalled, human non-dry-run `aw install` and `aw install all` runs print a single tip pointing to `aw install more`.

### The `.aw/` Physical Layout and Four Roots

Fresh installations create the canonical `.aw/` directory structure with four dedicated roots:

1. **System (`.aw/system/`)**: The CLI-owned framework bundle. Invokable workflow bodies and `index.md` live nested at `.aw/system/workflows/`, with sibling framework metadata (`VERSION`, `managed-sections.json`, `templates/`) at `.aw/system/`.
2. **Records (`.aw/records/`)**: Durable project records created during development, including plans/IPDs (`.aw/records/plans/`), specs (`.aw/records/specs/`), research (`.aw/records/research/`), walkthroughs (`.aw/records/walkthroughs/`), roadmaps (`.aw/records/roadmaps/`), backlog items (`.aw/records/backlog/`), inter-agent comms (`.aw/records/comms/`), and prompt templates (`.aw/records/prompts/`, `.aw/records/prompt-library/`).
3. **Config (`.aw/config/`)**: Project policy and configuration. `config.json` and `local-leaks-allowlist.toml` are tracked; local overrides (`local.json`) are gitignored.
4. **State (`.aw/state/`)**: Runtime scratch, cache, and migration transaction logs. Files here are strictly gitignored and never committed.

Host adapters (`.claude/commands/`, `.opencode/commands/`, `AGENTS.md`) remain at the repository root, pointing directly to `.aw/system/workflows/`.

### Placement Presets and Storage Backends

During installation or setup (`aw install --preset <name>` or `aw setup`), choose a preset tailored to your repository's visibility:

| Preset | System Root | Records Backend | Target Repo Git Tracking | Best For |
|---|---|---|---|---|
| `private-target` (default) | `.aw/system/` | `repository` (`.aw/records/`) | Tracked in target git repo | Private repositories where all plans and records can be committed directly. |
| `public-target-private-companion` | `.aw/system/` | `companion` (`<companion>/.aw/records/`) | System tracked in public repo; records tracked in private companion repo | Public open-source repositories requiring private internal planning and security audits. |
| `completely-clean-target` | `.aw/system/` | `home` (`~/.aw/projects/<id>/records/`) | System tracked; records stored locally in user home | Public repositories where no companion repo is desired and records stay local to the machine. |
| `local-only` | `.aw/system/` | `repository` | Entire `.aw/` tree is gitignored | Testing, evaluation, or personal use without committing any workflow files. |

Inspect your active project layout and resolved roots anytime:

```bash
aw context              # inspect active roots, storage backend, and policy
aw path records         # print absolute filesystem path for records root
aw storage status       # check storage backend attachment and durability
```

#### Changing presets later

Switching a repository between target-placed and home-placed configuration requires an explicit opt-in flag. Switching into or out of `public-target-private-companion` is supported across target, companion, and home backends by passing `--companion-dir <path>`. Changing the records backend (`--records-backend <new>`) on an installed repository uses the same `--relocate` flags to safely migrate records. You can preview the moves and retired files with dry-run before applying:

```bash
aw install <repo> --preset <new> --relocate --dry-run   # preview planned changes
aw install <repo> --preset <new> --relocate             # execute the placement switch
aw install <repo> --preset public-target-private-companion --companion-dir <path> --relocate
aw install <repo> --relocate-resume                     # resume an interrupted switch
aw install <repo> --relocate-rollback                   # undo an interrupted switch
```

---

## In-Agent Setup and Workflow Execution

**2. Set the repo up (recommended first run).** In your agent, run the guided setup:

| Your tool | How to run it |
|---|---|
| **OpenCode** or **Claude Code** | type `/aw-setup-repo` |
| **Codex, Cursor, Antigravity, VS Code Copilot, any other agent** | tell the agent: `Read and execute .aw/system/workflows/setup-repo/setup-repo.md` |

`setup-repo` walks you through best practices (secret scanning, `.gitignore`, CI,
pre-commit hooks, the plan/IPD lifecycle, hygiene files), asking before each change,
safe to re-run.

**3. Run any workflow the same way**: a native `/command` (OpenCode / Claude Code) or
"Read and execute `<body path>`" (any other agent). For example, to check for committed
secrets:

```text
/aw-assess secrets                                                                    # OpenCode / Claude Code
Read and execute .aw/system/workflows/assess/assess.md for the concern "secrets"    # any other agent
```

`/aw-assess` takes the concern as its first argument; add a scope after it, e.g.
`/aw-assess performance src/` or `/aw-assess compliance-readiness nist-800-171`. Run bare
`/aw-assess` to list the concerns and be asked which to run.

New here? Run **`/aw-getting-started`** for a guided, in-agent tour: it detects your repo's
state, asks what you are trying to do, and routes you to the right workflow with the exact
command for your tool. `/aw-list-workflows` shows the full catalog.

---

## What you can run

A family of core workflows spanning onboarding (`/aw-getting-started`), discovery (`/aw-spec`),
build/review (`/aw-release-review`, `/aw-release-review-plan`, `/aw-plan-review`,
`/aw-verify`, `/aw-verify-execution`), performance (`/aw-benchmark`), ship (`/aw-release-notes`), operate
(`/aw-incident`), high-risk change (`/aw-migrate`), setup (`/aw-setup-repo`, `/aw-scaffold`), and discovery
of the toolkit itself (`/aw-list-workflows`), decisions (`/aw-askme`, which asks or
rewrites decision questions with full context and records the answers), plus two
parameterized commands,
`/aw-assess <concern>` (single-concern assessments) and `/aw-advise <persona>` (expert interrogation
and coaching).

### CLI output modes (human and agent)

The `aw` CLI serves two audiences from one code path. By default, `aw` emits human-readable
text whether stdout is a terminal, a pipe, or a file. The earlier proposal for an automatic
non-TTY hard cutover to machine JSONL was RETRACTED (maintainer ruling, 2026-09-10): piped
output remains human text, and `--agent` is the explicit way to select machine JSONL. Non-TTY
stdout affects color only. Select formats with `--agent` (machine JSONL), `--json` (pretty
structured), or `--no-color` (human, no ANSI). Exit codes for standard commands follow a three-state classification: `0` clean, `1` findings, `2` cannot run (run-execution commands use a wider vocabulary; see [CLI Output Mode Contract Section 3.1](docs/cli-output-contract.md#31-run-execution-exit-vocabulary)). See the [Human TTY guide](docs/cli-human-guide.md), the
[Agent protocol reference](docs/cli-agent-protocol.md), the
[migration guide](docs/cli-migration.md), and the normative
[CLI Output Mode Contract](docs/cli-output-contract.md).

### Runner profiles (short aliases for a model choice)

Instead of repeating `--model <provider/model> --variant high` on every run, save the choice
once as a named profile and use it:

```bash
aw oc profile add                                                        # interactive OpenCode profile
aw codex profile add codex-fast --model gpt-5.3-codex --effort medium    # OpenAI Codex CLI profile
aw kiro profile add kiro-fast --model claude-sonnet-4 --effort medium --yes  # Kiro CLI V3 profile
aw run as gem <selector>                                                 # launch an IPD with that profile
aw run ipd <selector>                                                    # launch with your configured default runner and profile
```

Profiles are USER-LOCAL (`~/.config/agent-workflows/runner-profiles.json`), never committed, and
hold only structured launch fields (`runner`, `model`, `variant`, `effort`, `agent`, `validate`,
`verify_with`, and `execution_profile`): no arguments string, no command, no environment, and no
place for a credential. A profile is never created for you and never becomes the default implicitly:
`aw setup` offers the interview once with a question that defaults to No, and `--yes` and
noninteractive runs write nothing. Explicit `--model` / `--variant` / `--effort` / `--agent` still
win, per field, so overriding one field keeps the rest of the profile. A run freezes its resolved
launch identity at start, so editing or deleting a profile never changes a run already in flight.

**OpenAI Codex CLI runner (`aw codex`):** `aw codex` (alias `aw openai-codex`) provides `runipd`,
`run`, `prompt`, `review`, `integrate`, and `profile` alongside `aw oc` and `aw agy`. Codex also
integrates with `aw prompt run --host codex`, `aw research run --with codex:<model>[@<effort>]`,
`aw review`/`exec`/`plan --host codex`, `aw run as <codex-profile>`, live `aw runs watch`,
`aw runners`, and `aw host capabilities`. Codex profiles accept flat model names and reasoning
`effort`, default to `validate_default=True`, and participate in Tier-5 `HOST_BINARIES` single-host
`PATH` detection. Codex execution turns default to `--sandbox workspace-write` with
`--approval-policy never` (`-s workspace-write -c approval_policy="never"`), verifier turns default
to `--sandbox read-only` with `--approval-policy never`, and `execution_profile: "hardened"`
enforces the Linux Landlock OS sandbox on isolated lanes.

**Capability-gated Kiro CLI V3 runner (`aw kiro`):** `aw kiro` (`run`, `review`, `runipd`,
`prompt`, `integrate`, `profile`) and `--host kiro` expose the Kiro CLI V3 queue and ad-hoc prompt
driver alongside `aw oc` and `aw agy`. Live Kiro dispatch stays refused fail-closed on Kiro CLI 2.x
or unprobed installations until an operator runs the live V3 qualification probe against an
authorized Kiro CLI V3 binary and sets `AW_KIRO_QUALIFICATION_REGISTRY`; inspect live capability
status with `aw host capabilities`. See [Runner profiles](docs/runner-profiles.md).

### Run analytics (local, offline, and never shared without you asking)

The driver already writes a directory per run; `aw runs analyze` turns those into a normalized fact
table, caches it incrementally, and publishes a self-contained offline report you can open from
`file://`. `aw runs query <view>` returns the same numbers as structured records so an agent never
parses HTML.

```bash
aw runs analyze          # update the cache and publish the report
aw runs analyze --path   # print the report path; writes nothing
aw runs query overview   # the same numbers as records
```

Everything lands in one reserved, gitignored, disposable directory
(`.aw/records/runs/analytics/`), nothing is committed, and nothing is transmitted: `aw runs export`
previews by default and writes only under `--apply`, and submission refuses today because no
endpoint is approved. NO EXPORT TIER IS ANONYMOUS and none claims to be; minimization is not
anonymity. Values carry their provenance, the three kinds of absence are distinguished from zero,
and an under-powered analysis REFUSES with its observed sample size instead of estimating. See
[Run analytics](docs/run-analytics.md), whose privacy section names the shared detector's measured
blind spots rather than implying it covers everything.

### Periodic CI checkup (`aw checkup`)

Run `aw checkup` to inspect GitHub Actions CI health and run registered slow checks (such as stale spec line-anchor citations) locally:

```bash
aw checkup           # human summary of latest CI result and slow checks
aw checkup --agent   # machine-readable aw.agent/v1 result record
```

The checkup runs automatically at run start when the branch advances past the configured commit interval. Configure checkup behavior in `.aw/config/project.json`:

- `ci_checkup_interval_commits`: Interval in commits between periodic run-start checkups and the red-CI run-start gate threshold (default `100`, `0` disables).
- `ci_checkup_workflow`: Workflow file to inspect via `gh run list` (default `tests.yml`). When the named `.yml` or `.yaml` file is absent from `.github/workflows/`, `aw checkup` reports CI as `UNKNOWN` with a reason naming the missing file, and does not call `gh`.
- `ci_checkup_branch`: Target branch to inspect (default `main`).
- `ci_red_exempt_sets`: List of plan Set IDs exempt from the red-CI run-start gate (default `[]`).

Checkup results are displayed in run-start banners, run-end summaries, `aw attention`, and `aw doctor`. When the saved checkup record shows CI's last pass is more than `ci_checkup_interval_commits` first-parent commits behind `ci_checkup_branch`, `aw oc run` and `aw agy run` refuse to start new work unless every selected item belongs to a Set in `ci_red_exempt_sets` or `--allow-red-ci "<why>"` is passed (recording the reason in the run events and summary). Runs also type-check the commit their lanes branch from: if it already fails `mypy agent_workflows`, an unattended run refuses to start and an interactive run shows the errors and asks before continuing; `--allow-failed-checks "<why>"` overrides either and records the reason. Lane integration refuses only type errors a lane adds, so an error inherited from main never blocks a lane.

### Concise agent reporting

Installing agent-workflows also makes concise, essential-information-only reporting the
default for the AGENT's own prose: lead with the outcome, skip preambles and narration and
recaps, and report only material outcomes, changed files, verification status, and blockers.
It reaches OpenCode, Codex CLI, Claude Code, and Antigravity through the managed
`AGENTS.md#aw:reporting` section, a pointer line in every generated command shim, and both IPD
drivers' worker and verifier prompts. Concision governs REPORTING only: a workflow that
mandates a long report still gets it in full, required evidence is still pasted, and nothing is
truncated. It is a separately owned managed section, so you may decline it or edit it and the
installer will not clobber your version. See the
[concise reporting contract](docs/reporting-contract.md).

### Core workflows

| Command | What it does | Changes code? |
|---|---|---|
| `/aw-setup-repo` | Guided, idempotent setup and conformance check: security scanning, `.gitignore`, CI, pre-commit, plan lifecycle, hygiene files. | Yes, with per-step confirmation |
| `/aw-release-review` | Deep, all-concerns pre-release review of the repo; finds and fixes issues, produces an auditable run record and a GO / NO-GO recommendation. | Yes (the fix-in-place review) |
| `/aw-release-review-plan` | The release review in planning-only mode: audit plus a consolidated implementation plan, stopping before changes. | No |
| `/aw-plan-review` | Review and improve a proposed implementation plan (IPD) **before** any code is written. | No (edits the plan doc) |
| `/aw-verify-execution` | Cross-check that an **executed** plan was actually done: read the diff, check each required change, re-run real validation, and emit a corrective plan for any gap. | No (emits a plan; never fixes in place) |
| `/aw-ipd-lifecycle` | Authoritative gate for **beginning execution** of an approved IPD and its **terminal transition**: runs `aw ipd lint` at pre-execution/pre-transition/post-transition and fails closed. | Executes the approved plan; never approves or tags/releases |
| `/aw-exec-set` | Autonomous IPD **Set** execution: a thin entry point over the deterministic Set coordinator that runs every approved, runnable child with maximal safe parallelism (isolated worktrees + per-path leases), routes each lane to a configured model role, integrates on the combined HEAD, records decisions/deferred questions, and stops only under the exact two-part rule. `--plan-only` inspects without launching. | Executes the approved plans; never approves, pushes, tags, or releases |
| `/aw-scaffold` | Guided creation of a new assessment lens, workflow, or command, wired into the manifest. | Framework files only |
| `/aw-getting-started` | Guided in-agent tour for newcomers: detects your repo/toolkit state, explains the mental model, asks your goal, and routes you to the right workflow. | No (read-only) |
| `/aw-list-workflows` | Toolkit discovery: lists what this toolkit can do and the installed framework version. | No (read-only) |
| `/aw-verify` | Proof, not prose: discovers the repo's own test/lint/build/type-check commands, runs approved checks, and captures real exit codes and logs as committed evidence. | Runs repo checks; writes only an evidence record |
| `/aw-benchmark` | Guided performance benchmarking: captures machine environment (`bench_env.py`), runs benchmark iterations, detects HPC schedulers, and produces shareable results. | Guided; authors `benchmarks/`, writes evidence record |
| `/aw-advise <persona>` | Interrogate and coach: an expert persona (`skeptic`, `spec-editor`, `architect`, `red-teamer`, `staff-engineer`, `domain-expert`, `naive-user`) examines artifact and coaches improvements. | Interactive; edits planning/prose only with consent |
| `/aw-spec` | Front of funnel: turns a fuzzy request into a reviewable specification (goals, non-goals, users, testable acceptance criteria, constraints, open questions). | Guided; writes a spec doc |
| `/aw-incident` | Blameless post-mortem: timeline, impact, systemic contributing factors, and follow-up actions emitted as IPDs. | Guided; writes a post-mortem plus action IPDs |
| `/aw-release-notes` | Decides the version bump from actual changes and drafts changelog plus human release notes. Never publishes, tags, pushes, or deploys. | Guided; updates changelog/version files |
| `/aw-migrate` | Plans a high-risk migration (framework/DB/dependency-major/layout): blast radius, invariants, and a staged, reversible plan with per-stage rollback and verify checks. | No (emits a plan) |
| `/aw-askme` | Asks or rewrites one decision question at a time with plain language and all context needed to answer. Accepts a current question, rewrite instructions, or project records to examine, and records project decisions. | No (records answers in planning docs) |

### Assessments (`/aw-assess <concern>`)

`/aw-assess <concern>` assesses **one** concern deeply and writes a dated Implementation
Plan Document (IPD) into `.aw/records/plans/pending/` for your review. It does **not**
change code and does **not** auto-execute. Run bare `/aw-assess` to list the concerns and
be asked which to run.

| Area | Concerns (the `<concern>` value) |
|---|---|
| Correctness & reliability | `bugs` `edge-cases` `reliability` `memory-resources` |
| Security & privacy | `security` `secrets` `privacy` `data-exfiltration` `intrusion-detection` `ransomware-resilience` `threat-model` `logging-audit` |
| Compliance | `compliance` `compliance-readiness` (FIPS / NIST 800-171 / CMMC L2, repo-slice only) |
| UX & docs | `ui-ux` `accessibility` (WCAG 2.1 AA for GUIs + terminal/CLI rubric) `self-documentation` `documentation` `prose` |
| Product & design | `functionality` `use-cases` `architecture` `api-design` `data-modeling` `generalization` |
| Delivery & quality | `testing` `performance` `compatibility` `supply-chain` `guiding-principles` |

Want the whole picture at once? **`/aw-assess-all`** runs the family and synthesizes ONE prioritized,
de-duplicated, cross-concern plan instead of many separate IPDs.

The intended pipeline:

```text
/aw-assess <concern>  ->  IPD in .aw/records/plans/pending/  ->  plan-review (optional)  ->  you approve  ->  execute
```

---

## Repository Migrations (`aw migrate`)

Use the `aw migrate` command family to upgrade a repository from the legacy `.agents/` layout to `.aw/`, convert legacy Markdown metadata to v2 event logs (`metadata_schema: 2`), or run opt-in ID and open-question migrations. See [Repository migrations (`aw migrate`)](docs/migrate.md) for the complete command reference and [Repository migration lifecycle](docs/repo-migration-lifecycle.md) for the fleet scratch-clone runbook.

### Bare `aw migrate`

Run bare `aw migrate` to execute all pending layout and metadata migrations in order (layout first if a legacy `.agents/` tree or split-brain layout exists, then metadata). It executes by default; pass `--dry-run` to preview without modifying files (`--apply` is a compatibility alias). If the layout step leaves uncommitted moves under the records root, `aw migrate` stops after layout until you commit them (or pass `--commit`). Bare `aw migrate` prints `nothing to migrate` when nothing is pending, forwards `--force` and `--force-worktree` to the metadata step only, and never runs opt-in `aw migrate artifact-ids` or `aw migrate questions`.

```bash
aw migrate --dry-run          # preview pending layout and metadata steps
aw migrate --commit           # run pending steps and commit layout moves
```

### Layout Migration (`aw migrate layout`, alias `aw migrate-layout`)

If you have an existing repository using the legacy `.agents/` layout, use `aw migrate layout` (canonical spelling; `aw migrate-layout` is retained as an alias with identical output) to transition safely to `.aw/`:

1. **Interactive Wizard by Default**: Running `aw migrate layout` (or `aw migrate layout wizard`) inventories legacy files, lets you choose the target backend (`repository`, `companion`, or `home`) and leftover handling (`keep`, `remove`, or `defer`), previews the move matrix, and moves files directly (`git mv` for tracked files) without leaving a split-brain tree.
2. **Crash-Safe Journaling and Rollback**: Every move is recorded in a transactional journal under `.aw/state/durable/`. Recover an interrupted run with `status`, `resume`, or `rollback`.
3. **Non-Interactive Automation**: Pass `--config <path.json>` or explicit flags (`--target-backend`, `--leftovers`, `--rename-to-grammar`, `--yes`, `--commit`/`--no-commit`). Non-interactive runs without explicit confirmation fail closed.

Common layout scenarios:

```bash
# Private all-in-repository records
aw migrate layout --target-backend repository --leftovers defer

# Public repository with private companion (attach companion directory first)
aw storage attach --companion-dir /path/to/companion-repo
aw migrate layout --target-backend companion --leftovers defer

# Clean-target (records stored in user home)
aw migrate layout --target-backend home

# Recover an interrupted transaction
aw migrate layout status      # inspect active transaction journal
aw migrate layout resume      # resume interrupted moves to completion
aw migrate layout rollback    # reverse staged moves back to legacy locations
```

### Metadata Migration (`aw migrate metadata`)

`aw migrate metadata` converts legacy Markdown metadata into append-only event logs under `.aw/records/meta/<id>.jsonl` and stamps `"metadata_schema": 2` in `.aw/config/project.json`. It executes by default; pass `--dry-run` to preview (`--apply` is a compatibility alias). When a legacy `.agents/` tree still exists, `aw migrate metadata` also executes the layout stage inside the same rollback journal.

Key options:

- **Preflight overrides**: `--force-worktree` overrides the linked-worktree refusal (never overridden by `--force`); `--force` overrides uncommitted records, a held integration lock, unmerged lane plan changes, and a missing expected sidecar.
- **Short-description generation**: `--describe-host {oc,agy}` defaults to `oc` (a tool-less OpenCode `aw-describe` agent with all tools denied; `agy` is refused unless `--describe-fallback title` is selected). Use `--describe-model PROVIDER/MODEL` to choose a model, `--describe-limit N` to cap uncached model calls (`0` reuses cached descriptions only), `--describe-fallback title` to derive descriptions deterministically offline from H1 titles or filenames with zero model calls, or `--no-describe` to skip description generation without reusing cached entries (step-6 verification refuses apply if any non-exempt record still lacks an inline `short_description`).
- **Private repositories and extra files**: Pass `--no-leak-gate` to allow apply on private repositories with pre-existing `leak_sanitizer` findings while keeping diagnostics visible, or `--include-paths PATH ...` to stage explicitly named files outside `meta/` into the migration commit.

```bash
aw migrate metadata --dry-run --describe-fallback title   # preview offline (zero model calls)
aw migrate metadata --describe-model <provider/model>     # apply with explicit OpenCode model
```

### Install Integration (`aw install --migrate` and `aw setup --migrate`)

After a non-dry-run `aw install` or `aw setup`, pending metadata migrations trigger a `[y/N]` prompt on an interactive terminal. Non-interactive runs, `--yes`, and `aw install all --yes` report pending migrations and never auto-run them. Pass `--migrate` to run pending metadata migrations automatically without prompting (preflight gates still apply; `--migrate` never adds `--force` or `--force-worktree`):

```bash
aw install . --migrate
aw setup --root ~/projects --migrate
```

> **Installed wheel note:** One-time migration engines (`layout`, `metadata`, `artifact-ids`, bare `aw migrate`, and pending migrations under `--migrate`) live under `tools/migrations/` outside the shipped wheel. From an installed wheel, run `python3 tools/migrations/migrate_repo.py <repo>` from a source checkout (scratch-clone rehearsal by default; `--live` to promote). `aw migrate questions` ships in the wheel and runs directly. See [docs/migrate.md](docs/migrate.md) for full details.

---

## Bounded Legacy Compatibility & Deprecation Policy

To support gradual adoption, `agent-workflows` maintains a bounded compatibility window for repositories with legacy `.agents/` layouts:

1. **Automatic Detection**: When `aw install` or `aw setup` runs against a repository with only `.agents/workflows/` present, it detects the legacy structure and defaults to migrating it to `.aw/` (including under `--yes`).
2. **Compatibility Window**: If migration is declined interactively, if `--keep-legacy` is passed, or if `defaults.migrate_layout false` is saved in config, the tool updates the legacy `.agents/workflows/` directory in place and prints a one-time deprecation notice.
3. **No Dual-Writer Operation**: The framework will never operate in a mixed state where both `.agents/workflows/` and `.aw/system/workflows/` are written simultaneously. If `.aw/system/` is present, it is strictly authoritative.
4. **Removal Gate**: Legacy `.agents/` support is deprecated and will be removed in major version `3.0.0`. All users are encouraged to run `aw migrate layout` (alias `aw migrate-layout`) during the 2.x lifecycle.

---

## What's in this repo

- `.aw/system/` - the framework bundle:
  - `workflows/` - invokable workflow bodies and `index.md` manifest (canonical source).
  - `VERSION` - derived framework version stamped during build.
  - `templates/` - initial templates for plans, prompts, and runbooks.
- `.aw/records/` - project records and durable knowledge:
  - `plans/` - IPDs organized by lifecycle state (`pending/`, `executed/`, `reusable/`, `superseded/`, `not-executed/`).
  - `specs/` - specifications; `research/` - durable research reports (no INDEX files are generated: `aw index rebuild` rebuilds the local cache; `aw index <type>` is an alias); `walkthroughs/` - narrative walkthroughs; `roadmaps/` - roadmaps.
  - `backlog/` - lightweight committed backlog items (`open/`, `done/`, `parked/`).
  - `comms/` - inter-agent messaging inbox and archives (`shared/`, `untracked/`).
  - `prompts/` - prompt templates and execution records.
- `.aw/config/` - tracked project policy and leak-allowlist configuration.
- `.aw/state/` - local runtime scratch, install logs, and migration journals (never committed).
- `.opencode/commands/`, `.claude/commands/` - generated slash-command shims.
- `AGENTS.md` (and existing `CLAUDE.md`/`GEMINI.md` files) - managed pointer block referencing `.aw/system/workflows/index.md`.

---

## License, Attribution & Citation

`agent-workflows` is licensed under the **Apache License 2.0** (see `LICENSE` and `NOTICE`).

**Attribution (required).** Under Apache-2.0 Section 4(d), any distribution of this software or a
derivative work must retain the `NOTICE` file and display its attribution reasonably
prominently:

> Based on the original agent-workflows by Gabriele Fariello (https://github.com/fariello/agent-workflows).

**Citation.** If you use `agent-workflows` in academic or scholarly work, please cite it. GitHub's
"Cite this repository" button (backed by `CITATION.cff`) provides ready-to-use formats:

> Fariello, Gabriele. *agent-workflows*. 2026. https://github.com/fariello/agent-workflows

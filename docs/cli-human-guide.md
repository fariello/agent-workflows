# Human TTY guide: reading `aw` output at the terminal

This is the operator-facing guide to what `aw` prints when you run it interactively in a
terminal. For the machine-facing wire format that agents parse, see the
[Agent protocol reference](cli-agent-protocol.md). For the full normative rules that both
audiences share, see the [CLI Output Mode Contract](cli-output-contract.md).

## Output mode and audience

By default, `aw` emits human-readable text whether stdout is a terminal, a pipe, or a file.
The earlier proposal for an automatic non-TTY hard cutover to machine JSONL was RETRACTED
(maintainer ruling, 2026-09-10): piped output remains human text, and `--agent` is the explicit
way to select machine JSONL. Non-TTY stdout affects color only.

You can select the format and styling with flags:

- `aw <command>` (default): human-readable output (ANSI-colored on a TTY, uncolored when piped).
- `aw <command> --agent`: machine-readable `aw.agent/v1` JSONL (one compact JSON record per line).
- `aw <command> --json`: pretty-printed structured JSON.
- `aw <command> --no-color`: human view without ANSI color (also honored via the `NO_COLOR`
  environment variable).
- `FORCE_COLOR=1`: preserves ANSI color even when piped. Falsey values (empty, `0`, `false`, `no`, `off`) neither force nor suppress color.

## Anatomy of a human render

A typical human result is laid out top to bottom as fixed-width, scannable sections:

```text
AW check  plans
X FINDINGS  2 findings across 41 checked

Findings:
  Issue: Filename does not match artifact naming grammar
  - a.md [ERROR]
    Fix: run 'aw rename <type>' or rename to match the naming grammar.

Evidence
  checked: 41

Next  aw group plans x --set y (regroup)
Agent output: --agent
```

1. Title banner: `AW <command>  <target>` and, for timed operations, an elapsed time on the
   right.
2. Outcome banner: a glyph plus an uppercase STATUS word plus a one-line summary. The word is
   always present so meaning survives monochrome terminals and screen readers; color is only a
   redundant cue.
3. Findings: grouped by issue, each with a bracketed severity label (`[ERROR]`, `[WARNING]`,
   `[INFO]`) and, where known, a concrete `Fix:` line.
4. Changes: for mutations, a preview of what would change (or did change).
5. Evidence: the receipts that back the outcome (what was checked, counts, verification state).
6. Next: follow-up command recommendations, one line per distinct remediation.
7. A one-line hint that machine output is available with `--agent`.

## Color and accessibility

Color and glyphs are never the sole carrier of meaning:

- Every status prints a WORD (OK, FINDINGS, FAIL, WARN, PREVIEW, ...), so a monochrome or
  redirected view is complete on its own.
- Terminal styling uses an xterm-256 color palette on capable terminals, degrading through 16-color
  ANSI and then no-color monochrome. Users can pin their preferred color depth, and `NO_COLOR`
  outranks the depth pin.
- Unicode glyphs (check mark, cross, arrow) degrade to ASCII (`OK`, `FAIL`, `->`) when the
  terminal cannot render them, or when you set `AW_ASCII_ONLY=1` or `FORCE_ASCII=1`, or when
  `TERM=dumb`.
- Run `aw --help` to see the canonical lifecycle legend, which details every lifecycle stage, its
  Unicode glyph, and its ASCII fallback.

Precedence for color: explicit flags (`--color` and `--no-color`) take highest priority, overriding environment settings. In the environment layer, `NO_COLOR` disables color unless overridden by a forcing `FORCE_COLOR` value; a falsey `FORCE_COLOR` neither forces nor suppresses. When no forcing flag or environment variable is set, color is on only for a real terminal with a capable `TERM`. See section 1.1 of the [CLI Output Mode Contract](cli-output-contract.md#11-color-precedence-flag-beats-env-beats-detection) for the full precedence table.

## Exit codes you can rely on

Most `aw` commands use a standard three-way exit classification:

- `0`: clean. The command ran and found nothing wrong (or completed a preview).
- `1`: findings or domain failure. The command ran fine but found real issues (for example
  `aw check` or `aw doctor` found nonconformant records).
- `2`: cannot run. A usage error, a missing argument, conflicting flags, or an unmet
  precondition. Nothing meaningful was produced.

Commands in the run-execution family (`aw run` and `aw runs`) use a wider exit vocabulary (codes 0 through 7) to distinguish operational and workflow states; see [CLI Output Mode Contract Section 3.1](cli-output-contract.md#31-run-execution-exit-vocabulary) for details.

A common pitfall: `aw check` finding problems returns `1`, which is not a crash. Reserve `2`
in your own scripts for "the command could not run at all".

## Empty states and progress cues

- **Empty results**: When a search or list command matches zero items, it never fails silently or prints blank lines.
  It renders `OK CLEAN` / `✓ CLEAN`, echoes your active filters/selectors, and gives a `Next` follow-up command
  to broaden your search (e.g. `aw find`).
- **Progress step-cues**: Synchronous commands emit transient progress indicators (`[INFO ] ...ing...`) strictly to
  `stderr`. No spinners or async terminal animation machinery is used.
- For normative specifications, see the [CLI Output Mode Contract](cli-output-contract.md#11-empty-loading-and-error-state-ux-convention).

## Streams

- stdout carries the final result only (the human view, or the machine records).
- stderr carries progress lines, transient status, and cannot-start diagnostics. It is safe to
  discard stderr when you only want the result.
- Broken pipes (for example `aw doctor | head`) terminate cleanly with no Python traceback.

## Quick reference

| You want | Run |
| --- | --- |
| The styled interactive view | `aw status` (at a terminal) |
| The canonical lifecycle legend | `aw --help` |
| Machine JSONL, even at a terminal | `aw status --agent` |
| Pretty structured JSON | `aw status --json` |
| Human view without color | `aw status --no-color` |
| A repository health sweep | `aw doctor` |
| The cross-tree board of what to work on | `aw next` (aliases `aw attention`, `aw att`, `aw todo`) |
| That board ordered by dependency, prerequisites first | `aw next -o depth` |
| Only the fields you care about (agent) | `aw check plans --agent --fields findings` |
| Bounded output with a continuation hint | `aw find plans --agent --limit 20` |
| Find finalized plans that touched a file (clone-safe) | `aw find plans --changed-path <repo-relative-path>` |
| Find finalized plans with refused V-items or disagreeing verdicts (clone-safe) | `aw find plans --item-decision refused` / `aw find plans --verifier-verdict disagrees` |
| Show an artifact's tracked finalize record, turns, and local runs | `aw show <id6> --with-runs` |
| Query tracked turn and per-item V-item medians (clone-safe, self-reported) | `aw runs turns --item-kind V` |
| Query tracked turns converted offline to Euro (EUR) from `.aw/config/project.json` | `aw runs turns --item-kind V --currency EUR` |
| Preview or run idempotent crash-recovery turn import for a stopped run | `aw runs import-turns <run-id> [--dry-run]` |
| Launch an IPD with a saved model alias | `aw run as gem <selector>` |
| Run the test suite with tree-keyed caching (core tier by default, or --thorough) | `aw suite` |
| List blocking open questions across the repository | `aw oq list --blocking` |
| Show open questions for one artifact in the box format | `aw oq show <id>` |
| Preview all pending layout and metadata migrations | `aw migrate --dry-run` |
| Run pending layout and metadata migrations in order | `aw migrate` |
| Migrate a legacy `.agents/` layout to `.aw/` (alias `aw migrate-layout`) | `aw migrate layout` |
| Preview converting legacy metadata records to v2 event logs | `aw migrate metadata --dry-run` |
| Preview opt-in `id10` artifact ID enablement | `aw migrate artifact-ids` |
| Preview migrating legacy Markdown open questions | `aw migrate questions` |
| List all AW projects registered on this machine (or prune missing paths) | `aw project list [--prune]` |
| Show declared federation peers, resolution source, and ref hash | `aw project peers [--public]` |
| Scan the current project and declared federation peers read-only | `aw attention --federation [--projects a,b] [--public]` |

For the full `aw migrate` command reference (including `--describe-*`, `--no-describe`, `aw install --migrate`, and the packaged-wheel boundary), see [Repository migrations (`aw migrate`)](migrate.md).

## Naming a model once instead of on every run

If you keep retyping `--model <provider/model> --variant high`, save it as a named RUNNER
PROFILE and run `aw run as gem <selector>` instead. Profiles are user-local, never created or
made default for you, and `aw setup` offers to set one up with a question that defaults to No.

[Runner profiles](runner-profiles.md) is the complete reference: every command form, the exact
per-field override precedence, storage and privacy, and what happens on a bad or missing
profile.

## Running the test suite (`aw suite`)

`aw suite` runs or serves the repository's test suite with a bounded xdist worker count (`max(2, cpus // slots)` where `slots` comes from `AW_SUITE_SLOTS`, default `max(1, cpus // 6)`) and caches passing verdicts and confirmed reproducible failures in `<git-common-dir>/aw-suite-cache/<digest>.json` with a 14-day expiry.

By default, `aw suite` runs the core test tier (budgeted at 30.00s wall time on 6 workers) that covers every first-party module and declared command leaf. Pass `--thorough` (`aw suite --thorough`) to run the thorough tier (all tests across `tests/`, including `slow` and `livecorpus`, via `tests/ -m ""`), which is the suite run before git push and in release verification. The thorough mode has an extended timeout of 1800s.

**Wall-time budget enforcement (`aw suite` vs. bare `python3 -m pytest`):** `aw suite` and runner merge gates default `AW_CORE_BUDGET_ENFORCE=0` in `agent_workflows/suite_cache.py::build_suite_child_env` so host load never rejects a correct tree. A core-tier budget overrun under `aw suite` prints a warning and still exits 0 when every test passes, unless the caller explicitly sets `AW_CORE_BUDGET_ENFORCE=1`. By contrast, bare `python3 -m pytest` (or `make test`) enforces `conftest.py`'s 30.00s core-tier budget on unloaded hosts with 12 or more CPUs, exiting 1 when the run exceeds 30.00s, and demotes to a warning when the host has fewer than 12 CPUs, when the 1-minute load average exceeds the CPU count, or when `AW_CORE_BUDGET_ENFORCE=0` is set. For plan validation (`V-*`) items, use bare `python3 -m pytest` when you need both correctness and 30.00s budget enforcement, or use `aw suite` when you need a load-immune cached correctness gate.

**Core-tier marker authoring:** keep bare `python3 -m pytest` under 30.00s by placing module-level `pytestmark = pytest.mark.core` only on fast, in-process pure-unit modules. For heavy suites that spawn subprocesses, allocate a pseudo-terminal (PTY), exercise multi-host runners, or create git worktrees, apply per-test `@pytest.mark.core` only to 1 to 3 fast behavioral invariants (matching `tests/test_attributable_typecheck.py`) and leave the remaining tests in the thorough tier. Verify marker changes with `python3 -m tests.tools.core_measure` and `python3 -m pytest -p tests.tools.leaf_probe` to confirm non-zero core coverage for every thorough-covered `agent_workflows/` module and full declared `aw` command-leaf coverage.

The cache key (`digest`) is a SHA-256 over the working-tree git tree (including tracked edits and untracked non-ignored files), the normalized argv after the interpreter (excluding `-n`), `sys.version` and `sys.executable`, the sorted `name==version` installed distributions, and behavior-changing environment variables (`PYTEST_ADDOPTS`, `PYTHONPATH`, `AW_NO_REEXEC`, `NO_COLOR`, `FORCE_COLOR`, `TERM`, and `AW_EXECUTION_ROLE`; inspect with `aw suite --explain`). Because the normalized argv is part of the key, core and thorough results never collide. State outside the key (wall clock, network, or `.aw/state`) is bounded by default marker deselection (`slow` and `livecorpus`), per-test `AW_HOME`/`XDG_CONFIG_HOME` sandboxing, and the 14-day record expiry; pass `--no-cache` to force a fresh run and update the stored entry. A cached failure is advisory for `aw suite` only and never reaches a runner gate (every gate failure and gate re-check is always an observed live run).

Cache misses serialize across all runs on the machine using a slot lock under `AW_SUITE_LOCK_DIR` (defaults to `$XDG_RUNTIME_DIR/agent-workflows` or `/tmp/agent-workflows-<uid>`). The number of slots defaults to `max(1, cpus // 6)` and can be configured with `AW_SUITE_SLOTS`. When all slots are busy, `aw suite` prints periodic waiting lines showing holder pids and elapsed wait time. Waiting never fails a suite: if the wait exceeds `AW_SUITE_SLOT_TIMEOUT` (default 3600s), `aw suite` prints a warning and runs anyway without a slot. While waiting or running a suite inside a driver turn, `aw suite` touches a machine-wide heartbeat file every 60 seconds to signal ongoing progress to the runner stall watchdog; turns configured with a `--stall-timeout` below 60s are not protected by this heartbeat.

## Tracked finalize execution records and clone-safe queries

Every plan finalized through `aw ipd finalize` appends one tracked `op: finalize` event in the same
write as its `transition` to `executed` inside `.aw/records/meta/<id6>.jsonl` (specification
`34yef-mak44`). That event records:

- `changed_paths`: git-computed paths modified since the `aw ipd begin` receipt base commit
  (including `from_path` on renames, `in_scope`, and any `--scope-reason` explanation).
- `items`: every `E-*` and `V-*` checklist item in body order, with LF-normalized `Observed
  evidence` SHA-256 digests and verification fields.
- `turns`: linked pre-finalize `op: turn` event sequence numbers (specification `11dih-koc76`;
  post-finalize turns such as `audit` or `merge-conflict` append after `op: finalize` without
  modifying `op: finalize.turns`).

Orchestrator rollup retirement (`ipd_lifecycle.retire_orchestrator`) is the sole exception that
transitions an orchestrator plan (`plan_role: orchestrator` or order `00`) to `executed` without an
`op: finalize` event. The local pre-commit gate (`executed_transition_gate`) accepts only commits
carrying matching `op: finalize` evidence or a valid orchestrator rollup retirement.

`artifact_meta` projects `op: finalize` into two rebuildable SQLite cache tables in
`.aw/state/index.db`: `changed_paths` (indexed on `path`) and `plan_items`. Because both tables are
rebuilt from tracked `.aw/records/meta/*.jsonl` logs on demand (or in memory when `.aw/state/index.db`
does not yet exist), queries work on a fresh `git clone --depth 1` with zero local
`.aw/records/runs/` files:

- `aw find plans --changed-path <repo-relative-path>`: list finalized plans whose tracked
  `changed_paths` include `<repo-relative-path>` (normalizes `\` to `/` and strips leading `./`;
  exits `2` on empty, absolute, Windows-drive, `..`-traversal, or control-character paths).
- `aw find plans --item-decision <verified|refused|accepted-with-override>`: list finalized plans
  with matching `plan_items` decisions and display the matched `item_id` details.
- `aw find plans --verifier-verdict <agrees|disagrees|not-checked|unrecognized>`: list finalized
  plans with matching `plan_items` verifier verdicts (combine with `--changed-path` or
  `--item-decision` to intersect by plan `id6`; omit `plans` to default to `plans`).
- `aw show <id6> --with-runs`: display local run history alongside tracked `changed_paths`,
  `plan_items`, `turns`, and `turn_items` rows labeled `[source: tracked]` (with per-item
  `turn_items` rows labeled `[self-reported]`, and reporting local run history as `unknown` when
  zero local runs exist rather than claiming the plan never ran).

### Tracked turn queries (`aw runs turns`) and crash import (`aw runs import-turns`)

Specification `11dih-koc76` stores one tracked `op: turn` event per agent turn in
`.aw/records/meta/<id6>.jsonl` and projects `turns` and `turn_items` into `.aw/state/index.db`
(or an ephemeral in-memory cache when `.aw/state/index.db` is absent). Both commands work inside
the `(0, 1, 2)` exit contract:

- **Clone-safe per-turn and per-item queries (`aw runs turns`):** Works on a fresh
  `git clone --depth 1` with zero local `.aw/records/runs/` files. Computes `NULL`-skipping
  medians and totals for tokens, wall time, and exact base-10 decimal costs, and labels every
  per-item figure `[self-reported]` because per-item splits come from agent-emitted
  `AW-ITEM: <id>` lines:
  ```sh
  aw runs turns                              # summary across all tracked turns and items
  aw runs turns --item-kind V                # median tokens and cost per V-item (self-reported)
  aw runs turns --item-kind V --currency EUR # offline conversion to Euro (EUR) from .aw/config/project.json
  aw runs turns --id6 <id6> --role verify    # filter to one artifact and canonical turn_role
  ```
  Offline `--currency <ISO4217>` conversion reads `currency_exchange_rates` from
  `.aw/config/project.json` (with optional `.aw/config/local.json` overrides), makes zero network
  calls, labels converted amounts `[converted: rate=... source=... date=...]`, and refuses (exit
  `1`) when a required exchange rate is absent or when mixed currencies are summed without
  `--currency`.
- **Idempotent crash recovery (`aw runs import-turns <run-id>`):** Recovers missing tracked
  `op: turn` events from durable local run records after a driver crash (cut-off turns are
  recorded with `outcome: interrupted` and skipped on repeat runs for zero duplicates):
  ```sh
  aw runs import-turns <run-id> --dry-run    # preview missing turns without writing logs or committing
  aw runs import-turns <run-id>              # append missing turns once to active lane, parked branch, or main
  ```
  Refuses (exit `1`) to import a currently live run whose `driver.lock` is held or unprobeable,
  and skips untracked `adhoc-prompt` runs cleanly with exit `0` and zero writes.

When finalizing a plan, pass verification flags to `aw ipd finalize` as needed (runner drivers
populate these automatically from attempt verdicts):

- `--verifier-verdict <agrees|disagrees|not-checked|unrecognized>`
- `--decided-by <driver|verifier|human>`
- `--decision <verified|refused|accepted-with-override>`

Run `aw check meta` to verify post-finalize integrity: its `evidence-changed-after-finalize` check
detects any post-finalize change to `Observed evidence` text or `E-*`/`V-*` checklist items on a
finalized `executed` plan without modifying the plan body.

## Open questions

An open question (OQ) records an unresolved decision attached to a repository
artifact (plan, specification, backlog item, or research record) or raised by
an autonomous runner turn. Structured questions use the `aw.question/v2`
JavaScript Object Notation (JSON) schema and are stored as append-only events
in the artifact's existing metadata log (`.aw/records/meta/<artifact-id>.jsonl`),
with a rebuildable `open_questions` index table in `.aw/state/index.db`.

Manage structured open questions with the seven `aw oq` subcommands (each
supports `--agent` and `--json`; mutating commands require `--yes` in
non-interactive, `--agent`, or `--json` mode and accept `--commit` or
`--no-commit`):

- `aw oq add <artifact-id> --from-json <file|-> [--qid OQ-NN]`: validate an
  `aw.question/v2` payload and append an `oq_open` event to the artifact's
  metadata log.
- `aw oq revise <artifact-id> <qid> --from-json <file|-> [--blocking-change-reason <text>]`:
  append a revised `aw.question/v2` payload (`oq_revise`) for an open question
  while keeping the prior event intact. Changing `blocking` from `true` to
  `false` requires `--blocking-change-reason`.
- `aw oq list [--set <set-id>] [--id <artifact-id>] [--status open|resolved|deferred|all] [--blocking] [--format v2|legacy|all]`:
  query indexed structured (`v2`) and legacy Markdown questions directly from
  the SQLite `open_questions` table.
- `aw oq show <artifact-id> [<qid>] [--all]`: load full question details from
  the metadata log (or legacy Markdown) and display each question in the shared
  bordered box.
- `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] [--by user|evidence] [--source cli|askme|runner]`:
  append an `oq_resolve` event. When `--by user` omits `--reason`, the command
  records `"No reason was given."`. When `--by evidence` is used, `--reason`
  must cite an approved decision rule.
- `aw oq defer <artifact-id> <qid> --trigger <text> [--carrier <id>...] [--carrier-evidence <path>] [--carrier-declined <reason>]`:
  append an `oq_defer` event for a non-blocking open question with a revisit
  trigger. Blocking questions cannot be deferred.
- `aw oq check [<artifact-id>]`: validate structured `v2` open questions across
  the repository or for one artifact, exiting `0` when clean and `1` on
  findings.

### Runner question box

Runners (`aw oc run`, `aw agy run`, `aw runs answer`) and `aw oq show` display
structured questions in one shared rounded box:

```text
╭─ Question 1 of 2: Set: billing ID: 42kef-min10 QID: OQ-01 ───────────────╮
│ Subject and purpose: Choose the invoice export format for the billing    │
│ report plan before execution starts.                                     │
├─ Evidence ───────────────────────────────────────────────────────────────┤
│ - Existing exports in src/reports/ write comma-separated values (CSV).   │
├─ Options ────────────────────────────────────────────────────────────────┤
│ Option 1: Export CSV files.                                              │
│     Matches existing reports and needs no new dependency.                │
│ Option 2: Export JSON Lines files.                                       │
│     Preserves nested fields but requires a new downstream parser.        │
├─ Recommendation (strong) ────────────────────────────────────────────────┤
│ Choose Option 1: Export CSV files. Existing consumers already read CSV.  │
╰──────────────────────────────────────────────────────────────────────────╯
Enter an option number, type your own decision, or ask for clarification.
Answer:
```

When a question carries material unknowns, the box includes an `Uncertainty`
section before the bottom border; otherwise that section is omitted. When
`NO_COLOR` is set, `--no-color` is passed, `TERM=dumb`, or stdout is not a
terminal without `FORCE_COLOR`, ANSI styling is omitted. When the terminal
encoding cannot represent Unicode box-drawing characters (or `AW_ASCII_ONLY=1`
or `FORCE_ASCII=1` is set), the box falls back to plain ASCII borders (`+`,
`-`, `|`). Live interactive chat agents do not use this box format.

### Migrating legacy Markdown open questions (`aw migrate questions`)

Existing Markdown `## Open questions` sections remain readable as-is. To copy
them into structured `aw.question/v2` metadata-log events without editing
Markdown bodies, run the opt-in migration command:

1. Run `aw migrate questions` (preview is the default; `--preview` and
   `--dry-run` are aliases) to inspect counts by active versus terminal
   directory and obtain a state-bound `--preview-token`.
2. Run `aw migrate questions --apply --preview-token <token>` (optionally with
   `--commit`) to append migrated events to active artifact metadata logs.

Terminal artifacts (`executed/`, `superseded/`, `not-executed/`, `done/`,
`implemented/`, and terminal research records) are left untouched by default.
Pass `--include-terminal` only when you explicitly intend to append migrated
events to terminal logs. Re-running the migration after applying is an
idempotent no-op. For the other `aw migrate` subcommands, see
[Repository migrations (`aw migrate`)](migrate.md).

## Cross-repository project federation

Project federation connects separate git repositories that each run their own
agent-workflows (AW) project. Every repository keeps its own commits, plans,
scope fences, and isolated lanes. Federation performs read-only queries against
peer repositories and never writes to, fetches, stages, or commits in a peer.

First-version federation supports only projects using `records_backend: repository`
(Decision D8(b)). On unsupported backends (`companion`, `home`, or
`repository-untracked`), `aw install --name` and `aw config` refuse to write a
`federation` block, `aw check` reports a hand-written block as
`federation-unsupported-backend:<backend>`, and peer resolution reports that
peer as `unavailable` with reason `federation-unsupported-backend:<backend>`.

### Registering projects and configuring federation

- **Install registration:** `aw install` automatically registers each installed
  or updated repository in `AW_HOME/config/registry.json` (idempotent). If
  `AW_HOME` is unwritable, installation succeeds with a warning that names
  `aw project attach` as the recovery command. Pass `--name <name>` to write a
  tracked lowercase ASCII kebab-case `federation.name` in `.aw/config/project.json`
  and record `federation_name` in the registry. Pass `--no-register` for scratch
  installs that should skip registry updates.
- **Federation configuration (`aw config`):** Manage tracked project settings
  in `.aw/config/project.json` and machine-local path pins in untracked
  `.aw/config/local.json`. Every `aw config` federation command accepts
  `--dir DIR` to target another repository.
  - `aw config get|set|unset federation.name [--dir DIR]` (required whenever a
    `federation` block exists; never derived from directory names).
  - `aw config get|set|unset federation.peers [--dir DIR]`, plus list verbs
    `aw config add <peer> to federation.peers`,
    `aw config remove <peer> from federation.peers` (alias `rm`), and
    `aw config is <peer> in federation.peers`.
  - `aw config get|set|unset federation.ref [--dir DIR]` (optional integration
    git ref override for this repository when peers read it).
  - `aw config get|set|unset federation.paths.<name> [--dir DIR]` (machine-local
    absolute path pin stored in `.aw/config/local.json`).
- **Inspecting projects and peers (`aw project`):**
  - `aw project list [--prune]` lists every project registered in `AW_HOME`
    with its `federation_name`, `project_id`, target paths, and path existence.
    Pass `--prune` to remove entries whose target paths no longer exist on disk.
  - `aw project peers [--dir DIR | --repo DIR] [--public]` resolves every
    declared peer in `federation.peers` and prints its status (`resolved`,
    `unavailable`, or `ambiguous-peer`), resolution source (`local-binding`,
    `registry`, or `sibling-dir`), integration ref, commit hash, and any
    `local_ahead_hint`. Pass `--public` to omit and redact all local absolute
    filesystem paths.

### Peer resolution and read-only integration-ref precedence

A declared peer resolves through three tiers in order: (1) machine-local
`.aw/config/local.json` `federation.paths.<name>` (`local-binding`), (2) the
`AW_HOME` registry (`registry`, collapsing worktrees that share a git common
directory and returning `ambiguous-peer` when multiple distinct repositories
remain), and (3) a sibling directory named `<name>` (`sibling-dir`). Each
candidate is accepted only when its own tracked `federation.name` matches
through `resolve_project_context`.

Peer artifact state is always read through read-only git plumbing at the peer's
integration ref, never from the peer's working tree and never by running
`git fetch` (there is no `--fetch-peers` flag in v1). The integration ref
resolves in four steps (resolved `OQ-01`):

1. Tracked `federation.ref` on the peer repository, when configured.
2. `origin/HEAD`, falling back to `origin/main` or `origin/master` when an
   `origin` remote exists (with no silent fallback to local `main`; an unfetched
   `origin` yields `peer-ref-not-found`).
3. The sole non-`origin` remote's `HEAD` when `origin` does not exist and
   exactly one remote is configured.
4. Local `refs/heads/main` or `refs/heads/master` when the peer has zero remotes.

When a remote-tracking integration ref is behind the peer's local `main` or
`master` branch, resolution reports a read-only `local_ahead_hint` so the
operator knows local peer commits have not yet been pushed or fetched.

### Project-qualified dependencies, orchestrators, and linting

- **Edge grammar:** Qualify a peer target with `<name>/` after the condition:
  `executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, and
  `state:<type>:<status>:<name>/<id6>`. Set targets (resolved `OQ-02`) use
  `executed:<name>/set/<setid>` (or local `executed:set/<setid>`) and
  `exists:set:<name>/set/<setid>` (or local `exists:set:set/<setid>`);
  `state:set:...` is rejected as malformed.
- **Setting and validating edges:** `aw ipd dependencies set` validates qualified
  edges through the shared federated resolver, normalizes self-qualified edges
  (`<self>/<id6>`) to unqualified form, and accepts `unavailable` declared peers
  only under `--allow-dangling` (never `undeclared-peer` or `ambiguous-peer`).
  In `aw check` and `aw ipd lint`, `undeclared-peer` and `ambiguous-peer` are
  always errors, self-qualification is a warning, and `unavailable` is a warning
  (in `aw check`) or visible advisory with exit `0` (in `aw ipd lint`) unless
  `--require-peers` promotes `unavailable` to an error (exit `1`).
- **Orchestrator rows and Set views:** Orchestrators may declare qualified
  `CONFIRM <name>/<id6> REACHED <status>` rows and `` `<name>/<id6>` `` cells
  in `## Child IPDs`. Lint rule `IPD-S408` reports `unavailable` peer children
  as visible `info` notes (exit `0`). `aw ipd board` and `aw ipd execute-set`
  display peer children read-only with their peer status and never run peer
  plans locally. See `.aw/records/plans/README.md` for the full plan-level
  federation rules.

### Multi-project attention (`aw attention --federation`)

Run `aw attention --federation` (or its aliases `aw next`, `aw att`, `aw todo`)
to scan the current project and its resolved peers read-only in one board:

- `--federation`: scans the current project and all peers in `federation.peers`,
  computes collision-safe `(project, id6)` dependency depths and cycles, and
  lists unavailable peers in the header.
- `--projects a,b`: scans a comma-separated subset of declared federation names
  (implicitly enables `--federation`; exits `2` on any undeclared name).
- `--check-peers`: includes resolved peers' contract violations in `--check`
  gating (requires `--federation` or `--projects`; unavailable peers never fail
  `--check`).
- `--public`: scrubs all local absolute filesystem paths from text, JSON, and
  `--agent` outputs.
- `--format json`: adds `project` to each item and a top-level `peers` list
  whose entries carry `name` (canonical key per resolved `OQ-03`), `status`,
  `root_source`, `ref`, `commit`, `local_ahead_hint`, and `reason`.

### Federated runners and `--allow-unavailable-peers`

Host runners (`aw oc run`, `aw agy run`, `aw codex run`, and `aw kiro run`)
share one federated preflight and gating implementation:

- Preflight refuses `undeclared-peer` and `ambiguous-peer` before starting and
  prints a run-start summary of each queued item's qualified peer dependencies
  with peer status, resolved ref, commit hash, and `local_ahead_hint`.
- An item waiting on an unavailable peer is held with reason
  `peer-unavailable:<name>` while independent items continue; no peer repository
  is ever modified.
- An orchestrator with qualified peer child rows is refused retirement with
  `peer-children-unfinished` or `peer-unavailable` until every peer child
  reaches its required status at the peer integration ref.
- Pass `--allow-unavailable-peers '<why>'` with a non-empty justification to
  release items held on unavailable peers for that run (never waives
  `undeclared-peer` or `ambiguous-peer`, and refuses an empty justification).
  The recorded justification appears in `aw runs` across human, `--json`, and
  `--agent` views.

### Shell completion for federation

Static federation subcommands (`aw project list`, `aw project peers`) and flags
(`--name`, `--no-register`, `--prune`, `--public`, `--require-peers`,
`--federation`, `--projects`, `--check-peers`, `--allow-unavailable-peers`) are
auto-introspected across bash, zsh, and fish completions. Dynamic completion
(`aw __complete`) also completes `aw config` federation keys
(`federation.name`, `federation.peers`, `federation.ref`, and declared
`federation.paths.<name>` keys) and `aw attention --projects` declared peer
names.

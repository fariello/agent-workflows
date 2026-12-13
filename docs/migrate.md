# Repository migrations (`aw migrate`)

This reference documents the `aw migrate` command family and the `--migrate` option on `aw install` and `aw setup` in the `aw` command-line interface (CLI). Use it to upgrade a repository from the legacy `.agents/` layout to `.aw/`, convert legacy Markdown metadata to the v2 event-log format (`metadata_schema: 2`), enable ten-character artifact identifiers (`id10`), or copy legacy Markdown open questions into structured metadata-log events.

For migrating scripts that parse `aw` output to `--agent` JSON Lines (JSONL), see the [CLI output migration guide](cli-migration.md). For the fleet-scale isolate, test, bugfix, and promote runbook using scratch clones, see the [Repository migration lifecycle](repo-migration-lifecycle.md).

## Choosing a migration command

```mermaid
flowchart TD
    Start["Repository upgrade needed"] --> What{"Which migration task?"}
    What -->|"Run all pending layout and metadata steps"| Bare["aw migrate"]
    What -->|"Move legacy .agents/ layout to .aw/"| Layout["aw migrate layout (alias: aw migrate-layout)"]
    What -->|"Convert legacy metadata records to v2 logs"| Meta["aw migrate metadata"]
    What -->|"Run pending metadata after install or setup"| Install["aw install --migrate / aw setup --migrate"]
    What -->|"Opt-in: enable or pause id10 issuance"| Ids["aw migrate artifact-ids"]
    What -->|"Opt-in: copy legacy Markdown open questions"| Oq["aw migrate questions"]
    What -->|"Installed wheel without tools/migrations/"| Wheel{"Which subcommand?"}
    Wheel -->|"aw migrate questions"| Oq
    Wheel -->|"bare aw migrate, layout, metadata, artifact-ids, install/setup --migrate"| Driver["python3 tools/migrations/migrate_repo.py"]
```

## Bare `aw migrate`

Bare `aw migrate` runs all pending layout and metadata migrations in order. It executes by default; pass `--dry-run` to preview without modifying any tracked repository files. `--apply` is accepted as a compatibility alias. A dry run that includes the `m0001` metadata step still writes its gitignored migration journal under `<state_durable>/migrations/m0001/` and deletes its temporary `scratch/` directory on exit (see [Dry-run state](#dry-run-state)).

When no layout migration and no metadata migration are pending, `aw migrate` prints `nothing to migrate` and exits `0`.

Execution order and stopping rules:

1. **Layout step first**: If the repository has a legacy `.agents/` record tree, or a split-brain layout (both `.aw/system/` and non-empty `.agents/workflows/` files) before layout authority has switched to `.aw/`, `aw migrate` runs `Step 1: layout` first. After a layout migration switches authority to `.aw/` (for example with `--leftovers defer` or `--leftovers keep`), files can remain under `.agents/workflows/`. When no legacy record trees remain under `.agents/`, `aw migrate` skips `Step 1: layout`, prints a warning that points to `aw migrate layout cleanup`, and continues to pending metadata migrations (or reports `nothing to migrate`). With `--json`, the warning is in the `warnings` and `next` fields. With `--agent`, it is a warning diagnostic with rule `migrate.layout-leftovers`. Run `aw migrate layout cleanup` to remove the leftovers that the layout migration recorded, and remove any other stale files under `.agents/workflows/` by hand once you no longer need them.
2. **Uncommitted-layout stop**: When applying, if the layout step leaves uncommitted moves under the records root, `aw migrate` stops after the layout step, exits `1`, and does not start the metadata step. Commit the moved files (or run `aw migrate --commit`) before continuing.
3. **Metadata step next**: After layout is clean (or skipped), `aw migrate` runs each pending metadata migration in chain order.

Supported flags on bare `aw migrate`:

| Flag | Behavior |
| --- | --- |
| `--dry-run` | Preview pending layout and metadata steps without modifying any tracked files. The `m0001` metadata step keeps its gitignored journal and removes its temporary `scratch/` directory. |
| `--apply` | Compatibility alias. Bare `aw migrate` executes by default. |
| `--commit` | Commit layout changes (path-scoped, no push). Required to commit non-interactively. |
| `--no-commit` | Do not offer to commit layout changes. |
| `--force` | Forward `--force` to the metadata step only. |
| `--force-worktree` | Forward `--force-worktree` to the metadata step only. |
| `--agent` | Emit machine-readable `aw.agent/v1` JSONL records. |
| `--json` | Emit structured JavaScript Object Notation (JSON) output. |

Bare `aw migrate` never enables opt-in `id10` artifact ID issuance (`aw migrate artifact-ids`) and never migrates legacy Markdown open questions (`aw migrate questions`).

## Layout migration (`aw migrate layout` and `aw migrate-layout`)

`aw migrate layout` is the canonical command for moving a legacy `.agents/` repository layout into the canonical `.aw/` hierarchy and records backend. `aw migrate-layout` is retained as a top-level alias with identical flags and output.

The engine moves files directly rather than copying them (using `git mv` for tracked files to preserve git history and avoid a split-brain tree). Every transaction is recorded in a crash-safe journal under `.aw/state/durable/`. If a run is interrupted, inspect it with `status`, complete it with `resume`, or restore original paths with `rollback`.

### Actions

```bash
aw migrate layout             # run interactive guided wizard (default)
aw migrate layout inventory   # list discovered legacy files and roots
aw migrate layout plan        # build and display the move plan
aw migrate layout apply       # execute the planned layout transaction
aw migrate layout status      # inspect the active transaction journal
aw migrate layout resume      # complete an interrupted transaction
aw migrate layout rollback    # undo staged moves back to legacy locations
aw migrate layout cleanup     # remove deferred legacy leftovers after confirmation
```

### Options

| Flag | Default | Behavior |
| --- | --- | --- |
| `--target-backend {repository,companion,home}` | `repository` | Choose where migrated records live: `.aw/records/` in the repository, an attached companion repository, or `~/.aw/projects/<id>/records/`. |
| `--leftovers {keep,remove,defer}` | `defer` | Choose how to handle unclassified legacy files: leave in place (`keep`), delete (`remove`), or record for later cleanup (`defer`). Files are never deleted without an explicit `remove`. |
| `--rename-to-grammar` | Off | Rename migrated durable records to the uniform `.type.md` naming grammar (comms and research keep their own naming). Interactive runs ask when neither this flag nor config `rename_to_grammar` is set; non-interactive runs leave existing filenames unchanged. |
| `--config PATH` | None | Load non-interactive answers from a JSON configuration file. |
| `--root LABEL=PATH` | None | Add an extra legacy root to inventory (repeatable). |
| `--output PATH` | None | Write JSON output to a file path. |
| `--dry-run` | Off | Show the migration plan without modifying the filesystem. |
| `--apply` | Off | Execute an approved migration transaction. |
| `--confirm` | Off | Provide explicit high-warning confirmation for `cleanup` or `apply`. |
| `-y`, `--yes` | Off | Run non-interactively and auto-confirm prompts, including the final commit (`--leftovers` defaults to `defer`). |
| `--commit` / `--no-commit` | Prompt when interactive | Commit path-scoped layout changes without pushing (`--commit` is required to commit non-interactively), or skip the commit offer (`--no-commit`). |

### Companion backend setup

The layout subcommand does not accept a `--companion-dir` flag. To migrate records into a private companion repository, attach or configure the companion directory first, then run layout migration with `--target-backend companion`:

```bash
aw storage attach --companion-dir /path/to/companion-repo
aw migrate layout --target-backend companion --leftovers defer
```

You can also attach a companion repository during install or preset relocation with `aw install --preset public-target-private-companion --companion-dir /path/to/companion-repo`.

## Metadata migration (`aw migrate metadata`)

`aw migrate metadata` converts pre-cutover Markdown metadata (bullet blocks and inline history) into append-only per-record event logs under `.aw/records/meta/<id>.jsonl`, updates compact front-matter mirrors, and stamps `"metadata_schema": 2` in `.aw/config/project.json`.

### Default execution mode and integrated layout stage

`aw migrate metadata` executes by default. Pass `--dry-run` to preview without modifying tracked files; `--apply` is accepted as a compatibility alias.

When a legacy `.agents/` record tree still exists, `aw migrate metadata` runs the layout migration stage automatically inside the same transaction journal. If the metadata stage fails, the rollback restores both the metadata edits and the layout moves together. By contrast, bare `aw migrate` runs `aw migrate layout` as a separate first step and stops if layout moves remain uncommitted in the records root.

#### Dry-run state

A `--dry-run` modifies zero tracked files. Before it writes any state, it makes sure `.aw/state/` is ignored, through `.aw/.gitignore` or `.git/info/exclude`. It builds its preview in the temporary directory `<state_durable>/migrations/m0001/scratch/` and deletes that directory on exit. It intentionally keeps the gitignored migration journal `<state_durable>/migrations/m0001/journal.json` (typically `.aw/state/durable/migrations/m0001/journal.json`) next to `descriptions.jsonl`. The journal records the artifact identifiers that the dry run minted and the descriptions that it cached. Later dry runs and the apply run reuse them, so identifiers and descriptions stay the same from preview to apply. `git status` stays clean after a dry run.

### Step-1 preflight gates

Before modifying files, `aw migrate metadata` enforces step-1 preflight checks:

- **Linked git worktree (`WORKTREE`)**: Refuses to run inside a linked git worktree unless you pass `--force-worktree`. `--force` never overrides the linked-worktree refusal. If git cannot determine the common directory, the refusal is unconditional.
- **Dirty records, lock, lanes, and sidecar (`--force`)**: Passing `--force` overrides four preflight refusals:
  1. Uncommitted changes under the records root (unless already exempted by `--include-paths`).
  2. A held or unprobeable repository integration lock.
  3. Linked worktrees that have unmerged or uncommitted changes under the plans tree.
  4. A missing expected migration sidecar.

### Short-description options and privacy boundaries

During migration, records that do not already carry an inline `short_description` need one before step-6 verification passes. Because model-backed generation sends record text to an external host, choose the mode that matches your repository privacy boundary:

| Option | Default | Behavior and privacy boundary |
| --- | --- | --- |
| `--describe-host {oc,agy}` | `oc` | Host for tool-less `short_description` generation. `oc` invokes a tool-less OpenCode `aw-describe` agent with all tools and permissions denied and sends every described record's full text to the configured host and model. `agy` is refused (design decision OQ-31) unless `--describe-fallback title` is selected. |
| `--describe-model PROVIDER/MODEL` | OpenCode host default | Override the model used by the OpenCode `aw-describe` agent (for example `openai/gpt-5.4-mini`). |
| `--describe-limit N` | Unlimited | Describe at most `N` uncached records in one run. Passing `--describe-limit 0` makes zero model calls, reuses cached entries from the crash-safe gitignored journal `<state_durable>/migrations/m0001/descriptions.jsonl`, and lists remaining uncached records as lacking a description. |
| `--describe-fallback {none,title}` | `none` | Offline mode. Passing `title` derives each `short_description` deterministically from the record's first-level Markdown heading (H1) or filename stem with zero model calls, so no record text leaves the machine. |
| `--no-describe` | Off | Skip short-description generation without sending any record text to any model. `--no-describe` does not reuse cached journal entries from `descriptions.jsonl`, so step-6 verification refuses apply whenever any non-exempt record lacks an inline `short_description`. |

Generated and cached descriptions are persisted in the locked, crash-safe gitignored journal `<state_durable>/migrations/m0001/descriptions.jsonl` (typically `.aw/state/durable/migrations/m0001/descriptions.jsonl`), so an interrupted run can resume without repeating prior model calls.

### Staging extra files and private-repo leak gate

- **`--include-paths PATH [PATH ...]`**: Stage explicitly named repository files into the single migration commit before the step-4a marker records the staged tree, and exempt those explicitly named dirty files under the records root from the step-1 uncommitted-records preflight refusal. Each path must name a single file; directories, gitignored files, and any path under `<records_root>/meta/` are refused.
- **`--no-leak-gate`**: Allow apply on private repositories that have pre-existing `leak_sanitizer` findings (such as historical local paths or handles). All leak diagnostics remain visible in the output report.

Example commands:

```bash
# Preview metadata migration with offline deterministic descriptions (zero model calls)
aw migrate metadata --dry-run --describe-fallback title

# Preview with a specific OpenCode model, capping new model calls to 10 records
aw migrate metadata --dry-run --describe-model <provider/model> --describe-limit 10

# Apply metadata migration on a private repo with offline title descriptions
aw migrate metadata --describe-fallback title --no-leak-gate
```

## Install and setup integration (`aw install --migrate` and `aw setup --migrate`)

After a non-dry-run `aw install` or `aw setup` finishes updating framework files, it checks for pending metadata migrations:

- **Interactive terminal (TTY) without `--migrate`**: Prints each pending migration and prompts `[y/N]` (default No) to run it immediately.
- **Non-interactive run, `--yes`, or `aw install all --yes` without `--migrate`**: Reports pending migrations and never auto-runs them.
- **With `--migrate`**: Runs pending metadata migrations immediately after install or setup without prompting. `--migrate` still enforces every step-1 preflight gate and never adds `--force` or `--force-worktree`.

```bash
aw install . --migrate
aw setup --root ~/projects --migrate
```

Layout migration during install or setup is controlled separately by `--to-aw` (migrate a detected legacy `.agents/` layout to `.aw/`) and `--keep-legacy` (keep updating `.agents/` in place during the deprecation window).

## Opt-in subcommands (`aw migrate artifact-ids` and `aw migrate questions`)

Two migration subcommands are strictly opt-in and never run under bare `aw migrate`. Both preview by default (`--preview` and `--dry-run` are aliases), print a state-bound `--preview-token`, require `--apply --preview-token <token>` to apply the migration (refusing if repository state changed since preview), and accept `--commit` and `--no-commit`.

### `aw migrate artifact-ids`

Enables or pauses issuance of ten-character mnemonic artifact IDs (`id10`, shape `MNCuVCu-CuVCuMN`) in `.aw/config/project.json` without rewriting existing legacy `id6` records or logs:

```bash
aw migrate artifact-ids                                   # preview prerequisites and print token
aw migrate artifact-ids --apply --preview-token <token>   # set artifact_ids.issuance_mode to "id10"
aw migrate artifact-ids --pause                           # revert future mints to id6 (existing id10 stays readable)
```

See [`.aw/QUICKSTART.md`](../.aw/QUICKSTART.md) for the prerequisite list checked during preview.

### `aw migrate questions`

Copies legacy Markdown `## Open questions` entries into structured `aw.question/v2` metadata-log events (`oq_open`, `oq_resolve`, `oq_defer`) without editing Markdown bodies:

```bash
aw migrate questions                                      # preview counts and print token
aw migrate questions --apply --preview-token <token>      # append migrated events for active records
aw migrate questions --apply --preview-token <token> --include-terminal
```

Terminal directories (`executed/`, `superseded/`, `not-executed/`, `done/`, `implemented/`, and terminal research records) are left untouched unless `--include-terminal` is passed. See the [Human TTY guide](cli-human-guide.md#migrating-legacy-markdown-open-questions-aw-migrate-questions) for details.

## Packaged wheel versus source checkout

The one-time repository migration engines (`layout_migration`, `m0001_*`, and `artifact_ids`) live under `tools/migrations/` in the `agent-workflows` source tree and are intentionally excluded from the installed Python wheel.

| Command | Runs from installed wheel? | Behavior when `tools/migrations/` is absent |
| --- | --- | --- |
| `aw migrate` (bare) | No | Raises `ToolsMigrationUnavailableError` |
| `aw migrate layout` / `aw migrate-layout` | No | Raises `ToolsMigrationUnavailableError` |
| `aw migrate metadata` | No | Raises `ToolsMigrationUnavailableError` |
| `aw migrate artifact-ids` | No | Raises `ToolsMigrationUnavailableError` |
| `aw install --migrate` / `aw setup --migrate` (when migrations are pending) | No | Fails the pending migration step with `ToolsMigrationUnavailableError` |
| `aw migrate questions` | Yes | Imports `agent_workflows/question_migration.py` from the shipped package |

When running from an installed wheel without `tools/migrations/`, `ToolsMigrationUnavailableError` directs you to run the standalone driver from an `agent-workflows` source checkout:

```bash
python3 tools/migrations/migrate_repo.py <repo>          # scratch-clone rehearsal mode (default; live repo untouched)
python3 tools/migrations/migrate_repo.py <repo> --live   # promote verified migration to the live repository
```

`tools/migrations/migrate_repo.py` runs in isolated scratch-clone rehearsal mode by default and modifies the live repository only when `--live` is passed. See the [Repository migration lifecycle](repo-migration-lifecycle.md) runbook for the full staged procedure.

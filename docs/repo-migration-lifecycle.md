# Repository migration lifecycle (isolate, test, bugfix, promote)

This runbook defines the repeatable procedure for bringing managed repositories up to the current `agent-workflows` layout, metadata schema, and artifact identifier format (`id10`, shape `MNCuVCu-CuVCuMN`) before retiring legacy six-character artifact identifiers (`id6`) and one-time command-line interface (CLI) migrations from the `agent_workflows` package.

Every migration must pass in an isolated scratch clone before the operator applies it to a live repository.

## Process overview

```mermaid
flowchart TD
    A["Phase 0: Fleet triage"] --> B["Phase 1: Isolate scratch clone"]
    B --> C["Phase 2: Test upgrade pipeline"]
    C --> D{"All stages green?"}
    D -->|No| E["Phase 3: Bugfix loop"]
    E --> B
    D -->|Yes| F["Phase 4: Promote to live repository"]
    F --> G{"More repositories?"}
    G -->|Yes| B
    G -->|No| H["Phase 5: Toolkit cleanup"]
```

## Terminology

- **Toolkit repository**: this `agent-workflows` repository, which provides the `aw` CLI and `tools/migrations/convert_id6_to_id10.py`.
- **Live repository**: the real target Git repository being upgraded.
- **Scratch clone**: a standalone `git clone` of a live repository used only for testing. Do not use a linked Git worktree for target migration tests because `aw migrate metadata` refuses linked worktrees by default and a linked worktree shares `.git/` state with the live repository.
- **External records directory**: any directory outside the repository working tree referenced by `.aw/config/project.json` or `.aw/config/local.json` (for example under `companion` or `home` records backends).

## Phase 0: Fleet triage (read-only)

1. Run a read-only survey across all managed repositories without executing `aw` mutations:

   ```sh
   python3 tools/aw_repo_survey.py --offline --no-run-aw --scan <repos-root> -o <scratch-dir>/fleet-survey.json
   ```

2. Group each repository into one migration cohort:

| Cohort | Current state | Required stages |
| --- | --- | --- |
| A | Legacy `.agents/` layout with no `.aw/config/project.json` | Stages 1 through 5 |
| B | `.aw/` layout with `metadata_schema < 2` or unstamped | Stages 2 through 5 |
| C | Non-default placement (`public-target-private-companion`, `completely-clean-target`, `repository-untracked`, or external records backend) | Applicable stages 1 through 5, with external copy isolation |
| D | `.aw/` layout already at `metadata_schema: 2` with tracked `id6` records | Stage 5 (plus Stage 2 if framework refresh is needed) |

3. Process one representative repository from Cohort A first, then one representative from each remaining cohort, then the remaining repositories. Migrate the toolkit repository itself last, immediately before Phase 5.

## Phase 1: Isolate scratch clone

Perform these steps for each target repository before running any migration command.

1. Inspect the live repository read-only:
   - Check `git status` and note the active branch.
   - Read `.aw/config/project.json` and `.aw/config/local.json` (when present) to check for an external records directory.
2. Create a standalone scratch clone and detach its remote so no test or hook can push:

   ```sh
   git clone --no-hardlinks <live-repo> <scratch-dir>/<repo-name>
   git -C <scratch-dir>/<repo-name> checkout <active-branch>
   git -C <scratch-dir>/<repo-name> remote remove origin
   ```

3. Copy untracked and gitignored `agent-workflows` files from the live repository into the scratch clone.

| Category | Copy into scratch clone? | Reason |
| --- | --- | --- |
| `.aw/config/local.json` | Yes | Preserves machine placement and delivery overrides |
| `.aw/records/prompts/untracked/`, `.aw/records/comms/untracked/`, `.aw/inbox/` | Yes | Exercises local record paths without losing them |
| Gitignored `.aw/records/` (when records are untracked in the target repository) | Yes | A bare `git clone` omits gitignored records |
| Untracked or gitignored subdirectories inside legacy `.agents/` (for example `.agents/comms/local/`, `.agents/prompts/local/`) | Yes | Exercises layout migration against the real directory tree |
| External records directory (`companion` or `home` backend) | Yes, into `<scratch-dir>/<repo-name>-companion` | Repoint the scratch clone config to the copy so the live external directory is never modified |
| `.aw/state/` | No | Holds runtime locks and disposable SQLite caches rebuilt by `aw` |
| `.aw/worktrees/` | No | Linked worktree pointers reference the live repository |
| Build and environment caches (`.venv/`, `node_modules/`, `__pycache__/`, `dist/`, `target/`) | No | Unrelated to record migration |

4. Record a pre-migration baseline in `<scratch-dir>/<repo-name>-baseline.txt` containing the file count and relative paths of all records under `.agents/` or `.aw/records/`. Use this baseline in Stage 4 to confirm zero records were lost.

## Phase 2: Test upgrade pipeline

Run each applicable stage inside `<scratch-dir>/<repo-name>` in order. Always preview before applying, and commit after each applied stage so any failure isolates to a single stage.

### Stage 1: Layout migration (Cohort A only)

Skip this stage if the repository already uses `.aw/` and has no legacy `.agents/` record tree.

1. Preview: `aw migrate layout --dry-run`
2. Inspect planned moves and leftover handling.
3. Apply: `aw migrate layout --no-interactive --target-backend repository --rename-to-grammar --leftovers remove -y --commit` (or use `--target-backend companion` / `home` for non-repository backends). Using `--leftovers remove` clears legacy `.agents/README.md` and `.agents/docs/README.md` so Stage 3 does not re-trigger an embedded layout pass. Layout changes must be committed before Stage 3 can run.

### Stage 2: Framework install and refresh

1. Preview: `aw install --no-interactive --dry-run`
2. Inspect the resolved preset, `AGENTS.md` managed sections, host shims (`.claude/`, `.opencode/`, `.agents/skills/`), `.gitignore`, and hooks.
3. Apply `aw install --no-interactive --no-backup -y` (passing explicit placement flags if needed). Pass `--no-backup` because Git already tracks the pre-install commit and writing `.agent-workflows-installer-backups/` at the repository root would leave stale backup directories behind. Review `git diff` and commit if not auto-committed.

### Stage 3: Metadata-v2 migration

Skip this stage if `.aw/config/project.json` already records `"metadata_schema": 2`.

1. Preview: `aw migrate metadata --dry-run --describe-model <provider/model>` (specify an explicit provider/model rather than relying on an unconfigured free host default).
2. Inspect discovered records, legacy renames, citation rewrites, generated descriptions, and preflight checks.
3. Apply: `aw migrate metadata --apply --describe-model <provider/model>` (add `--no-leak-gate` only for private repositories whose pre-existing historical files legitimately contain local paths or handles; diagnostics remain visible in the output). Review `git diff` and verify the migration commit.

### Stage 4: Pre-conversion verification (still on `id6`)

All four checks must pass before running Stage 5:

1. Run `aw index rebuild` and confirm `invalid: 0` and record counts match the Phase 1 baseline.
2. Run `aw check` and record every finding. Confirm the migration introduced zero new errors.
3. Run `aw attention` and `aw doctor` and confirm clean output.
4. Run the target repository's own test suite, if one exists, and confirm it passes.

### Stage 5: Convert `id6` to `id10`

1. Preview and write the candidate mapping:

   ```sh
   python3 <toolkit-repo>/tools/migrations/convert_id6_to_id10.py <scratch-dir>/<repo-name> \
     --map-out <scratch-dir>/<repo-name>-id-map.json
   ```

2. Inspect the `WARNING: all-letter id6 matches outside records` section. Confirm that no ordinary English word or code identifier was matched. If any false positive appears, stop and fix the converter in Phase 3 before applying.
3. Apply the conversion using the inspected map:

   ```sh
   python3 <toolkit-repo>/tools/migrations/convert_id6_to_id10.py <scratch-dir>/<repo-name> \
     --apply --map-in <scratch-dir>/<repo-name>-id-map.json
   ```

4. Verify all six post-conversion criteria inside `<scratch-dir>/<repo-name>`:
   - Dry re-run of `convert_id6_to_id10.py . --allow-dirty` reports `0 legacy id6 values found`.
   - `aw index rebuild` reports `invalid: 0` with the exact same artifact, walkthrough, and review counts as Stage 4.
   - `aw check` reports zero new errors compared to Stage 4. If a pending orchestrator implementation plan document (IPD) reports a stale coverage hash after its child identifiers changed, re-run `aw ipd coverage <id10>`. If `AGENTS.md` managed-section hashes changed, re-run `aw install` (or `python3 -m tools.regen_agents_block` in the toolkit repository).
   - `aw attention` displays full 11-character `id10` values without truncation under the `ID` column heading.
   - The target repository's own test suite passes, if one exists.
   - Commit the conversion in the scratch clone.

## Phase 3: Bugfix loop

Run this phase whenever any command in Phase 2 fails, refuses unexpectedly, drops or corrupts a file, or produces a false-positive replacement.

1. Keep the failed scratch clone intact as a reproducer. Do not hand-patch around a toolkit defect inside the target repository.
2. Classify the failure:
   - **Toolkit defect**: a bug in `agent_workflows/` or `tools/migrations/convert_id6_to_id10.py`.
   - **Repository data defect**: genuinely broken or ambiguous data in the target repository (for example, a malformed slug that requires a human naming choice). Record the required one-off fix for that repository.
3. Fix each toolkit defect in the toolkit repository:
   - Create an isolated worktree (IWT) from `main` under `.aw/worktrees/fix-<slug>`. Never edit directly on `main`.
   - Add a focused regression test reproducing the exact shape encountered in the target repository.
   - Implement the fix and run the affected `pytest` tests, `ruff`, `mypy`, and `pre-commit` inside the isolated worktree.
   - Commit via `aw commit` and fast-forward merge into `main` under `aw integration-lock -- git merge --ff-only <branch>`.
4. Delete the failed scratch clone and repeat Phase 1 and Phase 2 from scratch. A fix is complete only when a fresh scratch clone passes Stages 1 through 5 with zero manual workarounds.

## Phase 4: Promote to live repository

Promote a target repository only after a fresh scratch clone passes Phase 2 cleanly.

1. Confirm the live repository working tree is clean (`git status` empty).
2. Create a local recovery tag or branch in the live repository before mutating it (for example `git tag pre-aw-migration-YYYYMMDD`).
3. Run the verified sequence on the live repository, committing after each stage.
   - **Unresolved fleet timing choice (delegated to the operator):** The operator may apply Stage 5 (`convert_id6_to_id10.py`) to each live repository immediately after Stage 4 so each repository is touched once, or hold Stage 5 for a single fleet pass after all target repositories reach Stage 4 (`metadata_schema: 2`). Dual-format readers remain active on `main` until Phase 5, so either timing is safe.
4. Save `<repo-name>-id-map.json` in a local archive directory outside the repository (for offline lookup of pre-cutover `AW-Item: <id6>` Git commit trailers). Do not rewrite Git history unless you explicitly choose a separate message-only filter step.
5. Run final `aw index rebuild`, `aw check`, `aw attention`, and the repository's test suite on the live repository.
6. Delete `<scratch-dir>/<repo-name>` (and `<scratch-dir>/<repo-name>-companion`, if created) once live verification passes.

## Phase 5: Toolkit cleanup (after all live repositories are migrated)

Execute Phase 5 only after every live managed repository and the toolkit repository itself have completed Stages 1 through 5:

1. Remove legacy `id6` validation, dual-format issuance mode (`artifact_ids.issuance_mode`), and `agent_workflows/migrations/artifact_ids.py` from `agent_workflows/`.
2. Move one-time migration engines (`agent_workflows/migrations/m0001_*.py` and `agent_workflows/layout_migration.py` along with its supporting migration modules) out of `agent_workflows/` into `tools/migrations/`.
3. Retain a minimal schema-version guard in `agent_workflows/` so `aw` fails closed with an actionable pointer if invoked against an unmigrated repository.

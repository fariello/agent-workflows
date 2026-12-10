---
id: 34mip-gaq17
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/34mip-gaq17.jsonl; use `aw show 34mip-gaq17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document the aw migrate command family in README and reference docs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog item `86boy-wec38` carries two resolved documentation open questions from the metadata-store implementation (`85quk-mut12` OQ-08 and `69wib-tex39` OQ-05). Users currently have no README or reference documentation for `aw migrate`, `aw migrate layout`, bare `aw migrate`, `aw install --migrate` (and `aw setup --migrate`), or `aw migrate metadata` with its `--describe-host`, `--describe-model`, `--describe-limit`, and `--no-describe` options. The maintainer originally assigned this work to the pre-cutover documentation patch plan `56gov-sed71`, but both `56gov-sed71` and the atomic cutover plan `45mih-hop53` executed before `56gov-sed71` was widened.

Three documentation defects exist on `main` today. First, `README.md` documents only the legacy `aw migrate-layout` alias and shows a nonexistent `--companion-dir` flag on `aw migrate-layout`. Second, `docs/` contains no command reference for the `aw migrate` family, and `docs/cli-human-guide.md` lists only `aw migrate questions` in its quick-reference table. Third, both `.aw/QUICKSTART.md` and `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` state falsely that `aw migrate metadata` is dry-run by default, whereas live `aw migrate` and `aw migrate metadata` execute by default and require `--dry-run` to preview.

## Scope

Author complete, accurate user documentation for the `aw migrate` command family and its `aw install --migrate` and `aw setup --migrate` integration across six tracked files: create `docs/migrate.md`; update `README.md`, `docs/README.md`, and `docs/cli-human-guide.md`; and align `.aw/QUICKSTART.md` with `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`. Validate every documented command and flag against the live command-line interface (CLI), `agent_workflows/docs_check.py`, and the repository test suite.

EXCLUDES: changing CLI behavior, parser flags, or runtime messages in `agent_workflows/cli.py`, `agent_workflows/doctor.py`, or `tools/migrations/`; modifying `docs/repo-migration-lifecycle.md` (which already covers the operator fleet scratch-clone runbook); modifying `docs/cli-migration.md` (which covers 2.0.0 `--agent` output migration); and running migrations against this repository.

## Goal

Provide accurate, user-facing README and reference documentation for bare `aw migrate`, `aw migrate layout`, `aw migrate metadata` (including `--describe-host`, `--describe-model`, `--describe-limit`, `--describe-fallback`, and `--no-describe`), `aw install --migrate` and `aw setup --migrate`, and the opt-in `aw migrate artifact-ids` and `aw migrate questions` boundaries. Correct the stale `aw migrate` facts in `README.md`, `.aw/QUICKSTART.md`, and `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Reference guide

- [x] E-01 Create `docs/migrate.md` as the user reference for the `aw migrate` command family, written per `.aw/system/workflows/technical-writing/technical-writing.md` with zero em or en dashes. Include a Mermaid `flowchart TD` decision diagram and all six prose reference sections specified under `## Proposed changes` item 1 (seven sections total: decision diagram, bare `aw migrate`, `aw migrate layout` and `aw migrate-layout`, `aw migrate metadata`, `aw install --migrate` and `aw setup --migrate`, opt-in `aw migrate artifact-ids` and `aw migrate questions`, and the packaged-wheel vs source-checkout boundary).
  - Depends on: none
  - Expected outcome: `docs/migrate.md` exists, covers every subcommand and option listed in `## Proposed changes` item 1 with zero em/en dashes and zero broken internal links, and matches live CLI `--help` output.
  - Execution state: performed

### Task group 2: README and index integration

- [x] E-02 Update `README.md` by replacing ``## Layout Migration (`aw migrate-layout`)`` with ``## Repository Migrations (`aw migrate`)``. Cover bare `aw migrate`, `aw migrate layout` (noting `aw migrate-layout` as an alias and removing the invalid `--companion-dir` flag from the companion scenario), `aw migrate metadata` and its key options (`--dry-run`, `--describe-host`, `--describe-model`, `--describe-limit`, `--describe-fallback`, `--no-describe`, `--force`, `--force-worktree`, `--no-leak-gate`), `aw install --migrate` and `aw setup --migrate`, and links to `docs/migrate.md` and `docs/repo-migration-lifecycle.md`. Update the deprecation policy bullet under `## Bounded Legacy Compatibility & Deprecation Policy` to recommend `aw migrate layout` (noting `aw migrate-layout` as an alias), and preserve zero em or en dashes across `README.md`.
  - Depends on: E-01
  - Expected outcome: `README.md` documents the full `aw migrate` family accurately, contains no invalid `aw migrate-layout --companion-dir` command, links to `docs/migrate.md`, and passes `agent_workflows/docs_check.py::check_doc` with zero findings.
  - Execution state: performed

- [x] E-03 Update `docs/README.md` by adding a bullet under `## Documents` linking `[Repository migrations (aw migrate)](migrate.md)` and distinguishing it from `docs/cli-migration.md` and `docs/repo-migration-lifecycle.md`. Update `docs/cli-human-guide.md` by adding quick-reference rows under `## Quick reference` for `aw migrate --dry-run`, `aw migrate`, `aw migrate layout`, `aw migrate metadata --dry-run`, and `aw migrate artifact-ids` (keeping the existing `aw migrate questions` row without duplication), plus a pointer to `docs/migrate.md` under `## Quick reference` or `### Migrating legacy Markdown open questions (aw migrate questions)`. Preserve zero em or en dashes.
  - Depends on: E-01
  - Expected outcome: Both `docs/README.md` and `docs/cli-human-guide.md` link cleanly to `docs/migrate.md` and list the `aw migrate` commands accurately with zero `docs_check` findings.
  - Execution state: performed

### Task group 3: Quickstart parity

- [x] E-04 Correct the stale `aw migrate metadata` bullet in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md` so both state accurately that bare `aw migrate` and `aw migrate metadata` execute by default and take `--dry-run` to preview (`--apply` is a compatibility alias), note `aw install --migrate` / `aw setup --migrate`, and point to `docs/migrate.md`. Keep `.aw/QUICKSTART.md` byte-identical to `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`.
  - Depends on: E-01
  - Expected outcome: Neither `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` nor `.aw/QUICKSTART.md` claims `aw migrate metadata` is dry-run by default; `.aw/QUICKSTART.md` matches `_QUICKSTART_TEMPLATE` byte-for-byte; zero em or en dashes appear in either copy.
  - Execution state: performed

### Task group 4: Verification and commit

- [x] E-05 Execute every validation command under `## Required tests / validation` and commit all modified files in `scope_paths` (`aw show 34mip-gaq17`, plus this plan) via `aw commit`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every verification gate under `## Required tests / validation` passes with zero regressions, and all edits land in one path-scoped `aw commit`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- User-facing documentation (`README.md`, `docs/*.md`, `.aw/QUICKSTART.md`) must contain zero em dashes (`U+2014`) or en dashes (`U+2013`), enforced by `agent_workflows/docs_check.py::check_no_unicode_dashes` and `tests/test_docs_check.py::DocCheckTests::test_no_findings_across_docs`.
- Every Markdown link and backticked `aw <subcommand>` invocation under `docs/` is verified by `agent_workflows/docs_check.py::check_docs_dir`.
- `.aw/QUICKSTART.md` is installed from `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` (`agent_workflows/engine.py::QUICKSTART_PATH`), and `agent_workflows/placement_switch.py` checks installed copies against `_QUICKSTART_TEMPLATE`, so both files must stay byte-identical.
- Pending plan `26yaj-mek30` also lists `agent_workflows/engine.py` in its scope (editing `agents_pointer_prose`, a separate symbol from `_QUICKSTART_TEMPLATE`); isolated worktree execution and merge-and-revalidate handle integration cleanly.
- Technical writing standard `.aw/system/workflows/technical-writing/technical-writing.md` applies to this plan and to all documentation files it authors or revises, including requirement 12 (Mermaid diagrams matching the text).
- Code references use symbols and quoted strings rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `aw show 56gov-sed71 --history`, `aw show 45mih-hop53 --format json`, `aw show 86boy-wec38 --history` | Maintainer originally assigned `86boy-wec38` to the pre-cutover patch plan `56gov-sed71`, but `56gov-sed71` (2026-11-25) and cutover `45mih-hop53` (2026-12-03) both executed without widening `56gov-sed71`. The repository is now post-cutover (`CURRENT_METADATA_SCHEMA = 2`), so documentation updates target live files directly. |
| F-02 | ``README.md#Layout Migration (`aw migrate-layout`)``, `agent_workflows/cli.py::_configure_migrate_layout_parser` | `README.md` documents only the legacy `aw migrate-layout` alias, omits bare `aw migrate`, `aw migrate layout`, `aw migrate metadata`, and `aw install --migrate`, and shows an invalid `aw migrate-layout --target-backend companion --companion-dir /path/to/companion-repo` invocation (`_configure_migrate_layout_parser` has no `--companion-dir` flag; companion attachment uses `aw storage attach --companion-dir` or `aw install --preset public-target-private-companion --companion-dir`). |
| F-03 | `.aw/QUICKSTART.md`, `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`, `agent_workflows/cli.py::_run_migrate_metadata` | Both `.aw/QUICKSTART.md` and `_QUICKSTART_TEMPLATE` state that `aw migrate metadata` is `dry-run by default; pass --apply`, whereas live `aw migrate` and `aw migrate metadata` execute by default (`--dry-run` previews; `--apply` is a compatibility alias). |
| F-04 | `docs/README.md`, `docs/cli-human-guide.md`, `docs/repo-migration-lifecycle.md`, `docs/cli-migration.md` | `docs/` has no command reference for the `aw migrate` family (`docs/cli-migration.md` covers 2.0.0 `--agent` output migration; `docs/repo-migration-lifecycle.md` is the fleet scratch-clone runbook; `docs/cli-human-guide.md` covers only `aw migrate questions`). |
| F-05 | `agent_workflows/migrations/chain.py::load_tools_migration`, `agent_workflows/cli.py::_run_migrate_questions`, `tools/migrations/migrate_repo.py` | One-time migration engines (`layout_migration`, `m0001_*`, `artifact_ids`) live under `tools/migrations/` outside the installed wheel. Invoking bare `aw migrate`, `aw migrate layout` / `aw migrate-layout`, `aw migrate metadata`, `aw migrate artifact-ids`, or pending-migration execution under `aw install --migrate` / `aw setup --migrate` from an installed wheel raises `ToolsMigrationUnavailableError` directing the operator to `python3 tools/migrations/migrate_repo.py <repo>` (which runs in scratch-clone rehearsal mode by default and requires `--live` to promote). By contrast, `aw migrate questions` imports `agent_workflows/question_migration.py` and runs directly from an installed wheel. |
| F-06 | `agent_workflows/engine.py::handle_pending_migrations_after_install`, `tests/test_install_migrate_prompt.py` | After non-dry-run `aw install` or `aw setup`, pending metadata migrations trigger a `[y/N]` prompt on an interactive terminal, are never auto-run under `--yes` or `aw install all --yes` or non-interactive runs, and run without prompting only when `--migrate` is passed (still enforcing step-1 preflight gates without adding `--force` or `--force-worktree`). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E01["E-01: Author docs/migrate.md"] --> E02["E-02: Update README.md"]
    E01 --> E03["E-03: Update docs/README.md and docs/cli-human-guide.md"]
    E01 --> E04["E-04: Align .aw/QUICKSTART.md and _QUICKSTART_TEMPLATE"]
    E02 --> E05["E-05: Validate docs_check, CLI parity, pytest, and commit"]
    E03 --> E05
    E04 --> E05
```

1. **E-01: Author `docs/migrate.md`** -- create the dedicated user reference for the `aw migrate` command family with seven required sections:
   - **Decision diagram**: a Mermaid `flowchart TD` naming each subcommand and branch with the exact same terms as the prose.
   - **Bare `aw migrate`** (`agent_workflows/cli.py::_run_migrate_bare`): executes by default; `--dry-run` previews without modifying files; `--apply` is a compatibility alias; runs layout first when a legacy `.agents/` tree or split-brain layout exists and stops without starting metadata if layout moves remain uncommitted in the records root; supports `--commit`, `--no-commit`, `--agent`, and `--json`; forwards `--force` and `--force-worktree` to the metadata step only; prints `nothing to migrate` when no layout or metadata step is pending; and never runs opt-in `artifact-ids` or `questions`.
   - **`aw migrate layout`** (`agent_workflows/cli.py::_configure_migrate_layout_parser`): canonical spelling with `aw migrate-layout` retained as an alias with identical output; actions `wizard` (default), `inventory`, `plan`, `apply`, `status`, `resume`, `rollback`, and `cleanup`; flags `--target-backend {repository,companion,home}`, `--leftovers {keep,remove,defer}`, `--rename-to-grammar`, `--config`, `--root LABEL=PATH`, `--output`, `--dry-run`, `--apply`, `--confirm`, `-y`/`--yes`, and `--commit`/`--no-commit`; crash-safe transaction journal under `.aw/state/durable/`; and companion setup via `aw storage attach --companion-dir <path>` (or `aw install --preset public-target-private-companion --companion-dir <path>`) rather than a nonexistent `--companion-dir` flag on `migrate layout`.
   - **`aw migrate metadata`** (`agent_workflows/cli.py::_run_migrate_metadata`, `tools/migrations/m0001_preflight.py`, `tools/migrations/m0001_describe.py`, `tools/migrations/m0001_metadata_v2.py`, `tools/migrations/m0001_verify.py`):
     - Default mode and layout stage: executes by default (`--dry-run` previews without modifying tracked files; `--apply` is a compatibility alias). When a legacy `.agents/` tree exists, `aw migrate metadata` also executes the layout migration stage automatically inside the same journal (so a failure in the metadata stage rolls back layout moves too), whereas bare `aw migrate` runs `aw migrate layout` as a separate step first and stops if layout moves remain uncommitted.
     - Step-1 preflight gates: `--force-worktree` overrides linked-worktree refusal (never overridden by `--force`); `--force` overrides uncommitted records under the records root, a held integration lock, unmerged lane plan changes, and a missing expected sidecar.
     - Short-description options and privacy boundaries: `--describe-host {oc,agy}` defaults to `oc`, which runs a tool-less OpenCode `aw-describe` agent with all tools and permissions denied and sends every described record's full text to the configured host and model; `agy` is refused per OQ-31 unless `--describe-fallback title` is selected. `--describe-model PROVIDER/MODEL` overrides the OpenCode host default model. `--describe-limit N` describes at most `N` uncached records; `0` reuses cached entries in the crash-safe gitignored journal `<state_durable>/migrations/m0001/descriptions.jsonl` with zero model calls and lists remaining uncached records as lacking a description. `--describe-fallback {none,title}` with `title` derives descriptions deterministically offline from each record's H1 title or filename stem with zero model calls. `--no-describe` skips description generation without sending record text to any model and does not reuse cached journal entries (`merged_descs = {}`), so step-6 verification refuses apply whenever any non-exempt record lacks an inline `short_description`.
     - Staging and leak-gate flags: `--include-paths PATH [PATH ...]` stages explicitly named repository files outside `meta/` into the single migration commit and exempts those explicitly named dirty entries under the records root from the step-1 uncommitted-records preflight refusal (directories, gitignored files, and paths under `records_root/meta/` are refused). `--no-leak-gate` allows apply on private repositories that have pre-existing `leak_sanitizer` findings while keeping diagnostics visible.
   - **`aw install --migrate` and `aw setup --migrate`** (`agent_workflows/engine.py::handle_pending_migrations_after_install`): after non-dry-run install or setup, pending metadata migrations trigger a `[y/N]` prompt on an interactive terminal (TTY) when `--migrate` is omitted; non-interactive runs, `--yes`, and `aw install all --yes` report pending migrations and never auto-run them; passing `--migrate` runs pending metadata migrations without prompting while still enforcing all step-1 preflight gates (does not add `--force` or `--force-worktree`).
   - **Opt-in subcommands (`aw migrate artifact-ids` and `aw migrate questions`)**: both preview by default with a state-bound `--preview-token`, never run under bare `aw migrate`, and link to `.aw/QUICKSTART.md` and `docs/cli-human-guide.md`.
   - **Packaged wheel vs source checkout** (`agent_workflows/migrations/chain.py::load_tools_migration`, `agent_workflows/cli.py::_run_migrate_questions`, `tools/migrations/migrate_repo.py`): one-time migration engines (`layout_migration`, `m0001_*`, `artifact_ids`) live under `tools/migrations/` outside the shipped wheel. Invoking bare `aw migrate`, `aw migrate layout` / `aw migrate-layout`, `aw migrate metadata`, `aw migrate artifact-ids`, or pending-migration execution under `aw install --migrate` / `aw setup --migrate` from an installed wheel raises `ToolsMigrationUnavailableError` directing the operator to `python3 tools/migrations/migrate_repo.py <repo>` (which runs in scratch-clone rehearsal mode by default and requires `--live` to promote; link to `docs/repo-migration-lifecycle.md`). By contrast, `aw migrate questions` imports `agent_workflows/question_migration.py` inside the shipped package and runs directly from an installed wheel.
2. **E-02: Update `README.md`** -- replace ``## Layout Migration (`aw migrate-layout`)`` with ``## Repository Migrations (`aw migrate`)``, fix the invalid `--companion-dir` example, update the deprecation policy reference to `aw migrate layout`, and link to `docs/migrate.md` and `docs/repo-migration-lifecycle.md`.
3. **E-03: Update `docs/README.md` and `docs/cli-human-guide.md`** -- add `docs/migrate.md` to `docs/README.md` and add quick-reference rows and a pointer in `docs/cli-human-guide.md`.
4. **E-04: Align `.aw/QUICKSTART.md` and `_QUICKSTART_TEMPLATE`** -- correct the stale `aw migrate metadata` default-mode wording in `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/QUICKSTART.md`, keeping both byte-identical.
5. **E-05: Validate `docs_check`, CLI parity, `pytest`, and commit** -- run `docs_check`, CLI help cross-checks, quickstart parity verification, targeted tests, core suite, `aw check`, and `aw sanitize --agent`, then commit via `aw commit`.

## Deferred / out of scope (with reason)

- None. Deliberate non-goals (leaving CLI runtime behavior/hint strings unchanged and keeping `docs/repo-migration-lifecycle.md` and `docs/cli-migration.md` untouched) are declared in `## Scope` under `EXCLUDES:`; no obligation of `86boy-wec38` is deferred.

## Scope check

- Over-scope: none. Every file in `scope_paths` (`aw show 34mip-gaq17`) directly carries user documentation for the `aw migrate` family or is the single template source (`agent_workflows/engine.py::_QUICKSTART_TEMPLATE`) for `.aw/QUICKSTART.md`.
- Under-scope: none. Every command and option named in backlog item `86boy-wec38` (`aw migrate`, `aw migrate layout`, bare `aw migrate`, `aw install --migrate`, `aw migrate metadata`, `--describe-host`, `--describe-model`, `--describe-limit`, `--no-describe`), plus current post-cutover flags and subcommands (`--dry-run`, `--apply`, `--describe-fallback`, `--include-paths`, `--no-leak-gate`, `--force`, `--force-worktree`, `aw setup --migrate`, `aw migrate artifact-ids`, `aw migrate questions`, and `tools/migrations/migrate_repo.py`), is covered.

## Required tests / validation

- Live CLI verification: `aw migrate --help`, `aw migrate layout --help`, `aw migrate metadata --help`, `aw migrate artifact-ids --help`, `aw migrate questions --help`, `aw install --help`, and `aw setup --help` confirm every documented command and flag exists with matching defaults.
- Doc integrity checks: `agent_workflows/docs_check.py::check_doc` returns zero findings on `README.md`, `docs/migrate.md`, `docs/README.md`, `docs/cli-human-guide.md`, and `.aw/QUICKSTART.md`; `tests/test_docs_check.py` passes with 0 failures.
- Template parity: Python comparison confirms `.aw/QUICKSTART.md` equals `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` byte-for-byte.
- Targeted and core test suites: `python3 -m pytest tests/test_docs_check.py tests/test_cutover_log_defects_unmarked_h1.py tests/test_migrate_cli.py tests/test_install_migrate_prompt.py` and bare `python3 -m pytest` (or `aw suite`) pass with 0 test failures.
- Repository gates: `aw check` introduces zero new error or warning findings, and `aw sanitize --agent` reports clean (0 findings).

## Spec / documentation sync

- Spec `45xew-rij49` Section 4.2 (`SHORT DESCRIPTION` journal and `--describe-limit` / `--no-describe` options), Section 5.1 (`aw migrate` group and `aw install --migrate`), Section 5.2 (`aw migrate metadata` workflow, preflight, `--include-paths`, and short-description generation), Section 5.2a (generic multi-shape repository migration and integrated layout stage), and Section 5.4 (user docs) are satisfied by this plan without requiring spec edits.
- Backlog item `86boy-wec38` is the originating carrier for `85quk-mut12` OQ-08 and `69wib-tex39` OQ-05; the runner closes it automatically when this plan reaches `executed`.
- User documentation synchronized across `docs/migrate.md`, `README.md`, `docs/README.md`, `docs/cli-human-guide.md`, `.aw/QUICKSTART.md`, and `agent_workflows/engine.py::_QUICKSTART_TEMPLATE`.

## Open questions

### OQ-01: Why does this plan edit live documentation directly instead of widening `56gov-sed71`'s cutover docs patch?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence (`F-01`). On 2026-11-14 the maintainer assigned `86boy-wec38` to `56gov-sed71` so `aw migrate metadata` docs would not land on `main` before the metadata cutover. Both `56gov-sed71` (2026-11-25) and the atomic cutover `45mih-hop53` (2026-12-03) have since executed, `CURRENT_METADATA_SCHEMA` is now `2`, and `.aw/system/cutover/metastore-docs.cutover.patch` is retired. Editing the live documentation files directly is now the only valid path.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste (1) `wc -l docs/migrate.md` and the Mermaid diagram block from `docs/migrate.md`; (2) `python3 -c "from pathlib import Path; from agent_workflows import docs_check as dc; print(dc.check_doc(Path('docs/migrate.md')))"` printing `[]`; (3) a grep check confirming `docs/migrate.md` documents `aw migrate`, `aw migrate layout`, `aw migrate-layout`, `aw migrate metadata`, `--dry-run`, `--apply`, `--commit`, `--no-commit`, `--rename-to-grammar`, `--describe-host`, `--describe-model`, `--describe-limit`, `--describe-fallback`, `--no-describe`, `--include-paths`, `--no-leak-gate`, `--force`, `--force-worktree`, `aw install --migrate`, `aw setup --migrate`, `aw migrate artifact-ids`, `aw migrate questions`, and `tools/migrations/migrate_repo.py` with zero hits for `migrate-layout --companion-dir` or `migrate layout --companion-dir`; and (4) live `--help` parity check output across `aw migrate --help`, `aw migrate layout --help`, `aw migrate metadata --help`, `aw migrate artifact-ids --help`, `aw migrate questions --help`, `aw install --help`, and `aw setup --help` confirming every documented subcommand and flag matches the live parser.
  - Observed evidence:
    1. `wc -l docs/migrate.md`: `212 docs/migrate.md`. Mermaid diagram block in `docs/migrate.md`:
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
    2. `docs_check.check_doc(Path('docs/migrate.md'))`: `[]`
    3. Required tokens and negative companion-dir grep check: `REQUIRED_COUNT: 23 MISSING: [] BAD_COMPANION_HITS: []`
    4. Live `--help` parity check: `aw migrate --help: checked=10 missing=[]`; `aw migrate layout --help: checked=20 missing=[]`; `aw migrate-layout --help: checked=3 missing=[]`; `aw migrate metadata --help: checked=11 missing=[]`; `aw migrate artifact-ids --help: checked=7 missing=[]`; `aw migrate questions --help: checked=7 missing=[]`; `aw install --help: checked=4 missing=[]`; `aw setup --help: checked=4 missing=[]`; `NO_COMPANION_DIR_ON_MIGRATE_LAYOUT: verified`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste (1) `git diff -- README.md` showing the replaced `## Repository Migrations` section and updated deprecation bullet; (2) `python3 -c "from pathlib import Path; from agent_workflows import docs_check as dc; print(dc.check_doc(Path('README.md')))"` printing `[]`; and (3) `rg -n 'migrate-layout.*--companion-dir|migrate layout.*--companion-dir' README.md` exiting 1 (zero hits).
  - Observed evidence:
    1. `git diff -- README.md` replaced `## Layout Migration (aw migrate-layout)` (lines 414-452) with `## Repository Migrations (aw migrate)` covering bare `aw migrate`, `aw migrate layout` (alias `aw migrate-layout`, using `aw storage attach --companion-dir` before `--target-backend companion`), `aw migrate metadata` (`--dry-run`, `--describe-host`, `--describe-model`, `--describe-limit`, `--describe-fallback`, `--no-describe`, `--force`, `--force-worktree`, `--no-leak-gate`, `--include-paths`), `aw install --migrate` / `aw setup --migrate`, installed-wheel note, and links to `docs/migrate.md` and `docs/repo-migration-lifecycle.md`; updated deprecation bullet 4 to `aw migrate layout (alias aw migrate-layout)`.
    2. `docs_check.check_doc(Path('README.md'))`: `[]`
    3. `rg -n 'migrate-layout.*--companion-dir|migrate layout.*--companion-dir' README.md`: `RG_EXIT=1` (zero hits).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste (1) `git diff -- docs/README.md docs/cli-human-guide.md` showing the new `docs/migrate.md` index entry and quick-reference rows; and (2) `python3 -c "from pathlib import Path; from agent_workflows import docs_check as dc; print(dc.check_docs_dir(Path('docs')))"` printing `[]`.
  - Observed evidence:
    1. `git diff -- docs/README.md docs/cli-human-guide.md`: added `[Repository migrations (aw migrate)](migrate.md)` under `docs/README.md#Documents` distinguishing it from `cli-migration.md` and `repo-migration-lifecycle.md`; added quick-reference rows for `aw migrate --dry-run`, `aw migrate`, `aw migrate layout`, `aw migrate metadata --dry-run`, and `aw migrate artifact-ids` (keeping existing `aw migrate questions`) plus links to `migrate.md` in `docs/cli-human-guide.md`.
    2. `docs_check.check_docs_dir(Path('docs'))`: `[]`
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste (1) `git diff -- agent_workflows/engine.py .aw/QUICKSTART.md` showing the corrected execute-by-default wording; (2) `python3 -c "from pathlib import Path; from agent_workflows import engine, docs_check as dc; qs = Path('.aw/QUICKSTART.md').read_text(encoding='utf-8'); assert qs == engine._QUICKSTART_TEMPLATE; print('EXACT_MATCH', dc.check_doc(Path('.aw/QUICKSTART.md')))"` printing `EXACT_MATCH []`; and (3) `rg -n 'aw migrate metadata.*dry-run by default' .aw/QUICKSTART.md agent_workflows/engine.py` exiting 1 (zero hits).
  - Observed evidence:
    1. `git diff -- agent_workflows/engine.py .aw/QUICKSTART.md`: updated the `Upgrade an older repository` bullet in both files to document execute-by-default bare `aw migrate` and `aw migrate metadata` (`--dry-run` previews; `--apply` compatibility alias), `aw install --migrate` / `aw setup --migrate`, and `docs/migrate.md` (plus `docs/migrate.md` under `Where to read more`).
    2. Parity and `docs_check` command output: `EXACT_MATCH []`
    3. `rg -n 'aw migrate metadata.*dry-run by default' .aw/QUICKSTART.md agent_workflows/engine.py`: `RG_EXIT=1` (zero hits).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste (1) `python3 -m pytest tests/test_docs_check.py tests/test_cutover_log_defects_unmarked_h1.py tests/test_migrate_cli.py tests/test_install_migrate_prompt.py` summary showing 0 failed; (2) bare `python3 -m pytest` (or `aw suite`) summary line showing 0 test failures; (3) `aw check --agent` summary showing zero added error or warning findings and `aw sanitize --agent` showing `outcome: clean` with `findings: 0`; and (4) `aw commit 34mip-gaq17` output and `git show --stat` listing only `scope_paths` (`aw show 34mip-gaq17`) files and this plan.
  - Observed evidence:
    1. Targeted pytest: `42 passed in 4.45s` (0 failed).
    2. Core suite (`aw suite`): `4499 passed, 1 skipped, 11 warnings in 123.77s (0:02:03)` (0 failed). `mypy agent_workflows`: `Success: no issues found in 241 source files`.
    3. `aw check --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":50,"findings_by_severity":{"error":0,"warning":0,"info":50}}`; `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11944,"findings":0,"evidence":["leak-scan"],"next":null}`.
    4. `aw commit 34mip-gaq17` output: `aw commit: committed 7 path(s): df67265683e266c255f500cda65acc84514c5d99`. `git show --stat` on `df67265683e266c255f500cda65acc84514c5d99`: `.aw/QUICKSTART.md`, `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md`, `README.md`, `agent_workflows/engine.py`, `docs/README.md`, `docs/cli-human-guide.md`, `docs/migrate.md` (`7 files changed, 342 insertions(+), 64 deletions(-)`), listing only `scope_paths` files and this plan.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 34mip-gaq17`) and after every plan in `item_dependencies` (`85quk-mut12`, `69wib-tex39`) is `executed`. Both prerequisites are already `executed` on `main`. Stop and report if concurrent edits conflict with `scope_paths` or if any live CLI option checked during E-01 through E-04 disagrees with the symbols cited in `Findings`.

Scope fence: the paths in `scope_paths` (`aw show 34mip-gaq17`) are a declaration; a needed file outside the fence must be justified at finalize (`--scope-reason`), and a declared path left unmodified must be acknowledged (`--scope-ack`).

Honesty rule: paste the ACTUAL output of every verification command named in `V-01` through `V-05`; never claim a check or test passed without running it.

Commits: commit only through `aw commit 34mip-gaq17 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push.

Lifecycle transition: move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` item reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/`; a manual executor runs `aw ipd finalize 34mip-gaq17`.

---
id: 38keg-rij36
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/38keg-rij36.jsonl; use `aw show 38keg-rij36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add pre-cutover terminal-plan attention rules, actionable m0001 collision guidance, post-migration health gate, and end-to-end regression test

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete backlog item `28tug-tir65` (Acceptance Criteria 5 through 8) for this Implementation Plan Document (IPD) after prerequisite child `74vot-mar10` lands. First, apply a consistent pre-cutover terminal-disposition rule in `agent_workflows/attention.py` so legacy terminal plans validate cleanly and retired plans never appear under `ready`. Second, align `aw migrate metadata` with `agent_workflows/migrations/chain.py::pending_migrations` and add copy-pasteable resolution commands to `tools/migrations/m0001_renames.py` duplicate `(Set, Order)` refusals. Third, run a post-migration attention health gate at the end of `aw install --to-aw` and add the end-to-end behavioral regression test.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Pre-cutover terminal-plan disposition rule in attention scanning

- [ ] E-01 Implement a shared pre-cutover terminal-disposition helper in `agent_workflows/attention.py` and apply it consistently in both `agent_workflows/attention.py::_plans_record` (legacy Markdown path) and `agent_workflows/attention.py::_item_from_state` (metadata-v2 log-backed path).
  1. Define a helper `_resolve_plan_status(rel: str, state: Any, repo_root: Optional[Path]) -> Tuple[Optional[str], List[core.Drift]]` used by both `_item_from_state` (the `tree == "plans"` branch) and `_plans_record`. Add an optional keyword parameter `repo_root: Optional[Path] = None` to `_plans_record`; when `repo_root` is `None`, derive it from `getattr(project_context, "repo_root", None)` (used by `agent_workflows/artifact_meta.py::legacy_context`) or `Path(project_context.target_repo)` (used by `agent_workflows/project_schema.py::ProjectContext`) if present, otherwise fail closed (`repo_root is None` -> non-legacy strict behavior) so existing 3-argument callers of `_plans_record` and `_record_for` remain backward-compatible.
  2. Read raw status in order: `state.legacy_raw_status` if not `None`, else `state.status`, else `getattr(state, "loose_status", None)`, else `fields.get("status")` (which captures case-insensitive YAML frontmatter `Status: executed` that `agent_workflows/artifact_meta.py::read_text` lowercases into `State.fields`). Normalize the first whitespace-separated token with `agent_workflows/plans.py::normalize_status`.
  3. Extract the plan's disposition directory via `agent_workflows/attention.py::_plan_disposition_from_rel`, normalizing the `done` alias (`"executed" if disp == "done" else disp`) before looking up `agent_workflows/plans.py::DIR_TERMINAL` so `executed`, `done`, `superseded`, and `not-executed` map to their canonical terminal status (`canonical_terminal_dir`).
  4. Extract the plan's date from `getattr(state, "filename_date", None)` or the leading `YYYYMMDD` prefix of `Path(rel).name`, and evaluate `agent_workflows/config.py::plan_predates_cutover(repo_root, "ipd_plan_format", plan_date)` when `repo_root is not None` (otherwise `False`).
  5. When the plan sits in a terminal disposition directory (`canonical_terminal_dir is not None`) AND `plan_predates_cutover` returns `True`:
     - If `status is None` (missing `- Status:` bullet), resolve `status = canonical_terminal_dir` without emitting `attention.missing-status`.
     - If `status not in plans_mod.RECOGNIZED` (legacy wording such as `- Status: implemented (2026-07-01)` normalizing to `agent_workflows/plans.py::LEGACY_GROUP`), resolve `status = canonical_terminal_dir` without emitting `attention.unknown-status`.
     - If `status not in plans_mod.TERMINAL` (for example stale `- Status: draft` on a retired plan in `superseded/`), resolve `status = canonical_terminal_dir` so `agent_workflows/attention_contract.py::class_of("plans", status)` classifies the item as `done` and never `ready`.
     - If `status in plans_mod.TERMINAL` and `status != canonical_terminal_dir` (for example an `executed/` or `done/` plan explicitly marked `superseded`), keep emitting `attention.disposition-mismatch`.
  6. When the plan does not predate `cutovers.ipd_plan_format` (post-cutover, unstamped cutover, or `repo_root is None`, since `plan_predates_cutover` fails closed) or sits in a non-terminal directory (`pending/`, `reusable/`), preserve existing strict `attention.missing-status`, `attention.unknown-status`, and `attention.disposition-mismatch` behavior unchanged.
  - Depends on: none
  - Expected outcome: Both legacy Markdown scans (`_plans_record`) and post-`m0001` metadata-v2 scans (`_item_from_state`) classify pre-cutover terminal plans with missing status, YAML `Status: executed`, legacy `- Status: implemented (...)`, or stale `- Status: draft` in `superseded/` as valid terminal items under `done` (never `ready`), without modifying recorded plan bodies, breaking 3-argument `_plans_record` callers, or weakening post-cutover checks.
  - Execution state: pending

### Task group 2: Metadata migration consistency and actionable collision refusals

- [ ] E-02 Align `aw migrate metadata` pending-migration gating with `agent_workflows/migrations/chain.py::pending_migrations` and add copy-pasteable collision-resolution commands to `tools/migrations/m0001_renames.py`.
  1. In `agent_workflows/cli.py::_run_migrate_metadata` and `tools/migrations/m0001_metadata_v2.py::run`, check consistency with `agent_workflows/migrations/chain.py::CURRENT_METADATA_SCHEMA` and `agent_workflows/migrations/chain.py::pending_migrations(repo_path)` BEFORE calling `tools/migrations/m0001_describe.py::describe_argv` or `Describer.validate_host(repo_path)` (so an inactive or already-clean repository never fails with `DescribeHostRefused`):
     - When `m0001.target_schema > chain.CURRENT_METADATA_SCHEMA` (pre-cutover guard), report cleanly (`status="not_active"`, `applied=False`, exit `0`) that no metadata migration is active for `CURRENT_METADATA_SCHEMA` (matching `agent_workflows/engine.py::handle_pending_migrations_after_install`) instead of running unguarded.
     - When `chain.read_metadata_schema(repo_path)` is `None` and `not chain.repo_has_legacy_records(repo_path)` (an already-clean repository with zero legacy records), first check `_peek_journal(journal_dir)` for an in-progress `status == "applying"` journal so crash-resume is never bypassed; when no `applying` journal is present, return the `already_migrated` result (`applied=False`, exit `0`) cleanly rather than running preflight and discovery unnecessarily.
     - Handle `status in ("already_migrated", "not_active")` cleanly across human (`agent_workflows/cli.py::_print_metadata_migration_report`), `--json`, and `--agent` output modes in `_run_migrate_metadata` (setting `applied=False` and truthful summary text in `--agent` mode rather than reporting `applied`).
  2. In `tools/migrations/m0001_renames.py::_collect_plan_pair_refusals`, add an optional keyword parameter `records_rel_prefix: str = ""` (computed in `tools/migrations/m0001_renames.py::build_rename_map` as `records_root.resolve().relative_to(repo_path.resolve()).as_posix()` when `records_root` sits inside `repo_path`, else `""` so external host paths are never leaked). Keep the existing `Refused (a): ...` prefix and colliding records-relative paths intact (preserving existing test assertions), and append exact, copy-pasteable resolution instructions for both collision forms (mapped-vs-unmapped and mapped-vs-mapped):
     - Name the colliding `(Set, Order)` pair and the exact colliding file path(s) to inspect (using repo-relative `f"{records_rel_prefix}/{rel}"` when `records_rel_prefix` is non-empty, else `rel`).
     - Compute the next unused positive integer `Order` for `norm_set` as `max(used_orders, default=0) + 1`, where `used_orders = {o for (s, o) in mapped_plan_pairs if s == norm_set} | {o for (s, o) in unmapped_plan_pairs if s == norm_set}` (avoiding the `Order: 0` orchestrator slot), and suggest setting `- Order: <next_order>` (or assigning a distinct `- Set:` value) in one colliding file.
     - When `records_rel_prefix` is non-empty, print the exact repo-relative commit and retry commands: `aw commit --no-plan -m "chore(plans): disambiguate duplicate (Set, Order)" -- <repo-rel-path>` followed by `aw migrate metadata --dry-run` and `aw migrate metadata`. When `records_rel_prefix` is empty (external companion/home records root), instruct editing `<rel>` under the records root, committing it if git-backed, and re-running `aw migrate metadata --dry-run` and `aw migrate metadata`.
  - Depends on: none
  - Expected outcome: `aw install --to-aw` and `aw migrate metadata` always agree on whether `m0001` is pending across human, `--json`, and `--agent` output modes (without triggering `DescribeHostRefused` or bypassing crash-resume), and every `m0001_renames` duplicate `(Set, Order)` refusal prints copy-pasteable repo-relative edit, commit, and retry commands.
  - Execution state: pending

### Task group 3: Post-migration attention health gate in `aw install --to-aw`

- [ ] E-03 Add a post-migration attention health gate at the end of `aw install --to-aw` in `agent_workflows/cli.py::_install_one_impl`.
  1. Consume `migrated_to_aw` from prerequisite child `74vot-mar10`'s `agent_workflows/cli.py::_handle_legacy_migration_result` (keeping `agent_workflows/cli.py::_handle_legacy_migration(repo_root, args, term) -> bool` unchanged for existing test callers). Add an optional keyword parameter `migrated_to_aw: bool = False` to `agent_workflows/cli.py::_install_one` and `agent_workflows/cli.py::_install_one_impl`. Forward `migrated_to_aw=True` from `_run_install`, `_install_all`, and `_run_setup` into `_install_one` ONLY when `migrated_to_aw` is `True` (matching `74vot-mar10`'s conditional `extra_commit_paths` forwarding so existing 4-positional-argument `_install_one` monkeypatches in `tests/test_install_more.py::test_install_more_tip_once_for_install_all` and `tests/test_cli.py::SetupRunnerProfileIntegrationTests` remain compatible).
  2. When `migrated_to_aw` is `True` and `not dry_run`, run the post-migration health check after `agent_workflows/engine.py::prompt_and_run_commit` and `agent_workflows/engine.py::handle_pending_migrations_after_install`, preserving `outcome` (never overwriting `"failed"` and keeping advisory health-gate warnings non-fatal so exit `0` is preserved when `m0001` is deferred):
     - Call `agent_workflows/attention.py::scan(repo_root)` inside a `try` block catching `agent_workflows/migrations/chain.py::MetadataSchemaError`.
     - If `MetadataSchemaError` is raised (because `CURRENT_METADATA_SCHEMA == 2` and the repository still holds unmigrated legacy records because `m0001` was not run in this invocation), print a warning stating that attention verification requires metadata migration first and print the exact next command: `aw migrate metadata` (followed by `aw attention --check`).
     - If `attention.scan(repo_root)` succeeds with zero drift, print `term.status("ok", f"{repo_root}: post-migration attention check passed (valid: true, {len(items)} item(s)).")`.
     - If `attention.scan(repo_root)` returns violations (`drift` non-empty), print a warning summarizing the violation count, and for each drift item print its location, rule, detail, and exact remediation command mapped deterministically per rule: `attention.uninventoried-tree` -> remove/relocate or adopt the directory and run `aw attention --check`; `attention.missing-status` / `attention.unknown-status` / `attention.disposition-mismatch` -> tree-specific `aw ipd set` / `aw specs set` / `aw backlog set` or `aw meta repair <id6>`; `attention.gate-missing` -> `aw specs set deferred <id6> --gate-kind <kind> --gate-ref <ref>`; `backlog.gate-missing` -> `aw backlog set blocked <id6> --gate-kind <kind> --gate-ref <ref>`; fallback -> `aw attention --check`.
  - Depends on: E-01, E-02
  - Expected outcome: Every non-dry-run `aw install --to-aw` invocation ends by confirming a clean attention board or printing exact per-violation remediation commands (or `aw migrate metadata` when schema-1 records remain pending), while keeping existing `_install_one` and `_handle_legacy_migration` tests passing.
  - Execution state: pending

### Task group 4: Behavioral unit tests, end-to-end regression test, and whole-Set validation

- [ ] E-04 Add unit tests and the Acceptance Criterion 8 end-to-end regression test across `tests/test_attention.py`, `tests/test_m0001_renames.py`, `tests/test_migrate_cli.py`, and `tests/test_install_to_aw_clean_repo.py`.
  1. In `tests/test_attention.py`, test pre-cutover vs post-cutover terminal plans across both legacy Markdown scans (with `CURRENT_METADATA_SCHEMA` patched to `1` and direct `_plans_record` calls with and without `repo_root`) and post-`m0001` metadata-v2 scans:
     - Pre-cutover `executed/` plan (and `done/` alias) with no `- Status:` bullet -> `executed` / `done`, zero drift.
     - Pre-cutover `executed/` plan with YAML frontmatter `Status: executed` -> `executed` / `done`, zero drift.
     - Pre-cutover `executed/` plan with `- Status: implemented (2026-07-01)` -> `executed` / `done`, zero drift.
     - Pre-cutover `superseded/` plan with stale `- Status: draft` -> `superseded` / `done` (never `ready`), zero drift.
     - Pre-cutover `executed/` plan with conflicting terminal `- Status: superseded` -> still emits `attention.disposition-mismatch`.
     - Post-cutover `executed/` plan with missing or unknown status, pre-cutover `pending/` plan with missing status, and direct `_plans_record` with `repo_root=None` -> still rejected with `attention.missing-status` / `attention.unknown-status`.
  2. In `tests/test_m0001_renames.py`, test both mapped-vs-mapped and mapped-vs-unmapped duplicate `(Set, Order)` collisions, asserting the `RenameRefusalError` message keeps the `Refused (a):` prefix and colliding paths while adding the computed next unused `Order` (and distinct `- Set:` option), the copy-pasteable repo-relative `aw commit --no-plan -m "chore(plans): disambiguate duplicate (Set, Order)" -- .aw/records/...` command, and `aw migrate metadata --dry-run` / `aw migrate metadata` (plus the external-root `records_rel_prefix=""` case emitting no absolute host path).
  3. In `tests/test_migrate_cli.py`, test that `aw migrate metadata` agrees with `chain.pending_migrations` across human, `--json`, and `--agent` output modes when `CURRENT_METADATA_SCHEMA == 1` and when an unstamped `.aw/` repository has zero legacy records (without invoking or probing an LLM host), and verify that an in-progress `applying` journal still resumes rather than short-circuiting to `already_migrated`.
  4. Create `tests/test_install_to_aw_clean_repo.py` exercising `aw install --to-aw --yes` end-to-end on a realistic legacy `.agents/` repository fixture containing:
     - `.agents/docs/README.md` and shipped legacy framework READMEs (including `agents-legacy-README.md` and `plans-README.md`),
     - pre-cutover `executed/` plans without `- Status:`, with YAML `Status: executed`, and with `- Status: implemented (...)`,
     - a pre-cutover `superseded/` plan with `- Status: draft`, and
     - `.agents/skills/assess/SKILL.md`.
     Assert: (a) `aw install --to-aw --yes` exits 0 with clean commit and empty `git status --porcelain` (zero untracked `.aw/.gitignore` or `.aw/config/config.json`), (b) no `.aw/records/docs/` directory exists, (c) zero dangling-reference warnings for framework-managed READMEs, (d) `aw migrate-layout status` reports `Active Transaction: False`, (e) `aw migrate --dry-run` reports no pending layout migration, (f) the post-migration health gate prints the `aw migrate metadata` guidance when `m0001` is pending, confirms a clean board (`valid: true`) on both a legacy-records-free `.agents/` fixture and the full fixture when `m0001` completes offline (using title-fallback describer injection so no external LLM host is called), and prints per-rule remediation commands when a post-cutover violation exists, and (g) after running `aw migrate metadata --describe-fallback title`, `aw attention --check` exits 0 with `valid: true` and classifies the superseded plan under `done` (not `ready`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All unit tests and the end-to-end Acceptance Criterion 8 regression test pass cleanly without invoking external LLM hosts.
  - Execution state: pending

- [ ] E-05 Run whole-Set validation across all files modified by Set `awinstallclean` (`74vot-mar10` and `38keg-rij36`): `mypy`, targeted pytest suites, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 38keg-rij36 -- <changed paths>`.
  - Depends on: E-04
  - Expected outcome: Whole-Set `mypy`, targeted suites, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands in the lane worktree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS["ipd_plan_format"]` is `"2026-10-08"` and `tools/migrations/layout_migration.py::MigrationManager._stamp_cutovers` stamps `cutovers.ipd_plan_format` into `.aw/config/project.json`. `agent_workflows/config.py::plan_predates_cutover(repo_root, "ipd_plan_format", date)` is the single shared legacy-plan predicate and fails closed when the cutover is unstamped or the date is unparseable.
- `agent_workflows/attention.py` has two plan-record construction paths: `_item_from_state` (for metadata-v2 log-backed records, receiving `repo_root: Path`) and `_plans_record` (for legacy Markdown reads, currently called with 3 positional arguments in `tests/test_attention.py` and `tests/test_drift_detail_escaping.py` and via `_record_for` with `agent_workflows/artifact_meta.py::legacy_context`, which stores `.repo_root`). Neither currently applies a pre-cutover terminal-disposition rule, and `agent_workflows/artifact_meta.py::read_text` reads lowercase YAML `status` into `State.status` while storing case-folded `Status: executed` in `State.fields["status"]`.
- `agent_workflows/migrations/chain.py::CURRENT_METADATA_SCHEMA` is now `2` (cut over in commit `5079765c0` after backlog item `28tug-tir65` was filed during Phase A when `CURRENT_METADATA_SCHEMA == 1`). Consequently, `agent_workflows/artifact_meta.py` calls `agent_workflows/migrations/chain.py::require_current_schema` on every metadata read: immediately after `aw install --to-aw --yes` (without `--migrate`), a repository carrying legacy Markdown plans has effective schema `1` and `aw attention --check` exits `2` (`MetadataSchemaError`) until `aw migrate metadata` runs, whereas a repository with no legacy records is stamped `metadata_schema: 2` during `agent_workflows/engine.py::install_into_repo`.
- Empirical reproduction after running `aw migrate metadata --describe-fallback title` confirmed that `m0001` preserves `- Status: implemented (2026-07-01)` as `status="implemented"` (triggering `attention.unknown-status: plan status 'legacy/unknown'`) and preserves `- Status: draft` on a `superseded/` plan as `status="draft"` (causing `aw attention` to show the retired plan under `ready`). Applying the pre-cutover terminal-disposition rule in `agent_workflows/attention.py` resolves both legacy Markdown scans and post-`m0001` metadata-v2 scans without mutating historical plan files or breaking `m0001` round-trip verification.
- `tools/migrations/m0001_renames.py::_collect_plan_pair_refusals` receives records-root-relative paths (`plans/...`) from `tools/migrations/m0001_renames.py::build_rename_map` and emits bare `Refused (a): mapped plans share (Set=..., Order=...): ...` strings with no resolution command or guidance. Because `m0001` runs while the repository is still on schema `1` (where `aw group plans` refuses with `MetadataSchemaError`), the actionable resolution is editing `- Set:` or `- Order:` in one colliding file, committing its repo-relative path (prefixed with `records_root` relative to `repo_path` when inside the repo) with `aw commit --no-plan`, and re-running `aw migrate metadata`.
- Prerequisite sibling child `74vot-mar10` (`E-03`) keeps `agent_workflows/cli.py::_handle_legacy_migration(...) -> bool` unchanged and introduces `_handle_legacy_migration_result(...) -> _LegacyMigrationResult` (carrying `migrated_to_aw: bool`), and forwards optional keyword arguments to `_install_one` in `_install_all` and `_run_setup` only when active so existing 4-positional-argument monkeypatches (`tests/test_install_more.py::test_install_more_tip_once_for_install_all` and `tests/test_cli.py::SetupRunnerProfileIntegrationTests`) remain compatible.
- Tests must test observable behavior and outcomes only (no source-code inspection via `inspect`, `ast`, or regex) and must pass bare `python3 -m pytest` (no `-n0`, extra `-q`, or `-p no:randomly`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/attention.py::_item_from_state` and `agent_workflows/attention.py::_plans_record` | Neither path applies a pre-cutover terminal-disposition rule: pre-cutover plans in `executed/` with missing status, YAML `Status: executed`, or `- Status: implemented (...)` emit `attention.missing-status` / `attention.unknown-status`, and pre-cutover plans in `superseded/` with `- Status: draft` appear under `ready`. |
| F-02 | `agent_workflows/cli.py::_run_migrate_metadata` and `tools/migrations/m0001_metadata_v2.py::run` | Do not gate on `CURRENT_METADATA_SCHEMA` or `repo_has_legacy_records` before `describe_argv`/`validate_host`, allowing `aw migrate metadata` to disagree with `agent_workflows/migrations/chain.py::pending_migrations` and misreport `already_migrated` in `--agent` mode. |
| F-03 | `tools/migrations/m0001_renames.py::_collect_plan_pair_refusals` | Prints `Refused (a)` on duplicate `(Set, Order)` collisions without naming the computed next unused `Order` or the copy-pasteable repo-relative edit, commit, and retry commands needed to resolve the collision. |
| F-04 | `agent_workflows/cli.py::_install_one_impl` | Reports `aw install --to-aw` complete without running the attention contract check or surfacing remaining board violations or pending `aw migrate metadata` guidance. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add shared pre-cutover terminal-disposition resolution (`_resolve_plan_status`) to `agent_workflows/attention.py` for both `_plans_record` (with optional `repo_root` and `project_context` fallback) and `_item_from_state`.
2. `E-02`: Align `aw migrate metadata` pending checks with `agent_workflows/migrations/chain.py::pending_migrations` before host validation (preserving crash-resume on `applying` journals and clean human/`--json`/`--agent` reporting) in `agent_workflows/cli.py` and `tools/migrations/m0001_metadata_v2.py`, and add exact repo-relative collision-resolution commands to `tools/migrations/m0001_renames.py::_collect_plan_pair_refusals`.
3. `E-03`: Consume `migrated_to_aw` from `74vot-mar10`'s `_handle_legacy_migration_result` (forwarding `migrated_to_aw=True` conditionally into `_install_one`) and wire the post-migration attention health gate into `agent_workflows/cli.py::_install_one_impl`.
4. `E-04`: Add unit tests in `tests/test_attention.py`, `tests/test_m0001_renames.py`, `tests/test_migrate_cli.py`, and the end-to-end regression suite in `tests/test_install_to_aw_clean_repo.py`.
5. `E-05`: Run whole-Set `mypy`, targeted pytest suites, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    A["Post-migration attention check in aw install --to-aw"] --> B{"attention.scan(repo_root)"}
    B -->|MetadataSchemaError| C["Warn: schema 1 records pending; print aw migrate metadata then aw attention --check"]
    B -->|Valid, 0 drift| D["Print OK: post-migration attention check passed"]
    B -->|Violations remain| E["Warn: list each violation with exact per-rule remediation command"]

    P["Plan in terminal dir (executed/done/superseded/not-executed)"] --> Q{"plan_predates_cutover(ipd_plan_format)?"}
    Q -->|No| R["Keep strict missing/unknown/disposition checks"]
    Q -->|Yes| S{"Status missing, legacy/unknown, or non-terminal?"}
    S -->|Yes| T["Resolve to terminal dir canonical status -> attention class done"]
    S -->|No| U{"Conflicting terminal status?"}
    U -->|Yes| V["Emit attention.disposition-mismatch"]
    U -->|No| T
```

## Deferred / out of scope (with reason)

- Fixing `.aw/.gitignore` commit crash, `.aw/config/config.json` reconciliation, `status_migration` transaction closure, and migrated README refresh (Acceptance Criteria 1 through 4 of backlog item `28tug-tir65`): owned by prerequisite sibling child `74vot-mar10` (Set `awinstallclean`, Order 01).
  - Carrier: 74vot-mar10
  - Carrier-Evidence: .aw/records/plans/executed/20261210-awinstallclean-01-74vot-mar10-fix-aw-install-to-aw-commit-staging-config-reconciliation-tr.ipd.md
- Mutating historical executed/superseded plan files on disk during `--to-aw` to rewrite legacy `- Status:` lines: declined in favor of the documented pre-cutover terminal-disposition rule in `agent_workflows/attention.py` (permitted by Acceptance Criterion 5), which preserves immutable terminal execution records and `m0001` round-trip fidelity.
  - Carrier-Declined: Acceptance Criterion 5 explicitly authorizes a documented pre-cutover terminal-disposition rule in `attention.py`, preserving append-only terminal history.

## Scope check

- Over-scope: none. Only attention plan-status resolution, metadata migration gating and collision messaging, the CLI post-migration health gate, and their four test files are touched.
- Under-scope: none. Together with prerequisite child `74vot-mar10`, every acceptance criterion (1 through 8) of backlog item `28tug-tir65` is implemented and validated.

## Required tests / validation

- `python3 -m pytest tests/test_attention.py tests/test_drift_detail_escaping.py tests/test_m0001_renames.py tests/test_migrate_cli.py tests/test_cli.py tests/test_install_more.py tests/test_install_to_aw_clean_repo.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- Whole-Set validation (`V-05`): `python3 -m mypy tools/migrations/layout_migration.py tools/migrations/m0001_metadata_v2.py tools/migrations/m0001_renames.py agent_workflows/engine.py agent_workflows/cli.py agent_workflows/attention.py`, targeted suites from both children (`tests/test_install_commit.py`, `tests/test_layout_migration.py`, `tests/test_migrate_layout_cli.py`, `tests/test_installer.py`, `tests/test_attention.py`, `tests/test_drift_detail_escaping.py`, `tests/test_m0001_renames.py`, `tests/test_migrate_cli.py`, `tests/test_cli.py`, `tests/test_install_more.py`, `tests/test_install_to_aw_clean_repo.py`), bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

No specification changes are required. The pre-cutover terminal-disposition rule is documented directly in `agent_workflows/attention.py` alongside `agent_workflows/config.py::plan_predates_cutover` (`ipd_plan_format`), and post-migration verification prints inline remediation commands.

## Open questions

None open. Acceptance Criterion 5 explicitly permits implementing the pre-cutover terminal-disposition rule in `agent_workflows/attention.py` instead of mutating historical terminal plan files, and Acceptance Criterion 7 explicitly permits warning with exact per-violation remediation commands (which preserves exit `0` on existing `aw install --to-aw --yes` tests when `m0001` is deferred).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_attention.py` and `tests/test_drift_detail_escaping.py` exercising `agent_workflows/attention.py::_resolve_plan_status`, `_plans_record`, and `_item_from_state` (`E-01`), proving pre-cutover `executed/` and `done/` plans (missing status, YAML `Status: executed`, `- Status: implemented (...)`) and pre-cutover `superseded/` plans (`- Status: draft`) validate cleanly under `done` (never `ready`) in both legacy and metadata-v2 scans, while conflicting terminal statuses, post-cutover plans, `pending/` plans, and `repo_root=None` direct `_plans_record` calls remain strictly enforced.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_m0001_renames.py` and `tests/test_migrate_cli.py` exercising `tools/migrations/m0001_renames.py::_collect_plan_pair_refusals`, `agent_workflows/cli.py::_run_migrate_metadata`, and `tools/migrations/m0001_metadata_v2.py::run` (`E-02`), proving `aw migrate metadata` agrees with `agent_workflows/migrations/chain.py::pending_migrations` across human, `--json`, and `--agent` modes without probing LLM hosts or bypassing `applying` journal resume, and every duplicate `(Set, Order)` refusal prints colliding paths, computed next unused `Order` / distinct `- Set:` guidance, repo-relative `aw commit --no-plan`, and `aw migrate metadata` (with no absolute host path leaked when `records_rel_prefix` is empty).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_install_to_aw_clean_repo.py`, `tests/test_cli.py`, and `tests/test_install_more.py` exercising `agent_workflows/cli.py::_install_one_impl`'s post-migration health gate (`E-03`), proving clean boards report `OK`, pending schema-1 repos print `aw migrate metadata`, remaining violations print per-rule remediation commands (including `attention.gate-missing` and `backlog.gate-missing`), and existing 4-argument `_install_one` / `_handle_legacy_migration` tests remain compatible.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_attention.py tests/test_drift_detail_escaping.py tests/test_m0001_renames.py tests/test_migrate_cli.py tests/test_cli.py tests/test_install_more.py tests/test_install_to_aw_clean_repo.py` output showing 0 failures, including the Acceptance Criterion 8 end-to-end fixture assertions (`aw install --to-aw --yes` commit exit 0, clean `git status`, closed `aw migrate-layout status`, idempotent `aw migrate --dry-run`, all three post-migration health-gate branches tested offline, and `aw attention --check` exit 0 with `valid: true` and superseded plan in `done`).
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste actual outputs of whole-Set `python3 -m mypy tools/migrations/layout_migration.py tools/migrations/m0001_metadata_v2.py tools/migrations/m0001_renames.py agent_workflows/engine.py agent_workflows/cli.py agent_workflows/attention.py` (0 issues), targeted suites from both Set children, bare `python3 -m pytest` (pass summary), `aw check all --agent` (exit 0), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 38keg-rij36` commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after prerequisite child `74vot-mar10` reaches `executed`. Open questions: none open. Scope fence (declared in `.aw/records/meta/38keg-rij36.jsonl`): `agent_workflows/attention.py`, `agent_workflows/cli.py`, `tools/migrations/m0001_metadata_v2.py`, `tools/migrations/m0001_renames.py`, `tests/test_attention.py`, `tests/test_m0001_renames.py`, `tests/test_migrate_cli.py`, `tests/test_install_to_aw_clean_repo.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence (for example `tests/slow_allowlist.txt` if the new end-to-end test exceeds the slow-test threshold), make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual runner and command output for every verification claimed in `V-01` through `V-05`; never claim tests or checks passed without running them. Commit only this plan's changed files path-scoped via `aw commit 38keg-rij36 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human authorization. Lifecycle transition: under a managed runner lane (`aw oc run` / `aw agy run`), the runner owns the `aw ipd finalize` transition after integration; outside a managed runner lane, finalize through `aw ipd finalize 38keg-rij36 --actor <agent/model> --message <summary> --apply` (never move the plan to `executed/` with raw `git mv`).

---
subject: 47rom-jep80
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/47rom-jep80.jsonl; use `aw show 47rom-jep80`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 47rom-jep80

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Referred to `23qut-kox42` as `open` at `.aw/records/backlog/open/...`, called `m4apfh` an executed plan, omitted `IPD` expansion, and packed multi-clause goals into long sentences | Updated `23qut-kox42` to `graduated` at `.aw/records/backlog/graduated/...`, labeled `m4apfh` as completed backlog item `m4apfh` (commit `1f7716141`), expanded `Implementation Plan Document (IPD)`, and split long sentences | Citation accuracy and technical writing reqs 1, 2 (`PR-003`) |
| `E-01`, `E-04`, `V-01`, `## Proposed changes` | Attached `NextAction(command="aw migrate layout cleanup")` in `--agent` mode without accounting for `CommandResult.to_agent_record` emitting only `next_actions[0]` as `"next"` and omitting diagnostic `detail`/`fix` in compact mode; omitted `--json` metadata refusal warning rule | Added `fix="aw migrate layout cleanup"` on `Diagnostic`, specified exact `next_actions` precedence per branch (`nothing_to_migrate`, `--apply`, `--dry-run`, metadata refusal), specified `"warnings"`/`"next"` on `--json` metadata refusal records, and aligned `E-04`/`V-01` `--agent` assertions with compact (`rule`, `findings_by_severity`, `next`) and `--agent --verbose` (`detail`, `fix`) output | Prevent immediate `--agent` contract mismatch with `result_types.py::CommandResult.to_agent_record` (`PR-001`) |
| `E-02`, `## Project conventions discovered`, `## Proposed changes` | Packed `E-02` into one 135-word sentence, computed repo-relative `journal_path` without `.resolve()` on both sides, and conditioned `m0001` closing notice on `bool(pending_meta)` | Split `E-02` into three numbered items, specified `.resolve()` on both sides before `.relative_to(...)` with safe fallback to `<state_durable>/migrations/m0001/journal.json`, and conditioned the `m0001` closing notice on `any(m.number == 1 for m in pending_meta)` | Symlink-safe no-leak path resolution, future-proof `m0001` check, and technical writing req 2 (`PR-002`, `PR-003`) |
| `E-03`, `## Proposed changes` (Mermaid flowchart), `E-04`, `E-05`, `## Required tests / validation`, `V-05`, `## Approval and execution gate` | Cited `docs/migrate.md` headings without backticks, routed `RunStep1` with no pending metadata into `nothing to migrate` in the Mermaid flowchart, omitted `_tree_sha256` `.aw/state/` exclusion note in `E-04`, and mixed `Scope-Paths` with `scope_paths` | Used exact backticked `docs/migrate.md` headings, fixed `RunStep1` -> `CheckMetaAfterLayout` -> `LayoutDryNotice` / `ApplyDone` in the Mermaid flowchart, noted `_tree_sha256` `.aw/state/` exclusion requiring direct disk assertions on `journal.json`/`scratch/`, and standardized on `scope_paths` | Diagram-to-text parity (tech writing req 12d), test rigor, and consistent terminology (`PR-003`, `PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - updates bare `aw migrate` CLI behavior and output across human, `--json`, and `--agent` modes (`migrate.layout-leftovers` diagnostic and `next` action), updates dry-run notices in `aw migrate` and `aw migrate metadata`, and updates public migration docs (`docs/migrate.md`).
2. Private data, commits, worktree isolation, merges to main, or sandbox guards: **No** - does not touch leak-sanitizer, commit lock, lane containment, egress policy, or sandbox profile modules (path-redaction safety in `_print_metadata_migration_report` is audited under full R3).
3. Large or cross-cutting scope: **No** - five focused E-items across four declared `scope_paths` (`Size assessment: standard`).
4. Declared `scope_paths`: **Yes** - `agent_workflows/cli.py`, `docs/migrate.md`, `tests/test_migrate_cli.py`, and `tests/test_m0001_layout_stage.py`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo errors: **Yes** - an error in `layout_pending` could skip required layout migration on a pre-switch split-brain repo or a switched repo with remaining legacy records, and an unredacted `journal_path` could leak a home path in CLI output.

Assigned tier: `standard`.

### Step R1

- Checked: backlog `23qut-kox42` (`.aw/records/backlog/graduated/20261210-migresidual-01-23qut-kox42-bare-migrate-split-brain-and-dry-run-journal.backlog.md`), executed plans `57bad-cow21` and `74vot-mar10`, `git log` for `m4apfh` (`1f7716141`), implemented spec `45xew-rij49` Section 5.2 steps 0 and 3, `agent_workflows/cli.py` (`_print_metadata_migration_report`, `_run_migrate_metadata`, `_run_migrate_bare`), `agent_workflows/result_types.py` (`Diagnostic`, `NextAction`, `CommandResult.to_agent_record`), `agent_workflows/renderers.py` (`AgentRenderer`), `agent_workflows/agent_schema.py` (`validate_agent_record`), `agent_workflows/engine.py` (`detect_split_brain_layout`), `tools/migrations/m0001_discover.py` (`_layout_authority_switched`, `_legacy_record_trees_remaining`, `_compute_layout_stage_needed`), `tools/migrations/m0001_metadata_v2.py` (`_format_run_report`, `run`), `tools/migrations/layout_migration.py` (`cleanup_migration`), `docs/migrate.md`, and `tests/test_migrate_cli.py` plus all 9 cited test functions.
- Verified `agent_workflows/result_types.py::CommandResult.to_agent_record:481-497` omits diagnostic `detail`/`fix` in compact mode and emits only `next_actions[0].command` as `"next"` (`PR-001`).
- Verified `23qut-kox42` is in `.aw/records/backlog/graduated/` (not `open/`), `m4apfh` is a completed backlog item (`1f7716141`, not an executed plan file), and `docs/migrate.md` headings carry backticks at lines 23 and 96 (`PR-003`).
- Verified all 9 cited test functions exist, spec `45xew-rij49` Section 5.2 steps 0 and 3 match both quotes verbatim, `_format_run_report:1714` returns `"journal_path"`, and only two tests in the entire repository assert `"zero files were modified"` (`tests/test_migrate_cli.py:603,637`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, 0 findings), `aw ipd lint --phase review-finalize --agent` after revisions (exit 0, 0 findings), E/V 1:1 bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` parity (all 4 files match), `item_dependencies: none`, runtime-demonstration reachability of `V-01` and `V-02` (both name `cli.py::_run_migrate_bare` and `_print_metadata_migration_report` created in `E-01`/`E-02` and exercised by `E-04`), execution contract (all 5 clauses present including conditional managed-runner vs standalone finalize ownership), and zero disguised human preconditions (`IPD-Q502`).
- Verified `tests/test_migrate_cli.py::_tree_sha256:76-78` ignores `.aw/state/` by default and noted direct disk checks on `journal.json` and absent `scratch/` in `E-04` (`PR-004`).

### Step R3

- Checked: `agent_workflows/cli.py::_print_metadata_migration_report`, `_run_migrate_bare`, `tools/migrations/m0001_discover.py::_layout_authority_switched`, `agent_workflows/agent_schema.py::validate_agent_record`.
- Identity/authorization and secrets: not applicable to local CLI migration reporting; no secrets or network egress added.
- Fail-closed authority check: `_layout_authority_switched` fails closed to `False` on missing, corrupt, non-dict, or `authority: "legacy"` receipts, so malformed state never skips `Step 1: layout`.
- Path-leak prevention: hardened `E-02` so `_print_metadata_migration_report` resolves both `journal_path` and `repo_path` before calling `.relative_to(...)` and falls back to `<state_durable>/migrations/m0001/journal.json` on `OSError`, `ValueError`, or `repo_path is None`, guaranteeing zero absolute home paths in CLI output (`PR-002`).

### Step R4

- Checked: Engineering rubric A (correctness/atomicity/idempotence across all 8 truth-table combinations of `(has_legacy_agents, split_brain, authority_switched)`), C (reuses canonical `_m0001_discover._layout_authority_switched` and keeps `detect_split_brain_layout` unchanged), D (anti-regression for pre-switch split-brain, switched repos with remaining records, and `m0001` `minted_ids` dry-run stability), E (behavioral tests across human, `--json`, `--agent`, and `--agent --verbose`), F (KISS, no em/en dashes in user-facing text, no P16 code-pinning), right-sizing (5 concise E-items, 4 files), and `docs/migrate.md` sync.
- Fixed `--agent` `next_actions` precedence and compact vs verbose contract (`PR-001`), symlink-safe `journal_display` and `m0001`-scoped closing notice (`PR-002`), and Flowchart `RunStep1` -> no-metadata branch (`PR-003`).

### Step S5

- Checked: `## Open questions` in `47rom-jep80`, backlog `23qut-kox42` open design choices 1 and 2, implemented spec `45xew-rij49` Section 5.2 steps 0 and 3, executed plans `57bad-cow21` and `74vot-mar10`, and all findings `PR-001`..`PR-004`.
- Zero open human questions remain; both backlog design choices are settled by authoritative repository evidence and recorded as reversible decisions `D-1` and `D-2` below.

### Step S6

- Checked: Verified revised plan against all four fixed findings (`PR-001`..`PR-004`); no `E-*` or `V-*` items were added/removed, `scope_paths` and `item_dependencies` did not change, `aw ipd lint --phase review-finalize --agent` exits 0 with 0 findings, and zero new ambiguities were introduced. No re-review loop required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 / R4 (CLI `--agent` and `--json` contract) | `agent_workflows/result_types.py::CommandResult.to_agent_record:481-497`; `agent_workflows/cli.py::_run_migrate_bare:27062-27085,27316-27330`; plan `E-01` items 1-2 and `E-04` item 1 | `CommandResult.to_agent_record` strips `Diagnostic.detail`/`fix` in compact `--agent` mode and emits only `next_actions[0].command` as `"next"`. `E-01` item 2 omitted `next_actions` precedence against `"aw migrate"` / `"aw status"` and omitted `--json` refusal warning parity, while `E-04` implied `"aw migrate layout cleanup"` appears in compact dry-run `--agent` output. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified `Diagnostic(..., fix="aw migrate layout cleanup")`, explicit `next_actions` ordering per branch (`nothing_to_migrate`, `--apply`, `--dry-run`, metadata refusal), `--json` metadata refusal warning parity, and compact (`rule`, `findings_by_severity`, `next`) plus `--agent --verbose` (`detail`, `fix`) assertions in `E-01`, `E-04`, `## Proposed changes`, and `V-01`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R3 / R4 (Path safety and edge-case correctness) | `agent_workflows/cli.py::_print_metadata_migration_report:26077-26246`; `agent_workflows/cli.py::_run_migrate_bare:27007,27332-27336`; `tools/migrations/m0001_metadata_v2.py::_format_run_report:1714`; plan `E-02` | Computing `Path(journal_path).relative_to(repo_path)` without resolving both sides fails on symlinked repos/temp dirs (`_run_migrate_metadata` uses unresolved `Path(os.getcwd())`), and keying the `m0001`-specific dry-run closing notice on `bool(pending_meta)` would misattribute a future non-`m0001` migration. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified `.resolve()` on both sides before `.relative_to(...).as_posix()` with safe fallback to `"<state_durable>/migrations/m0001/journal.json"`, and conditioned the `m0001` dry-run closing notice on `any(m.number == 1 for m in pending_meta)` in `E-02` and `## Proposed changes`. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 / P (Citation accuracy, diagram parity, and prose) | `.aw/records/backlog/graduated/20261210-migresidual-01-23qut-kox42-bare-migrate-split-brain-and-dry-run-journal.backlog.md:1-4`; `git log` commit `1f7716141` (`m4apfh`); `docs/migrate.md:23,96`; plan `## Goal`, `E-02`, `E-03`, `### Target flow` | `## Goal` cited stale `open/` path for graduated backlog `23qut-kox42` and mislabeled completed backlog item `m4apfh` (`1f7716141`) as an executed plan; `E-03` omitted backticks in `docs/migrate.md` heading anchors; the Mermaid flowchart routed `RunStep1` with zero pending metadata to `"Report nothing to migrate"` (contradicting `cli.py:27022,27332`); `## Goal` and `E-02` had 70-135 word sentences and mixed `Scope-Paths`/`scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `23qut-kox42` path/status, corrected `m4apfh` provenance, used exact backticked `docs/migrate.md` headings, fixed the `RunStep1` -> `CheckMetaAfterLayout` -> `LayoutDryNotice` / `ApplyDone` flowchart branch, split long sentences, expanded `IPD`, and standardized on `scope_paths`. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | R2 / E (Test rigor) | `tests/test_migrate_cli.py::_tree_sha256:76-78`; plan `E-04` item 1 | `_tree_sha256` ignores `.aw/state/` by default, so relying only on `_tree_sha256` without explicitly reminding the executor to assert `journal.json` existence and `scratch/` absence directly on disk could yield false confidence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added an explicit note in `E-04` item 1 pointing out `_tree_sha256`'s `.aw/state/` exclusion and requiring direct disk assertions on `journal.json` and absent `scratch/`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | For backlog `23qut-kox42` design choice 1, should bare `aw migrate` skip `Step 1: layout` with a cleanup warning or refuse when layout authority has switched and only `.agents/workflows/` leftovers remain? | Skip `Step 1: layout`, emit an explicit warning pointing to `aw migrate layout cleanup` across human, `--json`, and `--agent` modes, and proceed to pending metadata migrations (or `nothing to migrate`), keeping `engine.detect_split_brain_layout` unchanged. | Refuse bare `aw migrate` until `.agents/workflows/` is removed (rejected: breaks the shipped `aw install --to-aw --leftovers defer` -> `aw migrate --dry-run --json` contract verified by `tests/test_layout_migration.py::test_install_to_aw_clean_commit_closed_status_and_idempotent_migrate_dry_run` and diverges from `tools/migrations/m0001_discover.py::_compute_layout_stage_needed`). | `tools/migrations/m0001_discover.py::_compute_layout_stage_needed:531-568`; `tests/test_layout_migration.py::test_install_to_aw_clean_commit_closed_status_and_idempotent_migrate_dry_run`; executed plans `57bad-cow21` and `74vot-mar10`. | yes |
| D-2 | For backlog `23qut-kox42` design choice 2, should `m0001` dry runs delete a newly created `journal.json` or retain it and reconcile CLI notices and `docs/migrate.md`? | Retain gitignored `<state_durable>/migrations/m0001/journal.json` (while continuing to delete `scratch/` on dry run) and update CLI notices and `docs/migrate.md` to state that zero tracked files change while the gitignored dry-run journal persists for ID and description reuse. | Delete newly created `journal.json` on dry run (rejected: directly violates implemented specification `45xew-rij49` Section 5.2 steps 0 and 3 and breaks `minted_ids` stability across dry-run and apply runs). | `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` Section 5.2 steps 0 and 3; `tools/migrations/m0001_metadata_v2.py::run:2837-2842`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`

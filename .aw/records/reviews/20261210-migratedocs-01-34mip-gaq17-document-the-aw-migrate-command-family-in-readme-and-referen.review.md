---
subject: 34mip-gaq17
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/34mip-gaq17.jsonl; use `aw show 34mip-gaq17`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 34mip-gaq17

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `E-02`, `## Proposed changes` item 1 bullet 4 | Single 96-word, 88-word, and 212-word run-on sentences; `E-02` omitted backticks on ``## Layout Migration (`aw migrate-layout`)`` | Split into short, complete sentences and structured sub-bullets; matched exact backticked heading in `README.md` | Technical writing standard Requirement 2 (short sentences) and Section 11.1 heading citation accuracy (`PR-004`, `PR-005`) |
| `E-03` | Asked for quick-reference rows and a pointer to `docs/migrate.md` without noting the existing `aw migrate questions` row or placement options | Noted existing `aw migrate questions` row (`docs/cli-human-guide.md:122`) to prevent duplication and specified pointer placement | Clarity and duplication prevention (`PR-005`) |
| `E-05`, `## Scope check`, `V-05`, `## Approval and execution gate` | Referred to legacy front-matter bullets `- Scope-Paths:` and `- Item-Dependencies:` | Updated to post-cutover metadata fields `scope_paths` and `item_dependencies` (`aw show 34mip-gaq17`) | Align with post-cutover metadata-v2 schema (`PR-004`) |
| `F-05`, `## Proposed changes` item 1 bullet 7 | Named internal Python module names outside the wheel without mapping CLI commands or `migrate_repo.py` default mode | Mapped each user-facing `aw migrate` command (and `aw install --migrate` / `aw setup --migrate`) to wheel vs source-checkout behavior, noted `aw migrate questions` runs from a wheel, and stated `migrate_repo.py` defaults to scratch-clone rehearsal mode (`--live` promotes) | Complete, accurate user-facing boundary (`PR-002`) |
| `## Proposed changes` item 1 bullet 4 (`aw migrate metadata`) | Omitted integrated layout stage on legacy `.agents/` repos, `--no-describe` clearing `merged_descs`, `--describe-host agy` exemption with `--describe-fallback title`, and `--include-paths` step-1 preflight exemption | Documented all four verified behaviors explicitly | Prevent misleading privacy and preflight guidance (`PR-003`) |
| `## Spec / documentation sync` | Cited `45xew-rij49` Section `5.2a` for `aw migrate metadata` short-description options | Cited Section `4.2` (`SHORT DESCRIPTION`), Section `5.1`, Section `5.2` (workflow, preflight, `--include-paths`, short descriptions), Section `5.2a` (generic multi-shape migration), and Section `5.4` | Accurate spec section citations (`PR-001`) |
| `V-01` | Omitted live CLI `--help` parity evidence and several required layout/bare flags (`--dry-run`, `--apply`, `--commit`, `--no-commit`, `--rename-to-grammar`) from the grep check | Added item (4) requiring pasted `--help` parity output across all 7 commands and expanded item (3) token list | Match `## Required tests / validation` and `E-01` Expected outcome (`PR-004`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **No** - creates and updates user-facing documentation and aligns `.aw/QUICKSTART.md` / `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` with live CLI behavior without changing specs, CLI options, or formats.
2. Code guarding private data, commits, worktree isolation, merges to main, or the sandbox: **No** - edits only `_QUICKSTART_TEMPLATE` inside `agent_workflows/engine.py` (no guard code modified); however, the documented options (`--describe-host`, `--no-describe`, `--force`, `--force-worktree`, `--no-leak-gate`) describe privacy egress and safety gates, so full security review of the guidance is warranted.
3. Large or cross-cutting (many execution items, several task groups, or unrelated modules): **No** - 5 `E-*` items across 4 task groups and 6 declared `scope_paths` covering one documentation concern.
4. Lists all modified files in `scope_paths`: **Yes** - all 6 files (`docs/migrate.md`, `docs/README.md`, `docs/cli-human-guide.md`, `README.md`, `.aw/QUICKSTART.md`, `agent_workflows/engine.py`) are declared in `.aw/records/meta/34mip-gaq17.jsonl`.
5. Could a mistake lose data, break existing behavior, or be hard to undo: **Yes (moderate operational risk)** - wrong migration defaults or privacy-option guidance can mislead operators during live migrations, and breaking `_QUICKSTART_TEMPLATE` parity breaks `placement_switch.py` template detection and `tests/test_docs_check.py`.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md`, `.aw/records/meta/34mip-gaq17.jsonl`, `.aw/records/backlog/graduated/20261113-metastore-01-86boy-wec38-document-aw-migrate-family.backlog.md`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (Sections 4.2, 5.1, 5.2, 5.2a, 5.3, 5.4), `README.md`, `docs/README.md`, `docs/cli-human-guide.md`, `docs/cli-migration.md`, `docs/repo-migration-lifecycle.md`, `.aw/QUICKSTART.md`, `agent_workflows/cli.py` (`_run_migrate_bare`, `_configure_migrate_layout_parser`, `_run_migrate_layout`, `_run_migrate_metadata`, `_run_migrate_questions`, `_run_setup`), `agent_workflows/engine.py` (`_QUICKSTART_TEMPLATE`, `QUICKSTART_PATH`, `handle_pending_migrations_after_install`), `agent_workflows/placement_switch.py`, `agent_workflows/docs_check.py`, `agent_workflows/migrations/chain.py`, `tools/migrations/layout_migration.py`, `tools/migrations/m0001_preflight.py`, `tools/migrations/m0001_describe.py`, `tools/migrations/m0001_metadata_v2.py`, `tools/migrations/m0001_verify.py`, `tools/migrations/migrate_repo.py`, `tests/test_docs_check.py`, `tests/test_cutover_log_defects_unmarked_h1.py`, `tests/test_migrate_cli.py`, `tests/test_install_migrate_prompt.py`, executed plans `56gov-sed71`, `45mih-hop53`, `85quk-mut12` (`OQ-08`), `69wib-tex39` (`OQ-05`), pending plan `26yaj-mek30`, and live `--help` output for all 7 documented commands plus `aw migrate-layout` and `aw storage attach`.
- Found `PR-001`: `## Spec / documentation sync` attributed `aw migrate metadata` short-description options to `45xew-rij49` Section `5.2a`, whereas Section `5.2a` covers generic multi-shape repository migration and short-description options live in Sections `4.2` and `5.2`. Fixed in place.
- Found `PR-002`: `F-05` and `## Proposed changes` item 1 bullet 7 cited internal module names without mapping which user-facing CLI commands fail in an installed wheel vs run from a wheel (`aw migrate questions` runs from `agent_workflows/question_migration.py` inside the wheel), and omitted that `tools/migrations/migrate_repo.py <repo>` runs in scratch-clone rehearsal mode by default (`--live` promotes). Fixed in place.
- Found `PR-003`: `## Proposed changes` item 1 bullet 4 omitted four verified `aw migrate metadata` behaviors (`m0001_metadata_v2.py` integrated layout stage on legacy `.agents/` trees, `--no-describe` setting `merged_descs = {}` without reusing cached journal descriptions, `--describe-host agy` being allowed only when `--describe-fallback title` is selected, and `--include-paths` exempting named dirty records from step-1 uncommitted-records preflight refusal). Fixed in place.
- Confirmed zero references elsewhere in `README.md` or `docs/` to `#layout-migration-aw-migrate-layout`, confirmed `CURRENT_METADATA_SCHEMA = 2`, confirmed `.aw/system/cutover` is retired, and confirmed `.aw/QUICKSTART.md` currently matches `engine._QUICKSTART_TEMPLATE` byte-for-byte.

### Step R2

- Checked: `E-01` through `E-05`, `V-01` through `V-05`, `## Required tests / validation`, `## Approval and execution gate`, `scope_paths`, and `item_dependencies` in `aw show 34mip-gaq17`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), zero hardcoded mutable record or test counts, runtime reachability of all `V-*` checks by construction, and absence of disguised human preconditions (`IPD-Q502`).
- Verified `aw ipd lint --phase author --agent` (pre-edit) and `aw ipd lint --phase review-finalize --agent` (post-edit) both exit `0` (`outcome: clean`, `findings: 0`).
- Verified `aw sanitize --agent` baseline exits `0` (`outcome: clean`, `findings: 0`), `docs_check.check_doc` returns `[]` on `README.md` and `.aw/QUICKSTART.md`, and `docs_check.check_docs_dir(Path('docs'))` returns `[]`.
- Found `PR-004`: `## Required tests / validation` demanded live CLI `--help` parity across 7 commands (necessary because `docs_check.py::check_aw_commands` checks only top-level subcommands, not sub-subcommands or flags), yet none of `V-01`..`V-05` required pasted `--help` parity evidence; also replaced legacy `- Scope-Paths:` / `- Item-Dependencies:` bullet syntax with `scope_paths` / `item_dependencies` (`aw show 34mip-gaq17`) and matched exact backticks in ``## Layout Migration (`aw migrate-layout`)``. Fixed in place (`D-2`).
- Verified `## Approval and execution gate` includes human approval, declared `scope_paths` fence with `--scope-reason`/`--scope-ack` (no STOP-on-scope-edit), honesty rule, path-scoped `aw commit 34mip-gaq17` with never-push, and conditional runner/manual `aw ipd finalize 34mip-gaq17` ownership.

### Step R3

- Checked (full form, `standard` tier):
  - Data-egress and privacy guidance: `docs/migrate.md` explicitly warns that `--describe-host oc` sends every described record's full text to the configured OpenCode host and model (with all tools and permissions denied via `aw-describe`), clearly distinguishes the three zero-egress options (`--describe-fallback title` offline deterministic derivation, `--describe-limit 0` cached-only journal reuse, and `--no-describe` which skips generation and clears `merged_descs` so step-6 refuses apply on undescribed records), and documents `--no-leak-gate` strictly for private repositories with pre-existing `leak_sanitizer` findings (diagnostics remain visible).
  - Safety-gate boundaries: documents that `--force` never overrides linked-worktree refusal (only `--force-worktree` does), that `aw install --yes` / `aw install all --yes` / non-interactive runs never auto-run pending migrations, and that `aw install --migrate` / `aw setup --migrate` still enforce all step-1 preflight gates without adding `--force` or `--force-worktree`.
  - Leak-hygiene and commit containment: `V-05` runs `aw sanitize --agent` (requiring `outcome: clean`, `findings: 0`) and commits strictly declared `scope_paths` plus the plan via `aw commit 34mip-gaq17`.

### Step R4

- Checked: `_QUICKSTART_TEMPLATE` / `.aw/QUICKSTART.md` parity invariant (`placement_switch.py:1556-1564`, `tests/test_cutover_log_defects_unmarked_h1.py:857-944`), zero-em/en-dash enforcement (`docs_check.py`, `tests/test_docs_check.py`), single-reference doc structure (no duplication of `docs/repo-migration-lifecycle.md` or `docs/cli-migration.md`), `IPD-Z603` sizing (`5` `E-*` items, `6` `scope_paths`, `standard` - each E-item is one focused pass), `## Spec / documentation sync`, and technical writing standard compliance including Mermaid flowchart consistency.
- Found `PR-005`: long run-on sentences in `E-01`, `E-02`, and `## Proposed changes` item 1 bullet 4 violated Technical Writing Standard Requirement 2; `E-03` did not note the existing `aw migrate questions` row in `docs/cli-human-guide.md:122` or specify pointer placement; and `V-01` item 3 omitted `--dry-run`, `--apply`, `--commit`, `--no-commit`, and `--rename-to-grammar` from its grep check. Fixed in place.

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, verified against `56gov-sed71`, `45mih-hop53`, `CURRENT_METADATA_SCHEMA = 2`, and absence of `.aw/system/cutover`), `## Deferred / out of scope` (`None.`), and all five findings (`PR-001`..`PR-005`).
- All findings had `Overall:Low` remediation risk and were fixed in place. No blocking or non-blocking open questions remain for the human. Recorded `D-1` and `D-2` (`Reversible: yes`) below and wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261210T120631Z-719907/01-34mip-gaq17/attempt-1/outcomes/01-34mip-gaq17.json`.

### Pass 2

- Re-read `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md` in full after all revisions.
- Confirmed `PR-001` through `PR-005` are cleanly applied, zero legacy `- Scope-Paths:` / `- Item-Dependencies:` bullets remain, zero em/en dashes exist in the plan, no `E-*`/`V-*` IDs, `scope_paths`, or `item_dependencies` changed, Mermaid flowchart matches `E-01`..`E-05`, and `aw ipd lint --phase review-finalize --agent` passes clean (`exit: 0`, `findings: 0`).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R1 / Spec section citation | `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md:127`; `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md:762-765,1818-1827,2021-2056` | `## Spec / documentation sync` attributed `aw migrate metadata` short-description options to `45xew-rij49` Section `5.2a`, whereas Section `5.2a` defines generic multi-shape migration and the short-description options live in Sections `4.2` (`SHORT DESCRIPTION`) and `5.2` (`Migration 0001 metadata-v2`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Spec / documentation sync` to cite Sections `4.2`, `5.1`, `5.2`, `5.2a`, and `5.4` with each section's actual scope. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R4 / Wheel boundary and `migrate_repo.py` default mode | `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md:80,102`; `agent_workflows/cli.py:25329,25996-25997,26246,26407,26683-26684`; `agent_workflows/engine.py:9548`; `tools/migrations/migrate_repo.py:12-13` | `F-05` and `## Proposed changes` item 1 bullet 7 named internal modules outside the wheel without mapping which CLI commands fail vs work in an installed wheel (`aw migrate questions` runs from the wheel via `agent_workflows/question_migration.py`), and omitted that `tools/migrations/migrate_repo.py <repo>` runs in scratch-clone rehearsal mode by default (`--live` promotes). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `F-05` and `## Proposed changes` item 1 bullet 7 to map every user-facing command to wheel vs source-checkout behavior and state `migrate_repo.py`'s scratch-clone default and `--live` promotion flag (`D-1`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R3 / `aw migrate metadata` behavior and privacy options | `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md:99`; `tools/migrations/m0001_metadata_v2.py:2170-2177,2706-2756`; `tools/migrations/m0001_preflight.py:6-8`; `tools/migrations/m0001_verify.py:1250-1255`; `agent_workflows/cli.py:26041-26044` | `## Proposed changes` item 1 bullet 4 omitted four verified `aw migrate metadata` behaviors: integrated layout stage inside the same journal on legacy `.agents/` repos, `--no-describe` clearing `merged_descs` without reusing cached descriptions, `--describe-host agy` being accepted only with `--describe-fallback title`, and `--include-paths` exempting named dirty records from step-1 uncommitted-records preflight refusal. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Proposed changes` item 1 bullet 4 into structured sub-bullets capturing all four verified behaviors accurately. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 / Live CLI `--help` evidence gap and post-cutover metadata references | `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md:39,58,114,119,145,161,171,173`; `agent_workflows/docs_check.py:96-143`; `README.md:414` | `## Required tests / validation` required live CLI `--help` flag parity across 7 commands (which `docs_check.py::check_aw_commands` does not verify), but no `V-*` item demanded pasted `--help` evidence; plan text also referenced legacy `- Scope-Paths:` / `- Item-Dependencies:` bullets and omitted backticks on ``## Layout Migration (`aw migrate-layout`)``. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added pasted live `--help` parity verification as item (4) in `V-01` (`D-2`), replaced legacy bullet names with `scope_paths` / `item_dependencies` (`aw show 34mip-gaq17`), and matched exact backticks in `E-02` and `F-02`. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P / R4 / Sentence length, `cli-human-guide.md` placement, and `V-01` grep tokens | `.aw/records/plans/pending/20261210-migratedocs-01-34mip-gaq17-document-the-aw-migrate-command-family-in-readme-and-referen.ipd.md:32,39,44,99,145`; `docs/cli-human-guide.md:122,213` | `E-01` (96 words), `E-02` (88 words), and `## Proposed changes` item 1 bullet 4 (212 words) used single run-on sentences; `E-03` did not note the existing `aw migrate questions` row in `docs/cli-human-guide.md:122`; and `V-01` item 3 omitted `--dry-run`, `--apply`, `--commit`, `--no-commit`, and `--rename-to-grammar` from its token check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split run-on sentences in `E-01`, `E-02`, and `## Proposed changes` item 1 bullet 4, clarified `E-03` placement and non-duplication in `docs/cli-human-guide.md`, and added the five missing flags to `V-01` item 3. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `docs/migrate.md`'s packaged-wheel boundary explicitly distinguish `aw migrate questions` (works from wheel) from the `tools/migrations/` commands (fail closed in wheel) and state `migrate_repo.py`'s scratch-clone default? | Document the per-command wheel vs source-checkout boundary explicitly and note that `tools/migrations/migrate_repo.py <repo>` runs in scratch-clone rehearsal mode by default (`--live` promotes). | Leave only internal module names (`layout_migration`, `m0001_*`, `artifact_ids`) as in the draft (rejected: leaves operators uncertain whether bare `aw migrate` or `aw migrate questions` works from a wheel or whether `migrate_repo.py` mutates the live repo by default). | `agent_workflows/cli.py:25329,25996-25997,26246,26407,26683-26684`; `agent_workflows/engine.py:9548`; `tools/migrations/migrate_repo.py:12-13`. | yes |
| D-2 | Where should live CLI `--help` parity evidence live to close the gap between `## Required tests / validation` and `V-01`..`V-05`? | Add pasted `--help` parity output across all 7 commands as item (4) of `V-01`, matching `E-01`'s Expected outcome ("matches live CLI `--help` output"). | Add a new `E-06`/`V-06` pair (rejected: unnecessary structural churn and re-sizing overhead when `E-01` already owns live `--help` parity). | `34mip-gaq17` `E-01` Expected outcome (L34), `## Required tests / validation` (L123), and `agent_workflows/docs_check.py:96-143`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`

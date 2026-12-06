---
id: 98had-muk81
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/98had-muk81.jsonl; use `aw show 98had-muk81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Adopt AceLM artifact IDs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

New artifact IDs are hard to recall and differ from the AceLM format.

## Scope

Agent Workflows artifact ID readers, new ID issuance, repository upgrade, and compatibility checks.

## Goal

Agent Workflows should adopt the artifact identifier format from AceLM (the sibling tool) specification `3avyss`. AceLM's approach is a better fit for human recall. In `43bim-tox82`, a reader can rehearse the middle as `bimtox` and use the numbers to confirm the match. The format gives both tools a shared grammar and about 15 times the six-character keyspace. The hyphen also rules out matches on unbroken hex strings.

> **Unresolved (PR-001):** AceLM specification `3avyss` is not present in this repository. The original link pointed to a private authenticated ChatGPT library URL (scrubbed from tracked text during review to avoid committing an account-specific identifier). Normative grammar, alphabet, case/compact normalization, entropy, and migration rules must be committed in `.aw/records/specs/` before this work can be replanned or executed.

## Detailed Implementation Checklist (TODO)

### Accept both formats

- [ ] E-01 Update Agent Workflows readers and shared ID helpers for both canonical artifact ID forms (legacy six-character base36 IDs and hyphenated AceLM IDs such as `43bim-tox82`).
  - Depends on: none
  - Expected outcome: Existing six-character IDs and canonical hyphenated AceLM IDs (`43bim-tox82`) resolve through filenames, selectors, dependencies, reviews, and history. Only explicit ID lookup accepts the compact unhyphenated form (`43bimtox82`).
  - Execution state: pending

### Issue the new format

- [ ] E-02 Add new-format allocation with a per-repository issuance gate.
  - Depends on: E-01
  - Expected outcome: Enabled repositories mint the AceLM format. The owning repository checks each allocation against prior and concurrent claims, including terminal records. Other repositories retain their prior issuance mode.
  - Execution state: pending

### Upgrade a repository

- [ ] E-03 Add the repository preflight and enablement path to the existing migration workflow where a persistent change is needed.
  - Depends on: E-02
  - Expected outcome: The preview identifies prerequisites, affected paths, and blockers. Explicit apply enables issuance only when reader and writer prerequisites are satisfied (see review finding `PR-004`). Existing IDs remain resolvable throughout.
  - Execution state: pending

### Prove compatibility

- [ ] E-04 Rehearse the transition in an isolated Agent Workflows repository and synchronize the affected documentation.
  - Depends on: E-03
  - Expected outcome: The rehearsal covers both ID formats, rollback before issuance, and pausing issuance after a new ID exists. The command help and naming contract match the behavior exercised.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::mint_id6` checks a repository-wide inventory via `agent_workflows/artifact_core.py::global_id6s` and delegates to `agent_workflows/artifact_core.py::generate_id6`. Its scan and generation are separate unlocked operations. New issuance must also address concurrent claims; `agent_workflows/commit_lock.py::writer_lock` currently serializes commits rather than artifact creation.
- `agent_workflows/artifact_naming.py::parse_clustered` (with `_CLUSTERED_RE`, `_CLUSTERED_PREFIX_RE`, `_CORE_RE`, and `_IDENTITY_NO_SLUG_RE`) owns the clustered filename grammar. A hyphen inside the ID must remain inside the identity field without breaking hyphenated set IDs or slugs. A review file carries its subject's ID in the filename.
- `aw migrate` runs pending layout and metadata upgrades through `agent_workflows/migrations/chain.py::MIGRATIONS` (`CURRENT_METADATA_SCHEMA = 2`). `agent_workflows/migrations/chain.py::require_current_schema` checks `stamp >= CURRENT_METADATA_SCHEMA` and does not refuse newer schema numbers. Repository metadata cutover (`metadata_schema: 2`) has already landed in commit `5079765c0`, which deleted `.aw/system/cutover/metastore-code.cutover.patch`.

## Findings

Six-character assumptions occur well beyond the shared matcher in `agent_workflows/artifact_core.py`. Static inspection finds 58 modules in `agent_workflows/` referencing `id6` or 6-character patterns, including 11 distinct minting call sites (`artifact_core.py`, `artifact_rename.py`, `backlog.py`, `ipd_authoring.py`, `migrations/m0001_convert.py`, `migrations/m0001_renames.py`, `prompts.py`, `releases.py`, `research_cmd.py`, `set_records.py`, `specs.py`) and 15+ modules with hardcoded 6-character regexes or length-6 checks outside the original `scope_paths` (`agy_run.py`, `attention.py`, `aw_profile.py`, `doctor.py`, `migrations/m0001_metadata_v2.py`, `plans_index.py`, `production_checks.py`, `question_inbox.py`, `review_sequence.py`, `run_analytics_telemetry.py`, `run_dashboard.py`, `run_viewer.py`, `spec_citations.py`), plus `project_schema.py`, `commit_lock.py`, and pre-commit gates under `agent_workflows/hooks/`. Classify each site by use before replacing it. Some six-character tokens belong to other formats, and some `id6` fields are compatibility keys. Existing artifact filenames, citations, and append-only logs also depend on the issued ID.

## Proposed changes (ordered, validatable)

1. Upgrade readers first. Replace confirmed artifact-ID assumptions with the shared validator and the context-specific parser (exact/compact lookup vs canonical filename/free-text extraction). Audit selectors, completion, status and review checks, references, run and Git integration, question-inbox/dashboard/telemetry parsers, metadata mirrors, pre-commit hooks, history paths, and index rebuilds. Keep persisted key names readable. Test an ID inside a filename whose set name also contains hyphens, including a standalone spec that uses the new ID as its set name. Keep the canonical hyphen in free-text extraction and on disk.
2. Add the generator and reserve each ID at creation. Coordinate concurrent creation through an owning-repository creation lock (replan prerequisite `PR-004`), because `agent_workflows/commit_lock.py::writer_lock` currently covers commits rather than creation and a checkout-local lock cannot coordinate independent clones. Define and validate the conflict-handling contract for independent clones before claiming support (`PR-004`). Report an allocation conflict without editing the existing record or its history.
3. Make enablement opt-in. Decide during replanning (`PR-004`) whether enablement uses a `project.json` configuration setting plus index rebuild or adds a numbered `aw migrate artifact-ids` step. Keep existing layout and metadata upgrade order. Any ID-specific apply must be explicit because bare `aw migrate` already applies pending steps. Report exact planned changes, refuse stale previews, and reuse locking and recovery where applicable. Preserve issued IDs, their typed references, historical prose, filenames, and authoritative history. A retry must reuse a completed enablement or recover an interrupted one.

~~~mermaid
flowchart TD
    A["Install dual-format readers"] --> B["Preview repository upgrade"]
    B --> C{"Reader and writer prerequisites met?"}
    C -->|No| D["Keep prior issuance mode"]
    C -->|Yes| E["Enable new issuance"]
    E --> F["Verify both formats"]
    F --> G["Pause issuance if needed (reads preserved)"]
~~~

## Deferred / out of scope (with reason)

Existing artifacts keep their original IDs. Reissuing those IDs would need its own decision about external links and append-only history. AceLM repository changes and unrelated identifier types are outside this implementation.

## Scope check

- Over-scope: Historical artifact rewrites and project-wide changes to unrelated identifier types.
- Under-scope: The original `scope_paths` listed `.aw/system/cutover/metastore-code.cutover.patch` (deleted in commit `5079765c0` when `metadata_schema: 2` cutover landed), misidentified `.aw/system/workflows/migrate/migrate.md` (the `/migrate` assess-and-plan workflow, not CLI migration docs), used `**` globs for three implemented specs, and omitted 25+ directly affected Python modules (10 of 11 mint callers, 15+ hardcoded 6-character sites, `project_schema.py`, `commit_lock.py`, and `hooks/`). Address the full blast radius when replanning into an `acelm-ids` Set (`PR-002`, `PR-003`).

## Required tests / validation

Run focused parser, validator, allocation, locking, and transition tests via `python3 -m pytest` (for example `tests/test_artifact_id_transition.py` and affected existing parser/selector/meta/hook test modules). Rehearse the upgrade on an isolated mixed-format repository fixture. Run `aw find` and `aw check` on the fixture, rebuild its index via `aw index rebuild`, and repeat the resolution checks. The validation checklist specifies the evidence to capture.

## Spec / documentation sync

Adopt and commit AceLM specification `3avyss` into `.aw/records/specs/` first as the normative design reference (`PR-001`). Align the three implemented Agent Workflows contracts with the adopted format:
- `.aw/records/specs/implemented/20260817-fixnamingspec-01-39zak-xis24-uniform-artifact-naming-grammar.spec.md`
- `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`
- `.aw/records/specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md`

Update CLI help in `agent_workflows/cli.py` and user-facing documentation (`README.md` / `ARCHITECTURE.md`) to explain when a repository needs to run enablement/migration and how to pause issuance (do not conflate CLI migration docs with `.aw/system/workflows/migrate/migrate.md`, which is the `/migrate` planning workflow).

## Open questions

None carried on this plan because review Round 1 returned `REJECT - NEEDS REPLAN` / `NO-GO` (see `.aw/records/reviews/20261127-acelm-ids-01-98had-muk81-adopt-acelm-artifact-ids.review.md`). Three maintainer prerequisites must be resolved before authoring the replacement `acelm-ids` Set:

1. **Normative AceLM specification `3avyss` (`PR-001`, recommendation strength: very strong):** Export and commit AceLM spec `3avyss` into `.aw/records/specs/` (exact regex/alphabet, case/compact normalization, entropy/collision rules, and config key schema) and link the replacement Set via `--from-spec`.
2. **Set decomposition and full scope inventory (`PR-002`, `PR-003`, recommendation strength: very strong):** Supersede monolithic `98had-muk81` with an `acelm-ids` Order-00 orchestrator and 6 sequenced child IPDs covering all 58 affected modules (including all 11 mint callers, 15+ omitted hardcoded 6-character sites, `project_schema.py`, `commit_lock.py`, and `hooks/`), removing deleted `.aw/system/cutover/metastore-code.cutover.patch` and misidentified `.aw/system/workflows/migrate/migrate.md`.
3. **Unresolved architectural contracts (`PR-004`, recommendation strength: strong):** Decide (a) opt-in `project.json` config + `aw index rebuild` vs numbered `aw migrate artifact-ids`; (b) honest per-record refusal for existing schema-2 readers plus a new forward-version refusal guard in `agent_workflows/migrations/chain.py::require_current_schema`; (c) local creation lock + git merge conflict on `.aw/records/meta/<id>.jsonl` for independent clones (no remote reservation service); and (d) hyphenated-ID updates for delimiter-sensitive runner, question-inbox, dashboard, telemetry, and commit-helper parsers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect the evidence in a separate pass. Record the actual output before marking a validation item complete.

- [ ] V-01 validates E-01
  - Required evidence: Paste focused `python3 -m pytest` output covering both canonical IDs, exact and compact lookup, free-text hex rejection, the repeated ID in a standalone spec filename, dependency resolution, review subject lookup, and history after index rebuild.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste focused `python3 -m pytest` output for a forced collision with a terminal ID, two concurrent writers choosing the same ID, an interrupted creation and its retry, and issuance disabled and enabled. Include the documented conflict-handling mechanism for independent clones decided during replanning (`PR-004`).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste the preview and apply results, the affected-path diff, and repeat-apply output. Show the decided reader-compatibility refusal behavior (`PR-004`) and an interrupted or stale apply that leaves the prior issuance setting recoverable. If configuration alone suffices, show that preflight reports no file-format migration.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste the mixed-format rehearsal output from creation, lookup, `aw check`, and `aw index rebuild`. Compare legacy filenames, typed references, and history bytes before and after. Show that pausing issuance preserves reads of the new ID. Include the docs and help diff.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: One ID contract spans readers, writers, and repository upgrades; reviewed as `REJECT - NEEDS REPLAN` / `NO-GO` pending `PR-001`..`PR-004` and Set decomposition into `acelm-ids`.

Do not execute while `98had-muk81` holds readiness `NO-GO` (`REJECT - NEEDS REPLAN`) or while any blocking open question remains `open`; replan into an `acelm-ids` Set and obtain human approval (`aw ipd set approved <id6> --by-human`) before execution. Keep edits within the declared `scope_paths`; if execution must edit an additional file or leaves a declared file untouched, perform the needed edit and justify every delta in two-way scope reconciliation (`--scope-reason PATH=WHY` / `--scope-ack PATH[=NOTE]`). Honesty rule (hard MUST): paste the actual runner and test command outputs into `Observed evidence:` for every `V-*` item; never claim test or check success you did not execute. Commit only paths you modified for this task via `aw commit <plan> -- <paths>` (never `git add -A`, `git add .`, or `git commit -a`); never push without explicit human instruction. Lifecycle transition: never perform a raw `git mv` into `.aw/records/plans/executed/`; in a standalone execution, run `aw ipd begin` before editing and `aw ipd finalize` after recording all `V-*` evidence; inside an `aw oc run` or `aw agy run` runner turn, leave `aw ipd finalize` to the runner's post-turn lifecycle gate.

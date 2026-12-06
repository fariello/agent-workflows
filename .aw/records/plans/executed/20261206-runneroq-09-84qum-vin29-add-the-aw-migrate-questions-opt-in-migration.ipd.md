---
id: 84qum-vin29
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/84qum-vin29.jsonl; use `aw show 84qum-vin29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add the aw migrate questions opt-in migration

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add `aw migrate questions` (specification `95cah-bic45` R-07, "Standardized structured open questions and runner prompt format"), an opt-in command-line interface (CLI) command that copies legacy Markdown `## Open questions` entries into structured open-question (`oq_*`) events in each artifact's append-only JSON Lines (JSONL) metadata log (`.aw/records/meta/<artifact-id>.jsonl`). It follows the safety pattern of `aw migrate artifact-ids`: a bare run only previews, printing counts and a state-bound `--preview-token` (a Secure Hash Algorithm 256-bit (SHA-256) digest of the exact state the preview saw), and `--apply` writes only when given a token that still matches. It never edits or deletes the Markdown bodies, leaves terminal artifacts untouched unless `--include-terminal` is passed, and performs no writes on a second run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migration engine

- [x] E-01 Create `agent_workflows/question_migration.py` with `scan(repo, *, include_terminal=False, project_context=None)` and the deterministic legacy-to-v2 mapping `legacy_to_v2(entry, *, artifact_id, set_id)` (`95cah-bic45` R-07).
  - Depends on: none
  - Expected outcome:
    - The module starts with `from __future__ import annotations` (Python 3.9+ compatibility) and resolves `project_context` via `agent_workflows/meta_cli.py::meta_context(Path(repo))` when omitted, supporting all records backends.
    - Add `agent_workflows/open_questions.py::parse_legacy_open_questions_full(text)` beside `agent_workflows/open_questions.py::parse_legacy_open_questions` (child `93gim-xeb44`, SQLite open-questions index). It shares the exact section and heading rules of `parse_legacy_open_questions` (including numbered `## <N>. Open questions`, `## Resolved questions`, and `### OQ-`/`### RQ-` headings per `agent_workflows/attention.py::_OQ_SECTION_RE` and `_OQ_HEADING_RE`), parses multiline indented continuations on `- <Field>:` bullets, and returns per entry: question identifier (`qid`), `heading`, non-metadata body prose (`body_prose`, excluding the structured `- Blocking:`, `- Status:`, `- Owner:`, `- Resolution or deferral rationale:`, `- Finding:`, `- Carrier:`, `- Carrier-Evidence:`, and `- Carrier-Declined:` bullets so structured fields are not duplicated in `subject_and_purpose`), `blocking`, `status`, `owner`, `finding_ids` (split on commas, semicolons, and whitespace matching `agent_workflows/check_engine.py::_blocking_escalated_finding_ids`), `carrier` (valid canonical IDs from `agent_workflows/ipd_schema.py::parse_carrier_ids`, recording any malformed tokens as migration warnings rather than failing the payload), `carrier_evidence` (backtick-stripped, validated as a safe repo-relative Portable Operating System Interface (POSIX) path, omitting and warning if invalid), `carrier_declined`, and `rationale`.
    - `scan` discovers records exclusively through `agent_workflows/artifact_meta.py::query(types=("ipd", "spec", "backlog", "research"), project_context=ctx)` (no new directory walk) and identifies existing `(artifact_id, qid)` `v2` pairs through `agent_workflows/artifact_meta.py::open_question_rows(fmt="v2", project_context=ctx)` (child `93gim-xeb44`, because `artifact_meta.query` does not populate `State.open_questions`). For each record with an existing `.md` file at `records_root / state.path`, `scan` parses legacy entries with `parse_legacy_open_questions_full` and skips any `(artifact_id, qid)` already present in `v2`. Each record is classified `terminal` when `state.status in agent_workflows/artifact_meta.py::terminal_statuses_for(state.type)` (child `95dor-gud91`, metadata-log open-question events) and `active` otherwise. Terminal entries are counted and reported, and included in `planned` only when `include_terminal` is true. Records missing a `.md` body or marked invalid (`res.incomplete`) are reported in `skipped` / `warnings` without aborting preview.
    - `legacy_to_v2` returns the exact mapping of spec `95cah-bic45` R-07: `schema: "aw.question/v2"`, `qid`, `artifact_id`, `set_id: set_id or ""`, `question_kind: "free_text"`, `options: []`, `evidence: []`, `evidence_none_reason: "Migrated from legacy Markdown Open questions section; no structured evidence list was recorded."`, `recommendation: None`, `recommendation_strength: "none"`, `recommendation_absence_reason: "Migrated from legacy Markdown Open questions section; no structured recommendation was recorded."`, `uncertainty: None`, `allow_free_text: True`, `subject_and_purpose` holding the heading text plus any non-metadata `body_prose`, and `blocking` (missing or unparseable `Blocking:` maps to `True`, matching `agent_workflows/plan_readiness.py::has_unresolved_blocking_question`), `owner`, `finding_ids`, `carrier`, `carrier_evidence`, and `carrier_declined` (omitted when absent). American National Standards Institute (ANSI) escapes and disallowed control characters are stripped via `agent_workflows/term.py::strip_ansi` and `agent_workflows/question_schema.py::strip_disallowed_control_chars`, and any text field exceeding the `aw.question/v2` length limits (`subject_and_purpose` 2000, `owner` 120, `carrier_declined` 400) is deterministically truncated with the suffix `" ... [truncated; full text in Markdown body]"` (fitting within the limit, while the full original text remains untouched in `.md`) and recorded as a warning. Every mapped payload passes `agent_workflows/question_schema.py::validate_question_v2(payload, scope="artifact")`.
  - Execution state: performed
- [x] E-02 Add `preview(repo, *, include_terminal=False, project_context=None)`, `compute_preview_token(...)`, and `apply(repo, *, preview_token, include_terminal=False, project_context=None)` to `agent_workflows/question_migration.py` (`95cah-bic45` R-07).
  - Depends on: E-01
  - Expected outcome:
    - `preview` is strictly read-only and returns counts by record type (`ipd`, `spec`, `backlog`, `research`), by `active`/`terminal`, by `open`/`resolved`/`deferred`, any warnings (truncations, malformed `Carrier` tokens, blocking-deferred entries that will stay `open`), a `next_command`, and a state-bound `preview_token`.
    - `compute_preview_token` hashes a sorted JavaScript Object Notation (JSON) payload (`v: 1`, `include_terminal`, and for each planned item its `artifact_id`, `qid`, `artifact_status`, the SHA-256 of the artifact `.md` bytes, and the SHA-256 of the canonical sorted JSON of `agent_workflows/artifact_meta.py::history(artifact_id, project_context=ctx)` so no code outside `artifact_meta.py` opens `.aw/records/meta/<id>.jsonl` directly per spec `45xew-rij49` 4.3), matching the deterministic pattern of `tools/migrations/artifact_ids.py::compute_preview_token`.
    - `apply` recomputes the current preview token and compares it with `hmac.compare_digest`. When `--preview-token` is missing, blank, or does not match the current state, `apply` refuses with `exit_code=2` and returns the fresh token and `next_command`, writing nothing.
    - Before writing any event, `apply` builds and validates ALL planned `oq_open`, `oq_resolve`, and `oq_defer` payloads in memory through `agent_workflows/question_schema.py::validate_question_v2` and `validate_resolution_v2` so a validation failure fails closed with zero partial writes.
    - With a matching token, `apply` writes exclusively through `agent_workflows/open_questions.py` (`add_question`, `resolve_question`, `defer_question`) using `actor={"tool": "aw migrate questions"}`, `migration_import=True` (preserving the R-03 historical-migration exemption in child `95dor-gud91` E-03), `project_context=ctx`, and `overrides=["allow-terminal-oq-migration"]` on terminal artifacts when `include_terminal=True` (accepted by `agent_workflows/artifact_meta.py::append` and `agent_workflows/hooks/meta_log_append_gate.py`, child `95dor-gud91` E-03/E-04):
      - Every planned item appends `oq_open`.
      - A `resolved` entry appends `oq_resolve` with `resolved_by="evidence"`, `resolution_source="migration"`, and `answer` and `reason` set to the recorded resolution text (sanitized and deterministically truncated to `<= 4000` characters with the Markdown-body suffix if needed; when the recorded text is empty, blank, or literally `"No reason was given."`, both `answer` and `reason` use `"Migrated from legacy Markdown Open questions section; no resolution text was recorded."` so `validate_resolution_v2` passes).
      - A non-blocking (`blocking=False`) `deferred` entry appends `oq_defer` with `resolution_source="migration"` (required by spec `95cah-bic45` R-07 and child `95dor-gud91` E-03/E-04 for terminal logs), `trigger` set to the recorded deferral rationale (sanitized and deterministically truncated to `<= 400` characters if needed; when empty or blank, `"Migrated from legacy Markdown Open questions section; no deferral trigger was recorded."`), and any parsed `carrier`/`carrier_evidence`/`carrier_declined` fields.
      - A `deferred` entry with `blocking=True` appends `oq_open` ONLY (no `oq_defer`, because spec `95cah-bic45` R-03 and child `95dor-gud91` E-02 unconditionally refuse deferring a blocking question) and increments a `kept_open` counter with a diagnostic warning.
    - No `.md` file is opened for writing. A second `preview` after `apply` plans zero items (`status="ok"`, `idempotent_noop=True`), and `apply` with its fresh token exits 0 and appends nothing.
  - Execution state: performed

### Task group 2: CLI

- [x] E-03 Register `aw migrate questions` in `agent_workflows/cli.py` and declare it in `agent_workflows/command_surface.py::COMMAND_INVENTORY` (`95cah-bic45` R-07).
  - Depends on: E-02
  - Expected outcome:
    - Under `migrate_sub` in `agent_workflows/cli.py::_build_parser`, register subcommand `questions` with `parents=[common]` (automatically inheriting `--agent`, `--json`, `--fields`, `--verbose`, `--color`/`--no-color`, `--interactive`/`--no-interactive`, `--bell`/`--no-bell`, and `--title-style` so `tests/test_fields_flag_reach.py` and `tests/test_verbose_flag_reach.py` pass). Put `--preview`/`--dry-run` (default, `dest="questions_preview"`) and `--apply` (`dest="questions_apply"`) in a mutually exclusive group, add `--preview-token TOKEN` (`dest="questions_preview_token"`), `--include-terminal` (`dest="questions_include_terminal"`), and `agent_workflows/cli.py::_add_commit_flags`, so a group-level `aw migrate --apply questions` cannot enable apply (matching `agent_workflows/cli.py::_run_migrate_artifact_ids`) and `tests/test_cli_dest_shadowing.py` passes. Update the `migrate` group help string and `agent_workflows/cli.py::_DESCRIPTIONS["migrate"]` to list `questions` alongside `artifact-ids` and state that bare `aw migrate` never runs opt-in `questions` migration.
    - Add `agent_workflows/cli.py::_run_migrate_questions(args, term, *, context=None)` modeled on `agent_workflows/cli.py::_run_migrate_artifact_ids`: outside an `agent-workflows` project, exit 2 (`cannot-run` via `agent_workflows/renderers.py::emit_usage_refusal` in `--agent`/`--json` mode, prose on stderr in human mode) with no traceback and no absolute paths in stdout. On missing/stale token (`exit_code == 2`), emit `emit_usage_refusal` in `--agent`/`--json` mode (including the fresh `aw migrate questions --apply --preview-token <token>` next command, with `--include-terminal` when passed) or stderr prose in human mode. Otherwise construct a `CommandResult(command="migrate questions", ...)` and emit through `get_renderer(ctx).emit(res, ctx)`:
      - Preview with planned items sets `status="preview"`, `applied=False`, `exit_code=0`, and `next_actions=[NextAction(command="aw migrate questions --apply --preview-token <token>[ --include-terminal]")]` (satisfying `tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation` Section 11.3 rules).
      - Preview or apply with zero planned items (idempotent no-op, including in an empty project fixture) sets `status="ok"`, `applied=False`, `exit_code=0`.
      - Successful apply with appended events sets `status="ok"`, `applied=True`, `complete=True`, `exit_code=0`, reports counts per op (`oq_open`, `oq_resolve`, `oq_defer`, `kept_open`), and offers a path-scoped commit of ONLY the changed repo-relative metadata log paths through `agent_workflows/cli.py::_offer_records_commit` (which wraps `agent_workflows/git_commit_helper.py::offer_commit`, never auto-committing in non-interactive or `--agent`/`--json` modes without `--commit`).
      - All paths emitted in `--agent`/`--json` records are repo-relative (`agent_workflows/agent_schema.py::normalize_repo_path`) with zero absolute paths in stdout.
    - Add `agent_workflows/cli.py::_DESCRIPTIONS["migrate questions"]` and a `CommandDeclaration` in `agent_workflows/command_surface.py::COMMAND_INVENTORY` copying `migrate artifact-ids` (`command_class="mutation"`, `human_recipe="preview"`, `agent_record_kind="result"`, `mutation_gate="confirmation"`, `empty_error_renderer="renderer_boundary"`, `exit_contract=(0, 1, 2)`, `legacy_flags=("--preview", "--dry-run", "--apply", "--preview-token", "--include-terminal", "--commit", "--no-commit", "--agent", "--json")`).
    - `agent_workflows/completion.py::introspect_cli_tree` auto-discovers `migrate questions` from `cli._build_parser()` (edit `completion.py` only if needed; otherwise acknowledge with `--scope-ack` at finalize). Because `aw migrate questions` has no required arguments and runs read-only preview on bare invocation, it neither changes `REQUIRED_LEAVES` in `tests/test_usage_refusal_agent_record.py` nor needs an exemption in `tests/conformance_matrix.py`: it enters `MUTATION_UNIVERSE` directly and passes `tests/test_agent_surface_conformance.py`, `tests/test_command_surface_declarations.py`, and `tests/test_exit_contract_conformance.py` live.
  - Execution state: performed
- [x] E-04 Add behavioral tests in `tests/test_migrate_questions.py` (`95cah-bic45` R-07).
  - Depends on: E-03
  - Expected outcome:
    - A seeded temporary repository holds: an active plan with `open`, `resolved` (including one with empty resolution text and one with a historical local path exercising `migration_import=True`), and `deferred` legacy questions (one non-blocking with `Finding:`, `Carrier:`, `Carrier-Evidence:`, and `Carrier-Declined:`, plus one `blocking: yes` deferred entry); an active spec with a numbered `## 6. Open questions` heading, multiline rationale, and an over-400-char `defer_trigger` plus an over-2000-char legacy entry; an active backlog item and an active research record with one question each; and an executed plan with an `open`, a `resolved`, and a `deferred` legacy question.
    - Tests drive the real CLI (human, `--json`, and `--agent` modes) and assert:
      - Preview leaves every file byte-identical (hash the repository tree before and after), emits schema-valid `aw.agent/v1` output (`agent_workflows/agent_schema.py::validate_agent_record(rec) == []`) with `outcome == "preview"`, `applied is False`, `"--apply"` in `next`, and zero absolute paths in stdout.
      - Group-level `aw migrate --apply questions` previews only and writes nothing; outside an `agent-workflows` project, `aw migrate questions` exits 2 (`cannot-run`) with no traceback.
      - Apply without a token, with a wrong token, and with a token made stale by editing one `.md` or appending to one metadata log each exit 2, print a fresh token, and write nothing.
      - Apply with the fresh token appends the expected events with exact R-07 mapped fields (`question_kind: "free_text"`, `resolution_source: "migration"` on both `oq_resolve` and `oq_defer`, deterministic truncation suffix on over-limit fields, fallback text on empty resolution/deferral, blocking-deferred kept `open` and reported, `migration_import=True` accepting historical paths); every `.md` body is byte-identical afterwards; `--apply` without `--commit` leaves logs modified and uncommitted, while `--apply --commit` creates one commit containing ONLY the changed metadata log paths.
      - Every migrated log passes `aw oq check` (when child `15dat-bor18` has landed and `oq` is registered in `cli._build_parser()`) or direct validation via `agent_workflows/open_questions.py::load_question_record` + `agent_workflows/question_schema.py::validate_question_v2` / `validate_resolution_v2` (if `15dat-bor18` has not landed yet).
      - The executed plan's log is unchanged by default; with `--include-terminal`, its `open`, `resolved`, and `deferred` entries migrate with `overrides: ["allow-terminal-oq-migration"]` and `resolution_source: "migration"`, and a staged commit of that log passes `check.meta-log-append` (`agent_workflows/hooks/meta_log_append_gate.py::check`).
      - A second preview plans zero items (`idempotent_noop`, `outcome == "clean"`), and a second apply with the fresh token exits 0 and appends nothing.
    - No test inspects production source text or pins docstrings (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed
- [x] E-05 Run the preview on this repository and record the observed counts in the plan's evidence, without applying (`95cah-bic45` R-07).
  - Depends on: E-04
  - Expected outcome:
    - `aw migrate questions` (preview only) on this repository exits 0, prints observed active and terminal counts by record type and status plus a token, and changes no file (`git status --porcelain` is unchanged before and after).
    - Applying the migration to this repository is not part of this child; it is a separate decision for the maintainer.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tools/migrations/artifact_ids.py` implements the preview-token pattern: `tools/migrations/artifact_ids.py::compute_preview_token` hashes a sorted JSON payload of all preflight inputs, `preview` returns a report with `preview_token`, and `apply_enable` compares tokens with `hmac.compare_digest` and refuses missing or stale tokens. `agent_workflows/cli.py::_run_migrate_artifact_ids` reads only its own `artifact_ids_*` dests, emits via `CommandResult` / `get_renderer(ctx)` / `emit_usage_refusal`, and offers commits via `agent_workflows/cli.py::_offer_records_commit`.
- `agent_workflows/migrations/chain.py::load_tools_migration` imports a `tools/migrations/` module only from a source checkout and raises `ToolsMigrationUnavailableError` from a built wheel, because `pyproject.toml` ships only `packages = ["agent_workflows"]` (and `.aw/system`).
- All metadata-log reads and writes go through `agent_workflows/artifact_meta.py` (spec `45xew-rij49` 4.3); no other module opens `.aw/records/meta/<id>.jsonl` directly. `agent_workflows/artifact_meta.py::query` does not populate `State.open_questions`, so existing `v2` question IDs are read from `agent_workflows/artifact_meta.py::open_question_rows(fmt="v2")` (child `93gim-xeb44`), and log state for the preview token is hashed from `agent_workflows/artifact_meta.py::history`.
- `agent_workflows/open_questions.py` writers (child `95dor-gud91`) accept `overrides`, `migration_import`, `resolution_source`, and `project_context`. Both `agent_workflows/artifact_meta.py::append` and `agent_workflows/hooks/meta_log_append_gate.py::_terminal_append_refusal` require `overrides: ["allow-terminal-oq-migration"]` AND `resolution_source: "migration"` on terminal `oq_resolve` and `oq_defer` appends, and unconditionally refuse `oq_defer` on `blocking: true`.
- `agent_workflows/attention.py::_OQ_SECTION_RE` matches numbered `## <N>. Open questions` and `## Resolved questions` headings; `agent_workflows/ipd_schema.py::parse_carrier_ids` separates valid canonical IDs from malformed tokens; `agent_workflows/check_engine.py::_blocking_escalated_finding_ids` splits `- Finding:` on commas, semicolons, and whitespace; `agent_workflows/plan_readiness.py::has_unresolved_blocking_question` treats missing or unparseable `Blocking:` as `True`.
- `tests/test_usage_refusal_agent_record.py::REQUIRED_LEAVES` includes only leaves with required arguments (`aw migrate questions` has none), and `tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation` runs every non-exempt `command_class="mutation"` leaf live under `--agent` enforcing Section 11.3 `outcome == "preview"` (`applied=False`, `"--apply"` in `next`), schema validity, exit parity, and zero absolute paths in stdout.
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Modules under `tools/migrations/` are not shipped in the wheel (`agent_workflows/migrations/chain.py::load_tools_migration`, `pyproject.toml`). | The engine lives in `agent_workflows/question_migration.py` so an installed `aw` can run it (see OQ-01). |
| F-2 | Spec `95cah-bic45` R-03 and child `95dor-gud91` unconditionally refuse `oq_defer` on `blocking: true`, require `migration_import=True` for historical path/warn exemptions, and require `resolution_source="migration"` on both `oq_resolve` and `oq_defer` for terminal overrides. | E-02 passes `migration_import=True`, sets `resolution_source="migration"` on both `oq_resolve` and `oq_defer`, and migrates blocking `deferred` entries as `oq_open` only with a warning. |
| F-3 | Live corpus inspection shows active specs and hundreds of terminal records have numbered `## <N>. Open questions` headings, multiline bullets, empty resolution text, malformed `Carrier` commentary, or text exceeding `aw.question/v2` field length limits (`subject_and_purpose` > 2000, `defer_trigger` > 400, `owner` > 120, `carrier_declined` > 400, `answer`/`reason` > 4000). | E-01 strips structured metadata bullets from `subject_and_purpose`, parses multiline bullets and numbered headings, filters `Carrier` via `parse_carrier_ids`, and deterministically truncates over-limit fields with a suffix pointing to the untouched Markdown body; E-02 adds empty-`defer_trigger` and `"No reason was given."` fallbacks and pre-validates all items before writing. |
| F-4 | `artifact_meta.query` does not populate `State.open_questions`, and spec `45xew-rij49` 4.3 forbids opening `.aw/records/meta/<id>.jsonl` directly outside `artifact_meta.py`. | E-01 reads existing `v2` QIDs via `artifact_meta.open_question_rows(fmt="v2")` (child `93gim-xeb44`), and E-02 hashes `artifact_meta.history(...)` plus `.md` bytes in `compute_preview_token` using `hmac.compare_digest`. |
| F-5 | `aw migrate questions` has no required arguments and runs read-only preview on bare invocation, so it does not enter `REQUIRED_LEAVES` and runs live in `MUTATION_UNIVERSE` (`tests/test_agent_surface_conformance.py`). | E-03 uses `parents=[common]`, `CommandResult`/`get_renderer`/`emit_usage_refusal`, `_offer_records_commit`, and Section 11.3 `preview`/`ok` outcomes without modifying `tests/test_usage_refusal_agent_record.py` or `tests/conformance_matrix.py`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    S["question_migration.scan: artifact_meta.query + open_question_rows(v2)"] --> PL["open_questions.parse_legacy_open_questions_full + legacy_to_v2"]
    PL --> P["preview: counts, warnings + SHA-256 token over .md & artifact_meta.history (read-only)"]
    P --> T{"--apply with matching token?"}
    T -->|no| R["exit 2, fresh token, no writes"]
    T -->|yes| PV["pre-validate all planned v2 question & resolution payloads"]
    PV -->|invalid| RF["fail closed, zero writes"]
    PV -->|valid| A["apply (migration_import=True)"]
    A --> O["open_questions writers: oq_open (+ oq_resolve / non-blocking oq_defer, resolution_source=migration)"]
    A -->|blocking deferred| KO["oq_open only + kept_open warning"]
    A -->|--include-terminal| OV["overrides: allow-terminal-oq-migration"]
    OV --> O
    O --> L["meta/<id>.jsonl (.md bodies untouched)"]
    KO --> L
    L --> RE["re-run: zero planned items (idempotent)"]
```

1. Write the scanner, multiline legacy parser, and bounded deterministic `legacy_to_v2` mapping (E-01).
2. Write read-only preview, `artifact_meta.history`-bound token, pre-validated apply with `migration_import=True`, and terminal override handling (E-02).
3. Register the CLI leaf with `parents=[common]`, `CommandResult` rendering, `_offer_records_commit`, and `COMMAND_INVENTORY` declaration (E-03).
4. Add the behavioral migration and CLI conformance tests (E-04).
5. Run the read-only preview on this repository and record observed counts (E-05).

## Deferred / out of scope (with reason)

- Applying the migration to this repository is a maintainer decision made after this child ships.
  - Carrier-Declined: spec `95cah-bic45` R-07 makes the migration opt-in; no plan applies it.
- User documentation for `aw migrate questions` (`docs/cli-human-guide.md` and `CHANGELOG.md`) is owned by child `84tic-jej38` (askme alignment, documentation, and whole-Set validation).
  - Carrier: 84tic-jej38

## Scope check

- Over-scope: none. `tests/test_usage_refusal_agent_record.py` and `tests/conformance_matrix.py` are not edited because `aw migrate questions` has no required arguments and runs live in `MUTATION_UNIVERSE`.
- Under-scope: none. Preview, token, pre-validated apply, bounded lossless mapping, `migration_import=True`, terminal handling, override, `--agent`/`--json` conformance, commit scoping, and idempotence from spec `95cah-bic45` R-07 are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py tests/test_cli_dest_shadowing.py tests/test_fields_flag_reach.py tests/test_verbose_flag_reach.py`
- `python3 -m pytest -o addopts="" -q tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_conformance_matrix_structure.py`
- `python3 -m mypy agent_workflows/question_migration.py agent_workflows/open_questions.py agent_workflows/cli.py agent_workflows/command_surface.py`
- `aw migrate questions` on this repository (preview only)
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-07 as written. The spec does not state which package module holds the engine; OQ-01 records that choice. User documentation for `aw migrate questions` in `docs/cli-human-guide.md` and `CHANGELOG.md` is owned by child `84tic-jej38` (askme alignment, documentation, and whole-Set validation).

## Open questions

### OQ-01: Should the engine live in `tools/migrations/` like `artifact_ids.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. `tools/migrations/` holds one-time cutover engines that run only from a source checkout, and `agent_workflows/migrations/chain.py::load_tools_migration` refuses from an installed wheel. Spec `95cah-bic45` D-6 makes this migration an opt-in path for any upgrading repository, which runs the installed `aw`, so the engine must ship inside `agent_workflows/`. RESOLVED 2026-12-06 by evidence: `agent_workflows/migrations/chain.py::load_tools_migration`, `pyproject.toml` `packages = ["agent_workflows"]`, and spec `95cah-bic45` D-6.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-06 (scan, multiline legacy parser, and bounded deterministic mapping). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` output showing passing tests that `scan` discovers all four record types (`ipd`, `spec`, `backlog`, `research`) via `artifact_meta.query` (including a numbered `## 6. Open questions` spec heading and multiline bullets), classifies the executed plan as `terminal`, skips a `qid` already present in `open_question_rows(fmt="v2")`, strips structured bullets from `subject_and_purpose`, filters `Carrier` via `parse_carrier_ids`, deterministically truncates over-limit fields with the Markdown-body suffix, and produces exact R-07 `legacy_to_v2` payloads (including `owner`, `finding_ids`, and `carrier*`) that pass `validate_question_v2`.
  - Observed evidence:
    Ran `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` (`test_scan_and_legacy_to_v2_covers_all_types_bounds_and_warnings` verifies all 4 types via `artifact_meta.query`, numbered `## 6. Open questions`, multiline bullets, terminal classification, skipping existing `v2` QID `OQ-06`, stripping structured bullets, `parse_carrier_ids` filtering with warning, invalid `Carrier-Evidence` omission, deterministic truncation of over-limit fields with `" ... [truncated; full text in Markdown body]"`, ANSI/control stripping, missing `.md` body skip/warning, and `validate_question_v2` pass on every payload):
    ```text
    .....                                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 2.11s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-06 (preview invariance, token, pre-validated apply, `migration_import=True`, idempotence). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` output showing passing tests that: preview leaves every file in the tree byte-identical; apply with no token, a wrong token, a `.md`-stale token, and a log-stale token each exit 2 with a fresh token and write nothing; apply with the fresh token appends `oq_open` plus `oq_resolve` (`resolution_source: "migration"`, handling empty resolution text) and non-blocking `oq_defer` (`resolution_source: "migration"`, handling empty/over-400 `defer_trigger`), keeps a blocking `deferred` entry `open` with a warning, accepts a historical local path via `migration_import=True`, leaves every `.md` body byte-identical, and makes a second preview plan zero items and a second apply exit 0 appending nothing.
  - Observed evidence:
    Ran `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` (`test_preview_invariance_token_staleness_apply_and_idempotence` and `test_prevalidation_fails_closed_with_zero_writes` verify byte-identical preview tree hashing, exit 2 with fresh token and zero writes on missing/wrong/`.md`-stale/log-stale tokens, fail-closed exit 1 with zero writes on pre-validation error, `oq_open`/`oq_resolve`/`oq_defer` with `resolution_source: "migration"` and empty/over-400 fallbacks and truncations, blocking `deferred` kept `open`, `migration_import=True` accepting `/opt/legacy-ci/builds/run-42.log`, byte-identical `.md` bodies, and idempotent second preview and apply):
    ```text
    .....                                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 2.11s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-06 (CLI, `--agent`/`--json` conformance, commit scoping, and terminal handling). Paste the actual output of both whole-CLI Required tests pytest commands (`tests/test_migrate_questions.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_command_surface_declarations.py`, `tests/test_completion.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_fields_flag_reach.py`, `tests/test_verbose_flag_reach.py`, `tests/test_agent_surface_conformance.py`, `tests/test_exit_contract_conformance.py`, `tests/test_conformance_matrix_structure.py`) with their `N passed` lines, confirming: `aw migrate questions` prints counts and the next command (with schema-valid `aw.agent/v1` preview/apply/refusal records and zero absolute paths in stdout); group-level `aw migrate --apply questions` previews only; non-project directory exits 2 (`cannot-run`); `--apply` without `--commit` leaves logs uncommitted while `--apply --commit` commits ONLY the changed metadata logs; the executed plan's log is unchanged without `--include-terminal`; and with `--include-terminal` its `open`/`resolved`/`deferred` events carry `allow-terminal-oq-migration` and `resolution_source: "migration"` and a staged commit passes `check.meta-log-append`. Paste `aw migrate questions --help`.
  - Observed evidence:
    1) `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py tests/test_cli_dest_shadowing.py tests/test_fields_flag_reach.py tests/test_verbose_flag_reach.py`:
    ```text
    ........................................................................ [ 26%]
    ........................................................................ [ 53%]
    ........................................................................ [ 80%]
    ...................................................                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    267 passed in 18.12s
    ```
    2) `python3 -m pytest -o addopts="" -q tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_conformance_matrix_structure.py`:
    ```text
    ........................................................................ [ 46%]
    ........................................................................ [ 92%]
    ............                                                             [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    156 passed in 21.56s
    ```
    3) `aw migrate questions --help`:
    ```text
    usage: agent-workflows migrate questions [-h] [--no-color | --color]
                                             [--no-interactive | --interactive]
                                             [--no-bell | --bell]
                                             [--title-style {short,medium,long,none}]
                                             [--agent] [--json] [--fields FIELDS]
                                             [--verbose] [--preview | --apply]
                                             [--preview-token TOKEN]
                                             [--include-terminal] [--commit |
                                             --no-commit]

    Opt-in migration copying legacy Markdown Open questions entries into
    structured aw.question/v2 metadata-log events (oq_open, oq_resolve, oq_defer).
    Previews by default with counts and a state-bound --preview-token; pass
    --apply --preview-token <token> to write metadata logs without editing
    Markdown bodies. Leaves terminal artifacts untouched unless --include-terminal
    is passed.

    options:
      -h, --help            show this help message and exit
      --no-color            Disable ANSI color (also honored via NO_COLOR).
      --color               Force ANSI color on even when stdout is not a terminal
                            (beats NO_COLOR).
      --no-interactive      Disable interactive prompting (declining confirmations
                            and taking non-interactive defaults).
      --interactive         Force interactive prompting on even when streams are
                            non-interactive.
      --no-bell             Disable terminal bell alerts on attention-worthy
                            events.
      --bell                Force terminal bell alerts on (overrides config
                            bell=false).
      --title-style {short,medium,long,none}
                            Runner window title style outside Zellij: short ('▶
                            aw'), medium ('▶ aw <repo>', default), long ('▶ aw
                            <host> run <repo>'), or none (disable tab and window
                            title updates).
      --agent               Machine-readable output (aw.agent/v1 JSONL).
      --json                Emit full structured JSON representation.
      --fields FIELDS       Comma-separated field projection for --agent output
                            (envelope fields are preserved).
      --verbose             Include full nested diagnostics, change details, and
                            evidence dictionaries.
      --preview, --dry-run  Scan legacy Open questions sections read-only and
                            print counts plus a state-bound --preview-token
                            (default).
      --apply               Append migrated aw.question/v2 events to metadata logs
                            without editing Markdown bodies (requires --preview-
                            token).
      --preview-token TOKEN
                            State-bound preview token returned by a prior preview
                            run; required with --apply.
      --include-terminal    Also migrate legacy Open questions on terminal
                            artifacts using allow-terminal-oq-migration.
      --commit              Commit the change this command made (path-scoped, no
                            push); required to commit non-interactively.
      --no-commit           Do NOT offer to commit the change this command made.
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-06 (`aw oq check` on migrated records). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` output showing a passing test that every migrated log in the seeded repository (including active and `--include-terminal` records) passes `aw oq check` (when child `15dat-bor18` has landed) or direct `open_questions.load_question_record` + `question_schema.validate_question_v2` / `validate_resolution_v2` validation (when `15dat-bor18` has not yet landed).
  - Observed evidence:
    Child `15dat-bor18` (`aw oq`) has landed; both `test_preview_invariance_token_staleness_apply_and_idempotence` and `test_include_terminal_override_meta_log_append_gate_and_scoped_commit` run `aw oq check` (exit 0) AND direct `open_questions.load_question_record` + `question_schema.validate_question_v2` / `validate_resolution_v2` checks across every migrated active and `--include-terminal` record:
    ```text
    .....                                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 2.11s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-06 (preview on this repository and full child validation). Paste the actual `aw migrate questions` output on this repository with its observed counts and token, and `git status --porcelain` output captured before and after showing no change. Also paste `python3 -m mypy agent_workflows/question_migration.py agent_workflows/open_questions.py agent_workflows/cli.py agent_workflows/command_surface.py` exiting 0 and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
    1) Read-only preview on this repository with `git status --porcelain` before and after:
    ```text
    === BEFORE ===
     M agent_workflows/cli.py
     M agent_workflows/command_surface.py
     M agent_workflows/open_questions.py
    ?? agent_workflows/question_migration.py
    ?? tests/test_migrate_questions.py
    === PREVIEW ===
    AW migrate questions
    ! PREVIEW  Preview: 25 legacy open question(s) across 12 artifact(s) ready to migrate; discovered (active=25, terminal=3193); planned (ipd=6, spec=19, backlog=0, research=0; open=5, resolved=17, deferred=3). Legacy Markdown bodies are not edited or deleted.

    Findings:
      Issue: migrate.questions.warning [WARNING]
      - .aw/records/meta
        1. 10naf-vim64.jsonl [WARNING]
        2. 50wuq-buw14.jsonl [WARNING]
        3. 62zek-fof27.jsonl [WARNING]
        Fix: Run with --json or --verbose for full warning text; Markdown bodies remain untouched.


    Would change:
      modify  .aw/records/meta (append 25 migrated open question(s) across 12 metadata log(s) without editing Markdown bodies)

    Evidence
      active  25   terminal  3193   planned  25   planned_artifacts  12   terminal_skipped  3193   already_v2  0   kept_open  0
      ipd  6   spec  19   backlog  0   research  0
      open  5   resolved  17   deferred  3
      preview_token  7848ce021c089f508b91680ca28ebf46a87a975849c02d2259ec0f12686b599f   include_terminal  False   zero_body_edits  True

    Next  aw migrate questions --apply --preview-token 7848ce021c089f508b91680ca28ebf46a87a975849c02d2259ec0f12686b599f
    Agent output: --agent
    === AFTER ===
     M agent_workflows/cli.py
     M agent_workflows/command_surface.py
     M agent_workflows/open_questions.py
    ?? agent_workflows/question_migration.py
    ?? tests/test_migrate_questions.py
    ```
    2) `python3 -m mypy agent_workflows/question_migration.py agent_workflows/open_questions.py agent_workflows/cli.py agent_workflows/command_surface.py`:
    ```text
    Success: no issues found in 4 source files
    ```
    3) Core-tier test suite (`aw suite`, running `python3 -m pytest` with 6 workers):
    ```text
    3891 passed, 1 skipped, 11 warnings in 81.17s (0:01:21)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after children `93gim-xeb44` (SQLite `open_questions` table and `parse_legacy_open_questions`) and `95dor-gud91` (metadata-log `oq_*` events, terminal refusal, and `open_questions.py` library) reach `executed` (`item_dependencies: executed:93gim-xeb44, executed:95dor-gud91`). Scope fence (declared in `.aw/records/meta/84qum-vin29.jsonl`): `agent_workflows/question_migration.py`, `agent_workflows/open_questions.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/test_migrate_questions.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path, such as `agent_workflows/completion.py` if auto-discovery suffices, with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 84qum-vin29 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 84qum-vin29 --actor <agent/model> --message <summary> --apply` after every validation item passes.

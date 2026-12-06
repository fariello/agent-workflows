---
id: 84qum-vin29
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/84qum-vin29.jsonl; use `aw show 84qum-vin29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add the aw migrate questions opt-in migration

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add `aw migrate questions` (spec `95cah-bic45` R-07), an opt-in command that copies legacy Markdown `## Open questions` entries into structured `oq_*` events in each artifact's metadata log (`.aw/records/meta/<artifact-id>.jsonl`). It follows the safety pattern of `aw migrate artifact-ids`: a bare run only previews, printing counts and a state-bound `--preview-token` (a hash of the exact state the preview saw), and `--apply` writes only when given a token that still matches. It never edits or deletes the Markdown bodies, it leaves terminal artifacts alone unless `--include-terminal` is passed, and a second run does nothing.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migration engine

- [ ] E-01 Create `agent_workflows/question_migration.py` with `scan(repo, *, include_terminal=False)` and the deterministic legacy-to-v2 mapping `legacy_to_v2(entry, *, artifact_id, set_id)` (`95cah-bic45` R-07).
  - Depends on: none
  - Expected outcome:
    - `scan` walks every plan, spec, backlog item, and research record through the existing record discovery in `artifact_meta` (no new directory walk), parses each `## Open questions` section with a new `open_questions.parse_legacy_open_questions_full(text)` beside `open_questions.parse_legacy_open_questions` (child `93gim-xeb44`), sharing its section and heading rules and also returning the raw heading, body text, `Finding`, `Carrier`, `Carrier-Evidence`, `Carrier-Declined`, and rationale, and returns one planned item per legacy entry whose `qid` has no `v2` event yet.
    - Each item is classified `active` or `terminal` with `artifact_meta.terminal_statuses_for(record_type)` (child `95dor-gud91`). Terminal items are reported but not planned unless `include_terminal` is true.
    - `legacy_to_v2` returns the exact mapping of spec `95cah-bic45` R-07: `question_kind: "free_text"`, `options: []`, `evidence: []`, the two fixed `evidence_none_reason` and `recommendation_absence_reason` texts, `recommendation: null`, `recommendation_strength: "none"`, `subject_and_purpose` holding the heading text and the body text, and `blocking`, `owner`, `finding_ids`, `carrier`, `carrier_evidence`, and `carrier_declined` copied verbatim. A missing `Blocking:` maps to `true`, matching `plan_readiness._open_question_blocks`. Every payload passes `question_schema.validate_question_v2(scope="artifact")`.
  - Execution state: pending
- [ ] E-02 Add `preview(repo, *, include_terminal=False)`, `compute_preview_token(...)`, and `apply(repo, *, preview_token, include_terminal=False)` to `agent_workflows/question_migration.py` (`95cah-bic45` R-07).
  - Depends on: E-01
  - Expected outcome:
    - `preview` reads only and returns counts by record type and by `active`/`terminal`, the number of `open`, `resolved`, and `deferred` entries, and a token. The token is the SHA-256 of a sorted JSON payload (`v`, `include_terminal`, and for each planned item its artifact id, `qid`, the SHA-256 of the artifact `.md`, and the SHA-256 of its metadata log), computed like `artifact_ids.compute_preview_token`.
    - `apply` recomputes the token and refuses with exit 2 and the fresh token when it differs or is missing, writing nothing. With a matching token it appends, per item and through `open_questions` writers only, an `oq_open`, then an `oq_resolve` (`answer` and `reason` set to the recorded resolution text verbatim, `resolved_by: "evidence"`, `resolution_source: "migration"`; when the recorded text is empty, `answer` and `reason` are `"Migrated from legacy Markdown Open questions section; no resolution text was recorded."`, because `question_schema.validate_resolution_v2` refuses an empty evidence reason) for a `resolved` entry, or an `oq_defer` (`defer_trigger` set to the recorded deferral rationale) for a `deferred` entry. A `deferred` entry that is blocking is migrated as `oq_open` plus `oq_defer` only if the writer accepts it; otherwise it stays `open` and is reported.
    - With `include_terminal`, each appended event carries `overrides: ["allow-terminal-oq-migration"]`, which `artifact_meta.append` and `check.meta-log-append` accept (child `95dor-gud91`).
    - No `.md` file is opened for writing. A second `preview` after `apply` plans zero items, and `apply` with its token is a no-op that exits 0.
  - Execution state: pending

### Task group 2: CLI

- [ ] E-03 Register `aw migrate questions` in `agent_workflows/cli.py` and declare it in `command_surface.COMMAND_INVENTORY` (`95cah-bic45` R-07).
  - Depends on: E-02
  - Expected outcome:
    - The leaf takes `--preview`/`--dry-run` (default), `--apply`, `--preview-token TOKEN`, `--include-terminal`, the shared `--agent`/`--json` flags, and `cli._add_commit_flags`. Its `dest` names are prefixed `questions_` so a group-level `aw migrate --apply` cannot enable it, the same rule `cli._run_migrate_artifact_ids` follows.
    - A handler `cli._run_migrate_questions` prints the preview table and the exact `aw migrate questions --apply --preview-token <token>` command to run next (with `--include-terminal` when it was passed), and on apply prints the number of events appended per op. `--commit` commits only the changed metadata logs through `git_commit_helper.offer_commit`.
    - `cli._DESCRIPTIONS` has a `"migrate questions"` entry; the `CommandDeclaration` copies `migrate artifact-ids` (`command_class="mutation"`, `human_recipe="preview"`, `mutation_gate="confirmation"`, `exit_contract=(0, 1, 2)`).
    - `tests/test_usage_refusal_agent_record.py` (the `REQUIRED_LEAVES` count, with a comment naming this plan) and `tests/conformance_matrix.py` are updated, coordinating the count with child `15dat-bor18` if both land.
  - Execution state: pending
- [ ] E-04 Add behavioral tests in `tests/test_migrate_questions.py` (`95cah-bic45` R-07).
  - Depends on: E-03
  - Expected outcome:
    - A seeded temporary repository holds an active plan with `open`, `resolved`, and `deferred` legacy questions (one with `Finding:` and `Carrier:`), an active spec and backlog item with one question each, and an executed plan with one question.
    - Tests drive the CLI and assert: preview leaves every file byte-identical (hash the tree before and after); apply without a token, with a wrong token, and with a token made stale by editing one `.md` each exit 2 and write nothing; apply with the fresh token appends the expected events with the exact mapped fields; every `.md` body is byte-identical afterwards; `aw oq check` (child `15dat-bor18`, or `question_schema` directly if that child has not landed) passes on every migrated log; the executed plan's log is unchanged; `--include-terminal` migrates it with the override and a staged commit of that log passes `check.meta-log-append`; a second preview plans zero items and a second apply exits 0 and appends nothing.
  - Execution state: pending
- [ ] E-05 Run the preview on this repository and record the counts in the plan's evidence, without applying (`95cah-bic45` R-07).
  - Depends on: E-04
  - Expected outcome:
    - `aw migrate questions` on this repository exits 0, prints counts and a token, and changes no file (`git status --porcelain` is unchanged).
    - Applying the migration to this repository is not part of this child; it is a separate decision for the maintainer.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tools/migrations/artifact_ids.py` implements the preview-token pattern: `compute_preview_token` hashes a sorted JSON payload of all preflight inputs, `preview` returns a report with `preview_token`, and `apply_enable` refuses a missing or stale token. `cli._run_migrate_artifact_ids` renders it and reads only its own `artifact_ids_*` dests.
- `agent_workflows/migrations/chain.py::load_tools_migration` imports a `tools/migrations/` module only from a source checkout and raises `ToolsMigrationUnavailableError` from a built wheel, because `pyproject.toml` ships only `agent_workflows` (and `.aw/system`).
- Writes to metadata logs go only through `artifact_meta.append` (spec `45xew-rij49` 4.3); the `open_questions` writers of child `95dor-gud91` wrap it.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Modules under `tools/migrations/` are not shipped in the wheel. | The engine lives in `agent_workflows/question_migration.py` so an installed `aw` can run it (see OQ-01). |
| F-2 | Spec `95cah-bic45` R-07 requires the deferral rationale as `defer_trigger`, but the writer refuses to defer a blocking question. | E-02 keeps such an entry `open` and reports it rather than forcing an invalid event. |
| F-3 | The token must change when any input changes. | It hashes each planned artifact's `.md` and log, so a stale preview is refused. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    S["question_migration.scan"] --> P["preview: counts + token (read-only)"]
    P --> T{"--apply with matching token?"}
    T -->|no| R["exit 2, fresh token, no writes"]
    T -->|yes| A["apply"]
    A --> O["open_questions writers: oq_open (+ oq_resolve / oq_defer)"]
    O --> L["meta/<id>.jsonl (md bodies untouched)"]
    A -->|--include-terminal| OV["overrides: allow-terminal-oq-migration"]
    OV --> O
    L --> RE["re-run: zero planned items (idempotent)"]
```

1. Write the scanner and mapping (E-01).
2. Write preview, token, and apply (E-02).
3. Register the CLI leaf (E-03).
4. Add the migration tests (E-04).
5. Run the preview on this repository (E-05).

## Deferred / out of scope (with reason)

- Applying the migration to this repository is a maintainer decision made after this child ships.
  - Carrier-Declined: spec `95cah-bic45` R-07 makes the migration opt-in; no plan applies it.

## Scope check

- Over-scope: none.
- Under-scope: none. Preview, token, apply, mapping, terminal handling, override, and idempotence from spec `95cah-bic45` R-07 are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py tests/test_usage_refusal_agent_record.py tests/test_conformance_matrix_structure.py tests/test_completion.py`
- `python3 -m mypy agent_workflows/question_migration.py agent_workflows/cli.py`
- `aw migrate questions` on this repository (preview only)
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-07 as written. The spec does not say where the engine module lives; OQ-01 records that choice.

## Open questions

### OQ-01: Should the engine live in `tools/migrations/` like `artifact_ids.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. `tools/migrations/` holds one-time cutover engines that run only from a source checkout, and `chain.load_tools_migration` refuses from an installed wheel. Spec `95cah-bic45` D-6 makes this migration an opt-in path for any upgrading repository, which runs the installed `aw`, so the engine must ship inside `agent_workflows/`. RESOLVED 2026-12-06 by evidence: `agent_workflows/migrations/chain.py::load_tools_migration`, `pyproject.toml` `packages = ["agent_workflows"]`, and spec `95cah-bic45` D-6.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-06 (scan and lossless mapping). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` output showing passing tests that `scan` finds every legacy entry in the seeded repository, classifies the executed plan as `terminal`, skips a `qid` already present as `v2`, and that `legacy_to_v2` produces the exact R-07 field values (including `owner`, `finding_ids`, and `carrier*` copied verbatim) and passes `validate_question_v2`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-06 (preview invariance, token, apply, idempotence). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` output showing passing tests that preview leaves the tree byte-identical; that apply with no token, a wrong token, and a stale token each exit 2 and write nothing; that apply with the fresh token appends `oq_open` plus `oq_resolve` (`resolution_source: "migration"`) or `oq_defer` with the exact mapped fields; that every `.md` body is byte-identical afterwards; and that a second preview plans zero items and a second apply appends nothing.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-06 (CLI and terminal handling). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py tests/test_usage_refusal_agent_record.py tests/test_conformance_matrix_structure.py tests/test_completion.py` output showing passing tests that `aw migrate questions` prints the counts and the next command, that a group-level `aw migrate --apply` does not apply it, that the executed plan's log is unchanged without `--include-terminal`, and that with `--include-terminal` its events carry `allow-terminal-oq-migration` and a staged commit passes `check.meta-log-append`. Paste `aw migrate questions --help`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-06 (`aw oq check` on migrated records). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_migrate_questions.py` output showing a passing test that every migrated log in the seeded repository passes `aw oq check` (or `question_schema` validation when `aw oq` is not yet present), naming the test.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-06 (preview on this repository). Paste the actual `aw migrate questions` output on this repository with its counts and token, and `git status --porcelain` output captured before and after showing no change. Also paste the Required tests pytest output with its `N passed` line naming the engine (E-01, E-02), CLI (E-03), and migration (E-04) tests, `python3 -m mypy agent_workflows/question_migration.py agent_workflows/cli.py` exiting 0, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after children `95dor-gud91` and `93gim-xeb44` reach `executed` (`item_dependencies: executed:95dor-gud91, executed:93gim-xeb44`). Scope fence (declared in `.aw/records/meta/84qum-vin29.jsonl`): `agent_workflows/question_migration.py`, `agent_workflows/open_questions.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/test_migrate_questions.py`, `tests/test_usage_refusal_agent_record.py`, `tests/conformance_matrix.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 84qum-vin29 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 84qum-vin29 --actor <agent/model> --message <summary> --apply` after every validation item passes.

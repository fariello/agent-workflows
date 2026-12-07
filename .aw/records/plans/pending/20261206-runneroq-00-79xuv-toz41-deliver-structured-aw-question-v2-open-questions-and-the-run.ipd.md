---
id: 79xuv-toz41
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/79xuv-toz41.jsonl; use `aw show 79xuv-toz41`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deliver structured aw.question/v2 open questions and the runner question box

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate Set `runneroq`, which implements specification `95cah-bic45` ("Standardized structured open questions and runner prompt format", status `implementing`). The specification replaces free-form Markdown `## Open questions` entries and the run inbox's `aw.question/v1` records with one structured open-question (OQ) schema, `aw.question/v2`, stored as events in each artifact's metadata log, indexed in the local SQLite cache, shown to humans in one bordered box, managed with a new `aw oq` command-line interface (CLI) group, read by every gate and runner, and optionally migrated from legacy Markdown. This orchestrator implementation plan document (IPD) holds no implementation work: ten child plans deliver it in dependency order, and this plan only confirms each child reached `executed`. The Set also delivers the schema, naive-user context, box, timeout-notice, and free-text-hint parts of backlog items `14maq-vav20` and `41den-soc33`; their clarification re-ask loop stays with `14maq-vav20`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Foundations

- [x] E-01 CONFIRM 26mew-ziv99 REACHED executed
  - Depends on: none
  - Expected outcome: Child `26mew-ziv99` adds the `aw.question/v2` validator, the v1 normalizer, and the v2 fingerprint in `agent_workflows/question_schema.py` (`95cah-bic45` R-02), so every later child validates questions in one place.
  - Execution state: performed
- [x] E-02 CONFIRM 41vow-paz55 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `41vow-paz55` makes runner workers emit and the run inbox read `aw.question/v2`, keeping read compatibility for `aw.question/v1` run directories (`95cah-bic45` R-02).
  - Execution state: performed
- [x] E-03 CONFIRM 95dor-gud91 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `95dor-gud91` registers the `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` events in artifact metadata logs, refuses them on terminal artifacts in the writer and in `check.meta-log-append`, and adds the `open_questions.py` library (`95cah-bic45` R-03).
  - Execution state: performed
- [x] E-04 CONFIRM 93gim-xeb44 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `93gim-xeb44` adds the rebuildable `open_questions` table to `.aw/state/index.db` for `v2` and `legacy` questions, with counts that match `body_metrics` and `aw attention` (`95cah-bic45` R-04).
  - Execution state: performed

### Task group 2: Surfaces

- [x] E-05 CONFIRM 41yev-hew25 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `41yev-hew25` adds `question_render.render_question_box` and routes the drain, preflight, `aw runs answer`, and `answers.md` paths through it, with one timeout notice per timed-out prompt (`95cah-bic45` R-05).
  - Execution state: performed
- [x] E-06 CONFIRM 15dat-bor18 REACHED executed
  - Depends on: E-03, E-04, E-05
  - Expected outcome: Child `15dat-bor18` adds the seven `aw oq` leaves in human, `--json`, and `--agent` modes (`95cah-bic45` R-06).
  - Execution state: performed
- [x] E-07 CONFIRM 20zur-yer96 REACHED executed
  - Depends on: E-04
  - Expected outcome: Child `20zur-yer96` moves `aw ipd lint`, `aw specs check`, the approval gate, the finding-escalation gate, the carrier gate, and `--stale-findings` onto one adapter that reads `v2` and `legacy` questions (`95cah-bic45` R-06).
  - Execution state: performed
- [x] E-08 CONFIRM 38mas-yip75 REACHED executed
  - Depends on: E-03, E-04, E-05
  - Expected outcome: Child `38mas-yip75` makes runner preflight collect `v2` questions, show them in the box, and record answers as `oq_resolve` on every host that shares `run_queue_core` (`95cah-bic45` R-06).
  - Execution state: performed
- [x] E-09 CONFIRM 84qum-vin29 REACHED executed
  - Depends on: E-03, E-04
  - Expected outcome: Child `84qum-vin29` adds the opt-in, preview-token-gated `aw migrate questions` (`95cah-bic45` R-07).
  - Execution state: performed
- [x] E-10 CONFIRM 84tic-jej38 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04, E-05, E-06, E-07, E-08, E-09
  - Expected outcome: Child `84tic-jej38` aligns `.aw/system/workflows/askme/askme.md` with the shipped tools while keeping its writing rules (`95cah-bic45` R-01, R-08), documents `aw oq` and `aw migrate questions`, and runs the whole-Set validation.
  - Execution state: performed

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `26mew-ziv99` | `20261206-runneroq-01-26mew-ziv99-define-the-aw-question-v2-schema-validator-and-fingerprint.ipd.md` | `aw.question/v2` validator, normalizer, fingerprint (`95cah-bic45` R-02, AC-01). | none |
| 02 | `41vow-paz55` | `20261206-runneroq-02-41vow-paz55-emit-and-read-aw-question-v2-in-the-runner-question-inbox.ipd.md` | Run inbox and worker contract on `v2` (`95cah-bic45` R-02, AC-01). | 01 |
| 03 | `95dor-gud91` | `20261206-runneroq-03-95dor-gud91-store-open-questions-as-oq-events-in-artifact-metadata-logs.ipd.md` | `oq_*` events, terminal refusal, `open_questions.py` (`95cah-bic45` R-03, AC-02). | 01 |
| 04 | `93gim-xeb44` | `20261206-runneroq-04-93gim-xeb44-index-open-questions-in-the-sqlite-open-questions-table.ipd.md` | SQLite `open_questions` table (`95cah-bic45` R-04, AC-03). | 03 |
| 05 | `41yev-hew25` | `20261206-runneroq-05-41yev-hew25-render-runner-questions-in-the-shared-question-box.ipd.md` | Shared box renderer on every runner display path (`95cah-bic45` R-05, AC-04). | 02 |
| 06 | `15dat-bor18` | `20261206-runneroq-06-15dat-bor18-add-the-aw-oq-command-group.ipd.md` | `aw oq` command group (`95cah-bic45` R-06, AC-05). | 03, 04, 05 |
| 07 | `20zur-yer96` | `20261206-runneroq-07-20zur-yer96-read-unified-open-questions-in-lint-approval-and-carrier-gat.ipd.md` | Gates read unified questions (`95cah-bic45` R-06, AC-05). | 04 |
| 08 | `38mas-yip75` | `20261206-runneroq-08-38mas-yip75-collect-and-resolve-v2-open-questions-in-runner-preflight.ipd.md` | Runner preflight on `v2` (`95cah-bic45` R-06, AC-05). | 03, 04, 05 |
| 09 | `84qum-vin29` | `20261206-runneroq-09-84qum-vin29-add-the-aw-migrate-questions-opt-in-migration.ipd.md` | `aw migrate questions` (`95cah-bic45` R-07, AC-06). | 03, 04 |
| 10 | `84tic-jej38` | `20261206-runneroq-10-84tic-jej38-align-askme-and-documentation-and-run-whole-set-validation.ipd.md` | askme alignment, docs, whole-Set validation (`95cah-bic45` R-01, R-08, AC-07). | 01 to 09 |

Each dependency is recorded as an `executed:<id6>` edge in the child's `item_dependencies`. No child depends on the spec's status, because spec `95cah-bic45` remains at `implementing` while the Set runs and moves to `implemented` only after Set completion.

```mermaid
flowchart LR
    C1["01 26mew-ziv99 schema"] --> C2["02 41vow-paz55 run inbox v2"]
    C1 --> C3["03 95dor-gud91 oq_* events"]
    C3 --> C4["04 93gim-xeb44 SQLite table"]
    C2 --> C5["05 41yev-hew25 box renderer"]
    C3 --> C6["06 15dat-bor18 aw oq"]
    C4 --> C6
    C5 --> C6
    C4 --> C7["07 20zur-yer96 gates"]
    C3 --> C8["08 38mas-yip75 preflight"]
    C4 --> C8
    C5 --> C8
    C3 --> C9["09 84qum-vin29 migration"]
    C4 --> C9
    C6 --> C10["10 84tic-jej38 askme, docs, Set validation"]
    C7 --> C10
    C8 --> C10
    C9 --> C10
```

## Completion criteria (the whole Set is done only when)

- The `aw.question/v2` validator accepts and rejects payloads as spec `95cah-bic45` AC-01 states, for artifact, worker, and run scopes. Owner: `26mew-ziv99`
- Runner workers emit and the run inbox reads `aw.question/v2`, and old `aw.question/v1` run directories still load (`95cah-bic45` AC-01). Owner: `41vow-paz55`
- `oq_*` events are append-only in metadata logs for plans, specs, backlog items, and research records, and are refused on terminal artifacts (`95cah-bic45` AC-02). Owner: `95dor-gud91`
- The `open_questions` table holds `v2` and `legacy` rows that match `body_metrics` and `aw attention`, with no extra reads on a warm sync (`95cah-bic45` AC-03). Owner: `93gim-xeb44`
- Every runner question display uses the shared box and fallback rules (`95cah-bic45` AC-04). Owner: `41yev-hew25`
- All seven `aw oq` leaves work in human, `--json`, and `--agent` modes (`95cah-bic45` AC-05). Owner: `15dat-bor18`
- Lint, approval, escalation, carrier, and stale-finding gates read `v2` and `legacy` questions (`95cah-bic45` AC-05). Owner: `20zur-yer96`
- Runner preflight collects, shows, and resolves `v2` questions on every shipped host (`95cah-bic45` AC-05). Owner: `38mas-yip75`
- `aw migrate questions` previews, applies only with a matching token, preserves terminal artifacts by default, and is idempotent (`95cah-bic45` AC-06). Owner: `84qum-vin29`
- `askme.md` keeps every R-01 and R-08 rule and points at `aw oq`, and the thorough tier passes on the combined result (`95cah-bic45` AC-07). Owner: `84tic-jej38`

## Cross-IPD validation

- The `agent_workflows/question_schema.py` validator from `26mew-ziv99` is the only validator the run inbox uses; no second copy of the schema rules exists in `agent_workflows/runner_shared.py` or `agent_workflows/question_inbox.py`. Owner: `41vow-paz55`
- `agent_workflows/artifact_meta.py::validate_event` validates `oq_*` payloads through `agent_workflows/question_schema.py` from `26mew-ziv99`. Owner: `95dor-gud91`
- The `open_questions` table is filled from `projection_data["open_questions"]` emitted during `agent_workflows/artifact_meta.py::replay` (keeping `State.open_questions` from `95dor-gud91` prose-free so `rev_log_states.state_json` stays compact). Owner: `93gim-xeb44`
- The box renderer reads the `v2` dict produced by `agent_workflows/question_inbox.py::read_question_v2` from `41vow-paz55`. Owner: `41yev-hew25`
- `aw oq list` reads `agent_workflows/artifact_meta.py::open_question_rows` from `93gim-xeb44`, and `aw oq show` uses `agent_workflows/question_render.py::render_question_box` from `41yev-hew25`. Owner: `15dat-bor18`
- The gate adapter applies the same `v2`-over-`legacy` rule as the `open_questions` table from `93gim-xeb44`. Owner: `20zur-yer96`
- Preflight answers are written with `agent_workflows/open_questions.py::resolve_question` from `95dor-gud91` and shown with `agent_workflows/question_render.py::render_question_box` from `41yev-hew25`. Owner: `38mas-yip75`
- Migrated events read existing `v2` question identifiers from `agent_workflows/artifact_meta.py::open_question_rows(fmt="v2")` (`93gim-xeb44`) and pass `migration_import=True`, the writer's terminal rule, `overrides: ["allow-terminal-oq-migration"]`, and `resolution_source: "migration"` from `95dor-gud91`. Owner: `84qum-vin29`
- The whole Set passes `make test-all` (or `aw suite --thorough`), `python3 -m mypy agent_workflows`, `aw check`, `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, `aw attention --format json`, read-only `aw migrate questions`, `aw sanitize --agent`, and non-vacuous `agent_workflows/production_checks.py::_compute_spec_trace_coverage` / `spec_uncited_trace_ids` together. Owner: `84tic-jej38`

## Deferred / out of scope (with reason)

- Treating a clarification request typed at a runner prompt as a re-ask (spec `95cah-bic45` R-05 requires only the hint; the re-ask loop is tracked by open backlog `14maq-vav20`).
  - Carrier: 14maq-vav20
- Applying `aw migrate questions` to this repository.
  - Carrier-Declined: spec `95cah-bic45` R-07 makes the migration opt-in; no plan applies it.

## Scope check

- Over-scope: none. This orchestrator owns no implementation work.
- Under-scope: none. Every requirement `95cah-bic45` R-01 to R-08 and every acceptance criterion AC-01 to AC-07 is owned by a child row above.

## Required tests / validation

- This plan runs no tests. The whole-Set suite (`make test-all`), `aw check`, `aw check meta`, `aw oq check`, and the spec trace check run in child `84tic-jej38`. Owner: `84tic-jej38`

## Open questions

### OQ-01: Are all Set obligations assigned to children?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Each completion criterion, cross-IPD check, and required test names its owning child, and this plan's checklist holds only `CONFIRM <child> REACHED executed` rows. RESOLVED 2026-12-06 by evidence: the `## Child IPDs, sequence, and dependencies` table and the Owner tags above.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-01. Paste `aw show 26mew-ziv99` (or `aw ipd board --set runneroq`) confirming child `26mew-ziv99` reached `executed` under `.aw/records/plans/executed/` with its validator test evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-01-26mew-ziv99-define-the-aw-question-v2-schema-validator-and-fingerprint.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-01. Paste `aw show 41vow-paz55` (or `aw ipd board --set runneroq`) confirming child `41vow-paz55` reached `executed` under `.aw/records/plans/executed/` with its run-inbox v2 and v1-compatibility evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-02-41vow-paz55-emit-and-read-aw-question-v2-in-the-runner-question-inbox.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-02. Paste `aw show 95dor-gud91` (or `aw ipd board --set runneroq`) confirming child `95dor-gud91` reached `executed` under `.aw/records/plans/executed/` with its event, terminal-refusal, and `aw check meta` evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-03-95dor-gud91-store-open-questions-as-oq-events-in-artifact-metadata-logs.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-03. Paste `aw show 93gim-xeb44` (or `aw ipd board --set runneroq`) confirming child `93gim-xeb44` reached `executed` under `.aw/records/plans/executed/` with its table, parity, and warm-sync evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-04-93gim-xeb44-index-open-questions-in-the-sqlite-open-questions-table.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-04. Paste `aw show 41yev-hew25` (or `aw ipd board --set runneroq`) confirming child `41yev-hew25` reached `executed` under `.aw/records/plans/executed/` with its renderer and display-path evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-05-41yev-hew25-render-runner-questions-in-the-shared-question-box.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-06 validates E-06
  - Required evidence: Covers `95cah-bic45` AC-05. Paste `aw show 15dat-bor18` (or `aw ipd board --set runneroq`) confirming child `15dat-bor18` reached `executed` under `.aw/records/plans/executed/` with its `aw oq` CLI evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-06-15dat-bor18-add-the-aw-oq-command-group.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-07 validates E-07
  - Required evidence: Covers `95cah-bic45` AC-05. Paste `aw show 20zur-yer96` (or `aw ipd board --set runneroq`) confirming child `20zur-yer96` reached `executed` under `.aw/records/plans/executed/` with its gate evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-07-20zur-yer96-read-unified-open-questions-in-lint-approval-and-carrier-gat.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-08 validates E-08
  - Required evidence: Covers `95cah-bic45` AC-05. Paste `aw show 38mas-yip75` (or `aw ipd board --set runneroq`) confirming child `38mas-yip75` reached `executed` under `.aw/records/plans/executed/` with its preflight and per-host evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-08-38mas-yip75-collect-and-resolve-v2-open-questions-in-runner-preflight.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-09 validates E-09
  - Required evidence: Covers `95cah-bic45` AC-06. Paste `aw show 84qum-vin29` (or `aw ipd board --set runneroq`) confirming child `84qum-vin29` reached `executed` under `.aw/records/plans/executed/` with its migration evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq`: `.aw/records/plans/executed/20261206-runneroq-09-84qum-vin29-add-the-aw-migrate-questions-opt-in-migration.ipd.md` (`status: executed`).
  - Result: pass
- [x] V-10 validates E-10
  - Required evidence: Covers `95cah-bic45` AC-07. Paste `aw show 84tic-jej38` (or `aw ipd board --set runneroq`) confirming child `84tic-jej38` reached `executed` under `.aw/records/plans/executed/` with its askme, documentation, and whole-Set validation evidence recorded.
  - Observed evidence: Confirmed via `aw ipd board --set runneroq` (`0d33fe0e0`): `.aw/records/plans/executed/20261206-runneroq-10-84tic-jej38-align-askme-and-documentation-and-run-whole-set-validation.ipd.md` (`status: executed`; `aw suite --thorough --no-cache` `13286 passed, 7 skipped, 1 xpassed`, `mypy` clean on 236 files, `aw check` 0 errors, `aw sanitize --agent` clean, non-vacuous spec trace clean).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval and after `aw ipd coverage 79xuv-toz41` records that every parent obligation is child-covered. This plan has no `item_dependencies`; each child carries its own `executed:<id6>` edges. Scope fence (declared in `.aw/records/meta/79xuv-toz41.jsonl`): `.aw/records/plans/pending/20261206-runneroq-00-79xuv-toz41-deliver-structured-aw-question-v2-open-questions-and-the-run.ipd.md`; justify any edit outside it with `--scope-reason` (and any declared-but-unmodified path with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every verification claimed in the `V-*` items; never claim a child executed without checking it on disk. Commit only scoped changes with `aw commit 79xuv-toz41 -- <paths>`. Do not push. Under a managed runner, the runner retires this orchestrator once every child in `## Child IPDs, sequence, and dependencies` is `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize 79xuv-toz41 --actor <agent/model> --message <summary> --apply` after every child is `executed` and every validation item passes.

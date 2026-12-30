---
id: 34yef-mak44
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/34yef-mak44.jsonl; use `aw show 34yef-mak44`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Execution record: tracked finalize events, changed paths, and verification integrity

## Scope

Tracked `op: finalize` events recording what plan execution changed, per-item `E-*` and `V-*` checklist results and verification evidence digests, post-finalize evidence integrity checks, `changed_paths` and `plan_items` cache tables, and `executed_transition_gate` hardening; split from `45xew-rij49`, with tracked `op: turn` / `AW-ITEM` cost tracking split into sibling spec `11dih-koc76` on 2026-12-28 (`OQ-31`).

## 0. Purpose, relation to neighbor specs, and dependencies

This spec was split from spec `45xew-rij49` (artifact metadata store, now `implemented`) on 2026-11-01 on the maintainer's ruling to freeze `45xew-rij49`'s scope. On 2026-12-28 (`OQ-31`), after local run index spec `54kat-nex28` shipped, the maintainer split tracked `op: turn` events, `AW-ITEM` per-item cost attribution, exact decimal currencies, `turns`/`turn_items` tables, and crash import into sibling spec `11dih-koc76`. This spec (`34yef-mak44`) owns the tracked finalize execution record: the `op: finalize` event payload, the SQLite cache tables `changed_paths` and `plan_items`, the post-finalize evidence integrity check (`evidence-changed-after-finalize`), `executed_transition_gate` hardening, and their acceptance criteria.

Dependencies and directions:

- **Depends on `45xew-rij49` (`implemented`):** This spec builds on `45xew-rij49`'s append-only metadata log (`.aw/records/meta/<id>.jsonl`), `append` group key, op registry (`agent_workflows/artifact_meta.py`), and local SQLite cache (`.aw/state/index.db`). Direction: `34yef-mak44` depends on `45xew-rij49`; `45xew-rij49` does not depend on `34yef-mak44`.
- **Coordinated with `11dih-koc76` (`to-review`, tracked turn events):** Split from this spec on 2026-12-28 (`OQ-31`). `11dih-koc76` owns tracked `op: turn` events, `AW-ITEM` per-item cost attribution, exact decimal money amounts and currencies, `turns` and `turn_items` cache tables, and crash import. Direction: `34yef-mak44` and `11dih-koc76` are independently implementable; `op: finalize` records `turns: []` when no `op: turn` events exist in the log (and records pre-finalize `op: turn` `seq` integers once `11dih-koc76` lands), and `turn` remains in `artifact_meta.RESERVED_OPS` until `11dih-koc76` ships.
- **Coordinated with `54kat-nex28` (`implemented`, run index, commit `89d59401b`):** `54kat-nex28` owns the read-only SQLite index (`agent_workflows/run_index.py`) of the local gitignored runs tree (`.aw/records/runs/`), including `turn_steps` and migrating `aw runs analyze` onto `.aw/state/index.db`. Direction: `agent_workflows/run_index.py::query_artifact_runs` already reads `changed_paths` and `plan_items` when present (preserving `plan_items.source` as `record_source` while tagging rows `source: tracked`). `34yef-mak44` does not depend on `54kat-nex28` and does not duplicate its local run tables.
- **Constrained by `76hik-sih74` (`approved`) and `95mon-hep29` (`implemented`):** Preserves `76hik-sih74` Section 5.5a scope-widening reasons and `95mon-hep29` orchestrator rollup retirement (`ipd_lifecycle.retire_orchestrator`).
- **Implementation carrier:** Backlog item `20pic-dex34` (currently `blocked` on `gate_ref: 34yef-mak44`) carries graduation and implementation of this spec after the `45xew-rij49` cutover (which landed on 2026-12-03). This spec does not gate release 2.0.0 (maintainer ruling 2026-11-01).

## 1. Problem

Spec `45xew-rij49` (`metadata_schema: 2`, migrated 2026-12-03) moved artifact metadata and lifecycle history into tracked append-only JSON Lines (JSONL) logs under `.aw/records/meta/<id>.jsonl`, and reserved two op names (`artifact_meta.RESERVED_OPS = ("finalize", "turn")`). Until this spec is implemented, `aw ipd finalize` writes only three finalize-owned scope fields via `op: set` (`scope_result`, `out_of_scope_paths`, `widened_paths`; 369 plans finalized this way across 416 post-cutover `executed` transitions between 2026-12-03 and review on 2026-12-28), and two execution-record gaps remain:

1. **Changed files do not survive a clone.** Declared `scope_paths` record what a plan intended to touch, not what execution actually changed. Actual changed files exist only in gitignored run outcomes (`outcomes/*.json`) or require re-walking git history.
2. **Checklist execution and verification outcomes are unindexed and tamper-evident only by inspection.** Implementation Plan Document (IPD) execution items (`E-*`), validation items (`V-*`), and `Observed evidence` live only in Markdown bodies, while verifier verdicts (`verify_verdict_state`, `verify_has_evidence`) live only in local gitignored run state. Nothing records per-V-item verification decisions in tracked history or detects post-finalize edits to recorded evidence.

(The separate gaps for git-tracked per-turn totals, `AW-ITEM` per-item cost splits, and currencies now live in sibling spec `11dih-koc76` per `OQ-31`.)

## 2. Goals and non-goals

### 2.1 Goals

- G1. Record one tracked `op: finalize` event per `aw ipd finalize` transition to `executed`, capturing git-computed changed paths, scope outcomes, and per-item execution and verification facts (including evidence digests) that survive `git clone --depth 1`.
- G2. Detect post-finalize edits or deletions of finalized `E-*` and `V-*` items and `Observed evidence` via `aw check meta` (`evidence-changed-after-finalize`).
- G3. Project `changed_paths`, `plan_items`, and `scope_exceptions` from `op: finalize` into `.aw/state/index.db` and update `executed_transition_gate` so new non-orchestrator `executed` transitions require `op: finalize`.
- G4. Remain backward-compatible with all existing pre-cutover checkpoints and post-`45xew-rij49` finalized plan logs already committed in `.aw/records/meta/`.

### 2.2 Non-goals

- N1. Copying `E-*` or `V-*` body text or `Observed evidence` text into tracked metadata logs (preserves `45xew-rij49` non-goal N3: body prose stays in `.md`; logs store only structured facts and SHA-256 digests).
- N2. Recording tracked `op: turn` events, `AW-ITEM` per-item attribution, exact money amounts and offline currency conversion, `turns`/`turn_items` cache tables, or crash-import turn routing. Those were split into sibling spec `11dih-koc76` on 2026-12-28 (`OQ-31`).
- N3. Indexing per-model-step rows (`turn_steps`) or other local run-directory tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `run_files`) or migrating `aw runs analyze` onto SQLite. Those are owned by implemented sibling spec `54kat-nex28`.
- N4. Retroactively rewriting already-committed terminal `.aw/records/meta/<id>.jsonl` logs from before this spec lands (`45xew-rij49` OQ-30).
- N5. Changing the verifier from attempt-level verdicts to per-item verdicts as a hard prerequisite of this spec (the implementing plan decides whether to keep attempt-level copying or extend verifier output).

## 3. Terms

| Term | Meaning in this spec |
| --- | --- |
| `id6` (artifact identifier) | The stable artifact identifier used as the log filename stem (`meta/<id>.jsonl`) and SQLite key column `id6`. Accepts both canonical `id10` identifiers (current issuance mode in `.aw/config/project.json`) and legacy 6-character base36 identifiers (`artifact_core.is_valid_artifact_id`). |
| Begin receipt | The gitignored record written by `aw ipd begin`; its base commit starts the git diff that computes `changed_paths` at finalize. |
| Orchestrator | A plan whose `plan_role` is `orchestrator`, or whose `plan_role` is absent and `order` is `0` (the `ipd_lifecycle.retire_orchestrator` rule; 102 IPD logs have no `plan_role` and 84 of those have `order` 0 at review on 2026-12-28). |
| Runner rollup retirement | `ipd_lifecycle.retire_orchestrator` (spec `95mon-hep29`): the sole path to `executed` that writes a `transition` to `executed` without an `op: finalize` event because it has no begin receipt, makes no code edits, and runs no verifier. |

## 4. Maintainer decisions

The governing finalize decisions (`OQ-18`, `OQ-29`) were resolved by the maintainer via `/askme` in `45xew-rij49` and are preserved verbatim below, alongside the 2026-12-28 split decision (`OQ-31`). Maintainer decisions `OQ-20` and `OQ-23` (tracked `op: turn` events, `AW-ITEM` attribution, currencies, and turn routing) moved with that scope into sibling spec `11dih-koc76`.

### OQ-18: Record what executing a plan actually did (round 15)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: How are the files a plan actually changed, its E-* and V-* items, each V-item's evidence, and the agreed verification decision recorded?
- Evidence: `scope_paths` held only declared paths. Actual changed files exist only in the gitignored `outcomes/*.json` (`files_changed`); only `scope_exceeded` was kept. E/V items and evidence are body prose (`45xew-rij49` N3); the verifier's verdict (`verify_verdict_state`, `verify_has_evidence`) exists only in local run state.
- Recommendation: Tracked and indexed.
- Closes when: The maintainer decides, and the event schemas, cache tables, diagrams, and acceptance criteria use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: tracked and indexed. Finalize appends one tracked event to the plan's log holding the changed paths (from the merged diff, repository-relative), the scope-check result, and for each V-item the verification decision (required evidence present, verifier agrees or disagrees, who decided, and a digest of the evidence text). E/V text stays in the body (`45xew-rij49` N3). The loader indexes the E/V items and the changed paths into cache tables. No reason was given. CORRECTION 2026-10-26 (round 16, internal-consistency review): "merged diff" is not available when finalize runs in a lane, so R-01 defines `changed_paths` as the diff from the plan's begin-receipt base to the finalize tip; the decision itself is unchanged.

### OQ-29: What a hand `aw ipd finalize` of an orchestrator writes (round 18)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: After the cutover, does `aw ipd finalize` write a `finalize` event for an orchestrator plan?
- Evidence: round 17 allowed `finalize` only on `plan_role: child`; of 97 executed orchestrators, 65 were retired by the runner (`ipd_lifecycle.retire_orchestrator`) and about 14 were hand-finalized; 102 plans carry no `plan_role` (`Kind`), so "child only" excluded them; `retire_orchestrator` treats a plan as an orchestrator when its role is `orchestrator`, or its role is absent and its order is 0.
- Recommendation: Write a finalize event for every finalized plan.
- Closes when: The finalize event rules, replay/gate rules, and acceptance criteria use the rule.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: `aw ipd finalize` writes a `finalize` event for every plan it finalizes, orchestrators included; only runner rollup retirement writes a `transition` to `executed` without one. "Orchestrator" uses the `retire_orchestrator` rule. No reason was given.

### OQ-31: Revisit tracked `op: turn` / `AW-ITEM` cost scope after `54kat-nex28` shipped (2026-12-28)

- Status: resolved (structured `aw.question/v2` record in `.aw/records/meta/34yef-mak44.jsonl`, `aw oq show 34yef-mak44 OQ-31`)
- Owner: maintainer
- Blocking: yes
- Finding: `SR-010`
- Question: Now that local run index spec `54kat-nex28` shipped (`89d59401b`, 2026-12-21), should `34yef-mak44` split `op: finalize` from tracked `op: turn` / `AW-ITEM` cost tracking, keep both parts in `34yef-mak44`, or drop tracked `op: turn` / `AW-ITEM` cost tracking permanently?
- Resolution or deferral rationale: RESOLVED 2026-12-28 by the user via runner `aw.question/v2`: Split `34yef-mak44`: keep `op: finalize` here and move tracked `op: turn` / `AW-ITEM` to a separate spec (`11dih-koc76`). No reason was given.

## 5. Entities, schemas, and flows

### 5.1 Entity-relationship diagram

Both finalize execution-record cache tables (`CHANGED_PATHS` and `PLAN_ITEMS`) are populated from tracked `op: finalize` log events so they survive a shallow clone, except `PLAN_ITEMS` rows with `source: body`, which come from the plan body before finalize (or for plans finalized before this spec lands, or retired by `retire_orchestrator`).

```mermaid
erDiagram
    ARTIFACTS["ARTIFACTS (from spec 45xew-rij49)"] {
        text id6 PK "Stable artifact id (canonical id10 or legacy id6)."
    }
    CHANGED_PATHS["CHANGED_PATHS: paths changed between begin base and finalize tip."] {
        text id6 PK, FK "The finalized plan."
        int finalize_seq PK, FK "seq of the finalize event."
        text path PK "Repository-relative path after the change."
        text change "added, modified, deleted, or renamed."
        text from_path "Previous path for a rename; NULL otherwise."
        int in_scope "0 if listed in out_of_scope_paths; 1 otherwise."
        text scope_reason "Recorded reason for out-of-scope or widened path; NULL otherwise."
    }
    PLAN_ITEMS["PLAN_ITEMS: one row per E-* or V-* checklist item of a plan."] {
        text id6 PK, FK "The plan."
        text item_id PK "Item id as written, for example E-03 or V-03."
        text item_kind "execution for E-items, validation for V-items."
        int ordinal "Position of the item in the plan body."
        text validates "JSON list of validated E-item ids for V-items; NULL for E-items."
        text execution_state "E-items only: pending, performed, blocked, or failed."
        text result "V-items only: pending, pass, blocked, or failed."
        int evidence_present "V-items only: 1 when Observed evidence satisfies ipd_lint pre-transition."
        text evidence_digest "V-items only: 64-hex SHA-256 of normalized Observed evidence; NULL if absent."
        text verifier_verdict "V-items only: agrees, disagrees, not-checked, or unrecognized."
        text decided_by "driver, verifier, or human."
        text decision "verified, refused, or accepted-with-override."
        text source "body before finalize; finalize after it."
        int finalize_seq "seq of the latest finalize event; NULL when source is body."
    }
    ARTIFACTS ||--o{ CHANGED_PATHS : "changed files in"
    ARTIFACTS ||--o{ PLAN_ITEMS : "has checklist items"
```

### 5.2 SQLite cache tables

Both tables are added to `artifact_meta.CACHE_TABLES_4_5A` alongside a `LOADER_VERSION` bump (currently `"log_v10"` in `agent_workflows/artifact_meta.py`) so pre-existing `.aw/state/index.db` caches rebuild cleanly on upgrade.

| Table | Primary key and columns | Semantics and indexing |
| --- | --- | --- |
| `changed_paths` | PK `(id6, finalize_seq, path)`; `change`, `from_path`, `in_scope`, `scope_reason` | What executing a plan actually changed, projected from `op: finalize` (OQ-18). `path` is repository-relative (unlike `artifact_paths.path`, which is records-root-relative; queries joining the two convert through the resolved records root). `in_scope` is `0` when the path appears in `out_of_scope_paths` and `1` otherwise; it is never recomputed from mutable `scope_paths`. Indexed on `path` to answer "which plans touched file X". |
| `plan_items` | PK `(id6, item_id)`; `item_kind`, `ordinal`, `validates`, `execution_state`, `result`, `evidence_present`, `evidence_digest`, `verifier_verdict`, `decided_by`, `decision`, `source`, `finalize_seq` | One row per `E-*` or `V-*` item (OQ-18). Before finalize (and for rollup-retired or pre-`34yef-mak44` plans), populated from the plan body (`source: body`, `finalize_seq: NULL`). After `op: finalize`, the latest `finalize` event is authoritative (`source: finalize`). Body drift after finalize is reported by `aw check meta` as `evidence-changed-after-finalize`. |

### 5.3 Finalize and verification integrity flow

```mermaid
flowchart TD
    A["Plan enters executed transition"] --> B{"Path is runner rollup retirement (retire_orchestrator)?"}
    B -->|"yes"| C{"Plan is orchestrator (plan_role == orchestrator, or absent with order 0)?"}
    C -->|"no"| R1["Refuse in writer, replay, and executed_transition_gate"]
    C -->|"yes"| D["Append transition to executed with path; no op: finalize; scope_result NULL, changed_paths empty, plan_items source=body"]
    B -->|"no (aw ipd finalize)"| E{"Valid begin receipt and git base commit?"}
    E -->|"no"| R2["Refuse finalize; write no partial event"]
    E -->|"yes"| F["Compute changed_paths from git diff (begin base..finalize tip), excluding plan .md and meta log"]
    F --> G["Build items[] with E/V states, V-item evidence_present, normalized LF SHA-256 evidence_digest, and verifier verdict"]
    G --> H["Append transition to executed + op: finalize in the SAME append group"]
    H --> I["executed_transition_gate and meta_log_append_gate validate staged log append"]
    I --> J["Later: aw check meta compares finalized plan body E/V items and normalized Observed evidence digests against finalize event"]
    J -->|"match"| K["Clean"]
    J -->|"missing/added item or digest mismatch"| L["Report evidence-changed-after-finalize; never rewrite body from log"]
```

## 6. Requirements

This table is the canonical declaration of this spec's requirements. All eight remaining requirements (`R-01`, `R-02`, and `R-07` through `R-12`) are mandatory (`must`); this spec defines no optional (`should`) requirements. Former requirements `R-03`, `R-04`, `R-05`, and `R-06` (tracked `op: turn`, single-copy turn routing and crash import, `AW-ITEM` attribution, and exact money amounts/currencies) moved to sibling spec `11dih-koc76` on 2026-12-28 (`OQ-31`); remaining IDs are preserved unchanged for traceability.

| ID | Requirement | Section |
| --- | --- | --- |
| R-01 | **`op: finalize` registration and placement (OQ-18, OQ-29).** Move `finalize` from `artifact_meta.RESERVED_OPS` to `COVERED_OPS` with a registered schema in `OP_PAYLOAD_SCHEMAS` (leaving `turn` in `RESERVED_OPS` until sibling spec `11dih-koc76` lands). `aw ipd finalize` must append exactly one `op: finalize` event for every plan it finalizes (artifact type `ipd`, orchestrators included) in the SAME `append` group as the `transition` to `executed`, written in the lane worktree during runner execution or in the checkout for a hand run. The sole path to `executed` without `op: finalize` is runner rollup retirement (`ipd_lifecycle.retire_orchestrator`, spec `95mon-hep29`), which applies only to an orchestrator (`plan_role == "orchestrator"`, or `plan_role` absent and `order == 0`). The writer and replay must refuse `op: finalize` on any non-`ipd` artifact, outside an append containing `transition` to `executed`, or on an already-terminal plan that was not reopened via `--allow-terminal-reopen`; a new non-orchestrator `transition` to `executed` without `op: finalize` must be refused (subject to R-10 historical replay compatibility). | 4 OQ-18, OQ-29; 5.3 |
| R-02 | **`op: finalize` payload fields (OQ-18).** Each `op: finalize` event must carry: (a) `changed_paths`: sorted list of `{path, change}` (plus `from_path` when `change == "renamed"`), with `change` in `("added", "modified", "deleted", "renamed")`, computed by git diff (with rename detection) from the begin-receipt base commit to the finalize tip (`HEAD` before the lifecycle commit), excluding the plan `.md` file and `meta/<id6>.jsonl`; finalize must refuse rather than invent empty `changed_paths` if the begin receipt or base commit is missing, and integration must never rewrite the event; (b) `scope_result` (`within`, `widened`, or `exceeded`), `out_of_scope_paths`, and `widened_paths` (lists of `{path, reason}` preserving `76hik-sih74` Section 5.5a widening reasons); replay sets `scope_result`, `out_of_scope_paths`, and `widened_paths` from `op: finalize` and projects `scope_exceptions`; (c) `items`: one object per `E-*` and `V-*` item in body order with `item_id`, `item_kind` (`execution` or `validation`), `validates` (list of `E-*` ids for V-items), and `execution_state` (`ipd_schema.EXEC_STATES`) or `result` (`ipd_schema.VALIDATION_RESULTS`), plus for each V-item a `verification` object `{evidence_present, evidence_digest, verifier_verdict, decided_by, decision}` where `evidence_present` uses `ipd_lint --phase pre-transition`'s non-empty `Observed evidence` predicate, `evidence_digest` is the 64-hex lowercase SHA-256 of `Observed evidence` normalized to Line Feed (LF) endings with trailing line whitespace stripped (or `null` when `evidence_present` is `false`), `verifier_verdict` is in `("agrees", "disagrees", "not-checked", "unrecognized")` (copying attempt-level `VERIFIED -> agrees`, `BLOCKED`/`CORRECTION_REQUIRED -> disagrees`, verifier ran with unrecognized verdict line -> `unrecognized`, and no verifier turn or hand finalize -> `not-checked` until verifier output is per-item), `decided_by` is in `("driver", "verifier", "human")` (hand finalize uses `human`), and `decision` is in `("verified", "refused", "accepted-with-override")`; no evidence prose may be stored in the log; (d) `turns`: sorted list of integer `seq` values of any `op: turn` events already in the plan's log at finalize (`[]` when none exist, preserving forward compatibility with sibling spec `11dih-koc76`). | 4 OQ-18; 5.1, 5.3 |
| R-07 | **SQLite cache projections and `LOADER_VERSION` bump (OQ-18).** Add `changed_paths` and `plan_items` (Section 5.2) to `artifact_meta.CACHE_TABLES_4_5A`, bump `artifact_meta.LOADER_VERSION` so existing `.aw/state/index.db` files rebuild cleanly, add an index on `changed_paths(path)`, and project `scope_exceptions` from `op: finalize` alongside existing `checkpoint` and historical `45xew-rij49`-era `set` appends. When a plan is reopened and re-finalized, `changed_paths` retains rows keyed by `(id6, finalize_seq, path)` while `plan_items` and `ipd.scope_result` reflect the latest `op: finalize` event. | 5.1, 5.2 |
| R-08 | **Post-finalize evidence integrity check (`aw check meta`).** After a plan's `op: finalize` event, `aw check meta` must verify that every `E-*` and `V-*` item recorded in the latest `finalize` event still exists in the plan body (with no post-finalize item additions or deletions) and that each `V-*` item's normalized `Observed evidence` SHA-256 matches `evidence_digest` (and `evidence_present` agrees). Any mismatch must be reported as `evidence-changed-after-finalize`. The checker must never rewrite the plan body from the log. | 5.2, 5.3 |
| R-09 | **Gate and hook updates (`executed_transition_gate`, `meta_log_append_gate`, `artifact_meta`).** Update `agent_workflows/hooks/executed_transition_gate.py` (`_log_executed_append_verdict`) so a staged `transition` to `executed` is accepted when paired with `op: finalize` in the same append, or when the plan is an orchestrator (`plan_role == "orchestrator"`, or absent with `order == 0`) performing rollup retirement (`transition` to `executed` carrying `path` and no `op: finalize`), and refused otherwise (including a non-orchestrator `transition` to `executed` carrying only `path`). Keep `agent_workflows/hooks/meta_log_append_gate.py` refusing `op: finalize` on an already-terminal log without `--allow-terminal-reopen` (leaving `turn` in `_TERMINAL_FREE_OPS` ready for sibling spec `11dih-koc76`). | 5.3, 8 |
| R-10 | **Backward compatibility with historical `45xew-rij49` logs.** Replay (`artifact_meta`) must continue to accept already-committed pre-`34yef-mak44` terminal logs without rewriting them: (a) pre-cutover `checkpoint` logs with `scope_exceeded_raw`/`out_of_scope_paths`; and (b) post-`45xew-rij49` / pre-`34yef-mak44` finalize appends (369 plans across 416 post-cutover `executed` transitions at review on 2026-12-28) whose `transition` to `executed` is paired with `op: set` of `scope_result`, `out_of_scope_paths`, and `widened_paths` and no `op: finalize`. For those historical logs, replay populates `scope_result` and `scope_exceptions`, leaves `changed_paths` empty, and keeps `plan_items` at `source: body`. The writer (`artifact_meta` append path) must refuse NEW `op: set` or `op: unset` of `scope_result`, `out_of_scope_paths`, or `widened_paths` once `op: finalize` ships. | 1, 2.2 N4, 8 |
| R-11 | **Query surface and documentation obligations.** Provide a clone-safe Command-Line Interface (CLI) query surface (final flags chosen by the implementing plan, extending or complementing `aw find --with-runs` / `aw show --with-runs` views; `agent_workflows/run_index.py::query_artifact_runs` already reads `changed_paths` and `plan_items` when present) answering "which plans changed file X" from `changed_paths` and "which V-items were refused" from `plan_items`, without breaking `aw runs analyze`. Update CLI `--help` and relevant records/finalize documentation for every updated command and for the `evidence-changed-after-finalize` check. | 5.2, 8 |
| R-12 | **Security and privacy validation on tracked `op: finalize` events.** Writer and replay validation for `op: finalize` must enforce `artifact_meta` string-safety, leak-sanitizer, and path-safety checks: all `changed_paths`, `from_path`, `out_of_scope_paths`, and `widened_paths` paths must be repository-relative (no leading `/`, no `..`, no drive letters, no control characters); `reason` strings must pass leak-sanitizer and disallowed-control-character checks; and `op: finalize` must never store `Observed evidence` prose or E/V body text. | 9 |

## 7. Acceptance criteria

Historical `45xew-rij49` acceptance IDs (`AC-35`) are noted beside their successor IDs for traceability with backlog `20pic-dex34`. Former acceptance criteria `AC-04`, `AC-05`, `AC-06`, and `AC-07` (`45xew-rij49` `AC-37`) moved to sibling spec `11dih-koc76` on 2026-12-28 (`OQ-31`); remaining IDs are preserved unchanged.

| ID | Criterion | Requirements |
| --- | --- | --- |
| AC-01 (formerly `45xew-rij49` AC-35 part 1) | Pasted tests prove: finalizing a test plan (child or hand-finalized orchestrator) appends one `op: finalize` event in the same `append` as `transition` to `executed`, with git-computed `changed_paths` (begin base to finalize tip, excluding the plan `.md` and its log, with renames carrying `from_path`), `scope_result`, `out_of_scope_paths`, `widened_paths`, and `turns` (`[]` when no `op: turn` events exist). Writer and replay refuse `op: finalize` on a non-`ipd` artifact, outside a `transition` to `executed` append, on an already-terminal log without reopen, or when the begin receipt/base commit is missing; `ipd_lifecycle.retire_orchestrator` appends `transition` to `executed` with `path` and no `op: finalize` for an orchestrator (including absent `plan_role` with `order == 0`); and a new non-orchestrator `transition` to `executed` without `op: finalize` is refused by writer, replay, and `executed_transition_gate`. | R-01, R-02, R-09 |
| AC-02 (formerly `45xew-rij49` AC-35 part 2) | Pasted tests prove: `op: finalize` records one `items` entry per `E-*` and `V-*` item in body order; each `V-*` item carries `{evidence_present, evidence_digest, verifier_verdict, decided_by, decision}`; `VERIFIED` maps to `agrees`, `BLOCKED`/`CORRECTION_REQUIRED` map to `disagrees`, an unrecognized verifier verdict line maps to `unrecognized`, hand finalize records `not-checked` and `decided_by: human`, absent evidence yields `evidence_present: false` and `evidence_digest: null`, and no evidence prose appears anywhere in the JSONL log. | R-02 |
| AC-03 (formerly `45xew-rij49` AC-35 parts 3-4) | Pasted tests prove: (a) on a `git clone --depth 1` of a repository containing finalized plans, the CLI query surface answers "which plans changed file X" from `changed_paths` and "which V-items were refused" from `plan_items`; (b) editing a finalized V-item's `Observed evidence` or removing/adding an E/V item makes `aw check meta` report `evidence-changed-after-finalize` without rewriting the plan body; (c) reopening and re-finalizing a plan preserves both `finalize_seq` sets in `changed_paths` while updating `plan_items` and `scope_result` to the latest finalize. | R-07, R-08, R-11 |
| AC-08 | Pasted tests prove backward compatibility: replaying a repository containing pre-cutover checkpoints and post-`45xew-rij49` / pre-`34yef-mak44` finalize `op: set` appends (`scope_result`, `out_of_scope_paths`, `widened_paths` without `op: finalize`) succeeds, projects `scope_result` and `scope_exceptions`, leaves `changed_paths` empty and `plan_items` at `source: body`, while attempting to write a NEW `op: set`/`unset` of those three fields is refused; bumping `LOADER_VERSION` rebuilds an older `log_v10` `index.db` cleanly; and `aw runs analyze` output on a fixture run does not regress. | R-07, R-10, R-11 |
| AC-09 | Pasted tests prove security and privacy validation: `op: finalize` refuses absolute paths, `..` traversal, control characters, and leak-sanitizer hits in `changed_paths`, `from_path`, `out_of_scope_paths`, and `widened_paths`, and never writes `Observed evidence` prose into the JSONL log. | R-12 |
| AC-10 | Diff and CLI verification confirm: updated CLI `--help` outputs describe the new finalize query commands/flags, and records/finalize documentation describes `op: finalize`, `changed_paths`, `plan_items`, and `evidence-changed-after-finalize`. | R-11 |

## 8. Compatibility, migration, and integration boundaries

- **Post-`45xew-rij49` repository state (cutover already landed):** The legacy bullet-block format was retired on 2026-12-03 (`metadata_schema: 2` in `.aw/config/project.json`). All new work targets log-format repositories directly; 369 already-finalized logs (measured 2026-12-28 across 416 post-cutover `executed` transitions) carry `45xew-rij49`-era finalize `op: set` appends (`scope_result`, `out_of_scope_paths`, `widened_paths`) and are grandfathered in replay (R-10).
- **Compatibility with `76hik-sih74` (`approved`, runner run-and-verify):** `op: finalize` replaces the temporary finalize `op: set` (and legacy `Scope-Exceeded` bullet) while preserving `76hik-sih74` Section 5.5a widening reasons; finalize copies the attempt-level verifier verdict to each V-item until verifier output becomes per-item.
- **Compatibility with `95mon-hep29` (`implemented`, orchestrator retirement):** `ipd_lifecycle.retire_orchestrator` remains the only path to `executed` without `op: finalize`, gated by the orchestrator rule (`plan_role == "orchestrator"`, or absent with `order == 0`) in writer, replay, and `executed_transition_gate`.
- **Boundary with `11dih-koc76` (`to-review`, tracked turn events):** `34yef-mak44` owns `op: finalize`, `changed_paths`, `plan_items`, `evidence-changed-after-finalize`, and `executed_transition_gate`. `11dih-koc76` owns tracked `op: turn`, `AW-ITEM` attribution, exact decimal currencies, `turns` and `turn_items`, and crash import. `op: finalize`'s `turns` field records pre-finalize `op: turn` `seq` values (`[]` before `11dih-koc76` ships), keeping both specs independently implementable.
- **Boundary with `54kat-nex28` (`implemented`, run index):** `54kat-nex28` already shipped the nine local run-tree tables (`agent_workflows/run_index.py`) and migrated `aw runs analyze` onto `.aw/state/index.db`. `agent_workflows/run_index.py::query_artifact_runs` already reads `changed_paths` and `plan_items` when present (preserving `plan_items.source` as `record_source` while tagging rows `source: tracked`).
- **Delegated implementation-plan choices:** The implementing plan Set (carried by backlog `20pic-dex34`) fixes: (1) whether verifier output changes from attempt-level to per-item verdicts; and (2) exact CLI query flags for `changed_paths` and `plan_items` queries.

## 9. Honest limits and security boundaries

- **Bounded tracked log growth:** Each finalized plan's `.aw/records/meta/<id>.jsonl` log gains one `op: finalize` event (with its `changed_paths` and `items` lists), keeping log growth bounded to one event per finalized plan (per-turn log growth lives in sibling spec `11dih-koc76`).
- **Finalize summarizes; it does not authenticate truth:** `changed_paths` is git-computed between the begin-receipt base commit and finalize tip, so it reliably reflects lane edits before merge (differences introduced only during merge conflict resolution are reported by the integration gate, not rewritten into `op: finalize`). V-item `decision` and `verifier_verdict` record what driver and verifier concluded; `evidence_digest` proves only that `Observed evidence` text has not changed since finalize, not that its claims are true (`76hik-sih74` Section 6.1).
- **Security, privacy, and local-hook limits:** Tracked logs must never carry `Observed evidence` prose, secrets, or machine-local absolute paths (enforced by R-12). Local git hooks (`executed_transition_gate`, `meta_log_append_gate`) are opt-in local prevention bypassable with `--no-verify`; portable enforcement lives in `aw check meta` and CI.

## 10. Open questions

None blocking. The maintainer resolved `OQ-18` and `OQ-29` in `45xew-rij49` rounds 15 to 18, confirmed the non-2.0.0-gating posture on 2026-11-01, and resolved `OQ-31` (`SR-010`, structured record in `.aw/records/meta/34yef-mak44.jsonl`) on 2026-12-28 by splitting tracked `op: turn` / `AW-ITEM` cost tracking into sibling spec `11dih-koc76`. Implementation details listed under "Delegated implementation-plan choices" in Section 8 are left to the implementing plan Set (`20pic-dex34`).

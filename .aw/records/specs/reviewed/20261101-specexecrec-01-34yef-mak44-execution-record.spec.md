---
id: 34yef-mak44
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/34yef-mak44.jsonl; use `aw show 34yef-mak44`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Execution record: finalize and turn events, per-item cost and currencies

## Scope

Tracked finalize and turn events recording what plan execution changed, how V-items were verified, and tokens, time and cost per turn and per item; split from 45xew-rij49

## 0. Purpose, relation to neighbor specs, and dependencies

This spec was split from spec `45xew-rij49` (artifact metadata store, now `implemented`) on 2026-11-01 on the maintainer's ruling to freeze `45xew-rij49`'s scope. It owns the tracked execution record: the `finalize` and `turn` event payloads, `AW-ITEM` per-item attribution, exact money amounts and currencies, the SQLite cache tables `changed_paths`, `plan_items`, `turns`, and `turn_items`, the post-finalize evidence integrity check, and their acceptance criteria.

Dependencies and directions:

- **Depends on `45xew-rij49` (`implemented`):** This spec builds on `45xew-rij49`'s append-only metadata log (`.aw/records/meta/<id>.jsonl`), `append` group key, op registry (`agent_workflows/artifact_meta.py`), and local SQLite cache (`.aw/state/index.db`). Direction: `34yef-mak44` depends on `45xew-rij49`; `45xew-rij49` does not depend on `34yef-mak44`.
- **Coordinated with `54kat-nex28` (`implemented`, run index, commit `89d59401b`):** `54kat-nex28` owns the read-only SQLite index (`agent_workflows/run_index.py`) of the local gitignored runs tree (`.aw/records/runs/`), including `turn_steps` and migrating `aw runs analyze` onto that cache. Direction: `54kat-nex28` joins its `turn_steps` table onto the `turn` identity key defined here (`turn_steps.attempt_no = turns.attempt`, joining on `(run_id, item_position, attempt_no, turn_role, turn_index)`), and `agent_workflows/run_index.py::query_artifact_runs` already reads `turns`, `turn_items`, `changed_paths`, and `plan_items` when present. `34yef-mak44` shares canonical role, `AW-ITEM`, and decimal-formatting logic with `agent_workflows/run_index.py` (Guiding Principle 8) and does not duplicate `54kat-nex28`'s local run tables.
- **Constrained by `76hik-sih74` (`approved`), `95mon-hep29` (`implemented`), and `34var-nim29` (`implemented`):** Preserves `76hik-sih74` Section 5.5a scope-widening reasons, `95mon-hep29` orchestrator rollup retirement (`ipd_lifecycle.retire_orchestrator`), and `34var-nim29` multi-step review session pairing and final-line markers.
- **Implementation carrier:** Backlog item `20pic-dex34` (currently `blocked` on `gate_ref: 34yef-mak44`) carries graduation and implementation of this spec after the `45xew-rij49` cutover (which landed on 2026-12-03). This spec does not gate release 2.0.0 (maintainer ruling 2026-11-01).

## 1. Problem

Spec `45xew-rij49` (`metadata_schema: 2`, migrated 2026-12-03) moved artifact metadata and lifecycle history into tracked append-only JSON Lines (JSONL) logs under `.aw/records/meta/<id>.jsonl`, and reserved two op names (`artifact_meta.RESERVED_OPS = ("finalize", "turn")`). Until this spec is implemented, `aw ipd finalize` writes only three finalize-owned scope fields via `op: set` (`scope_result`, `out_of_scope_paths`, `widened_paths`; 369 plans finalized this way across 416 post-cutover `executed` transitions between 2026-12-03 and review on 2026-12-28), and four gaps remain:

1. **Changed files do not survive a clone.** Declared `scope_paths` record what a plan intended to touch, not what execution actually changed. Actual changed files exist only in gitignored run outcomes (`outcomes/*.json`) or require re-walking git history.
2. **Checklist execution and verification outcomes are unindexed and tamper-evident only by inspection.** Implementation Plan Document (IPD) execution items (`E-*`), validation items (`V-*`), and `Observed evidence` live only in Markdown bodies, while verifier verdicts (`verify_verdict_state`, `verify_has_evidence`) live only in local gitignored run state. Nothing records per-V-item verification decisions in tracked history or detects post-finalize edits to recorded evidence.
3. **Turn token, wall-time, and cost totals are local-only.** Host session logs and `state.json` live under gitignored `.aw/records/runs/` (measured at split on 2026-10-26: 3,752 recorded attempts, tokens on 3,291, cost on 2,220, and roughly 1,040 verify sessions; one execute attempt had 2,164 steps). A fresh clone cannot query turn cost, duration, or token usage across plans, and hosts store costs as bare floating-point numbers without currency codes.
4. **No per-item cost or time attribution exists.** Model steps do not name which `E-*` or `V-*` item they served, so maintainers cannot measure typical `V-*` verification cost or tokens and time spent per `E-*` item.

## 2. Goals and non-goals

### 2.1 Goals

- G1. Record one tracked `op: finalize` event per `aw ipd finalize` transition to `executed`, capturing git-computed changed paths, scope outcomes, and per-item execution and verification facts (including evidence digests) that survive `git clone --depth 1`.
- G2. Detect post-finalize edits or deletions of finalized `E-*` and `V-*` items and `Observed evidence` via `aw check meta` (`evidence-changed-after-finalize`).
- G3. Record one tracked `op: turn` event per agent turn that acts on a queue item, preserving exact host-reported token components, wall time, exact decimal money amounts with ISO 4217 currency codes, and crash-resilient single-copy delivery across isolated lanes and `main`.
- G4. Record self-reported per-item token, time, and cost splits (`AW-ITEM: <id>`) in `op: turn` events and project all four execution-record tables (`changed_paths`, `plan_items`, `turns`, `turn_items`) into `.aw/state/index.db`.
- G5. Remain backward-compatible with all existing pre-cutover checkpoints and post-`45xew-rij49` finalized plan logs already committed in `.aw/records/meta/`.

### 2.2 Non-goals

- N1. Copying `E-*` or `V-*` body text or `Observed evidence` text into tracked metadata logs (preserves `45xew-rij49` non-goal N3: body prose stays in `.md`; logs store only structured facts and SHA-256 digests).
- N2. Indexing per-model-step rows (`turn_steps`) or other local run-directory tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `run_files`) or migrating `aw runs analyze` onto the SQLite run index. Those belong to sibling spec `54kat-nex28`. (This spec amends `45xew-rij49` non-goal N4 for tracked per-turn and per-item totals only.)
- N3. Converting money amounts at storage time or fetching exchange rates over the network (`45xew-rij49` constraint C8: zero runtime network calls).
- N4. Retroactively rewriting already-committed terminal `.aw/records/meta/<id>.jsonl` logs from before this spec lands (`45xew-rij49` OQ-30).
- N5. Changing the verifier from attempt-level verdicts to per-item verdicts as a hard prerequisite of this spec (the implementing plan decides whether to keep attempt-level copying or extend verifier output).

## 3. Terms

| Term | Meaning in this spec |
| --- | --- |
| `id6` (artifact identifier) | The stable artifact identifier used as the log filename stem (`meta/<id>.jsonl`) and SQLite key column `id6`. Accepts both canonical `id10` identifiers (current issuance mode in `.aw/config/project.json`) and legacy 6-character base36 identifiers (`artifact_core.is_valid_artifact_id`). |
| Begin receipt | The gitignored record written by `aw ipd begin`; its base commit starts the git diff that computes `changed_paths` at finalize. |
| Orchestrator | A plan whose `plan_role` is `orchestrator`, or whose `plan_role` is absent and `order` is `0` (the `ipd_lifecycle.retire_orchestrator` rule; 102 IPD logs have no `plan_role` and 84 of those have `order` 0 at review on 2026-12-28). |
| Runner rollup retirement | `ipd_lifecycle.retire_orchestrator` (spec `95mon-hep29`): the sole path to `executed` that writes a `transition` to `executed` without an `op: finalize` event because it has no begin receipt, makes no code edits, and runs no verifier. |
| Turn, turn event | One agent session that acted on a queue item (execute, verify, correction, review, audit, or production), and the tracked `op: turn` event recording its tokens, time, and cost (OQ-20, OQ-23). |
| Adoptable lane | An unmerged worktree lane that a subsequent attempt can take over (`runner_shared.try_adopt_fix_it_lane` or the `21bis-mex58` answer-resume path via `answer_resume`, `resume_with_answers`, and `runner_shared.resolve_prior_lane`). |
| Crash importer | The recovery command (`aw runs import-turns <run-id>`, final spelling fixed by the implementing plan) and `aw <host> run resume` hook that append missing `turn` events from local run records after a driver crash, exactly once per turn. |
| `AW-ITEM` marker | A standalone line `AW-ITEM: <E-nn or V-nn>` emitted by an agent when starting work on a checklist item. Following model steps are charged to that item; steps before the first marker or after an unknown id go to `unattributed`. Per-item figures are always labelled `self-reported`. |
| Amount | A money value stored as `{amount, currency}` where `amount` is an exact base-10 decimal string (never a binary float and never scientific notation) and `currency` is a 3-letter uppercase ISO 4217 code, never converted at storage time. |

## 4. Maintainer decisions (preserved from 45xew-rij49 rounds 15 to 18)

All four design questions below were resolved by the maintainer via `/askme` in `45xew-rij49` and are preserved verbatim as the governing decisions of this spec.

### OQ-18: Record what executing a plan actually did (round 15)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: How are the files a plan actually changed, its E-* and V-* items, each V-item's evidence, and the agreed verification decision recorded?
- Evidence: `scope_paths` held only declared paths. Actual changed files exist only in the gitignored `outcomes/*.json` (`files_changed`); only `scope_exceeded` was kept. E/V items and evidence are body prose (`45xew-rij49` N3); the verifier's verdict (`verify_verdict_state`, `verify_has_evidence`) exists only in local run state.
- Recommendation: Tracked and indexed.
- Closes when: The maintainer decides, and the event schemas, cache tables, diagrams, and acceptance criteria use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: tracked and indexed. Finalize appends one tracked event to the plan's log holding the changed paths (from the merged diff, repository-relative), the scope-check result, and for each V-item the verification decision (required evidence present, verifier agrees or disagrees, who decided, and a digest of the evidence text). E/V text stays in the body (`45xew-rij49` N3). The loader indexes the E/V items and the changed paths into cache tables. No reason was given. CORRECTION 2026-10-26 (round 16, internal-consistency review): "merged diff" is not available when finalize runs in a lane, so R-01 defines `changed_paths` as the diff from the plan's begin-receipt base to the finalize tip; the decision itself is unchanged.

### OQ-20: Token, cost and time granularity, and currencies (round 15)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: At what granularity are tokens, cost and time recorded, which part is tracked, and how are currencies stored?
- Evidence: run state splits tokens and cost by turn (execute, verify) per attempt (tokens on 3,291 of 3,752 recorded attempts, cost on 2,220); host session logs record each model step (OpenCode: tokens and cost; Antigravity: tokens and duration, no cost); one execute attempt had 2,164 steps; no step names the E-item or V-item it served; hosts record cost as a bare number, treated as United States Dollars (USD) by `run_analytics_pricing`.
- Recommendation: Track per-turn totals, cache per-step rows, add a self-reported item marker; store amounts as recorded with a currency code and convert only on display.
- Closes when: The maintainer decides, and the event schemas, cache tables, diagrams, and acceptance criteria use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: (a) every amount is stored as an exact decimal string with its ISO 4217 currency code, exactly as recorded or as the price table produced it; it is never converted at storage time; displays may convert to configured currencies with a dated, named exchange rate and label the result as converted. (b) Per-turn totals are TRACKED; per-model-step rows are CACHE ONLY, indexed from local session logs; agents emit `AW-ITEM: <E-nn|V-nn>` when they change item, the runner charges following steps to that item, steps before the first marker are `unattributed`, and per-item totals are tracked with `attribution: self-reported`. The maintainer required this to support `aw runs analyze` and questions such as "how expensive is it to validate a typical V-* entry?" and "how many tokens and how much time are models spending per E-* item". This amends `45xew-rij49` non-goal N4 for totals only.

### OQ-23: Where `turn` events are written (round 16)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: Which copy of the log receives `turn` events, given lane isolation?
- Evidence: round 15 said both that the driver appends at turn end and that finalize appends them; a driver append in the main checkout while the lane appends `finalize` would conflict on every run (`45xew-rij49` Section 4.7) and dirty `.aw/records/`.
- Recommendation: Lane; main only if the attempt does not merge.
- Closes when: The turn-event routing rules and acceptance criteria use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: the driver writes `turn` events into the LANE's copy of the log as each turn ends, so finalize and integration carry them to `main`; when an attempt ends without merging, the driver appends that attempt's turn events in the main checkout under the integration lock and commits them with `aw commit --no-plan`. ADDITION by the maintainer: a mechanism must import turn data after a runner crash; it imports each turn exactly once and handles resumes. No further reason was given.

### OQ-29: What a hand `aw ipd finalize` of an orchestrator writes (round 18)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: After the cutover, does `aw ipd finalize` write a `finalize` event for an orchestrator plan?
- Evidence: round 17 allowed `finalize` only on `plan_role: child`; of 97 executed orchestrators, 65 were retired by the runner (`ipd_lifecycle.retire_orchestrator`) and about 14 were hand-finalized; 102 plans carry no `plan_role` (`Kind`), so "child only" excluded them; `retire_orchestrator` treats a plan as an orchestrator when its role is `orchestrator`, or its role is absent and its order is 0.
- Recommendation: Write a finalize event for every finalized plan.
- Closes when: The finalize event rules, replay/gate rules, and acceptance criteria use the rule.
- Resolution or deferral rationale: RESOLVED 2026-10-31 by the user via /askme: `aw ipd finalize` writes a `finalize` event for every plan it finalizes, orchestrators included; only runner rollup retirement writes a `transition` to `executed` without one. "Orchestrator" uses the `retire_orchestrator` rule. No reason was given.

## 5. Entities, schemas, and flows

### 5.1 Entity-relationship diagram

All four execution-record cache tables (`CHANGED_PATHS`, `PLAN_ITEMS`, `TURNS`, and `TURN_ITEMS`) are populated from tracked log events so they survive a shallow clone, except `PLAN_ITEMS` rows with `source: body`, which come from the plan body before finalize (or for plans finalized before this spec lands, or retired by `retire_orchestrator`).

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
    TURNS["TURNS: one row per tracked turn event on a queue item."] {
        text id6 PK, FK "The artifact the turn acted on."
        int seq PK, FK "seq of the turn event."
        text run_id "Run identifier. Joins to RUNS when local run records exist."
        int item_position "Queue position of the item in that run."
        int attempt "Queue-item attempt number."
        text turn_role "Closed role enum derived from log_suffix and item action (R-03)."
        int turn_index "1-based dispatch ordinal among turns of the same turn_role in the attempt."
        text host "Registered runner host, for example oc, agy, kiro, or codex."
        text model "Model that actually ran."
        text requested_model "Model requested before any fallback."
        text variant "Effort level or variant."
        text started_at "UTC ISO-8601 start timestamp."
        text ended_at "UTC ISO-8601 end timestamp."
        real wall_seconds "Elapsed wall time in seconds."
        int step_count "Number of model steps in the turn."
        int tokens_input "Input tokens reported by host; NULL if unreported."
        int tokens_output "Output tokens reported by host; NULL if unreported."
        int tokens_cache_read "Cache-read tokens reported by host; NULL if unreported."
        int tokens_cache_write "Cache-write tokens reported by host; NULL if unreported."
        int tokens_reasoning "Reasoning or thinking tokens reported by host; NULL if unreported."
        int tokens_total "Total tokens reported by host; NULL if unreported."
        text cost_amount "Exact base-10 decimal string; NULL when unrecorded."
        text cost_currency "ISO 4217 code, for example USD; NULL when cost_amount is NULL."
        text cost_source "host-recorded or priced; NULL when cost_amount is NULL."
        text price_rate_set "Rate set used for priced value; NULL otherwise."
        text outcome "succeeded, failed, refused, stalled, or interrupted."
        int attribution_errors "Count of AW-ITEM markers naming no item of the plan."
    }
    TURN_ITEMS["TURN_ITEMS: self-reported per-item split of one turn from AW-ITEM markers."] {
        text id6 PK, FK "The artifact."
        int turn_seq PK, FK "seq of the turn event."
        text item_id PK "An E-* or V-* id, or unattributed."
        int step_count "Model steps charged to the item."
        int tokens_input "Input tokens charged to the item; NULL if unreported."
        int tokens_output "Output tokens charged to the item; NULL if unreported."
        int tokens_cache_read "Cache-read tokens charged to the item; NULL if unreported."
        int tokens_cache_write "Cache-write tokens charged to the item; NULL if unreported."
        int tokens_reasoning "Reasoning tokens charged to the item; NULL if unreported."
        int tokens_total "Total tokens charged to the item; sums to turn total."
        text cost_amount "Exact decimal cost charged to the item; NULL when turn cost is NULL."
        text cost_currency "Same ISO 4217 code as the turn; NULL when turn cost is NULL."
        real wall_seconds "Wall time in seconds charged to the item."
    }
    ARTIFACTS ||--o{ CHANGED_PATHS : "changed files in"
    ARTIFACTS ||--o{ PLAN_ITEMS : "has checklist items"
    ARTIFACTS ||--o{ TURNS : "was worked on in"
    TURNS ||--|{ TURN_ITEMS : "split by item"
    PLAN_ITEMS |o--o{ TURN_ITEMS : "was charged"
```

### 5.2 SQLite cache tables

All four tables are added to `artifact_meta.CACHE_TABLES_4_5A` alongside a `LOADER_VERSION` bump (currently `"log_v10"` in `agent_workflows/artifact_meta.py`) so pre-existing `.aw/state/index.db` caches rebuild cleanly on upgrade.

| Table | Primary key and columns | Semantics and indexing |
| --- | --- | --- |
| `changed_paths` | PK `(id6, finalize_seq, path)`; `change`, `from_path`, `in_scope`, `scope_reason` | What executing a plan actually changed, projected from `op: finalize` (OQ-18). `path` is repository-relative (unlike `artifact_paths.path`, which is records-root-relative; queries joining the two convert through the resolved records root). `in_scope` is `0` when the path appears in `out_of_scope_paths` and `1` otherwise; it is never recomputed from mutable `scope_paths`. Indexed on `path` to answer "which plans touched file X". |
| `plan_items` | PK `(id6, item_id)`; `item_kind`, `ordinal`, `validates`, `execution_state`, `result`, `evidence_present`, `evidence_digest`, `verifier_verdict`, `decided_by`, `decision`, `source`, `finalize_seq` | One row per `E-*` or `V-*` item (OQ-18). Before finalize (and for rollup-retired or pre-`34yef-mak44` plans), populated from the plan body (`source: body`, `finalize_seq: NULL`). After `op: finalize`, the latest `finalize` event is authoritative (`source: finalize`). Body drift after finalize is reported by `aw check meta` as `evidence-changed-after-finalize`. |
| `turns` | PK `(id6, seq)`; `run_id`, `item_position`, `attempt`, `turn_role`, `turn_index`, `host`, `model`, `requested_model`, `variant`, `started_at`, `ended_at`, `wall_seconds`, `step_count`, `tokens_input`, `tokens_output`, `tokens_cache_read`, `tokens_cache_write`, `tokens_reasoning`, `tokens_total`, `cost_amount`, `cost_currency`, `cost_source`, `price_rate_set`, `outcome`, `attribution_errors` | One row per tracked `op: turn` event (OQ-20). Survives a clone. Token columns are `NULL` (never `0`) when the host did not report them. Unique on `(run_id, item_position, attempt, turn_role, turn_index)`, which joins `turn_steps(run_id, item_position, attempt_no, turn_role, turn_index)` in sibling spec `54kat-nex28` (`turns.attempt = turn_steps.attempt_no`). |
| `turn_items` | PK `(id6, turn_seq, item_id)`; `step_count`, `tokens_input`, `tokens_output`, `tokens_cache_read`, `tokens_cache_write`, `tokens_reasoning`, `tokens_total`, `cost_amount`, `cost_currency`, `wall_seconds` | Self-reported per-item split of one turn (OQ-20). `item_id` is an `E-*` or `V-*` id or `unattributed`. Every rendered figure must be labelled `self-reported`. |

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

### 5.4 Turn event routing and crash-import flow

```mermaid
flowchart TD
    T0["Agent turn ends on queue item (id6)"] --> T1{"Driver running normally?"}
    T1 -->|"yes"| T2{"Attempt will merge or lane remains adoptable?"}
    T2 -->|"yes (normal or adoptable fix-it / answer-resume lane)"| T3["Append op: turn to lane worktree meta/<id6>.jsonl and commit on lane branch"]
    T3 --> T4{"Parked on shared review-sweep lane?"}
    T4 -->|"yes"| T5["Commit turns on lane before creating aw/parked/<run_id>/<id6> branch and resetting lane"]
    T4 -->|"no"| T6["Integration or adopting attempt carries turns to main once"]
    T2 -->|"no (terminal unmerged, displaced, abandoned, or non-merging audit)"| T7["Acquire integration lock; append op: turn to main checkout meta/<id6>.jsonl and commit via aw commit --no-plan (before cutting fresh lane if displaced)"]
    T7 --> T8["Never merge or adopt the discarded lane"]
    T1 -->|"no (driver crashed)"| C1["aw runs import-turns <run-id> or aw <host> run resume"]
    C1 --> C2{"Run still live?"}
    C2 -->|"yes"| C3["Refuse import to avoid racing live driver"]
    C2 -->|"no"| C4["Read durable run records; check turn identity (run_id, item_position, attempt, turn_role, turn_index) against active lane or parked branch and main"]
    C4 --> C5{"Turn identity already present?"}
    C5 -->|"yes"| C6["Skip (idempotent, zero duplicates)"]
    C5 -->|"no"| C7["Append op: turn (outcome: interrupted if cut off) to active mergeable/adoptable lane or parked branch, else main under integration lock"]
```

## 6. Requirements

This table is the canonical declaration of this spec's requirements. All twelve requirements (`R-01` through `R-12`) are mandatory (`must`); this spec defines no optional (`should`) requirements.

| ID | Requirement | Section |
| --- | --- | --- |
| R-01 | **`op: finalize` registration and placement (OQ-18, OQ-29).** Move `finalize` from `artifact_meta.RESERVED_OPS` to `COVERED_OPS` with a registered schema in `OP_PAYLOAD_SCHEMAS`. `aw ipd finalize` must append exactly one `op: finalize` event for every plan it finalizes (artifact type `ipd`, orchestrators included) in the SAME `append` group as the `transition` to `executed`, written in the lane worktree during runner execution or in the checkout for a hand run. The sole path to `executed` without `op: finalize` is runner rollup retirement (`ipd_lifecycle.retire_orchestrator`, spec `95mon-hep29`), which applies only to an orchestrator (`plan_role == "orchestrator"`, or `plan_role` absent and `order == 0`). The writer and replay must refuse `op: finalize` on any non-`ipd` artifact, outside an append containing `transition` to `executed`, or on an already-terminal plan that was not reopened via `--allow-terminal-reopen`; a new non-orchestrator `transition` to `executed` without `op: finalize` must be refused (subject to R-10 historical replay compatibility). | 4 OQ-18, OQ-29; 5.3 |
| R-02 | **`op: finalize` payload fields (OQ-18).** Each `op: finalize` event must carry: (a) `changed_paths`: sorted list of `{path, change}` (plus `from_path` when `change == "renamed"`), with `change` in `("added", "modified", "deleted", "renamed")`, computed by git diff (with rename detection) from the begin-receipt base commit to the finalize tip (`HEAD` before the lifecycle commit), excluding the plan `.md` file and `meta/<id6>.jsonl`; finalize must refuse rather than invent empty `changed_paths` if the begin receipt or base commit is missing, and integration must never rewrite the event; (b) `scope_result` (`within`, `widened`, or `exceeded`), `out_of_scope_paths`, and `widened_paths` (lists of `{path, reason}` preserving `76hik-sih74` Section 5.5a widening reasons); replay sets `scope_result`, `out_of_scope_paths`, and `widened_paths` from `op: finalize` and projects `scope_exceptions`; (c) `items`: one object per `E-*` and `V-*` item in body order with `item_id`, `item_kind` (`execution` or `validation`), `validates` (list of `E-*` ids for V-items), and `execution_state` (`ipd_schema.EXEC_STATES`) or `result` (`ipd_schema.VALIDATION_RESULTS`), plus for each V-item a `verification` object `{evidence_present, evidence_digest, verifier_verdict, decided_by, decision}` where `evidence_present` uses `ipd_lint --phase pre-transition`'s non-empty `Observed evidence` predicate, `evidence_digest` is the 64-hex lowercase SHA-256 of `Observed evidence` normalized to Line Feed (LF) endings with trailing line whitespace stripped (or `null` when `evidence_present` is `false`), `verifier_verdict` is in `("agrees", "disagrees", "not-checked", "unrecognized")` (copying attempt-level `VERIFIED -> agrees`, `BLOCKED`/`CORRECTION_REQUIRED -> disagrees`, verifier ran with unrecognized verdict line -> `unrecognized`, and no verifier turn or hand finalize -> `not-checked` until verifier output is per-item), `decided_by` is in `("driver", "verifier", "human")` (hand finalize uses `human`), and `decision` is in `("verified", "refused", "accepted-with-override")`; no evidence prose may be stored in the log; (d) `turns`: sorted list of integer `seq` values of `op: turn` events already in the plan's log at finalize (`[]` if none). | 4 OQ-18; 5.1, 5.3 |
| R-03 | **`op: turn` registration, actor rule, and `turn_role` registry (OQ-20).** Move `turn` from `artifact_meta.RESERVED_OPS` to `COVERED_OPS` with a registered schema in `OP_PAYLOAD_SCHEMAS`. Append one `op: turn` event to the queue item's log (`id6`; for production turns, the spec or backlog item being graduated, never the produced plan) when each agent turn ends (or via crash import with `outcome: interrupted`). For `op: turn`, `actor.tool` must be the writing driver (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`, or the crash importer) and `actor.model` must be absent (the model that ran lives in payload key `model`). Payload fields: `turn_role` from the single-source closed registry enum shared with `agent_workflows/run_index.py::TURN_ROLES` `("execute", "verify", "correction", "carrier-verification", "gate-answer", "merge-conflict", "defect-reask", "questions-reask", "nogo-answer-reask", "combined-red", "spec-anchor", "hook-refusal", "audit", "review", "review-step", "produce")` mapped through one shared suffix mapper from session `log_suffix` and item action (`review-orchestrator-correction-N`, `set-correction-N`, `conformance-correction-N`, and unsuffixed `turn_correction_packet` attempts map to `correction`; `review-step-NN-<label>` including `-reask` and S6 pass `p02+` maps to `review-step`, deduplicating `34var-nim29`'s Prompt 1 pair `attempt-N.jsonl` + `attempt-N-review-step-01-<label>.jsonl` as one turn; `questions-reask` maps to `questions-reask`; `nogo-answer-reask` maps to `nogo-answer-reask`; Kiro `fresh-session` maps to the item's primary action role just like an unsuffixed main turn; every runner `log_suffix` must be registered); `turn_index` (1-based dispatch ordinal among turns of the same `turn_role` in `(run_id, item_position, attempt)` derived from durable run records, never filenames or timestamps, and shared with `agent_workflows/run_index.py::_extract_turn_steps` so 0-step turns preserve ordinals and `turns`/`turn_steps` joins never mis-align); `run_id`, `item_position`, `attempt`; `host` (registered runner host such as `oc`, `agy`, `kiro`, `codex`), `model`, `requested_model`, `variant`, `started_at` and `ended_at` (UTC ISO-8601 with `started_at <= ended_at`), `wall_seconds` (`>= 0`), `step_count` (integer `>= 0`); `tokens` `{input, output, cache_read, cache_write, reasoning, total}` (non-negative integers; omit unreported components rather than writing `0`; map single `cache` and Antigravity `cache_read_tokens` to `cache_read`, OpenCode `cache.read`/`cache.write` one-to-one, Antigravity `thinking_tokens` to `reasoning` while recording Antigravity `output_tokens` unchanged and deriving fallback `total` as `input + output` without double-counting thinking tokens, Codex `cached_input_tokens` to `cache_read` with uncached `input = max(0, input_tokens - cached_input_tokens)` and `reasoning_tokens` to `reasoning`, and Kiro/generic usage keys matching `agent_workflows/run_index.py`); optional `cost`, `cost_source`, `price_rate_set` (R-06); `outcome` in `("succeeded", "failed", "refused", "stalled", "interrupted")`; `items`, `attribution`, `attribution_errors` (R-05). Writer and replay must refuse duplicate `(run_id, item_position, attempt, turn_role, turn_index)` within a log. | 4 OQ-20; 5.1, 5.4 |
| R-04 | **Single-copy turn routing and idempotent crash import (OQ-23).** An attempt's `op: turn` events must live in exactly one active copy of the log: (a) during a normal run or while an unmerged lane remains adoptable (`try_adopt_fix_it_lane` or answer-resume via `resolve_prior_lane`), the driver appends `op: turn` to the lane worktree log and commits it on the lane branch so finalize and integration (or the adopting attempt) carry all turns to `main` once with no `seq` collision; (b) for a review parked on the shared review-sweep lane, the driver commits `op: turn` events on the lane before creating `aw/parked/<run_id>/<id6>` and resetting the lane, making the parked branch the active copy; (c) when an attempt ends without merging and its lane will not be merged or adopted (terminal unmerged attempt, displaced lane before cutting a fresh lane from `main`, abandoned/discarded lane, or non-merging `aw <host> audit`), the driver acquires the repository integration lock, appends the turns in the main checkout, commits via `aw commit --no-plan` (before cutting any fresh lane), and never merges or adopts that discarded lane; committed turn events are never removed from a lane log; (d) post-finalize turns (such as `merge-conflict` or `audit` on an executed plan) append after `op: finalize` and are not listed in its `turns` list; (e) `aw <host> run resume` and a standalone crash importer (`aw runs import-turns <run-id>`, final spelling set by the plan) must refuse to import a currently live run, inspect durable run records for ended or cut-off turns, check `(run_id, item_position, attempt, turn_role, turn_index)` across both the active lane/parked copy and `main`, and append each missing turn exactly once (cut-off turns with `outcome: interrupted`) to the active copy (or `main` under the integration lock when no active lane/parked copy remains). | 4 OQ-23; 5.4 |
| R-05 | **`AW-ITEM` per-item attribution (OQ-20).** Runner prompts for execute, verify, and correction turns must instruct the agent to emit `AW-ITEM: <id>` on its own line when starting work on an `E-*` or `V-*` item. The driver parses standalone `AW-ITEM: <id>` lines (outside fenced code blocks) through the shared parser used by `agent_workflows/run_index.py` anywhere in the turn without colliding with last-line markers (`AW-REVIEW: AGAIN\|DONE`, `AW-TIER:` of spec `34var-nim29`), charging subsequent model steps to that item until the next marker or turn end. Steps before the first marker, steps on non-checklist artifacts (spec/backlog production), and steps after an unknown item id (not present in the plan's checklist items) are charged to `unattributed`; each unknown item id increments `attribution_errors`. Any rounding or step-sum discrepancy versus host-recorded turn totals is absorbed into `unattributed` so item entries always sum exactly to the turn totals. Each `op: turn` event records `attribution: "self-reported"` and `items` entries `{item_id, step_count, tokens, wall_seconds}` (plus `cost` in the turn's currency whenever the turn carries `cost`). Every rendered per-item figure must be labelled `self-reported`. | 4 OQ-20; 5.1, 9 |
| R-06 | **Exact money amounts, currencies, and offline display conversion (OQ-20).** Every stored money value must be `{amount, currency}` where `amount` is a canonical non-negative base-10 decimal string (`^(0\|[1-9][0-9]*)(\.[0-9]+)?$`, never a JSON float and never scientific notation) formatted through the single-source formatter shared with `agent_workflows/run_index.py::format_canonical_decimal` and `currency` is a 3-letter uppercase ISO 4217 code (`^[A-Z]{3}$`). A bare JSON number from a host (such as `2.8295` or `5e-05`) must be converted via exact round-trip decimal formatting (for example `Decimal(repr(value))` formatted in fixed-point without rounding or scientific notation) with `currency: "USD"` and `cost_source: "host-recorded"`. A value computed from `run_analytics_pricing` carries `cost_source: "priced"` and `price_rate_set` naming the rate set (`price_rate_set` must be absent for `host-recorded`; `cost`, `cost_source`, and `price_rate_set` must all be omitted when no cost exists). Stored amounts are never converted. Display conversion to configured currencies reads exchange rates strictly from `.aw/config/` (final key fixed by the plan), makes zero network calls, refuses conversion when a required rate is absent, labels every converted figure `converted` with its rate, source, and date, and refuses to sum mixed-currency totals without a stated conversion. | 4 OQ-20; 9 |
| R-07 | **SQLite cache projections and `LOADER_VERSION` bump (OQ-18, OQ-20).** Add `changed_paths`, `plan_items`, `turns`, and `turn_items` (Section 5.2) to `artifact_meta.CACHE_TABLES_4_5A`, bump `artifact_meta.LOADER_VERSION` so existing `.aw/state/index.db` files rebuild cleanly, add an index on `changed_paths(path)` and a unique index on `turns(run_id, item_position, attempt, turn_role, turn_index)`, and project `scope_exceptions` from `op: finalize` alongside existing `checkpoint` and historical `45xew-rij49`-era `set` appends. When a plan is reopened and re-finalized, `changed_paths` retains rows keyed by `(id6, finalize_seq, path)` while `plan_items` and `ipd.scope_result` reflect the latest `op: finalize` event. | 5.1, 5.2 |
| R-08 | **Post-finalize evidence integrity check (`aw check meta`).** After a plan's `op: finalize` event, `aw check meta` must verify that every `E-*` and `V-*` item recorded in the latest `finalize` event still exists in the plan body (with no post-finalize item additions or deletions) and that each `V-*` item's normalized `Observed evidence` SHA-256 matches `evidence_digest` (and `evidence_present` agrees). Any mismatch must be reported as `evidence-changed-after-finalize`. The checker must never rewrite the plan body from the log. | 5.2, 5.3 |
| R-09 | **Gate and hook updates (`executed_transition_gate`, `meta_log_append_gate`, `artifact_meta`).** Update `agent_workflows/hooks/executed_transition_gate.py` (`_log_executed_append_verdict`) so a staged `transition` to `executed` is accepted when paired with `op: finalize` in the same append, or when the plan is an orchestrator (`plan_role == "orchestrator"`, or absent with `order == 0`) performing rollup retirement (`transition` to `executed` carrying `path` and no `op: finalize`), and refused otherwise (including a non-orchestrator `transition` to `executed` carrying only `path`). Keep `agent_workflows/hooks/meta_log_append_gate.py` accepting post-finalize `op: turn` appends on terminal plan logs (`_TERMINAL_FREE_OPS`) while refusing `op: finalize` on an already-terminal log without `--allow-terminal-reopen`. | 5.3, 8 |
| R-10 | **Backward compatibility with historical `45xew-rij49` logs.** Replay (`artifact_meta`) must continue to accept already-committed pre-`34yef-mak44` terminal logs without rewriting them: (a) pre-cutover `checkpoint` logs with `scope_exceeded_raw`/`out_of_scope_paths`; and (b) post-`45xew-rij49` / pre-`34yef-mak44` finalize appends (369 plans across 416 post-cutover `executed` transitions at review on 2026-12-28) whose `transition` to `executed` is paired with `op: set` of `scope_result`, `out_of_scope_paths`, and `widened_paths` and no `op: finalize`. For those historical logs, replay populates `scope_result` and `scope_exceptions`, leaves `changed_paths` empty, and keeps `plan_items` at `source: body`. The writer (`artifact_meta` append path) must refuse NEW `op: set` or `op: unset` of `scope_result`, `out_of_scope_paths`, or `widened_paths` once `op: finalize` ships. | 1, 2.2 N4, 8 |
| R-11 | **Query surface and documentation obligations.** Provide a clone-safe Command-Line Interface (CLI) query surface (final flags chosen by the implementing plan, extending or complementing `aw find --with-runs` / `aw show --with-runs` / `aw runs` views; `agent_workflows/run_index.py::query_artifact_runs` already reads `turns`, `turn_items`, `changed_paths`, and `plan_items` when present) answering "which plans changed file X", "which V-items were refused", and "median tokens and cost per V-item" (labelled `self-reported`) from `changed_paths`, `plan_items`, `turns`, and `turn_items`, without breaking `aw runs analyze`. Update runner prompt templates (`execute`, `verify`, `correction`) with the `AW-ITEM` instruction, the managed `AGENTS.md` block explaining `AW-ITEM` and `self-reported` figures, `docs/run-analytics.md` (per-host token mapping including Codex and Kiro, currencies, per-item figures), and CLI `--help` for every updated command. | 5.2, 8 |
| R-12 | **Security and privacy validation on tracked events.** Writer and replay validation for `op: finalize` and `op: turn` must enforce `artifact_meta` string-safety, leak-sanitizer, and path-safety checks: all `changed_paths`, `from_path`, `out_of_scope_paths`, and `widened_paths` paths must be repository-relative (no leading `/`, no `..`, no drive letters, no control characters); `reason` strings and `turn` metadata strings (`host`, `model`, `requested_model`, `variant`, `run_id`, `price_rate_set`) must pass leak-sanitizer and disallowed-control-character checks; and `op: turn` must never store `session_id`, `verify_session_id`, prompt bodies, `argv`, tool I/O, or absolute host paths. | 9 |

## 7. Acceptance criteria

Historical `45xew-rij49` acceptance IDs (`AC-35`, `AC-37`) are noted beside their successor IDs for traceability with backlog `20pic-dex34`.

| ID | Criterion | Requirements |
| --- | --- | --- |
| AC-01 (formerly `45xew-rij49` AC-35 part 1) | Pasted tests prove: finalizing a test plan (child or hand-finalized orchestrator) appends one `op: finalize` event in the same `append` as `transition` to `executed`, with git-computed `changed_paths` (begin base to finalize tip, excluding the plan `.md` and its log, with renames carrying `from_path`), `scope_result`, `out_of_scope_paths`, `widened_paths`, and `turns`. Writer and replay refuse `op: finalize` on a non-`ipd` artifact, outside a `transition` to `executed` append, on an already-terminal log without reopen, or when the begin receipt/base commit is missing; `ipd_lifecycle.retire_orchestrator` appends `transition` to `executed` with `path` and no `op: finalize` for an orchestrator (including absent `plan_role` with `order == 0`); and a new non-orchestrator `transition` to `executed` without `op: finalize` is refused by writer, replay, and `executed_transition_gate`. | R-01, R-02, R-09 |
| AC-02 (formerly `45xew-rij49` AC-35 part 2) | Pasted tests prove: `op: finalize` records one `items` entry per `E-*` and `V-*` item in body order; each `V-*` item carries `{evidence_present, evidence_digest, verifier_verdict, decided_by, decision}`; `VERIFIED` maps to `agrees`, `BLOCKED`/`CORRECTION_REQUIRED` map to `disagrees`, hand finalize records `not-checked` and `decided_by: human`, absent evidence yields `evidence_present: false` and `evidence_digest: null`, and no evidence prose appears anywhere in the JSONL log. | R-02 |
| AC-03 (formerly `45xew-rij49` AC-35 parts 3-4) | Pasted tests prove: (a) on a `git clone --depth 1` of a repository containing finalized plans, the CLI query surface answers "which plans changed file X" from `changed_paths` and "which V-items were refused" from `plan_items`; (b) editing a finalized V-item's `Observed evidence` or removing/adding an E/V item makes `aw check meta` report `evidence-changed-after-finalize` without rewriting the plan body; (c) reopening and re-finalizing a plan preserves both `finalize_seq` sets in `changed_paths` while updating `plan_items` and `scope_result` to the latest finalize. | R-07, R-08, R-11 |
| AC-04 (formerly `45xew-rij49` AC-37 part 1) | Pasted tests prove: every registered `turn_role` (including `conformance-correction-N -> correction`, `questions-reask`, `nogo-answer-reask`, Kiro `fresh-session -> item action`, and deduplicated `34var-nim29` Prompt 1 `review-step`) appends one `op: turn` event with `actor.tool` set to the driver/importer (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`, or importer) and `actor.model` absent; per-host token mapping handles OpenCode, Antigravity (output unchanged, no double-count in fallback total), Codex (`cached_input_tokens` subtracted from `input_tokens`), and Kiro; unreported token components are omitted from JSONL and `NULL` in SQLite (never `0`); multiple turns of the same role in one attempt get distinct 1-based dispatch-order `turn_index` values matching `turn_steps` (`agent_workflows/run_index.py::_extract_turn_steps`) even when an earlier turn of that role had 0 steps; duplicate `(run_id, item_position, attempt, turn_role, turn_index)` is refused; and an unregistered runner `log_suffix` fails the suffix-registry test. | R-03 |
| AC-05 (formerly `45xew-rij49` AC-37 part 1 routing/crash) | Pasted tests prove: (a) a lane turn reaches `main` once via integration; (b) a turn of an adoptable unmerged lane stays on that lane and reaches `main` once after adoption and integration; (c) a parked review's turns survive sweep-lane reset on `aw/parked/<run_id>/<id6>`; (d) a turn of a terminal unmerged, displaced, or non-merging `audit` attempt is committed in `main` under the integration lock (before cutting a fresh lane when displaced) and passes `meta_log_append_gate` on executed plans; (e) after a simulated driver crash, `aw runs import-turns` and `aw <host> run resume` append each missing turn once (`outcome: interrupted` if cut off), remain idempotent on repeat runs, and refuse to import a currently live run. | R-04, R-09 |
| AC-06 (formerly `45xew-rij49` AC-37 parts 2 & 5) | Pasted tests prove: (a) stored amounts are canonical base-10 decimal strings (no floats, no scientific notation even for `5e-05`) with 3-letter ISO 4217 currency codes; bare host numbers store `USD` + `cost_source: host-recorded` with no `price_rate_set`; priced values store `cost_source: priced` + `price_rate_set`; (b) display conversion to Euro (`EUR`) reads `.aw/config/` with zero network calls, names rate, source, and date, and labels output `converted`; (c) missing exchange rates and mixed-currency sums without a conversion are refused. | R-06 |
| AC-07 (formerly `45xew-rij49` AC-37 parts 3, 6, 7) | Pasted tests prove: (a) a session fixture with `AW-ITEM` markers (and final-line `AW-REVIEW: DONE`) produces `turn_items` summing exactly to turn token, wall-time, and cost totals, placing pre-marker steps and rounding residuals in `unattributed` and counting unknown ids in `attribution_errors`; (b) a query answers "median tokens and cost per V-item" and labels the result `self-reported`; (c) a pilot run measures and reports the `unattributed` step share. | R-05, R-07, R-11 |
| AC-08 | Pasted tests prove backward compatibility: replaying a repository containing pre-cutover checkpoints and post-`45xew-rij49` / pre-`34yef-mak44` finalize `op: set` appends (`scope_result`, `out_of_scope_paths`, `widened_paths` without `op: finalize`) succeeds, projects `scope_result` and `scope_exceptions`, leaves `changed_paths` empty and `plan_items` at `source: body`, while attempting to write a NEW `op: set`/`unset` of those three fields is refused; bumping `LOADER_VERSION` rebuilds an older `log_v10` `index.db` cleanly; and `aw runs analyze` output on a fixture run does not regress. | R-07, R-10, R-11 |
| AC-09 | Pasted tests prove security and privacy validation: `op: finalize` refuses absolute paths, `..` traversal, control characters, and leak-sanitizer hits in `changed_paths`, `from_path`, `out_of_scope_paths`, and `widened_paths`; `op: turn` refuses leak-sanitizer hits, disallowed control characters, and forbidden keys (`session_id`, `verify_session_id`, `argv`, prompt text, or absolute host paths). | R-12 |
| AC-10 | Diff and CLI verification confirm: execute/verify/correction runner prompts carry the `AW-ITEM` instruction, the managed `AGENTS.md` block (`python3 -m tools.regen_agents_block --check` clean) explains `AW-ITEM` and `self-reported` figures, `docs/run-analytics.md` documents per-host token mapping, currencies, and per-item figures, and updated CLI `--help` outputs describe the new commands/flags. | R-11 |

## 8. Compatibility, migration, and integration boundaries

- **Post-`45xew-rij49` repository state (cutover already landed):** The legacy bullet-block format was retired on 2026-12-03 (`metadata_schema: 2` in `.aw/config/project.json`). All new work targets log-format repositories directly; 369 already-finalized logs (measured 2026-12-28 across 416 post-cutover `executed` transitions) carry `45xew-rij49`-era finalize `op: set` appends (`scope_result`, `out_of_scope_paths`, `widened_paths`) and are grandfathered in replay (R-10).
- **Compatibility with `76hik-sih74` (runner run-and-verify):** `op: finalize` replaces the temporary finalize `op: set` (and legacy `Scope-Exceeded` bullet) while preserving `76hik-sih74` Section 5.5a widening reasons; finalize copies the attempt-level verifier verdict to each V-item until verifier output becomes per-item; all registered host drivers (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`) write `op: turn` events through shared runner logic.
- **Compatibility with `95mon-hep29` (`implemented`, orchestrator retirement):** `ipd_lifecycle.retire_orchestrator` remains the only path to `executed` without `op: finalize`, gated by the orchestrator rule (`plan_role == "orchestrator"`, or absent with `order == 0`) in writer, replay, and `executed_transition_gate`.
- **Compatibility with `34var-nim29` (`implemented`, tiered plan review):** Multi-step review Prompt 1 (`attempt-N.jsonl` copied to `attempt-N-review-step-01-<label>.jsonl`) is recorded as a single `review-step` turn; `AW-ITEM` markers are read anywhere in the turn and never collide with last-line `AW-REVIEW:` or `AW-TIER:` markers.
- **Boundary and single-source parity with `54kat-nex28` (`implemented`, run index):** `34yef-mak44` owns tracked `op: finalize` and `op: turn` events and cache tables `changed_paths`, `plan_items`, `turns`, and `turn_items`. `54kat-nex28` already shipped the nine local run-tree tables (`agent_workflows/run_index.py`, including `turn_steps`, whose PK joins `turns` on `turn_steps.attempt_no = turns.attempt` alongside `(run_id, item_position, turn_role, turn_index)`) and migrated `aw runs analyze` onto `.aw/state/index.db`. `agent_workflows/run_index.py::query_artifact_runs` already reads `turns`, `turn_items`, `changed_paths`, and `plan_items` when present (preserving `plan_items.source` as `record_source` while tagging rows `source: tracked`). Implementation of `34yef-mak44` must share one canonical implementation with `agent_workflows/run_index.py` for `TURN_ROLES`, suffix-to-role mapping, `AW-ITEM` marker parsing (adding plan-checklist ID lookup for `attribution_errors`), and `format_canonical_decimal`, and must align `agent_workflows/run_index.py::_extract_turn_steps` to dispatch-order `turn_index` assignment across 0-step turns so joins never mis-align.
- **Delegated implementation-plan choices:** The implementing plan Set (carried by backlog `20pic-dex34`) fixes: (1) final CLI spelling of `aw runs import-turns`; (2) exact `.aw/config/` key for currency conversion rates; (3) whether `state.json` or `events.jsonl` is the primary dispatch-order source for `turn_index`; (4) whether verifier output changes from attempt-level to per-item verdicts; (5) exact CLI query flags for `changed_paths`, `plan_items`, and per-item cost queries; and (6) the runner prompt files edited for `AW-ITEM` plus pilot measurement of the `unattributed` share.

## 9. Honest limits and security boundaries

- **Tracked log growth:** Each executed plan's `.aw/records/meta/<id>.jsonl` log gains one `op: turn` event per agent turn (with its `items` list) and one `op: finalize` event (with its `changed_paths` and `items` lists). Logs grow larger than `45xew-rij49`'s early small-log assumption; the implementing plan must measure typical byte growth and write cost on a representative executed Set.
- **Per-item cost is self-reported (OQ-20):** Splitting a turn's tokens, cost, and time by `E-*` or `V-*` item relies on the agent emitting `AW-ITEM` markers. An agent can forget, mislabel, or interleave items, and pre-marker work lands in `unattributed`. Per-item splits are estimates and must always be labelled `self-reported`; host-recorded turn totals are unaffected.
- **Cost accuracy is bounded by the host and price table:** Hosts that record no cost (such as Antigravity today) yield turns with tokens and wall time but `NULL` `cost_amount`. Priced values depend on the active `price_rate_set`, and converted displays are only as accurate as the configured offline exchange rate and its date.
- **Finalize summarizes; it does not authenticate truth:** `changed_paths` is git-computed between the begin-receipt base commit and finalize tip, so it reliably reflects lane edits before merge (differences introduced only during merge conflict resolution are reported by the integration gate, not rewritten into `op: finalize`). V-item `decision` and `verifier_verdict` record what driver and verifier concluded; `evidence_digest` proves only that `Observed evidence` text has not changed since finalize, not that its claims are true (`76hik-sih74` Section 6.1).
- **Security, privacy, and local-hook limits:** Tracked logs must never carry session IDs, prompt bodies, command lines (`argv`), tool I/O, evidence prose, secrets, or machine-local absolute paths (enforced by R-12). Local git hooks (`executed_transition_gate`, `meta_log_append_gate`) are opt-in local prevention bypassable with `--no-verify`; portable enforcement lives in `aw check meta` and CI. Exchange-rate conversion is strictly offline from `.aw/config/` and never invokes the network.

## 10. Open questions

One blocking question (`OQ-31`, finding `SR-010`) is open and stored as a structured `aw.question/v2` record in `.aw/records/meta/34yef-mak44.jsonl` (inspect with `aw oq show 34yef-mak44 OQ-31`). The four foundational design questions (`OQ-18`, `OQ-20`, `OQ-23`, and `OQ-29`, Section 4) remain preserved as resolved in `45xew-rij49` rounds 15 to 18, and implementation choices listed under "Delegated implementation-plan choices" in Section 8 remain delegated to the implementing plan Set (`20pic-dex34`).

- **`OQ-31` (blocking, `owner: maintainer`, `finding: SR-010`):** On 2026-12-06, the maintainer deferred `34yef-mak44` with `gate_summary: "Revisit tracked turn/AW-ITEM cost scope after local run index 54kat-nex28 ships"`. Spec `54kat-nex28` shipped on 2026-12-21 (`89d59401b`) and returned `34yef-mak44` to `reviewed` for maintainer revisit. Before approval, the maintainer must decide whether to (1) split `34yef-mak44` so `op: finalize` ships here and tracked `op: turn` / `AW-ITEM` moves to a separate spec (recommended, strength: `medium`), (2) keep full scope as written, or (3) narrow `34yef-mak44` to `op: finalize` only and retire tracked `op: turn` / `AW-ITEM` cost tracking.

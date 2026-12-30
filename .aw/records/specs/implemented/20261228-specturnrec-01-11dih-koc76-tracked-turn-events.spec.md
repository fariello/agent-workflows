---
id: 11dih-koc76
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/11dih-koc76.jsonl; use `aw show 11dih-koc76`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Tracked turn events, AW-ITEM per-item cost, and currencies

## Scope

Tracked `op: turn` events recording agent turn tokens, wall time, exact decimal money amounts with currencies, `AW-ITEM` self-reported per-item splits, `turns` and `turn_items` SQLite cache tables, and single-copy turn routing with idempotent crash import; split from `34yef-mak44` on 2026-12-28 per maintainer decision on `OQ-31`.

## 0. Purpose, relation to neighbor specs, and dependencies

This spec was split from spec `34yef-mak44` (finalize execution record, `reviewed`) on 2026-12-28 on the maintainer's resolution of `OQ-31` (originally split from `45xew-rij49`, now `implemented`, on 2026-11-01). It owns the git-tracked per-turn and per-item execution telemetry: the `op: turn` event payload, `AW-ITEM` self-reported per-item attribution, exact decimal money amounts and offline currency conversion, single-copy lane/main turn routing and crash import, the SQLite cache tables `turns` and `turn_items`, and their acceptance criteria.

Dependencies and directions:

- **Depends on `45xew-rij49` (`implemented`):** Builds on `45xew-rij49`'s append-only metadata log (`.aw/records/meta/<id>.jsonl`), `append` group key, op registry (`agent_workflows/artifact_meta.py`), and local SQLite cache (`.aw/state/index.db`). Direction: `11dih-koc76` depends on `45xew-rij49`; `45xew-rij49` does not depend on `11dih-koc76`.
- **Coordinated with `34yef-mak44` (`reviewed`, finalize execution record):** `34yef-mak44` owns `op: finalize`, `changed_paths`, `plan_items`, post-finalize evidence integrity (`aw check meta`), and `executed_transition_gate`. When both specs are implemented, `op: finalize` records the `turns` sequence list of pre-finalize `op: turn` events already in the log (`[]` before `11dih-koc76` lands), and `turn_items` links to `plan_items`. Direction: `11dih-koc76` and `34yef-mak44` are independently implementable in either order.
- **Coordinated with `54kat-nex28` (`implemented`, run index, commit `89d59401b`):** `54kat-nex28` owns the read-only SQLite index (`agent_workflows/run_index.py`) of the local gitignored runs tree (`.aw/records/runs/`), including `turn_steps` and migrating `aw runs analyze` onto `.aw/state/index.db`. Direction: `54kat-nex28`'s `turn_steps` table joins onto `turns` via `turn_steps.attempt_no = turns.attempt` alongside `(run_id, item_position, turn_role, turn_index)`, and `agent_workflows/run_index.py::query_artifact_runs` already reads `turns` and `turn_items` when present. `11dih-koc76` shares canonical role, `AW-ITEM`, and decimal-formatting logic with `agent_workflows/run_index.py` (Guiding Principle 8) and aligns `turn_role` (including unsuffixed `turn_correction_packet` retries, `inject-<N>`, `validate`, and `nogo-answer-reask`) and `turn_index` assignment across 0-step turns.
- **Constrained by `76hik-sih74` (`approved`), `34var-nim29` (`implemented`), and `21bis-mex58` (`implemented`):** Preserves `76hik-sih74` runner turn dispatch across all registered hosts (`oc`, `agy`, `kiro`, `codex`), `34var-nim29` multi-step review session pairing and final-line markers, and `21bis-mex58` adoptable answer-resume lanes (`resolve_prior_lane`).
- **Release posture:** Does not gate release 2.0.0 (inherits the 2026-11-01 maintainer ruling on `34yef-mak44`).

## 1. Problem

Spec `45xew-rij49` (`metadata_schema: 2`, migrated 2026-12-03) moved artifact metadata and lifecycle history into tracked append-only JSON Lines (JSONL) logs under `.aw/records/meta/<id>.jsonl` and reserved `turn` in `artifact_meta.RESERVED_OPS`. Spec `54kat-nex28` (implemented 2026-12-21) indexed local gitignored run directories into `.aw/state/index.db` (`turn_steps`, `runs`, `run_items`, `attempts`), which serves single-machine analytics. Two clone-survival gaps remain:

1. **Turn token, wall-time, and cost totals are local-only.** Host session logs and `state.json` live under gitignored `.aw/records/runs/` (measured at split on 2026-10-26: 3,752 recorded attempts, tokens on 3,291, cost on 2,220, and roughly 1,040 verify sessions; one execute attempt had 2,164 steps). A fresh clone or another machine cannot query turn cost, duration, or token usage across plans, and hosts store costs as bare floating-point numbers without currency codes.
2. **Per-item cost and time attribution is not yet prompted or tracked.** Runner prompts do not instruct agents to emit `AW-ITEM: <id>` markers, and no tracked per-item totals survive a clone, so maintainers on a fresh checkout cannot measure typical `V-*` verification cost or tokens and time spent per `E-*` item.

## 2. Goals and non-goals

### 2.1 Goals

- G1. Record one tracked `op: turn` event per agent turn that acts on a queue item, preserving exact host-reported token components, wall time, exact decimal money amounts with ISO 4217 currency codes, and crash-resilient single-copy delivery across isolated lanes and `main`.
- G2. Record self-reported per-item token, time, and cost splits (`AW-ITEM: <id>`) in `op: turn` events and project `turns` and `turn_items` into `.aw/state/index.db`.
- G3. Share one canonical implementation with `agent_workflows/run_index.py` for `TURN_ROLES`, suffix-to-role and action-to-role mapping (including unsuffixed `turn_correction_packet` retries), `AW-ITEM` marker parsing, canonical decimal formatting, and dispatch-order `turn_index` assignment across 0-step turns so `turns` and `turn_steps` joins never mis-align.

### 2.2 Non-goals

- N1. Recording `op: finalize`, `changed_paths`, `plan_items`, post-finalize evidence integrity checks (`evidence-changed-after-finalize`), or `executed_transition_gate` updates. Those remain in sibling spec `34yef-mak44`.
- N2. Indexing per-model-step rows (`turn_steps`) or other local run-directory tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `run_files`) or migrating `aw runs analyze` onto SQLite. Those are owned by implemented sibling spec `54kat-nex28`. (This spec amends `45xew-rij49` non-goal N4 for tracked per-turn and per-item totals only.)
- N3. Converting money amounts at storage time or fetching exchange rates over the network (`45xew-rij49` constraint C8: zero runtime network calls).
- N4. Retroactively backfilling `op: turn` events into already-committed terminal `.aw/records/meta/<id>.jsonl` logs from before this spec lands (`45xew-rij49` OQ-30).

## 3. Terms

| Term | Meaning in this spec |
| --- | --- |
| `id6` (artifact identifier) | The stable artifact identifier used as the log filename stem (`meta/<id>.jsonl`) and SQLite key column `id6`. Accepts both canonical `id10` identifiers (current issuance mode in `.aw/config/project.json`) and legacy 6-character base36 identifiers (`artifact_core.is_valid_artifact_id`). |
| Turn, turn event | One agent session that acted on a queue item (execute, verify, correction, review, audit, or production), and the tracked `op: turn` event recording its tokens, time, and cost (OQ-20, OQ-23). |
| Adoptable lane | An unmerged worktree lane that a subsequent attempt can take over (`runner_shared.try_adopt_fix_it_lane` or the `21bis-mex58` answer-resume path via `answer_resume`, `resume_with_answers`, and `runner_shared.resolve_prior_lane`). |
| Crash importer | The recovery command (`aw runs import-turns <run-id>`, final spelling fixed by the implementing plan) and `aw <host> run resume` hook that append missing `turn` events from local run records after a driver crash, exactly once per turn. |
| `AW-ITEM` marker | A standalone line `AW-ITEM: <E-nn or V-nn>` emitted by an agent when starting work on a checklist item. Following model steps are charged to that item; steps before the first marker or after an unknown id go to `unattributed`. Per-item figures are always labelled `self-reported`. |
| Amount | A money value stored as `{amount, currency}` where `amount` is an exact base-10 decimal string (never a binary float and never scientific notation) and `currency` is a 3-letter uppercase ISO 4217 code, never converted at storage time. |

## 4. Maintainer decisions (preserved from 45xew-rij49 rounds 15 to 16 and 34yef-mak44 OQ-31)

The two foundational turn decisions below were resolved by the maintainer via `/askme` in `45xew-rij49`, and the split into this separate spec was resolved on 2026-12-28 via `34yef-mak44` `OQ-31`.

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

### Split origin (`34yef-mak44` OQ-31, 2026-12-28)

- Status: resolved
- Owner: maintainer
- Resolution: RESOLVED 2026-12-28 by the user via runner `aw.question/v2` (`34yef-mak44` `OQ-31`): Split `34yef-mak44`: keep `op: finalize` in `34yef-mak44` and move tracked `op: turn` / `AW-ITEM` to this separate spec (`11dih-koc76`). No reason was given.

## 5. Entities, schemas, and flows

### 5.1 Entity-relationship diagram

Both tracked turn cache tables (`TURNS` and `TURN_ITEMS`) are populated from tracked `op: turn` log events so they survive a shallow clone.

```mermaid
erDiagram
    ARTIFACTS["ARTIFACTS (from spec 45xew-rij49)"] {
        text id6 PK "Stable artifact id (canonical id10 or legacy id6)."
    }
    PLAN_ITEMS["PLAN_ITEMS (from spec 34yef-mak44, optional)"] {
        text id6 PK, FK "The plan."
        text item_id PK "Item id as written, for example E-03 or V-03."
    }
    TURNS["TURNS: one row per tracked turn event on a queue item."] {
        text id6 PK, FK "The artifact the turn acted on."
        int seq PK, FK "seq of the turn event."
        text run_id "Run identifier. Joins to RUNS when local run records exist."
        int item_position "Queue position of the item in that run."
        int attempt "Queue-item attempt number."
        text turn_role "Closed role enum derived from log_suffix and item action (R-01)."
        int turn_index "1-based dispatch ordinal among turns of the same turn_role in the attempt."
        text host "Registered runner host, for example oc, agy, kiro, or codex."
        text model "Model that actually ran; NULL if unrecorded."
        text requested_model "Model requested before any fallback; NULL if unrecorded."
        text variant "Effort level or variant; NULL if unrecorded."
        text started_at "Coordinated Universal Time (UTC) ISO-8601 start timestamp."
        text ended_at "UTC ISO-8601 end timestamp; NULL if cut off without an observed end timestamp."
        real wall_seconds "Elapsed wall time in seconds; NULL if ended_at is NULL."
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
        int tokens_total "Total tokens charged to the item; sums to turn total; NULL if unreported."
        text cost_amount "Exact decimal cost charged to the item; NULL when turn cost is NULL."
        text cost_currency "Same ISO 4217 code as the turn; NULL when turn cost is NULL."
        real wall_seconds "Wall time in seconds charged to the item; NULL when turn wall_seconds is NULL."
    }
    ARTIFACTS ||--o{ TURNS : "was worked on in"
    TURNS ||--|{ TURN_ITEMS : "split by item"
    PLAN_ITEMS |o--o{ TURN_ITEMS : "was charged"
```

### 5.2 SQLite cache tables

Both tables are added to `artifact_meta.CACHE_TABLES_4_5A` alongside a `LOADER_VERSION` bump (currently `"log_v10"` in `agent_workflows/artifact_meta.py`) so pre-existing `.aw/state/index.db` caches rebuild cleanly on upgrade.

| Table | Primary Key (PK) and columns | Semantics and indexing |
| --- | --- | --- |
| `turns` | PK `(id6, seq)`; `run_id`, `item_position`, `attempt`, `turn_role`, `turn_index`, `host`, `model`, `requested_model`, `variant`, `started_at`, `ended_at`, `wall_seconds`, `step_count`, `tokens_input`, `tokens_output`, `tokens_cache_read`, `tokens_cache_write`, `tokens_reasoning`, `tokens_total`, `cost_amount`, `cost_currency`, `cost_source`, `price_rate_set`, `outcome`, `attribution_errors` | One row per tracked `op: turn` event (OQ-20). Survives a clone. Token columns and absent optional metadata (`model`, `requested_model`, `variant`, `ended_at`, `wall_seconds`) are `NULL` (never `0` or empty string) when unreported. Unique on `(run_id, item_position, attempt, turn_role, turn_index)`, which joins `turn_steps(run_id, item_position, attempt_no, turn_role, turn_index)` in sibling spec `54kat-nex28` (`turns.attempt = turn_steps.attempt_no`). |
| `turn_items` | PK `(id6, turn_seq, item_id)`; `step_count`, `tokens_input`, `tokens_output`, `tokens_cache_read`, `tokens_cache_write`, `tokens_reasoning`, `tokens_total`, `cost_amount`, `cost_currency`, `wall_seconds` | Self-reported per-item split of one turn (OQ-20). `item_id` is an `E-*` or `V-*` id or `unattributed`. Every turn (including a 0-step turn) has at least one `unattributed` row when no checklist items were charged; unreported token components (including `tokens_total`) are `NULL` (never `0`). Every rendered figure must be labelled `self-reported`. |

### 5.3 Turn event routing and crash-import flow

```mermaid
flowchart TD
    T0["Agent turn ends on queue item (id6)"] --> T1{"Driver running normally?"}
    T1 -->|"yes"| T2{"Attempt will merge or lane remains adoptable?"}
    T2 -->|"yes (normal or adoptable fix-it / answer-resume lane)"| T3["Append op: turn to lane worktree meta/<id6>.jsonl and commit on lane branch"]
    T3 --> T4{"Parked on shared review-sweep lane?"}
    T4 -->|"yes"| T5["Commit turns on lane before creating aw/parked/<run_id>/<id6> branch and resetting lane"]
    T4 -->|"no"| T6["Integration or adopting attempt carries turns to main once"]
    T2 -->|"no (terminal unmerged, displaced, abandoned, or non-merging aw <host> run audit)"| T7["Acquire integration lock; append op: turn to main checkout meta/<id6>.jsonl and commit via aw commit --no-plan (before cutting fresh lane if displaced)"]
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

All eight requirements (`R-01` through `R-08`) are mandatory (`must`); this spec defines no optional (`should`) requirements. Former `34yef-mak44` requirement IDs are noted for traceability.

| ID | Requirement | Section |
| --- | --- | --- |
| R-01 (formerly `34yef-mak44` R-03) | **`op: turn` registration, actor rule, and `turn_role` registry (OQ-20).** Move `turn` from `artifact_meta.RESERVED_OPS` to `COVERED_OPS` with a registered schema in `OP_PAYLOAD_SCHEMAS`. `op: turn` is accepted on tracked artifact logs whose type can be queued by a runner (`ipd`, `spec`, `backlog`, `prompt`, `research` in `artifact_meta.SUPPORTED_TYPES`) and refused on unknown types. Drivers append one `op: turn` event to the queue item's log (`id6`; for production turns, the spec or backlog item being graduated, never the produced plan) when each agent turn ends (or via crash import with `outcome: interrupted`), and skip untracked ad-hoc prompt runs (`artifact_type: "adhoc-prompt"`, `id6: "adhoc0"` from `runner_shared.initialize_adhoc_prompt_run`). For `op: turn`, `actor.tool` must be the writing driver (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`, or the crash importer) and `actor.model` must be absent (the model that ran lives in payload key `model`). Payload key `turn_role` must use the single-source closed registry enum shared with `agent_workflows/run_index.py::TURN_ROLES`: `("execute", "verify", "correction", "carrier-verification", "gate-answer", "merge-conflict", "defect-reask", "questions-reask", "nogo-answer-reask", "combined-red", "spec-anchor", "hook-refusal", "audit", "review", "review-step", "produce")`. Map every session `log_suffix` and item action through one shared mapper: `review-orchestrator-correction-N`, `set-correction-N`, `conformance-correction-N`, and unsuffixed `turn_correction_packet` retry attempts (identified from the prior attempt's `turn_correction` record in `state.json`) map to `correction`; `review-step-NN-<label>` (including `-reask`, `split`, and S6 pass `p02+`) maps to `review-step`, deduplicating `34var-nim29`'s Prompt 1 pair `attempt-N.jsonl` + `attempt-N-review-step-01-<label>.jsonl` as one turn; `questions-reask` maps to `questions-reask`; `nogo-answer-reask` maps to `nogo-answer-reask`; Kiro `fresh-session` and mid-run operator prompt injection `inject-<N>` (`runner_shared._run_turn_with_prompt_injection`) map to the item's primary action role just like an unsuffixed main turn; unsuffixed `item_action == "validate"` (`runner_shared.build_validate_prompt`) maps to `audit`; and every runner `log_suffix` must be registered. Payload key `turn_index` is the 1-based dispatch ordinal among turns of the same `turn_role` in `(run_id, item_position, attempt)` derived from durable run records (never filenames or timestamps). Share both role mapping (including `turn_correction_packet` retries) and dispatch-order `turn_index` assignment with `agent_workflows/run_index.py::_extract_turn_steps` so 0-step turns preserve ordinals and `turns`/`turn_steps` joins never mis-align. Other required payload keys: `run_id`, `item_position`, `attempt`, `host` (registered runner host such as `oc`, `agy`, `kiro`, `codex`), `started_at` (UTC ISO-8601), `step_count` (integer `>= 0`), `outcome` in `("succeeded", "failed", "refused", "stalled", "interrupted")`, `items`, `attribution`, and `attribution_errors` (R-03). Optional payload keys (omitted in JSONL and `NULL` in SQLite when absent): `model`, `requested_model`, `variant`; `ended_at` (UTC ISO-8601 with `started_at <= ended_at` whenever present; for cut-off `outcome: interrupted` turns, set to the last observed event/step timestamp if `>= started_at`, or omitted when none exists); `wall_seconds` (`>= 0`, omitted when `ended_at` is absent); `tokens` `{input, output, cache_read, cache_write, reasoning, total}` (non-negative integers; omit unreported components rather than writing `0`; map single `cache` and Antigravity `cache_read_tokens` to `cache_read`, OpenCode `cache.read`/`cache.write` one-to-one, Antigravity `thinking_tokens` to `reasoning` while recording Antigravity `output_tokens` unchanged and deriving fallback `total` as `input + output` without double-counting thinking tokens, Codex `cached_input_tokens` to `cache_read` with uncached `input = max(0, input_tokens - cached_input_tokens)` and `reasoning_tokens` to `reasoning`, and Kiro/generic usage keys matching `agent_workflows/run_index.py`); and `cost`, `cost_source`, `price_rate_set` (R-04). Writer and replay must refuse duplicate `(run_id, item_position, attempt, turn_role, turn_index)` within a log. | 4 OQ-20; 5.1, 5.3 |
| R-02 (formerly `34yef-mak44` R-04) | **Single-copy turn routing and idempotent crash import (OQ-23).** An attempt's `op: turn` events must live in exactly one active copy of the log. (a) During a normal run or while an unmerged lane remains adoptable (`try_adopt_fix_it_lane`, answer-resume via `resolve_prior_lane`, or a `fail-merge` attempt that keeps `preserved_branch`), the driver appends `op: turn` to the lane worktree log and commits it on the lane branch so finalize and integration (or the adopting attempt) carry all turns to `main` once with no `seq` collision (leaving `main` HEAD unchanged on `fail-merge`; maintainer ruling 2026-12-30). (b) For a review parked on the shared review-sweep lane, the driver commits `op: turn` events on the lane before creating `aw/parked/<run_id>/<id6>` and resetting the lane, making the parked branch the active copy. (c) When an attempt ends without merging and its lane will not be merged, preserved, or adopted (terminal unmerged attempt with no preserved branch, displaced lane before cutting a fresh lane from `main`, abandoned/discarded lane, or non-merging `aw <host> run audit`), the driver acquires the repository integration lock, appends the turns in the main checkout, commits via `aw commit --no-plan` (before cutting any fresh lane), and never merges or adopts that discarded lane; committed turn events are never removed from a lane log. (d) Post-finalize turns (such as `merge-conflict` or `audit` on an executed plan) append after `op: finalize` (or after the terminal `transition` to `executed`) and are not listed in `op: finalize`'s `turns` list. (e) `aw <host> run resume` and a standalone crash importer (`aw runs import-turns <run-id>`, final spelling set by the plan) must refuse to import a currently live run, skip untracked `adhoc-prompt` runs cleanly, inspect durable run records for ended or cut-off turns, check `(run_id, item_position, attempt, turn_role, turn_index)` across both the active lane/parked copy and `main`, and append each missing turn exactly once (cut-off turns with `outcome: interrupted`) to the active copy (or `main` under the integration lock when no active lane/parked copy remains). | 4 OQ-23; 5.3 |
| R-03 (formerly `34yef-mak44` R-05) | **`AW-ITEM` per-item attribution (OQ-20).** Runner prompts for execute, verify, and correction turns must instruct the agent to emit `AW-ITEM: <id>` on its own line when starting work on an `E-*` or `V-*` item. The driver parses standalone `AW-ITEM: <id>` lines (outside fenced code blocks) through the shared parser used by `agent_workflows/run_index.py` anywhere in the turn without colliding with last-line markers (`AW-REVIEW: AGAIN\|DONE`, `AW-TIER:` of spec `34var-nim29`), charging subsequent model steps to that item until the next marker or turn end. Steps before the first marker, steps on non-checklist artifacts (spec/backlog production or tracked prompts), and steps after an unknown item id (not present in the plan's checklist items) are charged to `unattributed`; each unknown item id increments `attribution_errors`. Any rounding or step-sum discrepancy versus host-recorded turn totals is absorbed into `unattributed` so item entries always sum exactly to the turn totals. Every `op: turn` event (including a 0-step turn) records `attribution: "self-reported"` and at least one `items` entry (`unattributed` when no checklist item received steps). Each `items` entry carries `{item_id, step_count}` plus: `wall_seconds` whenever the turn carries `wall_seconds`; `tokens` containing only the token components reported at the turn level (omitted/`NULL` when unreported, never `0`, summing across `items` to the turn total for each reported component); and `cost` as `{amount, currency}` in the turn's currency whenever the turn carries `cost` (omitted/`NULL` otherwise). When a turn carries `cost_source: "priced"`, per-item costs sum the per-step priced values (absorbing any residual into `unattributed`), or charge the turn's cost to `unattributed` when per-step tokens are unavailable so no per-item shares are invented. Every rendered per-item figure must be labelled `self-reported`. | 4 OQ-20; 5.1, 9 |
| R-04 (formerly `34yef-mak44` R-06) | **Exact money amounts, currencies, and offline display conversion (OQ-20).** Every stored money value (both turn `cost` and `items[].cost`) must be `{amount, currency}` where `amount` is a canonical non-negative base-10 decimal string (`^(0\|[1-9][0-9]*)(\.[0-9]*[1-9])?$`, never a JavaScript Object Notation (JSON) float, never scientific notation, and with redundant trailing fractional zeros stripped, for example `5e-05 -> "0.00005"`, `1.50 -> "1.5"`, `0.0 -> "0"`) formatted through the single-source formatter shared with `agent_workflows/run_index.py::format_canonical_decimal`, and `currency` is a 3-letter uppercase ISO 4217 code (`^[A-Z]{3}$`). Convert a bare JSON number from a host (such as `2.8295` or `5e-05`) via exact round-trip decimal formatting (`Decimal(repr(value))` formatted in fixed-point without rounding or scientific notation) with `currency: "USD"` and `cost_source: "host-recorded"`. A value computed from `run_analytics_pricing` carries `cost_source: "priced"` and `price_rate_set` naming the rate set; `price_rate_set` must be absent for `host-recorded`, and `cost`, `cost_source`, and `price_rate_set` must all be omitted when no cost exists. Stored amounts are never converted. Display conversion to configured currencies reads exchange rates strictly from `.aw/config/` (final key fixed by the plan), makes zero network calls, refuses conversion when a required rate is absent, labels every converted figure `converted` with its rate, source, and date, and refuses to sum mixed-currency totals without a stated conversion. | 4 OQ-20; 9 |
| R-05 (formerly `34yef-mak44` R-07 turn tables) | **SQLite cache projections and `LOADER_VERSION` bump (OQ-20).** Add `turns` and `turn_items` (Section 5.2) to `artifact_meta.CACHE_TABLES_4_5A`, bump `artifact_meta.LOADER_VERSION` so existing `.aw/state/index.db` files rebuild cleanly, and add a unique index on `turns(run_id, item_position, attempt, turn_role, turn_index)`. If two distinct artifact logs contain a conflicting `(run_id, item_position, attempt, turn_role, turn_index)` during cache load, report the conflict as a metadata defect rather than failing cache rebuild with an unhandled SQLite error. | 5.1, 5.2 |
| R-06 (formerly `34yef-mak44` R-09 turn hook) | **Terminal-log hook preservation (`meta_log_append_gate`).** Keep `agent_workflows/hooks/meta_log_append_gate.py` accepting post-finalize `op: turn` appends on terminal plan logs (`_TERMINAL_FREE_OPS`) and non-`ipd` terminal logs once `turn` moves from `RESERVED_OPS` to `COVERED_OPS` (and update stale `34yef-mak44` comments referencing `turn` to `11dih-koc76`). | 5.3, 8 |
| R-07 (formerly `34yef-mak44` R-11 turn surface) | **Query surface and documentation obligations.** Provide a clone-safe Command-Line Interface (CLI) query surface (final flags chosen by the implementing plan, extending or complementing `aw show --with-runs` / `aw find --with-runs` / `aw runs` views; `agent_workflows/run_index.py::query_artifact_runs` already reads `turns` and `turn_items` when present) answering "median tokens and cost per V-item" (labelled `self-reported`) from `turns` and `turn_items`, without breaking `aw runs analyze`. Update runner prompt templates (`execute`, `verify`, `correction`) with the `AW-ITEM` instruction, the managed `AGENTS.md` block explaining `AW-ITEM` and `self-reported` figures, `docs/run-analytics.md` (per-host token mapping including Codex and Kiro, currencies, per-item figures, and updating `turn_steps`/`turns`/`turn_items` citations from `34yef-mak44` to `11dih-koc76`), and CLI `--help` for every updated command. | 5.2, 8 |
| R-08 (formerly `34yef-mak44` R-12 turn privacy) | **Security and privacy validation on tracked `op: turn` events.** Writer validation (`artifact_meta.validate_new_events`) for `op: turn` must enforce `artifact_meta` string-safety, absolute-path refusal, and leak-sanitizer checks (`_check_string_safety`, `_check_no_absolute_paths_in_text`, `_check_leak_sanitizer`) on all metadata strings (`host`, `model`, `requested_model`, `variant`, `run_id`, `price_rate_set`, `items[].item_id`, `cost.currency`). Both writer and deterministic cross-machine replay (`validate_event` / `replay`) must enforce strict key allowlists at every nesting depth (rejecting forbidden keys such as `session_id`, `verify_session_id`, prompt bodies, `argv`, and tool I/O), forbid disallowed control characters, reject absolute host path patterns (`find_absolute_path_in_text`), and validate all value invariants (without running machine-local leak rulesets during replay). | 9 |

## 7. Acceptance criteria

Historical `45xew-rij49` (`AC-37`) and `34yef-mak44` (`AC-04`..`AC-10`) acceptance IDs are noted beside their successor IDs for traceability.

| ID | Criterion | Requirements |
| --- | --- | --- |
| AC-01 (formerly `34yef-mak44` AC-04 / `45xew-rij49` AC-37 part 1) | Pasted tests prove: every registered `turn_role` (including `conformance-correction-N -> correction`, unsuffixed `turn_correction_packet` retry `-> correction`, `questions-reask`, `nogo-answer-reask`, Kiro `fresh-session -> item action`, `inject-<N> -> item action`, unsuffixed `action == "validate" -> audit`, and deduplicated `34var-nim29` Prompt 1 `review-step`) appends one `op: turn` event with `actor.tool` set to the driver/importer (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`, or importer) and `actor.model` absent; per-host token mapping handles OpenCode, Antigravity (output unchanged, no double-count in fallback total), Codex (`cached_input_tokens` subtracted from `input_tokens`), and Kiro; unreported token components and absent optional metadata (`model`, `requested_model`, `variant`, cut-off `ended_at`/`wall_seconds`) are omitted from JSONL and `NULL` in SQLite (never `0`); multiple turns of the same role in one attempt get distinct 1-based dispatch-order `turn_index` values matching `turn_steps` (`agent_workflows/run_index.py::_extract_turn_steps`) both when an earlier turn of that role had 0 steps and on unsuffixed `turn_correction_packet` retries; untracked `adhoc-prompt` runs (`id6: "adhoc0"`) emit no `op: turn` events; duplicate `(run_id, item_position, attempt, turn_role, turn_index)` is refused; and an unregistered runner `log_suffix` fails the suffix-registry test. | R-01 |
| AC-02 (formerly `34yef-mak44` AC-05 / `45xew-rij49` AC-37 routing/crash) | Pasted tests prove: (a) a lane turn reaches `main` once via integration; (b) a turn of an adoptable unmerged lane stays on that lane and reaches `main` once after adoption and integration; (c) a parked review's turns survive sweep-lane reset on `aw/parked/<run_id>/<id6>`; (d) a turn of a terminal unmerged, displaced, or non-merging `aw <host> run audit` attempt is committed in `main` under the integration lock (before cutting a fresh lane when displaced) and passes `meta_log_append_gate` on executed plans and terminal non-`ipd` logs; (e) after a simulated driver crash, `aw runs import-turns` and `aw <host> run resume` append each missing turn once (`outcome: interrupted` if cut off), remain idempotent on repeat runs, skip untracked `adhoc-prompt` runs cleanly, and refuse to import a currently live run. | R-02, R-06 |
| AC-03 (formerly `34yef-mak44` AC-06 / `45xew-rij49` AC-37 parts 2 & 5) | Pasted tests prove: (a) stored amounts (on both turn `cost` and `items[].cost`) are canonical base-10 decimal strings (no floats, no scientific notation even for `5e-05`, trailing fractional zeros stripped so `1.50 -> "1.5"` and `0.0 -> "0"`) with 3-letter ISO 4217 currency codes; bare host numbers store `USD` + `cost_source: host-recorded` with no `price_rate_set`; priced values store `cost_source: priced` + `price_rate_set`; (b) display conversion to Euro (`EUR`) reads `.aw/config/` with zero network calls, names rate, source, and date, and labels output `converted`; (c) missing exchange rates and mixed-currency sums without a conversion are refused. | R-04 |
| AC-04 (formerly `34yef-mak44` AC-07 / `45xew-rij49` AC-37 parts 3, 6, 7) | Pasted tests prove: (a) a session fixture with `AW-ITEM` markers (and final-line `AW-REVIEW: DONE`) produces `turn_items` summing exactly to turn token, wall-time, and cost totals, placing pre-marker steps and rounding residuals in `unattributed`, keeping unreported token components `NULL` (never `0`), counting unknown ids in `attribution_errors`, recording a single `unattributed` row for a 0-step turn, and handling `cost_source: "priced"` splits without inventing unmeasured per-item shares; (b) a query on a `git clone --depth 1` answers "median tokens and cost per V-item" and labels the result `self-reported`; (c) a pilot run measures and reports the `unattributed` step share. | R-03, R-05, R-07 |
| AC-05 (formerly `34yef-mak44` AC-08 turn compatibility) | Pasted tests prove: bumping `LOADER_VERSION` rebuilds an older `index.db` cleanly with `turns` and `turn_items`, a cross-log turn-identity collision is reported as a metadata defect rather than crashing cache rebuild, and `aw runs analyze` output on a fixture run does not regress. | R-05, R-07 |
| AC-06 (formerly `34yef-mak44` AC-09 turn privacy) | Pasted tests prove security and privacy validation: writer validation (`validate_new_events`) refuses leak-sanitizer hits, disallowed control characters, and absolute host paths on `op: turn` metadata strings; both writer and deterministic replay (`validate_event`/`replay`) refuse forbidden keys (`session_id`, `verify_session_id`, `argv`, prompt text, tool I/O) at every nesting depth, disallowed control characters, and absolute host path patterns without running machine-local leak rulesets during replay. | R-08 |
| AC-07 (formerly `34yef-mak44` AC-10 turn docs) | Diff and CLI verification confirm: execute/verify/correction runner prompts carry the `AW-ITEM` instruction, the managed `AGENTS.md` block (`python3 -m tools.regen_agents_block --check` clean) explains `AW-ITEM` and `self-reported` figures, `docs/run-analytics.md` documents per-host token mapping, currencies, and per-item figures (and updates `turn_steps`/`turns`/`turn_items` citations to `11dih-koc76`), and updated CLI `--help` outputs describe the new commands/flags. | R-07 |

## 8. Compatibility, migration, and integration boundaries

- **Compatibility with `34yef-mak44` (`reviewed`, finalize execution record):** When `34yef-mak44` is also implemented, `op: finalize` lists pre-finalize `op: turn` `seq` values in `turns`, and post-finalize turns append after `op: finalize`. Neither spec requires the other to ship first.
- **Compatibility with `76hik-sih74` (`approved`, runner run-and-verify):** All registered host drivers (`oc_runipd`, `agy_runipd`, `kiro_runipd`, `codex_runipd`) write `op: turn` events through shared runner logic.
- **Compatibility with `34var-nim29` (`implemented`, tiered plan review):** Multi-step review Prompt 1 (`attempt-N.jsonl` copied to `attempt-N-review-step-01-<label>.jsonl`) is recorded as a single `review-step` turn; `AW-ITEM` markers are read anywhere in the turn and never collide with last-line `AW-REVIEW:` or `AW-TIER:` markers.
- **Boundary and single-source parity with `54kat-nex28` (`implemented`, run index):** `11dih-koc76` owns tracked `op: turn` events and cache tables `turns` and `turn_items`. `54kat-nex28` shipped the nine local run-tree tables (`agent_workflows/run_index.py`, including `turn_steps`, whose PK joins `turns` on `turn_steps.attempt_no = turns.attempt` alongside `(run_id, item_position, turn_role, turn_index)`) and migrated `aw runs analyze` onto `.aw/state/index.db`. `agent_workflows/run_index.py::query_artifact_runs` already reads `turns` and `turn_items` when present and tags rows `source: tracked`. Implementation of `11dih-koc76` must share one canonical implementation with `agent_workflows/run_index.py` for `TURN_ROLES`, suffix-to-role and action-to-role mapping (including unsuffixed `turn_correction_packet` retries, `inject-<N>`, `validate`, and `nogo-answer-reask`), `AW-ITEM` marker parsing (adding plan-checklist ID lookup for `attribution_errors`), and `format_canonical_decimal`, and must align `agent_workflows/run_index.py::_extract_turn_steps` to dispatch-order `turn_index` assignment across 0-step turns and `turn_correction_packet` retries so joins never mis-align.
- **Delegated implementation-plan choices:** The implementing plan Set fixes: (1) final CLI spelling of `aw runs import-turns`; (2) exact `.aw/config/` key for currency conversion rates; (3) whether `state.json` or `events.jsonl` is the primary dispatch-order source for `turn_index`; (4) exact CLI query flags for per-turn and per-item cost queries; and (5) the runner prompt files edited for `AW-ITEM` plus pilot measurement of the `unattributed` share.

## 9. Honest limits and security boundaries

- **Tracked log growth:** Each executed plan's `.aw/records/meta/<id>.jsonl` log gains one `op: turn` event per agent turn (with its `items` list). Logs grow larger than `45xew-rij49`'s early small-log assumption; the implementing plan must measure typical byte growth and write cost on a representative executed Set.
- **Per-item cost is self-reported (OQ-20):** Splitting a turn's tokens, cost, and time by `E-*` or `V-*` item relies on the agent emitting `AW-ITEM` markers. An agent can forget, mislabel, or interleave items, and pre-marker work lands in `unattributed`. Per-item splits are estimates and must always be labelled `self-reported`; host-recorded turn totals are unaffected.
- **Cost accuracy is bounded by the host and price table:** Hosts that record no cost (such as Antigravity today) yield turns with tokens and wall time but `NULL` `cost_amount`. Priced values depend on the active `price_rate_set`, and converted displays are only as accurate as the configured offline exchange rate and its date.
- **Security, privacy, and local-hook limits:** Tracked logs must never carry session IDs, prompt bodies, command lines (`argv`), tool I/O, secrets, or machine-local absolute paths (enforced by R-08). Local git hooks (`meta_log_append_gate`) are opt-in local prevention bypassable with `--no-verify`; portable enforcement lives in `aw check meta` and CI. Exchange-rate conversion is strictly offline from `.aw/config/` and never invokes the network.

## 10. Open questions

None blocking. Maintainer decisions `OQ-20` and `OQ-23` (Section 4) were resolved in `45xew-rij49` rounds 15 to 16, and the split from `34yef-mak44` was resolved on 2026-12-28 (`34yef-mak44` `OQ-31`). Implementation details listed under "Delegated implementation-plan choices" in Section 8 are left to the implementing plan Set. This spec requires human approval before graduation.

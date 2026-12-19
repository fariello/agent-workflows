---
id: 54kat-nex28
status: implementing
---
<!-- aw-managed: metadata lives in .aw/records/meta/54kat-nex28.jsonl; use `aw show 54kat-nex28`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Run index: read-only cache of local run records

## Scope

Read-only SQLite index of the structured data in the local runs tree; split from 45xew-rij49

## 0. Purpose, relation to neighbor specs, and dependencies

This spec was split from spec `45xew-rij49` (artifact metadata store, now `implemented`) on 2026-11-01 on the maintainer's ruling to freeze `45xew-rij49`'s scope. It owns the read-only SQLite index of structured data in the local gitignored runs tree (`.aw/records/runs/`): the nine run tables, their freshness and exclusion rules, the privacy boundary for cached run fields, migrating `aw runs analyze` onto those tables, and their acceptance criteria.

Dependencies and directions:

- **Depends on `45xew-rij49` (`implemented`):** Stores the nine run tables inside `.aw/state/index.db` alongside `45xew-rij49`'s artifact tables, using the `meta` table keys `runs_root` and `run_reader_version` (already pre-seeded in `agent_workflows/artifact_meta.py`). Direction: `54kat-nex28` depends on `45xew-rij49`; `45xew-rij49` does not depend on `54kat-nex28`.
- **Coordinated with `34yef-mak44` (`reviewed`, execution record):** `34yef-mak44` defines the tracked `op: turn` event, `turn_role` registry, `AW-ITEM` marker rules, and canonical decimal amount format. This spec's `turn_steps` table shares the `(run_id, item_position, attempt_no, turn_role, turn_index)` join key (where `turn_steps.attempt_no` joins `turns.attempt`). Direction: `54kat-nex28` is independently implementable before or after `34yef-mak44`; it does not require `34yef-mak44`'s tracked `turns` table to exist first.
- **Coordinated with `21bis-mex58` (`implemented`, mid-run questions) and `95cah-bic45` (`reviewed`, `aw.question/v2`):** `run_questions` indexes `questions/<qid>.json` and `answers/<qid>.json` read-only for both `aw.question/v1` and `aw.question/v2` formats without copying question or answer prose.
- **Implementation carrier:** Open backlog item `82xeg-xaz38` carries graduation and implementation of this spec after the `45xew-rij49` cutover (which landed on 2026-12-03). This spec does not gate release 2.0.0 (maintainer ruling 2026-11-01).

## 1. Problem

Local runner execution records live under the gitignored runs root (normally `.aw/records/runs/`, resolved through `runner_shared`). Measured on 2026-10-26 across 596 run directories (roughly 2.3 GB total: session logs 1.9 GB, `manifest.json` 225 MB, `state.json` 58 MB, `events.jsonl` 31 MB with 96 distinct event types and median 15 / max 34 per run, prompts 25 MB, telemetry 9 MB, outcomes 8 MB, lane collections 6 MB, and lane reports 6 MB), three problems remain:

1. **Artifacts cannot be joined cheaply to local runs.** `45xew-rij49` indexed tracked artifact metadata in `.aw/state/index.db`, but local run directories remain unindexed JSON/JSONL trees. Joining an artifact to its attempts, queue positions, events, mid-run questions, outcomes, telemetry, and model steps requires scanning hundreds of directories on disk.
2. **Analytics maintains a separate reader and cache (`run_analytics_cache`).** `aw runs analyze` parses run directories through its own per-run JSON cache instead of querying `artifact_meta`'s SQLite index, duplicating run-state reading and limiting ad-hoc cross-artifact SQL queries.
3. **Structured run fields and private text bodies are mixed on disk.** Each attempt in `state.json` carries roughly 60 structured fields (about 150 distinct keys across the corpus) alongside sensitive values such as absolute home paths (`repo`, `driver.path`), session IDs, command lines (`argv`), and prompt or session transcripts. Ad-hoc reads risk leaking private text into copied JSON outputs.

## 2. Goals and non-goals

### 2.1 Goals

- G1. Index all structured data from the local runs root into nine read-only SQLite tables inside `.aw/state/index.db`, using the runner's existing readers rather than a second independent parser.
- G2. Never write to or modify any file under the runs tree, and never index the reserved `<runs_root>/analytics/` output subtree as runs.
- G3. Exclude all sensitive classes (session IDs, `argv`, text bodies, usernames, hostnames, and external absolute paths) recursively across every column, `extra_json`, and `payload_json`, indexing excluded text files only as relative paths plus SHA-256 digests in `run_files`.
- G4. Refresh incrementally using deterministic per-run fingerprints covering all indexed inputs, removing deleted runs, resetting cleanly when `runs_root` changes, and isolating unreadable or in-flight runs without failing the whole refresh.
- G5. Make every run-table answer state `runs_indexed` and `runs_root` explicitly so zero indexed runs is always reported as `unknown`, never "never ran", and move `aw runs analyze` onto these tables through `artifact_meta`.

### 2.2 Non-goals

- N1. Tracking run directories in git or building a multi-machine run store. One `.aw/state/index.db` indexes one local `runs_root` at a time.
- N2. Writing tracked `op: finalize` or `op: turn` events or owning the tracked tables `changed_paths`, `plan_items`, `turns`, or `turn_items` (owned by sibling spec `34yef-mak44`).
- N3. Changing the on-disk storage, schema, or retention policy of `.aw/records/runs/` (`45xew-rij49` non-goal N4).
- N4. Storing prompt bodies, session message text, tool input/output, `argv`, or markdown reports inside SQLite, or claiming `index.db` is anonymous or cleared for public export.

## 3. Terms

| Term | Meaning in this spec |
| --- | --- |
| `runs_root` | The gitignored directory holding local run directories (normally `.aw/records/runs/`), resolved through `runner_shared` (respecting `records_backend`: `repository`, `companion`, or `home`). |
| `id6` (artifact identifier) | Stable artifact identifier stored in SQLite `id6` columns; accepts both canonical `id10` identifiers (current `.aw/config/project.json` issuance mode) and legacy 6-character base36 identifiers (`artifact_core.is_valid_artifact_id`). |
| Reserved analytics subtree | `<runs_root>/analytics/` (cache, reports, snapshots, exports), identified strictly via `runner_shared.path_is_within_analytics` and never indexed as run directories. |
| Terminal run | A finished run whose inputs can no longer change, judged conservatively by `run_analytics_cache.run_is_terminal` (all queue items terminal and `driver.lock` not held). |
| Run-index fingerprint | Deterministic SHA-256 digest over `(relative_path, size, mtime_ns)` of every run-index-relevant input file in a run directory, plus `run_is_terminal` and `run_reader_version` (ignoring `driver.lock`). |
| Excluded classes | Data never copied into any column, `extra_json`, or `payload_json`: session IDs (`session_id`, `verify_session_id`), command lines (`argv`), text bodies (prompts, session text, tool I/O, question/answer prose, markdown reports), usernames, hostnames, and absolute paths outside both `runs_root` and the repository. |
| Primary key (PK), Foreign key (FK) | Relational table key designations used in Section 5 diagrams and table definitions. |

## 4. Maintainer decisions (preserved from 45xew-rij49 round 15)

The governing scope decision below was resolved by the maintainer via `/askme` in `45xew-rij49` (following maintainer decision SR-701 on 2026-10-25 to index run records read-only) and is preserved verbatim.

### OQ-21: How much of the runs tree the cache indexes (round 15)

- Status: resolved
- Owner: maintainer
- Blocking: yes
- Question: Which run data under `.aw/records/runs/` does the cache index?
- Evidence: measured 2026-10-26: 598 run directories, about 2.3 GB (session logs 1.9 GB, `manifest.json` 225 MB, `state.json` 58 MB, `events.jsonl` 31 MB with 26 event types per run, prompts 25 MB, telemetry 9 MB, outcomes 8 MB, collections 6 MB, lane reports 6 MB). Each attempt in `state.json` has about 60 fields; earlier drafts indexed about 14.
- Recommendation: Index all structured data; never copy text bodies.
- Closes when: The maintainer decides, and the table definitions, diagrams, and acceptance criteria use the chosen rule.
- Resolution or deferral rationale: RESOLVED 2026-10-26 by the user via /askme: index every structured field of `state.json`, `events.jsonl`, outcomes, verification outcomes, lane collections, questions and answers, telemetry, and per-step usage from session logs. Do not store prompts, session text, tool output, command lines or reports in the cache; store their path and content digest only. No reason was given.
- Correction 2026-10-26 (round 16): the evidence line's "598 run directories" and "26 event types per run" were mis-measured; re-measured: 596 run directories, 96 distinct event types, a median of 15 and at most 34 per run. The decision is unchanged.

## 5. Entities, schemas, and flows

### 5.1 Entity-relationship diagram

All nine run tables live in `.aw/state/index.db` alongside `ARTIFACTS` (defined by spec `45xew-rij49`). Source-key renames follow `45xew-rij49` Section 4.5c: `kind` becomes `plan_role`, `setid` becomes `set_id`, `order` becomes `order_nn`, `worktree_lane_id` becomes `lane_id`, and `prompt_sha256` becomes `prompt_digest`.

```mermaid
erDiagram
    ARTIFACTS["ARTIFACTS (from spec 45xew-rij49)"] {
        text id6 PK "Stable artifact id (canonical id10 or legacy id6)."
    }
    RUNS["RUNS: one row per run directory under runs_root (excluding analytics/)."] {
        text run_id PK "Run directory name, for example run-20261025T224352Z-3331747."
        text host "Registered runner host derived from driver: oc, agy, kiro, or future host."
        text driver "driver.id in state.json: oc_runipd, agy_runipd, kiro_runipd, or NULL for older runs."
        text driver_sha256 "driver.sha256: digest of the driver code. Absolute driver.path is not copied."
        int schema_version "state.json schema version."
        text created_at "UTC ISO-8601 time the run was created."
        text updated_at "UTC ISO-8601 time state.json was last written."
        int terminal "1 when run_analytics_cache.run_is_terminal is True; 0 otherwise."
        text source_fingerprint "Deterministic run-index fingerprint over all indexed inputs for this run."
        text selectors_json "Selectors the run started with."
        text options_json "Run options (flags), with no raw command line (argv)."
        text run_order "Ordering mode of the queue."
        int driver_restarts "Count of driver restarts."
        text git_commit "git.commit from state.json; NULL on older runs."
        text aw_version "git.aw_version; NULL on older runs."
        int git_dirty "1 when git.dirty was true; 0 or NULL otherwise."
        text manifest_sha256 "SHA-256 digest of manifest.json."
        text runbook_sha256 "SHA-256 digest of the frozen runbook."
        text host_capabilities_json "Host capability probe results for the run."
        text extra_json "Other structured run fields, recursively filtered for excluded classes."
    }
    RUN_ITEMS["RUN_ITEMS: one row per item in a run queue."] {
        text run_id PK, FK "The run."
        int position PK "Queue position. Two positions can name the same artifact."
        text id6 "Queued artifact id. Reference with no foreign-key constraint."
        text artifact_type "ipd, spec, or backlog."
        text action "execute, review, plan, orchestrate, or skip."
        text initial_status "Artifact status when queued."
        text item_status "Recorded queue-item status (canonical tokens in current runs; historical legacy tokens preserved as recorded)."
        text plan_role "child or orchestrator (source key kind)."
        text set_id "Set of the artifact (source key setid)."
        int order_nn "Order in the Set (source key order)."
        text from_backlog "Backlog id the item graduated from, if any."
        int needs_input "1 when the item waits for a human answer; 0 otherwise."
        text run_state_status "Status derived by the runner run-state check."
        text dependencies_json "Dependency conditions evaluated by the runner."
        text extra_json "Other structured queue-item fields, recursively filtered."
    }
    ATTEMPTS["ATTEMPTS: one row per attempt at one queue item."] {
        text run_id PK, FK "The run."
        int item_position PK, FK "Owning queue item position."
        int attempt_no PK "Attempt number within the queue item, from 1."
        text id6 "Artifact id; must agree with owning RUN_ITEMS.id6."
        text action "Action of this attempt."
        text lane_id "Isolated worktree lane id (source key worktree_lane_id)."
        text worktree_branch "Lane branch name."
        text worktree_base "Commit the lane worktree was created from."
        text worktree_disposition "created, attempt-scoped, adopted, or NULL if non-isolated."
        text starting_head "Commit the attempt started from."
        text ending_head "Commit the attempt ended at."
        text starting_status "Artifact status at start."
        text ending_status "Artifact status at end."
        text model "Model recorded for the attempt."
        text model_source "Where model choice came from, or NULL."
        text host_posture "Permission posture applied to the host (spec 50wuq-buw14 R4.1)."
        text prompt_digest "SHA-256 of the prompt (source key prompt_sha256). Prompt text is never copied."
        text started_at "UTC ISO-8601 start timestamp."
        text ended_at "UTC ISO-8601 end timestamp."
        int exit_code "Agent process exit code."
        text disposition "Recorded attempt disposition (canonical tokens in current runs; historical legacy tokens preserved as recorded)."
        text finalized "Recorded finalize status."
        text integrated "Recorded integration result; NULL when not integrated."
        text integration_signal "verifier, driver-run-suite, suite-failed, or verifier-declined."
        text integration_detail "Why integration succeeded or was refused."
        int corrections_made "Corrections the verifier made."
        text corroboration_verdict "Driver corroboration verdict."
        text verify_model "Model of the verifier turn."
        int verify_exit_code "Verifier process exit code."
        int verify_has_evidence "1 when the verifier cited evidence; 0 otherwise."
        text verify_verdict_state "verified, fail-verify, blocked, or correction_required."
        int verify_verdict_recognized "1 when verifier verdict line matched a known verdict."
        text verification_status "Overall verification result: verified, unverified, blocked, or pass."
        text questions_verdict "Emergent-questions check verdict (21bis-mex58)."
        text tests_run_json "Test commands the attempt ran."
        text extra_json "Other structured attempt fields plus lane collection under key collection, recursively filtered."
    }
    TURN_STEPS["TURN_STEPS: one row per model step from host session logs (local only, OQ-20)."] {
        text run_id PK, FK "The run."
        int item_position PK, FK "Queue item position."
        int attempt_no PK, FK "Attempt number (joins 34yef-mak44 TURNS.attempt)."
        text turn_role PK "Closed turn_role enum shared with spec 34yef-mak44."
        int turn_index PK "1-based dispatch ordinal matching spec 34yef-mak44 TURNS.turn_index."
        int step_index PK "Step index within the host session."
        text at "UTC ISO-8601 step timestamp."
        text step_type "Host step type, for example tool or agent_response."
        text tool_name "Tool called, for example bash. Tool input and output are never copied."
        real duration_seconds "Step duration in seconds."
        int tokens_input "Input tokens; NULL if unreported."
        int tokens_output "Output tokens; NULL if unreported."
        int tokens_cache_read "Cache-read tokens; NULL if unreported."
        int tokens_cache_write "Cache-write tokens; NULL if unreported."
        int tokens_reasoning "Reasoning or thinking tokens; NULL if unreported."
        int tokens_total "Total tokens; NULL if unreported."
        text cost_amount "Exact canonical base-10 decimal string when recorded; NULL otherwise."
        text cost_currency "ISO 4217 currency code; NULL when cost_amount is NULL."
        text item_id "E-* or V-* id from active AW-ITEM marker, or unattributed."
        text extra_json "Other structured step fields without tool input or output."
    }
    RUN_EVENTS["RUN_EVENTS: one row per line of events.jsonl."] {
        text run_id PK, FK "The run."
        int ordinal PK "1-based line number in events.jsonl."
        text at "UTC ISO-8601 event timestamp."
        text event "Event name, for example worktree-allocated or ipd-finalized."
        text id6 "Artifact id the event concerns, if any."
        int position "Queue position the event concerns, if any."
        text payload_json "Event payload recursively filtered for excluded classes."
    }
    RUN_OUTCOMES["RUN_OUTCOMES: one row per execute or verify outcome JSON file."] {
        text run_id PK, FK "The run."
        int item_position PK, FK "Queue item position."
        int attempt_no PK, FK "Attempt number (from attempt-scoped path when present; else item last attempt)."
        text outcome_role PK "execute or verify."
        text disposition "Agent-reported disposition."
        text summary_digest "SHA-256 digest of summary text; text itself is never copied."
        text files_changed_json "Agent-reported changed files (distinct from git-computed finalize changed_paths)."
        text tests_json "Agent-reported tests."
        text commits_json "Agent-reported commits."
        text starting_head "Agent-reported starting commit."
        text ending_head "Agent-reported ending commit."
        int pushed "1 if agent reported a push (defect signal); 0 otherwise."
        text verdict "Verify role: VERIFIED, BLOCKED, or CORRECTION_REQUIRED."
        int corrections_made "Corrections reported."
        text extra_json "Other structured outcome fields, recursively filtered."
    }
    RUN_QUESTIONS["RUN_QUESTIONS: one row per mid-run question/answer pair (question_inbox v1 and v2)."] {
        text run_id PK, FK "The run."
        text question_id PK "Question identifier."
        int item_position "Queue item position that asked."
        text id6 "Artifact id (source key artifact_id6)."
        text oq_id "Open-question id in the artifact, if any."
        text action "Item action when asked."
        text created_at "UTC ISO-8601 creation timestamp."
        text answered_at "UTC ISO-8601 answer timestamp; NULL while open."
        text status "open, answered, or stale (question_inbox.VALID_QUESTION_STATUSES)."
        int gates_verdict "Boolean 1 when answering gates the verdict, 0 otherwise."
        text fingerprint "Question deduplication fingerprint."
        text artifact_hash "Digest of the artifact when asked."
        text extra_json "Other structured fields; question/answer prose and raw paths are never copied."
    }
    RUN_TELEMETRY["RUN_TELEMETRY: one row per resource telemetry record."] {
        text run_id PK, FK "The run."
        text execution_id PK "Execution identifier from telemetry event."
        text event_kind PK "start or end."
        text phase "execute or validate."
        int item_position "Queue item position."
        int attempt_no "Attempt number."
        text at "UTC ISO-8601 timestamp."
        real duration_seconds "Phase duration in seconds (end records)."
        real cpu_seconds "Process Central Processing Unit (CPU) seconds."
        int rss_bytes "Process Resident Set Size (RSS) in bytes."
        real load_1m "One-minute system load average."
        int memory_available_bytes "Available system memory in bytes."
        int probe_error_count "Count of failed resource probes."
        text extra_json "Other allowlisted telemetry fields, recursively filtered."
    }
    RUN_FILES["RUN_FILES: file inventory and digests for text bodies not copied into SQLite."] {
        text run_id PK, FK "The run."
        text rel_path PK "Path relative to the run directory."
        text file_role "prompt, session, report, lane-report, or other."
        int size "File size in bytes."
        text content_digest "SHA-256 hex digest of the file."
    }
    RUNS ||--o{ RUN_ITEMS : "queued"
    RUN_ITEMS ||--o{ ATTEMPTS : "tried"
    ATTEMPTS ||--o{ TURN_STEPS : "took steps"
    ATTEMPTS ||--o{ RUN_OUTCOMES : "reported"
    RUNS ||--o{ RUN_EVENTS : "logged"
    RUNS ||--o{ RUN_QUESTIONS : "asked"
    RUNS ||--o{ RUN_TELEMETRY : "measured"
    RUNS ||--o{ RUN_FILES : "kept text in"
    ARTIFACTS |o--o{ RUN_ITEMS : "was queued as"
```

### 5.2 Nine run tables summary

All nine tables are added to `.aw/state/index.db` alongside a `LOADER_VERSION` bump in `agent_workflows/artifact_meta.py` (currently `"log_v3"`). The eight structured-record tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`) each carry `extra_json` (or `payload_json` on `run_events`); `run_files` carries fixed file-inventory columns only.

| Table | Primary key | Source inside `<runs_root>/<run_id>/` | Key invariants |
| --- | --- | --- | --- |
| `runs` | `(run_id)` | `state.json`, `manifest.json` | Stores `source_fingerprint` and `terminal` (`run_analytics_cache.run_is_terminal`); derives `host` from `driver.id` (`oc`, `agy`, `kiro`, or future registered host); overall run outcome is derived, not stored. |
| `run_items` | `(run_id, position)` | `state.json` `queue[]` | Two positions in one run may name the same `id6`, each with its own attempt sequence starting at 1. |
| `attempts` | `(run_id, item_position, attempt_no)` | `state.json` `queue[].attempts[]`, `collections/NN-<id6>-attempt-N.json` | `id6` must agree with owning `run_items.id6`. Lane collection structured fields live under `extra_json.collection` with `lane_root`/`lane_submission_root` relativized or dropped. |
| `run_events` | `(run_id, ordinal)` | `events.jsonl` | One row per valid JSONL line; `payload_json` recursively excludes forbidden classes. |
| `run_outcomes` | `(run_id, item_position, attempt_no, outcome_role)` | `outcomes/NN-<id6>.json`, `outcomes/NN-<id6>-verification.json`, and attempt-scoped submission outcomes when present | Flat legacy outcome files carry no attempt number and are overwritten across attempts, so `attempt_no` uses the attempt-scoped path when present and otherwise the item's last attempt at index time. |
| `run_questions` | `(run_id, question_id)` | `questions/<qid>.json`, `answers/<qid>.json` (`question_inbox` v1 and v2) | `status` in `question_inbox.VALID_QUESTION_STATUSES` (`open`, `answered`, `stale`); `gates_verdict` is boolean `0`/`1`; question/answer prose and raw absolute paths are never copied. |
| `run_telemetry` | `(run_id, execution_id, event_kind)` | `telemetry/` (`run_analytics_telemetry`) | `phase` is `execute` or `validate`; only allowlisted telemetry fields are kept. |
| `turn_steps` | `(run_id, item_position, attempt_no, turn_role, turn_index, step_index)` | Host session logs (`attempt-N*.jsonl`) | Shares `turn_role`, `turn_index`, `34var-nim29` Prompt 1 deduplication, `AW-ITEM` attribution, and canonical decimal `cost_amount` rules with spec `34yef-mak44`; tool input/output and message text are never copied. |
| `run_files` | `(run_id, rel_path)` | Uncopied text files (prompts, session logs, markdown reports, lane reports) | Stores `rel_path` relative to `<run_id>`, `file_role`, `size`, and SHA-256 `content_digest`; excludes `driver.lock` and anything under `analytics/`. |

### 5.3 Run-index refresh and query flow

```mermaid
flowchart TD
    A["Read joining artifacts to runs, aw runs analyze, or aw index rebuild"] --> B["Resolve runs_root via runner_shared; read meta(runs_root, run_reader_version)"]
    B --> C{"runs_root or run_reader_version changed?"}
    C -->|"yes"| D["Clear all nine run tables and update meta keys before scanning"]
    C -->|"no"| E["Discover run directories under runs_root, skipping analytics/ via path_is_within_analytics"]
    D --> E
    E --> F["Delete rows in all nine run tables for run_ids no longer on disk"]
    F --> G{"More discovered run directories?"}
    G -->|"no"| DONE["Return result stating runs_indexed, runs_root, and any incomplete_runs (runs_indexed == 0 means UNKNOWN)"]
    G -->|"yes"| H["Select next run directory; compute run-index source_fingerprint and run_is_terminal"]
    H --> I{"terminal == 1 and stored source_fingerprint matches?"}
    I -->|"yes"| G
    I -->|"no (changed or in-progress)"| J["Read non-blocking via existing runner/analytics readers; write nothing under runs_root"]
    J --> K{"Unreadable or malformed run?"}
    K -->|"yes"| L["Record run_id in incomplete_runs; isolate failure and continue"]
    L --> G
    K -->|"no"| M["Filter excluded classes recursively, relativize/drop paths, and replace this run's rows atomically in all nine tables"]
    M --> G
```

## 6. Requirements

This table is the canonical declaration of this spec's requirements. All eleven requirements (`R-01` through `R-11`) are mandatory (`must`); this spec defines no optional (`should`) requirements.

| ID | Requirement | Section |
| --- | --- | --- |
| R-01 | **Read-only indexing and reserved subtree exclusion.** Indexing must never create, modify, or delete any file under `runs_root` (no lock files, no temp files, no metadata writes). Run discovery must resolve `runs_root` through `runner_shared` (honoring `records_backend`) and must skip `<runs_root>/analytics/` (and any nested `analytics/snapshots/run-*` or `analytics/cache/` entries) using `runner_shared.path_is_within_analytics`. | 2.1 G2, 5.3 |
| R-02 | **Single-parser reuse and module boundary.** The run index must read run records using the runner's and analytics package's existing readers (`runner_shared.load_state`, `question_inbox` readers, `run_analytics_cache.run_is_terminal`, and existing event/session/telemetry readers) rather than introducing a second independent parser of `state.json` or session formats. To avoid an import cycle between `artifact_meta` and `runner_shared`, the implementing plan must either extract shared run readers into a small lower-layer module imported by both or invoke them lazily from `artifact_meta`. | 1, 8 |
| R-03 | **Nine run tables, `extra_json`, and `LOADER_VERSION` bump.** Add the nine tables in Section 5.1/5.2 (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, `run_files`) to `.aw/state/index.db`, bump `artifact_meta.LOADER_VERSION`, and persist `runs_root` and `run_reader_version` in the `meta` table. Apply `45xew-rij49` Section 4.5c source-key renames (`kind -> plan_role`, `setid -> set_id`, `order -> order_nn`, `worktree_lane_id -> lane_id`, `prompt_sha256 -> prompt_digest`). Accept all registered runner hosts/drivers (`oc`/`oc_runipd`, `agy`/`agy_runipd`, `kiro`/`kiro_runipd`, and future registered hosts) and both `id10` and legacy 6-character `id6` artifact IDs. Preserve any additional structured fields exposed by the readers inside `extra_json` on the eight structured-record tables (and lane collections under `attempts.extra_json.collection`); `run_files` holds fixed file-inventory columns only. Preserve historical legacy `item_status` and `disposition` values verbatim as recorded in old `state.json` files while keeping current canonical status tokens (`runner_shared.canonical_terminal_status`) unchanged. | 5.1, 5.2 |
| R-04 | **Run-index freshness fingerprint and root-change reset.** Freshness must follow `run_analytics_cache.source_fingerprint`'s deterministic `(rel_path, size, mtime_ns)` + `run_is_terminal` + `run_reader_version` algorithm, extended across ALL run-index-relevant inputs for the nine tables (`state.json`, `events.jsonl`, `manifest.json`, `outcomes/`, `telemetry/`, `questions/`, `answers/`, `collections/`, session logs, prompts, and reports indexed into `run_files`, ignoring `driver.lock` and `analytics/`). Store each run's computed `source_fingerprint` on `runs`. Only a run where `run_is_terminal` is `True` AND the stored `source_fingerprint` matches may be skipped on refresh; non-terminal runs are re-indexed on every refresh. Refresh must delete rows for run directories removed from disk. When `runs_root` or `run_reader_version` in `meta` changes, all nine run tables must be cleared before indexing the new root even if `run_id` values coincide. | 5.3 |
| R-05 | **Live-run tolerance and per-run failure isolation.** Indexing must never acquire a blocking lock on a live driver or block an active run. If a run directory is unreadable, contains malformed JSON/JSONL, or has a partially written trailing line during a live run, indexing must isolate that run, record its `run_id` and reason in an explicit `incomplete_runs` diagnostic list (reporting the index result as incomplete), retain or omit only that run without corrupting other runs, and re-attempt it on the next refresh. | 5.3 |
| R-06 | **Queue-item attempt keying and ambiguous-join reporting.** `item_position` must reference `run_items.position` within the same `run_id` so two queue positions naming the same `id6` each retain their own attempt numbering starting at 1; `attempts.id6` must be validated against owning `run_items.id6`. When a caller joins an artifact event carrying only `(actor.run_id, actor.attempt)` without `item_position` and multiple queue positions match, the query must return all matching rows and report the ambiguity explicitly rather than selecting by row order or inventing an `item_position`. | 5.1, 5.2 |
| R-07 | **Strict recursive privacy exclusion and path relativization (OQ-21).** No excluded class may appear in any column, `extra_json`, or `payload_json` (filtering recursively through nested dicts and lists): session IDs (`session_id`, `verify_session_id`), command lines (`argv`), text bodies (prompt text such as `carrier_verification_prompt` and `defect_reask_prompt`, session message text, tool input/output, `aw.question/v1` and `v2` question/answer prose keys `text`/`option_details`/`recommendation`/`uncertainty`/`evidence`/`answer`, and markdown reports), usernames, and hostnames. Every absolute path field (such as `repo`, `worktree`, `log`, `prompt`, `verify_log`, `lane_plan_path`, `driver.path`, `artifact_path`, `lane_root`, `lane_submission_root`) must be stored relative to `runs_root` or the repository root, or dropped when it lies outside both. Every skipped text file in a run directory must be recorded in `run_files` with `rel_path`, `file_role`, `size`, and SHA-256 `content_digest`. | 4 OQ-21; 5.1, 9 |
| R-08 | **`turn_steps` parity with `34yef-mak44` (OQ-20).** `turn_steps` must index one row per model step from local host session logs with PK `(run_id, item_position, attempt_no, turn_role, turn_index, step_index)`, sharing the closed `turn_role` registry, 1-based dispatch-order `turn_index`, `34var-nim29` Prompt 1 deduplication (`attempt-N.jsonl` + `attempt-N-review-step-01-<label>.jsonl` indexed once), `AW-ITEM` marker attribution (`item_id` or `unattributed`), unreported-token `NULL` rule (never `0`), and exact canonical base-10 decimal `cost_amount` + ISO 4217 `cost_currency` format defined in spec `34yef-mak44` (with `turn_steps.attempt_no` joining `turns.attempt` when `34yef-mak44` is present). Tool input/output and message text must never be copied. | 5.1, 5.2, 8 |
| R-09 | **`run_questions` v1/v2 and `run_outcomes` indexing.** `run_questions` must index `questions/<qid>.json` and `answers/<qid>.json` for both `aw.question/v1` and `aw.question/v2` schemas with `status` in `question_inbox.VALID_QUESTION_STATUSES` (`open`, `answered`, `stale`), `gates_verdict` stored as integer boolean `0`/`1`, `answered_at` from the answer file (`NULL` while open), and zero question/answer prose or raw paths copied. `run_outcomes` must index execute and verify outcome JSON files (`summary_digest` only, never summary text), using the attempt number from attempt-scoped paths when present and otherwise the item's last attempt at index time. | 5.1, 5.2, 8 |
| R-10 | **Explicit coverage disclosure ("zero means unknown").** Every command or API answer that reads the nine run tables must report `runs_indexed` (integer count) and the resolved `runs_root` (plus `incomplete_runs` when non-empty). When `runs_indexed == 0` (such as on a fresh clone or inside an isolated worktree whose local runs tree is empty), the toolkit must report run history as `unknown` and must never present zero indexed rows as "never ran". When `34yef-mak44` is also installed, answers reading tracked execution tables (`turns`, `turn_items`, `changed_paths`, `plan_items`) must label those rows as `tracked` to distinguish them from local run-index rows. | 2.1 G5, 5.3, 9 |
| R-11 | **Migrate `aw runs analyze` onto the run index.** `aw runs analyze` must read structured run facts from the nine SQLite run tables through `artifact_meta` rather than maintaining a second independent parser of `state.json` and `events.jsonl`, preserving its output contract on fixture runs. The implementing plan decides whether `run_analytics_cache` is removed or retained as a compatibility view. | 1, 2.1 G5, 8 |

## 7. Acceptance criteria

Historical `45xew-rij49` acceptance IDs (`AC-25`, `AC-38`) are noted beside their successor IDs for traceability with backlog `82xeg-xaz38`.

| ID | Criterion | Requirements |
| --- | --- | --- |
| AC-01 (formerly `45xew-rij49` AC-25 parts 1-2) | Pasted tests prove: (a) indexing a fixture runs tree populates all nine run tables (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, `run_files`) with rows matching the runner's existing readers across `oc`, `agy`, and `kiro` hosts and `id10`/legacy `id6` IDs; (b) a byte-for-byte / mtime check proves indexing created, modified, and deleted zero files under `runs_root`; (c) files and `run-*` directories under `<runs_root>/analytics/` (including `analytics/snapshots/run-*`) are skipped and produce zero rows and zero incomplete warnings. | R-01, R-02, R-03 |
| AC-02 (formerly `45xew-rij49` AC-25 part 3) | Pasted tests prove: (a) a run with two queue positions naming the same `id6` retains distinct `item_position` rows and attempt 1 under each position, and mismatched `attempts.id6` is caught; (b) an event join supplying only `(run_id, attempt)` without `item_position` returns all matching queue items and reports ambiguity explicitly rather than picking one arbitrarily. | R-06 |
| AC-03 (formerly `45xew-rij49` AC-25 part 4) | Pasted tests prove: (a) modifying a file in `questions/`, `answers/`, `collections/`, `manifest.json`, session logs, or prompts/reports invalidates that run's `source_fingerprint` and refreshes its rows on the next pass, while an unchanged terminal run is skipped; (b) a non-terminal run (including one with a held `driver.lock`) is re-indexed on every refresh without blocking; (c) deleting a run directory removes its rows from all nine tables; (d) switching `runs_root` or bumping `run_reader_version` clears all prior run rows even when `run_id` collides; (e) an unreadable or malformed run is isolated in `incomplete_runs` while healthy sibling runs still index cleanly. | R-04, R-05 |
| AC-04 (formerly `45xew-rij49` AC-25 part 5) | Pasted tests prove: on a fresh clone or empty `runs_root`, querying an artifact's local run attempts reports `runs_indexed: 0` with explicit `unknown` coverage status and the resolved `runs_root` (never "never ran" or bare empty success). When `34yef-mak44`'s tracked tables are present, tracked rows are explicitly labelled `tracked`. | R-10 |
| AC-05 (formerly `45xew-rij49` AC-38 parts 1-2, 4) | Pasted tests prove: (a) every non-excluded structured field exposed by `runner_shared.load_state` (run, item, attempt) and lane collections appears either in a named column or in `extra_json`; (b) every valid `events.jsonl` line produces one `run_events` row; (c) `run_questions` indexes both `aw.question/v1` and `aw.question/v2` files with boolean `0`/`1` `gates_verdict`, and `run_outcomes` records `summary_digest` and attempt numbers; (d) every uncopied text file (prompts, sessions, markdown reports, lane reports) has a `run_files` row with relative path, role, byte size, and SHA-256 digest, excluding `driver.lock` and `analytics/`. | R-03, R-07, R-09 |
| AC-06 | Pasted tests prove `turn_steps` parity: indexing fixture session logs (including `34var-nim29` Prompt 1 `attempt-N.jsonl` + `attempt-N-review-step-01-<label>.jsonl` pair and `AW-ITEM` markers) produces deduplicated step rows matching `34yef-mak44`'s `turn_role`, 1-based `turn_index`, `item_id`/`unattributed` attribution, `NULL` for unreported tokens, and canonical non-scientific base-10 decimal `cost_amount` + ISO 4217 `cost_currency`. | R-08 |
| AC-07 (formerly `45xew-rij49` AC-38 part 3) | Pasted tests with seeded privacy canaries prove by direct SQLite/raw-byte scan of `index.db` (paired with a control assertion that the same canaries exist in the raw fixture) that zero fixture values for `session_id`, `verify_session_id`, `argv`, prompt text (`carrier_verification_prompt`, `defect_reask_prompt`), session message text, tool input/output, question/answer prose (`v1` and `v2`), usernames, bare hostnames, or external absolute paths appear in any column, `extra_json`, or `payload_json`. | R-07 |
| AC-08 (formerly `45xew-rij49` AC-38 part 5) | Pasted tests and benchmark output prove: (a) bumping `LOADER_VERSION` rebuilds an existing `log_v3` `.aw/state/index.db` cleanly with all nine run tables present; (b) cold build time and warm incremental no-op refresh time are measured and recorded on the local machine's runs tree (or a sized multi-run fixture if no local runs tree exists). | R-03, R-04 |
| AC-09 | Pasted tests prove `aw runs analyze` reads run facts through `artifact_meta`'s SQLite run tables and produces matching output on fixture runs without regressing existing analytics queries or privacy projections. | R-02, R-11 |

## 8. Compatibility, migration, and integration boundaries

- **Post-`45xew-rij49` cache integration:** `.aw/state/index.db` is already live (`metadata_schema: 2`, `LOADER_VERSION = "log_v3"` in `agent_workflows/artifact_meta.py`), and the `meta` table already initializes `runs_root` and `run_reader_version` (`artifact_meta.py:2804-2805`). Adding the nine run tables requires only a `LOADER_VERSION` bump; no tracked repository migration is needed because `index.db` is local and disposable.
- **Module layering and cycle avoidance:** `artifact_meta` reads run records through existing runner/analytics readers while runners write tracked events through `artifact_meta`. The implementing plan chooses between extracting the needed run readers into a small shared module (with no `artifact_meta` dependency) or invoking them lazily inside `artifact_meta`.
- **Compatibility with `21bis-mex58` (`implemented`) and `95cah-bic45` (`reviewed`):** `run_questions` indexes `questions/<qid>.json` and `answers/<qid>.json` read-only across `aw.question/v1` and `aw.question/v2` with status vocabulary `open`, `answered`, `stale` (`question_inbox.VALID_QUESTION_STATUSES`) and boolean `gates_verdict`.
- **Compatibility with `34yef-mak44` (`reviewed`, execution record):** `54kat-nex28` does not require `34yef-mak44` to land first. Once both specs are implemented, `turn_steps(run_id, item_position, attempt_no, turn_role, turn_index)` joins `turns(run_id, item_position, attempt, turn_role, turn_index)` (`turn_steps.attempt_no = turns.attempt`), while `turns`, `turn_items`, `changed_paths`, and `plan_items` remain tracked and clone-safe.
- **Historical status tokens vs canonical tokens:** Current runners emit canonical terminal status tokens (`runner_shared.canonical_terminal_status`; `CONTRIBUTING.md`), while historical `state.json` files on disk contain retired legacy tokens (such as `dependency-blocked`, `failed-safely`, `substantially-complete`). The run index preserves recorded values verbatim in `run_items.item_status` and `attempts.disposition` so historical queries stay faithful, and query consumers normalize through `runner_shared.canonical_terminal_status`.
- **Delegated implementation-plan choices:** The implementing plan Set (carried by backlog `82xeg-xaz38`) decides: (1) whether `run_analytics_cache` is deleted or retained as a thin compatibility view once `aw runs analyze` reads from SQLite; (2) shared reader module extraction vs lazy import to prevent an `artifact_meta`/`runner_shared` import cycle; and (3) exact CLI query flags exposing local run-index joins alongside coverage metadata.

## 9. Honest limits and security boundaries

- **Local and incomplete by design:** The run index reflects only the run directories present on this machine under the active `runs_root`. A fresh clone has zero runs, and an isolated worktree may resolve a different checkout or see zero local runs. Zero indexed runs means `unknown`, never "never ran" (R-10).
- **Incomplete overwrite history for flat outcome files:** Legacy flat outcome files (`outcomes/NN-<id6>.json` and `NN-<id6>-verification.json`) carry no attempt number and are overwritten on retry; only the latest attempt's file is recoverable unless attempt-scoped outcome paths are present.
- **Ambiguous partial joins:** Tracked events that record `(actor.run_id, actor.attempt)` without `item_position` cannot uniquely identify a queue item when one run queues the same `id6` at two positions. Queries report all matches and surface the ambiguity explicitly (R-06).
- **Minimized and redacted, NOT anonymous or cleared for public export (privacy boundary):** Although `.aw/state/index.db` is gitignored and R-07 recursively strips session IDs, `argv`, text bodies, usernames, hostnames, and external absolute paths (protecting users who paste `aw find --format json` output), residual re-identification risk remains from timestamps, durations, artifact IDs, and cost magnitudes (`run_analytics_privacy.py`). Consumers must never treat `index.db` rows as cleared for public release without the explicit sanitized export gate (`aw runs export`).
- **Verification oracle limit (`aw sanitize`):** As documented in `agent_workflows/run_analytics_telemetry.py`, default `aw sanitize` treats bare hostnames as `WARN` rather than `fail`. Privacy tests (AC-07) must therefore assert directly on `index.db` contents against seeded fixture canaries rather than relying solely on `aw sanitize`.
- **No backfill of tracked events:** Implementing this spec never backfills tracked `op: turn` or `op: finalize` events into `.aw/records/meta/*.jsonl` from local run directories.

## 10. Open questions

None blocking. The maintainer resolved `OQ-21` (Section 4) and `SR-701` in `45xew-rij49` and confirmed the 2026-11-01 scope split and non-2.0.0-gating posture. Implementation choices listed in Section 8 are explicitly delegated to the implementing plan Set (`82xeg-xaz38`).

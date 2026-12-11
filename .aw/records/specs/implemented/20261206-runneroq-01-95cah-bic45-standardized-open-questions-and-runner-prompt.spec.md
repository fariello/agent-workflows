---
id: 95cah-bic45
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/95cah-bic45.jsonl; use `aw show 95cah-bic45`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Standardized structured open questions and runner prompt format

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Scope

This specification defines a single structured open-question contract (`aw.question/v2`) across all question-bearing `agent-workflows` record types (plans, specifications, backlog items, and research records) and across autonomous runner prompts (`aw oc run`, `aw agy run`, any future host runner sharing the runner layer such as `aw kiro run` tracked by approved plan Set `kirorunner` / `12vif-had28`, `aw runs answer`, offline `<run_dir>/answers.md` rendering, and preflight question collection). It specifies:

1. the mandatory writing, clarity, and evidence-checking standard for all agents writing questions;
2. the parsable `aw.question/v2` data schema shared by artifact open questions and mid-run runner questions;
3. append-only authoritative storage inside each artifact's existing `.aw/records/meta/<artifact-id>.jsonl` log (zero new sidecar directories and zero Markdown mirrors);
4. a lightweight, rebuildable `open_questions` index table in `.aw/state/index.db`;
5. the standard rounded-box terminal renderer used exclusively by runners (never by live interactive agents), plus aligned `<run_dir>/answers.md` rendering;
6. the `aw oq` CLI verbs (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`), read-only legacy indexing, gate integration, and opt-in historical migration (`aw migrate questions`).

Neighboring specifications retain ownership of their contracts: spec `45xew-rij49` (`Artifact metadata store`) owns the append-only `.aw/records/meta/<id>.jsonl` log format, locking, integrity checks, and SQLite cache lifecycle; spec `21bis-mex58` (`Mid-run question surfacing`) owns the per-run inbox, deduplication grouping, parking, and answer routing; spec `76hik-sih74` (`aw <host> run`) owns queue dispatch and lifecycle transitions; spec `76yeh-wib20` (`Human-scannable artifact IDs and mnemonic SetIDs`) owns the `id10` and SetID grammar and the preview-token migration pattern. This specification extends those contracts additively without weakening their guarantees.

## 1. Problem and motivation

The repository currently splits open questions across two incompatible mechanisms, neither of which produces consistent, self-contained runner prompts across all record types:

- **Unstructured Markdown open questions in artifacts:** Plans store open questions as `### OQ-NN` headings with loose bullet fields (`Blocking`, `Status`, `Owner`, `Resolution or deferral rationale`), parsed by regular expressions in `agent_workflows/ipd_lint.py`, `agent_workflows/attention.py`, and `agent_workflows/runner_shared.py::collect_preflight_questions`. Specifications often use ad-hoc Markdown tables or bullets that `attention.count_question_stats` does not uniformly parse. Neither format carries structured fields for `subject_and_purpose`, `evidence`, `options` with descriptions, `recommendation` with strength, or `uncertainty`, and recording an answer requires fragile in-place Markdown edits (`runner_shared.record_oq_answer`).
- **Separate mid-run runner question schema and plain rendering:** `agent_workflows/question_inbox.py` and `agent_workflows/runner_shared.py::questions_schema_literal` define a JSON schema (`aw.question/v1`) for gitignored run directories, with parallel `options` and `option_details` arrays and a single overloaded `text` field. `question_inbox.format_question_group_for_terminal` renders plain indented text with opaque group fingerprints (`[g-...]`), blending into runner output instead of presenting a clear, uniform prompt card (as recorded in open backlog items `14maq-vav20` and `41den-soc33`).
- **Scale and shared-filesystem constraints (measured on this repository at HEAD `6c42d291`, 2026-12-06, with SQLite cache baseline measured on the main checkout on 2026-12-05):**
  - The repository holds `3,772` tracked metadata logs in `.aw/records/meta/*.jsonl` (`14.51 MiB` / `15.22 MB` total; `3.3 KB` median, `9.2 KB` p95, `55.1 KB` max) and `5,486` Markdown files under `.aw/records/` (`5,460` excluding `README.md`).
  - `1,807` Markdown records contain parsed `### OQ-` / `### RQ-` entries (`1,786` plans, `2` backlog items, and `19` specifications). The `1,788` plans and backlog items hold `3,126` entries (`357` open and `2,769` resolved); `99.7%` of those files (`1,783` of `1,788`) are already in terminal directories (`plans/executed`, `plans/superseded`, `plans/not-executed`, `backlog/done`), while `plans/pending` holds `5` files with `0` open and `9` resolved questions. Across all `54` specifications, `43` mention open questions (including `19` with parsed `### OQ-` entries).
  - On the main checkout (2026-12-05 baseline), `.aw/state/index.db` is `39.3 MB` (`3,771` rows in `artifacts`, `22,556` rows in `events`, `3,771` rows in `body_metrics`, `1,911` rows in `reviews`).
  - On high-performance computing (HPC) shared filesystems (Lustre, GPFS, NFS), `aw attention` latency is dominated by metadata remote procedure calls (`os.scandir`, `stat`, `open`, `close`): a small repository taking `0.4 s` locally takes `~7 s` on the cluster. Creating separate per-artifact question sidecar files (up to `+48%` more metadata files) or maintaining duplicated Markdown mirrors would add filesystem metadata overhead and mirror-drift maintenance across thousands of commits.

Standardizing on one `aw.question/v2` schema stored as append-only events in existing `.aw/records/meta/<artifact-id>.jsonl` files, indexed into one slim SQLite table, and rendered by one shared runner box formatter solves formatting clarity, parse reliability, cross-type coverage, and HPC filesystem efficiency at once.

## 2. Terms

- **Open question (OQ):** A recorded unresolved or resolved decision point attached to a repository artifact (plan, specification, backlog item, or research record) or raised during an autonomous runner turn.
- **Artifact ID (`<artifact-id>`):** The canonical stable identifier of a tracked artifact, accepting both legacy `id6` (6-character lowercase alphanumeric) and `id10` (`MNCuVCu-CuVCuMN`) formats per spec `76yeh-wib20`.
- **Question ID (`<qid>`):** The stable identifier of a question within its scope: `OQ-01`, `OQ-02`, ... (or concise slugged local ID) for artifact open questions, and the existing run-scoped `QID_PATTERN` (`<pos>-<artifact-id>-a<attempt>-<local-id>`) for mid-run inbox questions.
- **Structured question (`aw.question/v2`):** A machine-parsable JSON object conforming to Section 4 R-02.
- **Legacy Markdown OQ:** A historical open question stored in a Markdown artifact's `## Open questions` section prior to `aw.question/v2`.
- **Runner:** A shipped autonomous execution or review driver (`aw oc run`, `aw agy run`, plus any future host driver built on the shared runner layer such as `aw kiro run` tracked by `kirorunner` / `12vif-had28`) or an interactive CLI answer/display command (`aw runs answer`, `aw oq show`) that renders questions to the terminal.
- **Terminal artifact:** An artifact in a closed final disposition whose recorded history is frozen against ordinary mutations: `executed`, `superseded`, or `not-executed` for plans; `implemented` or `superseded` for specifications; `done` for backlog items; and `archived` or `superseded` for research records.
- **Live interactive agent:** An agent conversing directly with the user in a chat or editor session (for example through `/askme` or a host question tool), as distinct from a runner rendering parsed questions.
- **Approved decision rule:** One of four authoritative sources defined in `.aw/system/workflows/askme/askme.md`: (a) a non-superseded entry in `DECISIONS.md`, (b) an approved or implemented specification, (c) an earlier open question resolved by a human (never one an agent resolved "by evidence"), or (d) an explicit decision given by the user in the current session.

## 3. Goals and non-goals

### Goals

- Require every agent (live or autonomous) to write questions in clear, concise, plain, precise, accurate, straightforward, jargon-free language adhering strictly to ASD-STE100 Simplified Technical English except vocabulary where deviating increases clarity without introducing jargon.
- Require every question to verify facts against the repository before asking, restate briefly what the artifact is, and give a naive user (who knows the project generally, not this specific artifact or current repository state) all information needed to decide.
- Unify artifact open questions (across all question-bearing record types) and mid-run runner questions on one machine-parsable `aw.question/v2` schema.
- Store artifact open questions as append-only events in existing `.aw/records/meta/<artifact-id>.jsonl` logs with zero extra sidecar files and zero Markdown mirrors, preserving HPC filesystem performance and single-owner audit history.
- Index open questions in a compact, rebuildable `open_questions` table in `.aw/state/index.db` covering both structured `v2` events and read-only legacy Markdown OQs.
- Render runner prompts in one uniform rounded-box format with clean wrapping, optional `Uncertainty` omission, multi-item grouping context, `NO_COLOR`/non-TTY graceful degradation, and free-text/clarification guidance.
- Keep live interactive agents using conversational prose or the host question tool, never the runner box UI.
- Provide an opt-in, preview-token-gated `aw migrate questions` command for upgrading legacy Markdown OQs without silently mutating terminal artifacts.

### Non-goals

- **Mandatory rewrite of terminal historical artifacts:** Existing legacy Markdown OQs in `executed/`, `superseded/`, `not-executed/`, `done/`, and `implemented/` remain readable as-is; migration is strictly opt-in.
- **Duplicated Markdown OQ mirrors:** Tools must not maintain a synchronized Markdown copy of `v2` open questions inside artifact `.md` bodies.
- **Forcing the runner box UI onto live interactive agents:** Live chat agents must follow the language, evidence, and content rules of `.aw/system/workflows/askme/askme.md`, but must not wrap chat questions in the runner's ASCII/Unicode box frame.
- **SQLite as the authoritative store:** `.aw/state/index.db` remains a gitignored, rebuildable cache per spec `45xew-rij49`, never a committed database and never the sole copy of a decision.
- **Automated judgment of prose quality:** Validators enforce schema presence, types, lengths, and closed enums; they cannot prove semantic clarity, which remains governed by author/reviewer discipline and `.aw/system/workflows/askme/askme.md`.

## 4. Required behavior

Use **must** / **must not** for mandatory requirements, **should** for recommendations, and **may** for explicitly permitted behavior.

### R-01: Question writing, clarity, and evidence standard (all agents)

- Every agent composing a question for a human (whether in live chat, inside an artifact, or inside a runner worker outcome JSON) must write in clear, concise, plain, precise, accurate, straightforward, and jargon-free language.
- Every question must follow the ASD-STE100 Simplified Technical English writing rules (short complete sentences, active voice naming actor and action, one main idea per sentence, consistent terms, explicit conditions and consequences, no filler or rhetorical bloat), with the sole exception of vocabulary where deviating from ASD-STE100's controlled dictionary increases clarity without introducing jargon.
- Every question must assume the user understands what the project is generally about, but does **not** know what the specific artifact is about, does **not** remember earlier discussion, and does **not** know the exact current state of the repository. The question must briefly restate what the artifact is and its purpose, and provide sufficient context for a naive user with no prior knowledge of the artifact to answer without opening files or scrolling.
- Before writing a question, an option, or a recorded resolution, the agent must establish facts from the repository:
  - read the relevant code, records, established decisions, and other available evidence needed to describe the subject accurately;
  - measure any quantity that could affect the choice and can reasonably be measured;
  - check every factual statement taken from a record (such as a count, a list of which record types carry a field, or a claim about current behavior) against the repository; if the statement is false, state the corrected fact in the prompt and explicitly note that the record was wrong, and never repeat an unchecked premise.
- Every agent must apply the decision-classification and recording rules defined in `.aw/system/workflows/askme/askme.md`:
  - distinguish **answered by an approved decision rule**, **requires the user**, and **can wait**; a code comment, docstring, default argument, current behavior, or consistency with another command is evidence to include in the question, never an approved decision rule that answers a `Blocking: yes` question on its own;
  - ask one decision per question, avoid strawman options or invented numbers, avoid vague noun placeholders ("the mechanism", "a pair of helpers"), restate any prior decision the question depends on, and never assert approval, readiness, or consent before the user gives it;
  - treat a complaint or clarification request ("I do not understand", "what does X mean?", "use /askme") as a rewrite request, never as a decision;
  - record only reasons the user actually typed (choosing an option is not giving a reason; record `"No reason was given."` when the user typed none), preserve original question text, and persist each definite answer before asking the next question.
- Live interactive agents must follow all content and language rules above using natural prose or the host's interactive question tool and must **not** emit the runner box UI defined in R-05. Artifact open questions and runner-emitted questions must follow both R-01 and the parsable `aw.question/v2` schema in R-02.

### R-02: Unified `aw.question/v2` parsable schema

- Artifact open questions (stored in `.aw/records/meta/<artifact-id>.jsonl`) and mid-run runner questions (stored in `<run_dir>/questions/<qid>.json` via `agent_workflows/question_inbox.py` and emitted by workers via `runner_shared.questions_schema_literal`) must share one canonical JSON schema (`"schema": "aw.question/v2"`).
- Each `aw.question/v2` question payload must contain:
  - `schema`: literal string `"aw.question/v2"`.
  - `qid`: non-empty string matching `OQ-[0-9]{2,}` (or `^[A-Za-z0-9][A-Za-z0-9._-]{1,39}$`) for artifact OQs, or `question_inbox.QID_PATTERN` for run-scoped inbox questions.
  - `artifact_id`: canonical artifact ID (`id6` or `id10`) of the owning record.
  - `set_id`: mnemonic SetID of the owning record (or `""` if standalone).
  - `question_kind`: optional closed enum `{"choice", "free_text"}` (defaults to `"choice"` when omitted). When `"choice"`, `options` must contain `2` to `8` objects. When `"free_text"`, `options` must be an empty list (`[]`).
  - `subject_and_purpose`: non-empty string briefly restating what the artifact is, the current situation, and the exact decision needed in plain language (maximum `2000` characters).
  - `evidence`: list of `1` to `12` non-empty strings stating verified repository facts, measurements, or prior decisions consulted (each `<= 400` characters). An empty list (`[]`) is refused unless `evidence_none_reason` (non-empty string, `<= 400` characters) is explicitly supplied explaining why no repository evidence applies; when `evidence` is non-empty, `evidence_none_reason` must be omitted or `null`.
  - `options`: list of `2` to `8` objects when `question_kind == "choice"` (or `[]` when `question_kind == "free_text"`), where each object has:
    - `label`: non-empty single-sentence short label (`<= 140` characters);
    - `description`: non-empty plain-language explanation of what the choice changes, including costs, limitations, dependencies, and consequences (`<= 800` characters).
  - `recommendation`: either:
    - an object `{ "option": <1-based int or exact option label>, "reason": "<non-empty factual why, <= 800 chars>", "strength": "<strength>" }` where `strength` is in the closed 5-point enum `{"very weak", "weak", "medium", "strong", "very strong"}` and `option` resolves to an entry in `options` (`1 <= option <= len(options)` when integer, or exact match to one `options[].label` when string); top-level `recommendation_absence_reason` must be omitted or `null`, and if top-level `recommendation_strength` is also supplied it must equal `recommendation.strength` (never disagree); OR
    - `null` paired with top-level `recommendation_strength: "none"` and a non-empty `recommendation_absence_reason` (`<= 800` characters) explaining why evidence does not support a recommendation (also the only valid form when `question_kind == "free_text"`).
  - `uncertainty`: optional string (`<= 600` characters) or `null`. Must not be required when no material uncertainty exists.
  - `blocking`: boolean (`true` or `false`).
  - `allow_free_text`: boolean (defaults to `true`; runners must always accept free-text answers and clarification requests for human-surfaced questions per backlog `14maq-vav20`).
- Optional typed artifact-governance fields (preserving existing enforced repository gates in `agent_workflows/ipd_schema.py` and `agent_workflows/check_engine.py`, never matched from prose):
  - `owner`: optional non-empty string (`<= 120` characters; required for IPD open questions per `ipd_lint` / `ipd_schema.OQ_FIELDS`).
  - `finding_ids`: optional list of non-empty finding identifiers (for example `["SR-001"]` or `["PR-003"]`) when a `blocking: true` question escalates unfixed review findings, read structurally by `check.review-finding-unescalated` and `aw ipd recheck-readiness --stale-findings`.
  - `carrier`: optional list of canonical artifact IDs (`id6` or `id10`) referencing backlog items or non-terminal plans; `carrier_evidence`: optional repo-relative artifact path; `carrier_declined`: optional non-empty decline reason (`<= 400` characters). These three fields are read structurally by `check.ipd-uncarried-obligation` and `check.ipd-carrier-finished-unverified` for non-blocking `open` or `deferred` OQs.
- Control-character and text safety: all text fields in `aw.question/v2` (`subject_and_purpose`, `evidence[]`, `evidence_none_reason`, `options[].label`, `options[].description`, `recommendation.reason`, `recommendation_absence_reason`, `uncertainty`, `owner`, `carrier_declined`, `answer`, `reason`, `defer_trigger`) must reject disallowed control characters (allowing only `\n` and `\t`, matching `question_inbox._has_disallowed_control_chars`) and must have ANSI escape sequences stripped before display or persistence.
- Resolution fields (recorded on `oq_resolve` / `oq_defer` events and in `answers/<qid>.json`):
  - `status`: closed enum `{"open", "resolved", "deferred"}` (plus `"stale"` for superseded run-inbox questions).
  - `answer`: exact chosen option and/or user-typed free text (disallowed control characters rejected, `<= 4000` characters).
  - `reason`: exact reason supplied by the user, or the literal string `"No reason was given."` when `resolved_by == "user"` and the user typed no reason (never the agent's own option argument). When `resolved_by == "evidence"`, `reason` must be a non-empty citation of the specific approved decision rule (Section 2) that settled the question; `"No reason was given."` must be refused for `resolved_by == "evidence"`.
  - `resolved_by`: `"user"` or `"evidence"` (where `"evidence"` is valid only for an approved decision rule as defined in Section 2).
  - `resolution_source`: `"runner"`, `"askme"`, `"cli"`, or `"migration"`.
  - `resolved_at`: ISO-8601 UTC timestamp.
  - `defer_trigger`: non-empty string (`<= 400` characters) required whenever `status == "deferred"`, stating who will revisit the question or what event triggers reconsideration; deferring a `blocking: true` question while it still blocks must be refused.
- Indexing, fingerprinting, and backward compatibility:
  - Option numbering in `aw.question/v2` (`recommendation.option`) and terminal display (`Option 1`, `Option 2`, ...) is 1-based; at the `question_inbox.write_answer(choice=...)` boundary, runners convert 1-based user selections to 0-based `choice` indices unchanged.
  - `question_inbox.question_fingerprint` must normalize `aw.question/v2` payloads from `(subject_and_purpose, [opt["label"] for opt in options])` so deduplication grouping works identically across `v2` questions and normalized `v1` questions.
  - `question_inbox.py` must continue reading existing `aw.question/v1` run files in old run directories without error, normalizing `text` + parallel `options`/`option_details` into the shared in-memory representation while emitting `aw.question/v2` for all new runs.

### R-03: Authoritative storage in `.aw/records/meta/<artifact-id>.jsonl`

- Authoritative artifact open-question state and history must live as append-only events inside each artifact's existing `.aw/records/meta/<artifact-id>.jsonl` log (managed exclusively through `agent_workflows/artifact_meta.py`), across **all** question-bearing record types (plans, specifications, backlog items, and research records).
- Storing open questions must not create any new sidecar directory (such as `.aw/records/questions/`) and must not require or maintain a duplicated Markdown mirror inside the artifact's `.md` body. For IPDs, `ipd_schema.H_OPEN_QUESTIONS` (`## Open questions`) remains a valid section heading that holds a static empty or pointer body (for example `"Tracked in .aw/records/meta/<artifact-id>.jsonl via aw oq."`) without duplicating `v2` question records in Markdown.
- `agent_workflows/artifact_meta.py` must register four append-only metadata event operations in `COVERED_OPS` and `OP_PAYLOAD_SCHEMAS` (and register `allow-terminal-oq-migration` in `SUPPORTED_OVERRIDES`):
  - `op: "oq_open"`: creates a new structured `aw.question/v2` open question with unique `qid` for that artifact; fails closed if `qid` already exists in **any** state (`open`, `resolved`, or `deferred`) for that artifact.
  - `op: "oq_revise"`: appends a revised `aw.question/v2` payload for an existing `open` `qid` (for example after a human clarification request), preserving the prior `oq_open` event untouched and linking `previous_seq`; fails closed if `qid` does not exist or is not currently `open`. Changing `blocking` from `true` to `false` in `oq_revise` must fail closed unless a non-empty `blocking_change_reason` is supplied and recorded on the event.
  - `op: "oq_resolve"`: appends a resolution payload for an existing `open` or `deferred` `qid`, transitioning it to `status: "resolved"` while preserving the original `oq_open` / `oq_revise` events intact; fails closed if `qid` does not exist, is already `resolved`, or supplies `resolved_by: "evidence"` without a non-empty rule citation in `reason`.
  - `op: "oq_defer"`: appends a deferral payload with required non-empty `defer_trigger` for an existing `open` `qid` with `blocking: false`; fails closed if `qid` does not exist, is already `resolved`, has `blocking: true`, or omits `defer_trigger`.
- Leak-sanitizer and local-path safety: writer-side `oq_*` appends must run `artifact_meta._check_string_safety` and `artifact_meta.find_absolute_path_in_text` against tracked text fields so machine-local absolute paths and secret patterns cannot enter `.aw/records/meta/<artifact-id>.jsonl` (retaining the existing `migration_import=True` exemption solely for verbatim historical migration under R-07).
- Terminal artifact immutability and OQ-30 gate integration: normal `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` writes must be refused on terminal artifacts (`executed`, `superseded`, `not-executed` for plans; `implemented`, `superseded` for specs; `done` for backlog items; `archived`, `superseded` for research records), consistent with `AGENTS.md` and the terminal-log append rules of spec `45xew-rij49` OQ-30. `agent_workflows/hooks/meta_log_append_gate.py` (`check.meta-log-append`) must enforce this terminal refusal for `oq_*` events across all terminal artifact types while permitting opt-in migration appends (`oq_open`, `oq_resolve`, `oq_defer`) that carry `overrides: ["allow-terminal-oq-migration"]` and `resolution_source: "migration"` from `aw migrate questions --include-terminal` (R-07).
- Cache compactness guard: when `artifact_meta.py` populates `rev_log_states.state_json` for git-blob history checks, it must store only compact per-`qid` summaries and payload digests (not full `subject_and_purpose`, `evidence`, or `options` prose), preventing quadratic growth of `rev_log_states`.
- `aw show <artifact-id> --history` must render `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` events concisely in causal `seq` order alongside lifecycle, review, and field-change events.

### R-04: Lightweight SQLite index (`open_questions` table in `.aw/state/index.db`)

- `agent_workflows/artifact_meta.py` must add a rebuildable `open_questions` table to `.aw/state/index.db` (registering `"open_questions"` in `CACHE_TABLES_4_5A` and bumping `LOADER_VERSION` so stale local caches rebuild cleanly via `compute_schema_hash`) containing only compact index columns (never full option descriptions or multi-kilobyte evidence arrays):
  - `artifact_id TEXT NOT NULL`
  - `qid TEXT NOT NULL`
  - `set_id TEXT NOT NULL DEFAULT ''`
  - `artifact_type TEXT NOT NULL`
  - `artifact_status TEXT NOT NULL`
  - `format TEXT NOT NULL` (`'v2'` or `'legacy'`)
  - `status TEXT NOT NULL` (`'open'`, `'resolved'`, or `'deferred'`)
  - `blocking INTEGER NOT NULL` (`0` or `1`)
  - `recommendation_strength TEXT NOT NULL DEFAULT 'none'`
  - `created_at TEXT`
  - `resolved_at TEXT`
  - `resolved_by TEXT`
  - `summary TEXT NOT NULL DEFAULT ''` (single-line truncated excerpt `<= 160` characters)
  - `source_path TEXT NOT NULL` (repo-relative POSIX path to `.aw/records/meta/<id>.jsonl` for `v2` or the `.md` record for `legacy`)
  - `source_seq INTEGER` (`seq` of the active `oq_open`/`oq_revise` event in `meta/<id>.jsonl`, or `NULL` for `legacy`)
  - `PRIMARY KEY (artifact_id, qid)`
- Indexes must be created on `(status, blocking)`, `(set_id, status)`, and `(artifact_id)`.
- The table must be refreshed incrementally during `artifact_meta` cache sync using the existing `(mtime_ns, size)` check so unchanged files incur zero file opens or reads (zero added `stat()` or `readdir()` RPCs on HPC filesystems). When an artifact's `.aw/records/meta/<artifact-id>.jsonl` changes (for example on a status transition), sync must refresh `open_questions.artifact_status` for both `v2` and `legacy` rows of that artifact without reopening unchanged `.md` files.
- During index sync, `artifact_meta` must index both:
  1. structured `v2` events from `.aw/records/meta/<artifact-id>.jsonl` (`format = 'v2'`); and
  2. read-only legacy Markdown `## Open questions` entries (`format = 'legacy'`) across plans, specifications, and backlog items whenever no `v2` entry with the same `(artifact_id, qid)` supersedes them.
- `body_metrics.oqs` and `body_metrics.rqs` (and `aw attention`) must agree with the `open_questions` table counts for every artifact, eliminating double-counting and exposing spec/backlog OQs alongside plan OQs.
- Runners and `aw oq list` must query the `open_questions` SQLite table to locate open or blocking questions without scanning Markdown files, and load the full `aw.question/v2` display payload (including optional `owner`, `finding_ids`, and `carrier*` fields when needed by validators) on demand from `.aw/records/meta/<artifact-id>.jsonl` using `source_seq`.

### R-05: Standard runner box prompt format (runners only)

- One shared formatter (for example `agent_workflows/question_render.py::render_question_box`) must render every question displayed by a runner during an active run, preflight collection, parked drain, `aw runs answer`, or `aw oq show`, across all shipped runner hosts (`oc`, `agy`) and any additional host runner built on the shared runner layer (such as `kiro`, tracked by `kirorunner` / `12vif-had28`).
- When color is disabled, the rendered output must follow this structural layout:

```text
╭─ Question 3 of 4: Set: <set-id> ID: <artifact-id> QID: <qid> ──────────────────────────────────────────────╮
│ Subject and purpose: <brief restatement of the artifact, current situation, and exact decision needed>     │
├─ Evidence ─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ - <verified fact or measurement>                                                                           │
│ - <verified fact or measurement>                                                                           │
├─ Options ──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Option 1: <option short sentence>                                                                          │
│     <option description: what changes, costs, limitations, consequences>                                   │
│ Option 2: <option short sentence>                                                                          │
│     <option description: what changes, costs, limitations, consequences>                                   │
├─ Recommendation (<very weak | weak | medium | strong | very strong>) ──────────────────────────────────────┤
│ Choose <recommended option and factual reason why>                                                         │
├─ Uncertainty ──────────────────────────────────────────────────────────────────────────────────────────────┤
│ <material unknowns that could change the answer>                                                           │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
Answer:
```

- Detailed rendering rules:
  - **Header:** Shows 1-based position (`Question <N> of <M>`), `Set: <set-id>` (or `Set: none` if standalone), `ID: <artifact-id>`, and `QID: <qid>`. Never displays an opaque group hash (`[g-...]`) as the primary label. If the header text would exceed the clamped box width (for example a long run-scoped `QID` on a 72-column terminal), the renderer must keep the top border within box width by placing overflow metadata onto a wrapped continuation line at the top of the box body rather than breaking right-border alignment.
  - **Multi-item grouping:** When a question is deduplicated across multiple items in a run (`QuestionGroup` with `len(members) > 1`), the header names the primary item and the first line inside the top section displays `Affects <K> items: <set-id>/<id> (<title>), ...` so the operator sees every affected artifact inside the box.
  - **Color, bold emphasis, and width measurement:** Styling decisions must route through `agent_workflows/term.py::should_color` (honoring interactive terminal (TTY), `NO_COLOR`, `FORCE_COLOR`, and `TERM=dumb`). When color is enabled at an available color depth, the box borders use the run status bar's border color. On streams that support the rounded status-bar cap glyphs, the header and section labels use capped, colored backgrounds; otherwise labels retain the plain layout above. `Subject and purpose:` and `Option <k>:` are rendered in bold. Color or bold must never be the sole signal of structure; plain text and borders carry the full hierarchy. Before wrapping or border alignment, the renderer must strip ANSI escape sequences (`term.strip_ansi`) and disallowed control characters from all interpolated question text and measure column width with `term.visible_width` (never `len()` or per-renderer width guesses).
  - **Recommendation section:** Header shows `Recommendation (<strength>)` using the 5-point scale (`very weak`, `weak`, `medium`, `strong`, `very strong`). When `recommendation` is an object, the body names the recommended option and factual reason cleanly (avoiding duplicate leading verbs such as `"Choose Choose ..."`). When `recommendation` is `null` (`strength == "none"`), the header reads `Recommendation (none)` and the body states `recommendation_absence_reason`.
  - **Optional Uncertainty section:** When `uncertainty` is `null` or empty after stripping whitespace, the `├─ Uncertainty ─┤` divider and section must be **omitted completely** (never printing an empty box or forcing synthetic uncertainty).
  - **Wrapping and width:** Body lines wrap cleanly on word boundaries to fit the detected terminal width (clamped to `[72, 120]` columns, defaulting to `110` when width is unavailable) with vertical side borders aligned on every row.
  - **Graceful encoding and accessibility fallback:** When `term.should_color` is false (`NO_COLOR`, `TERM=dumb`, or non-TTY without `FORCE_COLOR`), the renderer omits ANSI codes. When stdout encoding cannot represent Unicode box-drawing characters (`╭─╮│├┤╰╯`), the renderer falls back to plain ASCII borders (`+-`, `|`, `+-`, `+-`).
  - **Answer prompt line:** Prints `Answer: ` directly below the bottom border, preceded or accompanied by a short hint that the user may enter an option number, a free-text decision, or a clarification request (aligning with backlog `14maq-vav20`), and prints an explicit timeout notice if the prompt expires (aligning with backlog `41den-soc33`).
  - **Offline `<run_dir>/answers.md` rendering:** `question_inbox.write_answers_file` must render `aw.question/v2` question groups with labeled sections (`Subject and purpose`, `Evidence`, `Options`, `Recommendation (<strength>)`, optional `Uncertainty`), plain-language artifact context (set, ID, title, type, relative path), free-text and clarification guidance, and the existing `<!-- aw:group <group_id> -->` routing markers so `question_inbox.ingest_answers_file` continues ingesting answers unchanged.
  - **Live agent exclusion:** Interactive chat agents must not render this box format; this format is strictly for programmatic runner and CLI rendering.

### R-06: CLI verbs and validation integration

- The CLI must expose an `aw oq` command group (supporting `--agent`, `--json`, `--yes`, and `--commit`/`--no-commit` flags matching existing record-mutation verbs: in `--agent` or `--json` mode, mutating verbs require `--yes` to confirm without auto-committing, and emit schema-valid `aw.agent/v1` records):
  - `aw oq add <artifact-id> --from-json <file|-> [--qid OQ-NN] [--commit]`: validates an `aw.question/v2` payload (including optional `owner`, `finding_ids`, and `carrier*` fields) and appends an `oq_open` event to `.aw/records/meta/<artifact-id>.jsonl`.
  - `aw oq revise <artifact-id> <qid> --from-json <file|-> [--blocking-change-reason <text>] [--commit]`: validates a revised `aw.question/v2` payload for an existing `open` `qid` and appends an `oq_revise` event linking `previous_seq` (requiring `--blocking-change-reason` if `blocking` changes from `true` to `false`).
  - `aw oq list [--set <set-id>] [--id <artifact-id>] [--status open|resolved|deferred|all] [--blocking] [--format v2|legacy|all]`: queries the SQLite `open_questions` table directly and emits a compact table or structured JSON/agent output.
  - `aw oq show <artifact-id> [<qid>] [--all]`: reads the full `aw.question/v2` payload from `.aw/records/meta/<artifact-id>.jsonl` (or falls back cleanly to legacy Markdown OQ display) and renders it with the R-05 box formatter.
  - `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] [--by user|evidence] [--source cli|askme|runner] [--commit]`: appends an `oq_resolve` event; defaults `--reason` to `"No reason was given."` only when `--by user` and `--reason` is omitted, and refuses `--by evidence` unless a non-empty `--reason` cites an approved decision rule (Section 2).
  - `aw oq defer <artifact-id> <qid> --trigger <text> [--carrier <id>...] [--carrier-evidence <path>] [--carrier-declined <reason>] [--commit]`: appends an `oq_defer` event for a non-blocking `open` question; refuses if `blocking` is `true` or `--trigger` is empty.
  - `aw oq check [<artifact-id>]`: validates all structured `v2` open questions against R-02 and reports missing fields, invalid strength values, disallowed control characters, or malformed events fail-closed.
- Unified validation and gate integration: `aw check`, `aw check meta`, `aw ipd lint`, `aw specs check`, `plan_readiness.approval_refusals` (gating `aw ipd set approved` and `aw specs set approved`, preserving `--allow-open-questions` override behavior), `aw ipd recheck-readiness --stale-findings`, `check.review-finding-unescalated`, and `check.ipd-uncarried-obligation` must read unified `v2` + grandfathered `legacy` OQs (via `artifact_meta` / `open_questions`), validate `oq_*` events in `.aw/records/meta/<artifact-id>.jsonl`, and enforce blocking-OQ, finding-escalation, and carrier gates across plans, specs, and backlog items without requiring Markdown mirrors.
- `runner_shared.collect_preflight_questions` and `runner_shared.record_oq_answer` must read from and write to `.aw/records/meta/<artifact-id>.jsonl` (`oq_resolve`) for `v2` questions, falling back to the legacy Markdown path only for `format == "legacy"` records.

### R-07: Opt-in historical migration (`aw migrate questions`)

- `aw migrate questions` must follow the exact preview-only default and state-bound `--preview-token` safety pattern established by `aw migrate artifact-ids` (`76yeh-wib20`):
  - Bare `aw migrate questions` (or `--preview` / `--dry-run`) scans legacy Markdown `## Open questions` sections without mutating disk and prints counts by directory (`pending`/active vs terminal) plus a state-bound `--preview-token`.
  - `aw migrate questions --apply --preview-token <token>` appends migrated `oq_open` events (plus `oq_resolve` for `resolved` legacy OQs and `oq_defer` for `deferred` legacy OQs, tagging `resolution_source: "migration"`) into `.aw/records/meta/<artifact-id>.jsonl` without editing or deleting legacy Markdown `.md` bodies (`v2` supersedes `legacy` in the `open_questions` table and validators).
  - Deterministic legacy-to-v2 mapping (so migrated records pass `aw oq check` without fabricating evidence or options): set `question_kind: "free_text"`, `options: []`, `evidence: []`, `evidence_none_reason: "Migrated from legacy Markdown Open questions section; no structured evidence list was recorded."`, `recommendation: null`, `recommendation_strength: "none"`, and `recommendation_absence_reason: "Migrated from legacy Markdown Open questions section; no structured recommendation was recorded."`; preserve the original heading and body text in `subject_and_purpose`, preserve `blocking`, `owner`, `finding_ids`, and `carrier`/`carrier_evidence`/`carrier_declined` verbatim, preserve recorded resolution text verbatim on `oq_resolve`, and use the recorded deferral rationale as `defer_trigger` on `oq_defer`.
  - Terminal artifacts (`executed/`, `superseded/`, `not-executed/`, `done/`, `implemented/`, and terminal research records) must be left untouched unless the operator explicitly passes `--include-terminal`, preserving `AGENTS.md` terminal immutability by default. When `--include-terminal` is passed, migrated appends on terminal logs carry `overrides: ["allow-terminal-oq-migration"]` so `check.meta-log-append` (OQ-30) accepts the opt-in migration while continuing to refuse ordinary `oq_*` writes on terminal logs.
  - Re-running `aw migrate questions` after applying must be an idempotent no-op.

### R-08: Workflow and prompt alignment (`.aw/system/workflows/askme/askme.md`)

- `.aw/system/workflows/askme/askme.md` (updated alongside this specification in commit `74fd8587` and maintained as the single authoritative instruction set for formulating human questions across all agents) must preserve and enforce:
  - the explicit ASD-STE100 rule (strict adherence except vocabulary when deviating increases clarity without introducing jargon);
  - the naive-user artifact restatement rule (assume the user knows the project generally, not the specific artifact or exact current project state; briefly restate what the artifact is);
  - the complete "Establish facts before writing/asking" verification and measurement rules;
  - the distinction between live interactive agents (general askme format in prose or host question tool, never the runner box) and artifact/runner questions (same content and writing rules, emitted in parsable `aw.question/v2` structure for runner box rendering);
  - full preservation of all existing regression-tested rules (`tests/test_askme_command_delivery.py`: bare `/askme` no-scan scope, commands-never-answers, approved decision rule sources, premise checking, verbatim user reasons with `"No reason was given."`, and write-each-answer-before-next-question).
- Until the `aw oq` CLI verbs and `aw.question/v2` validator are implemented, agents continue recording artifact answers through the existing Markdown `## Open questions` rules in `askme.md`.

## 5. Architecture and data flow

### Entity relationships

```mermaid
erDiagram
    ARTIFACT ||--o{ META_EVENT : "appends to meta/<id>.jsonl"
    META_EVENT ||--o| OQ_PAYLOAD : "carries aw.question/v2"
    ARTIFACT ||--o{ OPEN_QUESTIONS_ROW : "indexed in index.db"
    RUN_INBOX_QUESTION ||--|| OQ_PAYLOAD : "uses same aw.question/v2"
    OPEN_QUESTIONS_ROW ||--o| RUNNER_BOX : "loads payload by source_seq when displayed"
    RUN_INBOX_QUESTION }o--o| RUNNER_BOX : "grouped and rendered via shared formatter"
```

### Question lifecycle and runner display flow

```mermaid
flowchart TD
    A["Agent identifies human decision"] --> B{"Live interactive agent or artifact/runner?"}
    B -->|Live interactive agent| C["Apply askme.md rules in chat prose or host tool (no runner box)"]
    B -->|Artifact OQ| D["Append oq_open (aw.question/v2) to meta/<id>.jsonl via aw oq add"]
    B -->|Mid-run worker| E["Emit aw.question/v2 in worker outcome JSON to questions/<qid>.json"]
    D --> F["Incremental index sync updates open_questions table in index.db"]
    F --> G["Runner queries open_questions table and loads payload at source_seq"]
    E --> H["Runner groups and loads questions/<qid>.json"]
    G --> I["Shared question_render formats rounded box card and Answer prompt"]
    H --> I
    I --> J{"User response?"}
    J -->|Clarification request| K["Append oq_revise or re-ask in worker turn (never treat as decision)"]
    K --> I
    J -->|Timeout or no answer| M["Print timeout notice and park open question to answers.md"]
    J -->|Definite answer| L["Append oq_resolve or write answers/<qid>.json with user reason or default"]
```

## 6. Acceptance criteria

| ID | Covers | Criterion | Falsifiable evidence |
| --- | --- | --- | --- |
| AC-01 | R-02 | `aw.question/v2` validator accepts complete structured questions across both artifact OQs and worker `questions[]`, enforces `question_kind` (`choice` vs `free_text`), accepts `uncertainty: null`, accepts `recommendation: null` with `recommendation_strength: "none"` and `recommendation_absence_reason`, accepts optional `owner`/`finding_ids`/`carrier*` fields, normalizes `question_fingerprint` across `v1`/`v2`, and rejects missing fields, invalid strength values, conflicting recommendation fields, or disallowed control characters with a diagnostic naming the failing field. | Automated behavioral tests driving the validator and `question_fingerprint` with valid, `free_text`, missing-field, bad-strength, conflicting-recommendation, control-character, governance-field, null-uncertainty, and null-recommendation payloads, asserting exact pass/fail verdicts and diagnostic text. |
| AC-02 | R-03 | `aw oq add`, `aw oq revise`, `aw oq resolve`, and `aw oq defer` append valid registered events to `.aw/records/meta/<artifact-id>.jsonl` for plans, specs, backlog items, and research records without creating sidecar files or editing artifact `.md` bodies; duplicate `qid` in any state refuses fail-closed; `oq_revise` requires `blocking_change_reason` when downgrading `blocking`; `oq_resolve` refuses `--by evidence` without a rule citation; tracked writes reject machine-local paths via leak-sanitizer; terminal artifacts refuse normal `oq_*` writes in both writer and `check.meta-log-append`; blocking-defer refuses fail-closed; `rev_log_states.state_json` excludes full question prose. | Behavioral CLI, `artifact_meta`, and `meta_log_append_gate` tests across all four record types verifying JSONL append-only integrity, zero extra files created, duplicate-QID refusal, blocking-downgrade refusal, evidence-citation refusal, local-path leak refusal, terminal refusal, blocking-defer refusal, compact `rev_log_states.state_json`, and `aw check meta` exit `0`. |
| AC-03 | R-04 | `aw index rebuild` (triggered via bumped `LOADER_VERSION` and `CACHE_TABLES_4_5A`) and incremental sync populate `open_questions` in `.aw/state/index.db` with both `v2` meta-log OQs and read-only `legacy` Markdown OQs (across plans, specs, and backlog items), matching `body_metrics` counts; status transitions on `meta/<id>.jsonl` refresh `open_questions.artifact_status` for both `v2` and `legacy` rows; warm sync on an unchanged tree opens zero metadata files and adds zero extra `stat()`/`readdir()` calls. | Behavioral tests on a mixed `v2` + `legacy` repo verifying SQLite `open_questions` rows, index presence, `artifact_status` refresh on transition, parity with `aw attention` / `body_metrics`, and a warm-sync probe confirming zero extra file opens or directory entries. |
| AC-04 | R-05 | Shared box renderer outputs the rounded box layout with header (`Question N of M: Set: <set-id> ID: <artifact-id> QID: <qid>`), colored borders and capped section labels when supported, bold `Subject and purpose:` and `Option k:` when styling is enabled, `Evidence`, `Options`, `Recommendation (<strength>)`, optional `Uncertainty` (omitted when absent), multi-item `Affects K items:` line for grouped questions, narrow-header overflow handling, ANSI/control stripping, `term.visible_width` alignment, `NO_COLOR`/`FORCE_COLOR`/`TERM=dumb` handling, and ASCII border fallback on non-Unicode streams; `question_inbox.write_answers_file` renders `v2` sections with preserved `<!-- aw:group ... -->` markers for `ingest_answers_file`. | Dedicated question-renderer behavioral tests and runner drain/preflight/`answers.md` round-trip tests across TTY, `NO_COLOR=1`, `FORCE_COLOR=1`, `TERM=dumb`, narrow terminal width with long QIDs, ANSI-injected text, wide Unicode characters, ASCII-only encoding, grouped multi-item questions, and absent-uncertainty inputs. |
| AC-05 | R-06 | `aw oq` (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`) works in human, `--json`, and `--agent` modes (schema-valid `aw.agent/v1` records, `--yes` confirmation on mutations); `plan_readiness.approval_refusals`, `aw ipd lint`, `aw specs check`, `check.review-finding-unescalated`, `check.ipd-uncarried-obligation`, and `aw ipd recheck-readiness --stale-findings` enforce gates across unified `v2` + `legacy` OQs; shipped runners (`oc`, `agy`, plus any future host sharing the runner layer) collect preflight `v2` OQs from SQLite/`meta/<id>.jsonl`, display them via the box renderer, and persist resolutions back to `meta/<id>.jsonl` with `"No reason was given."` when `--by user` supplies no reason. | End-to-end CLI conformance tests, approval/lint/carrier/escalation gate tests (for plans and specs), and offline fake-runner queue tests across shipped host runners (`oc`, `agy`) verifying preflight display, answer persistence, `"No reason was given."` default, and legacy `v1`/`legacy`-Markdown compatibility. |
| AC-06 | R-07 | `aw migrate questions` previews counts without mutating disk, requires a valid `--preview-token` for `--apply`, migrates non-terminal legacy Markdown OQs (`open`, `resolved`, and `deferred`, including `owner`/`finding_ids`/`carrier*`) into `meta/<id>.jsonl` using the deterministic `free_text` mapping without editing `.md` bodies, produces records that pass `aw oq check`, leaves terminal artifacts untouched unless `--include-terminal` is passed (stamping `allow-terminal-oq-migration` so `check.meta-log-append` passes), and is idempotent on re-run. | Behavioral migration tests on a seeded repository containing active (`open`, `resolved`, `deferred`) and terminal legacy OQs verifying preview invariance, stale-token refusal, zero `.md` body edits, `aw oq check` pass, terminal preservation, `--include-terminal` passing `check.meta-log-append`, lossless field transfer, and idempotent second run. |
| AC-07 | R-01, R-08 | `.aw/system/workflows/askme/askme.md` preserves the ASD-STE100 rule (with clarity-only vocabulary exception), naive-user artifact restatement rule, fact-checking rule, and explicit separation between live agent prose and parsable artifact/runner format, while preserving all existing regression-tested rules (`tests/test_askme_command_delivery.py` passes). | `python3 -m pytest tests/test_askme_command_delivery.py` passing with installer round-trip verification of `.aw/system/workflows/askme/askme.md`. |

## 7. Decisions

| ID | Decision | Chosen | Alternatives rejected | Basis | Irreversible once published? |
| --- | --- | --- | --- | --- | --- |
| D-1 | Authoritative OQ storage location | Append-only events (`oq_open`, `oq_revise`, `oq_resolve`, `oq_defer`) inside existing `.aw/records/meta/<artifact-id>.jsonl` (Option 3) | Separate `.aw/records/questions/<id>.jsonl` sidecar (Option 4), per-question files (Option 5), Markdown-only (Option 1), SQLite-only (Option 6) | HPC cluster metadata RPC latency (`0.4 s` local vs `7 s` on cluster); `3,771` existing meta logs (`3.3 KB` median) allow zero extra `stat()`/`readdir()` RPCs and one causal `seq` timeline | **Yes** (tracked JSONL event op schema in `.aw/records/meta/`) |
| D-2 | Markdown OQ mirror in artifact bodies | No Markdown mirror for `v2` OQs; `.aw/records/meta/<id>.jsonl` is the single source of truth | Tool-generated summary table mirrored into `## Open questions` (Option 7) | Maintainer does not read plans on GitHub web UI; avoids mirror-drift tooling and two-file commit churn across thousands of commits | No (an opt-in display generator could be added later without breaking storage) |
| D-3 | Recommendation strength scale | 5-point scale (`very weak`, `weak`, `medium`, `strong`, `very strong`) plus `"none"` | 7-point scale adding `medium weak` and `medium strong` | Distinct, consistent steps for humans and models; already enforced in `runner_shared.QUESTION_RECOMMENDATION_STRENGTHS` and `askme.md` | **Yes** (once published in `aw.question/v2` enum) |
| D-4 | Uncertainty field display | Optional; omit `├─ Uncertainty ─┤` section entirely when null or empty | Always render section with `None` or require non-empty uncertainty | Maintainer ruling (2026-12-05): do not force uncertainty when none exists | No |
| D-5 | Multi-item grouped question display | Show primary `Set`/`ID`/`QID` in box header and list all affected items inside the top section (`Affects K items: ...`) | Repeat full box per item or hide secondary items behind a group hash | Maintainer ruling (2026-12-05) aligned with backlog `14maq-vav20` R2 and `41den-soc33` item 3 | No |
| D-6 | Historical Markdown OQ compatibility | Automatic read-only indexing (`format="legacy"`) in SQLite `open_questions` table plus opt-in `aw migrate questions` (non-terminal by default) | Forced bulk rewrite of `1,783` terminal Markdown files | `99.7%` of legacy OQ files are terminal (`executed/`, `superseded/`, `done/`); preserves `AGENTS.md` terminal immutability while giving any upgrading repository a clean opt-in path | No |

## 8. Compatibility and migration

- **Existing repositories and terminal records:** Zero forced migration. `aw index rebuild` indexes existing Markdown OQs as `format="legacy"` automatically so `aw attention`, `aw oq list`, `plan_readiness.approval_refusals`, and runner preflight continue working on day one.
- **IPD `## Open questions` section compatibility:** `ipd_schema.H_OPEN_QUESTIONS` remains a valid required heading in IPDs; `v2`-authored plans keep it as an empty or static pointer section without duplicating `v2` OQs in Markdown.
- **Existing `aw.question/v1` run directories:** `question_inbox.py` retains read compatibility for `aw.question/v1` files in historical `.aw/records/runs/` directories while writing `aw.question/v2` for new runs.
- **ID format compatibility:** All schemas, SQLite columns, CLI arguments, and box headers accept both legacy `id6` and `id10` artifact IDs per spec `76yeh-wib20`.
- **SQLite cache schema bump:** Adding `"open_questions"` to `artifact_meta.CACHE_TABLES_4_5A` and bumping `artifact_meta.LOADER_VERSION` updates `compute_schema_hash` so existing local `.aw/state/index.db` caches rebuild cleanly on first access.
- **Related open backlog items:** Implementing this specification directly delivers the structured question schema, naive-user artifact context, and box rendering overlap of open backlog items `14maq-vav20` and `41den-soc33` (consolidating `14maq-vav20`'s top three prose fields into `subject_and_purpose` alongside structured `evidence`, `options`, `recommendation`, and optional `uncertainty`). Implementation plans graduating this spec should reference those items and coordinate closure of any shared requirements while keeping `41den-soc33` timeout notification and `14maq-vav20` clarification loop explicitly traced.

## 9. Honest limits

1. **Schema validation cannot guarantee prose clarity.** `aw oq check` and the runner validator enforce structural presence (`subject_and_purpose`, `evidence`, `options`, `recommendation`), closed enums, control-character safety, and length limits. They cannot mechanically prove that an agent followed ASD-STE100 or avoided subtle jargon; prose quality still relies on `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/technical-writing/technical-writing.md`, and review.
2. **Legacy Markdown OQs lack structured v2 fields.** Historical Markdown OQs indexed as `format="legacy"` (or migrated by `aw migrate questions`) only carry their recorded heading, blocking flag, status, owner, finding/carrier tags, and rationale text; they cannot retroactively synthesize verified evidence lists or option tables that were never authored (R-07 maps them deterministically as `question_kind: "free_text"` with explicit migration-absence reasons).
3. **HPC cluster latency depends on `.aw/state/index.db` placement too.** Keeping OQs inside existing `.aw/records/meta/<id>.jsonl` prevents adding metadata RPCs on Lustre/GPFS/NFS, but SQLite file locking and write-ahead logging (WAL) over a network filesystem remain an orthogonal factor outside this specification's scope.
4. **Terminal width and font rendering vary across terminals.** The rounded Unicode box relies on monospace alignment and UTF-8 terminal support; non-UTF-8 or narrow terminals degrade to ASCII borders or wrapped lines, and ambiguous East Asian display widths cannot be guaranteed identical across every terminal emulator (`agent_workflows/term.py`).
5. **Transitional `askme.md` reference window.** Commit `74fd8587` aligned `.aw/system/workflows/askme/askme.md` ahead of implementation, including references to `aw.question/v2` and `aw oq resolve`. Until this specification is implemented, those CLI verbs are not yet present and agents continue using the legacy Markdown `## Open questions` recording path documented in the same file.

## 10. Open questions

No blocking open questions remain for specification review. All architectural choices (storage location, no Markdown mirror, 5-point strength scale, optional omitted uncertainty, grouped-item display, and opt-in legacy migration) were settled with the maintainer on 2026-12-05 (Section 7 Decisions D-1 through D-6).

## 11. Dependencies and implementation

- **Governing specifications (extended additively, not weakened):**
  - Spec `45xew-rij49` (`Artifact metadata store`, status `implemented`): owns `.aw/records/meta/<id>.jsonl` append-only log format, OQ-30 terminal append rules, locking, and `.aw/state/index.db` rebuildable cache.
  - Spec `21bis-mex58` (`Mid-run question surfacing`, status `implemented`): owns per-run question inbox, deduplication grouping, parking, `<run_dir>/answers.md`, and answer routing.
  - Spec `76hik-sih74` (`aw <host> run`, status `approved`): owns runner queue orchestration and preflight prompting.
  - Spec `76yeh-wib20` (`Human-scannable artifact IDs and mnemonic SetIDs`, status `approved`): owns `id10`/SetID grammar and the `--preview-token` migration contract.
- **Related upcoming host runner (orthogonal, not a prerequisite):**
  - Plan Set `kirorunner` (`12vif-had28`, status `approved`): delivers `aw kiro run`; once implemented on the shared runner layer, it inherits the R-05 box renderer and preflight path automatically without blocking this specification's implementation on shipped runners (`aw oc run`, `aw agy run`).
- **Related open backlog items:**
  - `14maq-vav20` (`Runner questions follow /askme and support free-text answers and a clarification re-ask loop`): aligns worker schema, free-text guidance, `answers.md` rendering, and clarification loop.
  - `41den-soc33` (`Runner drain question prompt timeout notification and formatting`): aligns terminal box styling, `NO_COLOR`/TTY handling, and timeout notice.
  - `34xiw-boc63` (`Make /askme mandatory for substantive human questions and decisions`): complementary live-agent trigger work.
- **Companion workflow update (already landed):** `.aw/system/workflows/askme/askme.md` and `tests/test_askme_command_delivery.py` were updated alongside this specification in commit `74fd8587` (R-08).

## 12. Evidence

- Repository measurements collected at HEAD `6c42d291` (2026-12-06) against `.aw/records/meta/` and `.aw/records/`, plus `.aw/state/index.db` main-checkout baseline (2026-12-05): `3,772` metadata logs (`14.51 MiB` / `15.22 MB` total, `3.3 KB` median, `9.2 KB` p95, `55.1 KB` max); `5,486` Markdown files under `.aw/records/` (`5,460` excluding `README.md`); `1,807` Markdown records with parsed `### OQ-` / `### RQ-` entries (`1,786` plans, `2` backlog items, `19` specs; `1,788` plans+backlog holding `3,126` entries: `357` open, `2,769` resolved; `1,783` of `1,788` in terminal directories; `5` in `plans/pending` with `0` open and `9` resolved); `43` of `54` specs mentioning open questions; `.aw/state/index.db` baseline size `39.3 MB`.
- Codebase inspection on 2026-12-05 and 2026-12-06: `agent_workflows/artifact_meta.py` (`COVERED_OPS`, `OP_PAYLOAD_SCHEMAS`, `SUPPORTED_OVERRIDES`, `LOADER_VERSION`, `CACHE_TABLES_4_5A`, `_check_string_safety`, `find_absolute_path_in_text`, `body_metrics`, `rev_log_states`), `agent_workflows/hooks/meta_log_append_gate.py` (`_terminal_statuses`, `_terminal_append_refusal`), `agent_workflows/ipd_schema.py` (`H_OPEN_QUESTIONS`, `OQ_FIELDS`, `CARRIER_FIELDS`), `agent_workflows/check_engine.py` (`check.review-finding-unescalated`, `check.ipd-uncarried-obligation`), `agent_workflows/plan_readiness.py` (`approval_refusals`, `has_unresolved_blocking_question`), `agent_workflows/status_set.py` (plans and specs approval gate), `agent_workflows/question_inbox.py` (`QuestionGroup`, `format_question_group_for_terminal`, `write_answers_file`, `ingest_answers_file`, `_has_disallowed_control_chars`, `aw.question/v1`), `agent_workflows/runner_shared.py` (`QUESTION_RECOMMENDATION_STRENGTHS`, `questions_schema_literal`, `collect_preflight_questions`, `record_oq_answer`), `agent_workflows/attention.py` (`count_question_stats`), `agent_workflows/term.py` (`should_color`, `strip_ansi`, `visible_width`), `agent_workflows/host_adapters.py` (`V1_HOSTS`), `.aw/system/workflows/askme/askme.md`, and `.aw/system/workflows/technical-writing/technical-writing.md`.
- Maintainer design decisions recorded on 2026-12-05 (HPC cluster latency observation: `0.4 s` local vs `~7 s` on cluster; Option 3 over Option 4/7; 5-point strength scale; optional omitted uncertainty; in-box multi-item listing; all question-bearing record types with opt-in legacy migration).

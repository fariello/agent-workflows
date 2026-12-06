---
id: 95cah-bic45
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/95cah-bic45.jsonl; use `aw show 95cah-bic45`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Standardized structured open questions and runner prompt format

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Scope

This specification defines a single structured open-question contract (`aw.question/v2`) across all question-bearing `agent-workflows` record types (plans, specifications, backlog items, and research records) and across autonomous runner prompts (`aw oc run`, `aw agy run`, `aw kiro run`, `aw runs answer`, and preflight question collection). It specifies:

1. the mandatory writing, clarity, and evidence-checking standard for all agents writing questions;
2. the parsable `aw.question/v2` data schema shared by artifact open questions and mid-run runner questions;
3. append-only authoritative storage inside each artifact's existing `.aw/records/meta/<artifact-id>.jsonl` log (zero new sidecar directories and zero Markdown mirrors);
4. a lightweight, rebuildable `open_questions` index table in `.aw/state/index.db`;
5. the standard rounded-box terminal renderer used exclusively by runners (never by live interactive agents);
6. the `aw oq` CLI verbs, read-only legacy indexing, and opt-in historical migration (`aw migrate questions`).

Neighboring specifications retain ownership of their contracts: spec `45xew-rij49` (`Artifact metadata store`) owns the append-only `.aw/records/meta/<id>.jsonl` log format, locking, integrity checks, and SQLite cache lifecycle; spec `21bis-mex58` (`Mid-run question surfacing`) owns the per-run inbox, deduplication grouping, parking, and answer routing; spec `76hik-sih74` (`aw <host> run`) owns queue dispatch and lifecycle transitions; spec `76yeh-wib20` (`Human-scannable artifact IDs and mnemonic SetIDs`) owns the `id10` and SetID grammar and the preview-token migration pattern. This specification extends those contracts additively without weakening their guarantees.

## 1. Problem and motivation

The repository currently splits open questions across two incompatible mechanisms, neither of which produces consistent, self-contained runner prompts across all record types:

- **Unstructured Markdown open questions in artifacts:** Plans store open questions as `### OQ-NN` headings with loose bullet fields (`Blocking`, `Status`, `Owner`, `Resolution or deferral rationale`), parsed by regular expressions in `agent_workflows/ipd_lint.py`, `agent_workflows/attention.py`, and `agent_workflows/runner_shared.py::collect_preflight_questions`. Specifications often use ad-hoc Markdown tables or bullets that `attention.count_question_stats` does not uniformly parse. Neither format carries structured fields for `subject_and_purpose`, `evidence`, `options` with descriptions, `recommendation` with strength, or `uncertainty`, and recording an answer requires fragile in-place Markdown edits (`runner_shared.record_oq_answer`).
- **Separate mid-run runner question schema and plain rendering:** `agent_workflows/question_inbox.py` and `agent_workflows/runner_shared.py::questions_schema_literal` define a JSON schema (`aw.question/v1`) for gitignored run directories, with parallel `options` and `option_details` arrays and a single overloaded `text` field. `question_inbox.format_question_group_for_terminal` renders plain indented text with opaque group fingerprints (`[g-...]`), blending into runner output instead of presenting a clear, uniform prompt card (as recorded in open backlog items `14maq-vav20` and `41den-soc33`).
- **Scale and shared-filesystem constraints (measured on this repository, 2026-12-05):**
  - The repository holds `3,771` tracked metadata logs in `.aw/records/meta/*.jsonl` (`15.01 MB` total; `3.3 KB` median, `9.3 KB` p95, `55.7 KB` max) and `5,515` Markdown record files.
  - `1,788` Markdown records contain `## Open questions` sections (`1,786` plans and `2` backlog items), totaling `3,126` open questions (`357` open and `2,769` resolved); `99.7%` of those files (`1,783` of `1,788`) are already in terminal directories (`plans/executed`, `plans/superseded`, `plans/not-executed`, `backlog/done`), while `plans/pending` holds `5` files with `0` open and `9` resolved questions. `42` of `53` specifications also mention open questions.
  - `.aw/state/index.db` is `39.3 MB` (`3,771` rows in `artifacts`, `22,556` rows in `events`, `3,771` rows in `body_metrics`, `1,911` rows in `reviews`).
  - On high-performance computing (HPC) shared filesystems (Lustre, GPFS, NFS), `aw attention` latency is dominated by metadata remote procedure calls (`os.scandir`, `stat`, `open`, `close`): a small repository taking `0.4 s` locally takes `~7 s` on the cluster. Creating separate per-artifact question sidecar files (up to `+47%` more metadata files) or maintaining duplicated Markdown mirrors would add filesystem metadata overhead and mirror-drift maintenance across thousands of commits.

Standardizing on one `aw.question/v2` schema stored as append-only events in existing `.aw/records/meta/<artifact-id>.jsonl` files, indexed into one slim SQLite table, and rendered by one shared runner box formatter solves formatting clarity, parse reliability, cross-type coverage, and HPC filesystem efficiency at once.

## 2. Terms

- **Open question (OQ):** A recorded unresolved or resolved decision point attached to a repository artifact (plan, specification, backlog item, or research record) or raised during an autonomous runner turn.
- **Artifact ID (`<artifact-id>`):** The canonical stable identifier of a tracked artifact, accepting both legacy `id6` (6-character lowercase alphanumeric) and `id10` (`MNCuVCu-CuVCuMN`) formats per spec `76yeh-wib20`.
- **Question ID (`<qid>`):** The stable identifier of a question within its scope: `OQ-01`, `OQ-02`, ... (or concise slugged local ID) for artifact open questions, and the existing run-scoped `QID_PATTERN` (`<pos>-<artifact-id>-a<attempt>-<local-id>`) for mid-run inbox questions.
- **Structured question (`aw.question/v2`):** A machine-parsable JSON object conforming to Section 4 R-02.
- **Legacy Markdown OQ:** A historical open question stored in a Markdown artifact's `## Open questions` section prior to `aw.question/v2`.
- **Runner:** An autonomous execution or review driver (`aw oc run`, `aw agy run`, `aw kiro run`) or interactive CLI answer command (`aw runs answer`, `aw oq show`) that renders questions to the terminal.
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
  - `subject_and_purpose`: non-empty string briefly restating what the artifact is, the current situation, and the exact decision needed in plain language (maximum `2000` characters).
  - `evidence`: list of `1` to `12` non-empty strings stating verified repository facts, measurements, or prior decisions consulted (each `<= 400` characters). An empty list is refused unless `evidence_none_reason` is explicitly supplied explaining why no repository evidence applies.
  - `options`: list of `2` to `8` objects (or `0` only when `question_kind == "free_text"`), where each object has:
    - `label`: non-empty single-sentence short label (`<= 140` characters);
    - `description`: non-empty plain-language explanation of what the choice changes, including costs, limitations, dependencies, and consequences (`<= 800` characters).
  - `recommendation`: either an object `{ "option": <1-based int or label>, "reason": "<non-empty factual why, <= 800 chars>", "strength": "<strength>" }` where `strength` is in the closed 5-point enum `{"very weak", "weak", "medium", "strong", "very strong"}`, OR `null` paired with `recommendation_strength: "none"` and a non-empty `recommendation_absence_reason` explaining why evidence does not support a recommendation.
  - `uncertainty`: optional string (`<= 600` characters) or `null`. Must not be required when no material uncertainty exists.
  - `blocking`: boolean (`true` or `false`).
  - `allow_free_text`: boolean (defaults to `true`; runners must always accept free-text answers and clarification requests for human-surfaced questions per backlog `14maq-vav20`).
- Resolution fields (recorded on `oq_resolve` / `oq_defer` events and in `answers/<qid>.json`):
  - `status`: closed enum `{"open", "resolved", "deferred"}` (plus `"stale"` for superseded run-inbox questions).
  - `answer`: exact chosen option and/or user-typed free text (sanitized of control characters, `<= 4000` characters).
  - `reason`: exact reason supplied by the user, or the literal string `"No reason was given."` when the user typed none (never the agent's own option argument).
  - `resolved_by`: `"user"` or `"evidence"` (where `"evidence"` is valid only for an approved decision rule as defined in Section 2).
  - `resolution_source`: `"runner"`, `"askme"`, `"cli"`, or `"migration"`.
  - `resolved_at`: ISO-8601 UTC timestamp.
  - `defer_trigger`: non-empty string required whenever `status == "deferred"`, stating who will revisit the question or what event triggers reconsideration; deferring a `blocking: true` question while it still blocks must be refused.
- Backward compatibility: `question_inbox.py` must continue reading existing `aw.question/v1` run files in old run directories without error, normalizing `text` + parallel `options`/`option_details` into the shared in-memory representation while emitting `aw.question/v2` for all new runs.

### R-03: Authoritative storage in `.aw/records/meta/<artifact-id>.jsonl`

- Authoritative artifact open-question state and history must live as append-only events inside each artifact's existing `.aw/records/meta/<artifact-id>.jsonl` log (managed exclusively through `agent_workflows/artifact_meta.py`), across **all** question-bearing record types (plans, specifications, backlog items, and research records).
- Storing open questions must not create any new sidecar directory (such as `.aw/records/questions/`) and must not require or maintain a duplicated Markdown mirror inside the artifact's `.md` body.
- Four append-only metadata event operations must be supported in `agent_workflows/artifact_meta.py`:
  - `op: "oq_open"`: creates a new structured `aw.question/v2` open question with unique `qid` for that artifact; fails closed if `qid` already exists as `open`.
  - `op: "oq_revise"`: appends a revised `aw.question/v2` payload for an existing `open` `qid` (for example after a human clarification request), preserving the prior `oq_open` event untouched and linking `previous_seq`.
  - `op: "oq_resolve"`: appends a resolution payload for an existing `open` or `deferred` `qid`, transitioning it to `status: "resolved"` while preserving the original `oq_open` / `oq_revise` events intact.
  - `op: "oq_defer"`: appends a deferral payload with required `defer_trigger` for a `blocking: false` open question; refuses to defer a `blocking: true` question.
- Terminal artifact immutability: `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` must be refused on terminal artifacts (`executed`, `superseded`, `not-executed`, `done`, `implemented`) during normal operation, consistent with `AGENTS.md` and spec `45xew-rij49` OQ-30 append rules. Only an explicit opt-in migration run with `--include-terminal` (R-07) may record historical migration events on terminal logs.
- Cache compactness guard: when `artifact_meta.py` populates `rev_log_states.state_json` for git-blob history checks, it must store only compact per-`qid` summaries and payload digests (not full `subject_and_purpose`, `evidence`, or `options` prose), preventing quadratic growth of `rev_log_states`.
- `aw show <artifact-id> --history` must render `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` events concisely in causal `seq` order alongside lifecycle, review, and field-change events.

### R-04: Lightweight SQLite index (`open_questions` table in `.aw/state/index.db`)

- `agent_workflows/artifact_meta.py` must add a rebuildable `open_questions` table to `.aw/state/index.db` containing only compact index columns (never full option descriptions or multi-kilobyte evidence arrays):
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
- The table must be refreshed incrementally during `artifact_meta` cache sync using the existing `(mtime_ns, size)` check so unchanged files incur zero file opens or reads (zero added `stat()` or `readdir()` RPCs on HPC filesystems).
- During index sync, `artifact_meta` must index both:
  1. structured `v2` events from `.aw/records/meta/<artifact-id>.jsonl` (`format = 'v2'`); and
  2. read-only legacy Markdown `## Open questions` entries (`format = 'legacy'`) across plans, specifications, and backlog items whenever no `v2` entry with the same `(artifact_id, qid)` supersedes them.
- `body_metrics.oqs` and `body_metrics.rqs` (and `aw attention`) must agree with the `open_questions` table counts for every artifact, eliminating double-counting and exposing spec/backlog OQs alongside plan OQs.
- Runners and `aw oq list` must query the `open_questions` SQLite table to locate open or blocking questions without scanning Markdown files, and load the full `aw.question/v2` display payload on demand from `.aw/records/meta/<artifact-id>.jsonl` using `source_seq`.

### R-05: Standard runner box prompt format (runners only)

- One shared formatter (for example `agent_workflows/question_render.py::render_question_box`) must render every question displayed by a runner during an active run, preflight collection, parked drain, `aw runs answer`, or `aw oq show`, across all supported runner hosts (`oc`, `agy`, `kiro`).
- The rendered output must follow this exact structural layout:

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
  - **Header:** Shows 1-based position (`Question <N> of <M>`), `Set: <set-id>` (or `Set: none` if standalone), `ID: <artifact-id>`, and `QID: <qid>`. Never displays an opaque group hash (`[g-...]`) as the primary label.
  - **Multi-item grouping:** When a question is deduplicated across multiple items in a run (`QuestionGroup` with `len(members) > 1`), the header names the primary item and the first line inside the top section displays `Affects <K> items: <set-id>/<id> (<title>), ...` so the operator sees every affected artifact inside the box.
  - **Bold emphasis:** On interactive TTYs without `NO_COLOR`, `Subject and purpose:` and `Option <k>:` are rendered in bold. Color or bold must never be the sole signal of structure; plain text and borders carry the full hierarchy.
  - **Recommendation section:** Header shows `Recommendation (<strength>)` using the 5-point scale (`very weak`, `weak`, `medium`, `strong`, `very strong`). When `recommendation` is `null` (`strength == "none"`), the header reads `Recommendation (none)` and the body states `recommendation_absence_reason`.
  - **Optional Uncertainty section:** When `uncertainty` is `null` or empty after stripping whitespace, the `├─ Uncertainty ─┤` divider and section must be **omitted completely** (never printing an empty box or forcing synthetic uncertainty).
  - **Wrapping and width:** Body lines wrap cleanly on word boundaries to fit the detected terminal width (clamped to `[72, 120]` columns, defaulting to `110` when width is unavailable) with vertical side borders aligned on every row.
  - **Graceful encoding and accessibility fallback:** When `NO_COLOR` is set, stdout is not a TTY, or stdout encoding cannot represent Unicode box-drawing characters (`╭─╮│├┤╰╯`), the renderer omits ANSI codes and falls back to plain ASCII borders (`+-`, `|`, `+-`, `+-`) when Unicode is unsupported.
  - **Answer prompt line:** Prints `Answer: ` directly below the bottom border, preceded or accompanied by a short hint that the user may enter an option number, a free-text decision, or a clarification request (aligning with backlog `14maq-vav20`), and prints an explicit timeout notice if the prompt expires (aligning with backlog `41den-soc33`).
  - **Live agent exclusion:** Interactive chat agents must not render this box format; this format is strictly for programmatic runner and CLI rendering.

### R-06: CLI verbs and validation integration

- The CLI must expose an `aw oq` command group (with `--agent`, `--json`, and `--commit`/`--no-commit` flags matching existing record-mutation verbs):
  - `aw oq add <artifact-id> --from-json <file|-> [--qid OQ-NN] [--commit]`: validates an `aw.question/v2` payload and appends an `oq_open` event to `.aw/records/meta/<artifact-id>.jsonl`.
  - `aw oq list [--set <set-id>] [--id <artifact-id>] [--status open|resolved|deferred|all] [--blocking] [--format v2|legacy|all]`: queries the SQLite `open_questions` table directly and emits a compact table or structured JSON/agent output.
  - `aw oq show <artifact-id> [<qid>] [--all]`: reads the full `aw.question/v2` payload from `.aw/records/meta/<artifact-id>.jsonl` (or falls back cleanly to legacy Markdown OQ display) and renders it with the R-05 box formatter.
  - `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] [--by user|evidence] [--source cli|askme|runner] [--commit]`: appends an `oq_resolve` event, defaulting `--reason` to `"No reason was given."` when omitted.
  - `aw oq defer <artifact-id> <qid> --trigger <text> [--commit]`: appends an `oq_defer` event for a non-blocking question; refuses if `blocking` is `true`.
  - `aw oq check [<artifact-id>]`: validates all structured `v2` open questions against R-02 and reports missing fields, invalid strength values, or malformed events fail-closed.
- `aw check`, `aw check meta`, `aw ipd lint`, and `aw specs check` must validate `oq_*` events in `.aw/records/meta/<artifact-id>.jsonl` and enforce blocking-OQ gates across plans, specs, and backlog items using the unified `open_questions` view (covering both `v2` and grandfathered `legacy` OQs).
- `runner_shared.collect_preflight_questions` and `runner_shared.record_oq_answer` must read from and write to `.aw/records/meta/<artifact-id>.jsonl` (`oq_resolve`) for `v2` questions, falling back to the legacy Markdown path only for `format == "legacy"` records.

### R-07: Opt-in historical migration (`aw migrate questions`)

- `aw migrate questions` must follow the exact preview-only default and state-bound `--preview-token` safety pattern established by `aw migrate artifact-ids` (`76yeh-wib20`):
  - Bare `aw migrate questions` (or `--preview` / `--dry-run`) scans legacy Markdown `## Open questions` sections without mutating disk and prints counts by directory (`pending`/active vs terminal) plus a state-bound `--preview-token`.
  - `aw migrate questions --apply --preview-token <token>` converts non-terminal legacy Markdown OQs into lossless `oq_open` (and `oq_resolve` if already resolved) events in `.aw/records/meta/<artifact-id>.jsonl`, tagging `resolution_source: "migration"` and preserving all original rationale text verbatim.
  - Terminal artifacts (`executed/`, `superseded/`, `not-executed/`, `done/`, `implemented/`) must be left untouched unless the operator explicitly passes `--include-terminal`, preserving `AGENTS.md` terminal immutability by default.
  - Re-running `aw migrate questions` after applying must be an idempotent no-op.

### R-08: Workflow and prompt alignment (`.aw/system/workflows/askme/askme.md`)

- `.aw/system/workflows/askme/askme.md` must be updated as the single authoritative instruction set for formulating human questions across all agents, incorporating:
  - the explicit ASD-STE100 rule (strict adherence except vocabulary when deviating increases clarity without introducing jargon);
  - the naive-user artifact restatement rule (assume the user knows the project generally, not the specific artifact or exact current project state; briefly restate what the artifact is);
  - the complete "Establish facts before writing/asking" verification and measurement rules;
  - the distinction between live interactive agents (general askme format in prose or host question tool, never the runner box) and artifact/runner questions (same content and writing rules, emitted in parsable `aw.question/v2` structure for runner box rendering);
  - full preservation of all existing regression-tested rules (bare `/askme` no-scan scope, commands-never-answers, approved decision rule sources, premise checking, verbatim user reasons with `"No reason was given."`, and write-each-answer-before-next-question).

## 5. Architecture and data flow

### Entity relationships

```mermaid
erDiagram
    ARTIFACT ||--o{ META_EVENT : "appends to meta/<id>.jsonl"
    META_EVENT ||--o| OQ_PAYLOAD : "carries aw.question/v2"
    ARTIFACT ||--o{ OPEN_QUESTIONS_ROW : "indexed in index.db"
    RUN_INBOX_QUESTION ||--|| OQ_PAYLOAD : "uses same aw.question/v2"
    OPEN_QUESTIONS_ROW ||--|| RUNNER_BOX : "loads payload by source_seq"
    RUN_INBOX_QUESTION ||--|| RUNNER_BOX : "renders via shared formatter"
```

### Question lifecycle and runner display flow

```mermaid
flowchart TD
    A["Agent identifies human decision"] --> B{"Live interactive agent or artifact/runner?"}
    B -->|Live interactive agent| C["Apply askme.md language and evidence rules<br/>Ask in chat prose or host question tool (no runner box)"]
    B -->|Artifact OQ| D["Append oq_open (aw.question/v2) to .aw/records/meta/<id>.jsonl<br/>via aw oq add"]
    B -->|Mid-run worker| E["Emit aw.question/v2 entry in worker outcome JSON<br/>Validated and written to <run_dir>/questions/<qid>.json"]
    D --> F["Incremental index sync updates open_questions table in index.db<br/>(zero extra stat/readdir RPCs)"]
    F --> G["Runner queries open_questions table (ms) and loads payload at source_seq"]
    E --> H["Runner groups and loads <run_dir>/questions/<qid>.json"]
    G --> I["Shared question_render formats rounded box card + Answer: prompt"]
    H --> I
    I --> J{"User answer type?"}
    J -->|Clarification request| K["Append oq_revise / re-ask in worker turn<br/>Never treat as decision"]
    K --> I
    J -->|Definite answer| L["Append oq_resolve (or write answers/<qid>.json)<br/>Record exact user reason or 'No reason was given.'"]
```

## 6. Acceptance criteria

| ID | Covers | Criterion | Falsifiable evidence |
| --- | --- | --- | --- |
| AC-01 | R-02 | `aw.question/v2` validator accepts complete structured questions across both artifact OQs and worker `questions[]`, accepts `uncertainty: null`, accepts `recommendation: null` with `recommendation_strength: "none"` and reason, and rejects missing required fields or invalid strength values with a diagnostic naming the failing field. | Automated behavioral tests driving the validator with valid, missing-field, bad-strength, null-uncertainty, and null-recommendation payloads, asserting exact pass/fail verdicts and diagnostic text. |
| AC-02 | R-03 | `aw oq add`, `aw oq revise`, `aw oq resolve`, and `aw oq defer` append valid events to `.aw/records/meta/<artifact-id>.jsonl` for plans, specs, backlog items, and research records without creating sidecar files or editing artifact `.md` bodies; terminal artifacts refuse normal `oq_*` writes; deferring a `blocking: true` OQ refuses fail-closed; `rev_log_states.state_json` excludes full question prose. | Behavioral CLI and `artifact_meta` tests across all four record types verifying JSONL append-only integrity, zero extra files created, terminal refusal, blocking-defer refusal, compact `rev_log_states.state_json`, and `aw check meta` exit `0`. |
| AC-03 | R-04 | `aw index rebuild` and incremental sync populate `open_questions` in `.aw/state/index.db` with both `v2` meta-log OQs and read-only `legacy` Markdown OQs (across plans, specs, and backlog items), matching `body_metrics` counts; warm sync on an unchanged tree opens zero metadata files and adds zero extra `stat()`/`readdir()` calls. | Behavioral tests on a mixed `v2` + `legacy` repo verifying SQLite `open_questions` rows, index presence, parity with `aw attention` / `body_metrics`, and a warm-sync probe confirming zero extra file opens or directory entries. |
| AC-04 | R-05 | Shared box renderer outputs the exact rounded box layout with header (`Question N of M: Set: <set-id> ID: <artifact-id> QID: <qid>`), bold `Subject and purpose:` and `Option k:` on TTYs, `Evidence`, `Options`, `Recommendation (<strength>)`, optional `Uncertainty` (omitted when absent), multi-item `Affects K items:` line for grouped questions, word wrapping, `NO_COLOR` suppression, and ASCII border fallback on non-Unicode streams. | Dedicated question-renderer behavioral tests and runner drain/preflight tests across TTY, `NO_COLOR=1`, narrow terminal width, ASCII-only encoding, grouped multi-item questions, and absent-uncertainty inputs. |
| AC-05 | R-06 | `aw oq` (`add`, `list`, `show`, `resolve`, `defer`, `check`) works in human, `--json`, and `--agent` modes (schema-valid `aw.agent/v1` records); runners (`oc`, `agy`, `kiro`) collect preflight `v2` OQs from SQLite/`meta/<id>.jsonl`, display them via the box renderer, and persist resolutions back to `meta/<id>.jsonl` with `"No reason was given."` when no reason is typed. | End-to-end CLI conformance tests and offline fake-runner queue tests across hosts verifying preflight display, answer persistence, `"No reason was given."` default, and legacy `v1`/`legacy`-Markdown compatibility. |
| AC-06 | R-07 | `aw migrate questions` previews counts without mutating disk, requires a valid `--preview-token` for `--apply`, migrates non-terminal legacy Markdown OQs losslessly into `meta/<id>.jsonl`, leaves terminal artifacts untouched unless `--include-terminal` is passed, and is idempotent on re-run. | Behavioral migration tests on a seeded repository containing active and terminal legacy OQs verifying preview invariance, stale-token refusal, terminal preservation, lossless field transfer, and idempotent second run. |
| AC-07 | R-01, R-08 | `.aw/system/workflows/askme/askme.md` contains the ASD-STE100 rule (with clarity-only vocabulary exception), naive-user artifact restatement rule, fact-checking rule, and explicit separation between live agent prose and parsable artifact/runner format, while preserving all existing regression-tested rules (`tests/test_askme_command_delivery.py` passes). | `python3 -m pytest tests/test_askme_command_delivery.py` passing with installer round-trip verification of the updated `.aw/system/workflows/askme/askme.md`. |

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

- **Existing repositories and terminal records:** Zero forced migration. `aw index rebuild` indexes existing Markdown OQs as `format="legacy"` automatically so `aw attention`, `aw oq list`, and runner preflight continue working on day one.
- **Existing `aw.question/v1` run directories:** `question_inbox.py` retains read compatibility for `aw.question/v1` files in historical `.aw/records/runs/` directories while writing `aw.question/v2` for new runs.
- **ID format compatibility:** All schemas, SQLite columns, CLI arguments, and box headers accept both legacy `id6` and `id10` artifact IDs per spec `76yeh-wib20`.
- **SQLite cache schema bump:** Adding the `open_questions` table bumps the local `.aw/state/index.db` schema version so existing local caches rebuild cleanly on first access.
- **Related open backlog items:** Implementing this specification directly delivers the structured question schema, naive-user artifact context, and box rendering overlap of open backlog items `14maq-vav20` and `41den-soc33`; implementation plans graduating this spec should reference those items and coordinate closure of any shared requirements (while keeping `41den-soc33` timeout notification and `14maq-vav20` clarification loop explicitly traced).

## 9. Honest limits

1. **Schema validation cannot guarantee prose clarity.** `aw oq check` and the runner validator enforce structural presence (`subject_and_purpose`, `evidence`, `options`, `recommendation`), closed enums, and length limits. They cannot mechanically prove that an agent followed ASD-STE100 or avoided subtle jargon; prose quality still relies on `.aw/system/workflows/askme/askme.md`, `.aw/system/workflows/technical-writing/technical-writing.md`, and review.
2. **Legacy Markdown OQs lack structured v2 fields.** Historical Markdown OQs indexed as `format="legacy"` (or migrated by `aw migrate questions`) only carry their recorded heading, blocking flag, status, owner, and rationale text; they cannot retroactively synthesize verified evidence lists or option tables that were never authored.
3. **HPC cluster latency depends on `.aw/state/index.db` placement too.** Keeping OQs inside existing `.aw/records/meta/<id>.jsonl` prevents adding metadata RPCs on Lustre/GPFS/NFS, but SQLite file locking/WAL over a network filesystem remains an orthogonal factor outside this specification's scope.
4. **Terminal width and font rendering vary across terminals.** The rounded Unicode box relies on monospace alignment and UTF-8 terminal support; non-UTF-8 or narrow terminals degrade to ASCII borders or wrapped lines.

## 10. Open questions

No blocking open questions remain for specification review. All architectural choices (storage location, no Markdown mirror, 5-point strength scale, optional omitted uncertainty, grouped-item display, and opt-in legacy migration) were settled with the maintainer on 2026-12-05 (Section 7 Decisions D-1 through D-6).

## 11. Dependencies and implementation

- **Governing specifications (extended additively, not weakened):**
  - Spec `45xew-rij49` (`Artifact metadata store`, status `implemented`): owns `.aw/records/meta/<id>.jsonl` append-only log format, locking, and `.aw/state/index.db` rebuildable cache.
  - Spec `21bis-mex58` (`Mid-run question surfacing`, status `implemented`): owns per-run question inbox, deduplication grouping, parking, and answer routing.
  - Spec `76hik-sih74` (`aw <host> run`, status `approved`): owns runner queue orchestration and preflight prompting.
  - Spec `76yeh-wib20` (`Human-scannable artifact IDs and mnemonic SetIDs`, status `approved`): owns `id10`/SetID grammar and the `--preview-token` migration contract.
- **Related open backlog items:**
  - `14maq-vav20` (`Runner questions follow /askme and support free-text answers and a clarification re-ask loop`): aligns worker schema, free-text guidance, and clarification loop.
  - `41den-soc33` (`Runner drain question prompt timeout notification and formatting`): aligns terminal box styling, `NO_COLOR`/TTY handling, and timeout notice.
  - `34xiw-boc63` (`Make /askme mandatory for substantive human questions and decisions`): complementary live-agent trigger work.
- **Immediate companion workflow update:** `.aw/system/workflows/askme/askme.md` updated alongside this specification (R-08).

## 12. Evidence

- Repository measurements collected on 2026-12-05 against `.aw/records/meta/`, `.aw/records/`, and `.aw/state/index.db`: `3,771` metadata logs (`15.01 MB` total, `3.3 KB` median, `9.3 KB` p95, `55.7 KB` max); `1,788` Markdown records with `## Open questions` (`3,126` OQs total: `357` open, `2,769` resolved; `1,783` of `1,788` in terminal directories; `5` in `plans/pending` with `0` open and `9` resolved); `42` of `53` specs mentioning open questions; `.aw/state/index.db` size `39.3 MB`.
- Codebase inspection on 2026-12-05: `agent_workflows/artifact_meta.py` (`os.scandir` incremental cache sync, `body_metrics`, `rev_log_states`, `reviews`, `events`), `agent_workflows/question_inbox.py` (`QuestionGroup`, `format_question_group_for_terminal`, `aw.question/v1`), `agent_workflows/runner_shared.py` (`QUESTION_RECOMMENDATION_STRENGTHS`, `questions_schema_literal`, `collect_preflight_questions`, `record_oq_answer`), `agent_workflows/attention.py` (`count_question_stats`), `.aw/system/workflows/askme/askme.md`, and `.aw/system/workflows/technical-writing/technical-writing.md`.
- Maintainer design decisions recorded on 2026-12-05 in this session (HPC cluster latency observation: `0.4 s` local vs `~7 s` on cluster; Option 3 over Option 4/7; 5-point strength scale; optional omitted uncertainty; in-box multi-item listing; all question-bearing record types with opt-in legacy migration).

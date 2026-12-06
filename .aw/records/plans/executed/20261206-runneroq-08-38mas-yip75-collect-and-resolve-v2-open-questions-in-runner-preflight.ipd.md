---
id: 38mas-yip75
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/38mas-yip75.jsonl; use `aw show 38mas-yip75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Collect and resolve v2 open questions in runner preflight

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make the shipped host runners (`aw oc run`, `aw agy run`, and `aw kiro run`, all sharing `agent_workflows/runner_shared.py::initialize_run_core` for preflight and `agent_workflows/runner_shared.py::consume_answers` during `run_queue_core` for resume) ask and record structured `v2` open questions (specification `95cah-bic45` R-06). Before the queue starts, the runner's preflight step in `initialize_run_core` asks the human the open questions of every queued artifact. Today `agent_workflows/runner_shared.py::collect_preflight_questions` reads only legacy Markdown `## Open questions` sections, and `agent_workflows/runner_shared.py::record_oq_answer` writes each answer back by rewriting the Markdown block. After this Implementation Plan Document (IPD) executes, preflight collects `v2` questions from the SQLite `open_questions` table (implemented by child `93gim-xeb44`) and loads each payload from the artifact's metadata log; renders them through the shared box renderer (implemented by child `41yev-hew25`); records each answer as an `oq_resolve` event (implemented by child `95dor-gud91`) with `"No reason was given."` when the human gives no reason; and preserves valid `aw.question/v2` records (schema from child `26mew-ziv99`, inbox support from child `41vow-paz55`) when parking unanswered questions for later resume. Legacy Markdown questions keep the existing path.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Collection

- [x] E-01 Extend `agent_workflows/runner_shared.py::PreflightQuestion` and `agent_workflows/runner_shared.py::collect_preflight_questions` to collect `v2` questions (`95cah-bic45` R-06).
  - Depends on: none
  - Expected outcome:
    - `PreflightQuestion` gains `format: str = "legacy"`, `payload: Mapping[str, Any] | None = None`, `set_id: str = ""`, and `log_path: str = ""` with defaults (repo-relative `.aw/records/meta/<id>.jsonl` for `v2`, `""` for `legacy`), so every existing constructor call keeps working. Its `text` property returns `str(self.payload.get("subject_and_purpose") or self.heading)` when `self.format == "v2"` and `self.payload` is present, and preserves `question_display_text(self.heading, self.detail)` for `legacy`.
    - For each queued artifact, `collect_preflight_questions` obtains `ctx = meta_cli.meta_context(repo)` (from `agent_workflows/meta_cli.py`), reads `agent_workflows/artifact_meta.py::open_question_rows(artifact_id=<id>, status="open", fmt="v2", project_context=ctx)`, and for each row loads the payload with `agent_workflows/open_questions.py::load_question(repo, <id>, <qid>, project_context=ctx)`. It builds a `PreflightQuestion` with `format="v2"`, `oq_id=<qid>` (the question identifier, QID), `heading` from the first non-empty line of `subject_and_purpose`, `blocking` from the payload, `line=0`, `log_path` set to the repo-relative metadata log path, `artifact_hash` set to the SHA-256 (Secure Hash Algorithm 256-bit) digest of that metadata log, `detail=""`, `set_id` from the payload or artifact metadata, and `payload`.
    - Legacy entries are still collected from Markdown as today, but a legacy entry whose `qid` also has a `v2` row (including resolved/deferred `v2` rows in `open_question_rows(artifact_id=<id>, fmt="v2", project_context=ctx)`) is skipped, matching the table precedence rule.
    - `--blocking-only` filters both formats. When the SQLite cache cannot be read or is missing, the function falls back to replaying the artifact's metadata log through `agent_workflows/artifact_meta.py` (passing `project_context=ctx`) and never raises.
  - Execution state: performed

### Task group 2: Display and recording

- [x] E-02 Carry complete `v2` payloads into preflight group records and reuse the shared box renderer (`95cah-bic45` R-05, R-06).
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/runner_shared.py::_initialize_run_core_once`, the preflight block that builds `q_records` passes, for a `v2` question, the complete `aw.question/v2` payload fields (`schema: "aw.question/v2"`, `qid`, `artifact_id`, `set_id`, `question_kind`, `subject_and_purpose`, `evidence`, `evidence_none_reason`, `options`, `recommendation`, `recommendation_strength`, `recommendation_absence_reason`, `uncertainty`, `allow_free_text`, `blocking`) alongside the envelope keys (`question_id`, `artifact_id6`, `artifact_path`, `oq_id`, `preflight_obj`), and computes `fingerprint` via `agent_workflows/question_schema.py::question_fingerprint_v2(payload)` (child `26mew-ziv99`) so identical `v2` questions across queued artifacts group together.
    - Reuse the shared box renderer wiring added by prerequisite child `41yev-hew25` (`agent_workflows/question_render.py::render_question_box` with `Question <k> of <n>`, `render_answer_hint`, and `Answer: ` inside `prompt_for_free_text` / the preflight loop) without duplicating renderer calls, ensuring both `v2` questions and legacy questions (converted via `agent_workflows/question_schema.py::normalize_v1_question`) render the same box layout.
    - For a `v2` `choice` question (non-empty `options`), when the human enters a 1-based option number `1 <= n <= len(options)`, map the recorded `answer` to `options[n - 1]["label"]`; record any other non-empty text as free text.
  - Execution state: performed
- [x] E-03 Make `agent_workflows/runner_shared.py::record_oq_answer` write `oq_resolve` for `v2` questions and wire both call sites (`_initialize_run_core_once` preflight and `consume_answers` resume) (`95cah-bic45` R-06).
  - Depends on: E-02
  - Expected outcome:
    - `record_oq_answer` gains `fmt: str = "legacy"`, `reason: str = ""`, and `artifact_id: str = ""`. For `fmt == "v2"` it computes `ctx = meta_cli.meta_context(repo)`, checks `expected_hash` against the current metadata log SHA-256 (refusing and returning `False` on mismatch, as the Markdown path does), then calls `agent_workflows/open_questions.py::resolve_question(repo, artifact_id, oq_id, answer=answer, reason=reason, resolved_by="user", resolution_source="runner", actor=who, project_context=ctx)`, which records `"No reason was given."` when `reason` is empty. If `resolve_question` raises `ValueError` (for example, the question is already resolved or not `open`), catch it, write nothing, and return `False`.
    - For `fmt == "legacy"` the existing Markdown rewrite is unchanged.
    - In the preflight sweep (`_initialize_run_core_once`), define per-question `target_path = q.log_path if q.format == "v2" else q.artifact_path` and use `target_path` consistently for `current_hashes` keying and post-write refresh, `pre_edit_snaps` rollback snapshots, `record_oq_answer`, and `paths_to_commit`, so a single plan holding both `v2` and legacy questions does not collide on hash keys, rolls back the metadata log on commit failure, and commits only the changed logs and legacy `.md` files.
    - In the resume path (`agent_workflows/runner_shared.py::consume_answers`), read `q_fmt = str(q_data.get("format") or "legacy")` (defaulting to `"legacy"` for pre-existing parked records). For `q_fmt == "v2"`, resolve the target log file from `q_data.get("artifact_path")` (falling back to the artifact's `.aw/records/meta/<artifact_id>.jsonl` via `meta_cli.meta_context(repo)`), verify staleness in the outer loop against that log's SHA-256, snapshot and commit that log path, read `oq_id` directly from `q_data.get("oq_id") or q_data.get("qid") or q_data.get("question_id")` without rewriting slugged QIDs through the legacy `OQ-` regex, and pass `fmt="v2"`, `artifact_id`, and `reason=str(ans.get("reason") or "")` to `record_oq_answer` (preserving the post-staleness `sha256_file(art_full)` pass so multiple `v2` questions on the same artifact log apply sequentially).
  - Execution state: performed
- [x] E-04 Add behavioral tests (following `GUIDING_PRINCIPLES.md` P16: test outcomes and side effects, never source inspection) in `tests/test_question_preflight.py`, `tests/test_question_resume.py`, and a new `tests/test_open_questions_runner_hosts.py` (`95cah-bic45` R-06).
  - Depends on: E-03
  - Expected outcome:
    - Preflight tests build a temporary repository with a queued plan holding two `v2` questions (one blocking, one non-blocking) and one legacy question, drive `initialize_run_core` preflight with a fake teletypewriter (TTY) stream, and assert: the collected list (format, IDs, blocking), the `--blocking-only` filter, the rendered box header and answer hint, 1-based choice option-number mapping to option label, the `oq_resolve` event with `resolution_source: "runner"` and `reason: "No reason was given."`, unchanged `.md` bytes for the `v2`-only changes, the legacy Markdown rewrite for the legacy question, and a commit containing only the metadata log and the legacy `.md`.
    - A stale-hash test edits the metadata log between collection and recording and asserts `record_oq_answer` returns `False` and writes nothing; a double-resolve test asserts a second call on an already-resolved `v2` question returns `False` and writes nothing.
    - Resume tests park an unanswered `v2` preflight question (plus a multi-question or stale-log case), write an `answers/<qid>.json` reply as `aw runs answer` does, invoke `consume_answers`, and assert the `oq_resolve` event and log-only commit (and `answer-stale` with no write when the log changed).
    - `tests/test_open_questions_runner_hosts.py` runs one queue with a `v2` question through each shipped host binding's `initialize_run` entry point (`agent_workflows/runners/oc.py::initialize_run`, `agent_workflows/runners/agy.py::initialize_run`, and `agent_workflows/runners/kiro.py::initialize_run` with Kiro CLI qualification and TTY input faked so no model or external CLI process starts) and asserts the same `oq_resolve` event on every host.
  - Execution state: performed
- [x] E-05 Confirm parked unanswered `v2` preflight questions keep their valid `aw.question/v2` payload in the run inbox (`95cah-bic45` R-06).
  - Depends on: E-04
  - Expected outcome:
    - In `_initialize_run_core_once`'s parking loop for `unanswered_preflight`, when `q.format == "v2"` build the record passed to `agent_workflows/question_inbox.py::write_question` from `dict(q.payload)` merged with the run envelope (`schema: "aw.question/v2"`, `question_id: q.oq_id`, `oq_id: q.oq_id`, `artifact_id: q.artifact_id6`, `artifact_id6: q.artifact_id6`, `set_id: q.set_id`, `artifact_path: q.log_path`, `artifact_hash: q.artifact_hash`, `action: "preflight"`, `format: "v2"`, `blocking: q.blocking`, `gates_verdict: q.blocking`) so the parked record validates under `question_schema.validate_question_v2(scope="run")` (children `26mew-ziv99` and `41vow-paz55`), `aw runs answer` and `answers.md` render the same box, and `consume_answers` in E-03 records the answer against the metadata log.
    - A test in `tests/test_question_preflight.py` runs a non-interactive preflight and asserts the parked record validates through `agent_workflows/question_schema.py::validate_question_v2(..., scope="run")` and preserves `format: "v2"`, `artifact_path: q.log_path`, and `artifact_hash`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::collect_preflight_questions(repo, queue, *, blocking_only=False)` reads each queued artifact's text, parses it with `agent_workflows/ipd_lint.py::parse`, and returns `PreflightQuestion` tuples for `Status: open` entries, with `artifact_hash` from `agent_workflows/runner_shared.py::sha256_file`.
- `agent_workflows/runner_shared.py::PreflightQuestion` is a `NamedTuple` whose last field (`detail`) already has a default, and whose `text` property calls `question_display_text(self.heading, self.detail)`.
- `agent_workflows/runner_shared.py::record_oq_answer(repo, path, oq_id, *, answer, who, channel, date, expected_hash=None, artifact_hash=None)` refuses on a hash mismatch and rewrites one Markdown block. It is called from two places: the preflight sweep inside `agent_workflows/runner_shared.py::_initialize_run_core_once` (invoked by `initialize_run_core`) and the resume path inside `agent_workflows/runner_shared.py::consume_answers` (invoked during `run_queue_core`).
- The preflight sweep in `_initialize_run_core_once` builds `q_records`, groups them with `agent_workflows/question_inbox.py::group_questions`, prompts with `prompt_for_free_text` (wired to `question_render.render_question_box` by prerequisite child `41yev-hew25`), tracks hashes in `current_hashes` and rollback snapshots in `pre_edit_snaps`, commits changed paths with `agent_workflows/git_commit_helper.py::offer_commit`, and parks unanswered questions into `<run_dir>/questions/` via `question_inbox.write_question`.
- `agent_workflows/runners/oc.py::initialize_run`, `agent_workflows/runners/agy.py::initialize_run`, and `agent_workflows/runners/kiro.py::initialize_run` all delegate run initialization and preflight to `agent_workflows/runner_shared.py::initialize_run_core`, and their run loops call `agent_workflows/runner_shared.py::run_queue_core` (which calls `consume_answers`). `tests/test_question_preflight.py::test_host_flag_parity` checks the preflight flags on `oc` and `agy`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | All shipped host runners (`oc`, `agy`, `kiro`) delegate preflight to `runner_shared.initialize_run_core` (`_initialize_run_core_once`) and resume answer application to `runner_shared.consume_answers`. | Updating `runner_shared.py` covers every host; the per-host test drives each host's `initialize_run` binding to prove parity without starting any model process. |
| F-2 | A `v2` answer modifies `.aw/records/meta/<id>.jsonl`, not the `.md` file, and a single plan may hold both `v2` and legacy questions during migration. | `PreflightQuestion` needs `log_path`; `current_hashes`, `pre_edit_snaps`, `record_oq_answer`, and `paths_to_commit` must key on `target_path` (`log_path` for `v2`, `artifact_path` for `legacy`) so mixed plans never collide or skip rollback. |
| F-3 | Parked preflight questions are answered later through `consume_answers`, which checks `artifact_hash` staleness before applying answers sequentially. | Parked `v2` records must carry the full `aw.question/v2` payload plus `format: "v2"`, `artifact_path: q.log_path`, and the log SHA-256 so staleness checks, snapshots, `oq_resolve` writes, and commits all target the metadata log. |

## Proposed changes (ordered, validatable)

```mermaid
sequenceDiagram
    participant Host as initialize_run (oc, agy, kiro)
    participant Init as initialize_run_core
    participant Col as collect_preflight_questions
    participant DB as open_question_rows (index.db)
    participant Log as meta/<id>.jsonl
    participant Box as question_render
    participant Rec as record_oq_answer
    participant Res as consume_answers (resume)
    Host->>Init: queue + options
    Init->>Col: queue (meta_context(repo))
    Col->>DB: open v2 rows per artifact
    Col->>Log: load_question (payload + log_path)
    Col-->>Init: PreflightQuestion (v2 and legacy)
    Init->>Box: render_question_box + hint (41yev-hew25)
    Box-->>Init: answer text (or park aw.question/v2)
    Init->>Rec: fmt=v2, log_path, expected log hash
    Rec->>Log: open_questions.resolve_question (oq_resolve, source runner)
    Init->>Init: offer_commit(target_path: log paths / legacy .md)
    Res->>Rec: parked format=v2, log_path, answer + reason
    Rec->>Log: open_questions.resolve_question (oq_resolve, source runner)
```

1. Collect `v2` questions with `log_path` and `meta_context(repo)` (E-01).
2. Carry full `v2` payloads into `q_records`, group by `question_fingerprint_v2`, reuse `41yev-hew25`'s box renderer, and map choice numbers to option labels (E-02).
3. Record `v2` answers via `open_questions.resolve_question` in `record_oq_answer` and wire `target_path` and `format` at both `_initialize_run_core_once` and `consume_answers` (E-03).
4. Add preflight, resume, and per-host behavioral tests (E-04).
5. Preserve full `aw.question/v2` records when parking unanswered `v2` preflight questions (E-05).

## Deferred / out of scope (with reason)

- Treating a clarification request typed at the prompt as a re-ask is tracked by backlog item `14maq-vav20` (re-ask follow-up loop); specification `95cah-bic45` R-05 requires only that the hint invites one.
  - Carrier-Declined: spec `95cah-bic45` R-05 requires the hint line only; the re-ask loop is backlog `14maq-vav20`.

## Scope check

- Over-scope: none.
- Under-scope: none. Both runner paths named by specification `95cah-bic45` R-06 (`initialize_run_core` preflight and `consume_answers` resume in `agent_workflows/runner_shared.py`) and every shipped host binding (`oc`, `agy`, `kiro`) are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py tests/test_question_resume.py tests/test_open_questions_runner_hosts.py`
- `python3 -m mypy agent_workflows/runner_shared.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements specification `95cah-bic45` R-06 (runner preflight and resume part) as written; end-user and operator documentation updates are owned by Set `runneroq` child `84tic-jej38`.

## Open questions

### OQ-01: Which hash guards a stale v2 answer?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The SHA-256 of the artifact's metadata log, because a `v2` answer changes only the log. An unrelated append (for example a status transition) also changes the hash and refuses the answer; this matches the Markdown path, which refuses on any edit, and the human can re-answer with `aw oq resolve`. RESOLVED 2026-12-06 by evidence: `agent_workflows/runner_shared.py::record_oq_answer` (refuses when `sha256_file` differs from `expected_hash`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-05 (preflight collection). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` output showing passing tests that `collect_preflight_questions` returns both `v2` questions (with `log_path`, metadata log SHA-256, full `payload`, and non-truncated `.text`) and the legacy one with the correct `format`, `oq_id`, and `blocking`; that `--blocking-only` keeps only the blocking ones; that a legacy entry sharing a `qid` with a `v2` row is skipped; and that a missing cache falls back to log replay via `meta_context(repo)`.
  - Observed evidence: `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` exited 0: `22 passed in 3.90s` (`0 unlisted slow tests`). Verbose run confirmed `tests/test_question_preflight.py::test_v2_preflight_collection_precedence_blocking_and_fallback PASSED`, verifying `v2` collection (`log_path`, metadata log SHA-256, full `payload`, non-truncated `.text`), legacy collection, `--blocking-only` filtering, legacy suppression for open and resolved `v2` QIDs, and metadata-log replay fallback when `.aw/state/index.db` is missing or unreadable.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-05 (preflight display). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` output showing passing tests that the preflight prompt for a `v2` question (with full payload fields including `evidence_none_reason` / `recommendation_absence_reason` when present) and for a legacy question both contain the box header `Question 1 of` and `QID:`, the hint, and `Answer: `; that two identical `v2` questions on two artifacts form one group via `question_fingerprint_v2`; and that typing `1` on a `choice` question records the first option's label as the answer.
  - Observed evidence: `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` exited 0: `22 passed in 3.90s` (`0 unlisted slow tests`). Verbose run confirmed `tests/test_question_preflight.py::test_v2_preflight_display_grouping_and_choice_number_mapping PASSED`, verifying box headers (`Question 1 of 3`, `QID:`), `Affects 2 items:` grouping via `question_fingerprint_v2`, `evidence_none_reason` and `recommendation_absence_reason`, answer hints, `Answer: `, and mapping `1` to `options[0]["label"]` (`"Keep single SQLite file"`) on both grouped artifacts.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 (answer persistence and `"No reason was given."`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py tests/test_question_resume.py` output showing passing tests that a preflight answer appends one `oq_resolve` with `resolution_source: "runner"` and `reason: "No reason was given."`; that the plan's `.md` bytes are unchanged for `v2` answers; that a mixed plan holding both `v2` and legacy questions resolves both without hash collision, rewrites the legacy question in Markdown, and commits only the metadata log and the legacy `.md`; that a stale log hash or already-resolved `v2` question makes `record_oq_answer` return `False` with no write; and that `consume_answers` records a parked `v2` answer as `oq_resolve` (committing only the log, and marking `answer-stale` if the log changed).
  - Observed evidence: `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py tests/test_question_resume.py` exited 0: `38 passed in 14.46s`. Verbose runs confirmed `tests/test_question_preflight.py::test_v2_preflight_record_persistence_mixed_plan_and_guards PASSED` (verifying `oq_resolve` with `resolution_source: "runner"` and `reason: "No reason was given."`, unchanged `.md` bytes, mixed plan without hash collisions, log/legacy-only commits, stale-hash and double-resolve `False` with no write, and log rollback on commit failure) and `tests/test_question_resume.py::TestQuestionResume::test_consume_answers_preflight_parked_v2_multi_and_stale PASSED` (verifying sequential multi-question resume including slugged QID `"cache-ttl"`, custom reason forwarding and default `"No reason was given."`, log-only commit, and `answer-stale` with no write on a mutated log).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-05 (shipped hosts). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_runner_hosts.py` output showing one passing test per shipped host binding (`oc`, `agy`, `kiro` via each host's `initialize_run`), each asserting the same `oq_resolve` event, with no model or external CLI process started.
  - Observed evidence: `python3 -m pytest -o addopts="" -v tests/test_open_questions_runner_hosts.py` exited 0 (`3 passed in 1.27s`, `0 unlisted slow tests`): `tests/test_open_questions_runner_hosts.py::test_oc_initialize_run_resolves_v2_preflight_question PASSED [ 33%]`, `tests/test_open_questions_runner_hosts.py::test_kiro_initialize_run_resolves_v2_preflight_question PASSED [ 66%]`, `tests/test_open_questions_runner_hosts.py::test_agy_initialize_run_resolves_v2_preflight_question PASSED [100%]`. Each host resolved the `v2` question via `oq_resolve` (`resolution_source: "runner"`, `reason: "No reason was given."`, unchanged `.md` bytes, log-only commit) with no model or external CLI process started.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-05 (parked `v2` preflight questions). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` output showing a passing test that a non-interactive preflight parks the `v2` question as a record that `question_schema.validate_question_v2(..., scope="run")` accepts, with `format: "v2"`, `artifact_path` set to the metadata log path, and the log SHA-256. Also paste the Required tests pytest output with its `N passed` line naming the collection (E-01), display (E-02), recording (E-03), and host (E-04) tests, `python3 -m mypy agent_workflows/runner_shared.py` exiting 0, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence: (1) Non-interactive parking: `tests/test_question_preflight.py::test_v2_preflight_non_interactive_parks_valid_v2_record PASSED` (`python3 -m pytest -o addopts="" -q tests/test_question_preflight.py`: `22 passed in 3.90s`), confirming `question_schema.validate_question_v2(parked, scope="run").ok`, `format == "v2"`, `artifact_path == ".aw/records/meta/v2k001.jsonl"`, and `artifact_hash == sha256_file(log_path)`. (2) Required tests: `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py tests/test_question_resume.py tests/test_open_questions_runner_hosts.py` exited 0: `41 passed in 16.00s` (covering `test_v2_preflight_collection_precedence_blocking_and_fallback` [E-01], `test_v2_preflight_display_grouping_and_choice_number_mapping` [E-02], `test_v2_preflight_record_persistence_mixed_plan_and_guards` and `test_consume_answers_preflight_parked_v2_multi_and_stale` [E-03], `test_oc_initialize_run_resolves_v2_preflight_question`, `test_agy_initialize_run_resolves_v2_preflight_question`, and `test_kiro_initialize_run_resolves_v2_preflight_question` [E-04], and `test_v2_preflight_non_interactive_parks_valid_v2_record` [E-05]). (3) Type check: `python3 -m mypy agent_workflows/runner_shared.py` exited 0: `Success: no issues found in 1 source file`. (4) Core tier: `aw suite` (`python3 -m pytest`) exited 0: `3885 passed, 1 skipped, 11 warnings in 61.71s (0:01:01)`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after prerequisite children `95dor-gud91` (`oq_*` metadata log events and `open_questions.py`), `93gim-xeb44` (SQLite `open_questions` projection), and `41yev-hew25` (shared box renderer in runner prompts) reach `executed` (`item_dependencies: executed:95dor-gud91, executed:93gim-xeb44, executed:41yev-hew25`). Scope fence (declared in `.aw/records/meta/38mas-yip75.jsonl`): `agent_workflows/runner_shared.py`, `tests/test_question_preflight.py`, `tests/test_question_resume.py`, `tests/test_open_questions_runner_hosts.py`; justify any edit outside these paths with `--scope-reason` (and `--scope-ack` where required) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 38mas-yip75 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 38mas-yip75 --actor <agent/model> --message <summary> --apply` after every validation item passes.

---
id: 95dor-gud91
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/95dor-gud91.jsonl; use `aw show 95dor-gud91`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Store open questions as oq events in artifact metadata logs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make each artifact's append-only JSON Lines (JSONL) metadata log (`.aw/records/meta/<artifact-id>.jsonl`, written only through `agent_workflows/artifact_meta.py`) the authoritative store for that artifact's open questions (OQs) (specification `95cah-bic45` R-03, "Standardized structured open questions and runner prompt format"). This child implementation plan document (IPD) registers four event operations (`oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer`), replays them into compact per-question state, refuses them on terminal artifacts in both the writer and the pre-commit gate, keeps the revision cache compact, renders them in `aw show <id> --history`, and adds a library API in a new module `agent_workflows/open_questions.py` that later children (the SQLite index, the `aw oq` command-line interface (CLI), runner preflight, and opt-in migration) call. No sidecar files and no Markdown mirror are created.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Event registration and replay

- [x] E-01 Register `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` in `agent_workflows/artifact_meta.py::COVERED_OPS` and `OP_PAYLOAD_SCHEMAS`, register `allow-terminal-oq-migration` in `SUPPORTED_OVERRIDES`, and validate each payload in `agent_workflows/artifact_meta.py::validate_event` through `agent_workflows/question_schema.py` (`95cah-bic45` R-03).
  - Depends on: none
  - Expected outcome:
    - `OQ_EVENT_TYPES = frozenset(("ipd", "spec", "backlog", "research"))` names the four question-bearing artifact types. `validate_event` refuses any `oq_*` op when `artifact_type` is present and not in `OQ_EVENT_TYPES`, with a `ValueError` naming `artifact_type`.
    - `OP_PAYLOAD_SCHEMAS` registers: `oq_open` with `question` (`dict`, required) and `qid` (`str`, optional); `oq_revise` with `qid` (`str`, required), `previous_seq` (`int`, required), `question` (`dict`, required), and `blocking_change_reason` (`str`, optional); `oq_resolve` with `qid` (`str`, required) and `resolution` (`dict`, required); `oq_defer` with `qid` (`str`, required), `resolution` (`dict`, required), plus optional `carrier` (`list`), `carrier_evidence` (`str`), and `carrier_declined` (`str`).
    - Because `validate_event` only rejects unknown keys generically and validates required fields and types per op, `validate_event` explicitly checks all required keys and types for each `oq_*` op (rejecting `isinstance(previous_seq, bool)` for `int`, requiring non-empty string `qid`, requiring `oq_open` top-level `qid` when present and `oq_revise` `qid` to match `question["qid"]`, requiring `oq_resolve` `resolution["status"] == "resolved"`, requiring `oq_defer` `resolution["status"] == "deferred"`, and validating `oq_defer` `carrier` via `artifact_core.is_valid_artifact_id`, `carrier_evidence` as a safe repo-relative POSIX path, and `carrier_declined` as a non-empty string `<= 400` chars).
    - `validate_event` calls `agent_workflows/question_schema.py::validate_question_v2(question, scope="artifact")` for `oq_open`/`oq_revise` and `validate_resolution_v2(resolution)` for `oq_resolve`/`oq_defer`, raising `ValueError` listing every violation (naming the failing field).
  - Execution state: performed
- [x] E-02 Replay `oq_*` events in `agent_workflows/artifact_meta.py::replay` into a compact per-question state map on `agent_workflows/artifact_meta.py::State`, enforcing the state-machine refusals of `95cah-bic45` R-03.
  - Depends on: E-01
  - Expected outcome:
    - `State` gains `open_questions: Dict[str, Dict[str, Any]] = dataclasses.field(default_factory=dict)` (default factory required so pre-existing cached `rev_log_states.state_json` rows without the key still deserialize cleanly via `State(**s_dict)` in `_read_log_state_at`). Each entry keyed by question identifier (`qid`) holds only compact metadata: `status`, `blocking`, `active_seq` (the `seq` of the latest `oq_open`/`oq_revise`), `resolution_seq` (`seq` of `oq_resolve`/`oq_defer` or `None`), `created_at`, `resolved_at`, `resolved_by`, `recommendation_strength`, `set_id`, and `payload_digest` (SHA-256 hex digest of the canonical sorted JSON of the active question payload). It holds no question prose.
    - `replay` verifies `question["artifact_id"] == id6` on `oq_open` and `oq_revise` (refusing mismatched artifact IDs).
    - `oq_open` with a `qid` already present in any state (`open`, `resolved`, or `deferred`) is refused. `oq_revise` is refused when the `qid` is absent or not `open`, when `previous_seq` does not equal the entry's `active_seq`, or when it changes `blocking` from `True` to `False` without a non-empty `blocking_change_reason` (after stripping whitespace). `oq_resolve` is refused when the `qid` is absent or already `resolved`, or when `resolved_by == "evidence"` has an empty or `"No reason was given."` `reason`. `oq_defer` is refused when the `qid` is absent, not currently `open` (covers both `resolved` and already-`deferred`), or `blocking: true`, or when `defer_trigger` is empty.
    - Because `_read_log_state_at` serializes `State` with `dataclasses.asdict`, `rev_log_states.state_json` carries only those compact per-`qid` entries and never stores `subject_and_purpose`, `evidence`, or `options` prose.
  - Execution state: performed

### Task group 2: Safety and terminal immutability

- [x] E-03 Add writer-side safety (bidi/control safety, absolute-path check, and leak-sanitizer scan) and terminal refusal to `agent_workflows/artifact_meta.py::validate_new_events` and `append` for `oq_*` events (`95cah-bic45` R-03).
  - Depends on: E-02
  - Expected outcome:
    - In `validate_new_events` (invoked by `append` before writing), for every R-02 text field present on an `oq_*` event (`subject_and_purpose`, `evidence[]`, `evidence_none_reason`, `options[].label`, `options[].description`, `recommendation.reason`, `recommendation_absence_reason`, `uncertainty`, `owner`, `carrier_declined`, `answer`, `reason`, `defer_trigger`, plus `blocking_change_reason` on `oq_revise`):
      - Reject disallowed control characters (`question_schema.has_disallowed_control_chars`, allowing `\n` and `\t` per `95cah-bic45` R-02; do NOT call `_check_string_safety` directly because `agent_workflows/attention_contract.py::refuse_unsafe_descriptive` rejects all `\n` and `\t`) and reject Trojan Source bidirectional override/isolate characters (`U+202A..U+202E`, `U+2066..U+2069`, matching `attention_contract._CONTROL_CHAR_RE`) unless `migration_import=True`.
      - Run `agent_workflows/artifact_meta.py::_check_no_absolute_paths_in_text` (wrapping `find_absolute_path_in_text`) on each text field unless `migration_import=True`, raising `ValueError` naming the field path (for example `evidence[0]`).
      - Run `agent_workflows/artifact_meta.py::_check_leak_sanitizer(value, field, ruleset, include_warn=not migration_import)` when `not skip_leak_check` (matching the existing `legacy.line` policy so secrets and local usernames/hostnames cannot enter `.aw/records/meta/<id>.jsonl`, while `migration_import=True` keeps its existing warn-exemption for verbatim historical migration).
      - When `carrier_evidence` is present on `question` or `oq_defer`, validate it with `_validate_path_value(..., root=repo_root, root_label="repository root", ...)` so it cannot escape the repository or leak local tokens.
    - A new shared helper `agent_workflows/artifact_meta.py::terminal_statuses_for(record_type)` returns the canonical terminal status set for each type: `frozenset(plans.TERMINAL)` for `ipd`, `frozenset(("implemented", "superseded"))` for `spec`, `frozenset(("done",))` for `backlog`, `frozenset(("archive",))` for `research` (see OQ-01), and `frozenset()` for all other types.
    - `append` tracks the replayed status prior to each appended `oq_*` event (starting from the pre-append replay of `existing_lines` and advancing across any `transition` in `prepared_events`) and refuses any `oq_*` event when the status is in `terminal_statuses_for(art_type)`. The sole exception is an `oq_open`, `oq_resolve`, or `oq_defer` whose `overrides` includes `"allow-terminal-oq-migration"` and whose `resolution` (when present) carries `resolution_source == "migration"`; `oq_revise` is always refused on a terminal artifact even with that override.
  - Execution state: performed
- [x] E-04 Extend `agent_workflows/hooks/meta_log_append_gate.py` so `check.meta-log-append` refuses ordinary `oq_*` appends on a terminal log for all four question-bearing types and accepts opt-in migration appends (`95cah-bic45` R-03).
  - Depends on: E-03
  - Expected outcome:
    - `meta_log_append_gate._terminal_statuses(record_type)` delegates to `agent_workflows/artifact_meta.py::terminal_statuses_for(record_type)` so the writer and the pre-commit gate share one definition.
    - `meta_log_append_gate._terminal_append_refusal(rel_log, status, events, *, record_type="ipd")` accepts `record_type` (default `"ipd"` for existing callers, passed `staged.state.type` by `terminal_log_refusals`). For `record_type == "ipd"`, it keeps the full OQ-30 terminal rule set (`note`, `review` without `readiness`, `turn`, `rename`, `short_description`, `allow-terminal-reopen`) AND additionally permits `oq_open`/`oq_resolve`/`oq_defer` carrying `overrides: ["allow-terminal-oq-migration"]` (with `resolution_source == "migration"` whenever `resolution` is present), refusing ordinary `oq_*` and any `oq_revise` with a message naming the op, the status, and `allow-terminal-oq-migration`.
    - For `record_type in ("spec", "backlog", "research")`, `_terminal_append_refusal` enforces ONLY the `oq_*` terminal refusal (accepting migration-overridden `oq_open`/`oq_resolve`/`oq_defer` with `resolution_source == "migration"` on resolutions, refusing ordinary `oq_*` and `oq_revise`), keeping non-`oq_*` OQ-30 rules plan-only per OQ-02 and DECISION `28wum-fon85-D3`.
  - Execution state: performed

### Task group 3: History display, library API, and tests

- [x] E-05 Render `oq_*` events in `agent_workflows/meta_cli.py::_fmt_event_row`, add the `agent_workflows/open_questions.py` library API, and add behavioral tests (`95cah-bic45` R-03).
  - Depends on: E-04
  - Expected outcome:
    - `agent_workflows/meta_cli.py::_fmt_event_row` prints one concise row per `oq_*` event in `seq` order, with the detail column reading `oq_open <qid> blocking` (or `non-blocking`), `oq_revise <qid> (prev <previous_seq>)`, `oq_resolve <qid> by <resolved_by>`, or `oq_defer <qid> trigger: <first 60 chars>`. It never prints `subject_and_purpose` or `answer`.
    - `agent_workflows/open_questions.py` exposes:
      - `add_question(repo, artifact_id, payload, *, actor, overrides=None, migration_import=False, project_context=None)`
      - `revise_question(repo, artifact_id, qid, payload, *, actor, blocking_change_reason=None, project_context=None)`
      - `resolve_question(repo, artifact_id, qid, *, answer, reason="", resolved_by="user", resolution_source="cli", actor=None, overrides=None, migration_import=False, project_context=None)` (fills `"No reason was given."` when `resolved_by == "user"` and `reason` is empty/blank)
      - `defer_question(repo, artifact_id, qid, *, trigger, carrier=None, carrier_evidence=None, carrier_declined=None, resolution_source=None, actor=None, overrides=None, migration_import=False, project_context=None)`
      - `load_question(repo, artifact_id, qid, *, project_context=None)` (returns the active `aw.question/v2` payload dict from the latest `oq_open`/`oq_revise` event, with any `oq_defer` carrier fields merged, or `None` if absent)
      - `load_question_record(repo, artifact_id, qid, *, project_context=None)` (returns the compact state entry, active question dict, and latest resolution/deferral dict for downstream gate adapters in child `20zur-yer96`)
      - `next_qid(repo, artifact_id, *, project_context=None)` (returns the next free `OQ-NN` across existing `State.open_questions` keys)
      Every reader and writer calls `agent_workflows/artifact_meta.py` (`history`, `append`) and never opens `.aw/records/meta/<id>.jsonl` directly (spec `45xew-rij49` 4.3). Callers (`oq_cli.py`, `runner_shared.py`, `question_migration.py`) remain responsible for committing via `git_commit_helper.offer_commit`.
    - Behavioral tests in `tests/test_open_questions_events.py`, `tests/test_meta_log_append_gate.py`, and `tests/test_show_history.py` drive these functions, `artifact_meta.append`, `artifact_meta.check_staged_log_append`, `meta_log_append_gate.check`, and `aw show --history`. Coverage includes: all four record types (`ipd`, `spec`, `backlog`, `research`) plus refusal on `release`; zero new files outside the log and byte-identical `.md` bodies; multiline `\n` and `\t` text accepted in `subject_and_purpose`/`answer`; Trojan Source bidi override, local absolute path, and leak-sanitizer secret/username refusals naming the field; every state-machine refusal in E-02; terminal refusal in both writer and hook across all four types; `oq_revise` refused on terminal logs even with the migration override; non-`oq_*` appends on terminal specs/backlog/research unaffected per OQ-02; migration override acceptance (`oq_open`, `oq_resolve`, `oq_defer` with `resolution_source: "migration"`); `rev_log_states.state_json` omitting question prose and backward-compatible deserialization of a cached row lacking `"open_questions"`; and `aw show --history` output for all four `oq_*` ops.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::COVERED_OPS` lists the registered ops (`create`, `set`, `unset`, `transition`, `note`, `checkpoint`, `legacy`, `review`, `coverage`, `rename`), and `OP_PAYLOAD_SCHEMAS` maps each to `{field: (type, required)}`. `validate_event` checks for unknown keys generically and validates required fields and types per op. The `coverage` op is the most recent precedent for adding an op with a typed payload and replay handling inside `artifact_meta.replay`.
- `agent_workflows/artifact_meta.py::State` is a dataclass, and `_read_log_state_at` writes `json.dumps(dataclasses.asdict(state))` to `rev_log_states.state_json` and deserializes cached rows via `State(**s_dict)`. Any new field on `State` therefore lands in `rev_log_states` and must have a default factory so cached rows written before this change still deserialize.
- `agent_workflows/artifact_meta.py::append` Step 2 calls `apply_in_file_mirror` and writes the `.md` file only when `new_txt != txt`. Because `oq_*` events do not change `id`, `type`, or `status`, an already-conforming `.md` file stays byte-identical and unopened for writing.
- `agent_workflows/artifact_meta.py::_check_string_safety` delegates to `agent_workflows/attention_contract.py::refuse_unsafe_descriptive`, which unconditionally rejects `\n` and `\t` (single-line descriptive contract). `validate_new_events` pairs string safety with `_check_no_absolute_paths_in_text` (wrapping `find_absolute_path_in_text`) and `_check_leak_sanitizer` (wrapping `leak_sanitizer.scan_text`, with `include_warn=not migration_import` on `legacy.line`).
- `agent_workflows/hooks/meta_log_append_gate.py::_terminal_statuses` returns `plans.TERMINAL` for `ipd` and an empty set for every other type ("plans only; see DECISION 28wum-fon85-D3"). `_TERMINAL_FREE_OPS` is `note`, `review`, `turn`, and `_terminal_append_refusal(rel_log, status, events)` currently takes no `record_type`.
- `agent_workflows/research_contract.py::STATUSES` is `frozenset(("todo", "active", "reference", "archive"))`. There is no `archived` or `superseded` research status.
- `agent_workflows/lifecycle_dirs.py::LIFECYCLE_SUBDIRS` lists spec dispositions (`implemented`, `superseded`, and others) and backlog dispositions (`done` and others).
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `rev_log_states.state_json` stores `dataclasses.asdict(State)` and reloads cached rows via `State(**s_dict)`. | `State.open_questions` uses `default_factory=dict` (for cache back-compat) and holds only compact metadata and `payload_digest`, never question prose. |
| F-2 | `artifact_meta._check_string_safety` calls `attention_contract.refuse_unsafe_descriptive`, which rejects every `\n` and `\t`, whereas `95cah-bic45` R-02 explicitly permits `\n` and `\t` and R-03 also requires leak-sanitizer scanning. | `validate_new_events` checks `oq_*` text fields with `question_schema.has_disallowed_control_chars` + Trojan Source bidi rejection + `_check_no_absolute_paths_in_text` + `_check_leak_sanitizer` (with `migration_import` exemptions), instead of calling single-line `_check_string_safety`. |
| F-3 | `meta_log_append_gate._terminal_statuses` freezes only `ipd` logs today per DECISION `28wum-fon85-D3`, and `_terminal_append_refusal` takes no `record_type`. | `terminal_statuses_for` covers all four question-bearing types, and `_terminal_append_refusal(..., record_type=...)` keeps full OQ-30 rules for `ipd` while adding `oq_*`-only terminal refusal for `spec`, `backlog`, and `research` (consistent with OQ-02). |
| F-4 | Spec `95cah-bic45` R-03 names research terminal statuses `archived` and `superseded`, but `research_contract.STATUSES` holds `todo`, `active`, `reference`, and `archive`. | The spec's spelling disagrees with the repository's real statuses; OQ-01 maps it to `archive`. |
| F-5 | No module outside `agent_workflows/artifact_meta.py` may open a log (spec `45xew-rij49` 4.3), and downstream children (`84qum-vin29` migration, `20zur-yer96` gates, `15dat-bor18` CLI, `38mas-yip75` preflight) need `overrides`, `migration_import`, `project_context`, and resolution metadata access. | `open_questions.py` delegates exclusively to `artifact_meta.history` / `artifact_meta.append`, accepts `overrides`/`migration_import`/`project_context`, and provides `load_question` + `load_question_record`. |

## Proposed changes (ordered, validatable)

```mermaid
sequenceDiagram
    participant Caller as open_questions writers
    participant AM as artifact_meta.append
    participant VNE as validate_new_events
    participant QS as question_schema
    participant Log as meta/<id>.jsonl
    participant Hook as meta_log_append_gate
    Caller->>AM: oq_* event
    AM->>VNE: validate_event + safety checks
    VNE->>QS: validate_question_v2 / validate_resolution_v2
    VNE->>VNE: bidi/control check, abs-path check, leak sanitizer
    AM->>AM: terminal_statuses_for check + replay state machine
    AM->>Log: append line (commit point; .md unchanged)
    Note over Hook,Log: at git commit
    Hook->>Log: staged bytes = HEAD + new lines?
    Hook->>Hook: terminal log? allow migration override only; non-oq_* stays ipd-only
```

1. Register the four `oq_*` ops, `allow-terminal-oq-migration`, and explicit payload/schema checks in `validate_event` (E-01).
2. Replay them into compact `State.open_questions` with full state-machine refusals (E-02).
3. Add writer-side bidi/path/leak safety in `validate_new_events`, shared `terminal_statuses_for`, and terminal refusal in `append` (E-03).
4. Extend `meta_log_append_gate` to enforce `oq_*` terminal refusals across all four types while keeping non-`oq_*` OQ-30 rules plan-only (E-04).
5. Render history rows in `meta_cli._fmt_event_row`, add `agent_workflows/open_questions.py`, and add behavioral tests (E-05).

## Deferred / out of scope (with reason)

- The SQLite `open_questions` table and `body_metrics` parity are owned by child `93gim-xeb44` (SQLite open-questions index).
  - Carrier: 93gim-xeb44
- The `aw oq` CLI verbs are owned by child `15dat-bor18` (`aw oq` command group).
  - Carrier: 15dat-bor18
- Migration of legacy Markdown questions (the user of `allow-terminal-oq-migration`) is owned by child `84qum-vin29` (`aw migrate questions` opt-in migration).
  - Carrier: 84qum-vin29

## Scope check

- Over-scope: none. `agent_workflows/open_questions.py` is the minimum library API later children need; it holds no CLI code or git-commit logic.
- Under-scope: none. All four ops, every R-03 state-machine refusal, writer-side bidi/path/leak safety, shared terminal-status refusal, cache compactness and back-compat, the pre-commit gate, and history display are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py tests/test_meta_log_append_gate.py tests/test_show_history.py tests/test_artifact_meta_read.py`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/open_questions.py agent_workflows/hooks/meta_log_append_gate.py agent_workflows/meta_cli.py`
- `aw check meta`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-03 as written. OQ-01 records how the spec's research status names map onto the repository's real `research_contract.STATUSES`; it does not change the spec.

## Open questions

### OQ-01: Which research statuses count as terminal?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `archive` only. Spec `95cah-bic45` R-03 says research records are terminal at `archived` and `superseded`, but `agent_workflows/research_contract.py::STATUSES` holds `todo`, `active`, `reference`, and `archive`, and no research record has a `superseded` status. The spec's intent is "the research record is shelved", which is `archive`. RESOLVED 2026-12-06 by evidence: `agent_workflows/research_contract.py::STATUSES`.

### OQ-02: Do specs, backlog items, and research records get the whole OQ-30 terminal rule set, or only the oq_* refusal?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Only the `oq_*` refusal is added for those three types. The non-`oq_*` OQ-30 rules stay plan-only, as DECISION `28wum-fon85-D3` records. `_terminal_append_refusal` therefore runs its full rule set when `record_type == "ipd"` and runs only the `oq_*` check for the other types. This keeps the change inside what spec `95cah-bic45` R-03 requires. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` R-03 (terminal refusal "for `oq_*` events across all terminal artifact types") and the `agent_workflows/hooks/meta_log_append_gate.py::_terminal_statuses` docstring citing DECISION `28wum-fon85-D3`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-02 (registered events). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` output showing passing tests that: a valid `oq_open` appends to a plan, a spec, a backlog item, and a research record; an `oq_open` with a bad `recommendation.strength` raises `ValueError` naming `recommendation.strength`; `oq_revise` with mismatched `qid` or boolean `previous_seq` raises `ValueError`; `oq_resolve` with `status: "deferred"` and `oq_defer` with `status: "resolved"` each raise `ValueError`; and an `oq_open` on a `release` record is refused naming `release`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` (`test_v01_valid_oq_open_appends_to_all_four_question_bearing_types`, `test_v01_payload_and_type_validation_refusals`):
    `.......                                                                  [100%]`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `7 passed in 0.53s`
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-02 (duplicate `qid`, blocking downgrade, evidence citation, blocking defer, compact cache). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` output showing passing tests that: an `oq_open` with `question["artifact_id"] != id6` is refused; a second `oq_open` for a `qid` that is `open`, `resolved`, or `deferred` is refused; `oq_revise` changing `blocking` from `true` to `false` without `blocking_change_reason` is refused and with one is accepted; `oq_resolve` with `resolved_by: evidence` and an empty or `"No reason was given."` reason is refused; `oq_defer` on a `blocking: true` or already-`deferred` question is refused; `State.open_questions` holds `payload_digest` and no `subject_and_purpose`; a `rev_log_states.state_json` row written by `artifact_meta._read_log_state_at` excludes question prose; and a pre-existing cached `rev_log_states.state_json` row lacking `"open_questions"` still deserializes cleanly.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` (`test_v02_replay_state_machine_refusals`, `test_v02_state_open_questions_compact_and_rev_log_states_cache_compat`):
    `.......                                                                  [100%]`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `7 passed in 0.53s`
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-02 (multiline safety, bidi/path/leak sanitizer, and writer terminal refusal). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` output showing passing tests that: an `oq_open` with `\n` and `\t` in `subject_and_purpose` and `answer` is ACCEPTED; an `oq_open` with a Trojan Source bidi override (`\u202e`), a machine-local absolute path in `evidence[0]`, or a leak-sanitizer token/secret is refused naming the field; an `oq_open` on an `executed` plan, an `implemented` spec, a `done` backlog item, and an `archive` research record is refused by `artifact_meta.append`; `oq_revise` on a terminal log is refused even with `allow-terminal-oq-migration`; and `oq_open`/`oq_resolve`/`oq_defer` with `overrides: ["allow-terminal-oq-migration"]` (and `resolution_source: "migration"` on resolutions) is accepted.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` (`test_v03_multiline_accepted_and_bidi_path_leak_refused`, `test_v03_writer_terminal_refusal_and_migration_override`):
    `.......                                                                  [100%]`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `7 passed in 0.53s`
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-02 (`check.meta-log-append`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_meta_log_append_gate.py` output showing passing tests that: a staged ordinary `oq_resolve` (and `oq_revise` even with override) on a terminal plan log, spec log, backlog log, and research log is refused naming `check.meta-log-append` and `allow-terminal-oq-migration`; a staged migration `oq_open`/`oq_resolve`/`oq_defer` carrying `allow-terminal-oq-migration` (and `resolution_source: "migration"` on resolutions) is accepted; a staged non-`oq_*` append on a terminal spec/backlog/research log remains accepted per OQ-02; and every pre-existing test in the module still passes.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_meta_log_append_gate.py` (including `test_terminal_oq_append_refusals_and_migration_acceptance` across `ipd`/`spec`/`backlog`/`research` and `test_terminal_non_oq_append_remains_accepted_for_spec_backlog_research`):
    `.........................                                                [100%]`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `25 passed in 4.56s`
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-02 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line; the `aw show <id> --history` text printed by the `tests/test_show_history.py` test for a log with all four `oq_*` ops showing one concise row per event in `seq` order without `subject_and_purpose`; passing tests for `open_questions.load_question`, `load_question_record`, `next_qid`, and unchanged `.md` bytes / zero extra files after `add_question`, `revise_question`, `resolve_question`, and `defer_question`; `python3 -m mypy` on the four modules exiting 0; `aw check meta` exiting 0; and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
    - Required tests (`python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py tests/test_meta_log_append_gate.py tests/test_show_history.py tests/test_artifact_meta_read.py`): `72 passed in 8.43s` (includes `test_v05_open_questions_library_round_trip_and_zero_extra_files` and `test_show_history_renders_all_four_oq_ops_concisely`).
    - `aw show lg0001 --history` output from `tests/test_show_history.py` scenario:
      `== plans/pending/20261106-hxset-02-lg0001-log-plan.ipd.md (lg0001, status to-review)`
      ` seq  at                         op          detail`
      `   1  2026-11-06T12:00:00Z       create      id=lg0001, order=2, set=hxset, status=draft, title=Log plan, type=ipd  aw`
      `   2  2026-11-06T12:01:00Z       transition  draft -> to-review  aw m1  authored`
      `   3  2026-11-06T12:02:00Z       set         blocks_release=next  aw`
      `   4  2026-11-06T12:03:00Z       review      gate round 1 APPROVE  aw`
      `   5  2026-12-06T20:22:58.801716+00:00  oq_open     oq_open OQ-01 blocking  aw oq add`
      `   6  2026-12-06T20:22:58.849543+00:00  oq_revise   oq_revise OQ-01 (prev 5)  aw oq revise`
      `   7  2026-12-06T20:22:58.854142+00:00  oq_resolve  oq_resolve OQ-01 by user  aw oq resolve`
      `   8  2026-12-06T20:22:58.858543+00:00  oq_open     oq_open OQ-02 non-blocking  aw oq add`
      `   9  2026-12-06T20:22:58.863331+00:00  oq_defer    oq_defer OQ-02 trigger: Revisit once the cluster storage benchmark finishes and publ  aw oq defer`
    - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/open_questions.py agent_workflows/hooks/meta_log_append_gate.py agent_workflows/meta_cli.py`: `Success: no issues found in 4 source files` (exit 0).
    - `aw check meta`: `0 metadata drift findings across 3791 record(s)` (exit 0).
    - Core-tier `aw suite` (`python3 -m pytest`): `3989 passed, 1 skipped, 11 warnings in 84.78s (0:01:24)` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The writer refusal (E-03) and the hook refusal (E-04) share one terminal-status definition and must change together, or the two checks would disagree.

Execute only after human approval and after child `26mew-ziv99` (the `aw.question/v2` schema validator and fingerprint) reaches `executed` (`item_dependencies: executed:26mew-ziv99`). Scope fence (declared in `.aw/records/meta/95dor-gud91.jsonl`): `agent_workflows/artifact_meta.py`, `agent_workflows/open_questions.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/meta_cli.py`, `tests/test_open_questions_events.py`, `tests/test_meta_log_append_gate.py`, `tests/test_show_history.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 95dor-gud91 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 95dor-gud91 --actor <agent/model> --message <summary> --apply` after every validation item passes.

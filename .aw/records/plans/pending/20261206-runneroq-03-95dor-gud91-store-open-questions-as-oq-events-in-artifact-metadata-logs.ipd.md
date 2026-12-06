---
id: 95dor-gud91
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/95dor-gud91.jsonl; use `aw show 95dor-gud91`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Store open questions as oq events in artifact metadata logs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make each artifact's append-only metadata log (`.aw/records/meta/<artifact-id>.jsonl`, written only through `agent_workflows/artifact_meta.py`) the authoritative store for that artifact's open questions (spec `95cah-bic45` R-03). This child registers four event operations (`oq_open`, `oq_revise`, `oq_resolve`, `oq_defer`), replays them into per-question state, refuses them on terminal artifacts in both the writer and the pre-commit gate, keeps the revision cache compact, shows them in `aw show <id> --history`, and adds a small library API in a new module `agent_workflows/open_questions.py` that later children (the SQLite index, `aw oq`, preflight, and migration) call. No sidecar files and no Markdown mirror are created.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Event registration and replay

- [ ] E-01 Register `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` in `artifact_meta.COVERED_OPS` and `artifact_meta.OP_PAYLOAD_SCHEMAS`, register `allow-terminal-oq-migration` in `artifact_meta.SUPPORTED_OVERRIDES`, and validate each payload in `artifact_meta.validate_event` through `question_schema` (`95cah-bic45` R-03).
  - Depends on: none
  - Expected outcome:
    - `oq_open` and `oq_revise` carry `question` (dict, required). `oq_revise` also carries `qid` (str, required), `previous_seq` (int, required), and `blocking_change_reason` (str, optional). `oq_resolve` carries `qid` and `resolution` (dict, required). `oq_defer` carries `qid` and `resolution` (dict with `status: "deferred"` and `defer_trigger`), plus optional `carrier`, `carrier_evidence`, and `carrier_declined`.
    - `validate_event` calls `question_schema.validate_question_v2(question, scope="artifact")` for `oq_open`/`oq_revise` and `question_schema.validate_resolution_v2(resolution)` for `oq_resolve`/`oq_defer`, and raises `ValueError` naming the failing field.
    - The four ops are valid for every type in `artifact_meta.SUPPORTED_TYPES` that carries questions (`ipd`, `spec`, `backlog`, `research`) and are refused for the others with a message naming the type.
  - Execution state: pending
- [ ] E-02 Replay `oq_*` events in `artifact_meta.replay` into a per-question state map on `artifact_meta.State`, enforcing the state-machine refusals of `95cah-bic45` R-03.
  - Depends on: E-01
  - Expected outcome:
    - `State` gains `open_questions: Dict[str, Dict[str, Any]]` keyed by `qid`. Each entry holds `status`, `blocking`, `active_seq` (the `seq` of the latest `oq_open`/`oq_revise`), `created_at`, `resolved_at`, `resolved_by`, `recommendation_strength`, `set_id`, and a `payload_digest` (SHA-256 of the canonical JSON of the active question payload). It holds no question prose.
    - `oq_open` with a `qid` already present in any state is refused. `oq_revise` is refused when the `qid` is absent or not `open`, when `previous_seq` is not the entry's `active_seq`, or when it changes `blocking` from `true` to `false` without a non-empty `blocking_change_reason`. `oq_resolve` is refused when the `qid` is absent or already `resolved`, or when `resolved_by == "evidence"` has an empty `reason`. `oq_defer` is refused when the `qid` is absent, already `resolved`, or `blocking: true`, or when `defer_trigger` is empty.
    - The `rev_log_states.state_json` rows written by `artifact_meta._read_log_state_at` therefore carry only the compact per-`qid` entries, because they serialize `State` with `dataclasses.asdict`.
  - Execution state: pending

### Task group 2: Safety and terminal immutability

- [ ] E-03 Add writer-side safety and terminal refusal to `artifact_meta.append` for `oq_*` events (`95cah-bic45` R-03).
  - Depends on: E-02
  - Expected outcome:
    - Before the log write, `append` runs `artifact_meta._check_string_safety(field, value, prose=True, migration_import=migration_import)` and `artifact_meta.find_absolute_path_in_text` on every text field of the question or resolution (the field list in `95cah-bic45` R-02), and refuses with the field name. `migration_import=True` keeps its existing exemption.
    - `append` refuses an `oq_*` event when the replayed status is terminal for the artifact's type: `plans.TERMINAL` for `ipd`, `implemented`/`superseded` for `spec`, `done` for `backlog`, and `archive` for `research` (see OQ-01). The only exception is an `oq_open`, `oq_resolve`, or `oq_defer` whose envelope `overrides` contains `allow-terminal-oq-migration` and whose resolution (when present) has `resolution_source: "migration"`.
    - A new shared helper `artifact_meta.terminal_statuses_for(record_type)` returns these sets, so the writer and the hook read one definition.
  - Execution state: pending
- [ ] E-04 Extend `hooks/meta_log_append_gate.py` so `check.meta-log-append` refuses ordinary `oq_*` appends on a terminal log for all four question-bearing types and accepts the opt-in migration appends (`95cah-bic45` R-03).
  - Depends on: E-03
  - Expected outcome:
    - `meta_log_append_gate._terminal_statuses` returns `artifact_meta.terminal_statuses_for(record_type)` instead of returning an empty set for every type other than `ipd`.
    - `meta_log_append_gate._terminal_append_refusal` accepts an append whose events are all `oq_open`/`oq_resolve`/`oq_defer` carrying `overrides: ["allow-terminal-oq-migration"]` (and `resolution_source: "migration"` on resolutions), and refuses every other `oq_*` append on a terminal log with a message naming the op, the status, and the override.
    - The existing OQ-30 rules for `note`, `review`, `turn`, `rename`, `short_description`, and `allow-terminal-reopen` are unchanged for plans. For specs, backlog items, and research records the same OQ-30 rule set now applies (see OQ-02).
  - Execution state: pending

### Task group 3: History display, library API, and tests

- [ ] E-05 Render `oq_*` events in `meta_cli._fmt_event_row`, add the `agent_workflows/open_questions.py` library API, and add behavioral tests (`95cah-bic45` R-03).
  - Depends on: E-04
  - Expected outcome:
    - `aw show <id> --history` prints one concise row per `oq_*` event in `seq` order, with the change column reading `oq_open OQ-01 blocking`, `oq_revise OQ-01 (prev 12)`, `oq_resolve OQ-01 by user`, or `oq_defer OQ-01 trigger: <first 60 characters>`. It never prints the full `subject_and_purpose`.
    - `open_questions.py` exposes `add_question(repo, artifact_id, payload, *, actor, commit=False)`, `revise_question(..., qid, payload, *, blocking_change_reason=None)`, `resolve_question(..., qid, *, answer, reason, resolved_by, resolution_source)`, `defer_question(..., qid, *, trigger, carrier=None, carrier_evidence=None, carrier_declined=None)`, `load_question(repo, artifact_id, qid)` (the full payload of the active event, read through `artifact_meta`), and `next_qid(repo, artifact_id)` (the next free `OQ-NN`). Each writer calls `artifact_meta.append` and never opens a log itself (spec `45xew-rij49` 4.3). `resolve_question` fills `"No reason was given."` when `resolved_by == "user"` and `reason` is empty.
    - Tests in `tests/test_open_questions_events.py`, `tests/test_meta_log_append_gate.py`, and `tests/test_show_history.py` drive these functions, `artifact_meta.append`, `artifact_meta.check_staged_log_append`, and `aw show --history`, and assert outcomes. They cover all four record types, zero new files outside the log, unchanged `.md` bodies, every refusal in E-02..E-04, the migration override, and a `rev_log_states.state_json` that does not contain the question text.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `artifact_meta.COVERED_OPS` lists the registered ops (`create`, `set`, `unset`, `transition`, `note`, `checkpoint`, `legacy`, `review`, `coverage`, `rename`), and `artifact_meta.OP_PAYLOAD_SCHEMAS` maps each to `{field: (type, required)}`. `artifact_meta.validate_event` checks the envelope and payload. The `coverage` op is the most recent precedent for adding an op with a typed payload and replay handling inside `artifact_meta.replay`.
- `artifact_meta.State` is a dataclass, and `artifact_meta._read_log_state_at` stores `json.dumps(dataclasses.asdict(state))` in `rev_log_states.state_json`. Any field added to `State` therefore lands in that cache row.
- `artifact_meta._check_string_safety` delegates to `attestation.refuse_unsafe_descriptive` and skips when `migration_import` is true. `artifact_meta.find_absolute_path_in_text` returns the first machine-local absolute path in a string.
- `meta_log_append_gate._terminal_statuses` returns `plans.TERMINAL` for `ipd` and an empty set for every other type ("plans only; see DECISION 28wum-fon85-D3"). `meta_log_append_gate._TERMINAL_FREE_OPS` is `note`, `review`, `turn`.
- `research_contract.STATUSES` is `todo`, `active`, `reference`, `archive`. There is no `archived` or `superseded` research status.
- `lifecycle_dirs` lists spec dispositions (`implemented`, `superseded`, and others) and backlog dispositions (`done` and others).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `rev_log_states.state_json` is `dataclasses.asdict(State)`. | Storing full question payloads on `State` would copy prose into every cached revision. E-02 stores digests and compact fields only. |
| F-2 | The pre-commit gate freezes only plan logs today. | Spec `95cah-bic45` R-03 requires terminal refusal for specs, backlog items, and research records too, so E-04 widens `_terminal_statuses`. |
| F-3 | Spec `95cah-bic45` R-03 names research terminal statuses `archived` and `superseded`, but the repository's research statuses are `todo`, `active`, `reference`, and `archive`. | The spec's premise is wrong in its spelling. OQ-01 maps it to the real `archive` status. |
| F-4 | No module outside `artifact_meta` may open a log (spec `45xew-rij49` 4.3). | `open_questions.py` reads and writes only through `artifact_meta` functions. |

## Proposed changes (ordered, validatable)

```mermaid
sequenceDiagram
    participant Caller as open_questions.add_question / resolve_question
    participant AM as artifact_meta.append
    participant QS as question_schema
    participant Log as meta/<id>.jsonl
    participant Hook as meta_log_append_gate
    Caller->>AM: oq_* event
    AM->>QS: validate_question_v2 / validate_resolution_v2
    AM->>AM: string safety, path check, terminal check
    AM->>AM: replay: duplicate qid, revise, resolve, defer rules
    AM->>Log: append line (commit point)
    Note over Hook,Log: at git commit
    Hook->>Log: staged bytes = HEAD + new lines?
    Hook->>Hook: terminal log? allow only migration override
```

1. Register the four ops and validate payloads (E-01).
2. Replay them into compact per-question state (E-02).
3. Add writer-side safety and terminal refusal (E-03).
4. Widen the pre-commit gate to all question-bearing types (E-04).
5. Render history rows, add the library API, and add tests (E-05).

## Deferred / out of scope (with reason)

- The SQLite `open_questions` table and `body_metrics` parity are owned by child `93gim-xeb44`.
  - Carrier: 93gim-xeb44
- The `aw oq` CLI verbs are owned by child `15dat-bor18`.
  - Carrier: 15dat-bor18
- Migration of legacy Markdown questions (the only user of `allow-terminal-oq-migration`) is owned by child `84qum-vin29`.
  - Carrier: 84qum-vin29

## Scope check

- Over-scope: none. `open_questions.py` is the minimum API later children need; it holds no CLI code.
- Under-scope: none. All four ops, every R-03 refusal, the cache guard, the hook, and the history display are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py tests/test_meta_log_append_gate.py tests/test_show_history.py tests/test_artifact_meta_read.py`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/open_questions.py agent_workflows/hooks/meta_log_append_gate.py agent_workflows/meta_cli.py`
- `aw check meta`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-03 as written. OQ-01 records how the spec's research status names map onto the repository's real statuses; it does not change the spec.

## Open questions

### OQ-01: Which research statuses count as terminal?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `archive` only. Spec `95cah-bic45` R-03 says research records are terminal at `archived` and `superseded`, but `research_contract.STATUSES` holds `todo`, `active`, `reference`, and `archive`, and no research record has a `superseded` status. The spec's intent is "the research record is shelved", which is `archive`. RESOLVED 2026-12-06 by evidence: `research_contract.STATUSES`.

### OQ-02: Do specs, backlog items, and research records get the whole OQ-30 terminal rule set, or only the oq_* refusal?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Only the `oq_*` refusal is added for those three types. The non-`oq_*` OQ-30 rules stay plan-only, as DECISION `28wum-fon85-D3` records. `_terminal_append_refusal` therefore runs its full rule set when `record_type == "ipd"` and runs only the `oq_*` check for the other types. This keeps the change inside what spec `95cah-bic45` R-03 requires. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` R-03 (terminal refusal "for `oq_*` events across all terminal artifact types") and the `_terminal_statuses` docstring citing DECISION `28wum-fon85-D3`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-02 (registered events). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` output showing passing tests that a valid `oq_open` appends to a plan, a spec, a backlog item, and a research record; that an `oq_open` with a bad `recommendation.strength` raises naming `recommendation.strength`; and that an `oq_open` on a `release` record is refused naming the type.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-02 (duplicate `qid`, blocking downgrade, evidence citation, blocking defer, compact cache). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` output showing passing tests that: a second `oq_open` for a `qid` that is `open`, `resolved`, or `deferred` is refused; `oq_revise` changing `blocking` from `true` to `false` without `blocking_change_reason` is refused and with one is accepted and recorded on the event; `oq_resolve` with `resolved_by: evidence` and an empty `reason` is refused; `oq_defer` on a `blocking: true` question is refused; the replayed `State.open_questions` entry holds `payload_digest` and no `subject_and_purpose`; and a `rev_log_states.state_json` row read from `.aw/state/index.db` after `artifact_meta._read_log_state_at` does not contain the question's `subject_and_purpose` text.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-02 (leak-sanitizer and writer terminal refusal). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_events.py` output showing passing tests that an `oq_open` whose `evidence[0]` contains a machine-local absolute path is refused naming `evidence`; that an `oq_open` on an `executed` plan, an `implemented` spec, a `done` backlog item, and an `archive` research record is refused by `artifact_meta.append`; and that the same append with `overrides: ["allow-terminal-oq-migration"]` and `resolution_source: "migration"` is accepted.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-02 (`check.meta-log-append`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_meta_log_append_gate.py` output showing passing tests that a staged ordinary `oq_resolve` on a terminal plan log, spec log, backlog log, and research log is refused naming `check.meta-log-append`; that a staged migration `oq_open` carrying `allow-terminal-oq-migration` is accepted; and that every pre-existing test in the module still passes.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-02 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line; the `aw show <id> --history` text printed by the `tests/test_show_history.py` test for a log with all four `oq_*` ops, showing one row per event in `seq` order; a test asserting that the artifact's `.md` bytes and the repository file list are unchanged after `add_question`, `resolve_question`, and `defer_question`; `python3 -m mypy` on the four modules exiting 0; `aw check meta` exiting 0; and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The writer refusal (E-03) and the hook refusal (E-04) share one terminal-status definition and must change together, or the two checks would disagree.

Execute only after human approval and after child `26mew-ziv99` reaches `executed` (`item_dependencies: executed:26mew-ziv99`). Scope fence (declared in `.aw/records/meta/95dor-gud91.jsonl`): `agent_workflows/artifact_meta.py`, `agent_workflows/open_questions.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/meta_cli.py`, `tests/test_open_questions_events.py`, `tests/test_meta_log_append_gate.py`, `tests/test_show_history.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 95dor-gud91 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 95dor-gud91 --actor <agent/model> --message <summary> --apply` after every validation item passes.

---
subject: 95dor-gud91
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/95dor-gud91.jsonl; use `aw show 95dor-gud91`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 95dor-gud91

## Subject-Path

.aw/records/plans/pending/20261206-runneroq-03-95dor-gud91-store-open-questions-as-oq-events-in-artifact-metadata-logs.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`..`E-05`, `## Project conventions discovered`, `## Findings`, `## Deferred / out of scope`, `OQ-01`, `OQ-02`, `## Approval and execution gate` | cited non-existent `attestation.refuse_unsafe_descriptive`, used unexplained acronyms (`JSONL`, `OQ`, `IPD`, `CLI`, `QID`), bare sibling IDs (`26mew-ziv99`, `93gim-xeb44`, `15dat-bor18`, `84qum-vin29`), and unqualified code symbols | corrects citation to `agent_workflows/attention_contract.py::refuse_unsafe_descriptive`, expands acronyms on first use, grounds sibling artifact IDs with their roles, and qualifies code anchors as `path::Symbol` | Check P Section 11.1, Check R1 factual accuracy, and technical-writing Requirements 1 and 4 |
| `## Proposed changes (ordered, validatable)` Mermaid diagram | showed `append` running string/path checks inline without `validate_new_events` leak scanning or non-plan OQ-30 scoping | routes safety checks through `validate_new_events` (bidi/control, abs-path, leak sanitizer) and notes `non-oq_* stays ipd-only` in `meta_log_append_gate` | technical-writing Requirement 12(d)-(e) (diagram must match normative text) |
| `E-01`..`E-05`, `## Findings`, `V-01`..`V-05` | called single-line `_check_string_safety` (which rejects `\n`/`\t`), omitted `_check_leak_sanitizer`, contradicted `OQ-02` in `E-04`, lacked `State.open_questions` cache back-compat default and explicit `validate_event` type/status checks, and lacked `overrides`/`migration_import`/`project_context`/`load_question_record` on `open_questions.py` | fixes writer-side safety for multiline R-02 text + leak sanitizer, reconciles `E-04` with `OQ-02`, specifies `validate_event`/`replay` invariants and cache back-compat, and aligns `open_questions.py` signatures with all downstream Set `runneroq` children | Checks R1, R2, R3, R4, and R7 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/95dor-gud91.jsonl` (`plan_role: child`, `order: 3`, `set: runneroq`, `from_spec: 95cah-bic45`, `item_dependencies: executed:26mew-ziv99`, 7 `scope_paths`), 5 E-items (`E-01`..`E-05`) across 3 task groups, specification `95cah-bic45` (R-03, AC-02, D-1), Set `runneroq` orchestrator `79xuv-toz41`, prerequisite `26mew-ziv99`, and downstream children `93gim-xeb44`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, and `84qum-vin29`.
1. Yes: registers four new persisted JSONL event ops (`oq_open`, `oq_revise`, `oq_resolve`, `oq_defer`) and a new override (`allow-terminal-oq-migration`) in `.aw/records/meta/<id>.jsonl` (Decision D-1 irreversible once published), extends `artifact_meta.State`, widens `meta_log_append_gate`, and creates the shared `agent_workflows/open_questions.py` API consumed by five downstream children.
2. Yes: modifies `agent_workflows/hooks/meta_log_append_gate.py` (the pre-commit append/immutability gate on tracked metadata logs) and writer-side leak-sanitizer / path-safety refusals in `agent_workflows/artifact_meta.py`.
3. Yes: 3 task groups across `artifact_meta.py`, `open_questions.py`, `hooks/meta_log_append_gate.py`, `meta_cli.py`, and three test modules.
4. Yes: all 7 `scope_paths` are declared in `.aw/records/meta/95dor-gud91.jsonl`.
5. Yes: an event-schema or writer-safety defect could reject valid multiline questions or leak secrets/local paths into tracked JSONL logs, and a hook defect could either break non-plan terminal commits or allow unauthorized mutations to frozen terminal artifacts.
- AW-TIER: complex

### Step R1

- Checked: `agent_workflows/artifact_meta.py` (`SUPPORTED_TYPES` 82-91, `COVERED_OPS` 95-106, `SUPPORTED_OVERRIDES` 110-118, `OP_PAYLOAD_SCHEMAS` 160-210, `validate_event` 645-750, `_check_string_safety` 812-830, `find_absolute_path_in_text` 832-858, `_check_leak_sanitizer` 874-886, `validate_new_events` 1085-1230, `State` 1369-1396, `replay` 1398-1960, `history` 6005, `_read_log_state_at` 7642-7760, `check_staged_log_append` 7918-7990, `append` 8489-8660); `agent_workflows/attention_contract.py` (`MAX_PROSE_DESCRIPTIVE_LEN` 672, `_CONTROL_CHAR_RE` 679, `_is_safe_descriptive_bounded` 688-697, `refuse_unsafe_descriptive` 756-804); `agent_workflows/hooks/meta_log_append_gate.py` (1-324); `agent_workflows/meta_cli.py` (`_fmt_event_row` 504-546); `agent_workflows/research_contract.py` (`STATUSES` 159); `agent_workflows/lifecycle_dirs.py` (1-72); `tests/test_artifact_meta_read.py`, `tests/test_meta_log_append_gate.py`, `tests/test_show_history.py`; and Set `runneroq` plans `79xuv-toz41`, `26mew-ziv99`, `93gim-xeb44`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, `84qum-vin29`.
- Caught false citation in Step 0 (`attestation.refuse_unsafe_descriptive` does not exist; the real module is `agent_workflows/attention_contract.py`) and proved `_check_string_safety` rejects `\n` and `\t` (`PR-001`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0; 2 info `IPD-C802`), E/V 1:1 bijection (`E-01`..`E-05` -> `V-01`..`V-05`), qualified spec citations (`95cah-bic45` R-03 in E-items, `95cah-bic45` AC-02 in V-items), scope fence parity with `.aw/records/meta/95dor-gud91.jsonl`, dependency declaration (`item_dependencies: executed:26mew-ziv99`), runtime-demonstration reachability, and execution gate contract.

### Step R3

- Checked: writer-side leak-sanitizer (`_check_leak_sanitizer`), local absolute-path refusal (`_check_no_absolute_paths_in_text`), Trojan Source bidirectional control rejection (`U+202A..U+202E`, `U+2066..U+2069`), `carrier_evidence` repository-root containment (`_validate_path_value`), terminal artifact immutability in both `artifact_meta.append` and `meta_log_append_gate`, and `oq_revise` unconditional terminal refusal (`PR-001`, `PR-002`).

### Step R4

- Checked: append-only JSONL integrity and single-owner log access (spec `45xew-rij49` 4.3), `validate_event` per-op required/type checks, `replay` state machine (`artifact_id == id6`, `oq_open`/`oq_revise`/`oq_resolve`/`oq_defer` status guards), `rev_log_states.state_json` compactness and `State(**s_dict)` cache backward compatibility (`PR-003`), `meta_log_append_gate` alignment with DECISION `28wum-fon85-D3` (`PR-002`), P16 behavioral tests, right-sizing (5 cohesive E-items), and `## Spec / documentation sync`.

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing/regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `95dor-gud91`, spec `95cah-bic45`, and repository code.
- Key persona catches consolidated into `PR-001`..`PR-005`: QA/QC (`PR-001` multiline `\n`/`\t` rejection by `_check_string_safety`, `PR-002` E-04 vs OQ-02 contradiction, `PR-003` missing per-op required/status checks in `validate_event`), Testing/regression (`PR-003` cached `rev_log_states` deserialization test, `PR-001` multiline + leak-sanitizer + bidi tests), UI/UX (`PR-004` clean `aw show --history` output excluding prose/answers), Architect (`PR-004` clean `open_questions.py` signatures supporting all five downstream children without dead `commit` flag), Software engineer (`PR-001` `attention_contract` vs non-existent `attestation`, `PR-002` `_terminal_append_refusal(..., record_type="ipd")` backward compatibility), Power user (`PR-002` `allow-terminal-oq-migration` override semantics across `oq_open`/`oq_resolve`/`oq_defer` vs `oq_revise`), Novice (`PR-005` acronyms, grounded sibling IDs, accurate sequence diagram), Stakeholder (`95cah-bic45` R-03, AC-02, and D-1 single-store immutability guarantees).

### Step R6

- Checked: decomposition and splitting boundaries for `95dor-gud91` within Set `runneroq`.
- No split recommended: `95dor-gud91` is Order 03 of Set `runneroq`; event registration, replay, writer refusal, pre-commit hook refusal, history formatting, and the thin `open_questions.py` library share one terminal-status and event-schema contract and belong together.

### Step R7

- Checked: cross-plan alignment with orchestrator `79xuv-toz41`, hardened prerequisite `26mew-ziv99`, and downstream children `93gim-xeb44` (SQLite table), `15dat-bor18` (`aw oq`), `20zur-yer96` (gates), `38mas-yip75` (preflight), and `84qum-vin29` (migration).
- Added `overrides`, `migration_import`, `project_context`, `defer_question(..., resolution_source=None)`, and `load_question_record` to `open_questions.py` (`PR-004`), and verified `State.open_questions` compact fields supply `active_seq` and `payload_digest` for `93gim-xeb44` and `20zur-yer96`.

### Step S5

- Checked: `OQ-01` (`Status: resolved`, `Blocking: no`, verified against `agent_workflows/research_contract.py::STATUSES`), `OQ-02` (`Status: resolved`, `Blocking: no`, verified against `agent_workflows/hooks/meta_log_append_gate.py::_terminal_statuses` and spec `95cah-bic45` R-03), findings `PR-001`..`PR-005`, and `askme.md` three-way sort.
- No blocking open questions require human input: all 5 findings have Low Remediation Risk and were fixed in place from repository and spec `95cah-bic45` evidence, with reversible reviewer choices recorded in `### Decisions` (`D-1`..`D-3`).

### Pass 2

- Re-read revised `95dor-gud91` in full after applying all edits (`PR-001`..`PR-005`). Confirmed Check P Section 6.1 structural preservation (front matter, H2 headings and order, `E-01`..`E-05` and `V-01`..`V-05` IDs, checkbox states, `Execution state` and `Result` values, field names, and `OQ-01`/`OQ-02` `Blocking:`/`Status:` unchanged), no `scope_paths` or `item_dependencies` changes, `aw ipd lint --phase author --agent` clean (exit 0), and `aw ipd lint --phase review-finalize --agent` clean (exit 0). No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | Writer-Side Safety & Leak Sanitizer (Checks R1/R3/R4) | `95dor-gud91` `E-03` (40), Step 0 (66); `agent_workflows/artifact_meta.py::_check_string_safety`:812-830; `agent_workflows/attention_contract.py::refuse_unsafe_descriptive`:679-696,780-788; `agent_workflows/artifact_meta.py::_check_leak_sanitizer`:874-886,1145-1154; `95cah-bic45` R-02 (114), R-03 (137) | Step 0 cited a non-existent `attestation.refuse_unsafe_descriptive` (real symbol: `attention_contract.refuse_unsafe_descriptive`). Calling `_check_string_safety(..., prose=True)` directly rejects every `\n` and `\t`, breaking multiline `subject_and_purpose`/`answer` and migrated Markdown OQs permitted by `95cah-bic45` R-02; and E-03 omitted `_check_leak_sanitizer` required by `95cah-bic45` R-03 to block secrets and local usernames/hostnames. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, Step 0, `## Findings`, and `V-03` to check `oq_*` text fields in `validate_new_events` with `question_schema.has_disallowed_control_chars` (permitting `\n`/`\t`), Trojan Source bidi rejection (`U+202A..U+202E`, `U+2066..U+2069`), `_check_no_absolute_paths_in_text`, `_check_leak_sanitizer(..., include_warn=not migration_import)`, and `_validate_path_value` on `carrier_evidence` (recommendation strength: very strong). |
| PR-002 | BLOCKER | IN-SCOPE | Pre-Commit Gate Contradiction & Signature (Checks R1/R4/R7) | `95dor-gud91` `E-04` (49), `OQ-02` (140-145); `agent_workflows/hooks/meta_log_append_gate.py::_terminal_append_refusal`:74-127,158; `agent_workflows/hooks/meta_log_append_gate.py::_terminal_statuses`:65-71 | E-04 line 49 stated "For specs, backlog items, and research records the same OQ-30 rule set now applies", directly contradicting `OQ-02` line 145 ("Only the `oq_*` refusal is added for those three types. The non-`oq_*` OQ-30 rules stay plan-only"); `_terminal_append_refusal` currently takes no `record_type` parameter; and `oq_revise` terminal refusal even with the migration override was not explicit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reconciled `E-04` with `OQ-02` (full OQ-30 rules for `ipd`; `oq_*`-only terminal refusal for `spec`, `backlog`, and `research`), added `record_type="ipd"` to `_terminal_append_refusal` (passed `staged.state.type` by `terminal_log_refusals`), explicitly refused `oq_revise` on terminal artifacts even with `allow-terminal-oq-migration`, and added tests in `V-03` and `V-04` (recommendation strength: very strong). |
| PR-003 | HIGH | UNDER-SCOPE | Event Validation, Replay & Cache Back-Compat (Checks R1/R4/R7) | `agent_workflows/artifact_meta.py::validate_event`:659-713; `agent_workflows/artifact_meta.py::State`:1369-1396; `agent_workflows/artifact_meta.py::_read_log_state_at`:7697-7699; `95dor-gud91` `E-01` (23-25), `E-02` (30-32) | `validate_event` does not generically enforce `OP_PAYLOAD_SCHEMAS` required/type tuples, so per-op checks are needed (including `bool`-not-`int` for `previous_seq`, `qid == question["qid"]`, `oq_resolve` requiring `status == "resolved"`, `oq_defer` requiring `status == "deferred"` and validating carrier fields); `replay` must check `question["artifact_id"] == id6` and reject `oq_defer` on already-`deferred` questions; and `State.open_questions` needs `default_factory=dict` so cached `rev_log_states` rows deserialize cleanly via `State(**s_dict)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit per-op validation rules in `E-01`, `artifact_id == id6`, `resolution_seq`, already-`deferred` refusal, and `default_factory=dict` cache back-compat in `E-02`, and pinned them in `V-01` and `V-02` (recommendation strength: very strong). |
| PR-004 | HIGH | UNDER-SCOPE | `open_questions.py` Cross-Plan Library API (Checks R2/R4/R7) | `95dor-gud91` `E-05` (58); `84qum-vin29` `E-02` (31-32); `20zur-yer96` `E-01` (24); `15dat-bor18` `E-02` (36); `38mas-yip75` `E-01` (24) | `open_questions.py` writers lacked `overrides`, `migration_import`, `project_context`, and `defer_question(..., resolution_source=None)` needed by `84qum-vin29` and `38mas-yip75`; lacked `load_question_record` (or equivalent resolution/deferral access) needed by `20zur-yer96`; and declared an unused `commit=False` parameter (callers commit via `git_commit_helper.offer_commit`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05` and `V-05` with exact `open_questions.py` signatures (`overrides`, `migration_import`, `project_context`, `defer_question(..., resolution_source=None)`, `load_question`, `load_question_record`, `next_qid`) and removed the unused `commit=False` flag (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Technical Writing, Citations & Diagram Sync (Check P) | `95dor-gud91` lines 12, 20-59, 64-70, 83-98, 108-113, 138-145, 177; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 12(d)-(e) | Unexpanded acronyms on first use (`JSONL`, `OQ`, `IPD`, `CLI`, `QID`), bare sibling IDs without role context, unqualified code citations, and sequence diagram missing `validate_new_events` leak scan and non-plan OQ-30 scoping. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms and grounded sibling IDs on first use, qualified code anchors as `path::Symbol`, and updated the Mermaid sequence diagram to match normative text (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `validate_new_events` check string safety on `oq_*` text fields given that `_check_string_safety` rejects `\n` and `\t`? | Use `question_schema.has_disallowed_control_chars` (permitting `\n` and `\t` per `95cah-bic45` R-02) plus Trojan Source bidi rejection (`U+202A..U+202E`, `U+2066..U+2069`), `_check_no_absolute_paths_in_text`, and `_check_leak_sanitizer(..., include_warn=not migration_import)` inside `validate_new_events`. | Call `_check_string_safety` directly (breaks multiline questions/answers and legacy Markdown migration) or weaken `_check_string_safety` globally for single-line metadata fields (violates `attention_contract` Section 8.8). | Spec `95cah-bic45` R-02 (114) and R-03 (137); `agent_workflows/attention_contract.py:675-696,780-788`; `agent_workflows/artifact_meta.py:1140-1154`. | yes |
| D-2 | Should `E-04` apply the full OQ-30 plan rule set to terminal specs/backlog/research, or only the `oq_*` terminal refusal as `OQ-02` states? | Follow `OQ-02`: keep full OQ-30 rules for `record_type == "ipd"` and enforce `oq_*`-only terminal refusal for `spec`, `backlog`, and `research` via `_terminal_append_refusal(..., record_type=...)`. | Apply full OQ-30 rules to all four types (contradicts `OQ-02` and DECISION `28wum-fon85-D3` and risks breaking existing non-plan metadata workflows). | `95dor-gud91` `OQ-02`; spec `95cah-bic45` R-03 (138); `agent_workflows/hooks/meta_log_append_gate.py:65-71`. | yes |
| D-3 | Should `open_questions.py` writers expose a `commit=False` flag or leave git committing to callers? | Omit `commit=False` from `open_questions.py` writers and let CLI/runner callers handle path-scoped commits via `git_commit_helper.offer_commit`, while adding `overrides`, `migration_import`, and `project_context` for downstream callers. | Keep an unused `commit=False` parameter in `open_questions.py` (dead API; `15dat-bor18`, `38mas-yip75`, and `84qum-vin29` all call `git_commit_helper.offer_commit` directly). | `15dat-bor18` E-02 (36); `38mas-yip75` E-03 (43); `84qum-vin29` E-03 (42); `GUIDING_PRINCIPLES.md` P6 (KISS). | yes |

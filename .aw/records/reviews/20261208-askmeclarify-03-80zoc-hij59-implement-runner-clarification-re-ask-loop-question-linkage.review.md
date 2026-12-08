---
subject: 80zoc-hij59
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80zoc-hij59.jsonl; use `aw show 80zoc-hij59`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 80zoc-hij59

## Subject-Path

.aw/records/plans/pending/20261208-askmeclarify-03-80zoc-hij59-implement-runner-clarification-re-ask-loop-question-linkage.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `complex` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 2 non-blocking `IPD-C802` info advisories on scaffolded line 158 boilerplate). All cited records (`14maq-vav20`, `95cah-bic45`, Set `askmeclarify` orchestrator `16dij-gug91` and siblings `11raf-mek32`, `82wat-baz56`, `80pih-beh89`), production modules (`agent_workflows/question_schema.py`, `agent_workflows/question_inbox.py`, `agent_workflows/question_render.py`, `agent_workflows/runner_shared.py`, `agent_workflows/run_cli.py`, `agent_workflows/set_records.py`), `GUIDING_PRINCIPLES.md`, and test suites (`tests/test_question_carrier.py`, `tests/test_question_resume.py`, `tests/test_question_inbox.py`, `tests/test_question_render.py`, `tests/test_question_drain.py`, `tests/test_runs_answer.py`) were verified directly from repository files. Five findings (`PR-001` through `PR-005`) were identified, all with `Low` overall Remediation Risk, and fixed in place across the plan. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-02`, `V-02`, `OQ-01` | Said `questions_schema_literal` documents optional `clarifies_question_id` without specifying `"clarifies_question_id": null` | Specifies `"clarifies_question_id": null` in `questions_schema_literal` (preserving JSON-example validation in `tests/test_question_carrier.py`) while carrying prose guidance in `build_answer_notice` | Check R4 Anti-regression (`PR-001`) |
| `E-01`, `E-03`, `V-01`, `V-03` | Did not specify preserving `clean["clarifies_question_id"]` in `scope="worker"`, path-traversal-safe `resolve_question_path`/`resolve_answer_path` in `resolve_question_thread`, post-processing `write_projection` without touching `set_records.py`, or stripping unresolved/self-linked `clarifies_question_id` at park time | Makes all four invariants explicit across `E-01`, `E-03`, `V-01`, and `V-03` | Check R4 Correctness & R3 Security (`PR-002`) |
| `E-04`, `V-04` | Allowed `├─ Earlier exchange ─┤` "above `Subject and purpose:` or immediately after artifact context, before `Evidence`" | Pins `├─ Earlier exchange ─┤` immediately after `Subject and purpose:` and before `├─ Evidence ─┤` so `Subject and purpose:` stays in the top section | Check R4 UI/UX & Correctness (`PR-003`) |
| `## Approval and execution gate` | Unconditionally instructed `aw ipd begin` and `aw ipd finalize`, used legacy `Scope-Paths`, and omitted prerequisite/OQ preconditions, `--scope-reason`/`--scope-ack` fence, hard-MUST verbatim output rule, never-push, and no-manual-`git mv` | States preconditions, isolation, `scope_paths` fence (`--scope-reason`/`--scope-ack`, no STOP-on-scope), hard-MUST verbatim output honesty rule, path-scoped `aw commit` + never-push, and unconditional finalize with conditional runner/executor ownership | Check R2 Executability & S7 Execution contract (`PR-004`) |
| `## Goal`, `E-03`, `## Project conventions discovered`, `OQ-01`, `V-03` | Long 85-word sentence in `## Goal`; unqualified `test_re_park_on_subsequent_question_e04`; binding test-name phrasing in `V-03` | Split `## Goal` into crisp sentences per technical-writing requirement 2, qualified `TestQuestionResume.test_re_park_on_subsequent_question_e04`, and rephrased `V-03` behaviorally | Check P Proofreading & R1 References (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/80zoc-hij59.jsonl` (`plan_role: child`, `order: 3`, `set: askmeclarify`, `from_backlog: 14maq-vav20`, `blocks_release: next`, `item_dependencies: executed:11raf-mek32, executed:82wat-baz56`, 7 `scope_paths` entries covering 5 production modules and 6 test suites), plan file (5 `E-*` items across 5 task groups, 5 `V-*` items, 1 resolved non-blocking `OQ-01`).

1. Yes - adds optional `clarifies_question_id` to `aw.question/v2` (`question_schema.py`, `question_inbox.py`), updates `build_answer_notice` / `render_nogo_answer_prompt` / `questions_schema_literal`, adds `prior_exchanges` to `render_question_box`, `answers.md`, `open-questions.md`, and `aw runs answer --json`/`--agent`, and adds `question-clarification-reasked` events.
2. No - does not touch leak sanitization, commit/lock helpers, worktree isolation enforcement, merges to `main`, or sandbox profiles.
3. Yes - cross-cutting 5-item plan across 5 task groups spanning 5 production modules (`question_schema.py`, `question_inbox.py`, `question_render.py`, `runner_shared.py`, `run_cli.py`) and 6 test suites (11 concrete files).
4. Yes - `scope_paths` in `.aw/records/meta/80zoc-hij59.jsonl` covers all 11 files.
5. Yes - dropping `clarifies_question_id` in `scope="worker"` validation would silently break explicit linkage; putting prose in `questions_schema_literal`'s `clarifies_question_id` would break `tests/test_question_carrier.py`; raw path joining in `resolve_question_thread` would create a path-traversal hazard; and blindly linking unrelated follow-up questions would break `TestQuestionResume.test_re_park_on_subsequent_question_e04`.

Tier: `complex`.

### Step R1

- Checked: Backlog `14maq-vav20` (R4.1-R4.5, Acceptance evidence items 4 and 5, Scope limits), implemented spec `95cah-bic45` (R-02, R-05, Section 8), Set `askmeclarify` orchestrator `16dij-gug91` and siblings `11raf-mek32` (reviewed), `82wat-baz56` (reviewed), and `80pih-beh89`, `agent_workflows/question_schema.py` (`RUN_ENVELOPE_KEYS` L93, `validate_question_v2` L270-705, `normalize_v1_question` L855-995), `agent_workflows/question_inbox.py` (`_V2_CONTENT_KEYS` L769, `read_question_v2` L789, `write_question` L807-1003, `write_projection` L1612-1713, `write_answers_file` L2251-2474), `agent_workflows/set_records.py` (`render_open_questions` L105-133), `agent_workflows/question_render.py` (`render_question_box` L284-441), `agent_workflows/runner_shared.py` (`build_answer_notice` L7711-7770, `DEFAULT_QUESTION_ROUNDS` L21487, `drain_parked_questions` L31743-32013, `questions_schema_literal` L32769-32802, `render_nogo_answer_prompt` L38287-38322, `execute_item_core` `is_answer_resume`/`consumed_answers` L52273-53764, execute park L54624, review park L56406), `agent_workflows/run_cli.py` (`_run_questions` L261-316, `_run_answer` L565-826), `tests/test_question_carrier.py` (L710-733), and `tests/test_question_resume.py` (`TestQuestionResume.test_re_park_on_subsequent_question_e04` L1219-1345). Caught `questions_schema_literal` JSON test trap (`PR-001`), `set_records.py` boundary and `scope="worker"` key drop (`PR-002`), and missing class qualification (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (all 11 concrete files covered by the 7 declared entries; `set_records.py` stays untouched), `item_dependencies` (`executed:11raf-mek32, executed:82wat-baz56`, matching orchestrator `16dij-gug91` Order 03), concrete verifiable evidence in `V-01`..`V-05` with no hardcoded live-artifact or test counts, runtime-demonstration reachability (all `V-*` items demand pytest/`mypy` output reachable by construction from `E-01`..`E-05`), `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and execution contract in `## Approval and execution gate` (fixed under `PR-004`).

### Step R3

- Checked: Path-traversal containment in `resolve_question_thread` (must resolve every `questions/<prior_qid>.json` and `answers/<prior_qid>.json` through `resolve_question_path`/`resolve_answer_path` with visited-set cycle guard and depth cap 20, `PR-002`), `clarifies_question_id` regex/control-char/length validation (`<= 120` chars, `RUN_QID_RE | WORKER_QID_RE`) and stripping unresolved/hallucinated IDs at park time (`PR-002`), injection safety in `write_answers_file` (`_clean_worker_text_for_answers_file` + `> ` prefix on `Earlier exchange` lines) and `render_question_box` (ANSI stripping + control-char sanitization), and preservation of `actor == "human"` and `--question-rounds` bounds without forcing decisions.

### Step R4

- Checked: `scope="worker"` preservation of `clean["clarifies_question_id"]` (`PR-002`), `"clarifies_question_id": null` in `questions_schema_literal` keeping `tests/test_question_carrier.py` green (`PR-001`), `consumed_answers`-first resolution in `_resolve_clarifies_question_id` for multi-round accuracy and non-mutation of `gq` (`PR-002`), `├─ Earlier exchange ─┤` placement after `Subject and purpose:` and before `├─ Evidence ─┤` (`PR-003`), `execute_item_core` scope availability of `consumed_answers` and `is_answer_resume` at both execute (L54624) and review (L56406) park sites, P16 behavioral tests across OpenCode and Antigravity (`E-05`), right-sizing (5 focused `E-*` items), and truthful `## Spec / documentation sync`.

### Step R5

- Checked: Eight reviewer viewpoints (`00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. **QA / QC**: Caught `questions_schema_literal` JSON validation breakage (`PR-001`), `scope="worker"` dropping `clarifies_question_id` (`PR-002`), `set_records.py` out-of-scope boundary (`PR-002`), and unresolved/self-linked `clarifies_question_id` persistence (`PR-002`).
  2. **Testing & regression**: Verified `TestPromptContents.test_review_prompt_contains_carrier_when_isolated` and `TestQuestionResume.test_re_park_on_subsequent_question_e04` stay green, plus parameterized OpenCode/Antigravity E2E clarification and `--question-rounds` exhaustion tests.
  3. **UI / UX**: Fixed `├─ Earlier exchange ─┤` placement after `Subject and purpose:` and before `├─ Evidence ─┤` so the rewritten question stays under the top header rather than visually buried inside `Earlier exchange` (`PR-003`).
  4. **Architect**: Confirmed reusing existing `build_answer_notice`, `DEFAULT_QUESTION_ROUNDS`, `drain_parked_questions`, `write_answers_file`, `write_projection`, and `render_question_box` additively without altering `set_records.py` or breaking existing `--json`/`--agent` keys.
  5. **Software engineer**: Verified `is_answer_resume` and `consumed_answers` remain in scope at both execute (L54624) and review (L56406) park sites in `execute_item_core`, and specified copying `gq` before writing.
  6. **Power user**: Confirmed `aw runs answer --json`/`--agent`, `aw runs questions` (`open-questions.md`), and offline `answers.md` all expose `clarifies_question_id` and chronological `prior_exchanges`.
  7. **Novice**: Confirmed clarification examples (`"I do not understand"`, `"what does X mean?"`, `"/askme that again"`) and chronological `Earlier exchange` history make multi-round clarification transparent.
  8. **Stakeholder**: Delivers `14maq-vav20` R4.1 through R4.5 and acceptance items 4 and 5 across both OpenCode and Antigravity without relaxing `--question-rounds` or `actor == "human"`.

### Step R6

- Checked: Evaluated decomposition across the 5 `E-*` items, 5 task groups, and 5 production modules + 6 test suites. `80zoc-hij59` is already Order 03 of Set `askmeclarify` (orchestrator `16dij-gug91`), delivering one tightly coupled vertical slice (`14maq-vav20` R4 clarification loop) at the 5-E-item right-sizing target; splitting schema/linkage from park wiring, rendering, and E2E verification would scatter one feature across artificial child plans editing the same 5 modules.
- Split-Recommended: no

### Step R7

- Checked: Cross-plan consistency across Set `askmeclarify` (orchestrator `16dij-gug91`, Order 01 `11raf-mek32`, Order 02 `82wat-baz56`, Order 03 `80zoc-hij59`, Order 04 `80pih-beh89`). Orchestrator `16dij-gug91` lists `80zoc-hij59` at Order 03 depending on `01, 02`, matching `item_dependencies: executed:11raf-mek32, executed:82wat-baz56`. Extends `82wat-baz56`'s `render_question_box` (`artifact_contexts`) and `write_answers_file` (`Summary`) additively with `prior_exchanges` / `Earlier exchange` and supplies the clarification loop verified live by `80pih-beh89`.

### Step S5

- Checked: Pre-existing resolved non-blocking `OQ-01` (explicit `clarifies_question_id` plus same-local-`qid` auto-link on answer-resumed turns, preserving unlinked distinct subsequent questions), two reversible technical choices settled from repository evidence (`D-1`..`D-2`), and all five findings (`PR-001`..`PR-005`, all `Low` overall Remediation Risk and fixed in place). Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness & Anti-regression | `tests/test_question_carrier.py:713-731` (`TestPromptContents.test_review_prompt_contains_carrier_when_isolated`), `agent_workflows/runner_shared.py:32769-32802` (`questions_schema_literal`), plan `E-02` (`L39`) | `E-02` said `questions_schema_literal` documents optional `clarifies_question_id` without specifying `"clarifies_question_id": null`; putting a prose description string into `questions_schema_literal` would fail `RUN_QID_RE`/`WORKER_QID_RE` validation when `test_review_prompt_contains_carrier_when_isolated` parses and validates the embedded JSON example. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `OQ-01`, and `V-02` to put `"clarifies_question_id": null` in `questions_schema_literal` while documenting usage in `build_answer_notice` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness / R3 Security | `agent_workflows/question_schema.py:697-705` (`validate_question_v2`), `agent_workflows/question_inbox.py:756-786,1612-1690` (`_READ_QUESTION_V2_ENVELOPE_KEYS`, `write_projection`), `agent_workflows/set_records.py:105-133` (`render_open_questions`), `agent_workflows/runner_shared.py:54624,56406`, plan `E-01` (`L23-26`), `E-03` (`L47-51`) | Four linkage edge cases were unspecified: (1) `validate_question_v2` drops unknown keys in `scope="worker"`, so `clean["clarifies_question_id"]` must be written for both `worker` and `run` scopes (and preserved by `normalize_v1_question` and `_READ_QUESTION_V2_ENVELOPE_KEYS`); (2) `resolve_question_thread` must use `resolve_question_path`/`resolve_answer_path` for path-traversal safety; (3) `write_projection` must post-process `set_records.render_open_questions` output without editing out-of-scope `set_records.py`; and (4) park-time resolution must copy `gq`, prefer `consumed_answers` before `run_dir/questions/`, prevent self-links, and strip unresolved `clarifies_question_id`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made all four constraints explicit in `E-01`, `E-03`, `V-01`, and `V-03` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4 UI/UX & Correctness | `agent_workflows/question_render.py:338-375` (`render_question_box`), plan `E-04` (`L60`), `V-04` (`L173`) | `E-04` permitted placing `├─ Earlier exchange ─┤` above `Subject and purpose:`; because `Subject and purpose:` has no section divider of its own, placing `Earlier exchange` above it would visually place the rewritten question under the `Earlier exchange` heading. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Pinned `├─ Earlier exchange ─┤` immediately after `Subject and purpose:` and before `├─ Evidence ─┤` in `E-04` and `V-04` (recommendation strength: strong). |
| PR-004 | MEDIUM | UNDER-SCOPE | R2 Executability / S7 Execution contract | `.aw/records/plans/pending/20261208-askmeclarify-03-80zoc-hij59-implement-runner-clarification-re-ask-loop-question-linkage.ipd.md:186` (`## Approval and execution gate`) | Gate unconditionally instructed `aw ipd begin 80zoc-hij59` and `aw ipd finalize 80zoc-hij59 --apply` (violating conditional runner/executor ownership), used legacy `Scope-Paths`, and omitted prerequisite (`11raf-mek32`, `82wat-baz56`) and resolved-blocking-OQ preconditions, `--scope-reason`/`--scope-ack` fence, hard-MUST verbatim output rule, never-push, and no-manual-`git mv`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate paragraph with the full execution contract (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Check P Proofreading / R1 References | Plan `## Goal` (`L12`), `E-03` (`L50`), `## Project conventions discovered` (`L86`), `OQ-01` (`L154`), `V-03` (`L169`), `tests/test_question_resume.py:346,1219` | `tests/test_question_resume.py::test_re_park_on_subsequent_question_e04` omitted enclosing class `TestQuestionResume`, `## Goal` contained an 85-word second sentence, and `V-03` used a test method name as a bar rather than behavioral phrasing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into crisp sentences, qualified `TestQuestionResume.test_re_park_on_subsequent_question_e04`, and rephrased `V-03` behaviorally (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `write_projection` render `clarifies_question_id` and `Earlier exchange` in `open-questions.md`? | Post-process `set_records.render_open_questions` output inside `agent_workflows/question_inbox.py::write_projection` to append `- Clarifies:` and sanitized `- Earlier exchange:` lines under each matching `## <qid>` block. | Modifying `agent_workflows/set_records.py::render_open_questions` (outside `80zoc-hij59`'s declared `scope_paths` and shared by non-inbox Set projections). | `agent_workflows/question_inbox.py:1612-1690`, `agent_workflows/set_records.py:105-133`, `.aw/records/meta/80zoc-hij59.jsonl` (`scope_paths`). | yes |
| D-2 | Where inside `render_question_box` should `├─ Earlier exchange ─┤` appear? | Immediately after `Subject and purpose:` and before `├─ Evidence ─┤`. | Above `Subject and purpose:` (leaves `Subject and purpose:` visually under the `Earlier exchange` divider because `Subject and purpose:` has no divider of its own). | `agent_workflows/question_render.py:338-375`, spec `95cah-bic45` R-05. | yes |

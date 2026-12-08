---
subject: 82wat-baz56
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/82wat-baz56.jsonl; use `aw show 82wat-baz56`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 82wat-baz56

## Subject-Path

.aw/records/plans/pending/20261208-askmeclarify-02-82wat-baz56-display-full-naive-user-artifact-context-free-text-guidance.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `complex` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 2 non-blocking `IPD-C802` info advisories on scaffolded line 145 boilerplate). All cited records (`14maq-vav20`, `95cah-bic45`, Set `askmeclarify` orchestrator `16dij-gug91` and siblings `11raf-mek32` and `80zoc-hij59`), production modules (`agent_workflows/question_inbox.py`, `agent_workflows/question_render.py`, `agent_workflows/runner_shared.py`, `agent_workflows/run_cli.py`, `agent_workflows/artifact_meta.py`), `GUIDING_PRINCIPLES.md`, and test suites (`tests/test_question_render.py`, `tests/test_question_inbox.py`, `tests/test_question_drain.py`, `tests/test_question_preflight.py`, `tests/test_runs_answer.py`) were verified directly from repository files. Four findings (`PR-001` through `PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place across the plan. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-02`, `V-02` | Specified `Affects <K> artifacts:` for multi-artifact boxes, omitted `affects` deduplication, and omitted optional `artifact_contexts` on `prompt_for_free_text` and optional `state`/`repo` on `format_question_group_for_terminal` | Uses `Affects <K> items:` (matching spec `95cah-bic45` R-05 and `tests/test_question_preflight.py`), specifies `artifact_contexts` superseding `affects` without duplication, and adds optional `artifact_contexts` / `state`/`repo` parameters | Check R4 Correctness & R1 References (`PR-001`) |
| `E-03`, `V-03` | Omitted bounded re-prompt attempt cap, iteration-0 `time.monotonic()` call preservation, Enter-to-skip/EOF break, removal of legacy `"0"` -> Option 1 alias, empty-after-cleaning guard, and `group_open_questions` lookup in `ingest_answers_file` | Specifies bounded loop, attempt-0 `time.monotonic()` preservation, Enter-to-skip/EOF break, strict `1..len(options)` removing `"0"` alias, empty-after-cleaning guard, and upfront `groups_by_id` lookup in `ingest_answers_file` | Check R4 Correctness & Anti-regression (`PR-002`) |
| `## Approval and execution gate`, `## Project conventions discovered`, `## Scope check` | Unconditionally instructed `aw ipd begin` and `aw ipd finalize`, used legacy `Scope-Paths`, and omitted prerequisite/OQ preconditions, `--scope-reason`/`--scope-ack` fence, hard-MUST verbatim output rule, never-push, and no-manual-`git mv` | States preconditions, isolation, `scope_paths` fence (`--scope-reason`/`--scope-ack`, no STOP-on-scope), hard-MUST verbatim output honesty rule, path-scoped `aw commit` + never-push, and unconditional finalize with conditional runner/executor ownership; normalized `scope_paths` | Check R2 Executability & S7 Execution contract (`PR-003`) |
| `## Goal`, `E-01`, `E-04`, `V-01`, `V-04` | Long multi-clause sentences in `## Goal` and `E-01`; `_extract_artifact_summary` omitted skipping front matter/HTML comments/`> ` notes; `format_artifact_type_label` omitted case-insensitivity; `E-04` claimed identical `answers.md` across hosts without noting host `resume_command` | Split long sentences per technical-writing requirement 2, specified front-matter/comment/blockquote skipping and case-insensitive type mapping, added P16 table-driven test note, and clarified host `resume_command` exception in `answers.md` symmetry | Check P Proofreading & Check R4 Engineering (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/82wat-baz56.jsonl` (`plan_role: child`, `order: 2`, `set: askmeclarify`, `from_backlog: 14maq-vav20`, `blocks_release: next`, `item_dependencies: executed:11raf-mek32`, 6 `scope_paths` entries covering 4 production modules and 5 test modules), plan file (5 `E-*` items across 4 task groups, 5 `V-*` items, 1 resolved non-blocking `OQ-01`).

1. Yes - changes `question_inbox.ArtifactContext`, `question_render.render_question_box` / `render_answer_hint`, `<run_dir>/answers.md` rendering and `ingest_answers_file`, `aw runs answer`, and `runner_shared.drain_parked_questions` / preflight display relied on by downstream Set `askmeclarify` children (`80zoc-hij59`, `80pih-beh89`).
2. No - does not touch leak sanitization, commit/lock helpers, worktree isolation enforcement, merges to `main`, or sandbox profiles.
3. Yes - cross-cutting 5-item plan across 4 task groups spanning 4 production modules (`question_inbox.py`, `question_render.py`, `runner_shared.py`, `run_cli.py`) and 5 test suites (`tests/test_question_render.py`, `tests/test_question_inbox.py`, `tests/test_question_drain.py`, `tests/test_question_preflight.py`, `tests/test_runs_answer.py`; 9 concrete files).
4. Yes - `scope_paths` in `.aw/records/meta/82wat-baz56.jsonl` covers all 9 files.
5. Yes - an extra `time.monotonic()` call or unbounded re-prompt loop in `drain_parked_questions` would break timeout tests or hang on EOF; changing `Affects <K> items:` to `Affects <K> artifacts:` would break spec `95cah-bic45` R-05 and `tests/test_question_preflight.py`; and failing to guard empty cleaned free text could trigger `write_answer` rejections.

Tier: `complex`.

### Step R1

- Checked: Backlog `14maq-vav20` (R1.5, R2.1-R2.4, R3.1, R3.3, R3.4, Acceptance evidence items 2, 3, 5, Scope limits), implemented spec `95cah-bic45` (R-02, R-05, AC-04), Set `askmeclarify` orchestrator `16dij-gug91` and siblings `11raf-mek32` (reviewed) and `80zoc-hij59`, `agent_workflows/question_render.py` (L1-477: `render_question_box` L284, `render_answer_hint` L444), `agent_workflows/question_inbox.py` (`ArtifactContext` L239, `resolve_group_artifact_context` L343-484, `format_group_affects` L487, `format_question_group_for_terminal` L650, `write_answer` L1153-1280, `write_answers_file` L2251-2474, `ingest_answers_file` L2477-2536), `agent_workflows/runner_shared.py` (`build_answer_notice` L7711-7770, `prompt_for_free_text` L23920-24020, `drain_parked_questions` L31743-32013, preflight loop L45855-45965), `agent_workflows/run_cli.py` (`_run_answer` L600-826), `agent_workflows/artifact_meta.py` (`State.short_description` L1728), `tests/test_question_render.py`, `tests/test_question_inbox.py` (L1770-1834), `tests/test_question_drain.py` (L1600-1715), `tests/test_question_preflight.py` (L920, L1465-1515), and `tests/test_runs_answer.py` (L255, L1265). Caught `Affects <K> items:` vs `artifacts:` conflict (`PR-001`) and `prompt_for_free_text` / `ingest_answers_file` API gaps (`PR-001`, `PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (all 9 concrete files covered by the 6 declared entries), `item_dependencies` (`executed:11raf-mek32`, matching orchestrator `16dij-gug91` Order 02), concrete verifiable evidence in `V-01`..`V-05` with no hardcoded live-artifact or test counts, runtime-demonstration reachability (all `V-*` items demand pytest/`mypy` output reachable by construction from `E-01`..`E-05`), `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and execution contract in `## Approval and execution gate` (fixed unconditional `aw ipd begin`/`finalize` and missing contract clauses under `PR-003`).

### Step R3

- Checked: Untrusted metadata and human input handling across `question_render.py`, `question_inbox.py`, `runner_shared.py`, and `run_cli.py`. Confirmed all interpolated artifact metadata (`title`, `rel_path`, `summary`, `artifact_type`) is ANSI-stripped and control-character sanitized (`_sanitize_single_line` / `_clean_single_line_for_answers_file`), `answers.md` preserves `> ` quoting on worker text and `<!-- aw:group ... -->` routing safety, free-text replies strip disallowed control characters and respect `MAX_ANSWER_LENGTH` (4000) before `write_group_answer`, and `actor == "human"` enforcement in `question_inbox.write_answer` remains unchanged.

### Step R4

- Checked: Correctness of `artifact_contexts` superseding `affects` with `Affects <K> items:` (`PR-001`), optional `artifact_contexts` on `prompt_for_free_text` and `state`/`repo` on `format_question_group_for_terminal` (`PR-001`), attempt-0 `time.monotonic()` preservation, bounded re-prompt loop, EOF/skip break, strict 1-based range removing legacy `"0"` alias, empty-after-cleaning guard, and `groups_by_id` lookup in `ingest_answers_file` (`PR-002`), front-matter/comment/blockquote skipping in `_extract_artifact_summary` (`PR-004`), P16 behavioral/table-driven tests (`E-04`), right-sizing (5 focused `E-*` items), and truthful `## Spec / documentation sync`.

### Step R5

- Checked: Eight reviewer viewpoints (`00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. **QA / QC**: Caught `Affects <K> artifacts:` vs `Affects <K> items:` breaking `tests/test_question_preflight.py:1485`, extra `time.monotonic()` risk on `drain_parked_questions` timeout tests, legacy `"0"` alias, and empty-after-cleaning edge case (`PR-001`, `PR-002`).
  2. **Testing & regression**: Verified all 5 existing test suites asserting on `render_answer_hint` / `Type: ipd` are in `scope_paths`, added `0` and `99` out-of-range tests, and clarified host `resume_command` difference in `answers.md` symmetry tests (`PR-002`, `PR-004`).
  3. **UI / UX**: Confirmed single- and multi-artifact context displays title, plain type (`plan`/`spec`/`backlog item`), relative path, and one-sentence summary clearly without reprinting the full 25-line box on every out-of-range numeric typo.
  4. **Architect**: Confirmed reusing `artifact_meta.State.short_description`, `resolve_group_artifact_context`, `render_question_box`, and `render_answer_hint` cleanly across all runner surfaces with backward-compatible optional parameters.
  5. **Software engineer**: Caught missing `artifact_contexts` parameter on `prompt_for_free_text` (needed by preflight), missing `state`/`repo` on `format_question_group_for_terminal`, and missing `group_open_questions` lookup in `ingest_answers_file` (`PR-001`, `PR-002`).
  6. **Power user**: Confirmed `aw runs answer` (both list and interactive), offline `answers.md` 1-based integer choice mapping, and Enter-to-skip remain fast and ergonomic.
  7. **Novice**: Confirmed plain-language artifact type labels, one-sentence summaries (skipping YAML/HTML/`> ` boilerplate), and explicit free-text/question/more-context guidance eliminate bare `id6` and `[g-` labels.
  8. **Stakeholder**: Delivers `14maq-vav20` R1.5, R2, R3.1, R3.3, R3.4 and acceptance items 2 and 3 without redesigning `41den-soc33` borders/timeouts or breaking `95cah-bic45` R-05.

### Step R6

- Checked: Evaluated decomposition across the 5 `E-*` items, 4 task groups, and 4 production modules + 5 test modules. `82wat-baz56` is already a cohesive child plan (Order 02 of Set `askmeclarify`, orchestrator `16dij-gug91`) owning one tightly coupled display-and-input slice of `14maq-vav20` at the 5-E-item right-sizing target; splitting further would add merge friction across the same 4 files without independent user value.
- Split-Recommended: no

### Step R7

- Checked: Cross-plan consistency across Set `askmeclarify` (orchestrator `16dij-gug91`, Order 01 `11raf-mek32`, Order 02 `82wat-baz56`, Order 03 `80zoc-hij59`, Order 04 `80pih-beh89`). Orchestrator `16dij-gug91` lists `82wat-baz56` at Order 02 depending on `01`, matching `item_dependencies: executed:11raf-mek32`. `82wat-baz56` aligns with `11raf-mek32` (preserving legacy `allow_free_text=False` display/re-prompt handling for `scope="run"` groups) and provides the additive `artifact_contexts` and `Summary` foundation that `80zoc-hij59` extends with `prior_exchanges` / `Earlier exchange`.

### Step S5

- Checked: Pre-existing resolved non-blocking `OQ-01` (TTY re-prompt vs offline `answers.md` free-text storage, directly authorized by backlog `14maq-vav20` R3.4), two reversible technical choices settled from repository evidence (`D-1`..`D-2` below), and all four findings (`PR-001`..`PR-004`, all `Low` overall Remediation Risk and fixed in place). Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R1 References / R7 Cross-plan | Spec `95cah-bic45` R-05 (`L195`) & AC-04 (`L278`), `tests/test_question_preflight.py:1485`, `agent_workflows/runner_shared.py:23920-23983,45886-45900` (`prompt_for_free_text`), `agent_workflows/question_inbox.py:650-663` (`format_question_group_for_terminal`), plan `E-02` (`L34,L36`), `V-02` (`L152`) | `E-02` specified `Affects <K> artifacts:` (contradicting spec `95cah-bic45` R-05 `Affects <K> items:` and breaking `tests/test_question_preflight.py:1485`), did not state that non-empty `artifact_contexts` supersedes `affects` without duplication, and omitted optional `artifact_contexts` on `prompt_for_free_text` (needed by preflight) and optional keyword-only `state`/`repo` on `format_question_group_for_terminal`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `V-02` to use `Affects <K> items:`, specify `artifact_contexts` superseding `affects` without duplication, add optional `artifact_contexts` to `prompt_for_free_text` (passed by preflight), and add optional keyword-only `state`/`repo` to `format_question_group_for_terminal` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness & Anti-regression | `agent_workflows/runner_shared.py:31894-31987` (`drain_parked_questions`), `agent_workflows/run_cli.py:763-819` (`_run_answer`), `agent_workflows/question_inbox.py:1261-1273,2477-2536` (`write_answer`, `ingest_answers_file`), `tests/test_question_drain.py:1682-1704`, plan `E-03` (`L45-48`), `V-03` (`L156`) | `E-03` did not specify: (1) keeping attempt-0 `time.monotonic()` calls unchanged in `drain_parked_questions` plus a bounded re-prompt cap and Enter-to-skip/EOF break (otherwise `test_interactive_drain_honors_explicit_question_timeout_and_logs_event` or EOF breaks); (2) removing the legacy `"0"` -> Option 1 alias in `drain_parked_questions` and `_run_answer` so `0` is treated as out-of-range of `1..N`; (3) guarding empty-after-control-cleaning strings before `write_group_answer`; and (4) loading `group_open_questions` once in `ingest_answers_file` to resolve choice groups. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` and `V-03` with bounded re-prompting, attempt-0 `time.monotonic()` preservation, Enter-to-skip/EOF exit, strict `1..len(options)` removing `"0"` alias, empty-after-cleaning guards, and upfront `groups_by_id` lookup in `ingest_answers_file` (recommendation strength: very strong). |
| PR-003 | MEDIUM | UNDER-SCOPE | R2 Executability / S7 Execution contract | `.aw/records/plans/pending/20261208-askmeclarify-02-82wat-baz56-display-full-naive-user-artifact-context-free-text-guidance.ipd.md:72,122,173` (`## Approval and execution gate`) | Gate unconditionally instructed `aw ipd begin 82wat-baz56` and `aw ipd finalize 82wat-baz56 --apply` (violating conditional runner/executor ownership), used legacy `Scope-Paths`, and omitted prerequisite/OQ preconditions, `--scope-reason`/`--scope-ack` fence wording, hard-MUST verbatim output honesty, never-push, and no-manual-`git mv`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate paragraph with the full execution contract and normalized `scope_paths` across `## Project conventions discovered`, `## Scope check`, and the gate (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | Check P Proofreading / R4 Engineering | Plan `## Goal` (`L12`), `E-01` (`L24-26`), `E-04` (`L57-58`), `V-01`, `V-04`, `GUIDING_PRINCIPLES.md` P16 | `_extract_artifact_summary` did not exclude YAML front matter, HTML comments (`<!-- aw-managed: ... -->`), and `> ` blockquote standard notes; `format_artifact_type_label` omitted case-insensitivity; `E-04` claimed identical `answers.md` across OpenCode and Antigravity without noting host-specific `resume_command`; and `## Goal`/`E-01` had long multi-clause sentences. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `## Goal`, `E-01`, `E-04`, `V-01`, and `V-04` with boilerplate-skipping summary extraction, case-insensitive type mapping, P16 accumulate-pattern table tests, and accurate host-symmetry scope (`resume_command` differs by host) (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | What header label should `render_question_box` print for multi-artifact `artifact_contexts`? | Print `Affects <K> items:` followed by one indented bullet per affected artifact, superseding `affects` when `artifact_contexts` is non-empty. | Printing `Affects <K> artifacts:` (breaks spec `95cah-bic45` R-05 and `tests/test_question_preflight.py:1485`) or rendering both `affects` and `artifact_contexts` (duplicates the section). | Implemented spec `95cah-bic45` R-05 (`L195`) & AC-04 (`L278`), `tests/test_question_preflight.py:1485`. | yes |
| D-2 | Should interactive `drain_parked_questions` and `run_cli._run_answer` keep the legacy `"0"` -> Option 1 alias or treat `"0"` as out-of-range of `1..N`? | Remove the legacy `"0"` alias in both interactive loops and enforce strict `1 <= val_int <= len(options)` so `"0"` triggers the `1..N` out-of-range re-prompt. | Keeping `"0"` mapped to `options[0]` (silently accepts an out-of-range number under 1-based display `Option 1`, `Option 2`, contradicting `14maq-vav20` R3.4 and spec `95cah-bic45` R-02). | Spec `95cah-bic45` R-02 (`L124`), backlog `14maq-vav20` R3.4; verified zero existing interactive tests in `tests/test_question_drain.py`, `tests/test_question_preflight.py`, or `tests/test_runs_answer.py` feed `"0"` on stdin. | yes |

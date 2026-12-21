---
id: 80wip-kot49
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/80wip-kot49.jsonl; use `aw show 80wip-kot49`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Judge split coverage with an independent model and refuse retirement on any doubt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Before an automatic split retires a plan, ask an independent model, in a separate session-free turn, whether the replacement Set preserves everything the original plan required. Retire the original only on a clear "covered" answer that is still current. Every other outcome preserves the original and its links: an answer that quotes dropped obligations, an unusable answer, a judge that could not be reached, or evidence that no longer matches the original. This is the semantic half of backlog item `27nik-res48`. Sibling `60tay-niz17` adds the deterministic map and prerequisite checks that run first.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Judge prompt, reply classification, and evidence

- [x] E-01 Add the judge's pure parts to `agent_workflows/split_coverage.py` (created by `60tay-niz17`): the excerpt, the prompt, the reply classifier, and the evidence record.
  1. Add frozen dataclass `SplitJudgeExcerpt(text, original_part)` and `split_judge_excerpt(original_id6, original_text, orchestrator_text, child_texts_by_id6, *, open_questions=None) -> SplitJudgeExcerpt | None`. Build three labeled parts:
     - `ORIGINAL PLAN <id6>` (stored both inside `text` and separately as `original_part`): its `## Goal` prose via `ipd_lint.unattached_section_prose`, every `kind == "E"` leaf's full action block (including numbered sub-steps) via `ipd_lint.leaf_action_blocks`, and every `deferred` and `question` obligation from `original_obligations(original_text, open_questions=open_questions)` so metadata-log (`format: v2`) open questions reach the judge on the same inventory that `60tay-niz17` checks;
     - `SPLIT COVERAGE MAP`: the `## Split coverage` table rows from `orchestrator_text` via `parse_split_coverage_table`;
     - one `REPLACEMENT PLAN <child_id6>` part per child in `child_texts_by_id6` (preserving iteration order): its `## Goal` prose via `ipd_lint.unattached_section_prose` and every `kind == "E"` leaf's full action block via `ipd_lint.leaf_action_blocks`.
     Return `None` when the rendered `text` exceeds `SPLIT_JUDGE_EXCERPT_MAX_CHARS = 100_000` characters or exceeds `100_000` UTF-8 bytes. That bound keeps the rendered prompt safely under Linux's 131,072-byte `MAX_ARG_STRLEN` limit for a single argv element, even with multi-byte UTF-8 text and the prompt template.
  2. Add `SPLIT_JUDGE_PROMPT_TEMPLATE` and `render_split_judge_prompt(excerpt)` (accepting `str` or `SplitJudgeExcerpt`). The prompt asks one question: does the replacement Set, taken together, require every outcome, constraint, and deferral the original requires? It states that the map is the author's claim to be checked, not evidence, and that a narrower, weaker, or vaguer replacement counts as dropped. It is biased toward suspicion in the way `runner_shared.PROBE_PROMPT_TEMPLATE` is: doubt resolves to dropped. It requires the reply to begin with exactly one of `SPLIT: PRESERVES ORIGINAL` or `SPLIT: DROPS OBLIGATIONS`. After the drops sentinel, every further line must be `QUOTE: <text copied from the ORIGINAL PLAN part>`.
  3. Add `classify_split_judge_reply(reply, *, original_part, transport_ok=True) -> SplitJudgeAnswer(answer, quotes, discarded)`. Use the same strict rules as `runner_shared.classify_probe_reply`, with these four answers:
     - `covered`: first non-empty line is `SPLIT: PRESERVES ORIGINAL` with no further non-empty lines and no drops sentinel anywhere;
     - `uncovered`: first non-empty line is `SPLIT: DROPS OBLIGATIONS`, followed only by `QUOTE:` lines, at least one of which occurs in `original_part` after whitespace collapse (non-matching `QUOTE:` lines, including text copied only from a replacement plan or the prompt instructions, are discarded and counted in `discarded`);
     - `unknown`: any other delivered reply, including both sentinels anywhere, preserves with extra lines, drops with a non-`QUOTE:` line, or drops with no quote matching `original_part`;
     - `could-not-ask`: an empty reply or `transport_ok=False`.
  4. Add the frozen dataclass `SplitCoverageEvidence(answer, original_id6, original_digest, host, detail, quotes, mapping)`, `original_digest(text) -> str` (SHA-256 hex of the UTF-8 text), and `SplitCoverageEvidence.to_dict() -> dict[str, Any]` (converting `quotes` to `list[str]` and `mapping` to `list[list[str]]` for JSON state and events). Add `SplitCoverageEvidence.permits_retirement(current_original_text, *, expected_original_id6=None) -> tuple[bool, str]`. It returns `(True, "ok")` only when `answer == "covered"`, the digest equals `original_digest(current_original_text)`, and (when `expected_original_id6` is given) the normalized `original_id6` matches `expected_original_id6`. Otherwise it returns `(False, reason)` naming which condition failed.
  - Depends on: none
  - Expected outcome: `split_coverage` composes a bounded judge excerpt carrying `original_part` and metadata-log open questions, classifies every reply into one of four answers with quote grounding against `original_part`, and reports retirement as permitted only for current `covered` evidence bound to the target original plan.
  - Execution state: performed

### Task group 2: Runner judge turn and retirement gate

- [x] E-02 Add the judge turn to `agent_workflows/runner_shared.py` and run it in `_run_post_review_split` between `review_split.validate_split_set` and `review_split.apply_split_graph_and_retire`.
  1. Add `ask_split_coverage_judge(state, prompt, *, original_part, host, repo, runner=None) -> tuple[str, str, tuple[str, ...]]`, structured like `ask_orchestrator_probe`. When `host` is neither `oc` nor `agy`, return `could-not-ask` with detail `no session-free judge turn is defined for host <host>` and spawn nothing, because `probe_argv` builds argv only for those two hosts. Otherwise build argv with `probe_argv` and extract text with `probe_reply_text`. When `runner is None`, call `_assert_probe_spawn_is_permitted(argv)` and spawn with `stdin=subprocess.DEVNULL`, `AW_NONINTERACTIVE="1"`, `PWD`/`OLDPWD` stripped, and `PROBE_ASK_TIMEOUT_SECONDS`. Map `FileNotFoundError`, `subprocess.TimeoutExpired`, `OSError`, exit 127, and exit 124 to `could-not-ask`, and pass a delivered reply to `split_coverage.classify_split_judge_reply(reply, original_part=original_part, transport_ok=transport_ok)`. Include the discarded-quote count in `detail` when `classification.discarded > 0`, matching `ask_orchestrator_probe`.
  2. Add `judge_split_coverage(state, *, original_id6, original_text, orchestrator_text, child_texts_by_id6, mapping, host, repo, original_open_questions=None, runner=None, asker=None) -> split_coverage.SplitCoverageEvidence`. When `original_open_questions` is `None`, load live questions with `open_questions.unified_open_questions(Path(repo), None, original_text, artifact_id=original_id6)` so metadata-log (`v2`) questions reach the excerpt. Build the excerpt with `split_coverage.split_judge_excerpt(..., open_questions=oqs)`. When the excerpt is `None`, return `could-not-ask` with detail `split judge excerpt exceeds <N> characters/bytes`. Otherwise render `prompt = split_coverage.render_split_judge_prompt(excerpt.text)`, ask once via `asker` (or `ask_split_coverage_judge`), passing `original_part=excerpt.original_part`, and retry only `could-not-ask` up to `frozen_retry_budget(state)` extra attempts; a delivered `unknown` is not retried, matching `probe_orchestrator`. `asker` replaces `ask_split_coverage_judge` for tests.
  3. Add optional keyword `split_coverage_asker: Any = None` to `run_review_sequence` and `_run_post_review_split`, forwarding it as `asker=split_coverage_asker` to `judge_split_coverage` so scripted tests inject a judge double without spawning a model. In `_run_post_review_split`, guard `val.orchestrator_path is None` alongside `not val.valid or not val.orchestrator_id6`. After `val.valid`, decode `orig_text = orig_plan_bytes.decode("utf-8")`, read `orchestrator_text` from `val.orchestrator_path`, build `child_texts_by_id6 = {cid: cp.read_text(encoding="utf-8") for cid, cp in zip(val.child_id6s, val.child_paths)}`, and call `judge_split_coverage` with `host=_host_key_for_labels(host_labels)`, `repo=target_root`, `original_id6=orig_id6`, `original_text=orig_text`, `orchestrator_text=orchestrator_text`, `child_texts_by_id6=child_texts_by_id6`, `mapping=val.coverage_mapping`, and `asker=split_coverage_asker`. Record `evidence.to_dict()` as `attempt["review_split_coverage"]` and append a `review-split-coverage-judged` event carrying the standard envelope (`at`, `event`, `id6`, `attempt`) plus every field from `evidence.to_dict()` (including `mapping`). If `evidence.answer != "covered"`, call `_record_split_failure(f"split coverage judge answered {evidence.answer}: {evidence.detail}", new_plans=new_plan_paths, new_logs=new_meta_logs, errors=evidence.quotes, coverage_mapping=val.coverage_mapping)` and return. The original stays in `pending/` with its links, and the new plan files and logs are deleted. Unlike the orchestrator probe gate, this gate has no warn-past path for an unreachable judge and no interactive override.
  4. Pass the evidence to `apply_split_graph_and_retire` as `coverage_evidence=evidence`.
  - Depends on: E-01
  - Expected outcome: a split is applied only after a `covered` answer, and every other answer ends with `review_split_outcome: failed`, a `review-split-coverage-judged` event, all new split artifacts removed, and the original restored.
  - Execution state: performed

- [x] E-03 Make `review_split.apply_split_graph_and_retire` refuse retirement without current covered evidence, and record the evidence durably on the new orchestrator.
  1. Add the keyword `coverage_evidence: split_coverage.SplitCoverageEvidence | None = None`. Inside the existing `try`, after `original_plan_bytes` is read and before Step A, check `coverage_evidence`: when it is `None`, raise `ValueError("split coverage not established: coverage evidence is required")`; otherwise call `coverage_evidence.permits_retirement(original_plan_bytes.decode("utf-8"), expected_original_id6=original_id6)` and, on `False`, raise `ValueError(f"split coverage not established: {reason}")`. The existing `except` then runs `rollback_split_artifacts`, so the new files and logs are deleted and the original keeps its logs and location.
  2. In Step A, when appending the `set` event to the new orchestrator (`nid == orchestrator_id6`), include a second event `{"op": "note", "message": f"split coverage of {original_id6}: covered by {coverage_evidence.host or 'unknown'} judge; obligation map in ## Split coverage; original digest {coverage_evidence.original_digest[:12]}"}` in the SAME `_meta.append` call. Bundling both events in one append keeps Step A atomic and preserves the existing `_meta.append` call count in `test_apply_split_rollback_on_graph_mutation_failure`. The note is visible with `aw show <orchestrator-id6> --history`, so the evidence outlives the gitignored run directory and a reviewer can see which original was compared and where the map is.
  3. Update every existing caller to pass covered evidence built from the current original text and id6: all calls in `tests/test_review_split.py::ReviewSplitTransactionTests` (including the three prerequisite tests added by `60tay-niz17`) and `tests/test_multi_from_backlog_cli_and_runner.py::test_review_split_transfers_multi_id_from_backlog_verbatim`. If `tests/test_lifecycle_policy_automated_advances.py` exists at execution time (plan `54rus-hug83` creates it) and calls the function, update its calls the same way.
  - Depends on: E-02
  - Expected outcome: `apply_split_graph_and_retire` with missing, mismatched-id6, uncovered, unknown, unavailable, or stale evidence raises before any metadata changes, and a successful split leaves the coverage note on the new orchestrator in the same Step A append.
  - Execution state: performed

### Task group 3: Tests and verification

- [x] E-04 Add behavioral tests to `tests/test_split_coverage.py` and `tests/test_review_split.py`; no test spawns a real model.
  1. In `tests/test_split_coverage.py`, test `classify_split_judge_reply` with a table of replies: preserves alone (`covered`); preserves with an extra line (`unknown`); drops with one quote present in `original_part` (`uncovered`); drops with a quote present only in a replacement plan and absent from `original_part` (`unknown`, `discarded == 1`); drops with only quotes absent from `original_part` (`unknown`); both sentinels (`unknown`); empty reply and `transport_ok=False` (`could-not-ask`). Test `split_judge_excerpt` returning `None` above the character limit and above the UTF-8 byte limit, containing every original `E-*` action (with numbered sub-steps), deferred row, and live open question otherwise, and specifically containing a `format: v2` open question supplied through `open_questions` even when absent from the Markdown body. Test `permits_retirement` for covered-current, covered-stale, covered with mismatched `expected_original_id6`, and each non-covered answer.
  2. Test `runner_shared.judge_split_coverage` with an injected `runner` that returns canned host stdout. Cover a covered reply; a timeout on every attempt (`could-not-ask` after `1 + retry_budget` calls, counted); an `unknown` reply asked exactly once; and host `kiro` (`could-not-ask`, runner never called).
  3. Update `_run_scripted_review` in `tests/test_review_split.py` to accept `split_coverage_asker` (defaulting to a covered stub so pre-existing scripted-host tests pass without spawning a model) and pass it through to `runner_shared.run_review_sequence`. Add scripted-host tests on both `oc` and `agy`, through `_run_scripted_review` with a valid map from `60tay-niz17`'s fixture and an original carrying `from_backlog`, `from_spec`, and `blocks_release`. Run each with a judge `asker` stub returning in turn `covered`, `uncovered` with a quote, `unknown`, and `could-not-ask`. For `covered`, assert `review_split_outcome == "completed"`, the original under `superseded/`, `from_backlog`, `from_spec`, and `blocks_release` moved to the new plans, the dependent plan rewritten to the new orchestrator, and the coverage note in the new orchestrator's metadata log. For each of the other three, assert `review_split_outcome == "failed"`, a `review-split-coverage-judged` event with that answer and `mapping`, a `review-split-failed` event with `coverage_mapping`, the original in `pending/` with `from_backlog`, `from_spec`, `blocks_release`, and its dependency edges unchanged, the dependent plan still naming the original, and no new plan files or logs.
  4. Add `apply_split_graph_and_retire` tests for `coverage_evidence=None`, evidence whose `original_id6` does not match, and evidence whose digest predates an edit to the original; all three must raise `split coverage not established`, delete the new plan files and logs, and leave the original's metadata log (including `from_backlog`, `from_spec`, and `blocks_release`) byte-identical. Because `_run_scripted_review` injects the judge through `split_coverage_asker`, `_assert_probe_spawn_is_permitted` never fires.
  - Depends on: E-03
  - Expected outcome: each answer state, metadata-log open-question inclusion, `From-Spec` preservation on refusal, and the missing, mismatched-id6, and stale evidence cases are proven by tests that assert record locations, metadata, and events.
  - Execution state: performed

- [x] E-05 Run verification and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_orchestrator_probe_quotes.py`.
  2. Run `python3 -m mypy agent_workflows/split_coverage.py agent_workflows/review_split.py agent_workflows/runner_shared.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Commit only the declared scope paths plus this plan with `aw commit 80wip-kot49 -- <paths>`, after checking `git diff --cached --name-only`.
  - Depends on: E-04
  - Expected outcome: all listed suites, mypy, the bare core tier, and the sanitizer pass, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The orchestrator coverage probe (`runner_shared.ask_orchestrator_probe`, `classify_probe_reply`, `probe_argv`, `probe_reply_text`) is the shipped precedent for a session-free, single-question model turn with strict sentinels, quotes checked against the excerpt, and an injected `runner` seam. `_assert_probe_spawn_is_permitted` raises if a real spawn starts under pytest.
- The probe keeps `unknown` (a delivered but unusable answer) distinct from `could-not-ask` (nothing delivered) and retries only `could-not-ask` (`runner_shared.probe_orchestrator`, "for _attempt in range(max(0, int(retry_budget)) + 1)").
- `runner_shared.frozen_retry_budget(state)` reads the run's frozen `--retry-budget` value; `0` is a legal budget meaning no retry.
- `artifact_meta` accepts a `note` operation whose only field is `message`; it changes no field and appears in `aw show <id6> --history`.
- `.aw/state/` is gitignored, so `events.jsonl` and `state.json` are run-local evidence. Durable evidence must be in a tracked record.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `runner_shared._run_post_review_split` calls `review_split.validate_split_set(...)` without `coverage_ask` | The runner never asks a model about the split. The `coverage_*` keywords of `validate_split_set` concern only the new orchestrator's readiness against its own children. |
| F-02 | `runner_shared.PROBE_BLOCKING_ANSWERS` excludes `could-not-ask`, and the probe gate warns past an unreachable host | The probe gate deliberately proceeds when the host cannot be reached. Reusing that policy for split retirement would silently treat unavailable evidence as coverage, which backlog `27nik-res48` Outcome forbids. |
| F-03 | `runner_shared.probe_argv` builds argv for `agy` and otherwise for `opencode` | No session-free turn exists for the `kiro` or `codex` hosts, so this plan treats them as `could-not-ask` and preserves the original. It does not build an opencode argv for them. |
| F-04 | `review_split.apply_split_graph_and_retire` signature | The function has no input describing coverage, so any caller, including a future one, can retire an original without a check. A refusal inside the function covers every caller. |
| F-05 | `open_questions.unified_open_questions(repo_root, artifact_path, text, *, artifact_id=None, ...)` and orchestrator `37juk-joh93` `## Cross-IPD validation` | Metadata-log (`format: v2`) open questions do not appear in the Markdown body. `split_judge_excerpt` must read `split_coverage.original_obligations(original_text, open_questions=...)` populated via `unified_open_questions(..., artifact_id=original_id6)` so the judge and the map check see the same live questions. |
| F-06 | `runner_shared.run_review_sequence` and `_run_post_review_split` signatures; `tests/test_review_split.py::_run_scripted_review` | Neither function accepts a judge-injection seam today. Adding `split_coverage_asker` and defaulting `_run_scripted_review` to a covered stub keeps existing scripted-host split tests passing without hitting `_assert_probe_spawn_is_permitted`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add the judge excerpt, prompt, classifier, and `SplitCoverageEvidence` to `agent_workflows/split_coverage.py`.
2. `E-02`: Add `ask_split_coverage_judge` and `judge_split_coverage` to `agent_workflows/runner_shared.py`, and call them from `_run_post_review_split` with fail-closed handling.
3. `E-03`: Require current covered evidence in `review_split.apply_split_graph_and_retire` and write the coverage note.
4. `E-04`: Add tests.
5. `E-05`: Verify and commit.

Why a model judge and not a human per split: the split already spends a full model authoring turn, so one bounded yes-or-no turn adds little cost. A human per split would stall unattended runs on every split. Human intervention is spent only when the judge does not clearly say covered: the split is refused, the original stays in `pending/` with its `no-go` review and R6 breakdown, and a human decides through the rejected-review recovery path (`89xag-dey90`). A false "covered" is the remaining risk. Three layers limit it: the deterministic map from `60tay-niz17`, the suspicion-biased prompt, and the review and approval every new plan still requires before execution (spec `34var-nim29` Section 10 item 6).

```mermaid
flowchart TD
    V["validate_split_set passes<br/>(map + lint + carriers, 60tay-niz17)"] --> X{"Excerpt within 100,000 chars and bytes<br/>and host oc or agy?"}
    X -->|No| CNA["could-not-ask"]
    X -->|Yes| J["ask_split_coverage_judge<br/>(session-free turn, quotes checked against original_part)"]
    J --> K{"Reply classification"}
    K -->|covered| A["apply_split_graph_and_retire(coverage_evidence)"]
    K -->|uncovered + quotes| R["_record_split_failure: new plans/logs deleted, original preserved"]
    K -->|unknown| R
    K -->|could-not-ask after retries| R
    CNA --> R
    A --> D{"Evidence covered, id6 matches,<br/>and digest matches current original?"}
    D -->|No| RB["ValueError then rollback_split_artifacts"]
    D -->|Yes| N["Step A: transfer links + atomic coverage note on new orchestrator"]
    N --> S["Retire original to superseded/"]
```

## Deferred / out of scope (with reason)

- The spec `34var-nim29` Section 10 and Section 14 amendment and the CHANGELOG entry are assigned to sibling `40bas-ted77`.
  - Carrier: 40bas-ted77
- A human override flag that retires the original despite an uncovered or unavailable judgment is not added. A human who accepts a narrower replacement can author and approve the replacement deliberately, and that manual path is backlog `89xag-dey90`.
  - Carrier: 89xag-dey90
- Session-free judge turns for the `kiro` and `codex` hosts are not added. On those hosts the split is refused and the original preserved, which is the safe outcome. Adding them extends `probe_argv`, which the orchestrator probe also uses, so it is separate work.
  - Carrier-Declined: fail-closed refusal is the specified behavior on hosts without a session-free turn; no requirement of `27nik-res48` needs the split to succeed there.

## Scope check

- Over-scope: none. Each path is the judge module, the runner split step, the split transaction, or their tests. `tests/test_lifecycle_policy_automated_advances.py` is listed only because plan `54rus-hug83` may create it with calls to `apply_split_graph_and_retire` before this plan executes. If it does not exist or has no such call, acknowledge it with `--scope-ack` at finalize.
- Under-scope: none. Coordination with plan `54rus-hug83`: that plan gates the retirement call (Step D) of `apply_split_graph_and_retire` on lifecycle policy site `review_split.retire_original`. This plan's check runs before Step A. Both refusals raise inside the same `try` and use the same rollback, so either order of landing is correct. The second plan to land re-runs `tests/test_review_split.py` against the combined code through the runner's merge-and-revalidate gate.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_orchestrator_probe_quotes.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/split_coverage.py agent_workflows/review_split.py agent_workflows/runner_shared.py` (`V-05`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Spec `34var-nim29` Section 10 gains a coverage step and its failure handling. The amendment is made by sibling `40bas-ted77` after this plan, so the spec text describes what shipped.
- Docstrings of `_run_post_review_split` and `apply_split_graph_and_retire` are updated in place.

## Open questions

### OQ-01: Who judges semantic coverage, and what happens when the judgment is uncertain or unavailable?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: An independent session-free model turn judges, after the deterministic map check of `60tay-niz17`. Only a current `covered` answer permits retirement. `uncovered`, `unknown`, `could-not-ask` (after the frozen retry budget), an oversized excerpt, an unsupported host, and stale evidence all preserve the original through the existing rollback. Backlog `27nik-res48` Outcome supports this: it requires that missing, incomplete, stale, or unavailable coverage evidence never be treated as proof, and that the original be preserved when coverage cannot be established. A refused split costs one extra human decision on a plan already rejected as `no-go`, while a wrong retirement loses work silently, so failing closed is the cheaper error.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -o addopts="" -v tests/test_split_coverage.py -k "judge or excerpt or permits"` output showing a passing case for each reply class (`covered`, `uncovered`, `unknown` for each listed malformed reply including a replacement-only quote, `could-not-ask`), the oversized character and UTF-8 byte excerpts, a `format: v2` open question appearing in `original_part`, and the covered-current, covered-stale, mismatched-id6, and non-covered evidence cases.
  - Observed evidence:
    ```text
    collected 26 items / 12 deselected / 14 selected

    tests/test_split_coverage.py::test_classify_split_judge_reply_table[drops_with_mixed_valid_and_discarded_quotes-SPLIT: DROPS OBLIGATIONS\nQUOTE: Implement CSV and JSON export with deterministic column order.\nQUOTE: This quote appears only in the replacement child plan.-True-uncovered-expected_quotes3-1] PASSED [  7%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[drops_with_no_quotes-SPLIT: DROPS OBLIGATIONS-True-unknown-expected_quotes7-0] PASSED [ 14%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[preserves_alone-SPLIT: PRESERVES ORIGINAL-True-covered-expected_quotes0-0] PASSED [ 21%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[empty_reply-   \n\t  -True-could-not-ask-expected_quotes9-0] PASSED [ 28%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[transport_failed-SPLIT: PRESERVES ORIGINAL-False-could-not-ask-expected_quotes10-0] PASSED [ 35%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[drops_with_replacement_only_quote-SPLIT: DROPS OBLIGATIONS\nQUOTE: This quote appears only in the replacement child plan.-True-unknown-expected_quotes4-1] PASSED [ 42%]
    tests/test_split_coverage.py::test_judge_split_coverage_injected_runner_covered_timeout_unknown_and_kiro PASSED [ 50%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[preserves_with_extra_line-SPLIT: PRESERVES ORIGINAL\nEverything looks fine.-True-unknown-expected_quotes1-0] PASSED [ 57%]
    tests/test_split_coverage.py::test_split_coverage_evidence_permits_retirement_and_to_dict PASSED [ 64%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[drops_with_original_quote-SPLIT: DROPS OBLIGATIONS\nQUOTE: Implement CSV and JSON export with deterministic column order.-True-uncovered-expected_quotes2-0] PASSED [ 71%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[both_sentinels_anywhere-SPLIT: PRESERVES ORIGINAL\nSPLIT: DROPS OBLIGATIONS\nQUOTE: Implement CSV and JSON export with deterministic column order.-True-unknown-expected_quotes8-0] PASSED [ 78%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[drops_with_only_absent_quotes-SPLIT: DROPS OBLIGATIONS\nQUOTE: fabricated line absent from original\nQUOTE: another invented line-True-unknown-expected_quotes5-2] PASSED [ 85%]
    tests/test_split_coverage.py::test_split_judge_excerpt_contents_substeps_v2_oqs_and_size_bounds PASSED [ 92%]
    tests/test_split_coverage.py::test_classify_split_judge_reply_table[drops_with_non_quote_line-SPLIT: DROPS OBLIGATIONS\nQUOTE: Implement CSV and JSON export with deterministic column order.\nExtra commentary-True-unknown-expected_quotes6-0] PASSED [100%]

    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ====================== 14 passed, 12 deselected in 0.28s =======================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste pytest output for the injected-runner `judge_split_coverage` tests, showing the attempt counts for the timeout case, the single attempt for `unknown`, the `covered` case, and the `kiro` refusal without calling `runner`, plus the scripted-host tests on both `oc` and `agy` for all four answers (including `From-Spec` preservation on every refused split and transfer on `covered`). Code path: `runner_shared.run_review_sequence` calls `_run_post_review_split`, which calls `judge_split_coverage`; the tests' `split_handler` and `split_coverage_asker` produce the observed split and judgment.
  - Observed evidence:
    ```text
    tests/test_split_coverage.py::test_judge_split_coverage_injected_runner_covered_timeout_unknown_and_kiro PASSED [ 50%]
    (asserts: covered on oc & agy in 1 call; timeout retries 1 + retry_budget(2) = 3 calls; unknown asked once = 1 call; kiro returns could-not-ask with 0 runner calls)

    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_uncovered_across_oc_and_agy PASSED
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_could_not_ask_across_oc_and_agy PASSED
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_covered_across_oc_and_agy PASSED
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_unknown_across_oc_and_agy PASSED
    (each runs across both oc and agy; asserts From-Spec, From-Backlog, Blocks-Release, and item_dependencies preserved on every refused split and transferred on covered)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output for the `coverage_evidence=None`, mismatched-id6, and stale-digest refusal tests (asserting `from_backlog`, `from_spec`, and `blocks_release` unchanged and new artifacts deleted), and the `aw show <orchestrator-id6> --history` style metadata assertion (or the test's printed note message) from the covered scripted-host test showing `split coverage of <original-id6>: covered by <host> judge; obligation map in ## Split coverage; original digest <12-hex>`.
  - Observed evidence:
    ```text
    tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_missing_mismatched_and_stale_coverage_evidence PASSED
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_covered_across_oc_and_agy -    plan        20261208-origset-01-orig08  [medium]  reviewed -> superseded
    aw set: note: skipping orchestrator update: Set 'origset' has no orchestrator
    [oc/covered] orchestrator coverage note: split coverage of orig08: covered by oc judge; obligation map in ## Split coverage; original digest de7067ed3c6c
    -    plan        20261208-origset-01-orig08  [medium]  reviewed -> superseded
    aw set: note: skipping orchestrator update: Set 'origset' has no orchestrator
    [agy/covered] orchestrator coverage note: split coverage of orig08: covered by agy judge; obligation map in ## Split coverage; original digest de7067ed3c6c
    PASSED
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================= 5 passed, 19 deselected in 4.84s =======================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the pytest output of the full `tests/test_review_split.py` and `tests/test_multi_from_backlog_cli_and_runner.py` runs, showing the pre-existing approved-refusal, split-born-refusal, happy-path scripted split, rollback (including `test_apply_split_rollback_on_graph_mutation_failure`), and transfer tests still passing with the updated callers and default covered `split_coverage_asker` seam.
  - Observed evidence:
    ```text
    6 workers [38 items]
    [gw1] [  2%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_r6_split_recommendation_detection_matrix
    [gw5] [  5%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_missing_original_prerequisite
    [gw1] [  7%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_graph_mutation_failure
    [gw2] [ 10%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_validate_split_set_with_original_text_covering_and_empty_map
    [gw2] [ 13%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_split_eligibility_matrix
    [gw4] [ 15%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_retirement_failure
    [gw3] [ 18%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_accepts_when_both_children_carry_exact_prerequisite
    [gw4] [ 21%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_when_one_of_two_children_omits_prerequisite
    [gw3] [ 23%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_weaker_same_target_prerequisite_edge
    [gw1] [ 26%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_missing_mismatched_and_stale_coverage_evidence
    [gw5] [ 28%] PASSED tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_graph_transfer_dependencies_and_carrier_closability
    [gw0] [ 31%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_validate_split_set_matrix
    [gw0] [ 34%] PASSED tests/test_review_split.py::ReviewSplitMatrixTests::test_render_split_authoring_prompt_steps_with_and_without_dependencies
    [gw3] [ 36%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_split_born_plan
    [gw5] [ 39%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_rolls_back_on_authoring_failure
    [gw2] [ 42%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_coverage_map_omits_obligation
    [gw0] [ 44%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_authoring_edits_original_plan
    [gw0] [ 47%] PASSED tests/test_multi_from_backlog_cli_and_runner.py::TestMultiFromBacklogProductionChecksAndSplit::test_review_split_transfers_multi_id_from_backlog_verbatim
    [gw4] [ 50%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_unknown_across_oc_and_agy
    [gw5] [ 52%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_authoring_edits_original_meta_log
    [gw1] [ 55%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue
    [gw3] [ 57%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_uncovered_across_oc_and_agy
    [gw1] [ 60%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion
    [gw2] [ 71%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_covered_across_oc_and_agy
    [gw4] [ 73%] PASSED tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_could_not_ask_across_oc_and_agy
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 38 passed in 6.31s ==============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the final lines of the targeted pytest run, the mypy summary line, the bare `python3 -m pytest` summary line, the `aw sanitize --agent` result record, and the `git diff --cached --name-only` output taken before `aw commit 80wip-kot49`.
  - Observed evidence:
    ```text
    Targeted 5-file pytest:
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    106 passed in 11.03s

    Additional updated caller suites (test_lifecycle_policy_automated_advances, test_lifecycle_policy_inventory, test_post_split_orchestrator_readiness):
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    35 passed in 6.80s

    mypy:
    Success: no issues found in 3 source files

    Bare python3 -m pytest (exit 0; host 1-minute load average 12.36 on 12 CPUs):
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3665 passed, 1 skipped, 7 warnings in 33.66s

    aw sanitize --agent:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12359,"findings":0,"evidence":["leak-scan"],"next":null}

    git diff --cached --name-only (before aw commit 80wip-kot49):
    (empty - no pre-staged foreign paths; aw commit stages only this plan's changed paths)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`), and after `60tay-niz17` reaches `executed` (recorded in `- Item-Dependencies`). Open questions: none blocking (`OQ-01` is resolved). Scope fence (declared `scope_paths`, inspect with `aw show 80wip-kot49`): `agent_workflows/split_coverage.py`, `agent_workflows/runner_shared.py`, `agent_workflows/review_split.py`, `tests/test_split_coverage.py`, `tests/test_review_split.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_lifecycle_policy_automated_advances.py`, plus this plan; justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified (such as `tests/test_lifecycle_policy_automated_advances.py` if `54rus-hug83` has not yet landed) with `--scope-ack`. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 80wip-kot49 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 80wip-kot49 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

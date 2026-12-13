---
id: 80wip-kot49
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/80wip-kot49.jsonl; use `aw show 80wip-kot49`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Judge split coverage with an independent model and refuse retirement on any doubt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Before an automatic split retires a plan, ask an independent model, in a separate session-free turn, whether the replacement Set preserves everything the original plan required. Retire the original only on a clear "covered" answer that is still current. Every other outcome preserves the original and its links: an answer that quotes dropped obligations, an unusable answer, a judge that could not be reached, or evidence that no longer matches the original. This is the semantic half of backlog item `27nik-res48`. Sibling `60tay-niz17` adds the deterministic map and prerequisite checks that run first.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Judge prompt, reply classification, and evidence

- [ ] E-01 Add the judge's pure parts to `agent_workflows/split_coverage.py` (created by `60tay-niz17`): the excerpt, the prompt, the reply classifier, and the evidence record.
  1. Add `split_judge_excerpt(original_id6, original_text, orchestrator_text, child_texts_by_id6) -> str | None`. Render three labeled parts: `ORIGINAL PLAN <id6>` (its `## Goal` prose, every `E-*` leaf's full action text with numbered sub-steps, every `## Deferred / out of scope (with reason)` row, and every live open question heading); `SPLIT COVERAGE MAP` (the `## Split coverage` table rows); and one `REPLACEMENT PLAN <id6>` part per new plan (its `## Goal` prose and every `E-*` leaf's full action text). Return `None` when the result exceeds `SPLIT_JUDGE_EXCERPT_MAX_CHARS = 100_000`. That limit keeps the prompt under the 131072-byte limit Linux places on a single argv element, which the host argv passes the prompt through.
  2. Add `SPLIT_JUDGE_PROMPT_TEMPLATE` and `render_split_judge_prompt(excerpt)`. The prompt asks one question: does the replacement Set, taken together, require every outcome, constraint, and deferral the original requires? It states that the map is the author's claim to be checked, not evidence, and that a narrower, weaker, or vaguer replacement counts as dropped. It is biased toward suspicion in the way `runner_shared.PROBE_PROMPT_TEMPLATE` is: doubt resolves to dropped. It requires the reply to begin with exactly one of `SPLIT: PRESERVES ORIGINAL` or `SPLIT: DROPS OBLIGATIONS`. After the drops sentinel, every further line must be `QUOTE: <text copied from the ORIGINAL PLAN part>`.
  3. Add `classify_split_judge_reply(reply, *, original_part, transport_ok=True) -> SplitJudgeAnswer(answer, quotes, discarded)`. Use the same strict rules as `runner_shared.classify_probe_reply`, with these four answers:
     - `covered`: exactly the preserves sentinel and nothing else;
     - `uncovered`: the drops sentinel followed only by `QUOTE:` lines, at least one of which occurs in `original_part` after whitespace collapse;
     - `unknown`: any other delivered reply, including both sentinels or a drops answer with no valid quote;
     - `could-not-ask`: an empty reply or `transport_ok=False`.
  4. Add the frozen dataclass `SplitCoverageEvidence(answer, original_id6, original_digest, host, detail, quotes, mapping)` and `original_digest(text) -> str` (SHA-256 hex of the UTF-8 text). Add `SplitCoverageEvidence.permits_retirement(current_original_text) -> tuple[bool, str]`. It returns `True` only when `answer == "covered"` and the digest equals `original_digest(current_original_text)`. Otherwise it returns `False` and a reason naming which condition failed.
  - Depends on: none
  - Expected outcome: `split_coverage` composes a bounded judge prompt, classifies every reply into exactly one of four answers, and reports retirement as permitted only for a current `covered` answer.
  - Execution state: pending

### Task group 2: Runner judge turn and retirement gate

- [ ] E-02 Add the judge turn to `agent_workflows/runner_shared.py` and run it in `_run_post_review_split` between `review_split.validate_split_set` and `review_split.apply_split_graph_and_retire`.
  1. Add `ask_split_coverage_judge(state, prompt, *, host, repo, runner=None) -> tuple[str, str, tuple[str, ...]]`, structured like `ask_orchestrator_probe`. Build argv with `probe_argv` and extract text with `probe_reply_text`. Before any real spawn, call `_assert_probe_spawn_is_permitted`. Map `FileNotFoundError`, `subprocess.TimeoutExpired`, `OSError`, exit 127, and exit 124 to `could-not-ask`, and pass a delivered reply to `split_coverage.classify_split_judge_reply`. When `host` is neither `oc` nor `agy`, return `could-not-ask` with detail `no session-free judge turn is defined for host <host>` and spawn nothing, because `probe_argv` builds argv only for those two hosts.
  2. Add `judge_split_coverage(state, *, original_id6, original_text, orchestrator_text, child_texts_by_id6, mapping, host, repo, runner=None, asker=None) -> split_coverage.SplitCoverageEvidence`. When the excerpt is `None`, return `could-not-ask` with detail `split judge excerpt exceeds <N> characters`. Otherwise ask once and retry only `could-not-ask`, up to `frozen_retry_budget(state)` extra attempts; a delivered `unknown` is not retried, matching `probe_orchestrator`. `asker` replaces `ask_split_coverage_judge` for tests.
  3. In `_run_post_review_split`, after `val.valid`, call `judge_split_coverage` with `host=_host_key_for_labels(host_labels)`, `repo=target_root`, the pre-authoring original text (`orig_plan_bytes`), the new orchestrator and child texts read from `val.orchestrator_path` and `val.child_paths`, and `val.coverage_mapping`. Record the evidence as `attempt["review_split_coverage"]` (a dict of every field) and append a `review-split-coverage-judged` event carrying the same fields. If the answer is not `covered`, call `_record_split_failure` with the reason `split coverage judge answered <answer>: <detail>` plus the quotes as `errors`, and return. The original stays in `pending/` with its links. Unlike the orchestrator probe gate, this gate has no warn-past path for an unreachable judge and no interactive override.
  4. Pass the evidence to `apply_split_graph_and_retire` as `coverage_evidence=`.
  - Depends on: E-01
  - Expected outcome: a split is applied only after a `covered` answer, and every other answer ends with `review_split_outcome: failed`, a `review-split-coverage-judged` event, and the original restored.
  - Execution state: pending

- [ ] E-03 Make `review_split.apply_split_graph_and_retire` refuse retirement without current covered evidence, and record the evidence durably on the new orchestrator.
  1. Add the keyword `coverage_evidence: split_coverage.SplitCoverageEvidence | None = None`. Inside the existing `try`, before Step A, read the original plan file and call `coverage_evidence.permits_retirement(text)`. When `coverage_evidence` is `None` or the call returns `False`, raise `ValueError("split coverage not established: <reason>")`. The existing `except` then runs `rollback_split_artifacts`, so the new files are deleted and the original keeps its logs and location.
  2. In Step A, append to the new orchestrator's metadata log a `note` event whose message is `split coverage of <original-id6>: covered by <host> judge; obligation map in ## Split coverage; original digest <first 12 hex>`. The note is visible with `aw show <orchestrator-id6> --history`. The evidence then outlives the gitignored run directory, and a reviewer can see which original was compared and where the map is.
  3. Update every existing caller to pass covered evidence built from the current original text: `tests/test_review_split.py` (`ReviewSplitTransactionTests`) and `tests/test_multi_from_backlog_cli_and_runner.py::test_review_split_transfers_multi_id_from_backlog_verbatim`. If `tests/test_lifecycle_policy_automated_advances.py` exists at execution time (plan `54rus-hug83` creates it) and calls the function, update its calls the same way.
  - Depends on: E-02
  - Expected outcome: `apply_split_graph_and_retire` with missing, uncovered, unknown, unavailable, or stale evidence raises before any metadata changes, and a successful split leaves the coverage note on the new orchestrator.
  - Execution state: pending

### Task group 3: Tests and verification

- [ ] E-04 Add behavioral tests to `tests/test_split_coverage.py` and `tests/test_review_split.py`; no test spawns a real model.
  1. In `tests/test_split_coverage.py`, test `classify_split_judge_reply` with a table of replies: preserves alone (`covered`); preserves with an extra line (`unknown`); drops with one quote present in the original part (`uncovered`); drops with only quotes absent from it (`unknown`); both sentinels (`unknown`); empty reply and `transport_ok=False` (`could-not-ask`). Test `split_judge_excerpt` returning `None` above the limit and containing every original `E-*` action otherwise. Test `permits_retirement` for covered and current, covered but stale, and each non-covered answer.
  2. Test `runner_shared.judge_split_coverage` with an injected `runner` that returns canned host stdout. Cover a covered reply; a timeout on every attempt (`could-not-ask` after `1 + retry_budget` calls, counted); an `unknown` reply asked exactly once; and host `kiro` (`could-not-ask`, runner never called).
  3. Add scripted-host tests on both `oc` and `agy`, through `_run_scripted_review` with a valid map from `60tay-niz17`'s fixture. Run each with a judge `asker` stub returning in turn `covered`, `uncovered` with a quote, `unknown`, and `could-not-ask`. For `covered`, assert `review_split_outcome == "completed"`, the original under `superseded/`, `from_backlog` and `blocks_release` moved to the new plans, the dependent plan rewritten to the new orchestrator, and the coverage note in the new orchestrator's metadata log. For each of the other three, assert `review_split_outcome == "failed"`, a `review-split-coverage-judged` event with that answer, the original in `pending/` with `from_backlog`, `blocks_release`, and its dependency edges unchanged, the dependent plan still naming the original, and no new plan files or logs.
  4. Add `apply_split_graph_and_retire` tests for `coverage_evidence=None` and for evidence whose digest predates an edit to the original; both must raise `split coverage not established` and leave the original's metadata log byte-identical. The `_run_scripted_review` fixture must inject the judge through a seam (`asker`), so `_assert_probe_spawn_is_permitted` never fires.
  - Depends on: E-03
  - Expected outcome: each answer state and the missing and stale evidence cases are proven by tests that assert record locations, metadata, and events.
  - Execution state: pending

- [ ] E-05 Run verification and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_orchestrator_probe_quotes.py`.
  2. Run `python3 -m mypy agent_workflows/split_coverage.py agent_workflows/review_split.py agent_workflows/runner_shared.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Commit only the declared scope paths plus this plan with `aw commit 80wip-kot49 -- <paths>`, after checking `git diff --cached --name-only`.
  - Depends on: E-04
  - Expected outcome: all listed suites, mypy, the bare core tier, and the sanitizer pass, and one path-scoped commit lands.
  - Execution state: pending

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

## Proposed changes (ordered, validatable)

1. `E-01`: Add the judge excerpt, prompt, classifier, and `SplitCoverageEvidence` to `agent_workflows/split_coverage.py`.
2. `E-02`: Add `ask_split_coverage_judge` and `judge_split_coverage` to `agent_workflows/runner_shared.py`, and call them from `_run_post_review_split` with fail-closed handling.
3. `E-03`: Require current covered evidence in `review_split.apply_split_graph_and_retire` and write the coverage note.
4. `E-04`: Add tests.
5. `E-05`: Verify and commit.

Why a model judge and not a human per split: the split already spends a full model authoring turn, so one bounded yes-or-no turn adds little cost. A human per split would stall unattended runs on every split. Human intervention is spent only when the judge does not clearly say covered: the split is refused, the original stays in `pending/` with its `no-go` review and R6 breakdown, and a human decides through the rejected-review recovery path (`89xag-dey90`). A false "covered" is the remaining risk. Three layers limit it: the deterministic map from `60tay-niz17`, the suspicion-biased prompt, and the review and approval every new plan still requires before execution (spec `34var-nim29` Section 10 item 6).

```mermaid
flowchart TD
    V["validate_split_set passes<br/>(map + lint + carriers, 60tay-niz17)"] --> X{"Excerpt within 100,000 chars<br/>and host oc or agy?"}
    X -->|No| CNA["could-not-ask"]
    X -->|Yes| J["ask_split_coverage_judge<br/>(session-free turn)"]
    J --> K{"Reply classification"}
    K -->|covered| A["apply_split_graph_and_retire(coverage_evidence)"]
    K -->|uncovered + quotes| R["_record_split_failure: original preserved"]
    K -->|unknown| R
    K -->|could-not-ask after retries| R
    CNA --> R
    A --> D{"Evidence covered and digest<br/>matches current original?"}
    D -->|No| RB["ValueError then rollback_split_artifacts"]
    D -->|Yes| N["Step A: transfer links + coverage note on new orchestrator"]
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

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest -o addopts="" -v tests/test_split_coverage.py -k "judge or excerpt or permits"` output showing a passing case for each reply class (`covered`, `uncovered`, `unknown` for each listed malformed reply, `could-not-ask`), the oversized excerpt, and the covered-current, covered-stale, and non-covered evidence cases.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste pytest output for the injected-runner `judge_split_coverage` tests, showing the attempt counts for the timeout case and the single attempt for `unknown`, and the scripted-host tests on both `oc` and `agy` for all four answers. Code path: `runner_shared.run_review_sequence` calls `_run_post_review_split`, which calls `judge_split_coverage`; the tests' `split_handler` and `asker` produce the observed split and judgment.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output for the `coverage_evidence=None` and stale-digest refusal tests, and the `aw show <orchestrator-id6> --history` style metadata assertion (or the test's printed note message) from the covered scripted-host test showing `split coverage of orig01: covered by`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the pytest output of the full `tests/test_review_split.py` and `tests/test_multi_from_backlog_cli_and_runner.py` runs, showing the pre-existing approved-refusal, split-born-refusal, rollback, and transfer tests still passing with the updated callers.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste the final lines of the targeted pytest run, the mypy summary line, the bare `python3 -m pytest` summary line, the `aw sanitize --agent` result record, and the `git diff --cached --name-only` output taken before `aw commit 80wip-kot49`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`), and after `60tay-niz17` reaches `executed` (recorded in `- Item-Dependencies`). Scope fence (declared `scope_paths`, inspect with `aw show 80wip-kot49`): `agent_workflows/split_coverage.py`, `agent_workflows/runner_shared.py`, `agent_workflows/review_split.py`, `tests/test_split_coverage.py`, `tests/test_review_split.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_lifecycle_policy_automated_advances.py`, plus this plan; justify any other edit with `--scope-reason` at finalize. Paste actual command output for every `V-*` item. Move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms.

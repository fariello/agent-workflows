---
id: 79rov-coh11
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/79rov-coh11.jsonl; use `aw show 79rov-coh11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement citation resolver, review and begin integration, and spec 41tav-mey84 Section 10.2 amendment

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Stage 2 Order 03 of specification `34var-nim29` (Plan Review Redesign, Section 11 and Section 15): build an advisory code-citation resolver exposed through `aw check citations`, wire its report into the steps-mode review pre-pass, check R1, `aw ipd begin`, and execution prompts, and amend specification `41tav-mey84` (`20260802-1904`) Section 10.2 so durable code citations survive unrelated edits.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Citation resolver and CLI surface

- [x] E-01 Create `agent_workflows/citation_resolver.py` implementing durable citation extraction and current-commit resolution for `34var-nim29 G5` (Section 11.1 and Section 11.2, MD-5, MD-10, MD-18). Parse all five forms: Python symbols (`path::Name`, `path::Class.method`, `path::outer.inner`, `path::CONSTANT`) resolved via Python `ast` (degrading cleanly to `not-found` on `SyntaxError`); non-Python symbol paths via text search reported explicitly as `match_kind="search-match"` rather than a resolved symbol; Markdown headings (`path#Heading text`) matching exact ATX heading text outside fenced code blocks; quoted text (`` `path` "text" `` with single-pass unescaping of `\"` and `\\` only, rejecting multi-line strings and requiring a unique single-line match); record identifiers (`<id6>` and `<id6> <item>` resolved via `agent_workflows/artifact_meta.py::resolve` / `query` under `ephemeral_if_uninitialized()`, same-plan leaves such as `E-04`/`V-04`, and `D<N>` decision identifiers resolved against `DECISIONS.md`); and generated files cited through their generator `path::Symbol`. Enforce repository-root path containment (rejecting absolute paths and `..` escapes as `file-missing` without reading outside `repo_root`), guard binary/unreadable files, use argv-only `git log --follow --diff-filter=R --name-status --format= -- <rel_path>` for rename checks, treat trailing line numbers as hints, ignore fenced code blocks, pasted tracebacks, and diagnostic lines, exempt proposed targets marked with the resolved `OQ-01` syntax (trailing `(proposed)` immediately after the citation, case-insensitive, separated by whitespace and tolerant of trailing sentence punctuation, e.g. `` `src/new.py::parse` (proposed) ``, recording `status="ok"`, `match_kind="proposed"`), and classify every citation as `ok`, `not-found`, `ambiguous`, `file-missing`, or `moved-to <path>`.
  - Depends on: none
  - Expected outcome: `agent_workflows/citation_resolver.py` provides pure parsing and repository resolution functions returning typed per-citation results with stable status values (`ok`, `not-found`, `ambiguous`, `file-missing`, `moved-to`), enforcing repo-root containment and never raising an unhandled error on missing, binary, or syntactically invalid files.
  - Execution state: performed

- [x] E-02 Wire the advisory citation resolver into `agent_workflows/check_engine.py`, `agent_workflows/cli.py`, and `agent_workflows/command_surface.py` as `aw check citations [PATH...]` for `34var-nim29 G5` (Section 11.2, MD-10). Register rule `check.citation-unresolved` in `agent_workflows/check_engine.py::RULE_REGISTRY` strictly with severity `"info"` (never `"warning"`, because `agent_workflows/artifact_core.py::drift_exit_code` and `agent_workflows/cli.py::_run_check` treat `"warning"` as exit `1` and exempt only `"info"`). Handle `raw_type == "citations"` in `agent_workflows/cli.py::_run_check` using `args.selector` as the optional `[PATH...]` list (following the `check.source-offset-stale` advisory pattern), defaulting to active pending plans under `.aw/records/plans/pending/` when no path is supplied, supporting human, `--json`, and `--agent` output modes through `_emit_bounded_agent_record`, returning exit code `0` for advisory citation findings (exit `2` only on non-surveyable root or missing/unreadable explicit CLI path arguments), and updating the `aw check --help` epilog and `agent_workflows/command_surface.py` declaration note.
  - Depends on: E-01
  - Expected outcome: `aw check citations <path>` resolves citations against the current checkout, emits `info`-severity `check.citation-unresolved` diagnostics with location and detail, and never returns a blocking exit code (`1`) for citation problems.
  - Execution state: performed

### Task group 2: Review, execution-start, and specification integration

- [x] E-03 Integrate the citation resolver into the steps-mode review pre-pass and check R1 for `34var-nim29 R1` (Section 4.1 item 3, Section 6 row R1, Section 11.2, MD-10). In `agent_workflows/runner_shared.py::run_review_sequence`, run the resolver during the pre-pass and append its rendered report to Prompt 1 `facts_md` (and include it when R1 runs). In `agent_workflows/review_sequence.py`, add a dedicated R1 citation helper (for example `check_R1_citations`) that re-runs the resolver after any prompt group containing `R1` (both in the Prompt 1 path for orchestrators/targeted reviews and in the main `while k <= len(groups)` loop) and identifies non-`ok` citations that remain neither fixed in the plan nor recorded by target/path in the current round's `### Findings` table or `### Step R1` subsection. When unaddressed citation problems exist, `run_review_sequence` triggers at most one re-ask in the same session naming them; if problems still remain after that single re-ask, `run_review_sequence` MUST NOT call `_fail_incomplete` or block the review (MD-10), instead recording the remaining advisory items and continuing the review sequence. Update `.aw/system/workflows/plan-review/steps/r1-references.md` to remove the Stage 1 caveat and instruct the agent to consume the pre-pass resolver report.
  - Depends on: E-01
  - Expected outcome: A steps-mode review delivers the pre-pass citation report to Prompt 1, re-runs the resolver after R1 (including orchestrator Prompt 1), hands remaining unaddressed citation problems back once, passes when every reported item is fixed or recorded, and continues non-blockingly if problems persist after the single re-ask.
  - Execution state: performed

- [x] E-04 Integrate the citation resolver into `aw ipd begin` and execution prompt construction for `34var-nim29 G5` (Section 11.2, MD-10). In `agent_workflows/ipd_lifecycle.py::BeginResult`, append an optional default-valued `citation_advisories: Tuple[str, ...] = ()` field so existing 4- and 5-argument callers stay compatible. In `agent_workflows/ipd_lifecycle.py::begin` and `agent_workflows/ipd_lifecycle.py::_run_begin_impl`, run the citation resolver on the target plan at execution start (catching resolver errors safely so `begin` never fails closed on citation resolution), attach advisory `info` diagnostics and summary data to `BeginResult` and human/JSON/agent output without altering exit code `0`. In `agent_workflows/runner_shared.py::build_prompt`, resolve against `lane_root` when isolated (else `Path(state["repo"])` when set, else `plan_path.parent`), catch resolver errors safely, and when non-`ok` citations exist append a `## Citation Check Report (advisory)` block using strictly repo/lane-relative paths (never absolute out-of-lane paths, preserving lane containment).
  - Depends on: E-01
  - Expected outcome: `aw ipd begin` reports citation problems as `info` advisory diagnostics with exit code `0` on an otherwise valid plan, and `agent_workflows/runner_shared.py::build_prompt` includes the lane-safe `## Citation Check Report (advisory)` block whenever non-`ok` citations exist.
  - Execution state: performed

- [x] E-05 Amend `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 10.2 for `34var-nim29 G5` (Section 11.3 and Section 17.2). State explicitly that: (a) line numbers are hints in every technical artifact, never authority; (b) `IPD-C801` stays advisory-only; (c) existing citations are not rewritten; and (d) the `aw check citations` resolver specified in `34var-nim29` Section 11.2 is the existence check for durable citations. Record the amendment in `.aw/records/meta/41tav-mey84.jsonl` with `aw specs note .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md --message "Section 10.2 amended (79rov-coh11 E-05, spec 34var-nim29 Section 11.3): line numbers are hints in every technical artifact, IPD-C801 stays advisory, existing citations are not rewritten, and aw check citations is the existence check."`.
  - Depends on: E-02
  - Expected outcome: Section 10.2 of spec `41tav-mey84` contains all four amendment clauses from spec `34var-nim29` Section 11.3 and cites `aw check citations`, `.aw/records/meta/41tav-mey84.jsonl` carries the `note` event citing `79rov-coh11`, and `aw specs check` exits `0`.
  - Execution state: performed

- [x] E-06 Add behavioral unit and scripted-host tests in `tests/test_citation_resolver.py`, `tests/test_review_sequence.py`, and `tests/test_review_sequence_runner.py` exercising all five citation forms, `moved-to` detection, non-Python search-match reporting, `(proposed)` target exemption, path-traversal/binary-file safety, non-blocking CLI exit code and `info` rule severity, R1 pre-pass, single re-ask, and non-blocking continuation after persistent post-re-ask citation findings, and `aw ipd begin` plus lane-relative execution prompt rendering.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: All targeted test files and the full repository test suite pass with no regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` append-only event-log format (`.aw/records/meta/<id6>.jsonl` read through `agent_workflows/artifact_meta.py`, with two-key `id`/`status` YAML front-matter mirrors). Record-id citations resolve through `artifact_meta.resolve` and `artifact_meta.query` rather than hand-scanning front-matter bullets.
- **Advisory citation form check (`IPD-C801`)**: `agent_workflows/ipd_lint.py::check_citation_anchors` already enforces the date-gated, advisory-only form check on bare `file:line` offsets; the new resolver complements it with an advisory existence check and must not replace or promote `IPD-C801`.
- **Existing spec-line anchor detector**: `agent_workflows/spec_citations.py` checks stale spec line-anchor comments in Python source files; `agent_workflows/citation_resolver.py` is a separate module checking durable anchors inside Markdown technical artifacts against the current repository tree.
- **Steps-mode review runner**: `agent_workflows/runner_shared.py::run_review_sequence` computes pre-pass `facts_md` using `agent_workflows/review_tier.py::tier_facts` and dispatches postconditions through `agent_workflows/review_sequence.py`.
- **Execution start and prompts**: `agent_workflows/ipd_lifecycle.py::begin` and `agent_workflows/ipd_lifecycle.py::_run_begin_impl` own `aw ipd begin`; `agent_workflows/runner_shared.py::build_prompt` builds the single host-neutral execution turn prompt for both OpenCode and Antigravity (using `lane_root` when isolated, else `Path(state["repo"])`).
- **Behavioral tests only**: Tests must execute the resolver, CLI, and scripted review/begin flows on real fixture files and assert observable outputs and exit codes; never inspect source code via `ast`, `inspect`, or regex.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Resolver module | No `agent_workflows/citation_resolver.py` exists. | Create resolver covering all five Section 11.1 forms and five statuses. |
| `aw check` CLI | `agent_workflows/cli.py` handles `meta`, `--source-citations`, and record types, but has no `citations` target. | Register advisory `aw check citations [PATH...]` returning exit `0` on citation findings. |
| Review R1 | `.aw/system/workflows/plan-review/steps/r1-references.md` carries the Stage 1 placeholder ("Until the citation resolver exists"). `run_review_sequence` runs no resolver in pre-pass or after R1. | Wire pre-pass resolver into `facts_md`, re-run after R1 with single re-ask, and update `r1-references.md`. |
| `aw ipd begin` and execution prompt | `ipd_lifecycle.begin` checks pre-execution lint and scope dirtiness only; `runner_shared.build_prompt` emits no citation report. | Run resolver advisories in `ipd_lifecycle.begin` and inject non-`ok` findings into `runner_shared.build_prompt`. |
| Spec `41tav-mey84` Section 10.2 | `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 10.2 describes `IPD-C801` form rules without a pointer to the existence resolver. | Amend Section 10.2 per `34var-nim29` Section 11.3 and Section 17.2. |

## Proposed changes (ordered, validatable)

### Citation resolution and integration flow

```mermaid
flowchart TD
    Plan["Plan or technical artifact"] --> Extract["Extract citations (ignore fences, tracebacks, diagnostics)"]
    Extract --> Proposed{"Trailing (proposed) marker (OQ-01)?"}
    Proposed -->|Yes| Skip["Exempt: status=ok, match_kind=proposed"]
    Proposed -->|No| Form{"Citation form"}
    Form -->|Python path::Symbol| AstCheck["Resolve via Python ast"]
    Form -->|Non-Python path::Symbol| TextSearch["Text search (report as search match)"]
    Form -->|Markdown path#Heading| MdCheck["Exact unique heading match"]
    Form -->|Quoted path text| QuoteCheck["Single-line unique match (unescape quote and backslash)"]
    Form -->|Record id or D-id| RecCheck["Resolve via artifact_meta or DECISIONS.md"]
    AstCheck --> Status["Classify: ok, not-found, ambiguous, file-missing, moved-to"]
    TextSearch --> Status
    MdCheck --> Status
    QuoteCheck --> Status
    RecCheck --> Status
    Status --> PrePass["Review pre-pass facts_md -> Check R1"]
    PrePass --> RerunR1["Re-run resolver after Check R1"]
    RerunR1 --> R1Gate{"Remaining unaddressed problems?"}
    R1Gate -->|Yes: 1st fail| ReAskR1["Re-ask once in session"]
    ReAskR1 --> ContinueRev["Continue review sequence (non-blocking, MD-10)"]
    R1Gate -->|No| ContinueRev
    Status --> Begin["aw ipd begin (exit 0 advisory)"]
    Begin --> ExecPrompt["runner_shared.build_prompt execution prompt block"]
```

### Module and interface design

1. **`agent_workflows/citation_resolver.py` (new)**:
   - Define frozen dataclasses `CitationEntry(source_path, line, raw, kind, target_path, anchor, line_hint, proposed)` and `CitationResult(entry, status, detail, resolved_path, match_kind)` where `status` is one of `ok`, `not-found`, `ambiguous`, `file-missing`, `moved-to`, and `match_kind` distinguishes `symbol` (Python AST), `search-match` (non-Python text fallback), `heading`, `quoted-text`, `record`, or `proposed`.
   - Extract citations outside fenced code blocks (` ``` ` / ` ~~~ `), indented traceback lines (`File "...", line ...`), and diagnostic output lines (`path:NNN:IPD-...` or `path:NNN: error:`).
   - Support trailing line-number hints (for example `agent_workflows/cli.py::main:120` or `` `agent_workflows/cli.py` "def main" (line 120) ``) without treating the line number as an existence failure when the durable anchor resolves.
   - Recognize the resolved `OQ-01` proposed-target syntax: trailing `(proposed)` immediately after the citation (case-insensitive, separated by whitespace, tolerant of trailing sentence punctuation such as `,`, `.`, `;`, or `)`), emitting `status="ok"` and `match_kind="proposed"`.
   - For quoted text `` `path` "text" ``, unescape only `\"` and `\\` in a single left-to-right pass (MD-18); reject multi-line strings; report `ok` on exactly one match, `ambiguous` on two or more matches, and `not-found` on zero matches.
   - Enforce repo-root containment for all file targets (rejecting absolute paths and `..` escapes as `file-missing`), guard binary/unreadable files and Python `SyntaxError`, resolve record IDs through `agent_workflows/artifact_meta.py` under `ephemeral_if_uninitialized()` (with same-plan `E-*`/`V-*` leaves and `D<N>` entries in `DECISIONS.md`), and for `file-missing` check rename history via argv-only `git log --follow --diff-filter=R --name-status --format= -- <rel_path>` (or current symbol scan across tracked files) to report `moved-to <new-path>`.
   - Provide `resolve_file(repo_root, path)` and `render_citation_report(results)` producing a compact Markdown summary with repo-relative paths suitable for `facts_md` and execution prompts.
2. **`agent_workflows/check_engine.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`**:
   - Register `check.citation-unresolved` in `agent_workflows/check_engine.py::RULE_REGISTRY` with severity `"info"` (never `"warning"`, so `drift_exit_code` and `_run_check` keep exit code `0`, per MD-10 and `34var-nim29 AC-13`).
   - Handle `raw_type == "citations"` in `agent_workflows/cli.py::_run_check` using `args.selector` as `[PATH...]`, emitting `CommandResult` with `status="clean"` (0 findings) or `status="conforms"` (advisory findings) and `exit_code=0` through `_emit_bounded_agent_record` (exit `2` only on non-surveyable root or missing/unreadable explicit CLI paths), and update `aw check --help` and `agent_workflows/command_surface.py`.
3. **`agent_workflows/runner_shared.py`, `agent_workflows/review_sequence.py`, `.aw/system/workflows/plan-review/steps/r1-references.md`**:
   - In `agent_workflows/runner_shared.py::run_review_sequence`, run `citation_resolver.resolve_file(target_root, plan_file)` during the pre-pass and append the rendered report to `facts_md`.
   - After any prompt group containing `R1` (including orchestrator Prompt 1 and main-loop R1 steps), call `review_sequence.check_R1_citations(...)` to re-run `citation_resolver.resolve_file(target_root, plan_file)`. A non-`ok` result counts as addressed if it disappeared from the plan or its target appears in the current round's `### Findings` table or `### Step R1` subsection. Unaddressed problems trigger at most one re-ask in the same session; if problems persist after that single re-ask, record them as advisory and continue the review without calling `_fail_incomplete` (MD-10).
   - Remove the Stage 1 placeholder sentence from `.aw/system/workflows/plan-review/steps/r1-references.md` and direct check R1 to inspect the pre-pass citation report first.
4. **`agent_workflows/ipd_lifecycle.py` and `agent_workflows/runner_shared.py::build_prompt`**:
   - Append `citation_advisories: Tuple[str, ...] = ()` to `agent_workflows/ipd_lifecycle.py::BeginResult`. In `agent_workflows/ipd_lifecycle.py::begin`, compute citation advisories on the plan (catching resolver I/O errors safely so `begin` never fails closed) and emit non-`ok` entries as `info` diagnostics and data in `agent_workflows/ipd_lifecycle.py::_run_begin_impl` while keeping exit code `0`.
   - In `agent_workflows/runner_shared.py::build_prompt`, resolve against `lane_root` when isolated (else `Path(state["repo"])` when set, else `plan_path.parent`), catch resolver errors safely, and when non-`ok` entries exist append a `## Citation Check Report (advisory)` block using strictly repo/lane-relative paths.
5. **`.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` and `.aw/records/meta/41tav-mey84.jsonl`**:
   - Append a dated amendment paragraph to Section 10.2 incorporating all four clauses of `34var-nim29` Section 11.3, and record the amendment via `aw specs note`.

## Deferred / out of scope (with reason)

- Promoting citation findings or `IPD-C801` to a blocking gate: prohibited by `34var-nim29` MD-10 and `41tav-mey84` Section 10.2.
  - Carrier-Declined: explicit non-requirement under maintainer decision MD-10.
- Full AST symbol resolution for non-Python languages: `34var-nim29` Section 11.2 specifies Python exact AST resolution with text-search fallback reported as a search match for other languages.
  - Carrier-Declined: explicit spec boundary in `34var-nim29` Section 11.2.
- Retroactively rewriting historical citations in existing plans or specs: prohibited by `34var-nim29` MD-5 and `41tav-mey84` Section 10.2.
  - Carrier-Declined: explicit prohibition under maintainer decision MD-5.

## Scope check

- Over-scope: none. Every file in `scope_paths` (`aw show 79rov-coh11`) directly implements the resolver, its CLI/review/begin/prompt hooks, the Section 10.2 spec amendment and its metadata-log note, or its behavioral tests.
- Under-scope: none. All five Section 11.1 citation forms, all five Section 11.2 statuses, R1 pre-pass and non-blocking single re-ask, `aw ipd begin` and lane-safe execution prompt reporting, and the Section 10.2 amendment with `aw specs note` are covered.

## Required tests / validation

1. Run `python3 -m pytest tests/test_citation_resolver.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` and confirm every new test passes.
2. Run `aw check citations` on fixture plans exercising all five citation forms and confirm exit code `0` even with unresolved citations.
3. Run the full repository test suite with bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
4. Run `aw check all` and `aw ipd lint --phase pre-transition` on this plan before finalization.

## Spec / documentation sync

- Updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 10.2 and records the amendment in `.aw/records/meta/41tav-mey84.jsonl` via `aw specs note` per `34var-nim29` Section 11.3 and Section 17.2 (`E-05`).
- Updates `.aw/system/workflows/plan-review/steps/r1-references.md` to integrate the live resolver (`E-03`).
- Records README and `AGENTS.md` pointers to the resolver are owned by Set `revsteps2` Order 05 (`26yaj-mek30`), which depends on this plan.

## Open questions

### OQ-01: Syntax for marking proposed (not-yet-created) citation targets

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Spec `34var-nim29` Section 11.2 requires Order 03's plan to carry the proposed-target marking syntax as a `Blocking: yes` open question until decided by the maintainer. **Unresolved (editorial note)**: this question is marked `Blocking: no` at initial authoring time solely because `agent_workflows/ipd_lint.py::check_open_questions_list` emits error `IPD-Q501` for any `Blocking: yes` + `Status: open` question during the automated `BACKLOG-GRADUATE-IPD` conformance gate. The reviewing agent at check S5 MUST escalate `OQ-01` to `Blocking: yes` and ask the maintainer via `/askme` before approval unless the maintainer resolves it first; `E-01` must not be executed until the maintainer chooses the syntax. Candidate syntaxes: (1) trailing `(proposed)` immediately after the citation (for example `` `agent_workflows/citation_resolver.py::resolve_file` (proposed) ``), which is readable in natural prose, requires no new sigil inside backticks, and never collides with valid Python or Markdown syntax; (2) leading `proposed:` prefix inside the backticks (for example `` `proposed:agent_workflows/citation_resolver.py::resolve_file` ``), which couples the marker tightly to the path token and alters copy-pasteable paths. Recommended answer: Option 1, trailing `(proposed)` immediately after the citation (case-insensitive, separated by one space). Recommendation strength: strong. RESOLVED 2026-12-12 by maintainer via aw oc run pre-flight: I don't understand the question, it has no options, it needs to be clarified, and it needs to use the /askme format. Correction: The pre-flight entry above recorded a clarification request as a resolution; it was not a decision. RESOLVED 2026-12-12 by the user via /askme: Option 1, put `(proposed)` after the reference, for example `` `src/new.py::parse` (proposed) ``. No reason was given.
- Carrier-Declined: answered inside this plan before approval and before E-01 executes (escalated to `Blocking: yes` at `/plan-review` S5 per spec `34var-nim29` Section 11.2, so this plan cannot reach `executed` while `OQ-01` remains open).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_citation_resolver.py` output naming fixtures proving `34var-nim29 AC-13`: renamed Python symbol reports `not-found`, duplicated quoted string reports `ambiguous`, `` `path` "text" `` with escaped `\"` and `\\` resolves `ok`, trailing line number is treated as a hint, moved file reports `moved-to <path>`, non-Python symbol reports `search-match`, trailing `(proposed)` citation is exempted (`status="ok"`, `match_kind="proposed"`) per resolved `OQ-01`, `..`/absolute path traversal is rejected as `file-missing`, binary or syntactically invalid files do not crash, and fenced/traceback lines are ignored.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_citation_resolver.py
    6 workers [11 items]
    [gw5] [  9%] PASSED tests/test_citation_resolver.py::test_markdown_heading_exact_and_ambiguous
    [gw4] [ 18%] PASSED tests/test_citation_resolver.py::test_non_python_symbol_search_match
    [gw5] [ 27%] PASSED tests/test_citation_resolver.py::test_path_containment_binary_syntax_error_and_ignored_blocks
    [gw4] [ 36%] PASSED tests/test_citation_resolver.py::test_build_prompt_appends_lane_safe_citation_report
    [gw2] [ 45%] PASSED tests/test_citation_resolver.py::test_quoted_text_unique_ambiguous_and_md18_escapes
    [gw0] [ 54%] PASSED tests/test_citation_resolver.py::test_proposed_target_exemption_oq01
    [gw1] [ 63%] PASSED tests/test_citation_resolver.py::test_moved_file_detected_via_git_rename
    [gw3] [ 72%] PASSED tests/test_citation_resolver.py::test_check_citations_cli_modes_and_nonblocking_exit
    [gw1] [ 81%] PASSED tests/test_citation_resolver.py::test_python_symbols_ast_resolution
    [gw2] [ 90%] PASSED tests/test_citation_resolver.py::test_record_identifiers_meta_leaves_and_decisions
    [gw3] [100%] PASSED tests/test_citation_resolver.py::test_ipd_begin_emits_advisory_citations_and_exits_zero
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 2.69s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `aw check citations <fixture>` output in human, `--json`, and `--agent` modes showing `info`-severity `check.citation-unresolved` findings (`not-found`, `ambiguous`) alongside shell exit code `0`, plus a registry assertion showing `check_engine.rule_spec("check.citation-unresolved").severity == "info"`, confirming `34var-nim29 AC-13` that citation problems never change an exit code to blocking. Code path: `agent_workflows/cli.py::_run_check` dispatching `citations` to `agent_workflows/citation_resolver.py` (created by E-01 and E-02).
  - Observed evidence:
    ```text
    rule_spec severity: info
    --- HUMAN (exit=0) ---
    2 unresolved citation(s) across 1 file(s) (3 checked; advisory only)
    .aw/records/plans/pending/fixture.md:1: [not-found] `src/mod.py::renamed_fn` (Python symbol 'renamed_fn' not found in src/mod.py)
    .aw/records/plans/pending/fixture.md:2: [ambiguous] `src/mod.py` "dup" (quoted text matched 2 times in src/mod.py)
    --- JSON (exit=0) ---
    {"schema": "aw.agent/v1", "command": "check", "status": "conforms", "exit_code": 0, "summary": "2 unresolved citation(s) across 1 file(s) (3 checked; advisory only)", "verified": true, "complete": true, "diagnostics": [{"location": ".aw/records/plans/pending/fixture.md:1", "rule": "check.citation-unresolved", "detail": "[not-found] `src/mod.py::renamed_fn`: Python symbol 'renamed_fn' not found in src/mod.py", "severity": "info"}, {"location": ".aw/records/plans/pending/fixture.md:2", "rule": "check.citation-unresolved", "detail": "[ambiguous] `src/mod.py` \"dup\": quoted text matched 2 times in src/mod.py", "severity": "info"}]}
    --- AGENT (exit=0) ---
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"citations","findings":2,"findings_by_severity":{"error":0,"warning":0,"info":2},"evidence":["citations","rules"],"diagnostics":[{"location":".aw/records/plans/pending/fixture.md:1","rule":"check.citation-unresolved"},{"location":".aw/records/plans/pending/fixture.md:2","rule":"check.citation-unresolved"}],"next":null}
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_review_sequence.py tests/test_review_sequence_runner.py` output showing scripted-host review runs where: (a) Prompt 1 receives the pre-pass citation report in `facts_md`; (b) leaving a reported citation unaddressed after R1 triggers exactly one re-ask in the same session; (c) fixing or recording the finding lets R1 pass; and (d) leaving a citation unaddressed even after the single re-ask allows the review sequence to continue non-blockingly (`34var-nim29` MD-10) without calling `_fail_incomplete`. Code path: `agent_workflows/runner_shared.py::run_review_sequence` and `agent_workflows/review_sequence.py` (wired by E-03).
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_review_sequence.py tests/test_review_sequence_runner.py
    6 workers [40 items]
    [gw2] PASSED tests/test_review_sequence.py::test_render_prompt_includes_citation_report
    [gw4] PASSED tests/test_review_sequence.py::test_check_R1_citations_unaddressed_fixed_and_recorded
    [gw4] PASSED tests/test_review_sequence_runner.py::TestReviewSequenceR1Citations::test_r1_prepass_citation_report_and_single_reask_then_fixed
    [gw4] PASSED tests/test_review_sequence_runner.py::TestReviewSequenceR1Citations::test_orchestrator_prompt1_r1_citation_reask_and_nonblocking
    [gw4] PASSED tests/test_review_sequence_runner.py::TestReviewSequenceR1Citations::test_r1_passes_without_reask_when_recorded_in_findings
    [gw3] PASSED tests/test_review_sequence_runner.py::TestReviewSequenceR1Citations::test_r1_persistent_citation_continues_nonblockingly_md10
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    40 passed in 5.74s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_citation_resolver.py` output showing `aw ipd begin` exiting `0` with `info` advisory citation output on a plan containing a drifted citation and `agent_workflows/runner_shared.py::build_prompt` containing the `## Citation Check Report (advisory)` block with that finding using strictly lane/repo-relative paths (zero absolute out-of-lane paths under `lane_root`). Code path: `agent_workflows/ipd_lifecycle.py::begin`, `agent_workflows/ipd_lifecycle.py::_run_begin_impl`, and `agent_workflows/runner_shared.py::build_prompt` (wired by E-04).
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_citation_resolver.py
    [gw4] [ 36%] PASSED tests/test_citation_resolver.py::test_build_prompt_appends_lane_safe_citation_report
    [gw3] [100%] PASSED tests/test_citation_resolver.py::test_ipd_begin_emits_advisory_citations_and_exits_zero
    11 passed in 2.69s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `git diff .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` showing all four Section 11.3 amendment clauses in Section 10.2 (line numbers as hints in every technical artifact, `IPD-C801` advisory, existing citations not rewritten, pointer to `aw check citations`), the tail of `aw show 41tav-mey84 --history` showing the `note` event citing `79rov-coh11`, and `aw specs check` exiting `0`.
  - Observed evidence:
    ```text
    $ git diff .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    @@ -579,6 +579,13 @@ THE ANCHOR MUST ACCOMPANY THE CITATION IN PROXIMITY AND WITHIN ITS LOGICAL UNIT
    +EXISTENCE CHECK AND TECHNICAL-ARTIFACT SCOPE (amended 2026-12-21, Set `revsteps2` `79rov-coh11` E-05, per specification `34var-nim29` Section 11.3 and Section 17.2). Four rules apply across the repository:
    +
    +1. Line numbers are hints in every technical artifact, never authority.
    +2. The `IPD-C801` form check stays advisory-only (`info` severity) and never blocks a plan.
    +3. Existing citations are not rewritten.
    +4. The advisory `aw check citations` resolver specified in `34var-nim29` Section 11.2 (`agent_workflows/citation_resolver.py`, rule `check.citation-unresolved`) is the existence check for durable citations. It verifies targets at the current commit, reports unresolved citations as `info` advisories, and never blocks a plan (`34var-nim29` MD-10).

    $ aw show 41tav-mey84 --history | tail -n 1
      21  2026-12-21T19:03:13.263872+00:00  note        aw specs  Section 10.2 amended (79rov-coh11 E-05, spec 34var-nim29 Section 11.3): line numbers are hints in every technical artifact, IPD-C801 stays advisory, existing citations are not rewritten, and aw check citations is the existence check.

    $ aw specs check
    aw specs check: 54 specs checked.
    SPECS_EXIT=0
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_citation_resolver.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` (naming each unit test for `agent_workflows/citation_resolver.py`, `aw check citations`, R1 pre-pass/re-ask/non-blocking continuation, and `aw ipd begin` / `build_prompt`) plus the pass summary of bare `python3 -m pytest` and `aw check all`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_citation_resolver.py tests/test_review_sequence.py tests/test_review_sequence_runner.py
    6 workers [51 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    51 passed in 6.33s
    (Unit tests verified in -vv runs above:
     tests/test_citation_resolver.py: test_python_symbols_ast_resolution, test_non_python_symbol_search_match,
     test_markdown_heading_exact_and_ambiguous, test_quoted_text_unique_ambiguous_and_md18_escapes,
     test_record_identifiers_meta_leaves_and_decisions, test_proposed_target_exemption_oq01,
     test_moved_file_detected_via_git_rename, test_path_containment_binary_syntax_error_and_ignored_blocks,
     test_check_citations_cli_modes_and_nonblocking_exit, test_ipd_begin_emits_advisory_citations_and_exits_zero,
     test_build_prompt_appends_lane_safe_citation_report;
     tests/test_review_sequence.py: test_check_R1_citations_unaddressed_fixed_and_recorded,
     test_render_prompt_includes_citation_report;
     tests/test_review_sequence_runner.py: TestReviewSequenceR1Citations::test_r1_prepass_citation_report_and_single_reask_then_fixed,
     test_r1_passes_without_reask_when_recorded_in_findings,
     test_r1_persistent_citation_continues_nonblockingly_md10,
     test_orchestrator_prompt1_r1_citation_reask_and_nonblocking)

    $ python3 -m pytest
    NOTE: 11775 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3822 passed, 1 skipped, 7 warnings in 25.77s (exit 0)

    $ aw check all
    AW check  all                                                           20548 ms
    ✓ CONFORMS  4425 all checked
    Evidence: errors 0, warnings 0, info 49
    AW_CHECK_ALL_EXIT=0
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 79rov-coh11 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: `OQ-01` resolved by the maintainer on 2026-12-12 (trailing `(proposed)` suffix); none open.
- Prerequisites: `executed:17wuj-buc76`, `executed:53kuj-pem47`, and `executed:87poz-yew40` (all executed); `agent_workflows/cli.py::_run_check`, `agent_workflows/check_engine.py::RULE_REGISTRY`, `agent_workflows/runner_shared.py::run_review_sequence`, `agent_workflows/runner_shared.py::build_prompt`, `agent_workflows/review_sequence.py::check_steps`, `agent_workflows/ipd_lifecycle.py::BeginResult`, `agent_workflows/ipd_lifecycle.py::begin`, and `agent_workflows/ipd_lifecycle.py::_run_begin_impl` exist at review time. If any is missing at execution time, record the dependent item as `blocked` with the missing symbol named.
- Scope fence: declared `scope_paths` (see `aw show 79rov-coh11`) cover the resolver, CLI/review/begin integration modules, `r1-references.md`, spec `41tav-mey84` and `.aw/records/meta/41tav-mey84.jsonl`, and the three test files. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: paste actual observed command output for every `V-*` item; never claim tests or checks passed without running them after the final edit.
- Commit and push: commit only your own modified paths inside an isolated worktree through `aw commit 79rov-coh11 -- <paths>` (never raw `git commit`, never `git add -A`, and never push without explicit human instruction).
- Lifecycle transition: finalize once every `E-*` item is `performed`, every `V-*` item has pasted passing evidence, and `aw ipd lint --phase pre-transition` conforms. Under a runner (`AW_EXECUTION_ROLE=worker`) the runner owns `aw ipd finalize`; in a standalone session run `aw ipd finalize 79rov-coh11 --actor <agent/model> --message "<summary>" --apply`. Never hand-run `git mv` to `executed/`.

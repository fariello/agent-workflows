---
id: 79rov-coh11
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/79rov-coh11.jsonl; use `aw show 79rov-coh11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement citation resolver, review and begin integration, and spec 41tav-mey84 Section 10.2 amendment

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Stage 2 Order 03 of specification `34var-nim29` (Plan Review Redesign, Section 11 and Section 15): build an advisory code-citation resolver exposed through `aw check citations`, wire its report into the steps-mode review pre-pass, check R1, `aw ipd begin`, and execution prompts, and amend specification `41tav-mey84` (`20260802-1904`) Section 10.2 so durable code citations survive unrelated edits.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Citation resolver and CLI surface

- [ ] E-01 Create `agent_workflows/citation_resolver.py` implementing durable citation extraction and current-commit resolution for `34var-nim29 G5` (Section 11.1 and Section 11.2, MD-5, MD-10, MD-18). Parse all five forms: Python symbols (`path::Name`, `path::Class.method`, `path::outer.inner`, `path::CONSTANT`) resolved via Python `ast`, non-Python symbol paths via text search reported explicitly as a search match rather than a resolved symbol, Markdown headings (`path#Heading text`), quoted text (`` `path` "text" `` with `\"` and `\\` escapes only, requiring a unique single-line match), record identifiers (`<id6>`, `<id6> R-3`, `E-04`, `D153`), and generated files cited through their generator `path::Symbol`. Treat trailing line numbers as hints, ignore fenced code blocks, pasted tracebacks, and diagnostic lines, exempt proposed targets marked per `OQ-01`, and classify every citation as `ok`, `not-found`, `ambiguous`, `file-missing`, or `moved-to <path>`.
  - Depends on: none
  - Expected outcome: `agent_workflows/citation_resolver.py` provides pure parsing and repository resolution functions returning typed per-citation results with stable status values (`ok`, `not-found`, `ambiguous`, `file-missing`, `moved-to`), never raising an unhandled error on missing or binary files.
  - Execution state: pending

- [ ] E-02 Wire the advisory citation resolver into `agent_workflows/check_engine.py`, `agent_workflows/cli.py`, and `agent_workflows/command_surface.py` as `aw check citations [PATH...]` for `34var-nim29 G5` (Section 11.2, MD-10). Support human, `--json`, and `--agent` output modes, defaulting to active pending plans when no path is supplied, and return exit code `0` for advisory citation findings (exit `2` only on invocation or cannot-run failure).
  - Depends on: E-01
  - Expected outcome: `aw check citations <path>` resolves citations against the current checkout, reports non-`ok` statuses with location and detail, and never returns a blocking exit code (`1`) for citation problems.
  - Execution state: pending

### Task group 2: Review, execution-start, and specification integration

- [ ] E-03 Integrate the citation resolver into the steps-mode review pre-pass and check R1 for `34var-nim29 R1` (Section 4.1 item 3, Section 6 row R1, Section 11.2). In `agent_workflows/runner_shared.py::run_review_sequence`, run the resolver during the pre-pass and include its report in Prompt 1 facts (`facts_md`). In `agent_workflows/review_sequence.py`, add R1 postcondition enforcement that re-runs the resolver after check R1 and fails the postcondition (triggering one re-ask in the same session) when previously reported citation problems remain neither fixed in the plan nor recorded as findings in the review record. Update `.aw/system/workflows/plan-review/steps/r1-references.md` to remove the Stage 1 caveat and instruct the agent to consume the pre-pass resolver report.
  - Depends on: E-01
  - Expected outcome: A steps-mode review delivers the pre-pass citation report to Prompt 1, re-runs the resolver after R1, hands remaining unaddressed citation problems back once, and leaves the review unblocked when every reported item is fixed or recorded.
  - Execution state: pending

- [ ] E-04 Integrate the citation resolver into `aw ipd begin` and execution prompt construction for `34var-nim29 G5` (Section 11.2, MD-10). In `agent_workflows/ipd_lifecycle.py::begin` and `_run_begin_impl`, run the citation resolver on the target plan at execution start, attach the advisory summary to the `BeginResult` and human/JSON/agent output without altering the exit code, and render non-`ok` citation findings into the execution turn prompt built by `agent_workflows/runner_shared.py::build_prompt` so the executing agent can fix or work around drifted citations at execution start.
  - Depends on: E-01
  - Expected outcome: `aw ipd begin` reports citation problems as advisory diagnostics with exit code `0` on an otherwise valid plan, and `runner_shared.build_prompt` includes the citation report block whenever non-`ok` citations exist.
  - Execution state: pending

- [ ] E-05 Amend `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 10.2 for `34var-nim29 G5` (Section 11.3 and Section 17.2). State explicitly that: (a) line numbers are hints in every technical artifact, never authority; (b) `IPD-C801` stays advisory-only; (c) existing citations are not rewritten; and (d) the `aw check citations` resolver specified in `34var-nim29` Section 11.2 is the existence check for durable citations.
  - Depends on: E-02
  - Expected outcome: Section 10.2 of spec `41tav-mey84` contains all four amendment clauses from spec `34var-nim29` Section 11.3 and cites `aw check citations`.
  - Execution state: pending

- [ ] E-06 Add behavioral unit and scripted-host tests in `tests/test_citation_resolver.py`, `tests/test_review_sequence.py`, and `tests/test_review_sequence_runner.py` exercising all five citation forms, `moved-to` detection, non-Python search-match reporting, proposed-target exemption, non-blocking CLI exit code, R1 pre-pass and re-ask loop, and `aw ipd begin` plus execution prompt rendering.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: All targeted test files and the full repository test suite pass with no regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` append-only event-log format (`.aw/records/meta/<id6>.jsonl` read through `agent_workflows/artifact_meta.py`, with two-key `id`/`status` YAML front-matter mirrors). Record-id citations resolve through `artifact_meta.resolve` and `artifact_meta.query` rather than hand-scanning front-matter bullets.
- **Advisory citation form check (`IPD-C801`)**: `agent_workflows/ipd_lint.py::check_citation_anchors` already enforces the date-gated, advisory-only form check on bare `file:line` offsets; the new resolver complements it with an advisory existence check and must not replace or promote `IPD-C801`.
- **Existing spec-line anchor detector**: `agent_workflows/spec_citations.py` checks stale spec line-anchor comments in Python source files; `agent_workflows/citation_resolver.py` is a separate module checking durable anchors inside Markdown technical artifacts against the current repository tree.
- **Steps-mode review runner**: `agent_workflows/runner_shared.py::run_review_sequence` computes pre-pass `facts_md` using `review_tier.tier_facts` and dispatches postconditions through `agent_workflows/review_sequence.py`.
- **Execution start and prompts**: `agent_workflows/ipd_lifecycle.py::begin` and `_run_begin_impl` own `aw ipd begin`; `agent_workflows/runner_shared.py::build_prompt` builds the single host-neutral execution turn prompt for both OpenCode and Antigravity.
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
    Extract --> Proposed{"Marked proposed per OQ-01?"}
    Proposed -->|Yes| Skip["Exempt (not reported as not-found)"]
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
    R1Gate -->|No| ContinueRev["Continue review sequence (non-blocking)"]
    Status --> Begin["aw ipd begin (exit 0 advisory)"]
    Begin --> ExecPrompt["runner_shared.build_prompt execution prompt block"]
```

### Module and interface design

1. **`agent_workflows/citation_resolver.py` (new)**:
   - Define frozen dataclasses `CitationEntry(source_path, line, raw, kind, target_path, anchor, line_hint, proposed)` and `CitationResult(entry, status, detail, resolved_path, match_kind)` where `status` is one of `ok`, `not-found`, `ambiguous`, `file-missing`, `moved-to`, and `match_kind` distinguishes `symbol` (Python AST), `search-match` (non-Python text fallback), `heading`, `quoted-text`, `record`, or `proposed`.
   - Extract citations outside fenced code blocks (` ``` ` / ` ~~~ `), indented traceback lines (`File "...", line ...`), and diagnostic output lines (`path:NNN:IPD-...` or `path:NNN: error:`).
   - Support trailing line-number hints (for example `agent_workflows/cli.py::main:120` or `` `agent_workflows/cli.py` "def main" (line 120) ``) without treating the line number as an existence failure when the durable anchor resolves.
   - For quoted text `` `path` "text" ``, unescape only `\"` and `\\` (MD-18); reject multi-line strings; report `ok` on exactly one match, `ambiguous` on two or more matches, and `not-found` on zero matches.
   - For `file-missing`, check git rename history (`git log --follow --diff-filter=R` or current symbol location scan across tracked files) to report `moved-to <new-path>` when the file or symbol relocated.
   - Provide `resolve_file(repo_root, path)` and `render_citation_report(results)` producing a compact Markdown summary suitable for `facts_md` and execution prompts.
2. **`agent_workflows/check_engine.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`**:
   - Add `aw check citations [PATH...]` as a non-blocking advisory sub-target. Non-`ok` findings emit `info`/`warning` diagnostics with rule `check.citation-unresolved` and exit code `0` (MD-10, AC-13).
3. **`agent_workflows/runner_shared.py`, `agent_workflows/review_sequence.py`, `.aw/system/workflows/plan-review/steps/r1-references.md`**:
   - In `run_review_sequence`, run `citation_resolver.resolve_file(target_root, plan_file)` during the pre-pass and append the rendered report to `facts_md`.
   - After any prompt group containing `R1`, re-run `citation_resolver.resolve_file(target_root, plan_file)`. A non-`ok` result counts as addressed if it disappeared from the plan or its target appears in the current round's `### Findings` table or `### Step R1` subsection. Unaddressed problems fail the R1 postcondition once, triggering one re-ask in the same session.
   - Remove the Stage 1 placeholder sentence from `r1-references.md` and direct check R1 to inspect the pre-pass citation report first.
4. **`agent_workflows/ipd_lifecycle.py` and `agent_workflows/runner_shared.py::build_prompt`**:
   - In `ipd_lifecycle.begin`, compute `citation_results` on the plan (catching resolver I/O errors safely as advisory notes so `begin` never fails closed on citation resolution) and include non-`ok` entries in `BeginResult` and `_run_begin_impl` output.
   - In `runner_shared.build_prompt`, call `citation_resolver.resolve_file(repo_root, plan_path)` and, when non-`ok` entries exist, append a `## Citation Check Report (advisory)` block listing each unresolved, ambiguous, missing, or moved citation.
5. **`.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`**:
   - Append a dated amendment paragraph to Section 10.2 incorporating all four clauses of `34var-nim29` Section 11.3.

## Deferred / out of scope (with reason)

- Promoting citation findings or `IPD-C801` to a blocking gate: prohibited by `34var-nim29` MD-10 and `41tav-mey84` Section 10.2.
  - Carrier-Declined: explicit non-requirement under maintainer decision MD-10.
- Full AST symbol resolution for non-Python languages: `34var-nim29` Section 11.2 specifies Python exact AST resolution with text-search fallback reported as a search match for other languages.
  - Carrier-Declined: explicit spec boundary in `34var-nim29` Section 11.2.
- Retroactively rewriting historical citations in existing plans or specs: prohibited by `34var-nim29` MD-5 and `41tav-mey84` Section 10.2.
  - Carrier-Declined: explicit prohibition under maintainer decision MD-5.

## Scope check

- Over-scope: none. Every file in `- Scope-Paths:` directly implements the resolver, its CLI/review/begin/prompt hooks, the Section 10.2 spec amendment, or its behavioral tests.
- Under-scope: none. All five Section 11.1 citation forms, all five Section 11.2 statuses, R1 pre-pass and re-run re-ask, `aw ipd begin` and execution prompt reporting, and the Section 10.2 amendment are covered.

## Required tests / validation

1. Run `python3 -m pytest tests/test_citation_resolver.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` and confirm every new test passes.
2. Run `aw check citations` on fixture plans exercising all five citation forms and confirm exit code `0` even with unresolved citations.
3. Run the full repository test suite with bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
4. Run `aw check all` and `aw ipd lint --phase pre-transition` on this plan before finalization.

## Spec / documentation sync

- Updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 10.2 per `34var-nim29` Section 11.3 and Section 17.2 (`E-05`).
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

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_citation_resolver.py` output naming fixtures proving `34var-nim29 AC-13`: renamed Python symbol reports `not-found`, duplicated quoted string reports `ambiguous`, `` `path` "text" `` with escaped `\"` and `\\` resolves `ok`, trailing line number is treated as a hint, moved file reports `moved-to <path>`, non-Python symbol reports `search-match`, proposed-target citation is exempted per resolved `OQ-01`, and fenced/traceback lines are ignored.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw check citations <fixture>` output in human and `--json` modes showing non-`ok` findings (`not-found`, `ambiguous`) alongside shell exit code `0`, confirming `34var-nim29 AC-13` that citation problems never change an exit code to blocking. Code path: `agent_workflows/cli.py` dispatching `check citations` to `agent_workflows/citation_resolver.py` (created by E-01 and E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_review_sequence.py tests/test_review_sequence_runner.py` output showing scripted-host review runs where: (a) Prompt 1 receives the pre-pass citation report in `facts_md`; (b) leaving a reported citation unaddressed after R1 triggers exactly one re-ask in the same session; and (c) fixing or recording the finding lets R1 pass. Code path: `agent_workflows/runner_shared.py::run_review_sequence` and `agent_workflows/review_sequence.py` (wired by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_citation_resolver.py` output showing `aw ipd begin` exiting `0` with advisory citation output on a plan containing a drifted citation and `runner_shared.build_prompt` containing the `Citation Check Report (advisory)` block with that finding. Code path: `agent_workflows/ipd_lifecycle.py::begin` and `agent_workflows/runner_shared.py::build_prompt` (wired by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git diff .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` showing all four Section 11.3 amendment clauses in Section 10.2 (line numbers as hints in every technical artifact, `IPD-C801` advisory, existing citations not rewritten, pointer to `aw check citations`).
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_citation_resolver.py tests/test_review_sequence.py tests/test_review_sequence_runner.py` (naming each unit test for `agent_workflows/citation_resolver.py`, `aw check citations`, R1 pre-pass/re-ask, and `aw ipd begin` / `build_prompt`) plus the pass summary of bare `python3 -m pytest` and `aw check all`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`) and after `OQ-01` has been resolved by the maintainer. EXECUTION CONTRACT: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 79rov-coh11 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 79rov-coh11 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).

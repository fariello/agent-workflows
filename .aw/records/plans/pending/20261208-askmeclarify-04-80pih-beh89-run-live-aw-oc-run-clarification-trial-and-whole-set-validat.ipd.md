---
id: 80pih-beh89
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/80pih-beh89.jsonl; use `aw show 80pih-beh89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Run live aw oc run clarification trial and whole-Set validation for askmeclarify

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Satisfy `14maq-vav20` acceptance evidence items 6 and 7 on the completed Set `askmeclarify` (after children `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` reach `executed`). This implementation plan document (IPD) runs at least one real `aw oc run` trial in a disposable scratch repository with a fixture plan that causes the live worker model to raise a human question. It captures the rendered terminal question and `<run_dir>/answers.md` excerpt, answers once with a clarification request, and resumes the run to capture the linked rewritten question. Finally, it reports any model deviation from the directive honestly, removes the scratch repository, and runs whole-Set repository validation (`python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Preflight and disposable trial bed

- [ ] E-01 Verify prerequisite Set completion and live OpenCode host reachability, and prepare a disposable scratch repository outside this checkout (`14maq-vav20` acceptance item 6).
  - Depends on: none
  - Expected outcome:
    - Confirm children `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` are `executed` via `aw ipd board --set askmeclarify --status executed` (bare `aw ipd board` shows pending and reusable plans only).
    - Check `opencode --version` and confirm the live OpenCode model host can execute a real `aw oc run` from the current environment. If running inside an unattended lane or environment where live `opencode` execution is unavailable or forbidden, STOP immediately, do NOT fabricate trial outputs, mark remaining trial items `blocked`, and record a `proposal` with `kind: "needs-attended"` and `size: "small"` so the maintainer runs this trial in an attended session.
    - When live `opencode` is available, create a disposable git repository under a temporary directory (for example `mktemp -d`) and install minimal `.aw` scaffolding. Plant one small approved fixture plan whose task requires a genuine product preference with no approved decision rule in the scratch repository so the live model must raise a human `aw.question/v2` blocking question rather than guessing. Never create or commit fixture files inside this repository.
  - Execution state: pending

### Task group 2: Live `aw oc run` question and clarification trial

- [ ] E-02 Run a real `aw oc run` against the disposable fixture plan so the live worker raises a human question, and capture the rendered terminal question and `<run_dir>/answers.md` excerpt (`14maq-vav20` acceptance item 6).
  - Depends on: E-01
  - Expected outcome:
    - Run `aw oc run <fixture-id6> --unattended --no-validate --repo <scratch-repo>` (or interactive `aw oc run --no-validate --repo <scratch-repo>` if attended) until the worker parks `awaiting-human` with a schema-valid `aw.question/v2` question in `<run_dir>/questions/`.
    - Capture the rendered terminal question output via `aw runs answer <run-id> --dir <scratch-repo> --no-interactive` (or the live drain box) and capture the relevant excerpt of `<run_dir>/answers.md`.
    - Verify and record whether the live model followed `.aw/system/workflows/askme/askme.md` and `.aw/system/workflows/technical-writing/technical-writing.md` (plain language, artifact restatement, clear options, factual recommendation, ASD-STE100 style, `allow_free_text: true`), explicitly noting every case where the live model did not follow the directive.
  - Execution state: pending
- [ ] E-03 Answer the parked question once with a clarification request, resume with `aw oc run resume`, and capture the linked rewritten question and `<run_dir>/answers.md` excerpt (`14maq-vav20` acceptance item 6).
  - Depends on: E-02
  - Expected outcome:
    - Record a clarification request (for example `"I do not understand what option 2 changes or which files it affects. Please explain in plain language."`) through `<run_dir>/answers.md` or `aw runs answer <run-id> --group <group-id> --answer "..." --dir <scratch-repo>`.
    - Run `aw oc run resume <run-id> --unattended --no-validate --repo <scratch-repo>` so the live model receives `build_answer_notice` with the classification directive and quoted clarification request.
    - Capture the rendered rewritten question (showing `Earlier exchange` linked to the original question), the updated `<run_dir>/answers.md` excerpt, and any `question-clarification-reasked` event in `events.jsonl`.
    - Explicitly report any case where the live model failed to treat the reply as a clarification request, guessed a decision, omitted missing context, or omitted `clarifies_question_id` (noting whether the runner's local-QID fallback linked it). Remove the disposable scratch repository after capturing outputs (including on error paths so no temporary repository is left behind).
  - Execution state: pending

### Task group 3: Whole-Set validation

- [ ] E-04 Run final whole-Set verification on this repository (`python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`) and verify the working tree holds no leftover scratch artifacts (`14maq-vav20` acceptance item 7).
  - Depends on: E-03
  - Expected outcome:
    - Bare `python3 -m pytest` passes with zero failures across the routine suite.
    - `aw check` and `aw check meta` pass with zero errors.
    - `aw sanitize --agent` reports zero local-path or session-id leaks in the pasted trial evidence (all temporary paths redacted to relative or symbolic labels such as `<scratch-repo>`).
    - `git status --short` confirms no disposable trial files entered this repository.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Backlog `14maq-vav20` acceptance item 6 requires a real `aw oc run` live trial pasting the rendered terminal question, the `answers.md` excerpt, a clarification request reply, the rewritten question, and an honest report of any live-model non-compliance (noting that instructions cannot guarantee model compliance, so the automated schema check in child `11raf-mek32` is the enforced boundary).
- Executed live-trial precedent `43qag-vaz74` ("Run live /askme interactive trials per host/model and record the actual question fields") uses a disposable checkout outside the tracked repository, removes it before closeout, and runs `aw sanitize --agent` so no machine-local absolute paths or session identifiers enter committed plan evidence.
- In `agent_workflows/runner_shared.py::build_prompt`, when an IPD requires a live interactive or model-backed trial that an unattended lane cannot perform, the worker records a `proposal` with `kind: "needs-attended"` and `size: "small"` rather than fabricating evidence.
- Cite code by symbol (`module::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Automated fake-worker tests in children `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` prove deterministic schema, rendering, and runner loop behavior, but cannot observe how a real OpenCode model responds to the new directives and clarification notice. | Dedicate this final child plan to the live `aw oc run` trial and whole-Set validation so children 01 through 03 execute autonomously without waiting on live model availability. |
| F-2 | Pasting raw terminal scrollback or `answers.md` excerpts from a temporary directory can leak machine-local absolute paths or session IDs. | Redact scratch paths to `<scratch-repo>` and run `aw sanitize --agent` before committing recorded evidence. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    P["E-01: Verify children 01..03 executed and opencode reachable"] --> Q{"Live opencode available?"}
    Q -->|No| NA["Stop honestly and record needs-attended proposal (no fabricated evidence)"]
    Q -->|Yes| S["Create disposable scratch repo with fixture plan"]
    S --> R1["E-02: Run real aw oc run -> capture terminal box and answers.md"]
    R1 --> R2["E-03: Submit clarification request -> aw oc run resume -> capture linked rewritten question"]
    R2 --> CL["Report any model non-compliance and remove scratch repo"]
    CL --> V["E-04: Run python3 -m pytest, aw check, aw check meta, aw sanitize --agent"]
```

1. Verify prerequisite children `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` are `executed`, check live `opencode` availability, and set up a disposable scratch repo (E-01).
2. Run a real `aw oc run` trial and capture the rendered terminal question and `answers.md` excerpt (E-02).
3. Submit a clarification request, resume with `aw oc run resume`, capture the linked rewritten question and any model deviations, and delete the scratch repo (E-03).
4. Run bare `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`, pasting all evidence into `V-01` through `V-04` (E-04).

## Deferred / out of scope (with reason)

- Fixing any new live-model prompt-compliance defect discovered during E-02 or E-03 is out of scope for this verification plan; if observed, file a separate follow-up backlog item via `aw backlog new` with the pasted trial observation.
  - Carrier-Declined: contingent on live-trial outcome; no defect is assumed in advance.

## Scope check

- Over-scope: none. This plan modifies no production code or test files; it records live-trial and whole-Set validation evidence in this plan document only.
- Under-scope: none. Acceptance items 6 and 7 of backlog `14maq-vav20` are fully covered.

## Required tests / validation

- Live `aw oc run` trial in a disposable scratch repository (E-02, E-03)
- `python3 -m pytest` (routine suite)
- `aw check` and `aw check meta`
- `aw sanitize --agent`

## Spec / documentation sync

N/A. This plan executes a live verification trial and records observed evidence without modifying specifications or documentation.

## Open questions

### OQ-01: What should happen if an unattended runner dispatches this plan in an environment without live nested `opencode` access?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Do not fabricate trial output. Per the runner execution contract in `agent_workflows/runner_shared.py::build_prompt`, record a `proposal` with `kind: "needs-attended"` and `size: "small"` so the maintainer executes this final trial plan in an attended environment while children `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` remain cleanly merged on `main`. RESOLVED 2026-12-08 by evidence: `agent_workflows/runner_shared.py::build_prompt` (`needs-attended` rule) and executed precedent `43qag-vaz74`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw ipd board --set askmeclarify --status executed` confirming children `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` are `executed`, plus `opencode --version` and confirmation that the disposable scratch repo was created outside this checkout (with `<scratch-repo>` redaction).
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste the sanitized rendered terminal question box and `<run_dir>/answers.md` excerpt produced by the real `aw oc run` trial (via `aw runs answer <run-id> --dir <scratch-repo> --no-interactive` and `<run_dir>/answers.md`), plus an explicit note stating whether the live model followed every directive item or where it deviated.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste the submitted clarification request text, the sanitized rendered rewritten question box (showing `Earlier exchange` linkage) and `<run_dir>/answers.md` excerpt produced by `aw oc run resume`, the `question-clarification-reasked` event line if emitted, an explicit report of any live-model deviation, and confirmation that the disposable scratch repo was removed.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual outputs of bare `python3 -m pytest` (routine suite passing), `aw check` (exit 0), `aw check meta` (exit 0), `aw sanitize --agent` (0 leaks), and `git status --short` confirming no scratch artifacts remain.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

- **Preconditions:** Do not execute before human approval (`status: approved`), completion of prerequisites `11raf-mek32`, `82wat-baz56`, and `80zoc-hij59` (`executed`), and with all blocking open questions resolved. If live nested `opencode` is unavailable in an unattended lane, stop honestly without fabricating trial outputs and record a `proposal` with `kind: "needs-attended"` and `size: "small"`.
- **Isolation and scope fence:** Execute inside an isolated git worktree; never edit `main` directly, and keep all disposable trial files strictly outside this repository. Declared `scope_paths` live in `.aw/records/meta/80pih-beh89.jsonl` (`aw show 80pih-beh89`). If execution legitimately modifies an undeclared path or leaves a declared path untouched, complete the work and supply `--scope-reason` or `--scope-ack` at finalization rather than stopping over a scope question.
- **Verification honesty (hard MUST):** Run every required validation command and paste the actual, verbatim sanitized output into each `Observed evidence:` field; never fabricate, summarize, or paraphrase command output.
- **Commits and push:** Verify `git diff --cached --name-only` and commit only task-modified paths through `aw commit 80pih-beh89 -- <paths>`. Never push (`pushed=false`).
- **Lifecycle transition:** This plan is not complete until finalized through `aw ipd finalize 80pih-beh89 --apply`. When invoked by a runner with self-finalize enabled, the runner owns `aw ipd begin` and `aw ipd finalize` (do not run them inside the worker turn); when executed manually or standalone, the executor runs `aw ipd begin 80pih-beh89` before editing and `aw ipd finalize 80pih-beh89 --apply` after all `V-*` items pass. Never move the plan file manually with `git mv`.

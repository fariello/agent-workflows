---
id: 99caw-gin82
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99caw-gin82.jsonl; use `aw show 99caw-gin82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix lifecycle finalize/begin, OQ v2 bypass, receipt regex, and sync rollback bugs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent a reusable plan from starting with invalid dependencies. Check each plan's own Git commits at completion. Reject obsolete question blocks and unsafe file references without rejecting valid evidence. Keep a plan and its highest assigned action number consistent when synchronization fails. The bug audit `20261231-183550` assigns these five defects to this plan.

The review requires five replacement plans. Carry each fix, its tests and its validation together. The following diagram shows the shared checks.

```mermaid
classDiagram
    Lifecycle --> DependencyEvaluator : check reusable plan
    Lifecycle --> CommitVerifier : compare owned paths
    PlanLint --> Questions : read question sources
    StatusSetter --> Questions : read question sources
    StatusSetter --> PlanLint : apply question rules
    PlanLint --> ReceiptParser : validate evidence
    PlanSync --> MetadataLog : record highest action number
```

The recovery path below applies to both synchronization branches.

```mermaid
flowchart TD
    A["Prepare and preview changes"] --> B{"Ready to write?"}
    B -->|No| C["Leave both records unchanged"]
    B -->|Yes| D["Save original bytes and replace plan"]
    D --> E{"Number to record?"}
    E -->|No| F["Keep new plan"]
    E -->|Yes| G{"Did the log commit?"}
    G -->|Yes| F
    G -->|No| H{"Plan still matches this write?"}
    G -->|Uncertain| I["Check log and report any unresolved conflict"]
    H -->|Yes| J["Restore original bytes and report failure"]
    H -->|No| K["Preserve newer edit and report conflict"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Lifecycle gate fixes

- [ ] E-01 Separate the two lifecycle fixes in the replacement plans.

  - For reusable starts (BUG-02), change `agent_workflows/ipd_lifecycle.py::begin` to reject dependency findings unless their severity is `warning` or `info`. Keep the later check that each prerequisite is satisfied.
  - For older plans with an empty list of declared paths (BUG-09), change `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl`. Only when the receipt has empty `scope_paths`, subtract `set(trailered.foreign_paths) - set(trailered.paths)` from `committed_owned`. Keep the existing exclusion for paths with unknown ownership. Preserve the full audit, checks on shared paths, ancestry checks and the verifier for declared paths.
  - Depends on: none
  - Expected outcome: An empty severity blocks the reusable start before it writes a receipt. A sibling's separate commit no longer fails the commit check for an older plan. A sibling cannot supply required work on a declared path.
  - Action receipt:
  - Execution state: pending

### Task group 2: Open questions v2, receipt parsing, and sync atomicity

- [ ] E-02 Close the question format bypass (BUG-10). In `agent_workflows/open_questions.py::unified_open_questions`, retain evidence of legacy Markdown blocks, including their lines and owners, when a structured question has the same ID. Preserve one effective question with the structured status and resolution. In the replacement plan, declare the shared diagnostic consumer `agent_workflows/ipd_lint.py::check_open_questions_list`. Check the retained evidence for format and non-human owners only when `enforce_v2` applies. Reuse the existing date rule and both callers. Do not add a second status check or change how other records resolve questions.
  - Depends on: none
  - Expected outcome: On or after the configured date, lint and both status commands report `IPD-Q503` for a matching legacy block. They also identify a prohibited owner. Earlier plans retain their existing resolution behavior.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Correct both the whole-input and per-token checks in `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` (BUG-11). Recognize action labels and literal text in unambiguous positions. Exempt only the pattern argument of a recognized search command from the leading slash check. Inspect file operands and ambiguous tokens in both inline and backticked commands. Keep traversal, control character, network path and drive path checks. Preserve URL handling, the original command token and the requirement for concrete evidence. Never run a command while parsing it.
  - Depends on: none
  - Expected outcome: Accept `receipt:ev-1; E:01`, `cmd:echo a:b` and `cmd:grep -E /foo/bar agent_workflows/x.py`. Reject real absolute path arguments even beside a valid receipt or pattern.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Recover from a failed action number update (BUG-12) in `agent_workflows/ipd_authoring.py::run_sync`. Share the apply logic between normal writes and writes that assign a missing plan ID. Keep the latter inside the allocation lock. Prepare from the current bytes and retain them before writing. Distinguish preview from the real metadata append. On an exception, check the authoritative log if the commit result is uncertain. If the append failed before commit or returned `committed=False`, restore the bytes atomically with `agent_workflows/artifact_core.py::atomic_write` in verbatim mode. Check for intervening edits before replacement and recovery. Preserve a newer edit or an uncertain result and report how to reconcile the records. Report both errors if recovery fails. Never undo a committed append because of a later warning.
  - Depends on: none
  - Expected outcome: A confirmed append failure returns exit code 2 and restores the exact prior plan unless recovery encounters a conflict or write error. A safe retry records one update. This covers handled errors, without promising atomicity across a process crash.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral tests for the five defects in `tests/test_ipd_lifecycle_bugs_bugaudit2.py`. Assign each set of cases below to the replacement plan for its fix. Use isolated repositories for Git and metadata operations. Inject failures at the dependency or metadata boundary when needed. Exercise the real commands or public operations and assert results, diagnostics and persistent state.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Each case distinguishes the defect from a valid control. Run the combined checks after the last change.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::Drift` defaults to an empty severity. The reusable start check applies its own warning policy.
- Git commits identify their plan with an `AW-Item` trailer. `agent_workflows/ipd_lifecycle.py::_trailer_owned_committed_paths` already separates owned, foreign and unknown paths.
- `agent_workflows/artifact_meta.py::append` returns `committed=False` on preview. A real append can commit with a warning. The log determines whether the highest allocated action number changed.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-02 | Medium | Low (functionality) | QA, runner operator | `agent_workflows/ipd_lifecycle.py::begin` (2716-2723) | The reusable start check skips dependency errors with empty severity. |
| BUG-09 | High | Low (functionality) | Maintainer, concurrent agent | `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl` (5364-5384) | Grandfathered `scope_paths=[]` plans fail `RUN-COMMIT-CONTENTS` on sibling `AW-Item:` commits. |
| BUG-10 | Medium | Low-Medium (functionality) | Plan author, reviewer | `agent_workflows/open_questions.py::unified_open_questions` (1138-1149) | `v2` entry replaces legacy Markdown entry before `IPD-Q503` runs. |
| BUG-11 | Medium | Low (functionality) | Executing agent, finalizer | `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` (2551-2556, 2738-2759) | Falsely rejects `E:01`, `cmd:echo a:b`, `cmd:grep -E /foo/bar`. |
| BUG-12 | Medium | Low-Medium (functionality) | Plan author, agent | `agent_workflows/ipd_authoring.py::run_sync` (1749-1759, 1858-1869) | Leaves mutated markdown on disk if watermark `_meta.append` fails. |

## Proposed changes (ordered, validatable)

1. Validate reusable prerequisites and separately correct commit ownership for empty scope (E-01).
2. Check legacy question evidence without reopening a resolved question (E-02).
3. Distinguish labels and patterns from file arguments at both safety checks (E-03).
4. Recover the previous plan after a confirmed failed log update (E-04).
5. Verify each fix and run the combined checks (E-05).

## Deferred / out of scope (with reason)

None.

## Scope check

- Keep status changes with the dependency plan `60hix-pos26`. Its setter already calls the shared question checker. The replacement for E-02 needs that checker in its scope in addition to the question reader.
- Preserve current behavior for one-off starts, commits with declared paths, older question records and successful synchronization. Leave metadata storage and locking policy unchanged.

## Required tests / validation

Run each relevant subset in its replacement plan. Run the following combined checks in the last child after integrating the fixes. Require zero failures and no type errors.

- `python3 -m pytest -v tests/test_ipd_lifecycle_bugs_bugaudit2.py tests/test_reusable_ipd_records.py tests/test_run_commit_contents.py tests/test_open_questions_gates.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_exec_evidence_checks.py tests/test_ipd_authoring.py`
- `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/open_questions.py agent_workflows/ipd_lint.py agent_workflows/ipd_schema.py agent_workflows/ipd_authoring.py tests/test_ipd_lifecycle_bugs_bugaudit2.py`
- `python3 -m pytest` for the core regression gate.

## Spec / documentation sync

No specification or command syntax changes are required. The runner specification `76hik-sih74` covers reusable source stability and commit ownership (`RUN-COMMIT-CONTENTS`). The question specification `95cah-bic45` and rule `IPD-Q503` govern structured questions. The plan specification `41tav-mey84` covers action numbering and evidence (`IPD-S409` and `IPD-S410`). The metadata specification `45xew-rij49`, section 4.3, defines the commit boundary. Preserve these contracts and existing error codes.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste named test results for both checks. Start a reusable plan that passes initial lint. Show `EXIT_FINDINGS`, the `check.ipd-dependency-findings-blocked` rule and detail, no receipt and unchanged source for an empty severity. Cover explicit errors, warnings and information with satisfied prerequisites, an unsatisfied prerequisite and a one-off control. For `finalize_precheck`, use real Git history and a valid older receipt with empty scope. Show passing `commit_contents` for owned and distinct sibling commits, retained shared paths and complete audit history. Verify that a declared path changed only by a sibling still fails as missing. Cover unknown trailers and invalid ancestry.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste named results for `aw ipd lint`, `aw ipd set to-review` and `aw set plans to-review`. Use a resolved structured question and a legacy block with the same ID on and after the cutover date. Check `IPD-Q503` for the block alone and the owner diagnostic for `executor` and `agent`. Require exit 1, the correction command and unchanged status and log. Verify that structured-only, earlier and unstamped controls retain normal behavior and resolution never reopens a question.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste named results for all three accepted examples, token values and evidence validation. Cover inline and backticked commands. Reject `cmd:cat /etc/passwd`, `cmd:grep -E pattern /etc/passwd`, `cmd:cat C:\foo\bar`, drive-relative file operands, network paths, traversal, control characters and valid evidence mixed with an unsafe path. Check URL and Git range controls. A label alone cannot prove execution.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste named `aw ipd sync --apply` results for both branches. Use a new action (`E-NEW`) that advances the number. For the locked branch, use an ID-less plan with a date anchor and a tracked metadata record for its path. Supply that record at the lookup boundary if necessary. An untracked ID-less file cannot identify the log before the write. Let preview succeed. Make the real append raise before commit and separately return `committed=False`. Show exit 2, exact original bytes including line endings and trailing spaces, unchanged log and a single increment on retry of the ordinary tracked case. Cover preview, ID-only updates, committed warnings, intervening edits and restore failure with both diagnostics.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual targeted and core pytest summaries and type-check output with exit codes. Identify the passing cases for each of the five defects and their controls. Explain any skipped checks.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Resolve all open questions and obtain explicit human approval after a fresh review of each replacement. Do not execute this rejected plan.
2. **Scope fence:** The original declaration covers `agent_workflows/ipd_lifecycle.py`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_authoring.py` and `tests/test_ipd_lifecycle_bugs_bugaudit2.py`. Declare each relevant subset and the E-02 consumer in its replacement. If work requires an extra path, make the edit and justify it with `--scope-reason` per path at finalization. Use `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for each check. Never claim an unrun test passed.
4. **Path-scoped commits:** Use `aw commit <plan> -- <paths>` with the executing plan's ID. Never push without explicit authorization.
5. **Lifecycle transition:** In a managed lane, report the results and let the runner finalize. Otherwise the executor runs `aw ipd finalize <plan> --actor <agent/model> --message "<summary>" --apply`.

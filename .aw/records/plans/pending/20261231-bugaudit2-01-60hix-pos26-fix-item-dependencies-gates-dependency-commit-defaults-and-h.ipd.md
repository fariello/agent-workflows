---
id: 60hix-pos26
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/60hix-pos26.jsonl; use `aw show 60hix-pos26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix Item-Dependencies gates, dependency commit defaults, and host plan alias

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent invalid plan dependencies from reaching review or being saved. Make dependency edits respect commit choices and use the metadata log beside the selected record. Keep the host planning shortcut limited to planning. The findings below track seven defects from the bug assessment `20261231-183550`.

A dependency is a condition on another record. The plan stores these conditions in `Item-Dependencies`. A coordinating plan (orchestrator) also checks its children before review.

```mermaid
flowchart TD
    A["Status change"] --> B["Evaluate stored or proposed dependencies"]
    C["Set dependencies"] --> D["Validate all proposed changes"]
    B --> E{"Blocking error?"}
    D --> E
    E -->|Yes| F["Refuse before writing"]
    E -->|No| G["Apply remaining checks before writing"]
    H["Remove dependencies"] --> I["Check removal without resolving deleted targets"]
    I --> G
    G -->|Successful dependency edit| J["Find the selected record's log and honor commit flags"]
    K["Host planning shortcut"] --> L{"Conflicting action?"}
    L -->|Yes| M["Refuse before dispatch"]
    L -->|No| N["Forward help or require planning"]
```

```mermaid
classDiagram
    class CommandLine
    class StatusSetter
    class DependencyEvaluator
    class OrchestratorReadiness
    class MetadataLog
    class HostRunner
    CommandLine --> StatusSetter : record commands
    StatusSetter --> DependencyEvaluator : proposed dependencies
    StatusSetter --> OrchestratorReadiness : coordinating plans
    StatusSetter --> MetadataLog : accepted changes
    CommandLine --> HostRunner : plan
```

## Detailed Implementation Checklist (TODO)

Mark each action performed only after doing the work. Record its receipt. Validate it separately. Execution states are `pending`, `blocked`, `failed`, and `performed`. Only `performed` permits completion. Keep one concern per action in the replacement plans. The review record for `60hix-pos26`, Step R6, maps this checklist to separate plans.

### Task group 1: Dependency gate evaluation and reader alignment

- [ ] E-01 Fix the status checks (BUG-01 and BUG-03) in `agent_workflows/status_set.py::validate_transition_allowed`. Evaluate dependencies for changes to `to-review`, `reviewed`, `approved`, and `auto-approved`, including absent fields. Use `agent_workflows/check_engine.py::evaluate_ipd_dependencies` with phase `review-readiness` and the selected plans. For either inline option (`--dependencies` or `--item-dependencies`), supply `overlay_states` keyed by the same path strings the graph uses. Copy the full state and its fields. Replace the dependency value with what `agent_workflows/status_set.py::_prepare_status_change` would save, including normalization and explicit clears. Keep the stored state intact. Check direct same-status overrides on these four statuses. Keep ordinary notes, draft placeholders and the dedicated repair commands independent of that check. Keep the proposed value available to the orchestrator check in E-02.
  - Depends on: none
  - Expected outcome: In `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl`, enforce the missing-field rule when a repository has a configured cutover. Cover new plans and older pending plans advancing to review. Preserve historical exemptions for repository scans and terminal records. The setter uses explicit severity first and resolves empty severity with `agent_workflows/check_engine.py::rule_spec`. Treat unknown failures as errors. Only `warning` and `info` findings may pass. Report the rule, `detail`, and remedy for each error, including cycles reported at another member. Refuse with exit 1 before writing. Preserve the evaluator's default strict check for targets with unresolved review findings.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix the dependency readers (BUG-06) in `agent_workflows/status_set.py::read_item_dependencies_value` and `agent_workflows/orchestrator_readiness.py::review_readiness`. Reuse the interpretation in `agent_workflows/ipd_lint.py::_format_state_meta_value`. For a missing value, null, or an empty list, honor `dependency_declaration` only for `none` or `unresolved`. Preserve concrete edges, including structured entries without `raw`. In `agent_workflows/status_set.py::run_set_command`, pass the proposed dependencies to the orchestrator check when supplied. Preserve other readiness and coverage checks.
  - Depends on: E-01
  - Expected outcome: Both readers distinguish an unresolved placeholder from an explicit declaration of no dependencies. On an orchestrator, a stored placeholder triggers `check.ipd-dependency-unresolved`. A valid inline replacement removes that reason for refusal without suppressing an independent finding.
  - Action receipt:
  - Execution state: pending

### Task group 2: Dependency mutation verbs and companion log resolution

- [ ] E-03 Fix dependency edits in `agent_workflows/status_set.py`. Keep these obligations separate in the replacement plans.
  1. For BUG-04, resolve and validate all selected plans before the first write in `agent_workflows/status_set.py::run_dependencies_set_command`. Evaluate one proposed graph with all canonical replacements. Reject self-dependencies, cycles, and `executed:` edges from live plans to superseded or not-executed plans. Reject `unresolved` for each of the four ready statuses in E-01. Keep draft placeholders legal. Preserve the existing target checks. Only missing targets and unavailable declared peers may use `--allow-dangling`, with a warning for each. Never exempt ambiguous or undeclared peers, or suppress another error in the same batch.
  2. For BUG-07, resolve `agent_workflows/status_set.py::_meta_context_for_record_path` first in `agent_workflows/status_set.py::_log_path_for_record`. Pass that context to `agent_workflows/status_set.py::_is_log_format_record` and derive the log path from the same records root.
  3. For BUG-05, pass the caller's commit options unchanged to `agent_workflows/status_set.py::_offer_self_commit` for both set and `agent_workflows/status_set.py::run_dependencies_remove_command`. Keep inner writes uncommitted. Preserve removal of broken edges and the `--if-present` behavior. Update dependency command help in `agent_workflows/cli.py::_build_parser_impl` for the exceptions and commit rules.
  - Depends on: E-01
  - Expected outcome: Invalid set requests exit 2 without changing any selected record. Successful changes use the selected records tree. Offer one scoped commit per affected Git root. In noninteractive mode commit only with `--commit` or human-mode `--yes`. In machine mode `--yes` only confirms. Respect `--no-commit` and `--dry-run`.
  - Action receipt:
  - Execution state: pending

### Task group 3: Host plan alias flag safety

- [ ] E-04 Fix the planning shortcut (BUG-08) in `agent_workflows/cli.py::expand_host_plan_argv` and its callers in `agent_workflows/cli.py::_dispatch`. Explain the action constraint in host plan help. Check every explicit action before the option terminator `--`, including `--action=value`. Reject a conflicting or missing action value before calling the runner. Keep a matching plan action. Forward genuine help unchanged. Preserve option values and literal arguments after the terminator. Place the plan action before the terminator so the runner parses it as an option. Do not insert a selector or a start subcommand.
  - Depends on: none
  - Expected outcome: Both dispatch paths report a conflict naming `--action` and exit 2 without launching a host. A normal request selects only planning. Use `--session=-h` as a real runner option. Keep `--message -h` as a forwarding test only. The OpenCode run parser does not declare `--message`.
  - Action receipt:
  - Execution state: pending

### Task group 4: Regression tests

- [ ] E-05 Pair each fix with its behavioral tests. Use `tests/test_ipd_dep_unresolved_gates.py` for BUG-01 and BUG-03 through BUG-07. Update both existing batch commit cases to request `--commit` explicitly and retain their one-commit assertions. Use `tests/test_codex_cli_surface.py` for BUG-08. Check the command results, saved state, Git history, and arguments received by a substitute runner. Use temporary repositories and isolated configuration. Do not launch live hosts.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Each replacement plan demonstrates its own behavior. The combined validation below covers all seven defects and checks every changed Python file.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::Drift` stores the explanation in `detail`. Its default severity is empty. The general check command also fails on warnings (`agent_workflows/artifact_core.py::drift_exit_code`). Status transitions allow warnings.
- The repository sets the dependency rule's start date in `cutovers.dependency_schema`. Read it through `agent_workflows/config.py::dependency_cutover_date`. Do not assume that every repository has set a date.
- Keep evidence reproducible. Cite code by repository path and symbol. Test observable behavior only.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-01 | Blocker | Low (functionality) | Tester, operator | `agent_workflows/status_set.py::validate_transition_allowed` | The setter drops errors with empty severity and tries to read a missing `message` field on other errors. |
| BUG-03 | High | Medium (functionality) | Tester, maintainer | `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl` | The setter skips absent statements and checks only target resolution for overrides. It can miss cycles and reject an unavailable peer warning. |
| BUG-04 | High | Low-Medium (functionality) | Tester, operator | `agent_workflows/status_set.py::run_dependencies_set_command` | The writer can store invalid dependencies or restore a placeholder on a ready plan. |
| BUG-05 | Medium | Low (usability) | Operator | `agent_workflows/status_set.py::run_dependencies_remove_command` | Both commands force confirmation for the final commit offer. A noninteractive human-mode call can commit without consent. |
| BUG-06 | Medium | Low (functionality) | Tester, maintainer | `agent_workflows/orchestrator_readiness.py::review_readiness` | The readers can miss a separate unresolved declaration when the edge list is empty or absent. |
| BUG-07 | Medium | Low (functionality) | Operator | `agent_workflows/status_set.py::_log_path_for_record` | The default records root can differ from the copy staged in an isolated worktree. |
| BUG-08 | Medium | Low (functionality) | Operator | `agent_workflows/cli.py::expand_host_plan_argv` | The shortcut appends a planning action over an explicit conflict and treats any help token as a request for help. |

## Proposed changes (ordered, validatable)

1. Validate the proposed dependency state and report errors consistently (E-01).
2. Read declarations consistently during readiness checks (E-02).
3. Check the entire batch, locate its logs and respect commit choices (E-03).
4. Constrain host planning independently (E-04).
5. Run the regression checks with their owning changes (E-05).

## Deferred / out of scope (with reason)

- The execution start check (BUG-02) belongs to the lifecycle plan. It owns `agent_workflows/ipd_lifecycle.py::begin` and must still handle empty severity independently.
  - Carrier: 99caw-gin82

## Scope check

The separate review shortcut in `agent_workflows/cli.py::expand_host_review_argv` also checks for help anywhere. Preserve its current behavior. BUG-08 covers only planning. Keep the existing record format, review permissions, and peer access rules. No data migration is required.

## Required tests / validation

Run these checks during implementation. Record actual output and identify the cases that establish each result. Run the applicable cases with each change and the combined checks after integration.

- `python3 -m pytest -v tests/test_ipd_dep_unresolved_gates.py tests/test_codex_cli_surface.py tests/test_ipd_dependency_check.py tests/test_orchestrator_readiness.py tests/test_federation_dependencies.py tests/test_completion.py`
- `python3 -m mypy agent_workflows/status_set.py agent_workflows/check_engine.py agent_workflows/orchestrator_readiness.py agent_workflows/cli.py tests/test_ipd_dep_unresolved_gates.py tests/test_codex_cli_surface.py`
- `python3 -m pytest` runs the repository's core tests.

## Spec / documentation sync

The approved runner specification `76hik-sih74`, sections 2.7 through 2.11, defines dependency declarations, shared evaluation and the treatment of older records. The federation specification `13yeb-tub67`, section 5, and `docs/cli-human-guide.md#Project-qualified dependencies, orchestrators, and linting` distinguish unavailable peers from undeclared or ambiguous peers. Preserve those rules. No specification change is needed. Update and verify the command help in E-03 and E-04, including how to commit and how to correct conflicting actions.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Inspect evidence independently of action receipts. Leave the result `pending` until verified. Record `blocked`, `failed`, or `pass` from actual results. Only `pass` permits completion. Use the tests from E-05 and paste their output for each check.

- [ ] V-01 validates E-01
  - Required evidence: Show exit 1, the dependency rule, detail and remedy, and unchanged status and log for invalid stored and inline dependencies during `aw ipd set to-review`. Include malformed, dangling, ambiguous, self, cyclic, retired and findings-blocked cases. Exercise a cycle reported at a different member. Show `check.ipd-missing-dependency-statement` with the field omitted from a dated fixture before, on and after a configured cutover during advancement. Verify that an older draft remains legal at author time. Cover all four target statuses with otherwise valid prerequisites. Show that a warning for an unavailable declared peer alone permits the change, and that replacing an invalid edge with `none` succeeds. Test same-status direct overrides and unrelated notes separately.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Show the value from the reader and the finding from a real orchestrator fixture for both empty lists and missing or null values paired with `unresolved`. Verify `none`, absent declarations, and concrete structured edges separately. Show that an inline clear succeeds for an otherwise ready orchestrator and that an unrelated readiness failure still blocks it.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Show exit 2 and identical plan files, logs, Git index and commit before and after each rejected set, including a valid first plan followed by a plan that would depend on itself, a cycle, a self-reference, a retired target and each forbidden placeholder. Verify draft acceptance, both allowed warning cases, and refusals despite `--allow-dangling`. For set and remove show saved changes with unchanged Git commit (`HEAD`) under `--no-interactive` alone, `--no-commit`, and machine-mode `--yes`. Show one scoped commit with explicit `--commit` or human-mode `--yes`. Confirm that unrelated staged files stay out, previews write nothing and a broken edge can be removed. Verify the returned log path or its absence for a staged-only companion log, a competing default log for the same identifier, a normal repository and a record without a log. Check the dependency help against these options.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Capture each host's forwarded arguments and exit status. For `--action execute`, `--action=review`, mixed actions and missing values, show exit 2, a diagnostic naming the option and zero runner calls. Check matching actions, ordinary forwarding, omitted selectors, genuine help, `--session=-h`, the synthetic `--message -h` pair and literal help or action tokens after `--`. Use `agent_workflows/runners/oc.py::build_parser` to confirm that the action before `--` is parsed as planning. Verify host help and retain the review shortcut's behavior.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste the targeted pytest, core pytest and mypy results. Map the seven defect IDs to the behavioral cases actually run and their results. Show both explicit batch commits and both noninteractive defaults separately. Require passing tests and no type errors in the changed files.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This review requires a split before execution. The replacement plans must carry the seven fixes, their tests and the next-release gate. Each needs review and explicit human approval. No human decision remains open.

1. Declare the relevant subset of `agent_workflows/status_set.py`, `agent_workflows/check_engine.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/cli.py`, `tests/test_ipd_dep_unresolved_gates.py` and `tests/test_codex_cli_surface.py` in each plan. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Supply `--scope-reason` for each extra path and `--scope-ack` for each unchanged declared path.
2. You must paste the actual runner output into `Observed evidence`. Never claim an unrun check passed.
3. Commit only your changes through `aw commit <plan> -- <paths>` using the executing plan's identifier. Never use bare `git add`, `git add -A` or `git commit -a`. Never push without explicit human authorization.
4. Finalize only after every action is performed and every validation passes. The runner owns finalization in a managed lane. Otherwise the executor must run `aw ipd finalize <plan> --actor <agent/model> --message "<summary>" --apply`.

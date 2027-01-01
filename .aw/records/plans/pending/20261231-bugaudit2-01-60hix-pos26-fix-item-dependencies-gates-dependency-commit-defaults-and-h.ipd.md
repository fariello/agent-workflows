---
id: 60hix-pos26
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/60hix-pos26.jsonl; use `aw show 60hix-pos26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix Item-Dependencies gates, dependency commit defaults, and host plan alias

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent invalid plan dependencies from reaching review or being saved. Make dependency edits respect commit choices and locate the metadata log beside the selected record. Keep the host planning shortcut limited to planning. This plan resolves seven defects (`BUG-01`, `BUG-03` through `BUG-08`) from the bug assessment `20261231-183550`.

A dependency is a condition on another record. Each plan stores these conditions in `Item-Dependencies`. A coordinating plan (orchestrator) also checks its own declaration and children before review.

```mermaid
flowchart TD
    A["Status change"] --> B["Evaluate stored or proposed dependencies"]
    C["Set dependencies"] --> D["Validate full batch graph and targets"]
    B --> E{"Blocking error?"}
    D --> E
    E -->|Yes| F["Refuse before writing"]
    E -->|No| G["Write via shared setter"]
    H["Remove dependencies"] --> I["Validate removal syntax without target resolution"]
    I --> G
    G -->|Successful dependency edit| J["Locate companion log and honor caller commit flags"]
    K["Host planning shortcut"] --> L{"Conflicting or missing action before --?"}
    L -->|Yes| M["Refuse before dispatch"]
    L -->|No| N["Forward genuine help or enforce planning before --"]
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

Mark each action `performed` only after doing the work. Record its receipt. Validate it separately. Execution states are `pending`, `blocked`, `failed`, and `performed`. Only `performed` permits completion.

### Task group 1: Dependency gate evaluation and reader alignment

- [ ] E-01 Fix the transition dependency gates (`BUG-01` and `BUG-03`) in `agent_workflows/status_set.py::validate_transition_allowed` and `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl`, and add behavioral regression tests in `tests/test_ipd_dep_unresolved_gates.py`.
  - Evaluate dependencies for transitions to `to-review`, `reviewed`, `approved`, and `auto-approved`, including absent fields.
  - Also evaluate direct same-status calls on those four statuses whenever `--dependencies` or `--item-dependencies` is passed, while keeping ordinary same-status notes (no dependency flag), `draft` placeholders, and internal writes from `agent_workflows/status_set.py::_write_item_dependencies` (marked via an internal namespace attribute such as `_from_dependencies_verb=True`) independent of this transition check.
  - Resolve the effective repository root (`repo_root` when supplied, else `agent_workflows/status_set.py::_repo_root_of`) before calling `agent_workflows/check_engine.py::evaluate_ipd_dependencies` (with `phase="review-readiness"` and the selected plan) or local federation policy normalization, so direct callers omitting `repo_root` do not raise `TypeError`.
  - For inline overrides (`--dependencies` or `--item-dependencies`), copy the full `State` and its `fields`, clear `dependency_declaration` in the copy, and set `item_dependencies` to the normalized value that `agent_workflows/status_set.py::_prepare_status_change` would save (or pass the raw invalid string when parsing fails so the evaluator emits `check.ipd-dependency-malformed` at exit 1 instead of raising `ValueError`). Pass `overlay_states` without mutating the stored state.
  - In `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl`, match `overlay_states` keys against resolved paths both when building `merged` and `all_plans` and when resolving `target_plans`, so a relative or symlinked path overlays the on-disk plan cleanly without creating duplicate graph entries or missing the per-statement overlay.
  - In `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl`, enforce `check.ipd-missing-dependency-statement` on pre-cutover pending plans strictly when `phase == "review-readiness"`, `cutover_date is not None`, and `not is_retired(p)`. Preserve cutover grandfathering for `check`, `author`, `review-finalize`, `pre-execution`, `pre-transition`, terminal records, and repositories with no configured cutover.
  - In `agent_workflows/status_set.py::validate_transition_allowed`, resolve effective severity from `f.severity` when non-empty and fall back to `agent_workflows/check_engine.py::rule_spec` when empty. Treat unknown or empty severities as errors; allow only `warning` and `info` to pass. Report `f.rule`, `f.detail`, and remedy (never `f.message`) for each blocking error, including cycles reported at another member. Refuse with exit 1 before writing. Preserve the evaluator's default strict check for targets with unresolved review findings.
  - Depends on: none
  - Expected outcome: Invalid stored and inline dependencies fail `aw ipd set` with exit 1, rule, detail, and remedy, leaving plan files and metadata logs unchanged. Pre-cutover pending plans require a declaration when advancing under a configured cutover while `PhasedLintTests`, `GrandfatheringTests`, and `test_readers_read_at_gates.py` remain green.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix the dependency readers and orchestrator inline override (`BUG-06`) in `agent_workflows/status_set.py::read_item_dependencies_value`, `agent_workflows/orchestrator_readiness.py::review_readiness`, and `agent_workflows/status_set.py::run_set_command`, and add behavioral regression tests in `tests/test_ipd_dep_unresolved_gates.py`.
  - Reuse `agent_workflows/ipd_lint.py::_format_state_meta_value` in both `read_item_dependencies_value` and `review_readiness`. For a missing value (`None`) or an empty list (`[]`), honor `dependency_declaration` only for `none` or `unresolved`; return `None` from `read_item_dependencies_value` when `[]` carries neither declaration. Preserve concrete edges, including structured dict entries without `raw`.
  - Add an optional keyword parameter (such as `item_dependencies_override: str | None = None`) to `agent_workflows/orchestrator_readiness.py::review_readiness` (keeping its existing `state` probe-options parameter unchanged) and pass the proposed inline dependency override from `agent_workflows/status_set.py::run_set_command` when supplied. Preserve all other readiness and coverage checks.
  - Depends on: E-01
  - Expected outcome: Both readers distinguish an `unresolved` declaration from `none`, an absent declaration, and structured edges. On an orchestrator, a stored `unresolved` declaration triggers `check.ipd-dependency-unresolved`, while a valid inline replacement clears that finding without suppressing an independent readiness failure.
  - Action receipt:
  - Execution state: pending

### Task group 2: Dependency mutation verbs and companion log resolution

- [ ] E-03 Fix pre-write batch graph and sentinel validation in `agent_workflows/status_set.py::run_dependencies_set_command` and update `aw ipd dependencies set` help in `agent_workflows/cli.py::_build_parser_impl` (`BUG-04`), with behavioral regression tests in `tests/test_ipd_dep_unresolved_gates.py`.
  - Resolve all selected plans before any write.
  - Refuse `unresolved` (exit 2, zero writes) if any selected plan has normalized status in `to-review`, `reviewed`, `approved`, or `auto-approved`; keep `unresolved` legal for `draft` plans.
  - Preserve existing target checks (`undeclared-peer`, `ambiguous-peer`, and `ambiguous` refused unconditionally; `dangling` and `unavailable` refused by default and admitted only with `--allow-dangling` plus a warning for each).
  - Evaluate one proposed graph containing the canonical replacement across every selected plan via `agent_workflows/check_engine.py::evaluate_ipd_dependencies` (passing `phase="check"` and scoping refusals to `check.ipd-dependency-malformed`, `check.ipd-dependency-cycle`, and `check.ipd-dependency-retired-target`, or passing `actions` as `"review"` and filtering out exempted dangling/unavailable rules) so self-dependencies, cycles, and `executed:` edges from live plans to `superseded` or `not-executed` plans (local or peer) fail with exit 2 across the whole batch before the first write. Do not block authoring an edge on a live sibling's unresolved review findings, and never allow `--allow-dangling` to suppress another error in the same batch.
  - Ensure `agent_workflows/status_set.py::_write_item_dependencies` marks its internal call so `validate_transition_allowed` does not reject valid `--allow-dangling` writes on ready plans.
  - Update `aw ipd dependencies set` help in `agent_workflows/cli.py::_build_parser_impl` to describe these graph/sentinel refusals and `--allow-dangling` boundaries.
  - Depends on: E-01
  - Expected outcome: Invalid set requests exit 2 without modifying any selected plan, metadata log, or Git state. Valid `draft` placeholders, allowed `--allow-dangling` forward references (including on ready plans), and unavailable declared peers succeed with warnings.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix companion log resolution (`BUG-07`) in `agent_workflows/status_set.py::_log_path_for_record`, and add behavioral regression tests in `tests/test_ipd_dep_unresolved_gates.py`.
  - Resolve `ctx = _meta_context_for_record_path(repo_root, rec.path)` first in `agent_workflows/status_set.py::_log_path_for_record`.
  - Pass `project_context=ctx` to `agent_workflows/status_set.py::_is_log_format_record` and derive the returned log path from `Path(ctx.logical_roots["records"]) / "meta" / f"{rec.id6}.jsonl"`.
  - Depends on: none
  - Expected outcome: `_log_path_for_record` resolves the companion log inside the selected record's own records tree (including companion-staged lane records and competing default logs for the same `id6`), works unchanged in normal repositories, and returns `None` for records without a log.
  - Action receipt:
  - Execution state: pending

- [ ] E-05 Fix dependency commit consent defaults (`BUG-05`) in `agent_workflows/status_set.py::run_dependencies_set_command` and `agent_workflows/status_set.py::run_dependencies_remove_command`, update dependency commit help in `agent_workflows/cli.py::_build_parser_impl`, and update and add commit tests in `tests/test_ipd_dep_unresolved_gates.py`.
  - Pass the caller's `args` unchanged to `agent_workflows/status_set.py::_offer_self_commit` in both `run_dependencies_set_command` and `run_dependencies_remove_command` instead of copying `args` with `commit_args.yes = True`.
  - Keep inner per-plan writes uncommitted (`no_commit=True`), offer one path-scoped commit per affected Git root, and honor `--no-commit` and `--dry-run`.
  - Preserve `run_dependencies_remove_command`'s broken-edge removal (including removing one broken edge when another broken edge remains on a ready plan) and `--if-present` behavior.
  - Update dependency command help in `agent_workflows/cli.py::_build_parser_impl` to document `--commit`, `--no-commit`, human `--yes`, and machine-mode `--yes`.
  - Update both existing batch-commit assertions in `tests/test_ipd_dep_unresolved_gates.py::test_ipd_dependencies_set_multi_select_batched_commit_and_no_commit` to pass `--commit` explicitly while keeping their single-commit checks, and add cases for `--no-interactive` alone, `--no-commit`, machine-mode `--yes`, human-mode `--yes`, `--dry-run`, and unrelated staged files.
  - Depends on: E-03, E-04
  - Expected outcome: Both dependency verbs save edits without committing under `--no-interactive` alone, `--no-commit`, or `--agent`/`--json` with `--yes`. Explicit `--commit` or human-mode `--yes` creates one path-scoped commit per affected Git root and leaves unrelated staged files untouched.
  - Action receipt:
  - Execution state: pending

### Task group 3: Host plan alias flag safety

- [ ] E-06 Fix the host planning shortcut (`BUG-08`) in `agent_workflows/cli.py::expand_host_plan_argv`, its callers in `agent_workflows/cli.py::_dispatch`, and all four host plan parsers (`oc`, `agy`, `kiro`, `codex`) in `agent_workflows/cli.py::_build_parser_impl`, and add behavioral regression tests in `tests/test_codex_cli_surface.py`.
  - Split `tokens` at the first `--` option terminator into `pre` and `post`.
  - Scan `pre` for every `--action` or `--action=<value>` token. Reject any value other than `plan` and any missing value (including trailing `--action` before `--` or `--action -h`) by raising a `ValueError` naming `--action`. Handle that error in both dispatch paths (pre-parse fast path and parsed-namespace fallback) for all four hosts and their aliases (`oc`/`opencode`, `agy`/`antigravity`, `kiro`/`kiro-cli`, `codex`/`openai-codex`), printing the diagnostic and returning exit 2 without invoking any runner.
  - If no `--action` error occurred and any remaining token in `pre` is `-h` or `--help` (including `-h`, `--help`, `--prepare-only -h`, and `98vek-hot86 --help`), return `tokens` unchanged.
  - Otherwise return `[*pre, *post]` if `--action plan` or `--action=plan` was already present in `pre`, or `[*pre, "--action", "plan", *post]` so `--action plan` always precedes `--`. Do not insert a selector or a `start` subcommand.
  - Note for testing the parsed-namespace fallback via `agent_workflows/cli.py::main`: `agent_workflows/cli.py::_consume_early_flags` strips presentation and interactivity flags (`--no-color`, `--no-interactive`) before the pre-parse fast path, so drive the parsed-namespace path with a non-early top-level flag such as `--verbose` ahead of `<host> plan <selector> ...`.
  - Update the help and descriptions of `p_oc_plan`, `p_agy_plan`, `p_kiro_plan`, and `p_codex_plan` in `agent_workflows/cli.py::_build_parser_impl` to state that the shortcut enforces `--action plan` and refuses conflicting actions.
  - Keep `agent_workflows/cli.py::expand_host_review_argv` unchanged.
  - Depends on: none
  - Expected outcome: Both dispatch paths reject conflicting or missing `--action` with exit 2 and zero runner calls. Genuine help before `--` forwards unchanged. Inline option values (`--session=-h`, `--pre-prompt=-h`) and literal tokens after `--` (`-- -h`, `-- --action execute`) preserve planning mode and parse as `action == "plan"` in `agent_workflows/runners/oc.py::build_parser`.
  - Action receipt:
  - Execution state: pending

### Task group 4: Combined cross-suite validation and static type checking

- [ ] E-07 Run the combined targeted pytest suites, repository core pytest suite, and mypy static type check across all six changed files, verifying complete behavioral coverage of `BUG-01` and `BUG-03` through `BUG-08`.
  - Depends on: E-01, E-02, E-03, E-04, E-05, E-06
  - Expected outcome: Every targeted suite, the core pytest suite, and mypy across all six modified Python files pass with zero failures and zero type errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::Drift` stores the explanation in `detail`. Its default severity is empty (`""`). The general check command also fails on warnings (`agent_workflows/artifact_core.py::drift_exit_code`). Status transitions allow `warning` and `info`.
- The repository sets the dependency rule's start date in `cutovers.dependency_schema`. Read it through `agent_workflows/config.py::dependency_cutover_date`. Do not assume that every repository has set a date.
- `tests/test_ipd_dependency_check.py::PhasedLintTests.test_lint_file_resolves_the_repo_aware_rules_at_a_blocking_phase` and `tests/test_readers_read_at_gates.py::test_evaluate_ipd_dependencies_overlay_states_missing_respects_date_cutover` pin cutover grandfathering at `review-finalize`, `pre-execution`, and `pre-transition`. `agent_workflows/status_set.py::validate_transition_allowed` is the sole caller of `phase="review-readiness"`.
- Keep evidence reproducible. Cite code by repository path and symbol. Test observable behavior only.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-01 | Blocker | Low (functionality) | Tester, operator | `agent_workflows/status_set.py::validate_transition_allowed` | The setter drops errors with empty severity and tries to read a missing `message` field on other errors. |
| BUG-03 | High | Medium (functionality) | Tester, maintainer | `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl` | The setter skips absent statements and checks only target resolution for overrides. It can miss cycles and reject an unavailable peer warning. |
| BUG-04 | High | Low-Medium (functionality) | Tester, operator | `agent_workflows/status_set.py::run_dependencies_set_command` | The writer can store invalid dependencies or restore a placeholder on a ready plan. |
| BUG-05 | Medium | Low (usability) | Operator | `agent_workflows/status_set.py::run_dependencies_remove_command` | Both dependency verbs force confirmation for the final commit offer, so a noninteractive human-mode call commits without consent. |
| BUG-06 | Medium | Low (functionality) | Tester, maintainer | `agent_workflows/orchestrator_readiness.py::review_readiness` | The readers can miss a separate `unresolved` declaration when the edge list is empty or absent, and `run_set_command` ignores inline overrides. |
| BUG-07 | Medium | Low (functionality) | Operator | `agent_workflows/status_set.py::_log_path_for_record` | The default records root can differ from the copy staged in an isolated worktree. |
| BUG-08 | Medium | Low (functionality) | Operator | `agent_workflows/cli.py::expand_host_plan_argv` | The shortcut appends `--action plan` over an explicit conflict or after `--`, and treats any `-h`/`--help` token anywhere as a help request. |

## Proposed changes (ordered, validatable)

1. Validate stored and proposed dependency states consistently at status transitions and enforce `phase="review-readiness"` cutover rules (E-01).
2. Align dependency readers with `_format_state_meta_value` and pass inline overrides into orchestrator readiness (E-02).
3. Validate the full proposed batch graph and sentinel rules before writing in `run_dependencies_set_command` and update set help (E-03).
4. Resolve companion metadata logs through `_meta_context_for_record_path` in `_log_path_for_record` (E-04).
5. Preserve caller commit consent flags in dependency set and remove verbs, update commit help, and align batch commit tests (E-05).
6. Enforce `--action plan` before `--` and fix help forwarding in `expand_host_plan_argv`, `_dispatch`, and all four host plan parsers (E-06).
7. Run the combined targeted pytest, core pytest, and mypy validation across all six modified files (E-07).

## Deferred / out of scope (with reason)

- The execution start check (`BUG-02`) belongs to the lifecycle plan. It owns `agent_workflows/ipd_lifecycle.py::begin` and must still handle empty severity independently.
  - Carrier: 99caw-gin82

## Scope check

- `agent_workflows/cli.py::expand_host_review_argv` also checks for help anywhere; preserve its current behavior (`BUG-08` covers `expand_host_plan_argv` only).
- Sibling plan `89jib-din39` (Order 05 in Set `bugaudit2`, currently slated for an installer split as `instguard26`) also declares `agent_workflows/cli.py` for installer commands. Whichever installer child owns `agent_workflows/cli.py`, its edits remain disjoint from the dependency and host-plan sections edited here; isolated worktrees and the runner's merge-and-revalidate gate integrate both cleanly.
- Keep the existing record format, review permissions, and peer access rules. No data migration is required.

## Required tests / validation

Run these checks during implementation. Record actual output and identify the cases that establish each result.

- `python3 -m pytest -v tests/test_ipd_dep_unresolved_gates.py tests/test_codex_cli_surface.py tests/test_ipd_dependency_check.py tests/test_orchestrator_readiness.py tests/test_federation_dependencies.py tests/test_completion.py tests/test_readers_read_at_gates.py`
- `python3 -m mypy agent_workflows/status_set.py agent_workflows/check_engine.py agent_workflows/orchestrator_readiness.py agent_workflows/cli.py tests/test_ipd_dep_unresolved_gates.py tests/test_codex_cli_surface.py`
- `python3 -m pytest` (runs the repository's core test suite; do not pass `-n0`, extra `-q`, or `-p no:randomly`).

## Spec / documentation sync

The approved runner specification `76hik-sih74`, sections 2.7 through 2.11, defines dependency declarations, shared evaluation, and the treatment of older records. The federation specification `13yeb-tub67`, section 5, and `docs/cli-human-guide.md#Project-qualified dependencies, orchestrators, and linting` distinguish unavailable peers from undeclared or ambiguous peers. Preserve those rules. No specification change is needed. Update and verify the command help in E-03, E-05, and E-06, including validation rules, commit consent, and conflicting `--action` refusal.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Inspect evidence independently of action receipts. Leave the result `pending` until verified. Record `blocked`, `failed`, or `pass` from actual results. Only `pass` permits completion. Paste actual runner output for each check.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `tests/test_ipd_dep_unresolved_gates.py`, `tests/test_ipd_dependency_check.py`, and `tests/test_readers_read_at_gates.py` showing exit 1, the dependency rule, detail, and remedy, and unchanged plan status and log for invalid stored and inline dependencies during `aw ipd set to-review` (covering malformed, dangling, ambiguous, self, cyclic, retired, and findings-blocked cases, plus a cycle reported at another member, a direct `validate_transition_allowed` call with `repo_root=None`, and a relative or symlinked `overlay_states` key matching both graph and per-statement evaluation). Show `check.ipd-missing-dependency-statement` with the field omitted from fixtures dated before, on, and after a configured cutover during advancement (`phase="review-readiness"`), while verifying that an older draft stays legal at `author` and that pre-cutover grandfathering in `PhasedLintTests` and `test_readers_read_at_gates.py` remains green. Cover all four target statuses (`to-review`, `reviewed`, `approved`, `auto-approved`) with otherwise valid prerequisites, show an unavailable declared peer warning alone permits transition, show replacing an invalid edge with `none` succeeds, and test same-status direct `--dependencies` overrides separately from unrelated notes and internal `_write_item_dependencies` writes.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_ipd_dep_unresolved_gates.py` and `tests/test_orchestrator_readiness.py` showing the value returned by `read_item_dependencies_value` and the finding from `orchestrator_readiness.review_readiness` on a real orchestrator fixture for `[]` and `None` paired with `dependency_declaration: "unresolved"`. Verify `none`, absent declarations (including bare `[]` returning `None`), and concrete structured dict entries without `raw` separately. Show that an inline clear (`--dependencies none`) succeeds for an otherwise ready orchestrator and that an independent readiness failure still blocks it.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `tests/test_ipd_dep_unresolved_gates.py` and `tests/test_federation_dependencies.py` showing exit 2 and identical plan files, logs, Git index, and `HEAD` commit before and after each rejected `aw ipd dependencies set`, including a valid first plan followed by a plan that would depend on itself, a cycle, a self-reference, a retired target (local or peer), and `unresolved` on each of the four ready statuses. Verify `draft` acceptance of `unresolved`, `--allow-dangling` acceptance with warnings for missing targets and unavailable declared peers (including on a ready plan), refusal of ambiguous and undeclared peers and mixed-error batches despite `--allow-dangling`, acceptance of an edge to a live sibling with unresolved review findings, and updated `aw ipd dependencies set --help` output.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `tests/test_ipd_dep_unresolved_gates.py` showing the returned log path or `None` from `_log_path_for_record` for four cases: a staged-only companion log, a staged companion log with a competing default log for the same `id6`, a normal repository record, and a record without a log.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste pytest output from `tests/test_ipd_dep_unresolved_gates.py` showing saved changes with unchanged `HEAD` commit under `--no-interactive` alone, `--no-commit`, and machine-mode (`--agent` / `--json`) `--yes` for both `set` and `remove`. Show one scoped commit with explicit `--commit` (including the two updated batch-commit cases) and with human-mode `--yes`. Confirm unrelated staged files stay out of the commit, `--dry-run` writes nothing, removing one broken edge succeeds even when another broken edge remains on a ready plan, `--if-present` remains idempotent, and dependency command help documents the commit options.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: Paste pytest output from `tests/test_codex_cli_surface.py` capturing forwarded arguments and exit codes across all four hosts and aliases (`oc`/`opencode`, `agy`/`antigravity`, `kiro`/`kiro-cli`, `codex`/`openai-codex`) on both pre-parse and parsed-namespace dispatch paths (driving the parsed-namespace path with a non-early top-level flag such as `--verbose` so `agent_workflows/cli.py::_consume_early_flags` does not route it back to the fast path). For `--action execute`, `--action=review`, mixed `--action plan --action execute`, trailing `--action`, and `--action -h`, show exit 2, a diagnostic naming `--action`, and zero runner calls. Check matching `--action plan` and `--action=plan` (neither appends a duplicate `--action plan`), ordinary forwarding, omitted selectors, genuine help (`-h`, `--help`, `--prepare-only -h`, `98vek-hot86 --help`), inline option values (`--session=-h`, `--pre-prompt=-h`), and literal help or action tokens after `--` (`-- -h`, `-- --action execute`). Confirm with `agent_workflows/runners/oc.py::build_parser` that `["start", *expanded]` parses `action == "plan"` for `--session=-h` and for post-`--` selectors (`["--", "-h"]`, `["--", "--action", "execute"]`). Verify updated help on all four host `plan` subparsers and verify `expand_host_review_argv` remains unchanged.
  - Observed evidence:
  - Result: pending
- [ ] V-07 validates E-07
  - Required evidence: Paste the full actual output and exit codes of the combined targeted pytest command, the core `python3 -m pytest` run, and the `python3 -m mypy` check across all six changed files, with zero failures and zero type errors, and confirm coverage of all seven defect IDs (`BUG-01`, `BUG-03` through `BUG-08`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Six of the seven defects share `agent_workflows/status_set.py` and `tests/test_ipd_dep_unresolved_gates.py`, and the seventh shares `agent_workflows/cli.py` with the dependency help updates; seven focused E-items keep each concern independently verifiable inside six declared scope paths.

No open human questions remain. Explicit human approval (`aw ipd set approved 60hix-pos26 --by-human`) is required before execution.

1. Scope fence: this plan declares `agent_workflows/status_set.py`, `agent_workflows/check_engine.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/cli.py`, `tests/test_ipd_dep_unresolved_gates.py`, and `tests/test_codex_cli_surface.py`. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize, supplying `--scope-reason` for each extra path and `--scope-ack` for each unchanged declared path.
2. Honesty rule (HARD MUST): paste the actual runner output into `Observed evidence` for every `V-*` item. Never claim an unrun test or check passed.
3. Path-scoped commit and never-push: commit only your own changes through `aw commit 60hix-pos26 -- <paths>`. Never use bare `git add`, `git add -A`, or `git commit -a`. Never push, tag, or release without explicit human authorization.
4. Lifecycle transition: finalization is mandatory once every `E-*` item is `performed` and every `V-*` item is `pass`. In a managed lane, the runner owns finalization; otherwise the executor must run `aw ipd finalize 60hix-pos26 --actor <agent/model> --message "<summary>" --apply`. Never hand-move the plan to `executed/`.

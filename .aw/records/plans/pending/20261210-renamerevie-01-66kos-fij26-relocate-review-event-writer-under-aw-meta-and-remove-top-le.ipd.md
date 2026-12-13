---
id: 66kos-fij26
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/66kos-fij26.jsonl; use `aw show 66kos-fij26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Relocate review-event writer under aw meta and remove top-level aw reviews

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Relocate the schema-2 review-event Command-Line Interface (CLI) writer (`agent_workflows/reviews.py::run_record`, formerly `aw reviews record`) to `aw meta log-review`, remove the top-level `aw reviews` parser and dispatch path from `agent_workflows/cli.py`, and update the command-surface declaration and affected CLI tests so singular `aw review` is the sole top-level review command before release `60zop-sep21` (2.0.0).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: CLI relocation and command surface update

- [x] E-01 Relocate the review-event writer subparser and dispatch from top-level `reviews` to `meta log-review` in `agent_workflows/cli.py`, and update `agent_workflows/command_surface.py` and `agent_workflows/meta_cli.py`.
  1. In `agent_workflows/cli.py::_build_parser`, remove the top-level `p_reviews` parser (`sub.add_parser("reviews", ...)`), its `reviews_sub` subparser group, and `p_reviews_record`.
  2. Under `meta_sub` (`p_meta.add_subparsers(dest="meta_command")`), register `log-review` (`meta_sub.add_parser("log-review", parents=[common], formatter_class=argparse.RawDescriptionHelpFormatter, ...)`), preserving `parents=[common]` and every argument and default from `p_reviews_record` (`subject`, `--round`, `--kind`, `--verdict`, `--readiness`, `--review-depth`, `--reviewer`, `--review-ref`, `--findings-summary`, and `--dir`). Update `p_meta`'s `help` string, add an `epilog` with examples on `p_meta`, and update `p_meta_log_review`'s `help` and `epilog` so both describe `repair` and `log-review` with zero em or en dashes.
  3. In `agent_workflows/cli.py::_DESCRIPTIONS`, delete `"reviews"` and `"reviews record"`, update `"meta"` to describe both `aw meta repair` and `aw meta log-review`, and add `"meta log-review"`.
  4. In `agent_workflows/cli.py::main`, remove the `if args.command == "reviews":` dispatch block. Inside `if args.command == "meta":`, add `if meta_cmd == "log-review":` using a local import `from agent_workflows import reviews as _reviews` and returning `_reviews.run_record(args)`, and update the bare-`aw meta` fallback call from `_show_family_help(parser, "meta", "aw meta repair --help", term, context)` to `_show_family_help(parser, "meta", "aw meta --help", term, context)`.
  5. In `agent_workflows/command_surface.py::COMMAND_INVENTORY`, replace `CommandDeclaration(command="reviews record", ...)` with `CommandDeclaration(command="meta log-review", ...)` while preserving `command_class="mutation"`, `human_recipe="text"`, `agent_record_kind="result"`, `mutation_gate="none"`, `empty_error_renderer="renderer_boundary"`, all `legacy_flags`, and `exit_contract=(0, 2)`.
  6. In `agent_workflows/meta_cli.py`, update the module docstring list of `aw meta` surfaces to note `aw meta log-review` (implemented in `agent_workflows/reviews.py::run_record`) alongside `aw meta repair`.
  - Depends on: none
  - Expected outcome: `aw meta log-review` parses and dispatches every review-event argument, `aw reviews` exits 2 as an unrecognized command, `aw --help` omits `reviews`, and `command_surface.discover_parser_leaves` matches `command_surface.get_declared_leaves`.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/reviews.py` so every user-facing verb label, `aw.agent/v1` command field, `actor.tool` string, diagnostic rule prefix, help pointer, and docstring uses `aw meta log-review`.
  1. In `agent_workflows/reviews.py::record_review`, update `verb = "aw meta log-review"`, default `next_cmd = "aw meta log-review --help"`, `CommandResult(command="meta log-review", ...)` on both refusal and success paths, and `actor={"tool": "aw meta log-review"}` in the `_meta.append(...)` call.
  2. In `agent_workflows/reviews.py::run_record`, update the human stdout prefix from `"aw reviews record: {0}\n"` to `"aw meta log-review: {0}\n"` and update its docstring.
  3. In `agent_workflows/reviews.py::build_review_event` and `agent_workflows/reviews.py::record_review`, replace the `"reviews-record.<reason>"` diagnostic rule prefix with `"meta-log-review.<reason>"` across all 14 refusal rules (`bad-round`, `bad-kind`, `verdict-vocabulary`, `readiness-on-refinement`, `readiness-not-plan`, `readiness-vocabulary`, `review-depth-vocabulary`, `empty-value`, `invalid-id6`, `no-log`, `unreadable-log`, `subject-type`, `duplicate-round`, and `writer-refused`). Leave `UNMIGRATED_RULE = "metadata-schema-unmigrated"` unchanged.
  4. Update the module docstring and section banner comments in `agent_workflows/reviews.py` to remove stale references to `aw reviews` and `aw reviews record`, while keeping `record_review`, `build_review_event`, `run_record`, `log_format_refusal`, `UNMIGRATED_RULE`, and `ReviewEventRefused` importable in `agent_workflows/reviews.py`.
  - Depends on: E-01
  - Expected outcome: `aw meta log-review` emits `command="meta log-review"`, writes `actor={"tool": "aw meta log-review"}`, prefixes human output with `aw meta log-review:`, and emits `meta-log-review.*` diagnostic rules with zero stale `aw reviews record` strings remaining in `agent_workflows/reviews.py`.
  - Execution state: performed

### Task group 2: Behavioral and conformance tests

- [x] E-03 Update `tests/test_reviews_record_walkthrough_new.py` and `tests/test_artifact_id_callees.py` to exercise `aw meta log-review` and prove top-level `aw reviews` is retired.
  1. In `tests/test_reviews_record_walkthrough_new.py`, update `_record_argv` to invoke `["meta", "log-review", ...]`, assert `rec["cmd"] == "meta log-review"` on emitted `aw.agent/v1` records, update assertions on `ev["actor"]` (`{"tool": "aw meta log-review"}`), human stdout prefix (`"aw meta log-review: recorded review round 1 (gate): APPROVE"`), and `meta-log-review.*` diagnostic rules, and update the module docstring and section comments.
  2. Add behavioral tests in `tests/test_reviews_record_walkthrough_new.py` confirming that invoking `aw reviews` and `aw reviews record` through `cli.main` exits `2` as an unrecognized command, and that `aw --help` output lists no top-level `reviews` command while `aw review` remains present.
  3. In `tests/test_artifact_id_callees.py` (in the `reviews.record_review` malformed-id6 test), update the expected refusal rule from `"reviews-record.invalid-id6"` to `"meta-log-review.invalid-id6"` and update the accompanying comment.
  - Depends on: E-02
  - Expected outcome: Every review-event behavioral test passes against `aw meta log-review`, and explicit negative tests prove `aw reviews` exits 2 and disappears from `aw --help`.
  - Execution state: performed

- [x] E-04 Update `tests/test_review_decisions.py` and `tests/test_completion.py` to reflect full removal of top-level `aw reviews` and completion of `aw meta log-review`.
  1. In `tests/test_review_decisions.py`, update `test_retired_reviews_decisions_exits_2_while_reviews_record_stays_registered` (renaming it to reflect full top-level `aw reviews` removal) so it asserts `cli.main(["reviews"])`, `cli.main(["reviews", "decisions"])`, and `cli.main(["reviews", "record"])` each exit `2` with unrecognized-choice diagnostics, while `cli.main(["meta", "log-review", "--help"])` exits `0` and documents `--round` and `--verdict`.
  2. In `tests/test_completion.py::VerbFirstCompletionTests.test_top_level_verbs_profile_and_show_views_in_complete_query`, assert `"reviews"` is absent from `completion.complete_query(["aw", ""], 1)`, `completion.complete_query(["aw", "reviews", ""], 2)` is empty, and `completion.complete_query(["aw", "meta", ""], 2)` contains both `"repair"` and `"log-review"`. Update the class docstring accordingly.
  - Depends on: E-02
  - Expected outcome: Decision-retirement and completion tests pin both the removal of top-level `aw reviews` and the registration of `aw meta log-review`.
  - Execution state: performed

### Task group 3: Verification and scoped commit

- [x] E-05 Run targeted CLI, usage-refusal, completion, conformance, type-check, and full repository validation suites, then commit path-scoped with `aw commit 66kos-fij26 -- <paths>`.
  1. Run `python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_usage_refusal_agent_record.py tests/test_review_decisions.py tests/test_completion.py tests/test_artifact_id_callees.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_agent_surface_conformance.py tests/test_family_root_agent_conformance.py tests/test_shared_flag_honored.py tests/test_conformance_matrix_structure.py`.
  2. Run `python3 -m mypy agent_workflows/cli.py agent_workflows/reviews.py agent_workflows/command_surface.py agent_workflows/meta_cli.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only the modified files in declared `scope_paths` (plus this plan) using `aw commit 66kos-fij26 -- <paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: All targeted suites, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py::_build_parser` registers `p_meta` and `meta_sub` (`dest="meta_command"`) with `repair` as its sole current subcommand; `agent_workflows/cli.py::main` dispatches `args.command == "meta"` via `meta_cmd`.
- `agent_workflows/command_surface.py::COMMAND_INVENTORY` declares `"reviews record"` with `mutation_gate="none"` and `exit_contract=(0, 2)`; `tests/test_usage_refusal_agent_record.py::_discover_required_arg_leaves` discovers every required-argument leaf dynamically from `cli._build_parser()` and checks it against `command_surface.get_declared_leaves()` with no hardcoded leaf count.
- `agent_workflows/completion.py::complete_query` builds its command tree dynamically from `cli._build_parser()`, so moving the subparser under `meta_sub` automatically removes `"reviews"` from top-level completions and exposes `"log-review"` under `aw meta`.
- `agent_workflows/set_records.py` imports `reviews.log_format_refusal` and `reviews.UNMIGRATED_RULE`, and `tests/test_artifact_id_callees.py` calls `reviews.record_review` directly; keeping `run_record` and `record_review` in `agent_workflows/reviews.py` avoids unnecessary module churn.
- `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lifecycle.py`, and `agent_workflows/specs.py` contain zero checks that hardcode `actor.tool == "aw reviews record"`; historical `.aw/records/meta/*.jsonl` logs remain valid without rewriting.
- User-facing CLI `--help` text and epilogs must contain zero em or en dashes (`AGENTS.md` execution contract).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/cli.py::_build_parser` (`p_reviews`, `p_reviews_record`), `agent_workflows/cli.py::_DESCRIPTIONS` (`"reviews"`, `"reviews record"`), `agent_workflows/cli.py::main` (`if args.command == "reviews":`) | Top-level `aw reviews` remains registered solely for `aw reviews record`, sitting beside singular `aw review` and carrying noun/verb ambiguity. |
| F-02 | `agent_workflows/reviews.py::record_review`, `build_review_event`, `run_record` | Hardcodes `verb = "aw reviews record"`, `command="reviews record"`, `actor={"tool": "aw reviews record"}`, stdout prefix `"aw reviews record: ..."`, and 14 `"reviews-record.*"` refusal rule identifiers. |
| F-03 | `agent_workflows/command_surface.py::COMMAND_INVENTORY` (`command="reviews record"`) | Declares `"reviews record"`; removing `p_reviews` without renaming this declaration fails `tests/test_command_surface_declarations.py` and `tests/test_usage_refusal_agent_record.py`. |
| F-04 | `tests/test_reviews_record_walkthrough_new.py`, `tests/test_review_decisions.py`, `tests/test_completion.py`, `tests/test_artifact_id_callees.py` | Four test suites directly invoke `reviews record`, assert `reviews` completions, or assert `"reviews-record.invalid-id6"`, so they must update atomically with the CLI change to keep pytest green. |

## Proposed changes (ordered, validatable)

1. `E-01`: Move the review-event subparser and dispatch from `p_reviews` to `meta_sub` (`aw meta log-review`) in `agent_workflows/cli.py`, rename the command declaration in `agent_workflows/command_surface.py`, and update `agent_workflows/meta_cli.py` docstring.
2. `E-02`: Update verb strings, `command`, `actor.tool`, stdout prefix, diagnostic rules (`meta-log-review.*`), and docstrings in `agent_workflows/reviews.py`.
3. `E-03`: Update `tests/test_reviews_record_walkthrough_new.py` and `tests/test_artifact_id_callees.py`, and add negative tests proving `aw reviews` exits 2 and `aw --help` omits `reviews`.
4. `E-04`: Update `tests/test_review_decisions.py` and `tests/test_completion.py` for top-level `aw reviews` removal and `aw meta log-review` completion.
5. `E-05`: Run targeted pytest, CLI conformance, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart LR
    E1["E-01: cli.py (aw meta log-review),<br/>command_surface.py, meta_cli.py"] --> E2["E-02: reviews.py verb, actor.tool,<br/>meta-log-review.* rules"]
    E2 --> E3["E-03: test_reviews_record_walkthrough_new.py,<br/>test_artifact_id_callees.py"]
    E2 --> E4["E-04: test_review_decisions.py,<br/>test_completion.py"]
    E3 --> E5["E-05: Conformance, mypy, pytest,<br/>attention, sanitize, aw commit"]
    E4 --> E5
```

## Deferred / out of scope (with reason)

- Updating workflow prompts under `.aw/system/workflows/`: assigned to sibling child `60feb-gig31` (Order 02).
  - Carrier: 60feb-gig31
- Updating `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/AGENT_QUICKSTART.md`, `agent_workflows/ipd_schema.py`, and `agent_workflows/check_engine.py`: assigned to sibling child `88net-zih61` (Order 03).
  - Carrier: 88net-zih61
- Updating `docs/`, `.aw/records/*/README.md`, and `CHANGELOG.md`: assigned to sibling child `80dew-xag29` (Order 04).
  - Carrier: 80dew-xag29
- Updating implemented specifications (`45xew-rij49`, `37fer-pey79`, `41tav-mey84`, `12com-duv52`) and remaining fixture `actor.tool` strings (`test_dirty_plan_overlap_gate.py`, `test_history_order.py`, `test_review_sequence_runner.py`): assigned to sibling child `62gaz-ver17` (Order 05).
  - Carrier: 62gaz-ver17
- Changing `"reviews record"` noun-phrase assertions in `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py`: those tests verify the `.aw/records/reviews/` record type noun ("a reviews record"), not the retired CLI command.
  - Carrier-Declined: unrelated record-type behavior must stay intact.
- Rewriting historical `actor.tool: "aw reviews record"` entries in existing `.aw/records/meta/*.jsonl` logs: logs are append-only historical records and remain valid under schema 2.
  - Carrier-Declined: append-only log immutability rule (spec `45xew-rij49` Section 4.2).

## Scope check

- Over-scope: none. Every listed file is directly required to relocate the CLI command to `aw meta log-review`, remove top-level `aw reviews`, update the command surface, and keep affected behavioral and completion tests passing.
- Under-scope: none. All runtime CLI, parser, dispatch, command-surface, and breaking-test surfaces for the relocation are covered in this plan; downstream docs, workflows, specs, and remaining fixture strings are assigned to sibling children `60feb-gig31`, `88net-zih61`, `80dew-xag29`, and `62gaz-ver17`.

## Required tests / validation

- `python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_usage_refusal_agent_record.py tests/test_review_decisions.py tests/test_completion.py tests/test_artifact_id_callees.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_agent_surface_conformance.py tests/test_family_root_agent_conformance.py tests/test_shared_flag_honored.py tests/test_conformance_matrix_structure.py` (`V-01`, `V-03`, `V-04`, `V-05`).
- `python3 -m mypy agent_workflows/cli.py agent_workflows/reviews.py agent_workflows/command_surface.py agent_workflows/meta_cli.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates `agent_workflows/cli.py` help text and `_DESCRIPTIONS`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, and `agent_workflows/reviews.py` docstrings.
- Workflow prompts, `AGENTS.md`, `.aw/AGENT_QUICKSTART.md`, `docs/`, `CHANGELOG.md`, and specifications (`45xew-rij49`, `37fer-pey79`, `41tav-mey84`, `12com-duv52`) are synchronized by sibling children `60feb-gig31`, `88net-zih61`, `80dew-xag29`, and `62gaz-ver17`.

## Open questions

### OQ-01: Choice of `aw meta log-review` over `aw meta record-review` as the subcommand spelling under `aw meta`

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Backlog item `28jiz-mif11` instructs choosing a clear, unambiguous home under `aw meta` and lists `aw meta log-review` first in both Summary and Desired Outcome alongside `aw meta record-review`. The plan author selected `aw meta log-review` (`command="meta log-review"`, `actor={"tool": "aw meta log-review"}`, diagnostic rule prefix `meta-log-review.*`) because it is shortest, verb-first, directly names appending a review event to the metadata log, and eliminates all noun/verb ambiguity around "record". Because execution requires explicit human approval (`status: approved`), the maintainer confirms `aw meta log-review` at approval or directs a substitution to `aw meta record-review` across Set `renamerevie` before approving.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste actual CLI outputs and exit codes from `python3 -m agent_workflows reviews` (exit 2, unrecognized command), `python3 -m agent_workflows --help` (showing `review` present and no top-level `reviews`), `python3 -m agent_workflows meta --help` (listing both `repair` and `log-review`), and `python3 -m agent_workflows meta log-review --help` (exit 0, all arguments present, zero em or en dashes), plus `python3 -m pytest tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py` pass output. Code path: `agent_workflows/cli.py::_build_parser` and `agent_workflows/cli.py::main` updated by E-01.
  - Observed evidence:
    `python3 -m agent_workflows reviews` -> rc=2, stderr: `agent-workflows: error: argument <command>: invalid choice: 'reviews' (choose from ... 'review', 'rev', ... 'meta', ...)` then `Next  aw --help`.
    `python3 -m agent_workflows --help | grep -E "^    (review|reviews|meta) "` -> `110:    meta                Inspect and repair artifact metadata logs and mirrors,` and `181:    review (rev)        Review plans or specs awaiting review via the configured` (no `reviews` row).
    `python3 -m agent_workflows meta --help` -> usage ends `{repair,log-review} ...`; positional list shows `repair` and `log-review`; EXAMPLES and SUBCOMMANDS sections list both; em/en dash count 0.
    `python3 -m agent_workflows meta log-review --help` -> rc=0; usage lists `--round ROUND --kind {gate,refinement} --verdict VERDICT [--readiness READINESS] [--review-depth REVIEW_DEPTH] [--reviewer REVIEWER] [--review-ref REVIEW_REF] [--findings-summary FINDINGS_SUMMARY] [--dir DIR] subject`; em/en dash count (`grep -cP '[\x{2013}\x{2014}]'`) 0.
    `python3 -m pytest tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py` -> `223 passed in 4.61s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/reviews.py` and a `git grep -n -E "aw reviews|reviews record|reviews-record\." agent_workflows/reviews.py` check returning 0 matches, confirming `verb`, `command`, `actor.tool`, stdout prefix, and all 14 refusal rules use `aw meta log-review` / `meta-log-review.*` while `UNMIGRATED_RULE` remains `"metadata-schema-unmigrated"`.
  - Observed evidence:
    `git grep -n -E "aw reviews|reviews record|reviews-record\." agent_workflows/reviews.py` -> no output, exit 1 (0 matches).
    `git show cd6ad1e0a -- agent_workflows/reviews.py` shows `verb = "aw meta log-review"`, `next_cmd: str = "aw meta log-review --help"`, `command="meta log-review"` (refusal and success paths), `actor={"tool": "aw meta log-review"}`, stdout `"aw meta log-review: {0}\n"`, and the 14 rules renamed `meta-log-review.{bad-round,bad-kind,verdict-vocabulary,readiness-on-refinement,readiness-not-plan,readiness-vocabulary,review-depth-vocabulary,empty-value,invalid-id6,no-log,unreadable-log,subject-type,duplicate-round,writer-refused}`.
    `grep -n UNMIGRATED_RULE agent_workflows/reviews.py` -> `514:UNMIGRATED_RULE = "metadata-schema-unmigrated"` (unchanged).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste full pytest output from `python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_artifact_id_callees.py` showing 0 failures, confirming `aw.agent/v1` `cmd == "meta log-review"`, `actor.tool == "aw meta log-review"`, `meta-log-review.*` diagnostic rules, and the new tests proving `aw reviews` and `aw reviews record` exit 2 and `aw --help` omits `reviews`. Code path: `agent_workflows/cli.py::main` and `agent_workflows/reviews.py::run_record` / `record_review` (updated by E-01 and E-02).
  - Observed evidence:
    `python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_artifact_id_callees.py` -> `38 passed in 5.61s`. The suite asserts `rec["cmd"] == "meta log-review"`, `ev["actor"] == {"tool": "aw meta log-review"}`, `meta-log-review.*` rules, the human prefix `aw meta log-review: recorded review round 1 (gate): APPROVE`, and the new `test_reviews_record_top_level_reviews_is_retired[bare|record]` (SystemExit 2, `invalid choice: 'reviews'`, no file change) and `test_reviews_record_top_level_help_lists_review_but_not_reviews`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste full pytest output from `python3 -m pytest tests/test_review_decisions.py` and `python3 -m pytest tests/test_completion.py -k VerbFirstCompletionTests` showing 0 failures, confirming top-level `aw reviews`, `aw reviews decisions`, and `aw reviews record` exit 2, `aw meta log-review --help` exits 0, and `log-review` appears in `aw meta` completions while `"reviews"` is absent from top-level completions. Code path: `agent_workflows/cli.py::main` and `agent_workflows/completion.py::complete_query` over `agent_workflows/cli.py::_build_parser` (updated by E-01).
  - Observed evidence:
    `python3 -m pytest tests/test_review_decisions.py` -> `34 passed in 2.38s` (includes `test_top_level_reviews_is_retired_while_meta_log_review_is_registered`: `reviews`, `reviews decisions`, `reviews record` each exit 2; `meta log-review --help` exits 0 with `--round` and `--verdict`).
    `python3 -m pytest tests/test_completion.py -k VerbFirstCompletionTests` -> `3 passed in 3.18s` (asserts `reviews` absent from top-level completions, `aw reviews ` completes to `[]`, and `aw meta ` offers `repair` and `log-review`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of the targeted conformance pytest command (`tests/test_reviews_record_walkthrough_new.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_review_decisions.py`, `tests/test_completion.py`, `tests/test_artifact_id_callees.py`, `tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_agent_surface_conformance.py`, `tests/test_family_root_agent_conformance.py`, `tests/test_shared_flag_honored.py`, `tests/test_conformance_matrix_structure.py`), `python3 -m mypy agent_workflows/cli.py agent_workflows/reviews.py agent_workflows/command_surface.py agent_workflows/meta_cli.py` (0 issues), bare `python3 -m pytest` (pass summary), `aw attention --check` (exit 0), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), and the `aw commit 66kos-fij26` commit hash.
  - Observed evidence:
    Targeted command (11 files) -> `908 passed, 1 skipped in 37.57s`.
    `python3 -m mypy agent_workflows/cli.py agent_workflows/reviews.py agent_workflows/command_surface.py agent_workflows/meta_cli.py` -> `Success: no issues found in 4 source files`.
    Bare full suite via `aw suite` (core tier) -> `4720 passed, 1 skipped, 11 warnings in 136.18s (0:02:16)`. (The first run failed 8 tests in out-of-scope callers: two test files still invoking `reviews record` and `tests/test_docs_check.py` flagging `aw reviews` in three `docs/` files; those were updated, see decision D1.)
    `aw attention --check` -> rc=0, `aw attention --check: the view is valid. 3993 items checked, 0 violations.`
    `aw sanitize --agent` -> `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12169,"findings":0,...}`.
    `aw commit 66kos-fij26 ... --scope-reason ...` -> `aw commit: committed 13 path(s): cd6ad1e0ad98fa20b039ca1d8af8580d4ff512c3`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`). Open questions: `OQ-01` is resolved to `aw meta log-review` (`Blocking: no`); if the maintainer selects another spelling before approval, update the command name across Set `renamerevie` before executing. Work in an isolated git worktree, never directly on `main`. Scope fence (declared `scope_paths` in `.aw/records/meta/66kos-fij26.jsonl`, inspected with `aw show 66kos-fij26`): only the eight declared work files plus this plan file; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for every command named in `V-01` through `V-05`; never claim a test or check passed without running it. Commit only through `aw commit 66kos-fij26 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 66kos-fij26 --actor <agent/model> --message "<summary>" --apply` (never use a raw `git mv` to `executed/`).

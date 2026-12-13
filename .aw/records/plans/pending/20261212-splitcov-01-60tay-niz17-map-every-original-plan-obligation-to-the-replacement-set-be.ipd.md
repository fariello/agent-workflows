---
id: 60tay-niz17
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/60tay-niz17.jsonl; use `aw show 60tay-niz17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Map every original plan obligation to the replacement Set before an automatic split

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make the automatic plan split refuse, before any record changes, when the replacement Set does not map every obligation of the original plan to a replacement child or to a deferral the original already carried, and when any child lacks one of the original's prerequisite edges exactly as written. This closes the deterministic half of backlog item `27nik-res48`: today `review_split.validate_split_set` never reads the original plan, and `review_split.apply_split_graph_and_retire` accepts a prerequisite carried by any single child under any condition (findings `78vew-rik42`). The semantic half, an independent model judgment, is sibling child `80wip-kot49`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Obligation inventory and map check

- [ ] E-01 Create `agent_workflows/split_coverage.py`, a standard-library-only module that inventories an original plan's obligations and checks the replacement Set's `## Split coverage` map against them.
  1. Define `H_SPLIT_COVERAGE = "Split coverage"`, the H2 heading the new Order-00 orchestrator carries. Do not add it to `ipd_schema.CHILD_H2_ORDER` or `ORCHESTRATOR_H2_ORDER`: `ipd_lint` order-checks only the known H2 subsequence, and an unknown H2 placed after `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)` adds no lint diagnostic (measured, see Findings F-04).
  2. Define the frozen dataclass `Obligation(key, kind, text, carrier)`, where `kind` is `execution` (an `E-*` leaf), `deferred` (a `## Deferred / out of scope (with reason)` row), or `question` (an open question whose `Status` is `open` or `deferred`); `key` is the E id (`E-03`), the deferred locator (`deferred row 2`), or the OQ id (`OQ-01`); `carrier` is the row's `Carrier` subfield for deferred rows and otherwise empty.
  3. Add `original_obligations(plan_text, open_questions=None) -> tuple[Obligation, ...]`. Read `E-*` leaves from `ipd_lint.parse(plan_text).exec_leaves`, deferred rows from `check_engine._deferred_section_obligations(plan_text)`, and live questions from `check_engine._question_obligations(open_questions, plan_text=plan_text)` (callers pass `open_questions.unified_open_questions(...)` so metadata-log questions count). Return them in document order.
  4. Add `parse_split_coverage_table(orchestrator_text) -> tuple[SplitCoverageRow, ...]` that reads the first markdown table under `## Split coverage`, using `ipd_set_plan._split_table_row` (backtick-aware). The header is `| Original | Disposition | Carrier | Replacement item |`. Strip backticks from every cell. A missing section yields an empty tuple.
  5. Add `check_obligation_map(original_id6, obligations, orchestrator_text, child_texts_by_id6, *, carrier_index=None) -> MapCheckResult(ok, errors, mapping)`. Apply these rules and report every violation, not only the first:
     - every obligation key has exactly one row, and no row names a key the original does not have;
     - Disposition `covered` requires `Carrier` to be a child id6 of the new Set and `Replacement item` to name one or more `E-*` ids present in that child's `ipd_lint.parse(...).exec_leaves`;
     - Disposition `deferred` is accepted only for a `deferred` or `question` obligation, and only when `Carrier` equals the carrier the original row already named (or, for a question, a carrier that `check_engine.evaluate_carrier_obligation` resolves on the `HANDOFF` path). An `execution` obligation marked `deferred` is an error whose text says the automatic split may not move planned work out of the Set;
     - any other Disposition, including `declined` and `dropped`, is an error whose text says a scope reduction needs a human and names the obligation.
     `mapping` is a tuple of `(key, disposition, carrier, replacement_item)` rows for evidence. The function never raises on malformed input; it reports it.
  - Depends on: none
  - Expected outcome: `split_coverage.original_obligations` lists every `E-*`, deferred row, and live question of a plan, and `split_coverage.check_obligation_map` returns `ok=False` with one error per unmapped, mis-mapped, or scope-reducing obligation.
  - Execution state: pending

### Task group 2: Split transaction and runner wiring

- [ ] E-02 Change `agent_workflows/review_split.py` so the original's obligations and prerequisites are enforced on the split path.
  1. In `apply_split_graph_and_retire`, replace the prerequisite test `if sig not in child_edge_sigs and sig[3] not in child_target_ids:` with a per-child test: for every original edge whose target is not the original itself, EVERY child in `child_id6s` must carry an edge whose `_edge_signature` equals the original's. Report each `(child id6, missing edge raw)` pair in the `ValueError` text, keeping the existing prefix `original prerequisite(s) not carried` so `test_apply_split_rollback_on_missing_original_prerequisite` still matches. A same-target edge with a different condition (for example `exists:ipd:preq01` for an original `executed:preq01`) does not count.
  2. Add the keyword `original_text: str | None = None` to `validate_split_set`. When it is given, read the original's open questions with `open_questions.unified_open_questions(root, None, original_text)`, call `split_coverage.original_obligations` and `split_coverage.check_obligation_map` against the new orchestrator and children already loaded by the function, and append each map error to `errors` prefixed `split coverage:`. Expose the map rows on `SplitSetValidation` as a new field `coverage_mapping: tuple[tuple[str, str, str, str], ...] = ()`.
  3. In `render_split_authoring_prompt`, replace step 3 with: carry every one of the original plan's prerequisites exactly as written onto EVERY new child plan. Add a step instructing the agent to give the new orchestrator a `## Split coverage` table (placed after `## Cross-IPD validation`) with one row per original `E-*` item, deferred row, and open question, using only the dispositions `covered` and `deferred`, and to stop and report rather than drop or decline any obligation. Keep the existing instruction not to modify, retire, or unlink the original.
  - Depends on: E-01
  - Expected outcome: a child set missing an original obligation fails `validate_split_set`, a weaker or partly carried prerequisite fails `apply_split_graph_and_retire` before any mutation, and the authoring prompt names both requirements.
  - Execution state: pending

- [ ] E-03 Wire the map check into `runner_shared._run_post_review_split` and protect the original from the authoring turn.
  1. After the split authoring turn returns and before `review_split.validate_split_set` is called, compare `plan_file.read_bytes()` with the `orig_plan_bytes` snapshot already taken before authoring. If they differ, call `_record_split_failure("split authoring modified the original plan", ...)` with the new plans and logs, which restores the original through `rollback_split_artifacts`, and return.
  2. Pass `original_text=orig_plan_bytes.decode("utf-8")` to `review_split.validate_split_set`, so the check always uses the pre-authoring text rather than whatever is on disk.
  3. Record `val.coverage_mapping` as `attempt["review_split_coverage_mapping"]` and include it as `coverage_mapping` in both the `review-split-failed` and `review-split-completed` events, so a reviewer sees the obligation-to-replacement map in `events.jsonl` and in run state.
  - Depends on: E-02
  - Expected outcome: a split whose map omits an original obligation ends with `review_split_outcome: failed`, the original plan and metadata log byte-identical to their pre-split state, and the new plan files and logs deleted.
  - Execution state: pending

### Task group 3: Tests and verification

- [ ] E-04 Add behavioral tests in a new `tests/test_split_coverage.py` (marked `pytestmark = pytest.mark.core`) and extend `tests/test_review_split.py`.
  1. In `tests/test_split_coverage.py`, call `original_obligations` and `check_obligation_map` on real plan texts and assert the results: a fully covered map passes; an omitted `E-*` item fails naming it (the export-feature reproduction from findings `78vew-rik42`); a row naming a non-child carrier fails; a row naming an `E-*` id absent from the child fails; an `execution` obligation marked `deferred` fails; a `declined` row fails with the human-needed text; an original deferred row re-mapped to its own carrier passes, and to a different carrier fails; a live open question is inventoried and a resolved one is not; a missing `## Split coverage` section fails for every obligation.
  2. In `tests/test_review_split.py`, extend `_conforming_orch_body` with an optional `split_coverage_rows` argument that renders the `## Split coverage` table, and extend `_build_valid_split_set` to pass a covering row for the fixture original's `E-01`. Add `apply_split_graph_and_retire` tests for: one child carrying `exists:ipd:preq01` while the original requires `executed:preq01` (refused, original and logs unchanged); two children where only one carries `executed:preq01` (refused, error names the other child); two children both carrying it (accepted, both children's metadata keep the edge).
  3. Add a scripted-host test (both `oc` and `agy`, via `_run_scripted_review`) whose `split_handler` authors a valid Set whose map omits the original's `E-01`; assert `review_split_outcome == "failed"`, a `review-split-failed` event with `coverage_mapping`, the original still in `pending/` with `from_backlog` and `blocks_release` intact, and no new plan files. Add one whose `split_handler` also edits the original plan file; assert the failure reason `split authoring modified the original plan` and the restored original bytes.
  4. Keep `test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion` and `test_scripted_host_refuses_split_for_split_born_plan` passing unchanged; they cover `REFUSAL_APPROVED` and `REFUSAL_ALREADY_SPLIT`.
  - Depends on: E-03
  - Expected outcome: the new and extended tests pass and fail when the corresponding rule is removed.
  - Execution state: pending

- [ ] E-05 Run verification and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py`.
  2. Run `python3 -m mypy agent_workflows/split_coverage.py agent_workflows/review_split.py agent_workflows/runner_shared.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Commit only the declared scope paths plus this plan with `aw commit 60tay-niz17 -- <paths>`, after checking `git diff --cached --name-only`.
  - Depends on: E-04
  - Expected outcome: all listed suites, mypy, the bare core tier, and the sanitizer pass, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `review_split` refusal codes are module constants (`REFUSAL_APPROVED`, `REFUSAL_ALREADY_SPLIT`) so tests detect each refusal individually (GUIDING_PRINCIPLES P16).
- The split transaction snapshots every affected metadata log and restores it through `review_split.rollback_split_artifacts` on any exception; a check that raises before Step A ("Copy provenance/release gates") therefore leaves nothing to undo.
- `runner_shared._run_post_review_split` reports every failure through its local `_record_split_failure`, which deletes the new plans and logs, restores the original, and appends a `review-split-failed` event.
- `artifact_meta.parse_item_dependencies_field` parses an edge into `condition`, `target_type`, `required_status`, and `target_id6`; `review_split._edge_signature` normalizes those four into the comparison key.
- `check_engine._deferred_section_obligations` and `check_engine._question_obligations` are the existing inventories of deferred rows and live questions used by the durable-carrier gate; reusing them keeps one definition of "an obligation that needs a carrier".
- `tests/test_review_split.py` is marked `core`, builds repositories with `RecordBuilder` and `_create_plan_record`, and drives the real runner with `_run_scripted_review` on both `oc` and `agy` host labels.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `review_split.validate_split_set` signature and checks 1 to 6 in its docstring | The original plan is not an input. Lint, carriers, and new-orchestrator readiness are checked; nothing compares the replacement with the original. Findings `78vew-rik42` reproduced an omitted export feature accepted with `Validation errors: ()`. |
| F-02 | `review_split.apply_split_graph_and_retire`, "if sig not in child_edge_sigs and sig[3] not in child_target_ids:" | A prerequisite counts as carried when any child has an edge to the same target under any condition, and only one child needs it. |
| F-03 | `runner_shared._run_post_review_split`, "orig_plan_bytes = plan_file.read_bytes()" | The original's bytes are snapshotted before authoring, but nothing checks afterwards that the authoring agent left the original unchanged; an agent could shrink the original's obligations before any comparison. |
| F-04 | Lint experiment: `ipd_lint.lint_text` on an orchestrator with an added `## Split coverage` H2 before `## Deferred / out of scope (with reason)` | No new diagnostics. `runner_shared.parse_declared_child_orders` was unchanged, and `runner_shared.orchestrator_probe_excerpt` did not include the table, so the existing orchestrator retirement gate and coverage probe are unaffected. The same table placed as an H3 under `## Child IPDs, sequence, and dependencies` was misread as child rows, which is why the map is its own H2. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `agent_workflows/split_coverage.py` with `original_obligations`, `parse_split_coverage_table`, and `check_obligation_map`.
2. `E-02`: In `agent_workflows/review_split.py`, require every child to carry every original prerequisite edge exactly, run the map check from `validate_split_set` when `original_text` is given, and update `render_split_authoring_prompt`.
3. `E-03`: In `agent_workflows/runner_shared.py::_run_post_review_split`, refuse when the authoring turn changed the original, validate against the pre-authoring text, and record the map in state and events.
4. `E-04`: Add `tests/test_split_coverage.py` and extend `tests/test_review_split.py`.
5. `E-05`: Verify and commit.

Every child carries every original prerequisite, rather than only the children an author says need it. The original could not start until each prerequisite was met, so a child that waits for the same prerequisites is never less safe than the original was. Asking the author to name which children need an edge would add a judgment that could silently drop an ordering guarantee, and the cost of the stricter rule is only that a child which could have started earlier waits as long as the original would have.

```mermaid
flowchart TD
    A["Split authoring turn returns"] --> B{"Original plan bytes unchanged?"}
    B -->|No| F["_record_split_failure: delete new plans, restore original"]
    B -->|Yes| C["validate_split_set(original_text=pre-authoring text)"]
    C --> D{"Every E-item, deferred row, live OQ mapped<br/>covered to a child E-id, or deferred to its own carrier?"}
    D -->|No| F
    D -->|Yes| E["Sibling 80wip-kot49: independent judge"]
    E --> G["apply_split_graph_and_retire"]
    G --> H{"Every child carries every original<br/>prerequisite edge exactly?"}
    H -->|No| F
    H -->|Yes| I["Transfer links, rewrite dependents, retire original"]
```

## Deferred / out of scope (with reason)

- The independent model judgment of semantic coverage, its fail-closed handling, and the retirement-time verdict requirement are assigned to sibling child `80wip-kot49` (Order 02).
  - Carrier: 80wip-kot49
- The spec `34var-nim29` Section 10 amendment and the CHANGELOG entry are assigned to sibling child `40bas-ted77` (Order 03).
  - Carrier: 40bas-ted77
- Recovery for rejected plans outside the automatic split, including human-approved scope reduction and manual replacement, is backlog item `89xag-dey90`. This plan routes every scope reduction to a human by refusing the automatic split.
  - Carrier: 89xag-dey90

## Scope check

- Over-scope: none. Each path is the new check module, the split transaction, its single runner caller, or their tests.
- Under-scope: none for the deterministic half. The `- Item-Dependencies` interaction with plan `54rus-hug83` is limited to `apply_split_graph_and_retire`: that plan adds a lifecycle-policy check immediately before retirement (Step D), while this plan changes the prerequisite check that runs before Step A. The two edits touch different blocks of the same function and the runner's merge-and-revalidate gate reconciles them; whichever lands second re-runs `tests/test_review_split.py`.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/split_coverage.py agent_workflows/review_split.py agent_workflows/runner_shared.py` (`V-05`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Spec `34var-nim29` Section 10 changes because of this plan (the prerequisite rule and the coverage map). The amendment is made by sibling `40bas-ted77`, which runs after both code children so the spec text describes what shipped.
- Docstrings of `validate_split_set`, `apply_split_graph_and_retire`, and `_run_post_review_split` are updated in place.

## Open questions

### OQ-01: Should a prerequisite be required on every child or only on the children that need it?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Every child. The original could not execute until each of its prerequisites was met, so requiring the same edges on each child preserves exactly the original's ordering and needs no judgment about which child "needs" what. Backlog `27nik-res48` Acceptance asks that "the design states how each affected child retains the required condition"; under this rule every child is affected and each carries the exact edge, checked by `_edge_signature` equality in `apply_split_graph_and_retire`.

### OQ-02: May an automatic split defer or decline an original obligation?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Only when the original itself already deferred it. An original deferred row or live question may keep its existing carrier; every original `E-*` item must be covered by a child `E-*` item. Any other deferral or decline is a scope change, and backlog `27nik-res48` Outcome requires preserving the original when the agreed coverage cannot be established, so the automatic split refuses and a human decides through the path tracked by `89xag-dey90`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the pytest output of `python3 -m pytest -o addopts="" -v tests/test_split_coverage.py` showing a passing test for each of: covered map, omitted `E-*` item, non-child carrier, absent child `E-*` id, deferred `E-*` item, declined row, original deferred row with same and with different carrier, open versus resolved question inventory, and missing `## Split coverage` section.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the pytest output for the three new `apply_split_graph_and_retire` prerequisite tests in `tests/test_review_split.py` (weaker same-target edge refused, one of two children missing the edge refused naming that child, both children carrying it accepted), and paste the `render_split_authoring_prompt` output for an original with `executed:preq01` showing the every-child prerequisite step and the `## Split coverage` step.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the pytest output of the two new scripted-host tests on both `oc` and `agy` (omitted obligation, edited original). Code path: `runner_shared.run_review_sequence` calls `_run_post_review_split` on an R6 `no-go`; the tests' `split_handler` creates the observed split. Also paste `git diff -- agent_workflows/runner_shared.py` limited to `_run_post_review_split`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the pytest output showing `test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion`, `test_scripted_host_refuses_split_for_split_born_plan`, and `test_apply_split_graph_transfer_dependencies_and_carrier_closability` passing after the fixture changes.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste the final lines of the targeted pytest run, the mypy summary line, the bare `python3 -m pytest` summary line, the `aw sanitize --agent` result record, and the `git diff --cached --name-only` output taken before `aw commit 60tay-niz17`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 60tay-niz17`): `agent_workflows/split_coverage.py`, `agent_workflows/review_split.py`, `agent_workflows/runner_shared.py`, `tests/test_split_coverage.py`, `tests/test_review_split.py`, plus this plan; justify any other edit with `--scope-reason` at finalize. Paste actual command output for every `V-*` item. Move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms.

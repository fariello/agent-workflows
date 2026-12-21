---
id: 60tay-niz17
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/60tay-niz17.jsonl; use `aw show 60tay-niz17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Map every original plan obligation to the replacement Set before an automatic split

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make the automatic plan split refuse, before any record changes, when the replacement Set does not map every obligation of the original plan to a replacement child or to a deferral the original already carried, and when any child lacks one of the original's prerequisite edges exactly as written. This closes the deterministic half of backlog item `27nik-res48`: today `review_split.validate_split_set` never reads the original plan, and `review_split.apply_split_graph_and_retire` accepts a prerequisite carried by any single child under any condition (findings `78vew-rik42`). The semantic half, an independent model judgment, is sibling child `80wip-kot49`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Obligation inventory and map check

- [x] E-01 Create `agent_workflows/split_coverage.py`, a module that inventories an original plan's obligations and checks the replacement Set's `## Split coverage` map against them. It imports only the standard library and the first-party modules named below (`ipd_lint`, `check_engine`, `ipd_schema`, `ipd_set_plan`), adds no third-party dependency, and must not import `review_split` or `runner_shared` (both import it).
  1. Define `H_SPLIT_COVERAGE = "Split coverage"`, the H2 heading the new Order-00 orchestrator carries. Do not add it to `ipd_schema.CHILD_H2_ORDER` or `ORCHESTRATOR_H2_ORDER`: `ipd_lint` order-checks only the known H2 subsequence, and an unknown H2 placed after `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)` adds no lint diagnostic (measured, see Findings F-04).
  2. Define the frozen dataclass `Obligation(key, kind, text, carrier, carrier_declined, carrier_evidence)`, where `kind` is `execution` (an `E-*` leaf), `deferred` (a `## Deferred / out of scope (with reason)` row), or `question` (an open question whose `Status` is `open` or `deferred`); `key` is the E id (`E-03`), the deferred locator (`deferred row 2`), or the OQ id (`OQ-01`); `text` is the leaf text, the deferred bullet line, or the question heading; and `carrier`, `carrier_declined`, and `carrier_evidence` are the row's `Carrier`, `Carrier-Declined`, and `Carrier-Evidence` values from `CarrierObligation.fields` for deferred rows and questions, and empty for `execution` obligations.
  3. Add `original_obligations(plan_text, open_questions=None) -> tuple[Obligation, ...]`. Read `E-*` leaves from `ipd_lint.parse(plan_text).exec_leaves`, keeping only leaves whose `kind == "E"` (the list also retains malformed `other` leaves), deferred rows from `check_engine._deferred_section_obligations(plan_text)`, and live questions from `check_engine._question_obligations(open_questions, plan_text=plan_text)` (callers pass `open_questions.unified_open_questions(...)` so metadata-log questions count). Return them in document order.
  4. Add `parse_split_coverage_table(orchestrator_text) -> tuple[SplitCoverageRow, ...]` that reads the first markdown table under `## Split coverage`, using `ipd_set_plan._split_table_row` (backtick-aware). The header is `| Original | Disposition | Carrier | Replacement item |`. Strip backticks from every cell. A missing section yields an empty tuple.
  5. Add `check_obligation_map(original_id6, obligations, orchestrator_text, child_texts_by_id6) -> MapCheckResult(ok, errors, mapping)`. `original_id6` is used only to name the original in error text. `child_texts_by_id6` maps each new child id6 (never the orchestrator) to its plan text. Apply these rules and report every violation, not only the first:
     - every obligation key has exactly one row, and no row names a key the original does not have;
     - Disposition `covered` requires `Carrier` to be a child id6 of the new Set and `Replacement item` to name one or more comma-separated `E-*` ids, each present as a `kind == "E"` leaf in that child's `ipd_lint.parse(...).exec_leaves`;
     - Disposition `deferred` is accepted only for a `deferred` or `question` obligation, and only when it keeps the disposition the original row already had. When the original row names a `Carrier`, the map row's `Carrier` cell must name the same id6 set (compare the good tokens of `ipd_schema.parse_carrier_ids` on both values). When the original row names no `Carrier` but has a non-empty `Carrier-Declined` or `Carrier-Evidence`, the map row's `Carrier` cell must be `-`. A `deferred` row for an original row that has none of the three fields is an error saying the original never gave it a carrier, so a human must place it. No other carrier is accepted, even one that resolves: re-homing an obligation is a scope decision. An `execution` obligation marked `deferred` is an error whose text says the automatic split may not move planned work out of the Set;
     - any other Disposition, including `declined` and `dropped`, is an error whose text says a scope reduction needs a human and names the obligation.
     `mapping` is a tuple of `(key, disposition, carrier, replacement_item)` rows for evidence, built from the parsed table rows whether or not they pass. The function never raises on malformed input; it reports it.
  - Depends on: none
  - Expected outcome: `split_coverage.original_obligations` lists every `E-*`, deferred row, and live question of a plan, and `split_coverage.check_obligation_map` returns `ok=False` with one error per unmapped, mis-mapped, or scope-reducing obligation.
  - Execution state: performed

### Task group 2: Split transaction and runner wiring

- [x] E-02 Change `agent_workflows/review_split.py` so the original's obligations and prerequisites are enforced on the split path.
  1. In `apply_split_graph_and_retire`, replace the prerequisite test `if sig not in child_edge_sigs and sig[3] not in child_target_ids:` with a per-child test: for every original edge whose target is not the original itself, EVERY child in `child_id6s` must carry an edge whose `_edge_signature` equals the original's. Build each child's signature set separately (drop the pooled `child_edge_sigs` and `child_target_ids` sets); a child whose `item_dependencies` does not parse as `listed` (for example `none`) carries no edges and therefore fails for every original edge. Report each `(child id6, missing edge raw)` pair in the `ValueError` text, keeping the existing prefix `original prerequisite(s) not carried` so `test_apply_split_rollback_on_missing_original_prerequisite` still matches. A same-target edge with a different condition (for example `exists:ipd:preq01` for an original `executed:preq01`) does not count. Keep the check where it is today, before Step A ("Copy provenance/release gates"), so a refusal mutates nothing. Because the comparison is now exact, make `_edge_signature` map a plural legacy `target_type` to its registry type through `artifact_meta._LEGACY_PLURAL_TO_TYPE` (so a structured `"target_type": "plans"` edge equals a parsed `executed:preq01`, whose type is `ipd`); `_edge_signature` has no other caller.
  2. Add the keywords `original_text: str | None = None` and `original_id6: str | None = None` to `validate_split_set`. When `original_text` is given, read the original's open questions with `open_questions.unified_open_questions(root, None, original_text, artifact_id=original_id6)`. Passing `artifact_id` is required: with no path and a text that may lack its `id:` mirror, `open_questions._resolve_artifact_id_for_oq` can resolve no id and metadata-log (`v2`) questions would be silently missed. Then call `split_coverage.original_obligations` and `split_coverage.check_obligation_map` with the text of the Order-00 plan and a `{child id6: text}` dict for the Order-01+ plans the function already identified, and append each map error to `errors` prefixed `split coverage:`. Run the map check only when exactly one orchestrator was identified; otherwise the existing structural errors already fail the Set. Expose the map rows on `SplitSetValidation` as a new field `coverage_mapping: tuple[tuple[str, str, str, str], ...] = ()`, set on every return path that reaches the map check. Add check 7 (the coverage map) to the docstring. When `original_text` is `None`, behavior is unchanged, so existing callers and tests keep passing.
  3. In `render_split_authoring_prompt`, when `original_dependencies` is not none, change step 3 to: carry every one of the original plan's prerequisites (`{original_dependencies}`) exactly as written onto EVERY new child plan. Unconditionally (also when the original has no dependencies) add the next numbered step instructing the agent to give the new orchestrator a `## Split coverage` table (placed after `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)`) with the header `| Original | Disposition | Carrier | Replacement item |` and one row per original `E-*` item, deferred row (`deferred row N`), and open question with status `open` or `deferred`, using only the dispositions `covered` and `deferred` as defined in E-01.5, and to stop and report rather than drop or decline any obligation. Shift the later step numbers by one so they stay consecutive. Add to the existing do-not-retire step that the agent must not modify the original plan file at all, because the runner refuses the split if it changes.
  - Depends on: E-01
  - Expected outcome: a child set missing an original obligation fails `validate_split_set`, a weaker or partly carried prerequisite fails `apply_split_graph_and_retire` before any mutation, and the authoring prompt names both requirements.
  - Execution state: performed

- [x] E-03 Wire the map check into `runner_shared._run_post_review_split` and protect the original from the authoring turn.
  1. After the split authoring turn returns with exit 0 and new plan files (after the existing `split_rc != 0` and "created no new plan files" refusals) and before `review_split.validate_split_set` is called, compare the current original plan bytes (`None` when `plan_file` no longer exists) with the `orig_plan_bytes` snapshot already taken before authoring. If they differ, call `_record_split_failure("split authoring modified the original plan", new_plans=new_plan_paths, new_logs=new_meta_logs)`, which restores the original through `rollback_split_artifacts`, and return. If `orig_plan_bytes` is `None` (no original file before authoring), fail with `"original plan file missing before split authoring"` instead of validating. Apply the same comparison to the original's metadata log against the existing `orig_meta_bytes` snapshot, failing with `"split authoring modified the original plan's metadata log"`: `v2` open questions live in that log, so resolving one there would shrink the inventory exactly as editing the plan text would.
  2. Pass `original_text=orig_plan_bytes.decode("utf-8")` and `original_id6=orig_id6` to `review_split.validate_split_set`, so the check always uses the pre-authoring text rather than whatever is on disk and finds the original's metadata-log questions.
  3. Give `_record_split_failure` a keyword `coverage_mapping: Sequence[Sequence[str]] = ()` and write it as a `coverage_mapping` list of lists in the `review-split-failed` event. Pass `val.coverage_mapping` from the validation-failure call and from the graph-transfer-failure call. Record `val.coverage_mapping` as `attempt["review_split_coverage_mapping"]` (a list of lists, so run state stays JSON) and include it as `coverage_mapping` in the `review-split-completed` event, so a reviewer sees the obligation-to-replacement map in `events.jsonl` and in run state.
  - Depends on: E-02
  - Expected outcome: a split whose map omits an original obligation, or whose authoring turn changed the original plan or its metadata log, ends with `review_split_outcome: failed`, the original plan and metadata log byte-identical to their pre-split state, and the new plan files and logs deleted.
  - Execution state: performed

### Task group 3: Tests and verification

- [x] E-04 Add behavioral tests in a new `tests/test_split_coverage.py` (marked `pytestmark = pytest.mark.core`) and extend `tests/test_review_split.py`.
  1. In `tests/test_split_coverage.py`, call `original_obligations` and `check_obligation_map` on real plan texts and assert the results: a fully covered map passes; an omitted `E-*` item fails naming it (the export-feature reproduction from findings `78vew-rik42`); a row naming a non-child carrier fails; a row naming an `E-*` id absent from the child fails; an `execution` obligation marked `deferred` fails; a `declined` row fails with the human-needed text; an original deferred row re-mapped to its own carrier passes, and to a different carrier fails; an original deferred row with only `Carrier-Declined` mapped `deferred` with Carrier `-` passes; a live open question is inventoried and a resolved one is not, both for a legacy Markdown question and for a `format: v2` question dict shaped as `open_questions.unified_open_questions` returns it; a missing `## Split coverage` section fails for every obligation.
  2. In `tests/test_review_split.py`, extend `_conforming_orch_body` with an optional `split_coverage_rows` argument that renders the `## Split coverage` table after `## Cross-IPD validation`, and extend `_build_valid_split_set` with a `split_coverage_rows` argument whose default is one covering row `E-01 | covered | <child_id6> | E-01` (the fixture original built by `_create_plan_record` with the default `_conforming_child_body()` has exactly one `E-01`, no deferred rows, and no open questions), so `test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue` keeps passing once the runner passes `original_text`. Add `validate_split_set` cases with `original_text`: the default covering map is valid and `coverage_mapping` holds the row; an empty map fails with a `split coverage:` error. Existing `test_validate_split_set_matrix` rows, which pass no `original_text`, stay unchanged. Add `apply_split_graph_and_retire` tests for: one child carrying `exists:ipd:preq01` while the original requires `executed:preq01` (refused, original and logs unchanged); two children where only one carries `executed:preq01` (refused, error names the other child); two children both carrying it (accepted, both children's metadata keep the edge).
  3. Add a scripted-host test (both `oc` and `agy`, via `_run_scripted_review`) whose `split_handler` authors a valid Set whose map omits the original's `E-01`; assert `review_split_outcome == "failed"`, a `review-split-failed` event with `coverage_mapping`, the original still in `pending/` with `from_backlog` and `blocks_release` intact, and no new plan files. Add one whose `split_handler` also edits the original plan file; assert the failure reason `split authoring modified the original plan` and the restored original bytes. Add one whose `split_handler` appends an event to the original's metadata log through `artifact_meta.append`; assert the failure reason `split authoring modified the original plan's metadata log` and the restored log bytes.
  4. Keep `test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion` and `test_scripted_host_refuses_split_for_split_born_plan` passing unchanged; they cover `REFUSAL_APPROVED` and `REFUSAL_ALREADY_SPLIT`.
  - Depends on: E-03
  - Expected outcome: the new and extended tests pass and fail when the corresponding rule is removed.
  - Execution state: performed

- [x] E-05 Run verification and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py`.
  2. Run `python3 -m mypy agent_workflows/split_coverage.py agent_workflows/review_split.py agent_workflows/runner_shared.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Commit only the declared scope paths plus this plan with `aw commit 60tay-niz17 -- <paths>`, after checking `git diff --cached --name-only`.
  - Depends on: E-04
  - Expected outcome: all listed suites, mypy, the bare core tier, and the sanitizer pass, and one path-scoped commit lands.
  - Execution state: performed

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
| F-03 | `runner_shared._run_post_review_split`, "orig_plan_bytes = plan_file.read_bytes()" and `orig_meta_bytes` | The original's plan bytes and metadata-log bytes are snapshotted before authoring, but nothing checks afterwards that the authoring agent left either unchanged; an agent could shrink the original's obligations (plan text, or `v2` questions in the log) before any comparison. |
| F-04 | Lint experiment: `ipd_lint.lint_text` on an orchestrator with an added `## Split coverage` H2 before `## Deferred / out of scope (with reason)` | No new diagnostics. `runner_shared.parse_declared_child_orders` was unchanged, and `runner_shared.orchestrator_probe_excerpt` did not include the table, so the existing orchestrator retirement gate and coverage probe are unaffected. The same table placed as an H3 under `## Child IPDs, sequence, and dependencies` was misread as child rows, which is why the map is its own H2. |
| F-05 | `open_questions.unified_open_questions(repo_root, artifact_path, text, *, artifact_id=None, ...)` and `open_questions._resolve_artifact_id_for_oq` | Metadata-log (`v2`) questions are found only when an artifact id resolves from `artifact_id`, the text's `id:` mirror, or the path. The split check passes no path, so it passes `artifact_id=original_id6` explicitly. |
| F-06 | `check_engine._deferred_section_obligations` on the 52 pending plans (measured 2026-12-13) | Of 133 deferred rows, 81 name a `Carrier` and 52 carry only `Carrier-Declined`. A map rule that accepted `deferred` only with a named carrier would refuse almost every real split, so a declined-only row keeps its declined disposition with Carrier `-`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `agent_workflows/split_coverage.py` with `original_obligations`, `parse_split_coverage_table`, and `check_obligation_map`.
2. `E-02`: In `agent_workflows/review_split.py`, require every child to carry every original prerequisite edge exactly, run the map check from `validate_split_set` when `original_text` is given (with `original_id6` so metadata-log questions count), and update `render_split_authoring_prompt`.
3. `E-03`: In `agent_workflows/runner_shared.py::_run_post_review_split`, refuse when the authoring turn changed the original plan or its metadata log, validate against the pre-authoring text, and record the map in state and events.
4. `E-04`: Add `tests/test_split_coverage.py` and extend `tests/test_review_split.py`.
5. `E-05`: Verify and commit.

Every child carries every original prerequisite, rather than only the children an author says need it. The original could not start until each prerequisite was met, so a child that waits for the same prerequisites is never less safe than the original was. Asking the author to name which children need an edge would add a judgment that could silently drop an ordering guarantee, and the cost of the stricter rule is only that a child which could have started earlier waits as long as the original would have.

```mermaid
flowchart TD
    A["Split authoring turn returns"] --> B{"Original plan and metadata log<br/>bytes unchanged?"}
    B -->|No| F["_record_split_failure: delete new plans, restore original"]
    B -->|Yes| C["validate_split_set(original_text=pre-authoring text, original_id6)"]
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

- Spec `34var-nim29` Section 10 changes because of this plan (the prerequisite rule and the coverage map). The amendment is made by sibling `40bas-ted77`, which runs after both code children so the spec text describes what shipped. Its wording "only to the carrier it already had" must also cover an original row that carried only `Carrier-Declined` or `Carrier-Evidence`, which keeps that disposition with Carrier `-` (E-01.5, Findings F-06); `40bas-ted77` reads the shipped `split_coverage.check_obligation_map` docstring when it writes the amendment.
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

- [x] V-01 validates E-01
  - Required evidence: paste the pytest output of `python3 -m pytest -o addopts="" -v tests/test_split_coverage.py` showing a passing test for each of: covered map, omitted `E-*` item, non-child carrier, absent child `E-*` id, deferred `E-*` item, declined row, original deferred row with same and with different carrier, declined-only original deferred row with Carrier `-`, open versus resolved question inventory (legacy and `v2`), and missing `## Split coverage` section.
  - Observed evidence:
    ```text
    collected 12 items

    tests/test_split_coverage.py::test_check_obligation_map_deferred_execution_item_fails PASSED [  8%]
    tests/test_split_coverage.py::test_check_obligation_map_declined_only_and_evidence_only_deferred_rows PASSED [ 16%]
    tests/test_split_coverage.py::test_check_obligation_map_declined_and_dropped_dispositions_fail PASSED [ 25%]
    tests/test_split_coverage.py::test_check_obligation_map_omitted_execution_item_fails PASSED [ 33%]
    tests/test_split_coverage.py::test_check_obligation_map_non_child_carrier_fails PASSED [ 41%]
    tests/test_split_coverage.py::test_original_obligations_legacy_open_vs_resolved_questions PASSED [ 50%]
    tests/test_split_coverage.py::test_check_obligation_map_unknown_duplicate_and_malformed_inputs PASSED [ 58%]
    tests/test_split_coverage.py::test_check_obligation_map_missing_section_fails_for_every_obligation PASSED [ 66%]
    tests/test_split_coverage.py::test_original_obligations_v2_open_vs_resolved_questions PASSED [ 75%]
    tests/test_split_coverage.py::test_check_obligation_map_covered_passes PASSED [ 83%]
    tests/test_split_coverage.py::test_check_obligation_map_absent_child_e_id_fails PASSED [ 91%]
    tests/test_split_coverage.py::test_check_obligation_map_original_deferred_same_and_different_carrier PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 12 passed in 0.22s ==============================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the pytest output for the three new `apply_split_graph_and_retire` prerequisite tests in `tests/test_review_split.py` (weaker same-target edge refused, one of two children missing the edge refused naming that child, both children carrying it accepted) and the two new `validate_split_set` `original_text` cases (covering map valid with `coverage_mapping` populated, empty map refused with a `split coverage:` error). Also paste the `render_split_authoring_prompt` output for an original with `executed:preq01` showing the every-child prerequisite step and the `## Split coverage` step, and for an original with `none` dependencies showing the `## Split coverage` step with consecutive step numbers.
  - Observed evidence:
    ```text
    tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_when_one_of_two_children_omits_prerequisite PASSED [ 21%]
    tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_accepts_when_both_children_carry_exact_prerequisite PASSED [ 31%]
    tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_weaker_same_target_prerequisite_edge PASSED [ 36%]
    tests/test_review_split.py::ReviewSplitMatrixTests::test_validate_split_set_with_original_text_covering_and_empty_map PASSED [ 47%]
    tests/test_review_split.py::ReviewSplitMatrixTests::test_render_split_authoring_prompt_steps_with_and_without_dependencies PASSED [ 52%]
    ============================== 19 passed in 6.09s ==============================

    === WITH executed:preq01 ===
    Split over-large plan `orig01` (`.aw/records/plans/pending/20261208-origset-01-orig01-big.ipd.md`) into a complete review-ready Plan Set.

    Check R6 recommended splitting this plan and Check S7 recorded `no-go`.
    Complete these steps in order:

    1. Choose a NEW valid mnemonic Set id (lowercase letters/digits/hyphens, <= 14 chars preferred, max 24 chars, distinct from any existing Set and from `origset`). Suggested Set id from R6: `revnew`.
    2. Author the complete new Set using `aw ipd scaffold`: exactly ONE Order-00 orchestrator (`--order 0 --kind orchestrator`) and at least ONE Order-01+ child plan (`--order 1`, `2`, ...). Write every plan in full with zero `TODO` placeholders, real `scope_paths`, valid `E-*`/`V-*` bijection, concrete pasted-evidence `V-*` checks, and durable carriers for any deferred items or open questions.
    3. Carry every one of the original plan's prerequisites (`executed:preq01`) exactly as written onto EVERY new child plan (the runner refuses the split if any child omits an edge or uses a different condition).
    4. Add a `## Split coverage` section to the new Order-00 orchestrator (placed after `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)`) containing a markdown table with the header `| Original | Disposition | Carrier | Replacement item |` and one row for each original `E-*` item, deferred row (`deferred row N`), and open question with status `open` or `deferred`. Use only two dispositions: `covered` (Carrier is a new child id6 and Replacement item is one or more comma-separated `E-*` ids present in that child) or `deferred` (allowed only for an original deferred row or open question, keeping the original row's exact `Carrier` id6 set, or `-` when the original row carried only `Carrier-Declined` or `Carrier-Evidence`; never defer an `E-*` item and never re-home to a different carrier). Stop and report rather than drop, decline, or reduce scope for any obligation.
    5. Set every new plan's status to `to-review` (`aw ipd set to-review <id6> --no-commit --yes`) and verify `aw ipd lint --phase author` passes with zero errors.
    6. Run `aw ipd coverage <orchestrator-id6>` on the new Order-00 orchestrator so its coverage verdict is recorded and passes.
    7. Do NOT modify `orig01` (`.aw/records/plans/pending/20261208-origset-01-orig01-big.ipd.md`) or its metadata log at all (the runner refuses the split if either changes), do NOT retire `orig01`, do NOT unset its provenance/release gates, and do NOT rewrite other plans' dependencies; the runner performs the graph transfer and retirement transactionally after validating the new Set.
    8. End your reply with `AW-SPLIT-SET: <new-set-id>` on its own last line.

    === WITH none ===
    Split over-large plan `orig01` (`.aw/records/plans/pending/20261208-origset-01-orig01-big.ipd.md`) into a complete review-ready Plan Set.

    Check R6 recommended splitting this plan and Check S7 recorded `no-go`.
    Complete these steps in order:

    1. Choose a NEW valid mnemonic Set id (lowercase letters/digits/hyphens, <= 14 chars preferred, max 24 chars, distinct from any existing Set and from `origset`). Suggested Set id from R6: `revnew`.
    2. Author the complete new Set using `aw ipd scaffold`: exactly ONE Order-00 orchestrator (`--order 0 --kind orchestrator`) and at least ONE Order-01+ child plan (`--order 1`, `2`, ...). Write every plan in full with zero `TODO` placeholders, real `scope_paths`, valid `E-*`/`V-*` bijection, concrete pasted-evidence `V-*` checks, and durable carriers for any deferred items or open questions.
    3. Add a `## Split coverage` section to the new Order-00 orchestrator (placed after `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)`) containing a markdown table with the header `| Original | Disposition | Carrier | Replacement item |` and one row for each original `E-*` item, deferred row (`deferred row N`), and open question with status `open` or `deferred`. Use only two dispositions: `covered` (Carrier is a new child id6 and Replacement item is one or more comma-separated `E-*` ids present in that child) or `deferred` (allowed only for an original deferred row or open question, keeping the original row's exact `Carrier` id6 set, or `-` when the original row carried only `Carrier-Declined` or `Carrier-Evidence`; never defer an `E-*` item and never re-home to a different carrier). Stop and report rather than drop, decline, or reduce scope for any obligation.
    4. Set every new plan's status to `to-review` (`aw ipd set to-review <id6> --no-commit --yes`) and verify `aw ipd lint --phase author` passes with zero errors.
    5. Run `aw ipd coverage <orchestrator-id6>` on the new Order-00 orchestrator so its coverage verdict is recorded and passes.
    6. Do NOT modify `orig01` (`.aw/records/plans/pending/20261208-origset-01-orig01-big.ipd.md`) or its metadata log at all (the runner refuses the split if either changes), do NOT retire `orig01`, do NOT unset its provenance/release gates, and do NOT rewrite other plans' dependencies; the runner performs the graph transfer and retirement transactionally after validating the new Set.
    7. End your reply with `AW-SPLIT-SET: <new-set-id>` on its own last line.
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the pytest output of the three new scripted-host tests on both `oc` and `agy` (omitted obligation, edited original plan, edited original metadata log). Code path: `runner_shared.run_review_sequence` calls `_run_post_review_split` on an R6 `no-go`; the tests' `split_handler` creates the observed split. Also paste `git diff -- agent_workflows/runner_shared.py` limited to `_run_post_review_split`.
  - Observed evidence:
    ```text
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_coverage_map_omits_obligation PASSED [ 84%]
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_authoring_edits_original_meta_log PASSED [ 89%]
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_authoring_edits_original_plan PASSED [100%]
    ============================== 19 passed in 6.09s ==============================
    ```
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index f49847249..cee9d21ed 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -43006,9 +43006,12 @@ def _run_post_review_split(
         """Execute the automated Stage 2 split step after an R6 `no-go` review (spec 34var-nim29 Section 10).

         Enforces pre-review `approved` and `split_from` refusals, authors the replacement Set in
    -    the review lane, validates the Set, performs transactional graph transfer and retirement
    -    with full rollback on failure, allowlists split paths for review-lane commit, and records
    -    new Set plans in `next_actions` without enqueuing them into `state["queue"]`.
    +    the review lane, refuses if the authoring turn modified the original plan file or its
    +    metadata log, validates the Set (including the `## Split coverage` obligation map against
    +    the pre-authoring original plan text and metadata-log open questions), performs
    +    transactional graph transfer and retirement with full rollback on failure, records
    +    `coverage_mapping` in state and events, allowlists split paths for review-lane commit,
    +    and records new Set plans in `next_actions` without enqueuing them into `state["queue"]`.
         """
         from agent_workflows import artifact_meta as _am, review_split

    @@ -43111,6 +43114,7 @@ def _run_post_review_split(
             new_plans: Sequence[Path] = (),
             new_logs: Sequence[Path] = (),
             errors: Sequence[str] = (),
    +        coverage_mapping: Sequence[Sequence[str]] = (),
         ) -> None:
             snaps: dict[Path, bytes] = {}
             if orig_meta_log is not None and orig_meta_bytes is not None:
    @@ -43136,6 +43140,7 @@ def _run_post_review_split(
                     "attempt": attempt_no,
                     "reason": reason,
                     "errors": list(errors),
    +                "coverage_mapping": [list(row) for row in coverage_mapping],
                 },
             )
             save_state(run_dir, state)
    @@ -43195,6 +43200,38 @@ def _run_post_review_split(
             )
             return session_id

    +    if orig_plan_bytes is None:
    +        _record_split_failure(
    +            "original plan file missing before split authoring",
    +            new_plans=new_plan_paths,
    +            new_logs=new_meta_logs,
    +        )
    +        return session_id
    +
    +    current_orig_plan_bytes = (
    +        plan_file.read_bytes() if plan_file.is_file() else None
    +    )
    +    if current_orig_plan_bytes != orig_plan_bytes:
    +        _record_split_failure(
    +            "split authoring modified the original plan",
    +            new_plans=new_plan_paths,
    +            new_logs=new_meta_logs,
    +        )
    +        return session_id
    +
    +    current_orig_meta_bytes = (
    +        orig_meta_log.read_bytes()
    +        if (orig_meta_log is not None and orig_meta_log.is_file())
    +        else None
    +    )
    +    if current_orig_meta_bytes != orig_meta_bytes:
    +        _record_split_failure(
    +            "split authoring modified the original plan's metadata log",
    +            new_plans=new_plan_paths,
    +            new_logs=new_meta_logs,
    +        )
    +        return session_id
    +
         new_set_id = review_split.extract_split_set_from_reply(split_reply)
         if not new_set_id:
             inferred_sets: set[str] = set()
    @@ -43230,6 +43267,8 @@ def _run_post_review_split(
             new_set_id,
             new_plan_paths,
             original_set_id=orig_set_id,
    +        original_text=orig_plan_bytes.decode("utf-8"),
    +        original_id6=orig_id6,
         )
         if not val.valid or not val.orchestrator_id6:
             _record_split_failure(
    @@ -43237,6 +43276,7 @@ def _run_post_review_split(
                 new_plans=new_plan_paths,
                 new_logs=new_meta_logs,
                 errors=val.errors,
    +            coverage_mapping=val.coverage_mapping,
             )
             return session_id

    @@ -43256,6 +43296,7 @@ def _run_post_review_split(
                 f"split graph transfer or retirement failed: {exc}",
                 new_plans=new_plan_paths,
                 new_logs=new_meta_logs,
    +            coverage_mapping=val.coverage_mapping,
             )
             return session_id

    @@ -43275,6 +43316,8 @@ def _run_post_review_split(
             for pid, ppath in ordered_pairs
         ]

    +    coverage_mapping_list = [list(row) for row in val.coverage_mapping]
    +
         attempt["review_split_outcome"] = "completed"
         item["review_split_outcome"] = "completed"
         attempt["review_split_set_id"] = new_set_id
    @@ -43282,6 +43325,7 @@ def _run_post_review_split(
         attempt["review_split_paths"] = list(apply_res.touched_paths)
         attempt["review_split_orchestrator_id6"] = apply_res.orchestrator_id6
         attempt["review_split_child_id6s"] = list(apply_res.child_id6s)
    +    attempt["review_split_coverage_mapping"] = coverage_mapping_list
         attempt["next_actions"] = split_next_actions
         item["next_actions"] = split_next_actions
         attempt["generated_next_actions"] = split_next_actions
    @@ -43311,6 +43355,7 @@ def _run_post_review_split(
                 "rewritten_dependents": list(apply_res.rewritten_dependents),
                 "touched_paths": list(apply_res.touched_paths),
                 "next_actions": split_next_actions,
    +            "coverage_mapping": coverage_mapping_list,
             },
         )
         save_state(run_dir, state)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the pytest output showing `test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion`, `test_scripted_host_refuses_split_for_split_born_plan`, `test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue`, `test_apply_split_graph_transfer_dependencies_and_carrier_closability`, `test_apply_split_rollback_on_missing_original_prerequisite`, and `test_validate_split_set_matrix` passing after the fixture changes.
  - Observed evidence:
    ```text
    tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_graph_transfer_dependencies_and_carrier_closability PASSED [  5%]
    tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_missing_original_prerequisite PASSED [ 26%]
    tests/test_review_split.py::ReviewSplitMatrixTests::test_validate_split_set_matrix PASSED [ 63%]
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion PASSED [ 68%]
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_split_born_plan PASSED [ 73%]
    tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue PASSED [ 94%]
    ============================== 19 passed in 6.09s ==============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the final lines of the targeted pytest run, the mypy summary line, the bare `python3 -m pytest` summary line, the `aw sanitize --agent` result record, and the `git diff --cached --name-only` output taken before `aw commit 60tay-niz17`.
  - Observed evidence:
    ```text
    Targeted 5-file pytest:
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    83 passed in 7.48s

    mypy:
    Success: no issues found in 3 source files

    Bare python3 -m pytest:
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3650 passed, 1 skipped, 7 warnings in 22.36s

    aw sanitize --agent:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12353,"findings":0,"evidence":["leak-scan"],"next":null}

    git diff --cached --name-only (before aw commit 60tay-niz17):
    (empty - no pre-staged foreign paths; aw commit stages only the 6 declared scope paths)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 60tay-niz17`): `agent_workflows/split_coverage.py`, `agent_workflows/review_split.py`, `agent_workflows/runner_shared.py`, `tests/test_split_coverage.py`, `tests/test_review_split.py`, plus this plan; justify any other edit with `--scope-reason` at finalize. This plan has no prerequisite plans and no blocking open questions (OQ-01 and OQ-02 are resolved). Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 60tay-niz17 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 60tay-niz17 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

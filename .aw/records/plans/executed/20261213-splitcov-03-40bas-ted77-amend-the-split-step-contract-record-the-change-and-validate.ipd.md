---
id: 40bas-ted77
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/40bas-ted77.jsonl; use `aw show 40bas-ted77`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend the split step contract, record the change, and validate Set splitcov end to end

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Amend the split-step contract in specification `34var-nim29` so it matches what Set `splitcov` built across children `60tay-niz17` and `80wip-kot49`. The original plan's obligations must be mapped and independently judged as covered before an automatic split may retire the original, prerequisites must be carried identically onto every child, the authoring turn must leave the original plan and its metadata log unchanged, and any doubt preserves the original. Add the `CHANGELOG.md` entry, and run whole-Set validation against backlog item `27nik-res48` on the combined code. Without this plan, specification `34var-nim29` would still say `"The original's prerequisites move to the child plans that need them."` and would describe no coverage step, leaving later plans reviewed against an outdated contract.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Spec amendment

- [x] E-01 Amend `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md#10. Split step` from the shipped `split_coverage`, `review_split`, and `runner_shared` behavior.
  1. In step 2 ("Authoring"), add: the new orchestrator carries a `## Split coverage` table (placed after `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)`) with one row per original `E-*` item, `## Deferred / out of scope (with reason)` row, and open question (status `open` or `deferred`, including metadata-log `format: v2` questions). Each row's Disposition is `covered`, naming a child id6 and one or more comma-separated `E-*` ids present in that child, or `deferred`, which is allowed only for an original deferred row or live open question and only when it keeps the disposition the original already had: the same carrier id6 set when the original named a `Carrier`, or Carrier `-` when the original carried only `Carrier-Declined` or `Carrier-Evidence`. Re-homing an obligation to another carrier, marking a carrier-less row `deferred`, marking an `E-*` item `deferred`, or using any other disposition (such as `declined` or `dropped`) is refused as a scope reduction requiring a human. The authoring agent must not modify the original plan file or the original's metadata log (`.aw/records/meta/<id6>.jsonl`); if either changes, the split fails and rolls back.
  2. In step 3 ("Graph changes"), replace the bullet `"The original's prerequisites move to the child plans that need them."` with: every child plan carries every one of the original's `item_dependencies` edges with the same condition, normalized target type, status, and target id6 (before any graph mutation runs). A child with no listed dependencies fails for every original edge, and an edge to the same target under a different condition does not count.
  3. Insert a new step 4, **Coverage**, before Retirement, and renumber the later steps 5 to 8 (keeping Graph changes as step 3 so Section 12's `Section 10 step 3` reference stays intact, while stating explicitly that Coverage runs after Authoring validation and before the graph-changes-and-retirement transaction mutates any record). State the following in step 4: the runner checks the map against the original's pre-authoring text and metadata-log open questions; it then asks an independent, session-free model turn (on an excerpt built from the same obligation inventory including metadata-log `format: v2` questions, bounded to 100,000 characters and 100,000 UTF-8 bytes) whether the replacement Set as a whole requires every outcome, constraint, and deferral of the original, with `QUOTE:` lines grounded strictly against the `ORIGINAL PLAN` part. The original is retired only when the answer is `covered`, the original's SHA-256 digest still matches, and the evidence's `original_id6` matches the target original. An `uncovered` answer with grounded quotes, an `unknown` answer, a judge that could not be reached after the run's retry budget (`could-not-ask`), an excerpt over the character or UTF-8 byte limit, a host with no session-free turn (today `kiro` and `codex`), and missing, mismatched-id6, or stale evidence all preserve the original. No flag overrides this. A narrower replacement is a human decision made outside the automatic split. State explicitly that `aw ipd lint`, `aw ipd set to-review`, and `aw ipd coverage` on the new orchestrator prove structure and the new Set's internal coverage only; they are not evidence that the original is covered.
  4. In step 2, change `"before step 4"` to `"before step 4 (Coverage)"`. Keep new step 5 (formerly 4, "Retirement"), new step 7 (formerly 6, "Queue"), and new step 8 (formerly 7, "Bound") unchanged in substance. In new step 6 (formerly 5, "Failure"), change `"If step 2 or 3 fails"` to `"If step 2, 3, 4, or 5 fails"`, and add that the original keeps its location in `pending/`, its metadata log bytes, `From-Backlog`, `From-Spec`, `Blocks-Release`, and dependency edges, and that other plans' edges to it are unchanged. Confirm the closing paragraph after step 8 and Section 12's `Split field moves (Section 10 step 3)` still refer accurately to step 3 ("Graph changes"). Search the spec for every other reference to a Section 10 step number with `grep -n "step [0-9]" <spec>` and update each.
  5. Add a closing paragraph naming the shipped evidence a reviewer reads: the `review-split-coverage-judged` event in the run's `events.jsonl` carrying the `SplitCoverageEvidence` fields (`answer`, `original_id6`, `original_digest`, `host`, `detail`, `quotes`, `mapping`), the `review-split-completed` and `review-split-failed` events in `events.jsonl` each carrying `coverage_mapping`, `attempt["review_split_coverage"]` and `attempt["review_split_coverage_mapping"]` in run state, the `## Split coverage` table on the new orchestrator, and the durable `split coverage of <original-id6>` note in the new orchestrator's metadata log (`aw show <id6> --history`).
  - Depends on: none
  - Expected outcome: Section 10 describes the map (with the own-disposition deferral rule), the original plan and metadata-log unchanged rule, the exact per-child prerequisite rule, the Coverage step and fail-closed outcomes, and the shipped reviewer evidence keys, with consistent step numbers across the spec.
  - Execution state: performed

- [x] E-02 Add acceptance criteria to `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md#14. Acceptance criteria` and record the amendment on the spec's metadata log.
  1. After AC-17, add:
     - AC-18: A split whose replacement omits an original `E-*` item, maps it to no child `E-*` item, re-homes an original deferral to another carrier, or modifies the original plan file or its metadata log during authoring is refused before any record changes. The original stays in `pending/` with its links, and the new files are deleted. A split whose map (including Carrier `-` for declined-only or evidence-only original deferrals) and judgment both report `covered` retires the original. (Section 10, steps 2 and 4)
     - AC-19: A split is refused, and the original preserved, when the coverage judge answers `uncovered`, `unknown`, or `could-not-ask`, when the evidence is missing or names a different `original_id6`, and when the original changed after the judgment. (Section 10, step 4)
     - AC-20: A split is refused when a child carries an original prerequisite under a weaker condition to the same target, or when any one of several children lacks it. A split where every child carries the exact edge proceeds. (Section 10, step 3)
  2. Leave AC-11 and AC-12 unchanged; they still hold.
  3. Run `aw specs note 34var-nim29 --message "Section 10 and Section 14 amended by plan 40bas-ted77 (Set splitcov, backlog 27nik-res48): split coverage map, own-disposition deferral rule, original plan and metadata-log unchanged check, exact prerequisite carriage on every child, fail-closed coverage judgment."`. Do not hand-edit `.aw/records/meta/34var-nim29.jsonl`.
  - Depends on: E-01
  - Expected outcome: Section 14 lists AC-18 to AC-20 after AC-17, and `aw show 34var-nim29 --history` shows the amendment note.
  - Execution state: performed

### Task group 2: Changelog and whole-Set validation

- [x] E-03 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, beside the existing `- Fixed:` bullets. State that an automatic plan split (`agent_workflows/runner_shared.py::_run_post_review_split`, `agent_workflows/review_split.py::apply_split_graph_and_retire`, `agent_workflows/split_coverage.py`) no longer retires the original plan when the replacement Set drops an original obligation. The split now requires a `## Split coverage` map, unchanged original plan and metadata log, exact prerequisite edges on every child, and an independent `covered` judgment bound to the original's id6 and digest, preserving the original on any doubt (backlog `27nik-res48`). Write the bullet with zero em or en dashes, because `CHANGELOG.md` is user-facing prose.
  - Depends on: E-02
  - Expected outcome: `CHANGELOG.md` has exactly one new `- Fixed:` bullet naming backlog `27nik-res48` and containing zero em or en dashes.
  - Execution state: performed

- [x] E-04 Run whole-Set validation on the combined code and commit path-scoped.
  1. Confirm `60tay-niz17` and `80wip-kot49` are `executed` with `aw show 60tay-niz17` and `aw show 80wip-kot49`.
  2. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py tests/test_orchestrator_probe_quotes.py`.
  3. Map each backlog `27nik-res48` Acceptance test (and Set `splitcov` cross-plan requirement) to the passing test that proves it, using `python3 -m pytest -o addopts="" -v` output: an omitted obligation blocks retirement; a covered replacement proceeds; incomplete map, declined-only deferral (Carrier `-` accepted, re-homing refused), metadata-log tamper during authoring, `format: v2` open question in both map and judge excerpt, `unknown`, `could-not-ask`, mismatched `original_id6`, and stale evidence each preserve the original; rollback restores the original's file and metadata; provenance (`From-Backlog`, `From-Spec`), dependents, and release gates are preserved on refusal and transferred on success; the approved and split-born refusals still hold; a same-target edge with a weaker condition is refused; and several children each needing a prerequisite is enforced.
  4. Run bare `python3 -m pytest`, `aw check meta --agent` (verifying zero findings on Set `splitcov` and specification `34var-nim29`, and recording any unrelated pre-existing drift honestly if present), `aw sanitize --agent`, and `aw ipd lint --phase pre-transition --agent` on `40bas-ted77` plus `aw ipd lint --agent .aw/records/plans/pending/*-splitcov-*.ipd.md`.
  5. Commit only the spec, `CHANGELOG.md`, `.aw/records/meta/34var-nim29.jsonl`, and this plan with `aw commit 40bas-ted77 -- <paths>`, after checking `git diff --cached --name-only`, then verify `git show --stat HEAD`.
  - Depends on: E-03
  - Expected outcome: every listed suite and check passes on the combined code (with zero `splitcov` or `34var-nim29` meta drift), each Acceptance test is mapped to a passing test, and one path-scoped commit lands touching only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/40bas-ted77.jsonl`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- A plan may amend a specification when it lists the `.spec.md` path in `scope_paths` (`.aw/records/meta/<id6>.jsonl`) and explains why in `## Spec / documentation sync` (`AGENTS.md`, `"A PLAN MAY AMEND A SPEC, AND MUST DECLARE IT"`). Unattended runner runs require `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c), and the runners announce the declared spec edit before the run and reconcile it at the end.
- Spec status and history are owned by `aw specs`. A spec's metadata log is never hand-edited, and `aw specs note` appends a dated note.
- `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` entries are single bullets starting `- Fixed:`, `- Added:`, or `- Changed:`, naming the changed symbol and the backlog id.
- User-facing prose (`CHANGELOG.md`) carries zero em or en dashes (`AGENTS.md` execution contract).
- Cite code by SYMBOL (`path::Symbol`) or by a unique single-line quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md#10. Split step` step 3, `"The original's prerequisites move to the child plans that need them."` | The contract asks for prerequisites to reach the children "that need them" but names no check, and the code accepted any single child with any condition (backlog `27nik-res48`). |
| F-02 | `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md#10. Split step` steps 2 to 5 | No step compares the replacement with the original. Step 2 requires lint, `to-review`, and `aw ipd coverage` on the new orchestrator, which a reader can mistake for proof that the original is covered. |
| F-03 | `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md#14. Acceptance criteria`, AC-11 and AC-12 | The split ACs cover provenance transfer, dependent rewriting, the approved refusal, and authoring failure. None covers dropped obligations, the judge outcomes, metadata-log tampering, or prerequisite conditions. |

## Proposed changes (ordered, validatable)

1. `E-01`: Amend specification `34var-nim29` Section 10 with the `## Split coverage` map and own-disposition deferral rule, the original plan and metadata-log unchanged rule, the exact per-child prerequisite rule, the Coverage step and fail-closed outcomes, and the shipped reviewer evidence keys.
2. `E-02`: Add AC-18 to AC-20 to Section 14 and record the amendment note via `aw specs note 34var-nim29`.
3. `E-03`: Add the `CHANGELOG.md` `- Fixed:` bullet with zero em or en dashes.
4. `E-04`: Validate the whole Set, map every backlog `27nik-res48` Acceptance test to a passing test, and commit path-scoped.

```mermaid
flowchart LR
    C1["60tay-niz17 executed<br/>(map, exact edges, tamper check)"] --> C2["80wip-kot49 executed<br/>(independent judge, id6+digest)"]
    C2 --> E1["E-01 amend Section 10<br/>(steps, fail-closed, event keys)"]
    E1 --> E2["E-02 AC-18..AC-20 + spec note"]
    E2 --> E3["E-03 CHANGELOG Fixed bullet"]
    E3 --> E4["E-04 whole-Set validation<br/>+ Acceptance test map"]
```

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. The spec, the changelog, and the spec's metadata log (written only through `aw specs note`) are the only work paths changed.
- Under-scope: none. The code and tests live in `60tay-niz17` and `80wip-kot49`. This plan runs after both, so the spec amendment describes shipped behavior and validates the combined Set.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py tests/test_orchestrator_probe_quotes.py` (`V-04`).
- Bare `python3 -m pytest`, `aw check meta --agent`, `aw sanitize --agent`, and `aw ipd lint` on the Set's pending plans (`V-04`).
- `git diff` of the spec and `CHANGELOG.md`, `grep -n "step [0-9]"` on the spec, and `aw show 34var-nim29 --history` (`V-01` to `V-03`).

## Spec / documentation sync

- Specification `34var-nim29` Section 10 and Section 14 are amended by this plan, and `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` is declared in `scope_paths` (`.aw/records/meta/40bas-ted77.jsonl`). Why: the split step's contract changes. Retirement now requires an obligation map (with own-disposition deferrals), unchanged original plan and metadata log, exact prerequisite edges on every child, and an independent `covered` judgment bound to the original's id6 and digest. Every later plan touching automatic splitting is reviewed against Section 10, so it must state the new rule and must not present structural lint or new-orchestrator coverage as proof of original coverage.
- `CHANGELOG.md` gains one `- Fixed:` bullet under `## 2.0.0 (pending)` with zero em or en dashes.

## Open questions

### OQ-01: Does the spec amendment need fresh human approval of spec `34var-nim29`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No new spec status transition is needed. `AGENTS.md` says a plan that changes behavior a spec describes should carry the amendment in the same change and declare it in `scope_paths`. Human approval of this plan, which happens before execution, approves the amendment text written here (and unattended execution additionally requires `--ack-spec-edits <justification>` per specification `76hik-sih74` Section 2.5c). The spec stays `implementing`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` limited to Section 10, showing the authoring map text with the own-disposition deferral rule (including Carrier `-` for declined-only or evidence-only rows) and the original plan and metadata-log unchanged rule, the exact per-child prerequisite bullet, the new step 4 Coverage (explicitly running before graph mutation and retirement, with 100,000-char/UTF-8-byte excerpt, `format: v2` questions, `original_part` quote grounding, `original_id6` + digest binding, every fail-closed outcome, and the sentence that lint and new-orchestrator coverage are not original-coverage evidence), the renumbered steps 5 to 8, and the reviewer-evidence paragraph naming `review-split-coverage-judged` (with `mapping`), `review-split-completed` and `review-split-failed` (with `coverage_mapping`), `attempt["review_split_coverage"]` and `attempt["review_split_coverage_mapping"]`, `## Split coverage`, and the orchestrator metadata note. Also paste the output of `grep -n "step [0-9]" .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` showing every reference (including Section 12 `step 3`) is consistent.
  - Observed evidence:
    ````diff
    diff --git a/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md b/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    index c22d40ba4..5a507c036 100644
    --- a/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    +++ b/.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    @@ -515,14 +515,45 @@ execution unless `--full-auto` is used.

     When R6 recommends a split and S7 writes `no-go`, the runner schedules a split step for the plan.

    +```mermaid
    +flowchart TD
    +    Start["R6 recommends split and S7 writes no-go"] --> Gate{"Refusal case or Bound? (Step 1, Step 8)"}
    +    Gate -->|Yes| Keep["Preserve original in pending/"]
    +    Gate -->|No| Auth["Step 2: Authoring and structural checks"]
    +    Auth -->|Fails or edits original| Fail["Step 6: Failure and rollback"]
    +    Auth -->|Passes| Cov["Step 4: Coverage map and independent judge"]
    +    Cov -->|Not covered / error| Fail
    +    Cov -->|Covered + id6/digest match| Graph["Step 3: Graph changes and Step 5: Retirement"]
    +    Graph -->|Fails| Fail
    +    Graph -->|Succeeds| Queue["Step 7: Report new Set in next actions"]
    +```
    +
     1. **Refusal case.** If the plan was `approved` when the review began, the runner does not split it.
        The `no-go` and the proposed breakdown stay for a human.
     2. **Authoring.** An agent writes the new plans in full: an orchestrator at Order 00 and children at
        Order 01 and above, under a NEW Set id. Each new plan must pass `aw ipd lint --phase author` with
        no errors, be set to `to-review` with `aw ipd set`, and the orchestrator must pass
    -   `aw ipd coverage` before step 4. Scaffold output alone is
    +   `aw ipd coverage` before step 4 (Coverage). Scaffold output alone is
        not enough, because scaffolded plans carry `TODO` placeholders and
        `- Item-Dependencies: unresolved`.
    +
    +   The new orchestrator must carry a `## Split coverage` table placed after
    +   `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)`. The table must
    +   contain one row per original `E-*` item, `## Deferred / out of scope (with reason)` row, and open
    +   question with status `open` or `deferred` (including metadata-log `format: v2` questions). Each
    +   row's `Disposition` must be either:
    +   - `covered`, naming a replacement child id6 in `Carrier` and one or more comma-separated `E-*`
    +     ids present in that child in `Replacement item`; or
    +   - `deferred`, which is allowed only for an original deferred row or live open question and only
    +     when it keeps the disposition the original already had: the same `Carrier` id6 set when the
    +     original named a `Carrier`, or `Carrier` `-` when the original carried only `Carrier-Declined`
    +     or `Carrier-Evidence`.
    +
    +   Re-homing an obligation to another carrier, marking a carrier-less row `deferred`, marking an
    +   `E-*` item `deferred`, or using any other disposition (such as `declined` or `dropped`) is
    +   refused as a scope reduction requiring a human. The authoring agent must not modify the original
    +   plan file or the original's metadata log (`.aw/records/meta/<id6>.jsonl`); if either changes,
    +   the split fails and rolls back.
     3. **Graph changes.** In the same transaction:
        - The new plans take the original's `From-Backlog`, `From-Spec`, and `Blocks-Release` values, and
          those fields are removed from the original. Otherwise the superseded original stays a carrier
    @@ -530,23 +561,54 @@ When R6 recommends a split and S7 writes `no-go`, the runner schedules a split s
          (`agent_workflows/check_engine.py::_carrier_is_executed`).
        - Every other plan whose `- Item-Dependencies:` names the original is changed to name the new
          orchestrator.
    -   - The original's prerequisites move to the child plans that need them.
    -4. **Retirement.** The original moves to `.aw/records/plans/superseded/` through the existing tooled
    +   - Every child plan must carry every one of the original's `item_dependencies` edges with the same
    +     condition, normalized target type, status, and target id6 before any graph mutation runs. A
    +     child with no listed dependencies fails for every original edge, and an edge to the same target
    +     under a different condition does not count.
    +4. **Coverage.** Coverage runs after Authoring validation (step 2) and before the
    +   graph-changes-and-retirement transaction (steps 3 and 5) mutates any record. The runner checks
    +   the `## Split coverage` map against the original's pre-authoring text and metadata-log open
    +   questions. It then asks an independent, session-free model turn (on an excerpt built from the
    +   same obligation inventory, including metadata-log `format: v2` questions, bounded to 100,000
    +   characters and 100,000 UTF-8 bytes) whether the replacement Set as a whole requires every
    +   outcome, constraint, and deferral of the original, with `QUOTE:` lines grounded strictly against
    +   the `ORIGINAL PLAN` part (`original_part`). The runner retires the original only when the answer
    +   is `covered`, the original's SHA-256 digest still matches, and the evidence's `original_id6`
    +   matches the target original. An `uncovered` answer with grounded quotes, an `unknown` answer, a
    +   judge that could not be reached after the run's retry budget (`could-not-ask`), an excerpt over
    +   the 100,000-character or 100,000-UTF-8-byte limit, a host with no session-free turn (today `kiro`
    +   and `codex`), and missing, mismatched-`original_id6`, or stale evidence all preserve the
    +   original. No flag overrides this gate. A narrower replacement is a human decision made outside
    +   the automatic split. `aw ipd lint`, `aw ipd set to-review`, and `aw ipd coverage` on the new
    +   orchestrator prove structure and the new Set's internal coverage only; they are not evidence that
    +   the original plan is covered.
    +5. **Retirement.** The original moves to `.aw/records/plans/superseded/` through the existing tooled
        setter, `aw ipd set superseded <id6> -m "split into Set <new-setid>"`. That setter already
        relocates the file, appends the history entry, and updates the original Set's orchestrator history
        (`agent_workflows/status_set.py`, the block commented "When a child plan is retired"; verified by
        a `--dry-run` at spec review). It does not write the `RETIRED YYYY-MM-DD: ...` header that
        `.aw/records/plans/README.md` asks for; Order 06 makes the split write that header (or makes the
        setter write it) so the successor Set is named in the plan body, not only in history.
    -5. **Failure.** If step 2 or 3 fails, the new files are deleted and the original stays in
    -   `pending/`.
    -6. **Queue.** Under spec `76hik-sih74` Section 2.6, new plans never join a run already in progress. The
    +6. **Failure.** If step 2, 3, 4, or 5 fails, the new files are deleted and the original stays in
    +   `pending/`. The original keeps its location in `pending/`, its metadata log bytes,
    +   `From-Backlog`, `From-Spec`, `Blocks-Release`, and dependency edges, and other plans' edges to
    +   it are unchanged.
    +7. **Queue.** Under spec `76hik-sih74` Section 2.6, new plans never join a run already in progress. The
        new plans are reported as next actions and reviewed in the next run.
    -7. **Bound.** A plan created by a split cannot itself be split automatically.
    +8. **Bound.** A plan created by a split cannot itself be split automatically.

     Under spec `45xew-rij49`, the field changes in step 3 are writes through the metadata API instead of
     text edits (Section 12).

    +To verify semantic split coverage and obligation mapping, a reviewer reads five shipped records:
    +the `review-split-coverage-judged` event in the run's `events.jsonl` carrying the
    +`SplitCoverageEvidence` fields (`answer`, `original_id6`, `original_digest`, `host`, `detail`,
    +`quotes`, `mapping`); the `review-split-completed` and `review-split-failed` events in
    +`events.jsonl` each carrying `coverage_mapping`; `attempt["review_split_coverage"]` and
    +`attempt["review_split_coverage_mapping"]` in run state; the `## Split coverage` table on the new
    +orchestrator; and the durable `split coverage of <original-id6>` note in the new orchestrator's
    +metadata log (`aw show <id6> --history`).
    ````
    `grep -n "step [0-9]" .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`:
    ```text
    536:   `aw ipd coverage` before step 4 (Coverage). Scaffold output alone is
    568:4. **Coverage.** Coverage runs after Authoring validation (step 2) and before the
    592:6. **Failure.** If step 2, 3, 4, or 5 fails, the new files are deleted and the original stays in
    600:Under spec `45xew-rij49`, the field changes in step 3 are writes through the metadata API instead of
    668:| Split field moves (Section 10 step 3) | Line edits through the existing setters | `set`/`unset` events through `artifact_meta` |
    845:  `original_id6`, and when the original changed after the judgment. (Section 10, step 4)
    848:  the exact edge proceeds. (Section 10, step 3)
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the Section 14 diff showing AC-18, AC-19 (including mismatched `original_id6` and stale digest), and AC-20 after AC-17 with AC-11 and AC-12 unchanged, and the `aw show 34var-nim29 --history` line showing the amendment note.
  - Observed evidence:
    ```diff
    @@ -772,6 +834,18 @@ its evidence is pasted test output that names the fixture and the observed resul
       score, run-to-run spread, judge disagreement and self-scoring, and the MD-20 gate decision under
       Section 13.5. If the sized run is run, the report also records its sample-size calculation and
       result. Evidence: the research report's path and decision lines. (G4)
    +- AC-18: A split whose replacement omits an original `E-*` item, maps it to no child `E-*` item,
    +  re-homes an original deferral to another carrier, or modifies the original plan file or its
    +  metadata log during authoring is refused before any record changes. The original stays in
    +  `pending/` with its links, and the new files are deleted. A split whose map (including Carrier
    +  `-` for declined-only or evidence-only original deferrals) and judgment both report `covered`
    +  retires the original. (Section 10, steps 2 and 4)
    +- AC-19: A split is refused, and the original preserved, when the coverage judge answers
    +  `uncovered`, `unknown`, or `could-not-ask`, when the evidence is missing or names a different
    +  `original_id6`, and when the original changed after the judgment. (Section 10, step 4)
    +- AC-20: A split is refused when a child carries an original prerequisite under a weaker condition to
    +  the same target, or when any one of several children lacks it. A split where every child carries
    +  the exact edge proceeds. (Section 10, step 3)
    ```
    AC-11 and AC-12 unchanged; `aw specs check 34var-nim29` reports `all specs conform. 1 specs checked.`
    `aw show 34var-nim29 --history` (seq 33):
    ```text
      33  2026-12-21T18:40:37.263541+00:00  note        aw specs  Section 10 and Section 14 amended by plan 40bas-ted77 (Set splitcov, backlog 27nik-res48): split coverage map, own-disposition deferral rule, original plan and metadata-log unchanged check, exact prerequisite carriage on every child, fail-closed coverage judgment.
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- CHANGELOG.md` showing the single new `- Fixed:` bullet naming `27nik-res48`, and the output of `grep -nP "[\x{2013}\x{2014}]" CHANGELOG.md` limited to the new line (expected: no match).
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 2e101fb8b..0f622dd5c 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -26,6 +26,8 @@ Major storage-layout boundary. The logical model (D126-D129) was superseded by t

     - Added: read-only nine-table SQLite run index (`runs`, `run_items`, `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`, `run_files`) inside the local disposable `.aw/state/index.db` cache, advancing `agent_workflows/artifact_meta.py::LOADER_VERSION` to `"log_v8"` (subsequently `"log_v9"` on `HEAD` after `92gum-yiz22`, 40 cache tables) with automatic cache rebuilds from prior versions. Includes recursive privacy filtering and path relativization (stripping session IDs, `argv`, text bodies, usernames, hostnames, and external absolute paths while indexing uncopied text files by relative path and SHA-256 digest in `run_files`), read-only discovery skipping `<resolved-runs-root>/analytics/`, deterministic per-run fingerprinting and live-run failure isolation (`incomplete_runs`), `runs_indexed`/`runs_root` unknown-coverage disclosure (`0` reports `unknown`, never "never ran", with `tracked` source labeling for `34yef-mak44` tables) across `aw index rebuild`, `aw show <selector> --with-runs` (and `aw show artifact <selector> --with-runs`), and `aw find --with-runs`, and migration of canonical `aw runs analyze` sweeps onto `artifact_meta`'s SQLite run tables while retaining `agent_workflows/run_analytics_cache.py` as a thin compatibility layer (specification `54kat-nex28`, Set `runindex`: plans `87nuf-yiz96`, `34mub-ses61`, `57faf-dun31`, `79yus-tak74`, and `28sut-fag42`).

    +- Fixed: an automatic plan split (`agent_workflows/runner_shared.py::_run_post_review_split`, `agent_workflows/review_split.py::apply_split_graph_and_retire`, `agent_workflows/split_coverage.py`) no longer retires the original plan when the replacement Set drops an original obligation. Before mutating or retiring any record, the split now requires a complete `## Split coverage` obligation map on the new orchestrator (preserving each original deferral's own disposition), an unchanged original plan file and metadata log during authoring, exact original prerequisite edges on every replacement child, and an independent session-free `covered` judgment bound to the original plan's id6 and SHA-256 digest, preserving the original plan and its links on any doubt (backlog `27nik-res48`, Set `splitcov`).
    +
     - Fixed: added the append-only `review_rebind` metadata event operation in `agent_workflows/artifact_meta.py` (with `LOADER_VERSION` bumped to `log_v9` and terminal-log acceptance in `agent_workflows/hooks/meta_log_append_gate.py`), updated `aw check meta` to read effective replayed review bindings from the SQLite `reviews` table, taught `aw meta repair` to preview and apply confirmed (`--apply --confirm`) `review_rebind` events for unambiguous orphaned review bindings while failing closed on missing or ambiguous targets, guarded `aw meta log-review` against writing mismatched `review_ref` bindings for gate reviews, and repaired `.aw/records/meta/62qez-yen27.jsonl` append-only so `aw check meta` exits clean (resolving backlog `56buf-zut96`, plan `92gum-yiz22`).
    ```
    `sed -n '29,30p' CHANGELOG.md | grep -nP "[\x{2013}\x{2014}]"`:
    ```text
    (no match: exit 1)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `aw show` status lines for `60tay-niz17` and `80wip-kot49` confirming both are `executed`, the targeted pytest summary line, a table mapping each backlog `27nik-res48` Acceptance test (plus declined-only deferral, metadata-log tamper, `format: v2` question in excerpt, and mismatched-`original_id6` refusal) to a passing behavioral test re-derived from the `-v` output, the bare `python3 -m pytest` summary line (0 failures), the `aw check meta --agent` result (0 findings on Set `splitcov` and `34var-nim29`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `aw ipd lint --agent` output, `git diff --cached --name-only` taken before `aw commit 40bas-ted77`, the commit hash, and `git show --stat HEAD` confirming only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/40bas-ted77.jsonl`.
  - Observed evidence:
    Prerequisite child statuses (`aw show 60tay-niz17 --format json` and `aw show 80wip-kot49 --format json`):
    ```text
    60tay-niz17 executed plans/executed/20261212-splitcov-01-60tay-niz17-map-every-original-plan-obligation-to-the-replacement-set-be.ipd.md
    80wip-kot49 executed plans/executed/20261212-splitcov-02-80wip-kot49-judge-split-coverage-with-an-independent-model-and-refuse-re.ipd.md
    ```
    Targeted 6-file pytest (`python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py tests/test_orchestrator_probe_quotes.py`):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    121 passed in 8.80s
    ```
    Backlog `27nik-res48` Acceptance and Set `splitcov` cross-plan test map (re-derived from `python3 -m pytest -o addopts="" -v tests/test_split_coverage.py tests/test_review_split.py`, 50 passed in 10.84s):

    | Requirement / Acceptance test | Passing behavioral test(s) |
    | --- | --- |
    | Omitted original obligation blocks retirement | `tests/test_split_coverage.py::test_check_obligation_map_omitted_execution_item_fails`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_coverage_map_omits_obligation`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_uncovered_across_oc_and_agy` |
    | Covered replacement proceeds | `tests/test_split_coverage.py::test_check_obligation_map_covered_passes`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_covered_across_oc_and_agy` |
    | Incomplete / malformed map preserves original | `tests/test_split_coverage.py::test_check_obligation_map_missing_section_fails_for_every_obligation`; `tests/test_split_coverage.py::test_check_obligation_map_absent_child_e_id_fails`; `tests/test_split_coverage.py::test_check_obligation_map_non_child_carrier_fails`; `tests/test_split_coverage.py::test_check_obligation_map_deferred_execution_item_fails`; `tests/test_split_coverage.py::test_check_obligation_map_declined_and_dropped_dispositions_fail`; `tests/test_review_split.py::ReviewSplitMatrixTests::test_validate_split_set_with_original_text_covering_and_empty_map` |
    | Declined-only / evidence-only deferral (Carrier `-` accepted, re-homing refused) | `tests/test_split_coverage.py::test_check_obligation_map_declined_only_and_evidence_only_deferred_rows`; `tests/test_split_coverage.py::test_check_obligation_map_original_deferred_same_and_different_carrier` |
    | Original plan and metadata-log tamper during authoring refused | `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_authoring_edits_original_plan`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_when_authoring_edits_original_meta_log` |
    | `format: v2` open question in both map inventory and judge excerpt | `tests/test_split_coverage.py::test_original_obligations_v2_open_vs_resolved_questions`; `tests/test_split_coverage.py::test_split_judge_excerpt_contents_substeps_v2_oqs_and_size_bounds` |
    | `unknown` judge reply preserves original | `tests/test_split_coverage.py::test_classify_split_judge_reply_table` (`preserves_with_extra_line`, `drops_with_replacement_only_quote`, `drops_with_only_absent_quotes`, `drops_with_non_quote_line`, `drops_with_no_quotes`, `both_sentinels_anywhere`); `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_unknown_across_oc_and_agy` |
    | `could-not-ask` / unavailable judge / unsupported host (`kiro`) preserves original | `tests/test_split_coverage.py::test_judge_split_coverage_injected_runner_covered_timeout_unknown_and_kiro`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_could_not_ask_across_oc_and_agy` |
    | Missing, mismatched `original_id6`, and stale-digest evidence refused | `tests/test_split_coverage.py::test_split_coverage_evidence_permits_retirement_and_to_dict`; `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_missing_mismatched_and_stale_coverage_evidence` |
    | Rollback restores original file and metadata | `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_graph_mutation_failure`; `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_rollback_on_retirement_failure`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_rolls_back_on_authoring_failure` |
    | Provenance (`From-Backlog`, `From-Spec`), dependents, and release gates preserved on refusal and transferred on success | `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_graph_transfer_dependencies_and_carrier_closability`; `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_missing_mismatched_and_stale_coverage_evidence`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_covered_across_oc_and_agy`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_split_coverage_judge_uncovered_across_oc_and_agy` |
    | Approved and split-born refusal cases hold | `tests/test_review_split.py::ReviewSplitMatrixTests::test_split_eligibility_matrix`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion`; `tests/test_review_split.py::ReviewSplitRunnerHookTests::test_scripted_host_refuses_split_for_split_born_plan` |
    | Same-target prerequisite edge with weaker condition refused | `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_weaker_same_target_prerequisite_edge` |
    | Multiple children each needing original prerequisite enforced | `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_refuses_when_one_of_two_children_omits_prerequisite`; `tests/test_review_split.py::ReviewSplitTransactionTests::test_apply_split_accepts_when_both_children_carry_exact_prerequisite` |

    Bare `python3 -m pytest` (exit 0):
    ```text
    NOTE: 11761 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3788 passed, 1 skipped, 7 warnings in 23.76s
    ```
    `aw check meta --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4139,"counts_by_rule":{},"not_applicable":[]}
    ```
    `aw sanitize --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12491,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    `aw ipd lint --phase pre-transition --agent .aw/records/plans/pending/20261213-splitcov-03-40bas-ted77-amend-the-split-step-contract-record-the-change-and-validate.ipd.md`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":2,"findings_by_severity":{"error":0,"warning":0,"info":2},"evidence":["plans-lint"],"diagnostics":[{"location":".aw/records/plans/pending/20261213-splitcov-03-40bas-ted77-amend-the-split-step-contract-record-the-change-and-validate.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261213-splitcov-03-40bas-ted77-amend-the-split-step-contract-record-the-change-and-validate.ipd.md","rule":"IPD-C802"}],"next":null}
    ```
    `aw ipd lint --agent .aw/records/plans/pending/*-splitcov-*.ipd.md`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":4,"findings_by_severity":{"error":0,"warning":0,"info":4},"evidence":["plans-lint"],"diagnostics":[{"location":".aw/records/plans/pending/20261212-splitcov-00-37juk-joh93-coordinate-set-splitcov-so-an-automatic-split-cannot-retire.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261212-splitcov-00-37juk-joh93-coordinate-set-splitcov-so-an-automatic-split-cannot-retire.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261213-splitcov-03-40bas-ted77-amend-the-split-step-contract-record-the-change-and-validate.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261213-splitcov-03-40bas-ted77-amend-the-split-step-contract-record-the-change-and-validate.ipd.md","rule":"IPD-C802"}],"next":null}
    ```
    `git diff --cached --name-only` (before `aw commit 40bas-ted77`):
    ```text
    (empty - no pre-staged foreign paths)
    ```
    Work commit `28989a0e4c66168d75e5b72b0f60abbbfed4591f` (`git show --stat HEAD`):
    ```text
    commit 28989a0e4c66168d75e5b72b0f60abbbfed4591f (HEAD -> aw/lane/40bas-ted77)
    Author: Gabriele Fariello <gabriele.fariello@gmail.com>
    Date:   Mon Dec 21 13:44:24 2026 -0500

        docs(splitcov): amend spec 34var-nim29 Sections 10 and 14 and add CHANGELOG entry (40bas-ted77)

     .aw/records/meta/34var-nim29.jsonl                 |  1 +
     ...eps-01-34var-nim29-plan-review-redesign.spec.md | 88 ++++++++++++++++++++--
     CHANGELOG.md                                       |  2 +
     3 files changed, 84 insertions(+), 7 deletions(-)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 40bas-ted77`) or an authorized automated clear (`status: auto-approved`), and after prerequisite child `80wip-kot49` reaches `executed` (recorded in `item_dependencies`). Open questions: none blocking (`OQ-01` is resolved). Note for unattended runner execution: this plan declares `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` in `scope_paths` (`.aw/records/meta/40bas-ted77.jsonl`), so unattended runs require `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 40bas-ted77`): `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`, `CHANGELOG.md`, `.aw/records/meta/34var-nim29.jsonl`, plus this plan (and, implicitly, `.aw/records/meta/40bas-ted77.jsonl`); justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 40bas-ted77 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner; when running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 40bas-ted77 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

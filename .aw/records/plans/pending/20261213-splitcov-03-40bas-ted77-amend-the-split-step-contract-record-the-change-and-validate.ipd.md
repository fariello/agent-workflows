---
id: 40bas-ted77
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/40bas-ted77.jsonl; use `aw show 40bas-ted77`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend the split step contract, record the change, and validate Set splitcov end to end

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Amend the split-step contract in specification `34var-nim29` so it matches what Set `splitcov` built across children `60tay-niz17` and `80wip-kot49`. The original plan's obligations must be mapped and independently judged as covered before an automatic split may retire the original, prerequisites must be carried identically onto every child, the authoring turn must leave the original plan and its metadata log unchanged, and any doubt preserves the original. Add the `CHANGELOG.md` entry, and run whole-Set validation against backlog item `27nik-res48` on the combined code. Without this plan, specification `34var-nim29` would still say `"The original's prerequisites move to the child plans that need them."` and would describe no coverage step, leaving later plans reviewed against an outdated contract.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Spec amendment

- [ ] E-01 Amend `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md#10. Split step` from the shipped `split_coverage`, `review_split`, and `runner_shared` behavior.
  1. In step 2 ("Authoring"), add: the new orchestrator carries a `## Split coverage` table (placed after `## Cross-IPD validation` and before `## Deferred / out of scope (with reason)`) with one row per original `E-*` item, `## Deferred / out of scope (with reason)` row, and open question (status `open` or `deferred`, including metadata-log `format: v2` questions). Each row's Disposition is `covered`, naming a child id6 and one or more comma-separated `E-*` ids present in that child, or `deferred`, which is allowed only for an original deferred row or live open question and only when it keeps the disposition the original already had: the same carrier id6 set when the original named a `Carrier`, or Carrier `-` when the original carried only `Carrier-Declined` or `Carrier-Evidence`. Re-homing an obligation to another carrier, marking a carrier-less row `deferred`, marking an `E-*` item `deferred`, or using any other disposition (such as `declined` or `dropped`) is refused as a scope reduction requiring a human. The authoring agent must not modify the original plan file or the original's metadata log (`.aw/records/meta/<id6>.jsonl`); if either changes, the split fails and rolls back.
  2. In step 3 ("Graph changes"), replace the bullet `"The original's prerequisites move to the child plans that need them."` with: every child plan carries every one of the original's `item_dependencies` edges with the same condition, normalized target type, status, and target id6 (before any graph mutation runs). A child with no listed dependencies fails for every original edge, and an edge to the same target under a different condition does not count.
  3. Insert a new step 4, **Coverage**, before Retirement, and renumber the later steps 5 to 8 (keeping Graph changes as step 3 so Section 12's `Section 10 step 3` reference stays intact, while stating explicitly that Coverage runs after Authoring validation and before the graph-changes-and-retirement transaction mutates any record). State the following in step 4: the runner checks the map against the original's pre-authoring text and metadata-log open questions; it then asks an independent, session-free model turn (on an excerpt built from the same obligation inventory including metadata-log `format: v2` questions, bounded to 100,000 characters and 100,000 UTF-8 bytes) whether the replacement Set as a whole requires every outcome, constraint, and deferral of the original, with `QUOTE:` lines grounded strictly against the `ORIGINAL PLAN` part. The original is retired only when the answer is `covered`, the original's SHA-256 digest still matches, and the evidence's `original_id6` matches the target original. An `uncovered` answer with grounded quotes, an `unknown` answer, a judge that could not be reached after the run's retry budget (`could-not-ask`), an excerpt over the character or UTF-8 byte limit, a host with no session-free turn (today `kiro` and `codex`), and missing, mismatched-id6, or stale evidence all preserve the original. No flag overrides this. A narrower replacement is a human decision made outside the automatic split. State explicitly that `aw ipd lint`, `aw ipd set to-review`, and `aw ipd coverage` on the new orchestrator prove structure and the new Set's internal coverage only; they are not evidence that the original is covered.
  4. In step 2, change `"before step 4"` to `"before step 4 (Coverage)"`. Keep new step 5 (formerly 4, "Retirement"), new step 7 (formerly 6, "Queue"), and new step 8 (formerly 7, "Bound") unchanged in substance. In new step 6 (formerly 5, "Failure"), change `"If step 2 or 3 fails"` to `"If step 2, 3, 4, or 5 fails"`, and add that the original keeps its location in `pending/`, its metadata log bytes, `From-Backlog`, `From-Spec`, `Blocks-Release`, and dependency edges, and that other plans' edges to it are unchanged. Confirm the closing paragraph after step 8 and Section 12's `Split field moves (Section 10 step 3)` still refer accurately to step 3 ("Graph changes"). Search the spec for every other reference to a Section 10 step number with `grep -n "step [0-9]" <spec>` and update each.
  5. Add a closing paragraph naming the shipped evidence a reviewer reads: the `review-split-coverage-judged` event in the run's `events.jsonl` carrying the `SplitCoverageEvidence` fields (`answer`, `original_id6`, `original_digest`, `host`, `detail`, `quotes`, `mapping`), the `review-split-completed` and `review-split-failed` events in `events.jsonl` each carrying `coverage_mapping`, `attempt["review_split_coverage"]` and `attempt["review_split_coverage_mapping"]` in run state, the `## Split coverage` table on the new orchestrator, and the durable `split coverage of <original-id6>` note in the new orchestrator's metadata log (`aw show <id6> --history`).
  - Depends on: none
  - Expected outcome: Section 10 describes the map (with the own-disposition deferral rule), the original plan and metadata-log unchanged rule, the exact per-child prerequisite rule, the Coverage step and fail-closed outcomes, and the shipped reviewer evidence keys, with consistent step numbers across the spec.
  - Execution state: pending

- [ ] E-02 Add acceptance criteria to `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md#14. Acceptance criteria` and record the amendment on the spec's metadata log.
  1. After AC-17, add:
     - AC-18: A split whose replacement omits an original `E-*` item, maps it to no child `E-*` item, re-homes an original deferral to another carrier, or modifies the original plan file or its metadata log during authoring is refused before any record changes. The original stays in `pending/` with its links, and the new files are deleted. A split whose map (including Carrier `-` for declined-only or evidence-only original deferrals) and judgment both report `covered` retires the original. (Section 10, steps 2 and 4)
     - AC-19: A split is refused, and the original preserved, when the coverage judge answers `uncovered`, `unknown`, or `could-not-ask`, when the evidence is missing or names a different `original_id6`, and when the original changed after the judgment. (Section 10, step 4)
     - AC-20: A split is refused when a child carries an original prerequisite under a weaker condition to the same target, or when any one of several children lacks it. A split where every child carries the exact edge proceeds. (Section 10, step 3)
  2. Leave AC-11 and AC-12 unchanged; they still hold.
  3. Run `aw specs note 34var-nim29 --message "Section 10 and Section 14 amended by plan 40bas-ted77 (Set splitcov, backlog 27nik-res48): split coverage map, own-disposition deferral rule, original plan and metadata-log unchanged check, exact prerequisite carriage on every child, fail-closed coverage judgment."`. Do not hand-edit `.aw/records/meta/34var-nim29.jsonl`.
  - Depends on: E-01
  - Expected outcome: Section 14 lists AC-18 to AC-20 after AC-17, and `aw show 34var-nim29 --history` shows the amendment note.
  - Execution state: pending

### Task group 2: Changelog and whole-Set validation

- [ ] E-03 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, beside the existing `- Fixed:` bullets. State that an automatic plan split (`agent_workflows/runner_shared.py::_run_post_review_split`, `agent_workflows/review_split.py::apply_split_graph_and_retire`, `agent_workflows/split_coverage.py`) no longer retires the original plan when the replacement Set drops an original obligation. The split now requires a `## Split coverage` map, unchanged original plan and metadata log, exact prerequisite edges on every child, and an independent `covered` judgment bound to the original's id6 and digest, preserving the original on any doubt (backlog `27nik-res48`). Write the bullet with zero em or en dashes, because `CHANGELOG.md` is user-facing prose.
  - Depends on: E-02
  - Expected outcome: `CHANGELOG.md` has exactly one new `- Fixed:` bullet naming backlog `27nik-res48` and containing zero em or en dashes.
  - Execution state: pending

- [ ] E-04 Run whole-Set validation on the combined code and commit path-scoped.
  1. Confirm `60tay-niz17` and `80wip-kot49` are `executed` with `aw show 60tay-niz17` and `aw show 80wip-kot49`.
  2. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py tests/test_orchestrator_probe_quotes.py`.
  3. Map each backlog `27nik-res48` Acceptance test (and Set `splitcov` cross-plan requirement) to the passing test that proves it, using `python3 -m pytest -o addopts="" -v` output: an omitted obligation blocks retirement; a covered replacement proceeds; incomplete map, declined-only deferral (Carrier `-` accepted, re-homing refused), metadata-log tamper during authoring, `format: v2` open question in both map and judge excerpt, `unknown`, `could-not-ask`, mismatched `original_id6`, and stale evidence each preserve the original; rollback restores the original's file and metadata; provenance (`From-Backlog`, `From-Spec`), dependents, and release gates are preserved on refusal and transferred on success; the approved and split-born refusals still hold; a same-target edge with a weaker condition is refused; and several children each needing a prerequisite is enforced.
  4. Run bare `python3 -m pytest`, `aw check meta --agent` (verifying zero findings on Set `splitcov` and specification `34var-nim29`, and recording any unrelated pre-existing drift honestly if present), `aw sanitize --agent`, and `aw ipd lint --phase pre-transition --agent` on `40bas-ted77` plus `aw ipd lint --agent .aw/records/plans/pending/*-splitcov-*.ipd.md`.
  5. Commit only the spec, `CHANGELOG.md`, `.aw/records/meta/34var-nim29.jsonl`, and this plan with `aw commit 40bas-ted77 -- <paths>`, after checking `git diff --cached --name-only`, then verify `git show --stat HEAD`.
  - Depends on: E-03
  - Expected outcome: every listed suite and check passes on the combined code (with zero `splitcov` or `34var-nim29` meta drift), each Acceptance test is mapped to a passing test, and one path-scoped commit lands touching only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/40bas-ted77.jsonl`.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` limited to Section 10, showing the authoring map text with the own-disposition deferral rule (including Carrier `-` for declined-only or evidence-only rows) and the original plan and metadata-log unchanged rule, the exact per-child prerequisite bullet, the new step 4 Coverage (explicitly running before graph mutation and retirement, with 100,000-char/UTF-8-byte excerpt, `format: v2` questions, `original_part` quote grounding, `original_id6` + digest binding, every fail-closed outcome, and the sentence that lint and new-orchestrator coverage are not original-coverage evidence), the renumbered steps 5 to 8, and the reviewer-evidence paragraph naming `review-split-coverage-judged` (with `mapping`), `review-split-completed` and `review-split-failed` (with `coverage_mapping`), `attempt["review_split_coverage"]` and `attempt["review_split_coverage_mapping"]`, `## Split coverage`, and the orchestrator metadata note. Also paste the output of `grep -n "step [0-9]" .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` showing every reference (including Section 12 `step 3`) is consistent.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the Section 14 diff showing AC-18, AC-19 (including mismatched `original_id6` and stale digest), and AC-20 after AC-17 with AC-11 and AC-12 unchanged, and the `aw show 34var-nim29 --history` line showing the amendment note.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- CHANGELOG.md` showing the single new `- Fixed:` bullet naming `27nik-res48`, and the output of `grep -nP "[\x{2013}\x{2014}]" CHANGELOG.md` limited to the new line (expected: no match).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the `aw show` status lines for `60tay-niz17` and `80wip-kot49` confirming both are `executed`, the targeted pytest summary line, a table mapping each backlog `27nik-res48` Acceptance test (plus declined-only deferral, metadata-log tamper, `format: v2` question in excerpt, and mismatched-`original_id6` refusal) to a passing behavioral test re-derived from the `-v` output, the bare `python3 -m pytest` summary line (0 failures), the `aw check meta --agent` result (0 findings on Set `splitcov` and `34var-nim29`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `aw ipd lint --agent` output, `git diff --cached --name-only` taken before `aw commit 40bas-ted77`, the commit hash, and `git show --stat HEAD` confirming only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/40bas-ted77.jsonl`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 40bas-ted77`) or an authorized automated clear (`status: auto-approved`), and after prerequisite child `80wip-kot49` reaches `executed` (recorded in `item_dependencies`). Open questions: none blocking (`OQ-01` is resolved). Note for unattended runner execution: this plan declares `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` in `scope_paths` (`.aw/records/meta/40bas-ted77.jsonl`), so unattended runs require `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 40bas-ted77`): `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`, `CHANGELOG.md`, `.aw/records/meta/34var-nim29.jsonl`, plus this plan (and, implicitly, `.aw/records/meta/40bas-ted77.jsonl`); justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 40bas-ted77 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner; when running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 40bas-ted77 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

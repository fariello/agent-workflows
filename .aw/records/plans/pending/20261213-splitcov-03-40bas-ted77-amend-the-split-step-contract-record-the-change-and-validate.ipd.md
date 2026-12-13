---
id: 40bas-ted77
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/40bas-ted77.jsonl; use `aw show 40bas-ted77`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend the split step contract, record the change, and validate Set splitcov end to end

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Amend the split-step contract in spec `34var-nim29` so it states what Set `splitcov` built: the original plan's obligations must be mapped and independently judged as covered before an automatic split may retire the original, prerequisites must be carried exactly onto every child, and any doubt preserves the original. Add the CHANGELOG entry, and run the whole-Set validation on the combined code. Without this plan the spec would still say "The original's prerequisites move to the child plans that need them" and would describe no coverage step, so later plans would be reviewed against an outdated contract.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Spec amendment

- [ ] E-01 Amend `## 10. Split step` of `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`.
  1. In step 2 ("Authoring"), add: the new orchestrator carries a `## Split coverage` table with one row per original `E-*` item, `## Deferred / out of scope (with reason)` row, and open question (status `open` or `deferred`). Each row's Disposition is `covered`, naming a child id6 and that child's `E-*` ids, or `deferred`, which is allowed only for an original deferred row or open question and only to the carrier it already had. The authoring agent must not modify the original plan; if it does, the split fails.
  2. In step 3 ("Graph changes"), replace the bullet "The original's prerequisites move to the child plans that need them." with: every child plan carries every one of the original's `- Item-Dependencies:` edges with the same condition, type, status, and target. An edge to the same target under a different condition does not count.
  3. Insert a new step 4, **Coverage**, before Retirement, and renumber the later steps 5 to 8. The step states the following. The runner checks the map against the original's pre-authoring text. It then asks an independent, session-free model turn whether the replacement Set as a whole requires every outcome, constraint, and deferral of the original. The original is retired only when the answer is `covered` and the digest of the original still matches. An `uncovered` answer with quotes, an `unknown` answer, a judge that could not be reached after the run's retry budget, an excerpt over the size limit, and a host with no session-free turn (today `kiro` and `codex`) all preserve the original. No flag overrides this. A narrower replacement is a human decision, made outside the automatic split. State that `aw ipd lint`, `aw ipd set to-review`, and `aw ipd coverage` on the new orchestrator prove structure and the new Set's internal coverage only. They are not evidence that the original is covered.
  4. In the new step 6 (formerly 5, "Failure"), change "If step 2 or 3 fails" to "If step 2, 3, 4, or 5 fails", and add that the original keeps its location, `From-Backlog`, `From-Spec`, `Blocks-Release`, and dependency edges, and that other plans' edges to it are unchanged. Change "before step 4" in step 2 to "before step 4 (Coverage)". In the new step 8 (formerly 7, "Bound"), keep the text unchanged. Search the spec for every other reference to a Section 10 step number with `grep -n "step [0-9]" <spec>` and update each.
  5. Add a closing paragraph naming the evidence a reviewer reads: the `review-split-coverage-judged` and `review-split-completed` events in the run's `events.jsonl` (each carrying `coverage_mapping`), `attempt["review_split_coverage"]` in the run state, the `## Split coverage` table on the new orchestrator, and the `split coverage of <original-id6>` note in the new orchestrator's metadata log (`aw show <id6> --history`).
  - Depends on: none
  - Expected outcome: Section 10 describes the map, the exact-edge rule, the coverage judgment, the fail-closed outcomes, and the reviewer evidence, with consistent step numbers.
  - Execution state: pending

- [ ] E-02 Add acceptance criteria to `## 14. Acceptance criteria` of the same spec and record the amendment on the spec's metadata log.
  1. After AC-17, add:
     - AC-18: A split whose replacement omits an original `E-*` item, or whose map maps it to no child `E-*` item, is refused before any record changes. The original stays in `pending/` with its links, and the new files are deleted. A split whose map and judgment both report `covered` retires the original. (Section 10, steps 2 and 4)
     - AC-19: A split is refused, and the original preserved, when the coverage judge answers `uncovered`, `unknown`, or could not be reached, and when the original changed after the judgment. (Section 10, step 4)
     - AC-20: A split is refused when a child carries an original prerequisite under a weaker condition to the same target, or when any one of several children lacks it. A split where every child carries the exact edge proceeds. (Section 10, step 3)
  2. Leave AC-11 and AC-12 unchanged; they still hold.
  3. Run `aw specs note 34var-nim29 --message "Section 10 and Section 14 amended by plan 40bas-ted77 (Set splitcov, backlog 27nik-res48): split coverage map, exact prerequisite carriage on every child, fail-closed coverage judgment."`. Do not hand-edit `.aw/records/meta/34var-nim29.jsonl`.
  - Depends on: E-01
  - Expected outcome: Section 14 lists AC-18 to AC-20, and `aw show 34var-nim29 --history` shows the amendment note.
  - Execution state: pending

### Task group 2: Changelog and whole-Set validation

- [ ] E-03 Add one `- Fixed:` bullet under `## 2.0.0 (pending)` in `CHANGELOG.md`, beside the existing `- Fixed:` bullets. It states that an automatic plan split (`agent_workflows/runner_shared.py::_run_post_review_split`) no longer retires the original plan when the replacement Set drops an original obligation. The split now requires a `## Split coverage` map, exact prerequisite edges on every child, and an independent `covered` judgment, and it preserves the original on any doubt (backlog `27nik-res48`). Write the bullet without em or en dashes, because CHANGELOG is user-facing prose.
  - Depends on: E-02
  - Expected outcome: `CHANGELOG.md` has exactly one new `- Fixed:` bullet naming backlog `27nik-res48`.
  - Execution state: pending

- [ ] E-04 Run the whole-Set validation on the combined code and commit path-scoped.
  1. Confirm `60tay-niz17` and `80wip-kot49` are `executed` with `aw show 60tay-niz17` and `aw show 80wip-kot49`.
  2. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py tests/test_orchestrator_probe_quotes.py`.
  3. Map each backlog `27nik-res48` Acceptance test to the test that proves it, using `python3 -m pytest -o addopts="" -v` output: an omitted obligation blocks retirement; a covered replacement proceeds; incomplete map, `unknown`, `could-not-ask`, and stale evidence each preserve the original; rollback restores the original's file and metadata; provenance (`From-Backlog`, `From-Spec`), dependents, and release gates are preserved on refusal and transferred on success; the approved and split-born refusals still hold; a same-target edge with a weaker condition is refused; and several children each needing a prerequisite is enforced.
  4. Run bare `python3 -m pytest`, `aw check meta`, `aw sanitize --agent`, and `aw ipd lint .aw/records/plans/pending/*-splitcov-*.ipd.md`.
  5. Commit only the spec, `CHANGELOG.md`, `.aw/records/meta/34var-nim29.jsonl`, and this plan with `aw commit 40bas-ted77 -- <paths>`, after checking `git diff --cached --name-only`.
  - Depends on: E-03
  - Expected outcome: every listed suite and check passes on the combined code, each Acceptance test is mapped to a passing test, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- A plan may amend a spec when it lists the `.spec.md` in `- Scope-Paths:` and says why in its spec-sync section (AGENTS.md, "A PLAN MAY AMEND A SPEC, AND MUST DECLARE IT"). The runners announce the declared spec edit before the run and reconcile it at the end.
- Spec status and history are owned by `aw specs`. A spec's metadata log is never hand-edited, and `aw specs note` appends a dated note.
- `CHANGELOG.md` `## 2.0.0 (pending)` entries are single bullets starting `- Fixed:`, `- Added:`, or `- Changed:`, naming the changed symbol and the backlog id.
- User-facing prose (CHANGELOG) carries no em or en dashes (AGENTS.md, "Agent execution contract").
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Spec `34var-nim29` Section 10 step 3, "The original's prerequisites move to the child plans that need them." | The contract asks for prerequisites to reach the children "that need them" but names no check, and the code accepted any child with any condition (backlog `27nik-res48`). |
| F-02 | Spec `34var-nim29` Section 10 steps 2 to 5 | No step compares the replacement with the original. Step 2 requires lint, `to-review`, and `aw ipd coverage` on the new orchestrator, which a reader can mistake for proof that the original is covered. |
| F-03 | Spec `34var-nim29` Section 14, AC-11 and AC-12 | The split ACs cover provenance transfer, dependent rewriting, the approved refusal, and authoring failure. None covers dropped obligations, the judge outcomes, or prerequisite conditions. |

## Proposed changes (ordered, validatable)

1. `E-01`: Amend spec Section 10 with the map, the exact-edge rule, the Coverage step, the fail-closed outcomes, and the reviewer evidence.
2. `E-02`: Add AC-18 to AC-20 and record the amendment note.
3. `E-03`: Add the CHANGELOG `- Fixed:` bullet.
4. `E-04`: Validate the whole Set and commit.

```mermaid
flowchart LR
    C1["60tay-niz17 executed<br/>(map + exact edges)"] --> C2["80wip-kot49 executed<br/>(independent judge)"]
    C2 --> E1["E-01 amend Section 10"]
    E1 --> E2["E-02 AC-18..AC-20 + spec note"]
    E2 --> E3["E-03 CHANGELOG Fixed bullet"]
    E3 --> E4["E-04 whole-Set validation<br/>+ Acceptance test map"]
```

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. The spec, the changelog, and the spec's metadata log (written only through `aw specs note`) are the only paths changed.
- Under-scope: none. The code and tests are in `60tay-niz17` and `80wip-kot49`. This plan runs after both, so the spec describes behavior that exists.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_split_coverage.py tests/test_review_split.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_review_sequence_runner.py tests/test_review_rereview.py tests/test_orchestrator_probe_quotes.py` (`V-04`).
- Bare `python3 -m pytest`, `aw check meta`, `aw sanitize --agent`, and `aw ipd lint` on the Set's plans (`V-04`).
- `git diff` of the spec and `CHANGELOG.md`, and `aw show 34var-nim29 --history` (`V-01` to `V-03`).

## Spec / documentation sync

- Spec `34var-nim29` Section 10 and Section 14 are amended by this plan, and the spec is listed in `- Scope-Paths:`. Why: the split step's contract changes. Retirement now requires established coverage of the original, and prerequisites must be carried exactly. Every later plan touching the split is reviewed against this section, so it must state the new rule and must not present structural lint or new-orchestrator coverage as proof of original coverage.
- `CHANGELOG.md` gains one `- Fixed:` bullet.

## Open questions

### OQ-01: Does the spec amendment need fresh human approval of spec `34var-nim29`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No new spec status transition is needed. AGENTS.md says a plan that changes behavior a spec describes should carry the amendment in the same change and declare it in Scope-Paths. Human approval of this plan, which happens before execution, approves the amendment text written here. The spec stays `implementing`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` limited to Section 10, showing the authoring map text, the exact-edge bullet, the new step 4 Coverage with every fail-closed outcome and the sentence that lint and new-orchestrator coverage are not original-coverage evidence, the renumbered steps, and the reviewer-evidence paragraph. Also paste the output of `grep -n "step [0-9]" <spec>` showing every reference is consistent.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the Section 14 diff showing AC-18, AC-19, and AC-20 after AC-17, and the `aw show 34var-nim29 --history` line showing the amendment note.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- CHANGELOG.md` showing the single new `- Fixed:` bullet naming `27nik-res48`, and the output of `grep -nP "[\x{2013}\x{2014}]" CHANGELOG.md` limited to the new line (expected: no match).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the `aw show` status lines for `60tay-niz17` and `80wip-kot49`, the targeted pytest summary line, a table mapping each backlog `27nik-res48` Acceptance test to a named passing test from the `-v` output, the bare `python3 -m pytest` summary line, the `aw check meta`, `aw sanitize --agent`, and `aw ipd lint` results, and the `git diff --cached --name-only` output taken before `aw commit 40bas-ted77`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`), and after `80wip-kot49` reaches `executed` (recorded in `- Item-Dependencies`). Scope fence (declared `scope_paths`, inspect with `aw show 40bas-ted77`): `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`, `CHANGELOG.md`, `.aw/records/meta/34var-nim29.jsonl`, plus this plan; justify any other edit with `--scope-reason` at finalize. Paste actual command output for every `V-*` item. Move this plan to `.aw/records/plans/executed/` only through `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms.

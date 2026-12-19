---
id: 32fir-xak20
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/32fir-xak20.jsonl; use `aw show 32fir-xak20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth refinement loops, unit splitting and assembly, and blind synthesis provenance

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_loops.py` and `agent_workflows/synth_synthesis.py` to implement bounded review-revise refinement loops (rotation, convergence, oscillation, cap outcomes, dispatch and wall-clock limits), unit splitting and deterministic assembly with integration review, blind-labeled synthesis with deterministic provenance checks, conflict extraction, same-model corroboration checks, and `thorough`-mode verification dispatches.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bounded refinement loops, oscillation, caps, and wall-clock limits

- [ ] E-01 Create `agent_workflows/synth_loops.py` implementing bounded review-revise loops, reviewer rotation, convergence, oscillation, cap outcomes, and dispatch/time counters (`37jip-mej96 R-30`, `37jip-mej96 R-31`, `37jip-mej96 R-34`, `37jip-mej96 R-35`, `37jip-mej96 R-36`, `37jip-mej96 R-37`, `37jip-mej96 R-37a`, `37jip-mej96 R-47`).
  1. Model one iteration as one validated review dispatch in a fresh session plus (when at least one open material finding exists) one validated revise dispatch by the author in a fresh session. Increment the iteration counter only when the review validates; failed dispatches consume retries, never iterations.
  2. Assign candidate reviewers per `R-31`: in `thorough` mode with `N >= 2`, participant `(i + 1) mod N` in roster order (skipping unavailable participants and falling back to self-review labelled `self-reviewed` when none is available); `--review self` selects self-review. Assign `synth-refine` reviewer per `R-47`: configured `synth-refine` role, else the first participant in roster order that is not the synthesizer (or the single participant when `N == 1`). Record one assessment research record per `(document, reviewer)` pair with the reviewer's facets.
  3. Reopen matching findings (`reopened`) when a new finding matches a prior `fixed` or `rejected` finding's `affects` list and first 120 normalized characters. Detect `oscillating` when revision `k` restores a section to its revision `k-2` SHA-256 after revision `k-1` changed it, or when a finding is reopened a second time.
  4. Implement deterministic convergence (`R-34`): no new or reopened material finding, zero open material findings, and document-level deterministic checks pass (candidates check end marker, outcome, obligation coverage map, placeholder scan, and spec candidate requirement-ID parse without ever calling `aw specs check`; working documents check their finalize check set).
  5. Implement cap outcomes (`R-36`): test convergence first; otherwise `capped-open` (emitting the `! CAPPED` human block with open findings and three next commands plus `open_material`, `findings`, `next` machine fields) when any material finding is open, or `capped-unverified` (emitting `fixes-unverified` naming the last revise's `fixed`/`rejected` finding IDs) when all material findings have dispositions but no later review verified them.
  6. Enforce one global dispatch counter (`R-37`, decremented on every quality dispatch and retry, entering `capped` with reason `max-dispatches` at zero) and elapsed active wall-clock limit `--max-seconds` (`R-37a`, excluding time stopped in `waiting-for-human` or `prepared`, terminating active dispatches as `R-08` and entering `capped` with reason `max-seconds`). Record spec working-document refinement rounds via `reviews.record_review` (`review_kind="refinement"`, no `readiness`, `review_ref=<assessment-id6>`).
  - Depends on: none
  - Expected outcome: `synth_loops.py` drives bounded candidate and working-document loops with exact reviewer rotation, oscillation detection, cap diagnostics, and global dispatch/time enforcement.
  - Execution state: pending

### Task group 2: Unit splitting, deterministic assembly, and integration review

- [ ] E-02 Add unit partitioning, assembly verification, integration review, and context-overflow handling to `agent_workflows/synth_loops.py` (`37jip-mej96 R-52`, `37jip-mej96 R-53`, `37jip-mej96 R-54`).
  1. Partition obligations `B-1..B-n` into the smallest unit count `k` such that every unit fits the participant's token budget and (for `task_size == "small"` with >12 obligations) no unit holds more than 12 obligations, keeping obligations under one brief heading together where possible, assigning each obligation to exactly one unit, and ordering units by declared dependencies. Store unit files in `<C>/units/<id6>-u<NN>.md` and `<C>/units/<id6>-index.json`.
  2. Assemble unit outputs in manifest order only after verifying every unit published and every obligation is covered exactly once; fail missing units as `unit-missing` and coverage mismatches as `assembly-failed` (marking the participant failed under `R-49`).
  3. After assembly, send one `integrate-review` dispatch to the candidate's author writing iteration-0 findings to an assessment record with the author's facets; when `refine_cap == 0` or `N == 1` and material integration findings exist, send one revise dispatch to the author before proceeding.
  4. When an assembled candidate or the combined synthesis/verify input exceeds the budget of every participant permitted for that stage, stop the run in `waiting-for-human` with reason `context-overflow` naming the document, its heuristic token estimate, and the largest permitted budget, without substituting a summary.
  - Depends on: E-01
  - Expected outcome: Split generation partitions obligations cleanly, assembles deterministically with integration review, and halts cleanly on `context-overflow` without lossy summaries.
  - Execution state: pending

### Task group 3: Blind synthesis, deterministic provenance checks, conflicts, and verify dispatch

- [ ] E-03 Create `agent_workflows/synth_synthesis.py` for source selection, blind labeling, provenance verification, conflict handling, and `thorough`-mode verification (`37jip-mej96 R-40`, `37jip-mej96 R-41`, `37jip-mej96 R-42`, `37jip-mej96 R-43`, `37jip-mej96 R-46`, `37jip-mej96 R-48`).
  1. Trigger synthesis whenever two or more sources exist after generation and candidate loops (counting a hidden `--from-spec` incumbent as a source); skip synthesis when only one source exists.
  2. Build blind synthesis and verify packets (`R-41`): assign blind labels `A`, `B`, `C`, ... in a run-seeded random order; strip front matter, filenames, participant labels, ACE names, model tokens, model IDs, and identity classes from copied bodies; rewrite assessment reviewers to `reviewer of <label>`; keep the private label map and restore candidate `id6`s and identities in the published matrix record. Include revision-0 digests of every candidate in the synthesis packet.
  3. Validate synthesis outputs deterministically (`R-42`, `R-43`):
     - every source reference carries a normalized verbatim quote (<=200 chars) present in the cited candidate revision;
     - every candidate requirement ID and every level-2 heading of every candidate is covered by at least one matrix row;
     - every `adopted` or `adapted` row targets an existing section anchor in the merged document (and track removed targets across synth-refine revisions as material `target-missing` findings);
     - every brief obligation `B-1..B-n` appears in the merged coverage map;
     - every `origin: "new"` row has empty `sources` and names the synthesizer;
     - flag `same-model-corroboration` if the synthesis describes agreement between participants sharing one model ID as independent corroboration.
     Fail any check as `provenance-invalid` listing every named defect (consuming a retry, not an iteration).
  4. Extract conflicts (`X-<n>`, options with source rows, recommendation, basis, and `needs: "maintainer"`): when any `needs: "maintainer"` conflict exists, pause the run in `waiting-for-human` with reason `decision-needed` before `synth-refine`.
  5. Implement the single `thorough`-mode `verify` dispatch (`R-48`) receiving the brief, blind-labelled candidates, matrix, and merged document: write findings into the synthesis assessment when `verify` and `synth-refine` share a participant, else into a separate verify assessment; reopen `synth-refine` if material findings are reported and cap remains (otherwise `capped-open`); and promote a `capped-unverified` `synth-refine` loop to `converged` when `verify` reports zero material findings on the last revision.
  - Depends on: E-02
  - Expected outcome: `synth_synthesis.py` runs blind synthesis with full deterministic provenance verification, conflict extraction, same-model corroboration detection, and `thorough`-mode verification.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_loops_and_synthesis.py`, run full verification, and commit path-scoped (`37jip-mej96 R-30`, `37jip-mej96 R-31`, `37jip-mej96 R-34`, `37jip-mej96 R-35`, `37jip-mej96 R-36`, `37jip-mej96 R-37`, `37jip-mej96 R-37a`, `37jip-mej96 R-40`, `37jip-mej96 R-41`, `37jip-mej96 R-42`, `37jip-mej96 R-43`, `37jip-mej96 R-46`, `37jip-mej96 R-47`, `37jip-mej96 R-48`, `37jip-mej96 R-52`, `37jip-mej96 R-53`, `37jip-mej96 R-54`).
  1. Create `tests/test_synth_loops_and_synthesis.py` (marked `pytestmark = pytest.mark.core`) with scripted ACE doubles proving:
     - cap-2 loop with perpetual material findings runs 2 reviews + 2 revises ending `capped-unverified` with `fixes-unverified`, and ends `capped-open` with the `! CAPPED` block and `open_material > 0` when `--max-dispatches` blocks the final revise;
     - thorough rotation `(a,b,c) -> b reviews a, c reviews b, a reviews c` with fresh sessions, fallback when `b` failed (`c reviews a`), and `synth-refine` reviewer selection (`b` when `a` synthesizes, or solo when `N=1`);
     - style-only findings converge in 1 iteration; candidates converge without invoking `aw specs check` while missing coverage map blocks convergence; alternating section edits trigger `oscillating` at revision 3;
     - `--max-seconds 60` (test clock) stops at 61 s active time into `capped` (`max-seconds`) while excluding `waiting-for-human` duration;
     - `task_size: small` with 20 obligations partitions `B-1..B-20` exactly, missing unit fails `unit-missing`, integration review writes author-faceted assessment separate from cross-review assessment, and oversized synthesis input stops with `context-overflow` without summarizing;
     - `N=1` without incumbent skips synthesis with no matrix; two participants sharing one profile record `model-diversity: 1 of 2` and flag `same-model-corroboration`;
     - synthesis and verify packets strip filenames, front matter, and all participant/ACE/model tokens leaving only blind labels `A, B, C`, restored in the matrix;
     - missing requirement, fabricated quote, and misattributed `new` idea fail as `provenance-invalid` naming all three defects and consuming a retry;
     - `needs: maintainer` conflict stops at `decision-needed`; `thorough` verify reopens `synth-refine` on material finding and promotes `capped-unverified` to `converged` when clean.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 32fir-xak20 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Requirement-ID parsing for spec candidates reuses `production_checks.parse_spec_requirement_ids` (spec `72wad-nit19`), avoiding a second regex parser.
- Spec working-document refinement events call `reviews.record_review` updated by sibling child `32wis-suh39` (Order 03).

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` `R-41` and `AC-78` | Blind labeling must strip candidate filenames, front matter, labels, ACEs, model tokens, and model IDs from both synthesis and verify input directories, restoring identities only when publishing the matrix. |
| F-02 | `37jip-mej96` `R-36` and `R-48` | A clean `verify` dispatch on the final revision satisfies the post-revise review requirement of `R-36`, converting `capped-unverified` into `converged` without needing an extra `synth-refine` round. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_loops.py` for review-revise loops, rotation, oscillation, caps, and dispatch/wall-clock limits.
2. `E-02`: Add unit splitting, assembly verification, integration review, and `context-overflow` stops to `agent_workflows/synth_loops.py`.
3. `E-03`: Create `agent_workflows/synth_synthesis.py` for blind labeling, matrix provenance checks, conflicts, same-model corroboration checks, and `verify`.
4. `E-04`: Add `tests/test_synth_loops_and_synthesis.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Split{"Need split? (R-52)"} -->|Yes| Units["Run unit dispatches; assemble; integrate-review"]
    Split -->|No| Gen["Single candidate generation"]
    Units --> RefLoop["Candidate refine loop (rotation, oscillation, cap)"]
    Gen --> RefLoop
    RefLoop --> Src{"Sources >= 2?"}
    Src -->|No| SkipSyn["Skip synthesis -> synth-refine"]
    Src -->|Yes| Blind["Build blind A/B/C packet -> synthesize"]
    Blind --> Prov{"R-43 provenance valid?"}
    Prov -->|No| RetrySyn["Fail provenance-invalid -> retry"]
    Prov -->|Yes| Conf{"needs: maintainer conflicts?"}
    Conf -->|Yes| DecWait["Stop: decision-needed"]
    Conf -->|No| SR["Synth-refine loop"]
    SkipSyn --> SR
    SR --> Ver{"Thorough mode?"}
    Ver -->|Yes| RunVer["Verify dispatch (at most once)"]
    RunVer -->|"Material + cap left"| SR
    RunVer -->|"Clean or cap 0"| Done["Ready for gate / finalize"]
    Ver -->|No| Done
```

## Deferred / out of scope (with reason)

- Research claims/sources ledgers, origin corroboration, and citation confidence caps are owned by sibling child `46cap-zar80` (Order 09).
  - Carrier: 46cap-zar80
- Stage-gate pauses, `accept`, `reject`, `decide`, `resume`, and `cancel` commands are owned by sibling child `18piz-mus56` (Order 10).
  - Carrier: 18piz-mus56

## Scope check

- Over-scope: none. Only `synth_loops.py`, `synth_synthesis.py`, and their single test file are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_loops_and_synthesis.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_loops.py agent_workflows/synth_synthesis.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` refinement, splitting, synthesis, conflict, and verification requirements (`R-30`, `R-31`, `R-34` to `R-37a`, `R-40` to `R-43`, `R-46` to `R-48`, `R-52` to `R-54`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_loops_and_synthesis.py` proving: (a) cap-2 loop producing `capped-unverified` with `fixes-unverified` and `capped-open` with `! CAPPED` block and `open_material > 0` (`37jip-mej96 AC-19`, `37jip-mej96 AC-24`); (b) thorough rotation `(a,b,c)` with fresh sessions (`37jip-mej96 AC-20`), reduced-roster fallback (`37jip-mej96 AC-20b`), and `synth-refine` reviewer selection (`37jip-mej96 AC-65`); (c) style-only convergence (`37jip-mej96 AC-22`), candidate convergence without `aw specs check` and refusal without coverage map (`37jip-mej96 AC-22b`), and oscillation at revision 3 (`37jip-mej96 AC-23`); and (d) `--max-seconds 60` excluding `waiting-for-human` time (`37jip-mej96 AC-97`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_loops_and_synthesis.py` proving: (a) `task_size: small` with 20 obligations partitions `B-1..B-20` exactly and deleting a unit fails assembly with `unit-missing` (`37jip-mej96 AC-33`); (b) integration review writes an author-faceted assessment separate from cross-review assessment and R-93 bound for `N=3` is 25 (`37jip-mej96 AC-82`); and (c) oversized synthesis input stops with `context-overflow` naming the estimate with no summary (`37jip-mej96 AC-34`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_loops_and_synthesis.py` proving: (a) `N=1` without incumbent skips synthesis with no matrix and creates the spec from generate (`37jip-mej96 AC-26`); (b) two participants sharing a profile report `model-diversity: 1 of 2` and trigger `same-model-corroboration` (`37jip-mej96 AC-12`); (c) synthesis and verify packets expose only blind labels `A, B, C` and strip all filenames, front matter, ACEs, models, and labels, restored in the matrix (`37jip-mej96 AC-27`, `37jip-mej96 AC-78`); (d) missing requirement, fake quote, and misattributed `new` row fail as `provenance-invalid` naming all three defects and consuming a retry (`37jip-mej96 AC-28`); (e) `needs: maintainer` conflict pauses at `decision-needed` (`37jip-mej96 AC-30`); and (f) thorough `verify` reopens `synth-refine` on material finding and upgrades `capped-unverified` to `converged` when clean (`37jip-mej96 AC-31`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_loops_and_synthesis.py`, `python3 -m mypy agent_workflows/synth_loops.py agent_workflows/synth_synthesis.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 32fir-xak20`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `80kev-sec91` and `99bog-fut54` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 32fir-xak20`): `agent_workflows/synth_loops.py`, `agent_workflows/synth_synthesis.py`, `tests/test_synth_loops_and_synthesis.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 32fir-xak20 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 32fir-xak20 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

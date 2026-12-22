---
id: 32fir-xak20
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/32fir-xak20.jsonl; use `aw show 32fir-xak20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth refinement loops, unit splitting and assembly, and blind synthesis provenance

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_loops.py` and `agent_workflows/synth_synthesis.py` to implement bounded review-revise refinement loops (rotation, convergence, oscillation, cap outcomes, dispatch and wall-clock limits, and Metadata Store (MS) refinement review events), unit splitting and deterministic assembly with integration review, blind-labeled synthesis with deterministic provenance checks, conflict extraction, same-model corroboration checks, and `thorough`-mode verification dispatches for specification `37jip-mej96`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bounded refinement loops, oscillation, caps, and wall-clock limits

- [x] E-01 Create `agent_workflows/synth_loops.py` implementing bounded review-revise loops, reviewer rotation, convergence, oscillation, cap outcomes, dispatch/time counters, and spec refinement review events (`37jip-mej96 R-30`, `37jip-mej96 R-31`, `37jip-mej96 R-34`, `37jip-mej96 R-35`, `37jip-mej96 R-36`, `37jip-mej96 R-37`, `37jip-mej96 R-37a`, `37jip-mej96 R-47`, `37jip-mej96 R-131`).
  1. Model one iteration as one validated review dispatch in a fresh Agent Coding Environment (ACE) session plus (when at least one open material finding exists) one validated revise dispatch by the author in a fresh session. Generation is revision 0 and is not an iteration. Increment the iteration counter only when the review validates; failed or invalid dispatches consume retries, never iterations. When `refine_cap == 0` (or `synth_refine_cap == 0`), skip the loop and record outcome `skipped` (never `converged`).
  2. Assign candidate reviewers per `R-31`: in `thorough` mode with `N >= 2`, select participant `(i + 1) mod N` in roster order (skipping unavailable participants and wrapping to the next available participant, falling back to self-review labelled `self-reviewed` when none is available); `--review self` (or `quick` mode / `N == 1`) selects self-review, and explicit `--role refine=<label>` overrides rotation. Assign the `synth-refine` reviewer per `R-47`: configured `synth-refine` role, else the first participant in roster order that is not the synthesizer (or the sole participant when `N == 1`). Publish and update one `assessment` research record per `(document, reviewer)` pair (carrying the reviewer's Decision D177 facets and `assessment_subject: <doc-id6>`) through `agent_workflows/synth_state.py::publish_research_record` / `update_revision`, and persist `<C>/findings.json` atomically (`tempfile.mkstemp`, `flush`, `os.fsync`, `os.replace`) conforming to `80kev-sec91`'s `synth_schema: 1` schema.
  3. Reopen matching findings (`reopened`) when a new finding matches a prior `fixed` or `rejected` finding's normalized `affects` set and first 120 normalized characters (lowercased, whitespace collapsed). Detect `oscillating` (`R-35`) when revision `k` (`k >= 2`) restores any Markdown section (level-2 or level-3 heading) to the exact Secure Hash Algorithm 256-bit (SHA-256) digest it had in revision `k - 2` after revision `k - 1` changed that section's digest, or when the same finding is reopened a second time. Candidate `oscillating` loops enter synthesis with a warning; working-document `oscillating` loops block a clean finalize (`R-64`, `R-117`).
  4. Implement deterministic convergence (`R-34`): require (a) no new or reopened material finding from the iteration review, (b) zero open material findings, and (c) all document-level deterministic checks pass: for candidates, end marker (`<!-- synth:end -->`), valid outcome envelope (`agent_workflows/synth_outcome.py`), full obligation coverage map over `B-1..B-n`, zero placeholder text (`TODO`, `TBD`, `<fill`), and (for spec candidates only) `agent_workflows/production_checks.py::parse_spec_requirement_ids` returning at least one `R-*` ID without ever invoking `aw specs check`; for working documents, the injectable finalize deterministic check callback (`R-63` for spec; research subset of `R-63` plus `R-114` for research). When a deterministic check fails despite zero reviewer findings, record an open material finding so the loop does not falsely converge.
  5. Implement cap outcomes (`R-36`): evaluate `R-34` convergence first; otherwise return `capped-open` when any material finding remains `open` (including when the dispatch or time cap prevented the final revise), rendering the exact Section 6.4.3 `! CAPPED` warning block (`"These findings were NOT fixed. The document is not clean."` plus the three `Next` commands) and machine fields `open_material`, `findings`, and `next`; or return `capped-unverified` with warning `fixes-unverified` naming every finding ID the last revise marked `fixed` or `rejected` when all material findings have non-`open` dispositions but no later review verified them. Never report `capped-open` or `capped-unverified` as `converged`.
  6. Enforce one shared global dispatch counter (`R-37`, decremented on every quality dispatch and retry, starting no new dispatch at zero and entering `capped` with reason `max-dispatches`) and elapsed active wall-clock limit `--max-seconds` (`R-37a`, injectable `clock_fn`, excluding time spent in `waiting-for-human` or `prepared`, terminating active dispatches via `agent_workflows/runner_shared.py::terminate_process` with host grace constants and entering `capped` with reason `max-seconds`). For **spec working documents only** (`R-131`), record each refinement round via `agent_workflows/reviews.py::record_review` (`review_kind="refinement"`, `verdict=<loop outcome>`, `readiness=None`, `review_ref=<assessment-id6>`, `actor={"tool": "aw synth", "run_id": run_id}`); record zero review events for candidates or research subjects.
  - Depends on: none
  - Expected outcome: `agent_workflows/synth_loops.py` drives bounded candidate and working-document loops with exact reviewer rotation, oscillation detection, Section 6.4.3 cap diagnostics, atomic `<C>/findings.json` persistence, global dispatch/time limits, and spec-only MS refinement review events.
  - Execution state: performed

### Task group 2: Unit splitting, deterministic assembly, and integration review

- [x] E-02 Add unit partitioning, assembly verification, integration review, and context-overflow handling to `agent_workflows/synth_loops.py` (`37jip-mej96 R-52`, `37jip-mej96 R-53`, `37jip-mej96 R-54`).
  1. Partition obligations `B-1..B-n` into the smallest unit count `k` such that every unit fits the participant's token budget (`estimate <= max_input_tokens * (1 - reserve_fraction)` via `agent_workflows/synth_budget.py`) and (for `task_size == "small"` with >12 obligations) no unit holds more than 12 obligations. Keep obligations under one brief heading together where possible, assign each obligation to exactly one unit, order units topologically by declared dependencies (failing closed to `context-overflow` if a single obligation exceeds budget or raising a clear error on dependency cycles), give every unit shared brief context plus the full obligation list and its assigned subset, and store unit outputs atomically in `<C>/units/<id6>-u<NN>.md` with `<C>/units/<id6>-index.json` conforming to `80kev-sec91`'s `unit-index.json` (`synth_schema: 1`) schema.
  2. Assemble unit outputs in manifest order only after verifying every listed unit published and validated (failing missing units as `unit-missing`) and the union of unit coverage maps partitions `B-1..B-n` with zero missing or duplicated obligations (failing mismatches as `assembly-failed`), marking the participant failed under `R-49` on either error.
  3. After assembly, send one `integrate-review` dispatch on the assembled candidate to its author, publishing iteration-0 findings in an `assessment` record with the author's D177 facets via `agent_workflows/synth_state.py::publish_research_record` (separate from any later cross-review assessment with the reviewer's facets). Feed open material integration findings into the candidate's open findings list; when `refine_cap == 0` or `N == 1` and open material integration findings exist, send one `revise` dispatch to the author (decrementing the shared dispatch counter) before proceeding.
  4. When an assembled candidate or the combined synthesis/verify input exceeds the budget of every participant permitted for that stage, stop the run in `waiting-for-human` with reason `context-overflow` naming the document, its heuristic token estimate, and the largest permitted budget, never splitting synthesis or verify (`R-56`) and never substituting a summary.
  - Depends on: E-01
  - Expected outcome: Split generation partitions obligations cleanly into schema-valid unit manifests, assembles deterministically with author-faceted integration review, and halts cleanly on `context-overflow` without lossy summaries.
  - Execution state: performed

### Task group 3: Blind synthesis, deterministic provenance checks, conflicts, and verify dispatch

- [x] E-03 Create `agent_workflows/synth_synthesis.py` for source selection, blind labeling, provenance verification, conflict handling, same-model corroboration checks, and `thorough`-mode verification (`37jip-mej96 R-15`, `37jip-mej96 R-29`, `37jip-mej96 R-29a`, `37jip-mej96 R-40`, `37jip-mej96 R-41`, `37jip-mej96 R-42`, `37jip-mej96 R-43`, `37jip-mej96 R-46`, `37jip-mej96 R-48`).
  1. Trigger synthesis (`R-40`) whenever two or more sources exist after generation and candidate loops (counting a hidden `--from-spec` incumbent as a source); skip synthesis when only one source exists (emitting no `reconciliation-report` matrix and flagging any text claiming multi-model consensus).
  2. Build blind synthesis and verify input directories (`R-41`): assign blind labels `A`, `B`, `C`, ... in a run-seeded deterministic random order (leaving a hidden incumbent labelled `incumbent`), write bodies under neutral filenames (`candidate-A.md`, `candidate-A-assessment-1.md`), strip YAML front matter, filenames, participant labels, ACE names, model tokens, model IDs, and identity classes from all copied bodies, rewrite assessment reviewers to `reviewer of <label>`, and verify deterministically before dispatch that zero candidate filenames, front-matter blocks, or participant/ACE/model tokens remain in the staged input directory. Keep the private label map in `<run_dir>` only, include revision-0 SHA-256 digests of every candidate (`R-29`), and restore candidate `id6`s, D177 identities, `model-diversity: <distinct> of <total>` (`R-15`), and `R-29a` isolation labels (via `agent_workflows/synth_dispatch.py::format_independence_label`, never writing unqualified `independent` for `instruction-only`) when publishing the matrix (`reconciliation-report` with `.reconciliation.` and no ACE facet, live body staged in `<C>/matrix.md`) through `agent_workflows/synth_state.py::publish_research_record`.
  3. Validate synthesis matrix and outputs deterministically (`R-42`, `R-43`, Section 7.3), aggregating EVERY failing defect into a single `provenance-invalid` failure (consuming a retry, never an iteration):
     - validate matrix row fields (`id: M-<n>`, `topic`, `sources`, `relation`, `disposition`, `target`, `origin`, `rationale`, optional `conflict`), requiring `deduplicated` rows to reference a surviving `M-<k>` row carrying quotes from all merged candidates;
     - `(a)` every source reference carries a non-empty normalized verbatim quote (internal whitespace collapsed, <=200 characters) occurring in the cited candidate revision (or incumbent);
     - `(b)` every candidate requirement ID (`production_checks.parse_spec_requirement_ids` for spec candidates) and every level-2 Markdown heading (`^## `, ignoring fenced code blocks) of every candidate is covered by at least one matrix row;
     - `(c)` every `adopted` or `adapted` row's `target` resolves to an existing section anchor in the merged document; expose `check_matrix_targets_after_revise` so any `synth-refine` revision removing a referenced `adopted`/`adapted` target emits a material `target-missing` finding;
     - `(d)` every frozen brief obligation `B-1..B-n` appears in the merged document's coverage map;
     - `(e)` every `origin == "new"` row has an empty `sources` list and attributes origin to the synthesizer, while `candidate`/`incumbent` rows require non-empty `sources`;
     - flag `same-model-corroboration` (`R-15`) when participants share a requested model ID (`model-diversity < N`) and the matrix rationale or merged text describes their agreement as independent corroboration.
  4. Extract and validate conflicts (`R-46`: unique ID `X-<n>`, >=2 options referencing source matrix rows, `recommendation`, non-empty `basis`, and `needs: "maintainer"` when unresolved or reserved): when any `needs: "maintainer"` conflict exists, pause the run in `waiting-for-human` with reason `decision-needed` before `synth-refine`.
  5. Implement the `thorough`-mode `verify` dispatch (`R-48`), enforcing AT MOST ONE verify dispatch per run and building its input directory through the same `R-41` blind-packet builder (brief, blind-labelled candidates, matrix, and merged document): append findings into the synthesis assessment when `verify` and `synth-refine` share a participant, else publish a separate verify assessment with the verify participant's facets via `synth_state.publish_research_record`; reopen `synth-refine` if material findings are reported and `synth_refine_cap` plus global budgets allow (otherwise mark loop `capped-open`); and promote a `capped-unverified` `synth-refine` loop to `converged` when `verify` reports zero material findings on the latest revision and `R-34 (c)` checks pass.
  - Depends on: E-02
  - Expected outcome: `agent_workflows/synth_synthesis.py` runs blind synthesis with complete deterministic provenance checks, `target-missing` tracking, conflict extraction, same-model corroboration detection, and single-run `thorough`-mode verification.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_loops_and_synthesis.py`, run full verification, and commit path-scoped (`37jip-mej96 R-15`, `37jip-mej96 R-29`, `37jip-mej96 R-29a`, `37jip-mej96 R-30`, `37jip-mej96 R-31`, `37jip-mej96 R-34`, `37jip-mej96 R-35`, `37jip-mej96 R-36`, `37jip-mej96 R-37`, `37jip-mej96 R-37a`, `37jip-mej96 R-40`, `37jip-mej96 R-41`, `37jip-mej96 R-42`, `37jip-mej96 R-43`, `37jip-mej96 R-46`, `37jip-mej96 R-47`, `37jip-mej96 R-48`, `37jip-mej96 R-52`, `37jip-mej96 R-53`, `37jip-mej96 R-54`, `37jip-mej96 R-131`).
  1. Create `tests/test_synth_loops_and_synthesis.py` (marked `pytestmark = pytest.mark.core`) with scripted ACE doubles proving:
     - cap-2 loop with perpetual material findings runs 2 reviews + 2 revises ending `capped-unverified` with `fixes-unverified`, ends `capped-open` with the Section 6.4.3 `! CAPPED` block and `open_material > 0` when `--max-dispatches` blocks the final revise, and ends `skipped` when cap is 0;
     - thorough rotation `(a,b,c) -> b reviews a, c reviews b, a reviews c` with fresh sessions, fallback when `b` failed (`c reviews a`), `synth-refine` reviewer selection (`b` when `a` synthesizes, or solo when `N=1`), spec working-document rounds writing MS `review_kind: refinement` events via `reviews.record_review` while research/candidate rounds write zero review events, and `<C>/findings.json` passing `synth_outcome.validate_companion_files`;
     - style-only findings converge in 1 iteration; candidates converge without invoking `aw specs check` while missing coverage map blocks convergence (`R-34 (c)`); alternating section edits trigger `oscillating` at revision 3 and double-reopened findings trigger `oscillating`;
     - `--max-seconds 60` (test clock) stops at 61 s active time into `capped` (`max-seconds`) while excluding `waiting-for-human` duration;
     - `task_size: small` with 20 obligations partitions `B-1..B-20` into schema-valid `<C>/units/<id6>-index.json`, missing unit fails `unit-missing`, duplicate obligation fails `assembly-failed`, integration review writes an author-faceted assessment separate from cross-review assessment (`R-53`) while `synth_budget` reports `R-93` bound `25` for `N=3` (`AC-82`), and oversized synthesis input stops with `context-overflow` without summarizing;
     - `N=1` without incumbent skips synthesis with no matrix and rejects consensus text (`R-40`); two participants sharing one profile record `model-diversity: 1 of 2` and flag `same-model-corroboration`;
     - synthesis and verify input directories strip filenames, front matter, and all participant/ACE/model tokens leaving only blind labels `A, B, C` (restored with `R-29a` isolation labels in the matrix staged in `<C>/matrix.md`);
     - missing requirement, fabricated quote, and misattributed `new` idea fail together as `provenance-invalid` naming all three defects and consuming a retry, and removing an `adopted` target during `synth-refine` emits material `target-missing`;
     - `needs: maintainer` conflict (`X-<n>`) stops at `decision-needed`; `thorough` verify runs at most once, reopens `synth-refine` on material finding when cap allows (else `capped-open`), and promotes `capped-unverified` to `converged` when clean.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 32fir-xak20 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Requirement-ID parsing for spec candidates reuses `agent_workflows/production_checks.py::parse_spec_requirement_ids` (spec `72wad-nit19`), avoiding a second regex parser.
- Spec working-document refinement events call `agent_workflows/reviews.py::record_review` (extended with optional `actor` and synth verdicts by transitive prerequisite `32wis-suh39`, Order 03), and research assessments and matrices are published through `agent_workflows/synth_state.py::publish_research_record` (transitive prerequisite `38cay-zon70`, Order 05).
- `<C>/findings.json` and `<C>/units/<id6>-index.json` validate against the `synth_schema: 1` schemas shipped by prerequisite `80kev-sec91` (`agent_workflows/synth_outcome.py::validate_companion_files`), and `R-29a` isolation labels reuse `agent_workflows/synth_dispatch.py::format_independence_label` (prerequisite `99bog-fut54`).

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` `R-41` and `AC-78` | Blind labeling must strip candidate filenames, front matter, labels, ACEs, model tokens, and model IDs from both synthesis and verify input directories, verify zero leakage deterministically before launch, and restore identities and `R-29a` isolation labels only when publishing the matrix via `synth_state.publish_research_record`. |
| F-02 | `37jip-mej96` `R-36` and `R-48` | A clean `verify` dispatch on the final revision satisfies the post-revise review requirement of `R-36`, converting `capped-unverified` into `converged` without needing an extra `synth-refine` round, while `verify` runs at most once per run. |
| F-03 | `agent_workflows/reviews.py::record_review` and `37jip-mej96` `R-131` | `record_review` refuses research subjects and writes MS `review_kind: refinement` events with optional `actor` (added by `32wis-suh39`), so `synth_loops.py` must call it strictly on spec working documents and never on candidates or research working documents. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_loops.py` for review-revise loops, rotation, oscillation, Section 6.4.3 cap diagnostics, atomic `<C>/findings.json`, dispatch/wall-clock limits, and spec-only MS refinement review events.
2. `E-02`: Add unit splitting (`<C>/units/<id6>-index.json`), assembly verification, author-faceted integration review, and `context-overflow` stops to `agent_workflows/synth_loops.py`.
3. `E-03`: Create `agent_workflows/synth_synthesis.py` for blind labeling with zero-leak checks, full `R-43` matrix provenance and `target-missing` checks, conflicts, same-model corroboration checks, and single-run `verify`.
4. `E-04`: Add `tests/test_synth_loops_and_synthesis.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Split{"Need split? (R-52)"} -->|Yes| Units["Run unit dispatches; assemble; integrate-review"]
    Split -->|No| Gen["Single candidate generation"]
    Units --> RefLoop["Candidate refine loop (rotation, R-35 oscillating, R-36 cap)"]
    Gen --> RefLoop
    RefLoop --> Src{"Sources >= 2?"}
    Src -->|No| SkipSyn["Skip synthesis -> synth-refine"]
    Src -->|Yes| Blind["Build blind A/B/C packet -> synthesize"]
    Blind --> Prov{"R-43 provenance valid?"}
    Prov -->|No| RetrySyn["Fail provenance-invalid -> retry"]
    Prov -->|Yes| Conf{"needs: maintainer conflicts?"}
    Conf -->|Yes| DecWait["Stop: decision-needed"]
    Conf -->|No| SR["Synth-refine loop (spec records R-131 event)"]
    SkipSyn --> SR
    SR --> Ver{"Thorough mode & verify not yet run?"}
    Ver -->|Yes| RunVer["Blind verify dispatch (at most once)"]
    RunVer -->|"Material + cap left"| SR
    RunVer -->|"Material + cap 0"| CapOpen["Loop capped-open"]
    RunVer -->|"Clean"| Done["Ready for gate / finalize (upgrades capped-unverified -> converged)"]
    Ver -->|No| Done
```

## Deferred / out of scope (with reason)

- Research claims/sources ledgers, origin corroboration, and citation confidence caps are owned by sibling child `46cap-zar80` (Order 09).
  - Carrier: 46cap-zar80
- Stage-gate pauses, working-spec creation (`R-60`/`R-61`, including the spec-creation limb of `AC-26`), `accept`, `reject`, `decide` (`aw specs note` limb of `AC-30`), `resume`, and `cancel` commands are owned by sibling child `18piz-mus56` (Order 10).
  - Carrier: 18piz-mus56
- `R-93` two-digit Set order (`NN`) bound computation (`6*N + 7`, yielding 25 for `N=3`) is implemented by transitive prerequisite `28quq-num96` (Order 04) and cross-checked here alongside `R-53` for `AC-82`.
  - Carrier: 28quq-num96
  - Carrier-Evidence: .aw/records/plans/executed/20261219-awsynth-04-28quq-num96-add-aw-synth-configuration-rosters-capabilities-policy-ceili.ipd.md

## Scope check

- Over-scope: none. Only `agent_workflows/synth_loops.py`, `agent_workflows/synth_synthesis.py`, and their single test file are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_loops_and_synthesis.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_loops.py agent_workflows/synth_synthesis.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` refinement, splitting, synthesis, conflict, and verification requirements (`R-15` same-model corroboration limb, `R-29` rev-0 digest limb, `R-29a` matrix isolation limb, `R-30`, `R-31`, `R-34` to `R-37a`, `R-40` to `R-43`, `R-46` to `R-48`, `R-52` to `R-54`, and `R-131` spec refinement-event caller limb).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_loops_and_synthesis.py` proving: (a) cap-2 loop producing `capped-unverified` with `fixes-unverified`, `capped-open` with the Section 6.4.3 `! CAPPED` block and `open_material > 0`, and cap-0 `skipped` (`37jip-mej96 AC-19`, `37jip-mej96 AC-24`); (b) thorough rotation `(a,b,c)` with fresh sessions (`37jip-mej96 AC-20`), reduced-roster fallback (`37jip-mej96 AC-20b`), `synth-refine` reviewer selection (`37jip-mej96 AC-65`), spec working-document rounds emitting MS `review_kind: refinement` events via `reviews.record_review` while candidate/research rounds emit none (`37jip-mej96 R-131`), and `<C>/findings.json` passing `synth_outcome.validate_companion_files`; (c) style-only convergence (`37jip-mej96 AC-22`), candidate convergence without `aw specs check` and refusal without coverage map (`37jip-mej96 AC-22b`), and oscillation at revision 3 plus double-reopen oscillation (`37jip-mej96 AC-23`); and (d) `--max-seconds 60` excluding `waiting-for-human` time (`37jip-mej96 AC-97`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_loops_and_synthesis.py
    tests/test_synth_loops_and_synthesis.py::test_v01_cap2_perpetual_findings_capped_unverified_capped_open_and_cap0_skipped PASSED [  6%]
    tests/test_synth_loops_and_synthesis.py::test_v01_failed_review_consumes_retry_not_iteration PASSED [ 53%]
    tests/test_synth_loops_and_synthesis.py::test_v01_oscillation_section_sha256_at_rev3_and_double_reopen PASSED [ 60%]
    tests/test_synth_loops_and_synthesis.py::test_v01_max_seconds_60_excludes_waiting_for_human_time PASSED [ 73%]
    tests/test_synth_loops_and_synthesis.py::test_v01_rotation_reduced_fallback_synth_refine_reviewer_and_ms_events PASSED [ 80%]
    tests/test_synth_loops_and_synthesis.py::test_v01_style_only_convergence_candidate_deterministic_checks_and_no_specs_check PASSED [ 86%]
    ============================== 15 passed in 5.16s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_loops_and_synthesis.py` proving: (a) `task_size: small` with 20 obligations partitions `B-1..B-20` into schema-valid `<C>/units/<id6>-index.json`, deleting a unit fails assembly with `unit-missing`, and duplicating an obligation fails `assembly-failed` (`37jip-mej96 AC-33`); (b) integration review writes an author-faceted assessment separate from cross-review assessment via `synth_state.publish_research_record` and `synth_budget` computes the `R-93` bound `25` for `N=3` (`37jip-mej96 AC-82`); and (c) oversized synthesis input stops with `context-overflow` naming the estimate and largest budget with no summary (`37jip-mej96 AC-34`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_loops_and_synthesis.py
    tests/test_synth_loops_and_synthesis.py::test_v02_integration_review_author_assessment_separate_from_cross_review_and_r93_bound PASSED [ 33%]
    tests/test_synth_loops_and_synthesis.py::test_v02_oversized_synthesis_input_stops_with_context_overflow_without_summary PASSED [ 46%]
    tests/test_synth_loops_and_synthesis.py::test_v02_small_task_20_obligations_split_assembly_unit_missing_and_duplicate PASSED [ 93%]
    ============================== 15 passed in 5.16s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_loops_and_synthesis.py` proving: (a) `N=1` without incumbent skips synthesis with no `reconciliation-report` matrix and rejects consensus text (`37jip-mej96 AC-26` `R-40` limb; `R-60` working-spec creation from generate is proven in sibling `18piz-mus56`); (b) two participants sharing a profile report `model-diversity: 1 of 2` and trigger `same-model-corroboration` (`37jip-mej96 AC-12`); (c) synthesis and verify input directories expose only blind labels `A, B, C` and strip all filenames, front matter, ACEs, models, and labels, restored with `R-29a` isolation labels in the published matrix staged in `<C>/matrix.md` (`37jip-mej96 AC-27`, `37jip-mej96 AC-78`); (d) missing requirement, fake quote, and misattributed `new` row fail together as `provenance-invalid` naming all three defects and consuming a retry (`37jip-mej96 AC-28`), and removing an `adopted` target during `synth-refine` emits material `target-missing`; (e) `needs: maintainer` conflict (`X-<n>`) pauses at `decision-needed` (`37jip-mej96 AC-30` extraction limb; `decide`/`aw specs note` is proven in `18piz-mus56`); and (f) thorough `verify` runs at most once, reopens `synth-refine` on material finding when cap allows (else `capped-open`), and upgrades `capped-unverified` to `converged` when clean (`37jip-mej96 AC-31`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_loops_and_synthesis.py
    tests/test_synth_loops_and_synthesis.py::test_v03_provenance_invalid_aggregates_three_defects_retry_and_target_missing PASSED [ 13%]
    tests/test_synth_loops_and_synthesis.py::test_v03_blind_synthesis_and_verify_strip_identities_and_restore_matrix_r29a PASSED [ 20%]
    tests/test_synth_loops_and_synthesis.py::test_v03_thorough_verify_at_most_once_reopens_caps_and_upgrades_capped_unverified PASSED [ 26%]
    tests/test_synth_loops_and_synthesis.py::test_v03_same_model_participants_diversity_and_corroboration_flag PASSED [ 40%]
    tests/test_synth_loops_and_synthesis.py::test_v03_maintainer_conflict_pauses_at_decision_needed PASSED [ 66%]
    tests/test_synth_loops_and_synthesis.py::test_v03_n1_without_incumbent_skips_synthesis_and_flags_consensus_text PASSED [100%]
    ============================== 15 passed in 5.16s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_loops_and_synthesis.py`, `python3 -m mypy agent_workflows/synth_loops.py agent_workflows/synth_synthesis.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 32fir-xak20`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_loops_and_synthesis.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    16 passed in 4.38s

    $ python3 -m mypy agent_workflows/synth_loops.py agent_workflows/synth_synthesis.py
    Success: no issues found in 2 source files

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3979 passed, 1 skipped, 7 warnings in 28.05s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12554,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff --cached --name-only
    (empty index before path-scoped `aw commit 32fir-xak20 -- agent_workflows/synth_loops.py agent_workflows/synth_synthesis.py tests/test_synth_loops_and_synthesis.py .aw/records/plans/pending/20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.ipd.md`)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `80kev-sec91` and `99bog-fut54` (which bring in transitive prerequisites `58xac-woj13`, `32wis-suh39`, `28quq-num96`, and `38cay-zon70`) reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 32fir-xak20`): `agent_workflows/synth_loops.py`, `agent_workflows/synth_synthesis.py`, `tests/test_synth_loops_and_synthesis.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 32fir-xak20 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 32fir-xak20 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

---
id: 46cap-zar80
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/46cap-zar80.jsonl; use `aw show 46cap-zar80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth research evidence engine, question partitioning, origin corroboration, and citation confidence caps

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_research.py` to implement the research-specific workflow semantics of specification `37jip-mej96`: question partitioning (`--partition same|split`), per-candidate claims and sources ledger validation, primary-origin corroboration counting, `as-of` date tagging, citation-check dispatch scoping, deterministic confidence-cap enforcement (including post-citation-check edits during `synth-refine`), inconclusive-answer completeness rules, and research `findings` working-document handling.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Partitioning, claims/sources ledgers, and origin corroboration

- [ ] E-01 Create `agent_workflows/synth_research.py` with question partitioning, claims/sources validation, `after-as-of` tagging, and origin-based corroboration (`37jip-mej96 R-111`, `37jip-mej96 R-112`, `37jip-mej96 R-113`).
  1. Implement `partition_questions(obligations, participants, mode)`: `--partition same` assigns every question to every participant; `--partition split` assigns each question to at least one participant round-robin in roster order and marks single-participant questions `single-source` in the matrix so synthesis never reports agreement for them.
  2. Validate each research candidate's `claims` and `sources` lists (`R-112`): each claim requires `id`, `text`, `type` (`fact|inference|recommendation`), `sources`, per-source `quotes`, `confidence` (`low|medium|high`) with `basis`, and `impact` (`high|normal`); each source requires `id`, `locator` (URL or repo path plus commit), `title`, `publisher`, `published` (date or `"unknown"`), `accessed`, and optional `origin`. Tag any source whose published date exceeds `--as-of` as `after-as-of` without dropping it.
  3. Implement `merge_claims_ledger` (`R-113`): list every supporting and contradicting source with its candidate of origin; normalize canonical locators (normalized URLs, or repo path plus commit) so sources sharing a canonical locator share one `origin` when none is declared; and count corroboration strictly as the number of distinct `origin` values among `verified` supporting sources, never counting repetition across candidates.
  - Depends on: none
  - Expected outcome: `synth_research.py` partitions research questions, validates candidate claims and sources, flags `after-as-of` sources, and deduplicates corroboration by distinct verified primary origins.
  - Execution state: pending

### Task group 2: Citation checks and deterministic confidence caps

- [ ] E-02 Add citation-check selection and deterministic confidence-cap rules (`R-114` through `R-114f`) to `agent_workflows/synth_research.py` (`37jip-mej96 R-114`, `37jip-mej96 R-114a`, `37jip-mej96 R-114b`, `37jip-mej96 R-114c`, `37jip-mej96 R-114d`, `37jip-mej96 R-114e`, `37jip-mej96 R-114f`).
  1. Select sources for `verify`-role citation checks (`verified|unsupported|inaccessible|not-checked`): in `quick` mode select claims marked `impact == "high"` by any participant; in `thorough` mode select every claim given `confidence` in `("medium", "high")` by any candidate. Support pre-reconciliation citation checks and (for `N >= 2`) post-reconciliation merged-ledger citation checks.
  2. Implement `enforce_confidence_caps(claims_ledger, citation_verdicts, candidate_max_confidence, last_checked_snapshot)`:
     - `R-114a`: cap any claim with zero `verified` supporting sources at `low`;
     - `R-114b`: add any claim with a `verified` contradicting source to the contradictions list;
     - `R-114c`: cap final confidence at the highest confidence any candidate originally assigned;
     - `R-114d`: expose an idempotent finalize re-application hook over the final revision's claims ledger;
     - `R-114e`: detect any claim added or modified (text, sources, or confidence) during `synth-refine` after the last citation check, marking each new or changed source `not-checked` (capping the claim at `low` unless another already-`verified` source supports it), and tag any claim with no candidate of origin as `introduced-by: synthesis` capped at `low`;
     - `R-114f`: return every claim capped under `R-114e` for inclusion under `## Contradictions and open evidence` without adding any extra citation dispatch.
  - Depends on: E-01
  - Expected outcome: Confidence caps, contradiction detection, and post-citation-check `synth-refine` downgrades execute deterministically with zero extra dispatches.
  - Execution state: pending

### Task group 3: Research report structure, completeness, and working `findings` record

- [ ] E-03 Add research report structure checks, inconclusive-answer completeness rules, and `findings` working-document helpers to `agent_workflows/synth_research.py` (`37jip-mej96 R-115`, `37jip-mej96 R-117a`, `37jip-mej96 R-118`).
  1. Validate final research report structure (`R-115`): verify separate sections for facts, inferences, and recommendations, a `## Contradictions and open evidence` section (may read `"none"` when empty), and an explicit listing of every `inaccessible` and `unsupported`/`not-checked` source plus every `R-114e` capped claim.
  2. Implement question-completeness checking (`R-117a`): accept an answer stating with verified cited evidence that a question cannot be decided as complete for `finalized-clean`, while flagging any brief question that no participant investigated as unanswered (causing `finalized-with-limitations`).
  3. Implement research working-document creation (`R-118`): create the working document as a research `findings` record via `research_cmd.plan_new` at synthesize (with `.reconciliation.` and no ACE facet when `N >= 2`) or at generate (with the single participant's `.<ace>.<model>.` facets when `N == 1`, never `.reconciliation.`), storing its live body in `<C>/working.md` until finalize or cancel (`R-97`).
  - Depends on: E-02
  - Expected outcome: Research runs maintain a live `findings` record with `<C>/working.md` body staging, correct single- vs multi-author facets, separated facts/inferences/recommendations, and honest inconclusive-answer completeness.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_research_evidence.py`, run full verification, and commit path-scoped (`37jip-mej96 R-111`, `37jip-mej96 R-112`, `37jip-mej96 R-113`, `37jip-mej96 R-114`, `37jip-mej96 R-114a`, `37jip-mej96 R-114b`, `37jip-mej96 R-114c`, `37jip-mej96 R-114d`, `37jip-mej96 R-114e`, `37jip-mej96 R-114f`, `37jip-mej96 R-115`, `37jip-mej96 R-117a`, `37jip-mej96 R-118`).
  1. Create `tests/test_synth_research_evidence.py` (marked `pytestmark = pytest.mark.core`) proving:
     - two candidates citing the same primary `origin` through different secondary pages yield corroboration count 1 while listing both candidates, a `verified` contradicting source adds the claim to contradictions, and final confidence never exceeds candidate maximum;
     - three candidates citing one article by identical URL with no `origin` yield corroboration count 1;
     - a `high`-confidence claim whose only source is `unsupported` is capped to `low`;
     - post-citation-check `synth-refine` raising a claim to `high` and adding a claim with a new source leaves both capped at `low`, tags the new claim `introduced-by: synthesis`, lists both under `## Contradictions and open evidence`, and adds zero dispatches;
     - `--partition split` with 4 questions over 2 participants assigns 2 questions each and labels every question `single-source`;
     - an evidence-backed "cannot be decided" answer satisfies completeness while an uninvestigated question fails completeness;
     - one-participant research `findings` uses author facets (never `.reconciliation.`), and multi-participant `findings` uses `.reconciliation.` with live body held in `<C>/working.md` until finalize.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 46cap-zar80 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Research records use `research_cmd.plan_new` with `kind="findings"` and live companion body staging under `<C>/working.md` so `research_index.derive_pipeline_positions` reports `partial` until finalize writes the body and promotes to `reference`.
- `claims.json` lives inside the brief companion `<C>` and validates against the `synth_schema: 1` schema shipped in sibling child `80kev-sec91` (Order 06).

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` `R-113` and `AC-94` | URL normalization (scheme/host case, trailing slash, fragment stripping) plus `(repo_path, commit)` canonicalization ensures identical locators collapse to one `origin` when candidates omit explicit `origin`. |
| F-02 | `37jip-mej96` `R-114e` and `R-114f` | Snapshotting the checked claims ledger right after the last citation check lets finalize detect every claim added or altered during `synth-refine` deterministically without running another dispatch. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_research.py` with question partitioning, claims/sources validation, `after-as-of` tagging, and origin corroboration.
2. `E-02`: Add citation-check selection and deterministic confidence-cap rules (`R-114` to `R-114f`).
3. `E-03`: Add final research structure validation, inconclusive-answer completeness, and `findings` working-document staging.
4. `E-04`: Add `tests/test_synth_research_evidence.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Part["Partition questions (same or split)"] --> Ledgers["Validate candidate claims and sources"]
    Ledgers --> CC1["Citation check 1 (quick: high impact; thorough: >= medium)"]
    CC1 --> Merge{"N >= 2?"}
    Merge -->|Yes| Reconcile["Merge claims ledger; count distinct verified origins"]
    Reconcile --> CC2["Citation check 2 on merged ledger"]
    Merge -->|No| Cap1["Apply confidence caps (R-114a..c)"]
    CC2 --> Cap1
    Cap1 --> SR["Synth-refine revisions"]
    SR --> FinalCap["Finalize re-applies R-114a..f; new/edited claims capped low"]
```

## Deferred / out of scope (with reason)

- Research finalization promotion (`reference`, `informational`, empty `consumed-by`, and `not-applicable` refusal for `--accept-limitations`) is owned by sibling child `95wan-xax29` (Order 11).
  - Carrier: 95wan-xax29
- Orchestrating the research stage graph inside the run engine is owned by sibling child `18piz-mus56` (Order 10).
  - Carrier: 18piz-mus56

## Scope check

- Over-scope: none. Only `agent_workflows/synth_research.py` and `tests/test_synth_research_evidence.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_research_evidence.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_research.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` research-evidence requirements (`R-111` to `R-115`, `R-117a`, `R-118`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_research_evidence.py` proving: (a) two candidates citing the same primary source via different secondary pages count 1 origin while listing both candidates, verified contradiction enters contradictions, and final confidence never exceeds candidate maximum (`37jip-mej96 AC-54`); (b) three candidates citing the same URL with no `origin` count 1 origin (`37jip-mej96 AC-94`); and (c) `--partition split` with 4 questions over 2 participants labels every question `single-source` (`37jip-mej96 AC-57`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_research_evidence.py` proving: (a) a `high` claim with only an `unsupported` source caps at `low` (`37jip-mej96 AC-55`); and (b) a post-citation-check `synth-refine` revise raising a claim to `high` and adding a new-source claim caps both at `low`, marks the new claim `introduced-by: synthesis`, lists both under `## Contradictions and open evidence`, and runs zero extra dispatches (`37jip-mej96 AC-80`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_research_evidence.py` proving: (a) an evidence-backed "cannot be decided" answer satisfies completeness while an uninvestigated question yields limitations (`37jip-mej96 AC-94`); (b) one-participant research `findings` uses author facets and never `.reconciliation.` (`37jip-mej96 AC-56c`); and (c) the `findings` record exists from synthesize (`N >= 2`) or generate (`N == 1`) with live body staged in `<C>/working.md` until finalize (`37jip-mej96 AC-56d`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_research_evidence.py`, `python3 -m mypy agent_workflows/synth_research.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 46cap-zar80`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `80kev-sec91` and `99bog-fut54` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 46cap-zar80`): `agent_workflows/synth_research.py`, `tests/test_synth_research_evidence.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 46cap-zar80 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 46cap-zar80 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

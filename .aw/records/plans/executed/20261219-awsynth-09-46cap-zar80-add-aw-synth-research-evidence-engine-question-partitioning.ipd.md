---
id: 46cap-zar80
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/46cap-zar80.jsonl; use `aw show 46cap-zar80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth research evidence engine, question partitioning, origin corroboration, and citation confidence caps

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_research.py` to implement the research-specific workflow semantics of approved specification `37jip-mej96`: question partitioning (`--partition same|split`), per-candidate claims and sources ledger validation, primary-origin corroboration counting, `--as-of` date tagging, citation-check dispatch scoping, deterministic confidence-cap enforcement (including post-citation-check edits during `synth-refine`), final research report structure validation, inconclusive-answer completeness rules, and research `findings` working-document staging.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Partitioning, claims/sources ledgers, and origin corroboration

- [x] E-01 Create `agent_workflows/synth_research.py` with question partitioning, claims/sources validation, `after-as-of` tagging, origin-based corroboration, and atomic `<C>/claims.json` persistence (`37jip-mej96 R-110`, `37jip-mej96 R-111`, `37jip-mej96 R-112`, `37jip-mej96 R-113`).
  1. Implement `partition_questions(obligations, participants, mode)` and single-source matrix validation (`R-111`): validate non-empty `obligations`, non-empty `participants`, and `mode in ("same", "split")` (refusing invalid inputs with a clear error). Under `--partition same`, assign every question to every participant; under `--partition split`, assign each question to one participant round-robin in roster order (`participants[i % len(participants)]`), leaving extra participants with empty assignments when `len(participants) > len(obligations)`. Mark every question answered by only one participant (including `--partition split`, 1-participant `same`, or reduced-participation single-survivor questions) `single-source` in the matrix, and provide a deterministic matrix validator that rejects any synthesis row reporting agreement or consensus for a `single-source` question.
  2. Validate each research candidate's `claims` and `sources` lists (`R-112`, `R-110`), failing invalid payloads as `malformed` with explicit field diagnostics:
     - Each claim requires a unique non-empty `id`, non-empty `text`, `type` in `("fact", "inference", "recommendation")`, non-empty `sources` list where every source ID resolves to the candidate's `sources` list, per-source `quotes` mapping covering every referenced source ID with a non-empty verbatim quote (and no unreferenced source IDs), `confidence` in `("low", "medium", "high")` with non-empty `basis`, and `impact` in `("high", "normal")`.
     - Each source requires a unique non-empty `id`, `locator` (either an `http`/`https` Uniform Resource Locator (URL) with non-empty host, or a Portable Operating System Interface (POSIX) repo-relative path without leading `/` or `..` traversal paired with a 7-to-40-character hexadecimal commit hash; reject `file://`, `javascript:`, `data:`, absolute paths, and control characters per `R-88`), non-empty `title` and `publisher`, `published` (`YYYY-MM-DD` validated via `datetime.date.fromisoformat` or literal `"unknown"`), `accessed` (`YYYY-MM-DD` validated via `datetime.date.fromisoformat`), and optional `origin`.
     - Compare each source's `published` date against the run's Coordinated Universal Time (UTC) `--as-of` date (`YYYY-MM-DD`): tag any source with `published != "unknown"` and `published > as_of` as `after-as-of` without dropping it, and never falsely tag `"unknown"` as `after-as-of`.
  3. Implement `merge_claims_ledger` and canonical locator/origin normalization (`R-113`), plus atomic persistence (`tempfile.mkstemp`, `flush`, `os.fsync`, `os.replace`) of `<C>/claims.json` conforming to the `synth_schema: 1` schema shipped by sibling `80kev-sec91`:
     - List every supporting and contradicting source on each merged claim with its candidate of origin.
     - Canonicalize URLs (lowercased scheme and host, stripped default ports `:80`/`:443`, dot-segment path normalization, root/trailing-slash normalization, sorted query parameters, stripped fragment) and repository locators (`(normalized_posix_path, lowercased_commit)`). Apply the same canonicalizer to explicit `origin` values when they are URLs or repository locators (and trim/case-fold/collapse whitespace for non-locator origin strings) so a direct primary URL citation and a secondary page citing that same primary URL via `origin` collapse to one origin, and sources sharing a canonical locator share one `origin` when none is declared.
     - Count corroboration strictly as the number of distinct canonical `origin` values among `verified` supporting sources, never counting repetition across candidates, contradicting sources, or `unsupported`/`inaccessible`/`not-checked` sources.
  - Depends on: none
  - Expected outcome: `agent_workflows/synth_research.py` partitions research questions, rejects agreement on `single-source` questions, validates candidate claims, sources, and locators, tags `after-as-of` sources without dropping them, deduplicates corroboration by distinct verified primary origins, and writes `<C>/claims.json` atomically.
  - Execution state: performed

### Task group 2: Citation checks and deterministic confidence caps

- [x] E-02 Add citation-check selection, verdict validation, and deterministic confidence-cap rules (`R-114` through `R-114f`) to `agent_workflows/synth_research.py` (`37jip-mej96 R-114`, `37jip-mej96 R-114a`, `37jip-mej96 R-114b`, `37jip-mej96 R-114c`, `37jip-mej96 R-114d`, `37jip-mej96 R-114e`, `37jip-mej96 R-114f`).
  1. Select sources for `verify`-role citation checks (`citation_verdicts` in `80kev-sec91`) and validate incoming verdicts against the closed enum `{"verified", "unsupported", "inaccessible", "not-checked"}` (failing unknown verdict strings as `malformed`): in `quick` mode select claims marked `impact == "high"` by any participant; in `thorough` mode select every claim given `confidence` in `("medium", "high")` by any candidate. Default every source on unselected claims and every URL source when the `verify` Agent Coding Environment (ACE) lacks web access to `not-checked` (specification `37jip-mej96` Section 7.5). Support pre-reconciliation citation checks and (for `N >= 2`) post-reconciliation merged-ledger citation checks, capturing `last_checked_snapshot` immediately after the final citation check before `synth-refine`.
  2. Implement `enforce_confidence_caps(claims_ledger, citation_verdicts, candidate_max_confidence, last_checked_snapshot)`:
     - `R-114a`: cap any claim with zero `verified` supporting sources at `low`;
     - `R-114b`: add any claim with a `verified` contradicting source to the contradictions list;
     - `R-114c`: cap final confidence at the highest confidence any candidate originally assigned;
     - `R-114d`: expose an idempotent finalize re-application hook over the final revision's claims ledger that produces identical output on repeated calls with zero extra dispatches;
     - `R-114e`: diff each claim against `last_checked_snapshot` to detect post-citation-check `synth-refine` additions or modifications:
       - if a claim's `text` changed, record all of its sources as `not-checked` (capping the claim at `low`);
       - if a claim's `sources` changed with unchanged `text`, record each newly added or modified source as `not-checked` (capping the claim at `low` unless another unchanged supporting source on that claim is already `verified`; `not-checked` sources never increment corroboration);
       - if a claim's `confidence` increased after the last citation check, apply `R-114a` and `R-114c` (capping unverified claims at `low`);
       - if a claim has no candidate of origin (whether added in synthesis or `synth-refine`), tag it `introduced-by: synthesis` and cap it at `low` regardless of cited source verdicts;
     - `R-114f`: return every claim capped under `R-114e` (including claims whose confidence was raised or whose text/sources changed after the last citation check and claims tagged `introduced-by: synthesis`) for inclusion under `## Contradictions and open evidence`, adding zero extra citation dispatches.
  - Depends on: E-01
  - Expected outcome: Citation selection, closed-enum verdict validation, confidence caps, contradiction detection, and post-citation-check `synth-refine` downgrades execute deterministically and idempotently with zero extra dispatches.
  - Execution state: performed

### Task group 3: Research report structure, completeness, and working `findings` record

- [x] E-03 Add research report structure checks, inconclusive-answer completeness rules, and `findings` working-document staging helpers to `agent_workflows/synth_research.py` (`37jip-mej96 R-74`, `37jip-mej96 R-97`, `37jip-mej96 R-115`, `37jip-mej96 R-117a`, `37jip-mej96 R-118`).
  1. Validate final research report structure (`R-115`): verify separate sections for facts, inferences, and recommendations; require a `## Contradictions and open evidence` section (allowing `"none"` strictly when there are zero `R-114b` contradictions and zero `R-114e` capped claims, and failing `"none"` or blank text when any contradiction or capped claim exists); and verify explicit listing (by source ID or locator / claim ID) of every `inaccessible`, `unsupported`, and `not-checked` source plus every `R-114e` capped claim.
  2. Implement question-completeness checking (`R-117a`): compare the full frozen brief question list (`B-1..B-n`) against the questions investigated by surviving participants, accepting an inconclusive answer stating that a question cannot be decided as complete for `R-117` only when backed by at least one `verified` cited supporting source, rejecting an unsupported inconclusive answer with zero `verified` sources, and flagging any brief question that no surviving participant investigated (including dropped `--partition split` assignments) as unanswered (signaling a `finalized-with-limitations` condition to sibling `95wan-xax29`).
  3. Implement research working-document creation (`R-118`, `R-74`, `R-97`) by delegating to `agent_workflows/synth_state.py::publish_research_record` (from transitive prerequisite `38cay-zon70`, which wraps `agent_workflows/research_cmd.py::plan_new`, `_write_planned_research_file`, cross-tree `NN`/Set-date allocation, `artifact_allocation_lock`, `leak_sanitizer.scan_text`, Section 6.10 Metadata Store fields, and `<C>/revisions/<id6>-r00.md` archival):
     - create the `findings` record at `synthesize` with `model="reconciliation"` and `ace=None` (`.reconciliation.findings.md`, never an ACE facet) when `N >= 2` (or `N == 1` with an incumbent);
     - create the `findings` record at `generate` when `N == 1` without an incumbent (and from the sole survivor's last revision before `synth-refine` on single-survivor `R-61` fallback), passing the single author's Decision D177 facets (`ace` + `model` when ACE is known, `model` only when ACE is unknown, or no facets when identity is unknown, never `.reconciliation.`);
     - keep the tracked `.findings.md` file front-matter-only at status `active` while staging its live body atomically in `<C>/working.md` until finalize or cancel so `agent_workflows/research_index.py::derive_pipeline_positions` reports `partial` while the run is live.
  - Depends on: E-02
  - Expected outcome: Research runs maintain a live `findings` record via `synth_state.publish_research_record` with `<C>/working.md` staging, exact D177 single- vs multi-author facets, separated facts/inferences/recommendations, and verified inconclusive-answer completeness.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_research_evidence.py`, run full verification, and commit path-scoped (`37jip-mej96 R-74`, `37jip-mej96 R-97`, `37jip-mej96 R-110`, `37jip-mej96 R-111`, `37jip-mej96 R-112`, `37jip-mej96 R-113`, `37jip-mej96 R-114`, `37jip-mej96 R-114a`, `37jip-mej96 R-114b`, `37jip-mej96 R-114c`, `37jip-mej96 R-114d`, `37jip-mej96 R-114e`, `37jip-mej96 R-114f`, `37jip-mej96 R-115`, `37jip-mej96 R-117a`, `37jip-mej96 R-118`).
  1. Create `tests/test_synth_research_evidence.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `--partition split` with 4 questions over 2 participants assigns 2 questions each, labels every question `single-source`, and rejects any synthesis matrix row claiming agreement on a `single-source` question; `--partition same` assigns all questions to every participant, and invalid mode or empty inputs fail clearly;
     - candidate `claims`/`sources` validation rejects missing fields, dangling source IDs, missing per-source quotes, invalid dates, and unsafe locators (`file://`, `../`, absolute path) as `malformed`, while tagging sources published after `--as-of` as `after-as-of` without dropping them and leaving `"unknown"` publication dates untagged;
     - two candidates citing the same primary `origin` through different secondary pages (and a direct primary URL citation paired with a secondary citation naming that URL as `origin` with differing case/port/trailing slash/fragment) yield corroboration count 1 while listing both candidates, three candidates citing one article by normalized identical URL with no `origin` yield corroboration count 1, repo-path-plus-commit locators canonicalize identically, and non-`verified` or contradicting sources never increment corroboration; `<C>/claims.json` writes atomically and passes `synth_outcome.validate_companion_files`;
     - citation-check selection scopes `quick` to `impact == "high"` and `thorough` to `confidence in ("medium", "high")`, defaults unselected and no-web-access URL sources to `not-checked`, and rejects unknown `citation_verdicts` as `malformed`;
     - a `high`-confidence claim whose only source is `unsupported` is capped to `low`, a `verified` contradicting source enters the contradictions list, final confidence never exceeds candidate maximum, and `R-114d` finalize re-application is idempotent with zero extra dispatches;
     - post-citation-check `synth-refine` raising a claim to `high` and adding a new-source claim with no candidate of origin leaves both capped at `low`, tags the new claim `introduced-by: synthesis`, lists both under `## Contradictions and open evidence`, and runs zero extra dispatches; changing claim `text` marks all sources `not-checked` and caps at `low`, whereas adding a new source to an unchanged claim that keeps another already-`verified` source marks only the new source `not-checked` without capping the claim at `low`;
     - `R-115` report structure validation accepts separated facts, inferences, and recommendations with `## Contradictions and open evidence` (`"none"` allowed only when contradictions and capped claims are empty) and explicit listing of all `inaccessible`, `unsupported`, and `not-checked` sources, and rejects missing sections, false `"none"`, or omitted unverified/inaccessible sources;
     - `R-117a` completeness accepts a verified evidence-backed "cannot be decided" answer, rejects an inconclusive answer with zero `verified` sources, and flags any brief question uninvestigated by surviving participants as unanswered;
     - research `findings` working-document creation via `synth_state.publish_research_record` uses author D177 facets (known ACE, model-only, or unattributed, never `.reconciliation.`) for `N == 1` and single-survivor fallback, uses `.reconciliation.` with no ACE facet for `N >= 2`, leaves the tracked `.findings.md` file front-matter-only at `active` with the live body in `<C>/working.md` and `r00` in `<C>/revisions/`, and yields `partial` from `research_index.derive_pipeline_positions`.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 46cap-zar80 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Research `findings` records are published through `agent_workflows/synth_state.py::publish_research_record` (shipped in transitive prerequisite `38cay-zon70`), which wraps `agent_workflows/research_cmd.py::plan_new` and `_write_planned_research_file` while enforcing cross-tree `NN` and Set-date allocation, `agent_workflows/artifact_core.py::artifact_allocation_lock`, `agent_workflows/leak_sanitizer.py::scan_text`, Decision D177 facets (`R-74`, extended by transitive prerequisite `58xac-woj13`), Section 6.10 Metadata Store fields (`R-72`), `<C>/revisions/<id6>-r00.md` archival (`R-75`), and `R-97` front-matter-only `active` staging with live companion body under `<C>/working.md` so `agent_workflows/research_index.py::derive_pipeline_positions` reports `partial` until finalize writes the body and promotes to `reference`.
- `<C>/claims.json` lives inside the brief companion `<C>` and validates against the `synth_schema: 1` schema shipped in prerequisite `80kev-sec91` (`agent_workflows/synth_outcome.py::validate_companion_files`), and `verify` outcomes admit `citation_verdicts` without emitting `ignored-field`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` `R-113` and `AC-94` | URL normalization (scheme/host case, default ports `:80`/`:443`, dot-segment and trailing-slash path normalization, sorted query parameters, fragment stripping) plus `(repo_path, commit)` canonicalization applied to both `locator` and explicit `origin` values ensures direct primary citations and secondary citations naming the same primary source collapse to one `origin`. |
| F-02 | `37jip-mej96` `R-114e`, `R-114f`, and `AC-80` | Snapshotting the checked claims ledger right after the final citation check lets finalize distinguish unchanged-text source additions, text edits (invalidating prior source verdicts on that claim), confidence raises, and synthesis-origin claims (`introduced-by: synthesis`) deterministically without running another dispatch. |
| F-03 | `agent_workflows/research_cmd.py::plan_new` and sibling `38cay-zon70` (`agent_workflows/synth_state.py::publish_research_record`) | `research_cmd.plan_new` only plans a file and scans `research_root` alone; delegating working `findings` creation to `synth_state.publish_research_record` preserves cross-tree `NN`/Set-date allocation, `artifact_allocation_lock`, leak scanning, Section 6.10 MS metadata, `<C>/revisions/` history, and `R-97` `<C>/working.md` staging. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_research.py` with question partitioning, `single-source` agreement checks, strict `R-112` claims/sources/locator validation, `after-as-of` tagging, canonical locator/origin corroboration, and atomic `<C>/claims.json` persistence.
2. `E-02`: Add `quick`/`thorough` citation-check selection, closed-enum `citation_verdicts` validation, `not-checked` defaults, and deterministic/idempotent confidence-cap rules (`R-114` to `R-114f`).
3. `E-03`: Add `R-115` research report structure validation, verified `R-117a` inconclusive-answer completeness checking, and `findings` working-document staging delegating to `agent_workflows/synth_state.py::publish_research_record`.
4. `E-04`: Add `tests/test_synth_research_evidence.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Part["Partition questions (same or split; mark single-source)"] --> Ledgers["Validate claims, sources, locators; tag after-as-of"]
    Ledgers --> CC1["Citation check 1 (quick: high impact; thorough: >= medium)"]
    CC1 --> Merge{"N >= 2?"}
    Merge -->|Yes| Reconcile["Merge claims ledger; canonicalize origins; stage findings (.reconciliation.) in <C>/working.md"]
    Reconcile --> CC2["Citation check 2 on merged ledger; snapshot checked ledger"]
    Merge -->|No| Stage1["Stage findings (author facets) in <C>/working.md; snapshot checked ledger"]
    Stage1 --> Cap1["Apply confidence caps (R-114a..c)"]
    CC2 --> Cap1
    Cap1 --> SR["Synth-refine revisions"]
    SR --> FinalCap["Finalize re-applies R-114a..f; check R-115 structure and R-117a completeness"]
```

## Deferred / out of scope (with reason)

- Research finalization promotion (`reference`, `informational`, empty `consumed-by`, flushing `<C>/working.md` into `.findings.md`, `finalized-clean`/`finalized-with-limitations` exit codes, and `not-applicable` refusal for `--accept-limitations`, covering the finalize limbs of `AC-56`, `AC-56d`, and `AC-94`) is owned by sibling child `95wan-xax29` (Order 11).
  - Carrier: 95wan-xax29
- Orchestrating the research stage graph inside the run engine (and end-to-end scripted research CLI runs) is owned by sibling children `18piz-mus56` (Order 10) and `43fuv-pec81` (Order 13).
  - Carrier: 18piz-mus56
- Brief `Questions` heading validation and `--as-of` date freezing (`R-110` freeze limb) are owned by transitive prerequisite `38cay-zon70` (Order 05).
  - Carrier: 38cay-zon70
  - Carrier-Evidence: .aw/records/plans/executed/20261219-awsynth-05-38cay-zon70-add-aw-synth-state-store-event-log-freeze-obligations-packet.ipd.md

## Scope check

- Over-scope: none. Only `agent_workflows/synth_research.py` and `tests/test_synth_research_evidence.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_research_evidence.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_research.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` research-evidence requirements (`R-74` and `R-97` `findings` staging limbs, `R-110` `after-as-of` source-tagging limb, `R-111` to `R-115`, `R-117a`, `R-118`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_research_evidence.py` proving: (a) two candidates citing the same primary source via different secondary pages (and a direct primary URL paired with a secondary citation naming that URL as `origin`) count 1 origin while listing both candidates, and three candidates citing the same URL with no `origin` count 1 origin while repo locators canonicalize identically and non-`verified`/contradicting sources never increment corroboration (`37jip-mej96 AC-54`, `37jip-mej96 AC-94`); (b) `--partition split` with 4 questions over 2 participants assigns 2 each, labels every question `single-source`, and rejects matrix agreement on `single-source` questions (`37jip-mej96 AC-57`); and (c) candidate `claims`/`sources` validation rejects missing fields, dangling source IDs, missing quotes, invalid dates, and unsafe locators (`file://`, `../`, absolute paths) as `malformed`, tags `published > as_of` as `after-as-of` without dropping (leaving `"unknown"` untagged), and persists `<C>/claims.json` passing `synth_outcome.validate_companion_files`.
  - Observed evidence:
    `python3 -m pytest -o addopts="" -v tests/test_synth_research_evidence.py`:
    `tests/test_synth_research_evidence.py::test_origin_corroboration_canonicalization_and_claims_json_companion_schema PASSED [  9%]`
    `tests/test_synth_research_evidence.py::test_partition_questions_split_and_same_and_single_source_matrix_validation PASSED [ 27%]`
    `tests/test_synth_research_evidence.py::test_candidate_claims_sources_validation_and_after_as_of_tagging PASSED [ 54%]`
    `============================== 11 passed in 1.39s ==============================`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_research_evidence.py` proving: (a) citation-check selection scopes `quick` to `impact == "high"` and `thorough` to `confidence in ("medium", "high")`, defaults unselected and no-web-access URL sources to `not-checked`, and rejects unknown `citation_verdicts` as `malformed`; (b) a `high` claim with only an `unsupported` source caps at `low` (`37jip-mej96 AC-55`), a `verified` contradicting source enters contradictions, final confidence never exceeds candidate maximum (`37jip-mej96 AC-54`), and `R-114d` finalize re-application is idempotent; and (c) a post-citation-check `synth-refine` revise raising a claim to `high` and adding a new-source claim caps both at `low`, marks the new claim `introduced-by: synthesis`, lists both under `## Contradictions and open evidence`, and runs zero extra dispatches (`37jip-mej96 AC-80`), while text changes mark all sources `not-checked` and source additions preserving an existing `verified` source keep the claim uncapped.
  - Observed evidence:
    `python3 -m pytest -o addopts="" -v tests/test_synth_research_evidence.py`:
    `tests/test_synth_research_evidence.py::test_confidence_caps_contradictions_candidate_max_and_idempotency PASSED [ 18%]`
    `tests/test_synth_research_evidence.py::test_citation_check_selection_verdict_validation_and_web_access_defaults PASSED [ 72%]`
    `tests/test_synth_research_evidence.py::test_post_citation_check_synth_refine_caps_text_and_source_diffs PASSED [100%]`
    `============================== 11 passed in 1.39s ==============================`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_research_evidence.py` proving: (a) `R-115` report structure validation accepts separated facts, inferences, and recommendations, `## Contradictions and open evidence` (`"none"` allowed only when contradictions and capped claims are empty), and explicit listing of every `inaccessible`, `unsupported`, and `not-checked` source plus `R-114e` capped claims, rejecting missing sections, false `"none"`, or omitted unverified sources (`37jip-mej96 AC-56` structure limb; finalize promotion/status is proven in `95wan-xax29`); (b) an evidence-backed "cannot be decided" answer with >=1 `verified` source satisfies completeness while an unsupported inconclusive answer or an uninvestigated question yields a limitations verdict (`37jip-mej96 AC-94` completeness limb; `finalized-clean`/`finalized-with-limitations` exit codes are proven in `95wan-xax29`/`43fuv-pec81`); (c) one-participant and single-survivor research `findings` use author D177 facets (known ACE, model-only, or unattributed) and never `.reconciliation.` (`37jip-mej96 AC-56c`); and (d) `findings` creation via `synth_state.publish_research_record` creates the front-matter-only `active` record at synthesize (`N >= 2`) or generate (`N == 1`) with live body staged in `<C>/working.md`, `r00` in `<C>/revisions/`, and `research_index.derive_pipeline_positions` returning `partial` (`37jip-mej96 AC-56d` staging limb; finalize body flush and `reference`/`informational` promotion are proven in `95wan-xax29`).
  - Observed evidence:
    `python3 -m pytest -o addopts="" -v tests/test_synth_research_evidence.py`:
    `tests/test_synth_research_evidence.py::test_stage_research_findings_d177_facets_working_md_and_pipeline_positions PASSED [ 36%]`
    `tests/test_synth_research_evidence.py::test_stage_research_findings_single_survivor_model_only_and_unattributed PASSED [ 45%]`
    `tests/test_synth_research_evidence.py::test_question_completeness_r117a_verified_inconclusive_and_uninvestigated PASSED [ 63%]`
    `tests/test_synth_research_evidence.py::test_stage_research_findings_solo_generate_d177_facets PASSED [ 81%]`
    `tests/test_synth_research_evidence.py::test_research_report_structure_validation_r115 PASSED [ 90%]`
    `============================== 11 passed in 1.39s ==============================`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_research_evidence.py`, `python3 -m mypy agent_workflows/synth_research.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 46cap-zar80`.
  - Observed evidence:
    - Targeted pytest (`python3 -m pytest -o addopts="" -q -n auto tests/test_synth_research_evidence.py`): `11 passed in 2.55s` (exit 0).
    - Type check (`python3 -m mypy agent_workflows/synth_research.py`): `Success: no issues found in 1 source file` (exit 0).
    - Bare core suite (`python3 -m pytest`): `3990 passed, 1 skipped, 7 warnings in 28.41s` (exit 0, within 30.00s budget).
    - Leak sanitizer (`aw sanitize --agent`): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12554,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - Pre-commit index check (`git diff --cached --name-only`): empty prior to path-scoped `aw commit 46cap-zar80 -- agent_workflows/synth_research.py tests/test_synth_research_evidence.py .aw/records/plans/pending/20261219-awsynth-09-46cap-zar80-add-aw-synth-research-evidence-engine-question-partitioning.ipd.md`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `80kev-sec91` and `99bog-fut54` (which bring in transitive prerequisites `58xac-woj13` and `38cay-zon70`) reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 46cap-zar80`): `agent_workflows/synth_research.py`, `tests/test_synth_research_evidence.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 46cap-zar80 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 46cap-zar80 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

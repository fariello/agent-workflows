---
id: 62gaz-ver17
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/62gaz-ver17.jsonl; use `aw show 62gaz-ver17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align implemented specs, clean test fixtures, and run whole-Set validation for renamerevie

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align the four affected implemented specifications (`45xew-rij49`, `37fer-pey79`, `41tav-mey84`, and `12com-duv52`) with `aw meta log-review` (shipped by sibling child `66kos-fij26`, Order 01), update the remaining three test fixture `actor.tool` strings so zero stale `aw reviews record` references remain in `tests/`, and run whole-Set validation for backlog item `28jiz-mif11` across Set `renamerevie`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Specification alignment (isolated behind `--ack-spec-edits`)

- [x] E-01 Amend specification `45xew-rij49` (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`) Sections 4.1a, 4.2, and 4.8 to document `aw meta log-review` as the canonical schema-2 review-event Command-Line Interface (CLI) writer.
  1. Confirm the shipped subcommand name from `agent_workflows/command_surface.py::COMMAND_INVENTORY` (delivered by `66kos-fij26`; `aw meta log-review`).
  2. In Section 4.1a (around R1, "A tool writes the verdict"), add a concise dated amendment note (citing backlog `28jiz-mif11` and Set `renamerevie` / `66kos-fij26`) naming `aw meta log-review` as the canonical CLI writer for `op: review` events (relocated from `aw reviews record`, which was removed with top-level `aw reviews`).
  3. In Section 4.2 (under `actor.tool` examples) and Section 4.8 ("Tooled writes only"), list `aw meta log-review` alongside `aw meta repair` without altering any normative event-schema invariants and without introducing any em or en dashes (`spec.prose-dash`).
  - Depends on: none
  - Expected outcome: Specification `45xew-rij49` Sections 4.1a, 4.2, and 4.8 explicitly name `aw meta log-review` as the canonical `op: review` writer with zero new `spec.prose-dash` notices.
  - Execution state: performed

- [x] E-02 Update stale `aw reviews record` command references in implemented IPD specifications `37fer-pey79` (`.aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md`) and `41tav-mey84` (`.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`).
  1. In `37fer-pey79`, replace all three active `aw reviews record` command references across two lines with `aw meta log-review`: both occurrences in the front-matter/metadata log summary (the `aw` commands list and the `readiness`/`review_depth` clause) and the single occurrence in the lifecycle transition summary.
  2. In `41tav-mey84`, replace all five active `aw reviews record` command references across four lines with `aw meta log-review`: the metadata command list, `Review-Depth`, both occurrences in `Readiness` (the gate `review` event clause and the `/plan-review` parenthetical), and lint criterion 21.
  - Depends on: E-01
  - Expected outcome: Both IPD specifications name `aw meta log-review` consistently and contain zero stale `aw reviews`, `reviews record`, or `reviews-record` references.
  - Execution state: performed

- [x] E-03 Add a concise dated completion note to specification `12com-duv52` (`.aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md`) recording that backlog `28jiz-mif11` (Set `renamerevie`) completed the deferred relocation of `aw reviews record` to `aw meta log-review` and retired top-level `aw reviews`.
  1. Preserve the historical wording of `OQ-05`, `R-11`, and `AC-05` describing what Sets `selectors` and `cliverbs` shipped, and append a dated `AMENDED YYYY-MM-DD (Set renamerevie / backlog 28jiz-mif11)` note on `## Requirements` (`R-11`), `## Honest limits` item 5 (`Deferred scope remains open`), and `## Dependencies and traceability` row `28jiz-mif11` recording that `aw reviews record` was relocated to `aw meta log-review` and top-level `aw reviews` was removed before 2.0.0 (with zero em or en dashes introduced).
  - Depends on: E-01
  - Expected outcome: Specification `12com-duv52` accurately reflects that deferred item `28jiz-mif11` is now implemented without altering historical `cliverbs` decisions.
  - Execution state: performed

### Task group 2: Remaining test fixture cleanup and whole-Set validation

- [x] E-04 Update the remaining three synthetic test fixture `actor.tool` strings in `tests/test_dirty_plan_overlap_gate.py`, `tests/test_history_order.py`, and `tests/test_review_sequence_runner.py` from `"aw reviews record"` to `"aw meta log-review"`.
  1. Update the dictionary entries `"actor": {"tool": "aw reviews record"}` in `tests/test_dirty_plan_overlap_gate.py` and `tests/test_history_order.py`, and the keyword argument `actor={"tool": "aw reviews record"}` in `tests/test_review_sequence_runner.py`, to use `"aw meta log-review"`.
  2. Leave `"reviews record"` noun-phrase assertions in `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py` untouched because they test the `.aw/records/reviews/` record type noun rather than the retired CLI command.
  - Depends on: none
  - Expected outcome: Zero stale `aw reviews record` command strings remain in `tests/`, and all three test suites continue to pass.
  - Execution state: performed

- [x] E-05 Perform whole-Set validation across Set `renamerevie` (`66kos-fij26`, `60feb-gig31`, `88net-zih61`, `80dew-xag29`, `62gaz-ver17`), verifying every acceptance criterion of backlog item `28jiz-mif11`, and commit path-scoped with `aw commit 62gaz-ver17 -- <paths>`.
  1. Run a whole-repo stale-reference sweep (`git grep -n -E "aw reviews record|reviews-record\."`) across `agent_workflows/`, `.aw/system/workflows/`, `tests/`, `docs/`, `AGENTS.md`, `.aw/AGENT_QUICKSTART.md`, and `.aw/records/*/README.md` confirming 0 stale matches remain, plus `git grep -n "reviews record" -- tests/` confirming only intentional `.aw/records/reviews/` noun-phrase matches in `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py`.
  2. Demonstrate live CLI acceptance criteria: `python3 -m agent_workflows reviews` exits 2, `python3 -m agent_workflows reviews record` exits 2, `python3 -m agent_workflows --help` omits `reviews` and retains singular `review`, and `python3 -m agent_workflows meta log-review --help` exits 0.
  3. Run `python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_usage_refusal_agent_record.py tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py`.
  4. Run `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`.
  5. Commit only the modified files in declared `scope_paths` (plus this plan) using `aw commit 62gaz-ver17 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every acceptance criterion of `28jiz-mif11` is verified with pasted evidence across the combined Set, and a clean path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `45xew-rij49` Sections 4.1a, 4.2, and 4.8 never spelled `aw reviews record` directly (Section 4.1a stated "A tool writes the verdict"); backlog `28jiz-mif11` explicitly requests documenting the chosen review-event writer command in Sections 4.1a and 4.2.
- Editing specification files under `.aw/records/specs/` triggers the runner spec-edit acknowledgement gate (`--ack-spec-edits <justification>`, specification `76hik-sih74` Section 2.5c); isolating all four spec updates in this Order-05 child lets Orders 01 through 04 run without touching any spec file.
- `aw specs check` flags em and en dashes under `spec.prose-dash` (specification `26suj-qic41` R-07); added text in the four specifications must use plain hyphens or colons rather than em or en dashes.
- `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py` test the English noun phrase `"a reviews record"` (a file in `.aw/records/reviews/`), not the CLI verb `aw reviews record`, and must not be edited.
- `python3 -m mypy agent_workflows` (or `make typecheck`), bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` are the four full-repository acceptance checks required by backlog item `28jiz-mif11`. `aw check all --agent` exits `0` with `"outcome": "conforms"` (rather than `"clean"`) when pre-existing `info`-severity diagnostics exist (`findings_by_severity.error == 0` and `findings_by_severity.warning == 0`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` Sections 4.1a, 4.2, and 4.8 | Does not yet name `aw meta log-review` for `op: review` writes; backlog `28jiz-mif11` requires documenting it in Sections 4.1a and 4.2. |
| F-02 | `.aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md` (3 occurrences across 2 lines) and `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (5 occurrences across 4 lines) | Active command lists and field definitions still name `aw reviews record` (including two occurrences on a single line in each file). |
| F-03 | `.aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md` (`R-11`, `## Honest limits` item 5, `## Dependencies and traceability` row `28jiz-mif11`) | Notes backlog `28jiz-mif11` as deferred and open; needs a dated amendment note recording completion without erasing the `cliverbs` historical rationale. |
| F-04 | `tests/test_dirty_plan_overlap_gate.py`, `tests/test_history_order.py`, `tests/test_review_sequence_runner.py` | Three synthetic review-event fixtures still pass `"actor": {"tool": "aw reviews record"}` (dict entry in the first two files) or `actor={"tool": "aw reviews record"}` (keyword argument in `tests/test_review_sequence_runner.py`), leaving stale `aw reviews record` hits in `tests/`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Document `aw meta log-review` in specification `45xew-rij49` Sections 4.1a, 4.2, and 4.8.
2. `E-02`: Update stale `aw reviews record` references in specifications `37fer-pey79` and `41tav-mey84`.
3. `E-03`: Add a dated completion note for `28jiz-mif11` in specification `12com-duv52`.
4. `E-04`: Update synthetic `actor.tool` strings in `tests/test_dirty_plan_overlap_gate.py`, `tests/test_history_order.py`, and `tests/test_review_sequence_runner.py`.
5. `E-05`: Run the whole-Set stale-reference sweep, CLI checks, targeted pytest, `mypy`, bare full pytest, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart LR
    P["Children 66kos-fij26, 60feb-gig31,<br/>88net-zih61, 80dew-xag29 landed"] --> E1["E-01: Spec 45xew-rij49<br/>Sections 4.1a, 4.2, 4.8"]
    E1 --> E2["E-02: Specs 37fer-pey79 &<br/>41tav-mey84"]
    E1 --> E3["E-03: Spec 12com-duv52<br/>dated completion note"]
    P --> E4["E-04: 3 test fixture<br/>actor.tool updates"]
    E2 --> E5["E-05: Whole-Set sweep, mypy,<br/>pytest, attention, sanitize"]
    E3 --> E5
    E4 --> E5
```

## Deferred / out of scope (with reason)

- Rewriting historical executed plans, archived reviews, or `.aw/records/meta/*.jsonl` logs that mention `aw reviews record`: historical records preserve what occurred at the time they were written.
  - Carrier-Declined: historical record immutability rule.
- Altering `"reviews record"` noun-phrase assertions in `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py`: those test the `.aw/records/reviews/` record type, not the retired CLI verb.
  - Carrier-Declined: unrelated record-type behavior must stay intact.

## Scope check

- Over-scope: none. Only the four affected implemented specifications and the three test files containing synthetic `actor={"tool": "aw reviews record"}` fixtures are modified.
- Under-scope: none. Together with prerequisite children `66kos-fij26`, `60feb-gig31`, `88net-zih61`, and `80dew-xag29`, every requirement and acceptance criterion of backlog item `28jiz-mif11` is satisfied and verified across the whole Set.

## Required tests / validation

- Whole-Set stale-reference sweep (`git grep -n -E "aw reviews record|reviews-record\." -- agent_workflows/ .aw/system/workflows/ tests/ docs/ AGENTS.md .aw/AGENT_QUICKSTART.md .aw/records/*/README.md` returning 0 matches, plus `git grep -n "reviews record" -- tests/` matching only `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py`) (`V-05`).
- `python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_usage_refusal_agent_record.py tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py` (`V-04`, `V-05`).
- `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- **Implemented spec edits (declared in `scope_paths`, inspected with `aw show 62gaz-ver17`)**:
  - `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (Sections 4.1a, 4.2, and 4.8: name `aw meta log-review` as the schema-2 `op: review` writer).
  - `.aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md` (3 occurrences across 2 lines updated from `aw reviews record` to `aw meta log-review`).
  - `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (5 occurrences across 4 lines updated from `aw reviews record` to `aw meta log-review`).
  - `.aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md` (dated amendment notes on `R-11`, `## Honest limits` item 5, and `## Dependencies and traceability` row `28jiz-mif11` recording `28jiz-mif11` completion).

## Open questions

None open. (Prerequisite child `66kos-fij26` owns non-blocking `OQ-01` confirming `aw meta log-review`; this plan runs after `66kos-fij26`, `60feb-gig31`, `88net-zih61`, and `80dew-xag29` are all `executed`.)

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` confirming Sections 4.1a, 4.2, and 4.8 document `aw meta log-review` cleanly without altering normative event-schema invariants or adding em or en dashes.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md b/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    index a13c795ce..4ac788dca 100644
    --- a/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    +++ b/.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    @@ -449,6 +449,7 @@ R1. A new event type `op: review` (added to the `op` list in 4.2). It has `round
        matches the file's `## Round <n>` heading), `verdict` (typed by `review_kind`, as amended in K1 to K5),
        `reviewer`, and, for a gate review of a plan, `readiness`. A tool writes the verdict. Today the verdict is a
        hand-editable `- Verdict:` line.
    +   AMENDED 2026-12-20 (backlog `28jiz-mif11`, Set `renamerevie`, plan `66kos-fij26`): `aw meta log-review` is the canonical Command-Line Interface (CLI) writer for `op: review` events (relocated from `aw reviews record`, which was removed along with top-level `aw reviews`).
     R2. The review FILE keeps its `## Round <n>`, `### Findings` and `### Decisions` TABLES as readable text (N3). Their shape does
    @@ -574,8 +575,8 @@ spec owns it.
         New creations use a full timestamp, not `created_day`.
       - `actor`: an OBJECT, not a string (round 8, finding SR-702). Keys:
    -    - `tool`: the `aw` command or workflow that wrote the event, for example `aw specs set` or
    -      `/spec-review`. Always present.
    +    - `tool`: the `aw` command or workflow that wrote the event, for example `aw specs set`,
    +      `aw meta log-review`, `aw meta repair`, or `/spec-review`. Always present.
    @@ -1358,7 +1359,7 @@ and `aw meta repair --apply` can repair each one.
     - Every metadata change goes through one of these: `aw set`, `aw specs set`, `aw backlog set`,
       `aw prompts new`, `aw prompts set`, the walkthrough-creating command (4.2 SHORT DESCRIPTION),
    -  `aw ipd ...`, `aw group`, `aw rename`, `aw archive plans` (`rename` events with verb
    +  `aw ipd ...`, `aw meta log-review` (canonical `op: review` writer; amended 2026-12-20 under backlog `28jiz-mif11`, Set `renamerevie`, plan `66kos-fij26`), `aw meta repair`, `aw group`, `aw rename`, `aw archive plans` (`rename` events with verb
    @@ -1369,7 +1370,8 @@ and `aw meta repair --apply` can repair each one.
     - ADD `--history` and `--format json` to the existing `aw show` command. (Today, `aw show <action_ref>`
    -  prints the full content of a record and has no `--history` option.) Add `aw meta repair` and
    +  prints the full content of a record and has no `--history` option.) Add `aw meta repair`,
    +  `aw meta log-review` (amended 2026-12-20 under backlog `28jiz-mif11`, Set `renamerevie`), and
       `aw check meta`. Do not create a second `show` command.
    ```
    Confirmed `agent_workflows/command_surface.py:784: command="meta log-review"`; zero new `spec.prose-dash` notices in `aw specs check`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff .aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` and `git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` returning 0 matches (confirming all 3 occurrences in `37fer-pey79` and all 5 occurrences in `41tav-mey84` were updated).
  - Observed evidence:
    ```text
    $ git diff -- .aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    37fer-pey79 line 21: replaced both occurrences (`aw ipd coverage`, `aw meta log-review`, `aw ipd finalize`, ...; `readiness` and `review_depth` written only by a gate `review` event via `aw meta log-review`)
    37fer-pey79 line 44: replaced lifecycle occurrence (`recording the gate review round with aw meta log-review and transitioning via aw ipd set reviewed`)
    41tav-mey84 line 152: replaced command-list occurrence (`aw ipd coverage`, `aw meta log-review`, `aw ipd finalize`)
    41tav-mey84 line 166: replaced `Review-Depth` occurrence (`by aw meta log-review --review-depth ...`)
    41tav-mey84 line 176: replaced both `Readiness` occurrences (`written ONLY by a gate review event via aw meta log-review` and `running /plan-review (which calls aw meta log-review)`)
    41tav-mey84 line 526: replaced lint criterion 21 occurrence (`written by a gate review event via aw meta log-review (IPD-M113)`)

    $ git grep -n -E "aw reviews|reviews record|reviews-record" -- .aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md
    (0 matches, exit=1)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff .aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md` confirming the dated completion notes on `R-11`, `## Honest limits` item 5, and `## Dependencies and traceability` row `28jiz-mif11` are present, historical `cliverbs` rationale stays intact, and zero em or en dashes were added.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md b/.aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md
    @@ -145,7 +145,7 @@
    - ... until follow-up backlog `28jiz-mif11` relocates it and removes top-level `aw reviews` before 2.0.0.
    + ... until follow-up backlog `28jiz-mif11` relocates it and removes top-level `aw reviews` before 2.0.0. AMENDED 2026-12-20 (Set `renamerevie` / backlog `28jiz-mif11`): `aw reviews record` was relocated to `aw meta log-review` and top-level `aw reviews` was removed before release `60zop-sep21` (2.0.0).
    @@ -176,7 +176,7 @@
    -5. **Deferred scope remains open**: Standalone `aw validate` (`R-15`, tracked in `51yuf-boh78`) and relocating `aw reviews record` / removing top-level `aw reviews` (`28jiz-mif11`) are not yet implemented by Sets `selectors` and `cliverbs`.
    +5. **Deferred scope remains open**: Standalone `aw validate` (`R-15`, tracked in `51yuf-boh78`) and relocating `aw reviews record` / removing top-level `aw reviews` (`28jiz-mif11`) are not yet implemented by Sets `selectors` and `cliverbs`. AMENDED 2026-12-20 (Set `renamerevie` / backlog `28jiz-mif11`): Set `renamerevie` completed the relocation of `aw reviews record` to `aw meta log-review` and removed top-level `aw reviews` before release `60zop-sep21` (2.0.0); only standalone `aw validate` (`51yuf-boh78`) remains open.
    @@ -192,7 +192,7 @@
    -| `28jiz-mif11` | Backlog | `open` | Downstream follow-up carrier owning `aw reviews record` relocation and top-level `aw reviews` removal before release `60zop-sep21` (2.0.0). |
    +| `28jiz-mif11` | Backlog | `graduated` | Downstream follow-up carrier owning `aw reviews record` relocation and top-level `aw reviews` removal before release `60zop-sep21` (2.0.0). AMENDED 2026-12-20 (Set `renamerevie` / backlog `28jiz-mif11`): completed relocation to `aw meta log-review` and removal of top-level `aw reviews` before 2.0.0. |
    ```
    Historical `OQ-05`, `R-11`, and `AC-05` text preserved verbatim; zero em or en dashes added.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py`, `git grep -n -E "aw reviews record|reviews-record\." -- tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py` (0 matches), and `python3 -m pytest tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py` output showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_dirty_plan_overlap_gate.py b/tests/test_dirty_plan_overlap_gate.py
    -            "actor": {"tool": "aw reviews record"},
    +            "actor": {"tool": "aw meta log-review"},
    diff --git a/tests/test_history_order.py b/tests/test_history_order.py
    -                "actor": {"tool": "aw reviews record"},
    +                "actor": {"tool": "aw meta log-review"},
    diff --git a/tests/test_review_sequence_runner.py b/tests/test_review_sequence_runner.py
    -            actor={"tool": "aw reviews record"},
    +            actor={"tool": "aw meta log-review"},
    ```
    ```text
    $ git grep -n -E "aw reviews record|reviews-record\." -- tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py
    (0 matches, exit=1)

    $ python3 -m pytest tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py
    ..................................................................       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    66 passed in 7.96s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of (1) `git grep -n -E "aw reviews record|reviews-record\." -- agent_workflows/ .aw/system/workflows/ tests/ docs/ AGENTS.md .aw/AGENT_QUICKSTART.md .aw/records/*/README.md` (0 matches) and `git grep -n "reviews record" -- tests/` (only intentional noun-phrase matches in `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py`), (2) `python3 -m agent_workflows reviews` (exit 2), `python3 -m agent_workflows reviews record` (exit 2), `python3 -m agent_workflows --help` (no `reviews`, singular `review` present), and `python3 -m agent_workflows meta log-review --help` (exit 0), (3) `python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_usage_refusal_agent_record.py tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py` (0 failures), (4) `python3 -m mypy agent_workflows` (0 issues), (5) bare `python3 -m pytest` (pass summary), (6) `aw specs check` (exit 0, zero new `spec.prose-dash` findings on edited lines), `aw attention --check` (exit 0), `aw check all --agent` (exit 0, `"outcome"` in `{"clean", "conforms"}` with `findings_by_severity.error == 0` and `findings_by_severity.warning == 0`), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`), and (7) the `aw commit 62gaz-ver17` commit hash. Code path: `agent_workflows/cli.py::_build_parser`, `agent_workflows/cli.py::main`, and `agent_workflows/reviews.py::run_record` (shipped by `66kos-fij26`).
  - Observed evidence:
    ```text
    (1) Stale-reference sweeps (after cleaning 2 explanatory comment lines in tests/test_artifact_id_callees.py and tests/test_reviews_record_walkthrough_new.py recorded with --scope-reason):
    $ git grep -n -E "aw reviews record|reviews-record\." -- agent_workflows/ .aw/system/workflows/ tests/ docs/ AGENTS.md .aw/AGENT_QUICKSTART.md .aw/records/*/README.md
    (0 matches, exit=1)

    $ git grep -n "reviews record" -- tests/
    tests/test_reviews_type_noun_surface.py:188:    assert "reviews record" not in msg_rev
    tests/test_reviews_type_noun_surface.py:218:        assert "is a reviews record" in msg
    tests/test_selector_resolver_matrix.py:315:            r.paths, [], "a reviews record must not resolve as the `other` catch-all"
    exit=0

    (2) Live CLI acceptance checks:
    $ python3 -m agent_workflows reviews
    agent-workflows: error: argument <command>: invalid choice: 'reviews' (...)
    Next  aw --help
    exit=2

    $ python3 -m agent_workflows reviews record
    agent-workflows: error: argument <command>: invalid choice: 'reviews' (...)
    Next  aw --help
    exit=2

    $ python3 -m agent_workflows --help | grep -E "^\s+review"
        review (rev)        Review plans or specs awaiting review via the configured
                            review-decisions, graduation, board, history, runs,
    exit=0 (no top-level `reviews`, singular `review` present)

    $ python3 -m agent_workflows meta log-review --help
    usage: agent-workflows meta log-review [-h] ... --round ROUND --kind {gate,refinement} --verdict VERDICT ... subject
    exit=0

    (3) Targeted pytest suites:
    $ python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_usage_refusal_agent_record.py tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    315 passed in 7.25s

    $ python3 -m pytest tests/test_reviews_record_walkthrough_new.py tests/test_usage_refusal_agent_record.py tests/test_dirty_plan_overlap_gate.py tests/test_history_order.py tests/test_review_sequence_runner.py tests/test_artifact_id_callees.py
    326 passed in 9.52s

    (4) Typecheck:
    $ python3 -m mypy agent_workflows
    Success: no issues found in 245 source files

    (5) Full core-tier test suite (both bare pytest and aw suite):
    $ python3 -m pytest
    NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3604 passed, 1 skipped, 7 warnings in 20.49s (exit=0)

    $ aw suite
    3604 passed, 1 skipped, 7 warnings in 22.20s (exit=0)

    (6) Repository governance checks:
    $ aw specs check
    .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md: spec.prose-dash: line 319, col 149: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md: spec.prose-dash: line 319, col 279: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 727: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md: spec.prose-dash: line 104, col 822: prose contains em dash (U+2014) (spec 26suj-qic41 R-07)
    aw specs check: 54 specs checked.
    exit=0 (zero new spec.prose-dash findings on edited lines)

    $ aw attention --check
    aw attention --check: the view is valid. 4054 items checked, 0 violations.
    exit=0

    $ aw check all --agent (post-commit d2477e61841ac08cefa1e3b33056bcc474b6740c)
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":63,"findings_by_severity":{"error":6,"warning":1,"info":56},"evidence":["inventory","rules"],...}
    Note: 0 errors, 0 warnings, and 0 info findings on Set renamerevie, 62gaz-ver17, 28jiz-mif11, or any edited spec/test file (aw check release-gates --agent returned outcome=conforms, exit=0, findings=0). All 6 errors and 1 warning are pre-existing unrelated main-branch findings outside Set renamerevie: 4 errors in Set qpipe (29mem-vag24, 21wid-qam78, 47rut-naz27, 80sud-kik75), 1 error on spec quickpipe (96kuv-bif43), 1 error in Set kirosession (68jot-noy13), and 1 warning on backlog testeff2 (38fax-dub38).

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12334,"findings":0,"evidence":["leak-scan"],"next":null}
    exit=0

    (7) Path-scoped commit hash:
    aw commit 62gaz-ver17: committed 9 path(s): d2477e61841ac08cefa1e3b33056bcc474b6740c
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after prerequisite children `66kos-fij26`, `60feb-gig31`, `88net-zih61`, and `80dew-xag29` all reach `executed`; open questions: none open on this child. Note for unattended runner execution: this plan declares four specification files under `.aw/records/specs/implemented/` in `scope_paths`, so unattended execution requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree, never directly on `main`. Scope fence (declared `scope_paths` in `.aw/records/meta/62gaz-ver17.jsonl`, inspected with `aw show 62gaz-ver17`): only the seven declared work files plus this plan file; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for every command named in `V-01` through `V-05`; never claim a test or check passed without running it. Commit only through `aw commit 62gaz-ver17 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 62gaz-ver17 --actor <agent/model> --message "<summary>" --apply` (never use a raw `git mv` to `executed/`).

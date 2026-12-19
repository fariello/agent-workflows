---
id: 95wan-xax29
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/95wan-xax29.jsonl; use `aw show 95wan-xax29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth finalize pipeline, publication journal, provenance writer, and multi-backend lifecycle checks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_finalize.py` to execute crash-safe, journaled finalization for spec and research synth runs: run all deterministic checks, write `## Synthesis provenance` and `## Known limitations`, enforce multi-model `to-review` auto-advance rules (never touching `reviews/` or advancing past `to-review`), promote intermediate and final research records via owner verbs, print exact `Next` guidance, and work identically across repository, companion, and home storage backends.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Deterministic finalize checks and crash-safe publication journal

- [ ] E-01 Create `agent_workflows/synth_finalize.py` with hard-block validation, deterministic `R-63` checks, and the idempotent publication journal (`37jip-mej96 R-62`, `37jip-mej96 R-63`, `37jip-mej96 R-63a`).
  1. Verify eligibility before writing anything: allow finalize from `ready-to-finalize`, or from `capped`/`waiting-for-human` when no hard block exists (refusing hard blocks such as `unknown-outcome`, `artifact-modified`, `leak-detected`, `identity-mismatch`, missing working spec, or zero candidates with exit 2 and actionable guidance).
  2. Enforce `R-62` as a hard invariant: never create, edit, or move any file under `reviews/`, never write `- Readiness:`, `- Approval:`, `- Subject-Id:`, or a gate review event, and never call `aw specs set` with `reviewed`, `approved`, `implementing`, or `implemented`.
  3. Run and record every deterministic `R-63` check:
     - for specs: `aw specs check <spec path>` and `production_checks.parse_spec_requirement_ids` requiring at least one `R-` ID;
     - for both spec and research: brief obligation coverage (`R-43 (d)`), placeholder scan (`TODO`, `TBD`, `<fill` -> `placeholder-text`), internal citation-key resolution, `aw sanitize --agent` reporting zero `fail` across published records, and companion JSON schema validation (`companion-invalid`);
     - for research: re-apply `synth_research` evidence checks and confidence caps (`R-114d`..`R-114f`, `R-115`, `R-117a`).
  4. Implement the publication journal (`R-63a`): before the first owner-verb call, write the ordered list of planned owner-verb steps to `<run_dir>/journal.json` (and mirror to `<C>/journal.json`); record completion of each call atomically as it succeeds; write the final `receipt.json` (mirrored to `<C>/receipt.json`) as the final step. On re-entry when a journal exists without a receipt, resume strictly from the first unrecorded call without repeating recorded calls; when a receipt already exists, return the stored receipt idempotently with zero changes.
  - Depends on: none
  - Expected outcome: Finalize validates every deterministic check, enforces hard blocks, never touches `reviews/`, and recovers cleanly from a crash after any individual owner-verb step.
  - Execution state: pending

### Task group 2: Spec multi-model auto-advance, provenance section, and owner-verb history

- [ ] E-02 Implement `R-64` multi-model `to-review` rules, `## Synthesis provenance`, `## Known limitations`, `--keep-draft`, `--accept-limitations`, and `Next` output in `agent_workflows/synth_finalize.py` (`37jip-mej96 R-64`, `37jip-mej96 R-65`, `37jip-mej96 R-67`, `37jip-mej96 R-69`, `37jip-mej96 R-69a`).
  1. Write `## Synthesis provenance` (`R-65`) into the final record containing: run id, setid, matrix id6 (linked, never copied), each candidate id6 with ACE, model token, identity class, isolation label (never writing `independent` without `instruction-only` for an `instruction-only` participant), participation, assurance (`quick|thorough`), and loop outcomes.
  2. Evaluate `R-64` conditions `(a)` through `(f)` for spec runs:
     - `(a)` synthesis over >=2 candidates;
     - `(b)` >=2 distinct requested model IDs among those candidates (excluding incumbents, counting two variants of one model ID as one, excluding `unknown` identity);
     - `(c)` every `R-63` check passes;
     - `(d)` working-document loop outcome is `converged`, or `accepted` with zero open material findings;
     - `(e)` zero open `needs: maintainer` conflicts;
     - `(f)` complete participation (zero dropped participants).
  3. Set `auto_advance` and exit code per `R-64` and `R-69`:
     - `--keep-draft`: leave spec `draft`, `auto_advance: "kept-draft"`, perform all other finalize steps;
     - `(a)-(f)` all hold: move spec to `to-review` via `aw specs set to-review`, `auto_advance: "multi-model"`, `finalized-clean`, exit 0, print `Next  /spec-review <spec-id6>`;
     - `(c)-(f)` hold but `(a)` or `(b)` fails: leave spec `draft`, `auto_advance: "not-multi-model"`, `finalized-clean`, exit 0, print `Next  aw specs set to-review <spec-id6>`;
     - any of `(c)-(f)` fails without `--accept-limitations`: leave spec `draft`, write `## Known limitations`, `auto_advance: "none"`, `finalized-with-limitations`, exit 1, print blocking conditions and `aw synth finalize <run> --accept-limitations ... --by-human`;
     - `--accept-limitations "<text>" --by-human` (refusing without `--by-human` with exit 2): record text via `aw specs note` and in `## Known limitations`; advance to `to-review` with `auto_advance: "limitations"` only when `(a)`, `(b)`, and `(c)` hold (keeping `draft` on one-model or failed-`R-63` runs).
  4. Record every history entry of the final spec strictly through `aw specs note` and `aw specs set --message` (`R-69a`), never writing history text directly into the Markdown file.
  - Depends on: E-01
  - Expected outcome: Spec finalization enforces exact multi-model auto-advance rules, writes complete provenance and limitations sections, records all history via owner verbs, and prints exact next actions.
  - Execution state: pending

### Task group 3: Research record promotion, research finalization, and cleanup

- [ ] E-03 Implement intermediate research promotion (`R-66`), research finalization (`R-116`, `R-117`), live-body flush, and worktree cleanup in `agent_workflows/synth_finalize.py` (`37jip-mej96 R-66`, `37jip-mej96 R-116`, `37jip-mej96 R-117`).
  1. Flush live bodies from `<C>/matrix.md` and `<C>/working.md` into their research records before promotion (`R-97`).
  2. For intermediate research records not rejected or cancelled (`R-66`):
     - spec runs: set outcome `adopted` for candidates that contributed >=1 `adopted`/`adapted` matrix row and for every assessment and matrix, else `informational`, with `consumed-by` naming the final spec `id6`, via `aw research set-outcome`;
     - research runs: keep `consumed-by` empty and set outcome `informational` via `aw research set-outcome`.
     Then promote all non-rejected intermediates (and the brief) to `reference/YYYYMM/` via `aw research promote`, and move rejected/cancelled outputs to `archive/YYYYMM/` with outcome `rejected`.
  3. For research runs (`R-116`, `R-117`): refuse `--accept-limitations` with exit 2 `not-applicable`; promote the final `findings` record to `reference` with outcome `informational` (never writing any spec lifecycle field) and state model diversity; return `finalized-clean` (exit 0) iff all applicable `R-63` checks pass, loop outcome is clean (`converged` or `accepted` with zero open material findings), all questions were investigated (`R-117a`), and zero `needs: maintainer` conflicts are open; otherwise write `## Known limitations` and return `finalized-with-limitations` (exit 1). Print the final research record path in `Next`.
  4. Remove any remaining dispatch worktrees of the run (`R-81`), delete zero records or companion files (`R-68`), and optionally commit via `aw commit --no-plan` when `--commit` is set.
  - Depends on: E-02
  - Expected outcome: Both spec and research runs promote records cleanly with zero `aw research index --check` drift across repository, companion, and home record placements.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_finalize.py`, run full verification, and commit path-scoped (`37jip-mej96 R-62`, `37jip-mej96 R-63`, `37jip-mej96 R-63a`, `37jip-mej96 R-64`, `37jip-mej96 R-65`, `37jip-mej96 R-66`, `37jip-mej96 R-67`, `37jip-mej96 R-69`, `37jip-mej96 R-69a`, `37jip-mej96 R-116`, `37jip-mej96 R-117`).
  1. Create `tests/test_synth_finalize.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `reviews/` tree is untouched, no spec reaches `reviewed`, and no gate review event exists after any run;
     - `TODO` placeholder keeps spec `draft` with exit 1 listing `placeholder-text`; clean 3-model synthesis advances to `to-review` (exit 0, `auto_advance: multi-model`, `Next  /spec-review <id6>`);
     - all five `not-multi-model` cases leave spec `draft` with exit 0, `auto_advance: not-multi-model`, and `Next  aw specs set to-review <id6>`: (i) 1 participant, (ii) 1 survivor of 3, (iii) 2 profiles of 1 model ID with different variants, (iv) 1 participant + hidden incumbent, (v) 2 imported candidates with identity `unknown`;
     - `--accept-limitations "..." --by-human` moves a `capped-open` multi-model spec to `to-review`, records note via `aw specs note` (verifying history events in the metadata log), writes `## Known limitations`, exits 2 without `--by-human`, and keeps a one-model spec `draft`;
     - `--keep-draft` leaves spec `draft` (`auto_advance: kept-draft`) while promoting intermediates to `reference`;
     - spec finalize sets `consumed-by` and moves intermediates to `reference/YYYYMM/` with zero `aw research index --check` drift, while research finalize sets outcome `informational` and empty `consumed-by`;
     - research finalize checks separated facts/inferences/recommendations, contradictions section, zero spec lifecycle fields, `reference` status, `capped-open`/`skipped` -> `## Known limitations` exit 1, and `--accept-limitations` -> exit 2 `not-applicable`;
     - fault injection after EVERY owner-verb call in `journal.json`: re-running `finalize --apply` completes without repeating any recorded call, produces one final record and receipt with no duplicate `id6`, a third `finalize --apply` returns the same receipt idempotently, and `cancel` after receipt exits 2 `already-published`;
     - end-to-end link walker from `## Synthesis provenance` -> matrix `id6` -> source revisions -> companion revision files -> dispatch summaries reaches every retained intermediate record and finds zero dangling references;
     - full lifecycle runs cleanly across `repository`, `companion`, and `home` record placements with durable provenance in the resolved owner root.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 95wan-xax29 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `record_placement.resolve_creation_path` and `project_context.resolve_project_context` abstract `repository`, `companion`, and `home` storage backends transparently for owner verbs.
- Under MS (`45xew-rij49`), `aw specs note` and `aw specs set` append `note` and `transition` events to `.aw/records/meta/<id6>.jsonl` rather than writing `## Workflow history` lines into the spec Markdown body.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` `R-63a` and `AC-92` | Making each owner-verb step in `journal.json` carry a stable step key and idempotency check lets fault-injection tests kill finalize after step `k` and prove step `k+1..end` resume cleanly with zero duplicate records. |
| F-02 | `37jip-mej96` `R-66` | Keeping `consumed-by` empty with `outcome: informational` on research runs avoids the dangling-consumer drift measured in `14tek-feh52` V-21. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_finalize.py` with hard-block validation, `R-63` checks, `R-62` invariants, and crash-safe `journal.json`/`receipt.json`.
2. `E-02`: Add `R-64` multi-model auto-advance evaluation, `## Synthesis provenance`, `## Known limitations`, `--keep-draft`, `--accept-limitations`, and owner-verb spec notes.
3. `E-03`: Add `R-66` intermediate promotion, `R-116`/`R-117` research finalization, live-body flush, and worktree cleanup.
4. `E-04`: Add `tests/test_synth_finalize.py` covering fault injection, traceability walking, and all three storage backends, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Req["finalize --apply"] --> Rcpt{"receipt.json exists?"}
    Rcpt -->|Yes| Replay["Return stored receipt; change nothing"]
    Rcpt -->|No| HB{"Hard block?"}
    HB -->|Yes| Refuse["Exit 2; write nothing"]
    HB -->|No| Checks["Run R-63 checks + companion validation + R-114d"]
    Checks --> Journal["Write or resume journal.json"]
    Journal --> Prom["Flush live bodies; set-outcome + promote intermediates"]
    Prom --> Kind{"Spec or research?"}
    Kind -->|Research| FinRes["Promote findings to reference; clean=0 or limitations=1"]
    Kind -->|Spec| Eval{"R-64 (a)-(f) and flags"}
    Eval -->|"--keep-draft"| DraftK["Stay draft (kept-draft)"]
    Eval -->|"(a)-(f) hold"| ToRev["aw specs set to-review (multi-model); exit 0"]
    Eval -->|"(c)-(f) hold, not (a)&(b)"| Draft1["Stay draft (not-multi-model); exit 0"]
    Eval -->|"Limitation + --accept-limitations --by-human & (a)-(c)"| ToRevLim["aw specs note + to-review (limitations)"]
    Eval -->|"Limitation unresolved"| DraftLim["Stay draft + Known limitations; exit 1"]
    FinRes --> WriteRcpt["Write receipt.json; mirror to companion; remove worktrees"]
    DraftK --> WriteRcpt
    ToRev --> WriteRcpt
    Draft1 --> WriteRcpt
    ToRevLim --> WriteRcpt
    DraftLim --> WriteRcpt
```

## Deferred / out of scope (with reason)

- Wiring `aw synth finalize` onto the CLI and `aw.agent/v1` output envelope is owned by sibling child `12boz-zix68` (Order 12).
  - Carrier: 12boz-zix68

## Scope check

- Over-scope: none. Only `agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_finalize.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_finalize.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` finalization, promotion, provenance, and lifecycle requirements (`R-62` to `R-69a`, `R-116`, `R-117`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_finalize.py` proving: (a) `reviews/` is untouched, no spec reaches `reviewed`, and no gate review event exists (`37jip-mej96 AC-36`); and (b) fault injection after every owner-verb call resumes via `journal.json` with zero repeated calls, zero duplicate `id6`s, idempotent third finalize, and `cancel` after receipt exiting 2 `already-published` (`37jip-mej96 AC-92`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_finalize.py` proving: (a) `TODO` placeholder stays `draft` exit 1 (`placeholder-text`) while clean 3-model synthesis reaches `to-review` exit 0 (`auto_advance: multi-model`) (`37jip-mej96 AC-37`); (b) all five `not-multi-model` cases stay `draft` exit 0 with `Next  aw specs set to-review <id6>` (`37jip-mej96 AC-37b`); (c) `--accept-limitations --by-human` advances `capped-open` multi-model spec to `to-review` with `aw specs note` history events and `## Known limitations`, exits 2 without `--by-human`, and keeps one-model spec `draft` (`37jip-mej96 AC-38`); (d) `--keep-draft` keeps `draft` (`auto_advance: kept-draft`) while promoting intermediates (`37jip-mej96 AC-38b`); (e) `## Synthesis provenance` carries all required fields and `Next  /spec-review <id6>` prints strictly for `to-review` (`37jip-mej96 AC-69`); and (f) traceability link walker from `## Synthesis provenance` reaches every retained intermediate record, revision file, and dispatch summary with zero dangling links (`37jip-mej96 AC-58`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_finalize.py` proving: (a) spec finalize sets `consumed-by` and moves intermediates to `reference/YYYYMM/` with zero `aw research index --check` drift, while research finalize uses `informational` and empty `consumed-by` (`37jip-mej96 AC-39`); (b) final research record has contradictions section, separated facts/inferences/recommendations, zero spec lifecycle fields, and `reference` status (`37jip-mej96 AC-56`), while `capped-open`/`skipped` exits 1 with `## Known limitations` and `--accept-limitations` exits 2 `not-applicable` (`37jip-mej96 AC-56b`); and (c) full finalize lifecycle runs cleanly across `repository`, `companion`, and `home` storage backends (`37jip-mej96 AC-105`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_finalize.py`, `python3 -m mypy agent_workflows/synth_finalize.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 95wan-xax29`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `32wis-suh39` and `18piz-mus56` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 95wan-xax29`): `agent_workflows/synth_finalize.py`, `tests/test_synth_finalize.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 95wan-xax29 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 95wan-xax29 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

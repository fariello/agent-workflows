---
id: 95wan-xax29
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/95wan-xax29.jsonl; use `aw show 95wan-xax29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth finalize pipeline, publication journal, provenance writer, and multi-backend lifecycle checks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_finalize.py` to execute crash-safe, journaled finalization for spec and research `aw synth` runs under approved specification `37jip-mej96`: enforce preview-by-default and per-run locking, run all deterministic checks, write `## Synthesis provenance` and `## Known limitations`, enforce multi-model `to-review` auto-advance rules (never touching `reviews/` or advancing past `to-review`), promote intermediate and final research records via owner verbs, print exact `Next` guidance, and operate identically across repository, companion, and home storage backends.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Deterministic finalize checks and crash-safe publication journal

- [x] E-01 Create `agent_workflows/synth_finalize.py` with preview-by-default, per-run locking, hard-block validation, deterministic `R-63` checks, and the idempotent publication journal (`37jip-mej96 R-62`, `37jip-mej96 R-63`, `37jip-mej96 R-63a`, `37jip-mej96 R-85`, `37jip-mej96 R-88`, `37jip-mej96 R-114d`, `37jip-mej96 R-114e`, `37jip-mej96 R-114f`, `37jip-mej96 R-115`, `37jip-mej96 R-117a`).
  1. Enforce per-run locking (`agent_workflows/synth_state.py::acquire_run_lock`, exiting 2 `run-locked` on a live run and releasing in `finally`) and receipt-first idempotency (`R-63a`): check both `<run_dir>/receipt.json` and `<C>/receipt.json` (resolving `<C>` dynamically from the brief's current on-disk path via `agent_workflows/research_contract.py::companion_dir_for`), returning the stored receipt idempotently with zero changes when present. Enforce Section 3.6 preview-by-default (`apply: bool = False`): without `--apply`, run eligibility, hard-block, `R-63`, and `R-64`/`R-117` checks and return the planned journal steps and verdict without mutating any file or metadata log.
  2. Verify state eligibility and hard blocks before writing anything (`37jip-mej96` Section 3.6 and Section 6.4): allow finalize strictly from `ready-to-finalize`, or from `capped` or `waiting-for-human` when no hard block exists (exiting 2 on wrong states such as `prepared`, `running`, `interrupted`, `failed`, `cancelled`, `superseded`). Refuse every hard block from `agent_workflows/synth_engine.py::WAITING_REASONS` and Section 6.4 (`unknown-outcome`, `artifact-modified`, `leak-detected`, `identity-mismatch`, `stage-failed` with no earlier working-document revision, `context-overflow` with no working document, zero surviving candidates, or a spec run with no working spec yet) with exit 2 and actionable guidance (specifically naming `resume --continue-reduced` when one candidate exists or `--from-run --reuse refine` when no working spec exists).
  3. Enforce `R-62` as a hard invariant: never create, edit, or move any file under `reviews/`, never write `- Readiness:`, `- Approval:`, `- Subject-Id:`, or a gate review event, and never call `agent_workflows/specs.py::run_set` with `reviewed`, `approved`, `implementing`, or `implemented`.
  4. Run and record every deterministic `R-63` check against the prepared final body (after staging `## Synthesis provenance` / `## Known limitations` and flushing live companion bodies, before any `to-review` transition):
     - for specs: `agent_workflows/specs.py::run_check` (`aw specs check <spec path>`) and `agent_workflows/production_checks.py::parse_spec_requirement_ids` requiring at least one `R-` ID;
     - for both spec and research: brief obligation coverage (`R-43 (d)`), placeholder scan (`TODO`, `TBD`, `<fill` -> `placeholder-text`), internal citation-key resolution, leak scan via `agent_workflows/leak_sanitizer.py::scan_text` (`build_ruleset(repo_root, include_warn=False)`) reporting zero `fail` across all published records and the final working document, and companion JavaScript Object Notation (JSON) schema validation via `agent_workflows/synth_outcome.py::validate_companion_files` (`companion-invalid`);
     - for research: re-apply `agent_workflows/synth_research.py` evidence checks and confidence caps (`R-114d` through `R-114f`, `R-115`, `R-117a`) with zero extra dispatches.
  5. Implement the crash-safe publication journal (`R-63a`): before the first owner-verb call, write the ordered list of planned steps (each with a stable `step_key`, including live-body flush, final-document section updates, intermediate `set-outcome` and `promote` calls, brief promotion, working-document transition/promotion, and worktree cleanup) atomically (`tempfile.mkstemp`, `flush`, `os.fsync`, `os.replace`) to `<run_dir>/journal.json` and mirrored `<C>/journal.json`. Record each step's completion atomically as it succeeds. Because promoting the brief via `agent_workflows/research_archive.py::apply_moves` moves `<C>` into `reference/YYYYMM/<brief-stem>.data/`, re-resolve `<C>` dynamically from the brief's current path after brief promotion and on every journal re-entry so `journal.json`, `receipt.json`, and the terminal `events.jsonl` event mirror into the post-move companion directory without re-creating a stale pre-move `<C>` directory. Write `<run_dir>/receipt.json` (mirrored to `<C>/receipt.json`) as the final step; on re-entry when `journal.json` exists without `receipt.json`, resume strictly from the first unrecorded `step_key` without repeating recorded calls.
  - Depends on: none
  - Expected outcome: Finalize enforces locking and preview-by-default, validates every hard block and deterministic `R-63` check, never touches `reviews/`, tracks `<C>` cleanly across brief promotion, and recovers cleanly from a crash after any individual owner-verb step.
  - Execution state: performed

### Task group 2: Spec multi-model auto-advance, provenance section, and owner-verb history

- [x] E-02 Implement `R-64` multi-model `to-review` rules, `## Synthesis provenance`, `## Known limitations`, `--keep-draft`, `--accept-limitations`, and `Next` output in `agent_workflows/synth_finalize.py` (`37jip-mej96 R-29a`, `37jip-mej96 R-36`, `37jip-mej96 R-46`, `37jip-mej96 R-49`, `37jip-mej96 R-64`, `37jip-mej96 R-65`, `37jip-mej96 R-67`, `37jip-mej96 R-69`, `37jip-mej96 R-69a`, `37jip-mej96 R-96`, `37jip-mej96 R-103`).
  1. Write `## Synthesis provenance` (`R-65`, `R-29a`, `R-36`) into the final record (spec or research) containing: run id, setid, matrix `id6` (linked, never copied; or `none` when synthesis was skipped), each candidate `id6` with its Agent Coding Environment (ACE), model token, identity class, isolation label formatted via `agent_workflows/synth_dispatch.py::format_independence_label` (never writing `independent` without `instruction-only` for an `instruction-only` participant), `participation`, `model-diversity`, assurance (`quick|thorough`), loop outcomes, any `fixes-unverified` finding IDs from `capped-unverified` loops (`R-36`), and companion revision/dispatch summary references supporting end-to-end `AC-58` traceability walking.
  2. Evaluate `R-64` conditions `(a)` through `(f)` for spec runs:
     - `(a)` synthesis over at least two candidates;
     - `(b)` at least two distinct requested model IDs among those candidates (excluding incumbents, counting two profiles/variants of one model ID as one, excluding imported candidates with identity `unknown`, and counting imported candidates only when `@<ace>/<token>` identity was supplied per `R-06a`);
     - `(c)` every `R-63` check passes;
     - `(d)` working-document loop outcome is `converged`, or `accepted` with zero open material findings (every other outcome, including `skipped`, `capped-unverified`, `capped-open`, `oscillating`, `failed`, and `accepted` with open material findings, fails `(d)`);
     - `(e)` zero open `needs: maintainer` conflicts (`R-46`);
     - `(f)` complete participation with zero dropped participants (`R-49`, never cleared by `--allow-reduced` or `--continue-reduced`).
  3. Set `auto_advance`, terminal state, exit code, `next`, and `next_actions` per `R-64`, `R-67`, `R-69`, and `R-103`:
     - `--keep-draft`: leave spec `draft`, `auto_advance: "kept-draft"`, perform all other finalize steps (returning `finalized-clean` exit 0 if `(c)` through `(f)` hold, or writing `## Known limitations` and returning `finalized-with-limitations` exit 1 if any fails without `--accept-limitations`);
     - `(a)` through `(f)` all hold: move spec to `to-review` via `agent_workflows/specs.py::run_set`, `auto_advance: "multi-model"`, `finalized-clean`, exit 0, print `Next  /spec-review <spec-id6>`;
     - `(c)` through `(f)` hold while `(a)` or `(b)` fails: leave spec `draft`, `auto_advance: "not-multi-model"`, `finalized-clean`, exit 0, print `Next  aw specs set to-review <spec-id6>`;
     - any of `(c)` through `(f)` fails without `--accept-limitations`: leave spec `draft`, write `## Known limitations` listing every blocking condition and every open material finding (including on `accepted` loops per `R-96`), `auto_advance: "none"`, `finalized-with-limitations`, exit 1, print blocking conditions and `aw synth finalize <run> --accept-limitations ... --by-human`;
     - `--accept-limitations "<text>" --by-human` (exiting 2 if `--by-human` is missing or `<text>` is empty): record `<text>` via `agent_workflows/specs.py::run_note` and in `## Known limitations`; advance to `to-review` with `auto_advance: "limitations"` and `Next  /spec-review <spec-id6>` (exit 0) strictly when `(a)`, `(b)`, and `(c)` hold (leaving a failed-`R-63` run `draft` with `auto_advance: "none"` and exit 1, and leaving a one-model run `draft` even when `(c)` holds).
  4. Record every history entry of the final spec strictly through `agent_workflows/specs.py::run_note` and `agent_workflows/specs.py::run_set` (`R-69a`), never writing `## Workflow history` lines directly into the Markdown file.
  - Depends on: E-01
  - Expected outcome: Spec finalization enforces exact multi-model auto-advance rules, writes complete provenance and limitations sections, records all history via Metadata Store (MS) owner verbs, and prints exact next actions.
  - Execution state: performed

### Task group 3: Research record promotion, research finalization, and cleanup

- [x] E-03 Implement live-body flush, intermediate research promotion (`R-66`), research finalization (`R-116`, `R-117`, `R-118`), worktree cleanup, and optional `--commit` in `agent_workflows/synth_finalize.py` (`37jip-mej96 R-66`, `37jip-mej96 R-68`, `37jip-mej96 R-81`, `37jip-mej96 R-88`, `37jip-mej96 R-97`, `37jip-mej96 R-103`, `37jip-mej96 R-116`, `37jip-mej96 R-117`, `37jip-mej96 R-117a`, `37jip-mej96 R-118`).
  1. Before promoting any research record, flush live bodies from `<C>/matrix.md` and `<C>/working.md` into their research records (`R-97`), preserving the two-key YAML front-matter mirror via `agent_workflows/artifact_meta.py::apply_in_file_mirror` and scanning with `agent_workflows/leak_sanitizer.py::scan_text`. For research runs, write `## Synthesis provenance` (including `model-diversity` and isolation labels), `R-114f` capped claims under `## Contradictions and open evidence`, and `## Known limitations` (when applicable) into the working `findings` record before final `R-63`/`R-115` checks and promotion.
  2. For intermediate research records not rejected or cancelled (`R-66`):
     - spec runs: set outcome `adopted` for candidates that contributed at least one `adopted` or `adapted` matrix row and for every assessment and matrix, else `informational`, with `consumed-by` naming the final spec `id6`, via `agent_workflows/research_cmd.py::run_set_outcome`;
     - research runs: keep `consumed-by` empty (`[]`) and set outcome `informational` via `research_cmd.run_set_outcome`.
     Then promote all non-rejected intermediates and the brief `research-prompt` (which moves `<C>` into `reference/YYYYMM/<brief-stem>.data/`) to `reference/YYYYMM/` via `agent_workflows/research_archive.py::plan_transition` and `apply_moves`, and archive any unarchived rejected or cancelled outputs to `archive/YYYYMM/` with outcome `rejected`.
  3. For research runs (`R-116`, `R-117`, `R-117a`, `R-118`): refuse `--accept-limitations` with exit 2 `not-applicable` before mutating anything; promote the final `findings` record to `reference/YYYYMM/` with outcome `informational` (never writing any spec lifecycle field); return `finalized-clean` (exit 0) if and only if all applicable `R-63` checks pass, `R-115` report structure passes, the working-document loop outcome is `converged` or `accepted` with zero open material findings, every frozen brief question was investigated (`R-117a`, accepting evidence-backed "cannot be decided" answers with at least one `verified` supporting source), and zero `needs: maintainer` conflicts are open; otherwise publish with `## Known limitations` and return `finalized-with-limitations` (exit 1). Print the final promoted research record path in `Next`.
  4. Remove any remaining dispatch worktrees of the run via `agent_workflows/synth_dispatch.py::cleanup_run_worktrees` (`R-81`), delete zero records, revisions, or brief companion files (`R-68`), redact machine-readable finalize output through `agent_workflows/project_context.py::redact_public_context` (`R-88`), and when `--commit` is set (default off) commit strictly the finalize-touched tracked paths (final record, moved/promoted research records and moved brief companion `<C>`, and their metadata logs, never gitignored `<run_dir>` or unrelated edits) via `agent_workflows/work_cmd.py::run_commit` (`no_plan=True`).
  - Depends on: E-02
  - Expected outcome: Both spec and research runs flush companion bodies, promote records cleanly with zero `aw research index --check` drift across repository, companion, and home record placements, and leave no stale worktrees or unredacted leaks.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_finalize.py`, run full verification, and commit path-scoped (`37jip-mej96 R-29a`, `37jip-mej96 R-36`, `37jip-mej96 R-46`, `37jip-mej96 R-49`, `37jip-mej96 R-62`, `37jip-mej96 R-63`, `37jip-mej96 R-63a`, `37jip-mej96 R-64`, `37jip-mej96 R-65`, `37jip-mej96 R-66`, `37jip-mej96 R-67`, `37jip-mej96 R-68`, `37jip-mej96 R-69`, `37jip-mej96 R-69a`, `37jip-mej96 R-81`, `37jip-mej96 R-85`, `37jip-mej96 R-88`, `37jip-mej96 R-96`, `37jip-mej96 R-97`, `37jip-mej96 R-103`, `37jip-mej96 R-114d`, `37jip-mej96 R-114e`, `37jip-mej96 R-114f`, `37jip-mej96 R-115`, `37jip-mej96 R-116`, `37jip-mej96 R-117`, `37jip-mej96 R-117a`, `37jip-mej96 R-118`).
  1. Create `tests/test_synth_finalize.py` (marked `pytestmark = pytest.mark.core`) proving:
     - preview (`apply=False`) writes nothing; wrong state, `run-locked`, and hard blocks (including `capped` with no working spec naming `resume --continue-reduced` / `--from-run --reuse refine`) exit 2 without mutating records;
     - `reviews/` tree is untouched, no spec reaches `reviewed`, and no gate review event exists after any run;
     - `TODO` placeholder keeps spec `draft` with exit 1 listing `placeholder-text` (and stays `draft` even under `--accept-limitations --by-human`); clean 3-model synthesis advances to `to-review` (exit 0, `auto_advance: multi-model`, `Next  /spec-review <id6>`);
     - all five `not-multi-model` cases leave spec `draft` with exit 0, `auto_advance: not-multi-model`, and `Next  aw specs set to-review <id6>`: (i) 1 participant, (ii) 1 survivor of 3, (iii) 2 profiles of 1 model ID with different variants, (iv) 1 participant + hidden incumbent, (v) 2 imported candidates with identity `unknown`;
     - soft limitations (`capped-open`, `capped-unverified` emitting `fixes-unverified` in `## Synthesis provenance`, `accepted` with open material findings, open `needs: maintainer` conflict, and reduced participation `2 of 3`) exit 1 with `## Known limitations`; `--accept-limitations "..." --by-human` moves a `capped-open` multi-model spec to `to-review`, records the note via `aw specs note` (verifying history events in `.aw/records/meta/<id6>.jsonl`), writes `## Known limitations`, exits 2 without `--by-human`, and keeps a one-model spec `draft`;
     - `--keep-draft` leaves spec `draft` (`auto_advance: kept-draft`) while promoting intermediates to `reference`;
     - spec finalize flushes `<C>/matrix.md`, sets `consumed-by`, moves intermediates and brief (with `<C>`) to `reference/YYYYMM/` with zero `aw research index --check` drift, moves `aw attention` for the brief from `active` to `done` (`AC-51c`), removes dispatch worktrees, and writes `## Synthesis provenance` with honest `isolation: enforced` and `isolation: instruction-only` labels (`AC-96`, never unqualified `independent` for `instruction-only`);
     - research finalize flushes `<C>/working.md` into `.findings.md` (`AC-56d`), sets outcome `informational` and empty `consumed-by`, verifies separated facts/inferences/recommendations, contradictions section, zero spec lifecycle fields, and `reference` status, returns `finalized-clean` (exit 0) for a verified evidence-backed "cannot be decided" answer and `finalized-with-limitations` (exit 1) for an uninvestigated question (`AC-94`) or `capped-open`/`skipped` loop, and refuses `--accept-limitations` with exit 2 `not-applicable`;
     - fault injection after EVERY owner-verb step in `journal.json` (specifically including after brief promotion moves `<C>` into `reference/YYYYMM/<brief-stem>.data/`): re-running `finalize --apply` resolves the moved `<C>` cleanly, completes without repeating any recorded call, leaves zero stale pre-move companion directory, produces one final record and receipt with no duplicate `id6`, a third `finalize --apply` returns the same receipt idempotently, and `cancel` after receipt exits 2 `already-published`;
     - end-to-end link walker from `## Synthesis provenance` -> promoted matrix `id6` -> source revisions -> moved companion revision files -> dispatch summaries reaches every retained intermediate record and finds zero dangling references (`AC-58`);
     - full lifecycle runs cleanly across `repository`, `companion`, and `home` record placements with durable provenance in the resolved owner root (`AC-105`).
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 95wan-xax29 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/record_placement.py::resolve_creation_path` and `agent_workflows/project_context.py::resolve_project_context` abstract `repository`, `companion`, and `home` storage backends transparently for owner verbs.
- Under MS (`45xew-rij49`), `agent_workflows/specs.py::run_note` and `agent_workflows/specs.py::run_set` append `note` and `transition` events to `.aw/records/meta/<id6>.jsonl` rather than writing `## Workflow history` lines into the spec Markdown body.
- `agent_workflows/research_archive.py::apply_moves` automatically moves a record's `.data/` companion directory (`agent_workflows/research_contract.py::companion_dir_for`) alongside the promoted Markdown file into `reference/YYYYMM/`, so finalize must re-resolve `<C>` dynamically after brief promotion and on crash re-entry.
- `agent_workflows/work_cmd.py::run_commit` (`no_plan=True`) provides path-scoped commits for `--commit` without staging gitignored run directories or unrelated edits.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` `R-63a`, `AC-92`, and `agent_workflows/research_archive.py::apply_moves` | Making each owner-verb step in `journal.json` carry a stable `step_key` and dynamically re-resolving `<C>` via `research_contract.companion_dir_for` across brief promotion lets fault-injection tests kill finalize after step `k` (including right after brief promotion moves `<C>`) and resume steps `k+1..end` with zero duplicate records or orphaned companion directories. |
| F-02 | `37jip-mej96` `R-66` | Keeping `consumed-by` empty with `outcome: informational` on research runs avoids the dangling-consumer drift measured in `14tek-feh52` V-21. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_finalize.py` with locking, preview-by-default, hard-block validation, `R-63` checks, `R-62` invariants, and crash-safe dynamic-`<C>` `journal.json`/`receipt.json`.
2. `E-02`: Add `R-64` multi-model auto-advance evaluation, `## Synthesis provenance` (with `R-29a` isolation labels and `R-36` `fixes-unverified`), `## Known limitations`, `--keep-draft`, `--accept-limitations`, and MS owner-verb spec notes.
3. `E-03`: Add `R-97` live-body flush, `R-66` intermediate/brief promotion, `R-116`/`R-117`/`R-117a` research finalization, worktree cleanup, redaction, and path-scoped `--commit`.
4. `E-04`: Add `tests/test_synth_finalize.py` covering preview, hard blocks, fault injection across brief-companion move, `AC-51c`/`AC-58`/`AC-94`/`AC-96`, and all three storage backends, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Req["finalize"] --> Rcpt{"receipt.json exists?"}
    Rcpt -->|Yes| Replay["Return stored receipt; change nothing"]
    Rcpt -->|No| HB{"Eligible state & no hard block?"}
    HB -->|No| Refuse["Exit 2; write nothing"]
    HB -->|Yes| Checks["Run R-63 checks + companion validation + R-114d..f"]
    Checks --> Apply{"--apply?"}
    Apply -->|No| Prev["Return preview; write nothing"]
    Apply -->|Yes| Journal["Write or resume journal.json (dynamic <C>)"]
    Journal --> Prom["Flush live bodies; set-outcome + promote intermediates & brief"]
    Prom --> Kind{"Spec or research?"}
    Kind -->|Research| FinRes["Promote findings to reference; clean=0 or limitations=1"]
    Kind -->|Spec| Eval{"R-64 (a)-(f) and flags"}
    Eval -->|"--keep-draft"| DraftK["Stay draft (kept-draft)"]
    Eval -->|"(a)-(f) hold"| ToRev["aw specs set to-review (multi-model); exit 0"]
    Eval -->|"(c)-(f) hold, not (a)&(b)"| Draft1["Stay draft (not-multi-model); exit 0"]
    Eval -->|"Limitation + --accept-limitations --by-human & (a)-(c)"| ToRevLim["aw specs note + to-review (limitations); exit 0"]
    Eval -->|"R-63 failed or unresolved limitation"| DraftLim["Stay draft + Known limitations; exit 1"]
    FinRes --> WriteRcpt["Write receipt.json; mirror to moved <C>; remove worktrees"]
    DraftK --> WriteRcpt
    ToRev --> WriteRcpt
    Draft1 --> WriteRcpt
    ToRevLim --> WriteRcpt
    DraftLim --> WriteRcpt
```

## Deferred / out of scope (with reason)

- Wiring `aw synth finalize` onto the Command-Line Interface (CLI) and `aw.agent/v1` output envelope is owned by sibling child `12boz-zix68` (Order 12).
  - Carrier: 12boz-zix68

## Scope check

- Over-scope: none. Only `agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_finalize.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_finalize.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` finalization, promotion, provenance, and lifecycle requirements (`R-29a` provenance isolation limb, `R-36` `fixes-unverified` provenance limb, `R-46` open-conflict finalize limb, `R-49` reduced-participation finalize limb, `R-62` to `R-69a`, `R-81` finalize cleanup, `R-85` finalize lock, `R-88` finalize leak scan and redaction, `R-96` accepted-open-findings finalize limb, `R-97` live-body flush, `R-103` `next`/`next_actions`, `R-114d` to `R-114f` finalize re-application, `R-115` final report check, `R-116`, `R-117`, `R-117a` finalize exit codes, `R-118` `findings` promotion).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_finalize.py` proving: (a) preview (`apply=False`) writes nothing, and wrong state, `run-locked`, and hard blocks (including `capped` with no working spec naming `resume --continue-reduced` / `--from-run --reuse refine`) exit 2 without writing; (b) `reviews/` is untouched, no spec reaches `reviewed`, and no gate review event exists (`37jip-mej96 AC-36`); and (c) fault injection after every owner-verb step (including right after brief promotion moves `<C>` into `reference/YYYYMM/<brief-stem>.data/`) resumes via `journal.json` with zero repeated calls, zero duplicate `id6`s, zero orphaned pre-move companion directories, idempotent third finalize, and `cancel` after receipt exiting 2 `already-published` (`37jip-mej96 AC-92`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_finalize.py
    PASSED tests/test_synth_finalize.py::test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks
    PASSED tests/test_synth_finalize.py::test_r63_deterministic_checks_citations_leaks_requirements_coverage_and_companion
    PASSED tests/test_synth_finalize.py::test_r63_citation_keys_and_r64_decision_matrix_fast
    PASSED tests/test_synth_finalize.py::test_r62_never_touches_reviews_or_advances_past_to_review
    PASSED tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]
    PASSED tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[1]
    PASSED tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[2]
    PASSED tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt[3]
    18 passed in 17.45s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_finalize.py` proving: (a) `TODO` placeholder stays `draft` exit 1 (`placeholder-text`) even under `--accept-limitations --by-human`, while clean 3-model synthesis reaches `to-review` exit 0 (`auto_advance: multi-model`) (`37jip-mej96 AC-37`); (b) all five `not-multi-model` cases stay `draft` exit 0 with `Next  aw specs set to-review <id6>` (`37jip-mej96 AC-37b`); (c) soft limitations (`capped-open`, `capped-unverified` with `fixes-unverified` in provenance, `accepted` with open material findings `37jip-mej96 AC-24b`, open `needs: maintainer` conflict `37jip-mej96 AC-30`, reduced participation `37jip-mej96 AC-32`) exit 1 with `## Known limitations`, while `--accept-limitations --by-human` advances a `capped-open` multi-model spec to `to-review` with `aw specs note` history events and `## Known limitations`, exits 2 without `--by-human`, and keeps a one-model spec `draft` (`37jip-mej96 AC-38`); (d) `--keep-draft` keeps `draft` (`auto_advance: kept-draft`) while promoting intermediates (`37jip-mej96 AC-38b`); (e) `## Synthesis provenance` carries all required fields including honest `isolation: enforced` / `isolation: instruction-only` labels (`37jip-mej96 AC-96`) and `Next  /spec-review <id6>` prints strictly for `to-review` (`37jip-mej96 AC-69`); and (f) traceability link walker from `## Synthesis provenance` reaches every retained intermediate record, moved companion revision file, and dispatch summary with zero dangling links (`37jip-mej96 AC-58`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_finalize.py
    PASSED tests/test_synth_finalize.py::test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances
    PASSED tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0
    PASSED tests/test_synth_finalize.py::test_soft_limitations_and_accept_limitations_rules
    PASSED tests/test_synth_finalize.py::test_keep_draft_preserves_draft_while_promoting_intermediates
    PASSED tests/test_synth_finalize.py::test_end_to_end_traceability_link_walker_ac58
    18 passed in 17.45s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_finalize.py` proving: (a) spec finalize flushes `<C>/matrix.md`, sets `consumed-by`, moves intermediates and brief (with `<C>`) to `reference/YYYYMM/` with zero `aw research index --check` drift, moves `aw attention` for the brief from `active` to `done` (`37jip-mej96 AC-51c`), and removes dispatch worktrees (`37jip-mej96 AC-44c`), while research finalize uses `informational` and empty `consumed-by` (`37jip-mej96 AC-39`); (b) research finalize flushes `<C>/working.md` into `.findings.md` (`37jip-mej96 AC-56d`), checks separated facts/inferences/recommendations, contradictions section, zero spec lifecycle fields, and `reference` status (`37jip-mej96 AC-56`), returns `finalized-clean` (exit 0) for a verified evidence-backed inconclusive answer and `finalized-with-limitations` (exit 1) for an uninvestigated question (`37jip-mej96 AC-94`) or `capped-open`/`skipped` loop, and refuses `--accept-limitations` with exit 2 `not-applicable` (`37jip-mej96 AC-56b`); and (c) full finalize lifecycle runs cleanly across `repository`, `companion`, and `home` storage backends (`37jip-mej96 AC-105`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_finalize.py
    PASSED tests/test_synth_finalize.py::test_spec_finalize_flushes_matrix_promotes_attention_worktrees_and_commit
    PASSED tests/test_synth_finalize.py::test_research_finalize_flush_caps_structure_completeness_and_refusals
    PASSED tests/test_synth_finalize.py::test_multi_backend_repository_companion_and_home_ac105[repository]
    PASSED tests/test_synth_finalize.py::test_multi_backend_repository_companion_and_home_ac105[companion]
    PASSED tests/test_synth_finalize.py::test_multi_backend_repository_companion_and_home_ac105[home]
    18 passed in 17.45s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_finalize.py`, `python3 -m mypy agent_workflows/synth_finalize.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 95wan-xax29`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_finalize.py
    18 passed in 14.90s

    $ python3 -m mypy agent_workflows/synth_finalize.py
    Success: no issues found in 1 source file

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3995 passed, 1 skipped, 7 warnings in 29.51s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12559,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff --cached --name-only (pre-commit verification before path-scoped aw commit 95wan-xax29)
    (clean index before aw commit; path-scoped paths committed via aw commit 95wan-xax29:
      agent_workflows/synth_finalize.py
      tests/test_synth_finalize.py
      .aw/records/plans/pending/20261219-awsynth-11-95wan-xax29-add-aw-synth-finalize-pipeline-publication-journal-provenanc.ipd.md)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `32wis-suh39` and `18piz-mus56` (which bring in transitive prerequisites `58xac-woj13`, `67ras-gic15`, `28quq-num96`, `38cay-zon70`, `80kev-sec91`, `99bog-fut54`, `32fir-xak20`, and `46cap-zar80`) reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 95wan-xax29`): `agent_workflows/synth_finalize.py`, `tests/test_synth_finalize.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 95wan-xax29 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 95wan-xax29 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

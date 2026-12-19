---
id: 18piz-mus56
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/18piz-mus56.jsonl; use `aw show 18piz-mus56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth run engine, stage gates, resume, cancel, reject, accept, import, and prune workflows

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_engine.py` to wire together configuration, freezing, dispatch execution, refinement loops, synthesis, and research evidence into the complete foreground stage machine: preview vs `--apply` execution to stopping states, `--from-spec` incumbent handling, working-spec creation and single-survivor fallback, reduced participation, `--gates each` pauses, `import` (whole candidates and `--returns`), `resume`, `accept`, `reject`, `decide`, `cancel`, `status`, `findings`, `list`, and `prune`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Preview, foreground stage machine, `--from-spec`, and working-spec creation

- [ ] E-01 Create `agent_workflows/synth_engine.py` with preview rendering, foreground stage execution, `--from-spec` incumbent rules, working-spec creation, and reduced-participation handling (`37jip-mej96 R-02`, `37jip-mej96 R-03`, `37jip-mej96 R-05`, `37jip-mej96 R-49`, `37jip-mej96 R-60`, `37jip-mej96 R-61`).
  1. Implement `run_preview` (`R-02`): run all validation checks (`R-10` to `R-19`, `R-38a`, `R-93`, `R-95`, `R-122`), print participants, launches, capability verdicts, isolation labels, stage profile, caps, worst-case arithmetic, providers, planned records with NN range, and `--gates each` checkpoints, write nothing, and return `outcome: "preview"` (exit 0).
  2. Implement `run_start` (`R-03`): freeze the run before the first dispatch, execute stages (`generate`, `assemble`, `integrate-review`, `refine`, `synthesize`, `decision-wait`, `synth-refine`, `verify`, plus research citation checks) until the run reaches a stopping state (`prepared`, `waiting-for-human`, `capped`, `interrupted`, `ready-to-finalize`, `failed`, `cancelled`, `superseded`, or finalized under `--finalize`), release the run lock, and exit. Never wait in-process for human input. With `--commit`, commit published records after each stage via `aw commit --no-plan`.
  3. Implement `--from-spec <selector>` (`R-05`): resolve exactly one incumbent spec without modifying it; under `--incumbent hidden` (default) withhold it from generators and pass it to the synthesizer labelled `incumbent`; under `--incumbent visible` include it in generator packets and record `independence: incumbent-visible`; record `from_spec` lineage on the working spec via `aw specs set --from-spec`.
  4. Implement working-spec creation (`R-60`, `R-61`): create the working spec in `specs/draft/` via `aw specs new --title ... --slug ... --date <Set-YYYY-MM-DD> --apply` and `aw group specs <id6> --set <setid> --order <NN> --rename --apply` (at synthesize when synthesis runs, at generate when `N == 1` without incumbent, or from the single survivor's last revision before `synth-refine` after `resume --continue-reduced` when `N >= 2` drops to 1 survivor, recording `participation: 1 of N`).
  5. Implement reduced participation (`R-49`): when any participant fails generation after retries (including any split unit), stop in `waiting-for-human` with `reduced-participation` unless `--allow-reduced` is active; when zero candidates survive, always stop with `reduced-participation` even under `--allow-reduced`, and make `resume --continue-reduced` exit 2 `no-candidates-available`. Record `participation: k of N` and never treat `--allow-reduced` or `--continue-reduced` as clearing the `R-64` soft limitation.
  - Depends on: none
  - Expected outcome: `synth_engine.py` previews cleanly without side effects, executes spec and research stage graphs to stopping states, handles hidden/visible incumbents, creates working specs through owner verbs, and enforces reduced-participation stops.
  - Execution state: pending

### Task group 2: Stage gates, `accept`, `reject`, `decide`, and `artifact-modified`

- [ ] E-02 Implement `--gates each`, `accept`, `reject`, `decide`, and hand-edit `artifact-modified` recovery in `agent_workflows/synth_engine.py` (`37jip-mej96 R-44`, `37jip-mej96 R-76`, `37jip-mej96 R-87`, `37jip-mej96 R-96`, `37jip-mej96 R-98`, `37jip-mej96 R-120`).
  1. Implement `--gates each` (`R-120`): pause in `waiting-for-human` with reason `stage-gate` after each candidate's final check (before `synthesize`) and after `verify` (or `synth-refine` when `verify` does not run, before `ready-to-finalize`); require `aw synth accept <run> <doc-id6> --by-human --message <text>` for every gated document before `resume` continues (exiting 2 `stage-gate-pending` otherwise) without clearing loop outcomes or soft limitations.
  2. Implement `run_accept` (`R-87`, `R-96`): end open, capped, or oscillating loops as `accepted` (requiring `--by-human` and `--message` when open material findings exist, `capped-unverified`, `oscillating`, or `stage-gate`, recording open finding IDs and calling `aw specs note` on working specs); with `--edit --by-human` at `artifact-modified`, adopt a human-edited published record as a new revision with actor `human` and mark downstream stages `stale` (exiting 2 `accept-edit-required` if `--edit` is omitted at `artifact-modified`).
  3. Implement `run_reject` (`R-44`, `R-76`, `R-98`): archive a rejected candidate or matrix with outcome `rejected` and requeue regeneration into a new record (`new id6`, next `NN`, `supersedes` relation, at most 1 candidate regeneration per participant); before `synth-refine` starts, allow rejecting the working document at most twice per run (revising the working record in place and publishing a new matrix; third rejection stops in `waiting-for-human` with `stage-rejected-cap`); after `synth-refine` starts, exit 2 `use-from-run` naming `--from-run <run> --reuse refine`; after `synthesize` starts, refuse candidate rejection with exit 2 `candidate-already-synthesized` naming `--from-run <run> --reuse generate` and `--reuse none`.
  4. Implement `run_decide`: `--choose <option>|recommendation --message --by-human` resolves an open conflict (`X-<n>`), updates the matrix row, and records `aw specs note` on a working spec; `--recover-result <file>` and `--abandon-attempt --reason --by-human` resolve `unknown-outcome` dispatches (`R-86a`).
  - Depends on: E-01
  - Expected outcome: All human decision gates, acceptance, rejection caps, conflict choices, and hand-edit adoptions enforce their exact refusal codes, owner-verb notes, and attestation rules.
  - Execution state: pending

### Task group 3: `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune`

- [ ] E-03 Implement `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune` in `agent_workflows/synth_engine.py` (`37jip-mej96 R-06`, `37jip-mej96 R-06a`, `37jip-mej96 R-07`, `37jip-mej96 R-09`, `37jip-mej96 R-86`).
  1. Implement `run_import_candidates` (`R-06`): parse `--candidate <label>=<file>[@<ace>/<token>|@<token>]` splitting at first `=` and last `@`; validate `<ace>` in `ACES` and `<token>` in model vocab; scan via `leak_sanitizer.scan_text` refusing fail-level leaks unless `--allow-leaks --by-human`; create `source-draft` records with `run_role: imported-candidate`; enforce `import-roster-mismatch` under `--from-stage refine`; start at `--from-stage` (`synthesize` default).
  2. Implement `run_import_returns` (`R-06a`): read a JSON manifest of `{dispatch, outbox}` entries (optional `@<ace>/<token>`); validate each entry against unfinished dispatch, envelope (`R-28a`), `input_digest`, declared document bytes/SHA-256, and leak scan; adopt valid entries with event `imported-output` (identity `unknown` unless supplied); list refused entries with reasons (exit 1 on partial adoption, exit 2 if all refused).
  3. Implement `run_resume` (`R-86`): replay the event log; check brief/config digests (`brief-changed`, `config-changed`); launch strictly from frozen `ResolvedLaunch` (warning `profile-changed-since-freeze` if current profile differs, stopping with `catalog-missing` if frozen model disappeared from catalog); enforce every `waiting-for-human` resolution flag (`--continue-reduced`, `--defer-decisions`, `--retry-stage`, `stage-gate-pending`, `unknown-outcome-unresolved`, `artifact-modified-unresolved`, `use-from-run`); handle interrupted dispatches (`dispatch-alive`, `recovered-output`, `lost`, `unknown-outcome`); never redispatch published stages whose digests match; reclaim stale worktrees.
  4. Implement `run_cancel` (`R-07`): refuse with `already-published` when the finalize receipt exists; if run is locked, write `cancel-requested.json` and send `SIGTERM` when lock holder start token matches (returning within 5 s); terminate active dispatches via `terminate_process` with host grace constants; record `cancelled` with `--reason`; archive unfinalized intermediate research records with outcome `rejected`; set working spec to `parked` via `aw specs set parked <id6> --message "synth run <run> cancelled: <reason>"`; flush live `<C>/matrix.md`/`<C>/working.md` bodies into records (`R-97`); remove dispatch worktrees without deleting any record, revision, or companion file (`R-68`).
  5. Implement `run_status` (`R-09`: loop outcomes, open material counts, participation, isolation labels, dispatches used/remaining, elapsed time vs `--max-seconds`, warnings, exact `next` and `next_actions`, `--plan`, `--explicit`, `--export-config`, and `--verbose` companion validation), `run_findings` (`--open`, `--doc`, `--severity`), `run_list` (`--active`, `--set`), and `run_prune` (terminal runs older than `--older-than`, default 30 days, deleting disposable run dirs and surviving worktrees while never touching active runs or brief companions).
  - Depends on: E-02
  - Expected outcome: Every operational synth workflow (`import`, `resume`, `cancel`, `status`, `findings`, `list`, `prune`) operates deterministically with full lock and digest safety.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_engine_spec.py` and `tests/test_synth_engine_recovery_and_gates.py`, run full verification, and commit path-scoped (`37jip-mej96 R-02`, `37jip-mej96 R-03`, `37jip-mej96 R-05`, `37jip-mej96 R-06`, `37jip-mej96 R-06a`, `37jip-mej96 R-07`, `37jip-mej96 R-09`, `37jip-mej96 R-44`, `37jip-mej96 R-49`, `37jip-mej96 R-60`, `37jip-mej96 R-61`, `37jip-mej96 R-76`, `37jip-mej96 R-86`, `37jip-mej96 R-87`, `37jip-mej96 R-96`, `37jip-mej96 R-98`, `37jip-mej96 R-120`).
  1. Create `tests/test_synth_engine_spec.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `--from-spec X --incumbent hidden` withholds X from generation prompts, passes X to synthesis, records `from_spec` lineage, and leaves X byte-identical;
     - candidate `import` refuses a home path without `--allow-leaks --by-human`, writes unattributed `source-draft` when identity is omitted, enforces `import-roster-mismatch` under `--from-stage refine`, and accepts any label under `--from-stage synthesize`;
     - `--prepare-only` followed by external outputs imported via `import --returns` (both full adoption and partial adoption with stale entry exiting 1) resumes directly to synthesis without launching generation dispatches;
     - `reject` on candidate creates a new record with `supersedes` and archives the old one (`rejected`), refuses after synthesize with `candidate-already-synthesized`, revises working spec in place before `synth-refine` (up to twice; third triggers `stage-rejected-cap`), refuses after `synth-refine` with `use-from-run`, and `--from-run --reuse refine` never feeds an earlier working spec into synthesis;
     - reduced participation: 1 of 3 fails -> `reduced-participation`, `--continue-reduced` records `participation: 2 of 3`; 2 of 3 fail -> single-survivor spec created before `synth-refine` with `participation: 1 of 3` and no matrix; all fail -> stops even under `--allow-reduced` and `--continue-reduced` exits 2 `no-candidates-available`;
     - while stopped at `decision-needed`, `aw attention` classifies the brief as `active`, advancing to `done` after finalize.
  2. Create `tests/test_synth_engine_recovery_and_gates.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `--gates each` pauses at both stage gates, refuses bare `resume` with `stage-gate-pending`, advances after `accept --by-human --message` for each document, and `--gates exceptions` never pauses at `stage-gate`;
     - `accept` on `capped-open`/`oscillating` requires `--by-human --message`, records open findings, and writes `aw specs note`;
     - `cancel --reason "x" --apply` during live generation (including cross-terminal cancel on a locked run) stops processes within host grace, archives intermediates as `rejected`, parks the working spec naming the run, deletes nothing, and returns within 5 s;
     - crash-resume adopts complete outbox (`recovered-output`), marks empty-outbox confirmed-ended dispatch `lost` consuming 1 retry, warns `profile-changed-since-freeze` while launching frozen model ID, and enforces exact `next_actions` and refusal codes for every `waiting-for-human` reason (`reduced-participation-unconfirmed`, `decisions-pending`, `retry-stage-required`, `use-from-run`);
     - hand-editing a published candidate stops at `artifact-modified`, bare `accept --by-human` exits 2 `accept-edit-required`, and `accept --edit --by-human` adopts a human revision;
     - `aw synth prune` previews and deletes only terminal runs older than `--older-than` days and surviving worktrees without touching active runs or brief companions.
  3. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 18piz-mus56 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `aw attention` computes pipeline positions on demand via `research_index.derive_pipeline_positions` (updated by child `58xac-woj13`), so holding live matrix/working bodies in `<C>` and intermediates at `active` ensures live runs read `active` automatically.
- `aw commit --no-plan` is the tooled commit path for optional `--commit` stage commits without sweeping unrelated working-tree edits.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` Table 6.4 and `AC-81` | Centralizing all eleven `waiting-for-human` reasons, their hard-block flags, required resolution flags, refusal codes, and `next_actions` in one table inside `synth_engine.py` guarantees `status --agent`, `resume`, and `finalize` never drift. |
| F-02 | `37jip-mej96` `R-85` and `AC-47b` | Cross-terminal `cancel` writes `cancel-requested.json` and signals the lock holder via PID + start token without blocking on the per-run lock, satisfying the 5 s responsiveness bound. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_engine.py` with preview, foreground stage loop, `--from-spec`, working-spec creation, and reduced participation.
2. `E-02`: Add `--gates each`, `accept`, `reject`, `decide`, and `artifact-modified` workflows.
3. `E-03`: Add `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune`.
4. `E-04`: Add `tests/test_synth_engine_spec.py` and `tests/test_synth_engine_recovery_and_gates.py`, run full verification, and commit path-scoped.

```mermaid
stateDiagram-v2
    [*] --> prepared: --prepare-only --apply
    [*] --> running: --apply
    prepared --> running: resume --apply
    running --> waiting_for_human: reduced / decision / stage-gate / artifact-modified / failure
    waiting_for_human --> running: resume with reason resolved
    running --> capped: max-dispatches or max-seconds
    running --> interrupted: SIGINT or crash
    interrupted --> running: resume
    running --> ready_to_finalize: stages complete
    prepared --> cancelled: cancel
    running --> cancelled: cancel
    waiting_for_human --> cancelled: cancel
    capped --> cancelled: cancel
    interrupted --> cancelled: cancel
    ready_to_finalize --> cancelled: cancel
```

## Deferred / out of scope (with reason)

- Finalize execution, publication journal, R-63/R-64 checks, and promotion are owned by sibling child `95wan-xax29` (Order 11).
  - Carrier: 95wan-xax29
- CLI argument parsing, `aw.agent/v1` rendering, and dynamic completion are owned by sibling child `12boz-zix68` (Order 12).
  - Carrier: 12boz-zix68

## Scope check

- Over-scope: none. Only `agent_workflows/synth_engine.py` and its two dedicated test files are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_engine.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` orchestration, gate, recovery, import, and control requirements (`R-02`, `R-03`, `R-05`, `R-06`, `R-06a`, `R-07`, `R-09`, `R-44`, `R-49`, `R-60`, `R-61`, `R-76`, `R-86`, `R-87`, `R-96`, `R-98`, `R-120`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_engine_spec.py` proving: (a) `--from-spec X --incumbent hidden` withholds X from generation, provides X to synthesis, sets `from_spec` lineage, and leaves X byte-identical (`37jip-mej96 AC-5`); (b) 1-of-3 failure stops at `reduced-participation` and `--continue-reduced` records `participation: 2 of 3` (`37jip-mej96 AC-32`), 2-of-3 failure builds single-survivor spec (`participation: 1 of 3`, no matrix, stays `draft`) (`37jip-mej96 AC-68`), and 3-of-3 failure stops even under `--allow-reduced` with `--continue-reduced` exiting 2 `no-candidates-available` (`37jip-mej96 AC-32b`); and (c) `aw attention` classifies a paused run's brief as `active` (`37jip-mej96 AC-51c`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_engine_recovery_and_gates.py` and `tests/test_synth_engine_spec.py` proving: (a) `--gates each` previews two gates, pauses at both `stage-gate` points, refuses bare `resume` with `stage-gate-pending`, advances after per-document `accept --by-human --message`, while `--gates exceptions` never pauses at `stage-gate` (`37jip-mej96 AC-102`); (b) `accept` on `capped-open`/`oscillating` requires `--by-human --message` (`37jip-mej96 AC-24b`); (c) `reject` regenerates candidate with `supersedes` and archives old (`37jip-mej96 AC-43`), refuses post-synthesize candidate reject with `candidate-already-synthesized` (`37jip-mej96 AC-29c`), revises working spec in place before `synth-refine` (`37jip-mej96 AC-29b`), triggers `stage-rejected-cap` on third rejection and excludes prior working spec on `--from-run --reuse refine` (`37jip-mej96 AC-29`); and (d) hand-edited candidate triggers `artifact-modified`, bare `accept --by-human` exits 2 `accept-edit-required`, and `accept --edit --by-human` adopts a human revision (`37jip-mej96 AC-49`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_engine_spec.py` and `tests/test_synth_engine_recovery_and_gates.py` proving: (a) candidate `import` enforces leak scan and unattributed naming (`37jip-mej96 AC-6`) and `import-roster-mismatch` (`37jip-mej96 AC-6b`); (b) `import --returns` adopts external prepared outputs and resumes to synthesis without generation dispatches (`37jip-mej96 AC-104`) and handles partial valid/stale manifests exiting 1 (`37jip-mej96 AC-93`); (c) `cancel --reason` stops processes within host grace, archives intermediates as `rejected`, parks working spec, deletes nothing (`37jip-mej96 AC-7`), and cross-terminal cancel returns within 5 s (`37jip-mej96 AC-47b`); (d) crash-resume adopts complete outbox / marks confirmed-ended dispatch `lost` (`37jip-mej96 AC-48`), warns `profile-changed-since-freeze` using frozen model (`37jip-mej96 AC-48b`), enforces `reduced-participation-unconfirmed` and `decisions-pending` (`37jip-mej96 AC-48c`), and matches all `waiting-for-human` `next_actions` and `retry-stage-required`/`use-from-run` codes (`37jip-mej96 AC-81`); and (e) `aw synth prune` previews and deletes only eligible terminal run dirs and worktrees (`37jip-mej96 AC-76`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py`, `python3 -m mypy agent_workflows/synth_engine.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 18piz-mus56`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `32fir-xak20` and `46cap-zar80` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 18piz-mus56`): `agent_workflows/synth_engine.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_engine_recovery_and_gates.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 18piz-mus56 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 18piz-mus56 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

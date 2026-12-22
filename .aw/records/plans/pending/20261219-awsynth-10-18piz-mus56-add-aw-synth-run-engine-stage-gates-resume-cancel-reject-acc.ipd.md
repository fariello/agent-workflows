---
id: 18piz-mus56
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/18piz-mus56.jsonl; use `aw show 18piz-mus56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth run engine, stage gates, resume, cancel, reject, accept, import, and prune workflows

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_engine.py` to wire together configuration, freezing, dispatch execution, refinement loops, synthesis, and research evidence into the complete foreground stage machine for approved specification `37jip-mej96`: preview versus `--apply` execution to stopping states, `--prepare-only` and `--request-id` handling, `--from-spec` incumbent and `--research-from` handling, working-spec and research `findings` creation with single-survivor fallback, reduced participation, `--gates each` pauses, `import` (whole candidates and `--returns`), `resume`, `accept`, `reject`, `decide`, `cancel`, `status`, `findings`, `list`, and `prune`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Preview, foreground stage machine, `--from-spec`, and working-spec creation

- [x] E-01 Create `agent_workflows/synth_engine.py` with preview rendering, foreground spec and research stage execution, `--from-spec` incumbent and `--research-from` rules, working-spec creation, and reduced-participation handling (`37jip-mej96 R-02`, `37jip-mej96 R-03`, `37jip-mej96 R-04`, `37jip-mej96 R-04a`, `37jip-mej96 R-05`, `37jip-mej96 R-40`, `37jip-mej96 R-49`, `37jip-mej96 R-60`, `37jip-mej96 R-61`, `37jip-mej96 R-85`, `37jip-mej96 R-95`, `37jip-mej96 R-97`, `37jip-mej96 R-121`, `37jip-mej96 R-122`).
  1. Implement `run_preview` (`R-02`): run all start validation checks (`R-01`, `R-05`, `R-10` through `R-19a`, `R-21`, `R-24`, `R-24a`, `R-38`, `R-38a`, `R-45`, `R-50`, `R-51`, `R-55`, `R-73`, `R-80`, `R-93`, `R-95`, `R-96a`, `R-99`, `R-110`, `R-122`), return the resolved plan naming participants, launches, capability verdicts, isolation labels, stage profile, caps, worst-case arithmetic (`Q`, `W`, ceiling, `M`), providers, planned records with two-digit Set order (`NN`) range, and `--gates each` checkpoints, leave both the repository and runs root byte-identical, and return `outcome: "preview"` (exit 0).
  2. Implement `run_start` (`R-03`, `R-04`, `R-04a`, `R-85`, `R-95`, `R-97`): freeze the run via `agent_workflows/synth_freeze.py::freeze_run` before the first dispatch (returning the existing run immediately when `request_id_reused` is `True`; stopping in `prepared` without spawning any dispatch when `--prepare-only` is set, passing `agent_workflows/synth_templates.py::make_prompt_renderer`); hold `agent_workflows/synth_state.py::acquire_run_lock` across stage execution and release it in `finally` on every stopping state (`prepared`, `waiting-for-human`, `capped`, `interrupted`, `ready-to-finalize`, `failed`, `cancelled`, `superseded`, or finalized under `--finalize`); never wait in-process for human input. Invoke finalization under `--finalize` through an injectable `finalize_fn` seam (defaulting to a lazy import of `agent_workflows/synth_finalize.py::run_finalize`, never a top-level import, because Order 11 `95wan-xax29` creates `synth_finalize.py`). Install scoped `SIGINT` and `SIGTERM` handlers (restored in `finally`) and poll `<run_dir>/cancel-requested.json` between dispatch events so cross-terminal `cancel` stops active dispatches within host grace and performs full `R-07` teardown. Orchestrate both spec and research stage graphs (`generate`, `assemble`, `integrate-review`, `refine`, `synthesize`, `decision-wait`, `synth-refine`, `verify`, plus research `agent_workflows/synth_research.py::partition_questions`, `R-112` claims/sources validation and `after-as-of` tagging, pre- and post-reconciliation `verify`-role citation checks, `merge_claims_ledger`, `last_checked_snapshot` capture before `synth-refine`, `enforce_confidence_caps`, research `findings` staging in `<C>/working.md`, and `R-115`/`R-117a`/`R-114d..f` as the `R-34 (c)` deterministic check callback for research working documents). When `--commit` is active (default off), commit strictly the stage's published record, metadata log, and brief companion paths via `agent_workflows/work_cmd.py::run_commit` (`no_plan=True`), never staging gitignored `<run_dir>` or unrelated edits.
  3. Implement `--from-spec <selector>` (`R-05`) and `--research-from <run|id6>` (`37jip-mej96` Sections 3.2 and 3.5), refusing both on research runs with exit 2. For `--from-spec`, resolve exactly one incumbent spec via `agent_workflows/selectors.py::resolve(repo_root, "specs", selector)` without modifying its file or metadata log (exiting 2 if missing or ambiguous); under `--incumbent hidden` (default) withhold it from generation packets and pass it to `synthesize` as an extra source labelled `incumbent` (`R-40`, so `N == 1` with a hidden incumbent generates a `source-draft` candidate and creates the working spec at `synthesize`); under `--incumbent visible` include it in every generator packet and record `independence: incumbent-visible`; record `from_spec` lineage on the working spec via `agent_workflows/specs.py::run_set` (`--from-spec`, added by transitive prerequisite `67ras-gic15`). For `--research-from <run|id6>`, resolve a finalized research run (via `synth_state`) or finalized `findings` record (via `selectors.resolve(repo_root, "research", ...)`, exiting 2 if unresolved or non-terminal) and include its report as a read-only source in the frozen generator packet.
  4. Implement working-spec creation (`R-60`, `R-61`) by delegating to `agent_workflows/synth_state.py::publish_working_spec` (which wraps `aw specs new --title <title> --slug <base> --date <Set-YYYY-MM-DD> --apply` and `aw group specs <id6> --set <setid> --order <NN> --rename --apply` under `agent_workflows/artifact_core.py::artifact_allocation_lock`, enforcing cross-tree `NN` and Set-date resolution, `agent_workflows/leak_sanitizer.py::scan_text`, Section 6.10 Metadata Store (MS) fields, and `<C>/revisions/<id6>-r00.md`): create the working spec at `synthesize` when synthesis runs (`sources >= 2`), at `generate` when `N == 1` without an incumbent, or from the single survivor's last revision before `synth-refine` after `resume --continue-reduced` when `N >= 2` drops to 1 survivor (skipping synthesis with no matrix and recording `participation: 1 of N`). Delegate research working `findings` creation to `agent_workflows/synth_research.py` (`synth_state.publish_research_record` with `<C>/working.md` staging).
  5. Implement reduced participation (`R-49`): when any participant fails generation after its retries (including any split unit or `unit-missing`/`assembly-failed`), stop in `waiting-for-human` with reason `reduced-participation` unless `--allow-reduced` is active; when zero candidates survive, always stop with `reduced-participation` even under `--allow-reduced`, and make `resume --continue-reduced` exit 2 `no-candidates-available`. Record `participation: k of N`, skip unavailable participants during candidate cross-review rotation, and never treat `--allow-reduced` or `--continue-reduced` as clearing the `R-64 (f)` soft limitation.
  - Depends on: none
  - Expected outcome: `agent_workflows/synth_engine.py` previews cleanly without side effects, executes spec and research stage graphs to stopping states via a lazy/injectable `finalize_fn` seam, handles hidden/visible incumbents and `--research-from`, creates working specs through `synth_state.publish_working_spec`, and enforces reduced-participation stops.
  - Execution state: performed

### Task group 2: Stage gates, `accept`, `reject`, `decide`, and `artifact-modified`

- [x] E-02 Implement `--gates each`, `accept`, `reject`, `decide`, and hand-edit `artifact-modified` recovery in `agent_workflows/synth_engine.py` (`37jip-mej96 R-44`, `37jip-mej96 R-46`, `37jip-mej96 R-68`, `37jip-mej96 R-76`, `37jip-mej96 R-85`, `37jip-mej96 R-86a`, `37jip-mej96 R-87`, `37jip-mej96 R-88`, `37jip-mej96 R-96`, `37jip-mej96 R-98`, `37jip-mej96 R-120`).
  1. Enforce per-run locking (`agent_workflows/synth_state.py::acquire_run_lock`, exiting 2 `run-locked` on a live run) and run-scoped `<doc-id6>` resolution (exiting 2 `not-in-run` otherwise) across `run_accept`, `run_reject`, and `run_decide` (`R-85`, Section 3.6). Enforce preview-by-default (`apply: bool = False`) on `run_reject`, `run_decide --recover-result`, and `run_decide --abandon-attempt`, while `run_accept` and `run_decide --choose` record immediately without `--apply` (Section 3.6).
  2. Implement `--gates each` (`R-120`): under `sources >= 2`, pause in `waiting-for-human` with reason `stage-gate` after each candidate's final check (end of its refine loop, or generation when `refine_cap == 0`, before `synthesize`) and again after `verify` (or after `synth-refine` when `verify` does not run, before `ready-to-finalize`); under `N == 1` without incumbent, pause once before `ready-to-finalize` (matching `28quq-num96`). Require `aw synth accept <run> <doc-id6> --by-human --message <text>` for every gated document before `resume` continues (exiting 2 `stage-gate-pending` otherwise) without changing loop outcomes or clearing soft limitations.
  3. Implement `run_accept` (`R-87`, `R-88`, `R-96`, `R-120`): without `--edit`, refuse with exit 2 `accept-edit-required` if the run is stopped at `artifact-modified` for `<doc-id6>`, and exit 2 if `<doc-id6>` is neither in an open/capped/oscillating loop nor named by an active `stage-gate`; require `--by-human` and non-empty `--message` whenever open material findings exist, the loop ended `capped-unverified` or `oscillating`, or accepting a `stage-gate` (exiting 2 otherwise); for loop acceptance, record open finding IDs in the event, set loop outcome `accepted` (clean when zero open material findings remain, soft limitation otherwise), and for a working spec call `agent_workflows/specs.py::run_note` with exact message `"synth accept: <message>"`. With `--edit --by-human` at `artifact-modified`, scan the edited body via `agent_workflows/leak_sanitizer.py::scan_text` (quarantining and stopping with `leak-detected` on `fail`), adopt it via `agent_workflows/synth_state.py::update_revision` as a new revision with actor `human` (counting as a revise), and mark downstream stages started from the old digest `stale`. Also honor Table 6.4's restore path (restoring the edited file to match its recorded digest clears `artifact-modified` on `resume`).
  4. Implement `run_reject` (`R-44`, `R-68`, `R-76`, `R-98`, Section 3.6): require non-empty `--reason` and refuse already-finalized runs (exit 2). For a candidate (`source-draft`), refuse after `synthesize` launched with exit 2 `candidate-already-synthesized` naming `--from-run <run> --reuse generate` and `--reuse none`; allow at most 1 regeneration per participant (archiving the old candidate to `archive/YYYYMM/` with outcome `rejected` via `aw research set-outcome` and `aw research promote` and requeuing regeneration into a new record with new `id6`, next cross-tree `NN`, and `supersedes` relation), stopping in `waiting-for-human` with `stage-rejected-cap` (exit 1) if a participant's candidate is rejected a second time. For a matrix or working document, before `synth-refine` starts, allow redoing synthesis over the same sources at most twice per run (archiving the old matrix with outcome `rejected`, revising the working record in place with the same `id6`, and publishing a new matrix with `supersedes` to the old matrix), stopping in `waiting-for-human` with `stage-rejected-cap` (exit 1) on a third rejection; after `synth-refine` starts, exit 2 `use-from-run` naming `--from-run <run> --reuse refine`. Never delete any record, revision, or brief companion file (`R-68`).
  5. Implement `run_decide` (`R-46`, `R-86a`, Section 3.6): for `--choose <option>|recommendation --message <text> --by-human`, require `--by-human` and non-empty `--message`, validate that `<conflict-id>` (`X-<n>`) exists and is open and `<option>` is listed or `"recommendation"` (exit 2 otherwise), record the decision in `events.jsonl` and `<C>`, update `<C>/matrix.md`, and call `agent_workflows/specs.py::run_note` on a working spec. For `--recover-result <file>` and `--abandon-attempt --reason <text> --by-human`, enforce mutual exclusivity and require `<did>` to be in `unknown-outcome` (exit 2 otherwise), delegating to `agent_workflows/synth_dispatch.py::recover_unknown_outcome` (validating `R-28a` envelope, `input_digest`, document bytes/Secure Hash Algorithm 256-bit (SHA-256), and leak scan) and `agent_workflows/synth_dispatch.py::abandon_unknown_outcome`.
  - Depends on: E-01
  - Expected outcome: All human decision gates, acceptance, rejection caps, conflict choices, unknown-outcome recovery, and hand-edit adoptions enforce their exact lock, preview/apply, leak-scan, refusal-code, owner-verb note, and attestation rules.
  - Execution state: performed

### Task group 3: `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune`

- [x] E-03 Implement `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune` in `agent_workflows/synth_engine.py` (`37jip-mej96 R-04`, `37jip-mej96 R-06`, `37jip-mej96 R-06a`, `37jip-mej96 R-07`, `37jip-mej96 R-09`, `37jip-mej96 R-28a`, `37jip-mej96 R-63a`, `37jip-mej96 R-68`, `37jip-mej96 R-81`, `37jip-mej96 R-85`, `37jip-mej96 R-86`, `37jip-mej96 R-86a`, `37jip-mej96 R-88`, `37jip-mej96 R-97`, `37jip-mej96 R-103`).
  1. Implement `run_import_candidates` (`R-06`, `R-88`, Section 3.6): preview without `--apply`; parse `--candidate <label>=<file>[@<ace>/<token>|@<token>]` splitting at the first `=` (validating unique `<label>` matching `[a-z][a-z0-9]{0,11}`) and at the last `@` in the right-hand side (when present); validate `<ace>` in `agent_workflows/artifact_naming.py::ACES` and `<token>` via `agent_workflows/research_contract.py::normalize_model(token, repo_root=repo_root)` requiring both `res.ok` and `res.recognized` and excluding `"reconciliation"` and `ACES` (exit 2 otherwise); scan every file via `agent_workflows/leak_sanitizer.py::scan_text` (`build_ruleset(repo_root, include_warn=False)`) refusing fail-level leaks with exit 2 `leak-detected` unless `--allow-leaks --by-human` is passed (refusing `--allow-leaks` without `--by-human` with exit 2); enforce `import-roster-mismatch` under `--from-stage refine`; publish `source-draft` records via `agent_workflows/synth_state.py::publish_research_record` with `run_role: "imported-candidate"` and Decision D177 Agent Coding Environment (ACE) facets (or unattributed when identity is `unknown`); start execution at `--from-stage` (`synthesize` default).
  2. Implement `run_import_returns` (`R-06a`, `R-28a`, `R-85`, `R-88`, Section 3.6): acquire `synth_state.acquire_run_lock` (exit 2 `run-locked`), verify the run is `prepared` or stopped with unrun or `unknown-outcome` dispatches (exit 2 otherwise), and preview without `--apply`. Read a JavaScript Object Notation (JSON) manifest of `{dispatch, outbox}` entries (optional `@<ace>/<token>` identity validated against `ACES` and `normalize_model`); validate each entry against unfinished dispatch, `agent_workflows/synth_outcome.py` envelope (`R-28a`, strict outbox path confinement rejecting symlinks and `..`, `input_digest`, raw pre-strip document `bytes` and `sha256`, end marker), and `leak_sanitizer.scan_text`; adopt valid entries with event `imported-output` (identity `unknown` unless supplied, counting toward `R-64 (b)` only when supplied), publishing records via `synth_state`; list refused entries with exact reasons (exit 0 when all adopted, exit 1 on partial adoption, exit 2 if manifest is empty/invalid or all entries are refused).
  3. Implement `run_resume` (`R-04`, `R-81`, `R-85`, `R-86`, `R-86a`, Table 6.4): preview without `--apply`; acquire `synth_state.acquire_run_lock` (exit 2 `run-locked`); refuse terminal and `failed` runs (exit 2); replay `events.jsonl` via `agent_workflows/synth_state.py::replay_run_state` (failing closed to `failed` on chain corruption); verify brief/config digests via `agent_workflows/synth_freeze.py::verify_resume_digests` (`brief-changed`, `config-changed`) and, for `prepared` runs, verify stored prompt digests via `agent_workflows/synth_freeze.py::verify_prepared_prompts` continuing without re-rendering those prompts (`R-04`); launch strictly from frozen `ResolvedLaunch` (warning `profile-changed-since-freeze` if current profile differs, stopping with `waiting-for-human` reason `catalog-missing` if the frozen model disappeared from the discoverable catalog); enforce every resolution rule and refusal code across all eleven `waiting-for-human` reasons in one centralized `WAITING_REASONS` table (`reduced-participation` -> `--continue-reduced` / `reduced-participation-unconfirmed` / `no-candidates-available`; `decision-needed` -> decided or `--defer-decisions` / `decisions-pending`; `stage-gate` -> per-doc `accept` / `stage-gate-pending`; `unknown-outcome` -> `decide` / `unknown-outcome-unresolved`; `artifact-modified` -> `accept --edit --by-human` or restored digest / `artifact-modified-unresolved`; `leak-detected`, `identity-mismatch`, `catalog-missing`, `stage-failed` -> `--retry-stage` / `retry-stage-required`; `context-overflow` and `stage-rejected-cap` -> `use-from-run`); reconcile interrupted dispatches via `agent_workflows/synth_dispatch.py::reconcile_interrupted_dispatches` (`dispatch-alive`, `recovered-output`, `lost`, `unknown-outcome`); detect `artifact-modified` before dependent stages and never redispatch published stages whose digests match; reclaim completed-stage stale worktrees via `agent_workflows/synth_dispatch.py::cleanup_run_worktrees` and recreate missing worktrees for incomplete stages (`R-81`).
  4. Implement `run_cancel` (`R-07`, `R-63a`, `R-68`, `R-81`, `R-85`, `R-97`, Section 3.6): preview without `--apply`; refuse with exit 2 `already-published` when `<run_dir>/receipt.json` or `<C>/receipt.json` exists, and exit 2 on already-terminal runs; if the run is locked, call `agent_workflows/synth_state.py::request_cancel_locked_run` (writing `cancel-requested.json` and sending `SIGTERM` when `lock.json` process identifier (PID) and start token match, returning within 5 s without waiting on the lock); when unlocked, acquire the lock, terminate any active dispatches via `agent_workflows/runner_shared.py::terminate_process` with host grace constants, flush live `<C>/matrix.md` and `<C>/working.md` bodies into their research records (`R-97`), archive every unfinalized intermediate and research working record to `archive/YYYYMM/` with outcome `rejected` via `aw research set-outcome` and `aw research promote`, set any working spec to `parked` via `aw specs set parked <id6> --message "synth run <run> cancelled: <reason>"`, remove dispatch worktrees via `synth_dispatch.cleanup_run_worktrees`, delete zero records, revisions, or companion files (`R-68`), and record `cancelled` with `--reason`.
  5. Implement lock-free read verbs (`R-09`, `R-85`, `R-88`, `R-103`, Section 3.6, redacting machine output via `agent_workflows/project_context.py::redact_public_context`) and `run_prune`:
     - `run_status` (`<run>` defaulting to `last`): report loop outcomes, open material counts, `participation`, `model-diversity`, isolation labels, dispatches used/remaining, elapsed active time versus `--max-seconds`, `unknown_cost_dispatches`, warnings (including `fixes-unverified`), and exact `next` and `next_actions` from `WAITING_REASONS`; support `--plan`, `--explicit` (including `--gates`), `--export-config` (delegating to `agent_workflows/synth_config.py::export_frozen_config`), and `--verbose` (running `agent_workflows/synth_outcome.py::validate_companion_files`); return exit 0 for clean `running`/`ready-to-finalize`/`finalized-clean`, exit 1 for any other state, warning, soft limitation, or open material finding, and exit 2 on unresolved or ambiguous selector.
     - `run_findings`: filter `<C>/findings.json` by `--open`, `--doc <id6>` (checking `not-in-run`), and `--severity <min>` (validated against `agent_workflows/review_findings.py::SEVERITIES`).
     - `run_list`: scan synth runs (`driver.id == "synth"` only) under `agent_workflows/runner_shared.py::state_root`, filtering by `--active` and `--set <setid>` (exiting 2 on invalid `--set`).
     - `run_prune`: validate `--older-than <days>` is positive (default 30 days, injectable `clock_fn`, exiting 2 otherwise), select only terminal runs older than `--older-than` days (returning exit 1 when none are eligible), preview eligible run directories and surviving worktrees without `--apply`, and under `--apply` remove surviving worktrees via `synth_dispatch.cleanup_run_worktrees` and delete only disposable `<runs_root>/run-*` directories verified to resolve strictly inside `runner_shared.state_root(repo)`, never touching active runs, brief companions, or tracked records.
  - Depends on: E-02
  - Expected outcome: Every operational synth workflow (`import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, `prune`) operates deterministically with full lock, containment, redaction, and digest safety.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_engine_spec.py` and `tests/test_synth_engine_recovery_and_gates.py`, run full verification, and commit path-scoped (`37jip-mej96 R-02`, `37jip-mej96 R-03`, `37jip-mej96 R-04`, `37jip-mej96 R-04a`, `37jip-mej96 R-05`, `37jip-mej96 R-06`, `37jip-mej96 R-06a`, `37jip-mej96 R-07`, `37jip-mej96 R-09`, `37jip-mej96 R-28a`, `37jip-mej96 R-40`, `37jip-mej96 R-44`, `37jip-mej96 R-46`, `37jip-mej96 R-49`, `37jip-mej96 R-60`, `37jip-mej96 R-61`, `37jip-mej96 R-63a`, `37jip-mej96 R-68`, `37jip-mej96 R-76`, `37jip-mej96 R-81`, `37jip-mej96 R-85`, `37jip-mej96 R-86`, `37jip-mej96 R-86a`, `37jip-mej96 R-87`, `37jip-mej96 R-88`, `37jip-mej96 R-95`, `37jip-mej96 R-96`, `37jip-mej96 R-97`, `37jip-mej96 R-98`, `37jip-mej96 R-103`, `37jip-mej96 R-120`, `37jip-mej96 R-121`, `37jip-mej96 R-122`).
  1. Create `tests/test_synth_engine_spec.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `run_preview` validates inputs, returns `outcome: "preview"` (exit 0) with worst-case arithmetic, providers, isolation labels, `NN` range, and gate checkpoints, and leaves both repo and runs root byte-identical;
     - `N == 1` without incumbent creates the working spec directly from `generate` via `synth_state.publish_working_spec` with no `reconciliation-report` matrix (`R-40`, `R-60`, `AC-26`);
     - `--from-spec X --incumbent hidden` withholds X from generation prompts, passes X to synthesis, records `from_spec` lineage via `aw specs set --from-spec`, and leaves X byte-identical; `--incumbent visible` includes X in generator packets and records `independence: incumbent-visible`; `--from-spec` and `--research-from` exit 2 on research runs, and `--research-from` feeds a finalized research report into spec generators;
     - research stage-graph orchestration runs question partitioning, claims/sources validation, citation checks, `findings` working-document staging in `<C>/working.md`, and confidence caps end to end inside `synth_engine.py`;
     - candidate `import` previews without `--apply`, refuses a home path without `--allow-leaks --by-human` (and refuses `--allow-leaks` without `--by-human`), writes unattributed `source-draft` when identity is omitted, enforces `import-roster-mismatch` under `--from-stage refine`, and accepts any label under `--from-stage synthesize`;
     - `--prepare-only --apply` enters `prepared` with zero launched processes, `resume --apply` launches dispatches with unchanged prompt digests (`AC-4`), and external outputs imported via `import --returns` (both full adoption exiting 0 and partial adoption with a stale `input_digest` entry exiting 1) resume directly to synthesis without launching generation dispatches;
     - `reject` on a candidate previews without `--apply`, creates a new record with `supersedes` and archives the old one (`rejected`), caps at 1 regeneration per participant (`stage-rejected-cap` on second), refuses after synthesize with `candidate-already-synthesized`, revises working spec in place before `synth-refine` (up to twice; third triggers `stage-rejected-cap`), refuses after `synth-refine` with `use-from-run`, and `--from-run --reuse refine` never feeds an earlier working spec into synthesis;
     - `decide --choose` resolves an open `X-<n>` conflict, updates `<C>/matrix.md`, and appends a note on the working spec via `aw specs note` (`AC-30`), and `decide --recover-result` / `decide --abandon-attempt --by-human` resolve `unknown-outcome` dispatches (`AC-91`);
     - reduced participation: 1 of 3 fails -> `reduced-participation`, `--continue-reduced` records `participation: 2 of 3`; 2 of 3 fail -> single-survivor spec created before `synth-refine` with `participation: 1 of 3` and no matrix; all fail -> stops even under `--allow-reduced` and `--continue-reduced` exits 2 `no-candidates-available`;
     - while stopped at `decision-needed`, `aw attention` classifies the brief as `active`, and after running the injectable `finalize_fn` seam (flushing `<C>/matrix.md` and promoting intermediates to `reference`), `aw attention` classifies the brief as `done` (`AC-51c`).
  2. Create `tests/test_synth_engine_recovery_and_gates.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `--gates each` previews two gates (one for `N == 1` without incumbent), pauses at both `stage-gate` points, refuses bare `resume` with `stage-gate-pending`, advances after `accept --by-human --message` for each document without clearing soft limitations, and `--gates exceptions` never pauses at `stage-gate`;
     - `accept` on `capped-open`/`oscillating` requires `--by-human --message`, records open findings, and writes `aw specs note` (`"synth accept: ..."`);
     - `cancel --reason "x" --apply` previews without `--apply`, refuses `already-published` when a finalize receipt exists, and during live generation (including cross-terminal cancel on a locked run) stops processes within host grace, flushes live companion bodies, archives intermediates as `rejected`, parks the working spec naming the run, removes dispatch worktrees, deletes nothing, and returns within 5 s;
     - crash-resume adopts complete outbox (`recovered-output`), marks empty-outbox confirmed-ended dispatch `lost` consuming 1 retry, reclaims completed-stage stale worktrees (`AC-44c`), warns `profile-changed-since-freeze` while launching frozen model ID, stops with `catalog-missing` when frozen model disappears, and enforces exact `next_actions` and refusal codes for all eleven `waiting-for-human` reasons (`reduced-participation-unconfirmed`, `decisions-pending`, `stage-gate-pending`, `unknown-outcome-unresolved`, `artifact-modified-unresolved`, `retry-stage-required`, `use-from-run`);
     - hand-editing a published candidate stops at `artifact-modified`, bare `accept --by-human` exits 2 `accept-edit-required`, `accept --edit --by-human` leak-scans and adopts a human revision marking downstream stages `stale`, and restoring the original bytes clears `artifact-modified` on `resume`;
     - lock-free `status` (including `--plan`, `--explicit` printing `--gates each`, `--export-config`, `--verbose`, and redaction), `findings` (`--open`/`--doc`/`--severity`), `list` (`--active`/`--set`), and `prune` (exiting 1 when empty, previewing and deleting only terminal runs older than `--older-than` days and surviving worktrees inside `state_root` without touching active runs or brief companions).
  3. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 18piz-mus56 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/research_index.py::derive_pipeline_positions` (updated by transitive prerequisite `58xac-woj13` for `R-97`) computes pipeline positions on demand, so holding live matrix/working bodies in `<C>/matrix.md` and `<C>/working.md` and keeping intermediates at `active` ensures live runs classify as `active` in `aw attention` automatically.
- `agent_workflows/synth_state.py::publish_working_spec` (transitive prerequisite `38cay-zon70`) wraps `agent_workflows/specs.py::run_new` and `agent_workflows/artifact_rename.py::run_group_specs` under `agent_workflows/artifact_core.py::artifact_allocation_lock` with cross-tree `NN` and Set-date resolution, leak scanning, Section 6.10 MS metadata, and `<C>/revisions/<id6>-r00.md` archival; `agent_workflows/specs.py::run_set` (extended with `--from-spec` by transitive prerequisite `67ras-gic15`) records incumbent lineage.
- `agent_workflows/work_cmd.py::run_commit` (`no_plan=True`, matching `agent_workflows/research_run.py`) is the tooled path-scoped commit helper for optional `--commit` stage commits without sweeping unrelated working-tree edits or gitignored run directories.
- `agent_workflows/synth_finalize.py` is created by downstream sibling `95wan-xax29` (Order 11), so `synth_engine.py` wires `--finalize` through an injectable `finalize_fn` seam with a lazy default import rather than a module-level import.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` Table 6.4 and `AC-81` | Centralizing all eleven `waiting-for-human` reasons, their hard-block flags, required resolution flags, refusal codes, and `next_actions` in one `WAITING_REASONS` table inside `agent_workflows/synth_engine.py` keeps `status --agent`, `resume`, and `finalize` synchronized. |
| F-02 | `37jip-mej96` `R-85`, `AC-47b`, and `agent_workflows/synth_state.py::request_cancel_locked_run` | Cross-terminal `cancel` calls `synth_state.request_cancel_locked_run` (writing `cancel-requested.json` and signaling the lock holder via PID + start token without blocking on the per-run lock), while the live holder installs scoped `SIGINT`/`SIGTERM` handlers and polls `cancel-requested.json` to satisfy the 5 s responsiveness bound. |
| F-03 | Sibling `95wan-xax29` (Order 11) and `38cay-zon70` (`publish_working_spec`) | Using a lazy/injectable `finalize_fn` seam for `--finalize` avoids an import dependency on Order 11 `synth_finalize.py`, and delegating working-spec creation to `synth_state.publish_working_spec` preserves `artifact_allocation_lock`, cross-tree `NN`/Set-date allocation, leak scanning, and `<C>/revisions/` history. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_engine.py` with `run_preview`, `run_start` (spec and research stage graphs, `--prepare-only`, `--request-id`, lazy `finalize_fn`, scoped `SIGINT`/`SIGTERM`, `--commit` via `work_cmd.run_commit`), `--from-spec` and `--research-from`, `synth_state.publish_working_spec`, and reduced participation.
2. `E-02`: Add lock/selector/preview-apply enforcement, `--gates each`, `run_accept` (with leak-scanned `--edit` and restore path), `run_reject` (with per-participant and synthesis caps), and `run_decide` (conflicts and `unknown-outcome`).
3. `E-03`: Add `run_import_candidates`, `run_import_returns`, `run_resume` (11-reason `WAITING_REASONS` table, prepared prompt verification, stale worktree cleanup), `run_cancel` (receipt guard and cross-terminal signaling), lock-free redacted `run_status`/`run_findings`/`run_list`, and path-contained `run_prune`.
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
    running --> failed: corrupt event log
    ready_to_finalize --> finalized_clean: finalize_fn clean
    ready_to_finalize --> finalized_with_limitations: finalize_fn with limitations
    waiting_for_human --> finalized_with_limitations: finalize_fn (no hard block)
    capped --> finalized_with_limitations: finalize_fn (working doc exists)
    prepared --> cancelled: cancel
    running --> cancelled: cancel
    waiting_for_human --> cancelled: cancel
    capped --> cancelled: cancel
    interrupted --> cancelled: cancel
    ready_to_finalize --> cancelled: cancel
    failed --> cancelled: cancel
    prepared --> superseded: --from-run
    waiting_for_human --> superseded: --from-run
    interrupted --> superseded: --from-run
    capped --> superseded: --from-run
    ready_to_finalize --> superseded: --from-run
    failed --> superseded: --from-run
    finalized_clean --> [*]
    finalized_with_limitations --> [*]
    cancelled --> [*]
    superseded --> [*]
```

## Deferred / out of scope (with reason)

- Finalize execution, publication journal, `R-62`/`R-63`/`R-64` checks, research promotion, and end-to-end post-finalize `AC-51c` verification with real `synth_finalize.py` are owned by sibling child `95wan-xax29` (Order 11).
  - Carrier: 95wan-xax29
- Command-Line Interface (CLI) argument parsing, `aw.agent/v1` rendering, and dynamic completion (including CLI-level `AC-59` round-trip invocation) are owned by sibling child `12boz-zix68` (Order 12).
  - Carrier: 12boz-zix68

## Scope check

- Over-scope: none. Only `agent_workflows/synth_engine.py` and its two dedicated test files are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_engine.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` orchestration, gate, recovery, import, and control requirements (`R-02`, `R-03`, `R-04` resume/prepare wiring, `R-04a` reuse-return wiring, `R-05`, `R-06`, `R-06a`, `R-07`, `R-09`, `R-28a` returns limb, `R-40` engine wiring, `R-44`, `R-46` decide/`aw specs note` limb, `R-49`, `R-60`, `R-61`, `R-63a` receipt cancel guard, `R-68`, `R-76`, `R-81` worktree lifecycle wiring, `R-85`, `R-86`, `R-86a` decide wiring, `R-87`, `R-88`, `R-95`, `R-96`, `R-97`, `R-98`, `R-103` `next`/`next_actions`, `R-120`, `R-121`, `R-122`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_engine_spec.py` proving: (a) `run_preview` returns `outcome: "preview"` (exit 0) with worst-case arithmetic, providers, isolation labels, `NN` range, and gate checkpoints while leaving repo and runs root byte-identical (`37jip-mej96 AC-2`); (b) `N == 1` without incumbent creates the working spec directly from `generate` via `synth_state.publish_working_spec` with no `reconciliation-report` matrix (`37jip-mej96 AC-26`), and the research stage graph runs end to end through `synth_engine.py`; (c) `--from-spec X --incumbent hidden` withholds X from generation, provides X to synthesis, sets `from_spec` lineage, and leaves X byte-identical (`37jip-mej96 AC-5`), `--incumbent visible` records `independence: incumbent-visible`, and `--research-from` feeds a finalized research report into spec generators while refusing research runs; (d) 1-of-3 failure stops at `reduced-participation` and `--continue-reduced` records `participation: 2 of 3` (`37jip-mej96 AC-32`), 2-of-3 failure builds a single-survivor spec (`participation: 1 of 3`, no matrix, stays `draft`) (`37jip-mej96 AC-68`), and 3-of-3 failure stops even under `--allow-reduced` with `--continue-reduced` exiting 2 `no-candidates-available` (`37jip-mej96 AC-32b`); and (e) `aw attention` classifies a run paused at `decision-needed` as `active` and classifies its brief as `done` after the injectable `finalize_fn` seam flushes `<C>/matrix.md` and promotes intermediates (`37jip-mej96 AC-51c`; real `synth_finalize.py` integration is proven in `95wan-xax29`/`43fuv-pec81`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py
    PASSED tests/test_synth_engine_spec.py::test_preview_thorough_three_participants_zero_side_effects
    PASSED tests/test_synth_engine_spec.py::test_single_participant_creates_working_spec_directly_no_matrix
    PASSED tests/test_synth_engine_spec.py::test_research_stage_graph_end_to_end
    PASSED tests/test_synth_engine_spec.py::test_from_spec_hidden_and_visible_incumbent_and_research_from
    PASSED tests/test_synth_engine_spec.py::test_reduced_participation_2_of_3_1_of_3_and_0_of_3
    PASSED tests/test_synth_engine_spec.py::test_reduced_participation_1_of_3_single_survivor_and_0_of_3
    PASSED tests/test_synth_engine_spec.py::test_attention_active_at_decision_needed_and_done_after_finalize_seam
    23 passed in 6.50s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_engine_recovery_and_gates.py` and `tests/test_synth_engine_spec.py` proving: (a) `--gates each` previews two gates (one for `N == 1` without incumbent), pauses at both `stage-gate` points, refuses bare `resume` with `stage-gate-pending`, advances after per-document `accept --by-human --message` without clearing soft limitations, while `--gates exceptions` never pauses at `stage-gate` (`37jip-mej96 AC-102`); (b) `accept` on `capped-open`/`oscillating` requires `--by-human --message`, records open findings, and calls `aw specs note` (`37jip-mej96 AC-24b`); (c) `reject` previews without `--apply`, regenerates a candidate with `supersedes` and archives the old (`37jip-mej96 AC-43`), stops at `stage-rejected-cap` on a second rejection of the same candidate, refuses post-synthesize candidate reject with `candidate-already-synthesized` (`37jip-mej96 AC-29c`), revises a working spec in place before `synth-refine` (`37jip-mej96 AC-29b`), triggers `stage-rejected-cap` on a third rejection and excludes prior working specs on `--from-run --reuse refine` (`37jip-mej96 AC-29`); (d) `decide --choose` resolves `X-<n>`, updates `<C>/matrix.md`, and appends `aw specs note` (`37jip-mej96 AC-30`), and `decide --recover-result` / `--abandon-attempt --by-human` resolve `unknown-outcome` dispatches (`37jip-mej96 AC-91`); and (e) a hand-edited candidate triggers `artifact-modified`, bare `accept --by-human` exits 2 `accept-edit-required`, `accept --edit --by-human` leak-scans and adopts a human revision marking downstream stages `stale`, and restoring the file clears `artifact-modified` on `resume` (`37jip-mej96 AC-49`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_gates_each_two_pauses_single_participant_one_pause_and_exceptions_zero
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_gates_exceptions_never_pauses_at_stage_gate
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_accept_capped_open_and_oscillating_requires_human_and_writes_spec_note
    PASSED tests/test_synth_engine_spec.py::test_reject_candidate_caps_and_supersedes
    PASSED tests/test_synth_engine_spec.py::test_reject_synthesis_caps_and_from_run_reuse
    PASSED tests/test_synth_engine_spec.py::test_reject_after_synth_refine_use_from_run_and_reuse_refine
    PASSED tests/test_synth_engine_spec.py::test_decide_choose_conflict_and_unknown_outcome_recovery_abandon
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_artifact_modified_accept_edit_leak_scan_stale_and_restore_path
    23 passed in 6.50s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_engine_spec.py` and `tests/test_synth_engine_recovery_and_gates.py` proving: (a) candidate `import` previews without `--apply`, enforces leak scan (requiring `--allow-leaks --by-human`) and unattributed naming (`37jip-mej96 AC-6`), and enforces `import-roster-mismatch` (`37jip-mej96 AC-6b`); (b) `--prepare-only --apply` followed by `resume --apply` launches dispatches with unchanged prompt digests (`37jip-mej96 AC-4`), and `import --returns` adopts external prepared outputs and resumes to synthesis without generation dispatches (`37jip-mej96 AC-104`) while handling partial valid/stale manifests exiting 1 (`37jip-mej96 AC-93`); (c) `cancel --reason` previews without `--apply`, refuses `already-published` when a receipt exists, stops processes within host grace, flushes live companion bodies, archives intermediates as `rejected`, parks the working spec, removes worktrees, deletes nothing (`37jip-mej96 AC-7`), and cross-terminal cancel returns within 5 s (`37jip-mej96 AC-47b`); (d) crash-resume adopts complete outbox / marks confirmed-ended dispatch `lost` (`37jip-mej96 AC-48`), reclaims completed-stage stale worktrees (`37jip-mej96 AC-44c`), warns `profile-changed-since-freeze` using the frozen model (`37jip-mej96 AC-48b`), enforces `reduced-participation-unconfirmed` and `decisions-pending` (`37jip-mej96 AC-48c`), and matches all eleven `waiting-for-human` `next_actions` and `retry-stage-required`/`use-from-run` codes (`37jip-mej96 AC-81`); and (e) lock-free redacted `status` (`--plan`, `--explicit`, `--export-config`, `--verbose`, `37jip-mej96 AC-59`), `findings`, `list`, and `prune` (exiting 1 when empty, previewing and deleting only eligible terminal run dirs inside `state_root` and surviving worktrees without touching active runs or companions, `37jip-mej96 AC-76`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py
    PASSED tests/test_synth_engine_spec.py::test_candidate_import_preview_leaks_facets_and_roster_match
    PASSED tests/test_synth_engine_spec.py::test_prepare_only_resume_and_import_returns_full_and_partial
    PASSED tests/test_synth_engine_spec.py::test_resume_imported_synthesize_run_preserves_start_stage_and_mapping_finalize
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_cancel_preview_receipt_guard_teardown_and_cross_terminal_under_5s
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_crash_resume_reconciliation_stale_worktrees_profile_drift_catalog_missing
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_verify_failure_not_marked_completed_and_retries_on_resume
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_all_eleven_waiting_reasons_next_actions_and_refusal_codes
    PASSED tests/test_synth_engine_recovery_and_gates.py::test_lock_free_status_findings_list_and_prune
    23 passed in 6.50s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py`, `python3 -m mypy agent_workflows/synth_engine.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 18piz-mus56`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_engine_spec.py tests/test_synth_engine_recovery_and_gates.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    23 passed in 6.71s

    $ python3 -m mypy agent_workflows/synth_engine.py
    Success: no issues found in 1 source file

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3994 passed, 1 skipped, 7 warnings in 28.89s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12559,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff --cached --name-only (pre-commit verification before path-scoped aw commit 18piz-mus56)
    (clean index before aw commit; path-scoped paths committed via aw commit 18piz-mus56:
      agent_workflows/synth_engine.py
      tests/test_synth_engine_spec.py
      tests/test_synth_engine_recovery_and_gates.py
      .aw/records/plans/pending/20261219-awsynth-10-18piz-mus56-add-aw-synth-run-engine-stage-gates-resume-cancel-reject-acc.ipd.md)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `32fir-xak20` and `46cap-zar80` (which bring in transitive prerequisites `58xac-woj13`, `67ras-gic15`, `32wis-suh39`, `28quq-num96`, `38cay-zon70`, `80kev-sec91`, and `99bog-fut54`) reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 18piz-mus56`): `agent_workflows/synth_engine.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_engine_recovery_and_gates.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 18piz-mus56 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 18piz-mus56 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

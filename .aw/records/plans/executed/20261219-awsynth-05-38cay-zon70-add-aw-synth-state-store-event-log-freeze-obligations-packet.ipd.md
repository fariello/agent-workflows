---
id: 38cay-zon70
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/38cay-zon70.jsonl; use `aw show 38cay-zon70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth state store, event log, freeze, obligations, packet, request idempotency, and run reuse

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_state.py` and `agent_workflows/synth_freeze.py` to manage `aw synth` run directories, hash-chained run event logs, per-run and repository-wide synth locks, owner-verb record publishing and brief-companion provenance mirroring, brief parsing and obligation numbering, source packet freezing with scope enforcement, `--request-id` idempotency, `--set` concurrency protection, and `--from-run` superseding and reuse.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Run directory, state.json queue, event log, locks, and companion provenance

- [x] E-01 Create `agent_workflows/synth_state.py` with `mint_run_dir` run storage, `state.json` dispatch queue, hash-chained event log, locking, selector resolution, and durable companion mirroring (`37jip-mej96 R-68`, `37jip-mej96 R-70`, `37jip-mej96 R-72`, `37jip-mej96 R-74`, `37jip-mej96 R-75`, `37jip-mej96 R-77`, `37jip-mej96 R-81a`, `37jip-mej96 R-85`, `37jip-mej96 R-88`).
  1. Define the closed run-state partition (`TERMINAL_RUN_STATES = frozenset({"finalized-clean", "finalized-with-limitations", "superseded", "cancelled"})`, non-terminal `{"prepared", "running", "waiting-for-human", "capped", "interrupted", "failed"}`). Create run directories exclusively via `agent_workflows/runner_shared.py::mint_run_dir` under `agent_workflows/runner_shared.py::state_root` (producing `run-*` names). Write `state.json` atomically (`tempfile.mkstemp`, `flush`, `os.fsync`, `os.replace`) satisfying `agent_workflows/runner_shared.py::load_state`: `driver: {"id": "synth"}` and a `queue` list containing one object per dispatch with `position`, `action: "dispatch"`, `stage`, `participant`, `status`, and `id6` (published record identifier or `null`). Keep session identifiers, absolute paths, user names, and host names strictly in the gitignored run directory, and pass machine-readable run views through `agent_workflows/project_context.py::redact_public_context`.
  2. Implement an append-only canonical JavaScript Object Notation (JSON) event log (`events.jsonl`) with monotonic 1-based `seq` and a Secure Hash Algorithm 256-bit (SHA-256) `prev_hash` chain reusing `agent_workflows/run_ledger_store.py::compute_record_hash` and `GENESIS_HASH`, plus deterministic state reconstruction (`replay_run_state`) that fails closed with run state `failed` on any chain break, sequence gap, or corrupt JSON line, and atomic mirror copying (`mkstemp` + `fsync` + `os.replace`) to `<brief-companion>/events.jsonl` after every event.
  3. Implement per-run locking (`acquire_run_lock`) using non-blocking `agent_workflows/platform_lock.py::acquire` (never `blocking=True`), translating `platform_lock.LockBusy` into exit 2 `run-locked`. While holding the lock, atomically write a readable sidecar `<run_dir>/lock.json` recording process identifier (PID), host, and process start token via `agent_workflows/worktree_lease.py::_process_start_token` (because `platform_lock` does not store start tokens and held Windows lock files cannot be read by another process). Allow read verbs to run lock-free, and provide `request_cancel_locked_run` so `cancel` writes `<run_dir>/cancel-requested.json` atomically and sends `SIGTERM` when the `lock.json` PID and start token match without waiting on the lock.
  4. Implement `<run>` selector resolution over synth runs (`driver.id == "synth"` only, ignoring non-synth runner directories): exact run ID, unique >=12-character prefix, literal `last` (most recently started synth run; `last` is refused as a setid), and setid disambiguation rules (mutating verbs require exactly one non-terminal match; read verbs pick the sole match, else the non-terminal match, else the most recent terminal match; remaining ambiguity exits 2 listing matches). Implement `<doc-id6>` resolution scoped strictly to records published by the run (exiting 2 `not-in-run` otherwise).
  5. Implement cross-tree Set helpers and owner-verb publication wrappers (`resolve_set_date`, `allocate_next_nn`, `publish_research_record`, `publish_working_spec`, `update_revision`, `mirror_companion_provenance`):
     - Scan BOTH the research tree (excluding `*.data/` companions via `agent_workflows/research_contract.py::companion_owner_stem`) and the specs tree (resolved via `agent_workflows/record_placement.py::resolve_type_dir`) to derive the existing Set's 8-digit date prefix (`YYYYMMDD`) and next two-digit Set order (`NN`), because `agent_workflows/research_cmd.py::_next_order_for_set` and `_set_date_for_set` scan only the research tree.
     - Leak-scan every Markdown body before publishing or revising via `agent_workflows/leak_sanitizer.py::scan_text` with `leak_sanitizer.build_ruleset(repo_root, include_warn=False)`. On any `fail` finding, quarantine the text under `<run_dir>/quarantine/`, record `leak-detected` in `events.jsonl`, stop in `waiting-for-human`, and write no tracked record.
     - Enforce Decision D177 Agent Coding Environment (ACE) facet rules (`R-74`): `<ace>.<model>` for single-author records with a known ACE, `<model>` for model-only identity, `.reconciliation.` with no ACE facet for multi-contributor records (matrix and multi-source `findings`), and no facets for unknown identity.
     - Create and update durable Markdown records exclusively through owner verbs while holding `agent_workflows/artifact_core.py::artifact_allocation_lock`: `agent_workflows/research_cmd.py::plan_new` (passing explicit `order`, `date_str`, `ace`, `model`, and `existing_ids` unioned with `artifact_core.global_artifact_ids`) plus `research_cmd._write_planned_research_file`, `agent_workflows/research_archive.py::plan_transition`/`apply_moves` (`aw research promote`), `agent_workflows/research_cmd.py::run_set_outcome`, `agent_workflows/specs.py::run_new` (`--date <YYYY-MM-DD>`, `--set`, `--order` from transitive prerequisite `67ras-gic15`), `agent_workflows/artifact_rename.py::run_group_specs` (`--rename`), `agent_workflows/specs.py::run_set`, and `agent_workflows/specs.py::run_note`. Write Metadata Store (MS) synth registry fields (`run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, `assurance`, `assessment_subject`, `reused_from`, `supersedes`) and `actor={"tool": "aw synth", "run_id": ..., ...}` via `agent_workflows/artifact_meta.py::append`.
     - Per `37jip-mej96 R-97`, keep live `reconciliation-report` matrix and research `findings` working records front-matter-only in the research tree at status `active` while holding their live bodies in `<C>/matrix.md` and `<C>/working.md` until finalize or cancel.
     - On initial publish (`r00`) and every subsequent revision (`r<NN>`), store the body atomically in `<C>/revisions/<id6>-r<NN>.md` while keeping the record's `id6` and filename unchanged, update non-deferred-body records atomically preserving the two-key front-matter mirror via `agent_workflows/artifact_meta.py::apply_in_file_mirror`, append one `set` event `{"revision": k}` via `artifact_meta.append`, and record the body SHA-256 in `events.jsonl`. Never delete any record, revision, or companion file, and mirror `run.json`, dispatch summaries (without session IDs), findings, claims, decisions, live matrix/working bodies, journal, and event log atomically into `<C>` (`research_contract.companion_dir_for(brief_path)`) as soon as `<C>` exists, using repo-relative paths only.
  - Depends on: none
  - Expected outcome: `synth_state.py` manages crash-safe, lock-protected synth runs whose `state.json` loads via `runner_shared.load_state` and `run_viewer.load_run_summary`, whose cross-tree `NN` and Set date never collide or drift, and whose durable companion provenance survives deletion of the run directory with zero session IDs.
  - Execution state: performed

### Task group 2: Brief freeze, obligations, source packet, and request idempotency

- [x] E-02 Create `agent_workflows/synth_freeze.py` to validate brief inputs, number obligations, build source packets, and freeze runs idempotently (`37jip-mej96 R-01`, `37jip-mej96 R-04`, `37jip-mej96 R-04a`, `37jip-mej96 R-20`, `37jip-mej96 R-21`, `37jip-mej96 R-24`, `37jip-mej96 R-24a`, `37jip-mej96 R-95`, `37jip-mej96 R-110`).
  1. Validate brief input sources: accept exactly one of file path, `-` (refusing an interactive terminal with exit 2 `stdin-is-terminal`), or `--brief-text`. Exit 2 `brief-source-ambiguous` for more than one and `brief-missing` for none. Enforce readable 8-bit Unicode Transformation Format (UTF-8) of at most 256 KiB (262,144 bytes) on ALL brief sources (file, stdin, and `--brief-text`), exiting 2 on oversize or invalid UTF-8, and leak-scan the brief via `leak_sanitizer.scan_text` before freeze (exiting 2 `leak-detected` on `fail` without creating a run). Derive the default base slug from the H1 heading or first nonempty line (kebab-cased, <=48 characters, exiting 2 `slug-missing` if empty; brief slug `<base>-brief`) and default setid (<=14 characters cut back to the last hyphen inside the first 14 characters, else the first 14 characters), validating every explicit or derived setid via `agent_workflows/config.py::validate_setid_for_authoring` (which enforces mnemonic syntax, no artifact-ID collision, <=14 warn, >24 refuse) and refusing `last` with exit 2.
  2. Number brief obligations `B-1..B-n` in document order for every top-level list item under Markdown headings `Objectives`, `Constraints`, `Acceptance`, and `Questions` (case-insensitive, ignoring fenced code blocks, keeping nested sub-bullets attached to their parent), write the `B-1..B-n`-prefixed brief body into the published `research-prompt` record, and persist `<C>/obligations.json` (`synth_schema: 1`). For spec briefs lacking these headings, create one `B-1` with warning `brief-unstructured`. For research briefs, require a `Questions` heading with at least one top-level list item (or `--brief-text` as `B-1`), else exit 2 `research-questions-missing` before freeze; validate `--as-of YYYY-MM-DD` (format and calendar date via `datetime.date.fromisoformat`, defaulting to the Coordinated Universal Time (UTC) start date) and write `as_of` into both the brief record and `run.json`.
  3. Resolve and validate the frozen source commit (`HEAD` unless `--source-commit` is passed, verified via `git rev-parse --verify <rev>^{commit}`; check `git status --porcelain` and either exit 2 when `--freeze-worktree` is set or emit warning `worktree-dirty-not-frozen`). Build `<C>/packet.json` (`synth_schema: 1`): reject absolute paths, `..` traversal, or missing paths; list every repository path with its SHA-256 at the frozen commit (`git show <commit>:<path>`); enforce repeatable `--source-scope <path>` using normalized `PurePosixPath` component-prefix containment (so `docs/` matches `docs/a.md` and refuses `docs2/a.md` and `agent_workflows/cli.py` with exit 2 `source-out-of-scope`); leak-scan external source files before copying into `<C>/sources/s<NN>-<slug>.<ext>` (exiting 2 `leak-detected` on `fail`), recording only companion-relative paths and SHA-256 digests in `packet.json`.
  4. Hold a repository-wide synth lock (`runner_shared.state_root(repo) / ".synth.lock"`) using bounded polling over non-blocking `platform_lock.acquire` (never `blocking=True`) strictly during run creation to enforce in exact order: (a) `--request-id <token>` (`^[A-Za-z0-9-]{1,64}$`, invalid format exits 2): scan existing synth runs (`driver.id == "synth"`), returning the existing run with `request_id_reused: true` when token and frozen request digest match (even if that run is still non-terminal), exiting 2 `request-id-conflict` when token matches and digest differs, and creating a fresh run when omitted; and (b) `set-busy`: exit 2 `set-busy` when another non-terminal synth run (`state not in TERMINAL_RUN_STATES`) uses the same setid, excluding the run named by `--from-run`.
  5. Compute the canonical frozen request digest (`run_ledger_store.compute_record_hash`) over brief bytes/SHA-256, obligations, source commit, packet manifest and source scope, resolved roster and launches, stage profile, caps, gates mode, template IDs/SHA-256s, and engine version. For `--prepare-only --apply`, freeze, publish the brief record, invoke an injectable `prompt_renderer` callback (returning `{prompt_filename: prompt_text}`, supplied by `synth_templates.py` in sibling `80kev-sec91` or test fixtures) to write pre-dispatch prompts atomically into `<C>/prompts/` with recorded SHA-256 digests, and stop in `prepared` without launching any process; provide `verify_prepared_prompts(run_dir)` so `resume` confirms stored prompt digests are unchanged without re-rendering. Preserve the existing Set's 8-digit date prefix across both trees (passing `date_str` `YYYYMMDD` to `research_cmd.plan_new` and `--date <YYYY-MM-DD>` to `aw specs new`).
  - Depends on: E-01
  - Expected outcome: `synth_freeze.py` freezes briefs, obligations, packets, and request digests atomically and idempotently, enforcing source scopes, research questions, Set dates, `set-busy`, and `--prepare-only` prompt persistence.
  - Execution state: performed

### Task group 3: `--from-run` superseding and reuse

- [x] E-03 Implement `--from-run <old> --reuse generate|refine|none` hand-off, superseding, and digest-checked output reuse in `agent_workflows/synth_freeze.py` (`37jip-mej96 R-25`, `37jip-mej96 R-25b`, `37jip-mej96 R-95`).
  1. Provide `verify_resume_digests(run_dir, *, brief_bytes=None, config_digest=None)` so `resume` refuses any brief change (`brief-changed`) or config change (`config-changed`) with exit 2 and requires a new run via `--from-run`. Under `--reuse generate|refine`, inherit `<old>`'s frozen source commit and exit 2 `commit-mismatch-under-reuse` if an explicit `--source-commit` differs (validating before minting `<new>` or modifying `<old>`).
  2. Under `--apply` with `--from-run <old>`, after all pre-freeze input and `--request-id`/`set-busy` checks succeed inside the repo-wide synth lock, acquire `<old>`'s per-run lock non-blocking via `synth_state.acquire_run_lock`: if `<old>` is locked or `running`, exit 2 `run-locked` without minting `<new>` or mutating `<old>`. Otherwise mint `<new>` via `mint_run_dir` (so `<new>`'s run ID is known), then: if `<old>` is non-terminal, record `superseded-by: <new run>` in `<old>`, transition `<old>` to terminal `superseded`, set each unfinalized intermediate research record of `<old>` to outcome `informational` and status `archive` via `aw research set-outcome` and `aw research promote`, and set any working spec of `<old>` to `superseded` via `aw specs set superseded <id6> --message "superseded by synth run <new run>"`; if `<old>` is already terminal, modify nothing in `<old>`. Release `<old>`'s lock before returning.
  3. Copy reused outputs into fresh records of `<new>` via `synth_state.publish_research_record` (new `id6`, next cross-tree `NN`, `reused_from: "<old-id6>@r<k>"`, `revision: 0`, body copied to `<C_new>/revisions/<new-id6>-r00.md`) so two runs never share a record:
     - Under `--reuse generate`, copy `<old>`'s valid generated candidate records (`source-draft`, `r00`, matched by digest) into `<new>`.
     - Under `--reuse refine`, copy `<old>`'s latest candidate revisions (`source-draft`, `r<k>`) into `<new>` and copy every finding of `<old>`'s candidate whose disposition is not in `{"fixed", "rejected", "duplicate", "superseded"}`, re-minted under `<new-id6>` (`<new-id6>.F<nn>`) with `was: "<old-finding-id>"`, starting the copy's loop from the old loop outcome.
     - Never copy any earlier working document (`spec` or `findings`) or `reconciliation-report` matrix from `<old>` into `<new>` (`37jip-mej96 AC-29`).
  4. Exempt `<old>` from the `set-busy` check for `<new>` while still blocking any other unrelated non-terminal run on the same setid.
  - Depends on: E-02
  - Expected outcome: `--from-run` validates before mutating, cleanly supersedes a non-terminal prior run while holding its lock, copies reused candidates and open findings into isolated new records with `reused_from` and `was:` lineage without copying old working documents, and never races a live run.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_state.py` and `tests/test_synth_freeze_and_reuse.py`, run full verification, and commit path-scoped (`37jip-mej96 R-01`, `37jip-mej96 R-04`, `37jip-mej96 R-04a`, `37jip-mej96 R-20`, `37jip-mej96 R-21`, `37jip-mej96 R-24`, `37jip-mej96 R-24a`, `37jip-mej96 R-25`, `37jip-mej96 R-25b`, `37jip-mej96 R-68`, `37jip-mej96 R-70`, `37jip-mej96 R-72`, `37jip-mej96 R-74`, `37jip-mej96 R-75`, `37jip-mej96 R-77`, `37jip-mej96 R-81a`, `37jip-mej96 R-85`, `37jip-mej96 R-88`, `37jip-mej96 R-95`, `37jip-mej96 R-110`).
  1. Create `tests/test_synth_state.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `mint_run_dir` produces `run-*` directories whose `state.json` loads cleanly via `runner_shared.load_state` and `run_viewer.load_run_summary` with `action: "dispatch"` queue items and zero missing-artifact findings;
     - hash-chained `events.jsonl` replay (`run_ledger_store.compute_record_hash` / `GENESIS_HASH`) rebuilds state deterministically and fails closed (`failed`) on a tampered `prev_hash` or sequence gap;
     - non-blocking per-run lock refuses a second mutating process with exit 2 `run-locked`, writes readable `lock.json` with PID and start token, and `request_cancel_locked_run` writes `cancel-requested.json` without blocking;
     - `<run>` selector resolution (exact, >=12-char prefix, `last`, mutating vs read setid disambiguation) and `<doc-id6>` `not-in-run` refusal;
     - owner-verb publishing guarantees globally unique `id6`s, cross-tree `NN` allocation across research and specs, D177 `.reconciliation.` matrix naming without an ACE facet, `R-97` front-matter-only live matrix/working records with bodies in `<C>/matrix.md`/`<C>/working.md`, revision preservation in `<C>/revisions/` with `set` `{revision: k}` events, leak quarantine (`leak-detected` without writing tracked files), required Section 6.10 metadata (`run_role`, `revision`, `participant`, `identity_class`) passing `aw research index --check`, machine-output redaction via `project_context.redact_public_context`, and companion provenance remaining readable with zero session IDs after deleting the run directory;
     - Set date preservation when creating a working spec on an existing Set dated `20261024` (covering both research-existing and spec-only existing Sets).
  2. Create `tests/test_synth_freeze_and_reuse.py` (marked `pytestmark = pytest.mark.core`) proving:
     - ambiguous brief sources exit 2 `brief-source-ambiguous` writing nothing, missing brief exits 2 `brief-missing`, TTY stdin exits 2 `stdin-is-terminal`, >256 KiB brief exits 2, brief with fail-level leak exits 2 `leak-detected`, and setid `last` or >24 chars exits 2 via `validate_setid_for_authoring`;
     - research brief without `Questions` exits 2 `research-questions-missing` while `--brief-text` creates `B-1` and `--as-of` validates YYYY-MM-DD (defaulting to UTC date);
     - structured brief headings number `B-1..B-n` in document order (ignoring fenced code blocks) while unstructured spec brief gets `B-1` + `brief-unstructured`;
     - `packet.json` hashes match `git show <commit>:<path> | sha256sum`, external sources are leak-scanned and copied into `<C>/sources/` with companion-relative paths, `--source-scope docs/` accepts `docs/a.md` and refuses `docs2/a.md` and `agent_workflows/cli.py` with `source-out-of-scope`, and dirty worktree warns `worktree-dirty-not-frozen` or refuses under `--freeze-worktree`;
     - `--prepare-only --apply` (with injectable `prompt_renderer`) enters `prepared` with zero launched processes and `verify_prepared_prompts` confirms unchanged prompt digests;
     - `--request-id` idempotency (`request_id_reused: true` on identical request even while the first run is non-terminal on the same setid, `request-id-conflict` on altered flag, new run when omitted);
     - `set-busy` refusal against an active run, cleared once finalized or cancelled or named via `--from-run`;
     - `verify_resume_digests` raises `brief-changed` on edited brief and `config-changed` on altered config; `--from-run --reuse generate|refine` inherits commit (refusing mismatch with `commit-mismatch-under-reuse`), refuses a `running` old run with `run-locked` without mutating `<old>`, supersedes a `capped` old run and archives its intermediates as `informational`, supersedes its working spec, copies candidate outputs with new `id6`s, `reused_from`, and `was:` finding links, and copies zero working-spec or matrix records from `<old>`.
  3. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 38cay-zon70 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::state_root` and `agent_workflows/runner_shared.py::mint_run_dir` resolve storage roots across repository, companion, and home backends and mint `run-<timestamp>-<n>` directories; `agent_workflows/runner_shared.py::load_state` validates `state.json` `queue` lists, and `agent_workflows/run_viewer.py::discover_run_dirs` / `load_run_summary` (extended for `action: dispatch` by transitive prerequisite `67ras-gic15`) read them.
- `agent_workflows/run_ledger_store.py::compute_record_hash` and `GENESIS_HASH` provide canonical JSON SHA-256 hash-chaining (`agent_workflows/run_freeze.py` freezes requirement sets and does not export generic canonical JSON hashing).
- `agent_workflows/platform_lock.py::acquire` provides cross-platform file locks and forbids adding new `blocking=True` callers (waiters poll non-blocking `acquire`); `agent_workflows/worktree_lease.py::_process_start_token` provides PID start tokens for stale-PID-safe signaling.
- `agent_workflows/leak_sanitizer.py::build_ruleset` and `agent_workflows/leak_sanitizer.py::scan_text` provide deterministic fail/warn leak scanning; `agent_workflows/project_context.py::redact_public_context` redacts machine-readable views.
- `agent_workflows/record_placement.py::resolve_type_dir` and `resolve_creation_path` locate research and specs trees without hardcoding `.aw/records/`; `agent_workflows/research_cmd.py::_next_order_for_set` and `_set_date_for_set` scan only `research_root`, and `_mint_research_id6` expects callers to hold `agent_workflows/artifact_core.py::artifact_allocation_lock`.
- `agent_workflows/config.py::validate_setid_for_authoring` enforces both mnemonic setid syntax/no-artifact-ID collisions and `SetidPolicy` 14/24 length thresholds.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/runner_shared.py::load_state` and `agent_workflows/run_viewer.py::discover_run_dirs` | Both require `run-*` directory names and a JSON object containing a `queue` list; generating synth runs via `mint_run_dir` with `action: "dispatch"` queue items ensures native compatibility with `aw runs` (extended by transitive prerequisite `67ras-gic15`) and specification `54kat-nex28`. |
| F-02 | `agent_workflows/research_contract.py::companion_dir_for` and `45xew-rij49#4.1` | Brief companion files (`<brief-stem>.data/`) carry no `id6` and no metadata log, so storing revisions, prompts, findings, claims, live matrix/working bodies (`R-97`), and event-log copies there keeps tracked provenance complete without polluting `aw attention` or consuming Set `NN` slots. |
| F-03 | `agent_workflows/research_cmd.py::_next_order_for_set`, `_set_date_for_set`, `_mint_research_id6` | `research_cmd` scans only `research_root` for `NN` and Set dates and requires callers to hold `artifact_core.artifact_allocation_lock`, so `synth_state.py` must scan both research and specs trees for `NN`/Set date and hold the allocation lock across `plan_new` and write. |
| F-04 | `agent_workflows/run_ledger_store.py::compute_record_hash`, `agent_workflows/platform_lock.py::acquire`, `agent_workflows/worktree_lease.py::_process_start_token` | Canonical JSON SHA-256 chaining lives in `run_ledger_store.py`, `platform_lock.py` forbids new `blocking=True` callers, and PID start tokens live in `worktree_lease.py` (stored in a readable `lock.json` sidecar for non-blocking `cancel`). |
| F-05 | `37jip-mej96` `R-25b` and `AC-29` | Validating inputs and acquiring `<old>`'s non-blocking lock before minting `<new>` and superseding `<old>` prevents racing a live run, ensures two runs never share an `id6`, and excludes earlier working documents and matrices from `--reuse refine`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_state.py` for `mint_run_dir`, `state.json`, hash-chained `events.jsonl` (`run_ledger_store.compute_record_hash`), non-blocking locks + `lock.json` start tokens, selectors, cross-tree `NN`/Set-date helpers, owner-verb publishers (`R-97` companion-held bodies, `artifact_allocation_lock`, `leak_sanitizer`), and companion mirroring.
2. `E-02`: Create `agent_workflows/synth_freeze.py` for brief ingestion (<=256 KiB UTF-8, leak scan, `validate_setid_for_authoring`), obligation numbering, packet digests, `PurePosixPath` `--source-scope`, `--request-id` before `set-busy` under a polled repo-wide lock, and `--prepare-only` via an injectable `prompt_renderer`.
3. `E-03`: Add `verify_resume_digests` and `--from-run` lock-guarded superseding, commit inheritance, candidate copying with `reused_from` (excluding prior working docs/matrices), and `was:` finding migration to `agent_workflows/synth_freeze.py`.
4. `E-04`: Add `tests/test_synth_state.py` and `tests/test_synth_freeze_and_reuse.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Start["Start request (brief, config, --request-id, --from-run)"] --> Validate["Validate brief, obligations, commit, packet, source-scope, --reuse"]
    Validate --> LockRepo["Poll non-blocking repo-wide synth lock"]
    LockRepo --> ReqCheck{"--request-id exists?"}
    ReqCheck -->|"Same digest"| ReuseRun["Return existing run (request_id_reused: true)"]
    ReqCheck -->|"Different digest"| Conflict["Exit 2: request-id-conflict"]
    ReqCheck -->|New| Busy{"Another active run on setid (excluding --from-run)?"}
    Busy -->|Yes| SetBusy["Exit 2: set-busy"]
    Busy -->|No| FromRun{"--from-run given?"}
    FromRun -->|Yes| LockOld{"Lock old run non-blocking"}
    LockOld -->|Busy or running| OldLocked["Exit 2: run-locked"]
    LockOld -->|Acquired| MintNew["mint_run_dir + state.json"]
    MintNew --> Supersede["Supersede old run if non-terminal; release old lock"]
    Supersede --> Freeze["Publish brief + companion; copy reused candidates/findings; freeze run.json"]
    FromRun -->|No| MintFresh["mint_run_dir + state.json"]
    MintFresh --> Freeze
```

## Deferred / out of scope (with reason)

- Prompt template rendering (`synth_templates.py`) and data-block validation invoked via the `prompt_renderer` seam during `--prepare-only` are owned by sibling child `80kev-sec91` (Order 06).
  - Carrier: 80kev-sec91
- Live dispatch launch, cancellation signaling execution, and `aw synth resume` execution loops are owned by sibling children `99bog-fut54` (Order 07) and `18piz-mus56` (Order 10), and CLI wiring by `12boz-zix68` (Order 12).
  - Carrier: 18piz-mus56

## Scope check

- Over-scope: none. Only `synth_state.py`, `synth_freeze.py`, and their two test files are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_state.py tests/test_synth_freeze_and_reuse.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_state.py agent_workflows/synth_freeze.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` state, freeze, locking, idempotency, and reuse requirements (`R-01`, `R-04`, `R-04a`, `R-20`, `R-21`, `R-24`, `R-24a`, `R-25`, `R-25b`, `R-68`, `R-70`, `R-72`, `R-74`, `R-75`, `R-77`, `R-81a`, `R-85`, `R-88`, `R-95`, `R-110`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_state.py` proving: (a) `run-*` directory and `state.json` load via `runner_shared.load_state` and `run_viewer.load_run_summary` with `action: "dispatch"` items and zero missing-artifact findings (`37jip-mej96 AC-100`); (b) hash-chained `events.jsonl` replay rebuilds state deterministically and fails closed on tampering; (c) globally unique `id6`s, cross-tree `NN` allocation across research and specs, `R-97` front-matter-only live matrix/working records, leak quarantine (`leak-detected`), and preserved revision bodies in `<C>/revisions/` (`37jip-mej96 AC-40`); (d) matrix filename uses `.reconciliation.` with no ACE facet (`37jip-mej96 AC-42`); (e) concurrent mutator exits 2 `run-locked` and `request_cancel_locked_run` writes `cancel-requested.json` without blocking (`37jip-mej96 AC-47`); (f) research records carry required Section 6.10 metadata passing `aw research index --check` (`37jip-mej96 AC-70`); (g) deleting the run directory leaves `run.json`, event log copy, dispatch summaries, decisions, and journal readable in `<C>` with zero session IDs and `redact_public_context` applied (`37jip-mej96 AC-71`); and (h) an existing Set dated `20261024` (research or spec-only) preserves `20261024` on the working spec filename (`37jip-mej96 AC-99`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_state.py
    tests/test_synth_state.py::test_hash_chained_event_log_replay_and_fail_closed_tampering PASSED [ 14%]
    tests/test_synth_state.py::test_companion_provenance_survives_run_dir_deletion_with_zero_session_ids PASSED [ 28%]
    tests/test_synth_state.py::test_run_selector_resolution_and_doc_in_run_scoping PASSED [ 42%]
    tests/test_synth_state.py::test_set_date_preservation_for_research_and_spec_only_existing_sets PASSED [ 57%]
    tests/test_synth_state.py::test_per_run_lock_refuses_second_mutator_and_nonblocking_cancel PASSED [ 71%]
    tests/test_synth_state.py::test_owner_verb_publishing_d177_r97_revisions_leaks_and_research_index_check PASSED [ 85%]
    tests/test_synth_state.py::test_mint_run_dir_state_json_loads_via_runner_shared_and_run_viewer PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 1.80s ===============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_freeze_and_reuse.py` proving: (a) ambiguous brief sources exit 2 `brief-source-ambiguous` writing no file, TTY stdin exits 2 `stdin-is-terminal`, >256 KiB brief exits 2, fail-level brief leak exits 2 `leak-detected`, and `last` or >24-char setids exit 2 via `validate_setid_for_authoring` (`37jip-mej96 AC-1`); (b) `synth_freeze.freeze_run(..., prepare_only=True)` (via injectable `prompt_renderer`) ends in `prepared` with zero processes launched and `synth_freeze.verify_prepared_prompts` confirms unchanged prompt digests (`37jip-mej96 AC-4`; full v1 template rendering and live `resume --apply` dispatch launching are proven in sibling children `80kev-sec91`, `18piz-mus56`, and `43fuv-pec81`); (c) structured brief numbering `B-1..B-n` (ignoring fenced code blocks) and unstructured spec brief `B-1` + `brief-unstructured` (`37jip-mej96 AC-17`); (d) `set-busy` refusal and release (`37jip-mej96 AC-51b`); (e) `packet.json` hashes matching `git show <commit>:<path> | sha256sum` (`37jip-mej96 AC-63`), leak-scanned `<C>/sources/` copies with companion-relative paths, and `--source-scope docs/` accepting `docs/a.md` while refusing `docs2/a.md` and `agent_workflows/cli.py` with `source-out-of-scope` (`37jip-mej96 AC-103`); (f) research brief without `Questions` exiting 2 `research-questions-missing`, `--brief-text` creating `B-1`, and `--as-of` calendar validation (`37jip-mej96 AC-79`); and (g) `--request-id` reuse (`request_id_reused: true` even while the first run is active), conflict (`request-id-conflict`), and omitted-token fresh run (`37jip-mej96 AC-90`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_freeze_and_reuse.py
    tests/test_synth_freeze_and_reuse.py::test_brief_source_validation_size_utf8_leaks_and_setid PASSED [ 14%]
    tests/test_synth_freeze_and_reuse.py::test_obligation_numbering_and_research_brief_rules PASSED [ 28%]
    tests/test_synth_freeze_and_reuse.py::test_request_id_idempotency_conflict_and_set_busy PASSED [ 42%]
    tests/test_synth_freeze_and_reuse.py::test_packet_hashes_external_sources_source_scope_and_dirty_worktree PASSED [ 71%]
    tests/test_synth_freeze_and_reuse.py::test_prepare_only_with_prompt_renderer_and_verify_prepared_prompts PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 2.59s ===============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_freeze_and_reuse.py` proving: (a) editing the brief triggers `brief-changed` (and altered config triggers `config-changed`) via `synth_freeze.verify_resume_digests`, and `--from-run --reuse generate` reuses candidate drafts by digest with `reused_from` (`37jip-mej96 AC-16`; CLI `aw synth resume` wiring is proven in `18piz-mus56` and `12boz-zix68`); (b) `--from-run --reuse generate` inherits the old commit and refuses a different `--source-commit` with `commit-mismatch-under-reuse` before mutating `<old>` (`37jip-mej96 AC-16b`); and (c) `--from-run` on a `capped` run bypasses `set-busy`, supersedes the old run and working spec, archives old intermediates with outcome `informational`, copies candidate outputs (never copying earlier working documents or matrices, `37jip-mej96 AC-29`) with new `id6`s, `reused_from`, and `was:` finding links, and exits 2 `run-locked` without mutating `<old>` when the old run is `running` (`37jip-mej96 AC-77`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_freeze_and_reuse.py
    tests/test_synth_freeze_and_reuse.py::test_verify_resume_digests_and_from_run_reuse_generate PASSED [ 57%]
    tests/test_synth_freeze_and_reuse.py::test_from_run_on_capped_running_and_terminal_with_reuse_refine PASSED [ 85%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 2.59s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_state.py tests/test_synth_freeze_and_reuse.py`, `python3 -m mypy agent_workflows/synth_state.py agent_workflows/synth_freeze.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 38cay-zon70`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_state.py tests/test_synth_freeze_and_reuse.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    14 passed in 3.41s

    $ python3 -m mypy agent_workflows/synth_state.py agent_workflows/synth_freeze.py
    Success: no issues found in 2 source files

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3935 passed, 1 skipped, 7 warnings in 28.13s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12525,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff --cached --name-only
    (empty index before path-scoped `aw commit 38cay-zon70 -- agent_workflows/synth_state.py agent_workflows/synth_freeze.py tests/test_synth_state.py tests/test_synth_freeze_and_reuse.py .aw/records/plans/pending/20261219-awsynth-05-38cay-zon70-add-aw-synth-state-store-event-log-freeze-obligations-packet.ipd.md`)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `58xac-woj13`, `32wis-suh39`, and `28quq-num96` (which brings in transitive prerequisite `67ras-gic15`) reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 38cay-zon70`): `agent_workflows/synth_state.py`, `agent_workflows/synth_freeze.py`, `tests/test_synth_state.py`, `tests/test_synth_freeze_and_reuse.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 38cay-zon70 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 38cay-zon70 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

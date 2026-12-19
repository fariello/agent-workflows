---
id: 38cay-zon70
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/38cay-zon70.jsonl; use `aw show 38cay-zon70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth state store, event log, freeze, obligations, packet, request idempotency, and run reuse

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_state.py` and `agent_workflows/synth_freeze.py` to manage synth run directories, hash-chained run event logs, per-run and repository-wide synth locks, owner-verb record publishing and companion provenance mirroring, brief parsing and obligation numbering, source packet freezing with scope enforcement, `--request-id` idempotency, `--set` concurrency protection, and `--from-run` superseding and reuse.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Run directory, state.json queue, event log, locks, and companion provenance

- [ ] E-01 Create `agent_workflows/synth_state.py` with `mint_run_dir` run storage, `state.json` dispatch queue, hash-chained event log, locking, selector resolution, and durable companion mirroring (`37jip-mej96 R-68`, `37jip-mej96 R-70`, `37jip-mej96 R-72`, `37jip-mej96 R-74`, `37jip-mej96 R-75`, `37jip-mej96 R-77`, `37jip-mej96 R-81a`, `37jip-mej96 R-85`, `37jip-mej96 R-88`).
  1. Create run directories exclusively via `runner_shared.mint_run_dir` under `runner_shared.state_root(repo)` (producing `run-*` names). Write `state.json` satisfying `runner_shared.load_state`: `driver: {"id": "synth"}` and a `queue` list containing one object per dispatch with `position`, `action: "dispatch"`, `stage`, `participant`, `status`, and `id6` (published record id6 or `null`). Keep session IDs, absolute paths, user names, and host names strictly in the gitignored run directory.
  2. Implement an append-only canonical-JSON event log (`events.jsonl`) with `seq` and a SHA-256 `prev_hash` chain reusing `run_freeze` canonical hashing, plus deterministic state reconstruction (`replay_run_state`) and atomic mirror copying to `<brief-companion>/events.jsonl` after every event.
  3. Implement per-run locking (`platform_lock`) that refuses a second mutating process with exit 2 `run-locked`, while allowing read verbs to run lock-free and allowing `cancel` to write `cancel-requested.json` and signal the lock holder when its start token matches without waiting on the lock.
  4. Implement `<run>` selector resolution (exact run id, unique >=12-char prefix, literal `last` refusing `last` as a setid, and setid disambiguation rules for read vs mutating verbs) and `<doc-id6>` resolution scoped to records published by the run (`not-in-run` otherwise).
  5. Implement owner-verb publication wrappers (`publish_research_record`, `update_revision`, `mirror_companion_provenance`) that create and modify every durable Markdown record exclusively through `research_cmd.plan_new` / `aw research new`, `aw research promote`, `aw research set-outcome`, `aw specs new`, `aw group specs --rename`, `aw specs set`, and `aw specs note`. Enforce `leak_sanitizer.scan_text` before every publish (quarantining on `fail` with `leak-detected`), enforce D177 facet rules (`<ace>.<model>` for single-author known ACE, `<model>` for model-only, `.reconciliation.` with no ACE for multi-contributor records, and no facets for unknown identity), store every revision body (`r00` onward) in `<C>/revisions/<id6>-r<NN>.md` while keeping the record's id6 and filename unchanged, never delete records or companion files, and mirror `run.json`, dispatch summaries (without session IDs), findings, claims, decisions, live matrix/working bodies, journal, and event log into the brief companion `<C>` as soon as `<C>` exists.
  - Depends on: none
  - Expected outcome: `synth_state.py` manages crash-safe, lock-protected synth runs whose `state.json` loads via `runner_shared.load_state` and whose durable provenance survives deletion of the run directory.
  - Execution state: pending

### Task group 2: Brief freeze, obligations, source packet, and request idempotency

- [ ] E-02 Create `agent_workflows/synth_freeze.py` to validate brief inputs, number obligations, build source packets, and freeze runs idempotently (`37jip-mej96 R-01`, `37jip-mej96 R-04`, `37jip-mej96 R-04a`, `37jip-mej96 R-20`, `37jip-mej96 R-21`, `37jip-mej96 R-24`, `37jip-mej96 R-24a`, `37jip-mej96 R-95`, `37jip-mej96 R-110`).
  1. Validate brief input sources: accept exactly one of file path, `-` (refusing an interactive terminal with `stdin-is-terminal` and reading at most 256 KiB UTF-8), or `--brief-text`. Exit 2 `brief-source-ambiguous` for more than one and `brief-missing` for none. Derive the default slug from H1 heading or first nonempty line (kebab-cased, <=48 chars, exiting 2 `slug-missing` if empty) and default setid (<=14 chars cut on hyphen boundary, checked by `validate_setid_length_for_authoring`, refusing `last`).
  2. Number brief obligations `B-1..B-n` in document order for every top-level list item under `Objectives`, `Constraints`, `Acceptance`, and `Questions` (keeping nested sub-bullets attached to their parent) and write the numbered brief body into the published `research-prompt` record. For spec briefs lacking these headings, create one `B-1` with warning `brief-unstructured`. For research briefs, require a `Questions` heading with at least one list item (or `--brief-text` as `B-1`), else exit 2 `research-questions-missing` before freeze, and freeze `--as-of YYYY-MM-DD` (default UTC start date).
  3. Build `packet.json` at the frozen source commit (`HEAD` unless `--source-commit` is passed; warn `worktree-dirty-not-frozen` on uncommitted changes unless `--freeze-worktree` refuses): list every repository path with its SHA-256 at the frozen commit (`git show <commit>:<path>`), copy external source files into `<C>/sources/` after leak-scanning, and enforce repeatable `--source-scope <path>` by refusing any packet path outside the declared scope with `source-out-of-scope`.
  4. Hold a repository-wide synth lock on the runs root during run creation to enforce both: (a) `set-busy` (exit 2 when another non-terminal synth run uses the same setid, excluding the run named by `--from-run`); and (b) `--request-id <token>` (`[A-Za-z0-9-]{1,64}`): return the existing run with `request_id_reused: true` when token and frozen request digest match, exit 2 `request-id-conflict` when token matches and digest differs, and always create a fresh run when omitted.
  5. Compute the canonical frozen request digest over brief bytes/SHA-256, obligations, source commit, packet manifest and scope, resolved roster and launches, stage profile, caps, gates mode, template IDs/SHA-256s, and engine version. For `--prepare-only --apply`, freeze, publish the brief record, store pre-dispatch prompts, and stop in `prepared` so `resume` continues without re-rendering those prompts. Preserve the existing Set's 8-digit date prefix when appending to an existing Set (including passing `--date <YYYY-MM-DD>` to `aw specs new`).
  - Depends on: E-01
  - Expected outcome: `synth_freeze.py` freezes briefs, obligations, packets, and request digests atomically and idempotently, enforcing source scopes, research questions, Set dates, and `set-busy`.
  - Execution state: pending

### Task group 3: `--from-run` superseding and reuse

- [ ] E-03 Implement `--from-run <old> --reuse generate|refine|none` hand-off, superseding, and digest-checked output reuse in `agent_workflows/synth_freeze.py` (`37jip-mej96 R-25`, `37jip-mej96 R-25b`, `37jip-mej96 R-95`).
  1. Enforce that intentional changes to brief, roster, or caps require a new run via `--from-run` while `resume` refuses `brief-changed` or `config-changed`. Under `--reuse generate|refine`, inherit `<old>`'s frozen source commit and exit 2 `commit-mismatch-under-reuse` if an explicit `--source-commit` differs.
  2. Before freezing the new run under `--apply`, acquire `<old>`'s run lock: if `<old>` is `running`, exit 2 `run-locked`; if `<old>` is non-terminal, record `superseded-by: <new run>`, move `<old>` to terminal `superseded`, set each unfinalized intermediate research record of `<old>` to outcome `informational` and status `archive` via owner verbs, and set any working spec of `<old>` to `superseded` via `aw specs set superseded <id6> --message "superseded by synth run <new run>"`; if `<old>` is already terminal, modify nothing in `<old>`.
  3. Copy reused outputs into fresh records of the new run (new `id6`, next `NN`, `reused_from: <old-id6>@r<k>`, revision `0`) so two runs never share a record. Under `--reuse refine`, copy every open or non-terminal finding (`not in {fixed, rejected, duplicate, superseded}`) re-minted under the new `id6` with `was: <old-finding-id>`, starting the copy's loop from the old loop outcome.
  4. Exempt `<old>` from the `set-busy` check for the new run while still blocking unrelated active runs on the same setid.
  - Depends on: E-02
  - Expected outcome: `--from-run` cleanly supersedes a non-terminal prior run, copies reused candidates and findings into isolated new records with `reused_from` lineage, and never races a live run.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_state.py` and `tests/test_synth_freeze_and_reuse.py`, run full verification, and commit path-scoped (`37jip-mej96 R-01`, `37jip-mej96 R-04`, `37jip-mej96 R-04a`, `37jip-mej96 R-20`, `37jip-mej96 R-21`, `37jip-mej96 R-24`, `37jip-mej96 R-24a`, `37jip-mej96 R-25`, `37jip-mej96 R-25b`, `37jip-mej96 R-68`, `37jip-mej96 R-70`, `37jip-mej96 R-72`, `37jip-mej96 R-74`, `37jip-mej96 R-75`, `37jip-mej96 R-77`, `37jip-mej96 R-81a`, `37jip-mej96 R-85`, `37jip-mej96 R-88`, `37jip-mej96 R-95`, `37jip-mej96 R-110`).
  1. Create `tests/test_synth_state.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `mint_run_dir` produces `run-*` directories whose `state.json` loads cleanly via `runner_shared.load_state` with `action: "dispatch"` queue items;
     - hash-chained event log replay rebuilds state deterministically;
     - per-run lock refuses a second mutating process with `run-locked`;
     - owner-verb publishing guarantees unique `id6`s, D177 `.reconciliation.` matrix naming without ACE facet, revision preservation in `<C>/revisions/`, required Section 6.10 metadata (`run_role`, `revision`, `participant`, `identity_class`) passing `aw research index --check`, and companion provenance remaining readable with zero session IDs after deleting the run directory;
     - Set date preservation when creating a working spec on an existing Set dated `20261024`.
  2. Create `tests/test_synth_freeze_and_reuse.py` (marked `pytestmark = pytest.mark.core`) proving:
     - ambiguous brief sources exit 2 `brief-source-ambiguous` writing nothing;
     - research brief without `Questions` exits 2 `research-questions-missing` while `--brief-text` creates `B-1`;
     - structured brief headings number `B-1..B-n` in document order while unstructured spec brief gets `B-1` + `brief-unstructured`;
     - `packet.json` hashes match `git show <commit>:<path> | sha256sum`, and `--source-scope docs/` refuses `agent_workflows/cli.py` with `source-out-of-scope`;
     - `--prepare-only --apply` enters `prepared` with zero launched processes and stable prompt digests;
     - `--request-id` idempotency (`request_id_reused: true` on identical request, `request-id-conflict` on altered flag, new run when omitted);
     - `set-busy` refusal against an active run, cleared once finalized or cancelled or named via `--from-run`;
     - edited brief causes `brief-changed` on resume; `--from-run --reuse generate|refine` inherits commit (refusing mismatch with `commit-mismatch-under-reuse`), refuses a `running` old run with `run-locked`, supersedes a `capped` old run and archives its intermediates as `informational`, supersedes its working spec, and copies outputs with new `id6`s, `reused_from`, and `was:` finding links.
  3. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 38cay-zon70 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `runner_shared.state_root(repo)` and `runner_shared.mint_run_dir` resolve storage roots across repository, companion, and home backends and mint `run-<timestamp>-<n>` directories.
- `run_freeze` provides canonical JSON serialization and SHA-256 helpers; `platform_lock` provides cross-platform file locks; `leak_sanitizer.scan_text` provides deterministic fail/warn leak scanning.
- `record_placement.resolve_creation_path` places new research records under the active storage backend without hardcoding `.aw/records/`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `runner_shared.load_state` and `run_viewer.discover_run_dirs` | Both require `run-*` directory names and a JSON object containing a `queue` list; generating synth runs via `mint_run_dir` with `action: "dispatch"` queue items ensures native compatibility with `aw runs` and spec `54kat-nex28`. |
| F-02 | `artifact_meta` companion-file rule | Brief companion files (`<brief-stem>.data/`) carry no `id6` and no metadata log, so storing revisions, prompts, findings, claims, and event-log copies there keeps tracked provenance complete without polluting `aw attention` or consuming Set `NN` slots. |
| F-03 | `37jip-mej96` `R-25b` | Supervising the `--from-run` transition while holding the old run's lock prevents racing a live run and ensures two runs never mutate the same record `id6`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_state.py` for `mint_run_dir`, `state.json`, hash-chained `events.jsonl`, locks, selectors, owner-verb publishers, and companion mirroring.
2. `E-02`: Create `agent_workflows/synth_freeze.py` for brief ingestion, obligation numbering, packet digests, `--source-scope`, `--request-id`, `--prepare-only`, and `set-busy`.
3. `E-03`: Add `--from-run` superseding, commit inheritance, output copying with `reused_from`, and `was:` finding migration to `agent_workflows/synth_freeze.py`.
4. `E-04`: Add `tests/test_synth_state.py` and `tests/test_synth_freeze_and_reuse.py`, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Start["Start request (brief, config, --request-id, --from-run)"] --> LockRepo["Acquire repo-wide synth lock"]
    LockRepo --> ReqCheck{"--request-id exists?"}
    ReqCheck -->|"Same digest"| ReuseRun["Return existing run (request_id_reused: true)"]
    ReqCheck -->|"Different digest"| Conflict["Exit 2: request-id-conflict"]
    ReqCheck -->|New| Busy{"Another active run on setid?"}
    Busy -->|Yes| SetBusy["Exit 2: set-busy"]
    Busy -->|No| FromRun{"--from-run given?"}
    FromRun -->|Yes| LockOld["Lock old run; supersede if non-terminal; copy reused outputs"]
    FromRun -->|No| Freeze["Freeze brief, B-1..B-n, commit, packet.json, run.json"]
    LockOld --> Freeze
    Freeze --> Mint["mint_run_dir + state.json + brief record + companion"]
```

## Deferred / out of scope (with reason)

- Prompt template rendering and data-block validation called during `--prepare-only` are owned by sibling child `80kev-sec91` (Order 06).
  - Carrier: 80kev-sec91
- Live dispatch launch, cancellation signaling, and resume execution loops are owned by sibling children `99bog-fut54` (Order 07) and `18piz-mus56` (Order 10).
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

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_state.py` proving: (a) `run-*` directory and `state.json` load via `runner_shared.load_state` (`37jip-mej96 AC-100`); (b) unique `id6`s and preserved revision bodies in `<C>/revisions/` (`37jip-mej96 AC-40`); (c) matrix filename uses `.reconciliation.` with no ACE facet (`37jip-mej96 AC-42`); (d) concurrent mutator exits 2 `run-locked` (`37jip-mej96 AC-47`); (e) research records carry required metadata passing `aw research index --check` (`37jip-mej96 AC-70`); (f) deleting the run directory leaves `run.json`, event log copy, dispatch summaries, decisions, and journal readable in `<C>` with zero session IDs (`37jip-mej96 AC-71`); and (g) an existing Set dated `20261024` preserves `20261024` on the working spec filename (`37jip-mej96 AC-99`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_freeze_and_reuse.py` proving: (a) ambiguous brief sources exit 2 `brief-source-ambiguous` writing no file (`37jip-mej96 AC-1`); (b) `--prepare-only --apply` ends in `prepared` with zero processes launched and stable prompt digests (`37jip-mej96 AC-4`); (c) structured brief numbering `B-1..B-n` and unstructured `B-1` + `brief-unstructured` (`37jip-mej96 AC-17`); (d) `set-busy` refusal and release (`37jip-mej96 AC-51b`); (e) `packet.json` hashes matching `git show <commit>:<path> | sha256sum` (`37jip-mej96 AC-63`) and `--source-scope docs/` refusing `agent_workflows/cli.py` with `source-out-of-scope` (`37jip-mej96 AC-103`); (f) research brief without `Questions` exiting 2 `research-questions-missing` and `--brief-text` creating `B-1` (`37jip-mej96 AC-79`); and (g) `--request-id` reuse (`request_id_reused: true`), conflict (`request-id-conflict`), and omitted-token fresh run (`37jip-mej96 AC-90`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_freeze_and_reuse.py` proving: (a) editing the brief triggers `brief-changed` on resume and `--from-run --reuse generate` reuses candidates by digest with `reused_from` (`37jip-mej96 AC-16`); (b) `--from-run --reuse generate` inherits the old commit and refuses a different `--source-commit` with `commit-mismatch-under-reuse` (`37jip-mej96 AC-16b`); and (c) `--from-run` on a `capped` run bypasses `set-busy`, supersedes the old run and working spec, archives old intermediates with outcome `informational`, migrates open findings with `was:` links, and exits 2 `run-locked` when the old run is `running` (`37jip-mej96 AC-77`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_state.py tests/test_synth_freeze_and_reuse.py`, `python3 -m mypy agent_workflows/synth_state.py agent_workflows/synth_freeze.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 38cay-zon70`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `58xac-woj13`, `32wis-suh39`, and `28quq-num96` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 38cay-zon70`): `agent_workflows/synth_state.py`, `agent_workflows/synth_freeze.py`, `tests/test_synth_state.py`, `tests/test_synth_freeze_and_reuse.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 38cay-zon70 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 38cay-zon70 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.

---
subject: 99bog-fut54
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99bog-fut54.jsonl; use `aw show 99bog-fut54`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99bog-fut54

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02` item 2, `Step 0`, `F-01`, `E-04`, `V-02` | Called `runners.agy.observe_host_model` directly and omitted `runners.oc.observe_host_model` pytest guard and `host_model_provider`/`host_model` normalization | Parsed `agy` `stream-json` `init` events directly, called `runners.oc.observe_host_model` behind an injectable `oc_export_launcher` seam with `host_model_provider/host_model` normalization, and explicitly stopped in `waiting-for-human` (`identity-mismatch`) on mismatch | `runners.agy.observe_host_model` only consumes `_INIT_MODEL_ECHO` written by `run_agy_turn` (which synth does not call), and `runners.oc.observe_host_model` returns `None` under pytest unless `launcher=` is injected (`PR-001`) |
| `E-01` items 1-4, `E-02` items 1 and 4, `Step 0`, `F-02`, `E-04`, `V-01`, `V-02` | Implied `StallWatchdog` lived in `stall_progress`, blind-wrote `OPENCODE_CONFIG_CONTENT`, omitted symlink-safe outbox copying, omitted default dispatch timeouts, and omitted restoring `SIGINT` handlers | Pointed to `runner_shared.StallWatchdog` paired with `stall_progress` observers, used `lane_containment.build_permission_policy_env` to merge `LANE_PERMISSION_POLICY` non-destructively, enforced non-symlink-following outbox copying and sanitized worktree names, specified 90m/45m default dispatch timeouts, and restored prior `SIGINT` handlers in `finally` | `StallWatchdog` lives in `runner_shared.py` (not `stall_progress.py`), `build_permission_policy_env` preserves operator config keys, and symlink-safe copying prevents outbox escapes (`PR-002`) |
| `E-01` item 3, `E-02` item 3, `E-03` items 1-4, `## Deferred`, `E-04`, `V-01`..`V-03` | Omitted Order-07 seams (`subprocess_launcher`, `host_session_probe`, `reconcile_interrupted_dispatches`, `recover_unknown_outcome`, `abandon_unknown_outcome`, `format_independence_label`), omitted `platform_lock.pid_alive` + `_process_start_token` liveness check, omitted `R-37` dispatch-counter decrement, omitted `synth_schema: 1` privacy rules on `<C>/dispatches/<did>.json`, and omitted Order-07 vs downstream `AC-8`/`AC-44c`/`AC-91`/`AC-96` boundaries | Named explicit Order-07 APIs and injectable seams, paired `platform_lock.pid_alive` with `worktree_lease._process_start_token`, required `R-37` dispatch-counter decrements on attempts/retries, required `synth_schema: 1` with zero session IDs/absolute paths in companion summaries, and delineated Order-07 vs `18piz-mus56`/`95wan-xax29`/`43fuv-pec81` boundaries | Ensures `V-01`..`V-03` are fully reachable at Order 07, prevents stale-PID `dispatch-alive` false positives, and enforces `R-37`/`R-71`/`R-88` (`PR-003`) |
| `Goal`, `E-01`, `E-02`, `Step 0`, `## Approval and execution gate` | Left `ACE`, `SHA-256`, `KiB`, `PID`, and `JSONL` unexpanded on first use, used informal module citations, and omitted `--scope-reason`/`--scope-ack` | Expanded abbreviations on first use, normalized Section 11.1 `path::Symbol` anchors, and updated Scope-fence wording for `aw ipd finalize` | Satisfies Technical Writing Requirements 1, 4, 6, `p-proofread.md` Section 11.1, and `s7-finalize.md` (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Establishes the `oc`/`agy` headless dispatch execution, worktree/outbox isolation, isolation labeling, host identity observation, failure classification/retry, and `unknown-outcome` recovery contracts consumed by `32fir-xak20`, `46cap-zar80`, `18piz-mus56`, and `95wan-xax29`.
2. Yes. Enforces detached worktree isolation, `OPENCODE_CONFIG_CONTENT` permission confinement via `lane_containment.build_permission_policy_env`, shell-free argv launches, symlink-safe outbox copying, and privacy separation keeping requested identity and session IDs strictly in `<run_dir>`.
3. Standard. Four execution items across four task groups creating one core module (`agent_workflows/synth_dispatch.py`) and one test module (`tests/test_synth_dispatch.py`).
4. Yes. Both work `scope_paths` are declared in `.aw/records/meta/99bog-fut54.jsonl` and unchanged in Round 1.
5. Yes. Calling `runners.agy.observe_host_model` directly would silently fail all `agy` identity checks, blind-overwriting `OPENCODE_CONFIG_CONTENT` would break operator config, and missing `unknown-outcome` / `SIGINT` discipline could double-charge remote sessions or leak worktrees.
- Selected tier: `complex` (foundational dispatch-execution, isolation, identity-verification, and recovery contracts for Set `awsynth`; full `R1` through `R7` applied).

AW-TIER: complex

### Step R1

- Checked: specification `37jip-mej96` (`.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, Sections 3.2, 4.1, 4.4, 4.9, 4.10, 6.4.2, 6.7.4, and 9 `AC-3`, `AC-8`, `AC-10`, `AC-41`, `AC-44`, `AC-44b`, `AC-44c`, `AC-46`, `AC-72`, `AC-73`, `AC-74`, `AC-91`, `AC-96`), `agent_workflows/runners/oc.py` (`observe_host_model` lines 4284-4506, `_SIGINT_GRACE_SECONDS`, `_SIGTERM_GRACE_SECONDS`), `agent_workflows/runners/agy.py` (`_INIT_MODEL_ECHO` lines 3385-3397, `observe_host_model` lines 3400-3426, argv lines 2640-2646, `_SIGINT_GRACE_SECONDS`, `_SIGTERM_GRACE_SECONDS`), `agent_workflows/lane_containment.py` (`LANE_PERMISSION_POLICY`, `OPENCODE_RUNTIME_CONFIG_ENV`, `build_permission_policy_env` lines 2663-2684, `LANE_SUBMISSION_SUBDIR`, `MAX_TURN_TIMEOUT`), `agent_workflows/runner_shared.py` (`StallWatchdog` lines 53732-53775, `terminate_process`), `agent_workflows/stall_progress.py` (exports), `agent_workflows/worktree_lease.py` (`worktrees_root`, `_process_start_token`), `agent_workflows/platform_lock.py` (`pid_alive`), `agent_workflows/render_stream.py` (`scan_last_host_error` lines 973-1000), and `agent_workflows/run_viewer.py` (`extract_log_metrics` lines 708-752).
- Found four actionable defects (`PR-001` through `PR-004`); all fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (2 work paths in `.aw/records/meta/99bog-fut54.jsonl`, unchanged), `item_dependencies: executed:38cay-zon70, executed:67ras-gic15, executed:80kev-sec91`, post-cutover qualified spec citations (`37jip-mej96 R-*` and `AC-*`), absence of hardcoded mutable corpus or test counts, runtime-demonstration reachability of all `V-*` items (named explicit Order-07 APIs and delineated downstream `18piz-mus56`/`95wan-xax29`/`43fuv-pec81` limbs), `## Deferred / out of scope` carrier subfields (`18piz-mus56`, `80waj-nam76`), `## Approval and execution gate` execution contract (prerequisites, conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize`, `--scope-reason`/`--scope-ack`, `aw commit 99bog-fut54`, never-push), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Process & worktree isolation: `git worktree add --detach` with sanitized worktree names, shell-free argv lists (never `shell=True`), `agy` `-p` 96 KiB UTF-8 byte cap and no-inline/no-absolute-path guard, `lane_containment.build_permission_policy_env` enforcing `external_directory: deny` and `question: deny` without blindly discarding operator keys (`PR-002`).
  - Outbox & privacy hygiene: non-symlink-following outbox copying rejecting escapes outside the worktree outbox; `requested` identity and session IDs kept strictly in `<run_dir>`; `<C>/dispatches/<did>.json` carries `synth_schema: 1`, sanitized argv (prompt path + SHA-256), and zero session IDs or absolute paths (`PR-002`, `PR-003`).
  - Identity & abuse controls: host model mismatches (`oc` export or `agy` `init` echo) fail immediately with `identity-mismatch`, zero automatic retries, and stop in `waiting-for-human` (`PR-001`); `abandon_unknown_outcome` requires `by_human=True` and non-empty `reason` (`PR-003`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: fixed `agy` `init`-event identity observation and `oc` `observe_host_model` `launcher=` seam + `provider/model` normalization (`PR-001`), corrected `runner_shared.StallWatchdog` and `lane_containment.build_permission_policy_env` reuse (`PR-002`), paired `platform_lock.pid_alive` with `worktree_lease._process_start_token` for stale-PID-safe `dispatch-alive` checks, and added `R-37` dispatch-counter decrement on attempts and retries (`PR-003`).
  - Architecture and operability: reuses canonical repo runners, containment, watchdog, metrics, error scanner, and process termination primitives; scoped `SIGINT` handler restores prior handler in `finally`.
  - Anti-regression and domain invariants: never touches `main` or live checkout; never removes records or companion files; keeps `"cannot-say"` default for release-1 `oc`/`agy` remote sessions (`R-86a`).
  - Testing and verification: aligned `E-04` and `V-01`..`V-04` with all added checks and Order-07 boundaries.
  - KISS and right-sizing: 4 E-items across 2 work `scope_paths`.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught `runners.agy.observe_host_model` always returning `None` outside `run_agy_turn`, `runners.oc.observe_host_model` skipping spawn under pytest without `launcher=`, and `StallWatchdog` living in `runner_shared.py` instead of `stall_progress.py`.
  2. Testing and regression: Made injectable seams (`subprocess_launcher`, `oc_export_launcher`, `host_session_probe`, `clock_fn`/`sleep_fn`) explicit and added tests for `build_permission_policy_env` key preservation, outbox symlink rejection, `agy` `init` echo, and `SIGINT` handler restoration.
  3. UI / UX: Kept `enforced` vs `instruction-only` labels and `cost: unknown` / `unknown_cost_dispatches` transparent in companion summaries and totals.
  4. Architect: Reused `lane_containment.build_permission_policy_env`, `runner_shared.StallWatchdog`, `runner_shared.terminate_process`, `render_stream.scan_last_host_error`, and `run_viewer.extract_log_metrics` cleanly with zero duplicated infrastructure.
  5. Software engineer: Pinned `f"{host_model_provider}/{host_model}"` normalization, `96 * 1024` UTF-8 byte ceiling, `platform_lock.pid_alive` + `_process_start_token` liveness checks, and `R-37` counter decrements.
  6. Power user: Preserved operator `OPENCODE_CONFIG_CONTENT` keys via `build_permission_policy_env` and supported safe `--recover-result` / `--abandon-attempt` recovery without double-charging remote sessions.
  7. Novice: Expanded `ACE`, `SHA-256`, `KiB`, `PID`, and `JSONL` on first use.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96 R-08`, `R-26`, `R-27`, `R-29`, `R-29a`, `R-71`, `R-80`, `R-81`, `R-83`, `R-84`, `R-86a`, and `R-89`.

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and 2 work `scope_paths` (`agent_workflows/synth_dispatch.py` and `tests/test_synth_dispatch.py`). Clean single-module scope (`IPD-Z603` clean, 0 findings).
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `67ras-gic15` (Order 02), `38cay-zon70` (Order 05), `80kev-sec91` (Order 06), `32fir-xak20` (Order 08), `46cap-zar80` (Order 09), `18piz-mus56` (Order 10), and `95wan-xax29` (Order 11).
- Interface and file-partition alignment:
  - `item_dependencies: executed:38cay-zon70, executed:67ras-gic15, executed:80kev-sec91` matches `46mam-kog69` row 07.
  - Zero file overlap with every other child in Set `awsynth`.
  - Consumes `agy` variant support (`67ras-gic15`), event log / `state.json` / `cancel-requested.json` (`38cay-zon70`), and prompt rendering / outcome validation (`80kev-sec91`), and supplies dispatch execution, `reconcile_interrupted_dispatches`, `recover_unknown_outcome`, `abandon_unknown_outcome`, `cleanup_run_worktrees`, and `format_independence_label` to `32fir-xak20`, `46cap-zar80`, `18piz-mus56`, and `95wan-xax29`.

### Step S5

- Checked: `## Open questions` (`None`), all four findings raised in Round 1 (`PR-001`..`PR-004`), and whether any decision requires human input.
- All four findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` and verified repository code. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | `runners.agy.observe_host_model` only reads `_INIT_MODEL_ECHO` from `run_agy_turn`, and `runners.oc.observe_host_model` skips spawn under pytest without `launcher=` and splits provider/model (R1/R4) | `agent_workflows/runners/agy.py:3385-3426`; `agent_workflows/runners/oc.py:4284-4506`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:655`, `1595` | Calling `runners.agy.observe_host_model` directly in `synth_dispatch.py` would always return `None` because synth spawns `agy` directly rather than calling `run_agy_turn`. `runners.oc.observe_host_model` also guards against spawning under pytest unless `launcher=` is injected and returns separate `host_model_provider` and `host_model` fields. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 2, `Step 0`, `F-01`, `E-04`, and `V-02` to parse `agy` `stream-json` `init` events directly, pass an injectable `oc_export_launcher` to `runners.oc.observe_host_model` with `host_model_provider/host_model` normalization, and stop in `waiting-for-human` (`identity-mismatch`) on mismatch. |
| PR-002 | BLOCKER | IN-SCOPE | Wrong `StallWatchdog` module citation (`stall_progress` instead of `runner_shared`), blind `OPENCODE_CONFIG_CONTENT` overwrite instead of `build_permission_policy_env`, missing symlink-safe outbox copy and default dispatch timeouts (R1/R3/R4) | `agent_workflows/runner_shared.py:53732-53775`; `agent_workflows/stall_progress.py`; `agent_workflows/lane_containment.py:2663-2684`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:281`, `665-681` | `StallWatchdog` lives in `runner_shared.py` (not `stall_progress.py`). Setting `OPENCODE_CONFIG_CONTENT` directly would overwrite operator-supplied keys instead of merging via `lane_containment.build_permission_policy_env`. `E-01`/`E-02` also omitted symlink-safe outbox copying, sanitized worktree names, default 90m/45m dispatch timeouts, and restoring `SIGINT` handlers in `finally`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` items 1-4, `E-02` items 1 and 4, `Step 0`, `F-02`, `E-04`, and `V-01`/`V-02` to use `runner_shared.StallWatchdog`, `lane_containment.build_permission_policy_env`, non-symlink-following outbox copying, sanitized worktree names, 90m/45m defaults, and `finally` `SIGINT` restoration. |
| PR-003 | HIGH | IN-SCOPE | Missing explicit Order-07 seams and API names, stale-PID liveness check, `R-37` dispatch counter decrement, companion summary privacy rules, and Order-07 vs downstream `AC` boundaries (R2/R3/R4) | `agent_workflows/platform_lock.py::pid_alive`; `agent_workflows/worktree_lease.py:782-865`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:570`, `686-699`, `1552`, `1600`, `1648`, `1653` | `E-03` lacked `platform_lock.pid_alive` + `_process_start_token` pairing for `dispatch-alive` checks, lacked explicit Order-07 function names and injectable seams (`reconcile_interrupted_dispatches`, `recover_unknown_outcome`, `abandon_unknown_outcome`, `host_session_probe`, `format_independence_label`), lacked `R-37` counter decrements on attempts/retries, lacked `synth_schema: 1` and zero-absolute-path rules for `<C>/dispatches/<did>.json`, and conflated downstream `18piz-mus56`/`95wan-xax29` limbs inside `V-01`..`V-03`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named explicit Order-07 APIs and injectable seams across `E-01`..`E-03`, paired `pid_alive` with `_process_start_token`, required `R-37` counter decrements and `synth_schema: 1` privacy hygiene, and delineated Order-07 vs downstream `AC` boundaries in `## Deferred` and `V-01`..`V-03`. |
| PR-004 | LOW | IN-SCOPE | Proofreading, abbreviation expansions, Section 11.1 `path::Symbol` anchors, and Scope-fence `--scope-reason`/`--scope-ack` wording (P/R1/R2) | `.aw/records/plans/pending/20261219-awsynth-07-99bog-fut54-add-aw-synth-dispatch-runner-worktree-isolation-identity-obs.ipd.md` | First-use abbreviations (`ACE`, `SHA-256`, `KiB`, `PID`, `JSONL`) were unexpanded, `Step 0` and `E-*` used informal symbol citations, and the Scope fence omitted `--scope-reason`/`--scope-ack`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded abbreviations on first use, normalized Section 11.1 `path::Symbol` anchors, and updated Scope-fence wording for `aw ipd finalize`. |

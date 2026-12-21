---
subject: 24miw-ken50
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/24miw-ken50.jsonl; use `aw show 24miw-ken50`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 24miw-ken50

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` and Mermaid diagram, `E-01`, `## Project conventions`, `F-01`, `F-04`, `## Proposed changes`, `V-01` | Invoked `autoclose.run_autoclose_for_plan(..., actor=actor, commit_mode="worktree")` inside `finalize`/`retire_orchestrator` without specifying release of finalize locks first, non-git/unversioned fallback, or automated actor handling | Required running `autoclose` AFTER `try ... finally: release_finalize_lock(...)`, selecting `commit_mode="worktree"` for git-backed repos else `"defer"`, and always passing `autoclose.DEFAULT_AUTOCLOSE_ACTOR` (never forwarding a human-looking caller `--actor` into automated policy evaluation) | Prevents finalize-lock contention, non-git worktree failures, and `CLOSURE_INVARIANT` refusals when humans run `aw ipd finalize` (`PR-001`) |
| `E-02`, `## Project conventions`, `F-02`, `## Proposed changes`, `V-02` | Placed the retirement auto-closeout hook "immediately after the existing `_has_retired_plans` orchestrator-history update block" (inside `try ... finally: _meta_scan.close()`) and passed `actor=actor` (`"aw set"`) | Moved the hook AFTER `finally: _meta_scan.close()` and BEFORE `_offer_self_commit`, passed `actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR`, and specified forwarding `auto_close=not bool(getattr(args, "no_auto_close", False))` in `_delegate_plan_executed_to_finalize` | Prevents stale `artifact_meta.scan_once()` cache reads where the retired plan still appears `pending`, and ensures honest automated policy evaluation (`PR-002`) |
| `E-03`, `## Goal`, `F-03`, `## Scope check`, `## Required tests / validation`, `V-03`, `scope_paths` | Added `--no-auto-close` only in `agent_workflows/cli.py`, omitting `agent_workflows/command_surface.py::COMMAND_INVENTORY` | Added `"--no-auto-close"` to `legacy_flags` on `"ipd finalize"`, `"ipd set"`, and `"set"` in `agent_workflows/command_surface.py`, added `agent_workflows/command_surface.py` to `scope_paths` via `aw ipd scope set`, and added `tests/test_command_surface_declarations.py` to validation | Keeps CLI command-surface declarations synchronized with `cli.py` (`PR-003`) |
| `E-04`, `## Required tests / validation`, `V-01`..`V-04`, `## Approval and execution gate` | Demanded bare `aw check` exit code `0`, omitted full execution contract, and gave an unconditional `aw ipd finalize 24miw-ken50` instruction | Aligned scoped checks (`aw check plans 24miw-ken50`, `aw sanitize --agent`) with reviewed orchestrator `43nas-taz50`, added execution-time re-derivation phrasing in `V-01`..`V-04`, and added the complete execution contract with conditional runner vs. standalone finalize ownership | Aligns with `43nas-taz50` and satisfies `r2-executability.md` and `s7-finalize.md` (`PR-004`) |
| `## Goal`, `E-01`..`E-04`, `## Findings` | Left acronyms (`CLI`, `IPD`, `LLM`) unexpanded on first use and mixed bare dotted names with `path::Symbol` citations | Expanded acronyms on first use and normalized code references to `path::Symbol` | Satisfies technical writing standard requirement 1 and Check P Section 11.1 (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Adds the public `--no-auto-close` CLI option across `aw ipd finalize`, `aw ipd set`, and `aw set` (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`), adds `auto_close: bool = True` to `ipd_lifecycle.finalize` and `ipd_lifecycle.retire_orchestrator`, and produces `autoclose` evidence/data payloads consumed by sibling child `35qif-yar39`.
2. No. Does not modify the listed leak-sanitizer, git-commit, worktree-isolation, or sandbox modules directly, though it touches `ipd_lifecycle.py` lock boundaries and `status_set.py` `_offer_self_commit` path folding.
3. Moderate. Four execution items across three task groups touching five `scope_paths` (widened from four to add `agent_workflows/command_surface.py`; Order 03 of Set `autoclose`).
4. Yes. `scope_paths` in `.aw/records/meta/24miw-ken50.jsonl` explicitly lists all five modified/created files.
5. Yes. Running `autoclose` while holding finalize locks or inside `status_set`'s frozen `_meta_scan` cache, or forwarding a human-looking `--actor` into automated policy evaluation, would cause lock contention, stale-cache refusals, or false `CLOSURE_INVARIANT` refusals on manual `aw ipd finalize`.
- Selected tier: `complex` (questions 1 and 5 are yes, and `24miw-ken50` is Order 03 of Set `autoclose`, requiring full R1-R7 including cross-plan interface checks with `43nas-taz50`, `17kad-cid50`, and `35qif-yar39`).

AW-TIER: complex

### Step R1

- Checked: target plan `.aw/records/plans/pending/20261221-autoclose-03-24miw-ken50-wire-deterministic-auto-closeout-into-direct-aw-ipd-finalize.ipd.md` and `.aw/records/meta/24miw-ken50.jsonl`, backlog `.aw/records/backlog/graduated/20261219-autoclose-01-24nub-wum69-deterministic-agentless-backlog-and-spec-auto-clos.backlog.md`, reviewed Set `autoclose` orchestrator `43nas-taz50` and Order 02 `17kad-cid50`, sibling Order 04 `35qif-yar39`, `agent_workflows/ipd_lifecycle.py` (`finalize`, `retire_orchestrator`, `run_finalize`, `_run_finalize_impl`, `_finalize_transaction`, `FinalizeResult`, `EXIT_OK`, `companion-lane-staged`, `external-unversioned`, `acquire_finalize_lock` / `release_finalize_lock`), `agent_workflows/status_set.py` (`run_set_command`, `_has_retired_plans`, `_meta_scan.close()`, `_offer_self_commit`, `_delegate_plan_executed_to_finalize`), `agent_workflows/command_surface.py::COMMAND_INVENTORY` (`"ipd finalize"`, `"ipd set"`, `"set"`), `agent_workflows/lifecycle_policy.py::evaluate_transition`, and cited test files (`tests/test_orchestrator_retirement.py`, `tests/test_lifecycle_holder_gate.py`, `tests/test_command_surface_declarations.py`).
- Caught finalize-lock ordering and human-actor refusal (`PR-001`), `_meta_scan.close()` stale-cache hook placement (`PR-002`), and missing `command_surface.py` flag parity (`PR-003`).

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` (updated via `aw ipd scope set 24miw-ken50` to include `agent_workflows/command_surface.py`), `item_dependencies` (`executed:17kad-cid50`, matching `43nas-taz50`), `aw ipd lint --phase author --agent` and `--phase review-finalize --agent` (both `outcome: clean`, exit `0`, 0 findings), `IPD-Q502`, runtime-demonstration reachability, `## Deferred / out of scope` carrier (`35qif-yar39`), and `## Approval and execution gate`.
- Fixed `PR-004` (aligned scoped checks with `43nas-taz50`, completed execution contract with conditional runner vs. standalone finalize ownership).

### Step R3

- Checked (full form): lock-ordering safety (`release_finalize_lock` before `land_worktree_commit`, `PR-001`), honest automated actor attribution (`autoclose.DEFAULT_AUTOCLOSE_ACTOR`, preserving spec `96neb-muh63` Section 8.3 distinguishability, `PR-001`/`PR-002`), no surprise separate commits under `--no-commit` (`commit_mode="defer"` + `touched_paths` folding before `_offer_self_commit`), dry-run immutability (`apply=False` / `is_dry_run`), and fail-closed error containment so an already-committed finalize never reports false failure.

### Step R4

- Checked: correctness (`PR-001` lock ordering + git vs. non-git commit mode + automated actor; `PR-002` post-`_meta_scan.close()` hook placement), architecture (reuses `autoclose.run_autoclose_for_plan` with zero duplicated graph logic; keeps `command_surface.COMMAND_INVENTORY` synchronized in `PR-003`), anti-regression (`tests/test_orchestrator_retirement.py`, `tests/test_lifecycle_holder_gate.py`, `tests/test_command_surface_declarations.py`), KISS, right-sizing (4 focused E-items across 5 `scope_paths`, within `IPD-Z603` guidance), and `## Spec / documentation sync` (user docs cleanly owned by `35qif-yar39`).

### Step R5

- Checked: evaluated through all eight reviewer personas by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`. Architect and software-engineer personas caught the finalize-lock ordering hazard (`PR-001`), the `_meta_scan.close()` stale-cache bug (`PR-002`), and `command_surface.py` flag parity (`PR-003`); QA/QC and testing personas caught the human-looking `--actor` policy refusal (`PR-001`) and `aw set executed --no-auto-close` forwarding test (`PR-002`); novice and stakeholder personas caught the incomplete execution gate (`PR-004`) and unexpanded acronyms (`PR-005`).

### Step R6

- Checked: 4 E-items across 3 task groups touching 5 `scope_paths`, already cleanly decomposed as Order 03 of Set `autoclose`. All four items tightly couple the direct `aw ipd` lifecycle hooks with their `--no-auto-close` opt-out and behavioral tests.
- Split-Recommended: no

### Step R7

- Checked: cross-plan consistency across Set `autoclose` (`43nas-taz50` reviewed Order 00, `62gey-hos57` reviewed Order 01, `17kad-cid50` reviewed Order 02, `24miw-ken50` Order 03, `35qif-yar39` Order 04).
- Verified:
  - Depends on `executed:17kad-cid50`, consuming `autoclose.run_autoclose_for_plan` (`commit_mode="worktree"` and `"defer"`) and `autoclose.DEFAULT_AUTOCLOSE_ACTOR` defined in `17kad-cid50`.
  - Supplies `--no-auto-close` on `ipd finalize` and `auto_close: bool = True` on `ipd_lifecycle.retire_orchestrator`, which `35qif-yar39` E-01 passes from `runner_shared.driver_finalize` and `runner_shared.dispatch_orchestrator_item` to prevent double-closeout in managed lanes.
  - Validation commands align with reviewed orchestrator `43nas-taz50` (`aw check plans 24miw-ken50`, `aw sanitize --agent`).

### Step S5

- Checked: `## Open questions` (none open on `24miw-ken50`), `## Deferred / out of scope` carrier (`35qif-yar39`), and all five Round 1 findings (`PR-001`..`PR-005`).
- All five findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved by this review round (so `### Decisions` is omitted), and zero blocking human questions are emitted (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 updated `scope_paths` (adding `agent_workflows/command_surface.py` via `aw ipd scope set 24miw-ken50`), triggering a Pass 2 re-review check per `s6-rereview.md` Rule 1.
- Pass 2 verified every revised section against `17kad-cid50` (`DEFAULT_AUTOCLOSE_ACTOR`, `run_autoclose_for_plan`) and `35qif-yar39` (`--no-auto-close`, `auto_close=False`), verified all five `scope_paths` match `## Approval and execution gate` and `.aw/records/meta/24miw-ken50.jsonl`, and confirmed `aw ipd lint --phase review-finalize --agent` exits `0` (`outcome: clean`, 0 findings). No further pass is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Finalize lock ordering, non-git fallback, and human-actor policy refusal (R1/R3/R4) | `agent_workflows/ipd_lifecycle.py:6881,7264` (`try ... finally: release_finalize_lock`); `agent_workflows/lifecycle_policy.py:581` (`actor_is_human_looking`); `.aw/records/plans/pending/20261221-autoclose-03-24miw-ken50-wire-deterministic-auto-closeout-into-direct-aw-ipd-finalize.ipd.md` `E-01` | `E-01` ran `autoclose.run_autoclose_for_plan(..., actor=actor, commit_mode="worktree")` without specifying that finalize locks must be released first (risking lock contention with `land_worktree_commit`), without handling non-git / `external-unversioned` repos (`commit_mode="defer"`), and while forwarding the caller's `--actor` (causing `lifecycle_policy.evaluate_transition` to refuse human-initiated `aw ipd finalize` under spec `96neb-muh63` Section 8.3). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `E-01`, `## Project conventions`, `F-01`, `F-04`, `## Proposed changes`, and `V-01` to run `autoclose` AFTER `release_finalize_lock(...)`, choose `commit_mode="worktree"` for git-backed repos else `"defer"`, and always pass `autoclose.DEFAULT_AUTOCLOSE_ACTOR` (recommendation strength: `very strong`). |
| PR-002 | HIGH | IN-SCOPE | Stale `_meta_scan` cache read and non-automated default actor in `status_set.run_set_command` (R1/R4) | `agent_workflows/status_set.py:6414-6724` (`try ... finally: _meta_scan.close()`); `agent_workflows/status_set.py::policy_caller_is_automated`; `.aw/records/plans/pending/20261221-autoclose-03-24miw-ken50-wire-deterministic-auto-closeout-into-direct-aw-ipd-finalize.ipd.md` `E-02` | `E-02` placed the retirement auto-closeout hook immediately after `_has_retired_plans`, which sits inside `try ... finally: _meta_scan.close()`, so `autoclose` would read a stale `scan_once()` cache where the retired plan still appeared `pending`; `E-02` also forwarded `actor=actor` (`"aw set"`), which `policy_caller_is_automated` treats as non-automated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `## Project conventions`, `F-02`, `## Proposed changes`, and `V-02` to run `autoclose` AFTER `finally: _meta_scan.close()` and BEFORE `_offer_self_commit`, pass `actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR`, and forward `auto_close=not bool(getattr(args, "no_auto_close", False))` in `_delegate_plan_executed_to_finalize` (recommendation strength: `very strong`). |
| PR-003 | MEDIUM | UNDER-SCOPE | Missing `command_surface.py` declaration parity for `--no-auto-close` (R1/R2/R4) | `agent_workflows/command_surface.py::COMMAND_INVENTORY` (`"ipd finalize"`, `"ipd set"`, `"set"`); `tests/test_command_surface_declarations.py`; `.aw/records/plans/pending/20261221-autoclose-03-24miw-ken50-wire-deterministic-auto-closeout-into-direct-aw-ipd-finalize.ipd.md` `E-03` | `E-03` added `--no-auto-close` to `agent_workflows/cli.py` without declaring it in `agent_workflows/command_surface.py::COMMAND_INVENTORY` or including `agent_workflows/command_surface.py` in `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Goal`, `F-03`, `## Scope check`, `## Required tests / validation`, `V-03`, and `## Approval and execution gate` to declare `--no-auto-close` in `agent_workflows/command_surface.py::COMMAND_INVENTORY` and added `agent_workflows/command_surface.py` to `scope_paths` via `aw ipd scope set 24miw-ken50` (recommendation strength: `strong`). |
| PR-004 | MEDIUM | UNDER-SCOPE | Incomplete execution contract, unconditional `aw ipd finalize`, and bare `aw check` (R2/R7/S7) | `.aw/records/reviews/20261221-autoclose-00-43nas-taz50-coordinate-set-autoclose-for-deterministic-zero-agent-backlo.review.md` `PR-001`; `.aw/records/plans/pending/20261221-autoclose-03-24miw-ken50-wire-deterministic-auto-closeout-into-direct-aw-ipd-finalize.ipd.md` `E-04`, `## Required tests / validation`, `V-04`, `## Approval and execution gate` | `## Approval and execution gate` omitted the declared scope fence, honesty rule, never-push rule, and conditional runner vs. standalone finalize ownership (giving an unconditional `aw ipd finalize 24miw-ken50` instruction), and `E-04`/`V-04` demanded bare `aw check` exit code `0`, diverging from reviewed orchestrator `43nas-taz50`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate with the complete execution contract and aligned scoped checks (`aw check plans 24miw-ken50`, `aw sanitize --agent`) with `43nas-taz50` (recommendation strength: `strong`). |
| PR-005 | LOW | IN-SCOPE | First-use acronym expansion and canonical `path::Symbol` citations (Check P / Technical Writing) | `.aw/records/plans/pending/20261221-autoclose-03-24miw-ken50-wire-deterministic-auto-closeout-into-direct-aw-ipd-finalize.ipd.md` `## Goal`, `E-01`..`E-04`, `## Findings`; `.aw/system/workflows/technical-writing/technical-writing.md` requirement 1 | Acronyms (`CLI`, `IPD`, `LLM`) lacked first-use expansion, and several code references omitted `path::Symbol` form. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms on first use and normalized code references to `path::Symbol` form throughout (recommendation strength: `strong`). |

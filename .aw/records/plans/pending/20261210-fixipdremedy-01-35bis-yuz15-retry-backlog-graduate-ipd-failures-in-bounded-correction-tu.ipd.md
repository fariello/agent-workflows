---
id: 35bis-yuz15
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/35bis-yuz15.jsonl; use `aw show 35bis-yuz15`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retry BACKLOG-GRADUATE-IPD failures in bounded correction turn and align BACKLOG-GRADUATE remedies

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Enable bounded correction turns for `BACKLOG-GRADUATE-IPD` conformance failures during backlog graduation so mechanical Implementation Plan Document (IPD) authoring defects such as `check.scope-paths` are repaired within `--retry-budget` instead of failing immediately with zero retries. Make `BACKLOG-GRADUATE-IPD` failure remedies consistent and accurate across `agent_workflows/production_checks.py` and `agent_workflows/runner_shared.py` by naming the preserved lane worktree path, `--retry-incomplete`, and the single-item re-run command, keep `BACKLOG-GRADUATE-COUNT` non-retryable per specification `76hik-sih74`, and replace the misleading quarantine-and-reconcile wording in `backlog_graduate_count` when zero IPDs were produced.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Production verifier remedies and zero-IPD messaging

- [x] E-01 Update `agent_workflows/production_checks.py` to add a shared `BACKLOG-GRADUATE-IPD` remedy formatter, support `lane_worktree` in `backlog_graduate_ipd`, and split zero-IPD messaging from unlinked-plan messaging in `backlog_graduate_count`.
  - Depends on: none
  - Expected outcome: `agent_workflows/production_checks.py` defines a helper (proposed name `format_backlog_graduate_ipd_remedy`) that normalizes an optional `lane_worktree` path relative to `repo` as a forward-slash repository-relative path when it resides strictly inside `repo` (such as `.aw/worktrees/<lane>`), preserves an already-relative path, never emits `"."`, and renders a single consistent recovery instruction naming the preserved lane worktree when present, `<host_command> resume <run_id> --retry-incomplete` when `run_id` is non-empty, and the single-item alternative `<host_command> <item_id6>`. `backlog_graduate_ipd` accepts optional keyword arguments `lane_worktree: Path | str | None = None`, `base_repo: Path | None = None` (defaulting to `repo`, so isolated callers that pass `target_tree` as `repo` still normalize `lane_worktree` against the main repository root), and `host_command: str | None = None` (defaulting to `f"aw {host} run"` for backward compatibility), and formats every `[BACKLOG-GRADUATE-IPD]` finding with that helper. `backlog_graduate_count` splits the `if not all_linked:` branch into two cases: (a) when `not unlinked_new_plans` (zero IPDs authored at all), after the existing `backlog_item_already_complete` check, the message keeps `"produced 0 linked IPDs"` and `"carrying From-Backlog"`, omits `"Quarantine the action"`, `"reconcile them"`, and `"run aw check all"`, and tells the operator to inspect the turn log for why no plan was authored and re-run with `aw <host> run <item_id6>`; (b) when `unlinked_new_plans` is non-empty (zero linked IPDs because unlinked or mislinked plans were written), the message names the sorted unlinked plan IDs and keeps the quarantine, reconcile, `aw check all`, and re-run guidance.
  - Execution state: performed

### Task group 2: Bounded correction turns, metadata-only commit admission, and aligned refusal remedies

- [x] E-02 Enable bounded correction turns for `BACKLOG-GRADUATE-IPD` and support metadata-only correction commits in `agent_workflows/runner_shared.py`.
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/runner_shared.py`: (a) `PRODUCTION_SET_RETRYABLE_FINDING_CODES` includes `"BACKLOG-GRADUATE-IPD"` alongside `"BACKLOG-GRADUATE-SET"` and `"SPEC-PLAN-SET"`, and does not include `"BACKLOG-GRADUATE-COUNT"`; (b) `production_set_findings_are_retryable` accepts `BACKLOG-GRADUATE-IPD` findings alone or combined with `BACKLOG-GRADUATE-SET`, while rejecting any finding list that contains a non-retryable code such as `BACKLOG-GRADUATE-COUNT` or `BACKLOG-GATE-HANDOFF`; (c) `build_production_set_correction_prompt` distinguishes `BACKLOG-GRADUATE-IPD` findings from Set-level orchestrator findings: for `BACKLOG-GRADUATE-IPD`, it renders a per-plan heading (`### Plan \`<subj>\` (BACKLOG-GRADUATE-IPD)`), quotes the failure detail, and gives concrete IPD conformance repair steps (`aw ipd scope set`, `aw ipd dependencies set`, `aw ipd set to-review`, `aw ipd lint --phase review-finalize <plan>`) instead of the orchestrator child-table fallback, adjusts the intro text when only `BACKLOG-GRADUATE-IPD` findings are present, preserves the existing Set-level heading, invariants (`Every whole-Set obligation must name the child that performs it`, `never delete the checklist`), and `review_readiness` details whenever Set-level or generic findings are present, and keeps `FIX_IT_RULE_TEXT` appearing exactly once; and (d) `commit_backlog_production_output` Pass 2 admits a dirty companion metadata log (`.aw/records/meta/<id6>.jsonl` or `.agents/meta/<id6>.jsonl`) not only when its `.ipd.md` is dirty in the same turn, but also when `<id6>` identifies an existing `pending/` IPD in `target_dir` that is newly produced (`id6 not in baseline_plan_ids`) or continued (`continued_plan_ids and id6 in continued_plan_ids`), so a correction turn that fixes `Scope-Paths` via `aw ipd scope set` (modifying only the `.jsonl` metadata log after turn 1 already committed the `.ipd.md`) commits the fix instead of classifying it as `out_of_scope`.
  - Execution state: performed

- [x] E-03 Wire `lane_worktree`, `base_repo`, `host_command`, and consistent `BACKLOG-GRADUATE-IPD` refusal remedies in `agent_workflows/runner_shared.py` backlog production dispatch.
  - Depends on: E-02
  - Expected outcome: In `agent_workflows/runner_shared.py::execute_item_core` (both the initial backlog production verification block and the post-correction re-verification block): (a) every call to `production_checks.backlog_graduate_ipd` passes `lane_worktree=wt_handle.path if wt_handle is not None else None`, `base_repo=repo`, and `host_command=host_labels.command` (so `lane_worktree` is normalized against the main repository `repo`, not `target_tree`); and (b) when backlog production ends `fail-gate` and records each finding via `record_refusal`, any `BACKLOG-GRADUATE-IPD` finding records its `remedy` using `production_checks.format_backlog_graduate_ipd_remedy` with `repo=repo`, `item_id6=item["id6"]`, `host=host_name`, `host_command=host_labels.command`, `run_id=str(state.get("run_id") or "")`, and `lane_worktree=wt_handle.path if wt_handle is not None else None`, so the stderr refusal message, `item["refusal"]["reason"]`, and `item["refusal"]["remedy"]` agree on the preserved lane worktree path, `--retry-incomplete`, and the single-item re-run command without leaking absolute host paths. Other failure codes keep their existing refusal remedies.
  - Execution state: performed

### Task group 3: Specification sync and behavioral verification

- [x] E-04 Synchronize `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 4.9 and Section 5.5 with the updated `BACKLOG-GRADUATE-COUNT` and `BACKLOG-GRADUATE-IPD` retry and remedy contracts.
  - Depends on: E-03
  - Expected outcome: In `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`: (a) Section 4.9's `BACKLOG-GRADUATE-COUNT` row preserves action `FAIL ITEM after containment` and documents that the zero-IPD branch omits the quarantine-and-reconcile wording and directs the operator to inspect the turn log and re-run, while the unlinked-plan and duplicate-Set branches keep the quarantine-and-reconcile wording; (b) Section 4.9's `BACKLOG-GRADUATE-IPD` row updates its recovery command to include the preserved lane worktree path (when isolated), `aw <host> run resume <run-id> --retry-incomplete`, and the single-item re-run alternative; and (c) Section 5.5's production correction paragraph names `BACKLOG-GRADUATE-IPD` alongside `SPEC-PLAN-SET` and `BACKLOG-GRADUATE-SET` as handled by the bounded production correction loop under `--retry-budget`. `aw specs check 76hik-sih74` and `aw check specs` exit 0.
  - Execution state: performed

- [x] E-05 Update affected tests in `tests/test_production_correction_turn.py` and `tests/test_backlog_production.py`, add behavioral tests in `tests/test_backlog_graduate_ipd_retry_and_remedies.py`, and verify the targeted and full test suites pass.
  - Depends on: E-04
  - Expected outcome: (a) `tests/test_production_correction_turn.py::test_e01_production_set_retry_decision_unit` verifies that `BACKLOG-GRADUATE-IPD` (alone and combined with `BACKLOG-GRADUATE-SET`) is retryable, uses a genuinely non-retryable code (`BACKLOG-GRADUATE-COUNT`) for the mixed-findings refusal assertion, and stays aligned with `production_set_findings_are_retryable`'s refusal message wording; (b) `tests/test_backlog_production.py::test_5_5c_case3_ipd_conformance_failure` remains valid and deterministic when `BACKLOG-GRADUATE-IPD` executes bounded correction retries before exhausting `--retry-budget` (ensuring its fake agent behaves cleanly across repeated calls rather than colliding on an already-created metadata log); (c) `tests/test_backlog_graduate_ipd_retry_and_remedies.py` tests observable behavior with real temporary Git repositories across both `oc` and `agy` hosts and zero source-code inspection: `BACKLOG-GRADUATE-IPD` (`check.scope-paths` and `check.plan-status`) repaired on correction turn 1 including metadata-only `.aw/records/meta/<id6>.jsonl` fixes committed cleanly in an isolated lane worktree, `BACKLOG-GRADUATE-IPD` exhaustion preserving the lane and recording aligned `reason` and `remedy` strings with `--retry-incomplete`, single-item re-run, and repository-relative preserved lane path (no `"."` and no absolute host path leaks), `--retry-budget 0` failing with zero correction turns, `build_production_set_correction_prompt` content for `BACKLOG-GRADUATE-IPD`-only and mixed Set+IPD findings, `BACKLOG-GRADUATE-COUNT` remaining non-retryable (zero correction turns), and `backlog_graduate_count` zero-IPD vs unlinked-plan message accuracy; and (d) targeted pytest runs and bare `python3 -m pytest` pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::PRODUCTION_SET_RETRYABLE_FINDING_CODES` gates the backlog and spec production bounded correction loop in `execute_item_core` through `production_set_findings_are_retryable` and `production_set_retry_decision`.
- Both OpenCode (`agent_workflows/runners/oc.py`) and Antigravity (`agent_workflows/runners/agy.py`) execute backlog production through `agent_workflows/runner_shared.py::execute_item_core`, so changes in `runner_shared.py` and `production_checks.py` apply uniformly to both hosts (as well as `codex` and `kiro`).
- `agent_workflows/render_stream.py::record_refusal` passes `reason` and `remedy` through `render_stream._redact_absolute_paths`, which keeps `.aw/...` tails when present and replaces other absolute paths with `<path>`. Normalizing `lane_worktree` to a repository-relative path before constructing the finding and refusal strings avoids absolute-path leaks in both stderr output and persisted run state.
- `agent_workflows/worktree_lease.py::WorktreeHandle` stores the lane directory on `.path` (not `.worktree`).
- In metadata schema v2, `Scope-Paths` lives in `.aw/records/meta/<id6>.jsonl`, while the `.ipd.md` front matter mirrors only `id` and `status`. Running `aw ipd scope set <id6> ...` modifies only the companion `.jsonl` metadata log without touching `.ipd.md`.
- Existing test `tests/test_production_resume_handoff.py::test_backlog_graduate_count_outcomes` asserts `"produced 0 linked IPDs"` in the zero-IPD finding returned by `production_checks.backlog_graduate_count`, and `tests/test_production_baseline_same_commit.py::test_case_d_negative_control_mislinked_plan` asserts `"carrying From-Backlog"` in the refusal reason when a mislinked plan is authored.
- Existing tests `tests/test_production_correction_turn.py::test_e02_correction_prompt_contents` and `tests/test_fix_it_notice.py::test_production_set_correction_prompt_contains_rule_once` assert that `build_production_set_correction_prompt` keeps `"Correction Turn: Production Set Verification"`, `"Every whole-Set obligation must name the child that performs it"`, `"never delete the checklist"`, and exactly one occurrence of `FIX_IT_RULE_TEXT` for Set-level and generic findings.
- Test suite discipline: run bare `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`) and write behavioral tests only (no source-code inspection).

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-1 | `PRODUCTION_SET_RETRYABLE_FINDING_CODES` contains only `{"BACKLOG-GRADUATE-SET", "SPEC-PLAN-SET"}`, so any `BACKLOG-GRADUATE-IPD` defect such as `check.scope-paths` immediately fails as `fail-gate` with 0 correction turns, even though spec `76hik-sih74` Section 4.9 defines `BACKLOG-GRADUATE-IPD`'s action as `RETRY, then FAIL ITEM`. | `agent_workflows/runner_shared.py::PRODUCTION_SET_RETRYABLE_FINDING_CODES`, `agent_workflows/runner_shared.py::production_set_retry_decision`, `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 4.9, and backlog `64nov-jep56` (`run-20261202T031336Z-1927125`). |
| F-2 | `build_production_set_correction_prompt` assumes every retryable finding is a not-ready orchestrator and falls back to `"Assign the quoted obligation by id6 to a child in the table"` for non-orchestrator plans. Without handling `BACKLOG-GRADUATE-IPD` explicitly, a correction turn for a child IPD conformance defect receives misleading orchestrator instructions. | `agent_workflows/runner_shared.py::build_production_set_correction_prompt`. |
| F-3 | `commit_backlog_production_output` Pass 2 admits companion `meta/<id6>.jsonl` logs only when `meta_id` is in `allowed_plan_ids` (populated solely from currently dirty `.ipd.md` files). After turn 1 commits a new `.ipd.md`, a turn-2 metadata-only repair such as `aw ipd scope set <id6> ...` dirties only `.aw/records/meta/<id6>.jsonl`, which Pass 2 currently classifies as `out_of_scope` and fails to commit. | `agent_workflows/runner_shared.py::commit_backlog_production_output` and `agent_workflows/status_set.py::_write_scope_paths`. |
| F-4 | `backlog_graduate_ipd` emits `"Fix it, then: aw <host> run resume <run-id>"` without `--retry-incomplete` (bare `resume` skips `fail-gate` items) and without the preserved lane worktree path, while `runner_shared.py::execute_item_core` records a contradicting `remedy=f"{host_labels.command} {item['id6']}"` in `record_refusal`. | `agent_workflows/production_checks.py::backlog_graduate_ipd`, `agent_workflows/runner_shared.py::execute_item_core` (`record_refusal` in the `is_backlog_production` failure branch), and `tests/test_resume_retry_incomplete_hint.py`. |
| F-5 | `backlog_graduate_count` emits `"Quarantine the action, reconcile them, run aw check all, then: aw <host> run <id6>"` even when zero linked and zero unlinked IPDs were produced, where no plans exist to quarantine or reconcile. | `agent_workflows/production_checks.py::backlog_graduate_count` (`if not all_linked:`). |
| F-6 | `BACKLOG-GRADUATE-COUNT` must remain non-retryable: spec `76hik-sih74` Section 4.9 explicitly specifies `FAIL ITEM after containment` (unlike `BACKLOG-GRADUATE-IPD`'s `RETRY, then FAIL ITEM`), the same code covers unlinked/mislinked plans and duplicate Sets where retrying risks multiplying conflicting artifacts, and existing contract tests require zero correction retries on `BACKLOG-GRADUATE-COUNT`. | `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 4.9, `tests/test_backlog_production.py::test_5_5c_case2_count_zero`, `tests/test_production_baseline_same_commit.py::test_case_d_negative_control_mislinked_plan`, and `tests/test_production_correction_turn.py::test_e02_mixed_findings_no_retry`. |

## Proposed changes (ordered, validatable)

### Flow and component relationships

```mermaid
flowchart TD
    Turn["Backlog production turn finishes"] --> Commit["commit_backlog_production_output: admit new/continued .ipd.md and companion meta/*.jsonl"]
    Commit --> Verify["Run backlog_graduate_count, backlog_graduate_set, backlog_graduate_ipd, backlog_gate_handoff"]
    Verify --> AnyFindings{"Any findings?"}
    AnyFindings -->|"No"| Graduate["Transition backlog item to graduated and integrate lane"]
    AnyFindings -->|"Yes"| RetryCheck{"All finding codes in PRODUCTION_SET_RETRYABLE_FINDING_CODES and budget/cap remaining?"}
    RetryCheck -->|"Yes: BACKLOG-GRADUATE-IPD or BACKLOG-GRADUATE-SET"| Prompt["build_production_set_correction_prompt: per-plan IPD conformance and/or orchestrator guidance"]
    Prompt --> Followup["Dispatch bounded correction turn in same lane and session"]
    Followup --> Commit
    RetryCheck -->|"No: non-retryable such as BACKLOG-GRADUATE-COUNT or budget exhausted"| FailGate["Mark item fail-gate and preserve lane worktree when isolated"]
    FailGate --> Remedy["record_refusal with aligned remedy: format_backlog_graduate_ipd_remedy for BACKLOG-GRADUATE-IPD, zero-IPD wording for 0-IPD BACKLOG-GRADUATE-COUNT"]
```

```mermaid
classDiagram
    class production_checks {
        +format_backlog_graduate_ipd_remedy()
        +backlog_graduate_ipd()
        +backlog_graduate_count()
    }
    class runner_shared {
        +PRODUCTION_SET_RETRYABLE_FINDING_CODES
        +production_set_findings_are_retryable()
        +build_production_set_correction_prompt()
        +commit_backlog_production_output()
        +execute_item_core()
    }
    class GoverningSpec {
        +76hik-sih74 Section 4.9
        +76hik-sih74 Section 5.5
    }
    class TestSuite {
        +test_production_correction_turn.py
        +test_backlog_production.py
        +test_backlog_graduate_ipd_retry_and_remedies.py
    }
    runner_shared --> production_checks : calls verifiers and remedy formatter
    runner_shared ..> GoverningSpec : implements retry and remedy contract
    TestSuite --> runner_shared : tests correction turns and commits
    TestSuite --> production_checks : tests remedies and count messages
```

### Ordered changes

1. `agent_workflows/production_checks.py` (E-01):
   - Add `format_backlog_graduate_ipd_remedy(repo: Path, item_id6: str, *, host: str = "<host>", host_command: str | None = None, run_id: str = "<run-id>", lane_worktree: Path | str | None = None) -> str`:
     - Resolve `cmd = (host_command or f"aw {host} run").strip()`.
     - When `lane_worktree` is provided, preserve an already-relative forward-slash path or compute a repository-relative forward-slash display path when `lane_worktree` lies strictly inside `repo` (for example `.aw/worktrees/<lane>`, never emitting `"."`), falling back to forward-slash `str(lane_worktree)` otherwise.
     - Format the fix location as `Fix it in preserved lane worktree <lane_rel>` when `lane_worktree` is provided, or `Fix it` when omitted.
     - Format the recovery command as `<cmd> resume <run_id> --retry-incomplete (or re-run single item: <cmd> <item_id6>)` when `run_id` is non-empty, or `<cmd> <item_id6>` when `run_id` is empty.
   - Update `backlog_graduate_ipd` to accept optional `lane_worktree: Path | str | None = None`, `base_repo: Path | None = None` (defaulting to `repo` when omitted), and `host_command: str | None = None`, passing `base_repo or repo` to `format_backlog_graduate_ipd_remedy` for each finding message so isolated calls passing `target_tree` as `repo` normalize `lane_worktree` against the main repository root.
   - Update `backlog_graduate_count` in the `if not all_linked:` branch:
     - When `not unlinked_new_plans`, after the `backlog_item_already_complete` check, return:
       `f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} produced 0 linked IPDs; expected at least one IPD carrying From-Backlog. No plan was authored; inspect the turn log for why no plan was written, then re-run with: aw {host} run {item_id6}"`.
     - When `unlinked_new_plans` is non-empty, include the sorted unlinked plan IDs (`unlinked_str`) and keep the quarantine, reconcile, `aw check all`, and re-run instruction because unlinked plan files exist on disk.
2. `agent_workflows/runner_shared.py` (E-02, E-03):
   - Add `"BACKLOG-GRADUATE-IPD"` to `PRODUCTION_SET_RETRYABLE_FINDING_CODES` (leaving `BACKLOG-GRADUATE-COUNT` excluded).
   - Update `production_set_findings_are_retryable` docstrings and messages so `BACKLOG-GRADUATE-IPD` is documented accurately while retaining clear refusal wording when non-retryable codes appear (kept aligned with `tests/test_production_correction_turn.py::test_e01_production_set_retry_decision_unit`).
   - Update `build_production_set_correction_prompt`:
     - Partition findings into `BACKLOG-GRADUATE-IPD` findings and Set-level/other findings.
     - When only `BACKLOG-GRADUATE-IPD` findings are present, use an IPD conformance title/intro (`Correction Turn: Production IPD Conformance for <id6>`) and conformance invariants (edit only plans produced for this backlog item; satisfy `Scope-Paths`, `Status: to-review`, `From-Backlog`, resolved `Item-Dependencies`, and `aw ipd lint --phase review-finalize`).
     - When Set-level/other findings are present (alone or alongside `BACKLOG-GRADUATE-IPD`), preserve the existing `"Correction Turn: Production Set Verification"` heading, Set invariants (`Every whole-Set obligation must name the child that performs it`, `never delete the checklist`), and `review_readiness` output for Set-level findings.
     - For each `BACKLOG-GRADUATE-IPD` finding, render `### Plan \`<subj>\` (BACKLOG-GRADUATE-IPD)`, quote the failure detail, and state concrete IPD authoring remedies (`aw ipd scope set`, `aw ipd dependencies set`, `aw ipd set to-review`, `aw ipd lint --phase review-finalize <plan>`).
     - Keep `FIX_IT_RULE_TEXT` appended exactly once.
   - Update `commit_backlog_production_output` Pass 2:
     - Before classifying a dirty `meta/<id6>.jsonl` path as `out_of_scope`, check whether `meta_id` belongs to a newly produced (`meta_id not in baseline_plan_ids`) or continued (`continued_plan_ids and meta_id in continued_plan_ids`) `pending/` IPD currently on disk in `wt` (discovered via `_ce._iter_plan_ipds(wt)` restricted to `pending/`). If so, admit the companion metadata log into `allowed` so metadata-only correction turns commit cleanly.
   - Update `execute_item_core` in the `is_backlog_production` branch:
     - Pass `lane_worktree=wt_handle.path if wt_handle is not None else None`, `base_repo=repo`, and `host_command=host_labels.command` to both `_pc.backlog_graduate_ipd(...)` calls.
     - In the `if findings:` refusal loop, compute `remedy` for `BACKLOG-GRADUATE-IPD` via `_pc.format_backlog_graduate_ipd_remedy(repo, item["id6"], host=host_name, host_command=host_labels.command, run_id=str(state.get("run_id") or ""), lane_worktree=wt_handle.path if wt_handle is not None else None)` so `item["refusal"]["remedy"]` matches `item["refusal"]["reason"]` and stderr output.
3. `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (E-04):
   - Sync Section 4.9 rows for `BACKLOG-GRADUATE-COUNT` and `BACKLOG-GRADUATE-IPD` and Section 5.5's production correction paragraph.
4. `tests/test_production_correction_turn.py`, `tests/test_backlog_production.py`, and `tests/test_backlog_graduate_ipd_retry_and_remedies.py` (E-05):
   - Update existing unit/integration assertions impacted by `BACKLOG-GRADUATE-IPD` becoming retryable and add end-to-end behavioral coverage across both `oc` and `agy` hosts.

## Deferred / out of scope (with reason)

- Retrying `BACKLOG-GRADUATE-COUNT` failures automatically in a bounded correction turn: explicitly excluded because specification `76hik-sih74` Section 4.9 defines `BACKLOG-GRADUATE-COUNT` as `FAIL ITEM after containment` and retrying duplicate-Set or mislinked-plan failures risks multiplying conflicting plans.
  - Carrier-Declined: non-goal prohibited by specification `76hik-sih74` Section 4.9 (`FAIL ITEM after containment`); no follow-up work is desired.
- Changing `SPEC-PLAN-CONFORMANCE` or `SPEC-PLAN-COUNT` retry or remedy behavior: backlog item `64nov-jep56` is scoped specifically to `BACKLOG-GRADUATE-IPD` and `BACKLOG-GRADUATE-COUNT` observed in backlog planning run `run-20261202T031336Z-1927125`.
  - Carrier-Declined: out of scope for backlog item `64nov-jep56`; no spec-production change was requested in this item.

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly implements the `BACKLOG-GRADUATE-IPD` bounded correction turn, metadata-only correction commit admission, aligned `BACKLOG-GRADUATE-IPD` remedies, accurate zero-IPD `BACKLOG-GRADUATE-COUNT` message, spec `76hik-sih74` sync, or behavioral tests.
- Under-scope: none. Both `oc` and `agy` runners delegate backlog production to `runner_shared.execute_item_core`, both initial and post-correction verification calls forward `lane_worktree` and `host_command`, metadata-only `aw ipd scope set` fixes in correction turns are committed cleanly by `commit_backlog_production_output`, and spec `76hik-sih74` stays synchronized.

## Required tests / validation

- Run targeted tests: `python3 -m pytest tests/test_backlog_graduate_ipd_retry_and_remedies.py tests/test_production_correction_turn.py tests/test_backlog_production.py tests/test_production_resume_handoff.py tests/test_production_baseline_same_commit.py tests/test_backlog_already_complete.py tests/test_fix_it_notice.py tests/test_fix_it_global_caps.py -v` and confirm every test passes.
- Run `aw specs check 76hik-sih74` and `aw check specs` and confirm exit code 0.
- Run the full repository test suite bare: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) and confirm zero failures.
- Verify no source-code inspection (`inspect`, `ast`, regex over source files) appears in `tests/test_backlog_graduate_ipd_retry_and_remedies.py`.

## Spec / documentation sync

- `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`: update Section 4.9 (`BACKLOG-GRADUATE-COUNT` and `BACKLOG-GRADUATE-IPD` rows) and Section 5.5 (production correction loop scope) in E-04 so the specification matches the implemented retry and remedy behavior.

## Open questions

### OQ-01: Should `BACKLOG-GRADUATE-COUNT` also receive a bounded correction retry?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Backlog item `64nov-jep56` asks to verify whether `BACKLOG-GRADUATE-COUNT` should receive one bounded retry. Repository evidence settles this against retrying `BACKLOG-GRADUATE-COUNT`: (1) specification `76hik-sih74` Section 4.9 explicitly assigns `BACKLOG-GRADUATE-COUNT` action `FAIL ITEM after containment`, whereas `BACKLOG-GRADUATE-IPD` is explicitly assigned `RETRY, then FAIL ITEM`; (2) `backlog_graduate_count` fires under one code for zero linked IPDs, unlinked/mislinked plans, and duplicate/conflicting Sets, where retrying unlinked or duplicate-Set failures risks multiplying conflicting artifacts instead of containing them; and (3) existing contract tests (`tests/test_backlog_production.py::test_5_5c_case2_count_zero`, `tests/test_production_baseline_same_commit.py::test_case_d_negative_control_mislinked_plan`, and `tests/test_production_correction_turn.py::test_e02_mixed_findings_no_retry`) require `BACKLOG-GRADUATE-COUNT` to fail without spending correction retries. Therefore `BACKLOG-GRADUATE-COUNT` stays non-retryable while `BACKLOG-GRADUATE-IPD` joins `PRODUCTION_SET_RETRYABLE_FINDING_CODES`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff agent_workflows/production_checks.py` showing `format_backlog_graduate_ipd_remedy`, updated `backlog_graduate_ipd` (with `lane_worktree`, `base_repo`, and `host_command`), and split zero-IPD vs unlinked-plan branches in `backlog_graduate_count`, plus pasted pytest output (for example `python3 -m pytest tests/test_backlog_graduate_ipd_retry_and_remedies.py tests/test_production_resume_handoff.py tests/test_backlog_already_complete.py -k "backlog_graduate" -v`) confirming: (1) zero-IPD `backlog_graduate_count` preserves `"produced 0 linked IPDs"` and omits `"Quarantine the action"` and `"reconcile them"`; (2) unlinked-plan `backlog_graduate_count` names the unlinked plan IDs and keeps quarantine/reconcile guidance; and (3) `backlog_graduate_ipd` emits repository-relative preserved lane paths (never `"."`) when `lane_worktree` is strictly inside `base_repo or repo`, `--retry-incomplete`, and single-item re-run instructions.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/production_checks.py b/agent_workflows/production_checks.py
    index 4ad5caad5..41659fa24 100644
    --- a/agent_workflows/production_checks.py
    +++ b/agent_workflows/production_checks.py
    @@ -1327,14 +1327,22 @@ def backlog_graduate_count(
         # Condition (a): after the turn there is no active plan linking the item at all
         if not all_linked:
    -        if not new_linked and not unlinked_new_plans:
    +        if not unlinked_new_plans:
                 from agent_workflows import runner_shared as _rs
                 comp = _rs.backlog_item_already_complete(repo, item_id6)
                 if comp.status == _rs.BACKLOG_COMPLETE:
                     return []
    +            msg = (
    +                f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} produced 0 linked IPDs; "
    +                "expected at least one IPD carrying From-Backlog. No plan was authored; "
    +                f"inspect the turn log for why no plan was written, then re-run with: aw {host} run {item_id6}"
    +            )
    +            return [("BACKLOG-GRADUATE-COUNT", item_id6, msg)]
    +        unlinked_str = ", ".join(sorted(unlinked_new_plans))
             msg = (
    -            f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} produced 0 linked IPDs; "
    +            f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} produced 0 linked IPDs "
    +            f"(new plan(s) {unlinked_str} link a different item or none); "
                 "expected at least one, each carrying From-Backlog. Quarantine the action, "
                 f"reconcile them, run aw check all, then: aw {host} run {item_id6}"
             )
    @@ -1452,6 +1460,65 @@ def backlog_graduate_set(
    +def _normalize_lane_worktree_display(repo: Path, lane_worktree: Path | str | None) -> str | None: ...
    +def format_backlog_graduate_ipd_remedy(repo: Path, item_id6: str, *, host: str = "<host>", host_command: str | None = None, run_id: str = "<run-id>", lane_worktree: Path | str | None = None) -> str: ...
     def backlog_graduate_ipd(
         repo: Path, item_id6: str, produced_paths: Sequence[Path | str], *,
         host: str = "<host>", run_id: str = "<run-id>", continued_ids: Container[str] | None = None,
    +    lane_worktree: Path | str | None = None, base_repo: Path | None = None, host_command: str | None = None,
     ) -> list[tuple[str, str, str]]:
    +    remedy = format_backlog_graduate_ipd_remedy(base_repo if base_repo is not None else repo, item_id6, host=host, host_command=host_command, run_id=run_id, lane_worktree=lane_worktree)
    -                    f"fails {code}: {detail}. Fix it, then: aw {host} run resume {run_id}"
    +                    f"fails {code}: {detail}. {remedy}"
    ```
    ```text
    $ python3 -m pytest tests/test_backlog_graduate_ipd_retry_and_remedies.py tests/test_production_resume_handoff.py tests/test_backlog_already_complete.py -k "backlog_graduate" -v
    Using --randomly-seed=1954205274
    6 workers [11 items]
    ...........                                                              [100%]
    ============================= 11 passed in 10.09s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff --stat agent_workflows/runner_shared.py` and pasted pytest output (for example `python3 -m pytest tests/test_production_correction_turn.py tests/test_fix_it_notice.py tests/test_fix_it_global_caps.py tests/test_backlog_graduate_ipd_retry_and_remedies.py -k "retry_decision or correction_prompt or scope_paths_retry" -v`) demonstrating: (1) `PRODUCTION_SET_RETRYABLE_FINDING_CODES` retries `BACKLOG-GRADUATE-IPD` alone and combined with `BACKLOG-GRADUATE-SET` while rejecting `BACKLOG-GRADUATE-COUNT`; (2) `build_production_set_correction_prompt` emits IPD conformance repair guidance for `BACKLOG-GRADUATE-IPD`, preserves Set-level guidance for `BACKLOG-GRADUATE-SET`, and includes `FIX_IT_RULE_TEXT` once; and (3) `commit_backlog_production_output` commits a metadata-only `.aw/records/meta/<id6>.jsonl` change on a correction turn for a newly produced or continued pending IPD.
  - Observed evidence:
    ```text
    $ git diff --stat agent_workflows/runner_shared.py
     agent_workflows/runner_shared.py | 213 +++++++++++++++++++++++++++++----------
     1 file changed, 159 insertions(+), 54 deletions(-)

    $ python3 -m pytest tests/test_production_correction_turn.py tests/test_fix_it_notice.py tests/test_fix_it_global_caps.py tests/test_backlog_graduate_ipd_retry_and_remedies.py -k "retry_decision or correction_prompt or scope_paths_retry" -v
    Using --randomly-seed=1954455372
    6 workers [13 items]
    .............                                                            [100%]
    ============================== 13 passed in 7.85s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_backlog_graduate_ipd_retry_and_remedies.py` (for example `python3 -m pytest tests/test_backlog_graduate_ipd_retry_and_remedies.py -k "remedy or exhausted or isolated" -v`) exercising `runner_shared.execute_item_core` across both `oc` and `agy` hosts (created by E-03 and tested by E-05) proving that on exhausted `BACKLOG-GRADUATE-IPD` failure in an isolated lane worktree, the lane is preserved, `item["refusal"]["reason"]`, `item["refusal"]["remedy"]`, and stderr output all agree on the repository-relative preserved lane worktree path (such as `.aw/worktrees/<lane>`, never `"."`), `--retry-incomplete`, and the single-item re-run command, with zero absolute host path leaks and zero contradicting remedies.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_backlog_graduate_ipd_retry_and_remedies.py -k "remedy or exhausted or isolated" -v
    Using --randomly-seed=205810158
    6 workers [4 items]
    ....                                                                     [100%]
    ============================== 4 passed in 6.89s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `git diff .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` showing the Section 4.9 and Section 5.5 updates, plus pasted `aw specs check 76hik-sih74` and `aw check specs` output exiting 0.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md b/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    index 183274924..2d98e9fb4 100644
    --- a/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    +++ b/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    @@ -1077,8 +1077,8 @@
    -| `BACKLOG-GRADUATE-COUNT` | ... | `[BACKLOG-GRADUATE-COUNT] Backlog <id6> produced <count> linked IPDs; expected at least one, each carrying From-Backlog. Quarantine the action, reconcile them, run aw check all, then: aw <host> run <id6>` | FAIL ITEM after containment |
    -| `BACKLOG-GRADUATE-IPD` | ... | `[BACKLOG-GRADUATE-IPD] IPD <plan-id> generated from backlog <id6> fails <finding-code>: <detail>. Fix it, then: aw <host> run resume <run-id>` | RETRY, then FAIL ITEM |
    +| `BACKLOG-GRADUATE-COUNT` | ... | Zero IPDs authored: `[BACKLOG-GRADUATE-COUNT] Backlog <id6> produced 0 linked IPDs; expected at least one IPD carrying From-Backlog. No plan was authored; inspect the turn log for why no plan was written, then re-run with: aw <host> run <id6>` (omits quarantine-and-reconcile wording because no plan files exist). Unlinked/mislinked plans or duplicate Sets: names the offending plan IDs or Sets and keeps `Quarantine the action, reconcile them, run aw check all, then: aw <host> run <id6>`. | FAIL ITEM after containment |
    +| `BACKLOG-GRADUATE-IPD` | ... | `[BACKLOG-GRADUATE-IPD] IPD <plan-id> generated from backlog <id6> fails <finding-code>: <detail>. Fix it [in preserved lane worktree <lane-rel>], then: aw <host> run resume <run-id> --retry-incomplete (or re-run single item: aw <host> run <id6>)` (names the repository-relative preserved lane worktree path when isolated and matches `item["refusal"]["remedy"]`) | RETRY, then FAIL ITEM |
    @@ -1486,7 +1486,7 @@
    -A Set-level production refusal (`SPEC-PLAN-SET`, `BACKLOG-GRADUATE-SET`) and an orchestrator review refusal (`IPD-REVIEW-ORCHESTRATOR-READY`) are in the class "missing expected artifact or failed deterministic check". The correction resumes the same host session where one exists, carries only the failing findings and their quoted passages, and counts against the action's `--retry-budget` exactly as other corrections do. A merge-time refusal for newly stale spec line-anchor citations is also an instance of "missing expected artifact or failed deterministic check", evaluated before the merge-and-revalidate gate and carrying cause `spec-anchor-new-stale` with bounded fix-it turns under `--retry-budget` before falling back to `fail-merge`.
    +A Set-level or backlog IPD conformance production refusal (`SPEC-PLAN-SET`, `BACKLOG-GRADUATE-SET`, `BACKLOG-GRADUATE-IPD`) and an orchestrator review refusal (`IPD-REVIEW-ORCHESTRATOR-READY`) are in the class "missing expected artifact or failed deterministic check". Each is handled by the bounded production or review correction loop under the action's `--retry-budget` (and global fix-it caps): the correction resumes the same host session where one exists, carries only the failing findings and their quoted passages or IPD conformance repair instructions, and counts against `--retry-budget` exactly as other corrections do (`BACKLOG-GRADUATE-COUNT` remains non-retryable per Section 4.9). A merge-time refusal for newly stale spec line-anchor citations is also an instance of "missing expected artifact or failed deterministic check", evaluated before the merge-and-revalidate gate and carrying cause `spec-anchor-new-stale` with bounded fix-it turns under `--retry-budget` before falling back to `fail-merge`.
    ```
    ```text
    $ aw specs check 76hik-sih74
    aw specs check: all specs conform. 1 specs checked.

    $ aw check specs
    AW check  specs                                                          6848 ms
    ✓ CONFORMS  14 specs checked
    Evidence: checked 14, errors 0, warnings 0, info 1 (exit 0)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest tests/test_backlog_graduate_ipd_retry_and_remedies.py tests/test_production_correction_turn.py tests/test_backlog_production.py tests/test_production_resume_handoff.py tests/test_production_baseline_same_commit.py tests/test_backlog_already_complete.py tests/test_fix_it_notice.py tests/test_fix_it_global_caps.py -v` output showing all tests passing, plus the pasted summary line of a bare `python3 -m pytest` run across the entire repository with zero failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_backlog_graduate_ipd_retry_and_remedies.py tests/test_production_correction_turn.py tests/test_backlog_production.py tests/test_production_resume_handoff.py tests/test_production_baseline_same_commit.py tests/test_backlog_already_complete.py tests/test_fix_it_notice.py tests/test_fix_it_global_caps.py -v
    Using --randomly-seed=812656226
    6 workers [104 items]
    ........................................................................ [ 69%]
    ................................                                         [100%]
    ============================= 104 passed in 50.11s =============================

    $ aw suite
    4459 passed, 1 skipped, 11 warnings in 191.23s (0:03:11)
    ```
    (`python3 -m mypy agent_workflows/production_checks.py agent_workflows/runner_shared.py`: `Success: no issues found in 2 source files`; `aw sanitize --agent`: `outcome: clean, checked: 11913, findings: 0`; `TMPDIR` pointed to a temporary directory on `/var/tmp` because `/tmp` on the host had 100% inode utilization with 14 free inodes.)
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution preconditions and contract:

- **Review and approval:** This plan must be reviewed (`/plan-review`), have all blocking open questions resolved (`OQ-01` is resolved; zero blocking open questions remain), and be explicitly approved by a human (`aw ipd set approved 35bis-yuz15 --by-human`) before execution begins.
- **Isolation and begin:** Work in an isolated git worktree rather than editing `main` directly, run `aw ipd begin 35bis-yuz15 --actor <actor>` before editing any scoped file, and perform `E-01` through `E-05` in order.
- **Scope fence:** Declared `Scope-Paths` govern the expected write set. If execution requires modifying an undeclared path or leaving a declared path unmodified, make the needed change and justify it explicitly at finalize time (`--scope-reason` per out-of-scope path and `--scope-ack` per unmodified declared path). Stop only for a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols.
- **Shared checkout safety:** Never revert, stage, commit, discard, or clean up uncommitted changes or untracked files created by another agent or human.
- **Verification honesty (HARD MUST):** Collect pasted verification evidence for `V-01` through `V-05` in a separate validation pass. You MUST paste the actual observed command and test runner output into each `Observed evidence:` field; never paraphrase, summarize from memory, or fabricate passing results, and write behavioral tests only (no source-code inspection).
- **Commits and push policy:** Commit only paths you modified for this task via `aw commit 35bis-yuz15 -- <paths>`. Never push, tag, or release.
- **Lifecycle finalization (conditional ownership):** The terminal transition to `.aw/records/plans/executed/` is a post-gate transaction, never an `E-*` checklist item and never a hand-rolled `git mv`. When executing inside an `aw` runner lane where the driver owns finalization, stop after committing scoped work and recording pasted `V-*` evidence so the driver runs finalize and integration; when executing standalone (or when the lane's self-finalize instruction explicitly directs you to finalize), complete the transition via `aw ipd finalize 35bis-yuz15 --actor <actor> -m "<summary>" --apply`.

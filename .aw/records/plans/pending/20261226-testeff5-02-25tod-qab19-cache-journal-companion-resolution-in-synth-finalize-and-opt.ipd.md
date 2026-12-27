---
id: 25tod-qab19
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/25tod-qab19.jsonl; use `aw show 25tod-qab19`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Cache journal companion resolution in synth_finalize and optimize test_synth_finalize

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate redundant per-step companion-directory and metadata-context resolution inside the journal execution loop of `agent_workflows/synth_finalize.py::run_finalize` (which currently re-runs `resolve_brief_companion_dir`, `resolve_brief_path`, `resolve_record_path`, `artifact_meta.read`, `check_freshness`, and `legacy_context` on every single journal step even when the brief did not move), and cache remaining repeated fixture builds in `tests/test_synth_finalize.py` (49.19s across 20 slow tests in backlog `36vip-buv51`; 46.84s isolated). Preserve all crash-recovery journal resumption, brief-companion move tracking (`37jip-mej96` `R-63a`), multi-backend (`repository`, `companion`, `home`), and `R-64` assertions, backed by post-commit `tools/mutation_probe.py` evidence. This Implementation Plan Document (IPD) is Order 02 of plan Set `testeff5` (orchestrated by `56mew-few55`), graduating backlog item `36vip-buv51`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Cache non-moving companion and metadata resolution in `agent_workflows/synth_finalize.py`

- [ ] E-01 Capture the pre-edit baseline timing for `tests/test_synth_finalize.py`, then eliminate redundant per-step `resolve_brief_companion_dir`, `resolve_research_root`, and `_meta_context` churn inside `agent_workflows/synth_finalize.py::run_finalize`:
  1. Before editing any file, run `python3 -m pytest -m "" tests/test_synth_finalize.py` on the unmodified base commit and record the pass summary and wall-clock duration for `V-02`.
  2. In `agent_workflows/synth_finalize.py::run_finalize`, keep `comp` updated dynamically across the journal step loop without calling `agent_workflows/synth_finalize.py::resolve_brief_companion_dir` unconditionally on steps where the brief did not move:
     - Guard every non-moving companion refresh site inside and immediately after the journal step loop — pre-step, `record-terminal-state`, `commit-finalized`, `write-receipt`, post-step before `agent_workflows/synth_finalize.py::_persist_journal`, and post-loop before `_load_existing_receipt` / `_run_finalize_commit` — so `comp = resolve_brief_companion_dir(repo, run_doc, project_context=ctx)` runs only when `comp is None` or `not comp.is_dir()` (handling fresh runs, crash resumptions, and external moves safely).
     - Immediately after executing `op == "research-promote-brief"` (or any step whose result updates the brief location), refresh `comp = resolve_brief_companion_dir(repo, run_doc, project_context=ctx)` unconditionally so every subsequent step, journal persistence (`_persist_journal`), and receipt persistence (`_persist_receipt`) targets the post-move companion directory `<C>`.
  3. Reuse one resolved metadata context (`ctx = _meta_context(repo)`, which `agent_workflows/artifact_meta.py::legacy_context` constructs as a stateless root-holder without caching artifact state) and one resolved `research_root = _research_contract.resolve_research_root(repo)` across `run_finalize`'s journal loop:
     - Pass `ctx` directly in `write-final-research`, `write-final-spec`, `record-terminal-state`, and `write-receipt` instead of re-calling `_meta_context(repo)`.
     - Accept an optional keyword argument `research_root: Optional[Path] = None` on `agent_workflows/synth_finalize.py::_run_research_set_outcome_owner` and `agent_workflows/synth_finalize.py::_run_research_promote_owner` (defaulting to `_research_contract.resolve_research_root(repo)` for backward compatibility) and pass the pre-resolved `research_root` from `run_finalize`.
  4. Accept an optional keyword argument `project_context: Any = None` (default `None`) on `agent_workflows/synth_finalize.py::resolve_record_path`, `agent_workflows/synth_finalize.py::resolve_brief_path`, and `agent_workflows/synth_finalize.py::resolve_brief_companion_dir`, reusing `project_context` when passed and forwarding it from `run_finalize` across every remaining `resolve_record_path`, `resolve_brief_path`, and `resolve_brief_companion_dir` call inside the journal loop.
  - Depends on: none
  - Expected outcome: `run_finalize` cuts per-finalize `resolve_brief_companion_dir`, `resolve_record_path`, `resolve_research_root`, and `legacy_context` calls sharply (to entry + post-`research-promote-brief` refresh on non-moving steps) while keeping `R-63a` crash recovery across brief-companion moves and all three storage backends (`repository`, `companion`, `home`) 100% intact.
  - Execution state: pending

### Task group 2: Optimize remaining repeated fixtures in `tests/test_synth_finalize.py`

- [ ] E-02 Optimize remaining repeated setups in `tests/test_synth_finalize.py` without removing or weakening any scenario, bucket, or assertion:
  1. Audit `tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0` (5.24s) and `tests/test_synth_finalize.py::test_research_finalize_flush_caps_structure_completeness_and_refusals` (3.75s): where multiple subcases share an identical base seeded repository shape (for example, the four 2-participant subcases of `test_research_finalize_flush_caps_structure_completeness_and_refusals` sharing a worker-cached seeded research-run template registered via `tests/support.py::register_process_tempdir`, or `case5-two-imported-unknown-identity` and `imported-identified` sharing a 2-participant imported `include_matrix=True` template, or keyed worker-cached templates matching each distinct structural shape), clone from the matching cached template and apply targeted in-place JSON/file overrides instead of rebuilding every subcase from scratch. Preserve every subcase's exact structural shape (including `include_matrix=False` and `surviving_indices=[0]` on `case2-one-survivor-of-three`, participant counts, imported flags, and `has_hidden_incumbent`).
  2. In `tests/test_synth_finalize.py::test_fault_injection_after_every_journal_step_and_cancel_after_receipt` (4 buckets totaling 16.89s), confirm every step-fault assertion, receipt-cancel assertion, and `R-63a` brief-companion move recovery check remains completely intact while benefiting from `E-01` (and reusing the worker-cached `include_rejected_candidate=True` template).
  3. Add a focused behavioral assertion (within an existing test or a new test function in `tests/test_synth_finalize.py`, zero deleted test functions) confirming that when `<C>` moves during `research-promote-brief`, all post-move journal steps and receipt writes land in the post-move companion directory rather than a stale pre-move path.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_synth_finalize.py` pass with 0 failures, zero deleted test functions, cases, or assertions (verified in `git diff tests/test_synth_finalize.py`), preserved coverage across all 4 fault-injection buckets, all 3 storage backends, and all 5 not-multi-model cases, and substantially lower wall-clock time than the `E-01` baseline.
  - Execution state: pending

### Task group 3: Commit, verify timings and types, and run post-commit mutation probes

- [ ] E-03 Commit the `E-01` and `E-02` edits across the two declared paths via `aw commit 25tod-qab19 -- agent_workflows/synth_finalize.py tests/test_synth_finalize.py` (required because `tools/mutation_probe.py::probe` checks out committed `HEAD` into an isolated worktree), run `python3 -m mypy agent_workflows`, bare `python3 -m pytest` (core merge gate), same-host post-edit `python3 -m pytest -m "" tests/test_synth_finalize.py`, and the two post-commit `tools/mutation_probe.py` JavaScript Object Notation (JSON) checks specified in `V-03`.
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m mypy agent_workflows` reports 0 issues, bare `python3 -m pytest` and `tests/test_synth_finalize.py` pass with 0 failures and lower wall-clock time than the `E-01` baseline, and both post-commit `tools/mutation_probe.py` JSON outputs report `"head"` matching `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Baseline profiling on current HEAD measured `tests/test_synth_finalize.py` at 46.84s across 20 slow tests (49.19s in backlog `36vip-buv51`), dominated by `test_fault_injection_after_every_journal_step_and_cancel_after_receipt` buckets `0..3` (5.01s, 4.22s, 4.19s, 3.47s = 16.89s), `test_all_five_not_multi_model_cases_stay_draft_exit_0` (5.24s), `test_soft_limitations_and_accept_limitations_rules` (3.98s), and `test_research_finalize_flush_caps_structure_completeness_and_refusals` (3.75s).
- `cProfile` on `test_fault_injection_after_every_journal_step_and_cancel_after_receipt[0]` (6.93s) showed 16 `run_finalize` calls making 350 calls to `agent_workflows/synth_finalize.py::resolve_record_path` (1.42s), 216 calls to `agent_workflows/synth_finalize.py::resolve_brief_path` (1.21s), 211 calls to `agent_workflows/synth_finalize.py::resolve_brief_companion_dir` (1.20s), 505 calls to `agent_workflows/artifact_meta.py::check_freshness` (1.16s), and 895 calls to `agent_workflows/artifact_meta.py::legacy_context` (0.87s) because the journal step loop calls `comp = resolve_brief_companion_dir(repo, run_doc)` unconditionally before every step even when the brief did not move.
- Wave 4 child `29dob-xef15` already wrapped the read-only pre-journal phase of `run_finalize` in `artifact_meta.scan_once()` and introduced `_get_seeded_spec_run_template` / `_clone_seeded_spec_run` in `tests/test_synth_finalize.py`; the apply-phase journal step loop intentionally runs outside `scan_once()` so disk mutations are visible immediately.
- `tools/mutation_probe.py::probe` creates its detached worktree from committed `HEAD`, so edits must be committed before running mutation probes.
- Behavioral tests only (`GEMINI.md` Rule 6 and `AGENTS.md`): no `inspect`, `ast`, regex, or line-count code-pinning checks.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance | `agent_workflows/synth_finalize.py::run_finalize` calls `resolve_brief_companion_dir(repo, run_doc)` unconditionally on every journal step and calls `_meta_context(repo)` repeatedly across step handlers, causing 211 companion lookups, 350 `resolve_record_path` calls, and 895 `legacy_context` calls inside a single fault-injection bucket (16.89s across 4 buckets). |
| F-02 | Medium | Low | Performance | `tests/test_synth_finalize.py::test_research_finalize_flush_caps_structure_completeness_and_refusals` (3.75s) and `test_all_five_not_multi_model_cases_stay_draft_exit_0` (5.24s) still rebuild shared research/spec seed states from scratch across subcases instead of cloning worker-cached templates. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Init["Resolve ctx, research_root, and initial comp once in run_finalize"] --> PreGuard{"Pre-step: comp is None or not comp.is_dir()?"}
    PreGuard -->|Yes| PreRefresh["Refresh comp via resolve_brief_companion_dir(..., project_context=ctx)"]
    PreGuard -->|No| ExecStep["Execute journal step reusing ctx and research_root"]
    PreRefresh --> ExecStep
    ExecStep --> IsPromote{"Step op == research-promote-brief?"}
    IsPromote -->|Yes| MoveRefresh["Unconditionally refresh comp via resolve_brief_companion_dir(..., project_context=ctx)"]
    IsPromote -->|No| PostGuard{"Post-step / post-loop: comp is None or not comp.is_dir()?"}
    MoveRefresh --> Persist["Persist journal.json / receipt.json to current comp"]
    PostGuard -->|Yes| PostRefresh["Refresh comp via resolve_brief_companion_dir(..., project_context=ctx)"]
    PostGuard -->|No| Persist
    PostRefresh --> Persist
```

1. **`agent_workflows/synth_finalize.py` (Remediation Risk: Low):** Guard every non-moving `comp` refresh site in `run_finalize` (pre-step, `record-terminal-state`, `commit-finalized`, `write-receipt`, post-step before `_persist_journal`, and post-loop before receipt load / `--commit`) on `comp is None or not comp.is_dir()`, refresh `comp` unconditionally right after `op == "research-promote-brief"`, pass one shared `_meta_context(repo)` through `run_finalize` step handlers and `resolve_record_path`/`resolve_brief_path`/`resolve_brief_companion_dir`, and pass one shared `research_root` into `_run_research_set_outcome_owner` and `_run_research_promote_owner`.
2. **`tests/test_synth_finalize.py` (Remediation Risk: Low):** Reuse worker-cached templates (registered with `tests/support.py::register_process_tempdir`) for structurally shared subcases in `test_research_finalize_flush_caps_structure_completeness_and_refusals` and `test_all_five_not_multi_model_cases_stay_draft_exit_0`, and verify post-move companion writes after `research-promote-brief`.
3. **Commit, timings, and mutation proof (Remediation Risk: Low):** Commit the two declared paths via `aw commit`, verify `mypy`, bare `python3 -m pytest`, and same-host before/after `tests/test_synth_finalize.py` timings, and run two post-commit `tools/mutation_probe.py` checks.

## Deferred / out of scope (with reason)

- `tests/slow_allowlist.txt` pruning and whole-Set `make test-all` verification: owned by Set `testeff5` Order 07 (`38wat-yib42`).
  - Carrier: 38wat-yib42

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py`.
- Under-scope: none. Covers backlog `36vip-buv51` target file #1 (`tests/test_synth_finalize.py`), the `run_finalize` journal-loop bottleneck, and post-commit mutation probes.

## Required tests / validation

- Same-host before (captured in `E-01` prior to edits) and after `python3 -m pytest -m "" tests/test_synth_finalize.py` pass summaries and wall-clock timings, plus `git diff tests/test_synth_finalize.py` confirming zero deleted test functions, cases, or assertions and zero code-pinning checks.
- Explicit confirmation that all 4 crash-recovery fault-injection buckets (`0..3`), all 3 storage backends (`repository`, `companion`, `home`), and all 5 not-multi-model cases pass with 0 failures.
- `python3 -m mypy agent_workflows` (0 issues).
- Bare `python3 -m pytest` (core merge gate, pasting the `N passed` summary line).
- Two post-commit `tools/mutation_probe.py` JSON runs confirming `"head"` matches `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.

## Spec / documentation sync

N/A: optimizes internal journal-step companion and context reuse in `synth_finalize.py` and test fixtures; no command-line interface (CLI) flags, output contracts, specifications, or user documentation change.

## Open questions

No open questions. Backlog `36vip-buv51`, specification `37jip-mej96`, and executed Wave 4 plan `29dob-xef15` establish all finalization invariants and mutation-probe requirements.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs from running the crash-recovery fault-injection, multi-backend, not-multi-model, research-finalize, and post-move companion-write behavioral tests in `tests/test_synth_finalize.py` (non-binding selector pointer: `python3 -m pytest -m "" -v tests/test_synth_finalize.py -k "fault_injection or multi_backend or not_multi_model or research_finalize"`, extended to include any new standalone post-move companion test function added in `E-02` step 3) confirming all 4 crash-recovery fault-injection buckets (`0..3`), all 3 storage backends (`repository`, `companion`, `home`), post-move companion writes after `research-promote-brief`, and all research/not-multi-model checks pass with 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual same-host before (from `E-01`) and after `python3 -m pytest -m "" tests/test_synth_finalize.py` outputs confirming 0 failures and measurable wall-clock reduction, plus `git diff tests/test_synth_finalize.py` confirming zero deleted test functions, cases, or assertions across all 4 fault-injection buckets, all 3 storage backends, all 5 not-multi-model cases, and research finalize checks, preserved structural shapes per subcase, the explicit post-move companion-write behavioral assertion, and zero code-pinning checks (`inspect`, `ast`, regex, or line-count checks).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-02` commit, `python3 -m mypy agent_workflows` (0 issues), bare `python3 -m pytest` (including the `N passed` summary line), and actual JSON outputs from both post-commit `python3 tools/mutation_probe.py <target> --op <op> --format json -- -n auto -m "" tests/test_synth_finalize.py` runs:
    1. `agent_workflows/synth_finalize.py::resolve_brief_companion_dir` (`--op return-none`), and
    2. `agent_workflows/synth_finalize.py::run_finalize` (`--op raise`),
    each showing `"head"` equal to `git rev-parse HEAD`, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 25tod-qab19 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 25tod-qab19 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 25tod-qab19 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).

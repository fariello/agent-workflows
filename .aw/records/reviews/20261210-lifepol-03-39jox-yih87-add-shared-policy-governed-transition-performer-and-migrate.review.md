---
subject: 39jox-yih87
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/39jox-yih87.jsonl; use `aw show 39jox-yih87`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 39jox-yih87

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Single 74-word sentence | Two direct active sentences naming `perform_policy_transition` and the three `--full-auto` behaviors | Technical writing reqs 2, 8 (`PR-007`) |
| `E-01`, `E-04`, `V-01`, `V-04` | Built setter argv passing `attested_actor` alongside `--policy-allow` (double-appending override in `status_set`), omitted `-m` flag pin, console-script fallback (`shutil.which("aw")`), and `command_prefix` extensibility for Order 04 | Passed base automated `actor` + `-m` + effective `--policy-allow` flags so `status_set._prepare_status_change` appends overrides once, added `allow_console_fallback=True` preserving `22dup-cut82` E-06 without duplicating argv construction, added `command_prefix` for Order 04 verbs, and aligned `ConditionState`/`PolicyOverride`/`PolicyVerdict` with reviewed `31dov-jij72` | Prevent double-appended overrides, preserve `-m` and console fallback, and align cross-plan API (`PR-002`, `PR-003`) |
| `E-02`, `E-03`, `E-04`, `V-02`, `V-03` | Did not specify backwards-compatible handling when legacy test fakes return `None` from `set_plan_approved_fn`, did not mention updating `execute_item_core`'s fallback lambda binding or evaluating policy before acquiring `integration_lock`, and omitted `NEEDS_INPUT_KEY` and concrete `ipd-auto-approve-refused` event details | Returned `TransitionOutcome` from `runner_shared.set_plan_approved`, all four host wrappers, and `execute_item_core`'s fallback binding; treated `None` return from legacy test doubles as permitted-without-error; evaluated policy before acquiring `integration_lock` on refused paths; set `item[NEEDS_INPUT_KEY] = True`, saved state, and logged `ipd-auto-approve-refused` on post-review refusal without re-dispatching | Prevent breaking existing test doubles and ensure clean refusal handling (`PR-001`, `PR-004`) |
| `E-05`, `## Required tests / validation`, `V-02`, `V-03`, `V-05` | Targeted pytest ran only `-k full_auto` and `test_lifecycle_policy_full_auto.py` / `test_lifecycle_policy.py` | Added `tests/test_runner_fullauto_and_sweep_fixes.py`, `tests/test_runner_fallback_bindings.py`, `tests/test_runner_shared.py` (`FullAutoDurableHistoryPinTests`), and `-k "full_auto or set_plan_approved"` | Pin existing fallback-binding and `-m` durable-history suites (`PR-006`) |
| Mermaid diagram, `V-05`, `## Approval and execution gate` | Diagram omitted console fallback, `-m`, and `needs_input=True`/`ipd-auto-approve-refused`; gate had unconditional `aw ipd begin`/`aw ipd finalize`, omitted `Open questions:` clause, and used `Scope-Paths` casing | Synchronized Mermaid flowchart with normative text, added explicit `Open questions:` clause and conditional managed-runner vs standalone lifecycle ownership (`C-8`), and standardized `scope_paths` casing | Satisfy R2 / S7 execution-gate contract and Tech Writing Req 12 (`PR-005`, `PR-007`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - adds the single shared driver-agnostic transition performer `lifecycle_policy.perform_policy_transition` (consumed by Orders 03 and 04), changes `runner_shared.set_plan_approved` and all four host wrappers (`oc`, `agy`, `kiro`, `codex`) to return `TransitionOutcome`, and gates `--full-auto` queue re-dispatch.
2. Sensitive/private data, git commits, worktree isolation, merges to `main`, or sandbox boundaries: **Yes** - modifies `runner_shared.set_plan_approved` (which acquires `integration_lock` and commits `--auto-approved` on real Git repos) and `runner_shared.execute_item_core` / `_initialize_run_core_once` dispatch logic.
3. Large or cross-cutting across modules or Set coordination: **Yes** - Child 03 of six-plan Set `lifepol` (`64dir-guv21` orchestrator, depends on `executed:73gon-zom99`, prerequisite for `54rus-hug83` and `70suw-bas52`), spanning `lifecycle_policy.py`, `runner_shared.py`, and all four host runner modules.
4. All modified files listed in `scope_paths`: **Yes** - all 7 files are declared in `.aw/records/meta/39jox-yih87.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - breaking `--full-auto` default parity, `integration_lock` commit hygiene, `-m` durable-history pins, or legacy `set_plan_approved_fn` test doubles would break Criterion 2 or leave `main` dirty during isolated runs.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md`, `.aw/records/meta/39jox-yih87.jsonl`, reviewed Orders 01 and 02 (`31dov-jij72`, `73gon-zom99`), sibling plans (`64dir-guv21`, `54rus-hug83`, `70suw-bas52`), approved spec `96neb-muh63`, `agent_workflows/runner_shared.py` (`set_plan_approved`, `_initialize_run_core_once`, `execute_item_core`, `HostLabels`, `FULL_AUTO_APPROVAL_MESSAGE`), `agent_workflows/runners/{oc,agy,kiro,codex}.py`, `tests/test_runner_fullauto_and_sweep_fixes.py`, `tests/test_runner_fallback_bindings.py`, and `tests/test_runner_shared.py`.
- Verified `runner_shared.py:52852-52978` (`set_plan_approved`), `runner_shared.py:51502-51510` (queue-build `--full-auto` site), `runner_shared.py:59153-59166` (fallback lambda binding), `runner_shared.py:67931-67972` (post-review `--full-auto` site + re-dispatch), and `tests/test_runner_shared.py:5578-5615` (`FullAutoDurableHistoryPinTests` asserting `"-m"` and `"--actor"`).
- Found and fixed `PR-001` (`None`-returning test doubles and fallback lambda), `PR-002` (console-script fallback `shutil.which("aw")` at `runner_shared.py:52948-52978` and `-m` flag pin at `tests/test_runner_shared.py:5608`), `PR-003` (avoiding double-appended `--policy-allow` overrides and supporting Order 04 `command_prefix`), and `PR-006` (explicitly running `test_runner_fullauto_and_sweep_fixes.py`, `test_runner_fallback_bindings.py`, and `-k "full_auto or set_plan_approved"`).

### Step R2

- Checked: `E-01`..`E-05`, `V-01`..`V-05`, `scope_paths`, `item_dependencies`, `## Required tests / validation`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), `item_dependencies: executed:73gon-zom99`, qualified `96neb-muh63` citations across `E-*` and `V-*`, zero hardcoded test counts as V-item bars, zero disguised human preconditions (`IPD-Q502`), and runtime-demonstration reachability for all 5 `V-*` items.
- Found and fixed `PR-005` (`## Approval and execution gate` unconditional `aw ipd begin` / `aw ipd finalize` and missing `Open questions:` clause).
- Verified `aw ipd lint --phase author --agent` (pre-edit) and `aw ipd lint --phase review-finalize --agent` (post-edit) both exited `0` (`clean`, 0 findings).

### Step R3

- Checked (full form, `complex` tier):
  - **Inventory enforcement**: `perform_policy_transition` refuses any unregistered `site_id` fail-closed before running any subprocess (`96neb-muh63` Criterion 4).
  - **No ungoverned re-dispatch (`96neb-muh63` 3.1, 5.2)**: `PR-004` ensures post-review policy refusal leaves status `reviewed`, sets `item[NEEDS_INPUT_KEY] = True`, logs `ipd-auto-approve-refused`, and never rewrites `item["action"]` to `execute` or `item["status"]` to `queued`.
  - **Lock & commit safety**: `PR-002` preserves `integration_lock`, `--commit`/`--no-commit` on Git repos, and `22dup-cut82` E-06 console-script fallback (`shutil.which("aw")`), while evaluating policy before acquiring `integration_lock` on refused paths.
  - **Automated distinguishability (`96neb-muh63` 5.4, 8.3)**: every host keeps its own `HostLabels.full_auto_actor` and byte-identical `FULL_AUTO_APPROVAL_MESSAGE`, with zero `--by-human` and zero `Approval:` writes, and `PR-003` ensures effective loosening overrides are recorded once (never double-appended).
  - **Import discipline (`96neb-muh63` 7.4)**: `lifecycle_policy.py` imports zero runner modules (`runner_shared`, `runners.*`, `run_*`) and zero `status_set`.

### Step R4

- Checked: correctness, atomicity, concurrency (`integration_lock`), anti-regression invariants (`FullAutoDurableHistoryPinTests`, `FullAutoAndReviewSweepFixTests`, `test_runner_fallback_bindings.py`, `run_checked` keyword-only parameter convention), testing/verification, KISS, P16 behavioral tests, right-sizing (5 E-items, 3 task groups, 7 `scope_paths`), and `## Spec / documentation sync`.
- Found and fixed `PR-001`, `PR-002`, `PR-003`, `PR-004`, and `PR-006`.

### Step R5

- Checked through all eight reviewer viewpoints by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - **QA / QC**: caught `PR-001` (`None`-returning mocks breaking `_initialize_run_core_once` / `execute_item_core`), `PR-002` (`-m` pin in `FullAutoDurableHistoryPinTests` and `shutil.which("aw")` fallback), and `PR-003` (double-appended `--policy-allow` actor suffix).
  - **Testing and regression**: added `test_runner_fullauto_and_sweep_fixes.py`, `test_runner_fallback_bindings.py`, and `FullAutoDurableHistoryPinTests` to `E-05`/`V-02`/`V-03`/`V-05` (`PR-006`).
  - **UI / UX**: ensured policy refusal on post-review `--full-auto` sets `needs_input=True` and logs structured `ipd-auto-approve-refused` instead of silently swallowing refusal (`PR-004`).
  - **Architect**: extended `perform_policy_transition` with `command_prefix` and `allow_console_fallback` so Orders 03 and 04 share literally ONE performer with zero runner imports (`PR-002`, `PR-003`).
  - **Software engineer**: preserved `run_checked` keyword-only shadowing convention, evaluated policy before acquiring `integration_lock`, and updated `execute_item_core`'s fallback lambda binding (`PR-001`, `PR-004`).
  - **Power user**: verified optional `policy_override` flows cleanly from host wrappers through `set_plan_approved` to `perform_policy_transition`.
  - **Novice**: split `## Goal` and synchronized the Mermaid flowchart with the actual refusal/re-dispatch and fallback behavior (`PR-007`).
  - **Stakeholder**: verified Criterion 2 default-policy `--full-auto` parity on both `oc` and `agy` (plus `kiro`/`codex`) and documented Criterion 11 sequencing rationale.

### Step R6

- Checked: `E-01`..`E-05` conceptual density, 7 `scope_paths`, and Set `lifepol` decomposition. Order 03 cleanly delivers the shared performer and `--full-auto`-first migration (`96neb-muh63` Criterion 11) before Order 04 (`54rus-hug83`) migrates the remaining automated advances.
- Split-Recommended: no

### Step R7

- Checked: reviewed Orders 01 and 02 (`31dov-jij72`, `73gon-zom99`), orchestrator `64dir-guv21`, and downstream Orders 04 and 05 (`54rus-hug83`, `70suw-bas52`).
- Verified `item_dependencies: executed:73gon-zom99`, exact `site_id="full_auto.set_plan_approved"` match with `31dov-jij72`'s `AUTOMATED_TRANSITION_INVENTORY`, `command_prefix` readiness for Order 04's `aw ipd set` / `aw specs set` / `aw backlog set` / `aw ipd finalize` callers (`PR-003`), and exact carrier handoffs (`54rus-hug83`, `70suw-bas52`).

### Step S5

- Checked: `## Open questions` (`None open on this plan`), `## Deferred / out of scope` (every deferred item carries a valid `- Carrier:`), and all seven findings (`PR-001`..`PR-007`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded three reversible engineering decisions (`D-1`..`D-3`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T051918Z-3044373/04-39jox-yih87/attempt-1/outcomes/04-39jox-yih87.json`.

### Step S6

- No `E-*`/`V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, and no new ambiguities were introduced; re-read edited sections and confirmed `aw ipd lint --phase review-finalize --agent` exits `0` (`clean`, 0 findings).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R4 (Correctness / Anti-regression) | `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md:31-35`; `agent_workflows/runner_shared.py::set_plan_approved:52860`; `agent_workflows/runner_shared.py::_initialize_run_core_once:51505`; `agent_workflows/runner_shared.py::execute_item_core:59153-59166,67945`; `tests/test_runner_fallback_bindings.py:297` | `set_plan_approved` currently returns `None`, and existing tests pass `None`-returning `set_plan_approved_fn` doubles; gating `_initialize_run_core_once` and `execute_item_core` on a `TransitionOutcome` return without handling `None` from legacy test doubles (or without updating `execute_item_core`'s fallback lambda binding at line 59153) would break existing runner tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, and `V-02` so `set_plan_approved`, all four host wrappers, and `execute_item_core`'s fallback lambda return `TransitionOutcome`, while both call sites treat a `None` return from legacy test fakes as permitted-without-error (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 (Correctness / Anti-regression) & R3 (Security) | `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md:20-25,31-32`; `agent_workflows/runner_shared.py::set_plan_approved:52922-52978`; `tests/test_runner_shared.py::FullAutoDurableHistoryPinTests:5581-5615` | `E-01`/`E-02` did not preserve `set_plan_approved`'s `22dup-cut82` E-06 console-script fallback (`shutil.which("aw")` on `FileNotFoundError`/`OSError`) or its `-m` flag spelling asserted by `tests/test_runner_shared.py:5608` (`self.assertIn("-m", argv)`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `E-04`, `V-01`, and `V-03` so `perform_policy_transition` emits `-m, message` on `aw set` and supports `allow_console_fallback=True` reusing the same built `sub_args` with `["aw", *sub_args]` on `(FileNotFoundError, OSError)` (`D-2`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R4 (Correctness) & R7 (Cross-plan consistency) | `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md:21-24`; reviewed `.aw/records/plans/pending/20261210-lifepol-02-73gon-zom99-wire-lifecycle-automation-policy-predicate-and-cli-overrides.ipd.md:33`; `.aw/records/plans/pending/20261210-lifepol-04-54rus-hug83-migrate-remaining-automated-lifecycle-advances-through-the-s.ipd.md:21-34` | `E-01` item 3 passed BOTH `attested_actor` (already containing `, --policy-allow <tok>`) AND `--policy-allow <tok>` into the `aw set` subprocess, causing `status_set._prepare_status_change` (wired by `73gon-zom99`) to append the override suffix twice; `E-01` also lacked `command_prefix` support needed by Order 04 callers (`aw ipd set`, `aw specs set`, `aw backlog set`, `aw ipd finalize`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-04`, and `V-01` so `perform_policy_transition` passes base automated `actor` plus effective `--policy-allow` flags (recording the override exactly once in `status_set`) and accepts optional `command_prefix` for Order 04 verbs (`D-3`). Recommendation strength: very strong. |
| PR-004 | HIGH | IN-SCOPE | R4 (Correctness) & R3 (Security) | `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md:32-34`; `agent_workflows/runner_shared.py::_initialize_run_core_once:51502-51510`; `agent_workflows/runner_shared.py::set_plan_approved:52915-52942`; `agent_workflows/runner_shared.py::execute_item_core:67933-67972` | `E-02` did not specify evaluating policy before acquiring `integration_lock` on refused paths, nor setting `item[NEEDS_INPUT_KEY] = True`, saving state, and emitting a concrete `events.jsonl` event (`ipd-auto-approve-refused` with `id6`, `site_id`, `closure_kind`, `reason`) when post-review `--full-auto` is refused. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-04`, Mermaid diagram, and `V-02` to evaluate policy before acquiring `integration_lock` on refused paths and to set `item[NEEDS_INPUT_KEY] = True`, persist state, and append `ipd-auto-approve-refused` without re-dispatching on refusal. Recommendation strength: very strong. |
| PR-005 | MEDIUM | IN-SCOPE | R2 (Executability / G) & S7 (Execution gate) | `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md:159`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36` | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd begin` and `aw ipd finalize` (ignoring managed runner lane ownership where `C-8` refuses worker-role `begin`/`finalize`) and omitted the required open-questions status clause. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Approval and execution gate` with explicit open-questions status and conditional managed-runner vs standalone lifecycle ownership. Recommendation strength: very strong. |
| PR-006 | MEDIUM | IN-SCOPE | R4 (Verification) & R1 (References) | `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md:57-60,113,150`; `tests/test_runner_fullauto_and_sweep_fixes.py:148-200`; `tests/test_runner_fallback_bindings.py:297`; `tests/test_runner_shared.py:5581-5615` | Targeted test commands in `E-05`, `## Required tests / validation`, and `V-02`/`V-03`/`V-05` ran only `-k full_auto`, missing `test_runner_fallback_bindings.py` (`test_fallback_set_plan_approved_forwards_host_equivalent_arguments`) and `test_runner_shared.py::FullAutoDurableHistoryPinTests` (`test_set_plan_approved_durable_history_pin`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_runner_fullauto_and_sweep_fixes.py`, `tests/test_runner_fallback_bindings.py`, `FullAutoDurableHistoryPinTests`, and `-k "full_auto or set_plan_approved"` to `E-05`, `## Required tests / validation`, `V-02`, `V-03`, and `V-05`. Recommendation strength: strong. |
| PR-007 | LOW | IN-SCOPE | P (Proofreading / Tech Writing Reqs 2, 4, 8, 12) | `.aw/records/plans/pending/20261210-lifepol-03-39jox-yih87-add-shared-policy-governed-transition-performer-and-migrate.ipd.md:12,88-97,150` | `## Goal` was a single 74-word sentence, `Scope-Paths` vs `scope_paths` casing varied in `V-05`, and the Mermaid flowchart needed sync with `-m`, console fallback, `--policy-allow`, `needs_input=True`, and `ipd-auto-approve-refused`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into two active sentences, standardized `scope_paths` casing, and synchronized the Mermaid flowchart with the normative text. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `_initialize_run_core_once` and `execute_item_core` handle the return value of `set_plan_approved_fn` without breaking existing test doubles? | Have `runner_shared.set_plan_approved`, all four host wrappers, and `execute_item_core`'s fallback lambda return `lifecycle_policy.TransitionOutcome`, and treat a `None` return from legacy test doubles as permitted-without-error while treating `TransitionOutcome(permitted=False)` as a policy refusal. | Require every caller/mock to return `TransitionOutcome` (rejected: would break existing `None`-returning test doubles in `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_runner_fallback_bindings.py`, and `tests/test_spec_review_dispatch.py` outside `scope_paths`). | `agent_workflows/runner_shared.py:51505,52860,59153-59166,67945`; `tests/test_runner_fallback_bindings.py:297`. | yes |
| D-2 | Should `perform_policy_transition` preserve `set_plan_approved`'s `22dup-cut82` E-06 console-script fallback (`shutil.which("aw")`) and `-m` flag spelling? | Yes: emit `-m, message` for `aw set` transitions and add `allow_console_fallback=False` (enabled by `set_plan_approved`) reusing the exact same `sub_args` with `["aw", *sub_args]` on `(FileNotFoundError, OSError)`. | Drop the console-script fallback or switch to `--message` (rejected: `runner_shared.py:52948-52956` explicitly protects the fallback as immune to lane shadowing, and `tests/test_runner_shared.py:5608` pins `-m`). | `agent_workflows/runner_shared.py:52922-52978`; `tests/test_runner_shared.py:5581-5615`. | yes |
| D-3 | Should `perform_policy_transition` pass `verdict.attested_actor` or base `actor` alongside `--policy-allow` to the CLI setter subprocess? | Pass base automated `actor` alongside any effective `--policy-allow <tok>` flags so `status_set._prepare_status_change` appends `, --policy-allow <tok>` once, while exposing `verdict.attested_actor` and `verdict.effective_overrides` on `TransitionOutcome`. | Pass both `verdict.attested_actor` and `--policy-allow <tok>` (rejected: `status_set._prepare_status_change` would append `, --policy-allow <tok>` a second time into the recorded history actor string). | Reviewed `.aw/records/plans/pending/20261210-lifepol-02-73gon-zom99-wire-lifecycle-automation-policy-predicate-and-cli-overrides.ipd.md` `E-02` item 3; `agent_workflows/status_set.py:2329-2365`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`

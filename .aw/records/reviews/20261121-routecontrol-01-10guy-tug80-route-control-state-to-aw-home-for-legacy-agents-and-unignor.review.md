---
subject: 10guy-tug80
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/10guy-tug80.jsonl; use aw show 10guy-tug80; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 10guy-tug80

## Round 1

Reviewed at HEAD `9f976d7cf` in a runner review-sweep lane worktree (non-interactive). The plan was committed and unmodified (last plan commit `65355760f`), so no pre-review snapshot was taken. `aw ipd lint --phase author` was clean before revisions (0 findings) and after them (1 advisory `IPD-Z603` info, 0 errors, 0 warnings). Reviewed against backlog `49rug-seh68`, `agent_workflows/ipd_lifecycle.py` (`clean_delta_control_root`, `checkout_control_root`, `clear_checkout_control_root_cache`, `control_state_dir`, `_git`), `agent_workflows/project_context.py` (`ProjectContextError`, `checkout_main_root`, `_is_project_marker`, `_stored_physical_classes`, `has_stored_records_placement`, `resolve_project_context` records-backend resolution), `agent_workflows/project_schema.py` (`RecordsBackend`, `PrecedenceLevel`), `agent_workflows/checkup.py` (`CHECKUP_STATE_REL`, `checkup_dir`, `read_checkup_record`, `run_checkup_cli`), `agent_workflows/work_cmd.py` (`_WORK_STATE_SUBDIR`, `_work_dir`), `agent_workflows/runner_shared.py` (`SUITE_BASELINE_SUBDIR`, `suite_baseline_checkout_path`, `runs_repo_root`), `agent_workflows/doctor.py` (`inspect_repo` checkup evidence), `conftest.py` (environment sandbox, core tier), the tests that write in-repo `.aw/state/`, and spec `76hik-sih74`.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| E-01 step 1, git probe | `check-ignore` on `.aw/state/checkup/last.json` | `check-ignore` on `.aw/state/`, with the reason and the measured git result | PR-001 |
| E-01 step 1, new bullet | No caching | Bounded memo keyed by anchor, cleared by `clear_checkout_control_root_cache()` | PR-004 |
| E-01 step 2, Condition B | `rec_source != builtin_defaults`; enums with no module | `rec_source in (project_durable_config, machine_local_binding)`; import from `agent_workflows.project_schema`; reason | PR-002, PR-003 |
| Goal mermaid node F, note under diagram | "not builtin_defaults" | Names the two allowed sources; notes that `G` probes the directory | Consistency with PR-001, PR-002 |
| E-03 test 1 | `doctor.inspect_repo(repo)` "reads the saved record" | Asserts on the `checkup` evidence entry; adds `work` and `suite-baselines` routing asserts | PR-005 |
| E-03 test 5 | Three ignore variants | Adds the subtree-only `/.aw/state/checkup/` variant | PR-001 |
| E-03 test 6 | Tracked and unconfigured controls only | Adds a user-level `default_records_backend` control and cache clearing in setUp/tearDown | PR-002, PR-004 |
| E-03 expected outcome, E-04, Required tests | Five regression files | Adds `tests/test_resolve_plan_path_typed.py` and `tests/test_legacy_finalize.py` | PR-006 |
| Project conventions | No suite-baseline consequence; Condition B rationale used `!= builtin_defaults` | States the suite-baseline worktree move; rationale names the stored-placement predicate | PR-002, PR-006 |
| Proposed changes item 3, V-01 | Old test list | Names the two new test variants | Bijection with revised E-03 |
| Spec / documentation sync | "No separate specification" with no evidence | Cites spec `76hik-sih74` and why it stays unamended | Verifiable citation |

#### Issues

None.

### Step T

1. Yes: `ipd_lifecycle.control_state_dir` is shared by `checkup.checkup_dir`, `work_cmd._work_dir`, and `runner_shared.suite_baseline_checkout_path`, so the change moves where three kinds of runtime state are written.
2. No.
3. No: 4 E-items in 4 task groups, 3 Scope-Paths.
4. Yes: no `.spec.md` path in Scope-Paths.
5. Medium: a wrong routing predicate either leaves state committable (the bug) or silently moves state for repositories that never asked for it, and the suite-baseline worktree location moves with it.

Tier: standard.

### Step R1

- Checked: every cited symbol exists with the claimed behavior. `control_state_dir` reroutes only when `clean_delta_control_root` is not `None`. `checkout_main_root` is pure and spawns no subprocess. `_is_project_marker` requires `system`/`records`/`config` for `.aw` and `workflows`/`plans`/`docs`/`prompts`/`comms`/`backlog` for `.agents`. `resolve_project_context` resolves `records_backend` through explicit flag, machine-local binding, durable config, preset, named profile, user global default, then built-in `home`. `checkup.run_checkup_cli` relativizes `Saved record:` with `clean_delta_control_root` only. `doctor.inspect_repo` reads `checkup.read_checkup_record` and appends an `Evidence(key="checkup")`.
- The ignore probe used a checkup-only path although the accessor serves three subtrees (PR-001).
- Condition B's `!= builtin_defaults` test also matches `global_defaults` and `named_global_profile` (PR-002).
- `RecordsBackend` and `PrecedenceLevel` are defined in `agent_workflows/project_schema.py`, not `project_context` (PR-003).

### Step R2

- Checked: E/V bijection 4/4; Scope-Paths cover every edited or created file; `Item-Dependencies: none` is correct for Order 1 of a one-child Set; each V-item demands pasted diff and runner output. The backlog `49rug-seh68` acceptance criteria (no unignored state in a legacy repo; clean `git status --porcelain`) map to E-03 tests 1, 2, and 4.
- E-03 test 1 asserted that `doctor.inspect_repo` "reads the saved record" with no observable to check (PR-005).
- `tests/test_resolve_plan_path_typed.py` writes in-repo `.aw/state/suite-baselines/` fixtures and `tests/test_legacy_finalize.py` mixes `.agents/` and `.aw/` trees; neither was in the regression list (PR-006).

### Step R3

- Checked: the change only moves where gitignored-by-intent runtime state is written; it creates no files in the target checkout, deletes nothing, and edits no ignore files. `git check-ignore` runs through the shared `_git` wrapper with a fixed argument list. The `Saved record:` display stops printing an absolute machine path, which reduces local-path leakage. `--agent` `record_path` stays raw by design (declined in Deferred).
- No new security finding.

### Step R4

- Checked: A data model: no schema change. C reuses `clean_delta_control_root`, `checkout_main_root`, `_is_project_marker`, and `resolve_project_context`; leaves `clean_delta_control_root` and `checkout_control_root` unchanged for `worktree_lease` and `oc_runipd`. D invariants: tracked canonical repos and unconfigured fixtures keep `<repo>/.aw/state/`, each mapped to an E-03 test. E tests drive `cli.main(["checkup", ...])`, `checkup.perform_checkup`, and the accessors (P16 compliant). F smallest design: writing `.aw/.gitignore` during checkup is correctly declined because it would itself add `?? .aw/`. Performance: an uncached `git check-ignore` per call would run several times per command (PR-004). Spec sync: spec `76hik-sih74` names the default in-repo path for the red-CI gate; the gate contract is unchanged, so no amendment is needed.
- Moving suite-baseline worktrees to AW_HOME for legacy and Condition-B repositories was unstated (PR-006).

### Step S5

- Checked: no question needs a human. The routing predicate, the probe path, and the provenance set are all resolved from repository evidence (`project_context._stored_physical_classes` precedent and a measured `git check-ignore` run).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | D invariant (correctness) | `work_cmd._work_dir` and `runner_shared.suite_baseline_checkout_path` both call `ipd_lifecycle.control_state_dir`; scratch repo with root `.gitignore` `/.aw/state/checkup/`: `check-ignore .aw/state/checkup/last.json` rc 0, `.aw/state/` rc 1, `.aw/state/work/x/l.json` rc 1 (git 2.43) | Probing `.aw/state/checkup/last.json` lets a checkup-only ignore rule mark the whole state tree as protected, so `work/` leases and suite-baseline worktrees would still land unignored in the checkout. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 probes `.aw/state/` (rc 0 for `.aw/state/` and `.aw/state/*` rules); E-03 test 5 adds the subtree-only variant. |
| PR-002 | MEDIUM | IN-SCOPE | C compatibility | `project_context.resolve_project_context` sets `GLOBAL_DEFAULTS` for `user_cfg_data["default_records_backend"]` and `NAMED_GLOBAL_PROFILE` for a profile; `project_context._stored_physical_classes` treats the backend as stored only for `project_durable_config` or `machine_local_binding` | `rec_source != builtin_defaults` would let one user-level default reroute every unconfigured `.aw/` repository and test fixture on the machine. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Condition B requires `project_durable_config` or `machine_local_binding`; E-03 test 6 adds a `default_records_backend` control that must not reroute. |
| PR-003 | LOW | IN-SCOPE | G executability | `agent_workflows/project_schema.py` `class RecordsBackend`, `class PrecedenceLevel(str, Enum)` | The plan used both enums without naming their module; the natural guess, `project_context`, re-exports them only incidentally. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 names `agent_workflows.project_schema` and a lazy import. |
| PR-004 | LOW | IN-SCOPE | Performance | `checkup.checkup_dir` reached by record path, lock path, read, write, and display; `ipd_lifecycle._CONTROL_ROOT_CACHE` precedent; `clear_checkout_control_root_cache` | An uncached `git check-ignore` subprocess would run on every `control_state_dir` call in a Condition-B repository. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 memoizes per anchor with a bounded dict cleared by `clear_checkout_control_root_cache()`; E-03 clears it in setUp/tearDown. |
| PR-005 | LOW | IN-SCOPE | E testing | `doctor.inspect_repo` calls `_chk.read_checkup_record(repo_root)` and appends `Evidence(key="checkup", value={"summary", "warning", "record"})` | "`doctor.inspect_repo(repo)` reads the saved record" named no observable, so the assertion could not be written as stated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 test 1 asserts the `checkup` evidence entry's `value["record"]` is not `None`, and adds `work`/`suite-baselines` routing asserts. |
| PR-006 | LOW | IN-SCOPE | C compatibility | `runner_shared.suite_baseline_checkout_path` returns `control_state_dir(...)` and creates a detached `git worktree` there; `tests/test_resolve_plan_path_typed.py` writes `.aw/state/suite-baselines/base1`; `tests/test_legacy_finalize.py` uses `.agents/` and `.aw/` trees | The suite-baseline worktree moves to AW_HOME for legacy and Condition-B repositories, and two affected test files were missing from the regression list. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Project conventions states the move and why it is intended; E-03, E-04, and Required tests add both test files. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which path proves `.aw/state/` is ignored? | The `.aw/state/` directory itself | Per-parts probe (rejected: one accessor, one answer, and a partial rule still leaves sibling subtrees unignored) | Measured `git check-ignore` results in PR-001 | yes |
| D-2 | Which `records_backend` sources count as configured `home`? | `project_durable_config` and `machine_local_binding` | Anything but `builtin_defaults` (rejected: user-level defaults reroute every repository) | `project_context._stored_physical_classes` | yes |
| D-3 | Review tier | standard | simple | Step T answers 1 yes, 5 medium | yes |

## Round 2

This re-review ran at HEAD `be32ef98c7c2932197047fad4cc1eb7a40003aaf` in an isolated runner review-sweep lane worktree after `10guy-tug80` was demoted from `approved` to `to-review` following metadata-v2 migration and subsequent commits. The target plan at `.aw/records/plans/pending/20261121-routecontrol-01-10guy-tug80-route-control-state-to-aw-home-for-legacy-agents-and-unignor.ipd.md` was committed and clean at turn start, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, `error: 0`, `warning: 0`, `info: 1` `IPD-Z603` on E-04). Static verification against current `agent_workflows/ipd_lifecycle.py`, `agent_workflows/checkup.py`, `agent_workflows/project_context.py`, `agent_workflows/project_schema.py`, `agent_workflows/doctor.py`, `agent_workflows/config.py`, `agent_workflows/work_cmd.py`, `agent_workflows/runner_shared.py`, `agent_workflows/worktree_lease.py`, `agent_workflows/oc_runipd.py`, `Makefile`, spec `76hik-sih74`, backlog `49rug-seh68`, and all 7 regression test files confirmed every technical symbol, routing predicate, and provenance contract remains exact at HEAD. Three governance/verification findings (`PR-201`..`PR-203`) were fixed in place.

### Proofreading

Checked `.aw/records/plans/pending/20261121-routecontrol-01-10guy-tug80-route-control-state-to-aw-home-for-legacy-agents-and-unignor.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-04`, `Spec / documentation sync`, `V-04`, `Approval and execution gate` | Cited legacy `- Scope-Paths:` bullet; `Approval and execution gate` omitted never-push, `--scope-reason`/`--scope-ack`, safety stop, no-hand-`git mv`, explicit resolved-OQ precondition, and backlog `49rug-seh68` closure | Replaced `- Scope-Paths:` with `scope_paths` in `.aw/records/meta/10guy-tug80.jsonl` (`aw show 10guy-tug80`) and added all required `steps/s7-finalize.md` execution-contract clauses plus backlog `49rug-seh68` closure | PR-201, metadata-v2 alignment and execution-contract completeness. |
| `E-04`, `V-04` | Listed all 8 test filenames inline in `E-04` (triggering `IPD-Z603`) and demanded zero repo-wide errors from `aw check all --agent` | Referenced the targeted suites in `## Required tests / validation` from `E-04` and demanded no new findings or regressions introduced by this plan in `aw check all --agent` | PR-202, prevents pre-existing repo findings from blocking execution and clears `IPD-Z603`. |
| `V-03` | Claimed "zero source-inspection tests" without a concrete check command | Added `rg -n "^(import|from) (inspect|ast)\b" tests/test_checkup_legacy_state_routing.py` (expecting exit 1) | PR-203, concrete P16 verification evidence. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | | | | | |

### Step T

1. Yes: `agent_workflows/ipd_lifecycle.py::control_state_dir` is shared by `checkup.checkup_dir`, `work_cmd._work_dir`, and `runner_shared.suite_baseline_checkout_path`, changing where runtime state is stored for legacy `.agents/` and unignored `Backend: home` repositories.
2. No: does not touch private-data sanitizers, commit locks, worktree isolation boundaries, or sandboxes.
3. No: 4 `E-*` items in 4 task groups, 3 `scope_paths`.
4. Yes: `scope_paths` in `.aw/records/meta/10guy-tug80.jsonl` explicitly lists `agent_workflows/ipd_lifecycle.py`, `agent_workflows/checkup.py`, and `tests/test_checkup_legacy_state_routing.py`.
5. Yes: an incorrect routing predicate could either keep writing unignored runtime state into clean checkouts or misroute existing `.aw/state/` test fixtures and suite-baseline worktrees.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/meta/10guy-tug80.jsonl`, `.aw/records/meta/49rug-seh68.jsonl`, `.aw/records/backlog/graduated/20261121-pubrun-bugs-01-49rug-seh68-checkup-unignored-aw-state-legacy-repo.backlog.md`, `agent_workflows/ipd_lifecycle.py` (`_CONTROL_ROOT_CACHE`, `_CONTROL_ROOT_CACHE_MAX`, `clear_checkout_control_root_cache`, `clean_delta_control_root`, `checkout_control_root`, `control_state_dir`, `_git`), `agent_workflows/checkup.py` (`CHECKUP_STATE_REL`, `checkup_dir`, `run_checkup_cli`), `agent_workflows/project_context.py` (`ProjectContextError`, `checkout_main_root`, `_is_project_marker`, `_stored_physical_classes`, `has_stored_records_placement`, `resolve_project_context`), `agent_workflows/project_schema.py` (`RecordsBackend`, `PrecedenceLevel`), `agent_workflows/doctor.py` (`inspect_repo` checkup evidence), `agent_workflows/config.py` (`config_dir`), `agent_workflows/work_cmd.py`, `agent_workflows/runner_shared.py`, `agent_workflows/worktree_lease.py`, `agent_workflows/oc_runipd.py`, `Makefile` (`typecheck`), spec `76hik-sih74`, and all 7 regression test files (`tests/test_checkup_legacy_state_routing.py` not yet created).
- Checked: Live probe of `project_context.resolve_project_context` on `{"schema_version": 2, "records_backend": "home"}` confirmed `records_backend == "home"` and `provenance["records_backend"]["source"] == "project_durable_config"`.

### Step R2

- Checked: 1:1 bijection (`E-01..E-04` <-> `V-01..V-04`, `highest_e_allocated: "04"`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04`), `scope_paths` completeness, `item_dependencies: []`, `from_backlog: "49rug-seh68"`, `blocks_release: "next"`, `Carrier-Declined` carriers on `## Deferred / out of scope`, runtime reachability of `V-01..V-04`, and full execution contract in `## Approval and execution gate`.

### Step R3

- Checked: Security and privacy full form. `_git(anchor, ["check-ignore", "-q", "--", ".aw/state/"])` passes fixed arguments with `--` separator; routing avoids writing untracked runtime files into target checkouts; `Saved record:` relativization via `home_state_project_root` removes absolute machine-path leaks.

### Step R4

- Checked: Correctness and data integrity (bounded cache cleared by `clear_checkout_control_root_cache()`, total error handling, unchanged `clean_delta_control_root`/`checkout_control_root` semantics, `.aw/state/` directory-level ignore probe, stored-placement provenance filter), anti-regression (all 7 existing test files verified present with cited symbols intact), P16 verification (`rg` check added to `V-03`), right-sizing (4 focused E-items, 3 `scope_paths`, zero `IPD-Z603` after tightening E-04), Mermaid diagram alignment with E-01, and truthful `## Spec / documentation sync` (`76hik-sih74` accurately cited).

### Step S5

- Checked: `## Open questions` is `None`. No human decision needed (`questions: []` written to the lane outcome JSON). Recorded self-resolved decision `D-1` (`Reversible: yes`).

### Pass 2

- Swept the complete revised plan to verify zero lingering `- Scope-Paths:` references, full execution-contract compliance, `4/4` E/V bijection, and clean `aw ipd lint --phase review-finalize --agent` (`exit: 0`, `findings: 0`).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R2 / S7 / Execution Contract & Metadata v2 Drift | .aw/records/plans/pending/20261121-routecontrol-01-10guy-tug80-route-control-state-to-aw-home-for-legacy-agents-and-unignor.ipd.md:94,144,170,174-179; .aw/records/meta/10guy-tug80.jsonl:1; .aw/system/workflows/plan-review/steps/s7-finalize.md:31-46 | `## Approval and execution gate` omitted required execution-contract clauses (never-push, no `git add -A`/`-a`, `--scope-reason`/`--scope-ack`, narrow safety stop, no hand `git mv` to `executed/`, resolved-OQ precondition, and backlog `49rug-seh68` closure), and four sections still cited the retired `- Scope-Paths:` bullet instead of `scope_paths` in `.aw/records/meta/10guy-tug80.jsonl`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced retired `- Scope-Paths:` references with `scope_paths` in `.aw/records/meta/10guy-tug80.jsonl` (`aw show 10guy-tug80`) and expanded `Approval and execution gate` with the full execution contract and post-finalization `49rug-seh68` closure. Recommendation strength: very strong. |
| PR-202 | MEDIUM | IN-SCOPE | R2 / Evidence Feasibility & E-04 Density | .aw/records/plans/pending/20261121-routecontrol-01-10guy-tug80-route-control-state-to-aw-home-for-legacy-agents-and-unignor.ipd.md:94-96,170; `aw ipd lint --phase author` (`IPD-Z603`) | `E-04`/`V-04` required zero repo-wide errors from `aw check all --agent` (brittle if unrelated pre-existing repository findings exist), and `E-04` repeated all 8 test filenames inline, triggering `IPD-Z603`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` and `V-04` to require no new findings or regressions introduced by this plan in `aw check all --agent` while keeping zero-error bars for pytest/typecheck/sanitize, and referenced `## Required tests / validation` from `E-04` to clear `IPD-Z603`. Recommendation strength: strong. |
| PR-203 | LOW | IN-SCOPE | R4 / P16 Verification Completeness | GUIDING_PRINCIPLES.md#16; .aw/records/plans/pending/20261121-routecontrol-01-10guy-tug80-route-control-state-to-aw-home-for-legacy-agents-and-unignor.ipd.md:77,165 | `E-03` forbids `inspect`/`ast`/source-regex checks against production code, but `V-03` did not specify a concrete verification command for zero `inspect`/`ast` imports. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `rg -n "^(import|from) (inspect|ast)\b" tests/test_checkup_legacy_state_routing.py` (expecting exit 1) to `V-03`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `E-04` / `V-04` demand zero repo-wide findings from `aw check all --agent`, or zero new findings/regressions introduced by this plan? | Require zero failures on targeted pytest, bare `python3 -m pytest`, `make typecheck`, and `aw sanitize --agent`, and zero new findings or regressions introduced by this plan in `aw check all --agent`. | Demand exit 0 repo-wide from `aw check all --agent` (can fail on unrelated pre-existing repo findings). | Repository corpus already carries unrelated pre-existing metadata/lint advisories; matches `75yiv-tuq43` `E-03` convention. | yes |

---
subject: 48nes-neh55
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/48nes-neh55.jsonl; use `aw show 48nes-neh55`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 48nes-neh55

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `## Project conventions discovered`, `## Proposed changes` item 1, `V-01` | Checked whether `cwd` contains any `agent_workflows/` directory without checking `__init__.py` or exempting `REPO_ROOT` | Required guard (d) to fall back only when `(effective_cwd / "agent_workflows" / "__init__.py").is_file()` and `effective_cwd.resolve() != REPO_ROOT.resolve()`, and added self-test coverage for non-package `agent_workflows/foo.py` interception | Prevents `inproc_pinned_cli()` from silently skipping all calls in `tests/test_merge_gate_spec_anchors.py` (which creates `agent_workflows/foo.py` with no `__init__.py`) and when `cwd` is `REPO_ROOT` (`PR-001`) |
| `E-01`, `## Proposed changes` item 1, `## Required tests`, `V-01` | Omitted `AW_PINNED_CHILD="1"`, `check=True` `CalledProcessError`, binary-mode/custom-stream passthrough, `shell=True`/non-sequence guards, and nested entry | Required `env_overrides={"AW_PINNED_CHILD": "1"}`, `CalledProcessError` under `check=True`, passthrough for `shell=True`, non-`list`/`tuple` `cmd`, binary mode, `bytes` `input`, and custom `stdin`/`stdout`/`stderr` handles, plus nested restoration | Matches `_AW_PIN_BOOTSTRAP` and `subprocess.run` contracts and prevents re-exec or silent error swallowing (`PR-002`) |
| `E-03`, `E-04`, `## Proposed changes` items 3 & 4 | Assumed `TestProductionFixIt` had an existing `setUp` and omitted `register_process_tempdir` cleanup and return contract for `_init_repo_with_conforming_plan` | Noted adding `setUp` to `TestProductionFixIt` (with `addCleanup`) and required `tests/support.py::register_process_tempdir`, transient-lock ignore filtering, and `(repo, id6) -> plan_path` preservation in `E-04` | Matches actual test classes and repository tempdir-cleanup convention (`PR-003`) |
| `E-01`..`E-04`, `V-01`..`V-04` | Used rigid "identical collected test counts" bars in `V-02`/`V-04` and omitted the < 2.0s core-tier runtime constraint on new tests added to `tests/test_fix_it_global_caps.py` | Required < 2.0s (0 unlisted slow tests) on new `inproc_pinned_cli` self-tests and replaced strict count-equality bars with non-deletion (`after >= before`, re-derived at execution time) plus explicit pinned behaviors | Follows R2 re-derivation convention and prevents unlisted slow-test failures (`PR-004`) |
| Task group 1, `E-01`..`E-05`, `## Project conventions`, `## Deferred`, `## Required tests`, `V-01` | Five `tests/support.py::inproc_pinned_cli` (proposed) citations lacked `(proposed)`, three prose citations used pytest `path::Class::method` syntax, and `JSON` was unexpanded | Added `(proposed)` to all `tests/support.py::inproc_pinned_cli` (proposed) citations, rewrote the three `path::Class::method` citations to `path::Class.method`, expanded `JSON`, and structured `E-01` into numbered steps | Resolves all 8 `aw check citations` findings and meets `technical-writing.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes (internal test seam shared across Set `testeff3`): introduces `tests/support.py::inproc_pinned_cli` (proposed) consumed by sibling plans `30tep-pev34` (Order 03) and `88kaq-zur69` (Order 04), while altering no production spec, CLI option, output format, or configuration key.
2. No. All 5 `scope_paths` are under `tests/`; zero production files (`agent_workflows/` or `quickpipe.excluded_paths`) are modified.
3. No. Five E-items across 3 task groups touching 5 test files in one cohesive Order 02 child plan.
4. Yes. `.aw/records/meta/48nes-neh55.jsonl` declares all 5 `scope_paths` (`tests/support.py`, `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, `tests/test_lane_rule_break_detection.py`) and `item_dependencies: none`.
5. Yes. A defect in `inproc_pinned_cli`'s `subprocess.run` wrapper (failing to restore `subprocess.run`, omitting `AW_PINNED_CHILD="1"`, breaking `check=True` or binary-mode callers, or masking a shadowing `agent_workflows/__init__.py`) would break or invalidate tests across Orders 02, 03, and 04.
- Selected tier: `standard` (questions 1 and 5 are "yes"; questions 2 and 3 are "no"; full `R1` through `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (initial 8 unresolved hits: 5 missing `(proposed)` on `tests/support.py::inproc_pinned_cli` (proposed) and 3 `path::Class::method` hits; 0 unresolved after `PR-005`), `.aw/records/meta/48nes-neh55.jsonl`, orchestrator `77meg-kiq16`, backlog `38fax-dub38`, `agent_workflows/runner_shared.py` (`run_checked:1060`, `check_lane_type_safety:10846`, `check_lane_hook_bypass:14335`, `production_set_retry_decision:40999`, `fix_it_cap_decision:41290`, `suite_baseline_absent:44979`, `start_suite_baseline:45359`, `_AW_PIN_BOOTSTRAP:54242`, `_AW_PIN_PROBE:54249`, `pinned_module_argv:54290`, `driver_finalize:54873`), `agent_workflows/checkout_pin.py:10-11,88` (`AW_PINNED_CHILD`), `agent_workflows/render_stream.py` (`_ACTIVE_STATUSLINE:2918,3173`), `agent_workflows/spec_citations.py::new_stale_anchors:498`, `agent_workflows/host_sandbox_profile.py::memoized_runner_safety_verdicts:1142`, `tests/support.py` (`_pinned_env:666`, `run_cli_inproc:721`, `clone_template_git_repo:533`), `tests/test_fix_it_global_caps.py`, `tests/test_production_fix_it.py`, `tests/test_merge_gate_spec_anchors.py`, and `tests/test_lane_rule_break_detection.py`.
- Verified all 4 mutation targets exist as top-level functions exercised by their target suites (including `production_set_retry_decision` via `test_e10_07_set_finding_refusal_exit_0_turn_retry_skipped`), caught the `agent_workflows/foo.py` directory collision with guard (4) (`PR-001`), caught `_AW_PIN_BOOTSTRAP` / `subprocess.run` contract gaps (`PR-002`), and verified `TestProductionFixIt` has no existing `setUp` (`PR-003`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (5 test-only files, strictly disjoint from Set `testeff3` Orders 01 and 03-06), `item_dependencies: none`, `from_backlog: 38fax-dub38`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised prose preconditions), live-artifact/test-count re-derivation convention (`PR-004`), runtime-demonstration reachability (`V-01`, `V-05`), carrier validity (`30tep-pev34` and `17fej-puq13` both exist in `pending/` and both depend on `executed:48nes-neh55`, so neither can discharge prematurely), and `## Approval and execution gate` execution contract (all 5 required elements present and conformant).

### Step R3

- Checked: full security and privacy rubric across `tests/support.py` and the 4 test suites.
- `inproc_pinned_cli()` is strictly opt-in, default-off, lives only in `tests/support.py`, never runs in production, never modifies `agent_workflows/runner_shared.py`, and leaves all real `lanetruth` / `ttywedge` subprocess-pinning suites untouched.
- `PR-001` ensures a real shadowing `agent_workflows/__init__.py` package outside `REPO_ROOT` still falls back to real subprocess pinning.
- `PR-002` ensures `shell=True`, binary-mode calls, custom stream redirections, and non-matching commands (`git`, `pre-commit`, `mypy`, `pytest`, `_AW_PIN_PROBE`, fake agent scripts) pass straight through to the real `subprocess.run`, and that `subprocess.run` is unconditionally restored in `finally`.

### Step R4

- Checked: correctness and data integrity (`PR-001` guard (d) `__init__.py` + `REPO_ROOT` exemption; `PR-002` `AW_PINNED_CHILD="1"`, `check=True` `CalledProcessError`, binary/custom-stream passthrough, `RLock` serialization, and nested restoration), architecture and KISS (reuses `tests/support.py::run_cli_inproc`, `clone_template_git_repo`, and `register_process_tempdir`; zero production code edits), anti-regression and domain invariants (real `pre-commit` hooks, `git` worktrees, `new_stale_anchors`, fix-it caps, and production fix-it turns stay intact), testing and verification (behavioral-only tests under P16, fast < 2.0s self-tests for `inproc_pinned_cli`, four post-commit `tools/mutation_probe.py` killed verdicts, `mypy`), right-sizing (5 E-items, 5 `scope_paths`, cohesive scope), Mermaid `flowchart TD` alignment (`technical-writing.md` requirement 12), and `## Spec / documentation sync` (`N/A` verified).

### Step S5

- Checked: `## Open questions` (`No open questions`), `IPD-Q502` (zero disguised human preconditions), `## Deferred / out of scope (with reason)` (`30tep-pev34` and `17fej-puq13` both live pending plans depending on `executed:48nes-neh55`), and Round 1 findings (`PR-001` through `PR-005`).
- All five findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero human decisions are needed (`questions: []` in the outcome JSON), and no open questions were autonomously resolved from evidence (`### Decisions` omitted).

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all five findings were fixed cleanly in place without introducing new ambiguities or questions, and `aw ipd lint --phase review-finalize --agent` plus `aw check citations` pass cleanly.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R2 Executability | `tests/test_merge_gate_spec_anchors.py::_get_merge_gate_fixture_template:90-97`; `agent_workflows/runner_shared.py::runner_package_root:54266`; plan `E-01` guard (4) and `E-02` | `E-01` guard (4) skipped interception whenever `cwd` contained an `agent_workflows/` directory, which would silently disable `inproc_pinned_cli()` across every test in `tests/test_merge_gate_spec_anchors.py` (whose fixture creates `agent_workflows/foo.py` with no `__init__.py`) and when `cwd` is `REPO_ROOT`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Proposed changes` item 1, and `V-01` to fall back only when `(effective_cwd / "agent_workflows" / "__init__.py").is_file()` and `effective_cwd.resolve() != REPO_ROOT.resolve()`, and added self-test coverage for both cases. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness & Compatibility | `agent_workflows/runner_shared.py::_AW_PIN_BOOTSTRAP:54242-54247`; `agent_workflows/checkout_pin.py:88`; `tests/support.py::run_cli_inproc:721-806` | `E-01`'s `inproc_pinned_cli()` wrapper omitted `AW_PINNED_CHILD="1"` (needed to match `_AW_PIN_BOOTSTRAP` and prevent checkout re-exec), `check=True` `CalledProcessError` semantics, passthrough for `shell=True`/non-`list`/`tuple` `cmd`/binary mode/`bytes` `input`/custom stream handles, and nested context-manager restoration. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `AW_PINNED_CHILD="1"`, `check=True` `CalledProcessError`, passthrough guards, and nested restoration requirements to `E-01`, `## Proposed changes` item 1, and `V-01`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 References / R4 Anti-Regression | `tests/test_production_fix_it.py::TestProductionFixIt:339-342`; `tests/test_lane_rule_break_detection.py::_init_repo_with_conforming_plan:81-111` | `E-03` referred to `TestProductionFixIt.setUp` (which does not yet exist and must be added), and `E-04` omitted `tests/support.py::register_process_tempdir` cleanup, transient-lock copy filtering, and `_init_repo_with_conforming_plan`'s `(repo, id6) -> plan_path` return contract. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-04`, and `## Proposed changes` items 3 & 4 to specify adding `TestProductionFixIt.setUp` and preserving `register_process_tempdir` cleanup and `_init_repo_with_conforming_plan`'s return contract. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability / Re-derivation | `tests/test_fix_it_global_caps.py` (unmarked core-tier module); plan `E-01`, `V-01`, `V-02`, `V-03`, `V-04` | New `inproc_pinned_cli` self-tests added to unmarked `tests/test_fix_it_global_caps.py` run in the core tier and must stay under 2.0s (`tests/slow_allowlist.txt` is not in scope), and `V-02`/`V-04` used rigid "identical collected test counts" bars instead of non-deletion (`after >= before`) plus explicit pinned behaviors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the < 2.0s (0 unlisted slow tests) requirement to `E-01`/`V-01` and updated `V-02`, `V-03`, and `V-04` to require zero removed tests (`after >= before`, re-derived at execution time) plus explicit pinned behaviors. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P / R1 Citations | `aw check citations` (8 unresolved hits at lines 18, 22, 51, 52, 85, 97, 115); `.aw/system/workflows/technical-writing/technical-writing.md` | Five citations to `tests/support.py::inproc_pinned_cli` (proposed) lacked `(proposed)`, three prose citations used pytest `path::Class::method` syntax instead of Section 11.1 `path::Class.method`, `JSON` was unexpanded, and `E-01` was a dense single paragraph. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `(proposed)` to all `tests/support.py::inproc_pinned_cli` (proposed) citations, rewrote the three `path::Class::method` citations to `path::Class.method`, expanded `JSON`, and structured `E-01` into numbered steps. Recommendation strength: strong. |

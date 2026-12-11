---
subject: 15but-vix35
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/15but-vix35.jsonl; use `aw show 15but-vix35`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 15but-vix35

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Described `82tac-foz42` as an "open backlog item" and claimed uncached preset installs in `test_placement_switch_companion_execute.py` | Noted `82tac-foz42` is `graduated` and described the actual repeated fixture setup work | Factual accuracy (`PR-001`, `PR-005`) |
| `E-01`, `V-01`, `## Project conventions`, `## Findings` (`F-01`), `## Proposed changes` item 1 | Claimed `_Scratch.install(CLEAN)` ran uncached full installs per test, asked to extend `copy_installed_local_only_world` to accept `completely-clean-target`, and omitted `tests/test_repo_template.py`'s `"Test User"` identity contract and fault-point loop commit overhead | Corrected facts (zero existing tests call `_Scratch.install(CLEAN)`; `copy_installed_local_only_world` already accepts `preset="completely-clean-target"`; fault-point loops in `test_case_2_*` and `test_case_3_*` repeat `customize_project_json` + `add_user_record` + `init_repo` commits), preserved `get_template_repo`'s `"Test User"` identity, and required re-derived pass counts + host `.git/config` verification | Align `E-01` with real runtime hotspots and protect `tests/test_repo_template.py` (`PR-001`, `PR-004`) |
| `E-02`, `E-03`, `## Project conventions`, `## Proposed changes` items 2-3 | Cached only `.gitignore`/`base.txt` in `test_fix_it_global_caps.py` (leaving plan commit per subTest) and did not explicitly key `test_merge_gate_spec_anchors.py`'s cache as `(template_dir, intro_line)` by `id6` | Specified keying `_setup_driver_fixture`'s cached committed repo by `(id6, setid)` (including `_create_caps_plan`) and keying `_setup_fixture`'s cached `(template_dir, intro_line)` by `id6` (preserving `self._intro_line` across all 7 `spc001` dual-host tests) | Eliminate per-subTest setup commits and preserve `self._intro_line` (`PR-002`) |
| `E-01`..`E-04`, `V-01`..`V-04` | Hardcoded authoring-time collected test counts (`17`, `27`, `7`, `13`) as pass bars and omitted host `.git/config` checks on `V-01`..`V-04` | Moved authoring counts to context, required matching re-derived before/after pass counts with 0 failures, and required verifying host `.git/config` untouched across `V-01`..`V-04` | Satisfy `r2-executability.md:67` re-derivation rule (`PR-004`) |
| `E-05`, `V-05`, `## Proposed changes` item 5, Mermaid flowchart | Ran `tools/mutation_probe.py` without committing `E-01`..`E-04` first and did not require verifying `head` or `baseline_failing: 0` | Required committing `E-01`..`E-04` via `aw commit 15but-vix35 -- ...` before probing, required pasting `git rev-parse HEAD` alongside JSON proving `head` match, `baseline_failing: 0`, `verdict: "killed"`, and `newly_failing_total > 0`, kept `E-05` concise to clear `IPD-Z603`, and synchronized the Mermaid diagram | Prevent probing pre-migration `HEAD` (`PR-003`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - modifies shared test helper module `tests/repo_template.py` (imported across test suites and tested by `tests/test_repo_template.py`), fulfilling Order 03 of Set `testeff2` (`91juq-daf71`).
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - modifies only `tests/repo_template.py` and four test files; touches none of the seven guarded production modules.
3. Large or cross-cutting across modules or Set coordination: **No** - 5 E-items across 3 task groups touching 5 test files with `item_dependencies: none`.
4. All modified files listed in `scope_paths`: **Yes** - `scope_paths` declares `['tests/repo_template.py', 'tests/test_placement_switch_companion_execute.py', 'tests/test_fix_it_global_caps.py', 'tests/test_merge_gate_spec_anchors.py', 'tests/test_production_fix_it.py']`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - changing `tests/repo_template.py::get_template_repo`'s `"Test User"` identity breaks `tests/test_repo_template.py`, caching `_setup_fixture` without preserving `self._intro_line` breaks spec-anchor tests, improper `project_id` rebinding breaks placement-switch assertions, and running `tools/mutation_probe.py` before committing validates pre-migration `HEAD`.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261211-testeff2-03-15but-vix35-migrate-placement-and-fix-it-integration-suites-onto-cached.ipd.md`, `.aw/records/meta/15but-vix35.jsonl`, backlog `82tac-foz42` (`graduated`), Set `testeff2` orchestrator `91juq-daf71` and siblings (`92naf-nop94`, `88sug-qox37`, `57nig-ven20`), `tests/repo_template.py` (`get_template_repo:21-79`, `get_installed_template_repo:110-172`, `copy_installed_template_repo:175-211`, `_get_installed_world_template:234-296`, `copy_installed_local_only_world:299-349`, `copy_installed_companion_world:352-405`), `tests/test_repo_template.py` (4 tests; `test_copy_keeps_local_identity:59-69` asserts `user.name == "Test User"`), `tests/test_placement_switch_companion_execute.py` (17 tests, 6 allowlisted; `_Scratch:115-245`, `CLEAN` defined at `L48` and never passed to `_Scratch.install`; fault-point loops at `L647-860`), `tests/test_fix_it_global_caps.py` (27 tests, 5 allowlisted; `test_initialize_run_core_freezes_fix_it_caps:70-150`, `_setup_driver_fixture:760-815` called 5 times), `tests/test_merge_gate_spec_anchors.py` (7 tests, 6 allowlisted; `_setup_fixture:64-146` called 7 times all with `id6="spc001"`), `tests/test_production_fix_it.py` (13 tests, 10 allowlisted; `_make_test_repo:46-61` called 15 times), `agent_workflows/placement_switch.py::execute_placement_switch:3420`, `agent_workflows/runner_shared.py::fix_it_cap_decision:40308`, `agent_workflows/spec_citations.py::new_stale_anchors:498`, `agent_workflows/runner_shared.py::production_set_retry_decision:40017`, and `tools/mutation_probe.py::probe:223-295`.
- Found and fixed `PR-001` (`CLEAN` unused in `test_placement_switch_companion_execute.py`, `copy_installed_local_only_world` already supports `CLEAN`, real hotspot in fault-point loop commits, and `"Test User"` contract in `tests/test_repo_template.py`), `PR-002` (keyed `(id6, setid)` and `(template_dir, intro_line)` caching in `E-02`/`E-03`), `PR-003` (commit before `tools/mutation_probe.py`), `PR-004` (hardcoded test counts), and `PR-005` (`82tac-foz42` status, `IPD-Z603` concision on `E-05`, Mermaid sync).

### Step R2

- Checked: `E-01`..`E-05`, `V-01`..`V-05`, `scope_paths`, `item_dependencies: none`, `## Required tests / validation`, `## Deferred / out of scope`, `## Open questions`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), zero hardcoded test counts as `V-*` bars after `PR-004`, zero disguised human preconditions (`IPD-Q502`), valid `- Carrier:` / `- Carrier-Declined:` entries on all three deferred items, conditional managed-runner vs standalone finalize ownership in `## Approval and execution gate`, and runtime-demonstration reachability for all five `V-*` items (after `PR-003` ordered committing before `tools/mutation_probe.py`).
- Verified `aw ipd lint --phase author --agent` (pre-edit, exit 0, 0 findings) and `aw ipd lint --phase review-finalize --agent` (post-edit, exit 0, 0 findings, `conforming`).

### Step R3

- Checked (full form, `standard` tier):
  - **Identity & authorization**: N/A (test helper and test files only).
  - **Host `.git/config` & temp isolation**: worker-cached templates are built under process-private `tempfile.mkdtemp(...)` directories cleaned via `atexit`, using `tests/support.py::clone_template_git_repo` (`clean_git_env()`, `--local`, and `--absolute-git-dir` verification); `V-01`..`V-04` verify host `.git/config` is untouched; `tools/mutation_probe.py` operates in an isolated detached worktree outside the repo.
  - **Secrets, sensitive data, and commit hygiene**: no hardcoded secrets or sensitive data handling; `## Approval and execution gate` enforces isolated `.aw/worktrees/` execution, path-scoped `aw commit 15but-vix35 -- <paths>`, and never-push.

### Step R4

- Checked: correctness (`PR-001`..`PR-004`), canonical helper reuse (`tests/support.py::clone_template_git_repo`, `tests/support.py::run_cli_inproc`, `tests/repo_template.py`), anti-regression invariants (preserving `tests/test_repo_template.py`'s `"Test User"` identity, preserving dual-host `oc`/`agy` parity and every fault-point branch, preserving `self._intro_line`, and requiring post-commit `tools/mutation_probe.py` proof on all 4 suites), P16 behavioral testing compliance (zero source-inspection unit tests), right-sizing (5 focused E-items, 5 `scope_paths`, 0 `IPD-Z603` advisories), and `## Spec / documentation sync` (`N/A` verified: zero production or spec files modified).

### Step S5

- Checked: `## Open questions` (`No open questions.`), `## Deferred / out of scope` (all 3 items carry valid `- Carrier:` or `- Carrier-Declined:`), and all five findings (`PR-001`..`PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded two reversible engineering decisions (`D-1`, `D-2`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T173632Z-4064555/04-15but-vix35/attempt-1/outcomes/04-15but-vix35.json`.

### Step S6

- No `E-*` or `V-*` items were added or removed, and neither `scope_paths` nor `item_dependencies` changed. Re-read the revised plan and verified `aw ipd lint --phase review-finalize --agent` exits `0` with 0 findings (`conforming`) and `aw check meta --agent` is clean; zero new findings or ambiguities remain.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 (References) & R4 (Correctness / Anti-regression) | `.aw/records/plans/pending/20261211-testeff2-03-15but-vix35-migrate-placement-and-fix-it-integration-suites-onto-cached.ipd.md:20,52,61`; `tests/test_placement_switch_companion_execute.py:48,156-196,271-1206`; `tests/repo_template.py:21-79,299-349`; `tests/test_repo_template.py:59-69` | `E-01` claimed `_Scratch.install(CLEAN)` runs uncached full installs per test and asked to extend `copy_installed_local_only_world` to accept `completely-clean-target`, whereas static inspection shows zero existing tests call `_Scratch.install(CLEAN)`, `copy_installed_local_only_world` already accepts `preset="completely-clean-target"`, the actual repeated setup cost in `test_placement_switch_companion_execute.py` is per-fault-point `customize_project_json` + `add_user_record` + `init_repo(comp)` commits across `test_case_2_*` and `test_case_3_*`, and `tests/test_repo_template.py:68` requires `get_template_repo` to preserve `user.name == "Test User"` (vs `tests/support.py`'s `"Test"`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `V-01`, `## Project conventions`, `F-01`, and `## Proposed changes` item 1 to wire `CLEAN` through existing `copy_installed_local_only_world(..., preset=CLEAN)`, switch `_Scratch.init_repo` and `run_cli_inproc` imports to `tests/support.py`, target the real per-fault-point setup commits in `test_case_2_*` and `test_case_3_*`, and preserve `get_template_repo`'s `"Test User"` identity (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R4 (Correctness / Performance) & R1 (References) | `.aw/records/plans/pending/20261211-testeff2-03-15but-vix35-migrate-placement-and-fix-it-integration-suites-onto-cached.ipd.md:27,32,75-76`; `tests/test_fix_it_global_caps.py:70-150,760-815,851-1343`; `tests/test_merge_gate_spec_anchors.py:64-146,165-787` | Caching only `.gitignore`/`base.txt` in `tests/test_fix_it_global_caps.py::_setup_driver_fixture` would still spawn `git add` + `git commit` for `_create_caps_plan` on every `oc`/`agy` subTest, and caching `tests/test_merge_gate_spec_anchors.py::_setup_fixture` without caching `intro_line` alongside the template directory risks omitting `self._intro_line` (all 7 `_setup_fixture` calls share `id6="spc001"`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `## Project conventions`, and `## Proposed changes` items 2-3 to key `_setup_driver_fixture`'s cached committed repo by `(id6, setid)` (including `_create_caps_plan`) and key `_setup_fixture`'s cached `(template_dir, intro_line)` by `id6` (`D-2`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R2 (Executability / Reachability) & R4 (Verification) | `.aw/records/plans/pending/20261211-testeff2-03-15but-vix35-migrate-placement-and-fix-it-integration-suites-onto-cached.ipd.md:44-47,133-136`; `tools/mutation_probe.py::probe:223-295` | `tools/mutation_probe.py::probe` checks out committed `HEAD` (`git worktree add --detach wt_dir HEAD`), ignoring uncommitted edits. `E-05` and `V-05` omitted committing `E-01`..`E-04` first and did not require verifying `head` or `baseline_failing: 0`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05`, `## Proposed changes` item 5, `## Required tests / validation`, and `V-05` to require committing `E-01`..`E-04` via `aw commit 15but-vix35 -- <declared scope_paths>` before probing and pasting `git rev-parse HEAD` alongside JSON outputs proving `head` match, `baseline_failing: 0`, `verdict: "killed"`, and `newly_failing_total > 0`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 (Executability) | `.aw/records/plans/pending/20261211-testeff2-03-15but-vix35-migrate-placement-and-fix-it-integration-suites-onto-cached.ipd.md:22,29,34,39,114-131`; `.aw/system/workflows/plan-review/steps/r2-executability.md:67` | `E-01`..`E-04` and `V-02`..`V-04` hardcoded authoring-time collected test counts (`17`, `27`, `7`, `13`) as pass bars instead of re-deriving matching before/after pass counts at execution time per `r2-executability.md:67`, and `V-01`..`V-04` lacked explicit host `.git/config` checks. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Moved authoring counts to context and updated `E-01`..`E-04` and `V-01`..`V-04` to require 0 failures, matching re-derived before/after pass counts, and untouched host `.git/config`. Recommendation strength: very strong. |
| PR-005 | LOW | IN-SCOPE | P (Proofreading / Tech Writing Reqs 2, 4, 8, 12) | `.aw/records/plans/pending/20261211-testeff2-03-15but-vix35-migrate-placement-and-fix-it-integration-suites-onto-cached.ipd.md:12,44,66-72`; `.aw/records/backlog/graduated/20261206-testeff-01-82tac-foz42-wave2-thorough-suite-speedup.backlog.md:1-4` | `## Goal` called `82tac-foz42` "open" (it is `graduated`), `E-05` exceeded `IPD-Z603` unit count when listing all 5 paths and 4 probe targets inline, and the Mermaid diagram needed sync with `E-01` and post-commit `E-05`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `82tac-foz42` status to `graduated`, kept `E-05` concise (0 `IPD-Z603` advisories), and synchronized the Mermaid flowchart. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `E-01` speed up `tests/test_placement_switch_companion_execute.py` now that static reading showed zero tests call `_Scratch.install(CLEAN)`? | Keep `CLEAN` wired through existing `copy_installed_local_only_world(..., preset=CLEAN)`, switch `_Scratch.init_repo` and `run_cli_inproc` imports to `tests/support.py`, and eliminate repeated per-fault-point setup commits in `test_case_2_*` and `test_case_3_*` (combining commits or cloning a per-method seeded base with rebound `project_id`/paths) while preserving `get_template_repo`'s `"Test User"` identity. | Leave `E-01` targeting only `CLEAN` (rejected: delivers zero wall-time reduction on the 17 existing tests because none invoke `CLEAN`). | `tests/test_placement_switch_companion_execute.py:48,156-196,647-860`; `tests/repo_template.py:21-79,299-349`; `tests/test_repo_template.py:59-69`. | yes |
| D-2 | What cache key should `E-02` and `E-03` use for their worker-cached committed base repositories? | Key `TestEndToEndGlobalCaps._setup_driver_fixture` by `(id6, setid)` (caching `.gitignore`, `base.txt`, and `_create_caps_plan` committed once per key), and key `MergeGateSpecAnchorsTests._setup_fixture` by `id6` storing `(template_dir, intro_line)` (caching spec `demo01`, `agent_workflows/foo.py`, plan `id6`, `.gitignore`, `base.txt`, and `intro_line`). | Cache only `.gitignore` + `base.txt` without the plan (rejected: still incurs per-subTest `git add` + `git commit` for the plan across every dual-host test). | `tests/test_fix_it_global_caps.py:760-815,851-1343`; `tests/test_merge_gate_spec_anchors.py:64-146,165-787`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`

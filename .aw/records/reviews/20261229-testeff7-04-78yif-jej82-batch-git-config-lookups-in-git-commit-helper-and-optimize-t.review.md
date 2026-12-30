---
subject: 78yif-jej82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/78yif-jej82.jsonl; use aw show 78yif-jej82; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 78yif-jej82

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff7-04-78yif-jej82-batch-git-config-lookups-in-git-commit-helper-and-optimize-t.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 66 checked. Three findings (`PR-001` `HIGH`, `PR-002` `MEDIUM`, `PR-003` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` item 1, `E-01` item 2, `E-03` item 2, `## Proposed changes` item 1 & diagram, `V-01` | Instructed `_git_config_get_many` to retain the last non-empty stripped value per key (which leaks an earlier global signing key when overridden by a local empty `user.signingkey =`), omitted empty-`keys` guard, dynamic regex escaping, and `TimeoutExpired` process cleanup | Specified unconditional last-occurrence-wins overwriting (`result[orig_key] = val if val else None`), empty-`keys` short-circuit, dynamic `re.escape(k.lower())` regex, `TimeoutExpired` kill/wait cleanup, and added empty-override and valueless-entry coverage to `E-03` and `V-01` | Fixed real signing-identity precedence bug in guarded module `git_commit_helper.py` (`PR-001`) |
| `## Goal` items 2-3, `E-02` item 1, `E-03` item 1, `## Project conventions discovered`, `## Findings`, `## Proposed changes` & diagram | Included a 0-hit `observe_opencode_policy` patch in `DriverHookAndSuiteFixItTests` and attributed `TestProductionFixIt`'s policy probes to `fake_agent` fix-it turns rather than `oc_runipd.run_queue` startup | Removed the 0-hit `observe_opencode_policy` patch from `E-02` (keeping verified `inproc_pinned_cli()`, `_cached_detect_host_capabilities`, and cached template) and accurately attributed `TestProductionFixIt`'s 1-per-subtest policy probe to `oc_runipd.run_queue` startup | Removed dead patch and corrected attribution (`PR-002`) |
| `## Goal`, `E-01` item 2, `E-02` item 2, `## Spec / documentation sync` | Hyphenated `pinned-Command-Line-Interface (CLI)`, repeated `Command-Line Interface (CLI)` expansion later, omitted `(tpl_repo, rel_plan_path)` template return detail, and packed `E-01` item 2 into one long paragraph | Cleaned acronym phrasing, added `(tpl_repo, rel_plan_path)` detail in `E-02` item 2, and split `E-01` item 2 into ordered sub-bullets | Technical writing standard Requirements 1, 2, 4, and 9 (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: `agent_workflows/git_commit_helper.py::agent_commit_identity` preserves its public signature, return type, trailer composition, signing-key override semantics, and `_git_config_get` test hook; the other two files are test suites.
2. Yes: `scope_paths` includes `agent_workflows/git_commit_helper.py`, one of the repository's seven guarded modules (`quickpipe.excluded_paths`), which guards commit scoping, committer identity, and GPG signing overrides.
3. No: 4 `E-*` items across 4 task groups touching 1 guarded helper module and 2 fix-it test files.
4. Yes: `scope_paths` explicitly lists all 3 files in `.aw/records/meta/78yif-jej82.jsonl`.
5. Yes: a parsing defect in `_git_config_get_many` (such as misreading empty overrides) would corrupt committer identity or GPG signing key resolution on commits across the repository. Rated `standard` to run full R1, R2, R3 (full form), and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `78yif-jej82` (0 unresolved across 66 checked pre-edit), `.aw/records/meta/78yif-jej82.jsonl` (`from_backlog: 46fuz-mey44`, `item_dependencies: none`, 3 `scope_paths`), backlog `46fuz-mey44`, Set `testeff7` orchestrator `42tus-fij77`, `agent_workflows/git_commit_helper.py` (`_REAL_POPEN`, `_ensure_essential_os_env`, `_git_config_get`, `agent_commit_identity`), `agent_workflows/runner_shared.py::finalize_refusal_is_hook_refusal`, `tests/support.py` (`_get_template_git_repo`, `clone_template_git_repo`, `inproc_pinned_cli`, `register_process_tempdir`), `tests/test_hook_and_suite_fix_it.py`, `tests/test_production_fix_it.py`, `tests/test_production_correction_turn.py::_patch_host_agent`, `tests/test_agent_commit_identity.py`, `tests/test_git_commit_helper.py`, and `tools/mutation_probe.py`.
- Verified empirically with `git config --get` vs `git config --get-regexp --null` that a local empty `user.signingkey =` overriding an earlier non-empty `OLDKEY` yields `'\n'` (`None`) under `--get` and `user.signingkey\nOLDKEY\x00user.signingkey\n\x00` under `--get-regexp --null`, proving `E-01` item 2's "last non-empty stripped value" rule would leak `OLDKEY` (`PR-001`).
- Verified via targeted runtime spy on `tests/test_production_fix_it.py::TestProductionFixIt.test_e10_01_backlog_production_stall_then_success` and `tests/test_hook_and_suite_fix_it.py::DriverHookAndSuiteFixItTests.test_v01_e01_hook_refusal_finalize_sendback_and_recovery` that `TestProductionFixIt` calls `observe_opencode_policy` once per `oc` subtest (at `run_queue` startup), while `DriverHookAndSuiteFixItTests` calls `inproc_pinned_cli` 8 times and `detect_host_capabilities` 2 times but calls `observe_opencode_policy` 0 times (`PR-002`).
- Confirmed all cited test files (`tests/test_agent_commit_identity.py`, `tests/test_git_commit_helper.py`, `tests/test_hook_and_suite_fix_it.py`, `tests/test_production_fix_it.py`), mutation probe targets, and `--op raise` / `--op return-false` operators exist, and that `tests/support.py::_get_template_git_repo` sets `commit.gpgsign = false`, `user.name`, and `user.email`.

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` alignment, `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, live-artifact/test-count rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carrier (`57vex-wix23`, live pending), `## Approval and execution gate` (all 5 execution contract clauses present, non-stopping scope-fence wording, conditional runner/executor finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).
- Confirmed runtime-demonstration reachability for `V-01`..`V-04`: `V-01` reaches `agent_commit_identity` (`E-01`) and the new regression test (`E-03`), `V-02` and `V-03` reach before/after `--durations=0` timings and diffs (`E-01`, `E-02`, `E-03`), and `V-04` reaches `tools/mutation_probe.py::probe` targeting `agent_workflows/git_commit_helper.py::agent_commit_identity` (`--op raise`) and `agent_workflows/runner_shared.py::finalize_refusal_is_hook_refusal` (`--op return-false`) on committed `HEAD`.

### Step R3

- Checked: full security and privacy rubric with elevated scrutiny because `agent_workflows/git_commit_helper.py` is a guarded module (Tier Question 2 = Yes).
- Caught and fixed `PR-001`: `_git_config_get_many` must overwrite per-key values unconditionally on each NUL record so an empty local override clears an earlier global `user.signingkey` or `commit.gpgsign` setting, matching `git config --get` and preventing wrong-key GPG signing or identity leakage.
- Verified `_git_config_get_many` uses `_REAL_POPEN` with argument-list invocation (no shell), anchored `re.escape` regex, `_ensure_essential_os_env`, and timeout kill/wait cleanup.
- Confirmed `tests/test_hook_and_suite_fix_it.py` still runs real `git commit` / `git merge` hooks (`.git/hooks/pre-commit` and `.git/hooks/pre-merge-commit`) under `inproc_pinned_cli()`.

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (4 `E-*` items across 4 groups, 1 focused concern and 1 file per item), and `## Spec / documentation sync` (`N/A`, truthful).
- Confirmed zero test files currently monkeypatch `_git_config_get`, while keeping `_DEFAULT_GIT_CONFIG_GET` fallback preserves full backward compatibility for any future monkeypatch.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all three findings (`PR-001` through `PR-003`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), deferred allowlist pruning carries valid live pending carrier `57vex-wix23`, all three findings are `FIXED` in place at `Low` Remediation Risk, and reversible decision `D-1` is recorded below.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R3/Security & R4/Correctness | `agent_workflows/git_commit_helper.py:480-520` (`_git_config_get`), `:586-665` (`agent_commit_identity`); `78yif-jej82` `E-01` item 2 | `E-01` item 2 instructed `_git_config_get_many` to "retain the last non-empty stripped value per key", contradicting `git config --get` precedence. Empirical `git config` verification confirmed that a local empty `user.signingkey =` overriding a global `OLDKEY` yields `None` under `--get` but emits `user.signingkey\nOLDKEY\x00user.signingkey\n\x00` under `--get-regexp --null`; skipping empty values would leak `OLDKEY` and break GPG signing override injection in guarded module `git_commit_helper.py`. `E-01` item 2 also omitted an empty-`keys` guard, dynamic `re.escape` pattern building, and `TimeoutExpired` child cleanup. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-01` item 2 to overwrite `result[orig_key] = val if val else None` unconditionally on each NUL-delimited record (true last-occurrence-wins precedence), added empty-`keys` short-circuit, dynamic `re.escape(k.lower())` regex, and `TimeoutExpired` kill/wait cleanup, and added empty-override and valueless-entry coverage to `E-03` item 2 and `V-01`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1/References & R2/Executability | `tests/test_hook_and_suite_fix_it.py:473-1088` (`DriverHookAndSuiteFixItTests`); `tests/test_production_fix_it.py:521-2121` (`TestProductionFixIt`); `tests/test_production_correction_turn.py:432-453` (`_patch_host_agent`) | Runtime spy verification showed `DriverHookAndSuiteFixItTests` invokes `observe_opencode_policy` 0 times (all 6 tests call `execute_item` with `run_opencode` mocked), while `TestProductionFixIt` invokes `observe_opencode_policy` once per `oc` subtest at `oc_runipd.run_queue` startup rather than on `fake_agent` fix-it turns. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed the 0-hit `observe_opencode_policy` patch from `E-02` (and `## Goal`, `## Findings`, `## Proposed changes`, and diagram) for `tests/test_hook_and_suite_fix_it.py`, and clarified in `E-03` that `TestProductionFixIt.setUp`'s patch eliminates per-subtest `oc_runipd.run_queue` startup policy probes. Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | P/Proofread | `.aw/records/plans/pending/20261229-testeff7-04-78yif-jej82-batch-git-config-lookups-in-git-commit-helper-and-optimize-t.ipd.md` `## Goal`, `E-01` item 2, `E-02` item 2, `## Spec / documentation sync` | Hyphenated `pinned-Command-Line-Interface (CLI)`, repeated `Command-Line Interface (CLI)` expansion in `## Spec / documentation sync`, omitted `(tpl_repo, rel_plan_path)` return detail for the cached fixture template in `E-02` item 2, and packed `E-01` item 2 into one dense paragraph (Technical Writing Standard Requirements 1, 2, 4, and 9). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized acronym usage, specified `(tpl_repo, rel_plan_path)` in `E-02` item 2, and split `E-01` item 2 into ordered sub-bullets. Recommendation strength: medium. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `DriverHookAndSuiteFixItTests.setUp` still patch `observe_opencode_policy` given 0 observed calls? | Omit the 0-hit `observe_opencode_policy` patch in `DriverHookAndSuiteFixItTests.setUp` and keep only the verified `inproc_pinned_cli()`, `_cached_detect_host_capabilities`, and cached template optimizations. | Keep the 0-hit `observe_opencode_policy` patch as defensive boilerplate (adds unused mock coupling and misrepresents measured speedup sources). | Empirical spy measurement (`hook_policy=0`, `hook_detect=2`, `hook_pinned=8`) and static inspection of `tests/test_hook_and_suite_fix_it.py:473-1088`. | yes |

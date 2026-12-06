---
subject: 20hes-yep53
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/20hes-yep53.jsonl; use aw show 20hes-yep53; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 20hes-yep53

## Round 1

This review ran at local HEAD `341d7137a` (the `37yov-xey14` lane integration) in an isolated runner review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-04-20hes-yep53-resolve-companion-records-paths-in-check-scope-path-target-s.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. It is Order 4 of Set `dogfood-bugs`, graduated from backlog `42fod-maf68` (`Work-Kind: bug`, `Status: graduated`), and carries `- Blocks-Release: next`. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: the diagnosis is correct and the defect reproduces at HEAD, but the planned fix was incomplete. The declared-move check in the same function compares only repo-relative paths, so in companion mode a plan declaring a move pair would still be reported (F1). The plan also named a test module that does not test this code, so its validation could not show a regression (F2).

AW-TIER: standard

### Step T

- Checked: the five tier questions in `steps/t-tier.md`.

1. No: no flag, reason code, or spec text changes. One CHANGELOG bullet is added at review.
2. Yes, narrowly: `check.scope-path-target-stale` feeds `aw check` exit codes and the runner's dispatch refusal, but the change only removes false positives and absolute paths.
3. No: four E-items after review, four work Scope-Paths.
4. Yes: `- Scope-Paths:` is present; review added `CHANGELOG.md`.
5. Low: one predicate in `check_engine.py`, covered by 25 existing tests plus the new module.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/check_engine.py::stale_record_scope_paths` (10336-10436: `target = repo_root / entry` at 10371, the basename fallback that calls `project_records_dir` at 10389-10401, the `57had-quk33` `hit_rels` set at 10403-10410, and the `hit.as_posix()` fallbacks at 10422 and 10430); `check_scope_path_target_stale` (10439-10488); `agent_workflows/status_set.py::detect_artifact_type`; `agent_workflows/project_context.py::project_records_dir`; `agent_workflows/artifact_core.py::repo_relative_posix`; `agent_workflows/runner_shared.py::_logical_record_file_rel` and the dispatch refusal that calls `stale_record_scope_paths`; spec `76hik-sih74` section 5 (declared-move rule); `docs/cli-output-contract.md` "Path Sanitization and Leak Posture".
- Reproduced with `tests/test_companion_doctor_and_carriers.py::_provision_lightweight_companion_repo`: an existing companion plan is `moved` with an absolute `resolved`; after a move it is `moved-terminal` with an absolute `resolved`; `aw check --dir <target> --agent` exits 1 and prints the temporary directory in its `next` field.
- Found F1: a plan declaring both `.aw/records/plans/pending/<file>` and `.aw/records/plans/executed/<file>` was reported twice as `moved-terminal` in companion mode. `hit_rels` is built with `relative_to(repo_root.resolve())` and drops every hit outside `repo_root`, so the `57had-quk33` declared-pair exemption never matches. The original E-02 changed only the reported path. Fixed: E-02 adds `_logical_scope_rel` and uses it for `hit_rels` as well as both reported-path sites.
- Found F3: E-01 asked to pass "`records_dir` context when detecting artifact type". `detect_artifact_type` takes no such argument, and it already returns `plans` for the companion entry from the `.ipd.md` facet (measured). Fixed: E-01 step 3 says to leave that call unchanged.
- Found F4: the original E-02 fell back to repo-relative formatting and did not say what to do for a hit outside both roots, which is the case that leaked. Fixed: the third branch uses `_core.repo_relative_posix`, which returns a records segment or bare name and never an absolute path.
- Noted: `check.scope-path-target-stale` runs only in the full sweep; `aw check plans --agent` on the reproduction reported nothing. Recorded in the plan's conventions so the executor tests with `aw check`.

### Step R2

- Checked: the E/V bijection, `Depends on` edges, Scope-Paths, the right-sizing rule, test placement, and whether each V-item demands concrete evidence.
- Found F2: E-03 and V-03 named `tests/test_check_engine.py`, which contains no reference to `stale_record_scope_paths` or `check.scope-path-target-stale` (`grep -c` returned 0). The real coverage is `tests/test_scope_path_target_stale.py` (25 tests, `25 passed in 1.89s` under `-n 0`) and `tests/test_scope_paths_status_agnostic.py`. Case (d), "standard repository-backed behavior is unchanged", was vague. Fixed: E-03 relies on those modules for repository mode; V-03 runs them.
- Found F5: E-03 did not say how to build a companion-mode repository or call the check, and V-03 did not show that the new tests fail without the fix. Fixed: E-03 names `_provision_lightweight_companion_repo`, `_patched_env`, and `_run_aw_inproc`, lists cases (a) to (e) with exact assertions, and V-03 requires a run at the base commit in a throwaway worktree showing (a) to (d) failing. Provisioning measured 0.03s and one in-process `aw check` 0.2s, so no slow-allowlist entry is needed.
- Found F6: no CHANGELOG entry for a user-visible fix, unlike siblings `71poz-kov41`, `90kur-tir39`, and `90rar-toj28`. Fixed: new E-04 and V-04 add one `- Fixed:` bullet; `CHANGELOG.md` added to Scope-Paths.

### Step R3

- Checked (short form): the change removes absolute paths from findings, which tightens leak containment. No new input is parsed, and no subprocess, network, or credential is involved. `aw sanitize --agent` at HEAD returned `clean` (7176 files checked).
- No security finding.

### Step R4

- Checked: the runner's dispatch refusal (`runner_shared.py`) reads `StaleScopePath.resolved` and gets the same relative paths without its own change. The orchestrator `54vap-ran14` description of this child (child table row 04, E-04, and its V-03 cross-reference) still holds after the revisions.

### Step S5

- Checked: no open questions in the plan. The two judgement calls this review made are recorded as D1 and D2 and are reversible. No question needs a human answer before approval.

### Pass 2

- Re-read the revised plan end to end. E-01 to E-04 map one-to-one to V-01 to V-04, `Highest E allocated: 04`, and the flowchart shows the declared-move branch and the three rendering branches. `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings) after the edits.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | HIGH | IN-SCOPE | R1 / Correctness | `agent_workflows/check_engine.py:10403-10410`; probe: declared pair reported twice as `moved-terminal` | The declared-move check drops hits outside `repo_root`, so companion move pairs stay reported after the planned fix. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-02 renders `hit_rels` through `_logical_scope_rel`; E-03 case (c). |
| F2 | MEDIUM | IN-SCOPE | R2 / Validation target | `grep -c stale_record_scope_paths tests/test_check_engine.py` -> 0; `tests/test_scope_path_target_stale.py` 25 passed | Validation named a module that does not test this code and omitted the two that do. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | V-03 runs `test_scope_path_target_stale.py` and `test_scope_paths_status_agnostic.py`. |
| F3 | LOW | IN-SCOPE | R1 / Nonexistent parameter | `agent_workflows/status_set.py::detect_artifact_type(path, repo_root)`; probe returned `plans` | E-01 asked to pass `records_dir` to a function that takes none and needs none. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 step 3 leaves the call unchanged. |
| F4 | MEDIUM | IN-SCOPE | R1 / Leak fallback | `check_engine.py:10422,10430` `hit.as_posix()`; `artifact_core.py::repo_relative_posix` | The plan did not say how to render a hit outside both roots, the case that leaks. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-02 third branch uses `_core.repo_relative_posix`; E-03 case (e). |
| F5 | MEDIUM | IN-SCOPE | R2 / Test executability | `tests/test_companion_doctor_and_carriers.py::_provision_lightweight_companion_repo`, `_run_aw_inproc` | Test setup and exact assertions were unstated, and nothing showed the tests fail without the fix. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-03 names fixtures and cases (a) to (e); V-03 demands a failing run at the base commit. |
| F6 | LOW | IN-SCOPE | R2 / User docs | Siblings `71poz-kov41`, `90kur-tir39`, `90rar-toj28` each add a `- Fixed:` bullet | A user-visible fix had no CHANGELOG entry. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | New E-04 and V-04; `CHANGELOG.md` in Scope-Paths. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | Reuse `runner_shared._logical_record_file_rel` or add a local helper? | Local `_logical_scope_rel` in `check_engine.py` | Import from `runner_shared` | `check_engine` should not import the runner module; the helper is about ten lines and also needs the leak-free third branch the runner helper lacks | yes |
| D2 | Add a CHANGELOG bullet? | Yes, one `- Fixed:` bullet | No user-facing note | The fix changes `aw check` output users see; sibling plans in the same Set document theirs | yes |

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Front matter | `Highest E allocated: 03`; three Scope-Paths | `04`; `CHANGELOG.md` added | F6 |
| Scope | Existence and formatting only | Names the declared-move comparison and the CHANGELOG bullet | F1, F6 |
| Goal flowchart | Formatting only for hits under `records_dir` | Three rendering branches and the declared-move decision | F1, F4; requirement 12 |
| E-01 | `removeprefix`; pass `records_dir` to type detection | Numbered steps; slice; leave type detection unchanged | F3 |
| E-02 | Reformat reported path only | `_logical_scope_rel` used for `hit_rels` and both reported sites | F1, F4 |
| E-03 | Four loosely stated cases; wrong module | Fixtures, five exact cases, existing modules for repository mode | F2, F5 |
| New E-04, V-04 | none | One `- Fixed:` CHANGELOG bullet | F6 |
| Conventions, Findings | No reproduction; no output-contract citation | DF-03a reproduction; full-sweep-only note; contract citation | F1, F4 |
| Scope check, Spec sync, Required tests | "N/A"; wrong test module | Spec `76hik-sih74` rationale; corrected test command | F2 |
| V-01 to V-03 | Generic diffs and test output | Named hunks, `PASSED` lines per case, failing run at base | F2, F5 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

## Round 2

This re-review ran at local HEAD `49076ed9b` (after the metadata-v2 cutover `5079765c0` and the 2026-12-04 stale-review demotion of `20hes-yep53` from `approved` to `to-review`) in an isolated review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-04-20hes-yep53-resolve-companion-records-paths-in-check-scope-path-target-s.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: the production defect in `agent_workflows/check_engine.py::stale_record_scope_paths` still reproduces at HEAD `49076ed9b` and the planned production fix (`E-01`, `E-02`, `E-04`) remains sound, but the metadata-v2 cutover broke E-03's test fixture (`RecordBuilder().plan(..., text_only=True)` no longer emits `Scope-Paths` or a metadata log, so `stale_record_scope_paths` returns `[]` even at unmodified HEAD; `PR-001`). In addition, the execution gate omitted required contract clauses and unconditionally instructed `aw ipd finalize 20hes-yep53` (`PR-002`), V-03 prescribed `git worktree add` (unsafe inside hardened lane sandboxes) alongside a redundant `-n 0` pytest flag (`PR-003`), and E-03 omitted `support.declare_execution_role(self)` alongside minor prose/citation drift (`PR-004`). All four findings were fixed in place.

AW-TIER: standard

### Step T

- Checked: the five tier questions in `steps/t-tier.md` against `aw show 20hes-yep53 --history` and the plan body.

1. No: no CLI flag, reason code, schema, or spec text changes; `check.scope-path-target-stale` output stays within `docs/cli-output-contract.md` (fixing an absolute-path leak). One `CHANGELOG.md` bullet is included.
2. Yes, narrowly: `agent_workflows/check_engine.py::stale_record_scope_paths` feeds `aw check` exit codes, leak-free `--agent` output, and the runner's dispatch refusal in `agent_workflows/runner_shared.py`.
3. No: 4 E-items across 3 task groups and 4 declared `scope_paths`.
4. Yes: `scope_paths` in `.aw/records/meta/20hes-yep53.jsonl` declares `agent_workflows/check_engine.py`, `tests/test_scope_path_stale_companion.py`, `CHANGELOG.md`, and the plan file itself.
5. Low: one predicate and one new helper in `agent_workflows/check_engine.py`, covered by 25 existing tests in `tests/test_scope_path_target_stale.py`, `tests/test_scope_paths_status_agnostic.py`, and the new companion-mode module.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/check_engine.py::stale_record_scope_paths` (11247-11354), `check_scope_path_target_stale` (11357-11411), `_resolve_plan_state_from_text` (6504-6526), `_meta_state_map` (6371-6425), `_iter_plan_ipds` (6722-6776), full-sweep hook (5766); `agent_workflows/status_set.py::detect_artifact_type` (146-201); `agent_workflows/project_context.py::project_records_dir_and_stored` (1414-1430) and `project_records_dir` (1433-1441); `agent_workflows/artifact_core.py::repo_relative_posix` (551-611); `agent_workflows/artifact_meta.py::legacy_context` (7775-7814); `agent_workflows/ipd_schema.py::_scope_path_entry_error` (739-778) and `parse_scope_paths` (781-822); `agent_workflows/runner_shared.py::_logical_record_file_rel` (17620-17632) and dispatch refusal (48763-48792); `agent_workflows/lane_containment.py::companion_staged_records_root` (613-642); `agent_workflows/host_sandbox_profile.py` (git-common-dir read-only rule); `tests/record_builder.py::RecordBuilder._create_and_write` (890-971) and `plan` (973-1050); `tests/test_companion_doctor_and_carriers.py::_provision_lightweight_companion_repo` (153-210), `_patched_env` (53-79), `_run_aw_inproc` (82-91); `tests/test_scope_path_target_stale.py` (25 tests); `tests/test_scope_paths_status_agnostic.py`; `tests/support.py::declare_execution_role` (196-216); `CHANGELOG.md` (line 7, lines 27-29); `docs/cli-output-contract.md` (line 275, Section 4 "Path Sanitization and Leak Posture"); spec `76hik-sih74` (`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 5 line 1639); orchestrator `54vap-ran14` and backlog `42fod-maf68`.
- Probed at HEAD `49076ed9b` in a temporary directory: `RecordBuilder().plan(..., text_only=True)` emits only the two-key YAML mirror (`id`, `status`) with no `- Scope-Paths:` line and no `.aw/records/meta/<id6>.jsonl`, so `stale_record_scope_paths(target, str(t_only))` returns `[]` even at unmodified HEAD (`PR-001`). Switching to `RecordBuilder(target).plan(...)` inside `with _patched_env(env):` writes both the companion plan file and `<companion>/records/meta/<id6>.jsonl` via `artifact_meta.legacy_context(target)` and reproduces all four defect cases at HEAD `49076ed9b` (existing companion plan flagged `moved` with absolute path; moved plan flagged `moved-terminal` with absolute path; declared move pair flagged twice as `moved-terminal`; `aw check --dir <target> --agent` exits 1 with the temporary directory path in `next`).

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-04` to `V-01`..`V-04`), `scope_paths`, `item_dependencies`, concrete evidence in every V-item, execution gate contract (`steps/r2-executability.md` Rubric G and `steps/s7-finalize.md`), and sandbox safety of validation steps.
- Found `PR-001` (HIGH): E-03's `RecordBuilder().plan(..., text_only=True)` fails to reproduce the defect after metadata-v2. Fixed in E-03 and DF-03a.
- Found `PR-002` (MEDIUM): `## Approval and execution gate` unconditionally instructed `finalize via aw ipd finalize 20hes-yep53` instead of conditional runner/executor ownership, and omitted required contract elements (blocking open questions, `--scope-reason`/`--scope-ack` fence wording, never-push, no hand-rolled `git mv`). Fixed in `## Approval and execution gate`.
- Found `PR-003` (MEDIUM): V-03 prescribed `git worktree add <tmp> <base-sha>` for the red-phase check (writes to shared `.git/worktrees` and fails in hardened lane sandboxes per `host_sandbox_profile.py`), and `Required tests / validation` + V-03 passed redundant `-n 0` alongside `-o addopts=""` (`AGENTS.md` line 307 specifies `python3 -m pytest -o addopts=""`). Fixed in `Required tests / validation` and V-03.
- Found `PR-004` (LOW): E-03 omitted `tests/support.py::declare_execution_role(self)` in `setUp`, plus minor prose/citation polish in `Concern`, `Scope`, `E-04`, and `DF-03a`. Fixed in place.

### Step R3

- Checked (full form): identity/authorization not applicable (read-only local predicate); trust-boundary input (`entry`) is pre-validated by `agent_workflows/ipd_schema.py::_scope_path_entry_error` (rejects `..`, leading `/`/`\`, Windows drives, root globs) before E-01 slices `entry[len(".aw/records/"):]`; no subprocess, network, or write operations in production code; E-02 closes a machine-local absolute path leak (`docs/cli-output-contract.md` Section 4 "Path Sanitization and Leak Posture") by removing `hit.as_posix()` and `h.as_posix()` and routing outside-both-roots hits through `agent_workflows/artifact_core.py::repo_relative_posix`; V-03 sandbox safety resolved via `PR-003`.

### Step R4

- Checked: correctness in companion mode, companion-staged runner lanes (`companion_staged_records_root` sits at `repo_root / ".aw/records"`, handled by E-01 `target.exists()` and E-02 `repo_root` branch), legacy `.agents/` repositories (`project_records_dir` returns `repo_root / ".aw/records"`, so `.agents/` hits fall through to branch 2 `hit.relative_to(repo_root)` unchanged), `home` backend (`project_records_dir` resolves external records root), and `runner_shared.py` dispatch refusal (consumes `StaleScopePath.resolved`). Right-sizing verified: 4 focused E-items and 4 work Scope-Paths, each executable in one focused pass. Spec/doc sync verified: `76hik-sih74` Section 5 and `docs/cli-output-contract.md` Section 4 need no edits; `CHANGELOG.md` covered by E-04.

### Step S5

- Checked: `## Open questions` is `None.`. All four findings (`PR-001`..`PR-004`) have Low remediation risk and were resolved from repository evidence with two reversible decisions recorded in `### Decisions` (`D-1`, `D-2`). No human decision is required before approval.

### Step S6

- Checked: re-read the complete revised plan after applying all edits. No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, every cross-reference is reconciled, and `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0, 0 findings).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 / R2 Test fixture post-metadata-v2 | `tests/record_builder.py:899-926` `RecordBuilder._create_and_write`; `agent_workflows/check_engine.py:6504-6526` `_resolve_plan_state_from_text`; probe at HEAD `49076ed9b` returned `[]` | E-03 instructed `RecordBuilder().plan(..., text_only=True)`, which after metadata-v2 emits only the two-key YAML mirror (`id`, `status`) with no `Scope-Paths` and no meta log; `stale_record_scope_paths` returns `[]` even at unmodified HEAD, so the test cannot reproduce the defect. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-03 (and DF-03a) to create companion plans inside `with _patched_env(env):` via `RecordBuilder(target).plan(...)` without `text_only=True` (writes companion plan and `records/meta/<id6>.jsonl`; verified at HEAD `49076ed9b` to reproduce cases (a)-(d)). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R2 / S7 Execution gate contract | `.aw/records/plans/pending/20261121-dogfood-bugs-04-20hes-yep53-resolve-companion-records-paths-in-check-scope-path-target-s.ipd.md:157` `## Approval and execution gate`; `steps/r2-executability.md:59-62`; `steps/s7-finalize.md:31-46` | The gate unconditionally instructed `finalize via aw ipd finalize 20hes-yep53` instead of conditional runner/executor ownership, and omitted required contract clauses (resolved blocking open questions, `--scope-reason`/`--scope-ack` fence wording, never-push, no hand-rolled `git mv`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate paragraph with the complete execution contract including conditional runner/standalone finalize ownership, `--scope-reason`/`--scope-ack` fence rule, honesty rule, path-scoped commit and never-push, and no hand-rolled `git mv`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 / R3 Sandbox-safe validation and pytest flags | `.aw/records/plans/pending/20261121-dogfood-bugs-04-20hes-yep53-resolve-companion-records-paths-in-check-scope-path-target-s.ipd.md:117,143`; `agent_workflows/host_sandbox_profile.py:20-26`; `AGENTS.md:307` | V-03 prescribed `git worktree add <tmp> <base-sha>` for the red-phase check, which mutates the shared `.git/worktrees` directory and fails inside hardened lane sandboxes; `Required tests / validation` and V-03 also passed redundant `-n 0` alongside `-o addopts=""`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated V-03 to run cases (a)-(d) against unmodified `check_engine.py` before editing it (or via a read-only `git archive <base-sha>` snapshot into a temp directory, never `git worktree add`), and simplified pytest flags to `-o addopts="" -v` per `AGENTS.md`. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | R2 / P Test role isolation and technical writing | `tests/support.py:196-216` `declare_execution_role`; `tests/test_scope_path_target_stale.py:64`; `CHANGELOG.md:7` | E-03 omitted `support.declare_execution_role(self)` in `setUp` (needed to avoid inheriting managed-lane worker role in tests), and `Concern`, `Scope`, `E-04`, and `DF-03a` had minor actor/citation polish items. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/support.py::declare_execution_role(self)` to E-03, clarified actor/action in `Concern`, split `Scope` with canonical `project_records_dir` citation, cited full `CHANGELOG.md` heading in E-04, and noted Round 2 reproduction at HEAD `49076ed9b` in DF-03a. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should E-03 construct companion plans after the metadata-v2 cutover? | Call `RecordBuilder(target).plan(...)` inside `with _patched_env(env):` without `text_only=True` | Keep `text_only=True` (fails to emit `Scope-Paths` or meta log; predicate returns `[]`) or hand-write legacy bullet blocks (violates metadata-v2) | `tests/record_builder.py:899-971`, `agent_workflows/artifact_meta.py:7775-7814`, `tests/test_companion_doctor_and_carriers.py:246-280`, probe at HEAD `49076ed9b` | yes |
| D-2 | How should V-03 prove cases (a)-(d) fail against unmodified `check_engine.py` without `git worktree add`? | Run the new test module before editing `check_engine.py`, or extract a read-only `git archive <base-sha>` snapshot into a temp directory if already edited | Keep `git worktree add <tmp> <base-sha>` (mutates shared `.git/worktrees` and fails in hardened lane sandboxes) or drop the red-phase proof (weakens test-sensitivity validation) | `agent_workflows/host_sandbox_profile.py:20-26`, `AGENTS.md` shared-checkout rules | yes |

### Proofreading

Checked the complete revised plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`, including requirement 12 (the Mermaid flowchart in `## Goal` matches all branches and symbol names in the text).

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Concern` | Combined classification and replacement recommendation under `stale_record_scope_paths` | Names `stale_record_scope_paths` for classification and `check_scope_path_target_stale` for the replacement recommendation | PR-004; Req 3 (actor and action) |
| `## Scope` | Single long sentence citing `project_context.project_records_dir(repo_root)` | Split into two concise sentences with canonical citation `agent_workflows/project_context.py::project_records_dir` | PR-004; Req 2, Section 11.1 |
| `E-03` | Used `RecordBuilder().plan(..., text_only=True)` and omitted `declare_execution_role(self)` | Uses `RecordBuilder(target).plan(...)` inside `_patched_env(env)` and calls `tests/support.py::declare_execution_role(self)` in `setUp` | PR-001, PR-004 |
| `E-04` | Cited `## 2.0.0 (pending)` only | Adds full heading anchor `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | PR-004; Section 11.1 |
| `## Findings` (`DF-03a`) | Cited Round 1 HEAD `341d7137a` only | Records Round 2 re-confirmation at HEAD `49076ed9b` (post-metadata-v2) with `RecordBuilder(target).plan(...)` | PR-001, PR-004 |
| `## Required tests / validation`, `V-03` | Passed `-o addopts="" -n 0 -v` and used `git worktree add <tmp> <base-sha>` | Uses `-o addopts="" -v` and sandbox-safe pre-edit run or read-only `git archive <base-sha>` snapshot | PR-003 |
| `## Approval and execution gate` | One-sentence gate unconditionally demanding `aw ipd finalize 20hes-yep53` | Complete execution contract with approval/open-questions, `--scope-reason`/`--scope-ack` fence, honesty rule, path-scoped commit and never-push, and conditional runner/standalone finalize ownership | PR-002 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

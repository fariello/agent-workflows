---
subject: 90kur-tir39
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/90kur-tir39.jsonl; use aw show 90kur-tir39; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 90kur-tir39

## Round 1

This review ran at HEAD `e29e38eb1af8c77ad5470d23e4fd78ce20bb03ea` in an isolated runner review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-03-90kur-tir39-handle-missing-local-ci-workflow-in-aw-checkup-instead-of-ra.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. It is Order 3 of Set `dogfood-bugs` (orchestrator `54vap-ran14`) and graduated from backlog `34sij-tet24`. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0).

AW-TIER: standard

### Step T

1. Yes, minor: the user-visible `reason` text that `aw checkup`, `aw attention`, and `aw doctor` display changes. No CLI flag, schema field, or status value changes.
2. No: the change adds no permission, credential, or external call; it removes a `gh` call.
3. No: the plan held 3 E-items (5 after review) in one module plus tests and docs.
4. Yes: `- Scope-Paths:` is present. Review added `tests/test_checkup.py`, `README.md`, and `CHANGELOG.md`.
5. Low: the status stays `UNKNOWN`, and `runner_shared.decide_red_ci_gate` treats `UNKNOWN` as warn-only, so no gate decision changes.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/checkup.py::read_ci_status` (196-373; `wf`/`br` resolved at 210-211, `gh` command built at 213, `FileNotFoundError` reason `gh: command not found` at 236), `CIRunResult` (117-127), `CiHealth`, `perform_checkup` (459, `preserve_failing_on_unknown` at 518), `format_checkup_line` (539), `run_checkup_cli` (828). `agent_workflows/config.py::ci_checkup_workflow` (2656; default `tests.yml`, blank or non-string falls back to the default). `agent_workflows/engine.py:6722` `SECRET_SCAN_CI = ".github/workflows/secret-scan.yml"` (written at 7509). `agent_workflows/runner_shared.py::decide_red_ci_gate` (26080; `UNKNOWN` proceeds with a warning). `tests/test_checkup.py` (`_init_repo` 40-49, `_create_gh_stub` 52, `gh_env` fixture, ten `gh_env` tests, `test_ci_shape_unknown_no_gh` 177-186). `tests/support.py::make_fake_executable` (667). `.aw/system/workflows/setup-repo/setup-repo.md` `### 5. CI baseline for the stack` (185). `README.md` `### Periodic CI checkup` (262-280). `CHANGELOG.md` `## 2.0.0 (pending)`. Every citation resolved.
- Found F1: `tests/test_checkup.py::_init_repo` creates no `.github/` directory, so the E-01 short-circuit would stop ten existing `gh`-stub tests from reaching the stub and would break the `command not found` assertion. The file was not in Scope-Paths. Fixed with E-04.
- Found F7: `README.md` documents `ci_checkup_workflow` and `CHANGELOG.md` carries a pending `## 2.0.0` section, yet the plan updated neither for a user-visible change. Fixed with E-05.

### Step R2

- Checked: the E/V bijection after `aw ipd sync --apply` (E-01..E-05 to V-01..V-05, `Highest E allocated: 05`), `Depends on` order, Scope-Paths completeness, and V-item evidence specificity.
- Found F1 (also): the gating rule appeared three ways (E-01 "while root is a git repository"; Proposed change 1 "`.github/workflows` directory exists (or `.git` exists ...)"; Step 0 "OR check existing test fixtures carefully"), so an executor had to choose. Fixed: one rule (bare `.yml`/`.yaml` filename and `.is_file()` is False) stated identically in the diagram, E-01, Proposed changes, and V-01, with the rejected `.github/workflows/` gate and its reason recorded in Step 0.
- Found F2: E-01's clause "when a test explicitly mocks `subprocess.run` on a synthetic temp dir" described test structure, not behavior, and no test mocks `subprocess.run` (they use a `gh` stub on `PATH`). Removed.
- Found F3: "without path traversal" was undefined. Fixed: a bare filename contains no `/` or `\`; any other value goes to `gh` unchanged.
- Found F4: the reason string differed between the Goal diagram and E-01's expected outcome. Fixed: one exact string in both.
- Found F6: V-01..V-03 named no units and did not demand evidence that `gh` was not spawned; sync created V-04/V-05 with placeholders. Fixed: each V-item names its test cases or diff lines, demands the stub call-log result, and states a fail condition.

### Step R3

- Checked (full form): the new check reads one path under `root / ".github" / "workflows"` with `.is_file()`. Restricting the check to bare filenames (no `/` or `\`) means a configured value cannot direct the check outside `.github/workflows/`, and values with separators still go only to `gh` as an argv element, as today. No shell, no new subprocess, no new output of local paths (the reason names the repo-relative path only), and no credential handling. Removing a `gh` call reduces network egress.
- No security finding.

### Step R4

- Checked: correctness (the short-circuit returns before `gh`, so `preserve_failing_on_unknown` in `perform_checkup` still keeps a prior `FAILING` record on the run-start path, unchanged), edge cases (no `.github/` at all, configured absent workflow while `tests.yml` exists, numeric workflow ID, `.YML` case), performance (one `stat`, no git subprocess), operability (the reason names both remedies), and tests (`tests/test_red_ci_stop.py` and `tests/test_clean_target_control_state.py` mock `run_start_checkup`/`perform_checkup`, so they are unaffected). `.agents/skills/setup-repo/SKILL.md` needs no regeneration: `host_adapters.compute_workflow_semantic_digest` hashes the body path, not its content.
- Found F5: E-02 named no target section and said nothing about the generated skill pointer. Fixed: E-02 names `### 5. CI baseline for the stack`, the two choices, ask-before-change, the conformant classification, and that the pointer needs no regeneration.
- Found F8: the Goal said `aw attention` and `aw doctor` "fail"; they display the saved reason. "Over-scope: none / Under-scope: none" was false after F1 and F7. Required tests used the `tests/test_checkup*.py` glob, which already matched the new module. Fixed: Goal wording, Scope check, and a precise pytest command with `-o addopts=""`.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Front matter | 4 Scope-Paths; Scope omitted fixture and docs | Added `tests/test_checkup.py`, `README.md`, `CHANGELOG.md`; Scope names both | F1, F7 |
| Goal and diagram | "failing with a raw ... 404"; diagram reason differed from E-01; no bare-filename branch | Says what `attention`/`doctor` display; states status is unchanged and why the gate is unaffected; diagram shows both branches and the exact reason | F4, F8; requirement 12 |
| E-01 | Three-way gating rule; test-structure clause; undefined "path traversal" | One rule, defined bare filename, `.is_file()`, no git subprocess, rejected alternative stated | F1, F2, F3 |
| New E-04 | Absent | Fixture commits `tests.yml`; custom-workflow test commits `custom-ci.yml`; no assertion weakened | F1 |
| E-02 | No target section | Names step 5, both choices, ask-before-change, conformant rule, pointer note | F5 |
| New E-05 | Absent | README sentence and CHANGELOG `- Fixed:` bullet, no dashes | F7 |
| E-03 | Four cases, no call-log evidence | Seven cases (a)-(g) asserting on the `gh` stub log, including the rendered line | F6 |
| Step 0, Proposed changes, Scope check, Required tests, Spec sync | Contradictory rule; false "none" claims; glob | Consistent rule and order; accurate scope claims; precise command; spec search result | F1, F8 |
| V-01..V-05 | Unit-free; two placeholders | Each names units, the call-log result, and a fail condition | F6 |
| Approval and execution gate | Bare cohesion line | Cohesion reason and execution order | Followability |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no open questions. Each judgement call this review made is recorded in Decisions D1-D3 and is reversible. Nothing needs a human answer before approval.

### Pass 2

- Re-read the revised plan end to end. The gating rule, reason string, and case list are identical in the Goal diagram, E-01, E-03, Proposed changes, Step 0, and V-01/V-03. `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0; info only: `IPD-Z603`).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | HIGH | UNDER-SCOPE | R1 / R2 / Correctness | tests/test_checkup.py:40-49 `_init_repo` creates no `.github/`; tests/test_checkup.py:186 asserts `command not found`; plan E-01, Proposed change 1, Step 0 note | The gating rule was stated three incompatible ways, and the natural reading would regress ten existing `gh`-stub tests in a file outside Scope-Paths. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | One rule everywhere; E-04 updates the fixture; `tests/test_checkup.py` added to Scope-Paths. |
| F2 | MEDIUM | IN-SCOPE | R2 / Behavior spec | plan E-01 clause "when a test explicitly mocks `subprocess.run`" | Production behavior was defined in terms of test structure. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Clause removed; behavior defined by inputs only. |
| F3 | MEDIUM | IN-SCOPE | R2 / R3 / Definition | plan E-01 "without path traversal" | The filename test was undefined. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Bare filename: `.yml`/`.yaml` suffix, case-insensitive, no `/` or `\`. |
| F4 | LOW | IN-SCOPE | R2 / Consistency | plan Goal diagram node D vs E-01 expected outcome | Two different reason strings. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | One exact string. |
| F5 | LOW | IN-SCOPE | R4 / Executability | .aw/system/workflows/setup-repo/setup-repo.md:185 `### 5. CI baseline for the stack` | E-02 named no section and no handling of the generated skill pointer. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-02 names the section, choices, consent rule, and pointer note. |
| F6 | MEDIUM | IN-SCOPE | R2 / Evidence | plan V-01..V-03; `aw ipd sync` placeholders on V-04/V-05; tests/test_checkup.py:52 `_create_gh_stub` | V-items named no units and did not demand proof that `gh` was not spawned. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Each V-item names cases, the stub call-log result, and a fail condition. |
| F7 | LOW | UNDER-SCOPE | R1 / Docs | README.md:274 `ci_checkup_workflow` bullet; CHANGELOG.md `## 2.0.0 (pending)` | A user-visible behavior change had no user documentation. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-05 adds a README sentence and a CHANGELOG bullet. |
| F8 | LOW | IN-SCOPE | R4 / Accuracy | plan Goal, `## Scope check`, `## Required tests / validation` | The Goal overstated the symptom, the scope claims were false, and the test glob duplicated the new module. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Goal, Scope check, and test command corrected. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | When does the short-circuit apply? | Whenever `wf` is a bare `.yml`/`.yaml` filename and `.github/workflows/<wf>` is not a file | Only when `.github/workflows/` exists; only inside a git repository | A fresh repository with no `.github/` is the common case and must get the actionable reason; the fixture is cheap to update | yes |
| D2 | Add a new `CiHealth` value? | No; keep `UNKNOWN` with a new reason | `NOT_CONFIGURED` | Plan's own deferral; `decide_red_ci_gate` already treats `UNKNOWN` as warn-only | yes |
| D3 | Document in README and CHANGELOG? | Yes, one sentence and one bullet | Leave docs unchanged | README already documents `ci_checkup_workflow`; the change is user-visible | yes |


## Round 2

This re-review ran at HEAD `1c718b23b7888c3860c5f3728ecf725975b6f293` in an isolated runner review-sweep lane worktree after `90kur-tir39` was demoted from `approved` to `to-review` (`stale-review`). The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-03-90kur-tir39-handle-missing-local-ci-workflow-in-aw-checkup-instead-of-ra.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0; info only: `IPD-Z603`).

AW-TIER: standard

### Step T

1. Yes, minor: the user-visible `reason` text recorded in `.aw/state/checkup/last.json` and displayed by `aw checkup`, `aw attention`, and `aw doctor` changes when a bare-filename `.github/workflows/<wf>` file is absent; no CLI flag, JSON schema key, or `CiHealth` enum value changes.
2. No: the plan does not touch private-data guards, commit helpers, worktree isolation, merge locks, or sandboxing (`agent_workflows/checkup.py` adds a read-only local `.is_file()` pre-check and avoids spawning `gh`).
3. No: the plan has 5 E-items across 3 task groups and 7 `scope_paths` (one production module, one workflow body, two test files, two user docs, and the plan file itself).
4. Yes: `scope_paths` in `.aw/records/meta/90kur-tir39.jsonl` (inspected with `aw show 90kur-tir39`) explicitly lists all 7 files.
5. No: `read_ci_status` keeps status `CiHealth.UNKNOWN`, `agent_workflows/runner_shared.py::decide_red_ci_gate` treats `UNKNOWN` as warn-only (`ALLOW-WITH-WARNING`), and `E-04` updates `tests/test_checkup.py` fixtures so no existing test regresses.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/checkup.py` (`CiHealth` 110-113, `CIRunResult` 116-156, `read_ci_status` 196-373 with `wf`/`br` resolved at 210-211 and `cmd` built at 213, `perform_checkup` 459-531 including `preserve_failing_on_unknown` updated by commit `42f791f62` to preserve both `FAILING` and `PASSING` on `UNKNOWN`, `format_checkup_line` 539-587, `run_checkup_cli` 875-971); `agent_workflows/config.py::ci_checkup_workflow` (2656-2705); `agent_workflows/project_context.py::project_config_dir` (1151-1176); `agent_workflows/runner_shared.py::decide_red_ci_gate` (26763+); `agent_workflows/engine.py::SECRET_SCAN_CI` (6901, 7688); `agent_workflows/host_adapters.py::compute_workflow_semantic_digest` (262-279); `agent_workflows/result_types.py::CommandResult.to_agent_record` (356-381); `tests/test_checkup.py` (`_init_repo` 40-49, `_create_gh_stub` 52-89, `gh_env` 92-97, `test_ci_shape_unknown_no_gh` 177-186, `test_custom_workflow_and_branch_reach_gh_argv` 807-859, and newly added `test_is_checkup_due_refreshes_on_stale_pass_crossing_interval_and_upstream_push` 862-962 which mocks `read_ci_status` and is unaffected by `_init_repo` committing `.github/workflows/tests.yml`); `tests/test_red_ci_stop.py:676` and `tests/test_clean_target_control_state.py:457`; `tests/support.py::make_fake_executable` (721); `.aw/system/workflows/setup-repo/setup-repo.md#5. CI baseline for the stack` (185) and its pointers (`.agents/skills/setup-repo/SKILL.md`, `.opencode/commands/setup-repo.md`, `.claude/commands/setup-repo.md`); `README.md` line 262 (`### Periodic CI checkup (\`aw checkup\`)`) and line 274; `CHANGELOG.md` line 7 and line 27; `.aw/records/specs/` (only `76hik-sih74` Section 2.5f mentions `checkup.run_start_checkup` and confirms `UNKNOWN` never refuses a run); orchestrator `54vap-ran14` and backlog `34sij-tet24`.
- Found PR-002 (part a): `V-03` required `aw sanitize --agent` result record with `status` not `fail`, whereas `agent_workflows/result_types.py::CommandResult.to_agent_record` emits `"outcome"` (not `"status"`) alongside `"exit"`. Fixed.
- Found PR-004: Minor citation format and diagram alignment polish (full `path::Symbol` anchors, exact Markdown headings in `README.md` and `CHANGELOG.md`, `aw attention` in `DF-01`, `.is_file()` and `CiHealth.UNKNOWN` in Mermaid diagram, and noting `76hik-sih74` Section 2.5f in `## Spec / documentation sync`). Fixed.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (7 files in `.aw/records/meta/90kur-tir39.jsonl`), `item_dependencies` (`[]`), concrete evidence in every `V-*`, live-artifact/test-count re-derivation convention, runtime-demonstration reachability (all `V-*` items demand diffs, pytest output, grep output, `make typecheck`, or `aw sanitize --agent`, all reachable by construction), and the execution contract in `## Approval and execution gate`.
- Found PR-001: `## Approval and execution gate` (line 154) unconditionally instructed `and finalize via aw ipd finalize 90kur-tir39` (prohibited by R2/S7; must distinguish runner vs standalone finalize ownership and prohibit hand-rolled `git mv`), omitted the resolved-open-questions clause, omitted the never-push clause, and lacked the scope-fence declaration wording (`--scope-reason` / `--scope-ack`; stop only for genuinely unsafe conditions). Fixed in place.
- Found PR-002 (part b): `V-04` used a collected test count ("the count of passed tests must equal the count before the change (paste both counts)") as its bar, conflicting with the R2 re-derivation convention (`r2-executability.md:67`). Fixed to require diff-verified preservation of all existing tests and `assert` lines plus 0 failed, 0 errors, and 0 skipped.

### Step R3

- Checked (full form): local `.is_file()` pre-check under `root / ".github" / "workflows"` applies only to bare `.yml`/`.yaml` filenames containing no `/` or `\`, preventing filesystem probing outside `.github/workflows/`. Non-bare values bypass the pre-check and pass to `gh` as a single argv element (no shell), preserving existing behavior. No secrets, no new outbound calls (removes guaranteed-404 GitHub API calls), and the returned `reason` exposes only repo-relative paths.
- Found PR-003 (also R4): `E-03` did not test the path-separator exclusion (e.g. `".github/workflows/tests.yml"` or `"../tests.yml"`), display-name bypass, or `.yaml`/uppercase `.YML` matching defined in `E-01`, leaving the R3 containment boundary unpinned by tests. Fixed in `E-03`, `V-01`, and `V-03`.

### Step R4

- Checked: correctness (`preserve_failing_on_unknown` in `perform_checkup` preserves prior `FAILING`/`PASSING` on run-start `UNKNOWN`, while `aw checkup` CLI and fresh repos with no prior record persist the new `UNKNOWN` reason), anti-regression (`E-04` protects all 10 `gh_env` tests and `test_ci_shape_unknown_no_gh`; new `test_is_checkup_due_refreshes_on_stale_pass_crossing_interval_and_upstream_push` mocks `read_ci_status`), KISS and right-sizing (5 single-concern E-items, 3 task groups, 7 `scope_paths`, each executable in one focused pass), spec/doc sync (`76hik-sih74` Section 2.5f verified unaffected; `setup-repo.md`, `README.md`, and `CHANGELOG.md` updated; no shim regeneration needed).
- Found PR-003 (covered above): added `.yaml`/uppercase `.YML`, display-name, and path-separator test cases to `E-03` and `V-01`/`V-03`.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `steps/p-proofread.md` Sections 6.1 and 11.1.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Goal and Mermaid diagram | `runner_shared.decide_red_ci_gate`; node G `exists in the working tree?`; node D `status=UNKNOWN` | `agent_workflows/runner_shared.py::decide_red_ci_gate`; node G `is a file in the working tree?`; node D `status=CiHealth.UNKNOWN` | PR-004; technical-writing req 12(d)-(e) and Section 11.1 |
| E-05 and V-05 | Shortened headings `Periodic CI checkup` and `## 2.0.0 (pending)` | Exact headings ``### Periodic CI checkup (`aw checkup`)`` and `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | PR-004; Section 11.1 exact heading citation |
| E-03, Proposed changes, V-01, V-03 | `tests.support.make_fake_executable`; only `.yml` and numeric ID tested; `V-03` checked `status` not `fail` on `aw sanitize --agent` | `tests/support.py::make_fake_executable`; added `.yaml`/uppercase `.YML`, display-name, and path-separator cases; `V-03` checks `"exit": 0` and `"outcome"` not `"fail"` or `"error"` | PR-002, PR-003, PR-004 |
| Step 0 and Findings `DF-01` | Bare module refs and `aw att` | Full `path::Symbol` citations and `aw attention` | PR-004; requirement 4 and Section 11.1 |
| Spec / documentation sync | Noted no spec describes `read_ci_status` | Also notes spec `76hik-sih74` Section 2.5f (`Red-CI gate`) preserves `UNKNOWN` as warn-only (`ALLOW-WITH-WARNING`) | PR-004; accurate spec sync |
| V-04 | Required pre/post passed test counts to match | Requires diff-verified preservation of all existing tests and `assert` lines plus 0 failed, 0 errors, and 0 skipped | PR-002; R2 re-derivation convention |
| Approval and execution gate | Single sentence with unconditional `aw ipd finalize 90kur-tir39`, missing resolved-OQ, never-push, and scope-fence declaration clauses | Complete 5-bullet execution contract with conditional runner/executor finalize ownership, no hand-rolled `git mv`, scope-fence declaration wording, honesty rule, and never-push | PR-001; R2/S7 execution contract |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no pre-existing open questions (`None.`). All four review findings (`PR-001`..`PR-004`) had Low remediation risk and were fixed in place from repository evidence. Reversible review decisions are recorded in `### Decisions` below (`D-1`..`D-3`). No human decision is required before approval.

### Step S6

- Re-read the full revised plan after edits. No `E-*`/`V-*` IDs, `scope_paths`, or `item_dependencies` were added or removed, and all cross-references between Goal, Mermaid diagram, `E-01`..`E-05`, Proposed changes, Spec/doc sync, `V-01`..`V-05`, and Approval and execution gate agree. `aw ipd lint --phase review-finalize --agent` exited 0 (`outcome: clean`, 0 errors, 0 warnings; info only: `IPD-Z602`, `IPD-Z603`).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2 / S7 Execution contract | `.aw/records/plans/pending/20261121-dogfood-bugs-03-90kur-tir39-handle-missing-local-ci-workflow-in-aw-checkup-instead-of-ra.ipd.md:154` `## Approval and execution gate` | Gate unconditionally instructed `aw ipd finalize 90kur-tir39` (prohibited by R2/S7), omitted resolved-open-questions and never-push clauses, and lacked scope-fence declaration wording (`--scope-reason`/`--scope-ack`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced gate prose with the complete execution contract including conditional runner/executor finalize ownership and no hand-rolled `git mv` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Evidence & Re-derivation | `agent_workflows/result_types.py:356` `CommandResult.to_agent_record`; plan `V-03:132` and `V-04:137` | `V-03` demanded `aw sanitize --agent` field `status` not `fail`, but `aw.agent/v1` emits `"outcome"` (and `"exit"`), not `"status"`. `V-04` used a collected test count equality bar instead of verifying preserved assertions and 0 failures/skips. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-03` to check `"exit": 0` and `"outcome"` not `"fail"` or `"error"`, and rewrote `V-04` to check diff-verified assertion/test preservation plus 0 failed, 0 errors, and 0 skipped (recommendation strength: very strong). |
| PR-003 | MEDIUM | UNDER-SCOPE | R3 / R4 Test coverage | Plan `E-01:41`, `E-03:65`, `V-01:122`, `V-03:132` | `E-01` specifies `.yml`/`.yaml` case-insensitive bare-filename matching and bypassing display names and path separators (`/` or `\`), but `E-03` tested only `.yml` and numeric ID `12345`, leaving the `.yaml`/case-insensitive rule and R3 path-separator containment boundary untested. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Extended `E-03` cases (b) and (f) and matching `V-01`/`V-03` evidence checks to cover `.yaml`/uppercase `.YML`, display name `"CI Tests"`, and a path-separator value (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | P / R1 / R4 Citations & diagram | Plan `## Goal:22-33`, `E-05:58`, `Step 0:75-78`, `DF-01:84`, `## Spec / documentation sync:111`; `README.md:262`; `CHANGELOG.md:7`; `76hik-sih74:537-545` | Mermaid diagram said `exists` and `status=UNKNOWN` instead of `is a file` and `status=CiHealth.UNKNOWN`; several code/heading citations used shortened forms (`aw att`, bare module refs, shortened headings); `## Spec / documentation sync` omitted noting `76hik-sih74` Section 2.5f compatibility. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned diagram labels with `E-01`, standardized citations to `path::Symbol` and exact Markdown headings, replaced `aw att` with `aw attention`, and noted `76hik-sih74` Section 2.5f preservation (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `V-04` verify no regressions in `tests/test_checkup.py` without using a collected test count bar? | Require diff inspection confirming no existing test or `assert` line was removed, skipped, or loosened, plus `pytest` reporting 0 failed, 0 errors, and 0 skipped | Keep pre/post collected test count equality | `.aw/system/workflows/plan-review/steps/r2-executability.md:67` forbids collected test counts as a V-item bar | yes |
| D-2 | Should `.yaml`/case-insensitive and path-separator/display-name bypass tests be added inside existing `E-03` or as a new `E-06`? | Extend existing `E-03` cases (b) and (f) in `tests/test_checkup_missing_workflow.py` | Add a separate `E-06`/`V-06` item | All cases live in the same single test module (`tests/test_checkup_missing_workflow.py`) and belong to the same single-pass testing concern (R4 right-sizing) | yes |
| D-3 | Does commit `42f791f62`'s update to `perform_checkup` (`preserve_failing_on_unknown` preserving both `FAILING` and `PASSING`) or its new test in `tests/test_checkup.py` require changes to `E-01` or `E-04`? | No changes required | Add extra handling in `perform_checkup` | Verified in `agent_workflows/checkup.py:518-530` and `tests/test_checkup.py:862-962`: `aw checkup` CLI passes `preserve_failing_on_unknown=False`, fresh repos have no prior record, and the new test mocks `read_ci_status` | yes |

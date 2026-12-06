---
subject: 98xev-jot55
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/98xev-jot55.jsonl; use aw show 98xev-jot55; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 98xev-jot55

## Round 1

This review ran at HEAD `34792ea0bcce89b5d82dbf628e0ada14c0e1ea77` in an isolated runner review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-05-98xev-jot55-fix-aw-doctor-stale-index-remediation-command-and-companion.ipd.md` was committed and clean at turn start (last changed in `a165d7aca` and `e571f1081`), so no pre-review snapshot commit was needed. It is Order 5 of Set `dogfood-bugs` (orchestrator `54vap-ran14`), graduated from backlog `85baj-jac23`, and carries `- Blocks-Release: next`. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: both defects the plan was written to fix are already gone on HEAD, removed by work that executed after the plan was authored on 2026-11-21. The plan was rewritten as a regression lock (tests that fail if either symptom returns), with a production change only if a new test fails. The plan's filename slug still says "stale-index"; renaming is a lifecycle act outside this review, so only the title and Short-Description were updated.

AW-TIER: standard

### Step T

1. No: as revised, the plan adds tests only. No CLI option, output format, schema, or spec changes. (As written, it changed `doctor` remediation text, a minor user-visible string.)
2. No: `agent_workflows/doctor.py` guards no private data, commit, worktree, merge, or sandbox path.
3. No: three E-items in one new test module plus one conditional production file.
4. Yes: `- Scope-Paths:` is present. Review replaced `tests/test_doctor_stale_index_companion.py` with `tests/test_doctor_companion_paths.py`.
5. Low: the revised plan changes no production code unless a test fails, and a test-only change is trivially reverted.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/doctor.py` (`_infer_artifact_type` 1297, `_normalize_rel_path` 1359, `build_remediation` 1394, call sites 577 and 626, `_categorize_drift` grouping 1891-1916, allowlist comments 763 and 766); `agent_workflows/artifact_core.py::repo_relative_posix` 553 and its records-root mapping 657-673; `agent_workflows/project_context.py::project_records_dir` 1406; `agent_workflows/check_engine.py::_finding_rel_path` 1161; `tests/test_companion_doctor_and_carriers.py` (helpers 53-130, companion README location assertion at 570-611); `tests/test_record_residual_helpers.py` 100-130; `tests/test_drift_rule_registration.py` 115-145; `tests/test_agy_runipd_cli.py:23` (imports a helper from a sibling test module). Git history: `972cff4cf` (`72jan-waw55`), `a5707f414` (`40bic-mav34`), `419e01d67` (`33wof-bop69`), `5acca6ce5` (`45jic-huq42`), `493367069` (`55gam-fin80`), plan creation `6efa5700e`.
- Found F1: E-02 edits the `stale-index` branch of `doctor.build_remediation`, but `72jan-waw55` (executed, code commit `972cff4cf`, 2026-11-23) deleted that branch, including `cmd = f"aw index {art_type}" if art_type else "aw index"` and `summary_fix="aw index"`. `rg -n "stale-index|aw index" agent_workflows/doctor.py` at HEAD prints only the two allowlist comments. A probe of `doctor.build_remediation(core.Drift(".aw/records/plans/INDEX.json", "check.stale-index-missing", "x"), Path("."))` at HEAD returned `command=None`, `summary_fix='inspect artifact frontmatter and schema conformity.'`. E-02 had nothing to edit.
- Found F2: E-01's premise (Step 0: `repo_relative_posix` "cannot relativize a path outside `repo_root`") is false. `artifact_core.py:657-673`, added by `5acca6ce5` on 2026-10-16, maps an absolute path inside `project_records_dir(repo_root)` to `.aw/records/<rel>`. A probe on a real companion install (built with `_install_companion_repo`) printed `normalize: plans/INDEX.json -> .aw/records/plans/INDEX.json | type: plans` and `categorize dir: .aw/records/plans`, and the same for `research`. The real cause of the `- .` grouping was that the deleted `check.stale-index-*` emitters (`plans_index.py`, `prompts_index.py`, `research_index.py`) set the drift location to the bare constant `INDEX.json` / `INDEX.md`, and `_categorize_drift` then fell back to `repo_root.rglob(fname)`, found nothing in the target, and returned `.`. A probe with a bare `INDEX.json` location still returns directory `.`, which is why case (e) and the declined deferral guard against a bare-filename emitter returning.
- Found F3: Step 0's conventions described code that no longer exists, and its metastore note said the rules "will eventually" be removed when `40bic-mav34`, `33wof-bop69`, and `72jan-waw55` had already removed them. Fixed: Step 0 now records the measured state with commits and line numbers.

### Step R2

- Checked: the E/V bijection (E-01..E-03 to V-01..V-03, `Highest E allocated: 03`), `Depends on` order, Scope-Paths completeness, V-item evidence specificity, and consistency of the Goal, diagram, Proposed changes, and Required tests.
- Found F4: V-01 and V-02 demanded `git diff -- agent_workflows/doctor.py` showing changes that, after F1 and F2, must not be made; an honest executor could not satisfy them. Fixed: V-01 and V-02 demand per-case `PASSED` lines and the asserting source lines; V-03 demands `git diff --stat` and, only if `doctor.py` changed, the failing run before the fix.
- Found F5: Required tests used the glob `tests/test_doctor*.py`, which would also match the new module, and passed no `-o addopts=""`, so `-q` defaults hid per-test lines. The new test file name embedded the deleted rule name. Fixed: a precise `-v` command for the new module, a named list for neighbours, and the file `tests/test_doctor_companion_paths.py`.

### Step R3

- Checked (short form): the revised plan adds test code that builds temp-directory repositories and drives `aw doctor` in-process. It adds no subprocess with user input, no network call, and no credential handling. Cases (f) and (g) assert that no output contains the absolute companion path, which strengthens the leak guarantee.
- No security finding.

### Step R4

- Checked: correctness of each test case against HEAD (all seven scenarios were run by hand at `34792ea0b` through scratch probes and produced the expected outcomes: no INDEX, `stale-index`, or bare `aw index` text in human or `--agent` output; plan finding location `.aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md`; research finding `.aw/records/research/badname.md`; no absolute companion path); test cost (each companion install runs `aw install` in-process, comparable to the existing `tests/test_companion_doctor_and_carriers.py` cases); release gate (`- Blocks-Release: next` and `- From-Backlog: 85baj-jac23` are kept, so executing this plan hands off `85baj-jac23`'s gate).
- Found F6: the title, Short-Description, Concern, Goal, and diagram all described fixing deleted code. Fixed: each now states that both symptoms are already fixed on HEAD and that the plan locks them in.
- Found F7: orchestrator `54vap-ran14` describes this child's outcome as `doctor.py` code changes (E-05 expected outcome, child table row 05, success criterion at line 98). That file is outside this plan's Scope-Paths. Deferred to `54vap-ran14` with a `Carrier:` line.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Title, Short-Description | Fix stale-index remediation and companion paths | Lock in the fixes with regression tests | F6 |
| Concern, Scope, Scope-Paths | Code edits to three `doctor.py` functions; test file `test_doctor_stale_index_companion.py` | Symptoms already fixed; regression tests in `test_doctor_companion_paths.py`; `doctor.py` conditional | F1, F2, F5 |
| Goal and diagram | Diagram of a mapping to add and a branch to edit | Two numbered outcomes, a definition of companion install, and a diagram of the existing mapping and the deleted emitters | F2, F6; requirement 12 |
| E-01..E-03 | Edit `_normalize_rel_path`, edit the deleted branch, add tests | Function-level tests (a)-(d), end-to-end tests (e)-(g), conditional fix | F1, F2 |
| Step 0 | False claims about current code | Measured state with commits, lines, and the real root cause | F2, F3 |
| Findings DF-05 | Area named the functions | Notes the fixing commits | F6 |
| Proposed changes, Scope check, Required tests, Spec sync | Code-change list; "none" claims; glob command | Test-first list; accurate scope; precise commands; spec `45xew-rij49` 4.5 note | F4, F5, F7 |
| Deferred | One carrier | Added a declined bare-filename search and the `54vap-ran14` wording carrier | F2, F7 |
| V-01..V-03 | Demanded diffs that must not exist | Per-case `PASSED` lines, asserting source lines, conditional diff evidence | F4 |
| Approval gate | Bare cohesion line | Cohesion reason | Followability |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no open questions. The judgement calls this review made are recorded in Decisions D1-D3 and are reversible. Whether to execute this plan as a regression lock or retire it to `superseded/` is a choice the human makes at approval (D1); nothing needs an answer before approval.

### Pass 2

- Re-read the revised plan end to end. The seven cases are named identically in E-01, E-02, E-03, and V-01..V-03; the Goal, diagram, Step 0, and Proposed changes agree that no production change is expected. `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0; info only: `IPD-Z602`, `IPD-Z603`, `IPD-C801`).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | HIGH | IN-SCOPE | R1 / Stale target | `972cff4cf` (`72jan-waw55`) deleted the `stale-index` branch of `doctor.build_remediation`; `rg -n "stale-index\|aw index" agent_workflows/doctor.py` prints only lines 763 and 766 | E-02 edits code that no longer exists. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-02 replaced with end-to-end regression tests. |
| F2 | HIGH | IN-SCOPE | R1 / False premise | `agent_workflows/artifact_core.py:657-673` (`5acca6ce5`); probe output `.aw/records/plans/INDEX.json`, dir `.aw/records/plans` | `_normalize_rel_path` already maps companion paths; the `- .` grouping came from bare-filename locations in the deleted emitters. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 replaced with function-level regression tests; root cause recorded in Step 0. |
| F3 | MEDIUM | IN-SCOPE | R1 / Accuracy | plan Step 0 bullets 1, 2, 4 | Step 0 described deleted code and future work that had already executed. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Step 0 rewritten from measurements. |
| F4 | MEDIUM | IN-SCOPE | R2 / Evidence | plan V-01, V-02 demanded `git diff -- agent_workflows/doctor.py` | V-items demanded diffs the revised plan must not produce. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | V-items demand per-case results and conditional diff evidence. |
| F5 | LOW | IN-SCOPE | R2 / Commands | plan Required tests glob `tests/test_doctor*.py`; no `-o addopts=""` | The test command was imprecise and hid per-test lines; the file name used a deleted rule name. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Precise commands; file `tests/test_doctor_companion_paths.py`. |
| F6 | LOW | IN-SCOPE | R4 / Accuracy | plan title, Short-Description, Concern, Goal, diagram | The framing described fixing deleted code. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Framing states the regression-lock purpose. |
| F7 | LOW | OUT-OF-SCOPE | R4 / Cross-plan consistency | `54vap-ran14` E-05 expected outcome, child table row 05, line 98 | The orchestrator describes this child as `doctor.py` code changes. | C:Low;U:Low;S:Low;F:Low;Overall:Low | DEFERRED | Carrier `54vap-ran14` recorded in the plan's Deferred section. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | Retire the plan as superseded, or keep it? | Keep it as a regression lock | Retire to `superseded/` (by `72jan-waw55`, `40bic-mav34`, `33wof-bop69`) and close `85baj-jac23` with `--evidence` | No test pins either symptom today, and a bare-filename emitter would bring `- .` back silently; keeping the plan also hands off `85baj-jac23`'s release gate by the normal path. The human may still retire it at approval. | yes |
| D2 | Change `_categorize_drift` to search the companion root for bare filenames? | No; `Carrier-Declined` | Add the search | No live emitter passes a bare filename for a companion record (probes at HEAD) | yes |
| D3 | Where do the tests get a companion install? | Import `_install_companion_repo`, `_patched_env`, `_run_aw_inproc` from `tests/test_companion_doctor_and_carriers.py` | Copy the helpers | Sibling-module helper imports are an existing convention (`tests/test_agy_runipd_cli.py:23`) | yes |


## Round 2

This re-review ran at HEAD `c553cae440cdf865ff561c8b07af6db70610a407` in an isolated runner review-sweep lane worktree after `98xev-jot55` was demoted from `approved` to `to-review` (`stale-review`) following the `m0001` metadata-v2 cutover and subsequent commits. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-05-98xev-jot55-fix-aw-doctor-stale-index-remediation-command-and-companion.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0; info only: `IPD-Z602`, `IPD-Z603`, `IPD-C801`).

AW-TIER: standard

### Step T

1. No: the plan adds regression tests (`tests/test_doctor_companion_paths.py`) and edits `agent_workflows/doctor.py` only if a test fails on unmodified HEAD (all seven cases verified passing on HEAD `c553cae44`). No CLI flag, output format, schema, or spec changes.
2. No: neither `tests/test_doctor_companion_paths.py` nor conditional `agent_workflows/doctor.py` guards commits, worktree isolation, merges, or sandboxing (the test asserts no absolute companion-path leak in doctor output).
3. No: 3 E-items across 2 task groups and 3 `scope_paths`.
4. Yes: `scope_paths` in `.aw/records/meta/98xev-jot55.jsonl` (inspected with `aw show 98xev-jot55`) lists `tests/test_doctor_companion_paths.py`, `agent_workflows/doctor.py`, and the plan file itself.
5. No: adding regression tests changes no production behavior unless a test fails, and is trivially reversible. Rated `standard` matching prior `review_depth=standard`, release-blocking gate (`blocks_release=next`), and the conditional production file `agent_workflows/doctor.py`.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/doctor.py` (`_DANGLING_REF_ALLOWLIST` line 763 is now the sole `aw index` comment; `_infer_artifact_type` 1293, `_normalize_rel_path` 1355, `build_remediation` 1390, `_categorize_drift` 1866-1913); `agent_workflows/artifact_core.py::repo_relative_posix` (551, companion records-root mapping moved to 691-708); `agent_workflows/result_types.py::CommandResult.to_agent_record` (356-381); `tests/test_companion_doctor_and_carriers.py` (`_patched_env` 53, `_run_aw_inproc` 82, `_install_companion_repo` 94, `TestCompanionDoctorDiagnostics.test_fresh_companion_install_has_zero_dangling_doc_refs_and_no_abs_leak`); `tests/test_doctor.py` and `tests/test_record_residual_helpers.py` (both present); orchestrator `54vap-ran14` (E-05 expected outcome, child table row 05, completion criteria line 85 already updated to describe `98xev-jot55` as regression tests with conditional `doctor.py` edit); backlog `85baj-jac23`. Ran one read-only in-tempdir Python probe at `c553cae44` exercising all seven cases (a)-(g) and `aw index` (exit 2): all seven cases passed on unmodified HEAD.
- Found PR-002: `V-03` required `aw sanitize --agent` result record with `status` not `fail`, whereas `aw.agent/v1` emits `"outcome"` (not `"status"`) alongside `"exit"`. Fixed.
- Found PR-003: Four claims drifted since Round 1: (1) Deferred item 3 and `## Scope check` still claimed `54vap-ran14` described `98xev-jot55` as `doctor.py` code changes, though `54vap-ran14` has already been updated; (2) Step 0 claimed two allowlist comments at lines 763 and 766, whereas only line 763 remains; (3) bare line-number citations `agent_workflows/artifact_core.py:657-673` (flagged by `IPD-C801`, now 691-708) and `agent_workflows/doctor.py:1891-1916` (now 1866-1913) had drifted; (4) E-02 case (f) described its fixture as "an unknown status", whereas under metadata-v2 (`m0001`) the fixture triggers `attention.missing-status` (`incomplete metadata record q9q9q9`) and `check.ipd-lint-diagnostic` while still locating `.aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md`. Fixed.

### Step R2

- Checked: E/V bijection (`E-01`..`E-03` <-> `V-01`..`V-03`), `scope_paths` (3 files in `.aw/records/meta/98xev-jot55.jsonl`), `item_dependencies` (`[]`), concrete evidence in every `V-*`, live-artifact/test-count re-derivation (no collected test count or test function name serves as a bar), runtime-demonstration reachability (all `V-*` items demand pytest output, asserted source lines, `git diff --stat`, `aw sanitize --agent`, and conditional `make typecheck`, all reachable by construction), and the execution contract in `## Approval and execution gate`.
- Found PR-001: `## Approval and execution gate` (line 138) unconditionally instructed `and finalize via aw ipd finalize 98xev-jot55` (prohibited by R2/S7; must specify conditional runner/executor finalize ownership and forbid hand-rolled `git mv`), omitted the resolved-open-questions and never-push clauses, and lacked scope-fence declaration wording (`--scope-reason` / `--scope-ack`, specifically noting expected `--scope-ack agent_workflows/doctor.py` when tests pass on unmodified HEAD). Fixed in place.

### Step R3

- Checked (full form): the plan adds temp-directory tests running `aw doctor` in-process and edits `agent_workflows/doctor.py` only if a test fails. No credentials, network calls, shell commands with untrusted input, or privileged bypasses. Cases (f) and (g) assert that neither human nor `--agent` output leaks the absolute companion directory path (`str(companion)`).
- No security finding.

### Step R4

- Checked: correctness and anti-regression (probed all seven cases (a)-(g) on post-metadata-v2 HEAD `c553cae44`: cases (a)-(d) returned `.aw/records/plans/INDEX.json`, `.aw/records/research/INDEX.json`, `"plans"`/`"research"`, `.aw/records/plans`/`.aw/records/research`, and `command=None` without `'aw index'`; case (e) had no `check.stale-index-*`, no `- .`, and no bare `aw index`; case (f) listed `.aw/records/plans/pending` and `.aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md` with no `str(companion)` leak; case (g) listed `.aw/records/research/badname.md` in both human and `--agent` output with no `str(companion)` leak; `aw index` with no args still exits 2), KISS and right-sizing (3 single-concern E-items in one test file plus conditional production file), and spec/doc sync (`45xew-rij49` 4.5 deleted the stale-index rules; no user-visible behavior changes).
- Found PR-004: Minor citation standardization to `path::Symbol` per Section 11.1, symmetric `--agent` assertion on case (g) in `E-02`/`V-02`, and adding `0 errors` alongside `0 failed` in `V-03`. Fixed.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `steps/p-proofread.md` Sections 6.1 and 11.1.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Goal, E-01, Step 0, Deferred | Bare module refs and drifted line-number citations (`artifact_core.py:657-673`, `doctor.py:1891-1916`, lines 763 and 766) | Symbol-anchored `path::Symbol` citations; accurate single-comment description in `_DANGLING_REF_ALLOWLIST` | PR-003, PR-004; clears `IPD-C801` |
| E-02 and V-02 | Case (f) called "unknown status"; case (g) checked human output only; expected outcome cited only `34792ea0b` | Case (f) explains metadata-v2 `attention.missing-status`/`check.ipd-lint-diagnostic` trigger; case (g) checks both human and `--agent` outputs; cites `c553cae44` re-verification | PR-003, PR-004 |
| Deferred and Scope check | Deferred `54vap-ran14` rewording and claimed `54vap-ran14` still described `doctor.py` edits | Removed stale deferral; noted `54vap-ran14` already matches regression-lock scope | PR-003 |
| V-03 | Checked `status` not `fail` on `aw sanitize --agent` and `0 failed` only | Checks `"exit": 0` and `"outcome"` not `"fail"` or `"error"`, and `0 failed and 0 errors` | PR-002, PR-004 |
| Approval and execution gate | Single sentence with unconditional `aw ipd finalize 98xev-jot55`, missing resolved-OQ, never-push, and scope-fence declaration clauses | Complete 5-bullet execution contract with conditional runner/executor finalize ownership, no hand-rolled `git mv`, scope-fence declaration wording (noting expected `--scope-ack agent_workflows/doctor.py`), honesty rule, and never-push | PR-001; R2/S7 execution contract |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no pre-existing open questions (`None.`). All four review findings (`PR-001`..`PR-004`) had Low remediation risk and were fixed in place from repository evidence and the read-only probe at `c553cae44`. Reversible review decisions are recorded in `### Decisions` below (`D-1`..`D-2`). No human decision is required before approval.

### Step S6

- Re-read the full revised plan after edits. No `E-*`/`V-*` IDs, `scope_paths`, or `item_dependencies` were added or removed, and all cross-references agree. `aw ipd lint --phase review-finalize --agent` exited 0 (`outcome: clean`, 0 errors, 0 warnings; info only: `IPD-Z602`; `IPD-C801` and `IPD-Z603` cleared).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2 / S7 Execution contract | `.aw/records/plans/pending/20261121-dogfood-bugs-05-98xev-jot55-fix-aw-doctor-stale-index-remediation-command-and-companion.ipd.md:138` `## Approval and execution gate` | Gate unconditionally instructed `aw ipd finalize 98xev-jot55` (prohibited by R2/S7), omitted resolved-open-questions and never-push clauses, and lacked scope-fence declaration wording (`--scope-reason`/`--scope-ack`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced gate prose with a complete 5-bullet execution contract including conditional runner/executor finalize ownership, no hand-rolled `git mv`, and expected `--scope-ack agent_workflows/doctor.py` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Evidence | `agent_workflows/result_types.py:356` `CommandResult.to_agent_record`; plan `V-03:129` | `V-03` required `aw sanitize --agent` field `status` not `fail`, whereas `aw.agent/v1` emits `"outcome"` (and `"exit"`), not `"status"`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-03` to check `"exit": 0` and `"outcome"` not `"fail"` or `"error"` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R4 Post-cutover accuracy | `agent_workflows/doctor.py:763`, `1866-1913`; `agent_workflows/artifact_core.py:691-708`; `54vap-ran14:60,76,85`; plan `E-02:51`, `Step 0:65-71`, `Deferred:92-93`, `Scope check:98` | Plan carried stale post-`m0001` claims: claimed `54vap-ran14` still described `doctor.py` edits (already updated), cited drifted bare line numbers (`artifact_core.py:657-673` flagged by `IPD-C801`; `doctor.py:1891-1916`; non-existent line 766 comment), and described E-02 case (f) as an unknown-status trigger rather than metadata-v2 `attention.missing-status`/`check.ipd-lint-diagnostic`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed stale `54vap-ran14` deferral, updated Scope check and Step 0 with symbol-anchored citations, and clarified E-02 case (f) metadata-v2 behavior after probing all seven cases at `c553cae44` (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | P / R1 / R4 Citations & test symmetry | Plan `## Goal:25`, `E-01:46`, `E-02:51`, `V-02:124`, `V-03:129` | Several citations used bare module names instead of `path::Symbol`; case (g) checked human output only while `--agent` output also carries `.aw/records/research/badname.md`; `V-03` omitted `0 errors` on neighboring tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized citations to `path::Symbol`, checked both human and `--agent` outputs in case (g) (`E-02`/`V-02`), and required `0 failed and 0 errors` in `V-03` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Keep `E-02` case (f)'s fixture text (`- Status: bogus` and `- Id: q9q9q9` with no metadata log) after the `m0001` metadata-v2 cutover, or switch to a metadata-v2 front-matter fixture? | Keep the fixture and document its actual metadata-v2 diagnostic (`attention.missing-status` / `check.ipd-lint-diagnostic`) | Switch fixture to YAML front matter with missing meta log | Verified by probe at `c553cae44`: the fixture still produces the exact expected directory `.aw/records/plans/pending` and location `.aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md` with no `str(companion)` leak | yes |
| D-2 | Remove the `54vap-ran14` rewording entry from `## Deferred / out of scope` now that `54vap-ran14` has been updated? | Remove the stale deferred entry and note the alignment in `## Scope check` | Keep as `Carrier-Declined` | Verified in `54vap-ran14` lines 60, 76, and 85: the orchestrator already describes `98xev-jot55` as regression tests with conditional `doctor.py` edit | yes |

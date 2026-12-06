---
subject: 71poz-kov41
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/71poz-kov41.jsonl; use aw show 71poz-kov41; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 71poz-kov41

## Round 1

This review ran at local HEAD `005bd41ed` (the `90rar-toj28` review commit, on top of `34792ea0b`), in an isolated runner review-sweep lane worktree. That commit touches no file this plan cites. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-01-71poz-kov41-honor-no-interactive-in-aw-install-policy-update-checkpoint.ipd.md` was committed and clean at turn start (last changed in `6efa5700e`), so no pre-review snapshot commit was needed. It is Order 1 of Set `dogfood-bugs` (orchestrator `54vap-ran14`), graduated from backlog `62tud-wof55`, and carries `- Blocks-Release: next`. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: the fix this plan describes already landed in executed plan `57yuy-yub77` (commit `90132cb4f`, 2026-11-21), which names this plan as its compatible sibling. The plan is rewritten as a regression lock that covers the two cases existing tests miss: `--no-interactive` without `--dry-run`, and a real PTY. This is the same shape the `98xev-jot55` review chose.

AW-TIER: standard

### Step T

1. Yes, minor: one CHANGELOG bullet. No flag, schema, or spec text changes.
2. No: the plan adds tests and changes production code only if a test fails.
3. No: four E-items, one new test module, one changelog line, and a conditional fix.
4. Yes: `- Scope-Paths:` is present. Review added the new test module and `CHANGELOG.md`, and kept the two production files for the conditional E-03.
5. Low: tests only, with a timeout on the child-process case.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/install_wizard.py::collect_policy_interactive` (987; parameters 1001-1002; `forced_noninteractive` 1008-1012; non-interactive return 1022); `agent_workflows/cli.py` install call (9709-9721), early-flag `interactive_override` (21199-21207), `term.set_interactive_override` (21330); `agent_workflows/term.py::set_interactive_override` / `get_interactive_override` (1953, 1959); executed plan `.aw/records/plans/executed/20261121-dryrunmutates-01-57yuy-yub77-preserve-dry-run-and-non-interactive-invariants-in-legacy-aw.ipd.md` (E-01, line 111 sibling note); `tests/test_install_dry_run_noninteractive.py` (10 tests); `tests/test_agent_turn_noninteractive_pty.py` (PTY harness); `tests/test_stdin_interactive.py`; backlog `62tud-wof55`; siblings `83wec-zaf58`, `57kiy-mew14`; orchestrator `54vap-ran14`.
- Found F1: E-01 asks to add `interactive: Optional[bool] = None` to `collect_policy_interactive`, which already has it (line 1001) and already honors it together with the process-wide override and `AW_NONINTERACTIVE` / `CI` (lines 1008-1012). `git log -L` attributes this to `90132cb4f` (`57yuy-yub77`). Fixed: rewritten as regression tests with a conditional fix (E-01 to E-03).
- Found F2: E-02 asks to pass `interactive=ctx.interactive` from `cli.py`. There is no `ctx.interactive` in `cli.py` (`grep -c` returned 0). `--no-interactive` reaches the wizard through `term.set_interactive_override(False)` (line 21330). Step 0's claim that the CLI does not carry the decision was false. Fixed: Step 0 and the diagram describe the real path.

### Step R2

- Checked: the E/V bijection after revision (E-01..E-04 to V-01..V-04, `Highest E allocated: 04`), `Depends on` order, Scope-Paths completeness, and V-item evidence specificity.
- Found F3: E-03 and Required tests cited `tests/test_install_wizard_noninteractive.py tests/test_install_wizard*.py`. Neither the file nor the glob matches anything (`ls` failed on both), and `python3 -m pytest tests/test_install_wizard*.py` ran no tests. Bare `python3 -m pytest <file>` also hides per-test lines. Fixed: precise files with `-o addopts=""`.
- Found F4: the test module named in the plan would not be `core`-marked, so the bare routine gate would skip it. The existing `tests/test_install_dry_run_noninteractive.py` has the same gap (`--collect-only -m core` collected 0 of 10). Fixed: E-01 sets `pytestmark = pytest.mark.core`; marking the older module is declined in Deferred.

### Step R3

- Checked (short form): the tests run `aw install` against a temporary repository with an isolated `HOME`, `AW_HOME`, and XDG directories, so no user configuration is read or written. The PTY child is killed at a deadline. No credential, network, or shell interpolation.
- No security finding.

### Step R4

- Checked by probe at `005bd41ed`, with `AW_NO_REEXEC=1`, `CI` and `AW_NONINTERACTIVE` unset, and an isolated `HOME`. In process, simulated TTY, installed repository: `install --no-interactive` returned 0, printed no checkpoint, left `.aw/` unchanged, and left `git status` clean. With no flag, the first prompt was `Keep current policy and proceed? [Y/n/review] `. On a real PTY child process: `--no-interactive` exited 0 in 0.3 s (ending `aborted; nothing changed.`), and `--no-interactive --dry-run` exited 0 in 0.3 s (ending `[DRY RUN] No changes written ...`). With no flag, the run was still waiting at the checkpoint after 40 s. A fresh repository with `--no-interactive` failed closed with exit 1 and `Noninteractive first install requires complete policy choices`, without prompting. `tests/test_install_dry_run_noninteractive.py` ran 10 passed and `tests/test_stdin_interactive.py` ran 5 passed.
- Found F5: the existing tests cover only `--dry-run` spellings in the CLI and never run on a real PTY, which is the reported environment. The user-visible fix also had no CHANGELOG entry (`grep "Keep current" CHANGELOG.md` found none). Fixed: E-01 case (a) covers the non-dry-run spelling, with control case (b) proving the TTY simulation reaches the checkpoint; E-02 adds a real-PTY test; E-04 adds the bullet.
- Found F6: sibling `83wec-zaf58` depends on `executed:71poz-kov41` because "both plans edit `agent_workflows/install_wizard.py`", and its Required tests use the same empty glob. Outside this plan's Scope-Paths. Deferred to `83wec-zaf58` with a `Carrier:` line.
- Found F7: orchestrator `54vap-ran14` describes this child as threading `ctx.interactive` (child table row 01, E-01 expected outcome). Outside Scope-Paths. Deferred to `54vap-ran14` with a `Carrier:` line.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Title, Short-Description | Thread `ctx.interactive` into the wizard | Lock in never-prompting with regression tests | F1, F2 |
| Concern, Scope, Scope-Paths | Code change in two files; nonexistent test file | Already fixed by `57yuy-yub77`; new test module, conditional fix, changelog | F1, F3, F5 |
| Goal and diagram | Diagram of a proposed parameter | Two testable outcomes; diagram of the real override path | F2; requirement 12 |
| E-01..E-04 | Add parameter, pass `ctx.interactive`, vague tests | TTY tests with control, PTY tests, conditional fix, changelog | F1, F2, F4, F5 |
| Step 0 | Two false claims about current code | Measured code path, probes, existing coverage gaps | F1, F2, F3, F4 |
| Deferred | Two carriers | Plus declined core-marking and the `83wec-zaf58` and `54vap-ran14` carriers | F4, F6, F7 |
| Scope check, Required tests, Spec sync | "none"; empty glob; "N/A" | Accurate scope; precise commands; changelog note | F3, F5 |
| V-01..V-04 | Diffs of code that already exists | Per-case evidence and fail conditions | F1, F4 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no open questions. The judgement calls are recorded in Decisions D1 to D3 and are reversible. Every expected outcome was demonstrated by probe at HEAD. Nothing needs a human answer before approval.

### Pass 2

- Re-read the revised plan end to end. The case list (a) two parameters plus (b) one control, and the two PTY parameters, add up to the five cases named in E-03, and the same names appear in V-01 and V-02. The first `aw ipd lint --phase review-finalize` reported advisory `IPD-C801` on a bare line-range citation; the citation now names the test symbol. A second run returned `clean` (exit 0, 0 findings).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | HIGH | IN-SCOPE | R1 / Already fixed | agent_workflows/install_wizard.py:1001-1012; `git log -L` -> 90132cb4f (57yuy-yub77) | The parameter and gating E-01 asks for already exist. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Rewritten as a regression lock with a conditional fix. |
| F2 | HIGH | IN-SCOPE | R1 / Nonexistent symbol | `grep -c "ctx.interactive" agent_workflows/cli.py` -> 0; cli.py:21330 | E-02 passes a value that does not exist; the real path is the process-wide override. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Step 0 and diagram describe the real path. |
| F3 | MEDIUM | IN-SCOPE | R2 / Test commands | `ls tests/test_install_wizard*.py` -> no match | Required tests named files that do not exist, so validation would run nothing. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Precise files with `-o addopts=""`. |
| F4 | MEDIUM | IN-SCOPE | R2 / Test tier | `pytest --collect-only -m core tests/test_install_dry_run_noninteractive.py` -> 0 collected | Without a `core` marker the routine gate skips the regression tests. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | New module sets `pytestmark = pytest.mark.core`. |
| F5 | MEDIUM | UNDER-SCOPE | R4 / Coverage and docs | tests/test_install_dry_run_noninteractive.py (only `--dry-run` CLI cases, no PTY); CHANGELOG.md | The reported environment (real PTY) and the non-dry-run spelling were untested, and the fix had no release note. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 (a)/(b), E-02, E-04. |
| F6 | LOW | OUT-OF-SCOPE | R4 / Sibling consistency | 83wec-zaf58 Item-Dependencies rationale and Required tests glob | Sibling cites an edit this plan no longer makes and the same empty glob. | C:Low;U:Low;S:Low;F:Low;Overall:Low | DEFERRED | Carrier `83wec-zaf58`. |
| F7 | LOW | OUT-OF-SCOPE | R4 / Orchestrator consistency | 54vap-ran14 child table row 01, E-01 expected outcome | Orchestrator describes the old code change. | C:Low;U:Low;S:Low;F:Low;Overall:Low | DEFERRED | Carrier `54vap-ran14`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | What does a plan for an already-fixed bug do? | Regression lock with a conditional fix | Retire as not-executed; keep the code change | The release gate travels with the item; tests prove the fix holds, matching the `98xev-jot55` review | yes |
| D2 | Simulated TTY, real PTY, or both? | Both | Simulated only (fast, but not the reported setting) | The bug was reported on a PTY; the PTY probe ran in 0.3 s | yes |
| D3 | Mark the existing `57yuy-yub77` tests `core`? | No; mark only the new module | Mark both | Tier membership for another plan's tests is a separate decision | yes |


## Round 2

This re-review ran at HEAD `c4af73ebc4688ca7d911ed684c4fa361e62f59ac` in an isolated runner review-sweep lane worktree after `71poz-kov41` was demoted from `approved` to `to-review` (`stale-review`). The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-01-71poz-kov41-honor-no-interactive-in-aw-install-policy-update-checkpoint.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

AW-TIER: standard

### Step T

1. Yes, minor: one `CHANGELOG.md` bullet documenting an already-shipped user-visible bug fix (`57yuy-yub77`). No CLI flag, schema, or spec contract changes.
2. No: the plan adds TTY/PTY regression tests and edits `agent_workflows/install_wizard.py` or `agent_workflows/cli.py` only if a test fails on unmodified HEAD.
3. No: 4 E-items across 2 task groups and 5 `scope_paths` (one new test file, two conditional production files, `CHANGELOG.md`, and the plan file itself).
4. Yes: `scope_paths` in `.aw/records/meta/71poz-kov41.jsonl` (inspected with `aw show 71poz-kov41`) explicitly lists all 5 files.
5. No: tests only with a 30-second deadline on the real-PTY child process and isolated `HOME`/`AW_HOME`/XDG directories, trivially reversible.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/install_wizard.py` (`resolve_policy_noninteractive` 839, `collect_policy_interactive` 984-1035 with keyword-only `interactive`/`dry_run` at 998-999, `forced_noninteractive` at 1005-1009, non-interactive return at 1019-1032); `agent_workflows/cli.py` (`collect_policy_interactive` call 9862, early-flag `interactive_override` 22668-22676, `term.set_interactive_override` 22799, save/restore around `main` 24331/24380); `agent_workflows/term.py` (`is_forced_noninteractive` 2085-2100 checking only `AW_NONINTERACTIVE` and `CI`, `is_interactive` 2103-2180); `agent_workflows/result_types.py::CommandResult.to_agent_record` (356-381); `tests/test_install_dry_run_noninteractive.py` (`_FakeTTYStdin` 29, `_git_status_porcelain` 52, `_snapshot_tree` 58, `_make_modern_aw_repo` 90, `_isolate_env` 120, `_fail_input` 147); `tests/test_agent_turn_noninteractive_pty.py` (`test_offer_commit_under_real_pty_does_not_prompt_when_agent_child_env_set` 41); `tests/test_stdin_interactive.py`; `CHANGELOG.md` (no `Keep current policy` entry yet); sibling `83wec-zaf58` (lines 54-55, 96-97); orchestrator `54vap-ran14` (lines 40, 72, 81); backlog `62tud-wof55`.
- Found PR-002: `V-04` required `aw sanitize --agent` result record with `status` not `fail`, whereas `aw.agent/v1` emits `"outcome"` (not `"status"`) alongside `"exit"`. Also added `0 errors` alongside `0 failed` in `V-03`. Fixed.
- Found PR-003: (a) `E-04` (line 63) double-escaped backticks (`\\` before every backtick), which renders literal backslashes and would corrupt the `CHANGELOG.md` bullet if copied verbatim; (b) Deferred items 4 (`Carrier: 83wec-zaf58`) and 5 (`Carrier: 54vap-ran14`) were stale because both sibling `83wec-zaf58` and orchestrator `54vap-ran14` have already been updated to match `71poz-kov41`'s regression-lock scope and precise test commands. Fixed.
- Found PR-004: Mermaid diagram and Step 0 carried drifted line numbers (`cli.py:21199-21207` -> 22668-22676, `cli.py:21330` -> 22799, `cli.py:9709-9721` -> 9862, `install_wizard.py:987` -> 984); `E-04`/`V-04` used a shortened `CHANGELOG.md` heading. Fixed with durable `path::Symbol` citations and the exact `CHANGELOG.md` heading.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (5 files in `.aw/records/meta/71poz-kov41.jsonl`), `item_dependencies` (`[]`), concrete evidence in every `V-*`, live-artifact/test-count re-derivation (no collected test count or test function name bar), runtime-demonstration reachability (all `V-*` items demand pytest output, asserted source lines, `git diff`, conditional `make typecheck`, and `aw sanitize --agent`, all reachable by construction), and the execution contract in `## Approval and execution gate`.
- Found PR-001: `## Approval and execution gate` (line 153) unconditionally instructed `and finalize via aw ipd finalize 71poz-kov41` (prohibited by R2/S7; must specify conditional runner/executor finalize ownership and forbid hand-rolled `git mv`), omitted resolved-open-questions and never-push clauses, and lacked scope-fence declaration wording (`--scope-reason`/`--scope-ack`, explicitly noting expected `--scope-ack agent_workflows/install_wizard.py --scope-ack agent_workflows/cli.py` when tests pass on unmodified HEAD). Fixed in place.

### Step R3

- Checked (full form): tests isolate `HOME`, `AW_HOME`, `XDG_CONFIG_HOME`, and `XDG_DATA_HOME` under `tmp_path`, clear `CI` and `AW_NONINTERACTIVE` (verified as the sole two env vars read by `agent_workflows/term.py::is_forced_noninteractive`), and bound the PTY child process with a 30-second deadline and `kill()` fallback. No credentials, network egress, shell interpolation, or modification of real user config.
- No security finding.

### Step R4

- Checked: correctness (`collect_policy_interactive` honors `get_interactive_override() is False` via `cli.py`'s early-flag parser, and `cli.main` saves/restores `_INTERACTIVE_OVERRIDE` around each call so tests do not leak process-global state), anti-regression (control case (b) proves simulated TTY reaches the checkpoint; real-PTY test exercises the exact reported environment), KISS and right-sizing (4 single-concern E-items across 5 `scope_paths`), test tier (`pytestmark = pytest.mark.core`), and spec/doc sync (one `CHANGELOG.md` bullet with duplicate-entry check in E-04; `aw install --help` already documents `--no-interactive`).
- All R4 issues covered under PR-002, PR-003, and PR-004 above.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `steps/p-proofread.md` Sections 6.1 and 11.1.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Goal Mermaid diagram, E-01, E-02, Step 0 | Drifted bare line numbers (`cli.py:21199-21207`, `21330`, `9709-9721`; `install_wizard.py:987`) | Durable `path::Symbol` citations throughout | PR-004; Section 11.1 |
| E-04 and V-04 | Double-escaped backticks (`\\` before backticks) in proposed bullet; shortened `CHANGELOG.md` heading; `V-04` checked `status` not `fail` on `aw sanitize --agent` | Clean inline backtick escaping; exact `CHANGELOG.md` heading; `V-04` checks `"exit": 0` and `"outcome"` not `"fail"` or `"error"` | PR-002, PR-003, PR-004 |
| Deferred and Scope check | Stale deferrals for `83wec-zaf58` and `54vap-ran14` | Removed stale deferrals; noted both are already aligned in `## Scope check` | PR-003 |
| V-03 | Required `0 failed` only on neighboring tests | Required `0 failed and 0 errors` | PR-002 |
| Approval and execution gate | Single sentence with unconditional `aw ipd finalize 71poz-kov41`, missing resolved-OQ, never-push, and scope-fence declaration clauses | Complete 5-bullet execution contract with conditional runner/executor finalize ownership, no hand-rolled `git mv`, scope-fence declaration wording (noting expected `--scope-ack` for unmodified production files), honesty rule, and never-push | PR-001; R2/S7 execution contract |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no pre-existing open questions (`None.`). All four review findings (`PR-001`..`PR-004`) had Low remediation risk and were fixed in place from repository evidence. Reversible review decisions are recorded in `### Decisions` below (`D-1`). No human decision is required before approval.

### Step S6

- Re-read the full revised plan after edits. No `E-*`/`V-*` IDs, `scope_paths`, or `item_dependencies` were added or removed, and all cross-references agree. `aw ipd lint --phase review-finalize --agent` exited 0 (`outcome: clean`, 0 findings).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2 / S7 Execution contract | `.aw/records/plans/pending/20261121-dogfood-bugs-01-71poz-kov41-honor-no-interactive-in-aw-install-policy-update-checkpoint.ipd.md:153` `## Approval and execution gate` | Gate unconditionally instructed `aw ipd finalize 71poz-kov41` (prohibited by R2/S7), omitted resolved-open-questions and never-push clauses, and lacked scope-fence declaration wording (`--scope-reason`/`--scope-ack`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced gate prose with a complete 5-bullet execution contract including conditional runner/executor finalize ownership, no hand-rolled `git mv`, and expected `--scope-ack` for unmodified production files (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Evidence | `agent_workflows/result_types.py:356` `CommandResult.to_agent_record`; plan `V-03:139`, `V-04:144` | `V-04` required `aw sanitize --agent` field `status` not `fail`, whereas `aw.agent/v1` emits `"outcome"` (and `"exit"`), not `"status"`; `V-03` omitted `0 errors` on neighboring tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-04` to check `"exit": 0` and `"outcome"` not `"fail"` or `"error"`, and updated `V-03` to check `0 failed and 0 errors` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R4 Markdown escaping & stale deferrals | Plan `E-04:63`, `Deferred:100-103`; `83wec-zaf58:54-55,96-97`; `54vap-ran14:40,72,81` | `E-04` double-escaped backticks (`\\` before backticks) in the proposed `CHANGELOG.md` bullet; Deferred items 4 (`83wec-zaf58`) and 5 (`54vap-ran14`) claimed stale wording that has already been updated in both plans. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed `E-04` backtick escaping, removed stale `83wec-zaf58`/`54vap-ran14` deferrals, and noted their alignment in `## Scope check` (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | P / R1 Citations | `agent_workflows/cli.py:9862,22668,22799`; `agent_workflows/install_wizard.py:984`; `CHANGELOG.md:7`; plan `## Goal:31-33`, `E-01:46`, `E-02:51`, `E-04:63`, `Step 0:71-72`, `V-04:144` | Mermaid diagram, E-01/E-02, and Step 0 carried drifted line numbers (`cli.py` shifted ~1470 lines); `E-04`/`V-04` used a shortened `CHANGELOG.md` heading. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced drifted line numbers with durable `path::Symbol` citations and used the exact `CHANGELOG.md` heading (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Remove the `83wec-zaf58` and `54vap-ran14` wording deferrals from `## Deferred / out of scope` now that both plans have been updated? | Remove both stale deferrals and note alignment in `## Scope check` | Keep as `Carrier-Declined` | Verified in `83wec-zaf58` (lines 54-55, 96-97) and `54vap-ran14` (lines 40, 72, 81): both already reflect `71poz-kov41`'s regression-lock scope and precise test paths | yes |

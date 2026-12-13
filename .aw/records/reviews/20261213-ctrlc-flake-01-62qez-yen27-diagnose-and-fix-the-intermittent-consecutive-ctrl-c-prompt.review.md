---
subject: 62qez-yen27
subject_type: ipd
ref: .aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/62qez-yen27.jsonl; use `aw show 62qez-yen27`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 62qez-yen27

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | "fix the test or the runner so the failure does not recur" | Removes the mechanism the diagnosis finds; a change after "not reproduced" is a mitigation, not a proven fix; points to `OQ-02` | An unproven timeout widening must not be claimed as a fix (`PR-001`) |
| `E-01` | Assertion message names stage, wait time, ready files, events | Also names `stopped_at_checkpoint` of each `operator-prompt-injected` event | Distinguishes a checkpoint stop from a wind-down timeout stop (`PR-008`) |
| `E-02` | One paragraph; 2 busy loops per CPU for 300 s; bare suite runs read a seed header; no cleanup or load check | Split into labelled parts; shared-machine rules (serial parts, load precheck below half of `nproc`, bounded wait, "not run: host busy"); 1 `nice -n 19` busy loop per CPU for 120 s inside a `trap` subshell with a `pgrep` check; explicit seed with `env -u AW_CORE_BUDGET_ENFORCE`; same-seed limits stated; budget-only exit is not a reproduction; temporary copy check before part (d); three named outcomes; path redaction | Peer safety and reproduction validity (`PR-003`, `PR-004`, `PR-005`, `PR-009`) |
| `E-03` | Branch B also for "not reproduced"; bounds list omitted the fake host's 15 s wait; changing the shared `stall_timeout` default | Branch B after "not reproduced" only if `OQ-02` permits; adds branch C; all five bounds on this test's path; shared default unchanged; worst-case hang time compared with the 240 s hang guard; mitigation wording | `PR-001`, `PR-006`, `PR-007` |
| `E-04`, `E-05` | Two branches | Branch C handling; branch B test docstring states whether it reproduces the recorded failure | `PR-001`, `PR-010` |
| `## Project conventions discovered` | No budget, hang-guard, or shared-machine facts; "-n auto" without "-q" | Adds `-q` and its effect on the seed header, the core budget rules and `aw suite` behavior, the per-test hang guard, and the worker count and peer impact | Accuracy against `conftest.py` and `suite_cache.build_suite_child_env` (`PR-002`, `PR-003`, `PR-005`) |
| `## Findings` | F-01 to F-06 "measured by the author"; F-05 did not describe `stall_timeout` | F-01 attributed to `39zuj-qah75`; F-05 explains `stall_timeout`, its sharing, and the 5.0 s injection wind-down limit; new F-07 (reviewer measurement of the seed header and core filter) | `PR-005`, `PR-007` |
| `## Proposed changes`, diagram | Two branches; "No" led straight to branch B | Three branches; "No" leads to the `OQ-02` decision | Diagram must match the text (requirement 12d) (`PR-001`) |
| `## Scope check`, `## Required tests / validation` | E-04 guards each branch; 5 bare suite runs | Branch C noted; 5 seeded `env -u AW_CORE_BUDGET_ENFORCE` runs under the shared-machine rules; total suite runs stated; `aw suite` excluded | `PR-002`, `PR-003` |
| `## Open questions` | `OQ-01` "Owner: none" and resolved the mitigation question by itself | `OQ-01` limited to "does widening weaken detection", owner `plan author`; new blocking `OQ-02` for the maintainer, carrier `93xif-jut10`, `Finding: PR-001` | S5 rule 5; the release-gate decision is the maintainer's (`PR-001`, `PR-011`) |
| `V-02` to `V-05` | V-05 accepted a nonzero exit with a budget banner; no branch C; no load evidence | V-05 `pass` only on 5 exit-0 runs, budget-only overrun is `blocked`; branch C makes V-03 to V-05 `blocked`; load, cleanup, and seed evidence demanded | No waived checks (`PR-002`, `PR-003`) |
| `## Approval and execution gate` | `OQ-01` resolved, none open | `OQ-02` open and blocking; shared-machine rule; budget overrun or branch C leaves the plan unfinalized; no "fix" wording without reproduction; how to file a new bug item if `OQ-02` requires one | `PR-001`, `PR-002`, `PR-003` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| OQ-02 | `## Open questions` `OQ-02`; `E-03` branches B and C | Whether a mitigation applied after "not reproduced" may close release-gating bug `93xif-jut10` | Maintainer's accepted risk for the next release | Option 1: apply branch B as a recorded mitigation and let execution close the item | moderate |

The two `IPD-C802` advisories are in the scaffold's standard validation-rule paragraph, not in authored prose.

### Step T

1. Yes, conditionally. Branch A may change runner modules that every `aw oc run` and `aw agy run` turn uses. No spec is amended.
2. No. It touches none of the security-guard modules.
3. No. Five E-items in three task groups.
4. Yes. `scope_paths` has 10 entries, including the findings-record glob and `.aw/records/meta/*.jsonl` (`aw show 62qez-yen27`).
5. Medium. A wrong runner change affects Ctrl-C handling in live runs. The load and suite runs affect peers on a shared machine. A wrong closure ships a known bug.
- Selected tier: `standard` (matches the plan's own size assessment).

AW-TIER: standard

### Step R1

- Checked in `tests/test_ctrlc_prompt_injection.py`: `pytestmark = pytest.mark.core`; `host = os.environ["FAKE_HOST"]` follows the probe early exit, so the E-02 (e) insertion point delays only real turns; `wait_for_file(path, timeout=15.0)`; mode `two_injections` and its `time.sleep(5.0)`; `_wait_until` default 10.0; `_build_state_and_item` `stall_timeout: float = 10.0` and its use by other tests (`stall_timeout=1.5`, `stall_timeout=10.0` at other call sites); `_signal_twice` waits, `sig_thread.join(timeout=5.0)`, `assert len(invocations) == 3`, the `event` key.
- Checked in runner code: `runner_stop.InjectPromptInterrupt`, `ActiveTurnContext.pending_injection`, `install_stop_signal_handlers`, `interrupt_menu_is_safe`, `handle_interactive_interrupt` (calls `pause_live_children`), `CheckpointObserver.last_checkpoint_index` and `events_seen`, `InjectWindDownWatch`, `DEFAULT_INJECT_WIND_DOWN_SECONDS = 15.0`; `runners/oc.py::run_opencode`, `observe_opencode_policy` (`--version` and `debug config`), `_POLICY_PROBE_TIMEOUT_SECONDS = 30.0`, `StallWatchdog(process, timeout=stall_timeout)`, the `InjectPromptInterrupt` raise with `stopped_at_checkpoint=not inject_timed_out`; `runners/agy.py::run_agy_turn`; `runner_shared._run_turn_with_prompt_injection` (`operator-prompt-injected`, `record_attempt=False`), `continue_session_turn`; `runner_shutdown.pause_live_children`.
- Checked in test policy: `conftest.py` removes `CI` and `AW_NONINTERACTIVE`; `pytest_collection_modifyitems` core filter; `pytest_sessionfinish` budget rules (30 s, `AW_CORE_BUDGET_ENFORCE`, fewer than 12 CPUs, load above CPU count); hang guard `_DEFAULT_TEST_CPU_TIMEOUT = 60.0`, `_DEFAULT_TEST_WALL_TIMEOUT = 240.0`; `pytest_xdist_auto_num_workers`; `pyproject.toml` `addopts = "-q -n auto --dist=worksteal -m 'not slow and not livecorpus'"` and the `-p randomly` note; `tests/slow_allowlist.txt` format; `CHANGELOG.md` `## 2.0.0 (pending)` heading; `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE` to `0`.
- Checked in records: executed `39zuj-qah75` V-04 evidence (`1 failed, 4868 passed, 1 skipped, 11 warnings in 255.40s`, `24 passed in 14.06s`, `4869 passed, 1 skipped, 11 warnings in 108.07s`, decision D-03); backlog `93xif-jut10` text and status `graduated`; `41cas-tex81` (status `reviewed`), `70gun-juh43` (status `to-review`), `71dum-mag86` (status `approved`); `aw research new --research-kind ... --slug ... --set ... --priority ... --summary ... --apply` (dry run accepted the flags); `aw research check-refs` exists.
- Reviewer measurements (F-07): with the routine `addopts`, no `Using --randomly-seed=` line is printed, also with an explicit `--randomly-seed=4242`; with `-o addopts=""` or `-v` it is printed; `-p randomly --randomly-seed=777 -n 2` ran and passed; `python3 -m pytest --co --randomly-seed=4242` kept the core filter (`4873/15113 tests collected (10240 deselected)`). The original E-02 (d) and V-05 demand for a printed seed was therefore not executable (`PR-005`).
- F-02 to F-06 are authoring-lane observations. I did not re-run them; their code facts match the citations above.

### Step R2

- E/V bijection holds (E-01 to E-05, V-01 to V-05). `item_dependencies: none` is correct.
- V-01 to V-05 demand diffs, test output, and record content, which are reachable by construction. No V-item demands an unattended runtime demonstration of the runner.
- Disguised human precondition: the original plan let branch B run after "not reproduced" and let execution close a release-gating bug, which is a maintainer risk decision. It is now `OQ-02` (`PR-001`).
- V-05 accepted a nonzero exit, which contradicts the plan's own honesty rule (`PR-002`).
- The gate states runner or executor ownership of `aw ipd begin` and `aw ipd finalize`, path-scoped `aw commit`, never push, the honesty rule, and the scope fence. It has no "STOP" over scope questions.
- Lint: `aw ipd lint --phase author --agent` before edits gave `outcome: clean`, exit 0, 3 info findings. `aw ipd lint --phase review-finalize --agent` after edits gave exit 1 with one error, `IPD-Q501` (blocking `OQ-02` is open), plus info `IPD-Z603` and two `IPD-C802`. `IPD-Q501` is the intended signal of an unresolved blocking question; the review verdict is `REVIEWED - OPEN QUESTIONS` with readiness `no-go`. An intermediate `check.ipd-uncarried-obligation` error was fixed by `- Carrier: 93xif-jut10`.

### Step R3

- Checked (full form): no identity, authorization, secret, or outbound call is involved. Two operational risks on a shared machine: CPU load that slows peers, and orphaned busy loops. Both are now bounded (`PR-003`). Privacy: pasted pytest output can contain absolute local paths; E-02 now requires redaction, and V-05 runs `aw sanitize --agent` (`PR-009`).

### Step R4

- Honest claims: the original plan applied branch B when nothing was reproduced and then closed the bug, which would present an unproven widening as a fix of the recorded failure. Fixed by wording, branch C, and `OQ-02` (`PR-001`, `PR-010`).
- No waived checks: V-05's budget-only acceptance removed (`PR-002`). The E-02 (d) budget-only exit is recorded as a diagnostic and is not a reproduction.
- Completeness of branch B: the fake host's 15 s `wait_for_file` remained below the 60 s ceiling, and changing the shared `stall_timeout` default would change other tests (`PR-006`). A 60 s ceiling on five bounds can exceed the 240 s hang guard, which would hide the E-01 message (`PR-007`).
- Diagnosis: the E-01 message did not distinguish a checkpoint stop from a wind-down timeout stop (`PR-008`).
- Regression test value: a branch B test with an 11 s delay guards the widened bounds; it does not reproduce the recorded failure. Its docstring must say so (`PR-010`).
- Spec sync: no spec text changes. The `42fiq-bem43` injection contract is preserved. CHANGELOG only for branch A.
- Release gate: `from_backlog: 93xif-jut10`, `blocks_release: next`, `work_kind: bug` are present.

### Step S5

- `OQ-01` narrowed to the question the evidence answers; owner corrected to `plan author` (`PR-011`).
- `OQ-02` added as `Blocking: yes`, `Owner: maintainer`, `Finding: PR-001`, `Carrier: 93xif-jut10`. The run is non-interactive, so it stays open and is recorded in the lane outcome `questions[]`.

### Step S6

- Review edits added no `E-*` or `V-*` items and did not change `scope_paths` or `item_dependencies`. They added branch C inside E-03 to E-05 and V-03 to V-05, F-07, `OQ-02`, and conventions bullets. A second read checked for stale wording ("both branches", "either branch", "Using --randomly-seed", "accepted only", "none is open") and updated each hit. One pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Honest claims, release gate | Plan E-03 (old text "(B) The failing stage is a test-harness wall-clock bound, or no failure was reproduced"); plan gate "close it `done` through the handoff rule"; plan F-04 "it does not show that it caused the recorded failure" | When nothing is reproduced, branch B widens timeouts and execution closes release-gating bug `93xif-jut10`, so an unproven mitigation would be recorded as the fix. Whether that is acceptable is a maintainer risk decision. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | OPEN | Wording fixed (Goal, E-03, E-04, gate) and branch C added. The closure decision is escalated as blocking `OQ-02` with `- Finding: PR-001`. |
| PR-002 | HIGH | IN-SCOPE | No waived checks | Plan V-05 (old text "A nonzero exit with 0 failed tests is accepted only when its core wall-time budget banner is pasted"); `conftest.py::pytest_sessionfinish` `session.exitstatus = 1` | V-05 let a failed core-budget gate count as `pass`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | `pass` only for 5 exit-0 runs; a budget-only overrun is `blocked` naming `corebudget`; `env -u AW_CORE_BUDGET_ENFORCE`; `aw suite` excluded. |
| PR-003 | HIGH | IN-SCOPE | Shared-machine safety | Plan E-02 (old text "start 2 busy loops per CPU ... `timeout 300` ... run 12 copies"; "run bare `python3 -m pytest` 5 times"); V-05 5 more runs; `conftest.py::pytest_xdist_auto_num_workers` | 24 full-priority busy loops for up to 300 s, 12 concurrent copies, and 10 full-suite runs, with no load check, cleanup, or serialization, on a machine shared with peer agents whose core-tier runs are load-sensitive. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Shared-machine rules in E-02 and the gate: serial parts, load precheck, bounded wait, "not run: host busy" (V-02 `blocked`), `nice -n 19`, 1 loop per CPU for 120 s, `trap` cleanup, `pgrep` check. The 10 suite runs stay because the two sets measure different trees. |
| PR-004 | MEDIUM | IN-SCOPE | Reproduction validity | Plan E-02 (d) (old text "rerun the same seed once ... and record whether it reproduces"); `pyproject.toml` `addopts` `-n auto --dist=worksteal` | A same-seed rerun repeats collection order only, not xdist worker assignment, so a pass does not rule out an order effect. A budget-only exit could be counted as a reproduction. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 (d) states both limits. |
| PR-005 | MEDIUM | IN-SCOPE | Executability | Plan E-02 (d) and V-05 (old text "record each run's `Using --randomly-seed=` value (the run header)"); reviewer runs (F-07) | The routine `-q` suppresses the seed header, so the demanded evidence cannot be produced from a bare run. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Seed chosen and passed explicitly with `-p randomly --randomly-seed=<seed>`; F-07 and a conventions bullet added. |
| PR-006 | MEDIUM | IN-SCOPE | Completeness of branch B | `_FAKE_HOST_SCRIPT` `def wait_for_file(path, timeout=15.0)`; `_build_state_and_item` `stall_timeout: float = 10.0` shared with other tests | Branch B left the fake host's 15 s wait below the 60 s ceiling, and changing the shared `stall_timeout` default would change other tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | All five bounds on this test's path; per-call `stall_timeout`; host wait passed through `env_patch`; other modes keep 15 s. |
| PR-007 | MEDIUM | IN-SCOPE | Diagnosability | `conftest.py` `_DEFAULT_TEST_WALL_TIMEOUT = 240.0`; plan E-03 branch B | Five 60 s bounds in series can exceed the 240 s per-test wall ceiling, so a hung run would end with the hang guard's message instead of the E-01 message. `stall_timeout` is a runner detection limit, which F-05 did not say. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 requires the worst-case comparison and a per-test `timeout` marker if needed; F-05 explains `stall_timeout`. |
| PR-008 | LOW | IN-SCOPE | Diagnosability | `runners/oc.py::run_opencode` `stopped_at_checkpoint=not inject_timed_out`; `runner_stop.DEFAULT_INJECT_WIND_DOWN_SECONDS = 15.0`; test default `_build_state_and_item` `inject_wind_down_seconds: float = 5.0` | The E-01 message did not show whether an injection stopped at a checkpoint or at the 5.0 s wind-down timeout that this test uses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 adds `stopped_at_checkpoint` per `operator-prompt-injected` event; F-05 names the wind-down limit and why it is not a failure bound by itself. |
| PR-009 | LOW | IN-SCOPE | Privacy, hygiene | Plan E-02 "paste each command, its summary line"; AGENTS.md leak-sanitizer paragraph; E-02 (e) temporary copy under `tests/` | Pasted output can carry absolute local paths. A leftover temporary copy would be collected by a later bare run. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Path redaction required; `git status --short tests/` before part (d) and after part (e). |
| PR-010 | LOW | IN-SCOPE | Test claims | Plan E-04 branch B (old text "passes only with the E-03 fix") | A branch B test with an 11 s delay guards the widened bounds; it does not reproduce the recorded failure unless E-02 did. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-04 and V-04 require a docstring sentence that says which is true. |
| PR-011 | LOW | IN-SCOPE | Open-question ownership (S5 rule 5) | Plan `OQ-01` (old text `- Owner: none`, "no human decision needed") | A resolved question named no owner, and it decided the release-gate question by itself. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Owner `plan author`; scope limited to detection; closure moved to `OQ-02`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | When the core suite exits nonzero only because of the wall-time budget, is V-05 `pass` or `blocked`? | `blocked`, naming `corebudget`. | Keep the acceptance path with the banner pasted. | Plan honesty rule; operator instruction not to waive checks; same ruling in the `41cas-tex81` review (D-2). | yes |
| D-2 | Merge the 5 E-02 (d) suite runs with the 5 V-05 runs to halve the load? | No. Keep both sets and serialize them under the load rules. | Run V-05 only; or reduce each set to 3 runs. | E-02 (d) measures the E-01 revision before any fix; V-05 measures the final tree. Merging would remove the before-and-after comparison. The load rules bound the peer impact. | yes |
| D-3 | What is the carrier of `OQ-02`? | `93xif-jut10`. | File a new backlog item. | The question decides whether that item may close; it stays `graduated` while the open blocking question stops execution. | yes |
| D-4 | Busy-loop load in E-02 (b)? | 1 loop per CPU, `nice -n 19`, `timeout 120`, `trap` cleanup. | Keep 2 loops per CPU for 300 s. | F-02 already measured 12 of 12 passing with 36 loops; heavier load adds peer impact without new evidence. Lowest priority keeps peers' work first. | yes |

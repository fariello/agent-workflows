---
id: 68jot-noy13
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/68jot-noy13.jsonl; use `aw show 68jot-noy13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Keep Kiro review-sweep sessions resumable and recover from unavailable sessions

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement backlog item `39dam-gud72` (`.aw/records/backlog/graduated/20261212-kirosession-01-39dam-gud72-review-session-not-found.backlog.md`). In a 2026-12-12 run, Kiro CLI 3.10.2 completed the first of seven plan reviews. Four later review attempts then failed during Kiro startup with a session-not-found error, and two dependent reviews were skipped.

This plan makes two changes to the Kiro runner (`agent_workflows/runners/kiro.py`):

1. **Bind a session to the Kiro state directory that created it.** Kiro CLI V3 stores its sessions under the `KIRO_HOME` directory. When the runner resumes a session (passes `--resume-id <session>`), it must launch Kiro with the same `KIRO_HOME` that created that session. Today `KIRO_HOME` is chosen per queue item, so a session shared across items cannot be found.
2. **Recover safely when a resumed session is unavailable.** If Kiro reports that a resumed session does not exist, the runner clears every stale reference to that session, records the event, and retries the review once in a fresh session. The retry uses the full review prompt, which does not rely on any earlier conversation. Later independent reviews in the run must still run.

Isolation stays as strict as it is today. Executor and verifier turns never share a session, a verifier turn always starts fresh, a session is never resumed in a different worktree, and every `KIRO_HOME` stays inside its own lane or run directory.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bind each resumed Kiro session to the `KIRO_HOME` that created it

- [ ] E-01 In `agent_workflows/runners/kiro.py`, record the lane scratch directory that created each executor-side Kiro session, and reuse it when that session is resumed, so a resumed turn launches with the `KIRO_HOME` that holds the session.
  - Depends on: none
  - Expected outcome:
    1. `run_kiro_turn` records `state.setdefault("kiro_session_scratch", {})[captured_session_id] = str(scratch_root)` ONLY when `not is_verifier`, `captured_session_id` is non-empty, AND `classification.ok` is true (never record or overwrite a scratch binding on a failed turn whose `captured_session_id` fell back to `effective_resume_id`, which would poison the binding with a fallback directory). Write it beside the existing `state["kiro_session_worktrees"][captured_session_id] = agent_dir` assignment. Also initialize `state.setdefault("kiro_session_scratch", {})` alongside `state.setdefault("kiro_session_worktrees", {})` on run init and resume, and reset `state["kiro_session_scratch"] = {}` alongside `state["kiro_session_worktrees"] = {}` on host switch (`if switched:`) so stale scratch bindings cannot survive a host switch.
    2. `_lane_kiro_paths` gains a keyword-only `resume_session_id: str | None = None` parameter. `run_kiro_turn` passes `effective_resume_id` (the id it already validated through `validate_kiro_resume_worktree`). When `is_verifier` is false, `resume_session_id` is set, and `state["kiro_session_scratch"]` holds a recorded scratch root for it, `_lane_kiro_paths` resolves both the candidate path and the expected boundary (`(Path(work_dir).resolve() / LANE_SCRATCH_SUBDIR / run_id).resolve()` for an isolated turn, or `(run_dir / "sessions").resolve()` for a turn without a worktree) and reuses the recorded root with its `kiro_home` and `home` children only when `candidate_resolved.is_relative_to(boundary_resolved)` (never string-prefix matching) and `candidate_resolved.is_dir()` (preventing symlink or sibling-directory escapes and missing directories). A recorded root outside that boundary, or one that no longer exists, is ignored. The turn then falls back to today's item-keyed path, and the runner appends a `kiro-session-scratch-binding-ignored` event to `events.jsonl` with the session id and the reason.
    3. Verifier paths are unchanged: `kiro_home_verify/attempt-<n>` and `home_verify/attempt-<n>` under the item's own scratch root. A fresh (non-resumed) executor turn is unchanged: it uses the item-keyed scratch root `<lane>/.aw/state/lane-scratch/<run_id>/<id6>` (or `<run_dir>/sessions/kiro-lane-<id6>`).
    4. `materialize_kiro_lane_policy` runs against the selected `scratch_root` and `kiro_home`, so a resumed turn rewrites the same role policy inside the session's own `KIRO_HOME`.
  - Execution state: pending

### Task group 2: Recover from an unavailable resumed session in a review turn

- [ ] E-02 In `agent_workflows/runners/kiro.py::_build_host_queue_binding._spawn_executor`, detect a Kiro failure caused by an unavailable resumed session. When it is safe, clear stale session references and retry the review once in a fresh session. Otherwise raise the existing `HostSpawnError` with a message that names the unavailable session.
  - Depends on: E-01
  - Expected outcome:
    1. Add a module-level helper `_is_kiro_session_unavailable(classification_summary: Mapping[str, Any], terminal_event: Mapping[str, Any] | None = None) -> bool`. It returns true only when `classification_summary.get("classification") == KIRO_OUTCOME_RUN_ERROR` (`"run_error"`) and either the run-error code (from `classification_summary.get("error_code")` or optional `terminal_event.get("code")`) is `"session_not_found"`, or `classification_summary.get("error_message")` matches the case-insensitive pattern `unknown session|no session found`. `run_kiro_turn` stores `classification.terminal_event.get("code")` (when `terminal_event` is a mapping with a non-empty string `code`) in `item["last_kiro_classification"]["error_code"]`, so `_spawn_executor` calls `_is_kiro_session_unavailable(cls_info)` using only recorded, already-redacted data.
    2. Retry in a fresh session only when every one of these holds: the failed call passed a non-empty `session_id`; `item["action"] == "review"`; the helper returns true; `prompt_path` resolves to the same file as the current attempt's primary prompt (`item["attempts"][-1]["prompt"]`); and the current attempt carries no `kiro_fresh_session_retry` marker. The prompt condition ensures the retry uses the full, self-contained review prompt built by `runner_shared.build_review_prompt`, never a steps-mode continuation step, a prompt injection, or a follow-up turn that depends on earlier conversation.
    3. Before retrying, remove every state reference to the unavailable session id: set `state[runner_shared.REVIEW_SWEEP_SESSION_KEY] = None` and pop `review_sweep_session_host`, `review_sweep_session_at`, and `review_sweep_set` when `state.get(runner_shared.REVIEW_SWEEP_SESSION_KEY) == session_id` (matching `runner_shared.py`'s sweep-reset keys so the shared driver does not raise `"Review sweep changed session unexpectedly"`); remove any `state["set_sessions"]` key whose value equals `session_id`; clear `state["session_id"]` when equal; pop `session_id` from `state["kiro_session_worktrees"]`, `state["kiro_session_scratch"]`, and `state.get("session_turn_counts")` (if present); and clear `item["kiro_session_worktree"]` if set by the failed turn. Set `attempt["kiro_fresh_session_retry"] = {"unavailable_session_id": <id>, "at": <utc>}`, persist the cleared state via `save_state(run_dir, state)` before launching the retry (so a crash or timeout mid-retry leaves no dead session reference on disk), append a `kiro-resume-session-unavailable` event to `events.jsonl` (id6, attempt, session id, redacted error message, `"recovery": "fresh-session-retry"`), and print one yellow warning line to stderr that names the item and session.
    4. Call `run_kiro_turn` again with `session_id=None`, `use_continue=False`, `fresh_session=True`, the same `prompt_path` and `work_dir`, and `log_suffix="fresh-session"`. The retry writes its own log, and the failed resume log stays on disk. Return its result through the existing success and failure handling. A failed retry raises `HostSpawnError` exactly as today, so the shared driver records `failed-safely` and continues with the next independent item.
    5. When the retry conditions do not hold but the helper returns true, record a `kiro-resume-session-unavailable` event with `"recovery": "none"` and a `reason` (`not-a-review`, `not-the-primary-prompt`, or `already-retried`). Then raise `HostSpawnError` with a message containing `resumed Kiro session <id> is unavailable`. Verifier turns are untouched, because `_spawn_verifier` never resumes a session.
  - Execution state: pending

### Task group 3: Fake-host support and behavioral regression tests

- [ ] E-03 Extend `tests/fake_kiro_cli.py` so a scripted turn can make a stored session unavailable, and add core-tier behavioral tests in `tests/test_kiro_review_session_continuity.py` that cover continuation, unavailable-session recovery, independent later reviews, and unchanged isolation.
  - Depends on: E-01, E-02
  - Expected outcome:
    1. `tests/fake_kiro_cli.py`: a scripted turn key `drop_sessions: true` empties the `sessions.json` file in the current `KIRO_HOME` before the `--resume-id` lookup. A new `FakeKiroScenario.session_not_found_message` field (default `"Unknown session {id}"`, formatted with the resume id) sets the message of the existing `session_not_found` run error, so a test can also emit the wording `No session found with id <id>` that appears in the `kiro-cli 3.10.2` binary. Existing scenarios and tests behave exactly as before.
    2. `tests/test_kiro_review_session_continuity.py`, marked `pytestmark = pytest.mark.core`, reuses the helpers in `tests/test_kiro_runipd.py` (`_init_git_repo`, `_clean_kiro_env`, the `qualified_v3_registry_path` fixture, `install_fake_kiro_cli`). It asserts only observable outputs: exit codes, item statuses, `state.json` fields, `events.jsonl` events, and the fake host's invocation log (`argv`, `cwd`, `kiro_home`, `exit_code`). It never inspects source code. It contains at least these tests:
       - **Continuation:** two review turns for different items run in the same sweep worktree, where the second resumes the first's session. The second invocation's `kiro_home` equals the first's, its `argv` carries `--resume-id <first session>`, and it exits `0`. Both items finish with a successful review disposition, and `state["review_sweep_session"]` keeps the same id.
       - **Unavailable session, recovered:** a three-review sweep in which the second review's resume hits a scripted `drop_sessions` turn. The invocation log shows the failed resume (exit `1`, `session_not_found`) followed by one invocation without `--resume-id`, whose prompt contains the full `/plan-review <path>` command line. `events.jsonl` holds one `kiro-resume-session-unavailable` event with `"recovery": "fresh-session-retry"`, no `Review sweep changed session unexpectedly` error is raised, and the third review runs and finishes successfully.
       - **Unavailable session, retry also fails:** the fresh retry is scripted to fail as well. The second item ends `failed-safely` after exactly one fresh retry (no retry loop), and the third, independent review still runs and succeeds.
       - **No unsafe fresh retry:** an unavailable session on a non-review (execute) turn, and one on a non-primary prompt (for example a steps-mode continuation prompt), do not retry. Each records `"recovery": "none"` with its reason, and `HostSpawnError` names the unavailable session.
       - **Isolation intact:** distinct execute items in separate lanes still get distinct `kiro_home` values. Verifier invocations still use a `kiro_home_verify/attempt-<n>` path and never carry `--resume-id`. A `kiro_session_scratch` entry that points outside the turn's lane-scratch or run-sessions boundary is ignored, with a `kiro-session-scratch-binding-ignored` event. `validate_kiro_resume_worktree` still refuses a cross-worktree resume before launch, and the fake host log shows no launch.
  - Execution state: pending

### Task group 4: Specification and changelog

- [ ] E-04 Amend specification `72zaw-gop28` (`.aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md`) R-03 and R-05 to state the session-to-`KIRO_HOME` binding and the unavailable-session recovery rule, and add a `Fixed:` entry to `CHANGELOG.md`.
  - Depends on: E-01, E-02
  - Expected outcome:
    1. R-03 gains two bullets. First: a resumed executor-side turn must launch with the lane-contained `KIRO_HOME` that created the session. Second: when Kiro reports a resumed session as unavailable, the runner clears its stale references and retries a review once in a fresh session using the self-contained primary review prompt, never a prompt that assumes earlier conversation. In every other case it fails the turn and names the session. R-05 gains one sentence: a session-bound `KIRO_HOME` is reused only when it stays inside the turn's lane-scratch or run-sessions boundary. Record the amendment with `aw specs note 72zaw-gop28 --message "..."` naming plan `68jot-noy13` and backlog `39dam-gud72`. The spec's status stays `implemented` (moved from `approved` in `768502bed`).
    2. `CHANGELOG.md`, under `## 2.0.0 (pending)`, gains a `- Fixed:` entry naming `agent_workflows/runners/kiro.py`, the review-sweep session-not-found failure, the fresh-session recovery, and backlog `39dam-gud72`. The entry uses no em or en dashes.
  - Execution state: pending

### Task group 5: Controlled multi-review run, validation, and commit

- [ ] E-05 Run a controlled multi-review Kiro queue in a disposable repository. Use the real `kiro-cli` when the qualified Kiro environment is available, otherwise the fake host, and record which one ran, what was observed, and, if the live run could not run, why.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    1. Build a disposable Git repository outside this checkout and outside `.aw/worktrees/` (created via `tempfile.mkdtemp(prefix="kirosession-")` under the system temp directory, never assuming a host-specific subdirectory), containing at least three independent `to-review` fixture plans in one Set. Never touch the preserved 2026-12-12 comparison clone.
    2. Determine availability without spending a turn. `aw host capabilities kiro` must report `execute` as `ALLOWED`, and authentication must be present: `KIRO_API_KEY` set, or `kiro-cli whoami` reporting an active login. If both hold, run `aw kiro run start --action review --repo <disposable repo> --retry-budget 0` against the real `kiro-cli` with the operator's configured model. If either is missing, run the same queue against the fake host from `tests/fake_kiro_cli.py`, and record the missing prerequisite as the limitation.
    3. Capture each review's final status, `events.jsonl` lines for `kiro-turn-classified` and `kiro-resume-session-unavailable`, and the `KIRO_HOME` path of each Kiro invocation (from the fake invocation log, or from the per-attempt `argv` and log paths in the live run's `state.json`). State plainly that the original failure's real cause is confirmed only if a live run reproduces it before the fix and shows it fixed after. Otherwise record it as consistent with the fake-host reproduction but not proven.
  - Execution state: pending

- [ ] E-06 Run static type checking, targeted Kiro tests, the core suite, and repository checks; confirm the diff matches the declared scope; and commit through `aw commit 68jot-noy13`.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: `python3 -m mypy agent_workflows/runners/kiro.py` reports 0 issues. `python3 -m pytest -o addopts="" -q -n auto tests/test_kiro_review_session_continuity.py tests/test_kiro_runipd.py tests/test_kiro_capability_probes.py tests/test_kiro_integration.py tests/test_runner_queue_binding.py tests/test_cross_tree_session_refusal.py tests/test_review_sweep_lane_refusal_isolation.py` exits `0`. Bare `python3 -m pytest` exits `0`. `aw check --agent`, `aw check meta --agent` (0 findings on `68jot-noy13` and `72zaw-gop28`, reporting any unrelated pre-existing drift honestly), `aw specs check --agent`, `aw attention --check --agent` (0 findings on `68jot-noy13` and `72zaw-gop28`, reporting any unrelated pre-existing stranded-lane drift honestly), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`) pass. `git diff --stat` and `git show --stat HEAD` list only the declared `scope_paths` (including `.aw/records/meta/72zaw-gop28.jsonl`) plus this plan and optionally `.aw/records/meta/68jot-noy13.jsonl`. The commit runs as `aw commit 68jot-noy13 -- <paths>`, and nothing is pushed.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).
- **Where `KIRO_HOME` comes from.** `agent_workflows/runners/kiro.py::_lane_kiro_paths` builds `scratch_root = <work_dir>/.aw/state/lane-scratch/<run_id>/<id6>` (or `<run_dir>/sessions/kiro-lane-<id6>` without a worktree). The executor `KIRO_HOME` is `scratch_root/kiro_home`, and the verifier's is `scratch_root/kiro_home_verify/attempt-<n>`. `run_kiro_turn` exports that value as `child_env["KIRO_HOME"]`. Spec `72zaw-gop28` section 5 ("Empirical Kiro CLI 3.10.2 ... alignment", item 3) records that `kiro-cli 3.10.2` reads and writes sessions strictly under `KIRO_HOME`.
- **How the review sweep shares a session.** With isolated reviews (the default), `runner_shared.acquire_review_sweep_lane` allocates one sweep worktree per run, and `runner_shared.turn_runs_in_review_sweep_lane` identifies it. The shared item path in `runner_shared.py` (the `review_uses_sweep_session` branch) passes `state[REVIEW_SWEEP_SESSION_KEY]` (`"review_sweep_session"`) as the resume id for every later review. After each turn it raises `DriverError("Review sweep changed session unexpectedly: ...")` if the returned id differs from a recorded one without a rotation or Set change. The comment on `REVIEW_SWEEP_SESSION_KEY` states the promise that "all reviews in a run share the same session for continuity".
- **Resume validation.** `kiro.validate_kiro_resume_worktree` refuses a cross-worktree or switch-invalidated resume before launch (spec `72zaw-gop28` R-03). `run_kiro_turn` refuses any verifier turn that is passed a session or continue flag. This plan must keep both refusals.
- **Failure path for reviews.** `kiro._build_host_queue_binding._spawn_executor` raises `HostSpawnError("Kiro terminal failure (<classification>): <message>")` on any failed classification. In `runner_shared.py`, the `except (FileNotFoundError, PermissionError, OSError, HostSpawnError)` handler sets the attempt and item to `failed-safely` and, for a review (`is_review`), skips `handle_turn_failure_retry`. A review that fails at launch therefore gets no automatic retry. Dependents of a failed review are then skipped by the queue's dependency checks.
- **Review prompts are self-contained.** `runner_shared.build_review_prompt` returns the `/<handler> <relative plan path>` command line plus the lane isolation notice, the outcome path, the question directive, and `REVIEW_FOREGROUND_RULE`. It does not refer to earlier conversation, so a fresh session can run it. Steps-mode continuation prompts (`runner_shared.run_review_sequence` and its `_dispatch_resumed_step`) and follow-up or injected prompts are not self-contained. That is why E-02 restricts the fresh retry to the attempt's primary prompt.
- **Kiro error classification.** `agent_workflows/host_capability_registry.py::classify_kiro_jsonl_stream` returns `KIRO_OUTCOME_RUN_ERROR` (`"run_error"`) for a `runError` event. `_extract_kiro_error_message` reads the message, but the code field is not kept in `KiroStreamClassification`. E-02 records it from `terminal_event`.
- **Fake host.** `tests/fake_kiro_cli.py` keeps sessions in `$KIRO_HOME/sessions.json`. It emits `{"type": "runError", "code": "session_not_found", "message": "Unknown session <id>"}` with exit `1` for an unknown `--resume-id`, logs `kiro_home` per invocation, and supports per-turn `scripted_turns`.
- **Shared-module boundary.** Spec `72zaw-gop28` R-06 keeps `runner_shared.py` driver-independent and limits Kiro-specific session handling to `agent_workflows/runners/kiro.py`. Both fixes therefore live in `kiro.py`. They read and clear shared state keys only through `runner_shared.REVIEW_SWEEP_SESSION_KEY` and the documented key names.
- **Tests and prose.** Tests must exercise behavior and never read source (repository contract, GUIDING_PRINCIPLES P16). New Kiro tests are core-tier (`tests/test_kiro_runipd.py` uses `pytestmark = pytest.mark.core`) and must stay fast. User-facing `CHANGELOG.md` text carries no em or en dashes.

## Findings

| ID | Location | Finding | Plan item |
| --- | --- | --- | --- |
| F-01 | `kiro._lane_kiro_paths` | `KIRO_HOME` is keyed by item id6, while the review sweep shares one session across items. Running `_lane_kiro_paths` for items `rev001` and `rev002` in one sweep worktree returned `.../lane-scratch/run-x/rev001/kiro_home` and `.../lane-scratch/run-x/rev002/kiro_home` (observed while authoring this plan). The second review therefore resumes a session id whose session file sits in a different `KIRO_HOME`. | E-01, E-03 |
| F-02 | offline fake-host experiment (operator-supplied) | With a qualified fake Kiro host and one shared temporary worktree, review item one exited `0`. Item two, resuming item one's session, exited `1` with run error `Unknown session kiro-ses-0001`. This reproduces the mismatch in the fake host only. The real cause of the 2026-12-12 failure is not proven. | E-01, E-03, E-05 |
| F-03 | `kiro-cli 3.10.2` binary (user-local install) | The binary contains the string `No session found with id`, which fits a resumed session missing from the active `KIRO_HOME`. The exact event shape and exit code that real Kiro emits for it are not verified. This is why E-02 matches either the `session_not_found` code or the message pattern, and why E-05 records what live Kiro actually emits. | E-02, E-05 |
| F-04 | `runner_shared.py` spawn-failure handler (`is_review` branch) | A review launch failure becomes `failed-safely` with no retry. In the incident, every later review then resumed the same dead sweep session, because nothing cleared `review_sweep_session`. That fits four failed attempts after one success. | E-02, E-03 |
| F-05 | `runner_shared.py` sweep session recording | After a fresh-session retry the returned id differs from the recorded sweep id, so the shared code would raise `Review sweep changed session unexpectedly` unless the stale sweep id is cleared first. | E-02, E-03 |
| F-06 | turns without a worktree (`--no-isolate-worktree`) | Items in one Set share `state["set_sessions"][setid]` while `KIRO_HOME` falls under `<run_dir>/sessions/kiro-lane-<id6>`, so the same mismatch can occur. The session-bound scratch in E-01 covers this path as well. | E-01, E-03 |

## Proposed changes (ordered, validatable)

### Target flow for a resumed review turn

```mermaid
flowchart TD
    A["Shared driver selects review_sweep_session as resume id"] --> B["run_kiro_turn: validate_kiro_resume_worktree"]
    B -->|cross-worktree or invalidated| R["Refuse before launch (unchanged)"]
    B -->|valid| C{"kiro_session_scratch has a contained root for this session?"}
    C -->|yes| D["Launch with the session's own KIRO_HOME"]
    C -->|no or outside boundary| E["Item-keyed KIRO_HOME (today's path); event if a binding was ignored"]
    D --> F{"Kiro classification"}
    E --> F
    F -->|completed| G["Record session; review continues"]
    F -->|other failure| H["HostSpawnError -> failed-safely; next independent item runs"]
    F -->|session unavailable| I{"review AND primary prompt AND not yet retried?"}
    I -->|no| J["Event recovery=none; HostSpawnError names the session"]
    J --> H
    I -->|yes| K["Clear stale sweep, set, and binding references; event recovery=fresh-session-retry"]
    K --> L["One fresh-session turn with the full self-contained review prompt"]
    L -->|completed| G
    L -->|failed| H
```

1. **Session-bound scratch (E-01).** `run_kiro_turn` records `kiro_session_scratch[sid]`, and `_lane_kiro_paths(..., resume_session_id=...)` reuses it inside a containment boundary. Fresh executor turns and all verifier turns keep today's paths.
2. **Unavailable-session recovery (E-02).** `_spawn_executor` detects `session_not_found` or a matching message, clears stale references, and retries once in a fresh session under the E-02 conditions. Otherwise it fails with a clear message. No change to `runner_shared.py`.
3. **Fake host and tests (E-03).** The fake gains `drop_sessions` and a configurable not-found message, and `tests/test_kiro_review_session_continuity.py` covers the five behaviors listed in E-03.
4. **Spec and changelog (E-04).** Spec `72zaw-gop28` R-03 and R-05 are amended, the amendment is noted, and `CHANGELOG.md` gains a `Fixed:` entry.
5. **Controlled run (E-05).** A disposable multi-review queue runs against live Kiro when available, otherwise against the fake, and the plan records the outcome and limits.
6. **Validation and commit (E-06).**

## Deferred / out of scope (with reason)

- **Fresh-session recovery for execute, plan, validate, and production turns.** No such failure has been observed. Their retry and recovery prompts may assume earlier conversation, and execute lanes already resume only within their own item-keyed `KIRO_HOME`. E-02 records `"recovery": "none"` for them, so a future occurrence is visible.
  - Carrier-Declined: not requested by backlog 39dam-gud72, and no execute-side failure has been observed; the E-02 `recovery: none` event makes a future occurrence visible.
- **Fresh-session recovery inside steps-mode continuation prompts.** Those prompts depend on the earlier steps' conversation, so a fresh session would run them without context. They fail clearly and name the session.
  - Carrier-Declined: a fresh session cannot honor a prompt that depends on earlier steps, so failing clearly is the intended behavior rather than deferred work.
- **Changes to `runner_shared.py`.** Spec `72zaw-gop28` R-06 keeps Kiro session handling in `kiro.py`, and the shared `failed-safely` path already lets later independent reviews run.
  - Carrier-Declined: spec 72zaw-gop28 R-06 places Kiro session handling in `kiro.py`; no shared-module change is needed.
- **Changing the hardened-profile sandbox scratch** in `kiro._apply_execution_profile` (still keyed by id6). The session-bound `KIRO_HOME` lies inside the lane worktree, which the execution-phase sandbox plan already makes writable (`host_sandbox_profile.build_sandbox_plan`: `writable = [lane, scratch]`).
  - Carrier-Declined: the session-bound KIRO_HOME is already writable under the hardened profile, so no change is needed.

## Scope check

- Over-scope: none. Only `agent_workflows/runners/kiro.py`, `tests/fake_kiro_cli.py`, the new `tests/test_kiro_review_session_continuity.py`, spec `72zaw-gop28`, `.aw/records/meta/72zaw-gop28.jsonl` (written via `aw specs note`), and `CHANGELOG.md` change.
- Under-scope: none. The backlog's three acceptance criteria map to E-03 (continuation, unavailable session without losing later independent reviews, isolation intact), E-05 (controlled multi-review run or a recorded reason it could not run), and E-02 with E-03 (recovery behavior that does not assume a fresh session keeps prior context).

## Required tests / validation

1. `python3 -m mypy agent_workflows/runners/kiro.py`
2. `python3 -m pytest -o addopts="" -q -n auto tests/test_kiro_review_session_continuity.py tests/test_kiro_runipd.py tests/test_kiro_capability_probes.py tests/test_kiro_integration.py tests/test_runner_queue_binding.py tests/test_cross_tree_session_refusal.py tests/test_review_sweep_lane_refusal_isolation.py`
3. `python3 -m pytest -o addopts="" -v tests/test_kiro_review_session_continuity.py` (per-test names and results)
4. Bare `python3 -m pytest` (core tier, within its wall-time budget)
5. `aw check --agent`, `aw check meta --agent`, `aw specs check --agent`, `aw attention --check --agent`, `aw sanitize --agent`
6. The E-05 controlled run transcript.

## Spec / documentation sync

- **Spec `72zaw-gop28` (amended, declared in `scope_paths`).** R-03 defines when a Kiro session may be resumed and R-05 defines where `KIRO_HOME` lives. This plan adds a binding between the two and a defined recovery when a resumed session is missing. Leaving the spec unchanged would let a later plan, reviewed against it, remove the binding or the recovery as unspecified behavior. The amendment tightens isolation (containment check on the reused path) and does not relax any existing requirement.
- **`CHANGELOG.md`.** User-visible fix for `aw kiro review` sweeps.
- No other documentation describes Kiro session or `KIRO_HOME` layout.

## Open questions

### OQ-01: What should happen when a resumed review session is unavailable?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Retry the review once in a fresh session, but only for the attempt's primary review prompt, which is self-contained (`runner_shared.build_review_prompt`). In every other case, fail the turn with a message that names the session. The backlog item requires recovery that "does not assume that a fresh session preserves prior review context". The primary review prompt carries the full `/plan-review <path>` command and never relied on earlier conversation, so a fresh run loses nothing the prompt needs. One retry, not a loop, keeps a persistently failing host from consuming the run, and the shared `failed-safely` path then lets later independent reviews run.

### OQ-02: Is the real cause of the 2026-12-12 failure the per-item `KIRO_HOME`?

- Blocking: no
- Status: deferred
- Owner: E-05 executor (live run when the qualified Kiro environment is available)
- Resolution or deferral rationale: Not proven. The fake-host experiment (F-02), the `_lane_kiro_paths` behavior (F-01), and the `No session found with id` string in `kiro-cli 3.10.2` (F-03) are consistent with it, but the original run's logs are retained locally and not tracked. E-05 records whether a live run confirms it. E-02's recovery holds whichever cause is real, so the fix does not depend on the answer.
- Carrier-Declined: answered within this plan by E-05 and V-05; the fix in E-01 and E-02 does not depend on the answer.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)- as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste the `python3 -m pytest -o addopts="" -v tests/test_kiro_review_session_continuity.py tests/test_kiro_runipd.py` output, showing the continuation test and the isolation test passing. Also paste the fake invocation-log lines from the continuation test (produced by `kiro.run_kiro_turn` through the E-01 binding), showing the two review invocations with identical `kiro_home` values and the second carrying `--resume-id`, and the isolation test's assertion of distinct execute-lane `kiro_home` values, `kiro_home_verify/attempt-<n>` verifier paths, and the `kiro-session-scratch-binding-ignored` event for an out-of-boundary binding.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste the passing output of the recovered, retry-fails, and no-unsafe-retry tests, plus the `events.jsonl` lines they produce through `kiro._build_host_queue_binding._spawn_executor`: one `kiro-resume-session-unavailable` event with `"recovery": "fresh-session-retry"`, and `"recovery": "none"` events with reasons `not-a-review` and `not-the-primary-prompt`. Paste the fake invocation log showing exactly one invocation without `--resume-id` after the failed resume, and the final item statuses showing the third review completed in both the recovered and the retry-fails cases.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste the full `python3 -m pytest -o addopts="" -v tests/test_kiro_review_session_continuity.py` output listing every test from E-03 as passed. Paste `python3 -m pytest -o addopts="" -q tests/test_kiro_runipd.py tests/test_kiro_capability_probes.py` output showing existing fake-host users still pass with the `drop_sessions` and `session_not_found_message` additions. Paste `grep -n "inspect\|import ast" tests/test_kiro_review_session_continuity.py` output showing no source inspection.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git diff -- .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md CHANGELOG.md` showing the R-03 and R-05 amendments and the `Fixed:` entry, the `aw specs note 72zaw-gop28` output, `aw show 72zaw-gop28` showing status still `implemented` with the new note, and `grep -nP "\x{2014}|\x{2013}" CHANGELOG.md` output showing no dash characters on the new entry's lines.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste the availability check (`aw host capabilities kiro` output and the authentication result, with any secret value redacted), the exact run command, and the run's per-item final statuses. Paste the `kiro-turn-classified` and any `kiro-resume-session-unavailable` lines from that run's `events.jsonl` (produced by `kiro.run_kiro_turn` and the E-02 recovery), and each invocation's `KIRO_HOME` path. State which host ran (live `kiro-cli` or fake). If the live run was not possible, name the missing prerequisite. State whether the real cause is confirmed or still unproven.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Paste the actual output and exit codes of `python3 -m mypy agent_workflows/runners/kiro.py` (0 issues), the targeted pytest command, bare `python3 -m pytest` (including its `N passed` summary line), `aw check --agent`, `aw check meta --agent` (0 findings on `68jot-noy13` and `72zaw-gop28`, noting any unrelated pre-existing drift if present), `aw specs check --agent`, `aw attention --check --agent` (0 findings on `68jot-noy13` and `72zaw-gop28`, noting any unrelated pre-existing stranded-lane drift if present), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`). Paste `git diff --stat` and `git show --stat HEAD` matching only the declared `scope_paths`, this plan file, and optionally `.aw/records/meta/68jot-noy13.jsonl`, plus the commit hash from `aw commit 68jot-noy13`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval and open questions:** Execute this plan only after human approval (`status: approved` in `aw show 68jot-noy13`); open questions: none blocking (`OQ-01` resolved, `OQ-02` deferred to E-05). Note for unattended runner execution: this plan declares implemented specification `.aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md` in `scope_paths`, so unattended runs require `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`.
2. **Scope fence:** Declared `scope_paths` (`.aw/records/meta/68jot-noy13.jsonl`) are `agent_workflows/runners/kiro.py`, `tests/fake_kiro_cli.py`, `tests/test_kiro_review_session_continuity.py`, `.aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md`, `.aw/records/meta/72zaw-gop28.jsonl`, and `CHANGELOG.md`, plus this plan (and, implicitly, `.aw/records/meta/68jot-noy13.jsonl`). Justify any edit outside declared `scope_paths` (for example `agent_workflows/host_capability_registry.py` if needed) with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Do not edit `agent_workflows/runner_shared.py` without amending this plan first.
3. **Isolation is not negotiable:** Do not weaken `validate_kiro_resume_worktree`, the verifier fresh-session refusal, or `Path.is_relative_to` lane containment of `KIRO_HOME` to make a test pass.
4. **Verification honesty:** You MUST paste verbatim command output from real commands run in this lane for every `V-*` item; never claim that an unrun check passed, and do not claim the real incident cause is proven unless a live run shows it (`OQ-02`).
5. **Live host use:** The E-05 live run uses the real `kiro-cli` only in a disposable repository outside this checkout, only when the availability check passes, and never against the preserved comparison clone.
6. **Commits and push:** Commit only this plan's paths through `aw commit 68jot-noy13 -- <paths>`. Never push.
7. **Lifecycle transition:** Every `E-*` item must reach `performed` and every `V-*` item `pass` before finalization. Under a managed runner lane, leave `aw ipd begin` and `aw ipd finalize 68jot-noy13` to the driver. Outside one, run `aw ipd begin 68jot-noy13 --actor <actor>` before editing and, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 68jot-noy13 --actor <actor> -m "<message>" --apply` (never hand-run `git mv` to `executed/`).

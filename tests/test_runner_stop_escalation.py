"""Behavioral tests for spec 62zek-fof27 A7 (watches/escalation), A9 (single cleanup), and A10 (loud failure).

Verifies observable runtime behavior only per GUIDING_PRINCIPLES.md P16: zero AST, `inspect`,
module dictionaries, or production source file reads.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import signal
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from agent_workflows import (
    lane_containment,
    runner_shared,
    runner_shutdown,
    runner_stop,
)
from agent_workflows.runners import agy, oc
from tests.test_runner_stop_triggers_e2e import (
    _git,
    _InvariantAssertions,
    _make_repo,
    _spawn_driver,
    _write_fake_child,
)

# Dedicated fake child for the level-3 BudgetBreachWatch E2E tests (A7).
# Keeps the test self-contained without coupling to _FAKE_CHILD's existing trigger modes.
_BREACH_FAKE_CHILD = r"""#!/usr/bin/env python3
import datetime as dt, json, os, pathlib, re, signal, sys, time

args = sys.argv[1:]
if "--" in args:
    prompt = args[args.index("--") + 1]
elif "-p" in args:
    prompt = args[args.index("-p") + 1]
else:
    prompt = ""

_fallback_session = "ses" + "_" + "breach"
session = args[args.index("--session") + 1] if "--session" in args else _fallback_session

id6 = ""
m = re.search(r"Assigned IPD: (\S+)", prompt)
if m:
    id6 = m.group(1)

if not id6:
    # Driver host probes (for example `--version` or `debug config`) carry no Assigned IPD.
    sys.exit(0)

SCHEMA = os.environ.get("SCHEMA", "oc")
RUN_DIR = pathlib.Path(os.environ["RUN_DIR"])
MODE = os.environ.get("BREACH_MODE", "breach")


def emit(event):
    event["sessionID"] = session
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


def step_start():
    if SCHEMA == "oc":
        return {"type": "step_start", "part": {}}
    return {"type": "step_update", "step_update": {"state": "ACTIVE", "step_type": "agent_response"}}


def not_a_checkpoint(text):
    if SCHEMA == "oc":
        return {"type": "text", "part": {"text": text}}
    return {"type": "step_update", "step_update": {"state": "ACTIVE", "step_type": "tool",
                                                   "tool_info": {"name": "run_command"}}}


def completed_tool(name="bash"):
    if SCHEMA == "oc":
        return {"type": "tool_use",
                "part": {"type": "tool", "tool": name, "state": {"status": "completed"}}}
    return {"type": "step_update", "step_update": {"state": "DONE", "step_type": "tool",
                                                   "tool_info": {"name": name},
                                                   "duration_seconds": 0.01}}


def write_level3_request(budget_seconds: float) -> None:
    now = dt.datetime.now(dt.timezone.utc)
    requested_at = now.isoformat()
    deadline = (now + dt.timedelta(seconds=budget_seconds)).isoformat()
    payload = {
        "schema_version": 1,
        "level": 3,
        "level_name": "now",
        "requested_at": requested_at,
        "requester": "test-breach",
        "first_requested_at": requested_at,
        "budget_seconds": budget_seconds,
        "deadline": deadline,
        "history": [{"level": 3, "at": requested_at, "requester": "test-breach"}],
    }
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    tmp = RUN_DIR / ".stop-request.json.tmp"
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, RUN_DIR / "stop-request.json")


if MODE == "breach":
    # Hold SIGINT briefly (0.2s, well above the 0.05s watch poll interval and well within
    # reaper grace) so BudgetBreachWatch always observes is_alive() is True at deadline expiry
    # without racing ForceStopWatch under load.
    def _graceful_hold(signum, frame):
        time.sleep(0.2)
        sys.exit(130)

    signal.signal(signal.SIGINT, _graceful_hold)
    emit(step_start())
    emit(not_a_checkpoint("boot"))
    write_level3_request(0.25)
    emit(not_a_checkpoint("arm-level3-breach-watch"))
    time.sleep(4.0)
    (RUN_DIR / "CHILD_RAN_TO_COMPLETION").write_text("yes", encoding="utf-8")
    sys.exit(0)

if MODE == "checkpoint":
    emit(step_start())
    emit(not_a_checkpoint("boot"))
    write_level3_request(600.0)
    emit(not_a_checkpoint("arm-level3-checkpoint"))
    emit(completed_tool("bash"))
    for idx in range(200):
        emit(completed_tool(f"extra-{idx}"))
        time.sleep(0.05)
    sys.exit(0)
"""


def _write_breach_fake_child(root: Path) -> Path:
    fake = root / "fake_breach_agent"
    fake.write_text(_BREACH_FAKE_CHILD, encoding="utf-8")
    fake.chmod(0o755)
    return fake


def _age_stop_deadline_to_past(run_dir: Path, *, seconds_ago: float = 30.0) -> None:
    """Rewrite stop-request.json's deadline into the past under the sidecar lock."""
    with runner_stop._sidecar_lock(run_dir, timeout=5.0):
        current = runner_stop.read_stop_request(run_dir)
        assert current is not None, f"expected stop-request.json in {run_dir}"
        payload = current.to_dict()
        past = (
            dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=seconds_ago)
        ).isoformat()
        payload["deadline"] = past
        runner_stop._atomic_write_json(runner_stop.stop_request_path(run_dir), payload)


def _make_stop_request(deadline: str, *, level: int = 3) -> runner_stop.StopRequest:
    return runner_stop.StopRequest(
        level=level,
        requested_at="2026-08-30T12:00:00+00:00",
        requester="test",
        first_requested_at="2026-08-30T12:00:00+00:00",
        budget_seconds=600.0,
        deadline=deadline,
        history=(
            {"level": level, "at": "2026-08-30T12:00:00+00:00", "requester": "test"},
        ),
    )


class DeadlineAndWatchUnitTests(unittest.TestCase):
    """Deterministic unit tests for deadline_seconds_remaining, BudgetBreachWatch, and EscalationWatch."""

    def test_deadline_seconds_remaining_table(self) -> None:
        anchor = dt.datetime(2026, 8, 30, 12, 0, 0, tzinfo=dt.timezone.utc)
        rows = [
            (
                "future-deadline",
                "2026-08-30T12:05:00+00:00",
                "positive",
                "a future ISO deadline must report positive remaining seconds",
            ),
            (
                "past-deadline",
                "2026-08-30T11:55:00+00:00",
                "non_positive",
                "an expired ISO deadline must report <= 0 remaining seconds",
            ),
            (
                "exact-deadline",
                "2026-08-30T12:00:00+00:00",
                "zero",
                "a deadline equal to now must report 0.0 remaining seconds",
            ),
            (
                "unparseable-deadline",
                "not-a-timestamp",
                "zero",
                "an unparseable deadline must fail bounded at 0.0 rather than hanging indefinitely",
            ),
            (
                "empty-deadline",
                "",
                "zero",
                "an empty deadline string must fail bounded at 0.0",
            ),
        ]
        failures: list[str] = []
        for case, deadline_str, expected_kind, why in rows:
            req = _make_stop_request(deadline_str)
            remaining = runner_stop.deadline_seconds_remaining(req, now=anchor)
            ok = (
                (expected_kind == "positive" and remaining > 0.0)
                or (expected_kind == "non_positive" and remaining <= 0.0)
                or (expected_kind == "zero" and remaining == 0.0)
            )
            if not ok:
                failures.append(
                    f"[{case}] deadline={deadline_str!r} returned {remaining!r}, "
                    f"expected {expected_kind}; this row exists because: {why}"
                )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(rows)} deadline_seconds_remaining rows failed:\n"
            + "\n".join(failures),
        )

    def test_budget_breach_watch_fires_once_when_alive_past_deadline(self) -> None:
        """Not tabular: live thread timing sequence asserting single callback firing and event shape."""
        fired = threading.Event()
        calls: list[float] = []

        def _on_breach() -> None:
            calls.append(time.monotonic())
            fired.set()

        watch = runner_stop.BudgetBreachWatch(
            deadline_monotonic=time.monotonic() + 0.04,
            on_breach=_on_breach,
            check_interval=0.01,
            is_alive=lambda: True,
        )
        with watch:
            self.assertTrue(
                fired.wait(timeout=2.0), "BudgetBreachWatch must fire after deadline"
            )
            time.sleep(0.05)
        self.assertTrue(watch.breached)
        self.assertEqual(
            len(calls), 1, f"on_breach must fire exactly once, got {calls}"
        )

        req = _make_stop_request("2026-08-30T12:10:00+00:00", level=3)
        event = runner_stop.budget_breach_event(
            req,
            at="2026-08-30T12:10:01+00:00",
            id6="ea0001",
            observed_events=4,
            last_completed_index=None,
        )
        self.assertEqual(event["event"], "stop-budget-breached")
        self.assertIs(event["escalation_required"], True)
        self.assertIs(event["escalation_performed"], False)
        self.assertEqual(event["escalation_to_level"], 4)

    def test_budget_breach_watch_does_not_fire_on_early_exit_or_dead_child(
        self,
    ) -> None:
        """Not tabular: negative-control contrast for early exit and dead-child suppression."""
        calls_early: list[int] = []
        watch_early = runner_stop.BudgetBreachWatch(
            deadline_monotonic=time.monotonic() + 30.0,
            on_breach=lambda: calls_early.append(1),
            check_interval=0.01,
            is_alive=lambda: True,
        )
        with watch_early:
            time.sleep(0.02)
        self.assertFalse(watch_early.breached)
        self.assertEqual(calls_early, [])

        calls_dead: list[int] = []
        watch_dead = runner_stop.BudgetBreachWatch(
            deadline_monotonic=time.monotonic() - 1.0,
            on_breach=lambda: calls_dead.append(1),
            check_interval=0.01,
            is_alive=lambda: False,
        )
        with watch_dead:
            time.sleep(0.05)
        self.assertFalse(watch_dead.breached)
        self.assertEqual(calls_dead, [])

    def test_escalation_watch_check_once_walks_1_to_3_to_4_and_stops_at_terminal(
        self,
    ) -> None:
        """Not tabular: stateful monotonic sequence across levels none -> 1 -> 3 -> 4 with injected clock."""
        with TemporaryDirectory() as temp:
            run_dir = Path(temp) / "run-esc-unit"
            run_dir.mkdir(parents=True, exist_ok=True)
            clock = [dt.datetime.now(dt.timezone.utc)]
            recorded_callbacks: list[tuple[int, int, str]] = []

            watch = runner_stop.EscalationWatch(
                run_dir,
                on_escalate=lambda src, dst, why: recorded_callbacks.append(
                    (src, dst, why)
                ),
                now=lambda: clock[0],
            )

            # 1. No stop request -> None.
            self.assertIsNone(watch.check_once())
            self.assertEqual(recorded_callbacks, [])

            # 2. Level-1 request before deadline expires -> None.
            res1 = runner_stop.request_stop(
                run_dir, runner_stop.LEVEL_AFTER_CALL, "operator"
            )
            assert res1.request is not None
            clock[0] = dt.datetime.fromisoformat(res1.request.deadline) - dt.timedelta(
                seconds=10
            )
            self.assertIsNone(watch.check_once())
            self.assertEqual(recorded_callbacks, [])

            # 3. Expired level 1 -> escalates (1, 3) with level 3's own 600s budget.
            clock[0] = dt.datetime.fromisoformat(res1.request.deadline) + dt.timedelta(
                seconds=5
            )
            first_esc = watch.check_once()
            self.assertEqual(first_esc, (1, 3))
            self.assertEqual(len(recorded_callbacks), 1)
            self.assertEqual(recorded_callbacks[0][:2], (1, 3))
            req3 = runner_stop.read_stop_request(run_dir)
            self.assertIsNotNone(req3)
            assert req3 is not None
            self.assertEqual(req3.level, 3)
            self.assertEqual(req3.budget_seconds, 600.0)

            # Before level 3 deadline -> None.
            clock[0] = dt.datetime.fromisoformat(req3.deadline) - dt.timedelta(
                seconds=10
            )
            self.assertIsNone(watch.check_once())
            self.assertEqual(len(recorded_callbacks), 1)

            # 4. Expired level 3 -> escalates (3, 4).
            clock[0] = dt.datetime.fromisoformat(req3.deadline) + dt.timedelta(
                seconds=5
            )
            second_esc = watch.check_once()
            self.assertEqual(second_esc, (3, 4))
            self.assertEqual(len(recorded_callbacks), 2)
            self.assertEqual(recorded_callbacks[1][:2], (3, 4))

            # 5. Terminal level 4 -> None, no re-escalation.
            clock[0] = clock[0] + dt.timedelta(hours=1)
            self.assertIsNone(watch.check_once())
            self.assertEqual(len(recorded_callbacks), 2)

            event = runner_stop.escalation_event(
                from_level=1,
                to_level=3,
                at="2026-08-30T14:00:00+00:00",
                reason="budget expired",
                id6="ea0001",
                requester="budget-escalation (from level 1)",
            )
            self.assertEqual(event["event"], "stop-escalated")
            self.assertIs(event["deliberate"], True)
            self.assertIs(event["failure"], False)
            self.assertIs(event["escalation_required"], True)
            self.assertIs(event["escalation_performed"], True)


@unittest.skipIf(os.name == "nt", "POSIX live-driver escalation and breach E2E suite")
class EscalationAndBreachE2ETests(_InvariantAssertions):
    """Spec 62zek-fof27 R11/A7: real-driver budget overrun escalation and BudgetBreachWatch."""

    def _run_silent_level1_overrun(self, driver: str) -> None:
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = _make_repo(root, [("eaa", "ea0001")])
            fake = _write_fake_child(root)
            tree_before = _git(repo, "status", "--porcelain")

            run = _spawn_driver(
                repo,
                fake,
                ["eaa"],
                driver=driver,
                env_extra={
                    "CHILD_MODE": "silent",
                    "STOP_AFTER": "ea0001",
                    "CHILD_SILENCE": "45.0",
                },
                run_tag=f"a7-overrun-{driver}",
            )
            try:
                run.wait_for_child_ready("ea0001")
                runner_stop.request_stop(
                    run.run_dir, runner_stop.LEVEL_AFTER_CALL, "operator"
                )
                _age_stop_deadline_to_past(run.run_dir)
                run.wait_for_level(runner_stop.LEVEL_NOW, timeout=30.0)
                _age_stop_deadline_to_past(run.run_dir)
                run.wait_for_level(runner_stop.LEVEL_NOW_FORCE, timeout=30.0)
            finally:
                rc = run.wait(timeout=180.0)

            self.assertFalse(
                (run.run_dir / "CHILD_RAN_TO_COMPLETION").exists(),
                f"{driver} escalation must cut the silent child before completion",
            )
            escalations = run.events_named("stop-escalated")
            self.assertEqual(
                [(e["from_level"], e["level"]) for e in escalations],
                [(1, 3), (3, 4)],
                f"expected (1->3) and (3->4) stop-escalated events on {driver}: {run.events()}",
            )
            for esc in escalations:
                self.assertIs(esc["escalation_performed"], True)
                self.assertIs(esc["deliberate"], True)
                self.assertIs(esc["failure"], False)

            record = run.request()
            self.assertIsNotNone(record)
            assert record is not None
            self.assertEqual(record.level, runner_stop.LEVEL_NOW_FORCE)
            self.assertEqual(
                [entry["level"] for entry in record.history],
                [1, 3, 4],
                record.history,
            )

            item = run.item("ea0001")
            success_states = oc.SUCCESS_STATES if driver == "oc" else agy.SUCCESS_STATES
            self.assertNotIn(item["status"], success_states, item)
            self.assertTrue(runner_stop.is_indeterminate(item), item)
            self.assertNotEqual(
                rc,
                0,
                f"escalated force-stop on {driver} must exit nonzero (stderr: {run.stderr[-1500:]})",
            )
            self.assert_phase0_invariants(run, tree_before)

    def test_a7_silent_child_level1_overrun_escalates_1_3_4_oc(self) -> None:
        """Not tabular: live silent-child deadline aging sequence against spawned oc driver."""
        self._run_silent_level1_overrun("oc")

    def test_a7_silent_child_level1_overrun_escalates_1_3_4_agy(self) -> None:
        """Not tabular: live silent-child deadline aging sequence against spawned agy driver."""
        self._run_silent_level1_overrun("agy")

    def test_a7_level3_budget_breach_watch_emits_breach_and_escalates(self) -> None:
        """Not tabular: live silent level-3 turn verifying BudgetBreachWatch and EscalationWatch interaction."""
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = _make_repo(root, [("ebb", "eb0001")])
            fake = _write_breach_fake_child(root)
            tree_before = _git(repo, "status", "--porcelain")

            run = _spawn_driver(
                repo,
                fake,
                ["ebb"],
                driver="oc",
                env_extra={"BREACH_MODE": "breach"},
                run_tag="a7-breach",
            )
            rc = run.wait(timeout=180.0)

            self.assertNotEqual(rc, 0, run.stderr[-1500:])
            self.assertFalse(
                (run.run_dir / "CHILD_RAN_TO_COMPLETION").exists(),
                "silent level-3 child must be cut by escalation, not run to completion",
            )
            breaches = run.events_named("stop-budget-breached")
            self.assertEqual(
                len(breaches),
                1,
                f"expected exactly one stop-budget-breached event: {run.events()}",
            )
            breach = breaches[0]
            self.assertEqual(breach["level"], 3)
            self.assertIs(breach["escalation_required"], True)
            self.assertIs(breach["escalation_performed"], False)
            self.assertEqual(breach["escalation_to_level"], 4)

            escalations = run.events_named("stop-escalated")
            self.assertTrue(
                any(
                    e.get("from_level") == 3
                    and e.get("level") == 4
                    and e.get("escalation_performed") is True
                    for e in escalations
                ),
                f"expected stop-escalated (3->4) event alongside breach: {run.events()}",
            )
            self.assertEqual(
                run.events_named("deliberate-stop-at-checkpoint"),
                [],
                "a breached silent level-3 turn must not claim a checkpoint stop",
            )
            self.assert_phase0_invariants(run, tree_before)

    def test_a7_level3_checkpoint_negative_control_emits_no_budget_breach(self) -> None:
        """Not tabular: negative control contrasting immediate checkpoint stop against budget breach."""
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = _make_repo(root, [("ebc", "ec0001")])
            fake = _write_breach_fake_child(root)
            tree_before = _git(repo, "status", "--porcelain")

            run = _spawn_driver(
                repo,
                fake,
                ["ebc"],
                driver="oc",
                env_extra={"BREACH_MODE": "checkpoint"},
                run_tag="a7-neg",
            )
            run.wait(timeout=180.0)

            self.assertEqual(
                run.events_named("stop-budget-breached"),
                [],
                f"immediate checkpoint stop must record zero budget breaches: {run.events()}",
            )
            stops = run.events_named("deliberate-stop-at-checkpoint")
            self.assertEqual(
                len(stops),
                1,
                f"expected one deliberate-stop-at-checkpoint event: {run.events()}",
            )
            self.assert_phase0_invariants(run, tree_before)


# --------------------------------------------------------------------------------------
# Spec 62zek-fof27 A9 (behavioral single-cleanup delegation, P16) and A10 (loud failure)
# --------------------------------------------------------------------------------------


def test_a9_oc_and_agy_terminate_process_delegate_with_grace_constants(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Not tabular: behavioral spy verifying both hosts delegate to runner_shutdown.terminate_process."""
    calls: list[tuple[Any, float | None, float | None]] = []

    def _spy(
        process: Any,
        *,
        sigint_grace: float | None = None,
        sigterm_grace: float | None = None,
    ) -> None:
        calls.append((process, sigint_grace, sigterm_grace))

    monkeypatch.setattr(runner_shutdown, "terminate_process", _spy)
    monkeypatch.setattr(oc, "_SIGINT_GRACE_SECONDS", 1.25)
    monkeypatch.setattr(oc, "_SIGTERM_GRACE_SECONDS", 0.75)
    monkeypatch.setattr(agy, "_SIGINT_GRACE_SECONDS", 2.5)
    monkeypatch.setattr(agy, "_SIGTERM_GRACE_SECONDS", 1.5)

    oc_proc = object()
    agy_proc = object()
    oc.terminate_process(oc_proc)  # type: ignore[arg-type]
    agy.terminate_process(agy_proc)  # type: ignore[arg-type]

    assert calls == [
        (oc_proc, 1.25, 0.75),
        (agy_proc, 2.5, 1.5),
    ]


def test_a9_locked_run_delegates_to_clean_shutdown_on_normal_and_exception_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not tabular: paired normal-exit and exception-exit context manager cleanup delegation check."""
    run_dir = tmp_path / "run-a9-locked"
    run_dir.mkdir()
    (run_dir / "state.json").write_text(
        json.dumps({"run_id": run_dir.name, "repo": str(tmp_path), "queue": []}),
        encoding="utf-8",
    )

    calls: list[dict[str, Any]] = []

    def _spy_clean_shutdown(
        process: Any = None,
        lock: Any = None,
        run_dir: Any = None,
        repo: Any = None,
        *,
        extra_processes: Any = (),
    ) -> runner_shutdown.ShutdownReport:
        calls.append(
            {
                "process": process,
                "lock": lock,
                "run_dir": run_dir,
                "repo": repo,
            }
        )
        return runner_shutdown.ShutdownReport()

    monkeypatch.setattr(runner_shutdown, "clean_shutdown", _spy_clean_shutdown)

    # Normal exit path.
    with runner_shared.locked_run(run_dir):
        pass
    assert len(calls) == 1
    assert calls[0]["run_dir"] == run_dir
    assert calls[0]["lock"] is not None

    # Exception exit path (R6: cleanup still runs on failure).
    with (
        pytest.raises(RuntimeError, match="simulated turn failure"),
        runner_shared.locked_run(run_dir),
    ):
        raise RuntimeError("simulated turn failure")
    assert len(calls) == 2
    assert calls[1]["run_dir"] == run_dir
    assert calls[1]["lock"] is not None


def test_a9_interactive_interrupt_and_bound_expiry_delegate_to_clean_shutdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not tabular: runtime delegation spy for interactive cleanup and TurnBoundWatch expiry reaper."""
    run_dir = tmp_path / "run-a9-wrappers"
    run_dir.mkdir()
    paused_sentinel = object()
    bound_sentinel = object()
    calls: list[tuple[Any, Path | None]] = []

    def _spy_clean_shutdown(
        process: Any = None,
        lock: Any = None,
        run_dir: Path | None = None,
        repo: Path | None = None,
        *,
        extra_processes: Any = (),
    ) -> runner_shutdown.ShutdownReport:
        calls.append((process, run_dir))
        return runner_shutdown.ShutdownReport()

    monkeypatch.setattr(runner_shutdown, "clean_shutdown", _spy_clean_shutdown)
    monkeypatch.setattr(runner_stop, "pause_live_children", lambda: [paused_sentinel])
    monkeypatch.setattr(runner_stop, "resume_live_children", lambda procs: None)

    action = runner_stop.handle_interactive_interrupt(
        run_dir=run_dir,
        stdin=io.StringIO("3\n"),
        stream=io.StringIO(),
    )
    assert action == runner_stop.INTERRUPT_ACTION_CLEANUP
    assert (paused_sentinel, run_dir) in calls

    expire = lane_containment.bound_expiry_reaper(
        bound_sentinel,
        run_dir,
        {"id6": "ea0001"},
        reap=None,
    )
    expire("max-turn", 1.0)
    assert (bound_sentinel, run_dir) in calls


def test_a9_clean_shutdown_runs_all_four_invariants_best_effort_when_reap_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not tabular: fault-injection sequence proving R6/R23 best-effort continuation across all four invariants."""
    repo = _make_repo(tmp_path, [("faa", "fa0001")])
    run_dir = tmp_path / "run-a9-fault"
    run_dir.mkdir()
    (run_dir / "state.json").write_text(
        json.dumps(
            {
                "run_id": run_dir.name,
                "repo": str(repo),
                "queue": [{"id6": "fa0001", "status": "interrupted"}],
            }
        ),
        encoding="utf-8",
    )

    class _FakeChild:
        pid = 424242

        def poll(self) -> int | None:
            return None

    def _raising_terminate(process: Any, **kwargs: Any) -> None:
        raise RuntimeError("simulated reaper failure")

    monkeypatch.setattr(runner_shutdown, "terminate_process", _raising_terminate)

    with runner_shared.run_lock(run_dir) as lock_handle:
        report = runner_shutdown.clean_shutdown(
            _FakeChild(),  # type: ignore[arg-type]
            lock=lock_handle,
            run_dir=run_dir,
            repo=repo,
        )

    assert set(report.invariants.keys()) == {
        "children_reaped",
        "lock_released",
        "ledger_coherent",
        "tree_observed",
    }
    children_res = report.result("children_reaped")
    assert children_res.attempted is True
    assert children_res.satisfied is False
    assert (
        children_res.error is not None
        and "simulated reaper failure" in children_res.error
    )

    # R6: remaining three invariants still execute and report true outcomes.
    assert report.result("lock_released").attempted is True
    assert report.result("lock_released").satisfied is True
    assert report.result("ledger_coherent").attempted is True
    assert report.result("ledger_coherent").satisfied is True
    assert report.result("tree_observed").attempted is True
    assert report.result("tree_observed").satisfied is True

    # R23: overall report must honestly reflect the failed invariant.
    assert report.all_satisfied is False
    assert "children_reaped" in report.render()
    assert "NOT SATISFIED" in report.render()


def test_a10_unsupported_signal_triggers_fail_loudly_from_worker_thread_and_oserror(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not tabular: contrasts worker-thread refusal, OSError refusal, and all-installed None return."""
    # 1. Non-main thread cannot install signal handlers; must report unsupported loudly, never raise.
    worker_status: dict[str, str] = {}
    worker_errors: list[BaseException] = []

    def _worker() -> None:
        try:
            worker_status.update(runner_stop.install_stop_signal_handlers(tmp_path))
        except BaseException as exc:  # noqa: BLE001  # pragma: no cover - asserted empty below
            worker_errors.append(exc)

    thread = threading.Thread(target=_worker)
    thread.start()
    thread.join(timeout=5.0)
    assert worker_errors == []
    assert worker_status["SIGINT"].startswith("unsupported:")
    assert worker_status["SIGTERM"].startswith("unsupported:")
    worker_msg = runner_stop.render_trigger_support(worker_status)
    assert worker_msg is not None and len(worker_msg) > 0
    assert "SIGINT" in worker_msg
    assert "SIGTERM" in worker_msg
    assert "stop <run-id>" in worker_msg

    # 2. signal.signal raising OSError on main thread; must report unsupported loudly, never raise.
    orig_signal = signal.signal

    def _failing_signal(signum: int, handler: Any) -> Any:
        if signum in (signal.SIGINT, signal.SIGTERM):
            raise OSError("unsupported")
        return orig_signal(signum, handler)

    with monkeypatch.context() as scoped_patch:
        scoped_patch.setattr(signal, "signal", _failing_signal)
        oserror_status = runner_stop.install_stop_signal_handlers(tmp_path)
    assert oserror_status["SIGINT"].startswith("unsupported:")
    assert oserror_status["SIGTERM"].startswith("unsupported:")
    oserror_msg = runner_stop.render_trigger_support(oserror_status)
    assert oserror_msg is not None and len(oserror_msg) > 0
    assert "SIGINT" in oserror_msg
    assert "SIGTERM" in oserror_msg
    assert "stop <run-id>" in oserror_msg

    # 3. All triggers installed -> render_trigger_support returns None.
    assert (
        runner_stop.render_trigger_support(
            {"SIGINT": "installed", "SIGTERM": "installed"}
        )
        is None
    )


if __name__ == "__main__":
    unittest.main()

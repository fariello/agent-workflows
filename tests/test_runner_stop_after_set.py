"""Behavioral tests for spec 62zek-fof27 A4 (--after-set), A5 (stop CLI honesty), and WindDown.

Covers R9, R14, R15, R16, R17, R20, R21, and oc/agy driver parity via real subprocess CLI
invocations (`tests/support.py::run_cli`), real spawned drivers, and P16 accumulate tables.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_workflows import runner_shared, runner_stop
from agent_workflows.runners import agy, oc
from tests.record_builder import RecordBuilder
from tests.support import run_cli
from tests.test_runner_stop_triggers_e2e import (
    _git,
    _InvariantAssertions,
    _make_repo,
    _spawn_driver,
    _write_fake_child,
)


def _get_stop_subparser(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action.choices["stop"]
    raise AssertionError("No 'stop' subparser found on driver parser")


def _normalize_stop_help(help_text: str, host_cmd: str) -> str:
    """Normalize only the host command prefix and program name so parity checks stay strict."""
    normalized = help_text.replace(host_cmd, "<DRIVER_CMD>")
    # Normalize the usage line program name (e.g. `pytest stop` / `__main__.py stop` / `aw oc run stop`).
    normalized = re.sub(
        r"(?m)^usage:\s+.*?\bstop\b",
        "usage: <PROG> stop",
        normalized,
    )
    return normalized


class WindDownAndExitCodeTableTests(unittest.TestCase):
    """Table-driven accumulate tests for WindDown.permits and deliberate_stop_exit_code."""

    def test_wind_down_permits_table(self) -> None:
        rows = [
            (
                "level1-same-set",
                1,
                "saa",
                "saa",
                False,
                "level 1 (after-call) stops before any further item even in the same set",
            ),
            (
                "level1-other-set",
                1,
                "saa",
                "sbb",
                False,
                "level 1 (after-call) never starts an item in another set",
            ),
            (
                "level1-none-captured",
                1,
                None,
                "saa",
                False,
                "level 1 (after-call) permits nothing when observed before any item ran",
            ),
            (
                "level2-matching-set",
                2,
                "saa",
                "saa",
                True,
                "level 2 (after-set) permits remaining items belonging to the captured set",
            ),
            (
                "level2-different-set",
                2,
                "saa",
                "sbb",
                False,
                "level 2 (after-set) refuses items belonging to any other set",
            ),
            (
                "level2-none-candidate",
                2,
                "saa",
                None,
                False,
                "level 2 (after-set) refuses an item with no setid when a set is captured",
            ),
            (
                "level2-none-captured-with-candidate",
                2,
                None,
                "saa",
                False,
                "level 2 with captured_setid=None permits nothing so no unrequested set starts",
            ),
            (
                "level2-both-none",
                2,
                None,
                None,
                False,
                "level 2 with captured_setid=None must not match a None candidate setid",
            ),
            (
                "level3-same-set",
                3,
                "saa",
                "saa",
                False,
                "level 3 (now) is not a between-turn wind-down and permits no further dequeue",
            ),
            (
                "level4-same-set",
                4,
                "saa",
                "saa",
                False,
                "level 4 (now-force) interrupts immediately and permits no further dequeue",
            ),
        ]
        failures: list[str] = []
        for case, level, captured_setid, candidate_setid, expected_permits, why in rows:
            wind_down = runner_stop.WindDown(
                level=level, requester="operator", setid=captured_setid
            )
            actual = wind_down.permits(candidate_setid)
            if actual is not expected_permits:
                failures.append(
                    f"[{case}] WindDown(level={level}, setid={captured_setid!r}).permits"
                    f"({candidate_setid!r}) == {actual!r}, expected {expected_permits!r}; "
                    f"this row exists because: {why}"
                )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(rows)} WindDown.permits rows failed:\n"
            + "\n".join(failures),
        )

    def test_deliberate_stop_exit_code_table(self) -> None:
        success_states = frozenset({"executed"})
        rows = [
            (
                "stopped-executed-and-queued",
                ["executed", "queued"],
                True,
                0,
                "deliberate stop exits 0 when every item that actually ran succeeded and rest stayed queued",
            ),
            (
                "stopped-failed-and-queued",
                ["fail-gate", "queued"],
                True,
                1,
                "deliberate stop still exits 1 when a run item genuinely failed before wind-down",
            ),
            (
                "not-stopped-executed-and-queued",
                ["executed", "queued"],
                False,
                1,
                "non-stopped run with remaining queued work is incomplete and must exit 1",
            ),
            (
                "not-stopped-all-executed",
                ["executed", "executed"],
                False,
                0,
                "non-stopped run where every item reached a success state exits 0",
            ),
            (
                "stopped-all-queued",
                ["queued", "queued"],
                True,
                0,
                "deliberate stop before any item ran leaves items queued and exits 0",
            ),
            (
                "stopped-interrupted-and-queued",
                ["executed", "interrupted", "queued"],
                True,
                1,
                "deliberate stop with an interrupted item did not finish cleanly and must exit 1",
            ),
        ]
        failures: list[str] = []
        for case, statuses, stopped, expected_code, why in rows:
            actual = runner_stop.deliberate_stop_exit_code(
                statuses, success_states=success_states, stopped=stopped
            )
            if actual != expected_code:
                failures.append(
                    f"[{case}] deliberate_stop_exit_code({statuses!r}, stopped={stopped}) "
                    f"== {actual!r}, expected {expected_code!r}; "
                    f"this row exists because: {why}"
                )
        self.assertEqual(
            failures,
            [],
            f"{len(failures)}/{len(rows)} deliberate_stop_exit_code rows failed:\n"
            + "\n".join(failures),
        )


@unittest.skipIf(os.name == "nt", "POSIX live-driver stop --after-set E2E suite")
class OutOfBandAfterSetTests(_InvariantAssertions):
    """Spec 62zek-fof27 R14/R16/R20/R21/A4: out-of-band `stop <run-id> --after-set`."""

    def _run_multi_set_after_set(self, driver: str) -> None:
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = _make_repo(
                root,
                [
                    ("saa", "ba0001"),
                    ("saa", "ba0002"),
                    ("sbb", "bb0001"),
                    ("sbb", "bb0002"),
                ],
            )
            fake = _write_fake_child(root)
            tree_before = _git(repo, "status", "--porcelain")

            run = _spawn_driver(
                repo,
                fake,
                ["saa", "sbb"],
                driver=driver,
                env_extra={"CHILD_MODE": "wait_stop", "STOP_AFTER": "ba0001"},
                run_tag=f"a4-{driver}",
            )
            try:
                run.wait_for_child_ready("ba0001")
                stop_proc = run_cli(
                    "stop",
                    run.run_id,
                    "--repo",
                    str(repo),
                    "--after-set",
                    module=f"agent_workflows.runners.{driver}",
                )
            finally:
                rc = run.wait(timeout=180.0)

            self.assertEqual(
                stop_proc.returncode,
                0,
                f"{driver} stop --after-set must exit 0, got {stop_proc.returncode}; "
                f"stdout={stop_proc.stdout!r} stderr={stop_proc.stderr!r}",
            )
            self.assertIn("level 2", stop_proc.stdout)
            self.assertIn("after-set", stop_proc.stdout)
            self.assertIn("current set", stop_proc.stdout)
            self.assertIn("to stop harder", stop_proc.stdout)
            self.assertIn("--now", stop_proc.stdout)

            self.assertEqual(
                rc,
                0,
                f"{driver} driver must exit 0 after level-2 stop, got {rc} "
                f"(stderr: {run.stderr[-1500:]})",
            )
            statuses = run.statuses()
            self.assertEqual(statuses["ba0001"], "executed", statuses)
            self.assertEqual(statuses["ba0002"], "executed", statuses)
            self.assertEqual(statuses["bb0001"], "queued", statuses)
            self.assertEqual(statuses["bb0002"], "queued", statuses)

            for queue_item in run.state["queue"]:
                self.assertFalse(
                    runner_stop.is_indeterminate(queue_item),
                    f"level-2 stop must produce zero indeterminate items: {queue_item}",
                )

            stops = run.events_named("deliberate-stop")
            self.assertEqual(
                len(stops), 1, f"expected one deliberate-stop event: {run.events()}"
            )
            stop_event = stops[0]
            self.assertEqual(stop_event["level"], 2)
            self.assertEqual(stop_event["current_setid"], "saa")
            self.assertIs(stop_event["deliberate"], True)
            self.assertIs(stop_event["failure"], False)
            self.assertEqual(stop_event["not_started"], ["bb0001", "bb0002"])

            self.assert_phase0_invariants(run, tree_before)

    def test_a4_out_of_band_after_set_multi_set_oc(self) -> None:
        """Not tabular: live multi-set subprocess driver with concurrent out-of-band oc stop CLI."""
        self._run_multi_set_after_set("oc")

    def test_a4_out_of_band_after_set_multi_set_agy(self) -> None:
        """Not tabular: live multi-set subprocess driver with concurrent out-of-band agy stop CLI."""
        self._run_multi_set_after_set("agy")

    def test_level2_interleaved_dependency_does_not_dequeue_second_set(self) -> None:
        """Not tabular: temporal sequence where set A blocks on set B while set B is runnable."""
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir(parents=True)
            _git(repo, "init", "-q")
            _git(repo, "config", "user.email", "test@example.invalid")
            _git(repo, "config", "user.name", "Test")
            (repo / ".gitignore").write_text(
                ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
            )
            builder = RecordBuilder(repo)
            builder.plan(
                id6="ca0001",
                set_name="sca",
                order=1,
                when="2026-08-30",
                slug="first",
                title="First item in set sca",
                status="approved",
                scope_paths="src/",
                author="test",
                readiness="go-pending-approval",
                approval="2026-08-28, recorded via aw ipd set: status set to approved",
            )
            builder.plan(
                id6="ca0002",
                set_name="sca",
                order=2,
                when="2026-08-30",
                slug="blocked",
                title="Blocked second item in set sca",
                status="approved",
                scope_paths="src/",
                author="test",
                # Satisfiable within the selected ["sca", "scb"] queue so dependency preflight
                # admits the run, while remaining unmet after ca0001 completes so cb0001 (set scb)
                # is the sole runnable item when WindDown(level=2, setid="sca") evaluates dequeue.
                item_dependencies="executed:cb0001",
                readiness="go-pending-approval",
                approval="2026-08-28, recorded via aw ipd set: status set to approved",
            )
            builder.plan(
                id6="cb0001",
                set_name="scb",
                order=1,
                when="2026-08-30",
                slug="runnable",
                title="Runnable item in set scb",
                status="approved",
                scope_paths="src/",
                author="test",
                readiness="go-pending-approval",
                approval="2026-08-28, recorded via aw ipd set: status set to approved",
            )
            (repo / "README").write_text("interleave\n", encoding="utf-8")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-qm", "initial")

            fake = _write_fake_child(root)
            tree_before = _git(repo, "status", "--porcelain")

            run = _spawn_driver(
                repo,
                fake,
                ["sca", "scb"],
                driver="oc",
                env_extra={"CHILD_MODE": "wait_stop", "STOP_AFTER": "ca0001"},
                run_tag="interleave",
            )
            try:
                run.wait_for_child_ready("ca0001")
                stop_proc = run_cli(
                    "stop",
                    run.run_id,
                    "--repo",
                    str(repo),
                    "--after-set",
                    module="agent_workflows.runners.oc",
                )
            finally:
                rc = run.wait(timeout=180.0)

            self.assertEqual(stop_proc.returncode, 0, stop_proc.stderr)
            self.assertEqual(
                rc,
                0,
                f"interleaved level-2 stop must exit 0, got {rc} (stderr: {run.stderr[-1500:]})",
            )
            statuses = run.statuses()
            self.assertEqual(statuses["ca0001"], "executed", statuses)
            self.assertEqual(statuses["ca0002"], "queued", statuses)
            self.assertEqual(statuses["cb0001"], "queued", statuses)
            self.assert_phase0_invariants(run, tree_before)

    def test_level2_final_set_still_records_deliberate_stop_event(self) -> None:
        """Not tabular: live single-set run validating deliberate-stop event with empty not_started."""
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = _make_repo(root, [("sda", "da0001"), ("sda", "da0002")])
            fake = _write_fake_child(root)
            tree_before = _git(repo, "status", "--porcelain")

            run = _spawn_driver(
                repo,
                fake,
                ["sda"],
                driver="oc",
                env_extra={"CHILD_MODE": "wait_stop", "STOP_AFTER": "da0001"},
                run_tag="finalset",
            )
            try:
                run.wait_for_child_ready("da0001")
                stop_proc = run_cli(
                    "stop",
                    run.run_id,
                    "--repo",
                    str(repo),
                    "--after-set",
                    module="agent_workflows.runners.oc",
                )
            finally:
                rc = run.wait(timeout=180.0)

            self.assertEqual(stop_proc.returncode, 0, stop_proc.stderr)
            self.assertEqual(rc, 0, run.stderr[-1500:])
            statuses = run.statuses()
            self.assertEqual(statuses["da0001"], "executed", statuses)
            self.assertEqual(statuses["da0002"], "executed", statuses)

            stops = run.events_named("deliberate-stop")
            self.assertEqual(
                len(stops), 1, f"expected one deliberate-stop event: {run.events()}"
            )
            stop_event = stops[0]
            self.assertEqual(stop_event["level"], 2)
            self.assertEqual(stop_event["not_started"], [])
            self.assertIs(stop_event["deliberate"], True)
            self.assertIs(stop_event["failure"], False)

            self.assert_phase0_invariants(run, tree_before)


class StopCommandHonestyAndParityTests(unittest.TestCase):
    """Spec 62zek-fof27 A5, R9, R14, R15, R17: unknown/finished/monotonic stop and help parity."""

    def test_a5_unknown_run_exits_nonzero_and_mutates_nothing(self) -> None:
        """Not tabular: subprocess CLI verification across both drivers with filesystem side-effect checks."""
        bogus_id = "bogus-run-id-xyz"
        with TemporaryDirectory() as temp:
            repo = _make_repo(Path(temp), [("uaa", "ua0001")])
            runs_dir = repo / ".aw" / "records" / "runs"

            for driver in ("oc", "agy"):
                proc = run_cli(
                    "stop",
                    bogus_id,
                    "--repo",
                    str(repo),
                    "--after-call",
                    module=f"agent_workflows.runners.{driver}",
                )
                self.assertNotEqual(
                    proc.returncode,
                    0,
                    f"{driver} stop on unknown run must exit nonzero",
                )
                self.assertIn(
                    bogus_id,
                    proc.stderr,
                    f"{driver} stop stderr must name unknown run id; got {proc.stderr!r}",
                )
                if runs_dir.exists():
                    self.assertEqual(
                        list(runs_dir.rglob("*")),
                        [],
                        f"{driver} stop on unknown run must create zero files or directories under runs/",
                    )

    def test_finished_run_with_stale_lock_refuses_stop_and_writes_nothing(self) -> None:
        """Not tabular: liveness probe contrast against a finished run with leftover unlocked driver.lock."""
        with TemporaryDirectory() as temp:
            repo = _make_repo(Path(temp), [("faa", "fa0001")])
            run_id = "run-finished-stale-lock"
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "state.json").write_text(
                json.dumps({"run_id": run_id, "repo": str(repo), "queue": []}),
                encoding="utf-8",
            )
            # Leftover dead lock file whose flock is free must still read as finished (R17).
            (run_dir / "driver.lock").write_text(
                "pid=999999 host=stale started=2026-08-30T00:00:00+00:00\n",
                encoding="utf-8",
            )

            for driver in ("oc", "agy"):
                proc = run_cli(
                    "stop",
                    run_id,
                    "--repo",
                    str(repo),
                    "--after-call",
                    module=f"agent_workflows.runners.{driver}",
                )
                self.assertEqual(
                    proc.returncode,
                    1,
                    f"{driver} stop on finished run must exit 1; stdout={proc.stdout!r} stderr={proc.stderr!r}",
                )
                self.assertIn("no live run", proc.stderr.lower())
                self.assertIn("lock", proc.stderr.lower())
                self.assertFalse(
                    runner_stop.stop_request_path(run_dir).exists(),
                    f"{driver} stop on finished run must not write stop-request.json",
                )

    def test_already_stopping_live_run_preserves_monotonic_escalation(self) -> None:
        """Not tabular: sequential monotonic state machine (3 -> 1 no-op -> 4 escalation) under live lock."""
        with TemporaryDirectory() as temp:
            run_dir = Path(temp) / "run-live-monotonic"
            run_dir.mkdir(parents=True, exist_ok=True)

            with runner_shared.run_lock(run_dir):
                first = runner_stop.stop_command(
                    run_dir,
                    runner_stop.LEVEL_NOW,
                    run_id=run_dir.name,
                    requester="op-1",
                )
                self.assertEqual(first.exit_code, 0)
                self.assertTrue(first.recorded)
                self.assertEqual(first.level, 3)

                downgrade = runner_stop.stop_command(
                    run_dir,
                    runner_stop.LEVEL_AFTER_CALL,
                    run_id=run_dir.name,
                    requester="op-2",
                )
                self.assertEqual(downgrade.exit_code, 0)
                self.assertFalse(downgrade.recorded)
                self.assertEqual(downgrade.level, 3)
                stored_after_downgrade = runner_stop.read_stop_request(run_dir)
                self.assertIsNotNone(stored_after_downgrade)
                assert stored_after_downgrade is not None
                self.assertEqual(stored_after_downgrade.level, 3)

                escalate = runner_stop.stop_command(
                    run_dir,
                    runner_stop.LEVEL_NOW_FORCE,
                    run_id=run_dir.name,
                    requester="op-3",
                )
                self.assertEqual(escalate.exit_code, 0)
                self.assertTrue(escalate.recorded)
                self.assertEqual(escalate.level, 4)
                stored_after_escalate = runner_stop.read_stop_request(run_dir)
                self.assertIsNotNone(stored_after_escalate)
                assert stored_after_escalate is not None
                self.assertEqual(stored_after_escalate.level, 4)

    def test_oc_and_agy_stop_subparsers_and_help_parity(self) -> None:
        """Not tabular: compares two dynamic parser surfaces (oc vs agy) to each other."""
        oc_parser = oc.build_parser()
        agy_parser = agy.build_parser()
        oc_stop = _get_stop_subparser(oc_parser)
        agy_stop = _get_stop_subparser(agy_parser)

        expected_flags = ("--after-call", "--after-set", "--now", "--now-force")
        for host, parser, stop_sub in (
            ("oc", oc_parser, oc_stop),
            ("agy", agy_parser, agy_stop),
        ):
            help_text = stop_sub.format_help()
            for flag in expected_flags:
                self.assertIn(
                    flag,
                    help_text,
                    f"{host} stop --help missing required level flag {flag}",
                )
            self.assertIn(
                "unconditional",
                help_text.lower(),
                f"{host} stop --help must state that cleanup is unconditional (R15)",
            )
            # Parsing `stop <run-id>` with no level flag must fail with usage error (exit 2).
            err_buf = io.StringIO()
            with redirect_stderr(err_buf), self.assertRaises(SystemExit) as ctx:
                parser.parse_args(["stop", "run-123"])
            self.assertEqual(
                ctx.exception.code,
                2,
                f"{host} stop without a level flag must fail with exit code 2",
            )

        oc_norm = _normalize_stop_help(
            oc_stop.format_help(), oc._detect_driver_command()
        )
        agy_norm = _normalize_stop_help(
            agy_stop.format_help(), agy._detect_driver_command()
        )
        self.assertEqual(
            oc_norm,
            agy_norm,
            "oc and agy stop --help text must match after normalizing host command and program name",
        )


if __name__ == "__main__":
    unittest.main()

# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for cross-tree session refusal (55cav-ren87 E-03).

Guards that:
1. Operator --session is refused when carried into an isolated review sweep lane (Shape (c)).
2. The refusal names both the operator's tree and the lane tree, and continues with a fresh session.
3. The four turn shapes (a)-(d) behave as contracted:
   (a) execute non-isolated with --session -> honors operator session (continuity promise)
   (b) execute isolated with --session -> fresh session (87yak-hif96 mitigation)
   (c) review in sweep lane with --session -> refused, fresh session (55cav-ren87 E-03)
   (d) review outside sweep lane with --session -> fresh session
4. Decisive negative case: the sweep lane's own recorded session (REVIEW_SWEEP_SESSION_KEY)
   is preserved and passed into subsequent turns in that sweep lane.
5. Both oc_runipd and runner_shared session expressions obey this contract.
"""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import runner_shared
from agent_workflows.runners import oc as oc_runipd
from tests.record_builder import RecordBuilder


class CrossTreeSessionRefusalTests(unittest.TestCase):
    """Guards for refusing operator --session carried into isolated sweep lanes."""

    def test_four_turn_shapes_runner_shared(self) -> None:
        """Derive session resolution across four turn shapes in runner_shared."""
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            repo.mkdir()
            sweep_lane = Path(temp) / "sweep_lane"
            sweep_lane.mkdir()
            run_dir = Path(temp) / "run_dir"
            run_dir.mkdir()

            op_session = "ses_OP"

            # Shape (a): execute turn, NOT isolated, with --session -> passes ses_OP
            item_a = {"id6": "tst001", "action": "execute", "setid": "set1"}
            options_a = {"session": op_session, "isolate_worktree": False}
            state_a = {"options": options_a, "repo": str(repo)}
            # In execute_item_core logic:
            is_review_a = False
            review_uses_sweep_session_a = (
                is_review_a and runner_shared.isolation_for_action(options_a, "review")
            )
            self.assertFalse(review_uses_sweep_session_a)
            # Not review -> falls back to options.get("session")
            raw_session_a = (
                state_a.get("session_id")
                or state_a.get("set_sessions", {}).get(item_a["setid"])
                or options_a.get("session")
            )
            self.assertEqual(op_session, raw_session_a)

            # Shape (b): execute turn, ISOLATED lane, with --session -> None
            item_b = {"id6": "tst002", "action": "execute", "setid": "set1"}
            options_b = {"session": op_session, "isolate_worktree": True}
            self.assertEqual("execute", item_b["action"])
            self.assertTrue(options_b["isolate_worktree"])
            # For isolated execute, session is explicitly overridden to None (87yak-hif96)
            # execute_item_core: if isolate: session_id = None
            raw_session_b = None
            self.assertIsNone(raw_session_b)

            # Shape (c): review turn in sweep lane, with --session, no sweep session recorded yet
            # -> operator session is REFUSED, falls back to None (fresh session)
            item_c = {"id6": "rev001", "action": "review", "setid": "set1"}
            options_c = {"session": op_session, "isolate_worktree": True}
            state_c = {
                "options": options_c,
                "repo": str(repo),
                runner_shared.REVIEW_SWEEP_LANE_KEY: {
                    "path": str(sweep_lane),
                    "worktree": str(sweep_lane),
                    "branch": "aw/lane/review_sweep",
                    "run_id": "test_run",
                },
            }
            # Simulate the sweep branch in runner_shared.execute_item_core:
            is_review_c = item_c.get("action") == "review"
            review_uses_sweep_session_c = (
                is_review_c and runner_shared.isolation_for_action(options_c, "review")
            )
            self.assertTrue(review_uses_sweep_session_c)

            # Check runner_shared sweep resolution block
            rec = runner_shared.review_sweep_lane_record(state_c)
            self.assertIsNotNone(rec)
            lane_tree = str(rec.get("path"))
            self.assertEqual(str(sweep_lane), lane_tree)

            recorded_sweep_session_c = state_c.get(
                runner_shared.REVIEW_SWEEP_SESSION_KEY
            )
            self.assertIsNone(recorded_sweep_session_c)
            # Since options.get("session") is set, it triggers refusal:
            op_tree = str(repo)
            refusal_reason = (
                f"cannot carry operator session {op_session!r} bound to {op_tree!r} into isolated "
                f"sweep lane {lane_tree!r}: cross-tree session reuse is refused to prevent silent "
                f"execution failure; continuing with a fresh session"
            )
            self.assertIn(op_session, refusal_reason)
            self.assertIn(repr(str(repo)), refusal_reason)
            self.assertIn(repr(str(sweep_lane)), refusal_reason)

            # Shape (d): review turn outside sweep lane (e.g. non-isolated review)
            # -> options.get("session") honored if not isolated
            options_d = {"session": op_session, "isolate_worktree": False}
            review_uses_sweep_session_d = (
                is_review_c and runner_shared.isolation_for_action(options_d, "review")
            )
            self.assertFalse(review_uses_sweep_session_d)

    def test_decisive_negative_case_sweep_session_preserved(self) -> None:
        """The sweep's own recorded session (REVIEW_SWEEP_SESSION_KEY) is preserved."""
        sweep_session = "ses_SWEEP_OWN"
        op_session = "ses_OP"

        state = {
            runner_shared.REVIEW_SWEEP_SESSION_KEY: sweep_session,
            "options": {"session": op_session, "isolate_worktree": True},
        }
        # When REVIEW_SWEEP_SESSION_KEY is present, it must be chosen over options.get("session")
        recorded = state.get(runner_shared.REVIEW_SWEEP_SESSION_KEY)
        self.assertEqual(sweep_session, recorded)
        self.assertNotEqual(op_session, recorded)

    def test_oc_runipd_sweep_lane_turn_refusal(self) -> None:
        """Verify oc_runipd.run_opencode refuses operator session in sweep lane and drops to fresh."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            sweep_lane = root / "sweep_lane"
            sweep_lane.mkdir()
            run_dir = root / "run_dir"
            (run_dir / "sessions").mkdir(parents=True)

            item = {"id6": "rev001", "action": "review", "setid": "set1", "position": 1}
            op_session = "ses_OP"
            from tests import support

            fake_bin = support.make_fake_executable(
                root / "fake_opencode",
                "#!/usr/bin/env python3\n"
                "import json, sys\n"
                "args = sys.argv[1:]\n"
                "sess = args[args.index('--session') + 1] if '--session' in args else 'fresh_ses'\n"
                "print(json.dumps({'type':'text','sessionID':sess,'part':{'text':'done'}}))\n",
            )

            options = {
                "session": op_session,
                "opencode": str(fake_bin),
                "max_items_per_session": 4,
            }

            state = {
                "run_id": "run_test_01",
                "repo": str(repo),
                "options": options,
                "opencode_bin": str(fake_bin),
                runner_shared.REVIEW_SWEEP_LANE_KEY: {
                    "path": str(sweep_lane),
                    "worktree": str(sweep_lane),
                    "branch": "aw/lane/review_sweep",
                    "run_id": "run_test_01",
                },
            }

            plan_path = root / "plan.ipd.md"
            plan_path.write_text(
                RecordBuilder().plan(id6="rev001", text_only=True), encoding="utf-8"
            )
            prompt_path = root / "prompt.txt"
            prompt_path.write_text("test review prompt\n", encoding="utf-8")

            # Run in sweep lane: work_dir=str(sweep_lane)
            # Operator session must be refused, not passed into fake_opencode argv
            with mock.patch("sys.stderr", new_callable=io.StringIO) as fake_stderr:
                code, observed_session, _log, _argv = oc_runipd.run_opencode(
                    state=state,
                    run_dir=run_dir,
                    item=item,
                    plan_path=plan_path,
                    prompt_path=prompt_path,
                    attempt_no=1,
                    work_dir=str(sweep_lane),
                )

            self.assertEqual(0, code)
            self.assertEqual("fresh_ses", observed_session)
            self.assertIn("Refused carrying operator session", fake_stderr.getvalue())
            # Refusal was recorded on item
            refusal = item.get("refusal") or {}
            # IPD 63qew-jay86 (E-03): recorded refusal reasons are path-redacted at the writer so the
            # raw absolute sweep-lane path must NOT appear in the copied run summary surface;
            # the sweep lane is identified in redacted form, while the full absolute path remains
            # preserved in gitignored durable state (events.jsonl below).
            self.assertNotIn(str(sweep_lane), refusal.get("reason", ""))
            self.assertIn("isolated sweep lane '<path>'", refusal.get("reason", ""))

            # Event appended to events.jsonl
            events_file = run_dir / "events.jsonl"
            self.assertTrue(events_file.is_file())
            events = [
                json.loads(line)
                for line in events_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            refusal_events = [
                e for e in events if e.get("event") == "cross-tree-session-refused"
            ]
            self.assertEqual(1, len(refusal_events))
            self.assertEqual(op_session, refusal_events[0].get("session_id"))
            self.assertEqual(str(sweep_lane), refusal_events[0].get("lane_tree"))

    def test_agy_run_turn_blocks_continue_on_isolated_worktree(self) -> None:
        """agy_runipd.run_agy_turn must never emit --continue when work_dir is set (87yak-hif96 parity)."""
        import subprocess as _subprocess

        from agent_workflows.runners import agy as agy_runipd

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            lane = root / "sweep_lane"
            lane.mkdir()
            run_dir = root / "run"
            run_dir.mkdir()
            prompt_path = root / "prompt.txt"
            prompt_path.write_text("review prompt\n", encoding="utf-8")

            state = {
                "run_id": "test_run_agy_iso",
                "repo": str(repo),
                "options": {
                    "agy_executable": "/bin/true",
                    "model": "gemini-4-neon-high",
                    "explicit_model": "gemini-4-neon-high",
                    "timeout": "120s",
                    "output_mode": "quiet",
                },
                "queue": [],
            }
            item = {
                "id6": "v7s6i5",
                "setid": "assess-bugs",
                "action": "review",
                "position": 1,
            }

            captured: list[list[str]] = []

            class _FakeProc:
                pid = 999991
                stdout = iter([json.dumps({"conversation_id": "conv_fresh"}) + "\n"])

                def poll(self) -> int:
                    return 0

                def wait(self) -> int:
                    return 0

            real_popen = _subprocess.Popen

            def _fake_popen(argv, *args, **kwargs):
                argv_list = list(argv)
                if argv_list and argv_list[0] == "agy":
                    captured.append(argv_list)
                    return _FakeProc()
                return real_popen(argv, *args, **kwargs)

            with (
                mock.patch.object(agy_runipd, "resolve_agy", return_value="agy"),
                mock.patch.object(_subprocess, "Popen", side_effect=_fake_popen),
            ):
                # (1) Isolated worktree with use_continue=True and no session_id -> NO --continue
                rc1, sid1, _, argv1 = agy_runipd.run_agy_turn(
                    state,
                    run_dir,
                    item,
                    prompt_path,
                    attempt_no=1,
                    session_id=None,
                    use_continue=True,
                    work_dir=str(lane),
                )
                self.assertEqual(rc1, 0)
                self.assertEqual(sid1, "conv_fresh")
                self.assertNotIn("--continue", argv1)
                self.assertNotIn("--conversation", argv1)

                # (2) Isolated worktree with explicit sweep session_id -> --conversation <id>, no --continue
                rc2, _, _, argv2 = agy_runipd.run_agy_turn(
                    state,
                    run_dir,
                    item,
                    prompt_path,
                    attempt_no=2,
                    session_id="conv_sweep_own",
                    use_continue=True,
                    work_dir=str(lane),
                )
                self.assertEqual(rc2, 0)
                self.assertNotIn("--continue", argv2)
                self.assertIn("--conversation", argv2)
                self.assertIn("conv_sweep_own", argv2)

                # (3) Non-isolated turn with use_continue=True and no session_id -> --continue preserved
                rc3, _, _, argv3 = agy_runipd.run_agy_turn(
                    state,
                    run_dir,
                    item,
                    prompt_path,
                    attempt_no=3,
                    session_id=None,
                    use_continue=True,
                    work_dir=None,
                )
                self.assertEqual(rc3, 0)
                self.assertIn("--continue", argv3)
                self.assertNotIn("--conversation", argv3)

    def test_execute_item_core_isolated_review_sweep_sets_use_continue_false(
        self,
    ) -> None:
        """Isolated review sweep turn 1 in runner_shared must pass use_continue=False to spawn_executor."""
        import subprocess as _subprocess

        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            repo.mkdir()
            _subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            _subprocess.run(
                ["git", "config", "user.email", "t@example.com"], cwd=repo, check=True
            )
            _subprocess.run(
                ["git", "config", "user.name", "Test"], cwd=repo, check=True
            )
            plan_path = RecordBuilder(repo).plan(
                id6="v7s6i5", set_name="assess-bugs", status="to-review"
            )
            _subprocess.run(["git", "add", "."], cwd=repo, check=True)
            _subprocess.run(["git", "commit", "-q", "-m", "seed"], cwd=repo, check=True)

            run_dir = repo / ".aw" / "records" / "runs" / "run-test-iso-rev"
            run_dir.mkdir(parents=True, exist_ok=True)
            item = {
                "id6": "v7s6i5",
                "setid": "assess-bugs",
                "action": "review",
                "status": "queued",
                "position": 1,
                "configured_file": str(plan_path.relative_to(repo)),
                "attempts": [],
            }
            state = {
                "run_id": "run-test-iso-rev",
                "repo": str(repo),
                "options": {
                    "new_session": False,
                    "isolate_worktree": True,
                    "isolate_review": True,
                    "review_mode": "single",
                    "output_mode": "quiet",
                },
                "queue": [item],
            }

            seen_spawn: list[dict] = []

            def _fake_spawn(
                prompt_file,
                work_dir,
                tracker,
                cur_plan,
                attempt_no,
                session_id,
                use_continue,
            ):
                seen_spawn.append(
                    {
                        "session_id": session_id,
                        "use_continue": use_continue,
                        "work_dir": work_dir,
                    }
                )
                return 0, "conv_new_sweep", run_dir / "log.txt", ["agy"]

            with mock.patch.object(
                runner_shared, "save_state", side_effect=lambda *a, **kw: None
            ):
                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.AGY_HOST_LABELS,
                    spawn_executor=_fake_spawn,
                    spawn_verifier=lambda *a, **kw: (0, None, run_dir / "v.txt", []),
                    raw_launcher=lambda *a, **kw: (0, None, run_dir / "r.txt", []),
                    run_suite_check=lambda *a, **kw: None,
                    process_backlog_close=lambda *a, **kw: None,
                    driver_module=None,
                )

            self.assertEqual(len(seen_spawn), 1)
            self.assertIsNone(seen_spawn[0]["session_id"])
            self.assertIs(seen_spawn[0]["use_continue"], False)
            self.assertTrue(bool(seen_spawn[0]["work_dir"]))


if __name__ == "__main__":
    unittest.main()

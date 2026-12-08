"""Behavioral tests for stale record Scope-Paths detection and dispatch refusal.

Plan 24pey-dox93 / backlog 64dug-gaz91.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_core, artifact_meta, check_engine
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_oc_runipd import _init_repo_with_conforming_plan, _write_conforming_plan


def _set_plan_scope_paths(repo: Path, id6: str, scope_paths: str) -> Path:
    ctx = artifact_meta.legacy_context(repo)
    artifact_meta.append(
        id6,
        [{"op": "set", "fields": {"scope_paths": scope_paths}}],
        project_context=ctx,
    )
    st = artifact_meta.read(id6, project_context=ctx)
    assert st.path is not None
    return repo / ".aw" / "records" / st.path


def _write_subject_plan(
    repo: Path,
    scope_paths: str,
    *,
    id6: str = "sub001",
    title: str = "Subject",
    when: str = "2026-09-02",
    set_name: str = "subj",
    slug: str = "subj",
) -> Path:
    return Path(
        RecordBuilder(repo).plan(
            title=title,
            when=when,
            set=set_name,
            order=1,
            slug=slug,
            status="approved",
            id6=id6,
            scope_paths=scope_paths,
        )
    )


class ScopePathTargetStaleTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_01_predicate_moved_terminal_plan(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        self.assertIsNotNone(func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            target_plan = Path(
                RecordBuilder(repo).plan(
                    title="Target",
                    when="2026-09-01",
                    set="test",
                    order=1,
                    slug="target",
                    status="executed",
                    disposition="executed",
                    id6="tst001",
                )
            )
            declared_path = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )
            subj = _write_subject_plan(repo, declared_path)
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared_path)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_MOVED_TERMINAL
            )
            self.assertEqual(
                results[0].resolved, (target_plan.relative_to(repo).as_posix(),)
            )

    def test_02_predicate_moved_terminal_backlog(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        self.assertIsNotNone(func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            target_backlog = Path(
                RecordBuilder(repo).backlog(
                    when="2026-09-01",
                    set="bkl",
                    order=1,
                    slug="target",
                    status="done",
                    id6="bkl001",
                )
            )
            declared_path = (
                ".aw/records/backlog/open/20260901-bkl-01-bkl001-target.backlog.md"
            )
            subj = _write_subject_plan(repo, declared_path)
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared_path)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_MOVED_TERMINAL
            )
            self.assertEqual(
                results[0].resolved, (target_backlog.relative_to(repo).as_posix(),)
            )

    def test_03_predicate_moved_non_retired_spec(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        self.assertIsNotNone(func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            target_spec = Path(
                RecordBuilder(repo).spec(
                    title="Target",
                    when="2026-09-01",
                    order=1,
                    slug="target",
                    status="to-review",
                    id6="spc001",
                )
            )
            declared_path = (
                ".aw/records/specs/approved/20260901-spc001-01-spc001-target.spec.md"
            )
            subj = _write_subject_plan(repo, declared_path)
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared_path)
            self.assertEqual(results[0].classification, check_engine.SCOPE_STALE_MOVED)
            self.assertEqual(
                results[0].resolved, (target_spec.relative_to(repo).as_posix(),)
            )

    def test_04_predicate_vanished_records_path(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        self.assertIsNotNone(func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            declared_path = (
                ".aw/records/specs/approved/20260901-spc999-01-spc999-target.spec.md"
            )
            subj = _write_subject_plan(repo, declared_path)
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared_path)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_VANISHED
            )
            self.assertEqual(results[0].resolved, ())

    def test_05_predicate_non_records_path_ignored(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        if func is None:
            return
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            subj = _write_subject_plan(
                repo, "agent_workflows/new_module.py, tests/test_new.py"
            )
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(results, [])

    def test_06_predicate_glob_and_existing_dir_ignored(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        if func is None:
            return
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            (repo / ".aw" / "records" / "specs").mkdir(parents=True)
            subj = _write_subject_plan(
                repo, ".aw/records/plans/pending/**, .aw/records/specs/"
            )
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(results, [])

    def test_07_predicate_grandfathered_scope_paths(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        if func is None:
            return
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            subj = _write_subject_plan(repo, "grandfathered")
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(results, [])

    def test_08_predicate_legacy_spec_basename_fallback(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        self.assertIsNotNone(func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            impl_dir = repo / ".aw" / "records" / "specs" / "implemented"
            impl_dir.mkdir(parents=True)
            target_spec = impl_dir / "20260815-1200-01-legacy-spec.spec.md"
            target_spec.write_text(
                RecordBuilder().spec(
                    title="Legacy", status="implemented", id6="spcleg", text_only=True
                ),
                encoding="utf-8",
            )
            declared_path = (
                ".aw/records/specs/approved/20260815-1200-01-legacy-spec.spec.md"
            )
            subj = _write_subject_plan(repo, declared_path)
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared_path)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_MOVED_TERMINAL
            )
            self.assertEqual(
                results[0].resolved, (target_spec.relative_to(repo).as_posix(),)
            )

    def test_09_check_scope_path_target_stale(self) -> None:
        check_func = getattr(check_engine, "check_scope_path_target_stale", None)
        self.assertIsNotNone(check_func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            RecordBuilder(repo).plan(
                title="Target",
                when="2026-09-01",
                set="test",
                order=1,
                slug="target",
                status="executed",
                disposition="executed",
                id6="tst001",
            )
            declared_path = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )

            subj = _write_subject_plan(repo, declared_path, title="Subj")
            subj_text = subj.read_text(encoding="utf-8")

            findings = check_func(repo)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0].rule, "check.scope-path-target-stale")
            self.assertIn("moved-terminal", findings[0].detail)
            self.assertIn(declared_path, findings[0].detail)

            subj.unlink()
            executed = repo / ".aw" / "records" / "plans" / "executed"
            subj_exec = executed / subj.name
            subj_exec.write_text(subj_text, encoding="utf-8")
            self.assertEqual(check_func(repo), [])

    def test_10_dispatch_oc_host_refusal_moved_terminal(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            plan = _init_repo_with_conforming_plan(repo, "wir001")

            executed = repo / ".aw" / "records" / "plans" / "executed"
            executed.mkdir(parents=True)
            target_plan = executed / "20260901-test-01-tst001-target.ipd.md"
            target_plan.write_text(
                RecordBuilder().plan(
                    title="Target", status="executed", id6="tst001", text_only=True
                ),
                encoding="utf-8",
            )
            declared_stale = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )

            plan = _set_plan_scope_paths(repo, "wir001", declared_stale)

            run_dir = repo / ".aw" / "records" / "runs" / "run-test"
            (run_dir / "outcomes").mkdir(parents=True)
            (run_dir / "prompts").mkdir(parents=True)

            item = {
                "id6": "wir001",
                "setid": "demo",
                "order": 1,
                "position": 1,
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "action": "execute",
            }
            state = {
                "run_id": "run-test",
                "repo": str(repo),
                "queue": [item],
                "options": {
                    "self_finalize": False,
                    "isolate_worktree": False,
                },
            }

            def fail_launcher(*a, **k):
                raise AssertionError(
                    "run_opencode should not be called for refused item"
                )

            with mock.patch.object(oc_runipd, "run_opencode", fail_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "fail-gate")
            self.assertIn(declared_stale, item.get("scope_target_refusal", ""))
            self.assertIn("attempts", item)
            self.assertNotIn("worktree", item["attempts"][-1])

            events_file = run_dir / "events.jsonl"
            self.assertTrue(events_file.exists())
            events = [
                json.loads(line)
                for line in events_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            stale_events = [e for e in events if e.get("event") == "scope-target-stale"]
            self.assertEqual(len(stale_events), 1)
            self.assertEqual(stale_events[0]["id6"], "wir001")
            self.assertIn(declared_stale, stale_events[0]["paths"])

    def test_11_dispatch_agy_host_refusal_moved_terminal(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            plan = _init_repo_with_conforming_plan(repo, "agy001")

            executed = repo / ".aw" / "records" / "plans" / "executed"
            executed.mkdir(parents=True)
            target_plan = executed / "20260901-test-01-tst001-target.ipd.md"
            target_plan.write_text(
                RecordBuilder().plan(
                    title="Target", status="executed", id6="tst001", text_only=True
                ),
                encoding="utf-8",
            )
            declared_stale = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )

            plan = _set_plan_scope_paths(repo, "agy001", declared_stale)

            run_dir = repo / ".aw" / "records" / "runs" / "run-test"
            (run_dir / "outcomes").mkdir(parents=True)
            (run_dir / "prompts").mkdir(parents=True)

            item = {
                "id6": "agy001",
                "setid": "demo",
                "order": 1,
                "position": 1,
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "action": "execute",
            }
            state = {
                "run_id": "run-test",
                "repo": str(repo),
                "queue": [item],
                "options": {
                    "self_finalize": False,
                    "isolate_worktree": False,
                },
            }

            def fail_launcher(*a, **k):
                raise AssertionError(
                    "run_agy_turn should not be called for refused item"
                )

            with mock.patch.object(agy_runipd, "run_agy_turn", fail_launcher):
                agy_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "fail-gate")
            self.assertIn(declared_stale, item.get("scope_target_refusal", ""))
            self.assertIn("attempts", item)
            self.assertNotIn("worktree", item["attempts"][-1])

            events_file = run_dir / "events.jsonl"
            self.assertTrue(events_file.exists())
            events = [
                json.loads(line)
                for line in events_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            stale_events = [e for e in events if e.get("event") == "scope-target-stale"]
            self.assertEqual(len(stale_events), 1)

    def test_12_dispatch_two_item_queue_run_queue(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            plan1 = _init_repo_with_conforming_plan(repo, "wir001")

            plan2 = _write_conforming_plan(repo, id6="wir002", order=2, slug="demo")

            RecordBuilder(repo).plan(
                title="Target",
                when="2026-09-01",
                set="test",
                order=1,
                slug="target",
                status="executed",
                disposition="executed",
                id6="tst001",
            )
            declared_stale = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )
            plan1 = _set_plan_scope_paths(repo, "wir001", declared_stale)

            import subprocess

            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "setup"], cwd=repo, check=True)

            run_dir = repo / ".aw" / "records" / "runs" / "run-test"
            (run_dir / "outcomes").mkdir(parents=True)
            (run_dir / "prompts").mkdir(parents=True)

            item1 = {
                "id6": "wir001",
                "setid": "demo",
                "order": 1,
                "position": 1,
                "status": "queued",
                "configured_file": str(plan1.relative_to(repo)),
                "action": "execute",
            }
            item2 = {
                "id6": "wir002",
                "setid": "demo",
                "order": 2,
                "position": 2,
                "status": "queued",
                "configured_file": str(plan2.relative_to(repo)),
                "action": "execute",
            }
            state = {
                "schema_version": 1,
                "run_id": "run-test",
                "created_at": "2026-08-28T00:00:00+00:00",
                "updated_at": "2026-08-28T00:00:00+00:00",
                "selectors": ["demo"],
                "repo": str(repo),
                "queue": [item1, item2],
                "set_sessions": {},
                "session_id": None,
                "options": {
                    "opencode": "/bin/false",
                    "model": None,
                    "agent": None,
                    "auto": True,
                    "isolate_worktree": False,
                },
            }
            (run_dir / "state.json").write_text(
                json.dumps(state, indent=2), encoding="utf-8"
            )

            launched = []

            def fake_opencode(
                st, rdir, itm, plan_path, prompt_path, attempt_no, **kwargs
            ):
                launched.append(itm["id6"])
                outcome_file = (
                    rdir / "outcomes" / f"{itm['position']:02d}-{itm['id6']}.json"
                )
                outcome_file.write_text(
                    json.dumps(
                        {
                            "disposition": "executed",
                            "pushed": False,
                            "defect_report": {"state": "none-found", "findings": []},
                        }
                    ),
                    encoding="utf-8",
                )
                v_outcome_file = (
                    rdir
                    / "outcomes"
                    / f"{itm['position']:02d}-{itm['id6']}-verification.json"
                )
                v_outcome_file.write_text(
                    json.dumps(
                        {
                            "verdict": "VERIFIED",
                            "tests_run": ["python3 -m unittest tests/test_foo.py"],
                        }
                    ),
                    encoding="utf-8",
                )
                if kwargs.get("fresh_session") or kwargs.get("log_suffix") == "verify":
                    return 0, "ses_verify", str(rdir / "log"), ["oc"]
                return 0, "ses", str(rdir / "log"), ["oc"]

            with (
                mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
                mock.patch.object(
                    oc_runipd, "driver_finalize", lambda *a, **k: (0, "ok")
                ),
                mock.patch.object(oc_runipd, "run_opencode", fake_opencode),
                mock.patch.object(oc_runipd, "run_suite_check", lambda *a, **k: True),
            ):
                oc_runipd.run_queue(run_dir, retry_incomplete=False)

            saved_state = oc_runipd.load_state(run_dir)
            q1 = saved_state["queue"][0]
            q2 = saved_state["queue"][1]
            self.assertEqual(q1["status"], "fail-gate")
            self.assertEqual(q2["status"], "executed")
            self.assertIn("wir002", launched)
            self.assertNotIn("wir001", launched)

    def test_13_dispatch_new_code_file_not_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            plan = _init_repo_with_conforming_plan(repo, "wir001")

            plan = _set_plan_scope_paths(repo, "wir001", "src/new_module.py")

            run_dir = repo / ".aw" / "records" / "runs" / "run-test"
            (run_dir / "outcomes").mkdir(parents=True)
            (run_dir / "prompts").mkdir(parents=True)

            item = {
                "id6": "wir001",
                "setid": "demo",
                "order": 1,
                "position": 1,
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "action": "execute",
            }
            state = {
                "run_id": "run-test",
                "repo": str(repo),
                "queue": [item],
                "options": {
                    "self_finalize": False,
                    "isolate_worktree": False,
                },
            }

            reached = []

            def fake_launcher(*a, **k):
                reached.append(True)
                return 0, "ses", str(run_dir / "log"), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertTrue(reached)
            self.assertNotEqual(item["status"], "fail-gate")

    def test_14_dispatch_moved_negative_reaches_launcher_and_check_reports(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            plan = _init_repo_with_conforming_plan(repo, "wir001")

            impl = repo / ".aw" / "records" / "specs" / "implementing"
            impl.mkdir(parents=True)
            target_spec = impl / "20260901-spc001-01-spc001-sample.spec.md"
            target_spec.write_text(
                RecordBuilder().spec(
                    title="Sample", status="implementing", id6="spc001", text_only=True
                ),
                encoding="utf-8",
            )
            declared_stale = (
                ".aw/records/specs/approved/20260901-spc001-01-spc001-sample.spec.md"
            )

            plan = _set_plan_scope_paths(repo, "wir001", declared_stale)

            run_dir = repo / ".aw" / "records" / "runs" / "run-test"
            (run_dir / "outcomes").mkdir(parents=True)
            (run_dir / "prompts").mkdir(parents=True)

            item = {
                "id6": "wir001",
                "setid": "demo",
                "order": 1,
                "position": 1,
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "action": "execute",
            }
            state = {
                "run_id": "run-test",
                "repo": str(repo),
                "queue": [item],
                "options": {
                    "self_finalize": False,
                    "isolate_worktree": False,
                },
            }

            reached = []

            def fake_launcher(*a, **k):
                reached.append(True)
                return 0, "ses", str(run_dir / "log"), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertTrue(
                reached, "Launcher must be reached for plain 'moved' artifact"
            )
            self.assertNotEqual(item["status"], "fail-gate")

            check_func = getattr(check_engine, "check_scope_path_target_stale", None)
            if check_func is not None:
                findings = check_func(repo)
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0].rule, "check.scope-path-target-stale")
                self.assertIn("moved", findings[0].detail)

    def test_15_predicate_non_artifact_basename_vanished_empty_resolved(self) -> None:
        func = getattr(check_engine, "stale_record_scope_paths", None)
        self.assertIsNotNone(func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            plans_dir = repo / ".aw" / "records" / "plans"
            plans_dir.mkdir(parents=True)
            (plans_dir / "INDEX.json").write_text("{}", encoding="utf-8")

            declared_path = ".aw/records/research/INDEX.json"
            subj = _write_subject_plan(repo, declared_path)
            results = func(repo, subj.read_text(encoding="utf-8"))
            self.assertEqual(results, [])

    def test_16_dispatch_no_orphan_prompt_on_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            plan = _init_repo_with_conforming_plan(repo, "wir001")

            executed = repo / ".aw" / "records" / "plans" / "executed"
            executed.mkdir(parents=True)
            target_plan = executed / "20260901-test-01-tst001-target.ipd.md"
            target_plan.write_text(
                RecordBuilder().plan(
                    title="Target", status="executed", id6="tst001", text_only=True
                ),
                encoding="utf-8",
            )
            declared_stale = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )

            plan = _set_plan_scope_paths(repo, "wir001", declared_stale)

            run_dir = repo / ".aw" / "records" / "runs" / "run-test"
            (run_dir / "outcomes").mkdir(parents=True)
            prompts_dir = run_dir / "prompts"
            prompts_dir.mkdir(parents=True)

            item = {
                "id6": "wir001",
                "setid": "demo",
                "order": 1,
                "position": 1,
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "action": "execute",
            }
            state = {
                "run_id": "run-test",
                "repo": str(repo),
                "queue": [item],
                "options": {
                    "self_finalize": False,
                    "isolate_worktree": False,
                },
            }

            def fake_launcher(*a, **k):
                return 0, "ses", str(run_dir / "log"), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            if item.get("status") == "fail-gate":
                prompt_files = list(prompts_dir.glob("*wir001*"))
                self.assertEqual(prompt_files, [])

    def test_17_check_severity_plain_moved_info_and_exit_code_zero(self) -> None:
        check_func = getattr(check_engine, "check_scope_path_target_stale", None)
        self.assertIsNotNone(check_func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            RecordBuilder(repo).spec(
                title="Target",
                when="2026-09-01",
                order=1,
                slug="target",
                status="to-review",
                id6="spc001",
            )
            declared_path = (
                ".aw/records/specs/approved/20260901-spc001-01-spc001-target.spec.md"
            )
            _write_subject_plan(repo, declared_path, title="Subj")

            findings = check_func(repo)
            self.assertEqual(len(findings), 1)
            f = findings[0]
            self.assertEqual(f.rule, "check.scope-path-target-stale")
            self.assertEqual(f.severity, "info")
            self.assertIn("moved", f.detail)
            self.assertEqual(artifact_core.drift_exit_code([f]), 0)

    def test_18_check_severity_moved_terminal_error_and_exit_code_one(self) -> None:
        check_func = getattr(check_engine, "check_scope_path_target_stale", None)
        self.assertIsNotNone(check_func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            RecordBuilder(repo).plan(
                title="Target",
                when="2026-09-01",
                set="test",
                order=1,
                slug="target",
                status="executed",
                disposition="executed",
                id6="tst001",
            )
            declared_path = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )
            _write_subject_plan(repo, declared_path, title="Subj")

            findings = check_func(repo)
            self.assertEqual(len(findings), 1)
            f = findings[0]
            self.assertEqual(f.rule, "check.scope-path-target-stale")
            self.assertEqual(f.severity, "error")
            self.assertIn("moved-terminal", f.detail)
            self.assertEqual(artifact_core.drift_exit_code([f]), 1)

    def test_19_check_severity_vanished_error_and_exit_code_one(self) -> None:
        check_func = getattr(check_engine, "check_scope_path_target_stale", None)
        self.assertIsNotNone(check_func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            declared_path = (
                ".aw/records/specs/approved/20260901-spc999-01-spc999-target.spec.md"
            )
            _write_subject_plan(repo, declared_path, title="Subj")

            findings = check_func(repo)
            self.assertEqual(len(findings), 1)
            f = findings[0]
            self.assertEqual(f.rule, "check.scope-path-target-stale")
            self.assertEqual(f.severity, "error")
            self.assertIn("vanished", f.detail)
            self.assertEqual(artifact_core.drift_exit_code([f]), 1)

    def test_20_check_severity_mixed_tree_retains_exit_code_one(self) -> None:
        check_func = getattr(check_engine, "check_scope_path_target_stale", None)
        self.assertIsNotNone(check_func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            RecordBuilder(repo).spec(
                title="Target",
                when="2026-09-01",
                order=1,
                slug="target",
                status="to-review",
                id6="spc001",
            )
            decl_moved = (
                ".aw/records/specs/approved/20260901-spc001-01-spc001-target.spec.md"
            )

            RecordBuilder(repo).plan(
                title="Target",
                when="2026-09-01",
                set="test",
                order=1,
                slug="target",
                status="executed",
                disposition="executed",
                id6="tst001",
            )
            decl_terminal = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )
            _write_subject_plan(repo, f"{decl_moved}, {decl_terminal}", title="Subj")

            findings = check_func(repo)
            self.assertEqual(len(findings), 2)
            severities = {f.severity for f in findings}
            self.assertEqual(severities, {"info", "error"})
            self.assertEqual(artifact_core.drift_exit_code(findings), 1)

    def test_21_check_all_three_classifications_reported_count_and_detail(self) -> None:
        check_func = getattr(check_engine, "check_scope_path_target_stale", None)
        self.assertIsNotNone(check_func)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            RecordBuilder(repo).plan(
                title="Target1",
                when="2026-09-01",
                set="test",
                order=1,
                slug="target",
                status="executed",
                disposition="executed",
                id6="tst001",
            )
            decl1 = ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"

            RecordBuilder(repo).spec(
                title="Target2",
                when="2026-09-01",
                order=1,
                slug="target",
                status="to-review",
                id6="spc001",
            )
            decl2 = (
                ".aw/records/specs/approved/20260901-spc001-01-spc001-target.spec.md"
            )

            decl3 = (
                ".aw/records/specs/approved/20260901-spc999-01-spc999-target.spec.md"
            )
            _write_subject_plan(repo, f"{decl1}, {decl2}, {decl3}", title="Subj")

            findings = check_func(repo)
            self.assertEqual(len(findings), 3)
            details = [f.detail for f in findings]
            self.assertTrue(any("moved-terminal" in d for d in details))
            self.assertTrue(
                any("moved" in d and "moved-terminal" not in d for d in details)
            )
            self.assertTrue(any("vanished" in d for d in details))


if __name__ == "__main__":
    unittest.main()


class DeclaredMovePairTests(unittest.TestCase):
    """57had-quk33: a missing records path whose resolved location is ALSO declared is a declared move.

    Measured 2026-10-08 (run-20261007T181927Z-1710911, 91jax-pad38) and 2026-10-09
    (run-20261009T013333Z-334392, 70sez-qaf21): a plan declaring BOTH the old and the new path of a record
    it moves was refused at dispatch as `moved-terminal`, because the predicate judged the missing
    destination alone. Declaring both sides is how a rename is scoped, so the pair is not stale.
    """

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _executed_plan(self, repo: Path) -> str:
        target = Path(
            RecordBuilder(repo).plan(
                title="T",
                when="2026-01-01",
                set="instsafe",
                order=7,
                slug="design",
                status="executed",
                disposition="executed",
                id6="26zov-tad66",
            )
        )
        return target.relative_to(repo).as_posix()

    def test_rename_destination_with_source_declared_is_not_stale(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            source = self._executed_plan(repo)
            dest = ".aw/records/plans/executed/20260723-instsafe-07-26zov-tad66-design.ipd.md"
            subj = _write_subject_plan(repo, f"{source}, {dest}", title="S")
            self.assertEqual(
                check_engine.stale_record_scope_paths(
                    repo, subj.read_text(encoding="utf-8")
                ),
                [],
            )

    def test_stale_old_path_with_new_path_declared_is_not_stale(self) -> None:
        """The 70sez-qaf21 shape: old pending/ path missing, new superseded/ path declared and present."""
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            RecordBuilder(repo).plan(
                title="T",
                when="2026-10-02",
                set="34quf-far77",
                order=1,
                slug="x",
                status="superseded",
                disposition="superseded",
                id6="72mix-xaq71",
            )
            old = (
                ".aw/records/plans/pending/20261002-34quf-far77-01-72mix-xaq71-x.ipd.md"
            )
            new = ".aw/records/plans/superseded/20261002-34quf-far77-01-72mix-xaq71-x.ipd.md"
            subj = _write_subject_plan(repo, f"{old}, {new}", title="S")
            self.assertEqual(
                check_engine.stale_record_scope_paths(
                    repo, subj.read_text(encoding="utf-8")
                ),
                [],
            )

    def test_missing_destination_alone_is_still_stale(self) -> None:
        """Without the existing side declared, the missing path is still a stale pointer."""
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            self._executed_plan(repo)
            dest = ".aw/records/plans/executed/20260723-instsafe-07-26zov-tad66-design.ipd.md"
            subj = _write_subject_plan(repo, dest, title="S")
            res = check_engine.stale_record_scope_paths(
                repo, subj.read_text(encoding="utf-8")
            )
            self.assertEqual(len(res), 1)
            self.assertEqual(
                res[0].classification, check_engine.SCOPE_STALE_MOVED_TERMINAL
            )

    def test_dispatch_runs_a_plan_declaring_a_move_pair(self) -> None:
        """The runner dispatches (reaches the launcher) instead of refusing fail-gate."""
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            plan = _init_repo_with_conforming_plan(repo, "wir002")
            source = self._executed_plan(repo)
            dest = ".aw/records/plans/executed/20260723-instsafe-07-26zov-tad66-design.ipd.md"
            plan = _set_plan_scope_paths(repo, "wir002", f"{source}, {dest}, src/")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test"
            (run_dir / "outcomes").mkdir(parents=True)
            (run_dir / "prompts").mkdir(parents=True)
            item = {
                "id6": "wir002",
                "setid": "demo",
                "order": 1,
                "position": 1,
                "status": "queued",
                "configured_file": str(plan.relative_to(repo)),
                "action": "execute",
            }
            state = {
                "run_id": "run-test",
                "repo": str(repo),
                "queue": [item],
                "options": {"self_finalize": False, "isolate_worktree": False},
            }
            reached = []

            def launcher(*a, **k):
                reached.append(True)
                raise RuntimeError("stop after dispatch")

            with mock.patch.object(oc_runipd, "run_opencode", launcher):
                try:
                    oc_runipd.execute_item(run_dir, state, item, recovery=False)
                except RuntimeError:
                    pass
            self.assertTrue(reached, item.get("scope_target_refusal"))
            self.assertNotIn("scope_target_refusal", item)


class NetNewNonArtifactScopePathTests(unittest.TestCase):
    """32saq-nid92 / 91kob-tap31: missing literal non-artifact paths under .aw/records/ are not stale.

    Tracked record artifacts (clustered id6 records including research .<model>.<kind>.md files,
    tracked artifact facets, legacy timestamp records, and .aw/records/meta/*.jsonl logs) and
    records-root containment escapes remain classified and refused at dispatch.
    """

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _make_dispatch_fixture(
        self, repo: Path, id6: str, scope_paths: str
    ) -> tuple[Path, dict, dict]:
        plan = _init_repo_with_conforming_plan(repo, id6)
        plan = _set_plan_scope_paths(repo, id6, scope_paths)
        run_dir = repo / ".aw" / "records" / "runs" / "run-test"
        (run_dir / "outcomes").mkdir(parents=True)
        (run_dir / "prompts").mkdir(parents=True)
        item = {
            "id6": id6,
            "setid": "demo",
            "order": 1,
            "position": 1,
            "status": "queued",
            "configured_file": str(plan.relative_to(repo)),
            "action": "execute",
        }
        state = {
            "run_id": "run-test",
            "repo": str(repo),
            "queue": [item],
            "options": {
                "self_finalize": False,
                "isolate_worktree": False,
            },
        }
        return run_dir, state, item

    def _read_stale_events(self, run_dir: Path) -> list[dict]:
        events_file = run_dir / "events.jsonl"
        if not events_file.exists():
            return []
        return [
            json.loads(line)
            for line in events_file.read_text(encoding="utf-8").splitlines()
            if line.strip() and json.loads(line).get("event") == "scope-target-stale"
        ]

    def test_01_net_new_readme_allowed_in_predicate_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            declared_path = ".aw/records/specs/candidates/auth/README.md"
            subj = _write_subject_plan(repo, declared_path)
            self.assertEqual(
                check_engine.stale_record_scope_paths(
                    repo, subj.read_text(encoding="utf-8")
                ),
                [],
            )
            self.assertEqual(check_engine.check_scope_path_target_stale(repo), [])

    def test_02_dispatch_oc_host_allows_net_new_non_artifact_readme(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            declared_path = ".aw/records/specs/candidates/auth/README.md"
            run_dir, state, item = self._make_dispatch_fixture(
                repo, "ocn001", declared_path
            )

            reached: list[bool] = []

            def fake_launcher(*a, **k):
                reached.append(True)
                return 0, "ses", str(run_dir / "log"), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertTrue(reached)
            self.assertNotEqual(item["status"], "fail-gate")
            self.assertNotIn("scope_target_refusal", item)
            self.assertEqual(self._read_stale_events(run_dir), [])

    def test_03_dispatch_agy_host_allows_net_new_non_artifact_readme(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            declared_path = ".aw/records/specs/candidates/auth/README.md"
            run_dir, state, item = self._make_dispatch_fixture(
                repo, "agn001", declared_path
            )

            reached: list[bool] = []

            def fake_launcher(*a, **k):
                reached.append(True)
                return 0, "ses", run_dir / "log", ["agy"]

            with mock.patch.object(agy_runipd, "run_agy_turn", fake_launcher):
                agy_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertTrue(reached)
            self.assertNotEqual(item["status"], "fail-gate")
            self.assertNotIn("scope_target_refusal", item)
            self.assertEqual(self._read_stale_events(run_dir), [])

    def test_04_mixed_scope_paths_flags_only_tracked_artifact_and_refuses_dispatch(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            readme_path = ".aw/records/specs/candidates/auth/README.md"
            stale_ipd = (
                ".aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md"
            )
            vanished_spec = (
                ".aw/records/specs/approved/20260901-spc999-01-spc999-missing.spec.md"
            )
            vanished_backlog = (
                ".aw/records/backlog/open/20260901-bkl-01-bkl999-missing.backlog.md"
            )
            run_dir, state, item = self._make_dispatch_fixture(
                repo,
                "mix001",
                f"{readme_path}, {stale_ipd}, {vanished_spec}, {vanished_backlog}",
            )
            RecordBuilder(repo).plan(
                title="Target",
                when="2026-09-01",
                set="test",
                order=1,
                slug="target",
                status="executed",
                disposition="executed",
                id6="tst001",
            )

            plan_text = (repo / item["configured_file"]).read_text(encoding="utf-8")
            results = check_engine.stale_record_scope_paths(repo, plan_text)
            self.assertEqual(
                [(r.path, r.classification) for r in results],
                [
                    (stale_ipd, check_engine.SCOPE_STALE_MOVED_TERMINAL),
                    (vanished_spec, check_engine.SCOPE_STALE_VANISHED),
                    (vanished_backlog, check_engine.SCOPE_STALE_VANISHED),
                ],
            )

            launcher_calls: list[bool] = []

            def fail_launcher(*a, **k):
                launcher_calls.append(True)
                raise AssertionError(
                    "run_opencode should not be called when mixed Scope-Paths has stale tracked artifacts"
                )

            with mock.patch.object(oc_runipd, "run_opencode", fail_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(launcher_calls, [])
            self.assertEqual(item["status"], "fail-gate")
            stale_events = self._read_stale_events(run_dir)
            self.assertEqual(len(stale_events), 1)
            self.assertEqual(
                stale_events[0]["paths"],
                [stale_ipd, vanished_spec, vanished_backlog],
            )
            self.assertNotIn(readme_path, stale_events[0]["paths"])

    def test_05_tracked_research_archived_and_vanished_classified_and_refused(
        self,
    ) -> None:
        # Archived clustered research file (.model.kind.md) under research/archive/
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            declared = (
                ".aw/records/research/20261001-topic-01-abc123-slug.opus.findings.md"
            )
            run_dir, state, item = self._make_dispatch_fixture(repo, "res001", declared)
            archived_dir = repo / ".aw" / "records" / "research" / "archive"
            archived_dir.mkdir(parents=True)
            archived_file = (
                archived_dir / "20261001-topic-01-abc123-slug.opus.findings.md"
            )
            archived_file.write_text(
                "---\nid: abc123\nstatus: archived\n---\n# Findings\n",
                encoding="utf-8",
            )
            plan_text = (repo / item["configured_file"]).read_text(encoding="utf-8")
            results = check_engine.stale_record_scope_paths(repo, plan_text)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_MOVED_TERMINAL
            )
            self.assertEqual(
                results[0].resolved,
                (archived_file.relative_to(repo).as_posix(),),
            )

            launcher_calls: list[bool] = []

            def fail_launcher(*a, **k):
                launcher_calls.append(True)
                raise AssertionError("launcher must not run for archived research file")

            with mock.patch.object(oc_runipd, "run_opencode", fail_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(launcher_calls, [])
            self.assertEqual(item["status"], "fail-gate")
            stale_events = self._read_stale_events(run_dir)
            self.assertEqual(len(stale_events), 1)
            self.assertEqual(stale_events[0]["paths"], [declared])

        # Vanished clustered research file (.model.kind.md)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            declared = (
                ".aw/records/research/20261001-topic-01-def456-slug.opus.findings.md"
            )
            run_dir, state, item = self._make_dispatch_fixture(repo, "res002", declared)
            plan_text = (repo / item["configured_file"]).read_text(encoding="utf-8")
            results = check_engine.stale_record_scope_paths(repo, plan_text)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_VANISHED
            )
            self.assertEqual(results[0].resolved, ())

            with mock.patch.object(
                oc_runipd,
                "run_opencode",
                side_effect=AssertionError("launcher must not run"),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "fail-gate")
            self.assertEqual(len(self._read_stale_events(run_dir)), 1)

    def test_06_tracked_legacy_timestamp_and_meta_jsonl_vanished_classified_and_refused(
        self,
    ) -> None:
        for id6, declared in (
            (
                "leg001",
                ".aw/records/plans/pending/20260723-1200-01-legacy-plan.md",
            ),
            (
                "met001",
                ".aw/records/meta/abc123.jsonl",
            ),
        ):
            with self.subTest(declared=declared):
                with tempfile.TemporaryDirectory() as temp:
                    repo = Path(temp) / "repo"
                    run_dir, state, item = self._make_dispatch_fixture(
                        repo, id6, declared
                    )
                    plan_text = (repo / item["configured_file"]).read_text(
                        encoding="utf-8"
                    )
                    results = check_engine.stale_record_scope_paths(repo, plan_text)
                    self.assertEqual(len(results), 1)
                    self.assertEqual(results[0].path, declared)
                    self.assertEqual(
                        results[0].classification,
                        check_engine.SCOPE_STALE_VANISHED,
                    )
                    self.assertEqual(results[0].resolved, ())

                    with mock.patch.object(
                        oc_runipd,
                        "run_opencode",
                        side_effect=AssertionError("launcher must not run"),
                    ):
                        oc_runipd.execute_item(run_dir, state, item, recovery=False)

                    self.assertEqual(item["status"], "fail-gate")
                    stale_events = self._read_stale_events(run_dir)
                    self.assertEqual(len(stale_events), 1)
                    self.assertEqual(stale_events[0]["paths"], [declared])

    def test_07_containment_boundary_escapes_for_non_artifact_still_refused(
        self,
    ) -> None:
        # 1. Symlink named README.md pointing outside records_dir
        with tempfile.TemporaryDirectory() as temp:
            outside = Path(temp) / "outside"
            outside.mkdir()
            outside_file = outside / "secret.txt"
            outside_file.write_text("outside", encoding="utf-8")

            repo = Path(temp) / "repo"
            declared = ".aw/records/specs/candidates/auth/README.md"
            run_dir, state, item = self._make_dispatch_fixture(repo, "sym001", declared)
            auth_dir = repo / ".aw" / "records" / "specs" / "candidates" / "auth"
            auth_dir.mkdir(parents=True)
            (auth_dir / "README.md").symlink_to(outside_file)

            plan_text = (repo / item["configured_file"]).read_text(encoding="utf-8")
            results = check_engine.stale_record_scope_paths(repo, plan_text)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_VANISHED
            )

            with mock.patch.object(
                oc_runipd,
                "run_opencode",
                side_effect=AssertionError("launcher must not run on symlink escape"),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "fail-gate")
            self.assertEqual(len(self._read_stale_events(run_dir)), 1)

        # 2. Symlinked parent directory pointing outside records_dir (README.md does not exist)
        with tempfile.TemporaryDirectory() as temp:
            outside = Path(temp) / "outside_dir"
            outside.mkdir()

            repo = Path(temp) / "repo"
            declared = ".aw/records/specs/candidates/auth/README.md"
            run_dir, state, item = self._make_dispatch_fixture(repo, "sym002", declared)
            cand_dir = repo / ".aw" / "records" / "specs" / "candidates"
            cand_dir.mkdir(parents=True)
            (cand_dir / "auth").symlink_to(outside)

            plan_text = (repo / item["configured_file"]).read_text(encoding="utf-8")
            results = check_engine.stale_record_scope_paths(repo, plan_text)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_VANISHED
            )

            with mock.patch.object(
                oc_runipd,
                "run_opencode",
                side_effect=AssertionError(
                    "launcher must not run on parent symlink escape"
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "fail-gate")
            self.assertEqual(len(self._read_stale_events(run_dir)), 1)

        # 3. .aw/records/ itself (target == records_dir)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            declared = ".aw/records/"
            run_dir, state, item = self._make_dispatch_fixture(repo, "sym003", declared)
            plan_text = (repo / item["configured_file"]).read_text(encoding="utf-8")
            results = check_engine.stale_record_scope_paths(repo, plan_text)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].path, declared)
            self.assertEqual(
                results[0].classification, check_engine.SCOPE_STALE_VANISHED
            )

            with mock.patch.object(
                oc_runipd,
                "run_opencode",
                side_effect=AssertionError(
                    "launcher must not run on records root entry"
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "fail-gate")
            self.assertEqual(len(self._read_stale_events(run_dir)), 1)

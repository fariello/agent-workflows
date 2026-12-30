"""Behavioral unit and integration tests for lane adoption on retryable finalize refusals
and pre-mutation Git snapshot refs (backlog 49nef-hup66, IPD 27goz-zur10).
"""

from __future__ import annotations

import io
import json
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import runner_shared, worktree_lease
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder

_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd))

_RETRYABLE_PRETRANSITION_REFUSAL = "\n".join(
    [
        "refused: pre-transition gate did NOT conform (error); plan left unmoved.",
        "  IPD-S404 E-01: not 'performed' at pre-transition",
        "  IPD-S404 V-01: empty Observed evidence at pre-transition",
    ]
)

_NON_RETRYABLE_MISSING_RECEIPT_REFUSAL = (
    "refused: no begin receipt for 27goz-zur10: run `aw ipd begin` first "
    "(fail-closed: no receipt = no execution authority).\n"
    "  missing begin receipt at .aw/state/ipd-receipts/27goz-zur10.json"
)

_LOCK_CONTENTION_REFUSAL = (
    "refused: finalize writer lock is busy: held by active PID 999999 "
    "(owner test-runner); retry after it releases."
)


def _git_run(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _git_checked(cwd: Path, *args: str) -> str:
    proc = _git_run(cwd, *args)
    if proc.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} failed in {cwd} (rc={proc.returncode}): {proc.stderr}"
        )
    return proc.stdout.strip()


def _make_git_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    _git_checked(path, "init", "-q", "-b", "main")
    _git_checked(path, "config", "user.email", "test@example.com")
    _git_checked(path, "config", "user.name", "Tester")
    (path / ".gitignore").write_text(".aw/state/\n.aw/worktrees/\n", encoding="utf-8")
    (path / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    _git_checked(path, "add", "README.md", ".gitignore")
    _git_checked(path, "commit", "-qm", "initial commit")
    return path


def _commit_file(repo: Path, rel_path: str, content: str, message: str) -> str:
    target = repo / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    _git_checked(repo, "add", "--", rel_path)
    _git_checked(repo, "commit", "-qm", message)
    return _git_checked(repo, "rev-parse", "HEAD")


def _write_plan(
    repo: Path,
    *,
    id6: str = "sn0001",
    setid: str = "snpset",
    status: str = "approved",
    order: int = 1,
) -> Path:
    body = (
        "## Goal\n"
        "Test goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n"
        "Execution-state rule: mark performed only after doing it.\n"
        "### Task group 1: work\n"
        "- [ ] E-01 Work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n"
        "- None."
    )
    return Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Test Plan {id6}",
            when="2026-12-08",
            plan_role="child",
            scope_paths="work.txt",
            status=status,
            set=setid,
            order=order,
            slug="test-plan",
            highest_e_allocated="01",
            author="test",
            priority="medium",
            work_kind="feature",
            item_dependencies="none",
            history=[f"- 2026-12-08 {status} (test): created."],
            body=body,
        )
    )


def _write_outcome(
    run_dir: Path, item: dict[str, Any], *, disposition: str = "executed"
) -> None:
    rec_p = runner_shared.recorded_outcome_path(run_dir, item)
    if rec_p is None:
        rec_p = (
            run_dir / "outcomes" / f"{item.get('position', 1):02d}-{item['id6']}.json"
        )
    rec_p.parent.mkdir(parents=True, exist_ok=True)
    outcome_data = {
        "schema_version": 1,
        "run_id": "test-run",
        "position": item.get("position", 1),
        "id6": item["id6"],
        "setid": item.get("setid", "snpset"),
        "disposition": disposition,
        "summary": "done",
        "starting_head": "0" * 40,
        "ending_head": "0" * 40,
        "commits": [],
        "files_changed": [],
        "tests": [],
        "decision_ids": [],
        "deferred_question_ids": [],
        "incomplete_requirements": [],
        "defect_report": {"state": "none-found", "findings": []},
        "partial_work_location": None,
        "recommended_next_action": "none",
        "pushed": False,
    }
    rec_p.write_text(json.dumps(outcome_data), encoding="utf-8")


def _patch_host_launcher(module: Any, launcher_fn: Any) -> Any:
    if module is oc_runipd:

        def _oc_wrapper(
            state: Any,
            run_dir: Any,
            item: Any,
            plan_path: Any,
            prompt_path: Any,
            attempt_no: Any,
            **kwargs: Any,
        ) -> Any:
            if item.get("id6") == "probe1":
                subprocess.Popen(
                    ["opencode", "--session", kwargs.get("resume_session") or "probe"]
                )
                log_p = Path(run_dir) / "logs" / "probe.log"
                return 0, None, log_p, ["opencode"]
            return launcher_fn(
                state, run_dir, item, plan_path, prompt_path, attempt_no, **kwargs
            )

        return mock.patch.object(oc_runipd, "run_opencode", _oc_wrapper)

    def _agy_wrapper(
        state: Any,
        run_dir: Any,
        item: Any,
        prompt_path: Any,
        attempt_no: Any,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        if item.get("id6") == "probe1":
            subprocess.Popen(["agy", "--session", kwargs.get("session_id") or "probe"])
            log_p = Path(run_dir) / "logs" / "probe.log"
            return 0, None, log_p, ["agy"]
        work_dir = kwargs.get("work_dir")
        root = Path(work_dir) if work_dir else Path(state.get("repo", "."))
        plan_path = runner_shared.queue_artifact_path(root, item)
        return launcher_fn(
            state, run_dir, item, plan_path, prompt_path, attempt_no, **kwargs
        )

    return mock.patch.object(agy_runipd, "run_agy_turn", _agy_wrapper)


def _passing_suite_check(
    repo_path: Any, run_id: Any, **kwargs: Any
) -> runner_shared.SuiteCheckResult:
    return runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="suite passed",
        cwd=str(repo_path),
        timeout_seconds=60.0,
        elapsed_seconds=0.1,
    )


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    events_path = run_dir / "events.jsonl"
    if not events_path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in events_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _resolve_worktree_git_dir(worktree_path: Path) -> Path:
    git_file = worktree_path / ".git"
    text = git_file.read_text(encoding="utf-8").strip()
    assert text.startswith("gitdir:"), f"unexpected .git file content: {text!r}"
    raw = text.split(":", 1)[1].strip()
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = (worktree_path / candidate).resolve()
    return candidate


class TestWorktreeLeaseSnapshotAndHealth(unittest.TestCase):
    """Unit tests for worktree_lease snapshot ref and lane health helpers (E-01)."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = _make_git_repo(Path(self.temp_dir.name) / "repo")

    def tearDown(self) -> None:
        if sys.platform == "win32":
            for attempt in range(10):
                try:
                    self.temp_dir.cleanup()
                    break
                except PermissionError:
                    if attempt == 9:
                        raise
                    time.sleep(0.1 * (attempt + 1))
        else:
            self.temp_dir.cleanup()

    def test_lane_snapshot_ref_name_valid_and_invalid_inputs(self) -> None:
        ref = worktree_lease.lane_snapshot_ref_name("run-20261208-01", "27goz-zur10", 1)
        self.assertEqual(ref, "refs/aw/snapshots/run-20261208-01/27goz-zur10-attempt1")
        self.assertTrue(ref.startswith(worktree_lease.LANE_SNAPSHOT_REF_PREFIX))

        invalid_run_ids = [
            "",
            "run id",
            "run\tid",
            "run/id",
            "run\\id",
            "run..id",
            "run~1",
            "run^1",
            "run:1",
            "run?1",
            "run*1",
            "run[1",
            "run@{1}",
            ".run",
            "run.",
            "run.lock",
            "run\x01id",
            "run\x7fid",
        ]
        for bad in invalid_run_ids:
            with self.subTest(bad_run_id=bad):
                with self.assertRaises(ValueError):
                    worktree_lease.lane_snapshot_ref_name(bad, "27goz-zur10", 1)

        for bad in ("", "id 6", "a/b", "a\\b", "a..b", "a:b", ".a", "a.", "a.lock"):
            with self.subTest(bad_id6=bad):
                with self.assertRaises(ValueError):
                    worktree_lease.lane_snapshot_ref_name("run-1", bad, 1)

        for bad_attempt in (0, -1, True, False, "1", None):
            with self.subTest(bad_attempt=bad_attempt):
                with self.assertRaises(ValueError):
                    worktree_lease.lane_snapshot_ref_name(
                        "run-1",
                        "27goz-zur10",
                        bad_attempt,  # type: ignore[arg-type]
                    )

    def test_create_lane_snapshot_ref_nondestructive_idempotent_and_conflict_safe(
        self,
    ) -> None:
        handle = worktree_lease.allocate_worktree(self.repo, "sn0001")
        head_1 = _commit_file(handle.path, "work.txt", "attempt 1\n", "attempt 1 work")
        untracked = handle.path / "scratch.txt"
        untracked.write_text("dirty untracked\n", encoding="utf-8")
        status_before = _git_checked(handle.path, "status", "--porcelain")
        branch_before = _git_checked(self.repo, "rev-parse", handle.branch)

        ok, ref_name, snap_sha = worktree_lease.create_lane_snapshot_ref(
            self.repo,
            run_id="run-snap-01",
            id6="sn0001",
            prior_attempt_no=1,
            head_sha=head_1,
        )
        self.assertTrue(ok, f"expected snapshot creation to succeed: {snap_sha}")
        self.assertEqual(ref_name, "refs/aw/snapshots/run-snap-01/sn0001-attempt1")
        self.assertEqual(snap_sha, head_1)
        self.assertEqual(
            _git_checked(self.repo, "rev-parse", "--verify", ref_name), head_1
        )
        self.assertEqual(
            _git_checked(handle.path, "status", "--porcelain"), status_before
        )
        self.assertEqual(
            _git_checked(self.repo, "rev-parse", handle.branch), branch_before
        )
        self.assertEqual(untracked.read_text(encoding="utf-8"), "dirty untracked\n")

        # Idempotent at same commit SHA.
        ok_again, ref_again, sha_again = worktree_lease.create_lane_snapshot_ref(
            self.repo,
            run_id="run-snap-01",
            id6="sn0001",
            prior_attempt_no=1,
            head_sha=head_1,
        )
        self.assertTrue(ok_again)
        self.assertEqual(ref_again, ref_name)
        self.assertEqual(sha_again, head_1)

        # Conflicting commit SHA fails closed without overwriting.
        head_2 = _commit_file(handle.path, "work.txt", "attempt 2\n", "attempt 2 work")
        ok_conflict, ref_conflict, detail_conflict = (
            worktree_lease.create_lane_snapshot_ref(
                self.repo,
                run_id="run-snap-01",
                id6="sn0001",
                prior_attempt_no=1,
                head_sha=head_2,
            )
        )
        self.assertFalse(ok_conflict)
        self.assertEqual(ref_conflict, ref_name)
        self.assertIn(head_1, detail_conflict)
        self.assertEqual(
            _git_checked(self.repo, "rev-parse", "--verify", ref_name), head_1
        )

    def test_create_lane_snapshot_ref_rejects_bad_inputs_and_unresolvable_sha(
        self,
    ) -> None:
        head = _git_checked(self.repo, "rev-parse", "HEAD")

        ok_empty, ref_empty, _ = worktree_lease.create_lane_snapshot_ref(
            self.repo, run_id="", id6="sn0001", prior_attempt_no=1, head_sha=head
        )
        self.assertFalse(ok_empty)
        self.assertEqual(ref_empty, "")

        ok_sep, ref_sep, _ = worktree_lease.create_lane_snapshot_ref(
            self.repo, run_id="run/bad", id6="sn0001", prior_attempt_no=1, head_sha=head
        )
        self.assertFalse(ok_sep)
        self.assertEqual(ref_sep, "")

        ok_bool, ref_bool, _ = worktree_lease.create_lane_snapshot_ref(
            self.repo,
            run_id="run-ok",
            id6="sn0001",
            prior_attempt_no=True,  # type: ignore[arg-type]
            head_sha=head,
        )
        self.assertFalse(ok_bool)
        self.assertEqual(ref_bool, "")

        ok_bad_sha, ref_bad_sha, detail_bad_sha = (
            worktree_lease.create_lane_snapshot_ref(
                self.repo,
                run_id="run-ok",
                id6="sn0001",
                prior_attempt_no=1,
                head_sha="deadbeef" * 5,
            )
        )
        self.assertFalse(ok_bad_sha)
        self.assertEqual(ref_bad_sha, "refs/aw/snapshots/run-ok/sn0001-attempt1")
        self.assertTrue(detail_bad_sha)
        self.assertNotEqual(
            _git_run(self.repo, "rev-parse", "--verify", ref_bad_sha).returncode, 0
        )

    def test_verify_lane_worktree_healthy_accepts_healthy_and_rejects_defects(
        self,
    ) -> None:
        handle = worktree_lease.allocate_worktree(self.repo, "hlth01")
        lane_head = _commit_file(handle.path, "a.txt", "hello\n", "lane commit")

        ok, why, resolved = worktree_lease.verify_lane_worktree_healthy(
            self.repo, handle.lane_id, handle.path
        )
        self.assertTrue(ok, f"expected healthy lane, got: {why}")
        self.assertEqual(why, "healthy")
        self.assertEqual(resolved, lane_head)

        # Empty lane id
        ok_empty, _, head_empty = worktree_lease.verify_lane_worktree_healthy(
            self.repo, "", handle.path
        )
        self.assertFalse(ok_empty)
        self.assertIsNone(head_empty)

        # Missing directory
        missing_dir = self.repo / ".aw" / "worktrees" / "does-not-exist"
        ok_missing, _, head_missing = worktree_lease.verify_lane_worktree_healthy(
            self.repo, handle.lane_id, missing_dir
        )
        self.assertFalse(ok_missing)
        self.assertIsNone(head_missing)

        # Unregistered lane
        unreg_dir = self.repo / ".aw" / "worktrees" / "unreg01"
        unreg_dir.mkdir(parents=True, exist_ok=True)
        ok_unreg, _, head_unreg = worktree_lease.verify_lane_worktree_healthy(
            self.repo, "unreg01", unreg_dir
        )
        self.assertFalse(ok_unreg)
        self.assertIsNone(head_unreg)

        # Mismatched worktree path
        other_dir = self.repo / ".aw" / "worktrees" / "other-dir"
        other_dir.mkdir(parents=True, exist_ok=True)
        ok_mismatch, _, head_mismatch = worktree_lease.verify_lane_worktree_healthy(
            self.repo, handle.lane_id, other_dir
        )
        self.assertFalse(ok_mismatch)
        self.assertIsNone(head_mismatch)

    def test_verify_lane_worktree_healthy_rejects_detached_wrong_branch_and_corruption(
        self,
    ) -> None:
        # 1. Detached HEAD
        h_det = worktree_lease.allocate_worktree(self.repo, "det001")
        _git_checked(h_det.path, "checkout", "--detach", "HEAD")
        ok_det, _, head_det = worktree_lease.verify_lane_worktree_healthy(
            self.repo, h_det.lane_id, h_det.path
        )
        self.assertFalse(ok_det)
        self.assertIsNone(head_det)

        # 2. Wrong branch
        h_sw = worktree_lease.allocate_worktree(self.repo, "sw0001")
        _git_checked(h_sw.path, "checkout", "-b", "other/branch")
        ok_sw, _, head_sw = worktree_lease.verify_lane_worktree_healthy(
            self.repo, h_sw.lane_id, h_sw.path
        )
        self.assertFalse(ok_sw)
        self.assertIsNone(head_sw)

        # 3. Deleted .git file
        h_del = worktree_lease.allocate_worktree(self.repo, "del001")
        (h_del.path / ".git").unlink()
        ok_del, _, head_del = worktree_lease.verify_lane_worktree_healthy(
            self.repo, h_del.lane_id, h_del.path
        )
        self.assertFalse(ok_del)
        self.assertIsNone(head_del)

        # 4. Corrupted .git file (unlink first: Git on Windows marks .git hidden, which
        # rejects in-place open("w") with PermissionError).
        h_badgit = worktree_lease.allocate_worktree(self.repo, "bgit01")
        badgit_file = h_badgit.path / ".git"
        badgit_file.unlink()
        badgit_file.write_text("gitdir: /nonexistent/gitdir\n", encoding="utf-8")
        ok_bg, _, head_bg = worktree_lease.verify_lane_worktree_healthy(
            self.repo, h_badgit.lane_id, h_badgit.path
        )
        self.assertFalse(ok_bg)
        self.assertIsNone(head_bg)

        # 5. Corrupted HEAD
        h_badhead = worktree_lease.allocate_worktree(self.repo, "bhead1")
        wt_gitdir_head = _resolve_worktree_git_dir(h_badhead.path)
        (wt_gitdir_head / "HEAD").write_text(
            "ref: refs/heads/unborn-corrupt\n", encoding="utf-8"
        )
        ok_bh, _, head_bh = worktree_lease.verify_lane_worktree_healthy(
            self.repo, h_badhead.lane_id, h_badhead.path
        )
        self.assertFalse(ok_bh)
        self.assertIsNone(head_bh)

        # 6. Corrupted Git index
        h_badidx = worktree_lease.allocate_worktree(self.repo, "bidx01")
        wt_gitdir_idx = _resolve_worktree_git_dir(h_badidx.path)
        (wt_gitdir_idx / "index").write_bytes(b"NOT_A_VALID_GIT_INDEX_HEADER")
        ok_bi, _, head_bi = worktree_lease.verify_lane_worktree_healthy(
            self.repo, h_badidx.lane_id, h_badidx.path
        )
        self.assertFalse(ok_bi)
        self.assertIsNone(head_bi)


class TestRunnerSharedLaneAdoptionAndSnapshots(unittest.TestCase):
    """Integration tests for handle_finalize_refusal, try_adopt_fix_it_lane, and run_queue (E-02, E-04)."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.suite_patchers = [
            mock.patch.object(runner_shared, "run_suite_check", _passing_suite_check),
            mock.patch.object(oc_runipd, "run_suite_check", _passing_suite_check),
            mock.patch.object(agy_runipd, "run_suite_check", _passing_suite_check),
        ]
        for p in self.suite_patchers:
            p.start()

    def tearDown(self) -> None:
        for p in reversed(self.suite_patchers):
            p.stop()
        if sys.platform == "win32":
            for attempt in range(10):
                try:
                    self.temp_dir.cleanup()
                    break
                except PermissionError:
                    if attempt == 9:
                        raise
                    time.sleep(0.1 * (attempt + 1))
        else:
            self.temp_dir.cleanup()

    def _setup_run(
        self,
        module: Any,
        *,
        id6: str,
        budget: int = 2,
        isolate: bool = True,
        resume_correction_session: bool = False,
    ) -> tuple[Path, Path, dict[str, Any], dict[str, Any]]:
        repo = _make_git_repo(self.root / f"repo_{module.__name__}_{id6}")
        plan_file = _write_plan(repo, id6=id6)
        _git_checked(repo, "add", ".aw")
        _git_checked(repo, "commit", "-qm", "add plan")

        run_dir = self.root / f"run_{module.__name__}_{id6}"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "outcomes").mkdir(exist_ok=True)
        (run_dir / "prompts").mkdir(exist_ok=True)
        (run_dir / "logs").mkdir(exist_ok=True)

        item = {
            "id6": id6,
            "action": "execute",
            "setid": "snpset",
            "position": 1,
            "status": "queued",
            "attempts": [],
            "configured_file": str(plan_file.relative_to(repo)),
        }
        state = {
            "run_id": f"run-{id6}",
            "repo": str(repo),
            "options": {
                "auto": True,
                "no_audit": True,
                "no_verify": True,
                "retry_budget": budget,
                "isolate_worktree": isolate,
                "resume_correction_session": resume_correction_session,
            },
            "queue": [item],
        }
        module.save_state(run_dir, state)
        return repo, run_dir, state, item

    def _run_finalize_refusal_retry_for_host(self, host_label: str, mod: Any) -> None:
        id6 = f"fr1{host_label}1"[:6]
        repo, run_dir, state, _item = self._setup_run(mod, id6=id6, budget=2)
        log_file = run_dir / "logs" / "attempt.log"
        log_file.write_text("log\n", encoding="utf-8")

        recorded_work_dirs: list[str | None] = []
        attempt1_head: list[str] = []
        finalize_calls = [0]

        def fake_turn(
            st: Any,
            rd: Any,
            itm: Any,
            plan_p: Any,
            prompt_p: Any,
            att_no: Any,
            **kw: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            wd = kw.get("work_dir")
            recorded_work_dirs.append(wd)
            assert wd is not None
            if len(recorded_work_dirs) == 1:
                head = _commit_file(
                    Path(wd), "work.txt", "attempt 1 work\n", "attempt 1 commit"
                )
                attempt1_head.append(head)
            else:
                _commit_file(
                    Path(wd), "work.txt", "attempt 2 fixed\n", "attempt 2 commit"
                )
            _write_outcome(rd, itm, disposition="executed")
            return 0, None, log_file, ["cmd"]

        def fake_finalize(*args: Any, **kwargs: Any) -> tuple[int, str]:
            finalize_calls[0] += 1
            if finalize_calls[0] == 1:
                return 1, _RETRYABLE_PRETRANSITION_REFUSAL
            return 0, "ok"

        with (
            _patch_host_launcher(mod, fake_turn),
            mock.patch.object(mod, "driver_begin", lambda *a, **k: (0, "ok")),
            mock.patch.object(mod, "driver_finalize", fake_finalize),
            mock.patch.object(mod, "assert_child_tool_identity", lambda *a, **k: None),
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            rc = mod.run_queue(run_dir, retry_incomplete=False)

        self.assertEqual(rc, 0)
        final_state = mod.load_state(run_dir)
        final_item = final_state["queue"][0]
        self.assertEqual(final_item["status"], "executed")
        self.assertEqual(len(final_item["attempts"]), 2)

        att1, att2 = final_item["attempts"]
        self.assertTrue(att1.get("finalize_retry_scheduled"))
        self.assertEqual(att2.get("fix_it_lane"), "resumed")
        self.assertEqual(att2.get("fix_it_session"), "fresh")
        self.assertEqual(recorded_work_dirs[0], recorded_work_dirs[1])
        self.assertEqual(att1.get("worktree_branch"), att2.get("worktree_branch"))
        self.assertNotIn("_attempt2", str(att2.get("worktree_branch")))

        expected_ref = f"refs/aw/snapshots/{state['run_id']}/{id6}-attempt1"
        self.assertEqual(att2.get("lane_snapshot_ref"), expected_ref)
        # Driver op: turn commit (11dih-koc76) may sit directly above attempt1_head[0].
        snap_head = str(att2.get("lane_snapshot_head") or "")
        self.assertEqual(
            _git_checked(repo, "rev-parse", "--verify", expected_ref),
            snap_head,
        )
        if snap_head != attempt1_head[0]:
            self.assertEqual(
                _git_checked(repo, "rev-parse", f"{snap_head}~1"),
                attempt1_head[0],
            )
            self.assertIn(
                " turn #",
                _git_checked(repo, "log", "-1", "--format=%s", snap_head),
            )
        # Main carries attempt 2's committed file content.
        self.assertEqual(
            (repo / "work.txt").read_text(encoding="utf-8"), "attempt 2 fixed\n"
        )

        # Snapshot events recorded in events.jsonl.
        events = _read_events(run_dir)
        snap_events = [e for e in events if e.get("event") == "lane-snapshot-created"]
        self.assertEqual(len(snap_events), 1)
        self.assertEqual(snap_events[0]["id6"], id6)
        self.assertEqual(snap_events[0]["prior_attempt"], 1)
        self.assertEqual(snap_events[0]["snapshot_ref"], expected_ref)
        self.assertEqual(snap_events[0]["snapshot_head"], snap_head)

        adopted_alloc = [
            e
            for e in events
            if e.get("event") == "worktree-allocated"
            and e.get("disposition") == "adopted"
        ]
        self.assertEqual(len(adopted_alloc), 1)
        self.assertEqual(adopted_alloc[0].get("snapshot_ref"), expected_ref)
        self.assertEqual(adopted_alloc[0].get("snapshot_head"), snap_head)

    def test_retryable_finalize_refusal_reuses_lane_and_snapshots_oc(self) -> None:
        self._run_finalize_refusal_retry_for_host("oc", oc_runipd)

    def test_retryable_finalize_refusal_reuses_lane_and_snapshots_agy(self) -> None:
        self._run_finalize_refusal_retry_for_host("ag", agy_runipd)

    def test_consecutive_retryable_finalize_refusals_create_distinct_snapshots(
        self,
    ) -> None:
        repo, run_dir, state, _item = self._setup_run(oc_runipd, id6="mret01", budget=3)
        log_file = run_dir / "logs" / "attempt.log"
        log_file.write_text("log\n", encoding="utf-8")

        work_dirs: list[str | None] = []
        heads: list[str] = []
        finalize_calls = [0]

        def fake_turn(
            st: Any,
            rd: Any,
            itm: Any,
            plan_p: Any,
            prompt_p: Any,
            att_no: Any,
            **kw: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            wd = kw.get("work_dir")
            work_dirs.append(wd)
            assert wd is not None
            idx = len(work_dirs)
            head = _commit_file(
                Path(wd), "work.txt", f"attempt {idx}\n", f"attempt {idx} commit"
            )
            heads.append(head)
            _write_outcome(rd, itm, disposition="executed")
            return 0, None, log_file, ["cmd"]

        def fake_finalize(*args: Any, **kwargs: Any) -> tuple[int, str]:
            finalize_calls[0] += 1
            if finalize_calls[0] in (1, 2):
                return 1, _RETRYABLE_PRETRANSITION_REFUSAL
            return 0, "ok"

        with (
            _patch_host_launcher(oc_runipd, fake_turn),
            mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
            mock.patch.object(oc_runipd, "driver_finalize", fake_finalize),
            mock.patch.object(
                oc_runipd, "assert_child_tool_identity", lambda *a, **k: None
            ),
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            rc = oc_runipd.run_queue(run_dir, retry_incomplete=False)

        self.assertEqual(rc, 0)
        final_state = oc_runipd.load_state(run_dir)
        final_item = final_state["queue"][0]
        self.assertEqual(final_item["status"], "executed")
        self.assertEqual(len(final_item["attempts"]), 3)
        self.assertEqual(len(set(work_dirs)), 1)

        ref1 = f"refs/aw/snapshots/{state['run_id']}/mret01-attempt1"
        ref2 = f"refs/aw/snapshots/{state['run_id']}/mret01-attempt2"
        self.assertEqual(final_item["attempts"][1].get("lane_snapshot_ref"), ref1)
        self.assertEqual(final_item["attempts"][2].get("lane_snapshot_ref"), ref2)
        snap1 = _git_checked(repo, "rev-parse", "--verify", ref1)
        snap2 = _git_checked(repo, "rev-parse", "--verify", ref2)
        for snap_sha, expected_head in ((snap1, heads[0]), (snap2, heads[1])):
            if snap_sha != expected_head:
                self.assertEqual(
                    _git_checked(repo, "rev-parse", f"{snap_sha}~1"), expected_head
                )
                self.assertIn(
                    " turn #",
                    _git_checked(repo, "log", "-1", "--format=%s", snap_sha),
                )
        self.assertNotEqual(heads[0], heads[1])

    def test_missing_prior_session_id_adopts_by_default_and_falls_back_when_opted_in(
        self,
    ) -> None:
        # Case A: resume_correction_session=False (default), prior_session_id=None -> adopts lane.
        repo_def, run_dir_def, state_def, _ = self._setup_run(
            oc_runipd, id6="def001", budget=2, resume_correction_session=False
        )
        log_def = run_dir_def / "logs" / "attempt.log"
        log_def.write_text("log\n", encoding="utf-8")
        dirs_def: list[str | None] = []
        sess_def: list[str | None] = []

        def turn_def(
            st: Any,
            rd: Any,
            itm: Any,
            plan_p: Any,
            prompt_p: Any,
            att_no: Any,
            **kw: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            dirs_def.append(kw.get("work_dir"))
            sess_def.append(kw.get("session_id") or kw.get("resume_session"))
            if len(dirs_def) == 1:
                return 1, None, log_def, ["cmd"]
            _write_outcome(rd, itm, disposition="executed")
            return 0, "fresh-sid", log_def, ["cmd"]

        with (
            _patch_host_launcher(oc_runipd, turn_def),
            mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
            mock.patch.object(oc_runipd, "driver_finalize", lambda *a, **k: (0, "ok")),
            mock.patch.object(
                oc_runipd, "assert_child_tool_identity", lambda *a, **k: None
            ),
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            rc_def = oc_runipd.run_queue(run_dir_def, retry_incomplete=False)

        self.assertEqual(rc_def, 0)
        st_def = oc_runipd.load_state(run_dir_def)
        att2_def = st_def["queue"][0]["attempts"][1]
        self.assertEqual(att2_def.get("fix_it_lane"), "resumed")
        self.assertEqual(att2_def.get("fix_it_session"), "fresh")
        self.assertEqual(dirs_def[0], dirs_def[1])
        self.assertIsNone(sess_def[1])
        ref_def = f"refs/aw/snapshots/{state_def['run_id']}/def001-attempt1"
        self.assertEqual(att2_def.get("lane_snapshot_ref"), ref_def)
        self.assertEqual(
            _git_run(repo_def, "rev-parse", "--verify", ref_def).returncode, 0
        )

        # Case B: resume_correction_session=True, prior_session_id=None -> falls back to _attempt2.
        repo_opt, run_dir_opt, state_opt, _ = self._setup_run(
            oc_runipd, id6="opt001", budget=2, resume_correction_session=True
        )
        log_opt = run_dir_opt / "logs" / "attempt.log"
        log_opt.write_text("log\n", encoding="utf-8")
        dirs_opt: list[str | None] = []
        prior_head_opt: list[str] = []
        opt_finalize_calls = [0]

        def turn_opt(
            st: Any,
            rd: Any,
            itm: Any,
            plan_p: Any,
            prompt_p: Any,
            att_no: Any,
            **kw: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            wd = kw.get("work_dir")
            dirs_opt.append(wd)
            assert wd is not None
            if len(dirs_opt) == 1:
                prior_head_opt.append(
                    _commit_file(Path(wd), "work.txt", "att1\n", "att1 commit")
                )
                _write_outcome(rd, itm, disposition="executed")
                return 0, None, log_opt, ["cmd"]
            _commit_file(Path(wd), "work.txt", "att2\n", "att2 commit")
            _write_outcome(rd, itm, disposition="executed")
            return 0, "fresh-sid", log_opt, ["cmd"]

        def opt_finalize(*args: Any, **kwargs: Any) -> tuple[int, str]:
            opt_finalize_calls[0] += 1
            if opt_finalize_calls[0] == 1:
                return 1, _RETRYABLE_PRETRANSITION_REFUSAL
            return 0, "ok"

        with (
            _patch_host_launcher(oc_runipd, turn_opt),
            mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
            mock.patch.object(oc_runipd, "driver_finalize", opt_finalize),
            mock.patch.object(
                oc_runipd, "assert_child_tool_identity", lambda *a, **k: None
            ),
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            rc_opt = oc_runipd.run_queue(run_dir_opt, retry_incomplete=False)

        self.assertEqual(rc_opt, 0)
        st_opt = oc_runipd.load_state(run_dir_opt)
        att1_opt, att2_opt = st_opt["queue"][0]["attempts"]
        self.assertTrue(str(att2_opt.get("fix_it_lane")).startswith("fresh:"))
        self.assertIn("missing prior session id", str(att2_opt.get("fix_it_lane")))
        self.assertNotEqual(dirs_opt[0], dirs_opt[1])
        self.assertIn("_attempt2", str(att2_opt.get("worktree_branch")))
        self.assertIsNone(att2_opt.get("lane_snapshot_ref"))
        # Prior lane branch tip untouched (beyond any trailing driver op: turn commit) and no snapshot ref created.
        opt_tip = _git_checked(repo_opt, "rev-parse", str(att1_opt["worktree_branch"]))
        if opt_tip != prior_head_opt[0]:
            self.assertEqual(
                _git_checked(repo_opt, "rev-parse", f"{opt_tip}~1"),
                prior_head_opt[0],
            )
            self.assertIn(
                " turn #",
                _git_checked(repo_opt, "log", "-1", "--format=%s", opt_tip),
            )
        self.assertEqual(
            _git_checked(repo_opt, "for-each-ref", "refs/aw/snapshots/"), ""
        )

    def test_non_retryable_lock_contention_and_exhausted_finalize_refusals_not_adopted(
        self,
    ) -> None:
        repo = _make_git_repo(self.root / "repo_refusal_classes")
        handle = worktree_lease.allocate_worktree(repo, "cls001")
        _commit_file(handle.path, "work.txt", "v1\n", "v1")
        run_dir = self.root / "run_refusal_classes"
        run_dir.mkdir(parents=True, exist_ok=True)
        pal = runner_shared.Palette(False)

        cases = [
            ("non-retryable", _NON_RETRYABLE_MISSING_RECEIPT_REFUSAL, 2, 0),
            ("lock-contention", _LOCK_CONTENTION_REFUSAL, 2, 0),
            ("exhausted", _RETRYABLE_PRETRANSITION_REFUSAL, 1, 1),
        ]
        for label, fin_msg, budget, prior_used in cases:
            with self.subTest(case=label):
                att1: dict[str, Any] = {
                    "number": 1,
                    "worktree": str(handle.path),
                    "worktree_branch": handle.branch,
                    "worktree_lane_id": handle.lane_id,
                    "worktree_base": handle.base_commit,
                    "session_id": "ses-1",
                }
                item: dict[str, Any] = {
                    "id6": "cls001",
                    "setid": "snpset",
                    "status": "substantially-complete",
                    runner_shared.FINALIZE_RETRY_COUNT_KEY: prior_used,
                    "attempts": [att1],
                }
                state: dict[str, Any] = {
                    "run_id": f"run-{label}",
                    "repo": str(repo),
                    "options": {"retry_budget": budget},
                    "queue": [item],
                }
                with mock.patch("sys.stderr", new_callable=io.StringIO):
                    disp = runner_shared.handle_finalize_refusal(
                        run_dir=run_dir,
                        state=state,
                        item=item,
                        attempt=att1,
                        fin_rc=1,
                        fin_msg=fin_msg,
                        disposition="substantially-complete",
                        host_labels=None,
                        save_state=lambda rd, st: None,
                        append_jsonl=lambda p, rec: None,
                    )
                self.assertFalse(att1.get("finalize_retry_scheduled"))
                att1["disposition"] = disp

                att2: dict[str, Any] = {"number": 2}
                item["attempts"].append(att2)
                res = runner_shared.try_adopt_fix_it_lane(
                    repo=repo,
                    run_dir=run_dir,
                    state=state,
                    item=item,
                    attempt=att2,
                    recovery=True,
                    pal=pal,
                    save_state=lambda rd, st: None,
                    append_jsonl=lambda p, rec: None,
                )
                self.assertIsNone(res)
                self.assertIsNone(att2.get("lane_snapshot_ref"))

        self.assertEqual(_git_checked(repo, "for-each-ref", "refs/aw/snapshots/"), "")

    def test_opted_in_resume_honors_session_invalidation_while_reusing_lane(
        self,
    ) -> None:
        repo = _make_git_repo(self.root / "repo_switch_inv")
        handle = worktree_lease.allocate_worktree(repo, "swi001")
        lane_head = _commit_file(handle.path, "work.txt", "v1\n", "v1")
        run_dir = self.root / "run_switch_inv"
        run_dir.mkdir(parents=True, exist_ok=True)
        pal = runner_shared.Palette(False)

        att1: dict[str, Any] = {
            "number": 1,
            "worktree": str(handle.path),
            "worktree_branch": handle.branch,
            "worktree_lane_id": handle.lane_id,
            "worktree_base": handle.base_commit,
            "session_id": "old-host-session",
            "session_invalidated_by_switch": True,
            "finalize_refused": _RETRYABLE_PRETRANSITION_REFUSAL,
            "finalize_retry_scheduled": True,
        }
        att2: dict[str, Any] = {"number": 2}
        item: dict[str, Any] = {
            "id6": "swi001",
            "setid": "snpset",
            "attempts": [att1, att2],
        }
        state: dict[str, Any] = {
            "run_id": "run-swi001",
            "repo": str(repo),
            "options": {"resume_correction_session": True},
            "queue": [item],
        }
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            res = runner_shared.try_adopt_fix_it_lane(
                repo=repo,
                run_dir=run_dir,
                state=state,
                item=item,
                attempt=att2,
                recovery=True,
                pal=pal,
                save_state=lambda rd, st: None,
                append_jsonl=lambda p, rec: None,
            )
        self.assertIsNotNone(res)
        assert res is not None
        wt_handle, work_dir, session_id, use_continue = res
        self.assertEqual(wt_handle.lane_id, "swi001")
        self.assertEqual(work_dir, str(handle.path))
        self.assertIsNone(session_id)
        self.assertFalse(use_continue)
        self.assertEqual(att2.get("fix_it_lane"), "resumed")
        self.assertEqual(att2.get("fix_it_session"), "fresh")
        self.assertEqual(
            att2.get("lane_snapshot_ref"),
            "refs/aw/snapshots/run-swi001/swi001-attempt1",
        )
        self.assertEqual(att2.get("lane_snapshot_head"), lane_head)

    def _run_fallback_scenario(
        self,
        *,
        id6: str,
        corrupt_fn: Any,
        expected_reason_substr: str,
        expect_preexisting_snapshot_ref: str | None = None,
        expect_preexisting_snapshot_sha: str | None = None,
    ) -> None:
        repo, run_dir, state, _item = self._setup_run(oc_runipd, id6=id6, budget=2)
        log_file = run_dir / "logs" / "attempt.log"
        log_file.write_text("log\n", encoding="utf-8")

        work_dirs: list[str | None] = []
        prior_branch_tip: list[str] = []
        prior_work_text = "prior attempt preserved content\n"
        finalize_calls = [0]

        def fake_turn(
            st: Any,
            rd: Any,
            itm: Any,
            plan_p: Any,
            prompt_p: Any,
            att_no: Any,
            **kw: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            wd = kw.get("work_dir")
            work_dirs.append(wd)
            assert wd is not None
            if len(work_dirs) == 1:
                head = _commit_file(
                    Path(wd), "work.txt", prior_work_text, "attempt 1 commit"
                )
                prior_branch_tip.append(head)
            else:
                _commit_file(
                    Path(wd), "work.txt", "attempt 2 fresh lane\n", "attempt 2 commit"
                )
            _write_outcome(rd, itm, disposition="executed")
            return 0, None, log_file, ["cmd"]

        def fake_finalize(*args: Any, **kwargs: Any) -> tuple[int, str]:
            finalize_calls[0] += 1
            if finalize_calls[0] == 1:
                assert work_dirs[0] is not None
                corrupt_fn(
                    repo, Path(work_dirs[0]), state["run_id"], id6, prior_branch_tip[0]
                )
                return 1, _RETRYABLE_PRETRANSITION_REFUSAL
            return 0, "ok"

        with (
            _patch_host_launcher(oc_runipd, fake_turn),
            mock.patch.object(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok")),
            mock.patch.object(oc_runipd, "driver_finalize", fake_finalize),
            mock.patch.object(
                oc_runipd, "assert_child_tool_identity", lambda *a, **k: None
            ),
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            rc = oc_runipd.run_queue(run_dir, retry_incomplete=False)

        self.assertEqual(rc, 0)
        final_state = oc_runipd.load_state(run_dir)
        final_item = final_state["queue"][0]
        self.assertEqual(final_item["status"], "executed")
        att1, att2 = final_item["attempts"]
        self.assertTrue(str(att2.get("fix_it_lane")).startswith("fresh:"))
        self.assertIn(expected_reason_substr, str(att2.get("fix_it_lane")))
        self.assertIsNone(att2.get("lane_snapshot_ref"))
        self.assertIsNone(att2.get("lane_snapshot_head"))
        self.assertNotEqual(work_dirs[0], work_dirs[1])
        self.assertIn("_attempt2", str(att2.get("worktree_branch")))

        # Prior lane branch tip was never mutated (beyond any trailing driver op: turn commit).
        if (
            _git_run(
                repo, "rev-parse", "--verify", str(att1["worktree_branch"])
            ).returncode
            == 0
        ):
            actual_tip = _git_checked(repo, "rev-parse", str(att1["worktree_branch"]))
            if actual_tip != prior_branch_tip[0]:
                self.assertEqual(
                    _git_checked(repo, "rev-parse", f"{actual_tip}~1"),
                    prior_branch_tip[0],
                )
                self.assertIn(
                    " turn #",
                    _git_checked(repo, "log", "-1", "--format=%s", actual_tip),
                )
        # Prior working tree file was never mutated if the directory still exists.
        prior_wt_path = Path(str(att1["worktree"]))
        if prior_wt_path.is_dir() and (prior_wt_path / "work.txt").is_file():
            self.assertEqual(
                (prior_wt_path / "work.txt").read_text(encoding="utf-8"),
                prior_work_text,
            )

        if expect_preexisting_snapshot_ref is not None:
            if expect_preexisting_snapshot_sha is not None:
                self.assertEqual(
                    _git_checked(
                        repo, "rev-parse", "--verify", expect_preexisting_snapshot_ref
                    ),
                    expect_preexisting_snapshot_sha,
                )
        else:
            self.assertEqual(
                _git_checked(repo, "for-each-ref", "refs/aw/snapshots/"), ""
            )

    def test_fallback_when_prior_lane_missing(self) -> None:
        def _remove_dir(repo: Path, wt: Path, run_id: str, id6: str, head: str) -> None:
            # Clears read-only bits on sealed 0444 lane-inputs files so Windows rmtree succeeds.
            worktree_lease.rmtree_with_nfs_retry(wt)

        self._run_fallback_scenario(
            id6="fbmis1",
            corrupt_fn=_remove_dir,
            expected_reason_substr="does not exist",
        )

    def test_fallback_when_prior_lane_unregistered(self) -> None:
        def _unregister(repo: Path, wt: Path, run_id: str, id6: str, head: str) -> None:
            _git_checked(repo, "worktree", "remove", "--force", str(wt))
            wt.mkdir(parents=True, exist_ok=True)
            (wt / "work.txt").write_text(
                "prior attempt preserved content\n", encoding="utf-8"
            )

        self._run_fallback_scenario(
            id6="fbunr1",
            corrupt_fn=_unregister,
            expected_reason_substr="not registered",
        )

    def test_fallback_when_prior_lane_owned_by_other_live_process(self) -> None:
        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            child_token = worktree_lease._process_start_token(child.pid)

            def _claim_by_child(
                repo: Path, wt: Path, run_id: str, id6: str, head: str
            ) -> None:
                owner_path = worktree_lease._owner_record_path(repo, id6)
                owner_path.parent.mkdir(parents=True, exist_ok=True)
                record = {
                    "lane_id": id6,
                    "host": socket.gethostname(),
                    "pid": child.pid,
                    "start_token": child_token,
                    "allocated_at": "2026-12-08T00:00:00Z",
                }
                owner_path.write_text(
                    json.dumps(record, indent=2) + "\n", encoding="utf-8"
                )

            self._run_fallback_scenario(
                id6="fbpid1",
                corrupt_fn=_claim_by_child,
                expected_reason_substr="not safe to adopt",
            )
        finally:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)

    def test_fallback_when_prior_lane_corrupted_git_file(self) -> None:
        def _corrupt_git_file(
            repo: Path, wt: Path, run_id: str, id6: str, head: str
        ) -> None:
            # Unlink first: Git on Windows marks .git hidden, rejecting open("w").
            git_file = wt / ".git"
            git_file.unlink()
            git_file.write_text("gitdir: /nonexistent/corrupt\n", encoding="utf-8")

        self._run_fallback_scenario(
            id6="fbcgf1",
            corrupt_fn=_corrupt_git_file,
            expected_reason_substr="failed health check",
        )

    def test_fallback_when_prior_lane_corrupted_head(self) -> None:
        def _corrupt_head(
            repo: Path, wt: Path, run_id: str, id6: str, head: str
        ) -> None:
            wt_gitdir = _resolve_worktree_git_dir(wt)
            (wt_gitdir / "HEAD").write_text(
                "ref: refs/heads/unborn-corrupt\n", encoding="utf-8"
            )

        self._run_fallback_scenario(
            id6="fbchd1",
            corrupt_fn=_corrupt_head,
            expected_reason_substr="failed health check",
        )

    def test_fallback_when_conflicting_snapshot_ref_preexists(self) -> None:
        pre_sha: list[str] = []
        pre_ref: list[str] = []

        def _precreate_conflicting_ref(
            repo: Path, wt: Path, run_id: str, id6: str, head: str
        ) -> None:
            main_head = _git_checked(repo, "rev-parse", "main")
            self.assertNotEqual(main_head, head)
            ref_name = worktree_lease.lane_snapshot_ref_name(run_id, id6, 1)
            _git_checked(repo, "update-ref", ref_name, main_head)
            pre_sha.append(main_head)
            pre_ref.append(ref_name)

        self._run_fallback_scenario(
            id6="fbcfl1",
            corrupt_fn=_precreate_conflicting_ref,
            expected_reason_substr="failed to create lane snapshot ref",
            expect_preexisting_snapshot_ref="refs/aw/snapshots/run-fbcfl1/fbcfl1-attempt1",
            expect_preexisting_snapshot_sha=None,  # checked explicitly below
        )
        # Verify the pre-existing snapshot ref was NOT overwritten.
        repo = self.root / f"repo_{oc_runipd.__name__}_fbcfl1"
        self.assertEqual(
            _git_checked(repo, "rev-parse", "--verify", pre_ref[0]), pre_sha[0]
        )


if __name__ == "__main__":
    unittest.main()

"""Tests for closing a backlog item whose carriers are already complete (IPD 53kiy-buw79, Set gradfix).

Covers:
- E-02: Unit tests for backlog_item_already_complete predicate.
- E-05: Matrix across both hosts:
  (a) every IPD carrier executed: item closed done, agent never called, backlog-already-complete event present, queue executed;
      run once with --no-isolate-worktree and once with isolation on (assert shared checkout clean before integration, commit lands).
  (b) one carrier pending: agent called and item graduates as today.
  (c) every carrier retired (superseded/): NOT closed, dispatched as today.
  (d) one executed and one superseded carrier: NOT closed.
  (e) one executed IPD carrier plus an approved (not implemented) spec carrier: NOT closed.
  (f) Blocks-Release: rel001 item whose executed carrier carries the same gate: closed through predicate.
  (g) Blocks-Release item whose executed carrier carries NO gate: not closed, agent never called, queue fail-gate with needs_input=True.
  (h) backlog_graduate_count returns no finding for (a)'s tree and still refuses an item with zero carriers that produced nothing.
  (i) post-turn route of E-04 (b): fake agent invoked, item becomes complete during turn, ends in done/, never graduated/.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_meta, production_checks, runner_shared
from agent_workflows.runners import oc as oc_runipd
from tests.record_builder import RecordBuilder, assert_field
from tests.test_backlog_production import (
    _HOSTS,
    _patch_host_agent,
)


def _make_test_repo(path: Path) -> Path:
    from tests.repo_template import copy_template_repo

    copy_template_repo(path)
    (path / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n",
        encoding="utf-8",
    )
    (path / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    RecordBuilder(path).release(
        version="1.0.0",
        id6="rel001",
        when="2026-09-01",
        set="rel001",
        order=1,
        slug="v1",
        status="planned",
    )
    subprocess.run(["git", "add", "."], cwd=path, check=True)
    subprocess.run(["git", "commit", "-qm", "initial commit"], cwd=path, check=True)
    return path


def _write_backlog_item(
    repo: Path,
    *,
    id6: str,
    status: str = "open",
    summary: str = "Test backlog item",
    slug: str = "test-item",
    gate: str | None = None,
    work_kind: str = "feature",
    priority: str = "high",
    setid: str | None = None,
) -> Path:
    eff_set = id6 if setid is None else setid
    extra: dict[str, str] = {}
    if gate:
        extra["blocks_release"] = gate
    out = RecordBuilder(repo).backlog(
        id6=id6,
        status=status,
        set=eff_set,
        order=1,
        slug=slug,
        priority=priority,
        work_kind=work_kind,
        summary=summary,
        when="2026-09-27",
        history=[f"- 2026-09-27 {status} (tester): created item"],
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _write_conforming_plan(
    repo: Path,
    *,
    id6: str,
    backlog_id6: str | None = "bkl001",
    spec_id6: str | None = None,
    setid: str = "demo",
    order: int = 1,
    status: str | None = None,
    gate: str | None = None,
    scope_paths: str = "README.md",
    dependencies: str = "none",
    bucket: str = "pending",
) -> Path:
    eff_status = status
    if eff_status is None:
        eff_status = (
            bucket
            if bucket in ("executed", "superseded", "not-executed", "reusable")
            else "to-review"
        )
    extra: dict[str, str] = {}
    if backlog_id6:
        extra["from_backlog"] = backlog_id6
    if spec_id6:
        extra["from_spec"] = spec_id6
    if gate:
        extra["blocks_release"] = gate
    plan_body = (
        f"## Goal\n\nTest goal for plan {id6}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        "- [ ] E-01 Work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "None.\n\n"
        "## Findings\n\n"
        "None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01 do work.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "None.\n\n"
        "## Scope check\n\n"
        "- None.\n\n"
        "## Required tests / validation\n\n"
        "- None.\n\n"
        "## Spec / documentation sync\n\n"
        "- None.\n\n"
        "## Open questions\n\n"
        "- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    out = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Test Plan {id6}",
        when="2026-09-27",
        slug="test-plan",
        status=eff_status,
        disposition=bucket,
        set=setid,
        order=order,
        scope_paths=scope_paths,
        item_dependencies=dependencies,
        priority="high",
        work_kind="feature",
        author="tester",
        history=[f"- 2026-09-27 {eff_status} (tester): created"],
        raw_fields={
            "Concern": f"Test concern for plan {id6}.",
            "Scope": f"Test scope for plan {id6}.",
        },
        body=plan_body,
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _mark_plan_executed(repo: Path, id6: str, src: Path) -> Path:
    exec_dir = repo / ".aw" / "records" / "plans" / "executed"
    exec_dir.mkdir(parents=True, exist_ok=True)
    dest = exec_dir / src.name
    shutil.move(str(src), str(dest))
    ctx = artifact_meta.legacy_context(repo)
    st = artifact_meta.read(id6, project_context=ctx)
    cur = st.fields["status"]
    if cur == "to-review":
        artifact_meta.append(
            id6,
            [
                {"op": "transition", "from": "to-review", "to": "reviewed"},
            ],
            project_context=ctx,
            actor={"tool": "test"},
            dry_run=False,
        )
        cur = "reviewed"
    if cur == "reviewed":
        artifact_meta.append(
            id6,
            [
                {"op": "transition", "from": "reviewed", "to": "approved"},
                {"op": "set", "fields": {"approval": "2026-09-27, test approved"}},
            ],
            project_context=ctx,
            actor={"tool": "test"},
            dry_run=False,
        )
        cur = "approved"
    artifact_meta.append(
        id6,
        [
            {
                "op": "transition",
                "from": cur,
                "to": "executed",
                "path": f"plans/executed/{src.name}",
            },
            {
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
            {"op": "unset", "fields": ["approval"]},
        ],
        project_context=ctx,
        actor={"tool": "test"},
        dry_run=False,
    )
    return dest


class TestBacklogAlreadyCompleteUnitE02(unittest.TestCase):
    """Direct unit tests for backlog_item_already_complete predicate (E-02, V-02)."""

    def test_predicate_states(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))

            # 1. Item with only executed IPD carriers -> COMPLETE
            _write_backlog_item(repo, id6="bklcmp", status="open")
            _write_conforming_plan(
                repo, id6="plnc01", backlog_id6="bklcmp", bucket="executed"
            )
            res_cmp = runner_shared.backlog_item_already_complete(repo, "bklcmp")
            self.assertEqual(res_cmp.status, "COMPLETE")
            self.assertTrue(res_cmp.is_complete)
            self.assertIsNotNone(res_cmp.evidence)
            self.assertTrue(any("plnc01" in c for c in res_cmp.carriers))

            # 2. Item with one pending carrier -> NOT_COMPLETE
            _write_backlog_item(repo, id6="bklpnd", status="open")
            _write_conforming_plan(
                repo, id6="plnp01", backlog_id6="bklpnd", bucket="pending"
            )
            res_pnd = runner_shared.backlog_item_already_complete(repo, "bklpnd")
            self.assertEqual(res_pnd.status, "NOT_COMPLETE")
            self.assertFalse(res_pnd.is_complete)
            self.assertIn("IPD carrier(s) not executed", res_pnd.reason)

            # 3. Item with all carriers retired (superseded) -> NOT_COMPLETE
            _write_backlog_item(repo, id6="bklret", status="open")
            _write_conforming_plan(
                repo, id6="plnr01", backlog_id6="bklret", bucket="superseded"
            )
            res_ret = runner_shared.backlog_item_already_complete(repo, "bklret")
            self.assertEqual(res_ret.status, "NOT_COMPLETE")
            self.assertFalse(res_ret.is_complete)
            self.assertIn("IPD carrier(s) not executed", res_ret.reason)

            # 4. Item with mixed executed and superseded carriers -> NOT_COMPLETE
            _write_backlog_item(repo, id6="bklmix", status="open")
            _write_conforming_plan(
                repo, id6="plnm01", backlog_id6="bklmix", bucket="executed"
            )
            _write_conforming_plan(
                repo, id6="plnm02", backlog_id6="bklmix", bucket="superseded"
            )
            res_mix = runner_shared.backlog_item_already_complete(repo, "bklmix")
            self.assertEqual(res_mix.status, "NOT_COMPLETE")
            self.assertFalse(res_mix.is_complete)
            self.assertIn("IPD carrier(s) not executed", res_mix.reason)

            # 5. Item with executed IPD plus approved (not implemented) spec carrier -> NOT_COMPLETE
            _write_backlog_item(repo, id6="bklspc", status="open")
            _write_conforming_plan(
                repo, id6="plns01", backlog_id6="bklspc", bucket="executed"
            )
            RecordBuilder(repo).spec(
                id6="spc001",
                status="approved",
                from_backlog="bklspc",
                when="2026-09-01",
                slug="test",
                author="tester",
                title="Test Spec spc001",
                history=["- 2026-09-01 approved (tester): created."],
            )
            res_spc = runner_shared.backlog_item_already_complete(repo, "bklspc")
            self.assertEqual(res_spc.status, "NOT_COMPLETE")
            self.assertFalse(res_spc.is_complete)
            self.assertIn("spec carrier(s) not implemented", res_spc.reason)

            # 6. Item with only non-IPD carriers (spec only) -> NO_IPD_CARRIER
            _write_backlog_item(repo, id6="bklnip", status="open")
            RecordBuilder(repo).spec(
                id6="spc002",
                status="implemented",
                from_backlog="bklnip",
                when="2026-09-01",
                slug="test",
                author="tester",
                title="Test Spec spc002",
                history=["- 2026-09-01 implemented (tester): created."],
            )
            res_noipd = runner_shared.backlog_item_already_complete(repo, "bklnip")
            self.assertEqual(res_noipd.status, "NO_IPD_CARRIER")
            self.assertFalse(res_noipd.is_complete)

            # 7. Item with no carriers at all -> NO_IPD_CARRIER
            _write_backlog_item(repo, id6="bklnon", status="open")
            res_none = runner_shared.backlog_item_already_complete(repo, "bklnon")
            self.assertEqual(res_none.status, "NO_IPD_CARRIER")
            self.assertFalse(res_none.is_complete)

    def test_close_already_complete_backlog_item_teardown_refused_preserves_lane_and_records_reason_and_inventory(
        self,
    ) -> None:
        # 1. Unclassified lane content branch (decision.error is None, decision.reason == decision.inventory.reason)
        with tempfile.TemporaryDirectory() as td1:
            repo = _make_test_repo(Path(td1))
            _write_backlog_item(repo, id6="bklt01", status="open")
            _write_conforming_plan(
                repo, id6="plnt01", backlog_id6="bklt01", bucket="executed"
            )
            (repo / ".gitignore").write_text(
                ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "setup fixtures"],
                cwd=repo,
                check=True,
            )

            run_dir = repo / ".aw" / "records" / "runs" / "run-unit-01"
            run_dir.mkdir(parents=True, exist_ok=True)
            state = {"run_id": "run-unit-01", "options": {}}
            item = {
                "id6": "bklt01",
                "position": 1,
                "action": "plan",
                "status": "running",
            }
            comp = runner_shared.backlog_item_already_complete(repo, "bklt01")

            wt_handle = oc_runipd.allocate_isolation_worktree(repo, "bklt01")
            untracked_file = Path(wt_handle.path) / "untracked_residue.txt"
            untracked_file.write_text("keep me\n", encoding="utf-8")

            res = runner_shared._close_already_complete_backlog_item(
                repo,
                item,
                state,
                run_dir,
                comp,
                wt_handle=wt_handle,
                isolate=True,
                run_checked=oc_runipd.run_checked,
                host_labels=runner_shared.OC_HOST_LABELS,
                save_state=lambda _r, _s: None,
                integrate_review_lane_branch=oc_runipd.integrate_review_lane_branch,
            )
            self.assertTrue(res)
            bkl_files = list(
                repo.glob(".aw/records/backlog/**/2026*bklt01*.backlog.md")
            )
            self.assertEqual(len(bkl_files), 1)
            self.assertIn("/done/", str(bkl_files[0]).replace("\\", "/"))

            self.assertTrue(Path(wt_handle.path).is_dir())
            self.assertTrue(untracked_file.is_file())

            self.assertEqual(item["preserved_worktree"], str(wt_handle.path))
            self.assertEqual(item["preserved_branch"], wt_handle.branch)
            self.assertTrue(
                item["preserved_reason"].startswith(
                    "teardown refused: the lane holds content the driver cannot account for:"
                )
            )
            self.assertIn("untracked_residue.txt", item["preserved_reason"])
            self.assertEqual(
                item["preserved_retention_reasons"], ["unknown-untracked-file"]
            )

            events = [
                json.loads(line)
                for line in (run_dir / "events.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line
            ]
            pres_events = [e for e in events if e.get("event") == "worktree-preserved"]
            self.assertEqual(len(pres_events), 1)
            pres_evt = pres_events[0]
            self.assertEqual(pres_evt["reason"], item["preserved_reason"])
            self.assertEqual(pres_evt["retention_reasons"], ["unknown-untracked-file"])
            self.assertEqual(pres_evt["unknown_untracked"], ["untracked_residue.txt"])
            self.assertTrue(pres_evt["inventory_readable"])

        # 2. Authorized-teardown failure branch (decision.error is not None, decision.reason == f"teardown was authorized but failed: {decision.error}")
        with tempfile.TemporaryDirectory() as td2:
            repo2 = _make_test_repo(Path(td2))
            _write_backlog_item(repo2, id6="bklt02", status="open")
            _write_conforming_plan(
                repo2, id6="plnt02", backlog_id6="bklt02", bucket="executed"
            )
            (repo2 / ".gitignore").write_text(
                ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "-A"], cwd=repo2, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "setup fixtures"],
                cwd=repo2,
                check=True,
            )

            run_dir2 = repo2 / ".aw" / "records" / "runs" / "run-unit-02"
            run_dir2.mkdir(parents=True, exist_ok=True)
            state2 = {"run_id": "run-unit-02", "options": {}}
            item2 = {
                "id6": "bklt02",
                "position": 1,
                "action": "plan",
                "status": "running",
            }
            comp2 = runner_shared.backlog_item_already_complete(repo2, "bklt02")

            wt_handle2 = oc_runipd.allocate_isolation_worktree(repo2, "bklt02")

            with mock.patch(
                "agent_workflows.runner_shared.teardown_isolation_worktree",
                side_effect=RuntimeError("simulated worktree teardown error"),
            ):
                res2 = runner_shared._close_already_complete_backlog_item(
                    repo2,
                    item2,
                    state2,
                    run_dir2,
                    comp2,
                    wt_handle=wt_handle2,
                    isolate=True,
                    run_checked=oc_runipd.run_checked,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    save_state=lambda _r, _s: None,
                    integrate_review_lane_branch=oc_runipd.integrate_review_lane_branch,
                )
            self.assertTrue(res2)
            expected_reason = "teardown refused: teardown was authorized but failed: RuntimeError: simulated worktree teardown error"
            self.assertEqual(item2["preserved_reason"], expected_reason)
            self.assertEqual(item2["preserved_retention_reasons"], [])

            events2 = [
                json.loads(line)
                for line in (run_dir2 / "events.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line
            ]
            pres_events2 = [
                e for e in events2 if e.get("event") == "worktree-preserved"
            ]
            self.assertEqual(len(pres_events2), 1)
            pres_evt2 = pres_events2[0]
            self.assertEqual(pres_evt2["reason"], expected_reason)
            self.assertTrue(pres_evt2["inventory_readable"])


class TestBacklogAlreadyCompleteIntegrationE05(unittest.TestCase):
    """Spec runner integration matrix on both hosts (E-05)."""

    def test_case_a_no_isolate_worktree(self):
        """Case (a): every IPD carrier executed; item closed done, agent never called,
        backlog-already-complete event present, queue executed (no-isolate-worktree mode).
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(repo, id6="bkla01", status="open")
                    _write_conforming_plan(
                        repo, id6="plna01", backlog_id6="bkla01", bucket="executed"
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-a-nois"
                    cmd = [
                        "start",
                        "bkla01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(*args, **kwargs):
                        agent_calls.append(args)
                        return 0, "session", run_dir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent should never be called
                    self.assertEqual(len(agent_calls), 0)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "executed")
                    self.assertEqual(item["attempts"][0]["disposition"], "executed")

                    # Backlog item must be in done/
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/2026*bkla01*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/done/", str(bkl_files[0]).replace("\\", "/"))
                    assert_field(bkl_files[0], "status", "done")

                    # backlog-already-complete event present
                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text("utf-8")
                        .splitlines()
                        if line.strip()
                    ]
                    evt = [
                        e
                        for e in events
                        if e.get("event") == "backlog-already-complete"
                    ]
                    self.assertEqual(len(evt), 1)
                    self.assertEqual(evt[0]["id6"], "bkla01")
                    self.assertTrue(any("plna01" in c for c in evt[0]["carriers"]))

    def test_case_a_with_isolate_worktree(self):
        """Case (a) with isolation: shared checkout git status is empty before integration,
        close arrives on main as a commit, agent never called.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(
                        repo,
                        id6="bkla02",
                        status="open",
                        summary="Test backlog item for already complete closure",
                    )
                    _write_conforming_plan(
                        repo, id6="plna02", backlog_id6="bkla02", bucket="executed"
                    )
                    (repo / ".gitignore").write_text(
                        ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n",
                        encoding="utf-8",
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    head_before = subprocess.check_output(
                        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
                    ).strip()

                    run_id = f"run-{host_label}-case-a-is"
                    cmd = [
                        "start",
                        "bkla02",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(*args, **kwargs):
                        agent_calls.append(args)
                        return 0, "session", run_dir / "log.txt", ["cmd"]

                    status_before_integration = []
                    real_integrate = mod.integrate_review_lane_branch

                    def spy_integrate(r, handle, id6_arg):
                        st = subprocess.check_output(
                            ["git", "status", "--porcelain"], cwd=r, text=True
                        ).strip()
                        status_before_integration.append(st)
                        return real_integrate(r, handle, id6_arg)

                    with _patch_host_agent(mod, fake_agent), mock.patch.object(
                        mod, "integrate_review_lane_branch", spy_integrate
                    ):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent should never be called
                    self.assertEqual(len(agent_calls), 0)

                    # Shared checkout porcelain status was clean before integration
                    self.assertEqual(len(status_before_integration), 1)
                    self.assertEqual(status_before_integration[0], "")

                    # Head moved forward with commit on main
                    head_after = subprocess.check_output(
                        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
                    ).strip()
                    self.assertNotEqual(head_before, head_after)

                    # Backlog item must be in done/ on main
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/2026*bkla02*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/done/", str(bkl_files[0]).replace("\\", "/"))

                    # Assert backlog transition commit, event, show, clean porcelain, and lane teardown
                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    tx_commit = item["attempts"][0].get("backlog_transition_commit")
                    self.assertTrue(tx_commit)
                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                        if line.strip()
                    ]
                    tx_events = [
                        e
                        for e in events
                        if e.get("event") == "backlog-transition-committed"
                    ]
                    self.assertEqual(len(tx_events), 1)
                    self.assertEqual(tx_events[0]["commit"], tx_commit)
                    self.assertNotIn("preserved_worktree", item)
                    rc_anc = subprocess.run(
                        ["git", "merge-base", "--is-ancestor", tx_commit, "HEAD"],
                        cwd=repo,
                    ).returncode
                    self.assertEqual(rc_anc, 0)
                    show_out = subprocess.check_output(
                        [
                            "git",
                            "show",
                            "--name-status",
                            "-M",
                            "--format=%s",
                            tx_commit,
                        ],
                        cwd=repo,
                        text=True,
                    )
                    show_lines = [
                        line.strip() for line in show_out.splitlines() if line.strip()
                    ]
                    self.assertEqual(
                        show_lines[0], "transition(backlog): move bkla02 -> done"
                    )
                    r_lines = [line for line in show_lines[1:] if line.startswith("R")]
                    self.assertEqual(len(r_lines), 1)
                    self.assertIn("backlog/open/", r_lines[0])
                    self.assertIn("backlog/done/", r_lines[0])
                    st = subprocess.check_output(
                        ["git", "status", "--porcelain"], cwd=repo, text=True
                    )
                    self.assertNotIn("bkla02", st)

    def test_case_b_one_carrier_pending(self):
        """Case (b): one carrier pending: agent called and item graduates as today."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(repo, id6="bklb01", status="open")
                    _write_conforming_plan(
                        repo, id6="plnb01", backlog_id6="bklb01", bucket="pending"
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-b"
                    cmd = [
                        "start",
                        "bklb01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        agent_calls.append(item["id6"])
                        # Write a conforming plan so graduation succeeds
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="plnb02", backlog_id6="bklb01"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent WAS called
                    self.assertEqual(len(agent_calls), 1)

                    # Item graduated
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/2026*bklb01*.backlog.md")
                    )
                    self.assertIn("/graduated/", str(bkl_files[0]).replace("\\", "/"))

    def test_case_c_every_carrier_retired(self):
        """Case (c): every carrier retired (superseded/): item NOT closed, dispatched as today."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(repo, id6="bklc01", status="open")
                    _write_conforming_plan(
                        repo, id6="plnc01", backlog_id6="bklc01", bucket="superseded"
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-c"
                    cmd = [
                        "start",
                        "bklc01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(state, rdir, item, *args, **kwargs):
                        agent_calls.append(item["id6"])
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent WAS called because item was not closed at dispatch
                    self.assertEqual(len(agent_calls), 1)

    def test_case_d_mixed_executed_and_superseded(self):
        """Case (d): one executed and one superseded carrier: NOT closed."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(repo, id6="bkld01", status="open")
                    _write_conforming_plan(
                        repo, id6="plnd01", backlog_id6="bkld01", bucket="executed"
                    )
                    _write_conforming_plan(
                        repo, id6="plnd02", backlog_id6="bkld01", bucket="superseded"
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-d"
                    cmd = [
                        "start",
                        "bkld01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(state, rdir, item, *args, **kwargs):
                        agent_calls.append(item["id6"])
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent WAS called
                    self.assertEqual(len(agent_calls), 1)

    def test_case_e_executed_ipd_plus_approved_spec(self):
        """Case (e): one executed IPD carrier plus an approved (not implemented) spec carrier: NOT closed."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(repo, id6="bkle01", status="open")
                    _write_conforming_plan(
                        repo, id6="plne01", backlog_id6="bkle01", bucket="executed"
                    )
                    RecordBuilder(repo).spec(
                        id6="spce01",
                        status="approved",
                        from_backlog="bkle01",
                        when="2026-09-01",
                        slug="test",
                        author="tester",
                        title="Test Spec spce01",
                        history=["- 2026-09-01 approved (tester): created."],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-e"
                    cmd = [
                        "start",
                        "bkle01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(state, rdir, item, *args, **kwargs):
                        agent_calls.append(item["id6"])
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent WAS called
                    self.assertEqual(len(agent_calls), 1)

    def test_case_f_gated_item_matching_gate(self):
        """Case (f): Blocks-Release: rel001 item whose executed carrier carries the same gate:
        closed through the predicate.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(
                        repo, id6="bklf01", status="open", gate="rel001"
                    )
                    _write_conforming_plan(
                        repo,
                        id6="plnf01",
                        backlog_id6="bklf01",
                        bucket="executed",
                        gate="rel001",
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-f"
                    cmd = [
                        "start",
                        "bklf01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(*args, **kwargs):
                        agent_calls.append(args)
                        return 0, "session", run_dir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent should never be called
                    self.assertEqual(len(agent_calls), 0)

                    # Item closed done
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/2026*bklf01*.backlog.md")
                    )
                    self.assertIn("/done/", str(bkl_files[0]).replace("\\", "/"))

    def test_case_g_gated_item_no_gate_on_carrier(self):
        """Case (g): Blocks-Release item whose executed carrier carries NO gate and no other
        route satisfies it: not closed, agent never called, queue fail-gate with needs_input=True.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(
                        repo, id6="bklg01", status="open", gate="rel001"
                    )
                    # Carrier has NO gate
                    _write_conforming_plan(
                        repo,
                        id6="plng01",
                        backlog_id6="bklg01",
                        bucket="executed",
                        gate=None,
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-g"
                    cmd = [
                        "start",
                        "bklg01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    agent_calls = []

                    def fake_agent(*args, **kwargs):
                        agent_calls.append(args)
                        return 0, "session", run_dir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Agent should never be called
                    self.assertEqual(len(agent_calls), 0)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    self.assertTrue(item.get("needs_input"))
                    self.assertIn("refusal", item)

                    # Item file still in open/
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/2026*bklg01*.backlog.md")
                    )
                    self.assertIn("/open/", str(bkl_files[0]).replace("\\", "/"))

    def test_case_h_backlog_graduate_count(self):
        """Case (h): backlog_graduate_count returns no finding for (a)'s tree and
        still refuses an item with zero carriers that produced nothing.
        """
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))

            # Tree (a): item with executed plan carrier, 0 new plans produced
            _write_backlog_item(repo, id6="bklh01", status="open")
            _write_conforming_plan(
                repo, id6="plnh01", backlog_id6="bklh01", bucket="executed"
            )
            findings_a = production_checks.backlog_graduate_count(
                repo, "bklh01", {"plnh01"}
            )
            self.assertEqual(findings_a, [])

            # Item with zero carriers that produced nothing -> refuses
            _write_backlog_item(repo, id6="bklh02", status="open")
            findings_zero = production_checks.backlog_graduate_count(
                repo, "bklh02", set()
            )
            self.assertEqual(len(findings_zero), 1)
            self.assertEqual(findings_zero[0][0], "BACKLOG-GRADUATE-COUNT")
            self.assertIn("produced 0 linked IPDs", findings_zero[0][2])

    def test_case_i_post_turn_route(self):
        """Case (i): post-turn route of E-04 (b): item becomes COMPLETE during turn,
        ends in done/, never graduated/.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(repo, id6="bkli01", status="open")
                    # Starts pending, so dispatch check sees NOT_COMPLETE
                    p_path = _write_conforming_plan(
                        repo, id6="plni01", backlog_id6="bkli01", bucket="pending"
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-i"
                    cmd = [
                        "start",
                        "bkli01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        # Carrier becomes executed during turn (e.g. concurrent or completed carrier move)
                        _mark_plan_executed(repo, "plni01", p_path)
                        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                        subprocess.run(
                            ["git", "commit", "-qm", "carrier executed"],
                            cwd=repo,
                            check=True,
                        )
                        # Produced 0 new plans
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    # Item must end in done/, never graduated/
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/2026*bkli01*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/done/", str(bkl_files[0]).replace("\\", "/"))
                    self.assertNotIn(
                        "/graduated/", str(bkl_files[0]).replace("\\", "/")
                    )

    def test_case_j_isolated_post_turn_route_teardown_refused_preserves_lane(
        self,
    ) -> None:
        """Case (j): isolated post-turn route when teardown is refused preserves lane and records reason/inventory."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog_item(repo, id6="bklj01", status="open")
                    p_path = _write_conforming_plan(
                        repo, id6="plnj01", backlog_id6="bklj01", bucket="pending"
                    )
                    (repo / ".gitignore").write_text(
                        ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n",
                        encoding="utf-8",
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "setup fixtures"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-case-j"
                    cmd = [
                        "start",
                        "bklj01",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(
                        buf
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = Path(kwargs["work_dir"])
                        source = (
                            work_dir
                            / ".aw"
                            / "records"
                            / "plans"
                            / "pending"
                            / p_path.name
                        )
                        _mark_plan_executed(work_dir, "plnj01", source)
                        subprocess.run(["git", "add", "-A"], cwd=work_dir, check=True)
                        subprocess.run(
                            ["git", "commit", "-qm", "carrier executed in lane"],
                            cwd=work_dir,
                            check=True,
                        )
                        (work_dir / "agent_scratch.txt").write_text(
                            "unclassified work\n", encoding="utf-8"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with contextlib.redirect_stdout(
                            buf
                        ), contextlib.redirect_stderr(buf):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    self.assertEqual(state["queue"][0]["status"], "executed")

                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/2026*bklj01*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/done/", str(bkl_files[0]).replace("\\", "/"))

                    pres_wt = state["queue"][0].get("preserved_worktree")
                    self.assertIsNotNone(pres_wt)
                    lane_dir = Path(str(pres_wt))
                    self.assertTrue(lane_dir.is_dir())
                    self.assertTrue((lane_dir / "agent_scratch.txt").is_file())

                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                        if line
                    ]
                    bkl_complete_events = [
                        e
                        for e in events
                        if e.get("id6") == "bklj01"
                        and e.get("event") == "backlog-already-complete"
                    ]
                    self.assertEqual(len(bkl_complete_events), 1)

                    pres_events = [
                        e
                        for e in events
                        if e.get("id6") == "bklj01"
                        and e.get("event") == "worktree-preserved"
                    ]
                    self.assertEqual(len(pres_events), 1)
                    pres_evt = pres_events[0]
                    self.assertTrue(
                        pres_evt["reason"].startswith(
                            "teardown refused: the lane holds content the driver cannot account for:"
                        )
                    )
                    self.assertIn("agent_scratch.txt", pres_evt["reason"])
                    self.assertEqual(
                        pres_evt["retention_reasons"],
                        ["unknown-untracked-file"],
                    )
                    self.assertEqual(
                        pres_evt["unknown_untracked"],
                        ["agent_scratch.txt"],
                    )

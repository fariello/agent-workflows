"""Behavioral tests for the shared zero-agent deterministic closeout engine (plan 17kad-cid50, backlog 24nub-wum69).

Verifies every eligibility arm, replacement-graph rule, commit mode, cascade, lifecycle policy
interaction, worker-role refusal, and zero-LLM/zero-agent/zero-network invariant in
``agent_workflows/autoclose.py`` using real files, metadata logs, and git commits (zero source
inspection, per GUIDING_PRINCIPLES.md P16).
"""

from __future__ import annotations

import json
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import artifact_meta, autoclose, config
from tests import support
from tests.record_builder import RecordBuilder


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n.aw/records/history.jsonl\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "src.txt").write_text("seed\n", encoding="utf-8")
    RecordBuilder(repo).release(
        version="1.0.0",
        id6="rel001",
        when="2026-12-01",
        set="rel001",
        order=1,
        slug="v1",
        status="planned",
    )
    RecordBuilder(repo).release(
        version="2.0.0",
        id6="rel002",
        when="2026-12-01",
        set="rel002",
        order=1,
        slug="v2",
        status="planned",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "initial commit")
    return repo


def _commit_all(repo: Path, msg: str = "seed fixtures") -> str:
    _git(repo, "add", ".aw")
    _git(repo, "commit", "-qm", msg)
    return _git(repo, "rev-parse", "HEAD")


def _write_project_json(repo: Path, data: dict[str, Any]) -> None:
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def _make_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    order: int = 1,
    slug: str = "plan",
    bucket: str = "executed",
    status: str | None = None,
    from_backlog: str | None = None,
    from_spec: str | None = None,
    blocks_release: str | None = None,
    supersedes: str | None = None,
    split_from: str | None = None,
    plan_role: str | None = None,
    body: str | None = None,
) -> Path:
    eff_status = status or (
        bucket if bucket in ("executed", "superseded", "not-executed") else "approved"
    )
    extra: dict[str, Any] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if from_spec is not None:
        extra["from_spec"] = from_spec
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if supersedes is not None:
        extra["supersedes"] = supersedes
    if split_from is not None:
        extra["split_from"] = split_from
    if plan_role is not None:
        extra["plan_role"] = plan_role
    if body is not None:
        extra["body"] = body
    out = RecordBuilder(repo).plan(
        title=f"Plan {id6}",
        when="2026-12-10",
        id6=id6,
        set=set_id,
        order=order,
        slug=slug,
        status=eff_status,
        disposition=bucket,
        scope_paths="src.txt",
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _make_backlog(
    repo: Path,
    *,
    id6: str,
    status: str = "graduated",
    slug: str = "item",
    blocks_release: str | None = None,
    graduated_to: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if graduated_to is not None:
        extra["graduated_to"] = graduated_to
    out = RecordBuilder(repo).backlog(
        id6=id6,
        set=id6,
        order=1,
        slug=slug,
        status=status,
        summary=f"Backlog {id6}",
        when="2026-12-10",
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _make_spec(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    slug: str = "spec",
    from_backlog: str | None = None,
    graduated_to: str | None = None,
    body: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if graduated_to is not None:
        extra["graduated_to"] = graduated_to
    if body is not None:
        extra["body"] = body
    out = RecordBuilder(repo).spec(
        title=f"Spec {id6}",
        when="2026-12-10",
        id6=id6,
        set=id6,
        order=1,
        slug=slug,
        status=status,
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _traceable_plan_body(spec_id6: str, req_ids: list[str], ac_ids: list[str]) -> str:
    req_cite = ", ".join(f"`{spec_id6}` `{r}`" for r in req_ids)
    ac_cite = ", ".join(f"`{spec_id6}` `{a}`" for a in ac_ids)
    return "\n".join(
        [
            "## Goal",
            "",
            f"Implement requirements for {spec_id6}.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            f"- [x] E-01 Implement {req_cite}",
            "  - Depends on: none",
            "  - Expected outcome: implemented.",
            "  - Execution state: performed",
            "",
            "## Validation and cross-check (verify before reporting done)",
            "",
            f"- [x] V-01 validates E-01 ({ac_cite})",
            "  - Required evidence: paste passing output.",
            "  - Observed evidence: passed.",
            "  - Result: pass",
            "",
        ]
    )


class TestParentDiscoveryAndCarrierGraph(unittest.TestCase):
    """Covers E-01 / V-01: parent discovery and carrier-replacement BFS predicates."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_ac_graph_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_repo(Path(self._tmp.name))

    @pytest.mark.core
    def test_discover_parent_targets_from_links_and_graduated_to(self) -> None:
        _make_backlog(self.repo, id6="bkl001", status="graduated")
        _make_backlog(self.repo, id6="bkl002", status="open", graduated_to="setalpha")
        _make_backlog(self.repo, id6="bkl003", status="done", graduated_to="setalpha")
        _make_spec(self.repo, id6="spc001", status="approved")
        _make_spec(
            self.repo, id6="spc002", status="implementing", graduated_to="setalpha"
        )
        _make_spec(
            self.repo, id6="spc003", status="implemented", graduated_to="setalpha"
        )
        plan = _make_plan(
            self.repo,
            id6="pln001",
            set_id="setalpha",
            bucket="executed",
            from_backlog="bkl001",
            from_spec="spc001",
        )

        targets = autoclose.discover_parent_targets(self.repo, "pln001", plan_path=plan)
        self.assertEqual(targets.plan_id6, "pln001")
        self.assertEqual(targets.set_id, "setalpha")
        self.assertEqual(targets.backlog_ids, ("bkl001", "bkl002"))
        self.assertEqual(targets.spec_ids, ("spc001", "spc002"))

    @pytest.mark.core
    def test_carrier_set_bfs_replacement_supersedes_and_split_from(self) -> None:
        p1 = _make_plan(
            self.repo, id6="pln101", set_id="s1", order=1, bucket="superseded"
        )
        p2 = _make_plan(
            self.repo,
            id6="pln102",
            set_id="s1",
            order=2,
            bucket="superseded",
            supersedes="pln101",
        )
        p3 = _make_plan(
            self.repo,
            id6="pln103",
            set_id="s1",
            order=3,
            bucket="executed",
            split_from="pln102",
        )
        p4 = _make_plan(
            self.repo, id6="pln104", set_id="s1", order=4, bucket="not-executed"
        )
        p5 = _make_plan(
            self.repo,
            id6="pln105",
            set_id="s1",
            order=5,
            bucket="executed",
            supersedes="pln104",
        )

        res = autoclose._evaluate_plan_carrier_set(
            self.repo, [p1, p2, p3, p4, p5], triggering_plan_id6="pln105"
        )
        self.assertTrue(res.eligible, res.reason)
        self.assertIsNotNone(res.evidence_path)
        assert res.evidence_path is not None
        self.assertIn("pln105", res.evidence_path)

    def test_carrier_set_executed_orchestrator_covers_superseded_but_not_not_executed(
        self,
    ) -> None:
        orch = _make_plan(
            self.repo,
            id6="pln200",
            set_id="setorch",
            order=0,
            bucket="executed",
            plan_role="orchestrator",
        )
        c1 = _make_plan(
            self.repo, id6="pln201", set_id="setorch", order=1, bucket="executed"
        )
        c2 = _make_plan(
            self.repo, id6="pln202", set_id="setorch", order=2, bucket="superseded"
        )

        ok = autoclose._evaluate_plan_carrier_set(self.repo, [orch, c1, c2])
        self.assertTrue(ok.eligible, ok.reason)
        assert ok.evidence_path is not None
        self.assertIn("pln200", ok.evidence_path)

        c3 = _make_plan(
            self.repo, id6="pln203", set_id="setorch", order=3, bucket="not-executed"
        )
        refused = autoclose._evaluate_plan_carrier_set(self.repo, [orch, c1, c2, c3])
        self.assertFalse(refused.eligible)
        self.assertIn("pln203", refused.reason)

    def test_carrier_set_refuses_pending_zero_executed_and_unreplaced_retired(
        self,
    ) -> None:
        p_exec = _make_plan(
            self.repo, id6="pln301", set_id="s3", order=1, bucket="executed"
        )
        p_pend = _make_plan(
            self.repo, id6="pln302", set_id="s3", order=2, bucket="pending"
        )
        p_sup = _make_plan(
            self.repo, id6="pln303", set_id="s3", order=3, bucket="superseded"
        )
        p_not = _make_plan(
            self.repo, id6="pln304", set_id="s3", order=4, bucket="not-executed"
        )

        r_pend = autoclose._evaluate_plan_carrier_set(self.repo, [p_exec, p_pend])
        self.assertFalse(r_pend.eligible)
        self.assertIn("pln302", r_pend.reason)

        r_zero = autoclose._evaluate_plan_carrier_set(self.repo, [p_sup])
        self.assertFalse(r_zero.eligible)
        self.assertIn("zero executed", r_zero.reason)

        r_sup = autoclose._evaluate_plan_carrier_set(self.repo, [p_exec, p_sup])
        self.assertFalse(r_sup.eligible)
        self.assertIn("pln303", r_sup.reason)

        r_not = autoclose._evaluate_plan_carrier_set(self.repo, [p_exec, p_not])
        self.assertFalse(r_not.eligible)
        self.assertIn("pln304", r_not.reason)

    def test_carrier_set_honors_executed_overrides(self) -> None:
        p_pend = _make_plan(
            self.repo, id6="pln401", set_id="s4", order=1, bucket="pending"
        )
        rel_pend = p_pend.relative_to(self.repo).as_posix()
        rel_exec = rel_pend.replace("/pending/", "/executed/")

        res = autoclose._evaluate_plan_carrier_set(
            self.repo, [p_pend], executed_overrides={rel_pend: rel_exec}
        )
        self.assertTrue(res.eligible, res.reason)
        self.assertEqual(res.evidence_path, rel_exec)

    def test_plan_bucket_ignores_ancestor_directory_named_executed(self) -> None:
        nested_root = Path(self._tmp.name) / "executed"
        nested_repo = _init_repo(nested_root)
        p_pend = _make_plan(
            nested_repo, id6="pln402", set_id="s402", order=1, bucket="pending"
        )
        res = autoclose._evaluate_plan_carrier_set(nested_repo, [p_pend])
        self.assertFalse(res.eligible)
        self.assertIn("pending carrier(s)", res.reason)
        self.assertIn("pln402", res.reason)


class TestEvaluateAutoclosePredicates(unittest.TestCase):
    """Covers E-02 / V-02: pure read-only backlog and spec evaluators."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_ac_eval_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_repo(Path(self._tmp.name))

    @pytest.mark.core
    def test_evaluate_backlog_release_gate_pass_and_refuse(self) -> None:
        _make_backlog(
            self.repo, id6="bkl501", status="graduated", blocks_release="rel001"
        )
        _make_plan(
            self.repo,
            id6="pln501",
            set_id="s501",
            order=1,
            bucket="executed",
            from_backlog="bkl501",
        )
        # Un-gated executed carrier must NOT bypass evaluate_blocking_close.
        refused = autoclose.evaluate_backlog_autoclose(self.repo, "bkl501")
        self.assertFalse(refused.close)
        self.assertIn("rel001", refused.reason)

        # Adding a second executed carrier carrying the matching release gate makes it pass
        # and selects the matching gated carrier as evidence.
        _make_plan(
            self.repo,
            id6="pln502",
            set_id="s501",
            order=2,
            bucket="executed",
            from_backlog="bkl501",
            blocks_release="rel001",
        )
        allowed = autoclose.evaluate_backlog_autoclose(self.repo, "bkl501")
        self.assertTrue(allowed.close, allowed.reason)
        assert allowed.evidence is not None
        self.assertIn("pln502", allowed.evidence)

    def test_evaluate_backlog_spec_carrier_status_and_non_eligible_statuses(
        self,
    ) -> None:
        _make_backlog(self.repo, id6="bkl510", status="graduated")
        _make_spec(self.repo, id6="spc510", status="approved", from_backlog="bkl510")
        _make_plan(
            self.repo,
            id6="pln510",
            set_id="s510",
            bucket="executed",
            from_backlog="bkl510",
        )
        res = autoclose.evaluate_backlog_autoclose(self.repo, "bkl510")
        self.assertFalse(res.close)
        self.assertIn("spc510", res.reason)

        for idx, status in enumerate(("blocked", "parked", "done"), start=1):
            bid = f"bkl52{idx}"
            _make_backlog(self.repo, id6=bid, status=status)
            _make_plan(
                self.repo,
                id6=f"pln52{idx}",
                set_id=f"s52{idx}",
                bucket="executed",
                from_backlog=bid,
            )
            r = autoclose.evaluate_backlog_autoclose(self.repo, bid)
            self.assertFalse(r.close)

        # Zero-IPD item (only a spec carrier) never auto-closes.
        _make_backlog(self.repo, id6="bkl511", status="graduated")
        _make_spec(self.repo, id6="spc511", status="implemented", from_backlog="bkl511")
        r_zero = autoclose.evaluate_backlog_autoclose(self.repo, "bkl511")
        self.assertFalse(r_zero.close)
        self.assertIn("no linked IPD", r_zero.reason)

    def test_evaluate_backlog_respects_lifecycle_policy(self) -> None:
        _make_backlog(self.repo, id6="bkl530", status="graduated")
        _make_plan(
            self.repo,
            id6="pln530",
            set_id="s530",
            bucket="executed",
            from_backlog="bkl530",
        )
        _write_project_json(
            self.repo,
            {
                config.LIFECYCLE_AUTOMATION_POLICY_KEY: {
                    "transitions": {"backlog:*->done": "deny"}
                }
            },
        )
        refused = autoclose.evaluate_backlog_autoclose(self.repo, "bkl530")
        self.assertFalse(refused.close)
        self.assertIn("backlog:graduated->done", refused.reason)

        allowed = autoclose.evaluate_backlog_autoclose(
            self.repo, "bkl530", policy_allow=("backlog:*->done",)
        )
        self.assertTrue(allowed.close, allowed.reason)

    def test_evaluate_spec_deferred_ids_and_trace_coverage_graduated_to(self) -> None:
        _write_project_json(
            self.repo,
            {"cutovers": {"spec_requirement_ids": "2026-01-01"}},
        )
        # Case 1: unresolved [Deferred] ID refuses fail-closed.
        _make_spec(
            self.repo,
            id6="spc601",
            status="implementing",
            body=(
                "## Requirements\n\n"
                "- **R-1** [Deferred]: Future requirement.\n\n"
                "## Acceptance criteria\n\n"
                "- **AC-1**: Basic check.\n"
            ),
        )
        _make_plan(
            self.repo,
            id6="pln601",
            set_id="s601",
            bucket="executed",
            from_spec="spc601",
            body=_traceable_plan_body("spc601", [], ["AC-1"]),
        )
        r_def = autoclose.evaluate_spec_autoclose(self.repo, "spc601")
        self.assertFalse(r_def.close)
        self.assertIn("Deferred", r_def.reason)

        # Case 2: traceable spec linked via graduated_to (not from_spec) with uncited R-2 refuses,
        # then passes once an executed graduated_to plan cites both R-1, R-2, and AC-1.
        _make_spec(
            self.repo,
            id6="spc602",
            status="approved",
            graduated_to="s602",
            body=(
                "## Requirements\n\n"
                "- **R-1**: First requirement.\n"
                "- **R-2**: Second requirement.\n\n"
                "## Acceptance criteria\n\n"
                "- **AC-1**: Verification.\n"
            ),
        )
        _make_plan(
            self.repo,
            id6="pln602",
            set_id="s602",
            order=1,
            bucket="executed",
            body=_traceable_plan_body("spc602", ["R-1"], ["AC-1"]),
        )
        r_uncited = autoclose.evaluate_spec_autoclose(self.repo, "spc602")
        self.assertFalse(r_uncited.close)
        self.assertIn("R-2", r_uncited.reason)

        _make_plan(
            self.repo,
            id6="pln603",
            set_id="s602",
            order=2,
            bucket="executed",
            body=_traceable_plan_body("spc602", ["R-2"], []),
        )
        r_ok = autoclose.evaluate_spec_autoclose(self.repo, "spc602")
        self.assertTrue(r_ok.close, r_ok.reason)
        self.assertEqual(
            r_ok.required_steps,
            (("approved", "implementing"), ("implementing", "implemented")),
        )

    def test_evaluate_spec_policy_dual_step_precheck_and_override_evidence(
        self,
    ) -> None:
        _make_spec(self.repo, id6="spc610", status="approved")
        _make_plan(
            self.repo,
            id6="pln610",
            set_id="s610",
            bucket="executed",
            from_spec="spc610",
        )
        _write_project_json(
            self.repo,
            {
                config.LIFECYCLE_AUTOMATION_POLICY_KEY: {
                    "transitions": {"spec:*->implemented": "deny"}
                }
            },
        )
        r_denied = autoclose.evaluate_spec_autoclose(self.repo, "spc610")
        self.assertFalse(r_denied.close)
        self.assertIn("spec:implementing->implemented", r_denied.reason)

        # Loosening override opens it.
        r_allowed = autoclose.evaluate_spec_autoclose(
            self.repo, "spc610", policy_allow=("spec:*->implemented",)
        )
        self.assertTrue(r_allowed.close, r_allowed.reason)

        # Unsafe override evidence path fails closed.
        _write_project_json(self.repo, {})
        _make_spec(self.repo, id6="spc611", status="implementing")
        p_pend = _make_plan(
            self.repo,
            id6="pln611",
            set_id="s611",
            bucket="pending",
            from_spec="spc611",
        )
        rel_pend = p_pend.relative_to(self.repo).as_posix()
        r_bad_ev = autoclose.evaluate_spec_autoclose(
            self.repo,
            "spc611",
            executed_overrides={
                rel_pend: ".aw/records/plans/pending/not-executed.ipd.md"
            },
        )
        self.assertFalse(r_bad_ev.close)
        self.assertIn("not a resolvable executed IPD path", r_bad_ev.reason)


class TestAutocloseExecution(unittest.TestCase):
    """Covers E-03 / E-05 / V-03: worktree/defer commits, cascades, worker role, zero-agent proof."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_ac_exec_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_repo(Path(self._tmp.name))

    def _status_of(self, id6: str) -> str:
        artifact_meta.drop_scan_freshness()
        st = artifact_meta.read(
            id6, project_context=artifact_meta.legacy_context(self.repo)
        )
        assert st is not None
        return str(st.status)

    def test_backlog_worktree_and_defer_modes_and_no_sidecar_committed(self) -> None:
        # 1. graduated -> done in worktree mode (creates real git commit, excludes history.jsonl).
        _make_backlog(self.repo, id6="bkl701", status="graduated")
        _make_plan(
            self.repo,
            id6="pln701",
            set_id="s701",
            bucket="executed",
            from_backlog="bkl701",
        )
        head_before = _commit_all(self.repo, "seed bkl701")

        res_wt = autoclose.close_backlog_autoclose(
            self.repo, "bkl701", triggering_plan_id6="pln701", commit_mode="worktree"
        )
        self.assertTrue(res_wt.closed, res_wt.reason)
        self.assertEqual(res_wt.previous_status, "graduated")
        self.assertEqual(res_wt.new_status, "done")
        self.assertIsNotNone(res_wt.commit_sha)
        assert res_wt.commit_sha is not None
        self.assertEqual(_git(self.repo, "rev-parse", "HEAD"), res_wt.commit_sha)
        self.assertNotEqual(res_wt.commit_sha, head_before)
        self.assertEqual(self._status_of("bkl701"), "done")

        committed_files = _git(
            self.repo, "show", "--name-only", "--pretty=format:", res_wt.commit_sha
        ).splitlines()
        self.assertTrue(
            any("backlog/done/" in f and "bkl701" in f for f in committed_files),
            committed_files,
        )
        self.assertTrue(
            any(f.endswith("meta/bkl701.jsonl") for f in committed_files),
            committed_files,
        )
        self.assertFalse(
            any("history.jsonl" in f for f in committed_files), committed_files
        )
        commit_body = _git(self.repo, "show", "-s", "--format=%B", res_wt.commit_sha)
        self.assertIn("pln701", commit_body)
        assert res_wt.evidence is not None
        self.assertIn(res_wt.evidence, commit_body)
        meta_wt = (self.repo / ".aw" / "records" / "meta" / "bkl701.jsonl").read_text(
            encoding="utf-8"
        )
        self.assertIn(res_wt.evidence, meta_wt)
        self.assertIn(head_before[:12], meta_wt)

        # 2. open -> done in defer mode (writes files, returns touched_paths, no commit).
        _make_backlog(self.repo, id6="bkl702", status="open")
        _make_plan(
            self.repo,
            id6="pln702",
            set_id="s702",
            bucket="executed",
            from_backlog="bkl702",
        )
        head_before_defer = _commit_all(self.repo, "seed bkl702")

        res_def = autoclose.close_backlog_autoclose(
            self.repo, "bkl702", triggering_plan_id6="pln702", commit_mode="defer"
        )
        self.assertTrue(res_def.closed, res_def.reason)
        self.assertEqual(res_def.previous_status, "open")
        self.assertEqual(res_def.new_status, "done")
        self.assertIsNone(res_def.commit_sha)
        self.assertEqual(_git(self.repo, "rev-parse", "HEAD"), head_before_defer)
        self.assertEqual(self._status_of("bkl702"), "done")
        self.assertTrue(
            any("backlog/open/" in p and "bkl702" in p for p in res_def.touched_paths)
        )
        self.assertTrue(
            any("backlog/done/" in p and "bkl702" in p for p in res_def.touched_paths)
        )
        self.assertTrue(
            any(p.endswith("meta/bkl702.jsonl") for p in res_def.touched_paths)
        )
        self.assertFalse(any("history.jsonl" in p for p in res_def.touched_paths))
        meta_def = (self.repo / ".aw" / "records" / "meta" / "bkl702.jsonl").read_text(
            encoding="utf-8"
        )
        assert res_def.evidence is not None
        self.assertIn(res_def.evidence, meta_def)
        self.assertIn(head_before_defer[:12], meta_def)

    @pytest.mark.core
    def test_backlog_graduated_to_without_from_backlog_closes(self) -> None:
        _make_backlog(self.repo, id6="bkl710", status="graduated", graduated_to="s710")
        p = _make_plan(self.repo, id6="pln710", set_id="s710", bucket="executed")
        pass_res = autoclose.run_autoclose_for_plan(
            self.repo, "pln710", plan_path=p, commit_mode="defer"
        )
        self.assertEqual(len(pass_res.backlog_results), 1)
        self.assertTrue(
            pass_res.backlog_results[0].closed, pass_res.backlog_results[0].reason
        )
        self.assertEqual(self._status_of("bkl710"), "done")

    def test_backlog_pending_and_retired_replacement_rules(self) -> None:
        # Pending sibling leaves graduated.
        _make_backlog(self.repo, id6="bkl720", status="graduated")
        p1 = _make_plan(
            self.repo,
            id6="pln720",
            set_id="s720",
            order=1,
            bucket="executed",
            from_backlog="bkl720",
        )
        _make_plan(
            self.repo,
            id6="pln721",
            set_id="s720",
            order=2,
            bucket="pending",
            from_backlog="bkl720",
        )
        r_pend = autoclose.run_autoclose_for_plan(
            self.repo, "pln720", plan_path=p1, commit_mode="defer"
        )
        self.assertFalse(r_pend.backlog_results[0].closed)
        self.assertIn("pln721", r_pend.backlog_results[0].reason)
        self.assertEqual(self._status_of("bkl720"), "graduated")

        # Superseded sibling with executed successor via supersedes closes done.
        _make_backlog(self.repo, id6="bkl721", status="graduated")
        _make_plan(
            self.repo,
            id6="pln722",
            set_id="s721",
            order=1,
            bucket="superseded",
            from_backlog="bkl721",
        )
        p_rep = _make_plan(
            self.repo,
            id6="pln723",
            set_id="s721",
            order=2,
            bucket="executed",
            from_backlog="bkl721",
            supersedes="pln722",
        )
        r_sup_ok = autoclose.run_autoclose_for_plan(
            self.repo, "pln723", plan_path=p_rep, commit_mode="defer"
        )
        self.assertTrue(
            r_sup_ok.backlog_results[0].closed, r_sup_ok.backlog_results[0].reason
        )
        self.assertEqual(self._status_of("bkl721"), "done")

        # Not-executed sibling with executed successor via split_from closes done.
        _make_backlog(self.repo, id6="bkl722", status="graduated")
        _make_plan(
            self.repo,
            id6="pln724",
            set_id="s722",
            order=1,
            bucket="not-executed",
            from_backlog="bkl722",
        )
        p_split = _make_plan(
            self.repo,
            id6="pln725",
            set_id="s722",
            order=2,
            bucket="executed",
            from_backlog="bkl722",
            split_from="pln724",
        )
        r_not_ok = autoclose.run_autoclose_for_plan(
            self.repo, "pln725", plan_path=p_split, commit_mode="defer"
        )
        self.assertTrue(
            r_not_ok.backlog_results[0].closed, r_not_ok.backlog_results[0].reason
        )
        self.assertEqual(self._status_of("bkl722"), "done")

        # Unreplaced not-executed sibling refuses fail-closed.
        _make_backlog(self.repo, id6="bkl723", status="graduated")
        p_exec_a = _make_plan(
            self.repo,
            id6="pln726",
            set_id="s723",
            order=1,
            bucket="executed",
            from_backlog="bkl723",
        )
        _make_plan(
            self.repo,
            id6="pln727",
            set_id="s723",
            order=2,
            bucket="not-executed",
            from_backlog="bkl723",
        )
        r_not_bad = autoclose.run_autoclose_for_plan(
            self.repo, "pln726", plan_path=p_exec_a, commit_mode="defer"
        )
        self.assertFalse(r_not_bad.backlog_results[0].closed)
        self.assertIn("pln727", r_not_bad.backlog_results[0].reason)
        self.assertEqual(self._status_of("bkl723"), "graduated")

        # Standalone unreplaced superseded sibling refuses fail-closed.
        _make_backlog(self.repo, id6="bkl724", status="graduated")
        p_exec_b = _make_plan(
            self.repo,
            id6="pln728",
            set_id="s724",
            order=1,
            bucket="executed",
            from_backlog="bkl724",
        )
        _make_plan(
            self.repo,
            id6="pln729",
            set_id="s724",
            order=2,
            bucket="superseded",
            from_backlog="bkl724",
        )
        r_sup_bad = autoclose.run_autoclose_for_plan(
            self.repo, "pln728", plan_path=p_exec_b, commit_mode="defer"
        )
        self.assertFalse(r_sup_bad.backlog_results[0].closed)
        self.assertIn("pln729", r_sup_bad.backlog_results[0].reason)
        self.assertEqual(self._status_of("bkl724"), "graduated")

    def test_spec_approved_and_implementing_advance_and_prefer_orchestrator(
        self,
    ) -> None:
        # 1. approved -> implementing -> implemented (worktree mode).
        _make_spec(self.repo, id6="spc730", status="approved")
        _make_plan(
            self.repo,
            id6="pln730",
            set_id="s730",
            bucket="executed",
            from_spec="spc730",
        )
        _commit_all(self.repo, "seed spc730")

        r_app = autoclose.close_spec_autoclose(
            self.repo, "spc730", triggering_plan_id6="pln730", commit_mode="worktree"
        )
        self.assertTrue(r_app.closed, r_app.reason)
        self.assertEqual(r_app.previous_status, "approved")
        self.assertEqual(r_app.new_status, "implemented")
        self.assertIsNotNone(r_app.commit_sha)
        assert r_app.evidence is not None
        self.assertIn("pln730", r_app.evidence)
        self.assertEqual(self._status_of("spc730"), "implemented")

        # 2. implementing -> implemented with executed Order-00 orchestrator prefers orchestrator.
        _make_spec(self.repo, id6="spc731", status="implementing")
        _make_plan(
            self.repo,
            id6="pln731",
            set_id="s731",
            order=0,
            bucket="executed",
            plan_role="orchestrator",
            from_spec="spc731",
        )
        _make_plan(
            self.repo,
            id6="pln732",
            set_id="s731",
            order=1,
            bucket="executed",
            from_spec="spc731",
        )
        r_imp = autoclose.close_spec_autoclose(
            self.repo, "spc731", triggering_plan_id6="pln732", commit_mode="defer"
        )
        self.assertTrue(r_imp.closed, r_imp.reason)
        assert r_imp.evidence is not None
        self.assertIn("pln731", r_imp.evidence)
        self.assertEqual(self._status_of("spc731"), "implemented")

        # 3. graduated_to-linked traceable spec advances to implemented.
        _write_project_json(
            self.repo,
            {"cutovers": {"spec_requirement_ids": "2026-01-01"}},
        )
        _make_spec(
            self.repo,
            id6="spc732",
            status="approved",
            graduated_to="s732",
            body=(
                "## Requirements\n\n"
                "- **R-1**: Traceable requirement.\n\n"
                "## Acceptance criteria\n\n"
                "- **AC-1**: Traceable acceptance.\n"
            ),
        )
        p732 = _make_plan(
            self.repo,
            id6="pln733",
            set_id="s732",
            bucket="executed",
            body=_traceable_plan_body("spc732", ["R-1"], ["AC-1"]),
        )
        r_grad = autoclose.run_autoclose_for_plan(
            self.repo, "pln733", plan_path=p732, commit_mode="defer"
        )
        self.assertEqual(len(r_grad.spec_results), 1)
        self.assertTrue(r_grad.spec_results[0].closed, r_grad.spec_results[0].reason)
        self.assertEqual(self._status_of("spc732"), "implemented")

        # 4. Pending sibling, [Deferred] ID, uncited TRACE ID, or unreplaced not-executed plan
        #    leaves an approved spec untouched at approved.
        _make_spec(self.repo, id6="spc733", status="approved")
        _make_plan(
            self.repo,
            id6="pln734",
            set_id="s733",
            order=1,
            bucket="executed",
            from_spec="spc733",
        )
        _make_plan(
            self.repo,
            id6="pln735",
            set_id="s733",
            order=2,
            bucket="pending",
            from_spec="spc733",
        )
        r_pend = autoclose.close_spec_autoclose(
            self.repo, "spc733", commit_mode="defer"
        )
        self.assertFalse(r_pend.closed)
        self.assertIn("pln735", r_pend.reason)
        self.assertEqual(self._status_of("spc733"), "approved")

        _make_spec(
            self.repo,
            id6="spc734",
            status="approved",
            body="## Requirements\n\n- **R-1** [Deferred]: Later.\n",
        )
        _make_plan(
            self.repo,
            id6="pln736",
            set_id="s734",
            bucket="executed",
            from_spec="spc734",
        )
        r_def = autoclose.close_spec_autoclose(self.repo, "spc734", commit_mode="defer")
        self.assertFalse(r_def.closed)
        self.assertIn("Deferred", r_def.reason)
        self.assertEqual(self._status_of("spc734"), "approved")

        _make_spec(self.repo, id6="spc735", status="approved")
        _make_plan(
            self.repo,
            id6="pln737",
            set_id="s735",
            order=1,
            bucket="executed",
            from_spec="spc735",
        )
        _make_plan(
            self.repo,
            id6="pln738",
            set_id="s735",
            order=2,
            bucket="not-executed",
            from_spec="spc735",
        )
        r_ne = autoclose.close_spec_autoclose(self.repo, "spc735", commit_mode="defer")
        self.assertFalse(r_ne.closed)
        self.assertIn("pln738", r_ne.reason)
        self.assertEqual(self._status_of("spc735"), "approved")

    def test_policy_denial_never_half_transitions_approved_spec(self) -> None:
        _make_spec(self.repo, id6="spc740", status="approved")
        _make_plan(
            self.repo,
            id6="pln740",
            set_id="s740",
            bucket="executed",
            from_spec="spc740",
        )
        _write_project_json(
            self.repo,
            {config.LIFECYCLE_AUTOMATION_POLICY_KEY: {"conditions": {"C-7": "deny"}}},
        )
        res = autoclose.close_spec_autoclose(
            self.repo, "spc740", triggering_plan_id6="pln740", commit_mode="defer"
        )
        self.assertFalse(res.closed)
        self.assertIn("C-7", res.reason)
        self.assertEqual(self._status_of("spc740"), "approved")

    def test_worker_role_refuses_without_mutating(self) -> None:
        _make_backlog(self.repo, id6="bkl750", status="graduated")
        _make_spec(self.repo, id6="spc750", status="approved", from_backlog="bkl750")
        p = _make_plan(
            self.repo,
            id6="pln750",
            set_id="s750",
            bucket="executed",
            from_backlog="bkl750",
            from_spec="spc750",
        )
        worker_env = {"AW_EXECUTION_ROLE": "worker"}

        rb = autoclose.close_backlog_autoclose(
            self.repo, "bkl750", commit_mode="defer", env=worker_env
        )
        self.assertFalse(rb.closed)
        self.assertIn("worker", rb.reason)
        self.assertEqual(self._status_of("bkl750"), "graduated")

        rs = autoclose.close_spec_autoclose(
            self.repo, "spc750", commit_mode="defer", env=worker_env
        )
        self.assertFalse(rs.closed)
        self.assertIn("worker", rs.reason)
        self.assertEqual(self._status_of("spc750"), "approved")

        rp = autoclose.run_autoclose_for_plan(
            self.repo, "pln750", plan_path=p, commit_mode="defer", env=worker_env
        )
        self.assertEqual(rp.backlog_results, ())
        self.assertEqual(rp.spec_results, ())
        self.assertTrue(any("worker" in d for d in rp.diagnostics))
        self.assertEqual(self._status_of("bkl750"), "graduated")
        self.assertEqual(self._status_of("spc750"), "approved")

    def test_mixed_spec_to_backlog_cascade_and_zero_agent_network_guarantee(
        self,
    ) -> None:
        # Case A (worktree mode): backlog carries both a spec (from_backlog) and an implementing
        # plan (from_spec + from_backlog). One pass closes BOTH spec and backlog with real commits.
        _make_backlog(self.repo, id6="bkl760", status="graduated")
        _make_spec(self.repo, id6="spc760", status="approved", from_backlog="bkl760")
        p_wt = _make_plan(
            self.repo,
            id6="pln760",
            set_id="s760",
            bucket="executed",
            from_backlog="bkl760",
            from_spec="spc760",
        )

        # Case B (defer mode): plan links ONLY from_spec, while the spec carries from_backlog,
        # and the backlog item also links the plan via graduated_to. Cascade closes BOTH.
        _make_backlog(self.repo, id6="bkl761", status="graduated", graduated_to="s761")
        _make_spec(
            self.repo, id6="spc761", status="implementing", from_backlog="bkl761"
        )
        p_def = _make_plan(
            self.repo,
            id6="pln761",
            set_id="s761",
            bucket="executed",
            from_spec="spc761",
        )
        _commit_all(self.repo, "seed cascade fixtures")

        real_run = subprocess.run
        real_popen = subprocess.Popen
        spawned_executables: list[str] = []

        def _guarded_run(cmd: Any, *a: Any, **kw: Any) -> Any:
            exe = str(cmd[0]) if isinstance(cmd, (list, tuple)) and cmd else str(cmd)
            spawned_executables.append(exe)
            if Path(exe).name != "git":
                raise AssertionError(f"forbidden non-git subprocess.run: {cmd!r}")
            return real_run(cmd, *a, **kw)

        def _guarded_popen(cmd: Any, *a: Any, **kw: Any) -> Any:
            exe = str(cmd[0]) if isinstance(cmd, (list, tuple)) and cmd else str(cmd)
            spawned_executables.append(exe)
            if Path(exe).name != "git":
                raise AssertionError(f"forbidden non-git subprocess.Popen: {cmd!r}")
            return real_popen(cmd, *a, **kw)

        with (
            mock.patch.object(
                socket,
                "create_connection",
                side_effect=AssertionError("network call forbidden during autoclose"),
            ),
            mock.patch.object(subprocess, "run", side_effect=_guarded_run),
            mock.patch.object(subprocess, "Popen", side_effect=_guarded_popen),
        ):
            res_wt = autoclose.run_autoclose_for_plan(
                self.repo, "pln760", plan_path=p_wt, commit_mode="worktree"
            )
            res_def = autoclose.run_autoclose_for_plan(
                self.repo, "pln761", plan_path=p_def, commit_mode="defer"
            )

        self.assertEqual(len(res_wt.spec_results), 1)
        self.assertTrue(res_wt.spec_results[0].closed, res_wt.spec_results[0].reason)
        self.assertIsNotNone(res_wt.spec_results[0].commit_sha)
        self.assertEqual(len(res_wt.backlog_results), 1)
        self.assertTrue(
            res_wt.backlog_results[0].closed, res_wt.backlog_results[0].reason
        )
        self.assertIsNotNone(res_wt.backlog_results[0].commit_sha)
        self.assertEqual(self._status_of("spc760"), "implemented")
        self.assertEqual(self._status_of("bkl760"), "done")

        self.assertEqual(len(res_def.spec_results), 1)
        self.assertTrue(res_def.spec_results[0].closed, res_def.spec_results[0].reason)
        self.assertEqual(len(res_def.backlog_results), 1)
        self.assertTrue(
            res_def.backlog_results[0].closed, res_def.backlog_results[0].reason
        )
        self.assertEqual(self._status_of("spc761"), "implemented")
        self.assertEqual(self._status_of("bkl761"), "done")
        self.assertTrue(
            all(Path(exe).name == "git" for exe in spawned_executables),
            spawned_executables,
        )

    def test_sibling_parent_refusal_does_not_abort_independent_parent(self) -> None:
        _make_backlog(self.repo, id6="bkl770", status="graduated")
        _make_backlog(self.repo, id6="bkl771", status="graduated")
        p_shared = _make_plan(
            self.repo,
            id6="pln770",
            set_id="s770",
            order=1,
            bucket="executed",
            from_backlog="bkl770, bkl771",
        )
        # Pending sibling blocks ONLY bkl770.
        _make_plan(
            self.repo,
            id6="pln771",
            set_id="s770",
            order=2,
            bucket="pending",
            from_backlog="bkl770",
        )
        res = autoclose.run_autoclose_for_plan(
            self.repo, "pln770", plan_path=p_shared, commit_mode="defer"
        )
        by_id = {r.id6: r for r in res.backlog_results}
        self.assertFalse(by_id["bkl770"].closed)
        self.assertTrue(by_id["bkl771"].closed, by_id["bkl771"].reason)
        self.assertEqual(self._status_of("bkl770"), "graduated")
        self.assertEqual(self._status_of("bkl771"), "done")

    def test_split_tree_defer_spec_to_backlog_cascade(self) -> None:
        _make_backlog(self.repo, id6="bkl780", status="graduated")
        _make_spec(self.repo, id6="spc780", status="approved", from_backlog="bkl780")
        p_pend = _make_plan(
            self.repo,
            id6="pln780",
            set_id="s780",
            bucket="pending",
            from_backlog="bkl780",
            from_spec="spc780",
        )
        _commit_all(self.repo, "seed split-tree cascade")

        lane_dir = Path(self._tmp.name) / "lane780"
        _git(
            self.repo, "worktree", "add", "-b", "aw/lane/pln780", str(lane_dir), "HEAD"
        )
        self.addCleanup(
            lambda: subprocess.run(
                ["git", "worktree", "remove", "--force", str(lane_dir)],
                cwd=str(self.repo),
                capture_output=True,
                check=False,
            )
        )
        rel_pend = p_pend.relative_to(self.repo).as_posix()
        rel_exec = rel_pend.replace("/pending/", "/executed/")
        lane_pend = lane_dir / rel_pend
        lane_exec = lane_dir / rel_exec
        lane_exec.parent.mkdir(parents=True, exist_ok=True)
        lane_pend.rename(lane_exec)
        _git(lane_dir, "add", "-A", ".aw")
        _git(lane_dir, "commit", "-qm", "finalize pln780 in lane")

        res = autoclose.run_autoclose_for_plan(
            self.repo,
            "pln780",
            plan_path=p_pend,
            write_repo=lane_dir,
            commit_mode="defer",
            executed_overrides={rel_pend: rel_exec},
            lane_repo=lane_dir,
        )
        self.assertEqual(len(res.spec_results), 1)
        self.assertTrue(res.spec_results[0].closed, res.spec_results[0].reason)
        self.assertEqual(len(res.backlog_results), 1)
        self.assertTrue(res.backlog_results[0].closed, res.backlog_results[0].reason)

        # Shared main checkout remains untouched; both transitions wrote into lane_dir.
        self.assertEqual(self._status_of("spc780"), "approved")
        self.assertEqual(self._status_of("bkl780"), "graduated")
        artifact_meta.drop_scan_freshness()
        lane_ctx = artifact_meta.legacy_context(lane_dir)
        lane_spc = artifact_meta.read("spc780", project_context=lane_ctx)
        lane_bkl = artifact_meta.read("bkl780", project_context=lane_ctx)
        assert lane_spc is not None and lane_bkl is not None
        self.assertEqual(lane_spc.status, "implemented")
        self.assertEqual(lane_bkl.status, "done")

    def test_worktree_mode_dirty_checkout_refuses_without_clobbering(self) -> None:
        bkl_path = _make_backlog(self.repo, id6="bkl790", status="graduated")
        _make_plan(
            self.repo,
            id6="pln790",
            set_id="s790",
            bucket="executed",
            from_backlog="bkl790",
        )
        head_before = _commit_all(self.repo, "seed dirty checkout")

        # Introduce an uncommitted peer edit on the backlog file in the shared checkout.
        dirty_text = bkl_path.read_text(encoding="utf-8") + "\n<!-- peer edit -->\n"
        bkl_path.write_text(dirty_text, encoding="utf-8")

        res = autoclose.close_backlog_autoclose(
            self.repo, "bkl790", triggering_plan_id6="pln790", commit_mode="worktree"
        )
        self.assertFalse(res.closed)
        self.assertIsNone(res.commit_sha)
        self.assertIn("refused", res.reason)
        self.assertEqual(_git(self.repo, "rev-parse", "HEAD"), head_before)
        self.assertEqual(bkl_path.read_text(encoding="utf-8"), dirty_text)


if __name__ == "__main__":
    unittest.main()

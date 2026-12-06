"""Behavioral tests for unified read-only `aw show` views (`15vom-fum68`, spec `12com-duv52` R-09..R-11).

Drives `agent_workflows.cli.main(...)` against isolated temporary repositories and asserts on exit
codes, stdout/stderr, and parsed JSON/agent payloads. Never inspects production source (P16).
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
from typing import List, Tuple

import pytest

from agent_workflows import agent_schema, cli, review_basis, review_findings as rf
from agent_workflows.plan_readiness import clear_review_staleness_cache
from tests.record_builder import RecordBuilder


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = int(exc.code) if isinstance(exc.code, int) else 2
    return rc, out.getvalue(), err.getvalue()


def _init_git_repo(prefix: str) -> Path:
    root = Path(tempfile.mkdtemp(prefix=prefix)).resolve()
    (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}), encoding="utf-8"
    )
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=root, check=True)
    return root


def _git_commit_all(root: Path, message: str) -> None:
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", message, "--allow-empty"], cwd=root, check=True
    )


@pytest.mark.core
class TestShowStaleReviewsView(unittest.TestCase):
    """Case (a): `aw show stale-reviews` with `--diff`, normalized selectors, and usage guards."""

    def setUp(self) -> None:
        self.root = _init_git_repo("aw_show_stale_")
        self.rb = RecordBuilder(self.root)

    def tearDown(self) -> None:
        clear_review_staleness_cache(repo_root=self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_stale_reviews_diff_selectors_and_flag_refusals(self) -> None:
        self.rb.plan(
            id6="pre001",
            title="Prereq",
            when="2026-11-20",
            set="setpre",
            order=1,
            slug="prereq",
            status="to-review",
            priority="low",
        )
        p_alpha = Path(
            self.rb.plan(
                id6="stl001",
                title="Stale Alpha",
                when="2026-11-20",
                set="alpha",
                order=1,
                slug="stale-alpha",
                status="reviewed",
                priority="high",
                body=(
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "- [ ] E-01 Work item for alpha\n"
                    "  - Expected outcome: alpha done\n"
                ),
            )
        )
        p_beta = Path(
            self.rb.plan(
                id6="stl002",
                title="Stale Beta",
                when="2026-11-21",
                set="beta",
                order=1,
                slug="stale-beta",
                status="approved",
                priority="low",
                item_dependencies="executed:pre001",
                body=(
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "- [ ] E-01 Work item for beta\n"
                    "  - Expected outcome: beta done\n"
                ),
            )
        )
        _git_commit_all(self.root, "plan-review: harden alpha and beta")

        p_alpha.write_text(
            p_alpha.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for alpha\n",
                "- [ ] E-01 Work item for alpha\n  added alpha line\n",
            ),
            encoding="utf-8",
        )
        p_beta.write_text(
            p_beta.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for beta\n",
                "- [ ] E-01 Work item for beta\n  added beta line\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "edit stale plans")
        review_basis.record_basis(
            self.root,
            "stl002",
            [{"id6": "pre001", "digest": "old-digest", "status": "to-review"}],
            run_id="run-1",
            at="2026-11-22T00:00:00Z",
        )

        # Unfiltered lists both stale plans with --diff and leaves basis intact.
        rc_all, out_all, _ = _run_cli(
            ["show", "stale-reviews", "--diff", "--json", "--dir", str(self.root)]
        )
        self.assertEqual(rc_all, 0)
        rows_all = {r["id6"]: r for r in json.loads(out_all)["data"]["rows"]}
        self.assertEqual(set(rows_all.keys()), {"stl001", "stl002"})
        self.assertIn("diff", rows_all["stl001"])
        self.assertTrue((review_basis.basis_dir(self.root) / "stl002.json").is_file())

        # Normalized selector flags (-p high, --sid beta) narrow stale-reviews cleanly.
        rc_p, out_p, _ = _run_cli(
            ["show", "stale-reviews", "-p", "high", "--json", "--dir", str(self.root)]
        )
        self.assertEqual(rc_p, 0)
        self.assertEqual(
            [r["id6"] for r in json.loads(out_p)["data"]["rows"]], ["stl001"]
        )

        rc_sid, out_sid, _ = _run_cli(
            [
                "show",
                "stale-reviews",
                "--sid",
                "beta",
                "--diff",
                "--json",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_sid, 0)
        rows_sid = json.loads(out_sid)["data"]["rows"]
        self.assertEqual([r["id6"] for r in rows_sid], ["stl002"])
        self.assertIn("diff", rows_sid[0])
        self.assertTrue((review_basis.basis_dir(self.root) / "stl002.json").is_file())

        # --diff refused on bare selector and non-stale-reviews views.
        for bad_argv in (
            ["show", "stl001", "--diff", "--dir", str(self.root)],
            ["show", "board", "--diff", "--dir", str(self.root)],
            ["show", "artifact", "stl001", "--diff", "--dir", str(self.root)],
        ):
            rc_d, _, err_d = _run_cli(bad_argv)
            self.assertEqual(rc_d, 2, bad_argv)
            self.assertIn("aw show stale-reviews --diff", err_d)

        # --history refused on stale-reviews both after and before the view token.
        for bad_hist in (
            ["show", "stale-reviews", "--history", "--dir", str(self.root)],
            ["show", "--history", "stale-reviews", "--dir", str(self.root)],
        ):
            rc_h, _, err_h = _run_cli(bad_hist)
            self.assertEqual(rc_h, 2, bad_hist)
            self.assertIn("aw show <id6> --history", err_h)


@pytest.mark.core
class TestShowReviewDecisionsView(unittest.TestCase):
    """Case (b): `aw show review-decisions` with `--irreversible`, selector, normalized selectors, and `--json`/`--agent`."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aw_show_revdec_")).resolve()
        self.rb = RecordBuilder(self.tmp)
        self.rb.plan(
            id6="rd0001",
            title="Plan High",
            when="2026-11-20",
            set="setone",
            order=1,
            slug="plan-high",
            status="approved",
            priority="high",
        )
        self.rb.review(
            "rd0001",
            when="2026-11-20",
            set="setone",
            order=1,
            slug="plan-high",
            reviewer="test-agent",
            verdict="APPROVE",
            rounds=[
                rf.Round(
                    1,
                    (),
                    (
                        rf.Decision(
                            id="D-1",
                            question="High reversible?",
                            chosen="yes",
                            alternatives="no",
                            basis="repo",
                            reversible="yes",
                        ),
                        rf.Decision(
                            id="D-2",
                            question="High irreversible?",
                            chosen="drop",
                            alternatives="keep",
                            basis="repo",
                            reversible="no",
                        ),
                    ),
                )
            ],
        )
        self.rb.plan(
            id6="rd0002",
            title="Plan Low",
            when="2026-11-21",
            set="settwo",
            order=1,
            slug="plan-low",
            status="draft",
            priority="low",
        )
        self.rb.review(
            "rd0002",
            when="2026-11-21",
            set="settwo",
            order=1,
            slug="plan-low",
            reviewer="test-agent",
            verdict="APPROVE",
            rounds=[
                rf.Round(
                    1,
                    (),
                    (
                        rf.Decision(
                            id="D-9",
                            question="Low irreversible?",
                            chosen="remove",
                            alternatives="keep",
                            basis="repo",
                            reversible="no",
                        ),
                    ),
                )
            ],
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_review_decisions_selectors_irreversible_json_and_agent(self) -> None:
        # Unfiltered JSON returns all 3 decisions with cmd="show review-decisions".
        rc_j, out_j, _ = _run_cli(
            ["show", "review-decisions", "--json", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_j, 0)
        parsed = json.loads(out_j)
        self.assertEqual(parsed["command"], "show review-decisions")
        self.assertEqual(parsed["data"]["total"], 3)

        # Normalized selector flags filter by subject artifact (-p high, --sid settwo).
        rc_p, out_p, _ = _run_cli(
            [
                "show",
                "review-decisions",
                "-p",
                "high",
                "--irreversible",
                "--json",
                "--dir",
                str(self.tmp),
            ]
        )
        self.assertEqual(rc_p, 0)
        data_p = json.loads(out_p)["data"]
        self.assertEqual([d["id"] for d in data_p["decisions"]], ["D-2"])

        rc_sid, out_sid, _ = _run_cli(
            [
                "show",
                "review-decisions",
                "--sid",
                "settwo",
                "--json",
                "--dir",
                str(self.tmp),
            ]
        )
        self.assertEqual(rc_sid, 0)
        self.assertEqual(
            [d["id"] for d in json.loads(out_sid)["data"]["decisions"]], ["D-9"]
        )

        # Positional selector + --agent emits schema-valid aw.agent/v1 record with updated cmd/next.
        rc_a, out_a, _ = _run_cli(
            ["show", "review-decisions", "rd0001", "--agent", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_a, 0)
        rec = json.loads(out_a.strip().splitlines()[-1])
        agent_schema.assert_valid_agent_record(rec)
        self.assertEqual(rec["cmd"], "show review-decisions")
        self.assertEqual(rec["next"], "aw show review-decisions --irreversible")


@pytest.mark.core
class TestShowGraduationView(unittest.TestCase):
    """Case (c): `aw show graduation <id6>` with `--kind`, selector narrowing on reverse+forward, and missing-source exit 2."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aw_show_grad_")).resolve()
        self.rb = RecordBuilder(self.tmp)
        self.rb.backlog(
            id6="bg0001",
            when="2026-11-20",
            status="graduated",
            set="gradsrc",
            order=1,
            slug="source-item",
            summary="Source backlog item",
            graduated_to="fwdset",
        )
        # Reverse-linked plans citing bg0001 (one approved/high, one executed/low)
        self.rb.plan(
            id6="gr0001",
            title="Rev High",
            when="2026-11-20",
            set="revset",
            order=1,
            slug="rev-high",
            status="approved",
            priority="high",
            from_backlog="bg0001",
        )
        self.rb.plan(
            id6="gr0002",
            title="Rev Executed",
            when="2026-11-21",
            set="revset2",
            order=1,
            slug="rev-exec",
            status="executed",
            priority="low",
            disposition="executed",
            from_backlog="bg0001",
        )
        # Forward-linked plans in `fwdset` (one approved/high, one executed/low)
        self.rb.plan(
            id6="gf0001",
            title="Fwd High",
            when="2026-11-20",
            set="fwdset",
            order=1,
            slug="fwd-high",
            status="approved",
            priority="high",
        )
        self.rb.plan(
            id6="gf0002",
            title="Fwd Executed",
            when="2026-11-21",
            set="fwdset",
            order=2,
            slug="fwd-exec",
            status="executed",
            priority="low",
            disposition="executed",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_graduation_kind_selectors_and_missing_source(self) -> None:
        # --kind spec yields 0 reverse links (source is backlog, proving dest="source_kind" works)
        rc_sp, out_sp, _ = _run_cli(
            [
                "show",
                "graduation",
                "bg0001",
                "--kind",
                "spec",
                "--json",
                "--dir",
                str(self.tmp),
            ]
        )
        self.assertEqual(rc_sp, 0)
        data_sp = json.loads(out_sp)["data"]
        self.assertEqual(data_sp["source_kind"], "spec")
        self.assertEqual(data_sp["artifact_count"], 0)

        # --kind backlog + selector -p high narrows BOTH reverse and forward artifacts and recomputes counts.
        rc_bk, out_bk, _ = _run_cli(
            [
                "show",
                "graduation",
                "bg0001",
                "--kind",
                "backlog",
                "-p",
                "high",
                "--json",
                "--dir",
                str(self.tmp),
            ]
        )
        self.assertEqual(rc_bk, 0)
        data_bk = json.loads(out_bk)["data"]
        self.assertEqual(data_bk["source_kind"], "backlog")
        self.assertEqual([a["id6"] for a in data_bk["artifacts"]], ["gr0001"])
        self.assertEqual(data_bk["artifact_count"], 1)
        self.assertEqual(data_bk["setids"], ["revset"])
        self.assertEqual(data_bk["terminal_count"], 0)
        self.assertEqual([a["id6"] for a in data_bk["forward_artifacts"]], ["gf0001"])
        self.assertEqual(data_bk["forward_count"], 1)

        # Missing required <source> exits 2.
        rc_miss, _, _ = _run_cli(["show", "graduation", "--dir", str(self.tmp)])
        self.assertEqual(rc_miss, 2)


@pytest.mark.core
class TestShowBoardHistoryRunsArtifactAndFallbacks(unittest.TestCase):
    """Cases (d)-(h): board, durable history parity, isolated runs flags, artifact escape hatch, and refusals."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aw_show_views_")).resolve()
        self.rb = RecordBuilder(self.tmp)
        self.rb.plan(
            id6="bd0001",
            title="Board Approved",
            when="2026-11-20",
            set="bset",
            order=1,
            slug="board-approved",
            status="approved",
            priority="high",
            history=[
                "- 2026-11-21 approved (aw set): maintainer approved",
                "- 2026-11-20 draft (author): created",
            ],
            body="BODY_BD0001\n",
        )
        self.rb.plan(
            id6="bd0002",
            title="Board Draft",
            when="2026-11-21",
            set="bset",
            order=2,
            slug="board-draft",
            status="draft",
            priority="low",
            body="BODY_BD0002\n",
        )
        # Artifacts whose set ID or filename fragment collides with reserved view names.
        self.rb.plan(
            id6="rs0001",
            title="Reserved Board Set",
            when="2026-11-22",
            set="board",
            order=1,
            slug="reserved-board",
            status="approved",
            body="BODY_RESERVED_BOARD\n",
        )
        self.rb.plan(
            id6="rs0002",
            title="Reserved Decisions Fragment",
            when="2026-11-22",
            set="misc",
            order=1,
            slug="review-decisions",
            status="approved",
            body="BODY_RESERVED_DECISIONS\n",
        )
        self.rb.plan(
            id6="rs0003",
            title="Reserved Runs Set",
            when="2026-11-22",
            set="runs",
            order=1,
            slug="reserved-runs",
            status="approved",
            body="BODY_RESERVED_RUNS\n",
        )
        # Machine-local sidecar history distinct from durable metadata history.
        history_sidecar = self.tmp / ".aw" / "records" / "history.jsonl"
        history_sidecar.write_text(
            json.dumps(
                {
                    "id6": "bd0001",
                    "date": "2026-11-22",
                    "workflow": "sidecar-only",
                    "actor": "local",
                    "message": "SIDECAR_ONLY_EVENT",
                }
            )
            + "\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_d_show_board_matches_ipd_board_with_selectors(self) -> None:
        rc_sb, out_sb, _ = _run_cli(
            [
                "show",
                "board",
                "-p",
                "high",
                "--sid",
                "bset",
                "--json",
                "--dir",
                str(self.tmp),
            ]
        )
        rc_ib, out_ib, _ = _run_cli(
            [
                "ipd",
                "board",
                "-p",
                "high",
                "--sid",
                "bset",
                "--json",
                "--dir",
                str(self.tmp),
            ]
        )
        self.assertEqual(rc_sb, 0)
        self.assertEqual(rc_ib, 0)
        self.assertEqual(json.loads(out_sb)["data"], json.loads(out_ib)["data"])
        self.assertIn("bd0001", out_sb)
        self.assertNotIn("bd0002", out_sb)

    def test_e_show_history_matches_durable_history_and_leaves_record_history_intact(
        self,
    ) -> None:
        # Human durable history parity between `aw show history <id6>` and `aw show <id6> --history`.
        rc_v, out_v, _ = _run_cli(["show", "history", "bd0001", "--dir", str(self.tmp)])
        rc_f, out_f, _ = _run_cli(
            ["show", "bd0001", "--history", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_v, 0)
        self.assertEqual(rc_f, 0)
        self.assertEqual(out_v, out_f)
        self.assertNotIn("SIDECAR_ONLY_EVENT", out_v)

        # --format json parity
        rc_vj, out_vj, _ = _run_cli(
            ["show", "history", "bd0001", "--format", "json", "--dir", str(self.tmp)]
        )
        rc_fj, out_fj, _ = _run_cli(
            ["show", "bd0001", "--history", "--format", "json", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_vj, 0)
        self.assertEqual(rc_fj, 0)
        self.assertEqual(json.loads(out_vj), json.loads(out_fj))

        # --agent parity
        rc_va, out_va, _ = _run_cli(
            ["show", "history", "bd0001", "--agent", "--dir", str(self.tmp)]
        )
        rc_fa, out_fa, _ = _run_cli(
            ["show", "bd0001", "--history", "--agent", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_va, 0)
        self.assertEqual(rc_fa, 0)
        rec_va = json.loads(out_va.strip().splitlines()[-1])
        rec_fa = json.loads(out_fa.strip().splitlines()[-1])
        agent_schema.assert_valid_agent_record(rec_va)
        self.assertEqual(rec_va, rec_fa)

        # Machine-local sidecar stays on `aw record-history <id6>`.
        rc_rh, out_rh, _ = _run_cli(
            ["record-history", "bd0001", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_rh, 0)
        self.assertIn("SIDECAR_ONLY_EVENT", out_rh)

        # Missing required <id6> exits 2.
        rc_miss, _, _ = _run_cli(["show", "history", "--dir", str(self.tmp)])
        self.assertEqual(rc_miss, 2)

    def test_f_show_runs_isolated_viewer_flags_and_parent_flag_refusals(self) -> None:
        # `_runs_viewer_flags` (`-s`, `-S`, `--failed`, `--last`) parse cleanly on `show runs`.
        for extra in (["-s"], ["-S"], ["--failed"], ["--last", "2"]):
            rc, out, err = _run_cli(["show", "runs", *extra, "--dir", str(self.tmp)])
            self.assertEqual(rc, 0, f"show runs {extra} failed: {out}\n{err}")

        # Artifact selector flags, --history, and --format before `runs` exit 2.
        for bad_argv in (
            ["show", "-s", "approved", "runs", "--dir", str(self.tmp)],
            ["show", "--sid", "bset", "runs", "--dir", str(self.tmp)],
            ["show", "--history", "runs", "--dir", str(self.tmp)],
            ["show", "--format", "json", "runs", "--dir", str(self.tmp)],
            ["show", "-s", "approved", "runs", "--agent", "--dir", str(self.tmp)],
        ):
            rc, out, err = _run_cli(bad_argv)
            self.assertEqual(rc, 2, f"expected exit 2 for {bad_argv}, got {rc}")
            if "--agent" in bad_argv:
                rec = json.loads(out.strip().splitlines()[-1])
                agent_schema.assert_valid_agent_record(rec)
                self.assertEqual(rec["outcome"], "cannot-run")
                self.assertEqual(rec["exit"], 2)

    def test_g_show_artifact_escape_hatch_and_option_before_positional_bare_show(
        self,
    ) -> None:
        # Escape hatch resolves records colliding with reserved view names.
        for token, expected_body in (
            ("board", "BODY_RESERVED_BOARD"),
            ("review-decisions", "BODY_RESERVED_DECISIONS"),
            ("runs", "BODY_RESERVED_RUNS"),
        ):
            rc, out, err = _run_cli(["show", "artifact", token, "--dir", str(self.tmp)])
            self.assertEqual(rc, 0, f"show artifact {token} failed: {err}")
            self.assertIn(expected_body, out)

        # Option-before-positional bare `aw show --history <id6>` and `aw show -s approved <setid>`.
        rc_h_before, out_h_before, _ = _run_cli(
            ["show", "--history", "bd0001", "--dir", str(self.tmp)]
        )
        rc_h_after, out_h_after, _ = _run_cli(
            ["show", "bd0001", "--history", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_h_before, 0)
        self.assertEqual(out_h_before, out_h_after)

        rc_s_before, out_s_before, _ = _run_cli(
            ["show", "-s", "approved", "bset", "--dir", str(self.tmp)]
        )
        self.assertEqual(rc_s_before, 0)
        self.assertIn("BODY_BD0001", out_s_before)
        self.assertNotIn("BODY_BD0002", out_s_before)

    def test_h_bare_show_and_invalid_selector_expressions_exit_2(self) -> None:
        # Bare `aw show` exits 2 in human, --agent, and --json modes.
        rc_h, out_h, err_h = _run_cli(["show"])
        self.assertEqual(rc_h, 2)
        self.assertEqual(out_h, "")
        self.assertIn("aw show", err_h)

        rc_a, out_a, _ = _run_cli(["show", "--agent"])
        self.assertEqual(rc_a, 2)
        rec = json.loads(out_a.strip().splitlines()[-1])
        agent_schema.assert_valid_agent_record(rec)
        self.assertEqual(rec["kind"], "error")
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)

        rc_j, out_j, _ = _run_cli(["show", "--json"])
        self.assertEqual(rc_j, 2)
        jdata = json.loads(out_j)
        self.assertEqual(jdata["status"], "cannot-run")
        self.assertEqual(jdata["exit_code"], 2)

        # Invalid selector expressions exit 2 naming the offending token across views.
        for bad_argv in (
            ["show", "stale-reviews", "-d", "not-a-date", "--dir", str(self.tmp)],
            ["show", "review-decisions", "-d", "not-a-date", "--dir", str(self.tmp)],
            [
                "show",
                "graduation",
                "bd0001",
                "-d",
                "not-a-date",
                "--dir",
                str(self.tmp),
            ],
            ["show", "board", "-d", "not-a-date", "--dir", str(self.tmp)],
            ["show", "artifact", "bd0001", "-d", "not-a-date", "--dir", str(self.tmp)],
            ["show", "bd0001", "-d", "not-a-date", "--dir", str(self.tmp)],
        ):
            rc, out, err = _run_cli(bad_argv)
            self.assertEqual(rc, 2, f"expected exit 2 for {bad_argv}")
            self.assertIn("not-a-date", out + err, f"token not named for {bad_argv}")


if __name__ == "__main__":
    unittest.main()

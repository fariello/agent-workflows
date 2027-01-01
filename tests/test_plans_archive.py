"""Tests for plans weekly shards + archival (Set plans-adopter, Order 05).

Stdlib unittest, git-backed throwaway repos. Verifies the shard-move helper (correct weekly shard,
unchanged filename + Id, tracked git rename, citation no-op, recursive-manifest visibility),
targeted archive, the aged sweep with preview, and the INDEX refresh.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

from agent_workflows import plans_archive as A
from agent_workflows import plans_index as I
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder, assert_field


def _init_git(root: Path):
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
    _chain.write_metadata_schema(root, 2)


def _plan(
    root,
    disposition,
    name,
    *,
    plan_id,
    date_="20260701",
    set_id=None,
    order=None,
    raw_date=None,
    include_date=True,
):
    when = (
        f"{date_[:4]}-{date_[4:6]}-{date_[6:8]}"
        if len(date_) == 8 and date_.isdigit()
        else date_
    )
    fields: dict[str, object] = {
        "status": "executed",
        "plan_role": "child",
        "title": "x",
        "author": "t",
        "priority": "medium",
        "work_kind": "chore",
    }
    if include_date and raw_date is None:
        fields["created_day"] = when
    if set_id:
        fields["set"] = set_id
        fields["order"] = int(order) if order is not None else 1
    raw_fields: dict[str, object] = {}
    if raw_date is not None:
        raw_fields["created_day"] = raw_date
    return RecordBuilder(root).materialize(
        "ipd",
        id6=plan_id,
        fields=fields,
        body="# IPD: x\n\n## Goal\n\nx\n",
        destination=f"plans/{disposition}/{name}",
        raw_fields=raw_fields or None,
    )


class ShardMoveTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.pdir = self.root / ".aw" / "records" / "plans"
        self.p = _plan(
            self.root, "executed", "20260701-grp-00-aaaaaa-x.md", plan_id="aaaaaa"
        )

    def test_shard_move_correct_week_keeps_name_and_id(self):
        mv = A.plan_shard_move(self.pdir, self.p)
        self.assertIsNotNone(mv)
        # 20260701 -> monthly shard 202607
        self.assertIn("executed/202607/", mv.new_path.as_posix())
        self.assertEqual(mv.new_path.name, self.p.name)  # filename unchanged
        A.apply_shard_moves(self.root, self.pdir, [mv])
        moved = list((self.pdir / "executed" / "202607").glob("*aaaaaa*.md"))
        self.assertEqual(len(moved), 1)
        assert_field(moved[0], "id", "aaaaaa")

    def test_move_is_tracked_git_rename(self):
        mv = A.plan_shard_move(self.pdir, self.p)
        A.apply_shard_moves(self.root, self.pdir, [mv])
        out = subprocess.run(
            ["git", "-C", str(self.root), "status", "--porcelain"],
            capture_output=True,
            text=True,
        ).stdout
        # The move is staged (git mv), so the tree is not showing an untracked add for it.
        self.assertNotIn("?? .aw/records/plans/executed/202607", out)

    def test_pending_not_eligible(self):
        p2 = _plan(
            self.root, "pending", "20260701-grp-00-bbbbbb-y.md", plan_id="bbbbbb"
        )
        self.assertIsNone(A.plan_shard_move(self.pdir, p2))

    def test_sharded_plan_visible_in_manifest(self):
        mv = A.plan_shard_move(self.pdir, self.p)
        A.apply_shard_moves(self.root, self.pdir, [mv])
        entries, _ = I.scan_plans(self.pdir)
        e = [x for x in entries if x.plan_id == "aaaaaa"]
        self.assertEqual(len(e), 1)
        self.assertEqual(
            e[0].disposition, "executed"
        )  # top-level disposition preserved

    def test_shard_move_absent_date_uses_filename_tier(self):
        p = _plan(
            self.root,
            "executed",
            "20260714-grp-03-abc123-probe.ipd.md",
            plan_id="abc123",
            include_date=False,
        )
        mv = A.plan_shard_move(self.pdir, p)
        self.assertIsNotNone(mv)
        self.assertEqual(mv.new_path.parent.name, "202607")

    def test_shard_move_malformed_date_uses_filename_tier(self):
        p = _plan(
            self.root,
            "executed",
            "20260715-grp-03-abc124-probe.ipd.md",
            plan_id="abc124",
            raw_date="2026-07-23 (fleshed 2026-07-26 from research)",
        )
        mv = A.plan_shard_move(self.pdir, p)
        self.assertIsNotNone(mv)
        self.assertEqual(mv.new_path.parent.name, "202607")

    def test_shard_move_impossible_filename_date_falls_back_to_last_resort(self):
        p = _plan(
            self.root,
            "executed",
            "20261399-grp-03-abc125-probe.ipd.md",
            plan_id="abc125",
            include_date=False,
        )
        mv = A.plan_shard_move(self.pdir, p)
        self.assertIsNotNone(mv)
        self.assertEqual(mv.new_path.parent.name, "202601")

    def test_shard_move_good_date_guard(self):
        p = _plan(
            self.root,
            "executed",
            "20260716-grp-03-abc126-probe.ipd.md",
            plan_id="abc126",
            date_="20260716",
        )
        mv = A.plan_shard_move(self.pdir, p)
        self.assertIsNotNone(mv)
        self.assertEqual(mv.new_path.parent.name, "202607")

    def test_already_sharded_plan_ineligible_for_rearchival(self):
        mv = A.plan_shard_move(self.pdir, self.p)
        self.assertIsNotNone(mv)
        A.apply_shard_moves(self.root, self.pdir, [mv])
        self.assertIsNone(A.plan_shard_move(self.pdir, mv.new_path))


class ArchiveVerbTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.pdir = self.root / ".aw" / "records" / "plans"

    def test_targeted_archive_by_id(self):
        import argparse

        _plan(self.root, "executed", "20260701-grp-00-aaaaaa-x.md", plan_id="aaaaaa")
        rc = A.run_archive(
            argparse.Namespace(target="aaaaaa", dir=str(self.root), apply=True)
        )
        self.assertEqual(rc, 0)
        self.assertEqual(len(list((self.pdir / "executed").rglob("*aaaaaa*.md"))), 1)
        self.assertTrue(list((self.pdir / "executed" / "202607").glob("*aaaaaa*.md")))

    def test_archive_self_commit_message_omits_index_regeneration(self):
        import argparse
        import json

        project_cfg = self.root / ".aw" / "config" / "project.json"
        cfg_data = json.loads(project_cfg.read_text(encoding="utf-8"))
        cfg_data["records_backend"] = "repository"
        project_cfg.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8")

        plan_name = "20260701-grp-01-cmt001-x.ipd.md"
        _plan(self.root, "executed", plan_name, plan_id="cmt001")
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "fixture: add executed plan"],
            cwd=self.root,
            check=True,
        )

        rc = A.run_archive(
            argparse.Namespace(
                target="cmt001",
                dir=str(self.root),
                apply=True,
                commit=True,
                no_commit=False,
            )
        )
        self.assertEqual(rc, 0)

        subject = subprocess.run(
            ["git", "log", "-1", "--format=%s"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        self.assertEqual(subject, "chore(plans): archive aged artifacts")
        self.assertNotIn("index", subject.lower())

        committed_files = subprocess.run(
            ["git", "show", "--name-only", "--format=", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        self.assertIn(f".aw/records/plans/executed/202607/{plan_name}", committed_files)
        self.assertIn(".aw/records/meta/cmt001.jsonl", committed_files)
        self.assertFalse(
            any(path.endswith(("INDEX.json", "INDEX.md")) for path in committed_files)
        )
        for index_name in ("INDEX.json", "INDEX.md"):
            self.assertFalse((self.pdir / index_name).exists())

    def test_sweep_selects_aged_only(self):
        _plan(
            self.root,
            "executed",
            "20260101-grp-00-oldddd-o.md",
            plan_id="oldddd",
            date_="20260101",
        )
        recent = date.today().strftime("%Y%m%d")
        _plan(
            self.root,
            "executed",
            f"{recent}-grp-01-newwww-n.md",
            plan_id="newwww",
            date_=recent,
        )
        cands = {p.name for p in A.sweep_candidates(self.pdir)}
        self.assertTrue(any("oldddd" in n for n in cands))
        self.assertFalse(any("newwww" in n for n in cands))

    def test_sweep_set_cohesion(self):
        # Set with 1 old plan and 1 brand new plan -> neither swept
        recent = date.today().strftime("%Y%m%d")
        _plan(
            self.root,
            "executed",
            "20260101-mixset-00-mixol1-m1.md",
            plan_id="mixol1",
            date_="20260101",
            set_id="mixset",
            order="00",
        )
        _plan(
            self.root,
            "executed",
            f"{recent}-mixset-01-mixne1-m2.md",
            plan_id="mixne1",
            date_=recent,
            set_id="mixset",
            order="01",
        )

        # Set with all old plans -> all swept together
        _plan(
            self.root,
            "executed",
            "20260101-oldset-00-oldp01-o1.md",
            plan_id="oldp01",
            date_="20260101",
            set_id="oldset",
            order="00",
        )
        _plan(
            self.root,
            "executed",
            "20260105-oldset-01-oldp02-o2.md",
            plan_id="oldp02",
            date_="20260105",
            set_id="oldset",
            order="01",
        )

        cands = {p.name for p in A.sweep_candidates(self.pdir)}
        self.assertFalse(any("mixol1" in n for n in cands))
        self.assertFalse(any("mixne1" in n for n in cands))
        self.assertTrue(any("oldp01" in n for n in cands))
        self.assertTrue(any("oldp02" in n for n in cands))

    def test_sweep_custom_age_duration(self):
        import argparse

        _plan(
            self.root,
            "executed",
            "20260101-age-00-agedoc-a.md",
            plan_id="agedoc",
            date_="20260101",
        )
        # --age 1y -> not swept (pinned clock so 20260101 stays < 365d old)
        fixed_today = date(2026, 8, 24)
        cands_1y = A.sweep_candidates(
            self.pdir, older_than_days=365.0, today=fixed_today
        )
        self.assertFalse(any("agedoc" in p.name for p in cands_1y))

        # --age 5d -> swept
        cands_5d = A.sweep_candidates(self.pdir, older_than_days=5.0, today=fixed_today)
        self.assertTrue(any("agedoc" in p.name for p in cands_5d))

        # CLI call
        args = argparse.Namespace(
            target=None, dir=str(self.root), age="5d", apply=False
        )
        self.assertEqual(A.run_archive(args), 0)

        # Invalid age
        bad_args = argparse.Namespace(
            target=None, dir=str(self.root), age="invalid", apply=False
        )
        self.assertEqual(A.run_archive(bad_args), 2)

    def test_sweep_excludes_young_plan_with_unusable_date(self):
        # Exercises the no-Set else branch of sweep_candidates (F-03), where an unusable date
        # causes early sweep because min(set_ages) cannot protect it. The multi-member set-cohesion
        # branch was deliberately not used because min(set_ages) would have masked the defect at HEAD.
        _plan(
            self.root,
            "executed",
            "20260714-noset-01-bad001-b.ipd.md",
            plan_id="bad001",
            include_date=False,
            set_id=None,
        )
        _plan(
            self.root,
            "executed",
            "20260714-noset-02-good01-g.ipd.md",
            plan_id="good01",
            date_="20260714",
            set_id=None,
        )
        cands = [
            p.name
            for p in A.sweep_candidates(
                self.pdir, older_than_days=14, today=date(2026, 7, 20)
            )
        ]
        self.assertFalse(
            any("good01" in n for n in cands),
            f"good-Date sibling unexpectedly in candidates: {cands}",
        )
        self.assertFalse(
            any("bad001" in n for n in cands),
            f"6-day-old plan unexpectedly in candidates: {cands}",
        )


class DefaultAgeTests(unittest.TestCase):
    def test_default_age(self):
        self.assertEqual(A.DEFAULT_SWEEP_AGE_DAYS, 14)
        self.assertEqual(A.TERMINAL_DIRS, ("executed", "superseded", "not-executed"))


if __name__ == "__main__":
    unittest.main()

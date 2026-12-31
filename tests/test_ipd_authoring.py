"""Tests for aw ipd scaffold + non-destructive sync (Set ipd-structure, Order 03).

Covers scaffold args/defaults/metadata + dry-run/apply/overwrite + atomic write; sync placeholder
recognition, monotonic watermark assignment, gap stability, no-reuse-after-deletion, matching V
skeletons, content preservation, and refusal after execution/approval. Stdlib unittest.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from agent_workflows import artifact_meta as _meta
from agent_workflows import ipd_authoring as A
from agent_workflows import ipd_lint as L
from agent_workflows import ipd_schema as S
from tests.record_builder import RecordBuilder, assert_field


def _init_project(root: Path) -> Path:
    (root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "config" / "project.json").write_text(
        '{"metadata_schema": 2}\n', encoding="utf-8"
    )
    pending = root / ".aw" / "records" / "plans" / "pending"
    pending.mkdir(parents=True, exist_ok=True)
    return pending


def _ns(**kw) -> argparse.Namespace:
    base = dict(
        kind=None,
        title=None,
        path=None,
        set=None,
        order=None,
        author=None,
        dir=None,
        apply=False,
        overwrite=False,
        legacy_name=True,
        # planprio 17mox-xoc89: scaffold refuses without decided values (or --from-backlog).
        priority="medium",
        work_kind="chore",
        from_backlog=None,
    )
    base.update(kw)
    return argparse.Namespace(**base)


def _run(fn, ns) -> tuple:
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = fn(ns)
    return rc, buf.getvalue()


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.plans = _init_project(self.tmp)

    def test_dry_run_writes_nothing(self):
        target = self.plans / "a.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(
                kind="child",
                title="t (Set x, Order 1)",
                path=str(target),
                dir=str(self.tmp),
                set="x",
                order=1,
                author="tester",
            ),
        )
        self.assertEqual(rc, 0, out)
        self.assertFalse(target.exists())
        self.assertTrue("would write" in out or "create" in out or "applied" in out)

    def test_apply_writes_conforming_child(self):
        target = self.plans / "b.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(
                kind="child",
                title="t (Set x, Order 1)",
                path=str(target),
                dir=str(self.tmp),
                set="x",
                order=1,
                author="tester",
                apply=True,
            ),
        )
        self.assertEqual(rc, 0, out)
        self.assertTrue(target.exists())
        res = L.lint_file(target, checkpoint="author")
        self.assertEqual(
            res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res.diagnostics],
        )

    def test_scaffold_emits_scope_paths_stub(self):
        # Order 74set-jog30: scaffold records a Scope-Paths metadata stub in the companion log, and
        # the scaffolded plan still lints clean at the author phase.
        target = self.plans / "20260824-x-01-abc123-t.ipd.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(
                kind="child",
                title="t",
                path=str(target),
                dir=str(self.tmp),
                set="x",
                order=1,
                author="tester",
                legacy_name=False,
                apply=True,
            ),
        )
        self.assertEqual(rc, 0, out)
        assert_field(
            target,
            "scope_paths",
            "TODO (comma-separated repo-relative paths or pathspecs)",
        )
        res = L.lint_file(target, checkpoint="author")
        self.assertEqual(
            res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res.diagnostics],
        )

    def test_apply_writes_conforming_orchestrator(self):
        target = self.plans / "orch.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(
                kind="orchestrator",
                title="o (Set x, Order 0)",
                path=str(target),
                dir=str(self.tmp),
                set="x",
                order=0,
                author="tester",
                apply=True,
            ),
        )
        self.assertEqual(rc, 0, out)
        res = L.lint_file(target, checkpoint="author")
        self.assertEqual(
            res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res.diagnostics],
        )

    def test_scaffold_emits_unique_valid_id(self):
        # plans-adopter Order 02: scaffold emits a valid, collision-checked id6.
        def _scaffold(name):
            target = self.plans / name
            rc, out = _run(
                A.run_scaffold,
                _ns(
                    kind="child",
                    title="t (Set x, Order 1)",
                    path=str(target),
                    dir=str(self.tmp),
                    set="x",
                    order=1,
                    author="tester",
                    apply=True,
                ),
            )
            self.assertEqual(rc, 0, out)
            return _meta.read_mirror_id6(target.read_text(encoding="utf-8"))

        id_a = _scaffold("ida.md")
        id_b = _scaffold("idb.md")
        self.assertIsNotNone(id_a)
        self.assertIsNotNone(id_b)
        self.assertNotEqual(id_a, id_b)

    def test_overwrite_refused_without_flag(self):
        target = self.plans / "c.md"
        target.write_text("existing\n")
        rc, out = _run(
            A.run_scaffold,
            _ns(
                kind="child",
                title="t (Set x, Order 1)",
                path=str(target),
                dir=str(self.tmp),
                set="x",
                order=1,
                author="tester",
                apply=True,
            ),
        )
        self.assertEqual(rc, 1)
        self.assertTrue(
            "refusing to overwrite" in out
            or "ipd.scaffold_refused" in out
            or "findings" in out
        )
        self.assertEqual(target.read_text(), "existing\n")

    def test_orchestrator_order_must_be_zero(self):
        target = self.tmp / "d.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(
                kind="orchestrator",
                title="t (Set x, Order 1)",
                path=str(target),
                set="x",
                order=1,
                author="tester",
                apply=True,
            ),
        )
        self.assertEqual(rc, 2)

    def test_set_without_order_rejected(self):
        target = self.tmp / "e.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(kind="child", title="t", path=str(target), set="x", author="tester"),
        )
        self.assertEqual(rc, 2)
        self.assertIn("--order is required", out)

    def test_order_without_set_rejected(self):
        target = self.tmp / "e2.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(kind="child", title="t", path=str(target), order=1, author="tester"),
        )
        self.assertEqual(rc, 2)
        self.assertIn("--set is required", out)

    def test_author_required(self):
        target = self.tmp / "f.md"
        old = os.environ.pop("AW_IPD_AUTHOR", None)
        try:
            rc, out = _run(
                A.run_scaffold,
                _ns(
                    kind="child",
                    title="t (Set x, Order 1)",
                    path=str(target),
                    set="x",
                    order=1,
                ),
            )
            self.assertEqual(rc, 2)
        finally:
            if old is not None:
                os.environ["AW_IPD_AUTHOR"] = old

    def test_scaffold_with_dir_writes_inside_target_without_climbing(self):
        """aw ipd scaffold --dir <target> --apply writes inside <target> without climbing to cwd's project."""
        cwd_proj = self.tmp / "cwd_proj"
        cwd_pending = cwd_proj / ".aw" / "records" / "plans" / "pending"
        cwd_pending.mkdir(parents=True)

        target_proj = self.tmp / "target_proj"
        target_pending = target_proj / ".aw" / "records" / "plans" / "pending"
        target_pending.mkdir(parents=True)

        repo_root = Path(__file__).resolve().parent.parent
        env = dict(os.environ)
        env["PYTHONPATH"] = str(repo_root)
        env["AW_NO_REEXEC"] = "1"

        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "agent_workflows",
                "ipd",
                "scaffold",
                "--dir",
                str(target_proj),
                "--kind",
                "child",
                "--order",
                "1",
                "--set",
                "tset",
                "--title",
                "Target Plan",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--apply",
            ],
            cwd=str(cwd_proj),
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(
            res.returncode, 0, f"scaffold failed: {res.stdout} {res.stderr}"
        )
        self.assertIn("wrote ", res.stdout)
        target_plans = list(target_pending.glob("*.md"))
        self.assertEqual(len(target_plans), 1, "plan must be written in target_proj")
        cwd_plans = list(cwd_pending.glob("*.md"))
        self.assertEqual(len(cwd_plans), 0, "cwd_proj pending must remain empty")

    def test_scaffold_without_dir_in_uninstalled_repo_or_non_project_refuses(self):
        """aw ipd scaffold --apply without --dir inside an uninstalled repo/dir refuses with exit 2 and creates no records."""
        outer_proj = self.tmp / "outer_proj"
        (outer_proj / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
        inner_uninstalled = outer_proj / "inner_repo"
        inner_uninstalled.mkdir()
        subprocess.run(
            ["git", "init", "-b", "main", str(inner_uninstalled)],
            check=True,
            capture_output=True,
        )

        repo_root = Path(__file__).resolve().parent.parent
        env = dict(os.environ)
        env["PYTHONPATH"] = str(repo_root)
        env["AW_NO_REEXEC"] = "1"

        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "agent_workflows",
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--order",
                "1",
                "--set",
                "tset",
                "--title",
                "Nested Plan",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--apply",
            ],
            cwd=str(inner_uninstalled),
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(
            res.returncode, 2, "scaffold without --dir in uninstalled repo must exit 2"
        )
        out = res.stdout + res.stderr
        self.assertIn("no AW project found", out)
        self.assertTrue("aw install" in out or "pass --dir" in out)
        self.assertFalse(
            (inner_uninstalled / ".aw").exists(),
            "must not create .aw in uninstalled repo",
        )
        outer_plans = list(
            (outer_proj / ".aw" / "records" / "plans" / "pending").glob("*.md")
        )
        self.assertEqual(len(outer_plans), 0, "must not write plan into outer project")


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.plans = _init_project(self.tmp)
        self.path = self.plans / "plan.md"
        rc, out = _run(
            A.run_scaffold,
            _ns(
                kind="child",
                title="t (Set x, Order 1)",
                path=str(self.path),
                dir=str(self.tmp),
                set="x",
                order=1,
                author="tester",
                apply=True,
            ),
        )
        self.assertEqual(rc, 0, out)

    def _add_unassigned(self, n=1):
        t = self.path.read_text()
        marker = "  - Execution state: pending\n"
        idx = t.index(marker) + len(marker)
        block = ""
        for _ in range(n):
            block += (
                f"- [ ] {A.UNASSIGNED_MARKER} TODO action.\n  - Depends on: none\n"
                "  - Expected outcome: TODO.\n  - Execution state: pending\n"
            )
        self.path.write_text(t[:idx] + block + t[idx:])

    def test_sync_assigns_from_watermark_and_advances(self):
        self._add_unassigned(2)
        rc, out = _run(A.run_sync, _ns(path=str(self.path), apply=True))
        self.assertEqual(rc, 0, out)
        t = self.path.read_text()
        # scaffold shipped E-01 (watermark 01); two new leaves -> E-02, E-03; watermark -> 03.
        self.assertIn("- [ ] E-02", t)
        self.assertIn("- [ ] E-03", t)
        assert_field(self.path, "highest_e_allocated", "03")
        self.assertIn("- [ ] V-02 validates E-02", t)
        self.assertIn("- [ ] V-03 validates E-03", t)
        res = L.lint_file(self.path, checkpoint="author")
        self.assertEqual(
            res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res.diagnostics],
        )

    def test_sync_backfills_missing_id_and_leaves_present_id(self):
        # Rule 3: legacy bullet-format `- Id:` backfill is this test's subject.
        import re as _re

        legacy_path = self.tmp / "legacy_noid.md"
        legacy_text = (
            "# IPD: Legacy\n\n"
            "- Date: 2026-08-24\n"
            "- Kind: child\n"
            "- Status: draft\n"
            "- Set: x\n"
            "- Order: 1\n"
            "- Highest E allocated: 01\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [ ] E-01 Do one thing.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done.\n"
            "  - Execution state: pending\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: check.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n"
        )
        legacy_path.write_text(legacy_text, encoding="utf-8")
        rc, out = _run(A.run_sync, _ns(path=str(legacy_path), apply=True))
        self.assertEqual(rc, 0, out)
        t_after = legacy_path.read_text(encoding="utf-8")
        m1 = _re.search(r"(?m)^- Id: ([0-9a-z]{6})$", t_after)
        self.assertIsNotNone(m1)  # backfilled
        # Running sync again does not add a second Id or change the existing one.
        existing = m1.group(1)
        _run(A.run_sync, _ns(path=str(legacy_path), apply=True))
        ids = _re.findall(
            r"(?m)^- Id: ([0-9a-z]{6})$", legacy_path.read_text(encoding="utf-8")
        )
        self.assertEqual(ids, [existing])

    def test_sync_backfills_id_on_approved_plan_without_touching_structure(self):
        # Rule 3: legacy approved plan (e.g. migrated by `aw migrate-layout`) must still be
        # able to get its identity handle; only the Id line may change.
        import re as _re

        legacy_path = self.tmp / "legacy_approved.md"
        t = (
            "# IPD: t (Set x, Order 1)\n\n"
            "- Date: 2026-08-24\n"
            "- Kind: child\n"
            "- Status: approved\n"
            "- Set: x\n"
            "- Order: 1\n"
            "- Author: tester\n\n"
            "## Goal\n\nDo work.\n"
        )
        legacy_path.write_text(t, encoding="utf-8")
        rc, out = _run(A.run_sync, _ns(path=str(legacy_path), apply=True))
        self.assertEqual(rc, 0, out)
        after = legacy_path.read_text(encoding="utf-8")
        m = _re.search(r"(?m)^- Id: ([0-9a-z]{6})\n", after)
        self.assertIsNotNone(m)
        self.assertEqual(after.replace(m.group(0), "", 1), t)
        self.assertIn("E/V sync skipped", out)

    def test_dry_run_writes_nothing(self):
        self._add_unassigned(1)
        before = self.path.read_text()
        rc, out = _run(A.run_sync, _ns(path=str(self.path)))
        self.assertEqual(rc, 0)
        self.assertEqual(self.path.read_text(), before)
        self.assertTrue("would assign" in out or "update" in out or "applied" in out)

    def test_no_reuse_after_deleting_highest(self):
        # Assign up to E-03 (watermark 03), then delete the highest E and its V, then add one.
        self._add_unassigned(2)
        _run(A.run_sync, _ns(path=str(self.path), apply=True))
        t = self.path.read_text()
        # remove E-03 leaf + V-03 row (pre-approval deletion of the highest).
        t = re.sub(r"- \[ \] E-03 .*?\n(?:  - .*\n)+", "", t)
        t = re.sub(r"- \[ \] V-03 validates E-03\n(?:  - .*\n)+", "", t)
        self.path.write_text(t)
        assert_field(self.path, "highest_e_allocated", "03")  # watermark not decreased
        # Add a new leaf and sync: it must get E-04 (above watermark), NOT reuse E-03.
        self._add_unassigned(1)
        _run(A.run_sync, _ns(path=str(self.path), apply=True))
        t = self.path.read_text()
        self.assertIn("- [ ] E-04", t)
        self.assertNotIn("- [ ] E-03", t)
        assert_field(self.path, "highest_e_allocated", "04")

    def test_refuses_after_execution_begun(self):
        # Add an unassigned leaf FIRST, then mark the scaffolded E-01 performed -> execution has
        # begun -> sync must refuse (do not consume the pending marker before adding the leaf).
        self._add_unassigned(1)
        t = (
            self.path.read_text()
            .replace("- [ ] E-01", "- [x] E-01")
            .replace(
                "  - Execution state: pending", "  - Execution state: performed", 1
            )
        )
        self.path.write_text(t)
        rc, out = _run(A.run_sync, _ns(path=str(self.path), apply=True))
        self.assertEqual(rc, 1)
        self.assertTrue(
            "execution has begun" in out or "ipd.sync_error" in out or "findings" in out
        )

    def test_refuses_when_approved(self):
        approved_path = Path(
            RecordBuilder(self.tmp).plan(
                id6="app001",
                kind="child",
                title="t (Set x, Order 1)",
                slug="approved-plan",
                author="tester",
                set_name="x",
                order=2,
                status="approved",
                approval="approved by x 2026-08-03",
                body=(
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "- [ ] E-01 existing\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done.\n"
                    "  - Execution state: pending\n"
                    f"- [ ] {A.UNASSIGNED_MARKER} TODO action.\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: TODO.\n"
                    "  - Execution state: pending\n"
                ),
            )
        )
        rc, out = _run(A.run_sync, _ns(path=str(approved_path), apply=True))
        self.assertEqual(rc, 1)
        self.assertTrue(
            "Status is 'approved'" in out
            or "ipd.sync_error" in out
            or "findings" in out
        )

    def test_preserves_existing_content(self):
        # Author real evidence text into V-01, then sync a new leaf; the evidence must survive.
        t = self.path.read_text().replace(
            "  - Required evidence: TODO falsifiable evidence.",
            "  - Required evidence: the artifact exists at PATH-X.",
            1,
        )
        self.path.write_text(t)
        self._add_unassigned(1)
        _run(A.run_sync, _ns(path=str(self.path), apply=True))
        self.assertIn("the artifact exists at PATH-X.", self.path.read_text())

    def test_missing_watermark_refused(self):
        import json as _json

        no_wm_path = Path(
            RecordBuilder(self.tmp).plan(
                id6="nwm001",
                kind="child",
                title="No watermark",
                slug="no-wm",
                author="tester",
                set_name="x",
                order=3,
                status="draft",
                body=(
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "- [ ] E-01 existing\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done.\n"
                    "  - Execution state: pending\n"
                    f"- [ ] {A.UNASSIGNED_MARKER} TODO action.\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: TODO.\n"
                    "  - Execution state: pending\n\n"
                    "## Validation and cross-check (verify before reporting done)\n\n"
                    "- [ ] V-01 validates E-01\n"
                    "  - Required evidence: check.\n"
                    "  - Observed evidence:\n"
                    "  - Result: pending\n\n"
                    "## Approval and execution gate\n\n"
                    "- Size assessment: standard\n"
                ),
            )
        )
        # Remove highest_e_allocated from the create event to simulate a missing watermark.
        log_p = self.tmp / ".aw" / "records" / "meta" / "nwm001.jsonl"
        lines = [
            _json.loads(ln)
            for ln in log_p.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        lines[0].get("fields", {}).pop("highest_e_allocated", None)
        log_p.write_text(
            "\n".join(_json.dumps(ev) for ev in lines) + "\n", encoding="utf-8"
        )
        rc, out = _run(A.run_sync, _ns(path=str(no_wm_path), apply=True))
        self.assertEqual(rc, 1)
        self.assertTrue(
            "Highest E allocated" in out
            or "ipd.sync_error" in out
            or "findings" in out,
            f"Unexpected output: {out!r}",
        )

    def test_no_unassigned_is_noop(self):
        rc, out = _run(A.run_sync, _ns(path=str(self.path), apply=True))
        self.assertEqual(rc, 0)
        self.assertTrue("nothing to sync" in out or "clean" in out)


class AtomicWriteTests(unittest.TestCase):
    def test_atomic_write_leaves_no_temp(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            target = tmp / "x.md"
            A._atomic_write(target, "hello\n")
            self.assertEqual(target.read_text(), "hello\n")
            leftovers = [p for p in tmp.iterdir() if p.name.startswith(".ipd-tmp-")]
            self.assertEqual(leftovers, [])


class AtomicWriteDelegatesToCoreTests(unittest.TestCase):
    """`_atomic_write` must DELEGATE, not duplicate, so plans inherit the shared normalization.

    WHY THIS IS NOT A STYLE POINT (IPD `55qih-yed22` E-10). This module used to keep a byte-for-byte COPY of
    `artifact_core.atomic_write`, and `aw ipd scaffold`/`aw ipd sync` write plans through it. So
    normalizing only the core helper would have left PLANS -- the highest-volume artifact an agent
    writes, and the one the mutating pre-commit hooks reject most often -- entirely un-normalized.
    """

    def test_a_plan_written_through_it_carries_no_trailing_whitespace(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            target = tmp / "p.ipd.md"
            A._atomic_write(target, "# IPD: x\n\nbody with trailing   \nsecond\t\n\n\n")
            text = target.read_text(encoding="utf-8")
            self.assertEqual([ln for ln in text.split("\n") if ln != ln.rstrip()], [])
            self.assertTrue(text.endswith("\n"))
            self.assertFalse(text.endswith("\n\n"))
            self.assertEqual(
                [p for p in tmp.iterdir() if p.name.startswith(".ipd-tmp-")], []
            )

    def test_scaffold_and_sync_both_write_a_clean_plan(self):
        """Proven THROUGH THE REAL VERBS, since the helper alone was never the risk."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            plans = _init_project(tmp)
            target = plans / "20260916-wsprobe-01-zz9zz9-probe.ipd.md"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = A.run_scaffold(
                    _ns(
                        kind="child",
                        title="Probe",
                        path=str(target),
                        dir=str(tmp),
                        set="wsprobe",
                        order=1,
                        author="opencode test",
                        apply=True,
                    )
                )
            self.assertEqual(rc, 0, buf.getvalue())
            scaffolded = target.read_text(encoding="utf-8")
            self.assertEqual(
                [ln for ln in scaffolded.split("\n") if ln != ln.rstrip()], []
            )

            # Hand-inject dirt (NOT through the write path) plus an unassigned leaf, then sync.
            dirty = scaffolded.replace(
                "- [ ] E-01",
                "- [ ] E-NEW a new leaf with trailing whitespace   \n"
                "  - Depends on: none\n"
                "  - Expected outcome: TODO observable result.\n"
                "  - Execution state: pending\n\n"
                "- [ ] E-01",
                1,
            )
            target.write_text(dirty, encoding="utf-8")
            self.assertTrue([ln for ln in dirty.split("\n") if ln != ln.rstrip()])

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = A.run_sync(argparse.Namespace(path=str(target), apply=True))
            self.assertEqual(rc, 0, buf.getvalue())
            synced = target.read_text(encoding="utf-8")
            self.assertEqual([ln for ln in synced.split("\n") if ln != ln.rstrip()], [])


class ScaffoldDurableCarrierGateTests(unittest.TestCase):
    """Scaffolded plans pass the durable-carrier gate without being stubs (plan 55nuj-zit85 E-02)."""

    def test_scaffold_passes_carrier_gate_and_remains_stub_and_flags_on_real_question(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            repo_root = Path(td)
            pending_dir = _init_project(repo_root)
            plan_file = (
                pending_dir / "20260926-carriergate-01-abc123-carrier-gate-probe.ipd.md"
            )
            rc, out = _run(
                A.run_scaffold,
                _ns(
                    kind="child",
                    title="Carrier Gate Probe",
                    path=str(plan_file),
                    dir=str(repo_root),
                    set="carriergate",
                    order=1,
                    author="tester",
                    legacy_name=False,
                    apply=True,
                ),
            )
            self.assertEqual(rc, 0, out)
            text = plan_file.read_text(encoding="utf-8")

            from agent_workflows import check_engine as ce

            # Assertion 1: check_durable_carrier returns no findings for plan AS SCAFFOLDED
            findings = ce.check_durable_carrier(repo_root)
            self.assertEqual(findings, [])

            # Assertion 2: untouched scaffold still reports unfinished via authoring_placeholders_resolved
            self.assertFalse(A.authoring_placeholders_resolved(text))

            # Assertion 3: inserting a real uncarried open question under ## Open questions
            # with - Status: open and no carrier MUST still produce check.ipd-uncarried-obligation
            edited_text = text.replace(
                "## Open questions\n\nNone.",
                "## Open questions\n\n"
                "### OQ-01: Real question to be answered?\n\n"
                "- Blocking: no\n"
                "- Status: open\n"
                "- Owner: none\n"
                "- Resolution or deferral rationale: TODO.",
            )
            self.assertNotEqual(edited_text, text)
            plan_file.write_text(edited_text, encoding="utf-8")
            findings_edited = ce.check_durable_carrier(repo_root)
            self.assertEqual(len(findings_edited), 1)
            self.assertEqual(findings_edited[0].rule, "check.ipd-uncarried-obligation")
            self.assertIn("OQ-01", findings_edited[0].detail)


class ScaffoldVocabularyIntroTests(unittest.TestCase):
    """Scaffolded plans must state both closed vocabularies in their section intros (plan 42def-ger72)."""

    def test_scaffold_intros_state_closed_vocabularies_and_no_unaccepted_values(self):
        expected_exec = set(S.EXEC_STATES)
        expected_valid = set(S.VALIDATION_RESULTS)

        for kind in ("child", "orchestrator"):
            text = A.build_skeleton(
                kind=kind,
                title=f"Vocabulary Intro Test {kind}",
                author="tester",
                when="2026-10-01",
                set_name="vocabprobe",
                order=1 if kind == "child" else 0,
                plan_id="vcb123",
            )
            # Locate intro lines in the scaffold by their section headings
            lines = text.splitlines()
            exec_intro = None
            valid_intro = None
            for i, line in enumerate(lines):
                if line.startswith("## ") and line[3:].strip() == S.H_EXECUTION:
                    for candidate in lines[i + 1 : i + 5]:
                        if candidate.startswith("Execution-state rule:"):
                            exec_intro = candidate
                            break
                elif line.startswith("## ") and line[3:].strip() in (
                    S.H_VALIDATION_CHILD,
                    S.H_VALIDATION_ORCH,
                ):
                    for candidate in lines[i + 1 : i + 5]:
                        if candidate.startswith("Validation-state rule:"):
                            valid_intro = candidate
                            break

            self.assertIsNotNone(
                exec_intro, f"missing execution intro in {kind} scaffold"
            )
            self.assertIsNotNone(
                valid_intro, f"missing validation intro in {kind} scaffold"
            )

            # Positive assertions: every member of the closed vocabulary is stated
            for state in expected_exec:
                self.assertIn(
                    state,
                    exec_intro,
                    f"execution intro in {kind} missing member {state!r}",
                )
            for result in expected_valid:
                self.assertIn(
                    result,
                    valid_intro,
                    f"validation intro in {kind} missing member {result!r}",
                )

            # Terminal gate demand is stated
            self.assertIn("'performed'", exec_intro)
            self.assertIn("'pass'", valid_intro)

            # Negative assertions: extract the rendered value list from each intro
            # and verify NO token is outside the frozenset.
            m_exec = re.search(r"Accepted execution states:\s*([^;]+);", exec_intro)
            self.assertIsNotNone(
                m_exec, f"could not locate execution states list in {kind} intro"
            )
            exec_tokens = {t.strip() for t in m_exec.group(1).split(",") if t.strip()}
            unrecognized_exec = exec_tokens - expected_exec
            self.assertEqual(
                unrecognized_exec,
                set(),
                f"execution intro in {kind} advertises out-of-vocabulary value: {unrecognized_exec}",
            )
            self.assertEqual(
                exec_tokens,
                expected_exec,
                f"execution intro in {kind} does not match EXEC_STATES",
            )

            m_valid = re.search(r"Accepted validation results:\s*([^;]+);", valid_intro)
            self.assertIsNotNone(
                m_valid, f"could not locate validation results list in {kind} intro"
            )
            valid_tokens = {t.strip() for t in m_valid.group(1).split(",") if t.strip()}
            unrecognized_valid = valid_tokens - expected_valid
            self.assertEqual(
                unrecognized_valid,
                set(),
                f"validation intro in {kind} advertises out-of-vocabulary value: {unrecognized_valid}",
            )
            self.assertEqual(
                valid_tokens,
                expected_valid,
                f"validation intro in {kind} does not match VALIDATION_RESULTS",
            )


class ConformingOrchestratorScaffoldTests(unittest.TestCase):
    """Plan 21naj-qug99: scaffolded orchestrator conforms to the typed row grammar and gates begin."""

    def test_scaffolded_orchestrator_conforms_to_row_grammar(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending = _init_project(root)
            target = pending / "20261001-testset-00-tmp1d6-a-title.ipd.md"
            rc, out = _run(
                A.run_scaffold,
                _ns(
                    kind="orchestrator",
                    title="A title",
                    path=str(target),
                    dir=str(root),
                    set="testset",
                    order=0,
                    author="tester",
                    legacy_name=False,
                    apply=True,
                ),
            )
            self.assertEqual(rc, 0, out)
            state, _ = L._lookup_tracked_state(target)
            target_text = target.read_text(encoding="utf-8")
            res = L.orchestrator_row_conformance(
                target_text, doc=L.parse(target_text, state=state)
            )
            self.assertTrue(res.applies)
            self.assertTrue(res.conforming)
            self.assertEqual(res.table_reason, "")
            self.assertEqual(len(res.rows), 1)
            row = res.rows[0]
            self.assertEqual(row.ident, "E-01")
            self.assertEqual(row.child_id6, "c0ch01")
            self.assertEqual(row.status, "executed")
            self.assertEqual(row.depends_on, "none")
            self.assertTrue(row.conforming)

    def test_child_skeleton_unaffected_and_row_rule_does_not_apply(self):
        text = A.build_skeleton(
            kind="child",
            title="A title",
            author="tester",
            when="2026-10-01",
            set_name="testset",
            order=1,
            plan_id="tmp1d6",
            priority="medium",
            work_kind="chore",
        )
        res = L.orchestrator_row_conformance(text)
        self.assertFalse(res.applies)
        self.assertTrue(res.conforming)
        self.assertIn("- [ ] E-01 TODO one observable action.", text)

    def test_authoring_placeholders_resolved_reports_fresh_scaffolds_as_unresolved(
        self,
    ):
        orch = A.build_skeleton(
            kind="orchestrator",
            title="A title",
            author="tester",
            when="2026-10-01",
            set_name="testset",
            order=0,
            plan_id="tmp1d6",
            priority="medium",
            work_kind="chore",
        )
        child = A.build_skeleton(
            kind="child",
            title="A title",
            author="tester",
            when="2026-10-01",
            set_name="testset",
            order=1,
            plan_id="tmp1d6",
            priority="medium",
            work_kind="chore",
        )
        self.assertFalse(A.authoring_placeholders_resolved(orch))
        self.assertFalse(A.authoring_placeholders_resolved(child))

    def test_begin_and_pre_execution_gate_untyped_orchestrator(self):
        from agent_workflows import ipd_lifecycle as LC

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "user.email", "t@e.com"], cwd=root, check=True
            )
            subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
            (root / "init.txt").write_text("init\n")
            subprocess.run(["git", "add", "init.txt"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)

            pending = _init_project(root)
            p_fresh = pending / "20261001-testset-00-orc001-fresh.ipd.md"
            rc, out = _run(
                A.run_scaffold,
                _ns(
                    kind="orchestrator",
                    title="Fresh Orch",
                    path=str(p_fresh),
                    dir=str(root),
                    set="testset",
                    order=0,
                    author="tester",
                    legacy_name=False,
                    apply=True,
                ),
            )
            self.assertEqual(rc, 0, out)

            p_untyped = pending / "20261001-testset-00-orc002-untyped.ipd.md"
            rc2, out2 = _run(
                A.run_scaffold,
                _ns(
                    kind="orchestrator",
                    title="Untyped Orch",
                    path=str(p_untyped),
                    dir=str(root),
                    set="testset",
                    order=0,
                    author="tester",
                    legacy_name=False,
                    apply=True,
                ),
            )
            self.assertEqual(rc2, 0, out2)
            untyped_text = p_untyped.read_text(encoding="utf-8").replace(
                "- [ ] E-01 CONFIRM c0ch01 REACHED executed",
                "- [ ] E-01 TODO one observable action.",
            )
            p_untyped.write_text(untyped_text, encoding="utf-8")

            # 1. begin on untyped orchestrator fails with IPD-S407 in findings
            res_untyped = LC.begin(
                root,
                p_untyped,
                "tester model=m",
                timestamp="2026-10-01T00:00:00Z",
                env={},
            )
            self.assertEqual(res_untyped.exit_code, LC.EXIT_FINDINGS)
            s407_findings = [f for f in res_untyped.findings if "IPD-S407" in f]
            self.assertTrue(len(s407_findings) > 0, res_untyped.findings)

            # 2. begin on freshly scaffolded orchestrator does NOT produce IPD-S407
            res_fresh = LC.begin(
                root,
                p_fresh,
                "tester model=m",
                timestamp="2026-10-01T00:00:00Z",
                env={},
            )
            s407_fresh = [f for f in res_fresh.findings if "IPD-S407" in f]
            self.assertEqual(len(s407_fresh), 0, res_fresh.findings)

            # 3. pre-execution lint on untyped plan returns IPD-S407 diagnostic
            res_lint = L.lint_file(p_untyped, checkpoint="pre-execution")
            s407_diags = [d for d in res_lint.diagnostics if d.code == L.C_ORCH_ROW]
            self.assertTrue(len(s407_diags) > 0)


class ActionReceiptScaffoldAndSyncTests(unittest.TestCase):
    """Plan 99qaf-buc52: child scaffolds emit Action receipt, placeholders stay resolved, sync preserves bindings."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.plans = _init_project(self.tmp)

    def _run_cli(self, argv: list[str]) -> tuple[int, str]:
        from agent_workflows import cli

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.main(argv)
        return rc, buf.getvalue()

    def test_child_scaffold_emits_action_receipt_and_orchestrator_omits_it(self):
        child_path = self.plans / "20261230-rcpt-01-ch1001-child.ipd.md"
        rc_c, out_c = self._run_cli(
            [
                "ipd",
                "scaffold",
                "--plan-role",
                "child",
                "--dir",
                str(self.tmp),
                "--set",
                "rcpt",
                "--order",
                "1",
                "--title",
                "Child Action Receipt",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--path",
                str(child_path),
                "--apply",
            ]
        )
        self.assertEqual(rc_c, 0, out_c)
        child_text = child_path.read_text(encoding="utf-8")
        self.assertIn(
            "  - Expected outcome: TODO observable result.\n"
            "  - Action receipt:\n"
            "  - Execution state: pending\n\n",
            child_text,
        )
        res_c = L.lint_file(child_path, checkpoint="author")
        self.assertEqual(
            res_c.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res_c.diagnostics],
        )

        orch_path = self.plans / "20261230-rcpt-00-or1001-orch.ipd.md"
        rc_o, out_o = self._run_cli(
            [
                "ipd",
                "scaffold",
                "--plan-role",
                "orchestrator",
                "--dir",
                str(self.tmp),
                "--set",
                "rcpt",
                "--order",
                "0",
                "--title",
                "Orchestrator No Receipt",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--path",
                str(orch_path),
                "--apply",
            ]
        )
        self.assertEqual(rc_o, 0, out_o)
        orch_text = orch_path.read_text(encoding="utf-8")
        self.assertNotIn("Action receipt:", orch_text)
        res_o = L.lint_file(orch_path, checkpoint="author")
        self.assertEqual(
            res_o.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res_o.diagnostics],
        )

    def test_authoring_placeholders_resolved_true_with_empty_action_receipt(self):
        child_path = self.plans / "20261230-rcpt-02-ch1002-filled.ipd.md"
        rc, out = self._run_cli(
            [
                "ipd",
                "scaffold",
                "--plan-role",
                "child",
                "--dir",
                str(self.tmp),
                "--set",
                "rcpt",
                "--order",
                "2",
                "--title",
                "Filled Child Draft",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--scope-paths",
                "agent_workflows/ipd_authoring.py",
                "--path",
                str(child_path),
                "--apply",
            ]
        )
        self.assertEqual(rc, 0, out)
        # Clear metadata-log unresolved item_dependencies.
        _meta.append(
            "ch1002",
            [{"op": "set", "fields": {"item_dependencies": "none"}}],
            project_context=_meta.legacy_context(self.tmp),
            actor={"tool": "test"},
        )
        text = child_path.read_text(encoding="utf-8")
        # Replace all authoring placeholders while leaving `  - Action receipt:` empty.
        replacements = {
            "TODO: one or two sentences on what this plan achieves and why.": "Verify empty Action receipt stays placeholder-free.",
            "- [ ] E-01 TODO one observable action.": "- [ ] E-01 Update `agent_workflows/ipd_authoring.py`.",
            "  - Expected outcome: TODO observable result.": "  - Expected outcome: scaffold emits Action receipt.",
            "Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.": "",
            "  - Required evidence: TODO falsifiable evidence.": "  - Required evidence: paste pytest output.",
            "TODO: approval + execution gate prose (execution contract, post-gate lifecycle move).": "Execution contract ready.",
        }
        for old, new in replacements.items():
            self.assertIn(old, text)
            text = text.replace(old, new)
        child_path.write_text(text, encoding="utf-8")
        self.assertIn("  - Action receipt:\n  - Execution state: pending", text)

        state, _ = L._lookup_tracked_state(child_path)
        self.assertTrue(
            A.authoring_placeholders_resolved(text, state=state),
            "Empty execution-time Action receipt must not count as an unresolved authoring placeholder",
        )
        res = L.lint_file(child_path, checkpoint="author")
        self.assertEqual(
            res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res.diagnostics],
        )

    def test_sync_preserves_populated_receipt_and_evidence_binding_fields(self):
        child_path = self.plans / "20261230-rcpt-03-ch1003-sync.ipd.md"
        rc, out = self._run_cli(
            [
                "ipd",
                "scaffold",
                "--plan-role",
                "child",
                "--dir",
                str(self.tmp),
                "--set",
                "rcpt",
                "--order",
                "3",
                "--title",
                "Sync Preserves Bindings",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--path",
                str(child_path),
                "--apply",
            ]
        )
        self.assertEqual(rc, 0, out)

        text = child_path.read_text(encoding="utf-8")
        text = text.replace(
            "  - Action receipt:\n  - Execution state: pending\n",
            "  - Action receipt: commit:abc1234, agent_workflows/ipd_authoring.py\n"
            "  - Artifact binding: agent_workflows/ipd_lifecycle.py\n"
            "  - Execution state: pending\n"
            "- [ ] E-NEW Add follow-up test coverage.\n"
            "  - Depends on: E-01\n"
            "  - Expected outcome: tests added.\n"
            "  - Action receipt:\n"
            "  - Execution state: pending\n",
        )
        text = text.replace(
            "  - Observed evidence:\n  - Result: pending",
            "  - Observed evidence:\n"
            "  - Evidence binding: agent_workflows/ipd_authoring.py\n"
            "  - Evidence ID: ev:pre-01\n"
            "  - Evidence ref: tests/test_ipd_authoring.py\n"
            "  - Result: pending",
        )
        child_path.write_text(text, encoding="utf-8")

        rc_sync, out_sync = self._run_cli(["ipd", "sync", str(child_path), "--apply"])
        self.assertEqual(rc_sync, 0, out_sync)

        synced = child_path.read_text(encoding="utf-8")
        self.assertIn("- [ ] E-02 Add follow-up test coverage.", synced)
        self.assertIn("- [ ] V-02 validates E-02", synced)
        for expected_line in (
            "  - Action receipt: commit:abc1234, agent_workflows/ipd_authoring.py",
            "  - Artifact binding: agent_workflows/ipd_lifecycle.py",
            "  - Evidence binding: agent_workflows/ipd_authoring.py",
            "  - Evidence ID: ev:pre-01",
            "  - Evidence ref: tests/test_ipd_authoring.py",
        ):
            self.assertIn(expected_line, synced)

        res = L.lint_file(child_path, checkpoint="author")
        self.assertEqual(
            res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res.diagnostics],
        )


class ScaffoldOpenQuestionsV2Tests(unittest.TestCase):
    """Fresh IPD scaffolds guide authors to `aw oq add` (aw.question/v2) instead of legacy v1 stubs."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        self.plans = _init_project(self.tmp)

    def tearDown(self):
        self._td.cleanup()

    def _run_cli(self, argv):
        from agent_workflows import cli

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.main(argv)
        return rc, buf.getvalue()

    def test_fresh_child_and_orchestrator_scaffolds_emit_v2_oq_guidance_and_lint_conforming(
        self,
    ):
        cases = (
            ("child", "1", self.plans / "20261231-oqv2-01-ch2001-child.ipd.md"),
            ("orchestrator", "0", self.plans / "20261231-oqv2-00-or2001-orch.ipd.md"),
        )
        for role, order, plan_path in cases:
            with self.subTest(role=role):
                rc, out = self._run_cli(
                    [
                        "ipd",
                        "scaffold",
                        "--plan-role",
                        role,
                        "--dir",
                        str(self.tmp),
                        "--set",
                        "oqv2",
                        "--order",
                        order,
                        "--title",
                        f"Fresh {role.title()} Plan",
                        "--author",
                        "tester",
                        "--priority",
                        "medium",
                        "--work-kind",
                        "chore",
                        "--path",
                        str(plan_path),
                        "--apply",
                    ]
                )
                self.assertEqual(rc, 0, out)
                text = plan_path.read_text(encoding="utf-8")

                # Open questions section emits None. plus the aw oq add HTML comment.
                oq_body = text.split("## Open questions\n\n", 1)[1].split("\n## ", 1)[0]
                self.assertTrue(oq_body.startswith("None.\n\n<!--"), oq_body)
                self.assertIn("aw oq add <id6> --from-json <FILE|->", oq_body)
                self.assertIn("aw.question/v2", oq_body)
                self.assertNotIn("### OQ-01", text)
                self.assertNotIn("- Resolution or deferral rationale: TODO.", text)

                # CLI `aw ipd lint` reports conforming at the author checkpoint.
                lint_rc, lint_out = self._run_cli(
                    ["ipd", "lint", "--phase", "author", "--json", str(plan_path)]
                )
                self.assertEqual(lint_rc, 0, lint_out)
                lint_payload = json.loads(lint_out)
                self.assertEqual(lint_payload["status"], "clean", lint_payload)
                self.assertEqual(lint_payload["exit_code"], 0, lint_payload)
                res = L.lint_file(plan_path, checkpoint="author")
                self.assertEqual(
                    res.disposition,
                    S.DISPOSITION_CONFORMING,
                    [d.message for d in res.diagnostics],
                )

    def test_legacy_pre_cutover_oq_stub_still_detected_as_unfinished_and_skipped_by_carrier_check(
        self,
    ):
        from agent_workflows import check_engine as ce

        plan_path = self.plans / "20261231-oqv2-02-ch2002-legacy.ipd.md"
        rc, out = self._run_cli(
            [
                "ipd",
                "scaffold",
                "--plan-role",
                "child",
                "--dir",
                str(self.tmp),
                "--set",
                "oqv2",
                "--order",
                "2",
                "--title",
                "Pre-Cutover Draft",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--scope-paths",
                "agent_workflows/ipd_authoring.py",
                "--path",
                str(plan_path),
                "--apply",
            ]
        )
        self.assertEqual(rc, 0, out)
        text = plan_path.read_text(encoding="utf-8")
        # Resolve every non-OQ placeholder, then simulate a pre-cutover draft carrying the legacy OQ-01 stub.
        for old, new in (
            (
                "TODO: one or two sentences on what this plan achieves and why.",
                "Legacy draft goal.",
            ),
            ("- [ ] E-01 TODO one observable action.", "- [ ] E-01 Perform action."),
            (
                "  - Expected outcome: TODO observable result.",
                "  - Expected outcome: done.",
            ),
            (
                "Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.",
                "",
            ),
            (
                "  - Required evidence: TODO falsifiable evidence.",
                "  - Required evidence: pytest output.",
            ),
            (
                "TODO: approval + execution gate prose (execution contract, post-gate lifecycle move).",
                "Execution contract ready.",
            ),
        ):
            text = text.replace(old, new)
        legacy_text = text.replace(
            "## Open questions\n\nNone.",
            "## Open questions\n\n"
            "### OQ-01: TODO a question\n\n"
            "- Blocking: no\n"
            "- Status: open\n"
            "- Owner: none\n"
            "- Resolution or deferral rationale: TODO.",
        )
        plan_path.write_text(legacy_text, encoding="utf-8")

        self.assertFalse(A.authoring_placeholders_resolved(legacy_text))
        self.assertEqual(ce.check_durable_carrier(self.tmp), [])


if __name__ == "__main__":
    unittest.main()

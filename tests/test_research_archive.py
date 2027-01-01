"""Tests for research state lifecycle + archival shards (Set research-org, Order 05).

Stdlib unittest, throwaway git repos (moves use git mv). Verifies promote-to-reference shard move
(id/cites intact, correct weekly shard), targeted archive, the aged-and-uncited sweep with per-item
override + recorded status, the miscategorization flag, and that an archival move writes no INDEX
file (spec 45xew-rij49 4.5).
"""

from __future__ import annotations

import argparse
import io
import shutil
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from agent_workflows import artifact_meta as _meta
from agent_workflows import research_archive as A
from agent_workflows import research_cmd as C
from agent_workflows import research_contract as R
from agent_workflows import research_index as I
from agent_workflows import research_refs as RF
from agent_workflows import selectors
from tests.record_builder import RecordBuilder, assert_field


def _init_git(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@example.com"], cwd=root, check=True
    )
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)


def _iso_day(ymd: str) -> str:
    return (
        f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}" if len(ymd) == 8 and "-" not in ymd else ymd
    )


def _write_doc(
    root: Path, *, set_id, order, id6, slug, status, created, consumed_by=None
):
    raw_fields = {"status": status} if status == "intake" else None
    eff_status = "todo" if status == "intake" else status
    return RecordBuilder(root).research(
        id6=id6,
        when=_iso_day(created),
        set=set_id,
        order=order,
        slug=slug,
        topic=["t"],
        model="",
        research_kind="notes",
        status=eff_status,
        outcome="none-yet",
        summary="s",
        consumed_by=consumed_by,
        body="",
        raw_fields=raw_fields,
    )


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        _write_doc(
            self.root,
            set_id="alpha",
            order=0,
            id6="aaaaaa",
            slug="a",
            status="intake",
            created="20260701",
        )

    def test_promote_to_reference_moves_to_weekly_shard_keeps_id(self):
        mv, err = A.plan_transition(self.rroot, "aaaaaa", "reference")
        self.assertIsNone(err)
        # 20260701 -> monthly shard 202607
        self.assertIn("reference/202607", mv.new_path.as_posix())
        A.apply_moves(self.root, self.rroot, [mv])
        # File now lives in the shard, id unchanged, status rewritten.
        moved = list((self.rroot / R.REFERENCE_DIR).rglob("*aaaaaa*.md"))
        self.assertEqual(len(moved), 1)
        fm = _meta.read_text(
            moved[0].read_text(encoding="utf-8"), record_type="research"
        ).fields
        self.assertEqual(fm["id"], "aaaaaa")
        self.assertEqual(fm["status"], "reference")

    def test_invalid_status_rejected(self):
        mv, err = A.plan_transition(self.rroot, "aaaaaa", "cold")
        self.assertIsNone(mv)
        self.assertIn("status must be", err)


class TargetedArchiveTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        _write_doc(
            self.root,
            set_id="beta",
            order=0,
            id6="bbbbbb",
            slug="b",
            status="active",
            created="20260705",
        )

    def test_targeted_archive_moves_to_archive_shard(self):
        import argparse

        args = argparse.Namespace(
            target="bbbbbb", dir=str(self.root), keep=None, apply=True
        )
        rc = A.run_archive(args)
        self.assertEqual(rc, 0)
        moved = list((self.rroot / R.ARCHIVE_DIR).rglob("*bbbbbb*.md"))
        self.assertEqual(len(moved), 1)
        fm = _meta.read_text(
            moved[0].read_text(encoding="utf-8"), record_type="research"
        ).fields
        self.assertEqual(fm["status"], "archive")

    def test_archive_self_commit_message_omits_index_regeneration(self):
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "fixture: add research document"],
            cwd=self.root,
            check=True,
        )

        rc = A.run_archive(
            argparse.Namespace(
                target="bbbbbb",
                dir=str(self.root),
                keep=None,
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
        self.assertEqual(subject, "chore(research): archive aged artifacts")
        self.assertNotIn("index", subject.lower())

        moved = list((self.rroot / R.ARCHIVE_DIR).rglob("*bbbbbb*.md"))
        self.assertEqual(len(moved), 1)
        moved_rel = moved[0].relative_to(self.root).as_posix()
        committed_files = subprocess.run(
            ["git", "show", "--name-only", "--format=", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        self.assertIn(moved_rel, committed_files)
        self.assertIn(".aw/records/meta/bbbbbb.jsonl", committed_files)
        self.assertFalse(
            any(path.endswith(("INDEX.json", "INDEX.md")) for path in committed_files)
        )
        for index_name in ("INDEX.json", "INDEX.md"):
            self.assertFalse((self.rroot / index_name).exists())


class SweepTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        # Aged + uncited (should be a candidate).
        _write_doc(
            self.root,
            set_id="old",
            order=0,
            id6="oldddd",
            slug="o",
            status="intake",
            created="20260101",
        )
        # Recent (not aged) -> excluded.
        recent = date.today().strftime("%Y%m%d")
        _write_doc(
            self.root,
            set_id="new",
            order=0,
            id6="newwww",
            slug="n",
            status="intake",
            created=recent,
        )
        # Aged but CITED -> excluded.
        _write_doc(
            self.root,
            set_id="cited",
            order=0,
            id6="citedd",
            slug="c",
            status="intake",
            created="20260101",
            consumed_by=["D1"],
        )

    def test_sweep_selects_aged_uncited_only(self):
        cands = A.sweep_candidates(self.root, self.rroot)
        self.assertIn("oldddd", cands)
        self.assertNotIn("newwww", cands)
        self.assertNotIn("citedd", cands)

    def test_sweep_set_cohesion_holds_young_set(self):
        # A set with one old member and one brand new member
        _write_doc(
            self.root,
            set_id="mixedset",
            order=0,
            id6="mixold",
            slug="m1",
            status="intake",
            created="20260101",
        )
        recent = date.today().strftime("%Y%m%d")
        _write_doc(
            self.root,
            set_id="mixedset",
            order=1,
            id6="mixnew",
            slug="m2",
            status="intake",
            created=recent,
        )
        # Another set where all members are old
        _write_doc(
            self.root,
            set_id="alloldset",
            order=0,
            id6="allol1",
            slug="a1",
            status="intake",
            created="20260101",
        )
        _write_doc(
            self.root,
            set_id="alloldset",
            order=1,
            id6="allol2",
            slug="a2",
            status="intake",
            created="20260105",
        )

        cands = A.sweep_candidates(self.root, self.rroot)
        # mixedset has a new member, so NEITHER member is swept (set cohesion)
        self.assertNotIn("mixold", cands)
        self.assertNotIn("mixnew", cands)
        # alloldset has only old members, so BOTH members are swept together
        self.assertIn("allol1", cands)
        self.assertIn("allol2", cands)

    def test_sweep_custom_age_duration(self):
        import argparse

        # With --age 1y (365d), oldddd (from 20260101, 235d before fixed_today) is excluded
        fixed_today = date(2026, 8, 24)
        cands_1y = A.sweep_candidates(
            self.root, self.rroot, older_than_days=365.0, today=fixed_today
        )
        self.assertNotIn("oldddd", cands_1y)

        # With --age 5d, oldddd is included
        cands_5d = A.sweep_candidates(
            self.root, self.rroot, older_than_days=5.0, today=fixed_today
        )
        self.assertIn("oldddd", cands_5d)

        # CLI args with --age
        args = argparse.Namespace(
            target=None, dir=str(self.root), keep=None, age="10w", apply=False
        )
        self.assertEqual(A.run_archive(args), 0)

        # Invalid age
        bad_args = argparse.Namespace(
            target=None, dir=str(self.root), keep=None, age="invalid-age", apply=False
        )
        self.assertEqual(A.run_archive(bad_args), 2)

    def test_sweep_per_item_override_records_status(self):
        import argparse

        # Send the aged-uncited candidate to reference via --keep.
        args = argparse.Namespace(
            target=None, dir=str(self.root), keep=["oldddd"], apply=True
        )
        rc = A.run_archive(args)
        self.assertEqual(rc, 0)
        moved = list((self.rroot / R.REFERENCE_DIR).rglob("*oldddd*.md"))
        self.assertEqual(len(moved), 1)
        fm = _meta.read_text(
            moved[0].read_text(encoding="utf-8"), record_type="research"
        ).fields
        self.assertEqual(fm["status"], "reference")


class MiscategorizedTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"

    def test_archived_but_cited_flagged(self):
        # An archived doc with a non-empty consumed-by.
        rroot = self.rroot / R.ARCHIVE_DIR / "202601-W01"
        rroot.mkdir(parents=True)
        name = R.format_name(
            R.ResearchName(
                date="20260101",
                set_id="x",
                order="00",
                id6="arccit",
                slug="a",
                model=None,
                kind="notes",
            )
        )
        RecordBuilder(self.root).materialize(
            "research",
            id6="arccit",
            fields={
                "created": "2026-01-01",
                "set": "x",
                "order": 0,
                "topic": [],
                "research_kind": "notes",
                "status": "archive",
                "outcome": "rejected",
                "summary": "s",
                "consumed_by": ["D9"],
            },
            body="",
            destination=rroot / name,
        )
        flagged = A.find_miscategorized(self.root, self.rroot)
        self.assertIn("arccit", flagged)


class IndexRefreshTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        _write_doc(
            self.root,
            set_id="alpha",
            order=0,
            id6="aaaaaa",
            slug="a",
            status="intake",
            created="20260701",
        )

    def test_archived_leaves_index_md(self):
        # Retargeted (plan 62yig-vex62, spec 45xew-rij49 4.5): the archive no longer refreshes INDEX files.
        # The doc is archived in the scan `aw find research` reads, and no INDEX file is written.
        import argparse

        args = argparse.Namespace(
            target="aaaaaa", dir=str(self.root), keep=None, apply=True
        )
        A.run_archive(args)
        for name in ("INDEX.json", "INDEX.md"):
            self.assertFalse((self.rroot / name).exists(), f"{name} was written")
        entries, _ = I._scan_docs(self.rroot, repo_root=self.root)
        archived = [e for e in entries if e.id6 == "aaaaaa"]
        self.assertEqual([e.status for e in archived], ["archive"])
        self.assertTrue(archived[0].path.startswith("archive/"))


def _write_kind_doc(
    root,
    *,
    set_id,
    order,
    id6,
    slug,
    status,
    created,
    kind,
    body: str | None = None,
    outcome: str = "none-yet",
    consumed_by: list[str] | None = None,
):
    raw_fields = {"status": status} if status == "intake" else None
    eff_status = "todo" if status == "intake" else status
    return RecordBuilder(root).research(
        id6=id6,
        when=_iso_day(created),
        set=set_id,
        order=order,
        slug=slug,
        topic=["t"],
        model="",
        research_kind=kind,
        status=eff_status,
        outcome=outcome,
        summary="s",
        consumed_by=consumed_by,
        body=body or "",
        raw_fields=raw_fields,
    )


class SuggestTriageTests(unittest.TestCase):
    """IPD 50nec-bun25 E-03: the human-confirmed triage classifier (promote --suggest)."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        # RUN prompt-set whose intake report is cited by an EXECUTED plan -> reference.
        _write_kind_doc(
            self.root,
            set_id="runset",
            order=0,
            id6="prmpt2",
            slug="ask",
            status="reference",
            created="20260802",
            kind="research-prompt",
        )
        _write_kind_doc(
            self.root,
            set_id="runset",
            order=1,
            id6="rprt01",
            slug="answer",
            status="intake",
            created="20260803",
            kind="research-report",
            body="## Report\nFindings.",
        )
        # A recent, UNCITED, non-run-prompt intake doc must NOT be classified (genuinely untriaged).
        _write_kind_doc(
            self.root,
            set_id="lonenote",
            order=0,
            id6="lone01",
            slug="n",
            status="intake",
            created=date.today().strftime("%Y%m%d"),
            kind="notes",
        )
        # An executed plan citing the run-set report -> makes rprt01 cited (=> reference).
        RecordBuilder(self.root).plan(
            id6="plnexe",
            title="Plan",
            when="2026-08-05",
            set="set",
            order=1,
            slug="x",
            status="executed",
            disposition="executed",
            body="Adopts research RSCH-rprt01.",
        )

    def test_suggest_classifies_and_previews_without_mutation(self):
        moves = A.suggest_triage(self.root, self.rroot)
        by_id = {m.id6: m.new_status for m in moves}
        # rprt01 is in a RUN set AND cited by an executed plan -> reference.
        self.assertEqual(by_id.get("rprt01"), "reference")
        # lone01 is uncited and not part of a run prompt-set -> not classified at all.
        self.assertNotIn("lone01", by_id)
        # No files moved during a suggest (preview computes Moves only).
        self.assertTrue(
            (
                self.rroot / "20260803-runset-01-rprt01-answer.research-report.md"
            ).exists()
        )

    def test_suggest_apply_promotes_as_previewed(self):
        import argparse

        args = argparse.Namespace(
            id=None, to="reference", suggest=True, dir=str(self.root), apply=True
        )
        rc = A.run_promote(args)
        self.assertEqual(rc, 0)
        moved = list((self.rroot / R.REFERENCE_DIR).rglob("*rprt01*.md"))
        self.assertEqual(len(moved), 1)
        fm = _meta.read_text(
            moved[0].read_text(encoding="utf-8"), record_type="research"
        ).fields
        self.assertEqual(fm["status"], "reference")

    def test_suggest_archives_uncited_run_set_deadend(self):
        # A RUN prompt-set report that is NOT cited anywhere -> archive (dead end).
        _write_kind_doc(
            self.root,
            set_id="deadset",
            order=0,
            id6="dprmpt",
            slug="ask",
            status="reference",
            created="20260701",
            kind="research-prompt",
        )
        _write_kind_doc(
            self.root,
            set_id="deadset",
            order=1,
            id6="drpt01",
            slug="answer",
            status="intake",
            created="20260701",
            kind="research-report",
            body="## Report\nDeadend findings.",
        )
        moves = A.suggest_triage(self.root, self.rroot)
        by_id = {m.id6: m.new_status for m in moves}
        self.assertEqual(by_id.get("drpt01"), "archive")


class ShardDateTests(unittest.TestCase):
    def test_shard_for_date(self):
        self.assertEqual(R.shard_for_date("20260701"), "202607")


class IntakeToTodoMigrationTests(unittest.TestCase):
    """rstodo 47xis-hib92: migrating a legacy `intake` doc to `todo` through the contract tool
    (`aw research promote --to todo`) flips ONLY the status line, preserves the rest, keeps the
    doc at the hot root (no shard move), and leaves it validating (no INDEX file is written)."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        # a legacy `intake` doc on disk (the pre-migration corpus shape)
        self.doc = _write_doc(
            self.root,
            set_id="mig",
            order=0,
            id6="migx01",
            slug="m",
            status="intake",
            created="20260701",
        )

    def tearDown(self):
        import shutil

        shutil.rmtree(self.root, ignore_errors=True)

    def test_promote_intake_to_todo_flips_only_status_in_place(self):
        before = self.doc.read_text(encoding="utf-8")
        mv, err = A.plan_transition(self.rroot, "migx01", "todo")
        self.assertIsNone(
            err, f"promote --to todo must be accepted post child-01: {err}"
        )
        # hot->hot: same path (no shard move)
        self.assertEqual(mv.old_path.resolve(), mv.new_path.resolve())
        A.apply_moves(self.root, self.rroot, [mv])
        after = self.doc.read_text(encoding="utf-8")
        # ONLY the status line changed: intake -> todo; every other line identical.
        b_lines = before.splitlines()
        a_lines = after.splitlines()
        self.assertEqual(len(b_lines), len(a_lines))
        diffs = [(b, a) for b, a in zip(b_lines, a_lines) if b != a]
        self.assertEqual(diffs, [("status: intake", "status: todo")])
        # the migrated doc still validates through the contract.
        assert_field(self.doc, "status", "todo")
        _entries, scan_errors = I._scan_docs(self.rroot, repo_root=self.root)
        self.assertEqual(scan_errors, [])

    def test_legacy_intake_still_accepted_during_window(self):
        # backward-compat: a not-yet-migrated `intake` doc is still accepted (normalizes to todo).
        self.assertEqual(R.normalize_status("intake").value, "todo")
        errs = R.validate_frontmatter(
            {
                "id": "migx01",
                "created": "20260701",
                "set": "mig",
                "order": "00",
                "topic": ["t"],
                "kind": "notes",
                "status": "intake",
                "outcome": "none-yet",
                "summary": "s",
            }
        )
        self.assertFalse(any(e.field == "status" for e in errs))


class PromptArchiveTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        self.rroot.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        import shutil

        shutil.rmtree(self.root, ignore_errors=True)

    def test_hot_status_refused_for_prompt(self):
        RecordBuilder(self.root).research(
            id6="prm001",
            set="prmset",
            order=0,
            slug="test-prompt",
            when="2026-07-01",
            research_kind="research-prompt",
            status=None,
            outcome="none-yet",
            topic=["t"],
            summary="s",
            body="",
        )
        mv, err = A.plan_transition(self.rroot, "prm001", "todo")
        self.assertIsNone(mv)
        self.assertEqual(
            err,
            "a research-prompt carries no hot status; its pipeline position is derived",
        )
        mv2, err2 = A.plan_transition(self.rroot, "prm001", "active")
        self.assertIsNone(mv2)
        self.assertEqual(
            err2,
            "a research-prompt carries no hot status; its pipeline position is derived",
        )

    def test_statusless_prompt_promote_to_reference_inserts_status(self):
        RecordBuilder(self.root).research(
            id6="prm002",
            set="prmset2",
            order=0,
            slug="test-prompt-2",
            when="2026-07-01",
            research_kind="research-prompt",
            status=None,
            outcome="none-yet",
            topic=["t"],
            summary="s",
            body="",
        )
        mv, err = A.plan_transition(self.rroot, "prm002", "reference")
        self.assertIsNone(err)
        self.assertIn("reference/202607", mv.new_path.as_posix())
        A.apply_moves(self.root, self.rroot, [mv])
        moved = list((self.rroot / R.REFERENCE_DIR).rglob("*prm002*.md"))
        self.assertEqual(len(moved), 1)
        content = moved[0].read_text(encoding="utf-8")
        self.assertIn("status: reference", content)
        assert_field(moved[0], "id", "prm002")
        assert_field(moved[0], "status", "reference")
        _entries, scan_errors = I._scan_docs(self.rroot, repo_root=self.root)
        self.assertEqual(scan_errors, [])


class GuardTests(unittest.TestCase):
    def test_legacy_layout_parity(self):
        """E-10(a): Legacy layout .agents/docs/research is known to selectors.record_dirs and targeted archive works."""
        import json

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _init_git(root)
            cfg = root / ".aw" / "config"
            cfg.mkdir(parents=True, exist_ok=True)
            (cfg / "project.json").write_text(
                '{"metadata_schema": 2}\n', encoding="utf-8"
            )
            rroot = root / R.RESEARCH_ROOT
            rroot.mkdir(parents=True, exist_ok=True)
            meta_records = root / ".aw" / "records"
            for order, id6, slug in ((0, "leg001", "doc1"), (1, "leg002", "doc2")):
                doc = _write_doc(
                    root,
                    set_id="legset",
                    order=order,
                    id6=id6,
                    slug=slug,
                    status="active",
                    created="20260701",
                )
                dest = rroot / doc.name
                doc.rename(dest)
                lp = meta_records / "meta" / f"{id6}.jsonl"
                ev = json.loads(lp.read_text(encoding="utf-8").splitlines()[0])
                ev["path"] = _meta.stored_path(dest, meta_records, root)
                lp.write_text(json.dumps(ev) + "\n", encoding="utf-8")
            (meta_records / "research").rmdir()
            dirs = selectors.record_dirs(root, "research")
            self.assertIn(rroot.resolve(), [d.resolve() for d in dirs])

            # targeted archive by id6
            args1 = argparse.Namespace(
                target="leg001", dir=str(root), apply=True, force=False, keep=None
            )
            rc1 = A.run_archive(args1)
            self.assertEqual(rc1, 0)
            archived1 = list((rroot / R.ARCHIVE_DIR).rglob("*leg001*.md"))
            self.assertEqual(len(archived1), 1)

            # targeted archive by setid
            args2 = argparse.Namespace(
                target="legset", dir=str(root), apply=True, force=False, keep=None
            )
            rc2 = A.run_archive(args2)
            self.assertEqual(rc2, 0)
            archived2 = list((rroot / R.ARCHIVE_DIR).rglob("*leg002*.md"))
            self.assertEqual(len(archived2), 1)

    def test_confinement_guard(self):
        """E-10(b): Non-research path (e.g. README.md) is refused and planners do not raise or rewrite."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _init_git(root)
            rroot = root / ".aw" / "records" / "research"
            readme = root / "README.md"
            readme.write_text("# Repo Readme\n", encoding="utf-8")
            _write_doc(
                root,
                set_id="confset",
                order=0,
                id6="cnf001",
                slug="doc",
                status="active",
                created="20260701",
            )
            paths, err = A._resolve_research_for_mutation(root, rroot, "README.md")
            self.assertEqual(paths, [])
            self.assertIsNotNone(err)

            plan, err_mv = RF.plan_mv(rroot, "README.md", repo_root=root)
            self.assertIsNone(plan)
            self.assertIsNotNone(err_mv)

            target, text, err_cmd = C.plan_set_outcome(
                rroot, "README.md", "adopted", None, repo_root=root
            )
            self.assertIsNone(target)
            self.assertIsNone(text)
            self.assertIsNotNone(err_cmd)
            self.assertEqual(readme.read_text(encoding="utf-8"), "# Repo Readme\n")


class BehavioralParityAndRefusalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        self.a1 = _write_doc(
            self.root,
            set_id="alpha",
            order=0,
            id6="alp001",
            slug="a1",
            status="active",
            created="20260701",
        )
        self.a2 = _write_doc(
            self.root,
            set_id="alpha",
            order=1,
            id6="alp002",
            slug="a2",
            status="reference",
            created="20260702",
        )
        self.a3 = _write_doc(
            self.root,
            set_id="alpha",
            order=2,
            id6="alp003",
            slug="a3",
            status="reference",
            created="20260703",
        )
        self.b1 = _write_doc(
            self.root,
            set_id="beta",
            order=0,
            id6="bet001",
            slug="b1",
            status="todo",
            created="20260704",
        )
        self.b2 = _write_doc(
            self.root,
            set_id="beta",
            order=1,
            id6="bet002",
            slug="b2",
            status="active",
            created="20260705",
        )

    def test_parity_id6_and_setid(self):
        # (1) PARITY: id6 and setid alpha
        paths_id, err = A._resolve_research_for_mutation(
            self.root, self.rroot, "alp001"
        )
        self.assertIsNone(err)
        self.assertEqual(len(paths_id), 1)
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = A.run_archive(
                argparse.Namespace(
                    target="alp001",
                    dir=str(self.root),
                    apply=False,
                    force=False,
                    keep=None,
                )
            )
        self.assertEqual(rc, 0)
        self.assertIn(paths_id[0].name, buf.getvalue())

        paths_set, err = A._resolve_research_for_mutation(
            self.root, self.rroot, "alpha"
        )
        self.assertIsNone(err)
        self.assertEqual(len(paths_set), 3)
        buf2 = io.StringIO()
        with patch("sys.stdout", buf2):
            rc = A.run_archive(
                argparse.Namespace(
                    target="alpha",
                    dir=str(self.root),
                    apply=False,
                    force=False,
                    keep=None,
                )
            )
        self.assertEqual(rc, 0)
        out2 = buf2.getvalue()
        for p in paths_set:
            self.assertIn(p.name, out2)

    def test_status_refusal_and_force(self):
        # (2) STATUS REFUSAL
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = A.run_archive(
                argparse.Namespace(
                    target="reference",
                    dir=str(self.root),
                    apply=False,
                    force=False,
                    keep=None,
                )
            )
        self.assertEqual(rc, 2)
        out = buf.getvalue()
        self.assertIn("ambiguous (status)", out)
        self.assertIn("--force", out)

        # with force=True
        buf2 = io.StringIO()
        with patch("sys.stdout", buf2):
            rc = A.run_archive(
                argparse.Namespace(
                    target="reference",
                    dir=str(self.root),
                    apply=False,
                    force=True,
                    keep=None,
                )
            )
        self.assertEqual(rc, 0)
        out2 = buf2.getvalue()
        self.assertIn(self.a2.name, out2)
        self.assertIn(self.a3.name, out2)
        self.assertNotIn(self.a1.name, out2)
        self.assertNotIn(self.b1.name, out2)
        self.assertNotIn(self.b2.name, out2)

    def test_no_match_empty_result(self):
        # (3) NO-MATCH
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = A.run_archive(
                argparse.Namespace(
                    target="unknownnonexistent",
                    dir=str(self.root),
                    apply=False,
                    force=False,
                    keep=None,
                )
            )
        self.assertEqual(rc, 0)
        self.assertIn(
            "no research doc or set matches 'unknownnonexistent'", buf.getvalue()
        )

    def test_apply_setid_moves_alpha_only(self):
        # (4) APPLY via setid
        rc = A.run_archive(
            argparse.Namespace(
                target="alpha", dir=str(self.root), apply=True, force=False, keep=None
            )
        )
        self.assertEqual(rc, 0)
        archived = [p.name for p in (self.rroot / R.ARCHIVE_DIR).rglob("*.md")]
        self.assertEqual(len(archived), 3)
        self.assertIn(self.a1.name, archived)
        self.assertIn(self.a2.name, archived)
        self.assertIn(self.a3.name, archived)
        self.assertNotIn(self.b1.name, archived)
        self.assertNotIn(self.b2.name, archived)

    def test_rename_status_refusal(self):
        # (5) RENAME
        plan, err = RF.plan_mv(self.rroot, "reference", repo_root=self.root)
        self.assertIsNone(plan)
        self.assertIn("ambiguous (status)", err)
        self.assertIn("--force", err)

    def test_set_outcome_status_refusal(self):
        # (6) SET-OUTCOME
        target, text, err = C.plan_set_outcome(
            self.rroot, "reference", "adopted", None, repo_root=self.root
        )
        self.assertIsNone(target)
        self.assertIsNone(text)
        self.assertIn("ambiguous (status)", err)
        self.assertIn("--force", err)

    def test_path_parity_with_find(self):
        # (7) PATH PARITY WITH aw find (OQ-04)
        rel_path = str(self.a1.relative_to(self.root))

        paths, err = A._resolve_research_for_mutation(self.root, self.rroot, rel_path)
        self.assertEqual(paths, [])
        self.assertIn("this verb does not accept a path selector", err)

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = A.run_archive(
                argparse.Namespace(
                    target=rel_path,
                    dir=str(self.root),
                    apply=False,
                    force=False,
                    keep=None,
                )
            )
        self.assertEqual(rc, 2)
        self.assertIn("this verb does not accept a path selector", buf.getvalue())

        plan, err_mv = RF.plan_mv(self.rroot, rel_path, repo_root=self.root)
        self.assertIsNone(plan)
        self.assertIn("this verb does not accept a path selector", err_mv)

        target, text, err_cmd = C.plan_set_outcome(
            self.rroot, rel_path, "adopted", None, repo_root=self.root
        )
        self.assertIsNone(target)
        self.assertIn("this verb does not accept a path selector", err_cmd)


class SuggestTriageAC5Tests(unittest.TestCase):
    """Spec 10naf-vim64 AC-5 / IPD 47vik-tuy16 E-04 behavioral fixture suite."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        _init_git(self.root)
        cfg = self.root / ".aw" / "config" / "project.json"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text('{"metadata_schema": 2}\n', encoding="utf-8")
        self.rroot = self.root / ".aw" / "records" / "research"
        self.today = date(2026, 9, 1)

    def tearDown(self):
        import shutil

        shutil.rmtree(self.root, ignore_errors=True)

    def _snapshot_tree(self) -> dict[str, str]:
        snap: dict[str, str] = {}
        records_root = self.root / ".aw" / "records"
        for p in sorted(records_root.rglob("*")):
            if p.is_file():
                snap[p.relative_to(self.root).as_posix()] = p.read_text(
                    encoding="utf-8"
                )
        return snap

    def test_ac5_classification_matrix(self):
        # (a) Cited hot doc -> reference, outcome=adopted, consumed-by=executed citers only
        # (co-cited by executed plan, implemented spec, done backlog, draft spec, pending plan, README)
        _write_kind_doc(
            self.root,
            set_id="citset",
            order=0,
            id6="cit001",
            slug="cited",
            status="todo",
            created="20260825",
            kind="research-report",
            body="## Findings\nAdopted body.",
        )
        RecordBuilder(self.root).plan(
            id6="exe001",
            title="Executed Plan",
            when="2026-08-26",
            set="s1",
            order=1,
            slug="exec",
            status="executed",
            disposition="executed",
            body="Implements RSCH-cit001.",
        )
        RecordBuilder(self.root).spec(
            id6="imp001",
            title="Implemented Spec",
            when="2026-08-26",
            order=1,
            slug="impl",
            status="implemented",
            body="References RSCH-cit001.",
        )
        RecordBuilder(self.root).backlog(
            id6="don001",
            title="Done Backlog",
            when="2026-08-26",
            status="done",
            body="Closed via RSCH-cit001.",
        )
        RecordBuilder(self.root).spec(
            id6="drf001",
            title="Draft Spec",
            when="2026-08-26",
            order=2,
            slug="draft",
            status="draft",
            body="Mentions RSCH-cit001 and RSCH-drfcit.",
        )
        RecordBuilder(self.root).plan(
            id6="pnd001",
            title="Pending Plan",
            when="2026-08-26",
            set="s1",
            order=2,
            slug="pend",
            status="approved",
            disposition="pending",
            body="Mentions RSCH-cit001 and RSCH-pndcit.",
        )
        (self.root / "README.md").write_text(
            "# Readme\nMentions RSCH-cit001.\n", encoding="utf-8"
        )

        # (b) Uncited dead end in a run set -> archive with outcome=rejected, consumed-by=[]
        _write_kind_doc(
            self.root,
            set_id="runset",
            order=0,
            id6="runp01",
            slug="prompt",
            status="reference",
            created="20260830",
            kind="research-prompt",
        )
        _write_kind_doc(
            self.root,
            set_id="runset",
            order=1,
            id6="runr01",
            slug="dead",
            status="todo",
            created="20260830",
            kind="research-report",
            body="## Report\nUncited dead end in run set.",
        )

        # (c) Uncited aged dead end outside run set (>= 14d) -> archive, outcome=rejected;
        # set cohesion holds an aged doc sharing a set with a recent sibling (< 14d).
        _write_kind_doc(
            self.root,
            set_id="oldset",
            order=0,
            id6="old001",
            slug="aged-dead",
            status="active",
            created="20260801",
            kind="notes",
            body="## Notes\nOld uncited dead end.",
        )
        _write_kind_doc(
            self.root,
            set_id="mixset",
            order=0,
            id6="mixold",
            slug="older",
            status="active",
            created="20260801",
            kind="notes",
            body="## Notes\nOld member of mixed-age set.",
        )
        _write_kind_doc(
            self.root,
            set_id="mixset",
            order=1,
            id6="mixnew",
            slug="newer",
            status="todo",
            created="20260828",
            kind="notes",
            body="## Notes\nRecent member protects the set.",
        )

        # (d) Uncited hot doc with explicit outcome="rejected" outside a run set (even recent) -> archive
        _write_kind_doc(
            self.root,
            set_id="rejset",
            order=0,
            id6="rej001",
            slug="explicit-rejected",
            status="todo",
            created="20260831",
            kind="notes",
            outcome="rejected",
            body="## Notes\nExplicitly rejected.",
        )

        # (e) Aged hot docs cited ONLY by draft spec / pending plan, or with draft-only consumed-by -> untouched
        _write_kind_doc(
            self.root,
            set_id="drfset",
            order=0,
            id6="drfcit",
            slug="draft-cited",
            status="active",
            created="20260701",
            kind="notes",
            body="## Notes\nCited only by draft spec.",
        )
        _write_kind_doc(
            self.root,
            set_id="pndset",
            order=0,
            id6="pndcit",
            slug="pending-cited",
            status="active",
            created="20260701",
            kind="notes",
            body="## Notes\nCited only by pending plan.",
        )
        _write_kind_doc(
            self.root,
            set_id="drfcbs",
            order=0,
            id6="drfcb1",
            slug="draft-consumed-by",
            status="active",
            created="20260701",
            kind="notes",
            outcome="adopted",
            consumed_by=["drf001"],
            body="## Notes\nConsumed-by names draft spec only.",
        )

        # (f) Existing outcome preserved & consumed-by merged without duplicates;
        # plus hot doc whose existing consumed-by names an executed plan promoted to reference;
        # plus uncited aged informational doc preserves outcome="informational" on archive.
        RecordBuilder(self.root).plan(
            id6="exe002",
            title="Second Executed Plan",
            when="2026-08-26",
            set="s2",
            order=1,
            slug="exec2",
            status="executed",
            disposition="executed",
            body="Cites RSCH-mrg001.",
        )
        _write_kind_doc(
            self.root,
            set_id="mrgset",
            order=0,
            id6="mrg001",
            slug="merged",
            status="active",
            created="20260825",
            kind="notes",
            outcome="informational",
            consumed_by=["exe001", "exe002"],
            body="## Notes\nExisting informational outcome + overlapping consumed-by.",
        )
        _write_kind_doc(
            self.root,
            set_id="cbset",
            order=0,
            id6="cbx001",
            slug="exec-consumer",
            status="active",
            created="20260825",
            kind="notes",
            outcome="none-yet",
            consumed_by=["exe001"],
            body="## Notes\nNot textually cited, but consumed-by names executed plan.",
        )
        _write_kind_doc(
            self.root,
            set_id="infarc",
            order=0,
            id6="inf001",
            slug="aged-info",
            status="todo",
            created="20260701",
            kind="notes",
            outcome="informational",
            body="## Notes\nUncited aged doc with informational outcome.",
        )

        moves = A.suggest_triage(
            self.root, self.rroot, older_than_days=14.0, today=self.today
        )
        by_id = {m.id6: m for m in moves}

        # Check (a)
        self.assertIn("cit001", by_id)
        self.assertEqual(by_id["cit001"].new_status, "reference")
        self.assertEqual(by_id["cit001"].new_outcome, "adopted")
        self.assertEqual(
            by_id["cit001"].new_consumed_by, ("don001", "exe001", "imp001")
        )

        # Check (b)
        self.assertIn("runr01", by_id)
        self.assertEqual(by_id["runr01"].new_status, "archive")
        self.assertEqual(by_id["runr01"].new_outcome, "rejected")
        self.assertEqual(by_id["runr01"].new_consumed_by, ())

        # Check (c)
        self.assertIn("old001", by_id)
        self.assertEqual(by_id["old001"].new_status, "archive")
        self.assertEqual(by_id["old001"].new_outcome, "rejected")
        self.assertEqual(by_id["old001"].new_consumed_by, ())
        self.assertNotIn("mixold", by_id)
        self.assertNotIn("mixnew", by_id)

        # Check (d)
        self.assertIn("rej001", by_id)
        self.assertEqual(by_id["rej001"].new_status, "archive")
        self.assertEqual(by_id["rej001"].new_outcome, "rejected")
        self.assertEqual(by_id["rej001"].new_consumed_by, ())

        # Check (e)
        self.assertNotIn("drfcit", by_id)
        self.assertNotIn("pndcit", by_id)
        self.assertNotIn("drfcb1", by_id)

        # Check (f)
        self.assertIn("mrg001", by_id)
        self.assertEqual(by_id["mrg001"].new_status, "reference")
        self.assertEqual(by_id["mrg001"].new_outcome, "informational")
        self.assertEqual(by_id["mrg001"].new_consumed_by, ("exe001", "exe002"))

        self.assertIn("cbx001", by_id)
        self.assertEqual(by_id["cbx001"].new_status, "reference")
        self.assertEqual(by_id["cbx001"].new_outcome, "adopted")
        self.assertEqual(by_id["cbx001"].new_consumed_by, ("exe001",))

        self.assertIn("inf001", by_id)
        self.assertEqual(by_id["inf001"].new_status, "archive")
        self.assertEqual(by_id["inf001"].new_outcome, "informational")
        self.assertEqual(by_id["inf001"].new_consumed_by, ())

    def test_preview_non_mutation_and_apply_idempotency_and_drift_clean(self):
        import json as _json

        # One executed-cited hot doc -> reference; one uncited dead end -> archive.
        _write_kind_doc(
            self.root,
            set_id="acset",
            order=0,
            id6="ref001",
            slug="cited",
            status="todo",
            created="20260701",
            kind="research-report",
            body="## Findings\nAdopted body.",
        )
        _write_kind_doc(
            self.root,
            set_id="deadst",
            order=0,
            id6="arc001",
            slug="dead",
            status="active",
            created="20260701",
            kind="notes",
            body="## Notes\nAged dead end.",
        )
        RecordBuilder(self.root).plan(
            id6="plnex1",
            title="Executed Plan",
            when="2026-07-05",
            set="setx",
            order=1,
            slug="exec",
            status="executed",
            disposition="executed",
            body="Uses RSCH-ref001.",
        )

        before = self._snapshot_tree()

        # (g) Preview in human mode: displays status, outcome, consumed-by; zero mutation
        human_buf = io.StringIO()
        with patch("sys.stdout", human_buf):
            rc = A.run_promote(
                argparse.Namespace(
                    id=None,
                    to="reference",
                    suggest=True,
                    dir=str(self.root),
                    apply=False,
                    json=False,
                    agent=False,
                )
            )
        self.assertEqual(rc, 0)
        human_out = human_buf.getvalue()
        self.assertIn(
            "ref001 status=reference outcome=adopted consumed-by=[plnex1]", human_out
        )
        self.assertIn(
            "arc001 status=archive outcome=rejected consumed-by=[]", human_out
        )
        self.assertIn("preview only; re-run with --suggest --apply to move", human_out)
        self.assertEqual(self._snapshot_tree(), before)

        # (g) Preview in --json mode: includes status, outcome & consumed_by; zero mutation
        json_buf = io.StringIO()
        with patch("sys.stdout", json_buf):
            rc = A.run_promote(
                argparse.Namespace(
                    id=None,
                    to="reference",
                    suggest=True,
                    dir=str(self.root),
                    apply=False,
                    json=True,
                    agent=False,
                )
            )
        self.assertEqual(rc, 0)
        payload = _json.loads(json_buf.getvalue())
        self.assertEqual(payload["status"], "preview")
        moves_data = {m["id6"]: m for m in payload["data"]["moves"]}
        self.assertEqual(moves_data["ref001"]["status"], "reference")
        self.assertEqual(moves_data["ref001"]["outcome"], "adopted")
        self.assertEqual(moves_data["ref001"]["consumed_by"], ["plnex1"])
        self.assertEqual(moves_data["arc001"]["status"], "archive")
        self.assertEqual(moves_data["arc001"]["outcome"], "rejected")
        self.assertEqual(moves_data["arc001"]["consumed_by"], [])
        self.assertEqual(self._snapshot_tree(), before)

        # (g) Preview in --agent mode: emits valid aw.agent/v1 preview envelope; zero mutation
        agent_buf = io.StringIO()
        with patch("sys.stdout", agent_buf):
            rc = A.run_promote(
                argparse.Namespace(
                    id=None,
                    to="reference",
                    suggest=True,
                    dir=str(self.root),
                    apply=False,
                    json=False,
                    agent=True,
                )
            )
        self.assertEqual(rc, 0)
        agent_payload = _json.loads(agent_buf.getvalue())
        self.assertEqual(agent_payload["schema"], "aw.agent/v1")
        self.assertEqual(agent_payload["outcome"], "preview")
        self.assertFalse(agent_payload["applied"])
        self.assertEqual(agent_payload["next"], "aw research promote --suggest --apply")
        self.assertEqual(self._snapshot_tree(), before)

        # (h) Apply in --json mode: writes status, outcome, consumed-by; moves to shards;
        # passes check_drift cleanly; second suggest_triage is idempotent.
        apply_buf = io.StringIO()
        with patch("sys.stdout", apply_buf):
            rc = A.run_promote(
                argparse.Namespace(
                    id=None,
                    to="reference",
                    suggest=True,
                    dir=str(self.root),
                    apply=True,
                    json=True,
                    agent=False,
                )
            )
        self.assertEqual(rc, 0)
        applied_payload = _json.loads(apply_buf.getvalue())
        self.assertEqual(applied_payload["status"], "ok")
        self.assertTrue(applied_payload["complete"])
        applied_by_id = {m["id6"]: m for m in applied_payload["data"]["moves"]}
        self.assertEqual(applied_by_id["ref001"]["status"], "reference")
        self.assertEqual(applied_by_id["ref001"]["outcome"], "adopted")
        self.assertEqual(applied_by_id["ref001"]["consumed_by"], ["plnex1"])
        self.assertEqual(applied_by_id["arc001"]["status"], "archive")
        self.assertEqual(applied_by_id["arc001"]["outcome"], "rejected")
        self.assertEqual(applied_by_id["arc001"]["consumed_by"], [])

        # Verify files moved into shards and persisted metadata matches
        ref_moved = list((self.rroot / R.REFERENCE_DIR).rglob("*ref001*.md"))
        arc_moved = list((self.rroot / R.ARCHIVE_DIR).rglob("*arc001*.md"))
        self.assertEqual(len(ref_moved), 1)
        self.assertEqual(len(arc_moved), 1)

        entries, scan_drift = I._scan_docs(self.rroot, repo_root=self.root)
        self.assertEqual(scan_drift, [])
        by_id = {e.id6: e for e in entries}
        self.assertEqual(by_id["ref001"].status, "reference")
        self.assertEqual(by_id["ref001"].outcome, "adopted")
        self.assertEqual(by_id["ref001"].consumed_by, ["plnex1"])
        self.assertEqual(by_id["arc001"].status, "archive")
        self.assertEqual(by_id["arc001"].outcome, "rejected")
        self.assertEqual(by_id["arc001"].consumed_by, [])

        # Drift check must report zero provenance, stale-state, or tier findings
        drift = I.check_drift(self.root, self.rroot)
        self.assertEqual(drift, [])

        # Idempotent on second call
        self.assertEqual(A.suggest_triage(self.root, self.rroot), [])

    def test_apply_human_output_surfaces_outcome_and_consumed_by(self):
        _write_kind_doc(
            self.root,
            set_id="humset",
            order=0,
            id6="hum001",
            slug="cited",
            status="todo",
            created="20260701",
            kind="notes",
            body="## Notes\nBody.",
        )
        RecordBuilder(self.root).plan(
            id6="plnhm1",
            title="Executed Plan",
            when="2026-07-05",
            set="setx",
            order=1,
            slug="exec",
            status="executed",
            disposition="executed",
            body="Uses RSCH-hum001.",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = A.run_promote(
                argparse.Namespace(
                    id=None,
                    to="reference",
                    suggest=True,
                    dir=str(self.root),
                    apply=True,
                    json=False,
                    agent=False,
                )
            )
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn(
            "reference: hum001 outcome=adopted consumed-by=[plnhm1] -> reference/202607/",
            out,
        )

    def test_apply_moves_prevalidation_refuses_before_any_mutation(self):
        doc_ok = _write_kind_doc(
            self.root,
            set_id="pvset",
            order=0,
            id6="pv0001",
            slug="ok",
            status="todo",
            created="20260701",
            kind="notes",
            body="## Notes\nOk doc.",
        )
        doc_bad = _write_kind_doc(
            self.root,
            set_id="pvset",
            order=1,
            id6="pv0002",
            slug="bad",
            status="todo",
            created="20260701",
            kind="notes",
            body="## Notes\nBad doc.",
        )
        mv_ok, err_ok = A.plan_transition_for_path(self.rroot, doc_ok, "archive")
        self.assertIsNone(err_ok)
        mv_bad_base, err_bad = A.plan_transition_for_path(
            self.rroot, doc_bad, "reference"
        )
        self.assertIsNone(err_bad)

        invalid_moves = [
            mv_bad_base._replace(
                new_outcome="not-an-outcome", new_consumed_by=("pln001",)
            ),
            mv_bad_base._replace(new_outcome="adopted", new_consumed_by=("   ",)),
            mv_bad_base._replace(
                new_outcome="adopted", new_consumed_by=("pln001\ninjected",)
            ),
            mv_bad_base._replace(new_outcome="adopted", new_consumed_by=()),
        ]
        before = self._snapshot_tree()
        for bad_mv in invalid_moves:
            with self.assertRaises(RuntimeError):
                A.apply_moves(self.root, self.rroot, [mv_ok, bad_mv])
            # Zero mutation on disk or metadata logs even for the preceding valid move
            self.assertEqual(self._snapshot_tree(), before)


class NameInvalidRepairTests(unittest.TestCase):
    """IPD 10dog-siw97: owner-verb repair of log-backed name-invalid research records."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _init_git(self.root)
        self.rroot = self.root / ".aw" / "records" / "research"
        self.rroot.mkdir(parents=True, exist_ok=True)
        cfg = self.root / ".aw" / "config" / "project.json"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text('{"metadata_schema": 2}\n', encoding="utf-8")

    def _create_malformed_record(
        self,
        *,
        id6: str,
        filename: str,
        set_id: str = "specflow",
        order: int = 17,
        model: str | None = "gemini38flashhigh",
        kind: str = "assessment",
        created_day: str = "2026-10-25",
        title: str = "Section Comparison",
    ) -> Path:
        return RecordBuilder(self.root).materialize(
            "research",
            id6=id6,
            destination=f"research/{filename}",
            fields={
                "created_day": created_day,
                "set": set_id,
                "order": order,
                "topic": [set_id],
                "model": model,
                "research_kind": kind,
                "status": "active",
                "outcome": "none-yet",
                "title": title,
                "consumed_by": [],
            },
            body="\n# Body\nContent.\n",
        )

    def test_mv_preview_and_apply_repairs_log_backed_name_invalid_without_rewriting_quotes(
        self,
    ):
        import json as _json
        from agent_workflows import artifact_core as _core
        from agent_workflows import cli as _cli

        bad_name = (
            "20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison"
            ".agy.gemini-3.8-flash-high.assessment.md"
        )
        good_name = (
            "20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison"
            ".agy.gemini38flashhigh.assessment.md"
        )
        bad_path = self._create_malformed_record(id6="10goz-qoh90", filename=bad_name)
        plan_path = RecordBuilder(self.root).plan(
            id6="58xac-woj13",
            title="Historical Diagnostic Quote",
            when="2026-12-19",
            set="awsynth",
            order=1,
            slug="quote",
            status="executed",
            disposition="executed",
            body=f"\nDiagnostic quote of malformed filename: {bad_name}\n",
        )
        plan_before = plan_path.read_text(encoding="utf-8")

        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "fixture: malformed research doc"],
            cwd=self.root,
            check=True,
        )

        # Precondition: check_drift reports name-invalid with nonzero exit code.
        drift_before = I.check_drift(self.root, self.rroot)
        self.assertTrue(any(d.rule == "name-invalid" for d in drift_before))
        self.assertEqual(_core.drift_exit_code(drift_before), 1)

        # Preview via CLI: exit 0, no mutation, skips reference rewrites on malformed source.
        preview_buf = io.StringIO()
        with patch("sys.stdout", preview_buf):
            rc_preview = _cli.main(
                [
                    "research",
                    "mv",
                    "10goz-qoh90",
                    "--ace",
                    "agy",
                    "--model",
                    "gemini38flashhigh",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc_preview, 0, preview_buf.getvalue())
        self.assertIn(good_name, preview_buf.getvalue())
        self.assertIn("skipped reference rewrites", preview_buf.getvalue())
        self.assertNotIn("would rewrite", preview_buf.getvalue())
        self.assertTrue(bad_path.exists())
        self.assertFalse((self.rroot / good_name).exists())
        self.assertEqual(plan_path.read_text(encoding="utf-8"), plan_before)

        # Apply via CLI with --apply --no-commit.
        apply_buf = io.StringIO()
        with patch("sys.stdout", apply_buf):
            rc_apply = _cli.main(
                [
                    "research",
                    "mv",
                    "10goz-qoh90",
                    "--ace",
                    "agy",
                    "--model",
                    "gemini38flashhigh",
                    "--apply",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc_apply, 0, apply_buf.getvalue())
        self.assertFalse(bad_path.exists())
        good_path = self.rroot / good_name
        self.assertTrue(good_path.is_file())

        # Metadata log records rename and set(ace=agy) events.
        log_path = self.root / ".aw" / "records" / "meta" / "10goz-qoh90.jsonl"
        events = [
            _json.loads(line)
            for line in log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        rename_events = [e for e in events if e.get("op") == "rename"]
        set_events = [
            e
            for e in events
            if e.get("op") == "set" and e.get("fields", {}).get("ace") == "agy"
        ]
        self.assertEqual(len(rename_events), 1, events)
        self.assertEqual(rename_events[0].get("path"), f"research/{good_name}")
        self.assertEqual(len(set_events), 1, events)

        # Historical executed plan quote must be completely untouched.
        self.assertEqual(plan_path.read_text(encoding="utf-8"), plan_before)

        # Drift check now exits 0 with zero name-invalid findings.
        drift_after = I.check_drift(self.root, self.rroot)
        self.assertFalse(any(d.rule == "name-invalid" for d in drift_after))
        self.assertEqual(_core.drift_exit_code(drift_after), 0)

    def test_mv_reconstructs_order_zero_and_validates_derived_date(self):
        prompt_bad = self._create_malformed_record(
            id6="prm000",
            filename="20261024-specflow-00-prm000-brief.bad.extra.research-prompt.md",
            order=0,
            model=None,
            kind="research-prompt",
            title="Order Zero Brief",
        )
        plan, err = RF.plan_mv(self.rroot, "prm000", repo_root=self.root)
        self.assertIsNone(err)
        self.assertIsNotNone(plan)
        assert plan is not None
        self.assertEqual(plan.old_path.resolve(), prompt_bad.resolve())
        self.assertEqual(
            plan.new_path.name,
            "20261024-specflow-00-prm000-brief.research-prompt.md",
        )

        # Missing leading YYYYMMDD- and invalid created_day refused unless --date overrides.
        self._create_malformed_record(
            id6="bad0dt",
            filename="nodate-specflow-02-bad0dt-slug.bad.extra.notes.md",
            order=2,
            model=None,
            kind="notes",
            created_day="2026-13-45",
            title="Bad Date Doc",
        )
        plan_bad, err_bad = RF.plan_mv(self.rroot, "bad0dt", repo_root=self.root)
        self.assertIsNone(plan_bad)
        self.assertIsNotNone(err_bad)

        plan_fixed, err_fixed = RF.plan_mv(
            self.rroot, "bad0dt", date="20261024", repo_root=self.root
        )
        self.assertIsNone(err_fixed)
        self.assertIsNotNone(plan_fixed)
        assert plan_fixed is not None
        self.assertEqual(
            plan_fixed.new_path.name,
            "20261024-specflow-02-bad0dt-bad-date-doc.notes.md",
        )

    def test_mv_refuses_non_research_unindexed_forged_duplicate_and_non_mv_verbs(self):
        # 1. Valid log-backed record + malformed log-backed record.
        real_doc = _write_doc(
            self.root,
            set_id="alpha",
            order=1,
            id6="real01",
            slug="orig",
            status="active",
            created="20261020",
        )
        malformed_doc = self._create_malformed_record(
            id6="malf01",
            filename="20261024-specflow-17-malf01-broken.agy.gemini-3.8-flash-high.assessment.md",
        )

        # 2. README.md at repo root and inside research root.
        (self.root / "README.md").write_text("# Root README\n", encoding="utf-8")
        (self.rroot / "README.md").write_text("# Research README\n", encoding="utf-8")
        for target in ("README.md", "README"):
            plan, err = RF.plan_mv(self.rroot, target, slug="x", repo_root=self.root)
            self.assertIsNone(plan)
            self.assertIsNotNone(err)

        # 3. Unindexed malformed file under research_root (no meta/<id6>.jsonl).
        unindexed = (
            self.rroot / "20261024-specflow-09-unidx1-template.agy.bad.extra.notes.md"
        )
        unindexed.write_text(
            "---\nid: unidx1\nstatus: active\n---\n# Unindexed template\n",
            encoding="utf-8",
        )
        for sel in ("unidx1", unindexed.name, unindexed.stem):
            plan, err = RF.plan_mv(self.rroot, sel, slug="fixed", repo_root=self.root)
            self.assertIsNone(plan)
            self.assertIsNotNone(err)

        # 4. Forged duplicate file borrowing real_doc's front-matter id while log points to real_doc.
        forged = (
            self.rroot / "20261024-alpha-01-real01-forgedcopy.agy.bad.extra.notes.md"
        )
        forged.write_text(
            "---\nid: real01\nstatus: active\n---\n# Forged duplicate\n",
            encoding="utf-8",
        )
        for sel in (forged.name, forged.stem, "forgedcopy"):
            plan, err = RF.plan_mv(self.rroot, sel, slug="hijack", repo_root=self.root)
            self.assertIsNone(
                plan, f"forged duplicate must be refused for selector {sel!r}"
            )
            self.assertIsNotNone(err)
        self.assertTrue(real_doc.is_file())
        self.assertTrue(forged.is_file())

        # 5. Non-mv verbs (archive and promote) still refuse name-invalid records (allow_name_invalid=False).
        arc_buf = io.StringIO()
        with patch("sys.stdout", arc_buf):
            rc_arc = A.run_archive(
                argparse.Namespace(
                    target="malf01", dir=str(self.root), keep=None, apply=True
                )
            )
        self.assertEqual(rc_arc, 2, arc_buf.getvalue())
        self.assertTrue(malformed_doc.is_file())

        prom_buf = io.StringIO()
        with patch("sys.stdout", prom_buf):
            rc_prom = A.run_promote(
                argparse.Namespace(
                    id="malf01",
                    to="reference",
                    suggest=False,
                    dir=str(self.root),
                    apply=True,
                )
            )
        self.assertEqual(rc_prom, 2, prom_buf.getvalue())
        self.assertTrue(malformed_doc.is_file())


if __name__ == "__main__":
    unittest.main()

"""Tests for the attention-visible backlog tier (spec 20260813-85bef-zey38-01; IPD backlogtier-01/91kuv-jos62).

Covers: the _BACKLOG_MAP attention mapping (pure + total, unknown raises); attention inclusion
(open/blocked in the board, parked hidden-from-board-but-in-JSON, blocked gate rendered); the
aw backlog new|set|check verbs (create, status transition + history, blocked-requires-gate,
status-mirrors-directory, fail-closed check, id6 uniqueness); and a mutation probe proving the
_record_for backlog branch is load-bearing (removing it silently drops the item). Stdlib unittest.
"""

from __future__ import annotations

import argparse
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

from agent_workflows import artifact_meta as META
from agent_workflows import attention as ATT
from agent_workflows import attention_contract as A
from agent_workflows import backlog as B

import pytest
from tests.record_builder import RecordBuilder, assert_field, assert_no_field


def _args(**kw):
    ns = argparse.Namespace()
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


def _new(repo, **kw):
    base = dict(
        dir=str(repo),
        summary="an item",
        set="s",
        priority="high",
        kind="bug",
        slug="x",
        apply=True,
    )
    base.update(kw)
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        rc = B.run_new(_args(**base))
    return rc


@pytest.mark.core
class BacklogMappingTests(unittest.TestCase):
    """(a) _BACKLOG_MAP purity/totality + class_of unknown raises."""

    def test_map_covers_every_status(self):
        self.assertEqual(set(A.CLASS_MAPS["backlog"].keys()), set(B.STATUSES))

    def test_class_of_values(self):
        self.assertEqual(A.class_of("backlog", "open"), A.READY)
        self.assertEqual(A.class_of("backlog", "blocked"), A.BLOCKED)
        self.assertEqual(A.class_of("backlog", "parked"), A.PARKED)
        self.assertEqual(A.class_of("backlog", "done"), A.DONE)

    def test_unknown_status_raises(self):
        with self.assertRaises(A.UnknownNativeStatus):
            A.class_of("backlog", "frobnicated")


class BacklogVerbTests(unittest.TestCase):
    """(c) aw backlog new|set|check."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        (self.repo / ".aw" / "records" / "backlog").mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_creates_conformant_item_that_checks_clean(self):
        self.assertEqual(_new(self.repo), 0)
        items = list((self.repo / ".aw/records/backlog/open").glob("*.md"))
        self.assertEqual(len(items), 1)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(B.run_check(_args(dir=str(self.repo), agent=False)), 0)

    @pytest.mark.core
    def test_new_requires_summary(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_new(
                _args(
                    dir=str(self.repo),
                    summary="",
                    set="s",
                    priority="high",
                    kind="bug",
                    slug="x",
                    apply=True,
                )
            )
        self.assertEqual(rc, 2)

    @pytest.mark.core
    def test_new_blocked_requires_gate(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_new(
                _args(
                    dir=str(self.repo),
                    summary="x",
                    set="s",
                    priority="high",
                    kind="bug",
                    slug="x",
                    status="blocked",
                    gate_kind=None,
                    gate_ref=None,
                    apply=True,
                )
            )
        self.assertEqual(rc, 2)

    def test_set_transitions_status_moves_file_and_appends_history(self):
        _new(self.repo)
        f = next((self.repo / ".aw/records/backlog/open").glob("*.md"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_set(
                _args(
                    dir=str(self.repo),
                    path=str(f),
                    status="done",
                    message="finished",
                    apply=True,
                )
            )
        self.assertEqual(rc, 0)
        self.assertFalse((self.repo / ".aw/records/backlog/open" / f.name).exists())
        moved = self.repo / ".aw/records/backlog/done" / f.name
        self.assertTrue(moved.exists())
        assert_field(moved, "status", "done")
        id6 = META.read_mirror_id6(moved.read_text(encoding="utf-8"))
        assert id6 is not None
        hist = META.history(id6, project_context=META.legacy_context(self.repo))
        self.assertEqual(len(hist), 2, hist)
        self.assertEqual(hist[0]["op"], "create")
        self.assertEqual(hist[1]["op"], "transition")
        self.assertEqual(hist[1]["to"], "done")
        self.assertIn("finished", hist[1].get("message") or "")

    def test_set_transitions_status_moves_file_and_appends_history_bounds_with_body(
        self,
    ):
        """E-01: Body sections stay intact when transitioning a log-backed backlog item."""
        _new(
            self.repo,
            body="## Suggested work\n\n- bound the guard\n- add a control test\n",
        )
        f = next((self.repo / ".aw/records/backlog/open").glob("*.md"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_set(
                _args(
                    dir=str(self.repo),
                    path=str(f),
                    status="done",
                    gate_kind=None,
                    gate_ref=None,
                    message="finished",
                    apply=True,
                )
            )
        self.assertEqual(rc, 0)
        self.assertFalse((self.repo / ".aw/records/backlog/open" / f.name).exists())
        moved = self.repo / ".aw/records/backlog/done" / f.name
        self.assertTrue(moved.exists())
        text = moved.read_text(encoding="utf-8")
        assert_field(moved, "status", "done")
        self.assertIn("## Suggested work", text)
        self.assertIn("- bound the guard", text)
        id6 = META.read_mirror_id6(text)
        assert id6 is not None
        hist = META.history(id6, project_context=META.legacy_context(self.repo))
        self.assertEqual(len(hist), 2, hist)
        self.assertEqual(hist[0]["op"], "create")
        self.assertEqual(hist[1]["op"], "transition")
        self.assertEqual(hist[1]["to"], "done")
        self.assertIn("finished", hist[1].get("message") or "")

    def test_set_to_blocked_requires_gate(self):
        _new(self.repo)
        f = next((self.repo / ".aw/records/backlog/open").glob("*.md"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_set(
                _args(
                    dir=str(self.repo),
                    path=str(f),
                    status="blocked",
                    gate_kind=None,
                    gate_ref=None,
                    message="",
                    apply=True,
                )
            )
        self.assertEqual(rc, 2)

    def test_set_to_blocked_with_gate_records_it(self):
        _new(self.repo)
        f = next((self.repo / ".aw/records/backlog/open").glob("*.md"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_set(
                _args(
                    dir=str(self.repo),
                    path=str(f),
                    status="blocked",
                    gate_kind="artifact",
                    gate_ref="path/to/x.md",
                    message="gated",
                    apply=True,
                )
            )
        self.assertEqual(rc, 0)
        moved = self.repo / ".aw/records/backlog/blocked" / f.name
        assert_field(moved, "gate_kind", "artifact")
        assert_field(moved, "gate_ref", "path/to/x.md")

    @pytest.mark.core
    def test_check_fails_closed_on_status_dir_mismatch(self):
        # a file whose Status disagrees with its directory
        RecordBuilder(self.repo).backlog(
            id6="aaaaaa",
            status="done",
            disposition="open",
            set="s",
            priority="high",
            work_kind="bug",
            summary="mismatched",
            when="2026-01-01",
            slug="bad",
        )
        out = io.StringIO()
        with redirect_stdout(out):
            rc = B.run_check(_args(dir=str(self.repo), agent=False))
        self.assertEqual(rc, 1)
        self.assertIn("status-dir-mismatch", out.getvalue())

    @pytest.mark.core
    def test_check_fails_closed_on_duplicate_id(self):
        RecordBuilder(self.repo).backlog(
            id6="dupdup",
            status="open",
            set="s",
            priority="low",
            work_kind="chore",
            summary="dup",
            when="2026-01-01",
            order=1,
            slug="a",
        )
        dup_path = (
            self.repo / ".aw/records/backlog/open/20260101-s-02-dupdup-b.backlog.md"
        )
        dup_path.write_text(
            META.render_in_file_mirror("dupdup", "backlog", "open") + "\nDuplicate.\n",
            encoding="utf-8",
        )
        out = io.StringIO()
        with redirect_stdout(out):
            rc = B.run_check(_args(dir=str(self.repo), agent=False))
        self.assertEqual(rc, 1)
        self.assertIn("id-duplicate", out.getvalue())

    @pytest.mark.core
    def test_check_duplicate_id_names_distinct_repo_relative_paths(self):
        RecordBuilder(self.repo).backlog(
            id6="dupdup",
            status="done",
            set="s",
            priority="low",
            work_kind="chore",
            summary="dup item in done",
            when="2026-01-01",
            order=1,
            slug="same-name",
        )
        d2 = self.repo / ".aw/records/backlog/graduated"
        d2.mkdir(parents=True, exist_ok=True)
        name = "20260101-s-01-dupdup-same-name.backlog.md"
        (d2 / name).write_text(
            META.render_in_file_mirror("dupdup", "backlog", "graduated")
            + "\nDup item in graduated.\n",
            encoding="utf-8",
        )
        out = io.StringIO()
        with redirect_stdout(out):
            rc = B.run_check(_args(dir=str(self.repo), agent=False))
        self.assertEqual(rc, 1)
        stdout = out.getvalue()
        self.assertIn("backlog.id-duplicate", stdout)
        dup_lines = [
            line for line in stdout.splitlines() if "backlog.id-duplicate" in line
        ]
        self.assertEqual(len(dup_lines), 1)
        line = dup_lines[0]
        loc = line.split(":", 1)[0].strip()
        other = line.split("also in ", 1)[1].strip()
        self.assertNotEqual(loc, other)
        self.assertTrue(loc.startswith(".aw/records/backlog/"))
        self.assertTrue(other.startswith(".aw/records/backlog/"))

    def test_check_duplicate_id_cross_layout_names_distinct_paths(self):
        # Stamp metadata_schema=2 for a migrated mixed-layout repository (spec 45xew-rij49 C12(b))
        cfg_dir = self.repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}), encoding="utf-8"
        )
        name = "20260101-s-01-dupdup-same-name.backlog.md"
        RecordBuilder(self.repo).backlog(
            id6="dupdup",
            status="open",
            set="s",
            priority="low",
            work_kind="chore",
            summary="canonical open",
            when="2026-01-01",
            order=1,
            slug="same-name",
        )
        agents_rec = self.repo / ".agents"
        (agents_rec / "backlog" / "open").mkdir(parents=True, exist_ok=True)
        agents_ctx = type(
            "LegacyContext",
            (),
            {
                "logical_roots": {
                    "records": str(agents_rec.resolve()),
                    "state": META.legacy_context(self.repo).logical_roots["state"],
                },
                "repo_root": self.repo.resolve(),
            },
        )()
        META.create(
            "dupdup",
            "backlog",
            {
                "status": "open",
                "set": "s",
                "priority": "low",
                "work_kind": "chore",
                "summary": "legacy open",
            },
            "\nLegacy open.\n",
            destination=f"backlog/open/{name}",
            project_context=agents_ctx,
        )
        out = io.StringIO()
        with redirect_stdout(out):
            rc = B.run_check(_args(dir=str(self.repo), agent=False))
        self.assertEqual(rc, 1)
        stdout = out.getvalue()
        self.assertIn("backlog.id-duplicate", stdout)
        dup_lines = [
            line for line in stdout.splitlines() if "backlog.id-duplicate" in line
        ]
        self.assertEqual(len(dup_lines), 1)
        line = dup_lines[0]
        loc = line.split(":", 1)[0].strip()
        other = line.split("also in ", 1)[1].strip()
        self.assertNotEqual(loc, other)
        paths = {loc, other}
        self.assertEqual(
            paths,
            {
                f".aw/records/backlog/open/{name}",
                f".agents/backlog/open/{name}",
            },
        )

    @pytest.mark.core
    def test_check_rejects_gate_on_non_blocked(self):
        RecordBuilder(self.repo).backlog(
            id6="gategt",
            status="open",
            set="s",
            priority="low",
            work_kind="chore",
            summary="g",
            gate_kind="artifact",
            gate_ref="x.md",
            when="2026-01-01",
            slug="g",
        )
        out = io.StringIO()
        with redirect_stdout(out):
            rc = B.run_check(_args(dir=str(self.repo), agent=False))
        self.assertEqual(rc, 1)
        self.assertIn("gate-unexpected", out.getvalue())

    def test_new_blocks_release_valid_and_appears_in_release_blockers(self):
        from agent_workflows import releases

        releases.create_release(self.repo, "2.0.0", "Release 2.0.0")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_new(
                _args(
                    dir=str(self.repo),
                    summary="Gate release",
                    set="relgate",
                    priority="high",
                    kind="feature",
                    slug="gate-rel",
                    blocks_release="next",
                    message="custom creation note",
                    apply=True,
                )
            )
        self.assertEqual(rc, 0)
        items = list((self.repo / ".aw/records/backlog/open").glob("*.md"))
        self.assertEqual(len(items), 1)
        text = items[0].read_text(encoding="utf-8")
        id6 = META.read_mirror_id6(text)
        assert id6 is not None
        ctx = META.legacy_context(self.repo)
        st = META.read(id6, project_context=ctx)
        self.assertEqual(st.fields.get("blocks_release"), "next")
        assert_field(items[0], "blocks_release", "next")
        hist = META.history(id6, project_context=ctx)
        self.assertEqual(hist[0]["op"], "create")
        self.assertEqual(hist[0].get("message"), "custom creation note")
        self.assertEqual(releases.check_blocks_release(self.repo), [])
        items_att, drift = ATT.scan(self.repo)
        # durablecapture-02 (`23nez-zab52`): the `releases` tree is TRACKED and now actually SCANNED, so
        # the record `create_release` wrote above is a legitimate second attention item. Assert the
        # RELATIONSHIP (which trees contributed which items) rather than a total count, so this test
        # fails again if the release record silently disappears from the view for any other reason.
        by_tree = {}
        for it in items_att:
            by_tree.setdefault(it.tree, []).append(it)
        self.assertEqual(sorted(by_tree), ["backlog", "releases"])
        self.assertEqual(len(by_tree["releases"]), 1)
        self.assertEqual(by_tree["releases"][0].native_status, "planned")
        self.assertEqual(by_tree["releases"][0].attention_class, A.READY)
        backlog_items = by_tree["backlog"]
        self.assertEqual(len(backlog_items), 1)
        self.assertEqual(backlog_items[0].blocks_release, "next")
        blockers = ATT.release_blockers(items_att, self.repo)
        self.assertEqual(len(blockers), 1)
        self.assertEqual(blockers[0].path, backlog_items[0].path)

    @pytest.mark.core
    def test_new_blocks_release_unresolvable_fails_closed(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_new(
                _args(
                    dir=str(self.repo),
                    summary="Invalid gate",
                    set="badgate",
                    priority="high",
                    kind="feature",
                    slug="bad-gate",
                    blocks_release="next",
                    apply=True,
                )
            )
        self.assertEqual(rc, 2)
        items = list((self.repo / ".aw/records/backlog/open").glob("*.md"))
        self.assertEqual(len(items), 0)

    def test_new_blocks_release_dash_omits_field(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = B.run_new(
                _args(
                    dir=str(self.repo),
                    summary="No gate",
                    set="nogate",
                    priority="low",
                    kind="chore",
                    slug="no-gate",
                    blocks_release="-",
                    apply=True,
                )
            )
        self.assertEqual(rc, 0)
        items = list((self.repo / ".aw/records/backlog/open").glob("*.md"))
        self.assertEqual(len(items), 1)
        text = items[0].read_text(encoding="utf-8")
        id6 = META.read_mirror_id6(text)
        assert id6 is not None
        st = META.read(id6, project_context=META.legacy_context(self.repo))
        self.assertIsNone(st.fields.get("blocks_release"))
        assert_no_field(items[0], "blocks_release")

    def test_new_custom_message_and_default_message(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc1 = B.run_new(
                _args(
                    dir=str(self.repo),
                    summary="Default msg",
                    set="s1",
                    priority="medium",
                    kind="chore",
                    slug="s1",
                    message="",
                    apply=True,
                )
            )
            rc2 = B.run_new(
                _args(
                    dir=str(self.repo),
                    summary="Custom summary",
                    set="s2",
                    priority="medium",
                    kind="chore",
                    slug="s2",
                    message="explicit note",
                    apply=True,
                )
            )
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        items = sorted((self.repo / ".aw/records/backlog/open").glob("*.md"))
        self.assertEqual(len(items), 2)
        ctx = META.legacy_context(self.repo)
        by_set = {}
        for item_p in items:
            id6 = META.read_mirror_id6(item_p.read_text(encoding="utf-8"))
            assert id6 is not None
            st = META.read(id6, project_context=ctx)
            hist = META.history(id6, project_context=ctx)
            by_set[st.set_id] = hist[0].get("message")
        self.assertEqual(by_set["s1"], "Default msg")
        self.assertEqual(by_set["s2"], "explicit note")

    def test_one_call_vs_two_call_parity(self):
        from agent_workflows import releases

        # Repo 1: One-call creation
        with tempfile.TemporaryDirectory() as tmp1:
            r1 = Path(tmp1)
            (r1 / ".aw" / "records" / "backlog").mkdir(parents=True, exist_ok=True)
            releases.create_release(r1, "2.0.0", "Release 2.0.0")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                B.run_new(
                    _args(
                        dir=str(r1),
                        summary="Parity check",
                        set="parity",
                        priority="high",
                        kind="feature",
                        slug="parity-check",
                        blocks_release="next",
                        message="parity note",
                        apply=True,
                    )
                )
            item1_file = next((r1 / ".aw/records/backlog/open").glob("*.md"))
            id1 = META.read_mirror_id6(item1_file.read_text(encoding="utf-8"))
            assert id1 is not None
            st1 = META.read(id1, project_context=META.legacy_context(r1))

        # Repo 2: Two-call creation (new then set)
        with tempfile.TemporaryDirectory() as tmp2:
            r2 = Path(tmp2)
            (r2 / ".aw" / "records" / "backlog").mkdir(parents=True, exist_ok=True)
            releases.create_release(r2, "2.0.0", "Release 2.0.0")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                B.run_new(
                    _args(
                        dir=str(r2),
                        summary="Parity check",
                        set="parity",
                        priority="high",
                        kind="feature",
                        slug="parity-check",
                        apply=True,
                    )
                )
                item2_file = next((r2 / ".aw/records/backlog/open").glob("*.md"))
                B.run_set(
                    _args(
                        dir=str(r2),
                        path=str(item2_file),
                        status="open",
                        blocks_release="next",
                        message="parity note",
                        apply=True,
                    )
                )
            id2 = META.read_mirror_id6(item2_file.read_text(encoding="utf-8"))
            assert id2 is not None
            st2 = META.read(id2, project_context=META.legacy_context(r2))

        self.assertEqual(st1.status, st2.status)
        self.assertEqual(st1.set_id, st2.set_id)
        for field in (
            "priority",
            "work_kind",
            "summary",
            "blocks_release",
        ):
            self.assertEqual(st1.fields.get(field), st2.fields.get(field), field)
        self.assertEqual(st1.fields.get("blocks_release"), "next")


class BacklogAttentionTests(unittest.TestCase):
    """(b) attention inclusion + hot-glance/JSON split + gate render; (d) _record_for mutation probe."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        (self.repo / ".aw" / "records" / "backlog").mkdir(parents=True, exist_ok=True)
        _new(self.repo, summary="open one", slug="o", status="open")
        _new(
            self.repo,
            summary="maybe one",
            slug="p",
            status="parked",
            priority="low",
            kind="feature",
        )
        # move the open item to blocked with a gate
        f = next((self.repo / ".aw/records/backlog/open").glob("*.md"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            B.run_set(
                _args(
                    dir=str(self.repo),
                    path=str(f),
                    status="blocked",
                    gate_kind="artifact",
                    gate_ref="path/x.md",
                    message="gated",
                    apply=True,
                )
            )

    def tearDown(self):
        self.tmp.cleanup()

    def test_scan_includes_backlog_with_correct_classes(self):
        items, drift = ATT.scan(self.repo)
        bl = {i.native_status: i for i in items if i.tree == "backlog"}
        self.assertEqual(set(bl), {"blocked", "parked"})
        self.assertEqual(bl["blocked"].attention_class, A.BLOCKED)
        self.assertEqual(bl["parked"].attention_class, A.PARKED)
        self.assertEqual([d for d in drift if "backlog" in d.location], [])

    def test_blocked_item_carries_gate(self):
        items, _ = ATT.scan(self.repo)
        blk = next(
            i for i in items if i.tree == "backlog" and i.native_status == "blocked"
        )
        self.assertEqual(blk.gate, {"kind": "artifact", "ref": "path/x.md"})

    def test_board_hides_parked_shows_blocked_with_gate(self):
        items, drift = ATT.scan(self.repo)
        board = ATT.render_board(items, drift, show_all=False)
        self.assertIn(
            "[gate artifact: path/x.md]", board
        )  # blocked item's gate rendered
        self.assertIn("[hidden; use --all]", board)  # parked group hidden
        board_all = ATT.render_board(items, drift, show_all=True)
        # under --all the parked group is shown (its count line, not "[hidden...]")
        self.assertRegex(board_all, r"## parked \(\d+\)\n")

    def test_json_includes_parked(self):
        items, drift = ATT.scan(self.repo)
        j = json.loads(ATT.render_json(items, drift))
        statuses = {x["native_status"] for x in j["items"] if x["tree"] == "backlog"}
        self.assertIn("parked", statuses)

    def test_record_for_branch_is_load_bearing(self):
        """Mutation probe (PR-001): without the backlog branch in _record_for, a classified
        backlog item is SILENTLY dropped (no Item, no drift)."""
        import agent_workflows.attention as att_mod

        orig = att_mod._record_for

        def patched(tree, rel, path, text):
            if tree == "backlog":
                return None, []  # simulate the missing branch (the fall-through)
            return orig(tree, rel, path, text)

        att_mod._record_for = patched
        try:
            items, drift = att_mod.scan(self.repo)
            backlog_items = [i for i in items if i.tree == "backlog"]
            self.assertEqual(
                backlog_items, [], "expected backlog items to vanish without the branch"
            )
            # and it is SILENT: no drift raised about the dropped items
            self.assertEqual([d for d in drift if "backlog" in d.location], [])
        finally:
            att_mod._record_for = orig
        # restored: items reappear
        items2, _ = att_mod.scan(self.repo)
        self.assertTrue(any(i.tree == "backlog" for i in items2))


class BacklogNoteVerbTests(unittest.TestCase):
    """`aw backlog note` (plan `36hub-bih34` E-05): annotate WITHOUT transitioning.

    WHY THE VERB EXISTS, since that is what these assertions are really protecting. The backlog verb
    set was `new`, `set`, `check` only, so recording a reason on an item REQUIRED a status-setting
    call - and a same-status `aw backlog set` both discarded the message (`35pum-duq59`) and slimmed the
    item's history while doing it. Those two defects were hit through exactly that route. `aw specs
    note` already existed; this is its backlog twin, and it removes the incentive to reach for the
    transition verb when annotation is the intent.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        item = RecordBuilder(self.repo).backlog(
            id6="nt0001",
            status="open",
            priority="medium",
            work_kind="chore",
            set="demo",
            when="2026-01-01",
            slug="x",
            summary="a summary",
            history=["- 2026-01-01 created (aw backlog): a summary"],
        )
        assert isinstance(item, Path)
        self.item = item

    def tearDown(self):
        self.tmp.cleanup()

    def _events(self):
        return META.history("nt0001", project_context=META.legacy_context(self.repo))

    def _note(self, message, **kw):
        base = dict(
            dir=str(self.repo), path="nt0001", message=message, date="2026-02-02"
        )
        base.update(kw)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = B.run_note(_args(**base))
        return rc, out.getvalue(), err.getvalue()

    @pytest.mark.core
    def test_note_records_history_without_changing_status_or_moving_the_file(self):
        before = self._events()
        rc, _out, _err = self._note("the reason this matters")
        self.assertEqual(rc, 0)
        self.assertTrue(self.item.exists(), "note must NOT move the item's file")
        assert_field(self.item, "status", "open")
        after = self._events()
        self.assertEqual(len(after), len(before) + 1, after)
        self.assertEqual(after[:-1], before)
        self.assertEqual(after[-1]["op"], "note")
        self.assertEqual(after[-1].get("message"), "the reason this matters")

    def test_a_second_note_preserves_the_first(self):
        before = self._events()
        self._note("first reason")
        self._note("second reason")
        after = self._events()
        self.assertEqual(len(after), len(before) + 2, after)
        self.assertEqual(after[: len(before)], before)
        self.assertEqual(after[-2]["op"], "note")
        self.assertEqual(after[-2].get("message"), "first reason")
        self.assertEqual(after[-1]["op"], "note")
        self.assertEqual(after[-1].get("message"), "second reason")

    @pytest.mark.core
    def test_note_refuses_an_empty_message_and_an_unknown_item(self):
        rc, _out, err = self._note("")
        self.assertEqual(rc, 2)
        self.assertIn("--message is required", err)
        rc, _out, err = self._note("x", path="zzzz99")
        self.assertEqual(rc, 2)
        self.assertIn("no such item", err)

    @pytest.mark.core
    def test_the_cli_registers_the_verb(self):
        from agent_workflows import cli

        rc = cli.main(
            [
                "backlog",
                "note",
                "nt0001",
                "--message",
                "recorded through the CLI",
                "--dir",
                str(self.repo),
            ]
        )
        self.assertEqual(rc, 0)
        after = self._events()
        self.assertEqual(after[-1]["op"], "note")
        self.assertEqual(after[-1].get("message"), "recorded through the CLI")


@pytest.mark.core
class BacklogDryRunTests(unittest.TestCase):
    """Outcome tests for --dry-run on aw backlog set (IPD 96foh-yep33 E-05)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        (self.repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True)
        (self.repo / ".aw" / "records" / "releases" / "planned").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_backlog_set_status_dry_run_leaves_file_and_sidecar_untouched(self):
        from agent_workflows import cli

        item_path = RecordBuilder(self.repo).backlog(
            id6="bk0001",
            status="open",
            priority="medium",
            work_kind="feature",
            set="demo",
            when="2026-09-26",
            slug="item",
            summary="an open item",
            history=["- 2026-09-26 created (tester): initial"],
        )
        assert isinstance(item_path, Path)
        log_path = self.repo / ".aw" / "records" / "meta" / "bk0001.jsonl"
        before_bytes = item_path.read_bytes()
        before_log = log_path.read_bytes()
        before_listing = sorted(
            p.name for p in (self.repo / ".aw" / "records" / "backlog").rglob("*.md")
        )
        sidecar = self.repo / ".aw" / "records" / "history.jsonl"
        self.assertFalse(sidecar.exists())

        rc = cli.main(
            [
                "backlog",
                "set",
                str(item_path),
                "--status",
                "open",
                "--dry-run",
                "--dir",
                str(self.repo),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(item_path.read_bytes(), before_bytes)
        self.assertEqual(log_path.read_bytes(), before_log)
        after_listing = sorted(
            p.name for p in (self.repo / ".aw" / "records" / "backlog").rglob("*.md")
        )
        self.assertEqual(after_listing, before_listing)
        self.assertFalse(sidecar.exists())

    def test_backlog_set_status_done_dry_run_refuses_illegitimate_blocking_close_without_sidecar(
        self,
    ):
        from agent_workflows import cli

        RecordBuilder(self.repo).release(
            version="1.0.0",
            id6="rel001",
            set="rel001",
            when="2026-09-26",
            slug="v1",
            status="planned",
        )
        item_path = RecordBuilder(self.repo).backlog(
            id6="bk0002",
            status="open",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
            set="demo",
            when="2026-09-26",
            slug="blocked",
            summary="a release blocker",
            history=["- 2026-09-26 created (tester): initial"],
        )
        assert isinstance(item_path, Path)
        log_path = self.repo / ".aw" / "records" / "meta" / "bk0002.jsonl"
        before_bytes = item_path.read_bytes()
        before_log = log_path.read_bytes()
        sidecar = self.repo / ".aw" / "records" / "history.jsonl"
        self.assertFalse(sidecar.exists())

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    str(item_path),
                    "--status",
                    "done",
                    "--dry-run",
                    "--dir",
                    str(self.repo),
                ]
            )
        self.assertEqual(rc, 1)
        self.assertIn("refused:", err.getvalue())
        self.assertEqual(item_path.read_bytes(), before_bytes)
        self.assertEqual(log_path.read_bytes(), before_log)
        self.assertFalse(sidecar.exists())

    def test_backlog_set_positional_dry_run_leaves_file_untouched(self):
        from agent_workflows import cli

        item_path = RecordBuilder(self.repo).backlog(
            id6="bk0003",
            status="open",
            priority="medium",
            work_kind="chore",
            set="demo",
            when="2026-09-26",
            slug="pos",
            summary="a positional test item",
            history=["- 2026-09-26 created (tester): initial"],
        )
        assert isinstance(item_path, Path)
        log_path = self.repo / ".aw" / "records" / "meta" / "bk0003.jsonl"
        before_bytes = item_path.read_bytes()
        before_log = log_path.read_bytes()

        rc = cli.main(
            [
                "backlog",
                "set",
                "open",
                "bk0003",
                "--dry-run",
                "--dir",
                str(self.repo),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(item_path.read_bytes(), before_bytes)
        self.assertEqual(log_path.read_bytes(), before_log)


class BacklogPreservationTests(unittest.TestCase):
    """rendrop 96yiw-non64 E-04 and E-09: source-order metadata preservation, header prose preservation,
    and release-gate close refusal on close_on_answer."""

    def _setup_repo(self, repo: Path) -> None:
        for sub in ("open", "parked", "graduated", "done", "blocked"):
            (repo / ".aw" / "records" / "backlog" / sub).mkdir(
                parents=True, exist_ok=True
            )
        (repo / ".aw" / "records" / "releases").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "records" / "plans" / "executed").mkdir(
            parents=True, exist_ok=True
        )
        RecordBuilder(repo).release(
            version="1.0.0",
            id6="rel001",
            set="rel001",
            when="2026-09-01",
            slug="v1",
            status="planned",
            summary="test release",
        )

    def test_backlog_set_metadata_preservation_both_spellings_agree(self):
        """(a) BOTH SPELLINGS AGREE: two identical scratch repos, one item carrying
        Blocks-Release and Graduated-To; both spellings produce equal files and log fields."""
        from agent_workflows import cli

        with (
            tempfile.TemporaryDirectory() as tmp1,
            tempfile.TemporaryDirectory() as tmp2,
        ):
            r1, r2 = Path(tmp1), Path(tmp2)
            self._setup_repo(r1)
            self._setup_repo(r2)

            p1 = RecordBuilder(r1).backlog(
                id6="bk0001",
                status="open",
                blocks_release="rel001",
                graduated_to="foo",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="medium",
                work_kind="bug",
                summary="test item",
                body="## Notes\n\nKEEP-ME-PROSE\n",
                history=["- 2026-09-26 created (tester): initial"],
            )
            p2 = RecordBuilder(r2).backlog(
                id6="bk0001",
                status="open",
                blocks_release="rel001",
                graduated_to="foo",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="medium",
                work_kind="bug",
                summary="test item",
                body="## Notes\n\nKEEP-ME-PROSE\n",
                history=["- 2026-09-26 created (tester): initial"],
            )
            assert isinstance(p1, Path) and isinstance(p2, Path)

            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc1 = cli.main(
                    [
                        "backlog",
                        "set",
                        str(p1),
                        "--status",
                        "parked",
                        "--dir",
                        str(r1),
                        "--no-commit",
                    ]
                )
                rc2 = cli.main(
                    [
                        "backlog",
                        "set",
                        "parked",
                        "bk0001",
                        "--yes",
                        "--no-commit",
                        "--dir",
                        str(r2),
                    ]
                )
            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)

            parked1 = r1 / ".aw" / "records" / "backlog" / "parked" / p1.name
            parked2 = r2 / ".aw" / "records" / "backlog" / "parked" / p2.name
            self.assertTrue(parked1.exists())
            self.assertTrue(parked2.exists())

            t1 = parked1.read_text(encoding="utf-8")
            t2 = parked2.read_text(encoding="utf-8")
            self.assertEqual(t1, t2)
            self.assertIn("KEEP-ME-PROSE", t1)
            assert_field(parked1, "blocks_release", "rel001")
            assert_field(parked1, "graduated_to", "foo")
            st1 = META.read("bk0001", project_context=META.legacy_context(r1))
            st2 = META.read("bk0001", project_context=META.legacy_context(r2))
            self.assertEqual(st1.status, st2.status)
            self.assertEqual(st1.fields, st2.fields)

    def test_backlog_set_status_graduated_to_replaces_and_preserves_custom_field(self):
        """(b) --status graduated --graduated-to bar replaces value and keeps body prose."""
        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)

            p = RecordBuilder(r).backlog(
                id6="bk0002",
                status="open",
                graduated_to="foo",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="medium",
                work_kind="bug",
                summary="item with custom field",
                body="## Notes\n\nKEEP-ME-PROSE\n",
                history=["- 2026-09-26 created (tester): initial"],
            )
            assert isinstance(p, Path)
            plan_body = (
                "## Goal\n\nGoal pl0001.\n\n"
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
                "- None.\n\n"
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
            RecordBuilder(r).plan(
                id6="pl0001",
                title="Test Plan pl0001",
                when="2026-09-26",
                slug="plan",
                status="to-review",
                work_kind="chore",
                priority="medium",
                set="bar",
                order=1,
                from_backlog="bk0002",
                scope_paths="README.md",
                highest_e_allocated="01",
                author="test",
                item_dependencies="none",
                history=["- 2026-09-26 to-review (test): created"],
                body=plan_body,
                raw_fields={
                    "Concern": "Test concern.",
                    "Scope": "Test scope.",
                },
            )

            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc = cli.main(
                    [
                        "backlog",
                        "set",
                        str(p),
                        "--status",
                        "graduated",
                        "--graduated-to",
                        "bar",
                        "--dir",
                        str(r),
                        "--no-commit",
                    ]
                )
            self.assertEqual(rc, 0)

            grad = r / ".aw" / "records" / "backlog" / "graduated" / p.name
            self.assertTrue(grad.exists())
            text = grad.read_text(encoding="utf-8")
            assert_field(grad, "graduated_to", "bar")
            self.assertIn("KEEP-ME-PROSE", text)

    @pytest.mark.core
    def test_backlog_set_blocks_release_dash_removes_gate_and_preserves_custom_field(
        self,
    ):
        """(c) --blocks-release - removes the gate and keeps body prose."""
        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)

            p = RecordBuilder(r).backlog(
                id6="bk0003",
                status="open",
                blocks_release="rel001",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="medium",
                work_kind="bug",
                summary="item with gate and custom field",
                body="## Notes\n\nKEEP-ME-PROSE\n",
                history=["- 2026-09-26 created (tester): initial"],
            )
            assert isinstance(p, Path)

            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc = cli.main(
                    [
                        "backlog",
                        "set",
                        str(p),
                        "--status",
                        "parked",
                        "--blocks-release",
                        "-",
                        "--dir",
                        str(r),
                        "--no-commit",
                    ]
                )
            self.assertEqual(rc, 0)

            parked = r / ".aw" / "records" / "backlog" / "parked" / p.name
            self.assertTrue(parked.exists())
            text = parked.read_text(encoding="utf-8")
            assert_no_field(parked, "blocks_release")
            self.assertIn("KEEP-ME-PROSE", text)

    def test_close_on_answer_preserves_custom_field_and_handed_off_blocks_release(self):
        """(d) close_on_answer keeps body prose and Blocks-Release when gate is handed off."""
        from agent_workflows import set_records

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)

            # Carrier plan in executed/
            RecordBuilder(r).plan(
                title="Carrier",
                id6="pln001",
                status="executed",
                disposition="executed",
                from_backlog="bk0004",
                blocks_release="rel001",
                set="rel001",
                order=1,
                when="2026-09-01",
                slug="plan",
                priority="high",
                work_kind="bug",
                history=["- 2026-09-01 executed (tester): finished"],
            )

            p = RecordBuilder(r).backlog(
                id6="bk0004",
                status="blocked",
                gate_kind="spec",
                gate_ref="rel001",
                blocks_release="rel001",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="medium",
                work_kind="bug",
                summary="blocked item",
                body="## Notes\n\nKEEP-ME-PROSE\n",
                history=["- 2026-09-26 created (tester): initial"],
            )
            assert isinstance(p, Path)

            dest = set_records.close_on_answer(r, p)
            self.assertTrue(dest.exists())
            text = dest.read_text(encoding="utf-8")
            self.assertIn("KEEP-ME-PROSE", text)
            assert_field(dest, "blocks_release", "rel001")
            assert_no_field(dest, "gate_kind")
            assert_no_field(dest, "gate_ref")

    def test_close_on_answer_preserves_prior_history_records(self):
        """(a) close_on_answer preserves all prior log events and appends the close transition."""
        from agent_workflows import set_records

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)
            original_records = [
                "- 2026-09-20 note (aw backlog): note 1",
                "- 2026-09-10 set (aw backlog): set 1",
                "- 2026-09-01 created (aw backlog): created 1",
            ]
            p = RecordBuilder(r).backlog(
                id6="bk0001",
                status="blocked",
                set="demo",
                when="2026-09-01",
                slug="test",
                priority="high",
                work_kind="bug",
                gate_kind="decision",
                gate_ref="D1",
                summary="test item",
                history=original_records,
                body="## Body\nTest body",
            )
            assert isinstance(p, Path)
            ctx = META.legacy_context(r)
            before_hist = META.history("bk0001", project_context=ctx)

            dest = set_records.close_on_answer(r, p)
            self.assertTrue(dest.exists())
            after_hist = META.history("bk0001", project_context=ctx)
            self.assertGreater(len(after_hist), len(before_hist))
            self.assertEqual(after_hist[: len(before_hist)], before_hist)
            added = after_hist[len(before_hist) :]
            trans = [ev for ev in added if ev["op"] == "transition"]
            self.assertEqual(len(trans), 1)
            self.assertEqual(trans[0]["to"], "done")
            self.assertIn(
                "question answered; close-on-answer", trans[0].get("message") or ""
            )

    @pytest.mark.core
    def test_close_on_answer_preserves_pre_history_prose_exactly_once(self):
        """(b) close_on_answer preserves distinctive body paragraphs exactly once."""
        from agent_workflows import set_records

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)
            p = RecordBuilder(r).backlog(
                id6="bk0002",
                status="blocked",
                set="demo",
                when="2026-09-01",
                slug="test",
                priority="high",
                work_kind="bug",
                gate_kind="decision",
                gate_ref="D1",
                summary="test item",
                history=["- 2026-09-01 created (aw backlog): created 1"],
                body=(
                    "PRE_HISTORY_PROSE_PARA_DISTINCTIVE\n\n"
                    "## Body\n\nPOST_HISTORY_PROSE_PARA_DISTINCTIVE"
                ),
            )
            assert isinstance(p, Path)

            dest = set_records.close_on_answer(r, p)
            self.assertTrue(dest.exists())
            text = dest.read_text(encoding="utf-8")
            self.assertEqual(text.count("PRE_HISTORY_PROSE_PARA_DISTINCTIVE"), 1)
            self.assertEqual(text.count("POST_HISTORY_PROSE_PARA_DISTINCTIVE"), 1)

    @pytest.mark.core
    def test_close_on_answer_does_not_promote_indented_prose_quoted_history_lines(self):
        """(c) indented prose-quoted history-shaped line in body is not promoted into event log."""
        from agent_workflows import set_records

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)
            p = RecordBuilder(r).backlog(
                id6="bk0003",
                status="blocked",
                set="demo",
                when="2026-09-01",
                slug="test",
                priority="high",
                work_kind="bug",
                gate_kind="decision",
                gate_ref="D1",
                summary="test item",
                history=["- 2026-09-01 created (aw backlog): created 1"],
                body="## Body\n\nHere is an indented quote:\n\n    - 2020-01-01 fake (aw fake): DO_NOT_PROMOTE\n\nEnd of body.",
            )
            assert isinstance(p, Path)

            dest = set_records.close_on_answer(r, p)
            self.assertTrue(dest.exists())
            text = dest.read_text(encoding="utf-8")
            hist = META.history("bk0003", project_context=META.legacy_context(r))
            self.assertTrue(
                any(
                    "question answered; close-on-answer" in (ev.get("message") or "")
                    for ev in hist
                )
            )
            for ev in hist:
                self.assertNotIn("DO_NOT_PROMOTE", json.dumps(ev))
            self.assertEqual(text.count("DO_NOT_PROMOTE"), 1)

    def test_header_prose_survives(self):
        """(a) Body prose survives both backlog set CLI spellings identically."""
        from agent_workflows import cli

        with (
            tempfile.TemporaryDirectory() as tmp1,
            tempfile.TemporaryDirectory() as tmp2,
        ):
            r1, r2 = Path(tmp1), Path(tmp2)
            self._setup_repo(r1)
            self._setup_repo(r2)

            body_prose = (
                "## What is wrong\n\n"
                "This is important header prose describing the problem in detail."
            )
            p1 = RecordBuilder(r1).backlog(
                id6="bk0005",
                status="open",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="high",
                work_kind="bug",
                summary="item with header prose",
                body=body_prose,
                history=["- 2026-09-26 created (tester): initial"],
            )
            p2 = RecordBuilder(r2).backlog(
                id6="bk0005",
                status="open",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="high",
                work_kind="bug",
                summary="item with header prose",
                body=body_prose,
                history=["- 2026-09-26 created (tester): initial"],
            )
            assert isinstance(p1, Path) and isinstance(p2, Path)

            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc1 = cli.main(
                    [
                        "backlog",
                        "set",
                        str(p1),
                        "--status",
                        "parked",
                        "--dir",
                        str(r1),
                        "--no-commit",
                    ]
                )
                rc2 = cli.main(
                    [
                        "backlog",
                        "set",
                        "parked",
                        "bk0005",
                        "--yes",
                        "--no-commit",
                        "--dir",
                        str(r2),
                    ]
                )
            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)

            parked1 = r1 / ".aw" / "records" / "backlog" / "parked" / p1.name
            parked2 = r2 / ".aw" / "records" / "backlog" / "parked" / p2.name
            self.assertTrue(parked1.exists())
            self.assertTrue(parked2.exists())

            t1 = parked1.read_text(encoding="utf-8")
            t2 = parked2.read_text(encoding="utf-8")
            self.assertIn(body_prose, t1)
            self.assertEqual(t1, t2)

    def test_stale_gate_summary_dropped(self):
        """(c) Blocked item carrying Gate-Summary transitioned to done drops Gate-Summary."""
        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)

            p = RecordBuilder(r).backlog(
                id6="bk0007",
                status="blocked",
                gate_kind="spec",
                gate_ref="rel001",
                gate_summary="waiting on a ruling",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="medium",
                work_kind="chore",
                summary="blocked item with gate summary",
                history=["- 2026-09-26 created (tester): initial"],
            )
            assert isinstance(p, Path)

            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc = cli.main(
                    [
                        "backlog",
                        "set",
                        str(p),
                        "--status",
                        "done",
                        "--dir",
                        str(r),
                        "--no-commit",
                    ]
                )
            self.assertEqual(rc, 0)

            done = r / ".aw" / "records" / "backlog" / "done" / p.name
            self.assertTrue(done.exists())
            assert_no_field(done, "gate_summary")
            assert_no_field(done, "gate_kind")
            assert_no_field(done, "gate_ref")

    def test_gated_close_refused_without_carrier(self):
        """(d) close_on_answer on item with Blocks-Release and no carrier raises ValueError and leaves file untouched."""
        from agent_workflows import set_records

        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            self._setup_repo(r)

            p = RecordBuilder(r).backlog(
                id6="bk0008",
                status="blocked",
                gate_kind="spec",
                gate_ref="rel001",
                blocks_release="rel001",
                set="demo",
                when="2026-09-26",
                slug="item",
                priority="medium",
                work_kind="bug",
                summary="blocked item with gate",
                history=["- 2026-09-26 created (tester): initial"],
            )
            assert isinstance(p, Path)
            before_bytes = p.read_bytes()

            with self.assertRaises(ValueError) as ctx:
                set_records.close_on_answer(r, p)
            self.assertIn("rel001", str(ctx.exception))

            self.assertTrue(p.exists())
            self.assertEqual(p.read_bytes(), before_bytes)
            done_files = list((r / ".aw" / "records" / "backlog" / "done").glob("*.md"))
            self.assertEqual(done_files, [])

    def test_validate_item_release_exempt_findings(self):
        """Validate item release exemption rules: incomplete, kind-invalid, ref-invalid, contradicts-gate."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def _case(idx: int, **kw):
                case_repo = root / f"case_{idx}"
                p = RecordBuilder(case_repo).backlog(
                    id6="b00001",
                    status="open",
                    set="s",
                    priority="high",
                    work_kind="bug",
                    summary="Item",
                    when="2026-09-26",
                    slug="test",
                    **kw,
                )
                assert isinstance(p, Path)
                return B.validate_item(
                    p, p.read_text(encoding="utf-8"), repo_root=case_repo
                )

            # 1. kind without ref -> backlog.release-exempt-incomplete
            drift = _case(1, release_exempt_kind="decision")
            self.assertIn("backlog.release-exempt-incomplete", [x.rule for x in drift])

            # 2. ref without kind -> backlog.release-exempt-incomplete
            drift = _case(2, release_exempt_ref="D42")
            self.assertIn("backlog.release-exempt-incomplete", [x.rule for x in drift])

            # 3. kind bogus -> backlog.release-exempt-kind-invalid
            drift = _case(
                3,
                release_exempt_kind="bogus",
                release_exempt_ref="D42",
            )
            self.assertIn(
                "backlog.release-exempt-kind-invalid", [x.rule for x in drift]
            )

            # 4. decision + garbage -> backlog.release-exempt-ref-invalid
            drift = _case(
                4,
                release_exempt_kind="decision",
                release_exempt_ref="garbage",
            )
            self.assertIn("backlog.release-exempt-ref-invalid", [x.rule for x in drift])

            # 5. valid pair, no gate -> clean (no new findings)
            drift = _case(
                5,
                release_exempt_kind="decision",
                release_exempt_ref="D42",
            )
            exempt_rules = [
                x.rule for x in drift if x.rule.startswith("backlog.release-exempt-")
            ]
            self.assertEqual(exempt_rules, [])

            # 6. valid pair PLUS Blocks-Release: next -> backlog.release-exempt-contradicts-gate
            drift = _case(
                6,
                blocks_release="next",
                release_exempt_kind="decision",
                release_exempt_ref="D42",
            )
            self.assertIn(
                "backlog.release-exempt-contradicts-gate", [x.rule for x in drift]
            )

    def test_new_emits_release_exempt_pair(self):
        """run_new records release_exempt_kind and release_exempt_ref and omits blocks_release."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".aw" / "records" / "backlog" / "open").mkdir(
                parents=True, exist_ok=True
            )
            args = _args(
                dir=str(repo),
                summary="exempt bug",
                set="s",
                priority="high",
                work_kind="bug",
                slug="exempt-bug",
                release_exempt_kind="decision",
                release_exempt_ref="D42",
                apply=True,
            )
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc = B.run_new(args)
            self.assertEqual(rc, 0)
            created_files = list(
                (repo / ".aw" / "records" / "backlog" / "open").glob("*.md")
            )
            self.assertEqual(len(created_files), 1)
            assert_field(created_files[0], "release_exempt_kind", "decision")
            assert_field(created_files[0], "release_exempt_ref", "D42")
            assert_no_field(created_files[0], "blocks_release")

    def test_release_exempt_setter_roundtrip_and_parity(self):
        """Setter roundtrip through both spellings records log fields and history with parity."""
        from agent_workflows import status_set

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".aw" / "records" / "backlog" / "open").mkdir(
                parents=True, exist_ok=True
            )

            f1 = RecordBuilder(repo).backlog(
                id6="bk0001",
                status="open",
                set="s",
                when="2026-09-01",
                slug="bug-1",
                priority="high",
                work_kind="bug",
                summary="Bug 1",
                history=["- 2026-09-01 created (tester): initial"],
                body="Prose",
            )
            f2 = RecordBuilder(repo).backlog(
                id6="bk0002",
                status="open",
                set="s",
                when="2026-09-01",
                slug="bug-2",
                priority="high",
                work_kind="bug",
                summary="Bug 2",
                history=["- 2026-09-01 created (tester): initial"],
                body="Prose",
            )
            assert isinstance(f1, Path) and isinstance(f2, Path)
            ctx = META.legacy_context(repo)

            # Route 1: run_set (--status spelling)
            set_args1 = _args(
                dir=str(repo),
                path=str(f1),
                status="open",
                release_exempt_kind="decision",
                release_exempt_ref="D42",
                message="exempted reason",
            )
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc1 = B.run_set(set_args1)
            self.assertEqual(rc1, 0)
            res1_text = f1.read_text(encoding="utf-8")
            assert_field(f1, "release_exempt_kind", "decision")
            assert_field(f1, "release_exempt_ref", "D42")
            hist1 = META.history("bk0001", project_context=ctx)
            self.assertTrue(
                any("exempted reason" in (ev.get("message") or "") for ev in hist1)
            )

            # Route 2: positional spelling via run_set_command
            set_args2 = _args(
                dir=str(repo),
                args=["open", "bk0002"],
                release_exempt_kind="decision",
                release_exempt_ref="D42",
                message="exempted reason",
                yes=True,
                force=False,
                scoped_type="backlog",
            )
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc2 = status_set.run_set_command(
                    set_args2.args, scoped_type="backlog", args=set_args2
                )
            self.assertEqual(rc2, 0)
            res2_text = f2.read_text(encoding="utf-8")
            assert_field(f2, "release_exempt_kind", "decision")
            assert_field(f2, "release_exempt_ref", "D42")
            hist2 = META.history("bk0002", project_context=ctx)
            self.assertTrue(
                any("exempted reason" in (ev.get("message") or "") for ev in hist2)
            )

            # On-disk mirror+body and log fields match across both spellings (modulo id6 and summary)
            self.assertEqual(
                res1_text.replace("bk0001", "bkXXXX"),
                res2_text.replace("bk0002", "bkXXXX"),
            )
            st1 = META.read("bk0001", project_context=ctx)
            st2 = META.read("bk0002", project_context=ctx)
            self.assertEqual(st1.status, st2.status)
            f1_norm = {
                k: v for k, v in st1.fields.items() if k not in ("id", "summary")
            }
            f2_norm = {
                k: v for k, v in st2.fields.items() if k not in ("id", "summary")
            }
            self.assertEqual(f1_norm, f2_norm)


if __name__ == "__main__":
    unittest.main()

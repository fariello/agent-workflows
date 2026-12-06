"""
Restored for backlog 22xem-raq70 (findings 73zom-mat56) from 19313eed^. All tests restored.
Tests for xprio Order 03 (60yij-guw98): recognized-but-optional Priority on research docs.

Covers E-01 (optional `priority:` frontmatter key carried into the research scan entry; NOT added to the required
FRONTMATTER_FIELDS so absence is clean), E-02 (`validate_frontmatter` enum-checks the value against
the shared `backlog.PRIORITIES`, silent when absent), E-03 (`aw research new --priority` records it and
`aw research set-priority` writes/clears it), and E-04 (`attention._research_record` populates
`Item.priority`).
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pytest

from agent_workflows import (
    artifact_meta,
    attention,
    backlog,
    research_cmd as rc,
    research_contract as R,
    research_index as ridx,
)
from tests.record_builder import RecordBuilder, assert_field, assert_no_field

pytestmark = pytest.mark.core


def _valid_fm(**over):
    d = {
        "id": "k7m2xq",
        "created": "20260726",
        "set": "demo",
        "order": "02",
        "topic": ["x"],
        "model": "reconciliation",
        "kind": "findings",
        "status": "todo",
        "outcome": "none-yet",
        "summary": "s",
        "consumed-by": [],
    }
    d.update(over)
    return d


class ResearchPriorityContractTests(unittest.TestCase):
    def test_priority_not_in_required_fields(self) -> None:
        # E-01: priority must NOT be a required-presence field (else every existing doc mass-fails).
        self.assertNotIn("priority", R.FRONTMATTER_FIELDS)

    def test_absent_priority_conforms(self) -> None:
        self.assertEqual(R.validate_frontmatter(_valid_fm()), [])

    def test_valid_priority_conforms(self) -> None:
        for val in sorted(backlog.PRIORITIES):
            errs = R.validate_frontmatter(_valid_fm(priority=val))
            self.assertEqual(
                [e for e in errs if e.field == "priority"], [], f"{val}: {errs}"
            )

    def test_out_of_vocab_priority_flagged(self) -> None:
        errs = R.validate_frontmatter(_valid_fm(priority="bogus"))
        bad = [e for e in errs if e.field == "priority"]
        self.assertEqual(len(bad), 1, errs)
        self.assertIn("one of", bad[0].message)


class ResearchPriorityIndexTests(unittest.TestCase):
    def test_index_carries_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            root = repo / ".aw" / "records" / "research"
            root.mkdir(parents=True)
            files, err = rc.plan_new(
                research_root=root,
                kind="findings",
                slug="demo",
                summary="s",
                priority="high",
                date_str="20260828",
            )
            self.assertIsNone(err)
            for pf in files:
                rc._write_planned_research_file(pf, research_root=root, overwrite=False)
            entries, drift = ridx._scan_docs(root, repo_root=repo)
            self.assertEqual([d for d in drift if d.rule == "frontmatter-invalid"], [])
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].priority, "high")
            # The scan entry's serialized record carries the field (via _asdict()).
            self.assertEqual(entries[0]._asdict()["priority"], "high")

    def test_index_priority_empty_when_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            root = repo / ".aw" / "records" / "research"
            root.mkdir(parents=True)
            files, err = rc.plan_new(
                research_root=root,
                kind="findings",
                slug="demo",
                summary="s",
                date_str="20260828",
            )
            self.assertIsNone(err)
            for pf in files:
                rc._write_planned_research_file(pf, research_root=root, overwrite=False)
            entries, _ = ridx._scan_docs(root, repo_root=repo)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].priority, "")


class ResearchPriorityNewAndSetTests(unittest.TestCase):
    def test_new_emits_priority_line_only_when_given(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / ".aw" / "records" / "research"
            root.mkdir(parents=True)
            with_files, err1 = rc.plan_new(
                research_root=root,
                kind="findings",
                slug="with-p",
                summary="s",
                priority="high",
                date_str="20260828",
            )
            self.assertIsNone(err1)
            self.assertEqual((with_files[0].fields or {}).get("priority"), "high")
            without_files, err2 = rc.plan_new(
                research_root=root,
                kind="findings",
                slug="without-p",
                summary="s",
                date_str="20260828",
            )
            self.assertIsNone(err2)
            self.assertNotIn("priority", without_files[0].fields or {})

    def test_new_rejects_out_of_vocab_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files, err = rc.plan_new(
                research_root=root,
                kind="findings",
                slug="demo",
                summary="s",
                priority="bogus",
                date_str="20260828",
            )
            self.assertIsNone(files)
            self.assertIn("one of", err or "")

    def test_set_priority_writes_inserts_and_clears(self) -> None:
        # The research priority write through artifact_meta: insert when absent, replace when
        # present, remove on clear.
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            doc_path = Path(
                RecordBuilder(repo).research(
                    id6="k7m2xq",
                    when="2026-08-28",
                    set="demo",
                    order=0,
                    topic=[],
                    research_kind="findings",
                    status="todo",
                    outcome="none-yet",
                    summary="s",
                    consumed_by=[],
                    body="\nbody\n",
                )
            )
            ctx = artifact_meta.legacy_context(repo)

            def write(to: str) -> dict[str, object]:
                event: dict[str, object] = (
                    {"op": "unset", "fields": ["priority"]}
                    if to == "-"
                    else {"op": "set", "fields": {"priority": to}}
                )
                return artifact_meta.append(
                    "k7m2xq",
                    [event],
                    dry_run=False,
                    project_context=ctx,
                    actor={"tool": "aw research"},
                )

            assert_no_field(doc_path, "priority")
            self.assertTrue(write("high").get("committed"))
            assert_field(doc_path, "priority", "high")
            # body untouched
            self.assertTrue(
                doc_path.read_text(encoding="utf-8").rstrip().endswith("body")
            )
            self.assertTrue(write("medium").get("committed"))
            assert_field(doc_path, "priority", "medium")
            self.assertTrue(write("-").get("committed"))
            assert_no_field(doc_path, "priority")

    def test_plan_set_priority_rejects_out_of_vocab(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            root = repo / ".aw" / "records" / "research"
            root.mkdir(parents=True)
            files, _ = rc.plan_new(
                research_root=root,
                kind="findings",
                slug="demo",
                summary="s",
                date_str="20260828",
            )
            for pf in files:
                rc._write_planned_research_file(pf, research_root=root, overwrite=False)
            id6 = ridx._scan_docs(root, repo_root=repo)[0][0].id6
            _t, _n, err = rc.plan_set_priority(root, id6, "bogus")
            self.assertIn("one of", err or "")


class ResearchPriorityAttentionTests(unittest.TestCase):
    def test_research_record_populates_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            b = RecordBuilder(repo)
            p_hi = Path(
                b.research(
                    id6="k7m2xq",
                    when="2026-08-28",
                    set="demo",
                    order=0,
                    topic=[],
                    research_kind="findings",
                    status="todo",
                    outcome="none-yet",
                    summary="s",
                    consumed_by=[],
                    priority="high",
                    body="\nbody\n",
                )
            )
            p_none = Path(
                b.research(
                    id6="k7m2xr",
                    when="2026-08-28",
                    set="demo",
                    order=1,
                    topic=[],
                    research_kind="findings",
                    status="todo",
                    outcome="none-yet",
                    summary="s",
                    consumed_by=[],
                    body="\nbody\n",
                )
            )
            ctx = artifact_meta.legacy_context(repo)
            st_hi = artifact_meta.read("k7m2xq", project_context=ctx)
            st_none = artifact_meta.read("k7m2xr", project_context=ctx)

            item_hi, _ = attention._research_record(
                "x", p_hi, p_hi.read_text(encoding="utf-8"), state=st_hi
            )
            self.assertIsNotNone(item_hi)
            self.assertEqual(item_hi.priority, "high")
            item_none, _ = attention._research_record(
                "x", p_none, p_none.read_text(encoding="utf-8"), state=st_none
            )
            self.assertIsNotNone(item_none)
            self.assertIsNone(item_none.priority)


if __name__ == "__main__":
    unittest.main()

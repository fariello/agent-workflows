"""Tests for artifact_audit index freshness (IPD 77bay-doq40; retargeted by IPD 79juq-xes15).

`artifact_audit.build_index` holds no in-process cache (spec 45xew-rij49 4.5), so a change made between
two calls must be reflected by the second, across every route that once defeated the old cache:
- Route 1: same-tick addition with pinned directory mtime
- Route 2: addition in untyped record trees (e.g. .aw/records/prompt-library/)
- Route 3: addition four levels deep under .aw/records/
- Route 2 compound: untyped tree addition with pinned directory mtime
- Route 3 compound: deep directory addition with pinned directory mtime
- Add, delete and move: a record added, deleted or moved between two build_index calls is
  reflected by the second.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_audit as _audit
from agent_workflows import artifact_meta as _meta
from agent_workflows import selectors as _sel
from agent_workflows.migrations.chain import MetadataSchemaError
from tests.record_builder import RecordBuilder


class TestArtifactAuditIndexCache(unittest.TestCase):
    """A change between two lookups is reflected by the second lookup."""

    def test_route1_same_tick_addition_detected(self) -> None:
        """Route 1: same-tick additions in pending/ are seen even if directory mtime does not advance."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True)

            art_a = pending_dir / "20260901-set1-01-aaaaaa-plan-a.ipd.md"
            art_a.write_text(
                RecordBuilder().plan(id6="aaaaaa", status="draft", text_only=True)
            )

            lookup_a = _audit.find_artifact(root, "aaaaaa")
            self.assertIsNotNone(lookup_a.path)

            stat_before = pending_dir.stat()
            art_b = pending_dir / "20260901-set1-02-bbbbbb-plan-b.ipd.md"
            art_b.write_text(
                RecordBuilder().plan(id6="bbbbbb", status="draft", text_only=True)
            )
            os.utime(pending_dir, ns=(stat_before.st_atime_ns, stat_before.st_mtime_ns))

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertIsNotNone(lookup_b.path)
            self.assertEqual(lookup_b.path.name, art_b.name)

    def test_route2_untyped_tree_addition_detected(self) -> None:
        """Route 2: additions in untyped record trees (like prompt-library) are seen without pinning."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prompts_dir = root / ".aw" / "records" / "prompt-library"
            prompts_dir.mkdir(parents=True)

            art_a = prompts_dir / "20260901-set2-01-aaaaaa-prompt-a.md"
            art_a.write_text(
                RecordBuilder().plan(
                    title="Prompt A",
                    id6="aaaaaa",
                    status="draft",
                    set="set2",
                    order=1,
                    when="2026-09-01",
                    text_only=True,
                )
            )

            lookup_a = _audit.find_artifact(root, "aaaaaa")
            self.assertIsNotNone(lookup_a.path)

            art_b = prompts_dir / "20260901-set2-02-bbbbbb-prompt-b.md"
            art_b.write_text(
                RecordBuilder().plan(
                    title="Prompt B",
                    id6="bbbbbb",
                    status="draft",
                    set="set2",
                    order=2,
                    when="2026-09-01",
                    text_only=True,
                )
            )

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertIsNotNone(lookup_b.path)
            self.assertEqual(lookup_b.path.name, art_b.name)

    def test_route3_deep_directory_addition_detected(self) -> None:
        """Route 3: additions nested four levels deep under .aw/records are seen without pinning."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            deep_dir = (
                root / ".aw" / "records" / "research" / "assign1" / "docdir1" / "sub"
            )
            deep_dir.mkdir(parents=True)

            art_a = deep_dir / "20260901-set3-01-aaaaaa-research-a.md"
            art_a.write_text(
                RecordBuilder().research(
                    id6="aaaaaa", raw_fields={"Status": "draft"}, text_only=True
                )
            )

            lookup_a = _audit.find_artifact(root, "aaaaaa")
            self.assertIsNotNone(lookup_a.path)

            art_b = deep_dir / "20260901-set3-02-bbbbbb-research-b.md"
            art_b.write_text(
                RecordBuilder().research(
                    id6="bbbbbb", raw_fields={"Status": "draft"}, text_only=True
                )
            )

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertIsNotNone(lookup_b.path)
            self.assertEqual(lookup_b.path.name, art_b.name)

    def _pending_with_plan_a(self, root: Path) -> tuple[Path, Path]:
        pending_dir = root / ".aw" / "records" / "plans" / "pending"
        pending_dir.mkdir(parents=True)
        art_a = pending_dir / "20260901-set1-01-aaaaaa-plan-a.ipd.md"
        art_a.write_text(
            RecordBuilder().plan(id6="aaaaaa", status="draft", text_only=True)
        )
        return pending_dir, art_a

    def test_second_build_index_reflects_addition(self) -> None:
        """A record added between two build_index calls appears in the second index."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending_dir, art_a = self._pending_with_plan_a(root)

            idx_1 = _audit.build_index(root)
            self.assertIn(art_a, idx_1.paths)

            # Unchanged tree: a repeat call answers the same, rebuilt rather than cached.
            idx_repeat = _audit.build_index(root)
            self.assertEqual(idx_repeat.paths, idx_1.paths)
            self.assertEqual(idx_repeat.by_declared_id, idx_1.by_declared_id)
            self.assertEqual(_audit.find_artifact(root, "aaaaaa").path, art_a)

            art_b = pending_dir / "20260901-set1-02-bbbbbb-plan-b.ipd.md"
            art_b.write_text(
                RecordBuilder().plan(id6="bbbbbb", status="draft", text_only=True)
            )

            idx_2 = _audit.build_index(root)
            self.assertIn(art_b, idx_2.paths)
            self.assertEqual(idx_2.by_declared_id.get("bbbbbb"), [art_b])
            self.assertNotIn(art_b, idx_1.paths)
            self.assertEqual(_audit.find_artifact(root, "bbbbbb").path, art_b)

    def test_second_build_index_reflects_deletion(self) -> None:
        """A record deleted between two build_index calls is absent from the second index."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending_dir, art_a = self._pending_with_plan_a(root)
            art_b = pending_dir / "20260901-set1-02-bbbbbb-plan-b.ipd.md"
            art_b.write_text(
                RecordBuilder().plan(id6="bbbbbb", status="draft", text_only=True)
            )

            idx_1 = _audit.build_index(root)
            self.assertIn(art_b, idx_1.paths)
            self.assertEqual(_audit.find_artifact(root, "bbbbbb").path, art_b)

            art_b.unlink()

            idx_2 = _audit.build_index(root)
            self.assertNotIn(art_b, idx_2.paths)
            self.assertNotIn("bbbbbb", idx_2.by_declared_id)
            self.assertNotIn("bbbbbb", idx_2.by_filename_id)
            self.assertIn(art_a, idx_2.paths)
            lookup = _audit.find_artifact(root, "bbbbbb")
            self.assertIsNone(lookup.path)
            self.assertEqual(lookup.collisions, [])

    def test_second_build_index_reflects_move(self) -> None:
        """A record moved between two build_index calls is found at its new path only."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _pending_dir, art_a = self._pending_with_plan_a(root)
            executed_dir = root / ".aw" / "records" / "plans" / "executed"
            executed_dir.mkdir(parents=True)

            idx_1 = _audit.build_index(root)
            self.assertEqual(idx_1.by_declared_id.get("aaaaaa"), [art_a])
            self.assertEqual(_audit.find_artifact(root, "aaaaaa").path, art_a)

            moved = executed_dir / art_a.name
            art_a.rename(moved)

            idx_2 = _audit.build_index(root)
            self.assertNotIn(art_a, idx_2.paths)
            self.assertIn(moved, idx_2.paths)
            self.assertEqual(idx_2.by_declared_id.get("aaaaaa"), [moved])
            self.assertEqual(idx_2.by_filename_id.get("aaaaaa"), [moved])
            self.assertEqual(_audit.find_artifact(root, "aaaaaa").path, moved)

    def test_compound_route2_untyped_tree_with_pinned_mtime(self) -> None:
        """Compound Route 2: untyped tree addition with pinned directory mtime succeeds."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prompts_dir = root / ".aw" / "records" / "prompt-library"
            prompts_dir.mkdir(parents=True)

            art_a = prompts_dir / "20260901-set2-01-aaaaaa-prompt-a.md"
            art_a.write_text(
                RecordBuilder().plan(
                    title="Prompt A",
                    id6="aaaaaa",
                    status="draft",
                    set="set2",
                    order=1,
                    when="2026-09-01",
                    text_only=True,
                )
            )

            lookup_a = _audit.find_artifact(root, "aaaaaa")
            self.assertIsNotNone(lookup_a.path)

            stat_before = prompts_dir.stat()
            art_b = prompts_dir / "20260901-set2-02-bbbbbb-prompt-b.md"
            art_b.write_text(
                RecordBuilder().plan(
                    title="Prompt B",
                    id6="bbbbbb",
                    status="draft",
                    set="set2",
                    order=2,
                    when="2026-09-01",
                    text_only=True,
                )
            )
            os.utime(prompts_dir, ns=(stat_before.st_atime_ns, stat_before.st_mtime_ns))

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertIsNotNone(lookup_b.path)
            self.assertEqual(lookup_b.path.name, art_b.name)

    def test_compound_route3_deep_directory_with_pinned_mtime(self) -> None:
        """Compound Route 3: deep directory addition with pinned directory mtime succeeds."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            deep_dir = (
                root / ".aw" / "records" / "research" / "assign1" / "docdir1" / "sub"
            )
            deep_dir.mkdir(parents=True)

            art_a = deep_dir / "20260901-set3-01-aaaaaa-research-a.md"
            art_a.write_text(
                RecordBuilder().research(
                    id6="aaaaaa", raw_fields={"Status": "draft"}, text_only=True
                )
            )

            lookup_a = _audit.find_artifact(root, "aaaaaa")
            self.assertIsNotNone(lookup_a.path)

            stat_before = deep_dir.stat()
            art_b = deep_dir / "20260901-set3-02-bbbbbb-research-b.md"
            art_b.write_text(
                RecordBuilder().research(
                    id6="bbbbbb", raw_fields={"Status": "draft"}, text_only=True
                )
            )
            os.utime(deep_dir, ns=(stat_before.st_atime_ns, stat_before.st_mtime_ns))

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertIsNotNone(lookup_b.path)
            self.assertEqual(lookup_b.path.name, art_b.name)


class TestArtifactAuditIndexCacheSqlite(unittest.TestCase):
    """SQLite-backed (meta/ + index.db) freshness, parity, supplementation, fallback, and AC-8 tests."""

    def _init_sqlite_repo(self, root: Path) -> None:
        (root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (root / ".aw" / "config" / "project.json").write_text(
            '{"metadata_schema": 2}\n', encoding="utf-8"
        )
        (root / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
        (root / ".aw" / "state").mkdir(parents=True, exist_ok=True)

    def _warm_cache(self, root: Path) -> None:
        ctx = _meta.legacy_context(root)
        _meta.query_record_files(project_context=ctx)
        self.assertTrue((root / ".aw" / "state" / "index.db").exists())

    def test_sqlite_route1_same_tick_addition_with_pinned_mtime(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True)

            art_a = pending_dir / "20260901-set1-01-aaaaaa-plan-a.ipd.md"
            art_a.write_text(
                RecordBuilder().plan(id6="aaaaaa", status="draft", text_only=True),
                encoding="utf-8",
            )
            self._warm_cache(root)
            self.assertEqual(_audit.find_artifact(root, "aaaaaa").path, art_a)

            stat_before = pending_dir.stat()
            art_b = pending_dir / "20260901-set1-02-bbbbbb-plan-b.ipd.md"
            art_b.write_text(
                RecordBuilder().plan(id6="bbbbbb", status="draft", text_only=True),
                encoding="utf-8",
            )
            os.utime(pending_dir, ns=(stat_before.st_atime_ns, stat_before.st_mtime_ns))

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertEqual(lookup_b.path, art_b)

    def test_sqlite_route2_prompt_library_addition_with_pinned_mtime(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            prompts_dir = root / ".aw" / "records" / "prompt-library"
            prompts_dir.mkdir(parents=True)

            art_a = prompts_dir / "20260901-set2-01-aaaaaa-prompt-a.md"
            art_a.write_text(
                RecordBuilder().plan(
                    title="Prompt A",
                    id6="aaaaaa",
                    status="draft",
                    set="set2",
                    order=1,
                    when="2026-09-01",
                    text_only=True,
                ),
                encoding="utf-8",
            )
            self._warm_cache(root)
            self.assertIsNotNone(_audit.find_artifact(root, "aaaaaa").path)

            stat_before = prompts_dir.stat()
            art_b = prompts_dir / "20260901-set2-02-bbbbbb-prompt-b.md"
            art_b.write_text(
                RecordBuilder().plan(
                    title="Prompt B",
                    id6="bbbbbb",
                    status="draft",
                    set="set2",
                    order=2,
                    when="2026-09-01",
                    text_only=True,
                ),
                encoding="utf-8",
            )
            os.utime(prompts_dir, ns=(stat_before.st_atime_ns, stat_before.st_mtime_ns))

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertIsNotNone(lookup_b.path)
            self.assertEqual(lookup_b.path.name, art_b.name)

    def test_sqlite_route3_deep_directory_addition_with_pinned_mtime(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            deep_dir = (
                root / ".aw" / "records" / "research" / "assign1" / "docdir1" / "sub"
            )
            deep_dir.mkdir(parents=True)

            art_a = deep_dir / "20260901-set3-01-aaaaaa-research-a.md"
            art_a.write_text(
                RecordBuilder().research(
                    id6="aaaaaa", raw_fields={"Status": "draft"}, text_only=True
                ),
                encoding="utf-8",
            )
            self._warm_cache(root)
            self.assertEqual(_audit.find_artifact(root, "aaaaaa").path, art_a)

            stat_before = deep_dir.stat()
            art_b = deep_dir / "20260901-set3-02-bbbbbb-research-b.md"
            art_b.write_text(
                RecordBuilder().research(
                    id6="bbbbbb", raw_fields={"Status": "draft"}, text_only=True
                ),
                encoding="utf-8",
            )
            os.utime(deep_dir, ns=(stat_before.st_atime_ns, stat_before.st_mtime_ns))

            lookup_b = _audit.find_artifact(root, "bbbbbb")
            self.assertEqual(lookup_b.path, art_b)

    def test_sqlite_add_delete_and_move_freshness(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            executed_dir = root / ".aw" / "records" / "plans" / "executed"
            pending_dir.mkdir(parents=True)
            executed_dir.mkdir(parents=True)

            art_a = pending_dir / "20260901-set1-01-aaaaaa-plan-a.ipd.md"
            art_a.write_text(
                RecordBuilder().plan(id6="aaaaaa", status="draft", text_only=True),
                encoding="utf-8",
            )
            self._warm_cache(root)
            idx1 = _audit.build_index(root)
            self.assertEqual(idx1.by_declared_id.get("aaaaaa"), [art_a])

            # Add
            art_b = pending_dir / "20260901-set1-02-bbbbbb-plan-b.ipd.md"
            art_b.write_text(
                RecordBuilder().plan(id6="bbbbbb", status="draft", text_only=True),
                encoding="utf-8",
            )
            idx2 = _audit.build_index(root)
            self.assertEqual(idx2.by_declared_id.get("bbbbbb"), [art_b])

            # Delete
            art_b.unlink()
            idx3 = _audit.build_index(root)
            self.assertNotIn("bbbbbb", idx3.by_declared_id)
            self.assertNotIn("bbbbbb", idx3.by_filename_id)
            self.assertNotIn(art_b, idx3.paths)

            # Move
            moved = executed_dir / art_a.name
            art_a.rename(moved)
            idx4 = _audit.build_index(root)
            self.assertNotIn(art_a, idx4.paths)
            self.assertIn(moved, idx4.paths)
            self.assertEqual(idx4.by_declared_id.get("aaaaaa"), [moved])
            self.assertEqual(_audit.find_artifact(root, "aaaaaa").path, moved)

    def test_sqlite_filename_only_separated_from_by_declared_id(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True)

            fn_only = pending_dir / "20260901-set1-01-66jod-jad66-fnonly.ipd.md"
            fn_only.write_text(
                "# Plan without declared id\n\n## Goal\n", encoding="utf-8"
            )
            self._warm_cache(root)

            idx = _audit.build_index(root, record_types=("plans",))
            self.assertIn(fn_only, idx.paths)
            self.assertNotIn("66jod-jad66", idx.by_declared_id)
            self.assertEqual(idx.by_filename_id.get("66jod-jad66"), [fn_only])

            lookup = _audit.find_artifact(root, "66jod-jad66", record_types=("plans",))
            self.assertEqual(lookup.path, fn_only)
            self.assertEqual(lookup.kind, "filename-id6")

    def test_sqlite_supplements_comms_other_and_prompts_untracked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            plans_dir = root / ".aw" / "records" / "plans" / "pending"
            comms_dir = root / ".aw" / "records" / "comms" / "shared" / "inbox"
            other_dir = root / ".aw" / "records" / "prompt-library"
            untracked_dir = root / ".aw" / "records" / "prompts" / "untracked"
            for d in (plans_dir, comms_dir, other_dir, untracked_dir):
                d.mkdir(parents=True)

            p_plan = plans_dir / "20260901-set1-01-11bab-bob11-plan.ipd.md"
            p_plan.write_text(
                RecordBuilder().plan(id6="11bab-bob11", status="draft", text_only=True),
                encoding="utf-8",
            )
            p_comms = comms_dir / "20260901-set1-01-22dad-dod22-msg.md"
            p_comms.write_text(
                RecordBuilder().plan(id6="22dad-dod22", status="draft", text_only=True),
                encoding="utf-8",
            )
            p_other = other_dir / "20260901-set1-01-33fub-fab33-lib.md"
            p_other.write_text(
                RecordBuilder().plan(id6="33fub-fab33", status="draft", text_only=True),
                encoding="utf-8",
            )
            p_untracked = (
                untracked_dir / "20260901-set1-01-44gig-gag44-handoff.prompt.md"
            )
            p_untracked.write_text(
                RecordBuilder().plan(id6="44gig-gag44", status="draft", text_only=True),
                encoding="utf-8",
            )

            self._warm_cache(root)
            idx_sql = _audit.build_index(root)
            idx_walk = _audit._build_index_from_walk(root)

            for id6 in ("11bab-bob11", "22dad-dod22", "33fub-fab33", "44gig-gag44"):
                self.assertIn(id6, idx_sql.by_declared_id)
                self.assertEqual(
                    idx_sql.by_declared_id[id6], idx_walk.by_declared_id[id6]
                )
            self.assertEqual(idx_sql.by_declared_id, idx_walk.by_declared_id)
            self.assertEqual(idx_sql.by_filename_id, idx_walk.by_filename_id)

    def test_sqlite_relative_repo_root_and_record_types_subset_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            plans_dir = root / ".aw" / "records" / "plans" / "pending"
            specs_dir = root / ".aw" / "records" / "specs" / "approved"
            plans_dir.mkdir(parents=True)
            specs_dir.mkdir(parents=True)

            p_plan = plans_dir / "20260901-set1-01-11bab-bob11-plan.ipd.md"
            p_plan.write_text(
                RecordBuilder().plan(id6="11bab-bob11", status="draft", text_only=True),
                encoding="utf-8",
            )
            p_spec = specs_dir / "20260901-set1-01-22dad-dod22-spec.spec.md"
            p_spec.write_text(
                "---\nid: 22dad-dod22\nstatus: approved\n---\n# Spec\n",
                encoding="utf-8",
            )
            self._warm_cache(root)

            orig_cwd = os.getcwd()
            os.chdir(root)
            try:
                rel_root = Path(".")
                idx_sql_all = _audit.build_index(rel_root)
                idx_walk_all = _audit._build_index_from_walk(rel_root)
                self.assertEqual(
                    idx_sql_all.by_declared_id, idx_walk_all.by_declared_id
                )
                self.assertEqual(
                    idx_sql_all.by_filename_id, idx_walk_all.by_filename_id
                )
                # Caller's relative Path('.') prefix is preserved for indexed paths.
                self.assertEqual(
                    idx_sql_all.by_declared_id["11bab-bob11"],
                    [
                        Path(
                            ".aw/records/plans/pending/20260901-set1-01-11bab-bob11-plan.ipd.md"
                        )
                    ],
                )

                idx_sql_sub = _audit.build_index(rel_root, record_types=("plans",))
                idx_walk_sub = _audit._build_index_from_walk(
                    rel_root, record_types=("plans",)
                )
                self.assertEqual(
                    idx_sql_sub.by_declared_id, idx_walk_sub.by_declared_id
                )
                self.assertEqual(
                    idx_sql_sub.by_filename_id, idx_walk_sub.by_filename_id
                )
                self.assertNotIn("22dad-dod22", idx_sql_sub.by_declared_id)
            finally:
                os.chdir(orig_cwd)

    def test_relative_dot_repo_root_does_not_leak_project_context_cache_across_chdir(
        self,
    ) -> None:
        from agent_workflows import project_context as _pc

        with tempfile.TemporaryDirectory() as td:
            root_a = Path(td) / "repo_a"
            root_b = Path(td) / "repo_b"
            for root, id6 in ((root_a, "11bab-bob11"), (root_b, "22dad-dod22")):
                root.mkdir(parents=True)
                self._init_sqlite_repo(root)
                plans_dir = root / ".aw" / "records" / "plans" / "pending"
                plans_dir.mkdir(parents=True)
                (plans_dir / f"20260901-set1-01-{id6}-plan.ipd.md").write_text(
                    RecordBuilder().plan(id6=id6, status="draft", text_only=True),
                    encoding="utf-8",
                )
                self._warm_cache(root)

            orig_cwd = os.getcwd()
            try:
                os.chdir(root_a)
                ctx_a = _pc.resolve_project_context(target_repo=".")
                idx_a = _audit._build_index_from_walk(Path("."))
                self.assertEqual(Path(ctx_a.target_repo).resolve(), root_a.resolve())
                self.assertIn("11bab-bob11", idx_a.by_declared_id)

                os.chdir(root_b)
                ctx_b = _pc.resolve_project_context(target_repo=".")
                idx_b = _audit._build_index_from_walk(Path("."))
                self.assertEqual(Path(ctx_b.target_repo).resolve(), root_b.resolve())
                self.assertIn("22dad-dod22", idx_b.by_declared_id)
                self.assertNotIn("11bab-bob11", idx_b.by_declared_id)
            finally:
                os.chdir(orig_cwd)

    def test_sqlite_traversal_overrides_fall_back_to_walk(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            plans_dir = root / ".aw" / "records" / "plans"
            shallow_plan = plans_dir / "20260901-set1-01-11bab-bob11-shallow.ipd.md"
            deep_dir = plans_dir / "pending" / "nested"
            ignored_dir = plans_dir / "tmp"
            deep_dir.mkdir(parents=True)
            ignored_dir.mkdir(parents=True)

            shallow_plan.write_text(
                RecordBuilder().plan(id6="11bab-bob11", status="draft", text_only=True),
                encoding="utf-8",
            )
            deep_plan = deep_dir / "20260901-set1-02-22dad-dod22-deep.ipd.md"
            deep_plan.write_text(
                RecordBuilder().plan(id6="22dad-dod22", status="draft", text_only=True),
                encoding="utf-8",
            )
            ignored_plan = ignored_dir / "20260901-set1-03-33fub-fab33-ignored.ipd.md"
            ignored_plan.write_text(
                RecordBuilder().plan(id6="33fub-fab33", status="draft", text_only=True),
                encoding="utf-8",
            )
            self._warm_cache(root)

            # Default SQLite path excludes tmp/ and includes nested/.
            idx_default = _audit.build_index(root, record_types=("plans",))
            self.assertIn("11bab-bob11", idx_default.by_declared_id)
            self.assertIn("22dad-dod22", idx_default.by_declared_id)
            self.assertNotIn("33fub-fab33", idx_default.by_declared_id)

            # include_ignored_dirs(True) falls back to walk and sees tmp/.
            with _sel.include_ignored_dirs(True):
                idx_inc = _audit.build_index(root, record_types=("plans",))
                self.assertIn("33fub-fab33", idx_inc.by_declared_id)

            # search_limits(max_depth=0) falls back to walk and excludes nested/.
            with _sel.search_limits(max_depth=0):
                idx_depth = _audit.build_index(root, record_types=("plans",))
                self.assertIn("11bab-bob11", idx_depth.by_declared_id)
                self.assertNotIn("22dad-dod22", idx_depth.by_declared_id)

    def test_sqlite_unmigrated_v1_metadata_schema_error_falls_back_to_walk(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".aw" / "config").mkdir(parents=True)
            (root / ".aw" / "config" / "project.json").write_text(
                '{"metadata_schema": 1}\n', encoding="utf-8"
            )
            state_dir = root / ".aw" / "state"
            state_dir.mkdir(parents=True)
            # Touch an index.db so the SQLite path is attempted and hits MetadataSchemaError.
            (state_dir / "index.db").write_bytes(b"")

            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True)
            plan = pending_dir / "20260901-set1-01-11bab-bob11-legacy.ipd.md"
            plan.write_text(
                RecordBuilder().plan(id6="11bab-bob11", status="draft", text_only=True),
                encoding="utf-8",
            )

            with self.assertRaises(MetadataSchemaError):
                _meta.query_record_files(project_context=_meta.legacy_context(root))

            idx = _audit.build_index(root, record_types=("plans",))
            self.assertEqual(idx.by_declared_id.get("11bab-bob11"), [plan])
            self.assertEqual(_audit.find_artifact(root, "11bab-bob11").path, plan)

    def test_sqlite_ac8_disposability_deleting_index_db_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_sqlite_repo(root)
            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True)

            p1 = pending_dir / "20260901-set1-01-11bab-bob11-one.ipd.md"
            p2 = pending_dir / "20260901-set1-02-22dad-dod22-two.ipd.md"
            p3 = pending_dir / "20260901-set1-03-33fub-fab33-fnonly.ipd.md"
            p1.write_text(
                RecordBuilder().plan(id6="11bab-bob11", status="draft", text_only=True),
                encoding="utf-8",
            )
            p2.write_text(
                RecordBuilder().plan(id6="11bab-bob11", status="draft", text_only=True),
                encoding="utf-8",
            )
            p3.write_text("# Filename-only plan\n\n## Goal\n", encoding="utf-8")

            self._warm_cache(root)
            db_file = root / ".aw" / "state" / "index.db"
            self.assertTrue(db_file.exists())

            idx_with_db = _audit.build_index(root)
            find_col_with_db = _audit.find_artifact(root, "11bab-bob11")
            find_fn_with_db = _audit.find_artifact(root, "33fub-fab33")

            # Delete .aw/state/index.db and verify identical answers (AC-8).
            db_file.unlink()
            self.assertFalse(db_file.exists())

            idx_without_db = _audit.build_index(root)
            find_col_without_db = _audit.find_artifact(root, "11bab-bob11")
            find_fn_without_db = _audit.find_artifact(root, "33fub-fab33")

            self.assertEqual(idx_with_db.by_declared_id, idx_without_db.by_declared_id)
            self.assertEqual(idx_with_db.by_filename_id, idx_without_db.by_filename_id)
            self.assertEqual(find_col_with_db, find_col_without_db)
            self.assertEqual(find_fn_with_db, find_fn_without_db)
            self.assertFalse(db_file.exists())

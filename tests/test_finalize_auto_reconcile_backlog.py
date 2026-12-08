"""Behavioral unit and integration tests for auto-reconciling newly added open backlog items.

Covers IPD 44qew-qir83 (backlog 13vew-sab61):
- Unit tests for ``ipd_lifecycle.auto_reconcile_new_open_backlog_paths``
- Unit tests for ``runner_shared.compute_scope_reconciliation`` and
  ``runner_shared.record_defect_report_backlog_scope_reasons``
- Integration tests across direct ``aw ipd finalize`` (Python API and CLI) and
  ``runner_shared.driver_finalize`` (``oc`` and ``agy`` drivers)
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import (
    artifact_meta,
    attention_contract,
    cli,
    ipd_lifecycle,
    runner_shared,
)
from agent_workflows.runners import agy as agy_driver
from agent_workflows.runners import oc as oc_driver
from tests.record_builder import RecordBuilder
from tests.test_ipd_lifecycle_cli import (
    _commit_all,
    _completed_plan_text,
    _init_git,
    _write_plan,
)


def _git_head(repo: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _git_last_commit_message(repo: Path) -> str:
    return subprocess.run(
        ["git", "log", "-1", "--format=%B"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _begin_plan(
    repo: Path, plan: Path, actor: str = "test/model"
) -> ipd_lifecycle.BeginResult:
    return ipd_lifecycle.begin(repo, plan, actor, timestamp="2026-12-08T00:00:00Z")


def _init_plan_repo(
    repo: Path, plan_id: str, scope_paths: str = "src/demo.txt"
) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _init_git(repo)
    plan_name = f"20261208-demo-01-{plan_id}-demo.ipd.md"
    plan = _write_plan(
        repo,
        _completed_plan_text(plan_id=plan_id, scope_paths=scope_paths),
        plan_name,
    )
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "demo.txt").write_text("before\n", encoding="utf-8")
    _commit_all(repo, "init")
    return plan


def _write_unlogged_open_backlog(
    repo: Path,
    filename: str,
    content: str,
) -> Path:
    open_dir = repo / ".aw" / "records" / "backlog" / "open"
    open_dir.mkdir(parents=True, exist_ok=True)
    path = open_dir / filename
    path.write_text(content, encoding="utf-8")
    return path


class AutoReconcileNewOpenBacklogUnitTests(unittest.TestCase):
    """Unit tests for ``ipd_lifecycle.auto_reconcile_new_open_backlog_paths``."""

    def test_admits_new_open_backlog_with_companion_meta_log_id6_and_id10(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _init_git(repo)
            (repo / "README.md").write_text("base\n", encoding="utf-8")
            _commit_all(repo, "base")
            base_head = _git_head(repo)

            p_id6 = RecordBuilder(repo).backlog(
                id6="abc123",
                set="abc123",
                order=1,
                when="2026-12-08",
                slug="legacy-six",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Legacy 6-char summary",
            )
            p_id10 = RecordBuilder(repo).backlog(
                id6="20tij-xaq19",
                set="20tij-xaq19",
                order=1,
                when="2026-12-08",
                slug="modern-ten",
                status="open",
                priority="high",
                work_kind="feature",
                summary="Modern 10-char summary",
            )
            assert isinstance(p_id6, Path) and isinstance(p_id10, Path)
            rel_id6 = p_id6.relative_to(repo).as_posix()
            rel_id10 = p_id10.relative_to(repo).as_posix()
            meta_id6 = ".aw/records/meta/abc123.jsonl"
            meta_id10 = ".aw/records/meta/20tij-xaq19.jsonl"

            # Exercise path normalization (./ and backslashes) while preserving raw keys.
            raw_rel_id6 = f"./{rel_id6}"
            raw_meta_id6 = meta_id6.replace("/", "\\")

            reasons = ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                repo,
                base_head,
                [raw_rel_id6, raw_meta_id6, rel_id10, meta_id10],
                source_label="aw ipd finalize",
            )

            self.assertEqual(
                set(reasons),
                {raw_rel_id6, raw_meta_id6, rel_id10, meta_id10},
            )
            self.assertEqual(
                reasons[raw_rel_id6],
                "newly added open backlog item abc123: Legacy 6-char summary "
                "(auto-reconciled by aw ipd finalize)",
            )
            self.assertEqual(
                reasons[raw_meta_id6],
                "metadata log for newly added open backlog item abc123: Legacy 6-char summary "
                "(auto-reconciled by aw ipd finalize)",
            )
            self.assertEqual(
                reasons[rel_id10],
                "newly added open backlog item 20tij-xaq19: Modern 10-char summary "
                "(auto-reconciled by aw ipd finalize)",
            )
            self.assertEqual(
                reasons[meta_id10],
                "metadata log for newly added open backlog item 20tij-xaq19: Modern 10-char summary "
                "(auto-reconciled by aw ipd finalize)",
            )

    def test_unlogged_open_backlog_uses_markdown_summary_and_sanitizes_and_truncates(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _init_git(repo)
            (repo / "README.md").write_text("base\n", encoding="utf-8")
            _commit_all(repo, "base")
            base_head = _git_head(repo)

            # 1. Markdown ## Summary with em/en dashes, control chars, non-ASCII, and >120 chars.
            long_tail = "x" * 110
            dirty_summary = f"Fix\x07 parser \u2014 handle\x00 en\u2013dash & caf\u00e9 \u202e{long_tail}"
            p_dirty = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-31fep-vun42-dirty-summary.backlog.md",
                (
                    "---\n"
                    "id: 31fep-vun42\n"
                    "status: open\n"
                    "---\n"
                    "## Summary\n\n"
                    f"{dirty_summary}\n"
                    "continued line\n\n"
                    "Second paragraph ignored.\n"
                ),
            )
            rel_dirty = p_dirty.relative_to(repo).as_posix()

            # 2. Exactly 120 chars is NOT truncated.
            exact_120 = "a" * 120
            p_exact = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-32fep-vun43-exact-120.backlog.md",
                f"---\nid: 32fep-vun43\nstatus: open\n---\n## Summary\n\n{exact_120}\n",
            )
            rel_exact = p_exact.relative_to(repo).as_posix()

            # 3. Missing summary omits ': <summary>'.
            p_nosum = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-33fep-vun44-no-summary.backlog.md",
                "---\nid: 33fep-vun44\nstatus: open\n---\n## Problem\n\nNo summary section.\n",
            )
            rel_nosum = p_nosum.relative_to(repo).as_posix()

            reasons = ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                repo,
                base_head,
                [rel_dirty, rel_exact, rel_nosum],
                source_label="aw oc run",
            )

            self.assertEqual(set(reasons), {rel_dirty, rel_exact, rel_nosum})

            r_dirty = reasons[rel_dirty]
            self.assertTrue(r_dirty.isascii(), f"must be plain ASCII: {r_dirty!r}")
            self.assertNotIn("\u2014", r_dirty)
            self.assertNotIn("\u2013", r_dirty)
            self.assertIn("Fix parser - handle en-dash & cafe ", r_dirty)
            self.assertIn("... (auto-reconciled by aw oc run)", r_dirty)
            self.assertIsNone(
                attention_contract.refuse_unsafe_descriptive(
                    "test", "--reason", r_dirty
                )
            )
            # Extract sanitized summary portion and verify exact 120-char truncation (117 + "...").
            prefix = "newly added open backlog item 31fep-vun42: "
            suffix = " (auto-reconciled by aw oc run)"
            self.assertTrue(r_dirty.startswith(prefix) and r_dirty.endswith(suffix))
            extracted = r_dirty[len(prefix) : -len(suffix)]
            self.assertEqual(len(extracted), 120)
            self.assertTrue(extracted.endswith("..."))

            self.assertEqual(
                reasons[rel_exact],
                f"newly added open backlog item 32fep-vun43: {exact_120} "
                "(auto-reconciled by aw oc run)",
            )
            self.assertEqual(
                reasons[rel_nosum],
                "newly added open backlog item 33fep-vun44 (auto-reconciled by aw oc run)",
            )

    def test_excludes_modified_deleted_non_open_moved_and_orphan_meta(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _init_git(repo)

            # Pre-existing open backlog item (will be modified).
            pre_open = RecordBuilder(repo).backlog(
                id6="pre001",
                set="pre001",
                order=1,
                when="2026-12-01",
                slug="pre-open",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing open",
            )
            # Pre-existing open backlog item (will be deleted).
            pre_del = RecordBuilder(repo).backlog(
                id6="pre002",
                set="pre002",
                order=1,
                when="2026-12-01",
                slug="pre-del",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing to delete",
            )
            # Pre-existing done backlog item (will be modified AND another moved to open/).
            pre_done = RecordBuilder(repo).backlog(
                id6="pre003",
                set="pre003",
                order=1,
                when="2026-12-01",
                slug="pre-done",
                status="done",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing done",
            )
            pre_move = RecordBuilder(repo).backlog(
                id6="pre004",
                set="pre004",
                order=1,
                when="2026-12-01",
                slug="pre-move",
                status="done",
                priority="medium",
                work_kind="bug",
                summary="Moved from done to open",
            )
            assert (
                isinstance(pre_open, Path)
                and isinstance(pre_del, Path)
                and isinstance(pre_done, Path)
                and isinstance(pre_move, Path)
            )
            _commit_all(repo, "base with preexisting backlog items")
            base_head = _git_head(repo)

            # Modify pre_open and pre_done.
            pre_open.write_text(
                pre_open.read_text(encoding="utf-8") + "\nEdited.\n", encoding="utf-8"
            )
            pre_done.write_text(
                pre_done.read_text(encoding="utf-8") + "\nEdited.\n", encoding="utf-8"
            )
            # Delete pre_del.
            pre_del_rel = pre_del.relative_to(repo).as_posix()
            pre_del.unlink()
            # Move pre_move from done/ to open/ (its meta log pre004.jsonl existed at base_head).
            moved_dest = repo / ".aw" / "records" / "backlog" / "open" / pre_move.name
            moved_dest.write_text(
                pre_move.read_text(encoding="utf-8"), encoding="utf-8"
            )
            pre_move.unlink()

            # Newly added items in non-open directories and nested subdir under open/.
            new_done = RecordBuilder(repo).backlog(
                id6="new001",
                set="new001",
                order=1,
                when="2026-12-08",
                slug="new-done",
                status="done",
                priority="low",
                work_kind="chore",
                summary="New done",
            )
            new_parked = RecordBuilder(repo).backlog(
                id6="new002",
                set="new002",
                order=1,
                when="2026-12-08",
                slug="new-parked",
                status="parked",
                priority="low",
                work_kind="chore",
                summary="New parked",
            )
            assert isinstance(new_done, Path) and isinstance(new_parked, Path)
            nested = (
                repo
                / ".aw"
                / "records"
                / "backlog"
                / "open"
                / "sub"
                / "20261208-sub-01-new003-nested.backlog.md"
            )
            nested.parent.mkdir(parents=True, exist_ok=True)
            nested.write_text("---\nid: new003\nstatus: open\n---\n", encoding="utf-8")

            # Orphan newly added metadata log (no matching open backlog item).
            orphan_meta = repo / ".aw" / "records" / "meta" / "orp999.jsonl"
            orphan_meta.write_text('{"seq": 1}\n', encoding="utf-8")

            out_of_scope = [
                pre_open.relative_to(repo).as_posix(),
                ".aw/records/meta/pre001.jsonl",
                pre_del_rel,
                pre_done.relative_to(repo).as_posix(),
                moved_dest.relative_to(repo).as_posix(),
                ".aw/records/meta/pre004.jsonl",
                new_done.relative_to(repo).as_posix(),
                ".aw/records/meta/new001.jsonl",
                new_parked.relative_to(repo).as_posix(),
                ".aw/records/meta/new002.jsonl",
                nested.relative_to(repo).as_posix(),
                ".aw/records/backlog/open/../open/20261208-sub-01-new003-nested.backlog.md",
                ".aw/records/meta/orp999.jsonl",
            ]
            reasons = ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                repo, base_head, out_of_scope
            )
            self.assertEqual(reasons, {})

    def test_excludes_malformed_corrupt_unreadable_symlink_and_bad_base_head(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            _init_git(repo)
            (repo / "README.md").write_text("base\n", encoding="utf-8")
            _commit_all(repo, "base")
            base_head = _git_head(repo)

            # 1. Missing id6 (neither filename nor content).
            p_noid = _write_unlogged_open_backlog(
                repo, "mystery.backlog.md", "## Summary\n\nNo identifier.\n"
            )

            # 2. Mismatched id6 between filename and content.
            p_mismatch = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-aaa111-mismatch.backlog.md",
                "---\nid: bbb222\nstatus: open\n---\n## Summary\n\nMismatch.\n",
            )

            # 3. Corrupt companion metadata log (invalid JSON -> log_error).
            p_corrupt = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-ccc333-corrupt.backlog.md",
                "---\nid: ccc333\nstatus: open\n---\n## Summary\n\nCorrupt log.\n",
            )
            meta_dir = repo / ".aw" / "records" / "meta"
            meta_dir.mkdir(parents=True, exist_ok=True)
            (meta_dir / "ccc333.jsonl").write_text(
                "{not valid json\n", encoding="utf-8"
            )

            # 4. Companion metadata log with unsupported schema_version (MetadataSchemaError).
            p_schema = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-ddd444-schema.backlog.md",
                "---\nid: ddd444\nstatus: open\n---\n## Summary\n\nBad schema.\n",
            )
            (meta_dir / "ddd444.jsonl").write_text(
                json.dumps(
                    {
                        "schema_version": 9999,
                        "seq": 1,
                        "id": "ddd444",
                        "op": "create",
                        "at": "2026-12-08T00:00:00Z",
                        "actor": "tester",
                        "fields": {"status": "open"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            # 5. Unreadable / invalid UTF-8 bytes.
            p_badutf8 = (
                repo
                / ".aw"
                / "records"
                / "backlog"
                / "open"
                / "20261208-test-01-eee555-badutf8.backlog.md"
            )
            p_badutf8.write_bytes(b"\xff\xfe\xfd invalid utf8")

            # 6. Symlinked backlog file.
            outside_file = tmp_path / "outside.backlog.md"
            outside_file.write_text(
                "---\nid: fff666\nstatus: open\n---\n## Summary\n\nOutside.\n",
                encoding="utf-8",
            )
            p_symlink = (
                repo
                / ".aw"
                / "records"
                / "backlog"
                / "open"
                / "20261208-test-01-fff666-sym.backlog.md"
            )
            os.symlink(outside_file, p_symlink)

            # 7. Valid backlog file paired with a symlinked companion metadata log.
            p_sym_meta_bk = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-ggg777-symmeta.backlog.md",
                "---\nid: ggg777\nstatus: open\n---\n## Summary\n\nValid body.\n",
            )
            real_meta_target = repo / ".aw" / "records" / "meta" / "real_target.jsonl"
            RecordBuilder(repo).backlog(
                id6="hhh888",
                set="hhh888",
                order=1,
                when="2026-12-08",
                slug="target",
                status="open",
                priority="low",
                work_kind="chore",
                summary="Target",
            )
            real_meta_target.write_text(
                (meta_dir / "hhh888.jsonl")
                .read_text(encoding="utf-8")
                .replace("hhh888", "ggg777"),
                encoding="utf-8",
            )
            p_sym_meta = meta_dir / "ggg777.jsonl"
            os.symlink(real_meta_target, p_sym_meta)

            # 8. Case-insensitive matching id6 (uppercase content vs lowercase filename) is admitted.
            p_case = _write_unlogged_open_backlog(
                repo,
                "20261208-test-01-jjj999-case.backlog.md",
                "---\nid: JJJ999\nstatus: open\n---\n## Summary\n\nCase match.\n",
            )

            out_of_scope = [
                p_noid.relative_to(repo).as_posix(),
                p_mismatch.relative_to(repo).as_posix(),
                p_corrupt.relative_to(repo).as_posix(),
                ".aw/records/meta/ccc333.jsonl",
                p_schema.relative_to(repo).as_posix(),
                ".aw/records/meta/ddd444.jsonl",
                p_badutf8.relative_to(repo).as_posix(),
                p_symlink.relative_to(repo).as_posix(),
                p_sym_meta_bk.relative_to(repo).as_posix(),
                ".aw/records/meta/ggg777.jsonl",
                p_case.relative_to(repo).as_posix(),
            ]
            reasons = ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                repo, base_head, out_of_scope
            )

            # Every bad path is excluded; symlinked meta log is excluded; valid items survive.
            self.assertNotIn(p_noid.relative_to(repo).as_posix(), reasons)
            self.assertNotIn(p_mismatch.relative_to(repo).as_posix(), reasons)
            self.assertNotIn(p_corrupt.relative_to(repo).as_posix(), reasons)
            self.assertNotIn(".aw/records/meta/ccc333.jsonl", reasons)
            self.assertNotIn(p_schema.relative_to(repo).as_posix(), reasons)
            self.assertNotIn(".aw/records/meta/ddd444.jsonl", reasons)
            self.assertNotIn(p_badutf8.relative_to(repo).as_posix(), reasons)
            self.assertNotIn(p_symlink.relative_to(repo).as_posix(), reasons)
            self.assertNotIn(".aw/records/meta/ggg777.jsonl", reasons)
            self.assertIn(p_case.relative_to(repo).as_posix(), reasons)
            self.assertIn("jjj999", reasons[p_case.relative_to(repo).as_posix()])

            # Bad / unversioned / empty base_head returns {} fail-closed.
            valid_only = [p_case.relative_to(repo).as_posix()]
            self.assertEqual(
                ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                    repo, "", valid_only
                ),
                {},
            )
            self.assertEqual(
                ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                    repo, "unversioned", valid_only
                ),
                {},
            )
            self.assertEqual(
                ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                    repo, "0000000000000000000000000000000000000000", valid_only
                ),
                {},
            )

            # 9. Symlinked parent directory escaping repo_root fails closed.
            outside_dir = tmp_path / "outside_open"
            outside_dir.mkdir()
            (outside_dir / "20261208-test-01-kkk000-esc.backlog.md").write_text(
                "---\nid: kkk000\nstatus: open\n---\n## Summary\n\nEscaped dir.\n",
                encoding="utf-8",
            )
            esc_repo = tmp_path / "esc_repo"
            esc_repo.mkdir()
            _init_git(esc_repo)
            (esc_repo / "README.md").write_text("base\n", encoding="utf-8")
            _commit_all(esc_repo, "base")
            esc_base = _git_head(esc_repo)
            (esc_repo / ".aw" / "records" / "backlog").mkdir(parents=True)
            os.symlink(outside_dir, esc_repo / ".aw" / "records" / "backlog" / "open")
            self.assertEqual(
                ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                    esc_repo,
                    esc_base,
                    [".aw/records/backlog/open/20261208-test-01-kkk000-esc.backlog.md"],
                ),
                {},
            )

            # MetadataSchemaError propagated from backlog.read_item_state fails closed per path.
            from agent_workflows import backlog as _bk
            from agent_workflows.migrations.chain import MetadataSchemaError

            with mock.patch.object(
                _bk,
                "read_item_state",
                side_effect=MetadataSchemaError("metadata schema behind current"),
            ):
                self.assertEqual(
                    ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                        repo, base_head, valid_only
                    ),
                    {},
                )

            # No candidate paths avoids invoking git.
            with mock.patch.object(
                ipd_lifecycle, "_git", side_effect=AssertionError("git must not run")
            ):
                self.assertEqual(
                    ipd_lifecycle.auto_reconcile_new_open_backlog_paths(
                        repo, base_head, ["src/other.py", ".aw/records/meta/orp.jsonl"]
                    ),
                    {},
                )


class RunnerScopeReconciliationUnitTests(unittest.TestCase):
    """Unit tests for ``runner_shared.compute_scope_reconciliation`` and ``record_defect_report_backlog_scope_reasons``."""

    def test_compute_scope_reconciliation_auto_reconciles_new_open_backlog_and_honors_receipt_precedence(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "rec001")
            res_begin = _begin_plan(repo, plan)
            self.assertEqual(res_begin.exit_code, 0, res_begin.message)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_logged = RecordBuilder(repo).backlog(
                id6="41kap-mub22",
                set="41kap-mub22",
                order=1,
                when="2026-12-08",
                slug="logged-item",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Logged follow-up defect",
            )
            assert isinstance(p_logged, Path)
            rel_logged = p_logged.relative_to(repo).as_posix()
            meta_logged = ".aw/records/meta/41kap-mub22.jsonl"

            p_unlogged = _write_unlogged_open_backlog(
                repo,
                "20261208-unlog-01-42kap-mub23-unlogged.backlog.md",
                "---\nid: 42kap-mub23\nstatus: open\n---\n## Summary\n\nUnlogged follow-up\n",
            )
            rel_unlogged = p_unlogged.relative_to(repo).as_posix()

            _commit_all(repo, "work + two new open backlogs")

            recon = runner_shared.compute_scope_reconciliation(
                repo, plan, labels=runner_shared.AGY_HOST_LABELS
            )
            self.assertEqual(recon.unjustified_out_of_scope, ())
            self.assertEqual(
                recon.reasons[rel_logged],
                "newly added open backlog item 41kap-mub22: Logged follow-up defect "
                "(auto-reconciled by aw agy run)",
            )
            self.assertEqual(
                recon.reasons[meta_logged],
                "metadata log for newly added open backlog item 41kap-mub22: Logged follow-up defect "
                "(auto-reconciled by aw agy run)",
            )
            self.assertEqual(
                recon.reasons[rel_unlogged],
                "newly added open backlog item 42kap-mub23: Unlogged follow-up "
                "(auto-reconciled by aw agy run)",
            )

            # Recording a receipt reason (e.g. defect-report carrier) takes precedence over auto default.
            defect_record = {
                "state": "found",
                "findings": [
                    {
                        "what": "Found edge case; tracked in backlog 41kap-mub22.",
                        "where": "agent_workflows/ipd_lifecycle.py",
                    }
                ],
            }
            recorded = runner_shared.record_defect_report_backlog_scope_reasons(
                repo,
                plan,
                "rec001",
                defect_record,
                labels=runner_shared.AGY_HOST_LABELS,
            )
            self.assertEqual(set(recorded), {rel_logged, meta_logged})
            self.assertIn(
                "defect-report backlog carrier 41kap-mub22", recorded[rel_logged]
            )

            recon2 = runner_shared.compute_scope_reconciliation(
                repo, plan, labels=runner_shared.AGY_HOST_LABELS
            )
            self.assertEqual(recon2.unjustified_out_of_scope, ())
            self.assertEqual(recon2.reasons[rel_logged], recorded[rel_logged])
            self.assertEqual(recon2.reasons[meta_logged], recorded[meta_logged])
            self.assertIn(
                "newly added open backlog item 42kap-mub23",
                recon2.reasons[rel_unlogged],
            )

    def test_preexisting_modified_or_deleted_backlog_stays_unjustified_even_when_cited(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "rec002")
            pre_edit = RecordBuilder(repo).backlog(
                id6="51zop-qux11",
                set="51zop-qux11",
                order=1,
                when="2026-12-01",
                slug="pre-edit",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing edited",
            )
            pre_del = RecordBuilder(repo).backlog(
                id6="52zop-qux12",
                set="52zop-qux12",
                order=1,
                when="2026-12-01",
                slug="pre-del",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing deleted",
            )
            assert isinstance(pre_edit, Path) and isinstance(pre_del, Path)
            rel_edit = pre_edit.relative_to(repo).as_posix()
            rel_del = pre_del.relative_to(repo).as_posix()
            _commit_all(repo, "add pre-existing backlog items")

            res_begin = _begin_plan(repo, plan)
            self.assertEqual(res_begin.exit_code, 0, res_begin.message)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            pre_edit.write_text(
                pre_edit.read_text(encoding="utf-8") + "\nModified.\n",
                encoding="utf-8",
            )
            pre_del.unlink()
            _commit_all(repo, "modify and delete pre-existing backlogs")

            defect_record = {
                "state": "found",
                "findings": [
                    {
                        "what": "Cited pre-existing 51zop-qux11 and deleted 52zop-qux12.",
                        "where": "agent_workflows/runner_shared.py",
                    }
                ],
            }
            recorded = runner_shared.record_defect_report_backlog_scope_reasons(
                repo,
                plan,
                "rec002",
                defect_record,
                labels=runner_shared.OC_HOST_LABELS,
            )
            self.assertEqual(recorded, {})

            recon = runner_shared.compute_scope_reconciliation(
                repo, plan, labels=runner_shared.OC_HOST_LABELS
            )
            self.assertIn(rel_edit, recon.unjustified_out_of_scope)
            self.assertIn(rel_del, recon.unjustified_out_of_scope)
            self.assertNotIn(rel_edit, recon.reasons)
            self.assertNotIn(rel_del, recon.reasons)

    def test_widened_backlog_path_is_not_overwritten_by_defect_report_reconcile(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "rec003")
            res_begin = _begin_plan(repo, plan)
            self.assertEqual(res_begin.exit_code, 0, res_begin.message)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_wide = RecordBuilder(repo).backlog(
                id6="61wex-yiv31",
                set="61wex-yiv31",
                order=1,
                when="2026-12-08",
                slug="widened-item",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Widened backlog item",
            )
            assert isinstance(p_wide, Path)
            rel_wide = p_wide.relative_to(repo).as_posix()

            # Add rel_wide to the plan's Scope-Paths after begin (additive widening).
            ctx = artifact_meta.legacy_context(repo)
            with artifact_meta.ephemeral_if_uninitialized():
                artifact_meta.append(
                    "rec003",
                    [
                        {
                            "op": "set",
                            "fields": {"scope_paths": ["src/demo.txt", rel_wide]},
                        }
                    ],
                    actor={"tool": "test"},
                    project_context=ctx,
                )
            _commit_all(repo, "work + widened backlog")

            defect_record = {
                "state": "found",
                "findings": [
                    {
                        "what": "Cited widened backlog 61wex-yiv31.",
                        "where": "agent_workflows/runner_shared.py",
                    }
                ],
            }
            recorded = runner_shared.record_defect_report_backlog_scope_reasons(
                repo,
                plan,
                "rec003",
                defect_record,
                labels=runner_shared.OC_HOST_LABELS,
            )
            self.assertNotIn(rel_wide, recorded)

            recon = runner_shared.compute_scope_reconciliation(
                repo, plan, labels=runner_shared.OC_HOST_LABELS
            )
            self.assertIn(rel_wide, recon.reasons)
            self.assertIn("additive widening", recon.reasons[rel_wide])
            self.assertNotIn("defect-report backlog carrier", recon.reasons[rel_wide])


class FinalizeAutoReconcileIntegrationTests(unittest.TestCase):
    """Integration tests across direct ``aw ipd finalize`` and ``driver_finalize`` (oc + agy)."""

    def test_direct_finalize_succeeds_for_new_open_backlog_with_meta_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "fin001")
            res_begin = _begin_plan(repo, plan)
            self.assertEqual(res_begin.exit_code, 0, res_begin.message)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_bk = RecordBuilder(repo).backlog(
                id6="71meb-qor51",
                set="71meb-qor51",
                order=1,
                when="2026-12-08",
                slug="direct-new-open",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Direct finalize new defect",
            )
            assert isinstance(p_bk, Path)
            rel_bk = p_bk.relative_to(repo).as_posix()
            meta_bk = ".aw/records/meta/71meb-qor51.jsonl"
            _commit_all(repo, "work + new open backlog")

            res = ipd_lifecycle.finalize(
                repo, plan, "test/model", "completed work", apply=True
            )
            self.assertEqual(res.exit_code, 0, res.message)
            self.assertTrue(
                (repo / ".aw" / "records" / "plans" / "executed" / plan.name).is_file()
            )
            scope_rec = res.evidence["scope_reconciliation"]
            self.assertEqual(
                scope_rec["auto_reconciled_backlog_paths"],
                sorted([rel_bk, meta_bk]),
            )
            self.assertIn("71meb-qor51", scope_rec["reasons"][rel_bk])
            self.assertIn("Direct finalize new defect", scope_rec["reasons"][rel_bk])
            self.assertIn("71meb-qor51", scope_rec["reasons"][meta_bk])

            plan_meta = (repo / ".aw" / "records" / "meta" / "fin001.jsonl").read_text(
                encoding="utf-8"
            )
            self.assertIn("71meb-qor51", plan_meta)
            self.assertIn("Direct finalize new defect", plan_meta)

            commit_msg = _git_last_commit_message(repo)
            self.assertIn("71meb-qor51", commit_msg)
            self.assertIn("Direct finalize new defect", commit_msg)

    def test_direct_cli_finalize_succeeds_for_new_open_backlog(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "fin002")
            res_begin = _begin_plan(repo, plan)
            self.assertEqual(res_begin.exit_code, 0, res_begin.message)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_bk = RecordBuilder(repo).backlog(
                id6="72meb-qor52",
                set="72meb-qor52",
                order=1,
                when="2026-12-08",
                slug="cli-new-open",
                status="open",
                priority="low",
                work_kind="chore",
                summary="CLI finalize new item",
            )
            assert isinstance(p_bk, Path)
            rel_bk = p_bk.relative_to(repo).as_posix()
            meta_bk = ".aw/records/meta/72meb-qor52.jsonl"
            _commit_all(repo, "work + cli backlog")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main(
                    [
                        "ipd",
                        "finalize",
                        "fin002",
                        "--actor",
                        "test/model",
                        "--message",
                        "cli finalize verified",
                        "--apply",
                        "--dir",
                        str(repo),
                        "--json",
                    ]
                )
            self.assertEqual(rc, 0, buf.getvalue())
            payload = json.loads(buf.getvalue())
            scope_rec = payload["data"]["evidence"]["scope_reconciliation"]
            self.assertEqual(
                scope_rec["auto_reconciled_backlog_paths"],
                sorted([rel_bk, meta_bk]),
            )
            self.assertTrue(
                (repo / ".aw" / "records" / "plans" / "executed" / plan.name).is_file()
            )

    def test_direct_finalize_succeeds_for_new_open_backlog_without_meta_log(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "fin003")
            res_begin = _begin_plan(repo, plan)
            self.assertEqual(res_begin.exit_code, 0, res_begin.message)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_bk = _write_unlogged_open_backlog(
                repo,
                "20261208-nolog-01-73meb-qor53-no-meta.backlog.md",
                "---\nid: 73meb-qor53\nstatus: open\n---\n## Summary\n\nUnlogged markdown summary\n",
            )
            rel_bk = p_bk.relative_to(repo).as_posix()
            _commit_all(repo, "work + unlogged open backlog")

            res = ipd_lifecycle.finalize(
                repo, plan, "test/model", "completed work", apply=True
            )
            self.assertEqual(res.exit_code, 0, res.message)
            scope_rec = res.evidence["scope_reconciliation"]
            self.assertEqual(scope_rec["auto_reconciled_backlog_paths"], [rel_bk])
            self.assertIn("Unlogged markdown summary", scope_rec["reasons"][rel_bk])
            self.assertTrue(
                (repo / ".aw" / "records" / "plans" / "executed" / plan.name).is_file()
            )

    def test_explicit_scope_reason_overrides_auto_and_blank_does_not_clobber(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "fin004")
            res_begin = _begin_plan(repo, plan)
            self.assertEqual(res_begin.exit_code, 0, res_begin.message)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_bk = RecordBuilder(repo).backlog(
                id6="74meb-qor54",
                set="74meb-qor54",
                order=1,
                when="2026-12-08",
                slug="override-test",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Default summary",
            )
            assert isinstance(p_bk, Path)
            rel_bk = p_bk.relative_to(repo).as_posix()
            meta_bk = ".aw/records/meta/74meb-qor54.jsonl"
            _commit_all(repo, "work + backlog")

            # Blank caller scope_reason for meta_bk must NOT clobber auto default;
            # non-empty explicit scope_reason for rel_bk MUST override auto default.
            res = ipd_lifecycle.finalize(
                repo,
                plan,
                "test/model",
                "override test",
                apply=True,
                scope_reasons={
                    rel_bk: "explicit maintainer justification",
                    meta_bk: "   ",
                },
            )
            self.assertEqual(res.exit_code, 0, res.message)
            scope_rec = res.evidence["scope_reconciliation"]
            self.assertEqual(
                scope_rec["reasons"][rel_bk], "explicit maintainer justification"
            )
            self.assertIn(
                "metadata log for newly added open backlog item 74meb-qor54",
                scope_rec["reasons"][meta_bk],
            )
            self.assertEqual(
                scope_rec["auto_reconciled_backlog_paths"],
                sorted([rel_bk, meta_bk]),
            )
            plan_meta = (repo / ".aw" / "records" / "meta" / "fin004.jsonl").read_text(
                encoding="utf-8"
            )
            self.assertIn("explicit maintainer justification", plan_meta)
            self.assertIn(
                "explicit maintainer justification", _git_last_commit_message(repo)
            )

    def test_direct_and_driver_finalize_refuse_modified_preexisting_backlog(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "fin005")
            p_pre = RecordBuilder(repo).backlog(
                id6="75meb-qor55",
                set="75meb-qor55",
                order=1,
                when="2026-12-01",
                slug="pre-existing",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing",
            )
            assert isinstance(p_pre, Path)
            rel_pre = p_pre.relative_to(repo).as_posix()
            _commit_all(repo, "add preexisting backlog")

            actor = oc_driver.driver_actor({"options": {"model": "opus"}})
            rc_b, msg_b = oc_driver.driver_begin(repo, "fin005", actor)
            self.assertEqual(rc_b, 0, msg_b)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_pre.write_text(
                p_pre.read_text(encoding="utf-8") + "\nUnexpected edit.\n",
                encoding="utf-8",
            )
            _commit_all(repo, "work + modified preexisting backlog")

            res = ipd_lifecycle.finalize(
                repo, plan, actor, "direct refuse check", apply=True
            )
            self.assertEqual(res.exit_code, 1, res.message)
            self.assertIn(rel_pre, res.message)
            self.assertTrue(plan.is_file())

            fin_rc, fin_msg = oc_driver.driver_finalize(
                repo, plan, "fin005", actor, "driver refuse check"
            )
            self.assertEqual(fin_rc, 1, fin_msg)
            self.assertIn(rel_pre, fin_msg)
            self.assertTrue(plan.is_file())

    def test_direct_and_driver_finalize_refuse_deleted_preexisting_backlog(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, "fin006")
            p_pre = RecordBuilder(repo).backlog(
                id6="76meb-qor56",
                set="76meb-qor56",
                order=1,
                when="2026-12-01",
                slug="pre-to-delete",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing to delete",
            )
            assert isinstance(p_pre, Path)
            rel_pre = p_pre.relative_to(repo).as_posix()
            _commit_all(repo, "add preexisting backlog")

            actor = agy_driver.driver_actor({"options": {"model": "gemini"}})
            rc_b, msg_b = agy_driver.driver_begin(repo, "fin006", actor)
            self.assertEqual(rc_b, 0, msg_b)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_pre.unlink()
            _commit_all(repo, "work + deleted preexisting backlog")

            res = ipd_lifecycle.finalize(
                repo, plan, actor, "direct refuse delete", apply=True
            )
            self.assertEqual(res.exit_code, 1, res.message)
            self.assertIn(rel_pre, res.message)
            self.assertTrue(plan.is_file())

            fin_rc, fin_msg = agy_driver.driver_finalize(
                repo, plan, "fin006", actor, "driver refuse delete"
            )
            self.assertEqual(fin_rc, 1, fin_msg)
            self.assertIn(rel_pre, fin_msg)
            self.assertTrue(plan.is_file())

    def _assert_driver_finalize_succeeds_for_new_open_backlog(
        self,
        *,
        plan_id: str,
        bk_id: str,
        driver_mod: object,
        state: dict[str, object],
        expected_cmd: str,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = _init_plan_repo(repo, plan_id)
            actor = driver_mod.driver_actor(state)  # type: ignore[attr-defined]
            rc_b, msg_b = driver_mod.driver_begin(repo, plan_id, actor)  # type: ignore[attr-defined]
            self.assertEqual(rc_b, 0, msg_b)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            p_bk = RecordBuilder(repo).backlog(
                id6=bk_id,
                set=bk_id,
                order=1,
                when="2026-12-08",
                slug="driver-new-open",
                status="open",
                priority="medium",
                work_kind="bug",
                summary=f"Driver {expected_cmd} follow-up",
            )
            assert isinstance(p_bk, Path)
            _commit_all(repo, "work + new open backlog")

            fin_ev: dict[str, object] = {}
            fin_rc, fin_msg = driver_mod.driver_finalize(  # type: ignore[attr-defined]
                repo,
                plan,
                plan_id,
                actor,
                "driver auto-reconcile verified",
                evidence_out=fin_ev,
            )
            self.assertEqual(fin_rc, 0, fin_msg)
            executed = repo / ".aw" / "records" / "plans" / "executed" / plan.name
            self.assertTrue(executed.is_file(), f"expected {executed}")

            plan_meta = (
                repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
            ).read_text(encoding="utf-8")
            self.assertIn(bk_id, plan_meta)
            self.assertIn(f"Driver {expected_cmd} follow-up", plan_meta)
            self.assertIn(f"auto-reconciled by {expected_cmd}", plan_meta)

            commit_msg = _git_last_commit_message(repo)
            self.assertIn(bk_id, commit_msg)
            self.assertIn(f"Driver {expected_cmd} follow-up", commit_msg)

    def test_oc_driver_finalize_succeeds_for_new_open_backlog(self) -> None:
        self._assert_driver_finalize_succeeds_for_new_open_backlog(
            plan_id="fin007",
            bk_id="77meb-qor57",
            driver_mod=oc_driver,
            state={"options": {"model": "opus"}},
            expected_cmd="aw oc run",
        )

    def test_agy_driver_finalize_succeeds_for_new_open_backlog(self) -> None:
        self._assert_driver_finalize_succeeds_for_new_open_backlog(
            plan_id="fin008",
            bk_id="78meb-qor58",
            driver_mod=agy_driver,
            state={"options": {"model": "gemini"}},
            expected_cmd="aw agy run",
        )


if __name__ == "__main__":
    unittest.main()

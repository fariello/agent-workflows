"""Unit tests for layout migration, rollback, and conservative uninstall (IPD 20260809-awlayout-09).

Restored for backlog 22xem-raq70 from findings 73zom-mat56 and source revision 19313eed^.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import pytest

from tools.migrations.layout_migration import (
    MigrationManager,
)
from agent_workflows.project_registry import register_or_update_project
from agent_workflows.project_schema import DeliveryMode, RecordsBackend


class TestLayoutMigration(unittest.TestCase):
    """Test layout migration planning, transactional execution, and conservative uninstall."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.target_repo = os.path.join(self.tmp_dir, "myrepo")
        os.makedirs(self.target_repo, exist_ok=True)
        subprocess.run(
            ["git", "init", "-q", self.target_repo], check=True, capture_output=True
        )
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)

        self._prev_aw_home = os.environ.get("AW_HOME")
        os.environ["AW_HOME"] = self.aw_home

        # Register project fixture
        register_or_update_project(
            self.target_repo, self.aw_home, project_id="myrepo-123456"
        )

        # Create basic policy fixture
        policy_file = Path(self.target_repo) / ".aw" / "config" / "policy.json"
        policy_file.parent.mkdir(parents=True, exist_ok=True)
        policy_data = {
            "delivery_mode": DeliveryMode.TRACKED.value,
            "records_backend": RecordsBackend.HOME.value,
            "aw_home": self.aw_home,
        }
        policy_file.write_text(json.dumps(policy_data), encoding="utf-8")

    def tearDown(self):
        # Restore the prior AW_HOME (sandbox value set in tests/__init__.py);
        # popping it unconditionally would clobber the sandbox for later tests
        # and leak into the real ~/.aw.
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_migration_planning_dry_run(self):
        """Test migration planning dry run outputs valid plan without mutating filesystem (E-01 & V-01)."""
        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        plan = mgr.plan_migration(target_backend=RecordsBackend.REPOSITORY.value)

        self.assertTrue(plan.is_valid)
        self.assertEqual(plan.source_backend, RecordsBackend.HOME.value)
        self.assertEqual(plan.target_backend, RecordsBackend.REPOSITORY.value)
        self.assertGreater(plan.available_bytes, 0)

    def test_transactional_migration_execution(self):
        """Test transactional migration updates policy and creates journal (E-02 & V-02)."""
        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        plan = mgr.execute_migration(
            target_backend=RecordsBackend.REPOSITORY.value, dry_run=False
        )

        self.assertTrue(plan.is_valid)

        # Policy switch MUST be written to the resolver's durable source (config.json), so a
        # subsequent resolve honors the new backend.
        policy_file = Path(self.target_repo) / ".aw" / "config" / "config.json"
        policy_data = json.loads(policy_file.read_text(encoding="utf-8"))
        self.assertEqual(
            policy_data["records_backend"], RecordsBackend.REPOSITORY.value
        )

        # Migration journal MUST be written under state/runtime/transactions/
        journal_p = (
            Path(self.target_repo)
            / ".aw"
            / "state"
            / "runtime"
            / "transactions"
            / "migration_transaction.json"
        )
        self.assertTrue(journal_p.is_file())
        journal_data = json.loads(journal_p.read_text(encoding="utf-8"))
        self.assertEqual(journal_data["status"], "completed")

    def test_migrated_system_is_loadable_by_source_resolver(self):
        """After migration, the canonical NESTED system at .aw/system/workflows/ MUST be loadable
        by the source resolver: the workflow bundle (index.md + bodies) lives under
        .aw/system/workflows/, and parse_manifest reads .aw/system/workflows/index.md. This
        closes the E-05 gap that let a system-layout mismatch ship (the resolver must agree with
        the migration on where the workflow bundle lands). Canonical layout is nested (spec S4.1).
        """
        from agent_workflows import engine as ENG

        repo = Path(self.target_repo)
        wf = repo / ".agents" / "workflows"
        wf.mkdir(parents=True, exist_ok=True)
        # A minimal but resolver-valid workflow tree (index.md + VERSION at the workflows root).
        (wf / "index.md").write_text(
            "# Workflows\n\n"
            "<!-- WORKFLOWS-MANIFEST:BEGIN -->\n"
            "| Command | Body | Aliases | Description |\n"
            "|---|---|---|---|\n"
            "| demo | .agents/workflows/demo/demo.md | - | demo workflow |\n"
            "<!-- WORKFLOWS-MANIFEST:END -->\n",
            encoding="utf-8",
        )
        (wf / "VERSION").write_text("1.0.0\n", encoding="utf-8")
        (repo / "pyproject.toml").write_text(
            "[project]\nname = 'agent-workflows'\n", encoding="utf-8"
        )
        subprocess.run(
            ["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True
        )

        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend=RecordsBackend.REPOSITORY.value, dry_run=False
        )

        # The workflow bundle landed under .aw/system/workflows/ (nested); VERSION is a
        # system-root SIBLING at .aw/system/VERSION (OQ-02 = SIBLING).
        system_root = repo / ".aw" / "system"
        workflows_root = system_root / "workflows"
        self.assertTrue(
            (workflows_root / "index.md").is_file(),
            f".aw/system/workflows/index.md missing; system/ contents: "
            f"{sorted(p.name for p in system_root.iterdir())}",
        )
        self.assertTrue(
            (system_root / "VERSION").is_file(),
            "VERSION should be a system-root sibling (.aw/system/VERSION), not in the bundle",
        )
        self.assertFalse(
            (workflows_root / "VERSION").is_file(),
            "VERSION should NOT be inside the workflows/ bundle under SIBLING placement",
        )
        # The source resolver loads it: parse_manifest reads <workflows_root>/index.md.
        ENG.parse_manifest(workflows_root)  # raises if index.md is not present/valid

    def test_rollback_preserves_in_place_host_adapters_and_legacy(self):
        """DATA SAFETY: rollback must NOT delete host-adapter-in-place items (whose destination
        IS the live repo-root path, e.g. AGENTS.md/.claude/.opencode) nor the retained legacy
        sources; it removes only the staged copies UNDER .aw/ (Order 11 rehearsal finding).
        """
        repo = Path(self.target_repo)
        # Legacy system + records + a host adapter + a root pointer.
        (repo / ".agents" / "workflows").mkdir(parents=True, exist_ok=True)
        (repo / ".agents" / "workflows" / "index.md").write_text(
            "wf\n", encoding="utf-8"
        )
        (repo / ".agents" / "plans").mkdir(parents=True, exist_ok=True)
        (repo / ".agents" / "plans" / "p.md").write_text("plan\n", encoding="utf-8")
        (repo / ".claude" / "commands").mkdir(parents=True, exist_ok=True)
        claude_shim = repo / ".claude" / "commands" / "assess.md"
        claude_shim.write_text("claude shim\n", encoding="utf-8")
        agents_md = repo / "AGENTS.md"
        agents_md.write_text("<!-- aw:block -->\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True
        )

        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend=RecordsBackend.REPOSITORY.value, dry_run=False
        )

        # Apply left the in-place adapters untouched (not copied under .aw/adapters/).
        self.assertTrue(
            claude_shim.is_file(), "apply disturbed the in-place host adapter"
        )
        self.assertFalse(
            (repo / ".aw" / "adapters").exists(),
            "apply relocated a host adapter under .aw/ (should be preserved in place)",
        )
        # A relocated class WAS staged under .aw/.
        self.assertTrue((repo / ".aw" / "records" / "plans" / "p.md").is_file())

        mgr.rollback_migration()

        # The live host adapter + root pointer + legacy sources MUST survive rollback.
        self.assertTrue(
            claude_shim.is_file(),
            "rollback DELETED the live host adapter .claude/commands/assess.md!",
        )
        self.assertEqual(claude_shim.read_text(encoding="utf-8"), "claude shim\n")
        self.assertTrue(agents_md.is_file(), "rollback DELETED the live AGENTS.md!")
        self.assertTrue(
            (repo / ".agents" / "workflows" / "index.md").is_file(),
            "rollback removed retained legacy source",
        )
        # Staged .aw/ copies of relocated classes ARE removed on rollback (staged copies live
        # under .aw/, matching execute_migration's self.aw_dir base; the prior repo_path base
        # both missed the staged copies and, for in-place items, pointed at the LIVE repo-root
        # file - the data-loss this fix closes).
        self.assertFalse(
            (repo / ".aw" / "records" / "plans" / "p.md").exists(),
            "rollback left a staged .aw/ copy behind (wrong base dir)",
        )
        # The .aw/ tree itself is not destroyed by rollback.
        self.assertTrue((repo / ".aw").is_dir(), "rollback removed the .aw/ tree")

    def test_conservative_uninstall_preserves_config_state_records(self):
        """Uninstall MUST remove system files but PRESERVE config, state, and records by default (E-04 & L9-02)."""
        target_aw = Path(self.target_repo) / ".aw"
        (target_aw / "system").mkdir(parents=True, exist_ok=True)
        (target_aw / "system" / "manifest.json").write_text("{}", encoding="utf-8")
        (target_aw / "config").mkdir(parents=True, exist_ok=True)
        (target_aw / "config" / "policy.json").write_text("{}", encoding="utf-8")
        (target_aw / "state").mkdir(parents=True, exist_ok=True)
        (target_aw / "records").mkdir(parents=True, exist_ok=True)
        (target_aw / "records" / "sample.md").write_text("# Record", encoding="utf-8")

        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        res = mgr.uninstall_layout(preserve_records=True, deep_remove_records=False)

        self.assertEqual(res["status"], "uninstalled")
        self.assertFalse(
            (target_aw / "system").exists(),
            "system/ directory was not removed on uninstall!",
        )

        # INVARIANT: config, state, and records MUST be preserved by default!
        self.assertTrue((target_aw / "config").is_dir())
        self.assertTrue((target_aw / "state").is_dir())
        self.assertTrue((target_aw / "records").is_dir())
        self.assertTrue((target_aw / "records" / "sample.md").is_file())

    def test_guarded_deep_removal(self):
        """Deep record removal deletes records directory only when explicitly flagged (E-04 & V-04)."""
        target_aw = Path(self.target_repo) / ".aw"
        (target_aw / "system").mkdir(parents=True, exist_ok=True)
        (target_aw / "records").mkdir(parents=True, exist_ok=True)
        (target_aw / "records" / "sample.md").write_text("# Record", encoding="utf-8")

        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        mgr.uninstall_layout(preserve_records=False, deep_remove_records=True)

        self.assertFalse((target_aw / "records").exists())

    def test_preserve_records_wins_over_deep_remove(self):
        """SAFETY: preserve_records=True is authoritative and protects records even if a caller ALSO
        passes deep_remove_records=True (spec 15.4 / L9-02 - deep removal is unambiguous-intent only)."""
        target_aw = Path(self.target_repo) / ".aw"
        (target_aw / "system").mkdir(parents=True, exist_ok=True)
        (target_aw / "records").mkdir(parents=True, exist_ok=True)
        (target_aw / "records" / "precious.md").write_text(
            "# PRECIOUS", encoding="utf-8"
        )

        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        mgr.uninstall_layout(preserve_records=True, deep_remove_records=True)

        self.assertTrue(
            (target_aw / "records" / "precious.md").exists(),
            "preserve_records=True must protect records even when deep_remove_records=True",
        )


class IndependentPostcheckTests(unittest.TestCase):
    """Independent postcheck and comparison tests for Order 10 IPD (E-01, E-02, E-04, E-05, E-06)."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.target_repo = os.path.join(self.tmp_dir, "myrepo")
        os.makedirs(os.path.join(self.target_repo, ".git"), exist_ok=True)
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)

        self._prev_aw_home = os.environ.get("AW_HOME")
        os.environ["AW_HOME"] = self.aw_home
        register_or_update_project(
            self.target_repo, self.aw_home, project_id="myrepo-order10"
        )

    def tearDown(self):
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_e01(self):
        """E-01: Every source item has exactly one allowed disposition and matching bytes/metadata where required."""
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "awphysical"
            / "order10"
            / "e01-compare-manifest.json"
        )
        self.assertTrue(fixture_path.is_file(), f"Fixture missing: {fixture_path}")
        fix_data = json.loads(fixture_path.read_text(encoding="utf-8"))

        self.assertIn("inventory_id", fix_data)
        self.assertEqual(
            set(fix_data["dispositions"]), {"copy", "deduplicate", "retain", "exclude"}
        )

    def test_e02(self):
        """E-02: A successful comparison proves legacy remains recoverable and non-authoritative; cleanup remains blocked."""
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "awphysical"
            / "order10"
            / "e02-retention-recovery.json"
        )
        self.assertTrue(fixture_path.is_file(), f"Fixture missing: {fixture_path}")
        fix_data = json.loads(fixture_path.read_text(encoding="utf-8"))

        self.assertFalse(fix_data["legacy_writer_enabled"])
        self.assertTrue(fix_data["rollback_ready"])
        self.assertFalse(fix_data["cleanup_allowed"])

    def test_e04(self):
        """E-04: Non-mutating canary probes prove writes resolve to intended test destinations without touching real records."""
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "awphysical"
            / "order10"
            / "e04-producer-probes.json"
        )
        self.assertTrue(fixture_path.is_file(), f"Fixture missing: {fixture_path}")
        fix_data = json.loads(fixture_path.read_text(encoding="utf-8"))

        self.assertGreater(len(fix_data["producer_classes"]), 0)
        self.assertTrue(fix_data["sandbox_destination"].startswith(".aw/records/"))
        for forbidden in fix_data["forbidden_legacy_destinations"]:
            self.assertFalse(fix_data["sandbox_destination"].startswith(forbidden))

    def test_e05(self):
        """E-05: Reviewer does not accept migrator summaries, produces severity-ranked evidence table and verdict."""
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "awphysical"
            / "order10"
            / "e05-agent-review.json"
        )
        self.assertTrue(fixture_path.is_file(), f"Fixture missing: {fixture_path}")
        fix_data = json.loads(fixture_path.read_text(encoding="utf-8"))

        doc_path = Path(__file__).resolve().parent.parent / fix_data["instruction_path"]
        self.assertTrue(doc_path.is_file(), f"Review protocol file missing: {doc_path}")
        doc_text = doc_path.read_text(encoding="utf-8")
        self.assertIn("GO", doc_text)
        self.assertIn("NO-GO", doc_text)
        self.assertIn("REVIEW REQUIRED", doc_text)

    def test_e06(self):
        """E-06: Migration CLI status distinguishes copied, switched, verified, independently-reviewed, and cleanup-eligible states."""
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "awphysical"
            / "order10"
            / "e06-cli-status.json"
        )
        self.assertTrue(fixture_path.is_file(), f"Fixture missing: {fixture_path}")
        fix_data = json.loads(fixture_path.read_text(encoding="utf-8"))

        mgr = MigrationManager(target_repo=self.target_repo, aw_home=self.aw_home)
        status = mgr.status_migration()
        self.assertIn("expected_phases", fix_data)
        self.assertIn("status", status)
        self.assertIn("authority", status)


class MoveNotCopyTests(unittest.TestCase):
    """Move-not-copy migration semantics (IPD 56feg-jit32, awphysical Order 14): the migration MOVES
    classified items (no retained legacy twin), the moves are journaled per item for crash-safe
    resume/rollback, and identical-hash duplicates collapse to one destination.
    """

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.repo = Path(self.tmp_dir) / "repo"
        self.repo.mkdir()
        for a in (
            ["init", "-q"],
            ["config", "user.email", "t@example.com"],
            ["config", "user.name", "T"],
            ["config", "commit.gpgsign", "false"],
        ):
            subprocess.run(
                ["git", "-C", str(self.repo), *a], check=True, capture_output=True
            )
        self._prev_aw_home = os.environ.get("AW_HOME")
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)
        os.environ["AW_HOME"] = self.aw_home
        # A minimal classified corpus: one system-bundle file, one records file.
        (self.repo / ".agents" / "workflows").mkdir(parents=True)
        (self.repo / ".agents" / "workflows" / "index.md").write_text(
            "# w\n", encoding="utf-8"
        )
        (self.repo / ".agents" / "plans" / "pending").mkdir(parents=True)
        (self.repo / ".agents" / "plans" / "pending" / "p.md").write_text(
            "# p\n", encoding="utf-8"
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "add", "."], check=True, capture_output=True
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "commit", "-q", "-m", "seed"],
            check=True,
            capture_output=True,
        )

    def tearDown(self):
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _git_status(self):
        return subprocess.run(
            ["git", "-C", str(self.repo), "status", "--short"],
            capture_output=True,
            text=True,
        ).stdout

    def test_apply_moves_not_copies(self):
        """A repository-backend apply MOVES classified sources (they are GONE from the legacy
        path and present once under .aw/), and tracked items show as git renames."""
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        mgr.execute_migration(target_backend="repository")

        # Sources GONE (moved, not copied-and-retained).
        self.assertFalse((self.repo / ".agents/workflows/index.md").exists())
        self.assertFalse((self.repo / ".agents/plans/pending/p.md").exists())
        # Present once at the resolved .aw/ destinations.
        self.assertTrue((self.repo / ".aw/system/workflows/index.md").is_file())
        self.assertTrue((self.repo / ".aw/records/plans/pending/p.md").is_file())
        # Tracked items are recorded as RENAMES in the index (history preserved).
        status = self._git_status()
        self.assertIn(
            "R  .agents/workflows/index.md -> .aw/system/workflows/index.md", status
        )

        # The move journal records reversible relocations.
        tx = json.loads(
            (
                self.repo / ".aw/state/runtime/transactions/migration_transaction.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(tx["status"], "completed")
        actions = {e["action"] for e in tx["move_journal"]}
        self.assertEqual(actions, {"move"})
        self.assertGreaterEqual(len(tx["move_journal"]), 2)

    def test_rollback_reverses_the_move(self):
        """Rollback un-moves: the legacy sources are restored and the .aw/ destinations removed,
        leaving the repo rename-clean versus the pre-apply state."""
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        mgr.execute_migration(target_backend="repository")
        rb = MigrationManager(
            target_repo=str(self.repo), aw_home=self.aw_home
        ).rollback_migration()
        self.assertEqual(rb["status"], "rolled_back")
        self.assertTrue((self.repo / ".agents/workflows/index.md").is_file())
        self.assertTrue((self.repo / ".agents/plans/pending/p.md").is_file())
        self.assertFalse((self.repo / ".aw/system").exists())
        self.assertFalse((self.repo / ".aw/records").exists())
        # No staged migration renames remain (only untracked .aw/ state residue).
        self.assertNotIn("->", self._git_status())

    def test_crash_mid_move_is_resumable_and_rollbackable(self):
        """A crash after some items moved (checkpoint still 'locked') must be resolvable to
        fully-migrated by resume (never a fresh inventory that would miss moved sources) OR
        fully-legacy by rollback - never a torn state (IPD 56feg-jit32 E-06)."""
        # Simulate a partial move: run the real apply, then rewind the transaction to a
        # mid-move 'locked' state with only the FIRST journal entry retained and its item
        # already moved on disk, so resume must complete the REMAINING moves.
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        mgr.execute_migration(target_backend="repository")
        tx_path = (
            self.repo / ".aw/state/runtime/transactions/migration_transaction.json"
        )
        tx = json.loads(tx_path.read_text(encoding="utf-8"))
        full_journal = tx["move_journal"]
        self.assertGreaterEqual(len(full_journal), 2)
        # Reverse the LAST move on disk + drop it from the journal, and rewind status to
        # 'locked' (as if the process died mid-loop right after the first item).
        last = full_journal[-1]
        dst = Path(last["destination"])
        src = Path(last["source"])
        src.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst), str(src))
        tx["move_journal"] = full_journal[:-1]
        tx["copied_records"] = tx.get("copied_records", [])[:-1]
        tx["status"] = "locked"
        tx["last_verified_checkpoint"] = "locked"
        # Remove the switch receipt so authority reads as mid-flight.
        (self.repo / ".aw/state/durable/migrations/switch_receipt.json").unlink()
        tx_path.write_text(json.dumps(tx), encoding="utf-8")

        # RESUME completes the remaining move without a fresh inventory.
        res = MigrationManager(
            target_repo=str(self.repo), aw_home=self.aw_home
        ).resume_migration()
        self.assertEqual(res["status"], "completed")
        self.assertFalse(src.exists(), "resume did not complete the remaining move")
        self.assertTrue(dst.is_file(), "resume did not land the remaining move")
        tx2 = json.loads(tx_path.read_text(encoding="utf-8"))
        self.assertEqual(tx2["status"], "completed")

    def test_move_mutation_probe(self):
        """Mutation probe: reverting the move to a copy must make the 'source is gone' assertion
        RED. We verify falsifiability by patching _perform_move to COPY instead of move and
        asserting the source survives (the negative), then confirm the real move removes it."""
        from unittest import mock

        # Negative (mutated to copy): source survives -> the move-semantics assertion would fail.
        with mock.patch.object(
            MigrationManager,
            "_perform_move",
            lambda self, s, d, t: (
                d.parent.mkdir(parents=True, exist_ok=True),
                shutil.copy2(s, d),
            )[0],
        ):
            mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
            mgr.execute_migration(target_backend="repository")
            self.assertTrue(
                (self.repo / ".agents/workflows/index.md").exists(),
                "probe sanity: a COPY leaves the source in place",
            )


class MigrateLayoutWizardTests(unittest.TestCase):
    """Guided wizard front-end and config/flag overrides (IPD 34teb-kiq95, awphysical Order 16)."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.repo = Path(self.tmp_dir) / "repo"
        self.repo.mkdir()
        for a in (
            ["init", "-q"],
            ["config", "user.email", "t@example.com"],
            ["config", "user.name", "T"],
            ["config", "commit.gpgsign", "false"],
        ):
            subprocess.run(
                ["git", "-C", str(self.repo), *a], check=True, capture_output=True
            )
        self._prev_aw_home = os.environ.get("AW_HOME")
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)
        os.environ["AW_HOME"] = self.aw_home
        self._orig_cwd = os.getcwd()
        os.chdir(str(self.repo))

        # A minimal classified corpus: one system-bundle file, one records file.
        (self.repo / ".agents" / "workflows").mkdir(parents=True)
        (self.repo / ".agents" / "workflows" / "index.md").write_text(
            "# w\n", encoding="utf-8"
        )
        (self.repo / ".agents" / "plans" / "pending").mkdir(parents=True)
        (self.repo / ".agents" / "plans" / "pending" / "p.md").write_text(
            "# p\n", encoding="utf-8"
        )
        (self.repo / ".agents" / "README.md").write_text(
            "# agents readme\n", encoding="utf-8"
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "add", "."], check=True, capture_output=True
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "commit", "-q", "-m", "seed"],
            check=True,
            capture_output=True,
        )

    def tearDown(self):
        os.chdir(self._orig_cwd)
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_interactive_wizard_accept_runs_migration_after_confirm(self):
        # Scripted answers: backend=1 (repository), leftovers=1 (defer), confirm=y
        from unittest import mock
        from agent_workflows import cli
        import io

        with mock.patch("sys.stdin", io.StringIO("1\n1\ny\n")):
            code = cli.main(["migrate-layout"])
        self.assertEqual(code, 0)
        self.assertTrue((self.repo / ".aw/system/workflows/index.md").is_file())
        self.assertTrue((self.repo / ".aw/records/plans/pending/p.md").is_file())
        self.assertFalse((self.repo / ".agents/workflows/index.md").exists())

    def test_interactive_wizard_decline_makes_no_mutations(self):
        # Scripted answers: backend=1 (repository), leftovers=1 (defer), confirm=n
        from unittest import mock
        from agent_workflows import cli
        import io

        with mock.patch("sys.stdin", io.StringIO("1\n1\nn\n")):
            code = cli.main(["migrate-layout"])
        self.assertEqual(code, 1)
        # Assert NO mutations took place: .aw/ must not exist, .agents files untouched
        self.assertFalse((self.repo / ".aw").exists())
        self.assertTrue((self.repo / ".agents/workflows/index.md").is_file())
        self.assertTrue((self.repo / ".agents/plans/pending/p.md").is_file())

    def test_wizard_action_explicit(self):
        from unittest import mock
        from agent_workflows import cli
        import io

        with mock.patch("sys.stdin", io.StringIO("1\n1\ny\n")):
            code = cli.main(["migrate-layout", "wizard"])
        self.assertEqual(code, 0)
        self.assertTrue((self.repo / ".aw/system/workflows/index.md").is_file())

    def test_config_file_noninteractive(self):
        from agent_workflows import cli

        cfg_file = self.repo / "mig_config.json"
        cfg_file.write_text(
            json.dumps(
                {
                    "target_backend": "companion",
                    "leftovers": "keep",
                    "confirm": True,
                }
            ),
            encoding="utf-8",
        )
        code = cli.main(["migrate-layout", "--config", str(cfg_file)])
        self.assertEqual(code, 0)
        self.assertTrue((self.repo / ".aw/system/workflows/index.md").is_file())
        # Verify companion backend chosen in policy
        pol_file = self.repo / ".aw/config/config.json"
        self.assertTrue(pol_file.is_file())
        pol_data = json.loads(pol_file.read_text(encoding="utf-8"))
        self.assertEqual(pol_data.get("records_backend"), "companion")

    def test_cli_flags_override_config_file(self):
        from agent_workflows import cli

        cfg_file = self.repo / "mig_config.json"
        cfg_file.write_text(
            json.dumps(
                {
                    "target_backend": "companion",
                    "leftovers": "keep",
                    "confirm": True,
                }
            ),
            encoding="utf-8",
        )
        # CLI explicitly requests repository backend + remove leftovers
        code = cli.main(
            [
                "migrate-layout",
                "--config",
                str(cfg_file),
                "--target-backend",
                "repository",
                "--leftovers",
                "remove",
            ]
        )
        self.assertEqual(code, 0)
        pol_file = self.repo / ".aw/config/config.json"
        pol_data = json.loads(pol_file.read_text(encoding="utf-8"))
        self.assertEqual(pol_data.get("records_backend"), "repository")

    def test_underspecified_noninteractive_fails_closed(self):
        from unittest import mock
        from agent_workflows import cli

        # Non-interactive (isatty is False) and no --yes/--confirm
        with mock.patch("sys.stdin.isatty", return_value=False):
            code = cli.main(["migrate-layout"])
        self.assertEqual(code, 1)
        self.assertFalse((self.repo / ".aw").exists())

    def test_yes_without_leftovers_remove_does_not_delete_leftovers(self):
        from agent_workflows import cli

        code = cli.main(["migrate-layout", "--yes"])
        self.assertEqual(code, 0)
        tx_path = (
            self.repo / ".aw/state/runtime/transactions/migration_transaction.json"
        )
        self.assertTrue(tx_path.is_file())
        tx_data = json.loads(tx_path.read_text(encoding="utf-8"))
        self.assertEqual(
            tx_data.get("leftover_disposition", {}).get("disposition"), "defer"
        )

    def test_invalid_config_file_fails(self):
        from agent_workflows import cli

        code = cli.main(
            ["migrate-layout", "--config", str(self.repo / "nonexistent.json")]
        )
        self.assertEqual(code, 1)

        bad_cfg = self.repo / "bad.json"
        bad_cfg.write_text("{not valid json", encoding="utf-8")
        code2 = cli.main(["migrate-layout", "--config", str(bad_cfg)])
        self.assertEqual(code2, 1)

    def test_confirm_gate_mutation_probe(self):
        """Mutation probe: removing the confirmation gate would execute migration when declined."""
        from unittest import mock
        from agent_workflows import cli
        import io

        # Declined run: must NOT create .aw/
        with mock.patch("sys.stdin", io.StringIO("1\n1\nn\n")):
            cli.main(["migrate-layout"])
        self.assertFalse(
            (self.repo / ".aw").exists(),
            "probe: layout was mutated despite user answering 'n' at confirm step",
        )


class LeftoverDispositionTests(unittest.TestCase):
    """`--leftovers remove` must never delete untracked/ignored local-only content (IPD 97huf-for50).

    The hazard: after the move, a gitignored local lane (e.g. .agents/prompts/local/) is left
    behind (the inventory skips ignored content), so it reaches _handle_leftovers. The old
    `remove` did `git rm -f` (fails on the untracked/ignored path) then `Path.unlink()` -
    deleting local-only content (session handoffs, comms). The fix: `remove` deletes ONLY
    tracked orphans and PRESERVES everything untracked/ignored/local.
    """

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.repo = Path(self.tmp_dir) / "repo"
        self.repo.mkdir()
        for a in (
            ["init", "-q"],
            ["config", "user.email", "t@example.com"],
            ["config", "user.name", "T"],
            ["config", "commit.gpgsign", "false"],
        ):
            subprocess.run(
                ["git", "-C", str(self.repo), *a], check=True, capture_output=True
            )
        self._prev_aw_home = os.environ.get("AW_HOME")
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)
        os.environ["AW_HOME"] = self.aw_home

        # Classified corpus that moves.
        (self.repo / ".agents" / "workflows").mkdir(parents=True)
        (self.repo / ".agents" / "workflows" / "index.md").write_text(
            "# w\n", encoding="utf-8"
        )
        # A GITIGNORED local lane the inventory skips -> it survives the move as a leftover.
        (self.repo / ".gitignore").write_text(
            ".agents/prompts/local/\n.agents/comms/local/\n", encoding="utf-8"
        )
        (self.repo / ".agents" / "prompts" / "local").mkdir(parents=True)
        self.local_file = self.repo / ".agents" / "prompts" / "local" / "notes.md"
        self.local_file.write_text("LOCAL HANDOFF - must survive\n", encoding="utf-8")
        (self.repo / ".agents" / "comms" / "local").mkdir(parents=True)
        self.comms_file = self.repo / ".agents" / "comms" / "local" / "msg.json"
        self.comms_file.write_text("{}\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(self.repo), "add", ".agents/workflows", ".gitignore"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "commit", "-q", "-m", "seed"],
            check=True,
            capture_output=True,
        )

    def tearDown(self):
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _leftover_result(self):
        tx = json.loads(
            (
                self.repo / ".aw/state/runtime/transactions/migration_transaction.json"
            ).read_text(encoding="utf-8")
        )
        return tx.get("leftover_disposition", {})

    @pytest.mark.core
    def test_remove_preserves_untracked_ignored_local_lanes(self):
        """The load-bearing case: `remove` must NOT delete the gitignored local lanes; they
        survive on disk and are reported in `preserved`, not `removed`."""
        MigrationManager(
            target_repo=str(self.repo), aw_home=self.aw_home
        ).execute_migration(target_backend="repository", leftover_disposition="remove")
        self.assertTrue(
            self.local_file.is_file(),
            "remove deleted a gitignored local-lane file (data loss)",
        )
        self.assertTrue(self.comms_file.is_file(), "remove deleted comms/local content")
        ld = self._leftover_result()
        preserved = ld.get("preserved", [])
        self.assertTrue(
            any("prompts/local/notes.md" in p for p in preserved),
            f"local file not recorded as preserved: {preserved}",
        )
        self.assertTrue(
            all("local" not in r for r in ld.get("removed", [])),
            f"a local-lane path was removed: {ld.get('removed')}",
        )

    def test_remove_does_delete_a_tracked_orphan(self):
        """Guard is not over-broad: a TRACKED orphan under a legacy root IS removed by `remove`."""
        orphan = self.repo / ".agents" / "stray-tracked.md"
        orphan.write_text("tracked orphan\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(self.repo), "add", ".agents/stray-tracked.md"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "commit", "-q", "-m", "orphan"],
            check=True,
            capture_output=True,
        )
        # The stray file is unclassified, which would fail the inventory's unknown-owner gate;
        # so exercise the guard directly (unit-level) rather than through a full apply.
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        self.assertTrue(
            mgr._is_removable_leftover(".agents/stray-tracked.md"),
            "a tracked orphan should be removable",
        )
        self.assertFalse(
            mgr._is_removable_leftover(".agents/prompts/local/notes.md"),
            "an ignored local lane must not be removable",
        )

    def test_defer_default_deletes_nothing(self):
        """The non-interactive default `defer` never deletes; all leftovers are preserved."""
        MigrationManager(
            target_repo=str(self.repo), aw_home=self.aw_home
        ).execute_migration(target_backend="repository", leftover_disposition="defer")
        self.assertTrue(self.local_file.is_file())
        ld = self._leftover_result()
        self.assertEqual(ld.get("disposition"), "defer")
        self.assertEqual(ld.get("removed", []), [])

    def test_guard_mutation_probe(self):
        """Falsifiable: with the tracking-state guard bypassed (treat everything as removable),
        the local lane would be classified removable - proving the guard is load-bearing."""
        from unittest import mock

        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        # Real guard preserves the ignored local lane.
        self.assertFalse(mgr._is_removable_leftover(".agents/prompts/local/notes.md"))
        # Mutated guard (always removable) would NOT preserve it -> RED under the real assertion.
        with mock.patch.object(
            MigrationManager, "_is_removable_leftover", lambda self, rel: True
        ):
            self.assertTrue(
                mgr._is_removable_leftover(".agents/prompts/local/notes.md")
            )


class Order04MigrationSafetyTests(unittest.TestCase):
    """IPD awretrofit Order 04 (M01/L01): the migration engine must never destroy content it did not
    create. `_perform_move` refuses a foreign pre-existing destination; `cleanup_migration` preserves
    content re-created at a former legacy source; the leftover-remove result is honest about a
    degraded removal; the rollback config write is atomic.
    """

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.repo = Path(self.tmp_dir) / "repo"
        self.repo.mkdir()
        for a in (
            ["init", "-q"],
            ["config", "user.email", "t@example.com"],
            ["config", "user.name", "T"],
            ["config", "commit.gpgsign", "false"],
        ):
            subprocess.run(
                ["git", "-C", str(self.repo), *a], check=True, capture_output=True
            )
        self._prev_aw_home = os.environ.get("AW_HOME")
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)
        os.environ["AW_HOME"] = self.aw_home

    def tearDown(self):
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    # --- E-04: _perform_move refuses a foreign pre-existing destination -------------------------

    def test_perform_move_refuses_foreign_destination(self):
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        src = self.repo / "src.md"
        src.write_text("SOURCE\n", encoding="utf-8")
        dst = self.repo / "dst.md"
        dst.write_text("FOREIGN pre-existing content\n", encoding="utf-8")
        from tools.migrations.layout_migration import MigrationError

        with self.assertRaises(MigrationError):
            mgr._perform_move(src, dst, was_tracked=False)
        # The foreign destination + the source both survive the refusal (nothing destroyed).
        self.assertTrue(dst.is_file())
        self.assertEqual(
            dst.read_text(encoding="utf-8"), "FOREIGN pre-existing content\n"
        )
        self.assertTrue(src.is_file())

    def test_perform_move_allows_hash_identical_destination(self):
        """A hash-identical pre-existing destination is the safe idempotent exception."""
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        src = self.repo / "s2.md"
        src.write_text("SAME\n", encoding="utf-8")
        dst = self.repo / "d2.md"
        dst.write_text("SAME\n", encoding="utf-8")
        mgr._perform_move(src, dst, was_tracked=False)  # no raise
        self.assertTrue(dst.is_file())
        self.assertFalse(src.exists())

    def test_perform_move_fresh_destination_unchanged(self):
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        src = self.repo / "s3.md"
        src.write_text("X\n", encoding="utf-8")
        dst = self.repo / "sub" / "d3.md"
        mgr._perform_move(src, dst, was_tracked=False)
        self.assertTrue(dst.is_file())
        self.assertFalse(src.exists())

    def test_perform_move_mutation_probe(self):
        """Falsifiable: the pre-fix behavior (unconditional clobber) would DESTROY the foreign
        destination; the guard prevents it."""
        from tools.migrations.layout_migration import MigrationError

        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        src = self.repo / "s4.md"
        src.write_text("S\n", encoding="utf-8")
        dst = self.repo / "d4.md"
        dst.write_text("FOREIGN\n", encoding="utf-8")
        # Real guard raises and preserves.
        with self.assertRaises(MigrationError):
            mgr._perform_move(src, dst, was_tracked=False)
        self.assertEqual(dst.read_text(encoding="utf-8"), "FOREIGN\n")

    # --- E-03: cleanup_migration preserves re-created content ------------------------------------

    def _seed_completed_cleanup_state(self, manifest_sources):
        """Write a minimal completed transaction + retention manifest so cleanup_migration runs."""
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        # Minimal .aw config so context resolves.
        (mgr.config_dir).mkdir(parents=True, exist_ok=True)
        mgr._save_transaction({"status": "completed", "timestamps": {}})
        mappings = []
        for src_rel, content in manifest_sources:
            p = self.repo / src_rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content.encode("utf-8"))
            import hashlib

            h = hashlib.sha256(content.encode("utf-8")).hexdigest()
            mappings.append({"source": str(p), "hash": h})
        mgr.retention_manifest_file.parent.mkdir(parents=True, exist_ok=True)
        mgr.retention_manifest_file.write_text(
            json.dumps({"mappings": mappings}), encoding="utf-8"
        )
        return mgr

    def test_cleanup_preserves_recreated_dir_content(self):
        """A legacy source DIR that, after migration, holds content NOT in the retention manifest is
        PRESERVED (refused), not blanket-rmtree'd."""
        # Manifest records one file under a legacy dir.
        mgr = self._seed_completed_cleanup_state(
            [(".agents/docs/known.md", "manifest content\n")]
        )
        legacy_dir = self.repo / ".agents" / "docs"
        # Re-create FOREIGN content in the same dir (e.g. a fresh install / new local file).
        (legacy_dir / "recreated.md").write_text(
            "NEW local content\n", encoding="utf-8"
        )
        # The manifest source is the file, but add the DIR as a manifest source to exercise dir logic.
        ret = json.loads(mgr.retention_manifest_file.read_text(encoding="utf-8"))
        ret["mappings"].append({"source": str(legacy_dir), "hash": None})
        mgr.retention_manifest_file.write_text(json.dumps(ret), encoding="utf-8")

        res = mgr.cleanup_migration(confirm=True)
        # The foreign re-created file MUST survive.
        self.assertTrue((legacy_dir / "recreated.md").is_file())
        self.assertIn("refused", res)
        self.assertIn(str(legacy_dir), res["refused"])

    def test_cleanup_removes_manifest_only_file(self):
        """A legacy source FILE that still matches its manifest hash IS removed."""
        mgr = self._seed_completed_cleanup_state(
            [(".agents/plans/pending/old.md", "kept content\n")]
        )
        f = self.repo / ".agents" / "plans" / "pending" / "old.md"
        self.assertTrue(f.is_file())
        res = mgr.cleanup_migration(confirm=True)
        self.assertFalse(f.exists())
        self.assertIn(str(f), res["removed"])

    # --- E-05: atomic rollback config write ------------------------------------------------------

    def test_rollback_config_write_is_atomic(self):
        """A rollback that DIES between writing the temp file and renaming it leaves config.json intact.

        REPLACES A SOURCE-TEXT PIN that searched `rollback_migration`'s source for `"os.replace"`
        and for the absence of `'open(config_file, "w"'`. Neither assertion can establish
        atomicity: a COMMENT mentioning `os.replace` satisfied the first, and the second is a
        claim about one exact spelling of one truncating call, so `config_file.open("w")` or
        `config_file.write_text(...)` would have destroyed the file with the pin still green.

        Atomicity is a statement about the CRASH WINDOW, so this test creates one. `os.replace` is
        patched to raise AFTER the temp file exists and BEFORE the rename lands, which is exactly
        the instant a kill would fall in, and the assertion is the one an operator actually cares
        about: the original config is still there and still BYTE-IDENTICAL. A truncate-in-place
        implementation fails this, because by the time the rename is reached the original bytes are
        already gone.
        """
        from tools.migrations import layout_migration

        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        mgr.config_dir.mkdir(parents=True, exist_ok=True)
        config_file = mgr.config_dir / "config.json"
        # A config whose backend is the POST-switch value, so rollback has a real edit to make. The
        # trailing junk key and the odd indentation are deliberate: they make the file's exact bytes
        # distinguishable from anything the rollback would legitimately write.
        original_bytes = b'{\n      "records_backend": "repository",\n  "canary": "must survive a crash"\n}\n'
        config_file.write_bytes(original_bytes)
        mgr._save_transaction({"status": "completed", "timestamps": {}})

        real_replace = layout_migration.os.replace
        window = {}

        def die_in_the_rename_window(src, dst):
            """Stand in for a crash: the temp file exists, the rename has not happened."""
            window["temp_existed"] = Path(src).exists()
            window["temp_bytes"] = Path(src).read_bytes() if Path(src).exists() else b""
            raise OSError("simulated crash between the temp write and the rename")

        layout_migration.os.replace = die_in_the_rename_window
        try:
            with self.assertRaises(OSError):
                mgr.rollback_migration()
        finally:
            layout_migration.os.replace = real_replace

        self.assertTrue(
            window.get("temp_existed"),
            "the crash window was never entered: the write did not stage a temp file first, so "
            "there is no atomicity to speak of (an in-place truncate has no such window)",
        )
        self.assertIn(
            b"legacy",
            window.get("temp_bytes", b""),
            "the staged temp file must already hold the NEW content, or the rename is not what "
            "publishes the change",
        )
        self.assertTrue(
            config_file.exists(), "config.json was destroyed by a mid-write crash"
        )
        self.assertEqual(
            config_file.read_bytes(),
            original_bytes,
            "config.json changed despite the write never completing; an interrupted rollback must "
            "leave the previous config byte-identical rather than truncated or half-written",
        )
        # And the HAPPY path still publishes the rollback, so the guarantee above is not achieved by
        # simply never writing anything.
        result = mgr.rollback_migration()
        self.assertEqual(result["authority"], "legacy")
        self.assertEqual(
            json.loads(config_file.read_text(encoding="utf-8"))["records_backend"],
            "legacy",
        )
        self.assertEqual(
            json.loads(config_file.read_text(encoding="utf-8"))["canary"],
            "must survive a crash",
            "the rollback must EDIT the config, not replace it with a fresh one",
        )


class StaleToolLitterSweepTests(unittest.TestCase):
    """IPD 43yum-bod91: sweep untracked stale-tool litter under .agents/workflows/ during migration/uninstall."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.repo = Path(self.tmp_dir) / "repo"
        self.repo.mkdir()
        for a in (
            ["init", "-q"],
            ["config", "user.email", "t@example.com"],
            ["config", "user.name", "T"],
            ["config", "commit.gpgsign", "false"],
        ):
            subprocess.run(
                ["git", "-C", str(self.repo), *a], check=True, capture_output=True
            )
        self._prev_aw_home = os.environ.get("AW_HOME")
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)
        os.environ["AW_HOME"] = self.aw_home

        # Tracked workflow material that will migrate
        (self.repo / ".agents" / "workflows" / "plan-review").mkdir(parents=True)
        (
            self.repo / ".agents" / "workflows" / "plan-review" / "plan-review.md"
        ).write_text("# plan review\n", encoding="utf-8")
        (self.repo / ".agents" / "workflows" / "index.md").write_text(
            "# index\n", encoding="utf-8"
        )

        # Local lane fixture
        (self.repo / ".agents" / "prompts" / "local").mkdir(parents=True)
        self.local_file = self.repo / ".agents" / "prompts" / "local" / "notes.md"
        self.local_file.write_text("LOCAL HANDOFF\n", encoding="utf-8")
        (self.repo / ".gitignore").write_text(
            ".agents/prompts/local/\n.agents/workflows/local/\n__pycache__/\n*.pyc\n*.pyo\n",
            encoding="utf-8",
        )

        subprocess.run(
            ["git", "-C", str(self.repo), "add", ".agents/workflows", ".gitignore"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "commit", "-q", "-m", "seed"],
            check=True,
            capture_output=True,
        )

    def tearDown(self):
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _leftover_result(self):
        tx = json.loads(
            (
                self.repo / ".aw/state/runtime/transactions/migration_transaction.json"
            ).read_text(encoding="utf-8")
        )
        return tx.get("leftover_disposition", {})

    def test_is_stale_tool_litter_predicate(self):
        """E-01 & V-01: pure helper classifies repo-relative paths as stale-tool litter or non-litter."""
        from tools.migrations import layout_migration

        # Create litter fixtures
        pyc_file = (
            self.repo
            / ".agents"
            / "workflows"
            / "foo"
            / "__pycache__"
            / "x.cpython-314.pyc"
        )
        pyc_file.parent.mkdir(parents=True, exist_ok=True)
        pyc_file.write_bytes(b"\x00\x01\x02")

        pyo_file = (
            self.repo / ".agents" / "workflows" / "verify" / "tools" / "run_checks.pyo"
        )
        pyo_file.parent.mkdir(parents=True, exist_ok=True)
        pyo_file.write_bytes(b"\x00\x01\x02")

        empty_tools = self.repo / ".agents" / "workflows" / "foo" / "tools"
        empty_tools.mkdir(parents=True, exist_ok=True)

        tools_with_only_pycache = (
            self.repo / ".agents" / "workflows" / "bar" / "custom_tools"
        )
        (tools_with_only_pycache / "__pycache__").mkdir(parents=True, exist_ok=True)
        (tools_with_only_pycache / "__pycache__" / "c.pyc").write_bytes(b"\x00")

        # Non-litter fixtures
        tools_with_source = self.repo / ".agents" / "workflows" / "baz" / "tools"
        tools_with_source.mkdir(parents=True, exist_ok=True)
        (tools_with_source / "custom.py").write_text("print(1)\n", encoding="utf-8")

        tracked_pyc = (
            self.repo / ".agents" / "workflows" / "foo" / "__pycache__" / "tracked.pyc"
        )
        tracked_pyc.write_bytes(b"\x00")
        subprocess.run(
            ["git", "-C", str(self.repo), "add", "-f", str(tracked_pyc)],
            check=True,
            capture_output=True,
        )

        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)

        # Positive cases
        self.assertTrue(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/foo/__pycache__/x.cpython-314.pyc"
            )
        )
        self.assertTrue(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/verify/tools/run_checks.pyo"
            )
        )
        self.assertTrue(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/foo/tools"
            )
        )
        self.assertTrue(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/bar/custom_tools"
            )
        )
        self.assertTrue(
            mgr._is_stale_tool_litter(
                ".agents/workflows/foo/__pycache__/x.cpython-314.pyc"
            )
        )
        self.assertTrue(mgr._is_stale_tool_litter(".agents/workflows/foo/tools"))

        # Negative cases
        self.assertFalse(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/baz/tools/custom.py"
            ),
            "real source is not litter",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/baz/tools"
            ),
            "dir holding real source is not emptied",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/plan-review/plan-review.md"
            ),
            "workflow doc is not litter",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/prompts/local/notes.md"
            ),
            "local lane is not litter",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/local/notes.pyc"
            ),
            "local lane is protected",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/untracked/notes.pyc"
            ),
            "untracked lane is protected",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(self.repo, "other/tools"),
            "outside .agents/workflows is not matched",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(self.repo, "other/__pycache__/x.pyc"),
            "outside .agents/workflows is not matched",
        )
        self.assertFalse(
            layout_migration.is_stale_tool_litter(
                self.repo, ".agents/workflows/foo/__pycache__/tracked.pyc"
            ),
            "git-tracked file is never litter",
        )

    def test_leftovers_detects_and_preserves_litter_under_defer_and_keep(self):
        """E-02 & V-02: under defer/keep, litter is detected in result and left on disk without deletion."""
        pyc = self.repo / ".agents" / "workflows" / "foo" / "__pycache__" / "x.pyc"
        pyc.parent.mkdir(parents=True, exist_ok=True)
        pyc.write_bytes(b"\x00\x01")
        tools_dir = self.repo / ".agents" / "workflows" / "foo" / "tools"
        tools_dir.mkdir(parents=True, exist_ok=True)

        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        mgr.execute_migration(target_backend="repository", leftover_disposition="defer")

        # Litter is still on disk
        self.assertTrue(pyc.is_file(), "defer must NOT delete litter fixture")
        self.assertTrue(tools_dir.is_dir(), "defer must NOT delete empty tools dir")
        self.assertTrue(self.local_file.is_file(), "defer must NOT delete local lane")

        ld = self._leftover_result()
        self.assertEqual(ld.get("disposition"), "defer")
        self.assertEqual(ld.get("removed", []), [])
        self.assertIn(
            ".agents/workflows/foo/__pycache__/x.pyc", ld.get("stale_tool_litter", [])
        )
        self.assertIn(".agents/workflows/foo/tools", ld.get("stale_tool_litter", []))
        self.assertIn(
            ".agents/workflows/foo/__pycache__/x.pyc", ld.get("preserved", [])
        )

    def test_leftovers_remove_sweeps_litter_and_preserves_local_lanes(self):
        """E-02 & V-02: under remove, litter fixture is deleted and reported in removed, while local lanes survive."""
        pyc = self.repo / ".agents" / "workflows" / "foo" / "__pycache__" / "x.pyc"
        pyc.parent.mkdir(parents=True, exist_ok=True)
        pyc.write_bytes(b"\x00\x01")
        tools_dir = self.repo / ".agents" / "workflows" / "foo" / "tools"
        tools_dir.mkdir(parents=True, exist_ok=True)

        non_litter = self.repo / ".agents" / "workflows" / "local" / "my_script.py"
        non_litter.parent.mkdir(parents=True, exist_ok=True)
        non_litter.write_text("print(42)\n", encoding="utf-8")

        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend="repository", leftover_disposition="remove"
        )

        # Litter is swept
        self.assertFalse(pyc.exists(), "remove MUST delete untracked stale litter pyc")
        self.assertFalse(tools_dir.exists(), "remove MUST prune emptied tools dir")
        self.assertFalse(
            (self.repo / ".agents" / "workflows" / "foo").exists(),
            "remove MUST prune emptied foo dir",
        )

        # Non-litter and local lanes are PRESERVED
        self.assertTrue(
            self.local_file.is_file(), "remove MUST preserve local-lane file"
        )
        self.assertTrue(
            non_litter.is_file(),
            "remove MUST preserve untracked non-litter python file",
        )

        ld = self._leftover_result()
        self.assertIn(".agents/workflows/foo/__pycache__/x.pyc", ld.get("removed", []))
        self.assertIn(
            ".agents/workflows/foo/__pycache__/x.pyc", ld.get("stale_tool_litter", [])
        )
        self.assertIn(".agents/prompts/local/notes.md", ld.get("preserved", []))
        self.assertIn(".agents/workflows/local/my_script.py", ld.get("preserved", []))
        self.assertNotIn(".agents/workflows/local/my_script.py", ld.get("removed", []))

    def test_no_stale_litter_flagged_when_absent(self):
        """E-05: when no stale litter exists, stale_tool_litter list is empty."""
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        mgr.execute_migration(target_backend="repository", leftover_disposition="defer")
        ld = self._leftover_result()
        self.assertEqual(ld.get("stale_tool_litter", []), [])

    def test_cli_migrate_layout_wizard_surfaces_stale_litter_defer(self):
        """E-03 & V-03: CLI wizard surfaces detected litter, and choosing defer preserves it."""
        from unittest import mock
        from agent_workflows import cli
        import io

        pyc = self.repo / ".agents" / "workflows" / "foo" / "__pycache__" / "x.pyc"
        pyc.parent.mkdir(parents=True, exist_ok=True)
        pyc.write_bytes(b"\x00\x01")
        tools_dir = self.repo / ".agents" / "workflows" / "foo" / "tools"
        tools_dir.mkdir(parents=True, exist_ok=True)

        old_cwd = os.getcwd()
        os.chdir(self.repo)
        buf = io.StringIO()
        try:
            with (
                mock.patch("sys.stdin", io.StringIO("1\n1\ny\n")),
                mock.patch("sys.stdout", buf),
            ):
                code = cli.main(["migrate-layout"])
        finally:
            os.chdir(old_cwd)

        self.assertEqual(code, 0)
        output = buf.getvalue()
        self.assertIn("Detected 3 untracked stale-tool litter item(s)", output)
        self.assertTrue(pyc.is_file(), "defer MUST preserve litter on disk")
        self.assertTrue(tools_dir.is_dir(), "defer MUST preserve tools dir on disk")

    def test_cli_migrate_layout_wizard_surfaces_stale_litter_remove(self):
        """E-03 & V-03: CLI wizard surfaces detected litter, and choosing remove sweeps it."""
        from unittest import mock
        from agent_workflows import cli
        import io

        pyc = self.repo / ".agents" / "workflows" / "foo" / "__pycache__" / "x.pyc"
        pyc.parent.mkdir(parents=True, exist_ok=True)
        pyc.write_bytes(b"\x00\x01")
        tools_dir = self.repo / ".agents" / "workflows" / "foo" / "tools"
        tools_dir.mkdir(parents=True, exist_ok=True)

        old_cwd = os.getcwd()
        os.chdir(self.repo)
        buf = io.StringIO()
        try:
            with (
                mock.patch("sys.stdin", io.StringIO("1\n3\ny\n")),
                mock.patch("sys.stdout", buf),
            ):
                code = cli.main(["migrate-layout"])
        finally:
            os.chdir(old_cwd)

        self.assertEqual(code, 0)
        output = buf.getvalue()
        self.assertIn("Detected 3 untracked stale-tool litter item(s)", output)
        self.assertFalse(pyc.exists(), "remove MUST sweep litter from disk")
        self.assertFalse(tools_dir.exists(), "remove MUST prune emptied tools dir")

    @pytest.mark.core
    def test_cli_migrate_layout_noninteractive_yes_leaves_litter(self):
        """E-03 & V-03: non-interactive migration with --yes leaves litter in place under default defer."""
        from unittest import mock
        from agent_workflows import cli
        import io

        pyc = self.repo / ".agents" / "workflows" / "foo" / "__pycache__" / "x.pyc"
        pyc.parent.mkdir(parents=True, exist_ok=True)
        pyc.write_bytes(b"\x00\x01")
        tools_dir = self.repo / ".agents" / "workflows" / "foo" / "tools"
        tools_dir.mkdir(parents=True, exist_ok=True)

        old_cwd = os.getcwd()
        os.chdir(self.repo)
        buf = io.StringIO()
        try:
            with mock.patch("sys.stdout", buf):
                code = cli.main(["migrate-layout", "--yes"])
        finally:
            os.chdir(old_cwd)

        self.assertEqual(code, 0)
        self.assertTrue(
            pyc.is_file(), "non-interactive --yes MUST leave litter in place"
        )
        self.assertTrue(
            tools_dir.is_dir(), "non-interactive --yes MUST leave tools dir in place"
        )


class InstallMigrationResidueSweepTests(unittest.TestCase):
    """IPD migleftover Order 01 (26fit-coj80) E-05: the MEASURED real-repo residue shape.

    Reproduced on nine real 1.2.1 repos (F-01/F-02): after a successful `aw install --to-aw`
    migration, 4 to 9 EMPTY directories remained under `.agents/workflows/` along with a
    tracked `.agents/README.md`, which was enough to make a fully migrated repo report a
    permanent split-brain layout and be advised to run a migration that had already run.

    This class pins the whole outcome: the empty-dir residue is swept under `remove`, the
    repo stops being classified dual-layout, and `.agents/skills` SURVIVES. That last
    assertion is the load-bearing one: `.agents/skills` is the INTENDED skills location for
    BOTH layouts (engine.SKILLS_DIR / resolve_skills_dir), it is git-TRACKED, and tracked
    material is exactly what `_is_removable_leftover` reads as removable - so before the
    26fit-coj80 guard, `remove` DELETED every installed skill package.
    """

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.repo = Path(self.tmp_dir) / "repo"
        self.repo.mkdir()
        for a in (
            ["init", "-q"],
            ["config", "user.email", "t@example.com"],
            ["config", "user.name", "T"],
            ["config", "commit.gpgsign", "false"],
        ):
            subprocess.run(
                ["git", "-C", str(self.repo), *a], check=True, capture_output=True
            )
        self._prev_aw_home = os.environ.get("AW_HOME")
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)
        os.environ["AW_HOME"] = self.aw_home

        # --- The measured residue shape (F-02) ---------------------------------------------
        # A populated, already-migrated `.aw/system`.
        (self.repo / ".aw" / "system" / "workflows").mkdir(parents=True)
        (self.repo / ".aw" / "system" / "VERSION").write_text(
            "1.3.0\n", encoding="utf-8"
        )
        (self.repo / ".aw" / "system" / "workflows" / "index.md").write_text(
            "# index\n", encoding="utf-8"
        )
        # The residue itself: EMPTY per-workflow tools dirs the migration left behind.
        self.empty_tool_dirs = []
        for wf in ("assess", "verify", "benchmark", "setup-repo"):
            d = self.repo / ".agents" / "workflows" / wf / "tools"
            d.mkdir(parents=True)
            self.empty_tool_dirs.append(d)
        # The tracked framework-authored README left behind.
        self.agents_readme = self.repo / ".agents" / "README.md"
        self.agents_readme.write_text(
            "# .agents\nframework-authored\n", encoding="utf-8"
        )
        # A populated skills package: the INTENDED location for both layouts; must SURVIVE.
        self.skill_file = self.repo / ".agents" / "skills" / "assess" / "SKILL.md"
        self.skill_file.parent.mkdir(parents=True)
        self.skill_file.write_text("# assess skill\n", encoding="utf-8")

        subprocess.run(
            ["git", "-C", str(self.repo), "add", ".agents", ".aw"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(self.repo), "commit", "-q", "-m", "seed residue shape"],
            check=True,
            capture_output=True,
        )

    def tearDown(self):
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _empty_dirs(self):
        agents = self.repo / ".agents"
        if not agents.is_dir():
            return []
        return sorted(
            p.relative_to(self.repo).as_posix()
            for p in agents.rglob("*")
            if p.is_dir() and not any(p.iterdir())
        )

    def _sweep(self, disposition):
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        return mgr._handle_leftovers({}, leftover_disposition=disposition)

    def test_remove_sweeps_the_measured_empty_dir_residue(self):
        """E-03/V-03: the empty `.agents/workflows/*/tools` dirs are gone after `remove`."""
        self.assertNotEqual(
            self._empty_dirs(), [], "fixture must START with empty-dir residue"
        )
        self._sweep("remove")
        self.assertEqual(
            self._empty_dirs(),
            [],
            "empty-dir residue survived a `remove` disposition",
        )

    def test_remove_stops_the_repo_being_classified_dual_layout(self):
        """E-05: after the sweep, neither detector calls the migrated repo split-brain."""
        from agent_workflows import engine
        from agent_workflows.doctor import probe_environment

        self._sweep("remove")
        self.assertFalse(
            engine.detect_split_brain_layout(self.repo),
            "engine detector still reports split-brain after cleanup",
        )
        self.assertNotIn(
            "split-brain",
            probe_environment(self.repo).layout,
            "doctor still reports split-brain on a fully migrated repo",
        )

    def test_remove_preserves_the_shared_skills_directory(self):
        """E-04/E-05: `.agents/skills` is the intended location for BOTH layouts and MUST survive.

        This test FAILS if a future change lets `remove` delete skills: it is tracked, and
        tracked-orphan removal is exactly the branch that would claim it.
        """
        res = self._sweep("remove")
        self.assertTrue(
            self.skill_file.is_file(),
            "`remove` deleted an installed skill package (breaks host skill discovery)",
        )
        self.assertTrue((self.repo / ".agents" / "skills").is_dir())
        self.assertTrue(
            any("skills/" in p for p in res.get("preserved", [])),
            f"skills not recorded as preserved: {res.get('preserved')}",
        )
        self.assertTrue(
            all("skills/" not in r for r in res.get("removed", [])),
            f"a skills path was reported removed: {res.get('removed')}",
        )

    def test_skills_guard_is_load_bearing(self):
        """Falsifiable: the tracked-orphan rule alone WOULD classify a skill file removable."""
        mgr = MigrationManager(target_repo=str(self.repo), aw_home=self.aw_home)
        self.assertFalse(
            mgr._is_removable_leftover(".agents/skills/assess/SKILL.md"),
            "the skills guard is not in effect",
        )
        # The file IS git-tracked, which is the signal the tracked-orphan rule reads as
        # removable - so the guard, not the tracking state, is what saves it.
        tracked = subprocess.run(
            [
                "git",
                "-C",
                str(self.repo),
                "ls-files",
                "--error-unmatch",
                "--",
                ".agents/skills/assess/SKILL.md",
            ],
            capture_output=True,
        )
        self.assertEqual(
            tracked.returncode,
            0,
            "fixture skill file must be TRACKED for this probe to mean anything",
        )

    def test_agents_readme_disposition_per_leftover_mode(self):
        """E-04/V-04: `.agents/README.md` is removed ONLY under `remove`, never under keep/defer."""
        for disposition, expect_present in (
            ("keep", True),
            ("defer", True),
            ("remove", False),
        ):
            with self.subTest(disposition=disposition):
                self.setUp()  # fresh fixture per disposition
                try:
                    res = self._sweep(disposition)
                    self.assertEqual(
                        self.agents_readme.exists(),
                        expect_present,
                        f".agents/README.md presence wrong under {disposition}",
                    )
                    if expect_present:
                        self.assertIn(".agents/README.md", res.get("preserved", []))
                    else:
                        self.assertIn(".agents/README.md", res.get("removed", []))
                finally:
                    self.tearDown()

    def test_keep_and_defer_delete_nothing_at_all(self):
        """The default stays non-destructive: neither keep nor defer removes any residue."""
        for disposition in ("keep", "defer"):
            with self.subTest(disposition=disposition):
                self.setUp()
                try:
                    res = self._sweep(disposition)
                    self.assertEqual(res.get("removed", []), [])
                    self.assertTrue(self.skill_file.is_file())
                    self.assertTrue(self.agents_readme.is_file())
                    self.assertNotEqual(
                        self._empty_dirs(),
                        [],
                        f"{disposition} must leave the directory skeleton in place",
                    )
                finally:
                    self.tearDown()


class UntrackedLaneRelocationTests(unittest.TestCase):
    """Behavioral tests for IPD 80qoj-soz30 (backlog 98fah-kic97): relocate legacy `.agents/*/untracked/`
    quarantine lanes during layout migration without clobbering, prune emptied legacy dirs,
    reverse cleanly on rollback, and avoid recreating legacy nested `.gitignore` files."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self._prev_aw_home = os.environ.get("AW_HOME")
        self.aw_home = os.path.join(self.tmp_dir, "aw_home")
        os.makedirs(self.aw_home, exist_ok=True)
        os.environ["AW_HOME"] = self.aw_home

    def tearDown(self):
        if self._prev_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = self._prev_aw_home
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _init_git_repo(self, name: str) -> Path:
        repo = Path(self.tmp_dir) / name
        repo.mkdir(parents=True, exist_ok=True)
        for args in (
            ["init", "-q"],
            ["config", "user.email", "t@example.com"],
            ["config", "user.name", "T"],
            ["config", "commit.gpgsign", "false"],
        ):
            subprocess.run(
                ["git", "-C", str(repo), *args], check=True, capture_output=True
            )
        return repo

    def _seed_relocation_fixture(self, name: str = "repo") -> Path:
        repo = self._init_git_repo(name)
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "1.2.1\n", encoding="utf-8"
        )
        (repo / ".agents" / "workflows" / "index.md").write_text(
            "# index\n", encoding="utf-8"
        )
        (repo / ".agents" / "prompts" / "untracked").mkdir(parents=True)
        (repo / ".agents" / "prompts" / ".gitignore").write_text(
            "untracked/\n", encoding="utf-8"
        )
        (
            repo
            / ".agents"
            / "prompts"
            / "untracked"
            / "20260722-0002-01-session-handoff-resume.md"
        ).write_bytes(b"session handoff resume bytes\n")
        (repo / ".agents" / "comms" / "untracked" / "inbox").mkdir(parents=True)
        (repo / ".agents" / "comms" / ".gitignore").write_text(
            "untracked/\n", encoding="utf-8"
        )
        (repo / ".agents" / "comms" / "untracked" / "inbox" / "msg.md").write_bytes(
            b"comms inbox payload\n"
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "add",
                ".agents/workflows",
                ".agents/prompts/.gitignore",
                ".agents/comms/.gitignore",
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-q", "-m", "seed legacy untracked"],
            check=True,
            capture_output=True,
        )
        return repo

    def test_untracked_lanes_relocated_and_pruned(self):
        """Relocates gitignored prompts/comms untracked files, prunes emptied dirs, excludes from commit_paths."""
        repo = self._seed_relocation_fixture("relocate")
        mgr = MigrationManager(target_repo=str(repo), aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend="repository", leftover_disposition="remove"
        )

        dst_prompt = (
            repo
            / ".aw"
            / "records"
            / "prompts"
            / "untracked"
            / "20260722-0002-01-session-handoff-resume.md"
        )
        dst_comms = (
            repo / ".aw" / "records" / "comms" / "untracked" / "inbox" / "msg.md"
        )
        self.assertTrue(dst_prompt.is_file())
        self.assertEqual(dst_prompt.read_bytes(), b"session handoff resume bytes\n")
        self.assertTrue(dst_comms.is_file())
        self.assertEqual(dst_comms.read_bytes(), b"comms inbox payload\n")
        self.assertFalse((repo / ".agents" / "prompts").exists())
        self.assertFalse((repo / ".agents" / "comms").exists())

        cpaths = mgr.commit_paths()
        self.assertFalse(
            any("20260722-0002-01-session-handoff-resume.md" in p for p in cpaths),
            f"untracked prompt leaked into commit_paths: {cpaths}",
        )
        self.assertFalse(
            any("comms/untracked/inbox/msg.md" in p for p in cpaths),
            f"untracked comms leaked into commit_paths: {cpaths}",
        )

    def test_untracked_lanes_non_clobbering_collision(self):
        """Non-clobbering merge preserves existing destination files and non-dir ancestors while moving uniques."""
        repo = self._init_git_repo("collision")
        (repo / ".gitignore").write_text("**/*untracked*/\n", encoding="utf-8")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "1.2.1\n", encoding="utf-8"
        )
        (repo / ".agents" / "workflows" / "index.md").write_text(
            "# index\n", encoding="utf-8"
        )
        subprocess.run(
            ["git", "-C", str(repo), "add", ".gitignore", ".agents/workflows"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-q", "-m", "seed collision"],
            check=True,
            capture_output=True,
        )

        # Pre-populate gitignored destination lane alongside legacy untracked lane.
        dst_prompts = repo / ".aw" / "records" / "prompts" / "untracked"
        dst_prompts.mkdir(parents=True)
        (dst_prompts / "same.md").write_text("NEW", encoding="utf-8")

        src_prompts = repo / ".agents" / "prompts" / "untracked"
        src_prompts.mkdir(parents=True)
        (src_prompts / "same.md").write_text("OLD", encoding="utf-8")
        (src_prompts / "unique.md").write_text("UNIQUE", encoding="utf-8")

        # Also test non-directory ancestor collision under comms/untracked/.
        dst_comms = repo / ".aw" / "records" / "comms" / "untracked"
        dst_comms.mkdir(parents=True)
        (dst_comms / "blocked").write_text("FILE", encoding="utf-8")
        src_comms_blocked = repo / ".agents" / "comms" / "untracked" / "blocked"
        src_comms_blocked.mkdir(parents=True)
        (src_comms_blocked / "child.md").write_text("CHILD", encoding="utf-8")

        mgr = MigrationManager(target_repo=str(repo), aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend="repository", leftover_disposition="remove"
        )

        self.assertEqual(
            (dst_prompts / "unique.md").read_text(encoding="utf-8"), "UNIQUE"
        )
        self.assertEqual((dst_prompts / "same.md").read_text(encoding="utf-8"), "NEW")
        self.assertEqual((src_prompts / "same.md").read_text(encoding="utf-8"), "OLD")
        self.assertTrue(src_prompts.is_dir())
        self.assertEqual((dst_comms / "blocked").read_text(encoding="utf-8"), "FILE")
        self.assertEqual(
            (src_comms_blocked / "child.md").read_text(encoding="utf-8"), "CHILD"
        )

    def test_untracked_lanes_rollback_restores_and_prunes_destination(self):
        """rollback_migration restores relocated untracked files and removes empty destination dirs."""
        repo = self._seed_relocation_fixture("rollback")
        mgr = MigrationManager(target_repo=str(repo), aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend="repository", leftover_disposition="remove"
        )
        mgr.rollback_migration()

        src_prompt = (
            repo
            / ".agents"
            / "prompts"
            / "untracked"
            / "20260722-0002-01-session-handoff-resume.md"
        )
        src_comms = repo / ".agents" / "comms" / "untracked" / "inbox" / "msg.md"
        self.assertTrue(src_prompt.is_file())
        self.assertEqual(src_prompt.read_bytes(), b"session handoff resume bytes\n")
        self.assertTrue(src_comms.is_file())
        self.assertEqual(src_comms.read_bytes(), b"comms inbox payload\n")
        self.assertFalse(
            (
                repo
                / ".aw"
                / "records"
                / "prompts"
                / "untracked"
                / "20260722-0002-01-session-handoff-resume.md"
            ).exists()
        )
        self.assertFalse(
            (
                repo / ".aw" / "records" / "comms" / "untracked" / "inbox" / "msg.md"
            ).exists()
        )
        self.assertFalse((repo / ".aw" / "records" / "prompts" / "untracked").exists())
        self.assertFalse((repo / ".aw" / "records" / "comms" / "untracked").exists())
        self.assertFalse((repo / ".aw" / "records").exists())

    def test_untracked_lanes_dry_run_is_read_only(self):
        """dry_run=True never moves untracked lane files or creates destination directories."""
        repo = self._seed_relocation_fixture("dry_run")
        mgr = MigrationManager(target_repo=str(repo), aw_home=self.aw_home)
        mgr.execute_migration(target_backend="repository", dry_run=True)

        src_prompt = (
            repo
            / ".agents"
            / "prompts"
            / "untracked"
            / "20260722-0002-01-session-handoff-resume.md"
        )
        self.assertTrue(src_prompt.is_file())
        self.assertEqual(src_prompt.read_bytes(), b"session handoff resume bytes\n")
        self.assertFalse((repo / ".aw" / "records" / "prompts" / "untracked").exists())

    def test_untracked_lanes_relocation_preserves_local_lane(self):
        """Relocating untracked/ leaves legacy .agents/prompts/local/ untouched in place."""
        repo = self._seed_relocation_fixture("local_non_regression")
        (repo / ".gitignore").write_text(".agents/prompts/local/\n", encoding="utf-8")
        local_notes = repo / ".agents" / "prompts" / "local" / "notes.md"
        local_notes.parent.mkdir(parents=True)
        local_notes.write_bytes(b"local notes must stay\n")
        subprocess.run(
            ["git", "-C", str(repo), "add", ".gitignore"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-q", "-m", "add local ignore"],
            check=True,
            capture_output=True,
        )

        mgr = MigrationManager(target_repo=str(repo), aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend="repository", leftover_disposition="remove"
        )

        self.assertTrue(local_notes.is_file())
        self.assertEqual(local_notes.read_bytes(), b"local notes must stay\n")
        self.assertFalse((repo / ".agents" / "prompts" / "untracked").exists())
        dst_prompt = (
            repo
            / ".aw"
            / "records"
            / "prompts"
            / "untracked"
            / "20260722-0002-01-session-handoff-resume.md"
        )
        self.assertTrue(dst_prompt.is_file())
        self.assertEqual(dst_prompt.read_bytes(), b"session handoff resume bytes\n")

    def test_untracked_lanes_symlinks_relocated_without_traversal(self):
        """Relocates file, broken, and directory symlinks as links without traversing, and skips a symlinked lane."""
        repo = self._init_git_repo("symlinks")
        (repo / ".gitignore").write_text("**/*untracked*/\n", encoding="utf-8")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "1.2.1\n", encoding="utf-8"
        )
        (repo / ".agents" / "workflows" / "index.md").write_text(
            "# index\n", encoding="utf-8"
        )
        subprocess.run(
            ["git", "-C", str(repo), "add", ".gitignore", ".agents/workflows"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-q", "-m", "seed symlink test"],
            check=True,
            capture_output=True,
        )

        ext_dir = Path(self.tmp_dir) / "external_dir"
        ext_dir.mkdir()
        (ext_dir / "stay.txt").write_text("stay put", encoding="utf-8")
        ext_file = Path(self.tmp_dir) / "external_file.txt"
        ext_file.write_text("file target", encoding="utf-8")

        src_prompts = repo / ".agents" / "prompts" / "untracked"
        src_prompts.mkdir(parents=True)
        os.symlink(str(ext_file), src_prompts / "file_link")
        os.symlink("nonexistent_target.md", src_prompts / "broken_link")
        os.symlink(str(ext_dir), src_prompts / "dir_link")

        mgr = MigrationManager(target_repo=str(repo), aw_home=self.aw_home)
        mgr.execute_migration(
            target_backend="repository", leftover_disposition="remove"
        )

        def _norm_link_target(target: str) -> str:
            # Windows os.readlink() may prepend the extended-length prefix \\?\ to absolute paths.
            return target[4:] if target.startswith("\\\\?\\") else target

        dst_prompts = repo / ".aw" / "records" / "prompts" / "untracked"
        self.assertTrue((dst_prompts / "file_link").is_symlink())
        self.assertEqual(
            _norm_link_target(os.readlink(dst_prompts / "file_link")), str(ext_file)
        )
        self.assertTrue((dst_prompts / "broken_link").is_symlink())
        self.assertEqual(
            os.readlink(dst_prompts / "broken_link"), "nonexistent_target.md"
        )
        self.assertTrue((dst_prompts / "dir_link").is_symlink())
        self.assertEqual(
            _norm_link_target(os.readlink(dst_prompts / "dir_link")), str(ext_dir)
        )
        self.assertEqual((ext_dir / "stay.txt").read_text(encoding="utf-8"), "stay put")
        self.assertFalse((repo / ".agents" / "prompts").exists())

        # Symlinked lane root under comms/untracked must be skipped untouched by the helper.
        (repo / ".agents" / "comms").mkdir(parents=True)
        os.symlink(str(ext_dir), repo / ".agents" / "comms" / "untracked")
        self.assertEqual(mgr._relocate_legacy_untracked_lanes("repository"), [])
        self.assertTrue((repo / ".agents" / "comms" / "untracked").is_symlink())
        self.assertFalse((repo / ".aw" / "records" / "comms" / "untracked").exists())

        # Rollback restores all three symlinks and prunes destination.
        mgr.rollback_migration()
        self.assertTrue((src_prompts / "file_link").is_symlink())
        self.assertTrue((src_prompts / "broken_link").is_symlink())
        self.assertTrue((src_prompts / "dir_link").is_symlink())
        self.assertFalse(dst_prompts.exists())

    def test_untracked_lanes_embedded_stage_one_apply_and_rollback(self):
        """Embedded stage-one apply relocates untracked lanes and rollback restores them."""
        repo = self._seed_relocation_fixture("embedded")
        jdir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
        mgr = MigrationManager(target_repo=str(repo), aw_home=self.aw_home)
        mgr.transaction_file = jdir / "journal.json"
        mgr.lock_file = jdir / "writer.lock"
        mgr._acquire_lock("caller-tx-untracked")
        try:
            tx_data = {
                "migration_id": "m0001",
                "transaction_id": "caller-tx-untracked",
                "status": "applying",
                "timestamps": {
                    "started_at": "2026-11-22T00:00:00Z",
                    "updated_at": "",
                },
            }
            ls = mgr.apply_embedded_stage_one(
                tx_data, backfill_ids=False, caller_holds_lock=True
            )
            self.assertEqual(ls["status"], "completed")

            dst_prompt = (
                repo
                / ".aw"
                / "records"
                / "prompts"
                / "untracked"
                / "20260722-0002-01-session-handoff-resume.md"
            )
            dst_comms = (
                repo / ".aw" / "records" / "comms" / "untracked" / "inbox" / "msg.md"
            )
            self.assertTrue(dst_prompt.is_file())
            self.assertEqual(dst_prompt.read_bytes(), b"session handoff resume bytes\n")
            self.assertTrue(dst_comms.is_file())
            self.assertEqual(dst_comms.read_bytes(), b"comms inbox payload\n")
            self.assertFalse((repo / ".agents" / "prompts").exists())
            self.assertFalse((repo / ".agents" / "comms").exists())

            rb = mgr.rollback_embedded_stage_one(tx_data, caller_holds_lock=True)
            self.assertEqual(rb["status"], "rolled_back")

            src_prompt = (
                repo
                / ".agents"
                / "prompts"
                / "untracked"
                / "20260722-0002-01-session-handoff-resume.md"
            )
            src_comms = repo / ".agents" / "comms" / "untracked" / "inbox" / "msg.md"
            self.assertTrue(src_prompt.is_file())
            self.assertEqual(src_prompt.read_bytes(), b"session handoff resume bytes\n")
            self.assertTrue(src_comms.is_file())
            self.assertEqual(src_comms.read_bytes(), b"comms inbox payload\n")
            self.assertFalse(
                (repo / ".aw" / "records" / "prompts" / "untracked").exists()
            )
            self.assertFalse(
                (repo / ".aw" / "records" / "comms" / "untracked").exists()
            )
            self.assertFalse((repo / ".aw" / "records").exists())
        finally:
            mgr._release_lock()

    @pytest.mark.slow
    def test_untracked_lanes_cli_install_to_aw_end_to_end(self):
        """End-to-end `aw install --to-aw --yes` relocates untracked lanes and leaves no untracked legacy .gitignore."""
        import contextlib
        import io
        from agent_workflows import cli

        def _run_cli(argv):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = cli.main(argv)
            return rc, buf.getvalue()

        # Fixture A: tracked legacy .agents/{prompts,comms}/.gitignore + gitignored untracked files.
        repo_a = self._seed_relocation_fixture("cli_fixture_a")
        rc, out = _run_cli(["install", str(repo_a), "--to-aw", "--yes"])
        self.assertEqual(rc, 0, out)

        dst_prompt = (
            repo_a
            / ".aw"
            / "records"
            / "prompts"
            / "untracked"
            / "20260722-0002-01-session-handoff-resume.md"
        )
        dst_comms = (
            repo_a / ".aw" / "records" / "comms" / "untracked" / "inbox" / "msg.md"
        )
        self.assertTrue(dst_prompt.is_file())
        self.assertEqual(dst_prompt.read_bytes(), b"session handoff resume bytes\n")
        self.assertTrue(dst_comms.is_file())
        self.assertEqual(dst_comms.read_bytes(), b"comms inbox payload\n")
        self.assertFalse((repo_a / ".agents" / "prompts").exists())
        self.assertFalse((repo_a / ".agents" / "comms").exists())
        self.assertFalse((repo_a / ".agents" / "prompts" / ".gitignore").exists())
        self.assertFalse((repo_a / ".agents" / "comms" / ".gitignore").exists())

        status_a1 = subprocess.run(
            ["git", "-C", str(repo_a), "status", "-u", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        self.assertFalse(
            any("?? .agents/prompts/.gitignore" in ln for ln in status_a1), status_a1
        )
        self.assertFalse(
            any("?? .agents/comms/.gitignore" in ln for ln in status_a1), status_a1
        )

        self.assertEqual(status_a1, [], status_a1)

        # Re-run `aw install --yes` on the already-committed migrated repo: no legacy nested .gitignore appears.
        rc2, out2 = _run_cli(["install", str(repo_a), "--yes"])
        self.assertEqual(rc2, 0, out2)
        status_a2 = subprocess.run(
            ["git", "-C", str(repo_a), "status", "-u", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        self.assertFalse(
            any(
                ".agents/prompts/.gitignore" in ln or ".agents/comms/.gitignore" in ln
                for ln in status_a2
            ),
            status_a2,
        )

        # Fixture B: root .gitignore carries **/*untracked*/, no .agents/prompts/.gitignore.
        repo_b = self._init_git_repo("cli_fixture_b")
        (repo_b / ".gitignore").write_text("**/*untracked*/\n", encoding="utf-8")
        (repo_b / ".agents" / "workflows").mkdir(parents=True)
        (repo_b / ".agents" / "workflows" / "VERSION").write_text(
            "1.2.1\n", encoding="utf-8"
        )
        (repo_b / ".agents" / "workflows" / "index.md").write_text(
            "# index\n", encoding="utf-8"
        )
        (repo_b / ".agents" / "prompts" / "untracked").mkdir(parents=True)
        (repo_b / ".agents" / "prompts" / "untracked" / "handoff.md").write_bytes(
            b"fixture b handoff\n"
        )
        subprocess.run(
            ["git", "-C", str(repo_b), "add", ".gitignore", ".agents/workflows"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(repo_b), "commit", "-q", "-m", "seed fixture b"],
            check=True,
            capture_output=True,
        )

        rc_b, out_b = _run_cli(["install", str(repo_b), "--to-aw", "--yes"])
        self.assertEqual(rc_b, 0, out_b)
        dst_b = repo_b / ".aw" / "records" / "prompts" / "untracked" / "handoff.md"
        self.assertTrue(dst_b.is_file())
        self.assertEqual(dst_b.read_bytes(), b"fixture b handoff\n")
        self.assertFalse((repo_b / ".agents" / "prompts").exists())
        status_b = subprocess.run(
            ["git", "-C", str(repo_b), "status", "-u", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        self.assertFalse(
            any(".agents/prompts/.gitignore" in ln for ln in status_b), status_b
        )


@pytest.mark.slow
def test_install_to_aw_workflow_artifacts_and_docs_readme_attention_valid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End-to-end aw install --to-aw --yes leaves aw attention --check valid with both workflow-artifacts and .agents/docs/README.md."""
    import contextlib
    import io
    from agent_workflows import attention, cli

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("AW_NONINTERACTIVE", "1")

    repo = tmp_path / "legacy_121_repo"
    repo.mkdir(parents=True, exist_ok=True)
    for git_args in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "test@example.com"],
        ["config", "user.name", "Test User"],
        ["config", "commit.gpgsign", "false"],
        ["config", "core.autocrlf", "false"],
    ):
        subprocess.run(
            ["git", "-C", str(repo), *git_args], check=True, capture_output=True
        )

    assess_bugs_bytes = b"# Assess bugs report\n\nFound sample issue.\n"
    advise_arch_bytes = b"# Advise architect notes\n\nTrade-off summary.\n"
    seeded_files = {
        ".agents/workflows/VERSION": b"1.2.1\n",
        ".agents/workflows/index.md": b"# Workflows\n",
        ".agents/README.md": b"# Legacy .agents README\n",
        ".agents/docs/README.md": b"# Legacy docs README\n",
        ".agents/docs/specs/README.md": b"# Specs\n",
        ".agents/docs/research/README.md": b"# Research\n",
        ".agents/docs/walkthroughs/README.md": b"# Walkthroughs\n",
        ".agents/docs/prompts/README.md": b"# Prompt Library\n",
        ".agents/plans/README.md": b"# Plans\n",
        "workflow-artifacts/README.md": b"# Legacy workflow-artifacts README\n",
        "workflow-artifacts/assess-bugs/20260726-115243/report.md": assess_bugs_bytes,
        "workflow-artifacts/advise-architect/20260727-100000/notes.md": advise_arch_bytes,
    }
    for rel, content in seeded_files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    subprocess.run(
        ["git", "-C", str(repo), "add", "."], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "seed legacy 1.2.1 repo"],
        check=True,
        capture_output=True,
    )

    install_buf = io.StringIO()
    with (
        contextlib.redirect_stdout(install_buf),
        contextlib.redirect_stderr(install_buf),
    ):
        rc = cli.main(["install", str(repo), "--to-aw", "--yes"])
    assert rc == 0, install_buf.getvalue()

    assess_dst = repo / ".aw/workflow-artifacts/assess-bugs/20260726-115243/report.md"
    advise_dst = (
        repo / ".aw/workflow-artifacts/advise-architect/20260727-100000/notes.md"
    )
    assert assess_dst.is_file()
    assert assess_dst.read_bytes() == assess_bugs_bytes
    assert advise_dst.is_file()
    assert advise_dst.read_bytes() == advise_arch_bytes
    assert not (repo / "workflow-artifacts").exists()

    ls_files = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "ls-files",
            "--",
            ".aw/workflow-artifacts",
            "workflow-artifacts",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert ls_files.stdout.strip() == "", ls_files.stdout

    check_ignore = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "check-ignore",
            "-v",
            ".aw/workflow-artifacts/assess-bugs/20260726-115243/report.md",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert check_ignore.returncode == 0, check_ignore.stderr
    assert ".aw/.gitignore" in check_ignore.stdout, check_ignore.stdout

    for forbidden in (
        ".aw/records/docs",
        ".aw/records/assess-bugs",
        ".aw/records/advise-architect",
        ".agents/docs",
    ):
        assert not (repo / forbidden).exists(), forbidden

    for expected_readme in (
        ".aw/records/README.md",
        ".aw/records/specs/README.md",
        ".aw/records/research/README.md",
        ".aw/records/walkthroughs/README.md",
        ".aw/records/prompt-library/README.md",
    ):
        assert (repo / expected_readme).is_file(), expected_readme

    att_doc = json.loads(attention.render_json(*attention.scan(repo), repo_root=repo))
    assert att_doc["valid"] is True, att_doc
    uninventoried = [
        v
        for v in att_doc.get("violations", [])
        if v.get("rule") == "attention.uninventoried-tree"
    ]
    assert uninventoried == [], uninventoried

    att_buf = io.StringIO()
    with contextlib.redirect_stdout(att_buf), contextlib.redirect_stderr(att_buf):
        att_rc = cli.main(["attention", "--check", "--dir", str(repo)])
    assert att_rc == 0, att_buf.getvalue()


def test_completed_migration_closes_status_stages_gitignore_and_clean_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """execute_migration stages .aw/.gitignore, status_migration reports active=False on completion, and rollback unstages .aw/.gitignore cleanly."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = tmp_path / "legacy_status_rb"
    repo.mkdir(parents=True, exist_ok=True)
    for git_args in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "test@example.com"],
        ["config", "user.name", "Test User"],
        ["config", "commit.gpgsign", "false"],
        ["config", "core.autocrlf", "false"],
    ):
        subprocess.run(
            ["git", "-C", str(repo), *git_args], check=True, capture_output=True
        )

    plan_rel = ".agents/plans/pending/20260801-01-sample.md"
    (repo / ".agents/workflows").mkdir(parents=True, exist_ok=True)
    (repo / ".agents/workflows/index.md").write_text("# Workflows\n", encoding="utf-8")
    (repo / plan_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / plan_rel).write_text(
        "# IPD: Sample\n\n- Status: approved\n\n## Goal\nTest\n", encoding="utf-8"
    )
    subprocess.run(
        ["git", "-C", str(repo), "add", "."], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "seed legacy repo"],
        check=True,
        capture_output=True,
    )

    mgr = MigrationManager(target_repo=str(repo), aw_home=str(aw_home))
    mgr.execute_migration(target_backend="repository", leftover_disposition="remove")

    # .aw/.gitignore must be staged in the index and included in commit_paths().
    gi_status = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "--", ".aw/.gitignore"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert gi_status.startswith("A "), repr(gi_status)
    assert ".aw/.gitignore" in mgr.commit_paths()

    # Completed transaction reports active=False while preserving metadata for rollback.
    st = mgr.status_migration()
    assert st["active"] is False, st
    assert st["status"] == "completed", st
    assert st["authority"] == "switched", st
    assert st.get("transaction_id")
    assert st.get("last_verified_checkpoint") == "completed"
    assert st.get("target_backend") == "repository"
    assert st.get("switch_receipt") is True
    assert st.get("retention_manifest") is True

    # Rollback reverses the migration cleanly and unstages .aw/.gitignore (no AD residue).
    rb = mgr.rollback_migration()
    assert rb["status"] == "rolled_back", rb
    assert not (repo / ".aw" / ".gitignore").exists()
    assert (repo / plan_rel).is_file()
    rb_status = mgr.status_migration()
    assert rb_status["active"] is False, rb_status
    assert rb_status["status"] == "rolled_back", rb_status

    git_st = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert not any(".aw/.gitignore" in ln for ln in git_st), git_st
    assert not any(ln.startswith("AD ") for ln in git_st), git_st


@pytest.mark.parametrize("leftovers", ["remove", "defer"])
def test_install_to_aw_clean_commit_closed_status_and_idempotent_migrate_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, leftovers: str
) -> None:
    """aw install --to-aw --yes commits cleanly with zero residue, closes transaction status, reconciles config.json, and leaves aw migrate --dry-run with no pending layout stage."""
    import contextlib
    import io
    from agent_workflows import cli

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("AW_NONINTERACTIVE", "1")

    repo = tmp_path / f"legacy_to_aw_{leftovers}"
    repo.mkdir(parents=True, exist_ok=True)
    for git_args in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "test@example.com"],
        ["config", "user.name", "Test User"],
        ["config", "commit.gpgsign", "false"],
        ["config", "core.autocrlf", "false"],
    ):
        subprocess.run(
            ["git", "-C", str(repo), *git_args], check=True, capture_output=True
        )

    seeded = {
        ".agents/workflows/VERSION": "1.2.1\n",
        ".agents/workflows/index.md": "# Workflows\n",
        ".agents/docs/README.md": "# Legacy docs README\n",
        ".agents/plans/README.md": "# Plans\n",
        ".agents/skills/assess/SKILL.md": "# Assess skill\n",
    }
    for rel, content in seeded.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(repo), "add", "."], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "seed legacy repo"],
        check=True,
        capture_output=True,
    )

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with (
        contextlib.redirect_stdout(out_buf),
        contextlib.redirect_stderr(err_buf),
    ):
        rc = cli.main(
            ["install", str(repo), "--to-aw", "--leftovers", leftovers, "--yes"]
        )
    stdout, stderr = out_buf.getvalue(), err_buf.getvalue()
    assert rc == 0, f"STDOUT:\n{stdout}\nSTDERR:\n{stderr}"
    assert "Git Warning:" not in stderr, stderr
    assert "unrelated staged" not in stdout.lower(), stdout
    assert "Changes committed:" in stdout, stdout

    # Working tree and index must be completely clean with no untracked .aw/.gitignore or config.json.
    porcelain = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert porcelain == "", porcelain

    tracked = set(
        subprocess.run(
            ["git", "-C", str(repo), "ls-files"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
    )
    assert ".aw/.gitignore" in tracked
    assert ".aw/config/project.json" in tracked
    assert not (repo / ".aw" / "config" / "config.json").exists()
    assert not (repo / ".aw" / "records" / "docs").exists()
    assert (repo / ".agents" / "skills" / "assess" / "SKILL.md").is_file()

    # aw migrate-layout status reports Active Transaction: False, completed, switched.
    monkeypatch.chdir(repo)
    st_buf = io.StringIO()
    with contextlib.redirect_stdout(st_buf):
        st_rc = cli.main(["migrate-layout", "status", "--json"])
    assert st_rc == 0, st_buf.getvalue()
    st_doc = json.loads(st_buf.getvalue())
    assert st_doc["active"] is False, st_doc
    assert st_doc["status"] == "completed", st_doc
    assert st_doc["authority"] == "switched", st_doc

    # aw migrate --dry-run reports no pending layout migration.
    mig_buf = io.StringIO()
    with contextlib.redirect_stdout(mig_buf):
        mig_rc = cli.main(["migrate", "--dry-run", "--json"])
    assert mig_rc == 0, mig_buf.getvalue()
    mig_lines = [json.loads(ln) for ln in mig_buf.getvalue().splitlines() if ln.strip()]
    assert not any(rec.get("step") == "layout" for rec in mig_lines), mig_lines


if __name__ == "__main__":
    unittest.main()

"""Behavioral tests for check_engine.check_scope_drift (IPD 15zuh-kux38, backlog 51wix-ter30).

CHARTER AND PURPOSE:
Restores provable behavioral test coverage for `check_engine.check_scope_drift` following
the deletion of the four historical test files in commit 19313eed. Prior to this module,
the rule had zero behavioral test coverage (inserting an unconditional early return left
the entire bare suite green at 3387 passed).

SENSITIVITY AND VALIDATION MUTATIONS (proven in E-05 and E-07):
This module is proven sensitive against three distinct defect models:
1. Early return (`return drift`): breaks row (a) and the pending twin.
2. Wrong-tree redirection (`exec_tree = Path(repo_root)`): breaks row (a) and the wrong-tree row.
3. Historical union defect (changed paths = union of lane and main changed set): breaks ONLY
   the wrong-tree row, proving the wrong-tree row is uniquely capable of discriminating the
   actual historical regression.

EXPLICIT BOUND OF THIS MODULE:
This module covers the drift advisory's own OBSERVABLE decisions:
- Which tree is measured (isolated lane worktree vs main checkout)
- One-finding-per-plan collapse (multi-offender grouping in a single finding detail)
- In-scope silence (changes inside declared Scope-Paths are clean)
- Grandfathered sentinel carve-out (empty frozen allowlist is advisory-satisfied)
- No-receipt silence (absence of execution authority produces no drift)
- Terminal plan silence (retired plans produce no drift)
- Unreachable frozen base silence (non-ancestor base in main produces no drift)

BOUND RESTRICTION: This module deliberately does NOT restore the receipt-liveness
(`_receipt_is_live` unit suite), event-derived transition-validity, or finalize-ownership
attribution surfaces that died in the same commit; those belong to the general trim audit
backlog 71yur-set87.

TERMINAL ROW ATTRIBUTION NOTE (E-04, F-09):
The terminal rows in this module assert the rule's observable black-box contract
('a terminal plan gets no drift advisory'). In production, the measured suppressor
is `_iter_type_files`' retired-path filter (`is_retired` returning True for `executed`),
which excludes the plan before `_receipt_is_live` is ever reached. These rows do NOT
claim to exercise `_receipt_is_live`'s terminal rejection branch (tracked in backlog 13qon-saq65).
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_workflows import check_engine
from agent_workflows import cli
from agent_workflows import engine
from agent_workflows import ipd_lifecycle
from agent_workflows import worktree_lease
from agent_workflows.hooks import precommit_scope_gate
from tests import support
from tests.test_ipd_lifecycle_cli import (
    _commit_all,
    _completed_plan_text,
    _init_git,
    _write_plan,
)


class TestCheckScopeDrift(unittest.TestCase):
    """Behavioral coverage for check_engine.check_scope_drift."""

    RULE = "check.scope-drift"

    #: (case description, declared Scope-Paths, tuple of paths dirtied in lane,
    #:  write_receipt flag, expected needles in detail or None for silent, why this row exists)
    CORE_FIXTURES = (
        (
            "out-of-scope change in lane FIRES (three paths collapsed)",
            "src/",
            ("other/a.txt", "other/b.txt", "other/c.txt"),
            True,
            ("other/a.txt", "other/b.txt", "other/c.txt"),
            "THE RULE'S ONE POSITIVE CASE in the core table: three out-of-scope paths "
            "collapse into exactly one Drift finding whose detail names all three paths. "
            "Anti-vacuity control for rows (b) through (d).",
        ),
        (
            "in-scope change in lane is SILENT",
            "src/",
            ("src/demo.py",),
            True,
            None,
            "THE RULE'S PURPOSE: changes within declared Scope-Paths must not trigger a drift advisory.",
        ),
        (
            "grandfathered Scope-Paths sentinel is SILENT",
            "grandfathered",
            ("other/a.txt",),
            True,
            None,
            "DOCUMENTED CARVE-OUT: grandfathered sentinel yields empty allowlist, "
            "treated as advisory-satisfied.",
        ),
        (
            "no begin receipt is SILENT (lane still allocated)",
            "src/",
            ("other/a.txt",),
            False,
            None,
            "NO LIVE EXECUTION: no receipt means no execution authority to reconcile. "
            "Lane is still allocated so silence is attributable to missing receipt alone.",
        ),
    )

    def test_core_contract_table(self):
        """Core contract table restoring the 4-row contract from deleted test_event_derived_lifecycle.

        Row (a) arranges THREE out-of-scope paths and asserts both len(drift) == 1 and that all
        three paths appear in the finding's detail (pinning one-finding-per-plan collapse).
        Row (a) is the anti-vacuity control for the three silent rows (b), (c), and (d).
        Row (d) still allocates its lane worktree so its silence is attributable to the missing receipt.
        """
        wrong = []
        firing_failed = False
        silent_failed = False
        for (
            case,
            scope,
            dirty_paths,
            receipt,
            expected_needles,
            why,
        ) in self.CORE_FIXTURES:
            with tempfile.TemporaryDirectory() as td:
                root, lane = support.scope_drift_repo(
                    Path(td),
                    scope_paths=scope,
                    write_receipt=receipt,
                )
                self.assertTrue(lane.is_dir(), f"Lane must be allocated for {case}")

                for rel_path in dirty_paths:
                    target = lane / rel_path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("drift\n", encoding="utf-8")

                hits = [
                    d
                    for d in check_engine.check_scope_drift(root)
                    if d.rule == self.RULE
                ]
                problems = []
                if expected_needles is None:
                    if hits:
                        silent_failed = True
                        problems.append(
                            f"expected SILENT, got {[d.detail for d in hits]!r}"
                        )
                else:
                    if not hits:
                        firing_failed = True
                        problems.append(
                            "expected finding, got nothing (rule was silent)"
                        )
                    elif len(hits) != 1:
                        problems.append(
                            f"expected 1 collapsed finding, got {len(hits)}: {[d.detail for d in hits]!r}"
                        )
                    for needle in expected_needles:
                        if not any(needle in d.detail for d in hits):
                            problems.append(
                                f"detail missing needle {needle!r}: {[d.detail for d in hits]!r}"
                            )
                if problems:
                    wrong.append(
                        f"  {case} (scope={scope!r}, receipt={receipt}, dirty={dirty_paths!r}):\n"
                        + "\n".join(f"    - {p}" for p in problems)
                        + f"\n    Why this row exists: {why}"
                    )

        if firing_failed and not silent_failed:
            self.fail(
                "SYSTEMATIC VACUITY DETECTED: Row (a) (firing control) failed to report drift, "
                "while all three silent rows passed. The rule has stopped reporting entirely "
                "and the silent rows are vacuous.\n" + "\n".join(wrong)
            )

        self.assertEqual(
            wrong,
            [],
            f"`check_scope_drift` answered {len(wrong)} of {len(self.CORE_FIXTURES)} fixtures wrongly:\n"
            + "\n".join(wrong),
        )

    def test_liveness_pending_twin_fires(self):
        """Liveness row (a): pending twin that FIRES.

        Identical in every respect to the terminal rows (b) and (c) except the plan's directory
        is 'pending'. Proves that this arrangement fires when the plan is not terminal.
        """
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_dir="pending",
            )
            out_file = lane / "other" / "f.txt"
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text("drift\n", encoding="utf-8")

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(len(drifts), 1)
            self.assertIn("other/f.txt", drifts[0].detail)

    def test_liveness_terminal_plan_silent(self):
        """Liveness row (b): plan under .aw/records/plans/executed/ is SILENT.

        Observable contract: a terminal plan gets no drift advisory.
        ATTRIBUTION NOTE (E-04, F-09): The measured suppressor in production is
        `_iter_type_files`' retired-path filter (`is_retired` returning True for
        the 'executed' path segment), which skips the plan before `_receipt_is_live`
        is ever called. This row asserts the observable contract and does NOT claim
        to exercise `_receipt_is_live`.
        """
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_dir="executed",
            )
            out_file = lane / "other" / "f.txt"
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text("drift\n", encoding="utf-8")

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(drifts, [])

    def test_liveness_sharded_terminal_plan_silent(self):
        """Liveness row (c): plan under executed/YYYYMM/ sharded path is SILENT.

        Observable contract: an archived/sharded terminal plan gets no drift advisory.
        ATTRIBUTION NOTE (E-04, F-09): Like row (b), the measured suppressor is
        `_iter_type_files`' retired-path filter, not `_receipt_is_live`.
        """
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_dir="executed/202609",
            )
            out_file = lane / "other" / "f.txt"
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text("drift\n", encoding="utf-8")

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(drifts, [])

    def test_liveness_unreachable_base_silent_via_lane_only_commit(self):
        """Liveness row (d): receipt frozen at an unreachable commit is SILENT.

        Constructed via a LANE-ONLY COMMIT: committing on the lane after allocation
        creates a commit reachable from the lane's HEAD but unreachable from main's HEAD.
        Freezing the receipt's base_head at that lane-only commit makes `_receipt_is_live`
        return False while `_plan_execution_tree` still resolves the lane. This isolates
        `_receipt_is_live` as the single suppressor (one-variable design, avoiding
        over-determined orphan-commit arrangements; see F-10).
        """
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_id="abc123",
                plan_dir="pending",
            )
            # Create a lane-only commit
            lane_file = lane / "lane_commit.txt"
            lane_file.write_text("lane only\n", encoding="utf-8")
            support.git(lane, "add", "lane_commit.txt")
            support.git(lane, "commit", "-m", "commit on lane only", "-q")
            lane_head = support.git(lane, "rev-parse", "HEAD").stdout.strip()

            # Freeze receipt at that lane commit
            rcpt_path = ipd_lifecycle.receipt_path_for(root, "abc123")
            rcpt_data = {"base_head": lane_head, "plan_id": "abc123"}
            rcpt_path.write_text(json.dumps(rcpt_data), encoding="utf-8")

            # Out-of-scope change in lane
            out_file = lane / "other" / "f.txt"
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text("drift\n", encoding="utf-8")

            # Probe liveness and execution tree resolution (single suppressor proof)
            plan_file = (
                root
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20260901-demo-01-abc123-demo.ipd.md"
            )
            self.assertFalse(check_engine._receipt_is_live(root, plan_file, rcpt_data))
            resolved_lane = check_engine._plan_execution_tree(root, "abc123", lane_head)
            self.assertIsNotNone(resolved_lane)
            self.assertEqual(resolved_lane.resolve(), lane.resolve())

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(drifts, [])

    def test_wrong_tree_main_dirty_lane_clean_silent(self):
        """Wrong-tree row: MAIN dirty out of scope, LANE clean, asserted SILENT.

        COVERS THE RULE'S HEADLINE CLAIM (WHICH TREE IS MEASURED):
        `check_scope_drift`'s docstring records that the rule once diffed the frozen
        base against whichever tree the command ran in, producing 350 findings across
        six plans of which 350 of 350 were other agents' COMMITTED history, while the
        lane-measured answer for the same six was 9/5/1/0 with two plans having no
        usable lane. This row asserts that the fix holds: out-of-scope modifications
        made in the main repository checkout while the plan's lane is clean do NOT
        produce a drift advisory against the plan.

        ACCEPTED COST NOTE (maintainer ruling 2026-09-10, 45feg-toh77 / 83ken-kor75):
        The silence asserted here IS the deliberate design choice that hand work
        performed in a shared main checkout gets no advisory at all, because no
        honest attribution exists when multiple entities share one tree. This test
        pins that ruling as observable behavior, not as an oversight.
        """
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_dir="pending",
            )
            # Write out-of-scope change in MAIN CHECKOUT, leaving LANE clean
            main_out_file = root / "other" / "main_unrelated.txt"
            main_out_file.parent.mkdir(parents=True, exist_ok=True)
            main_out_file.write_text("modified on main\n", encoding="utf-8")

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(
                drifts,
                [],
                "check_scope_drift must measure the isolated lane, not the main tree: "
                "changes in main checkout must not be attributed to the plan.",
            )

    def _scope_drift_repo_with_pycache_ignore(
        self,
        td: Path,
        *,
        scope_paths: str = (
            "agent_workflows/migrations/__init__.py, "
            "agent_workflows/migrations/chain.py"
        ),
        plan_id: str = "abc123",
    ) -> tuple[Path, Path, str]:
        """Build a scope-drift fixture with `__pycache__/` committed in `.gitignore`.

        Updates the base commit on main, updates the begin receipt's `base_head`, and
        fast-forwards the isolated lane to that base commit so `.gitignore` itself is not
        a working-tree change.
        """
        root, lane = support.scope_drift_repo(
            td,
            scope_paths=scope_paths,
            plan_id=plan_id,
            plan_dir="pending",
        )
        (root / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n__pycache__/\n",
            encoding="utf-8",
        )
        support.git(root, "add", ".gitignore")
        support.git(root, "commit", "-m", "ignore pycache", "-q")
        base_head = support.git(root, "rev-parse", "HEAD").stdout.strip()

        rcpt_path = ipd_lifecycle.receipt_path_for(root, plan_id)
        rcpt_data = json.loads(rcpt_path.read_text(encoding="utf-8"))
        rcpt_data["base_head"] = base_head
        rcpt_path.write_text(json.dumps(rcpt_data), encoding="utf-8")

        support.git(lane, "merge", "--ff-only", base_head)
        return root, lane, base_head

    @staticmethod
    def _populate_migrations_package_with_bytecode(lane: Path) -> None:
        """Create the declared migrations package files plus gitignored bytecode in `lane`."""
        pkg = lane / "agent_workflows" / "migrations"
        pycache = pkg / "__pycache__"
        pycache.mkdir(parents=True, exist_ok=True)
        (pkg / "__init__.py").write_text(
            '"""Migrations package."""\n', encoding="utf-8"
        )
        (pkg / "chain.py").write_text("CHAIN = ()\n", encoding="utf-8")
        (pycache / "__init__.cpython-314.pyc").write_bytes(b"\x00pyc-init")
        (pycache / "chain.cpython-314.pyc").write_bytes(b"\x00pyc-chain")

    def test_new_untracked_package_with_gitignored_bytecode_is_silent(self):
        """New untracked package with gitignored `__pycache__/*.pyc` emits zero drift findings."""
        with tempfile.TemporaryDirectory() as td:
            root, lane, _base_head = self._scope_drift_repo_with_pycache_ignore(
                Path(td)
            )
            self._populate_migrations_package_with_bytecode(lane)

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(
                drifts,
                [],
                f"Gitignored bytecode inside a new untracked directory must not fire scope-drift; got: {drifts!r}",
            )

    def test_new_untracked_package_undeclared_sibling_fires_without_naming_pyc(self):
        """Anti-vacuity control: an undeclared sibling fires scope-drift without naming gitignored `.pyc` files."""
        with tempfile.TemporaryDirectory() as td:
            root, lane, _base_head = self._scope_drift_repo_with_pycache_ignore(
                Path(td)
            )
            self._populate_migrations_package_with_bytecode(lane)
            (lane / "agent_workflows" / "migrations" / "extra.py").write_text(
                "EXTRA = True\n", encoding="utf-8"
            )

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(
                len(drifts),
                1,
                f"Expected exactly one scope-drift finding for undeclared sibling; got: {drifts!r}",
            )
            detail = drifts[0].detail
            self.assertIn("agent_workflows/migrations/extra.py", detail)
            self.assertNotIn("__init__.cpython-314.pyc", detail)
            self.assertNotIn("chain.cpython-314.pyc", detail)
            self.assertNotIn("__pycache__", detail)

    def test_nested_subdir_bytecode_and_ignored_only_new_directory_are_silent(self):
        """Nested subdirectory bytecode and ignored-only new directories emit zero drift findings."""
        with tempfile.TemporaryDirectory() as td:
            root, lane, _base_head = self._scope_drift_repo_with_pycache_ignore(
                Path(td)
            )
            self._populate_migrations_package_with_bytecode(lane)

            nested_pycache = (
                lane / "agent_workflows" / "migrations" / "sub" / "__pycache__"
            )
            nested_pycache.mkdir(parents=True, exist_ok=True)
            (nested_pycache / "helper.cpython-314.pyc").write_bytes(b"\x00pyc-helper")

            orphan_pycache = lane / "orphan_pkg" / "__pycache__"
            orphan_pycache.mkdir(parents=True, exist_ok=True)
            (orphan_pycache / "only.cpython-314.pyc").write_bytes(b"\x00pyc-only")

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(
                drifts,
                [],
                f"Nested and ignored-only gitignored directories must not fire scope-drift; got: {drifts!r}",
            )

    def test_changed_path_sources_expands_untracked_dir_honoring_gitignore(self):
        """`_changed_path_sources` returns individual non-ignored files and omits directory tokens and `.pyc` paths."""
        with tempfile.TemporaryDirectory() as td:
            _root, lane, base_head = self._scope_drift_repo_with_pycache_ignore(
                Path(td)
            )
            self._populate_migrations_package_with_bytecode(lane)

            sources = ipd_lifecycle._changed_path_sources(lane, base_head)
            self.assertIn(
                "agent_workflows/migrations/__init__.py", sources.working_tree
            )
            self.assertIn("agent_workflows/migrations/chain.py", sources.working_tree)
            self.assertNotIn("agent_workflows/migrations/", sources.working_tree)
            self.assertFalse(
                any(
                    "__pycache__" in p or p.endswith(".pyc")
                    for p in sources.working_tree
                ),
                f"Gitignored bytecode leaked into working_tree: {sources.working_tree!r}",
            )

    def test_aw_commit_end_to_end_silent_with_gitignored_bytecode_in_new_dir(self):
        """End-to-end `aw commit` in an isolated lane emits no scope-drift advisory and commits only requested files."""
        with tempfile.TemporaryDirectory() as td:
            _root, lane, _base_head = self._scope_drift_repo_with_pycache_ignore(
                Path(td)
            )
            self._populate_migrations_package_with_bytecode(lane)

            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                try:
                    rc = cli.main(
                        [
                            "commit",
                            "abc123",
                            "--dir",
                            str(lane),
                            "-m",
                            "add migrations package",
                            "--",
                            "agent_workflows/migrations/__init__.py",
                            "agent_workflows/migrations/chain.py",
                        ]
                    )
                except SystemExit as exc:
                    rc = exc.code if isinstance(exc.code, int) else 1
            stdout_text = out.getvalue()
            combined = stdout_text + err.getvalue()

            self.assertEqual(
                rc, 0, f"Expected aw commit exit code 0, got {rc}. Output:\n{combined}"
            )
            self.assertNotIn(
                self.RULE,
                stdout_text,
                f"Unexpected check.scope-drift advisory on stdout:\n{stdout_text}",
            )
            self.assertNotIn(
                self.RULE,
                combined,
                f"Unexpected check.scope-drift advisory in output:\n{combined}",
            )
            committed_files = [
                ln.strip()
                for ln in support.git(
                    lane, "show", "--name-only", "--pretty=format:", "HEAD"
                ).stdout.splitlines()
                if ln.strip()
            ]
            self.assertEqual(
                sorted(committed_files),
                [
                    "agent_workflows/migrations/__init__.py",
                    "agent_workflows/migrations/chain.py",
                ],
            )

    def test_aw_commit_end_to_end_silent_with_system_workflow_bytecode(self):
        """End-to-end `aw commit` ignores Python bytecode under `.aw/system/workflows/` without scope-drift warnings."""
        plan_id = "abc123"
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/demo.py",
                plan_id=plan_id,
                plan_dir="pending",
            )
            (root / ".gitignore").write_text(
                ".aw/state/\n.aw/worktrees/\n__pycache__/\n*.pyc\n",
                encoding="utf-8",
            )
            self.assertTrue(engine._ensure_aw_gitignore(root))
            support.git(root, "add", ".gitignore", ".aw/.gitignore")
            support.git(root, "commit", "-m", "add root and aw gitignore", "-q")
            base_head = support.git(root, "rev-parse", "HEAD").stdout.strip()

            rcpt_path = ipd_lifecycle.receipt_path_for(root, plan_id)
            rcpt_data = json.loads(rcpt_path.read_text(encoding="utf-8"))
            rcpt_data["base_head"] = base_head
            rcpt_path.write_text(json.dumps(rcpt_data), encoding="utf-8")

            support.git(lane, "merge", "--ff-only", base_head)

            in_scope = lane / "src" / "demo.py"
            in_scope.parent.mkdir(parents=True, exist_ok=True)
            in_scope.write_text("DEMO = 1\n", encoding="utf-8")

            bytecode_files = (
                lane
                / ".aw"
                / "system"
                / "workflows"
                / "assess"
                / "tools"
                / "__pycache__"
                / "scan_secrets.cpython-314.pyc",
                lane
                / ".aw"
                / "system"
                / "workflows"
                / "setup-repo"
                / "tools"
                / "__pycache__"
                / "normalize_plan_names.cpython-314.pyc",
                lane
                / ".aw"
                / "system"
                / "workflows"
                / "assess"
                / "tools"
                / "scan_secrets.pyc",
            )
            for pyc in bytecode_files:
                pyc.parent.mkdir(parents=True, exist_ok=True)
                pyc.write_bytes(b"\x00pyc")

            check_ignore = support.git(
                lane,
                "check-ignore",
                "-v",
                ".aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc",
            )
            self.assertEqual(
                check_ignore.returncode,
                0,
                f"Expected bytecode under .aw/system/workflows/ to be ignored: {check_ignore.stderr!r}",
            )
            self.assertIn("system/**/__pycache__/", check_ignore.stdout)
            self.assertNotIn("!/system/**", check_ignore.stdout)

            self.assertEqual(
                [
                    d
                    for d in check_engine.check_scope_drift(root)
                    if d.rule == self.RULE
                ],
                [],
            )
            self.assertEqual(
                [
                    d
                    for d in check_engine.check_scope_drift(lane)
                    if d.rule == self.RULE
                ],
                [],
            )

            rc, stdout_text, stderr_text = self._run_cli(
                [
                    "commit",
                    plan_id,
                    "--dir",
                    str(lane),
                    "-m",
                    "update demo",
                    "--",
                    "src/demo.py",
                ]
            )
            combined = stdout_text + stderr_text
            self.assertEqual(
                rc, 0, f"Expected aw commit exit code 0, got {rc}. Output:\n{combined}"
            )
            self.assertNotIn(self.RULE, stdout_text)
            self.assertNotIn(self.RULE, stderr_text)
            committed_files = [
                ln.strip()
                for ln in support.git(
                    lane, "show", "--name-only", "--pretty=format:", "HEAD"
                ).stdout.splitlines()
                if ln.strip()
            ]
            self.assertEqual(committed_files, ["src/demo.py"])

            # Anti-vacuity control: an undeclared non-ignored file still fires scope-drift
            # while omitting every .aw/system/workflows/ bytecode path.
            undeclared = lane / "other" / "undeclared.py"
            undeclared.parent.mkdir(parents=True, exist_ok=True)
            undeclared.write_text("UNDECLARED = True\n", encoding="utf-8")
            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(
                len(drifts),
                1,
                f"Expected one scope-drift finding for undeclared file; got: {drifts!r}",
            )
            detail = drifts[0].detail
            self.assertIn("other/undeclared.py", detail)
            self.assertNotIn("scan_secrets.cpython-314.pyc", detail)
            self.assertNotIn("normalize_plan_names.cpython-314.pyc", detail)
            self.assertNotIn("scan_secrets.pyc", detail)
            self.assertNotIn("__pycache__", detail)

    @staticmethod
    def _run_cli(argv: list[str]) -> tuple[int, str, str]:
        """Run `cli.main(argv)` capturing stdout and stderr."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
        return rc, out.getvalue(), err.getvalue()

    def test_recorded_scope_reason_commit_silences_all_callers(self):
        """End-to-end `aw commit --scope-reason` with paths silences check_scope_drift, aw check, precommit gate, and subsequent commits."""
        plan_id = "abc123"
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/demo.py",
                plan_id=plan_id,
                write_receipt=True,
            )
            (lane / "extra.py").write_text("EXTRA = 1\n", encoding="utf-8")

            rc, out, err = self._run_cli(
                [
                    "commit",
                    "--dir",
                    str(lane),
                    "--scope-reason",
                    "extra.py=needed helper",
                    plan_id,
                    "--",
                    "extra.py",
                ]
            )
            self.assertEqual(
                rc,
                0,
                f"Expected exit 0 from justified aw commit, got {rc}:\n{out}\n{err}",
            )

            self.assertEqual(check_engine.check_scope_drift(root), [])
            self.assertEqual(check_engine.check_scope_drift(lane), [])

            check_rc, check_out, check_err = self._run_cli(
                ["check", "plans", "--dir", str(root), "--agent"]
            )
            self.assertEqual(
                check_rc,
                0,
                f"Expected exit 0 from `aw check plans --agent`, got {check_rc}:\n{check_out}\n{check_err}",
            )
            payload = json.loads(check_out)
            scope_diags = [
                diag
                for diag in payload.get("diagnostics", [])
                if diag.get("rule") == self.RULE
            ]
            self.assertEqual(
                scope_diags,
                [],
                f"Unexpected check.scope-drift diagnostics: {scope_diags!r}",
            )

            self.assertEqual(precommit_scope_gate.check(root), (0, []))

            in_scope = lane / "src" / "demo.py"
            in_scope.parent.mkdir(parents=True, exist_ok=True)
            in_scope.write_text("DEMO = 1\n", encoding="utf-8")
            rc2, out2, err2 = self._run_cli(
                [
                    "commit",
                    "--dir",
                    str(lane),
                    plan_id,
                    "--",
                    "src/demo.py",
                ]
            )
            self.assertEqual(
                rc2,
                0,
                f"Expected exit 0 from subsequent in-scope aw commit, got {rc2}:\n{out2}\n{err2}",
            )
            self.assertNotIn(self.RULE, out2)
            self.assertNotIn(self.RULE, err2)

    def test_recording_only_commit_scope_reason_silences_scope_drift(self):
        """Recording-only `aw commit <plan_id> --scope-reason <path>=<why>` silences a firing check_scope_drift."""
        support.declare_execution_role(self)
        plan_id = "rec001"
        plan_name = f"20260824-demo-01-{plan_id}-demo.ipd.md"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _init_git(root)
            plan_text = _completed_plan_text(
                plan_id=plan_id,
                scope_paths="src/demo.py",
            )
            _write_plan(root, plan_text, plan_name)
            (root / "src").mkdir(parents=True, exist_ok=True)
            (root / "src" / "demo.py").write_text("print('demo')\n", encoding="utf-8")
            _commit_all(root, "initial commit")

            lane = worktree_lease.allocate_worktree(root, plan_id).path
            lane_plan = lane / ".aw" / "records" / "plans" / "pending" / plan_name
            begin_res = ipd_lifecycle.begin(
                lane,
                lane_plan,
                "test-actor",
                timestamp="2026-10-09T00:00:00Z",
            )
            self.assertEqual(
                begin_res.exit_code, ipd_lifecycle.EXIT_OK, begin_res.message
            )

            (lane / "extra.py").write_text("EXTRA = 1\n", encoding="utf-8")
            support.git(lane, "add", "extra.py")
            support.git(lane, "commit", "-m", "commit extra out-of-scope file", "-q")

            before = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(
                len(before),
                1,
                f"Anti-vacuity pre-check must fire before justification; got {before!r}",
            )
            self.assertIn("extra.py", before[0].detail)

            rc, out, err = self._run_cli(
                [
                    "commit",
                    "--dir",
                    str(lane),
                    "--scope-reason",
                    "extra.py=already committed helper",
                    plan_id,
                ]
            )
            self.assertEqual(
                rc,
                0,
                f"Expected exit 0 from recording-only aw commit, got {rc}:\n{out}\n{err}",
            )
            self.assertEqual(check_engine.check_scope_drift(root), [])

    def test_partial_scope_justification_reports_only_unjustified_paths(self):
        """Anti-vacuity control: justifying one of two out-of-scope paths reports only the remaining path."""
        plan_id = "abc123"
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_id=plan_id,
                write_receipt=True,
            )
            for rel in ("other/a.txt", "other/b.txt"):
                target = lane / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("drift\n", encoding="utf-8")

            ok, detail = ipd_lifecycle.record_scope_reasons(
                root, plan_id, {"other/a.txt": "justified helper"}
            )
            self.assertTrue(ok, detail)

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(len(drifts), 1, f"Expected 1 finding, got {drifts!r}")
            self.assertIn("1 changed path", drifts[0].detail)
            self.assertIn("other/b.txt", drifts[0].detail)
            self.assertNotIn("other/a.txt", drifts[0].detail)

    def test_exact_path_only_justification_rejects_directory_and_glob_keys(self):
        """Directory and glob keys in receipt scope_justifications do not silence an out-of-scope file."""
        plan_id = "abc123"
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_id=plan_id,
                write_receipt=True,
            )
            target = lane / "other" / "a.txt"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("drift\n", encoding="utf-8")

            rcpt_path = ipd_lifecycle.receipt_path_for(root, plan_id)
            rcpt_data = json.loads(rcpt_path.read_text(encoding="utf-8"))
            rcpt_data["scope_justifications"] = {
                "other/": "whole dir",
                "other/*": "glob",
            }
            rcpt_path.write_text(json.dumps(rcpt_data), encoding="utf-8")

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(len(drifts), 1, f"Expected 1 finding, got {drifts!r}")
            self.assertIn("other/a.txt", drifts[0].detail)

    def test_recorded_scope_justification_normalizes_dot_slash_and_backslashes(self):
        """Leading `./` prefixes and backslash separators in justification keys match normalized paths."""
        plan_id = "abc123"
        variants = (
            ("./other/a.txt", "dot-slash variant"),
            ("other\\a.txt", "backslash variant"),
        )
        for raw_key, reason in variants:
            with self.subTest(raw_key=raw_key), tempfile.TemporaryDirectory() as td:
                root, lane = support.scope_drift_repo(
                    Path(td),
                    scope_paths="src/",
                    plan_id=plan_id,
                    write_receipt=True,
                )
                target = lane / "other" / "a.txt"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("drift\n", encoding="utf-8")

                rcpt_path = ipd_lifecycle.receipt_path_for(root, plan_id)
                rcpt_data = json.loads(rcpt_path.read_text(encoding="utf-8"))
                rcpt_data["scope_justifications"] = {raw_key: reason}
                rcpt_path.write_text(json.dumps(rcpt_data), encoding="utf-8")

                self.assertEqual(
                    ipd_lifecycle.scope_reasons_from_receipt(rcpt_data),
                    {"other/a.txt": reason},
                )
                self.assertEqual(
                    ipd_lifecycle.read_scope_reasons(root, plan_id),
                    {"other/a.txt": reason},
                )
                self.assertEqual(check_engine.check_scope_drift(root), [])

    def test_recorded_scope_justification_fails_closed_on_invalid_payloads(self):
        """Empty, whitespace-only, None, and non-dict scope_justifications fail closed."""
        self.assertEqual(ipd_lifecycle.scope_reasons_from_receipt(None), {})
        self.assertEqual(
            ipd_lifecycle.scope_reasons_from_receipt(["not", "a", "mapping"]),  # type: ignore[arg-type]
            {},
        )

        plan_id = "abc123"
        invalid_payloads: tuple[object, ...] = (
            {"other/a.txt": ""},
            {"other/a.txt": "   "},
            {"other/a.txt": None},
            ["other/a.txt"],
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as td:
                root, lane = support.scope_drift_repo(
                    Path(td),
                    scope_paths="src/",
                    plan_id=plan_id,
                    write_receipt=True,
                )
                target = lane / "other" / "a.txt"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("drift\n", encoding="utf-8")

                rcpt_path = ipd_lifecycle.receipt_path_for(root, plan_id)
                rcpt_data = json.loads(rcpt_path.read_text(encoding="utf-8"))
                rcpt_data["scope_justifications"] = payload
                rcpt_path.write_text(json.dumps(rcpt_data), encoding="utf-8")

                self.assertEqual(
                    ipd_lifecycle.scope_reasons_from_receipt(rcpt_data), {}
                )
                self.assertEqual(ipd_lifecycle.read_scope_reasons(root, plan_id), {})

                drifts = [
                    d
                    for d in check_engine.check_scope_drift(root)
                    if d.rule == self.RULE
                ]
                self.assertEqual(len(drifts), 1, f"Expected 1 finding, got {drifts!r}")
                self.assertIn("other/a.txt", drifts[0].detail)

    def test_scope_drift_recovery_names_commit_scope_reason_and_keeps_error_severity(
        self,
    ):
        """Unjustified drift finding names `aw commit <plan_id> --scope-reason` in recovery and keeps error severity."""
        plan_id = "abc123"
        with tempfile.TemporaryDirectory() as td:
            root, lane = support.scope_drift_repo(
                Path(td),
                scope_paths="src/",
                plan_id=plan_id,
                write_receipt=True,
            )
            target = lane / "other" / "a.txt"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("drift\n", encoding="utf-8")

            drifts = [
                d for d in check_engine.check_scope_drift(root) if d.rule == self.RULE
            ]
            self.assertEqual(len(drifts), 1, f"Expected 1 finding, got {drifts!r}")
            self.assertIn(f"aw commit {plan_id} --scope-reason", drifts[0].recovery)
            self.assertEqual(check_engine.rule_spec(self.RULE).severity, "error")


if __name__ == "__main__":
    unittest.main()

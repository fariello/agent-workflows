"""Behavioral tests for reusable IPD instance records, schema admission, and non-terminalization guards.

Covers specification 76hik-sih74 Section 4.7 primitives delivered by Set reuseipd Order 01 (62yub-xeq40):
- pre-execution lint and ipd_lifecycle.begin source-byte/dependency freezing
- ipd_lifecycle.finalize / finalize_precheck / consume_begin_receipt non-terminalization behavior
- artifact_meta.validate_transition_edge and hooks.executed_transition_gate reusable guards
- reusable_ipd atomic instance record persistence, path/leak validation, and all three Section 4.7 predicates
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as AM
from agent_workflows import ipd_lifecycle as LC
from agent_workflows import ipd_lint as L
from agent_workflows import reusable_ipd as RI
from agent_workflows.hooks import executed_transition_gate as GATE
from tests import support
from tests.record_builder import RecordBuilder


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )


def _init_git(root: Path) -> None:
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")


def _commit_all(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD").stdout.strip()


def _valid_e_items() -> Dict[str, Dict[str, Any]]:
    return {"E-01": {"execution_state": "performed"}}


def _valid_v_items() -> Dict[str, Dict[str, Any]]:
    return {
        "V-01": {
            "result": "pass",
            "observed_evidence": "pytest tests/test_demo.py -> 1 passed in 0.05s",
            "evidence_bindings": [
                {
                    "kind": "command",
                    "ref": "pytest:tests/test_demo.py",
                    "sha256": hashlib.sha256(b"1 passed").hexdigest(),
                }
            ],
        }
    }


def _valid_scope_delta(
    *,
    in_scope: Optional[List[str]] = None,
    out_of_scope: Optional[List[str]] = None,
    widened: Optional[List[str]] = None,
    scope_result: str = "clean",
    scope_reasons: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    delta: Dict[str, Any] = {
        "in_scope_paths": list(in_scope or []),
        "out_of_scope_paths": list(out_of_scope or []),
        "widened_paths": list(widened or []),
        "scope_result": scope_result,
    }
    if scope_reasons is not None:
        delta["scope_reasons"] = dict(scope_reasons)
    return delta


@pytest.mark.core
class ReusableIpdBeginAndFinalizeTests(unittest.TestCase):
    """Test pre-execution lint, begin receipt freezing, finalize refusal, and receipt consumption."""

    REUSE_ID = "reu101"
    DEP_PENDING_ID = "dep202"
    DEP_EXEC_ID = "dep303"

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir(parents=True, exist_ok=True)
        (self.root / "tests").mkdir(parents=True, exist_ok=True)
        (self.root / "agent_workflows" / "demo.py").write_text(
            "VALUE = 1\n", encoding="utf-8"
        )
        (self.root / "tests" / "test_demo.py").write_text(
            "def test_ok(): assert True\n", encoding="utf-8"
        )
        self.reusable_plan = Path(
            RecordBuilder(self.root).plan(
                plan_id=self.REUSE_ID,
                set_name="reudemo",
                order=1,
                when="2026-12-29",
                slug="standing-check",
                status="reusable",
                disposition="reusable",
                scope_paths="agent_workflows/demo.py, tests/test_demo.py",
                item_dependencies="none",
            )
        )
        _commit_all(self.root, "init reusable plan repo")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_pre_execution_lint_and_begin_freeze_with_and_without_run_id(self) -> None:
        lint_res = L.lint_file(self.reusable_plan, checkpoint="pre-execution")
        self.assertEqual(
            lint_res.disposition, "conforming", f"diagnostics: {lint_res.diagnostics}"
        )

        expected_sha = hashlib.sha256(self.reusable_plan.read_bytes()).hexdigest()
        expected_rel = self.reusable_plan.relative_to(self.root).as_posix()

        # Explicit run_id
        res = LC.begin(
            self.root,
            self.reusable_plan,
            "codex/gpt-5",
            timestamp="2026-12-29T00:00:00Z",
            run_id="run-20261229T000000Z-100",
        )
        self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
        self.assertIsNotNone(res.receipt)
        assert res.receipt is not None
        self.assertTrue(res.receipt["is_reusable"])
        self.assertEqual(res.receipt["source_path"], expected_rel)
        self.assertEqual(res.receipt["source_status"], "reusable")
        self.assertEqual(res.receipt["source_bytes_sha256"], expected_sha)
        self.assertEqual(res.receipt["run_id"], "run-20261229T000000Z-100")
        self.assertEqual(res.receipt["item_dependencies"], [])
        self.assertTrue(res.receipt["dependencies_satisfied_at_start"])

        # consume_begin_receipt removes receipt cleanly without running finalize
        self.assertTrue(LC.consume_begin_receipt(self.root, self.REUSE_ID))
        self.assertIsNone(LC.read_receipt(self.root, self.REUSE_ID))
        self.assertFalse(LC.consume_begin_receipt(self.root, self.REUSE_ID))
        with self.assertRaises(ValueError):
            LC.consume_begin_receipt(self.root, "../escape")

        # Standalone invocation with run_id=None
        res2 = LC.begin(
            self.root,
            self.reusable_plan,
            "codex/gpt-5",
            timestamp="2026-12-29T01:00:00Z",
        )
        self.assertEqual(res2.exit_code, LC.EXIT_OK, res2.message)
        assert res2.receipt is not None
        self.assertIsNone(res2.receipt["run_id"])
        self.assertTrue(res2.receipt["is_reusable"])
        self.assertEqual(res2.receipt["source_bytes_sha256"], expected_sha)
        self.assertTrue(res2.receipt["dependencies_satisfied_at_start"])

    def test_begin_refuses_unresolved_and_unsatisfied_dependencies(self) -> None:
        # 1. Unresolved Item-Dependencies fails closed
        unresolved_plan = Path(
            RecordBuilder(self.root).plan(
                plan_id="reu102",
                set_name="reudemo",
                order=2,
                when="2026-12-29",
                slug="unresolved-deps",
                status="reusable",
                disposition="reusable",
                scope_paths="agent_workflows/demo.py",
                item_dependencies="unresolved",
            )
        )
        _commit_all(self.root, "add unresolved reusable plan")
        res_unres = LC.begin(
            self.root,
            unresolved_plan,
            "codex/gpt-5",
            timestamp="2026-12-29T00:00:00Z",
        )
        self.assertEqual(res_unres.exit_code, LC.EXIT_FINDINGS, res_unres.message)
        self.assertIsNone(LC.read_receipt(self.root, "reu102"))

        # 2. Unsatisfied executed:<pending-id> fails closed against on-disk authority
        RecordBuilder(self.root).plan(
            plan_id=self.DEP_PENDING_ID,
            set_name="depdemo",
            order=1,
            when="2026-12-29",
            slug="pending-dep",
            status="approved",
            disposition="pending",
            scope_paths="agent_workflows/demo.py",
            item_dependencies="none",
        )
        unsat_plan = Path(
            RecordBuilder(self.root).plan(
                plan_id="reu103",
                set_name="reudemo",
                order=3,
                when="2026-12-29",
                slug="unsatisfied-dep",
                status="reusable",
                disposition="reusable",
                scope_paths="agent_workflows/demo.py",
                item_dependencies=f"executed:{self.DEP_PENDING_ID}",
            )
        )
        _commit_all(self.root, "add unsatisfied reusable plan")
        res_unsat = LC.begin(
            self.root,
            unsat_plan,
            "codex/gpt-5",
            timestamp="2026-12-29T00:00:00Z",
        )
        self.assertEqual(res_unsat.exit_code, LC.EXIT_FINDINGS, res_unsat.message)
        self.assertIn(self.DEP_PENDING_ID, res_unsat.message)
        self.assertIsNone(LC.read_receipt(self.root, "reu103"))

        # 3. Satisfied executed:<executed-id> passes begin and records canonical tokens
        RecordBuilder(self.root).plan(
            plan_id=self.DEP_EXEC_ID,
            set_name="depdemo",
            order=2,
            when="2026-12-29",
            slug="executed-dep",
            status="executed",
            disposition="executed",
            scope_paths="agent_workflows/demo.py",
            item_dependencies="none",
        )
        sat_plan = Path(
            RecordBuilder(self.root).plan(
                plan_id="reu104",
                set_name="reudemo",
                order=4,
                when="2026-12-29",
                slug="satisfied-dep",
                status="reusable",
                disposition="reusable",
                scope_paths="agent_workflows/demo.py",
                item_dependencies=f"executed:{self.DEP_EXEC_ID}",
            )
        )
        _commit_all(self.root, "add satisfied reusable plan")
        res_sat = LC.begin(
            self.root,
            sat_plan,
            "codex/gpt-5",
            timestamp="2026-12-29T00:00:00Z",
        )
        self.assertEqual(res_sat.exit_code, LC.EXIT_OK, res_sat.message)
        assert res_sat.receipt is not None
        self.assertEqual(
            res_sat.receipt["item_dependencies"], [f"executed:{self.DEP_EXEC_ID}"]
        )
        self.assertTrue(res_sat.receipt["dependencies_satisfied_at_start"])

    def test_begin_refuses_bucket_and_status_mismatch(self) -> None:
        mismatched = Path(
            RecordBuilder(self.root).plan(
                plan_id="reu105",
                set_name="reudemo",
                order=5,
                when="2026-12-29",
                slug="mismatched-bucket",
                status="reusable",
                disposition="pending",
                scope_paths="agent_workflows/demo.py",
                item_dependencies="none",
            )
        )
        _commit_all(self.root, "add mismatched reusable plan")
        res = LC.begin(
            self.root,
            mismatched,
            "codex/gpt-5",
            timestamp="2026-12-29T00:00:00Z",
        )
        self.assertEqual(res.exit_code, LC.EXIT_FINDINGS, res.message)
        self.assertIn(RI.CODE_REUSE_SOURCE_STABLE, res.findings)
        self.assertIsNone(LC.read_receipt(self.root, "reu105"))

        # YAML front-matter mirror disagreeing with metadata log must also fail closed
        mirror_drift = Path(
            RecordBuilder(self.root).plan(
                plan_id="reu106",
                set_name="reudemo",
                order=6,
                when="2026-12-29",
                slug="mirror-drift",
                status="reusable",
                disposition="reusable",
                scope_paths="agent_workflows/demo.py",
                item_dependencies="none",
            )
        )
        txt = mirror_drift.read_text(encoding="utf-8")
        self.assertIn("status: reusable", txt)
        mirror_drift.write_text(
            txt.replace("status: reusable", "status: executed", 1), encoding="utf-8"
        )
        _commit_all(self.root, "add mirror-drifted reusable plan")
        res_drift = LC.begin(
            self.root,
            mirror_drift,
            "codex/gpt-5",
            timestamp="2026-12-29T00:00:00Z",
        )
        self.assertEqual(res_drift.exit_code, LC.EXIT_FINDINGS, res_drift.message)
        self.assertIn(RI.CODE_REUSE_SOURCE_STABLE, res_drift.findings)
        self.assertIn("disagrees with mirror status", res_drift.message)
        self.assertIsNone(LC.read_receipt(self.root, "reu106"))

    def test_finalize_and_finalize_precheck_refuse_reusable_terminalization(
        self,
    ) -> None:
        before_bytes = self.reusable_plan.read_bytes()

        # 1. finalize WITHOUT receipt -> IPD-REUSE-NO-TERMINAL-MOVE
        fin_no_rcpt = LC.finalize(
            self.root,
            self.reusable_plan,
            "codex/gpt-5",
            "attempt finalize without receipt",
            apply=True,
        )
        self.assertEqual(fin_no_rcpt.exit_code, LC.EXIT_FINDINGS)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, fin_no_rcpt.findings)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, fin_no_rcpt.message)
        self.assertTrue(self.reusable_plan.is_file())
        self.assertEqual(self.reusable_plan.read_bytes(), before_bytes)
        self.assertIsNone(LC.read_finalize_journal(self.root, self.REUSE_ID))

        # 2. finalize WITH --without-receipt (even without any approved commit) -> IPD-REUSE-NO-TERMINAL-MOVE
        fin_without = LC.finalize(
            self.root,
            self.reusable_plan,
            "codex/gpt-5",
            "attempt finalize --without-receipt",
            apply=True,
            without_receipt="skipped begin",
        )
        self.assertEqual(fin_without.exit_code, LC.EXIT_FINDINGS)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, fin_without.findings)

        # 3. finalize_precheck with receipt=None and without_receipt=None preserves FINDING_RECEIPT_NEVER_ISSUED
        pc_no_rcpt_code, _pc_msg, _pc_ev, pc_no_rcpt_findings = LC.finalize_precheck(
            self.root, self.reusable_plan
        )
        self.assertEqual(pc_no_rcpt_code, LC.EXIT_FINDINGS)
        self.assertIn(LC.FINDING_RECEIPT_NEVER_ISSUED, pc_no_rcpt_findings)
        self.assertNotIn(LC.FINDING_RECEIPT_ALREADY_FINALIZED, pc_no_rcpt_findings)

        # 4. finalize_precheck with --without-receipt -> IPD-REUSE-NO-TERMINAL-MOVE
        pc_wo_code, pc_wo_msg, _pc_wo_ev, pc_wo_findings = LC.finalize_precheck(
            self.root, self.reusable_plan, without_receipt="bypass attempt"
        )
        self.assertEqual(pc_wo_code, LC.EXIT_FINDINGS, pc_wo_msg)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, pc_wo_findings)

        # 5. Issue a real begin receipt, then both finalize and finalize_precheck refuse with IPD-REUSE-NO-TERMINAL-MOVE
        b_res = LC.begin(
            self.root,
            self.reusable_plan,
            "codex/gpt-5",
            timestamp="2026-12-29T00:00:00Z",
        )
        self.assertEqual(b_res.exit_code, LC.EXIT_OK, b_res.message)

        pc_rcpt_code, pc_rcpt_msg, _pc_rcpt_ev, pc_rcpt_findings = LC.finalize_precheck(
            self.root, self.reusable_plan
        )
        self.assertEqual(pc_rcpt_code, LC.EXIT_FINDINGS, pc_rcpt_msg)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, pc_rcpt_findings)

        fin_rcpt = LC.finalize(
            self.root,
            self.reusable_plan,
            "codex/gpt-5",
            "attempt finalize with receipt",
            apply=True,
        )
        self.assertEqual(fin_rcpt.exit_code, LC.EXIT_FINDINGS)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, fin_rcpt.findings)
        self.assertTrue(self.reusable_plan.is_file())
        self.assertEqual(self.reusable_plan.read_bytes(), before_bytes)


@pytest.mark.core
class ReusableTransitionEdgeAndGateTests(unittest.TestCase):
    """Test artifact_meta.validate_transition_edge and hooks.executed_transition_gate guards."""

    REUSE_ID = "reu201"

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        self.reusable_plan = Path(
            RecordBuilder(self.root).plan(
                plan_id=self.REUSE_ID,
                set_name="reugate",
                order=1,
                when="2026-12-29",
                slug="gate-check",
                status="reusable",
                disposition="reusable",
                scope_paths="agent_workflows/demo.py",
                item_dependencies="none",
            )
        )
        _commit_all(self.root, "init gate fixture")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_validate_transition_edge_refuses_reusable_to_executed_and_allows_retirements(
        self,
    ) -> None:
        ok_exec, reason_exec = AM.validate_transition_edge(
            "ipd", "reusable", "executed"
        )
        self.assertFalse(ok_exec)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, reason_exec)

        ok_done, reason_done = AM.validate_transition_edge("ipd", "reusable", "done")
        self.assertFalse(ok_done)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, reason_done)

        ok_sup, reason_sup = AM.validate_transition_edge(
            "ipd", "reusable", "superseded"
        )
        self.assertTrue(ok_sup, reason_sup)

        ok_ne, reason_ne = AM.validate_transition_edge(
            "ipd", "reusable", "not-executed"
        )
        self.assertTrue(ok_ne, reason_ne)

        ok_to_reuse, reason_to_reuse = AM.validate_transition_edge(
            "ipd", "approved", "reusable"
        )
        self.assertTrue(ok_to_reuse, reason_to_reuse)

    def test_executed_transition_gate_refuses_staged_git_mv_from_reusable_to_executed(
        self,
    ) -> None:
        exec_dir = self.root / ".aw" / "records" / "plans" / "executed"
        exec_dir.mkdir(parents=True, exist_ok=True)
        dest = exec_dir / self.reusable_plan.name
        _git(
            self.root,
            "mv",
            self.reusable_plan.relative_to(self.root).as_posix(),
            dest.relative_to(self.root).as_posix(),
        )
        rc, messages = GATE.check(self.root)
        self.assertEqual(rc, 1)
        self.assertTrue(
            any(RI.CODE_REUSE_NO_TERMINAL_MOVE in m for m in messages),
            f"expected IPD-REUSE-NO-TERMINAL-MOVE in {messages!r}",
        )

    def test_executed_transition_gate_refuses_staged_mirror_flip_to_executed(
        self,
    ) -> None:
        text = self.reusable_plan.read_text(encoding="utf-8")
        flipped = text.replace("status: reusable", "status: executed", 1)
        self.assertNotEqual(text, flipped)
        self.reusable_plan.write_text(flipped, encoding="utf-8")
        _git(self.root, "add", self.reusable_plan.relative_to(self.root).as_posix())
        rc, messages = GATE.check(self.root)
        self.assertEqual(rc, 1)
        self.assertTrue(
            any(RI.CODE_REUSE_NO_TERMINAL_MOVE in m for m in messages),
            f"expected IPD-REUSE-NO-TERMINAL-MOVE in {messages!r}",
        )

    def test_executed_transition_gate_refuses_staged_log_only_reusable_to_executed_tamper(
        self,
    ) -> None:
        meta_log = self.root / ".aw" / "records" / "meta" / f"{self.REUSE_ID}.jsonl"
        self.assertTrue(meta_log.is_file())
        lines = [
            json.loads(ln)
            for ln in meta_log.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        next_seq = max(int(ev.get("seq", 0)) for ev in lines) + 1
        next_append = max(int(ev.get("append", 0)) for ev in lines) + 1
        tamper_ev = {
            "seq": next_seq,
            "append": next_append,
            "ts": "2026-12-29T05:00:00Z",
            "actor": "tamper/agent",
            "op": "transition",
            "from": "reusable",
            "to": "executed",
            "message": "illegal tamper",
        }
        with meta_log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(tamper_ev) + "\n")
        _git(self.root, "add", meta_log.relative_to(self.root).as_posix())
        rc, messages = GATE.check(self.root)
        self.assertEqual(rc, 1)
        self.assertTrue(
            any(RI.CODE_REUSE_NO_TERMINAL_MOVE in m for m in messages),
            f"expected IPD-REUSE-NO-TERMINAL-MOVE in {messages!r}",
        )


@pytest.mark.core
class ReusableIpdPredicatesAndStorageTests(unittest.TestCase):
    """Test instance record storage validation and all three Section 4.7 verification predicates."""

    REUSE_ID = "reu301"
    RUN_ID = "run-20261229T020000Z-555"

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir(parents=True, exist_ok=True)
        (self.root / "tests").mkdir(parents=True, exist_ok=True)
        (self.root / "agent_workflows" / "demo.py").write_text(
            "VALUE = 1\n", encoding="utf-8"
        )
        (self.root / "tests" / "test_demo.py").write_text(
            "def test_ok(): assert True\n", encoding="utf-8"
        )
        self.reusable_plan = Path(
            RecordBuilder(self.root).plan(
                plan_id=self.REUSE_ID,
                set_name="reupred",
                order=1,
                when="2026-12-29",
                slug="pred-check",
                status="reusable",
                disposition="reusable",
                scope_paths="agent_workflows/demo.py, tests/test_demo.py",
                item_dependencies="none",
            )
        )
        self.base_head = _commit_all(self.root, "init predicate fixture")
        self.run_dir = self.root / ".aw" / "state" / "runs" / self.RUN_ID
        b_res = LC.begin(
            self.root,
            self.reusable_plan,
            "codex/gpt-5",
            timestamp="2026-12-29T02:00:00Z",
            run_id=self.RUN_ID,
        )
        self.assertEqual(b_res.exit_code, LC.EXIT_OK, b_res.message)
        assert b_res.receipt is not None
        self.receipt = b_res.receipt

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _build_valid_record(
        self,
        *,
        commits: Optional[List[str]] = None,
        scope_delta: Optional[Dict[str, Any]] = None,
        e_items: Optional[Dict[str, Dict[str, Any]]] = None,
        v_items: Optional[Dict[str, Dict[str, Any]]] = None,
        run_id: Optional[str] = None,
        source_bytes_sha256: Optional[str] = None,
        frozen_region_digest: Optional[str] = None,
    ) -> Dict[str, Any]:
        return RI.build_reusable_instance_record(
            run_id=run_id if run_id is not None else self.RUN_ID,
            plan_id=self.REUSE_ID,
            source_path=self.receipt["source_path"],
            source_bytes_sha256=(
                source_bytes_sha256
                if source_bytes_sha256 is not None
                else self.receipt["source_bytes_sha256"]
            ),
            frozen_region_digest=(
                frozen_region_digest
                if frozen_region_digest is not None
                else self.receipt["frozen_region_digest"]
            ),
            base_head=self.receipt["base_head"],
            e_items=e_items if e_items is not None else _valid_e_items(),
            v_items=v_items if v_items is not None else _valid_v_items(),
            scope_delta=(
                scope_delta if scope_delta is not None else _valid_scope_delta()
            ),
            commits=commits if commits is not None else [],
            verifier_verdict="pass",
        )

    def test_storage_path_and_leak_validation(self) -> None:
        # Invalid plan_id traversal rejected
        for bad_id in ("../evil", "a/b", "not-valid-id!!", ""):
            with self.assertRaises(ValueError):
                RI.instance_record_path(self.run_dir, bad_id)

        # Absolute and traversal source_path rejected
        for bad_path in (
            "/etc/passwd",
            "../outside.ipd.md",
            "a/../b.ipd.md",
            "C:\\x.ipd.md",
        ):
            rec = self._build_valid_record()
            rec["source_path"] = bad_path
            with self.assertRaises(ValueError):
                RI.write_reusable_instance_record(self.run_dir, rec)

        # Absolute and traversal scope_delta paths rejected
        rec_bad_scope = self._build_valid_record(
            scope_delta=_valid_scope_delta(in_scope=["../secret.py"])
        )
        with self.assertRaises(ValueError):
            RI.write_reusable_instance_record(self.run_dir, rec_bad_scope)

        rec_abs_scope = self._build_valid_record(
            scope_delta=_valid_scope_delta(out_of_scope=["/tmp/abs.py"])
        )
        with self.assertRaises(ValueError):
            RI.write_reusable_instance_record(self.run_dir, rec_abs_scope)

        # Leak-sanitizer blocks local home paths and session ids in scope_delta reasons and commits
        # (fragment-assembled so this test file itself remains leak-sanitizer clean).
        leaked_home = "/ho" + "me/jdoe/private"
        leaked_session = "ses_" + "1234567890ab"
        rec_leak_reason = self._build_valid_record(
            scope_delta=_valid_scope_delta(
                out_of_scope=["docs/note.md"],
                scope_result="reconciled",
                scope_reasons={"docs/note.md": f"copied from {leaked_home}"},
            )
        )
        with self.assertRaises(ValueError):
            RI.write_reusable_instance_record(self.run_dir, rec_leak_reason)

        rec_leak_commit = self._build_valid_record(commits=[f"{leaked_session}"])
        with self.assertRaises(ValueError):
            RI.write_reusable_instance_record(self.run_dir, rec_leak_commit)

        # Clean round-trip write, read, and list
        rec = self._build_valid_record()
        written = RI.write_reusable_instance_record(self.run_dir, rec)
        self.assertEqual(written, self.run_dir / "instances" / f"{self.REUSE_ID}.json")
        loaded = RI.read_reusable_instance_record(self.run_dir, self.REUSE_ID)
        self.assertEqual(loaded, rec)
        listed = RI.list_reusable_instance_records(self.run_dir)
        self.assertEqual(listed, [rec])

    def test_verify_reusable_source_stable_positive_and_negative_paths(self) -> None:
        # Clean unchanged standing source passes
        ok_res = RI.verify_reusable_source_stable(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertTrue(ok_res.ok, ok_res.message)
        self.assertEqual(ok_res.findings, ())

        # Unsatisfied start dependencies fails
        bad_dep = RI.verify_reusable_source_stable(
            self.root,
            self.REUSE_ID,
            self.receipt,
            dep_satisfied_at_start=False,
        )
        self.assertFalse(bad_dep.ok)
        self.assertEqual(bad_dep.code, RI.CODE_REUSE_SOURCE_STABLE)
        self.assertIn(RI.CODE_REUSE_SOURCE_STABLE, bad_dep.message)

        orig_bytes = self.reusable_plan.read_bytes()

        # Single-byte mutation fails
        self.reusable_plan.write_bytes(orig_bytes + b" ")
        mut_res = RI.verify_reusable_source_stable(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertFalse(mut_res.ok)
        self.assertEqual(mut_res.code, RI.CODE_REUSE_SOURCE_STABLE)
        self.reusable_plan.write_bytes(orig_bytes)

        # Line-ending edit (\n -> \r\n) fails raw-byte SHA-256 check
        crlf_bytes = orig_bytes.replace(b"\n", b"\r\n")
        self.assertNotEqual(orig_bytes, crlf_bytes)
        self.reusable_plan.write_bytes(crlf_bytes)
        crlf_res = RI.verify_reusable_source_stable(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertFalse(crlf_res.ok)
        self.assertEqual(crlf_res.code, RI.CODE_REUSE_SOURCE_STABLE)
        self.reusable_plan.write_bytes(orig_bytes)

        # Status flip fails (both uncommitted and committed)
        flipped = orig_bytes.decode("utf-8").replace(
            "status: reusable", "status: executed", 1
        )
        self.reusable_plan.write_text(flipped, encoding="utf-8")
        flip_res = RI.verify_reusable_source_stable(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertFalse(flip_res.ok)
        self.assertEqual(flip_res.code, RI.CODE_REUSE_SOURCE_STABLE)
        self.reusable_plan.write_bytes(orig_bytes)

        # Directory move fails
        moved_dir = self.root / ".aw" / "records" / "plans" / "executed"
        moved_dir.mkdir(parents=True, exist_ok=True)
        moved_path = moved_dir / self.reusable_plan.name
        _git(
            self.root,
            "mv",
            self.reusable_plan.relative_to(self.root).as_posix(),
            moved_path.relative_to(self.root).as_posix(),
        )
        move_res = RI.verify_reusable_source_stable(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertFalse(move_res.ok)
        self.assertEqual(move_res.code, RI.CODE_REUSE_SOURCE_STABLE)

    def test_verify_reusable_instance_record_read_only_and_mutating_paths(self) -> None:
        # 1. Missing file fails
        miss_res = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(miss_res.ok)
        self.assertEqual(miss_res.code, RI.CODE_REUSE_INSTANCE)

        # 2. Complete read-only instance record (zero commits) passes
        ro_rec = self._build_valid_record(commits=[])
        RI.write_reusable_instance_record(self.run_dir, ro_rec)
        ro_res = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt, expected_commits=[]
        )
        self.assertTrue(ro_res.ok, ro_res.message)

        # 3. Wrong run_id fails
        RI.write_reusable_instance_record(
            self.run_dir, self._build_valid_record(run_id="run-wrong")
        )
        bad_run = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(bad_run.ok)
        self.assertIn("run_id", bad_run.message)

        # 4. Stale source_bytes_sha256 fails
        RI.write_reusable_instance_record(
            self.run_dir,
            self._build_valid_record(source_bytes_sha256="0" * 64),
        )
        bad_sha = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(bad_sha.ok)
        self.assertIn("source_bytes_sha256", bad_sha.message)

        # 5. Stale frozen_region_digest fails
        RI.write_reusable_instance_record(
            self.run_dir,
            self._build_valid_record(frozen_region_digest="f" * 64),
        )
        bad_frz = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(bad_frz.ok)
        self.assertIn("frozen_region_digest", bad_frz.message)

        # 6. Missing V-item fails
        RI.write_reusable_instance_record(
            self.run_dir, self._build_valid_record(v_items={})
        )
        miss_v = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(miss_v.ok)
        self.assertIn("V-01", miss_v.message)

        # 7. Failing V-item fails
        fail_v_items = _valid_v_items()
        fail_v_items["V-01"]["result"] = "failed"
        RI.write_reusable_instance_record(
            self.run_dir, self._build_valid_record(v_items=fail_v_items)
        )
        fail_v = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(fail_v.ok)
        self.assertIn("V-01", fail_v.message)

        # 8. Empty observed_evidence fails
        empty_obs = _valid_v_items()
        empty_obs["V-01"]["observed_evidence"] = "   "
        RI.write_reusable_instance_record(
            self.run_dir, self._build_valid_record(v_items=empty_obs)
        )
        res_obs = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(res_obs.ok)
        self.assertIn("observed_evidence", res_obs.message)

        # 9. Missing evidence_bindings fails
        no_bind = _valid_v_items()
        no_bind["V-01"]["evidence_bindings"] = []
        RI.write_reusable_instance_record(
            self.run_dir, self._build_valid_record(v_items=no_bind)
        )
        res_bind = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(res_bind.ok)
        self.assertIn("evidence_bindings", res_bind.message)

        # 10. Unexplained out-of-scope path fails
        RI.write_reusable_instance_record(
            self.run_dir,
            self._build_valid_record(
                scope_delta=_valid_scope_delta(
                    out_of_scope=["docs/extra.md"], scope_result="reconciled"
                )
            ),
        )
        res_oos = RI.verify_reusable_instance_record(
            self.root, self.run_dir, self.REUSE_ID, self.receipt
        )
        self.assertFalse(res_oos.ok)
        self.assertIn("unexplained out-of-scope", res_oos.message)

        # 11. Complete mutating instance with verified run-owned commit passes,
        #     and commit-set mismatch fails.
        (self.root / "agent_workflows" / "demo.py").write_text(
            "VALUE = 2\n", encoding="utf-8"
        )
        _git(self.root, "add", "agent_workflows/demo.py")
        _git(
            self.root,
            "commit",
            "-q",
            "-m",
            f"update demo value\n\nAW-Run: {self.RUN_ID}\nAW-Item: {self.REUSE_ID}",
        )
        commit_sha = _git(self.root, "rev-parse", "HEAD").stdout.strip()

        mut_rec = self._build_valid_record(
            commits=[commit_sha],
            scope_delta=_valid_scope_delta(in_scope=["agent_workflows/demo.py"]),
        )
        RI.write_reusable_instance_record(self.run_dir, mut_rec)
        ok_mut = RI.verify_reusable_instance_record(
            self.root,
            self.run_dir,
            self.REUSE_ID,
            self.receipt,
            expected_commits=[commit_sha],
        )
        self.assertTrue(ok_mut.ok, ok_mut.message)

        # Mismatched expected_commits fails
        bad_commits = RI.verify_reusable_instance_record(
            self.root,
            self.run_dir,
            self.REUSE_ID,
            self.receipt,
            expected_commits=[],
        )
        self.assertFalse(bad_commits.ok)
        self.assertIn("commits", bad_commits.message)

        # Claiming commits=[] while a trailered AW-Item commit exists fails even without expected_commits
        omitted_commit_rec = self._build_valid_record(
            commits=[],
            scope_delta=_valid_scope_delta(in_scope=["agent_workflows/demo.py"]),
        )
        RI.write_reusable_instance_record(self.run_dir, omitted_commit_rec)
        res_omitted = RI.verify_reusable_instance_record(
            self.root,
            self.run_dir,
            self.REUSE_ID,
            self.receipt,
        )
        self.assertFalse(res_omitted.ok)
        self.assertEqual(res_omitted.code, RI.CODE_REUSE_INSTANCE)
        self.assertIn(commit_sha, res_omitted.message)

    def test_verify_reusable_no_terminal_move_positive_and_negative_paths(self) -> None:
        # 1. Clean execution passes
        ok_res = RI.verify_reusable_no_terminal_move(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertTrue(ok_res.ok, ok_res.message)

        # 2. Staged transition to executed in meta log fails
        meta_log = self.root / ".aw" / "records" / "meta" / f"{self.REUSE_ID}.jsonl"
        orig_meta = meta_log.read_text(encoding="utf-8")
        lines = [json.loads(ln) for ln in orig_meta.splitlines() if ln.strip()]
        next_seq = max(int(ev.get("seq", 0)) for ev in lines) + 1
        next_append = max(int(ev.get("append", 0)) for ev in lines) + 1
        tamper_ev = {
            "seq": next_seq,
            "append": next_append,
            "ts": "2026-12-29T05:00:00Z",
            "actor": "tamper/agent",
            "op": "transition",
            "from": "reusable",
            "to": "executed",
            "message": "illegal tamper",
        }
        meta_log.write_text(orig_meta + json.dumps(tamper_ev) + "\n", encoding="utf-8")
        _git(self.root, "add", meta_log.relative_to(self.root).as_posix())
        meta_res = RI.verify_reusable_no_terminal_move(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertFalse(meta_res.ok)
        self.assertEqual(meta_res.code, RI.CODE_REUSE_NO_TERMINAL_MOVE)
        self.assertIn(RI.CODE_REUSE_NO_TERMINAL_MOVE, meta_res.message)

        # Restore meta log cleanly
        _git(
            self.root, "restore", "--staged", meta_log.relative_to(self.root).as_posix()
        )
        meta_log.write_text(orig_meta, encoding="utf-8")
        self.assertTrue(
            RI.verify_reusable_no_terminal_move(
                self.root, self.REUSE_ID, self.receipt
            ).ok
        )

        # 3. Staged git mv into executed/ fails
        exec_dir = self.root / ".aw" / "records" / "plans" / "executed"
        exec_dir.mkdir(parents=True, exist_ok=True)
        dest = exec_dir / self.reusable_plan.name
        _git(
            self.root,
            "mv",
            self.reusable_plan.relative_to(self.root).as_posix(),
            dest.relative_to(self.root).as_posix(),
        )
        staged_mv_res = RI.verify_reusable_no_terminal_move(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertFalse(staged_mv_res.ok)
        self.assertEqual(staged_mv_res.code, RI.CODE_REUSE_NO_TERMINAL_MOVE)

        # 4. Committed move into executed/ also fails
        _git(self.root, "commit", "-q", "-m", "illegal terminal move")
        committed_mv_res = RI.verify_reusable_no_terminal_move(
            self.root, self.REUSE_ID, self.receipt
        )
        self.assertFalse(committed_mv_res.ok)
        self.assertEqual(committed_mv_res.code, RI.CODE_REUSE_NO_TERMINAL_MOVE)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

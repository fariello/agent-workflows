"""Tests for orchestrator review readiness (spec 76hik-sih74 2.5d) and aw ipd coverage.

Validates:
E-01: review_readiness() four conditions, finding codes, and remedy constants.
E-02: human and agent renderings, deterministic findings, no absolute paths.
E-03: aw ipd coverage CLI verb, probe invocation, caching, and exits.
E-04: IPD-S408 and IPD-M112 in ipd_lint.py.
E-05: test coverage across conditions, fixtures, parity, and model-free linters.
E-06: check.orchestrator-not-review-ready in check_engine.py.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_meta, check_engine, coverage_record, ipd_lint
from agent_workflows import orchestrator_readiness as readiness
from agent_workflows import runner_shared as rs
from tests.record_builder import RecordBuilder, assert_field
from tests.test_ipd_lint import _CONFORMING_CHILD_BODY


def _init_repo(tmp_dir: Path) -> Path:
    repo = tmp_dir.resolve()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    return repo


def _make_orchestrator(
    repo: Path,
    *,
    id6: str = "orc001",
    setid: str = "tstset",
    status: str = "to-review",
    disposition: str = "pending",
    child_rows: list[tuple[str, str, str]] | None = None,
    checklist_item: str = "- [ ] E-01 CONFIRM chd001 REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
    omit_child_table: bool = False,
) -> Path:
    if child_rows is None:
        child_rows = [
            (
                "01",
                "chd001",
                f".aw/records/plans/pending/20261004-{setid}-01-chd001-test.ipd.md",
            )
        ]

    body_lines = [
        "## Goal",
        "",
        "Test orchestrator goal.",
        "",
        "## Detailed Implementation Checklist (TODO)",
        "",
        checklist_item,
        "",
    ]
    if not omit_child_table:
        body_lines.extend(
            [
                "## Child IPDs, sequence, and dependencies",
                "",
                "| Order | Id | Status | Plan | Depends on |",
                "|---|---|---|---|---|",
            ]
        )
        for ord_tok, c_id6, c_path in child_rows:
            body_lines.append(f"| {ord_tok} | {c_id6} | pending | {c_path} | none |")
        body_lines.append("")

    body_lines.extend(
        [
            "## Completion criteria (the whole Set is done only when)",
            "",
            "- None.",
            "",
            "## Cross-IPD validation",
            "",
            "- None.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- None.",
            "",
            "## Required tests / validation",
            "",
            "- None.",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting the Set complete)",
            "",
            "- [ ] V-01 validates E-01",
            "  - Required evidence: check.",
            "  - Observed evidence:",
            "  - Result: pending",
            "",
            "## Approval and execution gate",
            "",
            "- None.",
        ]
    )
    return Path(
        RecordBuilder(repo).plan(
            disposition=disposition,
            title=f"Orchestrator {id6}",
            when="2026-10-04",
            plan_role="orchestrator",
            id6=id6,
            set=setid,
            order=0,
            status=status,
            priority="medium",
            work_kind="chore",
            author="test",
            highest_e_allocated="01",
            scope_paths="none",
            item_dependencies="none",
            approval="2026-10-04, test approved" if status == "approved" else None,
            slug="test",
            history=[f"- 2026-10-04 {status} (test): created."],
            body="\n".join(body_lines),
            raw_fields={
                "Concern": "test concern.",
                "Scope": "test scope.",
            },
        )
    )


def _make_child(
    repo: Path,
    *,
    id6: str = "chd001",
    setid: str = "tstset",
    order: int = 1,
    status: str = "to-review",
    in_executed: bool = False,
    broken_lint: bool = False,
    disposition: str | None = None,
) -> Path:
    eff_disp = (
        disposition
        if disposition is not None
        else ("executed" if in_executed else "pending")
    )
    is_executed = in_executed or status == "executed"
    eff_status = "executed" if is_executed else status
    body = _CONFORMING_CHILD_BODY
    if is_executed:
        body = body.replace(
            "- [ ] E-01 do a thing.\n  - Depends on: none\n  - Expected outcome: the thing exists.\n  - Execution state: pending",
            "- [x] E-01 do a thing.\n  - Depends on: none\n  - Expected outcome: the thing exists.\n  - Execution state: performed",
        ).replace(
            "- [ ] V-01 validates E-01\n  - Required evidence: the thing is present at path X.\n  - Observed evidence:\n  - Result: pending",
            "- [x] V-01 validates E-01\n  - Required evidence: the thing is present at path X.\n  - Observed evidence: verified at path X.\n  - Result: pass",
        )
        history = [
            "- 2026-08-03 to-review (tester): created.",
            "- 2026-08-04 executed (tester): executed.",
        ]
    else:
        history = ["- 2026-08-03 to-review (tester): created."]
    if broken_lint:
        body = body.replace("## Goal", "## Broken")

    return Path(
        RecordBuilder(repo).plan(
            disposition=eff_disp,
            title=f"sample (Set {setid}, Order {order})",
            when="2026-10-04",
            plan_role="child",
            status=eff_status,
            work_kind="chore",
            priority="medium",
            set=setid,
            order=order,
            scope_paths="agent_workflows/demo.py",
            author="tester",
            id6=id6,
            slug="test",
            history=history,
            body=body,
            raw_fields={
                "Concern": "sample.",
                "Scope": "sample.",
                "Item-Dependencies": None,
                "Scope-Paths": None,
                "Highest E allocated": "01",
            },
        )
    )


class TestOrchestratorReadinessConditions(unittest.TestCase):
    """Test conditions 1-4 of orchestrator review readiness (spec 76hik-sih74 2.5d)."""

    def test_condition_1_child_table_unusable(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo, omit_child_table=True)
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_TABLE_UNUSABLE, codes)
            f = next(f for f in res.findings if f.code == readiness.CODE_TABLE_UNUSABLE)
            self.assertEqual(f.remedy, readiness.REMEDY_TABLE_UNUSABLE)
            self.assertEqual(f.subject, "orc001")

    def test_condition_1_child_unauthored(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            # chd001 is NOT created on disk
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_CHILD_UNAUTHORED, codes)
            f = next(
                f for f in res.findings if f.code == readiness.CODE_CHILD_UNAUTHORED
            )
            self.assertEqual(f.remedy, readiness.REMEDY_CHILD_UNAUTHORED)
            self.assertEqual(f.subject, "01")

    def test_condition_1_child_open_ended(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(
                repo,
                child_rows=[("03+", "unres", ".aw/records/plans/pending/none.ipd.md")],
            )
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_CHILD_OPEN_ENDED, codes)
            f = next(
                f for f in res.findings if f.code == readiness.CODE_CHILD_OPEN_ENDED
            )
            self.assertEqual(f.remedy, readiness.REMEDY_CHILD_OPEN_ENDED)
            self.assertEqual(f.subject, "03+")

    def test_condition_2_child_status_draft(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="draft")
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_CHILD_STATUS, codes)
            f = next(f for f in res.findings if f.code == readiness.CODE_CHILD_STATUS)
            self.assertEqual(f.remedy, readiness.REMEDY_CHILD_STATUS)
            self.assertEqual(f.subject, "chd001")

    def test_condition_2_child_fails_lint(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review", broken_lint=True)
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_CHILD_LINT, codes)
            f = next(f for f in res.findings if f.code == readiness.CODE_CHILD_LINT)
            self.assertEqual(f.remedy, readiness.REMEDY_CHILD_LINT)
            self.assertEqual(f.subject, "chd001")

    def test_condition_2_executed_child_under_executed_dir_is_ready(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(
                repo,
                child_rows=[
                    (
                        "01",
                        "chd001",
                        ".aw/records/plans/executed/20261004-tstset-01-chd001-test.ipd.md",
                    )
                ],
            )
            _make_child(repo, id6="chd001", status="executed", in_executed=True)
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertTrue(res.ready, [f.detail for f in res.findings])
            self.assertEqual(res.findings, ())

    def test_condition_2_child_status_terminal(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(
                repo,
                child_rows=[
                    (
                        "01",
                        "chd001",
                        ".aw/records/plans/not-executed/20261004-tstset-01-chd001-test.ipd.md",
                    )
                ],
            )
            _make_child(
                repo,
                id6="chd001",
                setid="tstset",
                order=1,
                status="not-executed",
                disposition="not-executed",
            )
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_CHILD_TERMINAL, codes)
            f = next(f for f in res.findings if f.code == readiness.CODE_CHILD_TERMINAL)
            self.assertEqual(f.remedy, readiness.REMEDY_CHILD_TERMINAL)
            self.assertEqual(f.subject, "chd001")
            self.assertIn("not-executed", f.detail)

    def test_condition_3_checklist_row_nonconforming(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(
                repo,
                checklist_item="- [ ] E-01 Untyped prose item without confirm\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
            )
            _make_child(repo, id6="chd001", status="to-review")
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_ROW_NONCONFORMING, codes)
            f = next(
                f for f in res.findings if f.code == readiness.CODE_ROW_NONCONFORMING
            )
            self.assertEqual(f.remedy, readiness.REMEDY_ROW_NONCONFORMING)

    def test_condition_4_coverage_record_absent(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review")
            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_COVERAGE_ABSENT, codes)
            f = next(
                f for f in res.findings if f.code == readiness.CODE_COVERAGE_ABSENT
            )
            self.assertEqual(f.remedy, readiness.REMEDY_COVERAGE_RECORD)
            self.assertEqual(f.subject, "orc001")

    def test_condition_4_coverage_record_stale(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review")
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            # Modify orchestrator text after record write (stale fingerprint)
            text = orch.read_text(encoding="utf-8")
            text = text.replace(
                "Test orchestrator goal.", "Modified goal that changes fingerprint."
            )
            orch.write_text(text, encoding="utf-8")

            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_COVERAGE_STALE, codes)
            f = next(f for f in res.findings if f.code == readiness.CODE_COVERAGE_STALE)
            self.assertEqual(f.remedy, readiness.REMEDY_COVERAGE_RECORD)

    def test_condition_4_coverage_fail_with_two_quotes(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review")
            quotes = ("uncovered obligation one", "uncovered obligation two")
            coverage_record.write(
                orch, "fail", quotes=quotes, model="fixture", tool="test"
            )

            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertFalse(res.ready)
            fail_findings = [
                f for f in res.findings if f.code == readiness.CODE_COVERAGE_FAIL
            ]
            self.assertEqual(len(fail_findings), 2)
            self.assertIn("obligation one", fail_findings[0].detail)
            self.assertIn("obligation two", fail_findings[1].detail)
            for f in fail_findings:
                self.assertEqual(f.remedy, readiness.REMEDY_COVERAGE_FAIL)

    def test_condition_4_could_not_ask(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review")

            def failing_asker(*args, **kwargs):
                return (rs.PROBE_ANSWER_COULD_NOT_ASK, "fake-model")

            res = readiness.review_readiness(repo, orch, ask=True, asker=failing_asker)
            self.assertFalse(res.ready)
            codes = [f.code for f in res.findings]
            self.assertIn(readiness.CODE_COVERAGE_COULD_NOT_ASK, codes)
            f = next(
                f
                for f in res.findings
                if f.code == readiness.CODE_COVERAGE_COULD_NOT_ASK
            )
            self.assertEqual(f.remedy, readiness.REMEDY_COVERAGE_COULD_NOT_ASK)

    def test_ready_orchestrator(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review")
            coverage_record.write(orch, "pass", model="fixture", tool="test")

            res = readiness.review_readiness(repo, orch, ask=False)
            self.assertTrue(res.ready)
            self.assertEqual(res.findings, ())
            self.assertTrue(res.cached)
            self.assertEqual(res.calls, 0)


class TestIpdM112LintCases(unittest.TestCase):
    """Test IPD-M112 lint rule for hand-written / malformed coverage records."""

    def test_m112_missing_fingerprint(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            # Inject coverage field without coverage_fingerprint in the metadata log
            log_path = repo / ".aw" / "records" / "meta" / "orc001.jsonl"
            events = [
                json.loads(line)
                for line in log_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            events[0]["fields"]["coverage"] = "pass"
            log_path.write_text(
                "\n".join(json.dumps(ev) for ev in events) + "\n", encoding="utf-8"
            )

            res = ipd_lint.lint_file(orch, checkpoint="author")
            diag_codes = [d.code for d in res.diagnostics]
            self.assertIn(ipd_lint.C_COVERAGE_RECORD, diag_codes)
            diag = next(
                d for d in res.diagnostics if d.code == ipd_lint.C_COVERAGE_RECORD
            )
            self.assertIn("aw ipd coverage", diag.message)

    def test_m112_fail_without_findings_section(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            coverage_record.write(
                orch, "fail", quotes=("some quote",), model="fixture", tool="test"
            )
            # Remove ## Coverage findings section
            text = orch.read_text(encoding="utf-8")
            lines = [
                line
                for line in text.splitlines()
                if not line.startswith("## Coverage findings")
                and not line.startswith('- "some quote"')
            ]
            orch.write_text("\n".join(lines), encoding="utf-8")

            res = ipd_lint.lint_file(orch, checkpoint="author")
            diag_codes = [d.code for d in res.diagnostics]
            self.assertIn(ipd_lint.C_COVERAGE_RECORD, diag_codes)

    def test_m112_no_matching_history_line(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            # Inject coverage + coverage_fingerprint directly into create event with no op=coverage history event
            log_path = repo / ".aw" / "records" / "meta" / "orc001.jsonl"
            events = [
                json.loads(line)
                for line in log_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            events[0]["fields"]["coverage"] = "pass"
            events[0]["fields"]["coverage_fingerprint"] = "deadbeef1234"
            log_path.write_text(
                "\n".join(json.dumps(ev) for ev in events) + "\n", encoding="utf-8"
            )

            res = ipd_lint.lint_file(orch, checkpoint="author")
            diag_codes = [d.code for d in res.diagnostics]
            self.assertIn(ipd_lint.C_COVERAGE_RECORD, diag_codes)


class TestIpdCoverageCommand(unittest.TestCase):
    """Test aw ipd coverage CLI invocation, caching, and exits."""

    def test_ipd_coverage_agent_bare_repo_no_args(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            cmd = [
                "python3",
                "-m",
                "agent_workflows",
                "ipd",
                "coverage",
                "--agent",
                "--dir",
                str(repo),
            ]
            env = dict(os.environ)
            proc = subprocess.run(
                cmd, capture_output=True, text=True, env=env, check=False
            )
            self.assertEqual(
                proc.returncode,
                2,
                f"Expected exit 2, got {proc.returncode}: {proc.stderr}",
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload.get("schema"), "aw.agent/v1")
            self.assertEqual(payload.get("cmd"), "ipd coverage")
            self.assertEqual(payload.get("exit"), 2)
            self.assertEqual(payload.get("outcome"), "cannot-run")

    def test_ipd_coverage_second_invocation_caching(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review")

            calls = 0

            def fake_asker(state, excerpt, host="oc", repo=None, runner=None, **kwargs):
                nonlocal calls
                calls += 1
                return (rs.PROBE_ANSWER_NO_EXECUTIONS, "fake-model")

            res1 = readiness.review_readiness(
                repo, orch, ask=True, asker=fake_asker, suppress_commit=True
            )
            self.assertTrue(res1.ready)
            self.assertFalse(res1.cached)
            self.assertEqual(res1.calls, 1)
            self.assertEqual(calls, 1)

            # Record was written to companion metadata log
            assert_field(orch, "coverage", "pass")
            ctx = artifact_meta.legacy_context(repo)
            st = artifact_meta.read("orc001", project_context=ctx)
            self.assertTrue(bool(st.fields.get("coverage_fingerprint")))
            hist = artifact_meta.history("orc001", project_context=ctx)
            self.assertTrue(
                any(
                    ev.get("op") == "coverage" and ev.get("coverage") == "pass"
                    for ev in hist
                )
            )

            # Second invocation on unchanged plan reads from plan and spends 0 calls
            res2 = readiness.review_readiness(
                repo, orch, ask=True, asker=fake_asker, suppress_commit=True
            )
            self.assertTrue(res2.ready)
            self.assertTrue(res2.cached)
            self.assertEqual(res2.calls, 0)
            self.assertEqual(calls, 1, "Second invocation must make zero probe calls")


class TestConsumerParityAndModelFreeLinters(unittest.TestCase):
    """Test parity across lint, check, and coverage, and assert linters never call model."""

    def test_parity_across_lint_check_and_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            # Create orchestrator with open-ended child row (Condition 1 finding)
            orch = _make_orchestrator(
                repo,
                child_rows=[("03+", "unres", ".aw/records/plans/pending/none.ipd.md")],
            )
            # Pre-write valid coverage record so coverage verb reads it instead of asking
            coverage_record.write(orch, "pass", model="fixture", tool="test")
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)

            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path.cwd())

            # 1. aw ipd lint --phase review-finalize
            lint_cmd = [
                "python3",
                "-m",
                "agent_workflows",
                "ipd",
                "lint",
                str(orch),
                "--phase",
                "review-finalize",
            ]
            lint_proc = subprocess.run(
                lint_cmd, cwd=repo, capture_output=True, text=True, env=env, check=False
            )
            self.assertNotEqual(lint_proc.returncode, 0)
            combined_lint = lint_proc.stdout + lint_proc.stderr
            self.assertIn(readiness.CODE_CHILD_OPEN_ENDED, combined_lint)

            # 2. aw check plans --agent
            check_cmd = [
                "python3",
                "-m",
                "agent_workflows",
                "check",
                "plans",
                "--agent",
                "--dir",
                str(repo),
            ]
            check_proc = subprocess.run(
                check_cmd,
                cwd=repo,
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(check_proc.returncode, 0)
            check_payload = json.loads(check_proc.stdout)
            check_rules = [
                d.get("rule", "") for d in check_payload.get("diagnostics", [])
            ]
            self.assertIn("check.orchestrator-not-review-ready", check_rules)

            # Check human output for the remedy
            check_human_cmd = [
                "python3",
                "-m",
                "agent_workflows",
                "check",
                "plans",
                "--dir",
                str(repo),
            ]
            check_human_proc = subprocess.run(
                check_human_cmd,
                cwd=repo,
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertIn(
                "author the missing child and its row", check_human_proc.stdout
            )

            # 3. aw ipd coverage --agent
            cov_cmd = [
                "python3",
                "-m",
                "agent_workflows",
                "ipd",
                "coverage",
                str(orch),
                "--agent",
                "--no-commit",
            ]
            cov_proc = subprocess.run(
                cov_cmd, cwd=repo, capture_output=True, text=True, env=env, check=False
            )
            self.assertEqual(cov_proc.returncode, 1)
            cov_payload = json.loads(cov_proc.stdout)
            cov_findings = cov_payload.get("data", {}).get("finding_codes", []) or [
                f.get("code")
                for item in cov_payload.get("data", {}).get("orchestrators", [])
                for f in item.get("findings", [])
            ]
            self.assertIn(readiness.CODE_CHILD_OPEN_ENDED, cov_findings)

    def test_lint_and_check_never_call_model(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = _make_orchestrator(repo)
            _make_child(repo, id6="chd001", status="to-review")

            def explode_if_called(*args, **kwargs):
                raise AssertionError("Model probe was called unexpectedly!")

            with mock.patch.object(rs, "ask_orchestrator_probe", explode_if_called):
                # Lint at review-finalize on orchestrator without coverage record
                res_lint = ipd_lint.lint_file(orch, checkpoint="review-finalize")
                self.assertFalse(res_lint.passing)

                # Check on orchestrator without coverage record
                findings = check_engine.check_orchestrator_not_review_ready(repo, orch)
                self.assertTrue(len(findings) > 0)


class TestOrchestratorReadinessRefusalStylingAndFormatting(unittest.TestCase):
    """Pin items 1-4 of E-05 (plan 58hat-yer23)."""

    def test_render_human_target_status_approved(self):
        f = readiness.Finding(
            code=readiness.CODE_CHILD_STATUS,
            subject="97jir-wiz78",
            detail="child 97jir-wiz78 has status 'draft' (must be to-review, reviewed, approved, auto-approved, or executed)",
            remedy="bring the child to `to-review` with `aw ipd set to-review 97jir-wiz78`",
        )
        r = readiness.ReviewReadiness(
            applies=True,
            ready=False,
            findings=(f,),
            id6="89sop-hok11",
            setid="setfoo",
        )
        rendered = readiness.render_human(r, target_status="approved")
        self.assertTrue(
            rendered.startswith(
                "Refusing to set approved for orchestrator 89sop-hok11 (set setfoo):"
            )
        )
        self.assertIn("97jir-wiz78", rendered)
        self.assertIn(
            "An orchestrator may not advance while a child in its Set is not ready",
            rendered,
        )

    def test_render_human_byte_identical_default_and_to_review(self):
        f = readiness.Finding(
            code=readiness.CODE_CHILD_STATUS,
            subject="97jir-wiz78",
            detail="child 97jir-wiz78 has status 'draft' (must be to-review, reviewed, approved, auto-approved, or executed)",
            remedy="bring the child to `to-review` with `aw ipd set to-review 97jir-wiz78`",
        )
        r = readiness.ReviewReadiness(
            applies=True,
            ready=False,
            findings=(f,),
            id6="89sop-hok11",
            setid="setfoo",
        )
        default_out = readiness.render_human(r)
        to_review_out = readiness.render_human(r, target_status="to-review")
        self.assertEqual(default_out, to_review_out)
        self.assertTrue(
            default_out.startswith("Orchestrator 89sop-hok11 is not ready for review:")
        )
        expected_lines = [
            "Orchestrator 89sop-hok11 is not ready for review:",
            "  - [child-status-not-ready] 97jir-wiz78: child 97jir-wiz78 has status 'draft' (must be to-review, reviewed, approved, auto-approved, or executed)",
            "    Remedy: bring the child to `to-review` with `aw ipd set to-review 97jir-wiz78`",
        ]
        self.assertEqual(default_out, "\n".join(expected_lines))

    def test_child_lint_question_extraction_and_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            c_path = ".aw/records/plans/pending/20261004-tstset-01-chd001-test.ipd.md"
            orch = _make_orchestrator(
                repo,
                id6="orc001",
                setid="tstset",
                child_rows=[("01", "chd001", c_path)],
            )
            child = _make_child(
                repo, id6="chd001", setid="tstset", order=1, status="to-review"
            )
            child_text = child.read_text(encoding="utf-8")
            child_text = child_text.replace(
                "### OQ-01: a question\n\n- Blocking: no",
                "### OQ-06: Which admitted forms does TRACE treat as mandatory?\n\n- Blocking: yes",
            )
            child.write_text(child_text, encoding="utf-8")

            res = readiness.review_readiness(repo, orch, ask=False)
            clf = [f for f in res.findings if f.code == readiness.CODE_CHILD_LINT]
            self.assertEqual(len(clf), 1)
            self.assertEqual(
                clf[0].questions,
                (("OQ-06", "Which admitted forms does TRACE treat as mandatory?"),),
            )
            rendered = readiness.render_human(res)
            self.assertIn(
                "OQ-06: Which admitted forms does TRACE treat as mandatory?", rendered
            )

            # Fallback when questions is empty
            f_fallback = readiness.Finding(
                code=readiness.CODE_CHILD_LINT,
                subject="chd001",
                detail="child chd001 fails author lint: IPD-Q501 unmatched",
                remedy="fix the child's named lint finding",
                questions=(),
            )
            r_fallback = readiness.ReviewReadiness(
                applies=True,
                ready=False,
                findings=(f_fallback,),
                id6="orc001",
                setid="tstset",
            )
            rendered_fb = readiness.render_human(r_fallback)
            self.assertIn(
                "child chd001 fails author lint: IPD-Q501 unmatched", rendered_fb
            )

    def test_term_styling_lifecycle_and_plain_escapes(self):
        from agent_workflows.term import Term, resolve_lifecycle

        f = readiness.Finding(
            code=readiness.CODE_CHILD_STATUS,
            subject="97jir-wiz78",
            detail="child 97jir-wiz78 has status 'draft' (must be to-review, reviewed, approved, auto-approved, or executed)",
            remedy="bring the child to `to-review` with `aw ipd set to-review 97jir-wiz78`",
        )
        r = readiness.ReviewReadiness(
            applies=True,
            ready=False,
            findings=(f,),
            id6="89sop-hok11",
            setid="setfoo",
        )

        # Plain text with term=None
        plain_out = readiness.render_human(r, target_status="approved", term=None)
        self.assertNotIn("\x1b", plain_out)

        # Plain text with Term(color=False)
        nocolor_term = Term(color=False)
        nocolor_out = readiness.render_human(
            r, target_status="approved", term=nocolor_term
        )
        self.assertNotIn("\x1b", nocolor_out)

        # Styled with Term(color=True)
        color_term = Term(color=True)
        color_out = readiness.render_human(r, target_status="approved", term=color_term)
        self.assertIn("\x1b", color_out)

        # Target status styled via Term.style_lifecycle_text
        expected_target_styled = color_term.style_lifecycle_text(
            "approved", resolve_lifecycle("plans", "approved")
        )
        self.assertIn(expected_target_styled, color_out)

        # Child id6 formatted via Term.format_lifecycle_compact
        expected_child_compact = color_term.format_lifecycle_compact(
            "97jir-wiz78", resolve_lifecycle("plans", "draft"), word=True
        )
        self.assertIn(expected_child_compact, color_out)

        # Setid styled with bold only
        expected_setid = color_term.colorize("setfoo", "bold")
        self.assertIn(expected_setid, color_out)

    def test_review_readiness_coalesces_freshness_and_state_queries_across_children(
        self,
    ):
        from agent_workflows import meta_cli, selectors

        with tempfile.TemporaryDirectory(prefix="aw_orch_perf_") as td:
            repo = _init_repo(Path(td))
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
            )
            child_rows = []
            for order_idx, cid in ((1, "chd101"), (2, "chd102"), (3, "chd103")):
                cpath = _make_child(
                    repo,
                    id6=cid,
                    setid="perfset",
                    order=order_idx,
                    status="to-review",
                )
                child_rows.append(
                    (f"{order_idx:02d}", cid, cpath.relative_to(repo).as_posix())
                )

            checklist = "\n".join(
                f"- [ ] E-{i:02d} CONFIRM {cid} REACHED executed\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending"
                for i, (_, cid, _) in enumerate(child_rows, start=1)
            )
            orch_path = _make_orchestrator(
                repo,
                id6="orc100",
                setid="perfset",
                status="reviewed",
                child_rows=child_rows,
                checklist_item=checklist,
            )
            meta_cli.index_rebuild(repo)

            with (
                mock.patch.object(
                    artifact_meta,
                    "check_freshness",
                    wraps=artifact_meta.check_freshness,
                ) as spy_fresh,
                mock.patch.object(
                    artifact_meta,
                    "query",
                    wraps=artifact_meta.query,
                ) as spy_query,
            ):
                res = readiness.review_readiness(repo, orch_path, ask=False)

            self.assertTrue(res.applies)
            # Without a coverage record, only CODE_COVERAGE_ABSENT should be reported
            # (proving all 3 children passed author lint under the shared scan_once scope).
            self.assertEqual(
                [f.code for f in res.findings], [readiness.CODE_COVERAGE_ABSENT]
            )
            self.assertLessEqual(spy_fresh.call_count, 1)
            # One query for membership + one cached query for ipd_lint across all 3 children.
            self.assertLessEqual(spy_query.call_count, 2)
            self.assertIsNone(selectors.current_scan_cache())


class TestStaleCoverageDiagnosticAndDiscoveryHelpers(unittest.TestCase):
    """Behavioral tests for diagnostic_finding_code, is_coverage_stale_diagnostic, and find_stale_orchestrators_in_sets."""

    def test_diagnostic_finding_code_and_is_coverage_stale_plain_and_ansi(self):
        cases = [
            (
                "coverage-record-stale (orc001): plan changed since the check on 2026-12-09",
                readiness.CODE_COVERAGE_STALE,
                True,
            ),
            (
                "\x1b[1;33mcoverage-record-stale\x1b[0m (\x1b[1;33morc001\x1b[0m): plan changed",
                readiness.CODE_COVERAGE_STALE,
                True,
            ),
            (
                "coverage-record-stale: fingerprint mismatch",
                readiness.CODE_COVERAGE_STALE,
                True,
            ),
            (
                "coverage-record-absent (orc001): plan has no coverage record",
                readiness.CODE_COVERAGE_ABSENT,
                False,
            ),
            (
                "coverage-fail (orc001): uncovered obligation: do X",
                readiness.CODE_COVERAGE_FAIL,
                False,
            ),
            (
                "child-lint-failing (chd001): child chd001 fails author lint",
                readiness.CODE_CHILD_LINT,
                False,
            ),
            (
                "\x1b[1;31morchestrator-row-nonconforming\x1b[0m (E-01): untyped prose item",
                readiness.CODE_ROW_NONCONFORMING,
                False,
            ),
        ]
        for message, expected_code, expected_stale in cases:
            with self.subTest(message=message):
                self.assertEqual(
                    readiness.diagnostic_finding_code(message), expected_code
                )
                self.assertIs(
                    readiness.is_coverage_stale_diagnostic(message), expected_stale
                )

    def test_diagnostic_finding_code_empty_and_unrecognized(self):
        for message in (
            "",
            "   \n\t ",
            "\x1b[1;33m\x1b[0m",
            "unknown-finding-code (orc001): something failed",
            "IPD-M113: missing readiness attestation",
            ": missing token before colon",
            " (orc001): missing token before paren",
        ):
            with self.subTest(message=message):
                self.assertIsNone(readiness.diagnostic_finding_code(message))
                self.assertFalse(readiness.is_coverage_stale_diagnostic(message))

    def test_find_stale_orchestrators_in_sets_filters_deduplicates_and_sorts(self):
        from agent_workflows import meta_cli

        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
            )

            # (a) Current Coverage: pass orchestrator -> skipped
            curr_child = _make_child(
                repo, id6="chdcur", setid="setcur", order=1, status="approved"
            )
            curr_orch = _make_orchestrator(
                repo,
                id6="orccur",
                setid="setcur",
                status="approved",
                child_rows=[("01", "chdcur", curr_child.relative_to(repo).as_posix())],
                checklist_item=(
                    "- [ ] E-01 CONFIRM chdcur REACHED executed\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done\n"
                    "  - Execution state: pending"
                ),
            )
            coverage_record.write(curr_orch, "pass", model="fixture", tool="test")

            # (b) Absent coverage record (CODE_COVERAGE_ABSENT) -> skipped
            abs_child = _make_child(
                repo, id6="chdabs", setid="setabs", order=1, status="approved"
            )
            _make_orchestrator(
                repo,
                id6="orcabs",
                setid="setabs",
                status="approved",
                child_rows=[("01", "chdabs", abs_child.relative_to(repo).as_posix())],
                checklist_item=(
                    "- [ ] E-01 CONFIRM chdabs REACHED executed\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done\n"
                    "  - Execution state: pending"
                ),
            )

            # (c) Terminal orchestrator under plans/executed/ with mutated child table -> skipped
            term_child = _make_child(
                repo,
                id6="chdtrm",
                setid="settrm",
                order=1,
                status="executed",
                in_executed=True,
            )
            term_orch = _make_orchestrator(
                repo,
                id6="orctrm",
                setid="settrm",
                status="executed",
                disposition="executed",
                child_rows=[("01", "chdtrm", term_child.relative_to(repo).as_posix())],
                checklist_item=(
                    "- [ ] E-01 CONFIRM chdtrm REACHED executed\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done\n"
                    "  - Execution state: pending"
                ),
            )
            coverage_record.write(term_orch, "pass", model="fixture", tool="test")
            term_orch.write_text(
                term_orch.read_text(encoding="utf-8").replace(
                    "| pending |", "| executed |"
                ),
                encoding="utf-8",
            )

            # (d1) Non-terminal stale orchestrator in set "setz" (child table edited after Coverage: pass)
            stale_z_child = _make_child(
                repo, id6="chdstz", setid="setz", order=1, status="approved"
            )
            stale_z_orch = _make_orchestrator(
                repo,
                id6="orcstz",
                setid="setz",
                status="approved",
                child_rows=[
                    ("01", "chdstz", stale_z_child.relative_to(repo).as_posix())
                ],
                checklist_item=(
                    "- [ ] E-01 CONFIRM chdstz REACHED executed\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done\n"
                    "  - Execution state: pending"
                ),
            )
            coverage_record.write(stale_z_orch, "pass", model="fixture", tool="test")
            stale_z_orch.write_text(
                stale_z_orch.read_text(encoding="utf-8").replace(
                    "| pending |", "| reviewed |"
                ),
                encoding="utf-8",
            )

            # (d2) Non-terminal stale orchestrator in set "seta" (child table edited after Coverage: pass)
            stale_a_child = _make_child(
                repo, id6="chdsta", setid="seta", order=1, status="approved"
            )
            stale_a_orch = _make_orchestrator(
                repo,
                id6="orcsta",
                setid="seta",
                status="approved",
                child_rows=[
                    ("01", "chdsta", stale_a_child.relative_to(repo).as_posix())
                ],
                checklist_item=(
                    "- [ ] E-01 CONFIRM chdsta REACHED executed\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done\n"
                    "  - Execution state: pending"
                ),
            )
            coverage_record.write(stale_a_orch, "pass", model="fixture", tool="test")
            stale_a_orch.write_text(
                stale_a_orch.read_text(encoding="utf-8").replace(
                    "| pending |", "| approved |"
                ),
                encoding="utf-8",
            )

            meta_cli.index_rebuild(repo)

            # Pass unsorted, duplicated, and blank Set IDs to verify deduplication and deterministic sorting.
            found = readiness.find_stale_orchestrators_in_sets(
                repo,
                [
                    "setz",
                    "setcur",
                    "setabs",
                    "settrm",
                    "seta",
                    "setz",
                    " ",
                    "",
                    "nosuchset",
                ],
            )
            self.assertEqual(
                [(id6, sid, p.resolve()) for id6, sid, p, _ in found],
                [
                    ("orcsta", "seta", stale_a_orch.resolve()),
                    ("orcstz", "setz", stale_z_orch.resolve()),
                ],
            )
            for _id6, _sid, _path, res in found:
                self.assertTrue(res.applies)
                self.assertFalse(res.ready)
                self.assertIn(
                    readiness.CODE_COVERAGE_STALE, [f.code for f in res.findings]
                )

    def test_find_stale_orchestrators_in_sets_empty_input(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            self.assertEqual(readiness.find_stale_orchestrators_in_sets(repo, []), [])
            self.assertEqual(
                readiness.find_stale_orchestrators_in_sets(repo, ["", "   "]), []
            )


if __name__ == "__main__":
    unittest.main()

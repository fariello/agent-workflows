"""Tests for spec 76hik-sih74 Section 4.6 IPD-EXEC finding codes table and accessors (96ruh-tor56)."""

from __future__ import annotations

import importlib
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, Optional

from agent_workflows import ipd_lint, run_evidence, runner_shared
from tests.record_builder import RecordBuilder


def _locate_spec() -> Path:
    """Locate spec 76hik-sih74 approved file by glob, asserting exactly one match."""
    matches = list(Path(".aw/records/specs/approved").glob("*-76hik-sih74-*.spec.md"))
    assert (
        len(matches) == 1
    ), f"Expected exactly 1 spec 76hik-sih74 file, found {len(matches)}: {matches}"
    return matches[0]


def _parse_spec_4_6_rows(
    spec_path: Optional[Path | str] = None,
) -> Dict[str, Dict[str, str]]:
    """Parse Section 4.6's table rows out of spec 76hik-sih74 at run time.

    The path is injectable so V-04's RED-then-GREEN proof can run against a scratch copy.
    """
    path = Path(spec_path) if spec_path is not None else _locate_spec()
    content = path.read_text(encoding="utf-8")

    m = re.search(
        r"### 4\.6 One-off IPD execution verification\s*\n\n(.*?)\n\n[^\n|]",
        content,
        re.DOTALL,
    )
    assert m, f"Could not find Section 4.6 table in {path}"
    table_text = m.group(1).strip()
    lines = [
        line.strip() for line in table_text.splitlines() if line.strip().startswith("|")
    ]
    assert len(lines) >= 3, f"Section 4.6 table has fewer than 3 lines in {path}"

    # Header is lines[0], delimiter is lines[1], data rows start at lines[2]
    data_lines = lines[2:]
    parsed_rows: Dict[str, Dict[str, str]] = {}
    for line in data_lines:
        cells = [c.strip() for c in line.split("|")[1:-1]]
        assert len(cells) >= 5, f"Expected at least 5 cells in row: {line!r}"
        code = cells[0].strip("`")
        inspects = cells[1]
        pass_criterion = cells[2]
        message = cells[3].strip("`")
        action = cells[4]
        parsed_rows[code] = {
            "inspects": inspects,
            "pass_criterion": pass_criterion,
            "message": message,
            "action": action,
        }
    return parsed_rows


def _resolve_predicate(symbol: str) -> Any:
    """Resolve a module.symbol string to a callable object."""
    mod_name, sym_name = symbol.rsplit(".", 1)
    if not mod_name.startswith("agent_workflows"):
        mod_name = f"agent_workflows.{mod_name}"
    mod = importlib.import_module(mod_name)
    return getattr(mod, sym_name)


class IpdExecFindingCodesTests(unittest.TestCase):
    """E-04..E-06 / V-04..V-06: Verification of IPD-EXEC finding codes table, accessors, and invariants."""

    def test_spec_pinning_e04(self) -> None:
        """E-04 / V-04: Parse Section 4.6 and assert cell-to-field equality for all 11 shipped rows."""
        spec_rows = _parse_spec_4_6_rows()

        # Section 4.6 defines 11 rows in total; re-derive at run time (F-05)
        self.assertEqual(
            len(spec_rows),
            11,
            f"Expected Section 4.6 to have 11 rows, got {len(spec_rows)}",
        )

        # Shipped table carries all 11 Section 4.6 rows in spec order
        self.assertEqual(len(run_evidence.IPD_EXEC_FINDING_CODES), 11)
        shipped_by_code = run_evidence.IPD_EXEC_FINDING_CODES_BY_CODE
        self.assertEqual(
            tuple(spec_rows.keys()),
            run_evidence.ipd_exec_finding_codes(),
            "IPD_EXEC_FINDING_CODES must match Section 4.6 codes in spec order",
        )

        for code, spec_row in spec_rows.items():
            self.assertIn(
                code, shipped_by_code, f"Missing code in shipped table: {code}"
            )
            row = shipped_by_code[code]

            for field in ("inspects", "pass_criterion", "message", "action"):
                shipped_val = getattr(row, field)
                spec_val = spec_row[field]
                self.assertEqual(
                    shipped_val,
                    spec_val,
                    f"Spec drift for {code} field {field}: shipped {shipped_val!r} != spec {spec_val!r}",
                )

    def test_binding_honesty_e05(self) -> None:
        """E-05 / V-05: Resolve all 11 BOUND predicates, drive them on synthetic plans, and prove IPD-S409/IPD-S410 enforcement."""
        # (a) Every row in IPD_EXEC_FINDING_CODES is BOUND with empty waiting_on and callable predicates
        self.assertEqual(len(run_evidence.IPD_EXEC_FINDING_CODES), 11)
        for row in run_evidence.IPD_EXEC_FINDING_CODES:
            self.assertEqual(
                row.binding,
                run_evidence.BOUND,
                f"Expected {row.code} to be BOUND, got {row.binding!r}",
            )
            self.assertEqual(
                row.waiting_on,
                "",
                f"BOUND row {row.code} must have empty waiting_on, got {row.waiting_on!r}",
            )
            self.assertTrue(row.predicates, f"BOUND row {row.code} has no predicates")
            for sym in row.predicates:
                fn = _resolve_predicate(sym)
                self.assertTrue(
                    callable(fn),
                    f"Resolved predicate {sym} for {row.code} is not callable",
                )

        with tempfile.TemporaryDirectory() as td:
            # (b) Drive claimed predicates on synthetic plans
            # Plan 1: all-pending plan
            p1_text = RecordBuilder().plan(
                title="test all pending",
                when="2026-09-30",
                plan_role="child",
                scope_paths="test.py",
                item_dependencies="none",
                status="approved",
                readiness="go-pending-approval",
                work_kind="chore",
                priority="low",
                from_backlog="test",
                set="test",
                order=1,
                highest_e_allocated="01",
                author="test",
                id6="sy0001",
                approval="2026-09-30",
                body="## Detailed Implementation Checklist (TODO)\n- [ ] E-01 step\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending\n\n## Validation and cross-check (verify before reporting done)\n- [ ] V-01 validates E-01\n  - Required evidence: none\n  - Observed evidence:\n  - Result: pending",
                text_only=True,
            )
            f1 = Path(td) / "all_pending.ipd.md"
            f1.write_text(p1_text, encoding="utf-8")
            res1 = ipd_lint.lint_file(f1, checkpoint="pre-transition")
            msgs1 = [d.message for d in res1.diagnostics]
            self.assertTrue(
                any("not 'performed' at pre-transition" in m for m in msgs1)
            )
            self.assertTrue(any("not 'pass' at pre-transition" in m for m in msgs1))
            self.assertTrue(
                any("empty Observed evidence at pre-transition" in m for m in msgs1)
            )

            # Plan 2: performed/pass with unticked checkboxes
            p2_text = RecordBuilder().plan(
                title="test unticked",
                when="2026-09-30",
                plan_role="child",
                scope_paths="test.py",
                item_dependencies="none",
                status="approved",
                readiness="go-pending-approval",
                work_kind="chore",
                priority="low",
                from_backlog="test",
                set="test",
                order=1,
                highest_e_allocated="01",
                author="test",
                id6="sy0002",
                approval="2026-09-30",
                body="## Detailed Implementation Checklist (TODO)\n- [ ] E-01 step\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: performed\n\n## Validation and cross-check (verify before reporting done)\n- [ ] V-01 validates E-01\n  - Required evidence: none\n  - Observed evidence: some evidence\n  - Result: pass",
                text_only=True,
            )
            f2 = Path(td) / "unticked.ipd.md"
            f2.write_text(p2_text, encoding="utf-8")
            res2 = ipd_lint.lint_file(f2, checkpoint="pre-transition")
            codes2 = [d.code for d in res2.diagnostics]
            self.assertIn("IPD-S401", codes2)
            self.assertIn("IPD-S402", codes2)

            # (c) Prove the coverage hole is closed on a post-cutover (2026-12-30) dated plan:
            # missing Action receipt + gibberish Observed evidence MUST emit BOTH IPD-S409 and IPD-S410.
            p3_text = RecordBuilder().plan(
                title="test gibberish evidence",
                when="2026-12-30",
                plan_role="child",
                scope_paths="test.py",
                item_dependencies="none",
                status="approved",
                readiness="go-pending-approval",
                work_kind="chore",
                priority="low",
                from_backlog="test",
                set="test",
                order=1,
                highest_e_allocated="01",
                author="test",
                id6="sy0003",
                approval="2026-12-30",
                body="## Detailed Implementation Checklist (TODO)\n- [x] E-01 step\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: performed\n\n## Validation and cross-check (verify before reporting done)\n- [x] V-01 validates E-01\n  - Required evidence: none\n  - Observed evidence: qqq gibberish, no receipt, no artifact, no command\n  - Result: pass",
                text_only=True,
            )
            f3 = Path(td) / "20261230-test-01-sy0003-gibberish.ipd.md"
            f3.write_text(p3_text, encoding="utf-8")
            res3 = ipd_lint.lint_file(f3, checkpoint="pre-transition")
            codes3 = [d.code for d in res3.diagnostics]
            self.assertIn(
                "IPD-S409",
                codes3,
                f"Expected IPD-S409 for missing Action receipt on post-cutover plan, got {res3.diagnostics}",
            )
            self.assertIn(
                "IPD-S410",
                codes3,
                f"Expected IPD-S410 for gibberish Observed evidence on post-cutover plan, got {res3.diagnostics}",
            )

            # (d) A post-cutover dated plan with a valid Action receipt and concrete Observed evidence
            # emits ZERO IPD-S4xx diagnostics at pre-transition.
            p4_text = RecordBuilder().plan(
                title="test valid evidence",
                when="2026-12-30",
                plan_role="child",
                scope_paths="test.py",
                item_dependencies="none",
                status="approved",
                readiness="go-pending-approval",
                work_kind="chore",
                priority="low",
                from_backlog="test",
                set="test",
                order=1,
                highest_e_allocated="01",
                author="test",
                id6="sy0004",
                approval="2026-12-30",
                body=(
                    "## Detailed Implementation Checklist (TODO)\n"
                    "- [x] E-01 step\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done\n"
                    "  - Action receipt: commit:1a2b3c4, test.py\n"
                    "  - Execution state: performed\n\n"
                    "## Validation and cross-check (verify before reporting done)\n"
                    "- [x] V-01 validates E-01\n"
                    "  - Required evidence: pytest output\n"
                    "  - Observed evidence: Ran `python3 -m pytest tests/test_ipd_exec_finding_codes.py` on commit:1a2b3c4 (exit 0): 5 passed in 0.42s.\n"
                    "  - Result: pass"
                ),
                text_only=True,
            )
            f4 = Path(td) / "20261230-test-01-sy0004-valid.ipd.md"
            f4.write_text(p4_text, encoding="utf-8")
            res4 = ipd_lint.lint_file(f4, checkpoint="pre-transition")
            s4_diags4 = [d for d in res4.diagnostics if d.code.startswith("IPD-S4")]
            self.assertEqual(
                s4_diags4,
                [],
                f"Expected zero IPD-S4xx diagnostics for valid Action receipt and concrete Observed evidence, got {s4_diags4}",
            )

    def test_non_regression_e06(self) -> None:
        """E-06 / V-06: Assert RUN-* table is intact and finalize refusal classifier verdicts unchanged."""
        # 1. RUN-* table checks
        self.assertTrue(run_evidence.validate_finding_table().ok)

        # 2. Behavioral pin on runner_shared.finalize_refusal_is_retryable (F-09 probe messages)
        msg_prose_kept = (
            "pre-transition gate did NOT conform (error); plan left unmoved.\n"
            "  IPD-EXEC-E-COMPLETE E-01: not 'performed' at pre-transition\n"
            "  IPD-EXEC-V-EVIDENCE V-01: not 'pass' at pre-transition\n"
        )
        msg_spec_verbatim = (
            "pre-transition gate did NOT conform (error); plan left unmoved.\n"
            "  [IPD-EXEC-E-COMPLETE] 83xuk-zow83 has incomplete execution items: E-01. Complete them, then: aw host run resume r1\n"
            "  [IPD-EXEC-V-EVIDENCE] 83xuk-zow83 lacks valid passing evidence for V-01: detail. Re-run those validations, then: aw host run resume r1\n"
        )

        self.assertTrue(runner_shared.finalize_refusal_is_retryable(msg_prose_kept))
        self.assertFalse(runner_shared.finalize_refusal_is_retryable(msg_spec_verbatim))

    def test_accessors_and_validator_e03(self) -> None:
        """E-03 / V-03: Exercise ipd_exec_* accessors and self-check validator."""
        codes = run_evidence.ipd_exec_finding_codes()
        self.assertEqual(
            codes,
            (
                "IPD-EXEC-READY",
                "IPD-EXEC-BEGIN-RECEIPT",
                "IPD-EXEC-EV-BIJECTION",
                "IPD-EXEC-E-COMPLETE",
                "IPD-EXEC-V-EVIDENCE",
                "IPD-EXEC-SCOPE",
                "IPD-EXEC-PRE-TRANSITION",
                "IPD-EXEC-TERMINAL-TRANSACTION",
                "IPD-EXEC-POST-TRANSITION",
                "IPD-EXEC-REFERENCES",
                "IPD-EXEC-WORKTREE-CLEAN",
            ),
        )

        msg = run_evidence.ipd_exec_spec_message_for(
            "IPD-EXEC-E-COMPLETE", id6="83xuk-zow83"
        )
        self.assertIn("83xuk-zow83", msg)
        self.assertIn("<E-ids>", msg)

        with self.assertRaises(KeyError):
            run_evidence.ipd_exec_spec_message_for("NOPE-001")

        val_result = run_evidence.validate_ipd_exec_finding_table()
        self.assertTrue(val_result.ok)
        self.assertEqual(val_result.findings, ())

        # Negative validator tests (11-element tuples isolate RC-BINDING from RC-COUNT)
        orig = run_evidence.IPD_EXEC_FINDING_CODES
        try:
            # BOUND row with empty predicates
            bad_bound = run_evidence.RunFindingCode(
                code="IPD-EXEC-PRE-TRANSITION",
                inspects="Pre-transition linter",
                pass_criterion="Linter passes",
                message="[IPD-EXEC-PRE-TRANSITION] <id6>: aw resume",
                action="RETRY, then FAIL ITEM",
                abort=run_evidence.ABORT_NEVER,
                abort_classes=(),
                binding=run_evidence.BOUND,
                predicates=(),
                waiting_on="",
            )
            run_evidence.IPD_EXEC_FINDING_CODES = tuple(
                bad_bound if r.code == "IPD-EXEC-PRE-TRANSITION" else r for r in orig
            )
            res1 = run_evidence.validate_ipd_exec_finding_table()
            self.assertFalse(res1.ok)
            codes1 = [f.code for f in res1.findings]
            self.assertIn("RC-BINDING", codes1)
            self.assertNotIn("RC-COUNT", codes1)

            # UNBOUND row with empty waiting_on
            bad_unbound = run_evidence.RunFindingCode(
                code="IPD-EXEC-E-COMPLETE",
                inspects="Execution checklist",
                pass_criterion="Every E item is checked",
                message="[IPD-EXEC-E-COMPLETE] <id6>: aw resume",
                action="RETRY, then FAIL ITEM",
                abort=run_evidence.ABORT_NEVER,
                abort_classes=(),
                binding=run_evidence.UNBOUND_BY_DEPENDENCY,
                predicates=(),
                waiting_on="",
            )
            run_evidence.IPD_EXEC_FINDING_CODES = tuple(
                bad_unbound if r.code == "IPD-EXEC-E-COMPLETE" else r for r in orig
            )
            res2 = run_evidence.validate_ipd_exec_finding_table()
            self.assertFalse(res2.ok)
            codes2 = [f.code for f in res2.findings]
            self.assertIn("RC-BINDING", codes2)
            self.assertNotIn("RC-COUNT", codes2)
        finally:
            run_evidence.IPD_EXEC_FINDING_CODES = orig


if __name__ == "__main__":
    unittest.main()

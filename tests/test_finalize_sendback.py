#!/usr/bin/env python3
"""finalback (`77tin-nad45`, refined by `65rux-zus45`): a refused finalize is reported honestly and handed back.

statusvocab Order 02 (`65rux-zus45`) refines the retryable trigger to per-class arms by answerability:
  - pre-transition gate refusal (incomplete E/V bookkeeping) -> retryable
  - stale begin receipt refusal (digest mismatch or contract reduction) -> retryable
  - scope contract rewrite / fence widening -> NOT retryable (terminal)
  - missing begin receipt -> NOT retryable (terminal)
  - out-of-scope mutation / scope reconciliation refusal -> NOT retryable (terminal)
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from agent_workflows.runners import agy as agy_driver
from agent_workflows import artifact_naming
from agent_workflows import ipd_lifecycle
from agent_workflows import ipd_lint
from agent_workflows.runners import oc as oc_driver
from agent_workflows import render_stream
from agent_workflows import runner_shared
from tests.record_builder import RecordBuilder


# The REAL refusal message shape, reproduced end-to-end rather than paraphrased: `aw ipd finalize`
# prints `refused: <summary>` followed by one `  <RULE> <detail>` line per diagnostic, and
# `finalize_precheck`'s pre-transition summary is the literal below.
MEASURED_REFUSAL = "\n".join(
    [
        "refused: pre-transition gate did NOT conform (error); plan left unmoved.",
        "  IPD-S404 E-01: not 'performed' at pre-transition",
        "  IPD-S404 E-02: not 'performed' at pre-transition",
        "  IPD-S404 V-01: not 'pass' at pre-transition",
        "  IPD-S404 V-01: empty Observed evidence at pre-transition",
        "  IPD-S404 V-02: not 'pass' at pre-transition",
        "  IPD-S404 V-02: empty Observed evidence at pre-transition",
        "  IPD-S404 V-03: not 'pass' at pre-transition",
        "  IPD-S404 V-03: empty Observed evidence at pre-transition",
        "  IPD-S404 V-04: not 'pass' at pre-transition",
    ]
)

# spec 76hik-sih74 5.5's never-retry classes that share the IDENTICAL `(1, message)` shape, so the
# classifier cannot tell them apart by exit code and must refuse them by text.
MISSING_RECEIPT_REFUSAL = (
    "refused: no begin receipt for 77tin-nad45: run `aw ipd begin` first (fail-closed: no receipt = "
    "no execution authority).\n  missing begin receipt at .aw/state/ipd-receipts/77tin-nad45.json"
)
STALE_RECEIPT_REFUSAL = (
    "refused: the begin receipt for 77tin-nad45 is STALE: the plan content changed since begin; "
    "re-run `aw ipd begin`.\n  plan content digest no longer matches the receipt"
)
# The runner-rendered shape (`driver_finalize`: `refused: <summary>` then one `  IPD-FINALIZE <finding>`
# line per diagnostic), including the attribution and suggested-command lines the real refusal
# carries (92vaw-tuj60: a fixture without them hid the misclassification).
SCOPE_REFUSAL = (
    "refused: finalize needs scope reconciliation answers (plan left unmoved).\n"
    "  attribution: run-record-exact (this execution's own recorded commit SHAs; every path below "
    "is genuinely this plan's)\n"
    "Supply them with:\n"
    "  aw ipd finalize 77tin-nad45 --actor a --message m --apply "
    "--scope-reason agent_workflows/cli.py=<why-this-out-of-scope-edit-was-needed>\n"
    "  IPD-FINALIZE out-of-scope path needs a --scope-reason: agent_workflows/cli.py"
)
REDUCTION_REFUSAL_SINGULAR = (
    "refused: the begin receipt for 65rux-zus45 is STALE: the plan content changed since begin; "
    "re-run `aw ipd begin`.\n"
    "  plan content digest no longer matches the receipt\n"
    "  Scope-Paths entry REMOVED since begin (a contract reduction, never accepted as a widening): "
    "tests/test_rununify_initialize_run_characterization.py"
)
REDUCTION_REFUSAL_PLURAL = (
    "refused: the begin receipt for 65rux-zus45 is STALE: the plan content changed since begin; "
    "re-run `aw ipd begin`.\n"
    "  plan content digest no longer matches the receipt\n"
    "  Scope-Paths entries REMOVED since begin (a contract reduction, never accepted as a widening): "
    "tests/test_1.py, tests/test_2.py"
)
REWRITE_REFUSAL = (
    "refused: the begin receipt for 65rux-zus45 is STALE: the plan content changed since begin; "
    "re-run `aw ipd begin`.\n"
    "  plan content digest no longer matches the receipt\n"
    "  Scope-Paths gained agent_workflows/cli.py but a frozen REQUIREMENT also changed, "
    "so this is a contract rewrite rather than an additive widening"
)


def _item(**overrides):
    """One queue entry in the shape a real run persists."""
    item = {
        "position": 1,
        "id6": "83xuk-zow83",
        "setid": "lanetruth",
        "action": "execute",
        "status": "substantially-complete",
        "verification_status": "verified",
        "attempts": [{"number": 1}],
    }
    item.update(overrides)
    return item


def _state(queue, **options):
    return {
        "run_id": "run-20260908T213552Z-3724920",
        "repo": "/repo",
        "queue": queue,
        "options": dict(options),
    }


class TheRunOutcomeReflectsARefusedFinalize(unittest.TestCase):
    """E-01/E-05: the run must not report `COMPLETED` over a refused finalize."""

    def outcome_line(self, state):
        rendered = render_stream.render_run_summary_table(state)
        for line in rendered.splitlines():
            if "Outcome:" in line:
                return render_stream._strip_ansi(line)
        self.fail("no Outcome line was rendered")

    def test_the_measured_incident_is_not_reported_completed(self):
        """THE FALSIFIABLE CORE OF THIS PLAN, on the measured run's own state shape."""
        state = _state([_item(finalize_refusal=MEASURED_REFUSAL)])
        outcome = self.outcome_line(state)
        self.assertNotIn(
            "COMPLETED",
            outcome,
            "a run whose only item had its finalize REFUSED must not report COMPLETED; "
            f"got {outcome!r}",
        )
        self.assertIn("PARTIAL", outcome)

    def test_a_structured_refusal_record_is_also_honoured(self):
        """The forward path: both refusal arms now record a `Refusal` through the ONE writer."""
        item = _item()
        render_stream.record_refusal(
            item,
            code=runner_shared.FINALIZE_REFUSAL_CODE,
            reason="the finalize gate refused this plan's pre-transition checkpoint",
            remedy="complete the E/V bookkeeping and finalize again",
        )
        self.assertNotIn("COMPLETED", self.outcome_line(_state([item])))

    def test_a_refusal_free_substantially_complete_item_is_UNCHANGED(self):
        """The narrow fix: do NOT recategorize runs this plan is not about.

        `substantially-complete` stays a legitimate success-ish state for an item that finished with
        NO refused transition, which is why the discrimination is on the recorded refusal and not on
        the disposition.
        """
        self.assertIn("COMPLETED", self.outcome_line(_state([_item()])))

    def test_the_refusal_is_visible_on_the_summary_itself(self):
        """The table alone must not read as success (the measured row said `verified`, no refusal)."""
        rendered = render_stream.render_run_summary_table(
            _state([_item(finalize_refusal=MEASURED_REFUSAL)])
        )
        plain = render_stream._strip_ansi(rendered)
        self.assertIn("Diagnostics", plain)
        self.assertIn("83xuk-zow83", plain)
        self.assertIn("remedy:", plain, "a refusal must say what to do next")

    def test_a_legacy_multiline_refusal_does_not_break_the_diagnostics_layout(self):
        """The gate's raw message is multi-line; the diagnostics block renders a reason inline."""
        item = _item(finalize_refusal=MEASURED_REFUSAL)
        refusal = render_stream.refusal_of_item(item)
        self.assertIsNotNone(refusal)
        assert refusal is not None
        self.assertNotIn("\n", refusal.reason)
        for token in (
            "not 'performed' at pre-transition",
            "pre-transition gate did NOT conform",
        ):
            self.assertIn(token, refusal.reason, "flattening must not DROP findings")
        rendered = render_stream._strip_ansi(
            render_stream.render_run_summary_table(_state([item]))
        )
        remedy_lines = [
            line
            for line in rendered.splitlines()
            if line.strip().startswith("\u2192 remedy:")
        ]
        self.assertEqual(
            1, len(remedy_lines), "the remedy must occupy exactly one line of its own"
        )
        self.assertEqual(
            MEASURED_REFUSAL,
            item["finalize_refusal"],
            "the full multi-line message must stay intact in durable state",
        )

    def test_the_exit_code_is_UNCHANGED_and_was_never_zero(self):
        """F-13: the process contract was already honest, so this plan must not touch it."""
        from agent_workflows import runner_stop

        self.assertNotIn("substantially-complete", runner_shared.SUCCESS_STATES)
        self.assertEqual(
            1,
            runner_stop.deliberate_stop_exit_code(
                ["substantially-complete"],
                success_states=runner_shared.SUCCESS_STATES,
                stopped=False,
            ),
        )


class TheRetryTriggerIsAPositiveAllowlist(unittest.TestCase):
    """E-02/F-15: neither the `IPD-S404` code nor the bare nonzero exit may be the trigger."""

    def test_the_measured_pre_transition_refusal_is_retryable(self):
        self.assertTrue(runner_shared.finalize_refusal_is_retryable(MEASURED_REFUSAL))

    def test_a_missing_begin_receipt_is_NOT_retryable(self):
        self.assertFalse(
            runner_shared.finalize_refusal_is_retryable(MISSING_RECEIPT_REFUSAL)
        )

    def test_a_STALE_begin_receipt_is_retryable(self):
        """Answerable in one bounded turn (statusvocab 02 `65rux-zus45`): re-run `aw ipd begin`."""
        self.assertTrue(
            runner_shared.finalize_refusal_is_retryable(STALE_RECEIPT_REFUSAL)
        )

    def test_a_scope_reduction_refusal_is_retryable(self):
        """Answerable in one bounded turn (statusvocab 02 `65rux-zus45`): justify or revert reduction."""
        self.assertTrue(
            runner_shared.finalize_refusal_is_retryable(REDUCTION_REFUSAL_SINGULAR)
        )
        self.assertTrue(
            runner_shared.finalize_refusal_is_retryable(REDUCTION_REFUSAL_PLURAL)
        )

    def test_a_contract_rewrite_IS_retryable_so_the_agent_can_justify_or_undo(self):
        """Maintainer ruling 2026-09-27: a changed frozen requirement is handed back, not terminal.

        Measured: `33jam-xug87` was refused for appending the id6 its own E-05 told it to record. The agent
        is asked to restore the text or justify it; the driver re-freezes before re-finalizing.
        """
        self.assertTrue(runner_shared.finalize_refusal_is_retryable(REWRITE_REFUSAL))
        no_scope_delta = (
            "refused: the begin receipt for 65rux-zus45 is STALE: the plan content changed since begin; "
            "re-run `aw ipd begin`.\n"
            "  plan content digest no longer matches the receipt\n"
            "  Scope-Paths unchanged but a frozen REQUIREMENT changed, so this is a contract rewrite "
            "of the reviewed plan"
        )
        self.assertTrue(runner_shared.finalize_refusal_is_retryable(no_scope_delta))

    def test_a_scope_reconciliation_refusal_is_retryable(self):
        """IPD 61jex-fod77: out-of-scope mutation is sent back as retryable."""
        self.assertTrue(runner_shared.finalize_refusal_is_retryable(SCOPE_REFUSAL))

    def test_a_MIXED_message_is_NOT_retryable(self):
        """EVERY finding must be allowlisted, else a never-retry class rides along with a safe one."""
        mixed_pre = (
            MEASURED_REFUSAL
            + "\n  IPD-S404 out-of-scope path needs a --scope-reason: agent_workflows/cli.py"
        )
        self.assertFalse(runner_shared.finalize_refusal_is_retryable(mixed_pre))
        # A stale receipt mixed with a finding OUTSIDE the answerable stale class (here a directory
        # widening, which neuters the fence) must still NOT be retried.
        mixed_stale = (
            STALE_RECEIPT_REFUSAL
            + "\n  added Scope-Paths entry would widen the fence to a DIRECTORY or GLOB rather than a "
            "literal file: agent_workflows/"
        )
        self.assertFalse(runner_shared.finalize_refusal_is_retryable(mixed_stale))

    def test_an_empty_or_summary_only_message_is_NOT_retryable(self):
        self.assertFalse(runner_shared.finalize_refusal_is_retryable(""))
        self.assertFalse(
            runner_shared.finalize_refusal_is_retryable(
                "refused: pre-transition gate did NOT conform (error); plan left unmoved."
            ),
            "the summary alone does not say WHICH class refused, so it must not be retried",
        )
        self.assertFalse(
            runner_shared.finalize_refusal_is_retryable(
                "refused: the begin receipt for 77tin-nad45 is STALE: the plan content changed since begin; re-run `aw ipd begin`."
            ),
            "the summary alone does not say WHICH class refused, so it must not be retried",
        )

    def test_the_allowlist_texts_are_the_ones_ipd_lint_ACTUALLY_EMITS(self):
        """THE PIN THAT MATTERS: the trigger is prose, so the prose must be verified, not trusted."""
        with tempfile.TemporaryDirectory() as temp:
            plan = Path(temp) / "plan.ipd.md"
            plan.write_text(
                RecordBuilder().plan(
                    title="x",
                    id6="83xuk-zow83",
                    status="approved",
                    set="lanetruth",
                    order=1,
                    plan_role="child",
                    scope_paths="x",
                    item_dependencies="none",
                    body="## Detailed Implementation Checklist (TODO)\n\n- [ ] E-01 do work\n  - Execution state: pending\n\n## Validation and cross-check (verify before reporting done)\n\n- [ ] V-01 validates E-01\n  - Observed evidence:\n  - Result: pending",
                    text_only=True,
                ),
                encoding="utf-8",
            )
            result = ipd_lint.lint_file(plan, checkpoint="pre-transition")
            checkpoint_diags = [
                d for d in result.diagnostics if d.code == ipd_lint.C_CHECKPOINT
            ]
            self.assertTrue(checkpoint_diags, "expected checkpoint diagnostics")
            for diag in checkpoint_diags:
                self.assertTrue(
                    any(
                        token in diag.message
                        for token in runner_shared.RETRYABLE_FINALIZE_FINDING_TEXTS
                    ),
                    f"ipd_lint emits {diag.message!r} at pre-transition but the retry allowlist "
                    f"does not match it; update RETRYABLE_FINALIZE_FINDING_TEXTS deliberately",
                )

    @staticmethod
    def _write_conforming_synthetic_plan(
        repo: Path,
        *,
        plan_id: str = "tst001",
        e_state: str = "pending",
        v_result: str = "pending",
        v_evidence: str = "",
        e_ticked: bool = False,
        v_ticked: bool = False,
    ) -> Path:
        e_box = "x" if e_ticked else " "
        v_box = "x" if v_ticked else " "
        plan = RecordBuilder(repo).plan(
            title="Synthetic Plan",
            when="2026-09-30",
            plan_role="child",
            scope_paths="test.py",
            item_dependencies="none",
            status="approved",
            work_kind="chore",
            priority="low",
            author="test",
            highest_e_allocated="01",
            set="test",
            order=1,
            id6=plan_id,
            slug="synthetic",
            disposition="pending",
            approval="2026-09-30, approved",
            readiness="go-pending-approval",
            body=(
                "## Goal\n"
                "test\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                f"- [{e_box}] E-01 work item\n"
                f"  - Execution state: {e_state}\n\n"
                "## Project conventions discovered (Step 0)\n"
                "none\n\n"
                "## Findings\n"
                "none\n\n"
                "## Proposed changes (ordered, validatable)\n"
                "none\n\n"
                "## Deferred / out of scope (with reason)\n"
                "none\n\n"
                "## Scope check\n"
                "none\n\n"
                "## Required tests / validation\n"
                "none\n\n"
                "## Spec / documentation sync\n"
                "none\n\n"
                "## Open questions\n"
                "none\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                f"- [{v_box}] V-01 validates E-01\n"
                f"  - Observed evidence: {v_evidence}\n"
                f"  - Result: {v_result}\n\n"
                "## Approval and execution gate\n"
                "none\n"
            ),
        )
        assert isinstance(plan, Path)
        return plan

    def test_checkbox_mismatch_with_performed_and_pass_is_retryable(self):
        """E-03 / F-02: Unticked checkboxes with performed/pass are answerable and retryable."""
        with tempfile.TemporaryDirectory() as temp:
            plan = self._write_conforming_synthetic_plan(
                Path(temp),
                plan_id="tst001",
                e_state="performed",
                v_result="pass",
                v_evidence="verified evidence in test",
                e_ticked=False,
                v_ticked=False,
            )
            result = ipd_lint.lint_file(plan, checkpoint="pre-transition")
            # Confirm not vacuous: assert IPD-S401 and/or IPD-S402 are emitted
            codes = {d.code for d in result.diagnostics}
            self.assertTrue(
                codes & {ipd_lint.C_EXEC_STATE, ipd_lint.C_VALID_STATE},
                f"expected C_EXEC_STATE or C_VALID_STATE in {codes}",
            )
            # Assemble refusal in run_finalize._emit's exact human shape
            summary = "pre-transition gate did NOT conform (error); plan left unmoved."
            refusal_lines = [f"refused: {summary}"]
            for d in result.diagnostics:
                refusal_lines.append(f"  IPD-FINALIZE {d.code} {d.message}")
            assembled = "\n".join(refusal_lines)

            self.assertTrue(
                runner_shared.finalize_refusal_is_retryable(assembled),
                f"checkbox mismatch refusal should be retryable: {assembled}",
            )

            # Fail-closed assertions in the same test:
            self.assertTrue(
                runner_shared.finalize_refusal_is_retryable(SCOPE_REFUSAL),
                "out-of-scope refusal is retryable",
            )
            self.assertFalse(
                runner_shared.finalize_refusal_is_retryable(MISSING_RECEIPT_REFUSAL),
                "missing receipt refusal must remain terminal",
            )
            # Mixed message pairing IPD-S401 line with an out-of-scope line
            mixed = (
                f"refused: {summary}\n"
                f"  IPD-FINALIZE {ipd_lint.C_EXEC_STATE} E-01: execution checkbox does not agree with state 'performed'\n"
                f"  IPD-FINALIZE {ipd_lint.C_CHECKPOINT} out-of-scope path needs a --scope-reason: agent_workflows/cli.py"
            )
            self.assertFalse(
                runner_shared.finalize_refusal_is_retryable(mixed),
                "mixed retryable and out-of-scope findings must remain terminal",
            )

    def test_every_pre_transition_diagnostic_code_is_deliberately_classified(self):
        """E-04 / F-10: Total coverage pin ensuring every pre-transition diagnostic code is deliberately classified."""
        KNOWN_TERMINAL_CODES = frozenset({ipd_lint.C_CHECKPOINT})
        retryable_codes = runner_shared.retryable_finalize_finding_codes()
        prose_allowlist = runner_shared.RETRYABLE_FINALIZE_FINDING_TEXTS

        collected_codes = set()
        with tempfile.TemporaryDirectory() as temp:
            # Plan 1: pending states family -> produces C_CHECKPOINT (IPD-S404)
            plan1 = self._write_conforming_synthetic_plan(
                Path(temp),
                plan_id="tst001",
                e_state="pending",
                v_result="pending",
                v_evidence="",
            )
            # Plan 2: performed/pass with unticked checkboxes -> produces C_EXEC_STATE (IPD-S401) and C_VALID_STATE (IPD-S402)
            plan2 = self._write_conforming_synthetic_plan(
                Path(temp),
                plan_id="tst002",
                e_state="performed",
                v_result="pass",
                v_evidence="verified evidence in test",
                e_ticked=False,
                v_ticked=False,
            )

            all_diagnostics = []
            for p in (plan1, plan2):
                res = ipd_lint.lint_file(p, checkpoint="pre-transition")
                all_diagnostics.extend(res.diagnostics)
                for d in res.diagnostics:
                    collected_codes.add(d.code)

            # Confirm both families are exercised
            self.assertTrue(
                collected_codes & {ipd_lint.C_CHECKPOINT},
                f"expected at least one C_CHECKPOINT diagnostic in {collected_codes}",
            )
            self.assertTrue(
                collected_codes & {ipd_lint.C_EXEC_STATE, ipd_lint.C_VALID_STATE},
                f"expected at least one C_EXEC_STATE/C_VALID_STATE diagnostic in {collected_codes}",
            )

            # Three-way partition assertion: every diagnostic must be deliberately classified
            for d in all_diagnostics:
                in_retryable_codes = d.code in retryable_codes
                matched_by_prose = any(token in d.message for token in prose_allowlist)
                in_known_terminal = d.code in KNOWN_TERMINAL_CODES
                self.assertTrue(
                    in_retryable_codes or matched_by_prose or in_known_terminal,
                    f"Pre-transition diagnostic code {d.code!r} ({d.message!r}) is not deliberately classified! "
                    "Classify the new code deliberately by adding it to retryable codes, "
                    "RETRYABLE_FINALIZE_FINDING_TEXTS, or KNOWN_TERMINAL_CODES.",
                )

    def test_e2e_real_finalize_checkbox_mismatch_is_retryable(self):
        """E-06 / F-02: End-to-end proof driving real CLI subprocesses to the checkbox mismatch refusal."""
        if shutil.which("git") is None:
            raise unittest.SkipTest("git binary not available in PATH")

        env = dict(os.environ)
        env["AW_NO_REEXEC"] = "1"
        env["AW_NONINTERACTIVE"] = "1"
        env.pop("AW_EXECUTION_ROLE", None)

        with tempfile.TemporaryDirectory() as td:
            repo_dir = Path(td)
            try:
                subprocess.run(
                    ["git", "init", "-b", "main", str(repo_dir)],
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["git", "config", "user.email", "test@example.com"],
                    cwd=repo_dir,
                    check=True,
                )
                subprocess.run(
                    ["git", "config", "user.name", "test"], cwd=repo_dir, check=True
                )
            except (subprocess.SubprocessError, OSError) as exc:
                raise unittest.SkipTest(f"subprocess execution restricted: {exc}")

            (repo_dir / "target.py").write_text("# target\n", encoding="utf-8")
            subprocess.run(["git", "add", "target.py"], cwd=repo_dir, check=True)
            subprocess.run(
                ["git", "commit", "-m", "initial commit"], cwd=repo_dir, check=True
            )

            # 1. Real aw ipd scaffold
            scaffold_res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "scaffold",
                    "--dir",
                    str(repo_dir),
                    "--kind",
                    "child",
                    "--order",
                    "1",
                    "--set",
                    "testset",
                    "--title",
                    "E2E Test Plan",
                    "--author",
                    "tester",
                    "--priority",
                    "medium",
                    "--work-kind",
                    "chore",
                    "--apply",
                ],
                cwd=repo_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                0, scaffold_res.returncode, f"scaffold failed: {scaffold_res.stderr}"
            )

            pending_dir = repo_dir / ".aw" / "records" / "plans" / "pending"
            plans = list(pending_dir.glob("*.md"))
            self.assertEqual(
                1, len(plans), f"expected 1 scaffolded plan, found {len(plans)}"
            )
            plan_file = plans[0]

            # 2. Rebuild scaffolded plan as approved with Scope-Paths and Approval:
            parsed = artifact_naming.parse_clustered(plan_file.name)
            assert parsed is not None
            day = parsed.group("date")
            when_str = f"{day[:4]}-{day[4:6]}-{day[6:8]}"
            plan_id = parsed.group("id6")
            plan_file.unlink()
            meta_log = repo_dir / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
            if meta_log.exists():
                meta_log.unlink()
            plan_file = RecordBuilder(repo_dir).plan(
                title="E2E Test Plan",
                when=when_str,
                plan_role="child",
                set="testset",
                order=1,
                id6=plan_id,
                slug=parsed.group("slug"),
                author="tester",
                priority="medium",
                work_kind="chore",
                status="approved",
                scope_paths="target.py",
                item_dependencies="none",
                approval="2026-09-30, approved via test",
                readiness="go-pending-approval",
                disposition="pending",
            )
            assert isinstance(plan_file, Path)
            subprocess.run(["git", "add", ".aw/records"], cwd=repo_dir, check=True)
            subprocess.run(
                ["git", "commit", "-m", "approve plan"], cwd=repo_dir, check=True
            )

            # 3. Real aw ipd begin
            begin_res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "begin",
                    plan_file.name,
                    "--dir",
                    str(repo_dir),
                    "--actor",
                    "tester",
                ],
                cwd=repo_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                0,
                begin_res.returncode,
                f"begin failed: {begin_res.stdout} {begin_res.stderr}",
            )

            # 4. Set performed/pass/evidence but leave checkboxes unticked
            content = plan_file.read_text(encoding="utf-8")
            content = re.sub(
                r"Execution state: pending", "Execution state: performed", content
            )
            content = re.sub(r"Result: pending", "Result: pass", content)
            content = re.sub(
                r"Observed evidence:",
                "Observed evidence: verified passing in test",
                content,
            )
            plan_file.write_text(content, encoding="utf-8")

            # 5. Real aw ipd finalize --apply
            finalize_res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "finalize",
                    plan_file.name,
                    "--dir",
                    str(repo_dir),
                    "--actor",
                    "tester",
                    "--message",
                    "test finalize",
                    "--apply",
                ],
                cwd=repo_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(
                0, finalize_res.returncode, "finalize should refuse on unticked boxes"
            )

            # Refusal observed by the real CLI
            real_refusal = (finalize_res.stdout or "").strip()
            self.assertIn("IPD-S401", real_refusal)
            self.assertIn("IPD-S402", real_refusal)

            # Assert retryable classifier recognizes real refusal
            self.assertTrue(
                runner_shared.finalize_refusal_is_retryable(real_refusal),
                f"Real finalize refusal was not classified as retryable: {real_refusal}",
            )

    def test_finalize_precheck_stale_receipt_refusal_is_retryable(self):
        """The retry allowlist recognizes the stale-receipt refusal emitted by finalize_precheck."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            plan = RecordBuilder(repo).plan(
                title="Test",
                id6="tst001",
                status="approved",
                set="test",
                order=1,
                when="2026-09-08",
                slug="test",
                scope_paths="foo.py",
                approval="2026-09-08, human: approved",
                readiness="go-pending-approval",
                disposition="pending",
            )
            assert isinstance(plan, Path)
            rcpt_path = ipd_lifecycle.receipt_path_for(repo, "tst001")
            rcpt_path.parent.mkdir(parents=True, exist_ok=True)
            rcpt_path.write_text(
                '{"schema_version": 1, "plan_id": "tst001", "plan_digest": "diff", '
                '"frozen_region_digest": "diff_fr", "base_head": "HEAD", "scope_paths": ["foo.py", "bar.py"]}',
                encoding="utf-8",
            )
            code, msg, ev, findings = ipd_lifecycle.finalize_precheck(repo, plan)
            refusal = f"refused: {msg}\n" + "\n".join(f"  {f}" for f in findings)
            self.assertTrue(
                runner_shared.finalize_refusal_is_retryable(refusal),
                f"stale receipt refusal from finalize_precheck was not recognized as retryable: {refusal}",
            )

    def test_the_reduction_invariant_text_matches_ipd_lifecycle_findings(self):
        """E-01: FINDING_SCOPE_REDUCED_INVARIANT is part of both singular and plural reduction findings."""
        singular = (
            "Scope-Paths entry "
            + f"{ipd_lifecycle.FINDING_SCOPE_REDUCED_INVARIANT}: a.py"
        )
        plural = (
            "Scope-Paths entries "
            + f"{ipd_lifecycle.FINDING_SCOPE_REDUCED_INVARIANT}: a.py, b.py"
        )
        self.assertIn(ipd_lifecycle.FINDING_SCOPE_REDUCED_INVARIANT, singular)
        self.assertIn(ipd_lifecycle.FINDING_SCOPE_REDUCED_INVARIANT, plural)
        self.assertEqual(
            ipd_lifecycle.FINDING_SCOPE_REDUCED,
            ipd_lifecycle.FINDING_SCOPE_REDUCED_INVARIANT,
        )


class TheBudgetIsSpentOncePerRedispatch(unittest.TestCase):
    """E-04 / E-03: one spend per send-back, `0` means none, exhaustion FAILS the item."""

    def test_budget_zero_performs_NO_retry_and_fails_the_item(self):
        item = _item()
        decision = runner_shared.finalize_retry_decision(
            item, _state([item], retry_budget=0), MEASURED_REFUSAL
        )
        self.assertFalse(decision.retry)
        self.assertTrue(decision.exhausted)
        self.assertEqual(0, decision.budget)

    def test_one_unit_is_spent_per_redispatch_and_no_more(self):
        item = _item()
        state = _state([item], retry_budget=2)

        first = runner_shared.finalize_retry_decision(item, state, MEASURED_REFUSAL)
        self.assertTrue(first.retry)
        self.assertEqual(0, first.attempts)

        item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = 1
        second = runner_shared.finalize_retry_decision(item, state, MEASURED_REFUSAL)
        self.assertTrue(second.retry)
        self.assertEqual(1, second.attempts)

        item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = 2
        third = runner_shared.finalize_retry_decision(item, state, MEASURED_REFUSAL)
        self.assertFalse(
            third.retry, "the budget of 2 must not fund a third correction"
        )
        self.assertTrue(third.exhausted)

    def test_the_budget_is_read_from_FROZEN_state_not_re_resolved(self):
        self.assertEqual(
            0, runner_shared.frozen_retry_budget({"options": {"retry_budget": 0}})
        )
        self.assertEqual(
            7, runner_shared.frozen_retry_budget({"options": {"retry_budget": 7}})
        )

    def test_an_ABSENT_budget_falls_back_to_the_shared_resolver(self):
        self.assertEqual(
            runner_shared.resolve_retry_budget(None),
            runner_shared.frozen_retry_budget({"options": {}}),
        )

    def test_the_guard_is_is_None_shaped_so_a_legal_zero_survives(self):
        self.assertNotEqual(
            runner_shared.frozen_retry_budget({"options": {"retry_budget": 0}}),
            runner_shared.frozen_retry_budget({"options": {}}),
        )

    def test_no_second_budget_knob_was_introduced(self):
        self.assertEqual(
            runner_shared.resolve_retry_budget(None),
            __import__(
                "agent_workflows.run_recovery", fromlist=["x"]
            ).DEFAULT_RETRY_LIMIT,
        )

    def test_a_non_retryable_refusal_is_neither_retried_nor_failed(self):
        item = _item()
        decision = runner_shared.finalize_retry_decision(
            item, _state([item], retry_budget=2), MISSING_RECEIPT_REFUSAL
        )
        self.assertFalse(decision.retry)
        self.assertFalse(decision.exhausted)


class TheRefusalArmPerformsTheSendBack(unittest.TestCase):
    """E-02/E-03: the decision lives IN the refusal arm, and it drives real state."""

    def _run(self, fin_msg, budget=2, item=None):
        saved = []
        events = []
        item = item if item is not None else _item()
        state = _state([item], retry_budget=budget)
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            disposition = runner_shared.handle_finalize_refusal(
                run_dir=run_dir,
                state=state,
                item=item,
                attempt=item["attempts"][-1],
                fin_rc=1,
                fin_msg=fin_msg,
                disposition="substantially-complete",
                host_labels=None,
                save_state=lambda rd, st: saved.append(st),
                append_jsonl=lambda path, rec: events.append(rec),
            )
        return disposition, item, events

    def test_a_retryable_pretransition_refusal_requeues_the_item_in_recovery_mode(self):
        disposition, item, events = self._run(MEASURED_REFUSAL, budget=2)
        self.assertEqual("queued", disposition)
        self.assertEqual("queued", item["status"])
        self.assertTrue(
            item["recovery_next"],
            "the established re-dispatch pattern is `queued` + `recovery_next`",
        )
        self.assertEqual(1, item[runner_shared.FINALIZE_RETRY_COUNT_KEY])
        self.assertEqual(1, len(events))
        self.assertTrue(events[0]["retry_scheduled"])
        self.assertEqual("ipd-finalize-refused", events[0]["event"])

    def test_a_stale_receipt_refusal_requeues_the_item_in_recovery_mode(self):
        disposition, item, events = self._run(STALE_RECEIPT_REFUSAL, budget=2)
        self.assertEqual("queued", disposition)
        self.assertEqual("queued", item["status"])
        self.assertTrue(item["recovery_next"])
        self.assertEqual(1, item[runner_shared.FINALIZE_RETRY_COUNT_KEY])
        self.assertTrue(events[0]["retry_scheduled"])

    def test_a_scope_reduction_refusal_requeues_the_item_in_recovery_mode(self):
        disposition, item, events = self._run(REDUCTION_REFUSAL_SINGULAR, budget=2)
        self.assertEqual("queued", disposition)
        self.assertEqual("queued", item["status"])
        self.assertTrue(item["recovery_next"])
        self.assertEqual(1, item[runner_shared.FINALIZE_RETRY_COUNT_KEY])
        self.assertTrue(events[0]["retry_scheduled"])

    def test_a_scope_reconciliation_refusal_requeues_the_item_in_recovery_mode(self):
        disposition, item, events = self._run(SCOPE_REFUSAL, budget=2)
        self.assertEqual("queued", disposition)
        self.assertEqual("queued", item["status"])
        self.assertTrue(item["recovery_next"])
        self.assertEqual(1, item[runner_shared.FINALIZE_RETRY_COUNT_KEY])
        self.assertTrue(events[0]["retry_scheduled"])

    def test_the_gate_findings_are_PRESERVED_for_the_next_turn(self):
        _disposition, item, _events = self._run(MEASURED_REFUSAL)
        self.assertEqual(MEASURED_REFUSAL, item["finalize_refusal"])
        self.assertEqual(MEASURED_REFUSAL, item["attempts"][-1]["finalize_refused"])

    def test_exhaustion_FAILS_the_item_rather_than_leaving_it_success_ish(self):
        item = _item()
        item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = 2
        disposition, item, events = self._run(MEASURED_REFUSAL, budget=2, item=item)
        self.assertEqual(runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS, disposition)
        self.assertEqual("failed-safely", item["status"])
        self.assertNotIn("recovery_next", item)
        self.assertFalse(events[0]["retry_scheduled"])

    def test_exhaustion_on_stale_receipt_ends_terminal_with_findings_preserved(self):
        """E-03: exhaustion on stale receipt ends terminal and preserves gate findings."""
        item = _item()
        item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = 2
        disposition, item, events = self._run(
            STALE_RECEIPT_REFUSAL, budget=2, item=item
        )
        self.assertEqual(runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS, disposition)
        self.assertEqual("failed-safely", item["status"])
        self.assertIn("failed-safely", runner_shared.TERMINAL_STATES)
        self.assertNotIn("failed-safely", runner_shared.SUCCESS_STATES)
        self.assertEqual(STALE_RECEIPT_REFUSAL, item["finalize_refusal"])
        self.assertNotIn("recovery_next", item)
        self.assertFalse(events[0]["retry_scheduled"])

    def test_second_identical_refusal_does_not_reset_counter(self):
        """E-03: a second refusal increments rather than resets the retry count."""
        item = _item()
        _disp1, item1, _ev1 = self._run(STALE_RECEIPT_REFUSAL, budget=2, item=item)
        self.assertEqual(1, item1[runner_shared.FINALIZE_RETRY_COUNT_KEY])
        _disp2, item2, _ev2 = self._run(STALE_RECEIPT_REFUSAL, budget=2, item=item1)
        self.assertEqual(2, item2[runner_shared.FINALIZE_RETRY_COUNT_KEY])

    def test_budget_zero_fails_on_the_FIRST_refusal(self):
        disposition, item, _events = self._run(MEASURED_REFUSAL, budget=0)
        self.assertEqual("failed-safely", item["status"])
        self.assertEqual(runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS, disposition)

    def test_a_never_retry_class_falls_through_UNCHANGED(self):
        disposition, item, events = self._run(MISSING_RECEIPT_REFUSAL, budget=2)
        self.assertEqual("substantially-complete", disposition)
        self.assertEqual("substantially-complete", item["status"])
        self.assertNotIn("recovery_next", item)
        self.assertEqual(0, runner_shared.finalize_retry_attempts(item))
        self.assertFalse(events[0]["retryable"])

    def test_every_arm_records_a_refusal_with_a_remedy(self):
        for msg in (MEASURED_REFUSAL, SCOPE_REFUSAL, STALE_RECEIPT_REFUSAL):
            with self.subTest(msg=msg.splitlines()[0]):
                _disposition, item, _events = self._run(msg)
                refusal = render_stream.refusal_of_item(item)
                self.assertIsNotNone(refusal)
                assert refusal is not None
                self.assertEqual(runner_shared.FINALIZE_REFUSAL_CODE, refusal.code)
                self.assertTrue(refusal.reason.strip())
                self.assertTrue(refusal.remedy.strip())

    def test_an_exhausted_item_is_reported_FAILED_not_COMPLETED(self):
        item = _item()
        item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = 2
        _disposition, item, _events = self._run(MEASURED_REFUSAL, budget=2, item=item)
        rendered = render_stream.render_run_summary_table(_state([item]))
        outcome = next(
            render_stream._strip_ansi(line)
            for line in rendered.splitlines()
            if "Outcome:" in line
        )
        self.assertIn("FAILED", outcome)
        self.assertNotIn("COMPLETED", outcome)

    def test_the_REDISPATCHED_PROMPT_CONTAINS_the_gate_findings(self):
        """Assert on the PROMPT, not on the flag."""
        _disposition, item, _events = self._run(MEASURED_REFUSAL, budget=2)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            run_dir = repo / "run"
            run_dir.mkdir(parents=True)
            plan = repo / "plan.ipd.md"
            plan.write_text(
                RecordBuilder().plan(title="x", id6="83xuk-zow83", text_only=True),
                encoding="utf-8",
            )
            state = _state([item], retry_budget=2)
            state["repo"] = str(repo)
            for label_name in ("OC_HOST_LABELS", "AGY_HOST_LABELS"):
                with self.subTest(host=label_name):
                    prompt = runner_shared.build_prompt(
                        item,
                        state,
                        run_dir,
                        plan,
                        recovery=True,
                        labels=getattr(runner_shared, label_name),
                    )
                    self.assertIn(
                        "finalize_refused",
                        prompt,
                        "the recovery prompt must carry the refusal through the existing "
                        "`Prior attempt:` channel",
                    )
                    for token in (
                        "not 'performed' at pre-transition",
                        "empty Observed evidence at pre-transition",
                    ):
                        self.assertIn(
                            token,
                            prompt,
                            f"the agent must receive the gate's own finding {token!r}",
                        )

    def test_the_REDISPATCHED_PROMPT_CONTAINS_stale_receipt_findings(self):
        """V-02: rendered recovery prompt carries the stale receipt findings."""
        _disposition, item, _events = self._run(REDUCTION_REFUSAL_SINGULAR, budget=2)
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            run_dir = repo / "run"
            run_dir.mkdir(parents=True)
            plan = repo / "plan.ipd.md"
            plan.write_text(
                RecordBuilder().plan(title="x", id6="83xuk-zow83", text_only=True),
                encoding="utf-8",
            )
            state = _state([item], retry_budget=2)
            state["repo"] = str(repo)
            prompt = runner_shared.build_prompt(
                item,
                state,
                run_dir,
                plan,
                recovery=True,
                labels=runner_shared.AGY_HOST_LABELS,
            )
            self.assertIn("finalize_refused", prompt)
            self.assertIn("plan content digest no longer matches the receipt", prompt)
            self.assertIn("Scope-Paths entry REMOVED since begin", prompt)

    def test_a_REWRITE_refusal_is_requeued_with_the_justify_or_undo_notice(self):
        """The contract-rewrite class now reaches the agent, with instructions, not a dead end."""
        _disposition, item, _events = self._run(REWRITE_REFUSAL, budget=2)
        self.assertEqual("queued", item["status"])
        self.assertTrue(item.get("recovery_next"))
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            run_dir = repo / "run"
            run_dir.mkdir(parents=True)
            plan = repo / "plan.ipd.md"
            plan.write_text(
                RecordBuilder().plan(title="x", id6="83xuk-zow83", text_only=True),
                encoding="utf-8",
            )
            state = _state([item], retry_budget=2)
            state["repo"] = str(repo)
            prompt = runner_shared.build_prompt(
                item,
                state,
                run_dir,
                plan,
                recovery=True,
                labels=runner_shared.AGY_HOST_LABELS,
            )
            self.assertIn("The plan text changed after `begin`", prompt)
            self.assertIn("Change after begin:", prompt)
            self.assertIn(
                "Do NOT run `aw ipd begin` or `aw ipd finalize` yourself", prompt
            )
            first = runner_shared.build_prompt(
                item,
                state,
                run_dir,
                plan,
                recovery=False,
                labels=runner_shared.AGY_HOST_LABELS,
            )
            self.assertNotIn("The plan text changed after `begin`", first)

    def test_finalize_refused_is_an_ALLOWLISTED_prior_attempt_key(self):
        from agent_workflows import lane_containment

        self.assertIn("finalize_refused", lane_containment._PRIOR_ATTEMPT_SAFE_KEYS)

    def test_the_full_multi_finding_message_survives_the_projection_intact(self):
        from agent_workflows import lane_containment

        projected = lane_containment.prior_attempt_summary(
            {"number": 1, "finalize_refused": MEASURED_REFUSAL}, None
        )
        self.assertIsNotNone(projected)
        assert projected is not None
        self.assertEqual(MEASURED_REFUSAL, projected["finalize_refused"])


class BothHostsBehaveIdentically(unittest.TestCase):
    """E-03/E-06: the incident was agy and the twin is where drift hides."""

    def test_the_send_back_symbols_are_reachable_from_both_hosts(self):
        for driver in (oc_driver, agy_driver):
            with self.subTest(driver=driver.__name__):
                shared = driver.runner_shared
                self.assertIs(
                    shared.handle_finalize_refusal,
                    runner_shared.handle_finalize_refusal,
                )
                self.assertIs(
                    shared.finalize_refusal_is_retryable,
                    runner_shared.finalize_refusal_is_retryable,
                )

    def test_both_hosts_agree_on_the_success_bars(self):
        self.assertEqual(
            oc_driver.EXECUTION_SUCCESS_STATES, agy_driver.EXECUTION_SUCCESS_STATES
        )
        self.assertEqual(oc_driver.SUCCESS_STATES, agy_driver.SUCCESS_STATES)


class TheLoopIsMECHANICALLYBounded(unittest.TestCase):
    """E-06 / E-03: dispatches are strictly bounded by budget + 1."""

    def test_total_dispatches_for_one_item_never_exceed_budget_plus_one(self):
        for budget in (0, 1, 2, 5):
            with self.subTest(budget=budget):
                item = _item()
                state = _state([item], retry_budget=budget)
                dispatches = 0
                while True:
                    dispatches += 1
                    dec = runner_shared.finalize_retry_decision(
                        item, state, MEASURED_REFUSAL
                    )
                    if not dec.retry:
                        break
                    item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = dec.attempts + 1
                self.assertEqual(budget + 1, dispatches)


class TheOrchestratorBarIsNotKilledWhileRetryBudgetRemains(unittest.TestCase):
    """E-02's DECIDED treatment of the orchestrator injection sites."""

    def _decide(self, child_status, repo, setid="finalback"):
        queue = [
            {
                "id6": "kid001",
                "setid": setid,
                "status": child_status,
                "action": "execute",
            },
        ]
        return runner_shared.decide_orchestrator_dispatch(
            repo,
            setid,
            "par001",
            queue,
            terminal_states=runner_shared.TERMINAL_STATES,
            success_states=oc_driver.EXECUTION_SUCCESS_STATES,
        )

    def _repo_with_unfinished_child(self, temp):
        repo = Path(temp)
        rb = RecordBuilder(repo)
        rb.plan(
            title="orch",
            id6="par001",
            set="finalback",
            order=0,
            when="2026-09-08",
            slug="orch",
            plan_role="orchestrator",
            disposition="pending",
        )
        rb.plan(
            title="child",
            id6="kid001",
            set="finalback",
            order=1,
            when="2026-09-08",
            slug="child",
            plan_role="child",
            disposition="pending",
        )
        return repo

    def test_a_queued_retrying_child_is_NOT_declared_dead(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = self._repo_with_unfinished_child(temp)
            decision = self._decide("queued", repo)
            self.assertNotEqual(
                runner_shared.ORCH_REASON_DEAD_CHILDREN,
                decision.reason,
                "a child awaiting its correction turn must not kill the Set as dead-children",
            )
            self.assertNotEqual(runner_shared.ORCH_DISPATCH_TERMINATE, decision.outcome)

    def test_an_EXHAUSTED_child_DOES_terminate_the_set(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = self._repo_with_unfinished_child(temp)
            decision = self._decide(runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS, repo)
            self.assertEqual(runner_shared.ORCH_DISPATCH_TERMINATE, decision.outcome)
            self.assertEqual(runner_shared.ORCH_REASON_DEAD_CHILDREN, decision.reason)

    def test_the_exhausted_status_is_terminal_and_not_a_success(self):
        status = runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS
        self.assertIn(status, runner_shared.TERMINAL_STATES)
        self.assertNotIn(status, oc_driver.EXECUTION_SUCCESS_STATES)
        self.assertNotIn(status, runner_shared.SUCCESS_STATES)

    def test_a_retrying_child_is_not_terminal_which_is_what_makes_it_actionable(self):
        self.assertNotIn("queued", runner_shared.TERMINAL_STATES)

    def test_the_exhausted_status_keeps_the_manual_recovery_route(self):
        """Item in failed-safely is dispatched when retry_incomplete=True."""
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            item = _item(
                id6="a1b2c3", status=runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS
            )
            state = {
                "run_id": "r",
                "repo": str(run_dir),
                "queue": [item],
                "options": {},
            }
            oc_driver.save_state(run_dir, state)
            turns = []

            def _fake_execute(run_dir, state, itm, **kwargs):
                turns.append(itm["id6"])
                itm["status"] = "executed"
                oc_driver.save_state(run_dir, state)
                return {"disposition": "executed", "status": "executed"}

            with (
                mock.patch.object(oc_driver, "execute_item", side_effect=_fake_execute),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                oc_driver.run_queue(run_dir, retry_incomplete=True)

            self.assertEqual(["a1b2c3"], turns)
            loaded = oc_driver.load_state(run_dir)
            self.assertEqual("executed", loaded["queue"][0]["status"])


class ARefusedItemDoesNotSatisfyADependentEdge(unittest.TestCase):
    """A refused finalize does not satisfy a dependent edge."""

    def _edge_state(self, dep_status, repo):
        dep = _item(
            id6="61qak-miw18", status=dep_status, finalize_refusal=MEASURED_REFUSAL
        )
        dependent = _item(id6="92viv-kuy19", position=2, status="queued", attempts=[])
        dependent["dependencies"] = ["executed:61qak-miw18"]
        return {
            "run_id": "r",
            "repo": str(repo),
            "queue": [dep, dependent],
            "options": {},
        }

    def test_a_refused_dependency_does_not_release_its_dependent(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            pending = repo / ".aw" / "records" / "plans" / "pending"
            pending.mkdir(parents=True)
            (pending / "20260919-s-01-61qak-miw18-dep.ipd.md").write_text(
                RecordBuilder().plan(
                    title="dep", id6="61qak-miw18", status="approved", text_only=True
                ),
                encoding="utf-8",
            )
            state = self._edge_state("substantially-complete", repo)
            dependent = state["queue"][1]
            satisfied, unsatisfied = oc_driver.dependency_status(dependent, state)
            self.assertFalse(
                satisfied,
                "a dependency whose finalize was REFUSED must not release its dependent: its work "
                f"was never integrated (unsatisfied={unsatisfied})",
            )
            self.assertEqual(["executed:61qak-miw18"], unsatisfied)

    def test_the_cascade_and_edge_gate_remain_ONE_shared_object_per_host(self):
        self.assertIs(oc_driver.edge_satisfied, agy_driver.edge_satisfied)
        self.assertIs(
            oc_driver.cascade_dependency_blocked, agy_driver.cascade_dependency_blocked
        )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()


class RefreezeBeforeCorrectionFinalizeTests(unittest.TestCase):
    """The driver re-freezes ONLY after a STALE refusal, and never silently (ruling 2026-09-27)."""

    def _item(self, previous_refusal):
        return {
            "id6": "83xuk-zow83",
            "attempts": [
                {"number": 1, "finalize_refused": previous_refusal},
                {"number": 2},
            ],
        }

    def test_fires_only_when_the_previous_attempt_was_refused_STALE(self):
        from unittest import mock

        calls = []

        def fake_refreeze(repo, plan, **kw):
            calls.append(kw)
            return True, "re-frozen"

        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            with mock.patch(
                "agent_workflows.ipd_lifecycle.refreeze_receipt",
                side_effect=fake_refreeze,
            ):
                for refusal, expected in (
                    (REWRITE_REFUSAL, True),
                    (MEASURED_REFUSAL, False),
                    ("", False),
                ):
                    with self.subTest(refusal=refusal[:40]):
                        item = self._item(refusal)
                        attempt = item["attempts"][-1]
                        did = runner_shared.refreeze_stale_receipt_for_correction(
                            run_dir,
                            run_dir / "p.ipd.md",
                            item,
                            attempt,
                            actor="a",
                            run_dir=run_dir,
                        )
                        self.assertEqual(expected, did)
                        self.assertEqual(expected, "receipt_refrozen" in attempt)
            self.assertEqual(1, len(calls), "exactly the STALE case re-froze")
            events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
            self.assertIn("ipd-receipt-refrozen", events)

    def test_a_first_attempt_never_refreezes(self):
        item = {"id6": "83xuk-zow83", "attempts": [{"number": 1}]}
        with tempfile.TemporaryDirectory() as temp:
            self.assertFalse(
                runner_shared.refreeze_stale_receipt_for_correction(
                    Path(temp),
                    Path(temp) / "p",
                    item,
                    item["attempts"][0],
                    actor="a",
                    run_dir=Path(temp),
                )
            )


class FinalizeLockContentionTests(unittest.TestCase):
    """finlockwait-01 (`13geq-tus77`): lock contention retry and classification."""

    LOCK_BUSY_REFUSAL = (
        "ipd finalize writer lock held by active PID 402458 "
        "(owner git_commit_helper.offer_commit) for longer than 120s; "
        "wait for it to finish or, if that process is dead, remove .aw/state/ipd-finalize.lock"
    )

    MIXED_BUSY_REFUSAL = (
        "refused: pre-transition gate did NOT conform (error); plan left unmoved.\n"
        "  IPD-S404 E-01: not 'performed' at pre-transition\n"
        "ipd finalize writer lock held by active PID 402458 (owner git_commit_helper.offer_commit)"
    )

    def test_lock_busy_is_classified_as_contention_and_NOT_agent_sendback(self):
        item = _item()
        state = _state([item], retry_budget=2)
        dec = runner_shared.finalize_retry_decision(item, state, self.LOCK_BUSY_REFUSAL)
        self.assertTrue(dec.lock_contention, "must be classified as lock contention")
        self.assertFalse(
            dec.retry, "lock contention must NOT trigger an agent send-back turn"
        )
        self.assertFalse(dec.exhausted, "first contention is not budget-exhausted")
        self.assertFalse(
            runner_shared.finalize_refusal_is_retryable(self.LOCK_BUSY_REFUSAL),
            "finalize_refusal_is_retryable allowlist must not include lock contention",
        )

    def test_mixed_message_with_ipd_finding_is_NOT_treated_as_contention(self):
        item = _item()
        state = _state([item], retry_budget=2)
        dec = runner_shared.finalize_retry_decision(
            item, state, self.MIXED_BUSY_REFUSAL
        )
        self.assertFalse(
            dec.lock_contention,
            "mixed messages carrying IPD- findings must NOT be classified as contention",
        )

    def test_contention_reattempt_succeeds_leaves_item_executed_with_budget_unchanged(
        self,
    ):
        item = _item()
        item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = 0
        events = []
        call_count = [0]

        def fake_driver_finalize(repo, plan_path, id6, actor, msg, run_id=None):
            call_count[0] += 1
            if call_count[0] == 1:
                return 1, self.LOCK_BUSY_REFUSAL
            return 0, "ok"

        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            rc, msg = runner_shared.finalize_with_contention_retry(
                fake_driver_finalize,
                Path("/fake/repo"),
                Path("/fake/repo/plan.ipd.md"),
                item["id6"],
                "actor",
                "message",
                item=item,
                run_dir=run_dir,
                append_jsonl=lambda p, ev: events.append(ev),
                backoff_seconds=0.0,
            )

        self.assertEqual(0, rc)
        self.assertEqual("ok", msg)
        self.assertEqual(2, call_count[0], "re-attempted driver_finalize")
        self.assertEqual(
            0,
            item[runner_shared.FINALIZE_RETRY_COUNT_KEY],
            "correction budget counter must remain untouched",
        )
        self.assertEqual(1, len(events))
        self.assertEqual("ipd-finalize-lock-wait", events[0]["event"])
        self.assertEqual(1, events[0]["attempt"])
        self.assertEqual(402458, events[0]["pid"])
        self.assertEqual("git_commit_helper.offer_commit", events[0]["owner"])

    def test_exhausted_contention_ends_in_terminal_failure_status_with_cause_lock_contention(
        self,
    ):
        item = _item()
        item[runner_shared.FINALIZE_RETRY_COUNT_KEY] = 0
        state = _state([item], retry_budget=2)
        saved = []
        events = []

        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            disposition = runner_shared.handle_finalize_refusal(
                run_dir=run_dir,
                state=state,
                item=item,
                attempt=item["attempts"][-1],
                fin_rc=1,
                fin_msg=self.LOCK_BUSY_REFUSAL,
                disposition="substantially-complete",
                host_labels=None,
                save_state=lambda rd, st: saved.append(st),
                append_jsonl=lambda path, rec: events.append(rec),
            )

        self.assertEqual(runner_shared.FINALIZE_RETRY_EXHAUSTED_STATUS, disposition)
        self.assertEqual("failed-safely", item["status"])
        self.assertEqual(
            0, item[runner_shared.FINALIZE_RETRY_COUNT_KEY], "budget unchanged"
        )
        self.assertEqual(1, len(events))
        refused_event = events[0]
        self.assertEqual("ipd-finalize-refused", refused_event["event"])
        self.assertEqual("lock-contention", refused_event.get("cause"))
        self.assertTrue(refused_event["retryable"])
        self.assertFalse(refused_event["retry_scheduled"])

    def test_lane_arm_reattempt_keeps_lane_repo_argument(self):
        """The LANE arm re-attempts driver_finalize with the LANE worktree repo, never re-resolving to main."""
        lane_repo = Path("/tmp/lane_worktree_123")
        called_repos = []

        def fake_driver_finalize(repo, plan_path, id6, actor, msg, run_id=None):
            called_repos.append(repo)
            return 1, self.LOCK_BUSY_REFUSAL

        item = _item()
        events = []
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            rc, _msg = runner_shared.finalize_with_contention_retry(
                fake_driver_finalize,
                lane_repo,
                lane_repo / "plan.ipd.md",
                item["id6"],
                "actor",
                "message",
                item=item,
                run_dir=run_dir,
                append_jsonl=lambda p, ev: events.append(ev),
                max_reattempts=3,
                backoff_seconds=0.0,
            )

        self.assertEqual(1, rc)
        self.assertEqual(4, len(called_repos), "initial attempt + 3 reattempts")
        for r in called_repos:
            self.assertEqual(
                lane_repo, r, "all attempts must keep the lane repo argument"
            )
        self.assertEqual(3, len(events))
        for idx, ev in enumerate(events, start=1):
            self.assertEqual("ipd-finalize-lock-wait", ev["event"])
            self.assertEqual(idx, ev["attempt"])
            self.assertEqual(402458, ev["pid"])
            self.assertEqual("git_commit_helper.offer_commit", ev["owner"])

    def test_git_index_lock_refusal_is_classified_as_lock_contention(self):
        """A git index.lock refusal during fast-forward landing is classified as lock contention."""
        msg = (
            "refused: lifecycle commit did not happen (git rc=1: git REFUSED to fast-forward "
            "the shared checkout onto 0a6920596cc6 because the git index lock (index.lock) was "
            "held in the target checkout. git said: error: Unable to create "
            "'/repo/.git/worktrees/lane/index.lock': File exists.)"
        )
        item = _item()
        state = _state([item], retry_budget=2)
        dec = runner_shared.finalize_retry_decision(item, state, msg)
        self.assertTrue(dec.lock_contention)
        self.assertFalse(dec.retry)
        self.assertFalse(dec.exhausted)


class ScopeAckFallbackAndRemedyAccuracyTests(unittest.TestCase):
    """Behavioral regressions for run-20261125T103744Z-2547641 scope-ack skew and refusal remedies."""

    def _init_plan_repo(self, repo: Path, plan_id: str, scope_paths: str) -> Path:
        from tests.test_ipd_lifecycle_cli import (
            _commit_all,
            _completed_plan_text,
            _init_git,
            _write_plan,
        )

        repo.mkdir(parents=True, exist_ok=True)
        _init_git(repo)
        plan_name = f"20261125-demo-01-{plan_id}-demo.ipd.md"
        plan = _write_plan(
            repo,
            _completed_plan_text(plan_id=plan_id, scope_paths=scope_paths),
            plan_name,
        )
        (repo / "src").mkdir(exist_ok=True)
        (repo / "src" / "demo.txt").write_text("before\n", encoding="utf-8")
        (repo / "src" / "unused.txt").write_text("unchanged\n", encoding="utf-8")
        _commit_all(repo, "init")
        return plan

    def test_scope_reconciliation_refusal_remedy_names_scope_flags_not_ev_bookkeeping(
        self,
    ):
        """A scope-reconciliation refusal must not tell the operator to fix E-*/V-* bookkeeping."""
        unmod_refusal = (
            "refused: finalize needs scope reconciliation answers (plan left unmoved).\n"
            "  attribution: run-record-exact (this execution's own recorded commit SHAs)\n"
            "Supply them with:\n"
            "  aw ipd finalize 68rib-xan61 --actor a --message m --apply "
            "--scope-ack tests/test_runner_shared.py[=not-needed]\n"
            "  IPD-FINALIZE declared-but-unmodified path needs a --scope-ack: "
            "tests/test_runner_shared.py"
        )
        remedy = runner_shared.finalize_retry_remedy(
            runner_shared.OC_HOST_LABELS,
            "68rib-xan61",
            False,
            fin_msg=unmod_refusal,
        )
        self.assertIn("--scope-ack", remedy)
        self.assertIn("--scope-reason", remedy)
        self.assertIn("aw ipd finalize 68rib-xan61", remedy)
        self.assertIn("aw oc run resume <run-id>", remedy)
        self.assertNotIn("E-*", remedy)
        self.assertNotIn("V-*", remedy)

        # Verify handle_finalize_refusal propagates fin_msg into the recorded Refusal.remedy.
        item = _item(id6="68rib-xan61")
        attempt = item["attempts"][0]
        state = _state([item], retry_budget=2)
        with tempfile.TemporaryDirectory() as tmp:
            runner_shared.handle_finalize_refusal(
                run_dir=Path(tmp),
                state=state,
                item=item,
                attempt=attempt,
                fin_rc=1,
                fin_msg=unmod_refusal,
                disposition="fail-gate",
                host_labels=runner_shared.OC_HOST_LABELS,
                save_state=lambda _rd, _st: None,
                append_jsonl=lambda _p, _ev: None,
            )
        recorded_remedy = item["refusal"]["remedy"]
        self.assertIn("--scope-ack", recorded_remedy)
        self.assertNotIn("E-*", recorded_remedy)

        # Stale receipt and hook refusals also emit tailored remedies.
        stale_remedy = runner_shared.finalize_retry_remedy(
            runner_shared.AGY_HOST_LABELS,
            "77tin-nad45",
            False,
            fin_msg=STALE_RECEIPT_REFUSAL,
        )
        self.assertIn("aw ipd begin 77tin-nad45", stale_remedy)
        self.assertIn("aw agy run resume <run-id>", stale_remedy)
        self.assertNotIn("E-*", stale_remedy)

        hook_msg = (
            f"refused: {runner_shared.RETRYABLE_HOOK_FINALIZE_SUMMARY} "
            f"({runner_shared.RETRYABLE_HOOK_FINALIZE_HOOKS_RAN}: trailing-whitespace failed)"
        )
        hook_remedy = runner_shared.finalize_retry_remedy(
            runner_shared.OC_HOST_LABELS,
            "77tin-nad45",
            False,
            fin_msg=hook_msg,
        )
        self.assertIn("git hook", hook_remedy)
        self.assertNotIn("E-*", hook_remedy)

    def test_driver_finalize_auto_acks_declared_unmodified_when_precheck_misses_it(
        self,
    ):
        """Even when in-process compute_scope_reconciliation returns empty, driver_finalize auto-acks declared-but-unmodified paths."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = self._init_plan_repo(repo, "ack001", "src/demo.txt, src/unused.txt")
            actor = oc_driver.driver_actor({"options": {"model": "opus"}})
            rc, msg = oc_driver.driver_begin(repo, "ack001", actor)
            self.assertEqual(rc, 0, msg)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            subprocess.run(["git", "add", "src/demo.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "work"], cwd=repo, check=True)

            with mock.patch.object(
                runner_shared,
                "compute_scope_reconciliation",
                return_value=runner_shared.ScopeReconciliation({}, {}, ()),
            ):
                fin_rc, fin_msg = oc_driver.driver_finalize(
                    repo, plan, "ack001", actor, "self-finalize verified"
                )
            self.assertEqual(fin_rc, 0, fin_msg)
            executed = repo / ".aw" / "records" / "plans" / "executed" / plan.name
            self.assertTrue(
                executed.is_file(), f"expected finalized plan at {executed}"
            )
            log_text = (repo / ".aw" / "records" / "meta" / "ack001.jsonl").read_text(
                encoding="utf-8"
            )
            self.assertIn("src/unused.txt", log_text)
            self.assertIn("auto-acknowledged by aw oc run", log_text)

    def test_driver_finalize_does_not_auto_fill_out_of_scope_reasons(self):
        """Out-of-scope paths stay fail-closed even while co-occurring declared-but-unmodified paths are auto-acked."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = self._init_plan_repo(repo, "ack002", "src/demo.txt, src/unused.txt")
            actor = oc_driver.driver_actor({"options": {"model": "opus"}})
            rc, msg = oc_driver.driver_begin(repo, "ack002", actor)
            self.assertEqual(rc, 0, msg)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            (repo / "src" / "extra.txt").write_text("unplanned\n", encoding="utf-8")
            subprocess.run(
                ["git", "add", "src/demo.txt", "src/extra.txt"], cwd=repo, check=True
            )
            subprocess.run(["git", "commit", "-qm", "work"], cwd=repo, check=True)

            with mock.patch.object(
                runner_shared,
                "compute_scope_reconciliation",
                return_value=runner_shared.ScopeReconciliation({}, {}, ()),
            ):
                fin_rc, fin_msg = oc_driver.driver_finalize(
                    repo, plan, "ack002", actor, "self-finalize verified"
                )
            self.assertEqual(fin_rc, 1, fin_msg)
            self.assertIn(
                "out-of-scope path needs a --scope-reason: src/extra.txt", fin_msg
            )
            self.assertNotIn(
                "declared-but-unmodified path needs a --scope-ack", fin_msg
            )
            self.assertTrue(
                runner_shared.finalize_refusal_is_retryable(fin_msg),
                f"once unmodified acks are supplied, the remaining out-of-scope refusal must be retryable: {fin_msg}",
            )

    def test_reconcile_scope_tty_prompt_only_asks_for_unanswered_paths(self):
        """Interactive TTY prompt skips paths already satisfied by --scope-ack / --scope-reason."""
        prompt_calls: list[tuple[list[str], list[str]]] = []

        def fake_prompt(oos: list[str], unmod: list[str]) -> dict[str, dict[str, str]]:
            prompt_calls.append((list(oos), list(unmod)))
            return {
                "reasons": {p: "prompted reason" for p in oos},
                "acks": {p: "prompted ack" for p in unmod},
            }

        # Already answered via CLI flags -> prompt must NOT be called at all.
        out = ipd_lifecycle._reconcile_scope(
            "demo01",
            "actor",
            "msg",
            out_of_scope=["src/extra.py"],
            in_scope_unmodified=["tests/test_demo.py"],
            scope_reasons={"src/extra.py": "needed"},
            scope_acks={"tests/test_demo.py": "not-needed"},
            interactive=True,
            prompt=fake_prompt,
        )
        self.assertTrue(out.ok)
        self.assertEqual(prompt_calls, [])
        self.assertEqual(out.acks["tests/test_demo.py"], "not-needed")
        self.assertEqual(out.reasons["src/extra.py"], "needed")

        # Partially answered -> prompt receives ONLY the missing paths.
        out2 = ipd_lifecycle._reconcile_scope(
            "demo01",
            "actor",
            "msg",
            out_of_scope=["src/extra.py"],
            in_scope_unmodified=["tests/test_a.py", "tests/test_b.py"],
            scope_reasons={"src/extra.py": "needed"},
            scope_acks={"tests/test_a.py": "not-needed"},
            interactive=True,
            prompt=fake_prompt,
        )
        self.assertTrue(out2.ok)
        self.assertEqual(prompt_calls, [([], ["tests/test_b.py"])])
        self.assertEqual(out2.acks["tests/test_a.py"], "not-needed")
        self.assertEqual(out2.acks["tests/test_b.py"], "prompted ack")

    def test_defect_report_backlog_carrier_is_auto_reconciled_for_finalize(self):
        """A newly filed open backlog item cited in defect_report is auto-reconciled so finalize succeeds on attempt 1."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = self._init_plan_repo(repo, "def001", "src/demo.txt")
            actor = oc_driver.driver_actor({"options": {"model": "opus"}})
            rc, msg = oc_driver.driver_begin(repo, "def001", actor)
            self.assertEqual(rc, 0, msg)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            backlog_path = RecordBuilder(repo).backlog(
                id6="20tij-xaq19",
                set="20tij-xaq19",
                order=1,
                when="2026-11-25",
                slug="postcut-ipd-lint-bullets",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Postcut lint",
            )
            assert isinstance(backlog_path, Path)
            backlog_rel = backlog_path.relative_to(repo).as_posix()
            subprocess.run(
                ["git", "add", "src/demo.txt", ".aw/records"], cwd=repo, check=True
            )
            subprocess.run(
                ["git", "commit", "-qm", "work + defect"], cwd=repo, check=True
            )

            defect_record = {
                "state": "found",
                "findings": [
                    {
                        "what": "Lint mismatch on post-cutover tree; filed as backlog 20tij-xaq19.",
                        "where": "agent_workflows/ipd_lint.py; backlog 20tij-xaq19",
                    }
                ],
            }
            recorded = runner_shared.record_defect_report_backlog_scope_reasons(
                repo,
                plan,
                "def001",
                defect_record,
                labels=runner_shared.OC_HOST_LABELS,
            )
            self.assertIn(backlog_rel, recorded)
            self.assertIn("20tij-xaq19", recorded[backlog_rel])

            fin_rc, fin_msg = oc_driver.driver_finalize(
                repo, plan, "def001", actor, "self-finalize verified"
            )
            self.assertEqual(fin_rc, 0, fin_msg)
            executed = repo / ".aw" / "records" / "plans" / "executed" / plan.name
            self.assertTrue(
                executed.is_file(), f"expected finalized plan at {executed}"
            )
            self.assertIn(
                "defect-report backlog carrier 20tij-xaq19",
                (repo / ".aw" / "records" / "meta" / "def001.jsonl").read_text(
                    encoding="utf-8"
                ),
            )

    def test_defect_report_auto_reconcile_ignores_uncited_backlog_and_non_backlog(self):
        """Uncited new open backlog items auto-reconcile at finalize while pre-existing backlog edits and arbitrary files stay fail-closed."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            plan = self._init_plan_repo(repo, "def002", "src/demo.txt")
            existing_path = RecordBuilder(repo).backlog(
                id6="pre001",
                set="pre001",
                order=1,
                when="2026-11-24",
                slug="preexisting-backlog",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Pre-existing item",
            )
            assert isinstance(existing_path, Path)
            existing_rel = existing_path.relative_to(repo).as_posix()
            subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "add preexisting backlog"],
                cwd=repo,
                check=True,
            )

            actor = oc_driver.driver_actor({"options": {"model": "opus"}})
            rc, msg = oc_driver.driver_begin(repo, "def002", actor)
            self.assertEqual(rc, 0, msg)

            (repo / "src" / "demo.txt").write_text("after\n", encoding="utf-8")
            (repo / "src" / "extra.txt").write_text("unplanned\n", encoding="utf-8")
            existing_path.write_text(
                existing_path.read_text(encoding="utf-8") + "\nEdited after begin.\n",
                encoding="utf-8",
            )
            uncited_path = RecordBuilder(repo).backlog(
                id6="zzzz99",
                set="zzzz99",
                order=1,
                when="2026-11-25",
                slug="uncited-backlog",
                status="open",
                priority="medium",
                work_kind="bug",
                summary="Uncited",
            )
            assert isinstance(uncited_path, Path)
            uncited_rel = uncited_path.relative_to(repo).as_posix()
            subprocess.run(
                ["git", "add", "src/demo.txt", "src/extra.txt", ".aw/records"],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "work + uncited + edited preexisting"],
                cwd=repo,
                check=True,
            )

            defect_record = {
                "state": "found",
                "findings": [
                    {
                        "what": "Saw bug tracked by backlog abc123 only.",
                        "where": "agent_workflows/foo.py",
                    }
                ],
            }
            recorded = runner_shared.record_defect_report_backlog_scope_reasons(
                repo,
                plan,
                "def002",
                defect_record,
                labels=runner_shared.OC_HOST_LABELS,
            )
            self.assertEqual(recorded, {})

            recon = runner_shared.compute_scope_reconciliation(
                repo, plan, labels=runner_shared.OC_HOST_LABELS
            )
            self.assertIn(uncited_rel, recon.reasons)
            self.assertNotIn(uncited_rel, recon.unjustified_out_of_scope)
            self.assertIn(existing_rel, recon.unjustified_out_of_scope)
            self.assertIn("src/extra.txt", recon.unjustified_out_of_scope)

            fin_rc, fin_msg = oc_driver.driver_finalize(
                repo, plan, "def002", actor, "self-finalize verified"
            )
            self.assertEqual(fin_rc, 1, fin_msg)
            self.assertIn("src/extra.txt", fin_msg)
            self.assertIn(existing_rel, fin_msg)
            self.assertNotIn(uncited_rel, fin_msg)

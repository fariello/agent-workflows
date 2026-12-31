"""Table-driven behavioral tests for E-item action receipts and concrete V-evidence (IPD 81poq-zav89).

Covers:
- `ipd_schema.parse_action_receipt_tokens`, `execution_receipt_error`, and `validation_evidence_error`
- `ipd_lint.lint_text` / `ipd_lint.lint_file` at `pre-transition` (`IPD-S409`, `IPD-S410`),
  cutover grandfathering, undated suppression, orchestrator exemption, continuation sub-fields,
  and `ipd_lifecycle.frozen_region_digest` stability
- `runner_shared.retryable_finalize_finding_codes`, `finalize_refusal_is_retryable`, and
  one-off vs. reusable `build_prompt` receipt guidance.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import List, Optional, Tuple

import pytest

from agent_workflows import (
    artifact_meta,
    ipd_lifecycle,
    ipd_lint,
    ipd_schema,
    runner_shared,
)
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _legacy_plan(
    *,
    date: Optional[str] = "2026-12-30",
    kind: str = "child",
    e_block: str,
    v_block: str,
) -> str:
    meta_lines = []
    if date is not None:
        meta_lines.append(f"- Date: {date}")
    meta_lines.extend(
        [
            f"- Kind: {kind}",
            "- Concern: execevidence",
            "- Scope: unit test",
            "- Status: approved",
            "- Author: tester",
            "- Id: 81poq-zav89",
            "- Set: demo",
            "- Order: 0" if kind == "orchestrator" else "- Order: 1",
            "- Highest E allocated: 01",
            "- Approval: 2026-12-30, human: approved",
            "- Readiness: go-pending-approval",
            "- Scope-Paths: src/app.py",
            "- Item-Dependencies: none",
            "- Priority: medium",
            "- Work-Kind: chore",
        ]
    )
    if kind == "orchestrator":
        middle = (
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n"
            "| 01 | `abc123` | `x.ipd.md` | work | none |\n\n"
            "## Completion criteria (the whole Set is done only when)\n\n"
            "- Child `abc123` executed.\n\n"
            "## Cross-IPD validation\n\n"
            "- Verified.\n\n"
            "## Deferred / out of scope (with reason)\n\n"
            "None.\n\n"
            "## Scope check\n\n"
            "- Over-scope: none.\n\n"
            "## Required tests / validation\n\n"
            "- None.\n\n"
            "## Open questions\n\n"
            "No open questions.\n\n"
            "## Validation and cross-check (verify before reporting the Set complete)\n\n"
        )
    else:
        middle = (
            "## Project conventions discovered (Step 0)\n\n"
            "- None.\n\n"
            "## Findings\n\n"
            "| Id | Evidence | Finding |\n"
            "|---|---|---|\n"
            "| F-01 | `src/app.py` | Baseline. |\n\n"
            "## Proposed changes (ordered, validatable)\n\n"
            "1. Update `src/app.py`.\n\n"
            "## Deferred / out of scope (with reason)\n\n"
            "None.\n\n"
            "## Scope check\n\n"
            "- Over-scope: none.\n\n"
            "## Required tests / validation\n\n"
            "- Run pytest.\n\n"
            "## Spec / documentation sync\n\n"
            "- None.\n\n"
            "## Open questions\n\n"
            "No open questions.\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
        )
    return (
        "# IPD: Synthetic Execution Evidence Test\n\n"
        + "\n".join(meta_lines)
        + "\n\n## Goal\n\nTest IPD-S409 and IPD-S410.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        + e_block.strip()
        + "\n\n"
        + middle
        + v_block.strip()
        + "\n\n## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


class ActionReceiptValidatorTests(unittest.TestCase):
    """Table-driven behavioral checks for `execution_receipt_error` and `parse_action_receipt_tokens`."""

    #: (case, value, expect_valid, expected_tokens_subset, why)
    RECEIPT_CASES: Tuple[
        Tuple[str, str, bool, Tuple[Tuple[str, str], ...], str], ...
    ] = (
        (
            "typed commit colon",
            "commit:abc1234",
            True,
            (("commit", "abc1234"),),
            "typed commit:<sha> is a canonical E-item action receipt",
        ),
        (
            "typed git colon",
            "git:0123456789abcdef",
            True,
            (("commit", "0123456789abcdef"),),
            "typed git:<sha> binds to a commit hash",
        ),
        (
            "typed commit space hex letters",
            "commit deadbee",
            True,
            (("commit", "deadbee"),),
            "commit <7-40 hex> accepts letter-only hex SHAs",
        ),
        (
            "repo relative path",
            "agent_workflows/ipd_schema.py",
            True,
            (("path", "agent_workflows/ipd_schema.py"),),
            "repo-relative POSIX file path binds edited code",
        ),
        (
            "durable symbol anchor",
            "agent_workflows/ipd_schema.py::parse_action_receipt_tokens",
            True,
            (("path", "agent_workflows/ipd_schema.py::parse_action_receipt_tokens"),),
            "durable ::Symbol anchors remain valid path tokens",
        ),
        (
            "durable heading anchor",
            "docs/artifact-lifecycles.md#Pre-transition",
            True,
            (("path", "docs/artifact-lifecycles.md#Pre-transition"),),
            "durable #Heading anchors remain valid path tokens",
        ),
        (
            "recognized root filenames",
            "AGENTS.md, README.md, DECISIONS.md, CHANGELOG.md, Makefile, pyproject.toml",
            True,
            (
                ("path", "AGENTS.md"),
                ("path", "README.md"),
                ("path", "DECISIONS.md"),
                ("path", "CHANGELOG.md"),
                ("path", "Makefile"),
                ("path", "pyproject.toml"),
            ),
            "all six recognized root filenames are accepted without directory slashes",
        ),
        (
            "typed sha256 receipt",
            "sha256:0123456789abcdef0123",
            True,
            (("receipt", "sha256:0123456789abcdef0123"),),
            "typed sha256 digest is a valid receipt token",
        ),
        (
            "typed receipt ev evidence run turn",
            "receipt:rcpt-1, ev:ev-02, evidence:e-3, run:run-20261231T033156Z-1, turn:2",
            True,
            (
                ("receipt", "receipt:rcpt-1"),
                ("receipt", "ev:ev-02"),
                ("receipt", "evidence:e-3"),
                ("receipt", "run:run-20261231T033156Z-1"),
                ("receipt", "turn:2"),
            ),
            "all typed receipt/evidence/run/turn identifiers parse as receipt tokens",
        ),
        (
            "cmd with git revision range",
            "cmd:git diff HEAD~1..HEAD",
            True,
            (("command", "git diff HEAD~1..HEAD"),),
            "git revision ranges like HEAD~1..HEAD inside cmd: must not trigger path traversal",
        ),
        (
            "untagged id10",
            "81poq-zav89",
            True,
            (("artifact_id", "81poq-zav89"),),
            "unambiguous id10 matches as an artifact_id receipt",
        ),
        (
            "untagged digit-bearing id6",
            "abc123",
            True,
            (("artifact_id", "abc123"),),
            "digit-bearing legacy id6 matches as an artifact_id receipt",
        ),
        (
            "explicitly tagged all-letter artifact id6",
            "artifact:abcdef",
            True,
            (("artifact_id", "abcdef"),),
            "artifact:<id> accepts any valid artifact_core ID including all-letter legacy id6",
        ),
        (
            "empty value",
            "",
            False,
            (),
            "missing action receipt must fail",
        ),
        (
            "whitespace value",
            "   \t\n  ",
            False,
            (),
            "whitespace-only action receipt must fail",
        ),
        (
            "placeholder todo",
            "todo",
            False,
            (),
            "placeholder token must fail",
        ),
        (
            "placeholder looks good",
            "looks good",
            False,
            (),
            "bare approval phrase must fail",
        ),
        (
            "placeholder done verified",
            "done, verified.",
            False,
            (),
            "chained bare placeholder words must fail",
        ),
        (
            "placeholder see above",
            "see above",
            False,
            (),
            "deferring placeholder must fail",
        ),
        (
            "gibberish prose",
            "qqq gibberish, no receipt, no artifact, no command",
            False,
            (),
            "ungrounded gibberish has no concrete receipt token",
        ),
        (
            "six-letter English word tested",
            "tested",
            False,
            (),
            "6-letter English words without digits must never match as legacy id6",
        ),
        (
            "six-letter English words manual worked",
            "manual check worked",
            False,
            (),
            "ordinary 6-letter prose words must never pass as artifact IDs",
        ),
        (
            "http URL excluded",
            "http://example.com/foo/bar.py",
            False,
            (),
            "URLs must not be treated as repo-relative filesystem paths",
        ),
        (
            "https URL excluded",
            "https://github.com/fariello/agent-workflows",
            False,
            (),
            "HTTPS URLs must not be treated as repo-relative filesystem paths",
        ),
        (
            "slash prose read/write",
            "read/write",
            False,
            (),
            "slash-joined prose tokens must never be treated as paths",
        ),
        (
            "slash prose pass/fail",
            "pass/fail",
            False,
            (),
            "slash-joined status prose must never be treated as paths",
        ),
        (
            "slash prose ratio 3/3",
            "3/3",
            False,
            (),
            "numeric ratios must never be treated as paths",
        ),
        (
            "slash prose E-01/V-01",
            "E-01/V-01",
            False,
            (),
            "checklist ID pairs must never be treated as paths",
        ),
        (
            "control character NUL",
            "commit:abc1234\x00",
            False,
            (),
            "ASCII control characters must be rejected",
        ),
        (
            "control character DEL",
            "src/app.py\x7f",
            False,
            (),
            "ASCII DEL (127) must be rejected",
        ),
        (
            "leading absolute POSIX path",
            "/etc/passwd",
            False,
            (),
            "leading absolute POSIX paths are unsafe",
        ),
        (
            "embedded absolute POSIX path",
            "commit:abc1234, /etc/passwd",
            False,
            (),
            "embedded absolute POSIX path alongside valid commit must still be rejected",
        ),
        (
            "leading Windows drive path",
            r"C:\tmp\x.py",
            False,
            (),
            "leading Windows drive paths are unsafe",
        ),
        (
            "embedded Windows drive path",
            r"commit:abc1234, C:\tmp\x.py",
            False,
            (),
            "embedded Windows drive path alongside valid commit must still be rejected",
        ),
        (
            "UNC backslash path",
            r"\\server\share\file.py",
            False,
            (),
            "UNC paths are unsafe",
        ),
        (
            "leading parent traversal",
            "../secret.txt",
            False,
            (),
            "leading .. traversal segments are unsafe",
        ),
        (
            "embedded parent traversal",
            "commit:abc1234, ../secret.txt",
            False,
            (),
            "embedded .. traversal segment alongside valid commit must still be rejected",
        ),
        (
            "traversal inside cmd",
            "cmd:cat ../secret.txt",
            False,
            (),
            ".. path-traversal inside cmd: must still be rejected",
        ),
    )

    def test_execution_receipt_table(self) -> None:
        wrong: List[str] = []
        positive_failed = False
        for case, value, expect_valid, expected_subset, why in self.RECEIPT_CASES:
            err = ipd_schema.execution_receipt_error(value)
            tokens, parse_errors = ipd_schema.parse_action_receipt_tokens(value)
            is_valid = err is None
            if is_valid != expect_valid:
                if expect_valid:
                    positive_failed = True
                wrong.append(
                    f"  {case}: expected valid={expect_valid}, got err={err!r}, "
                    f"tokens={tokens!r}, parse_errors={parse_errors!r} ({why})"
                )
                continue
            if expect_valid:
                for tok in expected_subset:
                    if tok not in tokens:
                        positive_failed = True
                        wrong.append(
                            f"  {case}: missing expected token {tok!r} in {tokens!r} ({why})"
                        )
            else:
                # Non-path prose and URLs must never leak path tokens to candidate-state checks.
                if case in (
                    "http URL excluded",
                    "https URL excluded",
                    "slash prose read/write",
                    "slash prose pass/fail",
                    "slash prose ratio 3/3",
                    "slash prose E-01/V-01",
                ):
                    path_toks = [t for t in tokens if t[0] == "path"]
                    if path_toks:
                        wrong.append(
                            f"  {case}: leaked path tokens {path_toks!r} ({why})"
                        )

        if wrong:
            prefix = (
                "POSITIVE ROW FAILED (negative rows may be vacuous):\n"
                if positive_failed
                else ""
            )
            self.fail(
                f"{prefix}{len(wrong)} of {len(self.RECEIPT_CASES)} action receipt cases failed:\n"
                + "\n".join(wrong)
            )


class ValidationEvidenceValidatorTests(unittest.TestCase):
    """Table-driven behavioral checks for `validation_evidence_error`."""

    #: (case, observed, binding, matching_e_bound, expect_valid, required_err_substrings, why)
    EVIDENCE_CASES: Tuple[
        Tuple[str, str, str, bool, bool, Tuple[str, ...], str], ...
    ] = (
        (
            "pytest command and summary",
            "python3 -m pytest tests/test_ipd_schema.py -> 12 passed in 0.42s",
            "",
            True,
            True,
            (),
            "real pytest command and pass summary is concrete evidence",
        ),
        (
            "exit code signal",
            "Command finished with exit code 0 after verifying output.",
            "",
            True,
            True,
            (),
            "explicit exit code is a concrete observable signal",
        ),
        (
            "returncode signal",
            "Subprocess completed with returncode=0.",
            "",
            True,
            True,
            (),
            "explicit returncode=0 is a concrete observable signal",
        ),
        (
            "unittest Ran summary",
            "Ran 14 tests in 0.12s; OK (14 tests)",
            "",
            True,
            True,
            (),
            "unittest summary counts as concrete evidence",
        ),
        (
            "unified diff header",
            "diff --git a/src/app.py b/src/app.py\n@@ -1,1 +1,1 @@",
            "",
            True,
            True,
            (),
            "unified diff headers are concrete evidence",
        ),
        (
            "durable symbol anchor",
            "Inspected agent_workflows/ipd_lint.py::check_checkpoint behavior.",
            "",
            True,
            True,
            (),
            "repo-relative path with durable symbol anchor is concrete evidence",
        ),
        (
            "typed evidence ref and valid binding",
            "Recorded ev:ev-01 matching commit:abc1234",
            "commit:abc1234",
            True,
            True,
            (),
            "valid Evidence binding alongside concrete evidence passes",
        ),
        (
            "unambiguous id10",
            "Verified against plan 81poq-zav89.",
            "",
            True,
            True,
            (),
            "unambiguous id10 counts as concrete reference",
        ),
        (
            "commit SHA in HEAD context",
            "Checked at HEAD 8e2d2030.",
            "",
            True,
            True,
            (),
            "commit SHA in HEAD context counts as concrete evidence",
        ),
        (
            "empty observed evidence",
            "",
            "",
            True,
            False,
            ("non-empty",),
            "empty observed evidence must fail",
        ),
        (
            "gibberish evidence",
            "qqq gibberish, no receipt, no artifact, no command",
            "",
            True,
            False,
            ("concrete",),
            "ungrounded gibberish must fail",
        ),
        (
            "bare assertion done verified",
            "done, verified.",
            "",
            True,
            False,
            ("placeholder",),
            "bare placeholder assertion must fail",
        ),
        (
            "bare assertion looks good",
            "looks good",
            "",
            True,
            False,
            ("placeholder",),
            "looks good placeholder must fail",
        ),
        (
            "six-letter English prose",
            "manual check worked",
            "",
            True,
            False,
            ("concrete",),
            "6-letter English words without digits must not pass as artifact IDs",
        ),
        (
            "control char in observed",
            "pytest tests/test_x.py: 1 passed\x07",
            "",
            True,
            False,
            ("control",),
            "ASCII control characters in observed evidence must fail",
        ),
        (
            "unredacted POSIX home path",
            "Ran pytest " + "/ho" + "me/jdoe/repo/tests/test_x.py: 1 passed",
            "",
            True,
            False,
            ("home-directory",),
            "unredacted POSIX home-directory path must fail",
        ),
        (
            "unredacted macOS home path",
            "Ran pytest " + "/Us" + "ers/jdoe/repo/tests/test_x.py: 1 passed",
            "",
            True,
            False,
            ("home-directory",),
            "unredacted macOS home-directory path must fail",
        ),
        (
            "unredacted Windows home path",
            "Ran pytest " + "C:\\Us" + "ers\\jdoe\\repo\\tests\\test_x.py: 1 passed",
            "",
            True,
            False,
            ("home-directory",),
            "unredacted Windows home-directory path must fail",
        ),
        (
            "invalid evidence binding placeholder",
            "python3 -m pytest tests/test_x.py: 3 passed",
            "looks good",
            True,
            False,
            ("Evidence binding",),
            "malformed placeholder Evidence binding must fail",
        ),
        (
            "unsafe evidence binding traversal",
            "python3 -m pytest tests/test_x.py: 3 passed",
            "commit:abc1234, ../secret.txt",
            True,
            False,
            ("Evidence binding", ".."),
            "unsafe traversal inside Evidence binding must fail",
        ),
        (
            "unbound matching E item only",
            "python3 -m pytest tests/test_x.py: 3 passed",
            "",
            False,
            False,
            ("matching E-*",),
            "unbound matching E-item must fail V-item validation",
        ),
        (
            "gibberish AND unbound matching E item",
            "qqq gibberish, no receipt, no artifact, no command",
            "",
            False,
            False,
            ("concrete", "matching E-*"),
            "concrete-evidence defect must still be reported even when matching_e_bound=False",
        ),
    )

    def test_validation_evidence_table(self) -> None:
        wrong: List[str] = []
        positive_failed = False
        for (
            case,
            observed,
            binding,
            matching_e_bound,
            expect_valid,
            req_subs,
            why,
        ) in self.EVIDENCE_CASES:
            err = ipd_schema.validation_evidence_error(
                observed,
                evidence_binding=binding,
                matching_e_bound=matching_e_bound,
            )
            is_valid = err is None
            if is_valid != expect_valid:
                if expect_valid:
                    positive_failed = True
                wrong.append(
                    f"  {case}: expected valid={expect_valid}, got err={err!r} ({why})"
                )
                continue
            if not expect_valid and err is not None:
                for sub in req_subs:
                    if sub not in err:
                        wrong.append(
                            f"  {case}: expected substring {sub!r} in err={err!r} ({why})"
                        )

        if wrong:
            prefix = (
                "POSITIVE ROW FAILED (negative rows may be vacuous):\n"
                if positive_failed
                else ""
            )
            self.fail(
                f"{prefix}{len(wrong)} of {len(self.EVIDENCE_CASES)} validation evidence cases failed:\n"
                + "\n".join(wrong)
            )


class PreTransitionLintEvidenceTests(unittest.TestCase):
    """Table-driven behavioral tests for IPD-S409 and IPD-S410 in `ipd_lint`."""

    def test_pre_transition_enforcement_matrix(self) -> None:
        valid_e = (
            "- [x] E-01 Update `src/app.py`\n"
            "  - Depends on: none\n"
            "  - Expected outcome: `src/app.py` updated.\n"
            "  - Action receipt: commit:abc1234, src/app.py\n"
            "  - Execution state: performed"
        )
        valid_v = (
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: paste pytest output for `src/app.py`.\n"
            "  - Observed evidence: python3 -m pytest tests/test_app.py -> 3 passed, exit 0\n"
            "  - Evidence binding: src/app.py\n"
            "  - Result: pass"
        )
        bad_e = (
            "- [x] E-01 Update `src/app.py`\n"
            "  - Depends on: none\n"
            "  - Expected outcome: `src/app.py` updated.\n"
            "  - Execution state: performed"
        )
        bad_v = (
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: paste pytest output for `src/app.py`.\n"
            "  - Observed evidence: qqq gibberish, no receipt, no artifact, no command\n"
            "  - Result: pass"
        )
        multiline_e = (
            "- [x] E-01 Update `src/app.py`\n"
            "  - Depends on: none\n"
            "  - Expected outcome: `src/app.py` updated.\n"
            "  - Action receipt:\n"
            "    commit:abc1234\n"
            "    src/app.py\n"
            "  - Execution state: performed"
        )
        multiline_v = (
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: paste pytest output for `src/app.py`.\n"
            "  - Observed evidence:\n"
            "    python3 -m pytest tests/test_app.py\n"
            "    3 passed in 0.10s\n"
            "  - Evidence binding:\n"
            "    commit:abc1234\n"
            "    src/app.py\n"
            "  - Result: pass"
        )
        orch_e = (
            "- [x] E-01 CONFIRM abc123 REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: child executed.\n"
            "  - Execution state: performed"
        )
        orch_v = (
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: `aw show abc123` reports executed.\n"
            "  - Observed evidence: qqq gibberish, no receipt, no artifact, no command\n"
            "  - Result: pass"
        )
        artifact_binding_e = (
            "- [x] E-01 Update `src/app.py`\n"
            "  - Depends on: none\n"
            "  - Expected outcome: `src/app.py` updated.\n"
            "  - Artifact binding: src/app.py\n"
            "  - Execution state: performed"
        )
        bad_binding_v = (
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: paste pytest output for `src/app.py`.\n"
            "  - Observed evidence: python3 -m pytest tests/test_app.py -> 3 passed\n"
            "  - Evidence ref: ../escape.txt\n"
            "  - Result: pass"
        )

        # (case, text, state, path, expected_codes, forbidden_codes, why)
        rows = (
            (
                "post-cutover valid receipt and concrete evidence",
                _legacy_plan(date="2026-12-30", e_block=valid_e, v_block=valid_v),
                None,
                None,
                (),
                ("IPD-S409", "IPD-S410", "IPD-S401", "IPD-S402", "IPD-S404"),
                "post-cutover child with valid receipt and concrete evidence must pass clean",
            ),
            (
                "post-cutover missing receipt and gibberish via Date bullet",
                _legacy_plan(date="2026-12-30", e_block=bad_e, v_block=bad_v),
                None,
                None,
                ("IPD-S409", "IPD-S410"),
                (),
                "explicit post-cutover Date triggers both IPD-S409 and IPD-S410",
            ),
            (
                "post-cutover via tracked state date",
                _legacy_plan(date=None, e_block=bad_e, v_block=bad_v),
                SimpleNamespace(
                    id6="81poq-zav89",
                    status="approved",
                    created_day="2026-12-30",
                    fields={"plan_role": "child", "date": "2026-12-30"},
                ),
                None,
                ("IPD-S409", "IPD-S410"),
                (),
                "post-cutover date resolved from tracked state triggers IPD-S409 and IPD-S410",
            ),
            (
                "post-cutover via clustered filename path",
                _legacy_plan(date=None, e_block=bad_e, v_block=bad_v),
                None,
                Path("20261230-demo-01-81poq-zav89-slug.ipd.md"),
                ("IPD-S409", "IPD-S410"),
                (),
                "post-cutover date resolved from clustered filename triggers IPD-S409 and IPD-S410",
            ),
            (
                "pre-cutover dated plan grandfathered",
                _legacy_plan(date="2026-12-29", e_block=bad_e, v_block=bad_v),
                None,
                None,
                (),
                ("IPD-S409", "IPD-S410"),
                "plans dated strictly before 2026-12-30 are grandfathered",
            ),
            (
                "undated fixture suppressed",
                _legacy_plan(date=None, e_block=bad_e, v_block=bad_v),
                None,
                None,
                (),
                ("IPD-S409", "IPD-S410"),
                "undated fixtures are suppressed rather than inventing a second Date complaint",
            ),
            (
                "unparseable Date suppressed",
                _legacy_plan(date="<YYYY-MM-DD>", e_block=bad_e, v_block=bad_v),
                None,
                None,
                (),
                ("IPD-S409", "IPD-S410"),
                "unparseable placeholder Date is suppressed (owned by IPD-M104)",
            ),
            (
                "post-cutover orchestrator exempt",
                _legacy_plan(
                    date="2026-12-30",
                    kind="orchestrator",
                    e_block=orch_e,
                    v_block=orch_v,
                ),
                None,
                None,
                (),
                ("IPD-S409", "IPD-S410"),
                "orchestrators with typed CONFIRM rows are exempt from IPD-S409/IPD-S410",
            ),
            (
                "multi-line continuation receipt and evidence binding",
                _legacy_plan(
                    date="2026-12-30", e_block=multiline_e, v_block=multiline_v
                ),
                None,
                None,
                (),
                ("IPD-S409", "IPD-S410", "IPD-S401", "IPD-S402", "IPD-S404"),
                "indented multi-line receipts and bindings parse cleanly without truncating sibling sub-fields",
            ),
            (
                "Artifact binding alias and invalid Evidence ref",
                _legacy_plan(
                    date="2026-12-30", e_block=artifact_binding_e, v_block=bad_binding_v
                ),
                None,
                None,
                ("IPD-S410",),
                ("IPD-S409",),
                "Artifact binding satisfies E-01 while unsafe Evidence ref triggers IPD-S410",
            ),
        )

        wrong: List[str] = []
        positive_failed = False
        for case, text, state, path, req_codes, forbid_codes, why in rows:
            res = ipd_lint.lint_text(
                text, checkpoint="pre-transition", state=state, path=path
            )
            got_codes = {d.code for d in res.diagnostics}
            for code in req_codes:
                if code not in got_codes:
                    wrong.append(
                        f"  {case}: expected {code!r} in {sorted(got_codes)!r} "
                        f"(diags={res.diagnostics!r}) ({why})"
                    )
            for code in forbid_codes:
                if code in got_codes:
                    if not req_codes:
                        positive_failed = True
                    wrong.append(
                        f"  {case}: forbidden {code!r} appeared in {sorted(got_codes)!r} "
                        f"(diags={res.diagnostics!r}) ({why})"
                    )
        if wrong:
            prefix = (
                "POSITIVE ROW FAILED (negative rows may be vacuous):\n"
                if positive_failed
                else ""
            )
            self.fail(
                f"{prefix}{len(wrong)} of {len(rows)} lint_text pre-transition cases failed:\n"
                + "\n".join(wrong)
            )

    def test_lint_file_clustered_post_cutover_and_frozen_region_digest(self) -> None:
        """On-disk lint_file check (tracked RecordBuilder plan) plus frozen_region_digest stability."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            plan_bad = RecordBuilder(repo).plan(
                title="Post-cutover tracked plan",
                when="2026-12-30",
                plan_role="child",
                scope_paths="src/app.py",
                item_dependencies="none",
                status="approved",
                work_kind="chore",
                priority="low",
                author="tester",
                highest_e_allocated="01",
                set="demo",
                order=1,
                id6="81poq-zav89",
                slug="post-cutover-check",
                disposition="pending",
                approval="2026-12-30, human: approved",
                readiness="go-pending-approval",
                body=(
                    "## Goal\nVerify on-disk lint_file.\n\n"
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "- [x] E-01 Update `src/app.py`\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: updated.\n"
                    "  - Execution state: performed\n\n"
                    "## Project conventions discovered (Step 0)\n- None.\n\n"
                    "## Findings\n- None.\n\n"
                    "## Proposed changes (ordered, validatable)\n1. Update.\n\n"
                    "## Deferred / out of scope (with reason)\nNone.\n\n"
                    "## Scope check\n- Over-scope: none.\n\n"
                    "## Required tests / validation\n- pytest.\n\n"
                    "## Spec / documentation sync\n- None.\n\n"
                    "## Open questions\nNo open questions.\n\n"
                    "## Validation and cross-check (verify before reporting done)\n\n"
                    "- [x] V-01 validates E-01\n"
                    "  - Required evidence: pytest output.\n"
                    "  - Observed evidence: qqq gibberish, no receipt, no artifact, no command\n"
                    "  - Result: pass\n\n"
                    "## Approval and execution gate\n- Size assessment: standard\n"
                ),
            )
            assert isinstance(plan_bad, Path)
            res_bad = ipd_lint.lint_file(plan_bad, checkpoint="pre-transition")
            codes_bad = {d.code for d in res_bad.diagnostics}
            self.assertIn("IPD-S409", codes_bad)
            self.assertIn("IPD-S410", codes_bad)

            text_before = plan_bad.read_text(encoding="utf-8")
            digest_before = ipd_lifecycle.frozen_region_digest(text_before)

            text_after = text_before.replace(
                "  - Execution state: performed\n",
                "  - Action receipt: commit:abc1234, src/app.py\n"
                "  - Execution state: performed\n",
            ).replace(
                "  - Observed evidence: qqq gibberish, no receipt, no artifact, no command\n",
                "  - Observed evidence: python3 -m pytest tests/test_app.py -> 1 passed, exit 0\n"
                "  - Evidence binding: src/app.py\n",
            )
            digest_after = ipd_lifecycle.frozen_region_digest(text_after)
            self.assertEqual(
                digest_before,
                digest_after,
                "Adding - Action receipt: and - Evidence binding: must not change frozen_region_digest",
            )

            plan_bad.write_text(text_after, encoding="utf-8")
            res_ok = ipd_lint.lint_file(plan_bad, checkpoint="pre-transition")
            self.assertEqual(res_ok.disposition, "conforming", res_ok.diagnostics)
            self.assertEqual(
                [d for d in res_ok.diagnostics if d.code.startswith("IPD-S4")],
                [],
            )


class RunnerRetryAndPromptGuidanceTests(unittest.TestCase):
    """Table-driven behavioral checks for retryable refusal routing and prompt receipt guidance."""

    #: (case, refusal_message, expect_retryable, why)
    RETRY_CASES: Tuple[Tuple[str, str, bool, str], ...] = (
        (
            "IPD-S409 pre-transition refusal",
            "refused: pre-transition gate did NOT conform (error); plan left unmoved.\n"
            "  IPD-S409 E-01: missing Action receipt",
            True,
            "missing E-item action receipt is answerable in a bounded retry turn",
        ),
        (
            "IPD-S410 pre-transition refusal",
            "refused: pre-transition gate did NOT conform (error); plan left unmoved.\n"
            "  IPD-S410 V-01: Observed evidence lacks concrete observable evidence",
            True,
            "non-concrete V-item evidence is answerable in a bounded retry turn",
        ),
        (
            "IPD-FINALIZE prefixed S409 and S410",
            "refused: pre-transition gate did NOT conform (error); plan left unmoved.\n"
            "  IPD-FINALIZE IPD-S409 E-01: missing Action receipt\n"
            "  IPD-FINALIZE IPD-S410 V-01: matching E-* item lacks a valid performed Action receipt",
            True,
            "driver_finalize IPD-FINALIZE prefixed lines carrying IPD-S409/IPD-S410 are retryable",
        ),
        (
            "IPD-S404 status/checkpoint mismatch stays non-retryable",
            "refused: pre-transition gate did NOT conform (error); plan left unmoved.\n"
            "  IPD-S404 status 'draft' is incompatible with checkpoint 'pre-transition'",
            False,
            "catch-all IPD-S404 status/checkpoint mismatch must remain non-retryable (F-17)",
        ),
        (
            "mixed IPD-S409 and non-retryable IPD-S404 stays non-retryable",
            "refused: pre-transition gate did NOT conform (error); plan left unmoved.\n"
            "  IPD-S409 E-01: missing Action receipt\n"
            "  IPD-S404 status 'draft' is incompatible with checkpoint 'pre-transition'",
            False,
            "every finding line must be retryable so terminal mismatches never ride along",
        ),
    )

    def test_retryable_codes_and_classifier_table(self) -> None:
        codes = runner_shared.retryable_finalize_finding_codes()
        self.assertIn("IPD-S409", codes)
        self.assertIn("IPD-S410", codes)
        self.assertNotIn("IPD-S404", codes)

        wrong: List[str] = []
        positive_failed = False
        for case, msg, expect_retryable, why in self.RETRY_CASES:
            got = runner_shared.finalize_refusal_is_retryable(msg)
            if got != expect_retryable:
                if expect_retryable:
                    positive_failed = True
                wrong.append(
                    f"  {case}: expected retryable={expect_retryable}, got {got} ({why})"
                )
        if wrong:
            prefix = (
                "POSITIVE ROW FAILED (negative rows may be vacuous):\n"
                if positive_failed
                else ""
            )
            self.fail(
                f"{prefix}{len(wrong)} of {len(self.RETRY_CASES)} retry classifier cases failed:\n"
                + "\n".join(wrong)
            )

    def test_build_prompt_receipt_guidance_one_off_vs_reusable(self) -> None:
        """One-off prompts include pure-ASCII Action receipt guidance; reusable prompts omit it."""
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            run_dir = base / "run"
            (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
            one_off_plan = (
                base / "pending" / "20261230-demo-01-81poq-zav89-oneoff.ipd.md"
            )
            one_off_plan.parent.mkdir(parents=True, exist_ok=True)
            one_off_plan.write_text("# IPD: One-off\n", encoding="utf-8")

            reusable_plan = (
                base / "reusable" / "20261230-demo-01-81poq-zav89-reusable.ipd.md"
            )
            reusable_plan.parent.mkdir(parents=True, exist_ok=True)
            reusable_plan.write_text(
                "---\nid: 81poq-zav89\nstatus: reusable\n---\n# IPD: Reusable\n",
                encoding="utf-8",
            )

            state = {
                "run_id": "run-20261231T000000Z-1",
                "repo": str(base),
                "options": {"self_finalize": True},
            }
            one_off_item = {
                "position": 1,
                "id6": "81poq-zav89",
                "setid": "demo",
                "status": "approved",
                "attempts": [],
            }
            reusable_item = {
                "position": 1,
                "id6": "81poq-zav89",
                "setid": "demo",
                "status": "reusable",
                "reusable": True,
                "attempts": [],
            }

            one_off_prompt = runner_shared.build_prompt(
                one_off_item,
                state,
                run_dir,
                one_off_plan,
                recovery=False,
                lane_root=base,
                labels=runner_shared.OC_HOST_LABELS,
            )
            reusable_prompt = runner_shared.build_prompt(
                reusable_item,
                state,
                run_dir,
                reusable_plan,
                recovery=False,
                lane_root=base,
                labels=runner_shared.OC_HOST_LABELS,
            )

            self.assertEqual(
                [c for c in one_off_prompt if ord(c) > 127],
                [],
                "one-off prompt must remain pure ASCII",
            )
            self.assertEqual(
                [c for c in reusable_prompt if ord(c) > 127],
                [],
                "reusable prompt must remain pure ASCII",
            )
            self.assertIn("- Action receipt:", one_off_prompt)
            self.assertIn("Execution state: performed", one_off_prompt)
            self.assertIn("Observed evidence:", one_off_prompt)
            self.assertIn(runner_shared.V_ITEM_REQUIRED_EVIDENCE_RULE, one_off_prompt)

            self.assertNotIn("- Action receipt:", reusable_prompt)
            self.assertIn(
                runner_shared.REUSABLE_V_ITEM_REQUIRED_EVIDENCE_RULE, reusable_prompt
            )


def _git_ok(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_candidate_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git_ok(repo, "init", "-q")
    _git_ok(repo, "config", "user.email", "tester@example.com")
    _git_ok(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        '{"metadata_schema": 2}\n', encoding="utf-8"
    )
    for sub in ("plans/pending", "plans/executed"):
        (repo / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)


def _commit_candidate_all(repo: Path, message: str) -> str:
    _git_ok(repo, "add", "-A")
    _git_ok(repo, "commit", "-q", "-m", message)
    return _git_ok(repo, "rev-parse", "HEAD")


def _child_plan_body(
    *,
    e_checked: bool = False,
    e_state: str = "pending",
    e_receipt: Optional[str] = None,
    v_checked: bool = False,
    v_result: str = "pending",
    v_observed: str = "",
    v_binding: Optional[str] = None,
) -> str:
    e_box = "x" if e_checked else " "
    v_box = "x" if v_checked else " "
    receipt_line = f"  - Action receipt: {e_receipt}\n" if e_receipt is not None else ""
    binding_line = (
        f"  - Evidence binding: {v_binding}\n" if v_binding is not None else ""
    )
    obs_line = (
        f"  - Observed evidence: {v_observed}\n"
        if v_observed
        else "  - Observed evidence:\n"
    )
    return (
        "## Goal\n\nVerify candidate-state evidence bindings end to end.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"- [{e_box}] E-01 Update `src/app.py`\n"
        "  - Depends on: none\n"
        "  - Expected outcome: `src/app.py` updated.\n"
        f"{receipt_line}"
        f"  - Execution state: {e_state}\n\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\n- None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Update `src/app.py`.\n\n"
        "## Deferred / out of scope (with reason)\n\nNone.\n\n"
        "## Scope check\n\n- Over-scope: none.\n\n"
        "## Required tests / validation\n\n- Run pytest.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\nNo open questions.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        f"- [{v_box}] V-01 validates E-01\n"
        "  - Required evidence: paste pytest output for `src/app.py`.\n"
        f"{obs_line}"
        f"{binding_line}"
        f"  - Result: {v_result}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _rewrite_plan_body(plan_path: Path, new_body: str) -> None:
    """Keep the YAML mirror + aw-managed banner + H1 line and replace the body below H1."""
    lines = plan_path.read_text(encoding="utf-8").splitlines(keepends=True)
    header: List[str] = []
    for ln in lines:
        header.append(ln)
        if ln.startswith("# IPD:"):
            break
    plan_path.write_text("".join(header) + "\n" + new_body, encoding="utf-8")


class CandidateStateEvidenceBindingsTests(unittest.TestCase):
    """End-to-end git-repo tests for `verify_candidate_evidence_bindings`, `finalize_precheck`, and `finalize`."""

    def test_valid_post_cutover_bindings_pass_precheck_and_finalize(self) -> None:
        """Real commit SHA, durable ::Symbol anchor, deleted path, and renamed path pass and finalize."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_candidate_git_repo(repo)
            (repo / "src").mkdir(parents=True, exist_ok=True)
            (repo / "src" / "app.py").write_text(
                "def run():\n    return 0\n", encoding="utf-8"
            )
            (repo / "src" / "obsolete.py").write_text("OLD = True\n", encoding="utf-8")
            (repo / "src" / "before_rename.py").write_text(
                "VALUE = 'same-content-for-rename-detection'\n", encoding="utf-8"
            )
            plan_id = "ev1001"
            plan_path = RecordBuilder(repo).plan(
                id6=plan_id,
                title="Candidate Binding Happy Path",
                when="2026-12-30",
                plan_role="child",
                scope_paths="src/app.py, src/obsolete.py, src/before_rename.py, src/after_rename.py",
                item_dependencies="none",
                status="approved",
                work_kind="chore",
                priority="low",
                author="tester",
                highest_e_allocated="01",
                set="demo",
                order=1,
                slug="candidate-happy",
                disposition="pending",
                approval="2026-12-30, human: approved",
                readiness="go-pending-approval",
                body=_child_plan_body(),
            )
            assert isinstance(plan_path, Path)
            _commit_candidate_all(repo, "initial commit with approved plan")

            begin_res = ipd_lifecycle.begin(
                repo,
                plan_path,
                "tester model=m",
                timestamp="2026-12-30T10:00:00Z",
                env={},
            )
            self.assertEqual(begin_res.exit_code, ipd_lifecycle.EXIT_OK, begin_res)

            # Perform real work: edit app.py, delete obsolete.py, rename before_rename.py -> after_rename.py.
            (repo / "src" / "app.py").write_text(
                "def run():\n    return 1\n", encoding="utf-8"
            )
            (repo / "src" / "obsolete.py").unlink()
            (repo / "src" / "before_rename.py").rename(repo / "src" / "after_rename.py")
            work_sha = _commit_candidate_all(
                repo, "update app, delete obsolete, rename file"
            )

            # Populate Action receipt and Evidence binding after begin (must NOT stale the begin receipt).
            _rewrite_plan_body(
                plan_path,
                _child_plan_body(
                    e_checked=True,
                    e_state="performed",
                    e_receipt=(
                        f"commit:{work_sha[:10]}, src/app.py::run, "
                        "src/obsolete.py, src/before_rename.py"
                    ),
                    v_checked=True,
                    v_result="pass",
                    v_observed="python3 -m pytest tests/test_app.py -> 1 passed, exit 0",
                    v_binding=f"commit:{work_sha[:10]}, src/app.py::run, src/obsolete.py",
                ),
            )
            receipt = ipd_lifecycle.read_receipt(repo, plan_id)
            self.assertIsNotNone(receipt)
            plan_state = artifact_meta.read(
                plan_id, project_context=artifact_meta.legacy_context(repo)
            )
            self.assertTrue(
                ipd_lifecycle.receipt_is_current(
                    receipt, plan_path.read_text(encoding="utf-8"), state=plan_state
                ),
                "Populating - Action receipt: and - Evidence binding: after begin must not stale receipt",
            )

            rc, msg, evidence, findings = ipd_lifecycle.finalize_precheck(
                repo, plan_path
            )
            self.assertEqual(
                rc, ipd_lifecycle.EXIT_OK, f"msg={msg!r} findings={findings!r}"
            )
            self.assertEqual(findings, ())
            self.assertIn("scope_audit", evidence)
            self.assertIn("commit_contents", evidence)

            fin_res = ipd_lifecycle.finalize(
                repo,
                plan_path,
                "tester model=m",
                "verified candidate bindings",
                apply=True,
                env={},
            )
            self.assertEqual(
                fin_res.exit_code,
                ipd_lifecycle.EXIT_OK,
                f"finalize failed: msg={fin_res.message!r} findings={fin_res.findings!r}",
            )
            self.assertFalse(plan_path.exists())
            moved = repo / ".aw" / "records" / "plans" / "executed" / plan_path.name
            self.assertTrue(moved.is_file(), f"expected finalized plan at {moved}")

    def test_candidate_state_refusals_emit_retryable_s409_and_s410(self) -> None:
        """Unknown commits, nonexistent paths, and escaping symlinks fail precheck with retryable S409/S410."""
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            outside_file = base / "outside_secret.txt"
            outside_file.write_text("outside\n", encoding="utf-8")

            repo = base / "repo"
            _init_candidate_git_repo(repo)
            (repo / "src").mkdir(parents=True, exist_ok=True)
            (repo / "src" / "app.py").write_text("X = 1\n", encoding="utf-8")
            escape_link = repo / "src" / "escape_link.py"
            os.symlink(outside_file, escape_link)

            plan_id = "ev1002"
            plan_path = RecordBuilder(repo).plan(
                id6=plan_id,
                title="Candidate Binding Refusal Matrix",
                when="2026-12-30",
                plan_role="child",
                scope_paths="src/app.py",
                item_dependencies="none",
                status="approved",
                work_kind="chore",
                priority="low",
                author="tester",
                highest_e_allocated="01",
                set="demo",
                order=2,
                slug="candidate-refusals",
                disposition="pending",
                approval="2026-12-30, human: approved",
                readiness="go-pending-approval",
                body=_child_plan_body(),
            )
            assert isinstance(plan_path, Path)
            _commit_candidate_all(repo, "initial commit")

            begin_res = ipd_lifecycle.begin(
                repo,
                plan_path,
                "tester model=m",
                timestamp="2026-12-30T10:00:00Z",
                env={},
            )
            self.assertEqual(begin_res.exit_code, ipd_lifecycle.EXIT_OK, begin_res)

            (repo / "src" / "app.py").write_text("X = 2\n", encoding="utf-8")
            work_sha = _commit_candidate_all(repo, "update app.py")
            valid_receipt = f"commit:{work_sha[:10]}, src/app.py"

            # (case, e_receipt, v_binding, expected_code, expected_token_substr, why)
            cases = (
                (
                    "E-item unknown commit SHA",
                    "commit:deadbee, src/app.py",
                    None,
                    "IPD-S409",
                    "deadbee",
                    "unresolved commit SHA on E-* must emit IPD-S409",
                ),
                (
                    "E-item nonexistent repo-relative path",
                    f"commit:{work_sha[:10]}, agent_workflows/no_such_module.py",
                    None,
                    "IPD-S409",
                    "agent_workflows/no_such_module.py",
                    "nonexistent path on E-* must emit IPD-S409",
                ),
                (
                    "E-item escaping symlink",
                    "src/escape_link.py",
                    None,
                    "IPD-S409",
                    "src/escape_link.py",
                    "symlink resolving outside repo_root on E-* must emit IPD-S409",
                ),
                (
                    "V-item unknown commit SHA",
                    valid_receipt,
                    "commit:deadbee",
                    "IPD-S410",
                    "deadbee",
                    "unresolved commit SHA on V-* Evidence binding must emit IPD-S410",
                ),
                (
                    "V-item nonexistent repo-relative path",
                    valid_receipt,
                    "agent_workflows/no_such_module.py",
                    "IPD-S410",
                    "agent_workflows/no_such_module.py",
                    "nonexistent path on V-* Evidence binding must emit IPD-S410",
                ),
                (
                    "V-item escaping symlink",
                    valid_receipt,
                    "src/escape_link.py",
                    "IPD-S410",
                    "src/escape_link.py",
                    "symlink resolving outside repo_root on V-* Evidence binding must emit IPD-S410",
                ),
            )

            wrong: List[str] = []
            for case, e_receipt, v_binding, expected_code, expected_sub, why in cases:
                _rewrite_plan_body(
                    plan_path,
                    _child_plan_body(
                        e_checked=True,
                        e_state="performed",
                        e_receipt=e_receipt,
                        v_checked=True,
                        v_result="pass",
                        v_observed="python3 -m pytest tests/test_app.py -> 1 passed, exit 0",
                        v_binding=v_binding,
                    ),
                )
                rc, msg, evidence, findings = ipd_lifecycle.finalize_precheck(
                    repo, plan_path
                )
                if rc != ipd_lifecycle.EXIT_FINDINGS:
                    wrong.append(
                        f"  {case}: expected EXIT_FINDINGS, got rc={rc} msg={msg!r} ({why})"
                    )
                    continue
                if (
                    msg
                    != "pre-transition gate did NOT conform (error); plan left unmoved."
                ):
                    wrong.append(f"  {case}: unexpected summary {msg!r} ({why})")
                if evidence.get("pre_transition", {}).get("disposition") != "error":
                    wrong.append(
                        f"  {case}: pre_transition disposition not 'error': {evidence.get('pre_transition')!r} ({why})"
                    )
                if "scope_audit" not in evidence or "commit_contents" not in evidence:
                    wrong.append(
                        f"  {case}: missing scope_audit or commit_contents in evidence keys {sorted(evidence)!r} ({why})"
                    )
                if not any(
                    f.startswith(f"{expected_code} ") and expected_sub in f
                    for f in findings
                ):
                    wrong.append(
                        f"  {case}: expected finding with {expected_code!r} and {expected_sub!r}, got {findings!r} ({why})"
                    )
                diag_list = evidence.get("pre_transition", {}).get("diagnostics", [])
                if not any(f in diag_list for f in findings):
                    wrong.append(
                        f"  {case}: findings not appended to pre_transition.diagnostics: {diag_list!r} ({why})"
                    )
                formatted_refusal = f"refused: {msg}\n" + "\n".join(
                    f"  {f}" for f in findings
                )
                if not runner_shared.finalize_refusal_is_retryable(formatted_refusal):
                    wrong.append(
                        f"  {case}: finalize_refusal_is_retryable returned False for {formatted_refusal!r} ({why})"
                    )

            if wrong:
                self.fail(
                    f"{len(wrong)} of {len(cases)} candidate-state refusal cases failed:\n"
                    + "\n".join(wrong)
                )

            # Confirm finalize() itself refuses with the same retryable finding and leaves the plan unmoved.
            fin_res = ipd_lifecycle.finalize(
                repo,
                plan_path,
                "tester model=m",
                "should refuse on escaping symlink",
                apply=True,
                env={},
            )
            self.assertEqual(fin_res.exit_code, ipd_lifecycle.EXIT_FINDINGS)
            self.assertTrue(plan_path.is_file(), "refused plan must remain in pending/")
            fin_refusal = f"refused: {fin_res.message}\n" + "\n".join(
                f"  {f}" for f in fin_res.findings
            )
            self.assertTrue(
                runner_shared.finalize_refusal_is_retryable(fin_refusal),
                f"finalize refusal must be retryable: {fin_refusal!r}",
            )

    def test_candidate_state_exemptions_pre_cutover_undated_and_orchestrator(
        self,
    ) -> None:
        """Pre-cutover dated plans, undated fixtures, and orchestrators stay exempt in candidate verification."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_candidate_git_repo(repo)
            (repo / "src").mkdir(parents=True, exist_ok=True)
            (repo / "src" / "app.py").write_text("X = 1\n", encoding="utf-8")

            bad_e_block = (
                "- [x] E-01 Update `src/app.py`\n"
                "  - Depends on: none\n"
                "  - Expected outcome: updated.\n"
                "  - Action receipt: commit:deadbee, agent_workflows/no_such_module.py\n"
                "  - Execution state: performed"
            )
            bad_v_block = (
                "- [x] V-01 validates E-01\n"
                "  - Required evidence: pytest.\n"
                "  - Observed evidence: python3 -m pytest tests/test_app.py -> 1 passed, exit 0\n"
                "  - Evidence binding: commit:deadbee, agent_workflows/no_such_module.py\n"
                "  - Result: pass"
            )
            orch_e_block = (
                "- [x] E-01 CONFIRM abc123 REACHED executed\n"
                "  - Depends on: none\n"
                "  - Expected outcome: child executed.\n"
                "  - Action receipt: commit:deadbee, agent_workflows/no_such_module.py\n"
                "  - Execution state: performed"
            )

            # Direct verify_candidate_evidence_bindings checks for all three exemptions.
            pre_cutover_text = _legacy_plan(
                date="2026-12-29", e_block=bad_e_block, v_block=bad_v_block
            )
            undated_text = _legacy_plan(
                date=None, e_block=bad_e_block, v_block=bad_v_block
            )
            orch_text = _legacy_plan(
                date="2026-12-30",
                kind="orchestrator",
                e_block=orch_e_block,
                v_block=bad_v_block,
            )
            post_cutover_text = _legacy_plan(
                date="2026-12-30", e_block=bad_e_block, v_block=bad_v_block
            )

            self.assertEqual(
                ipd_lifecycle.verify_candidate_evidence_bindings(
                    repo, pre_cutover_text, base_head="HEAD", changed_paths=[]
                ),
                [],
                "pre-cutover dated plan (< 2026-12-30) must be exempt",
            )
            self.assertEqual(
                ipd_lifecycle.verify_candidate_evidence_bindings(
                    repo, undated_text, base_head="HEAD", changed_paths=[]
                ),
                [],
                "undated fixture must be exempt",
            )
            self.assertEqual(
                ipd_lifecycle.verify_candidate_evidence_bindings(
                    repo, orch_text, base_head="HEAD", changed_paths=[]
                ),
                [],
                "post-cutover orchestrator must be exempt",
            )
            # Positive control: post-cutover child MUST emit both IPD-S409 and IPD-S410.
            post_findings = ipd_lifecycle.verify_candidate_evidence_bindings(
                repo, post_cutover_text, base_head="HEAD", changed_paths=[]
            )
            self.assertTrue(
                any(f.startswith("IPD-S409 ") for f in post_findings), post_findings
            )
            self.assertTrue(
                any(f.startswith("IPD-S410 ") for f in post_findings), post_findings
            )

            # End-to-end finalize_precheck on a pre-cutover dated plan (2026-12-29) passes despite bad bindings.
            pre_id = "ev1003"
            pre_plan = RecordBuilder(repo).plan(
                id6=pre_id,
                title="Pre-cutover Grandfathered Plan",
                when="2026-12-29",
                plan_role="child",
                scope_paths="src/app.py",
                item_dependencies="none",
                status="approved",
                work_kind="chore",
                priority="low",
                author="tester",
                highest_e_allocated="01",
                set="demo",
                order=3,
                slug="pre-cutover-exempt",
                disposition="pending",
                approval="2026-12-29, human: approved",
                readiness="go-pending-approval",
                body=_child_plan_body(),
            )
            assert isinstance(pre_plan, Path)
            _commit_candidate_all(repo, "commit pre-cutover plan")

            begin_res = ipd_lifecycle.begin(
                repo,
                pre_plan,
                "tester model=m",
                timestamp="2026-12-29T10:00:00Z",
                env={},
            )
            self.assertEqual(begin_res.exit_code, ipd_lifecycle.EXIT_OK, begin_res)

            (repo / "src" / "app.py").write_text("X = 3\n", encoding="utf-8")
            _commit_candidate_all(repo, "update app for pre-cutover plan")
            _rewrite_plan_body(
                pre_plan,
                _child_plan_body(
                    e_checked=True,
                    e_state="performed",
                    e_receipt="commit:deadbee, agent_workflows/no_such_module.py",
                    v_checked=True,
                    v_result="pass",
                    v_observed="python3 -m pytest tests/test_app.py -> 1 passed, exit 0",
                    v_binding="commit:deadbee, agent_workflows/no_such_module.py",
                ),
            )
            rc, msg, _ev, findings = ipd_lifecycle.finalize_precheck(repo, pre_plan)
            self.assertEqual(
                rc,
                ipd_lifecycle.EXIT_OK,
                f"pre-cutover plan must remain exempt in finalize_precheck: msg={msg!r} findings={findings!r}",
            )
            self.assertEqual(findings, ())


if __name__ == "__main__":
    unittest.main()
